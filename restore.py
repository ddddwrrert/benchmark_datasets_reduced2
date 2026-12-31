#!/usr/bin/env python3
"""Download, verify and extract the dataset archives.

Usage:
  python restore.py --list
  python restore.py --out ./data
  python restore.py --out ./data 01_tsp_tsplib
  python restore.py --out ./data benchmark_datasets_reduced2
"""
import argparse, hashlib, io, json, os, re, shutil, sys, tarfile, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def zstd_reader(raw):
    try:
        from compression import zstd  # Python 3.14+
        return zstd.ZstdFile(raw)
    except ImportError:
        pass
    try:
        import zstandard
    except ImportError:
        sys.exit('Missing dependency. Run: pip install zstandard')
    return zstandard.ZstdDecompressor().stream_reader(raw)


class Concat(io.RawIOBase):
    def __init__(self, paths):
        self.paths, self.f = list(paths), None

    def readable(self):
        return True

    def readinto(self, b):
        while True:
            if self.f is None:
                if not self.paths:
                    return 0
                self.f = open(self.paths.pop(0), 'rb')
            n = self.f.readinto(b)
            if n:
                return n
            self.f.close()
            self.f = None

    def close(self):
        if self.f:
            self.f.close()
        super().close()


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(4 << 20), b''):
            h.update(b)
    return h.hexdigest()


def fetch(base, part, cache):
    dst = os.path.join(cache, part['name'])
    if os.path.exists(dst) and os.path.getsize(dst) == part['size'] and sha256(dst) == part['sha256']:
        return dst
    tmp = dst + '.part'
    url = part.get('url') or (base.rstrip('/') + '/' + part['name'])
    for i in range(10):
        try:
            off = os.path.getsize(tmp) if os.path.exists(tmp) else 0
            if off > part['size']:
                os.remove(tmp); off = 0
            if off < part['size']:
                hdr = {'User-Agent': 'restore.py'}
                if off:
                    hdr['Range'] = f'bytes={off}-'
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as r:
                    if r.status != 206:
                        off = 0
                    with open(tmp, 'ab' if off else 'wb') as f:
                        shutil.copyfileobj(r, f, 1 << 20)
            if os.path.getsize(tmp) != part['size']:
                raise IOError('incomplete download')
            if sha256(tmp) != part['sha256']:
                os.remove(tmp)
                raise IOError('checksum mismatch')
            os.replace(tmp, dst)
            print(f'  downloaded {part["name"]}', flush=True)
            return dst
        except Exception as e:
            print(f'  retry {i + 1}/10 {part["name"]}: {e}', flush=True)
            time.sleep(min(5 * (i + 1), 60))
    raise RuntimeError('download failed: ' + url)


WIN_BAD = re.compile(r'[<>:"|?*\\]')


def target(out, name):
    segs = name.split('/')
    if name.startswith('/') or any(s in ('', '.', '..') for s in segs):
        raise ValueError('unsafe path: ' + name)
    if os.name == 'nt':
        segs = [WIN_BAD.sub(lambda m: chr(0xF000 + ord(m.group())), s) for s in segs]
    return os.path.join(out, *segs)


def extract(arc, paths, out):
    n = total = 0
    raw = io.BufferedReader(Concat(paths), 1 << 20)
    with raw, tarfile.open(fileobj=zstd_reader(raw), mode='r|', bufsize=1 << 20) as tf:
        for m in tf:
            if not m.isfile():
                raise ValueError('unexpected entry: ' + m.name)
            dst = target(out, m.name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with tf.extractfile(m) as src, open(dst, 'wb') as f:
                shutil.copyfileobj(src, f, 1 << 20)
            n += 1
            total += m.size
    if (n, total) != (arc['files'], arc['bytes']):
        raise RuntimeError(f'{arc["id"]}: content mismatch')


def matches(arc, pats):
    if not pats:
        return True
    keys = [arc['id'].lower(), arc['dataset'].lower()] + [k.lower() for k in arc['dataset'].split('/')]
    return any(p.lower() in keys for p in pats)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*', help='dataset or folder names; default: all')
    ap.add_argument('--out', default='.', help='directory to restore into')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--keep', action='store_true', help='keep downloaded archives')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--base-url', help='override the release download URL')
    a = ap.parse_args()

    man = json.load(open(os.path.join(HERE, 'manifest.json'), encoding='utf-8'))
    for p in a.names:
        if not any(matches(x, [p]) for x in man['archives']):
            sys.exit(f'No dataset matches "{p}". Use --list.')
    arcs = [x for x in man['archives'] if matches(x, a.names)]
    if a.list:
        for x in arcs:
            dl = sum(p['size'] for p in x['parts'])
            print(f'{x["id"]:<45} {dl / 2**20:>9.1f} MiB  {x["dataset"]}')
        return
    zstd_reader(io.BytesIO(b''))

    out = os.path.abspath(a.out)
    if os.name == 'nt' and not out.startswith('\\\\?\\'):
        out = '\\\\?\\' + out
    cache = os.path.join(out, '.restore_cache')
    os.makedirs(cache, exist_ok=True)
    base = a.base_url or man['base_url']
    for i, x in enumerate(arcs, 1):
        mark = os.path.join(cache, x['id'] + '.done')
        print(f'[{i}/{len(arcs)}] {x["id"]}', flush=True)
        if os.path.exists(mark):
            print('  already restored')
            continue
        with ThreadPoolExecutor(a.jobs) as ex:
            paths = list(ex.map(lambda p: fetch(base, p, cache), x['parts']))
        extract(x, paths, out)
        open(mark, 'w').close()
        if not a.keep:
            for p in paths:
                os.remove(p)
        print(f'  restored {x["files"]} files', flush=True)
    print('Done:', os.path.abspath(a.out))


if __name__ == '__main__':
    main()
