# benchmark_datasets_reduced2

经典组合优化与运筹优化实例库的缩减子集，整理于 2026-12-31。共 55 个数据集目录，外加索引文件。还原后 12.38 GiB，12,638 个文件，下载量 4093.8 MiB。

本版按相似实例抽取，开发集不超过 100，开发集:测试集约 1:4 或 1:5，测试集可以到 400、500，各数据集规模不必相同。原先统一为 270 = 50 / 220 的库已全部换成新规模。开发/测试按同一系列、同一规模档划分，两边难度尽量接近。

路径规划入选清单 `selected_instances.csv` 为 1,344 条，经典问题清单 `selected_instances_classic.csv` 为 10,238 条。

例如：

- `02_cvrp_cvrplib`：403 个实例，开发/测试 81 / 322
- `04_pdptw_lilim`：354 个，71 / 283
- `10_bpp_bpplib`：500 个，100 / 400
- `13_kp_pisinger`：600 个，100 / 500
- `03_vrptw_homberger`：300 个，60 / 240
- `26_net_dimacs`：588 个，100 / 488

数据以压缩包形式存放在 [Release v2026.12.31](https://github.com/ddddwrrert/benchmark_datasets_reduced2/releases/tag/v2026.12.31)。`git clone` 只会取回清单和还原脚本，运行 `restore.py` 才会下载数据。

## 下载与还原

需要 Python 3.8 及以上版本。

```bash
git clone https://github.com/ddddwrrert/benchmark_datasets_reduced2.git
cd benchmark_datasets_reduced2
pip install zstandard

python restore.py --list
python restore.py --out ./data
python restore.py --out ./data 01_tsp_tsplib
python restore.py --out ./data benchmark_datasets_reduced2
```

脚本会校验每个分卷的 SHA-256，中断后重新运行即可续传。还原后的结构为 `data/benchmark_datasets_reduced2/...`。入选规则和清单在该目录的 `README.txt`、`README_classic.txt`、`selected_instances.csv` 与 `selected_instances_classic.csv` 中。

也可以手动解压：

```bash
cat reduced2__15_fl_frontierco_cflp.tar.zst.* | zstd -d | tar -x
zstd -dc reduced2__01_tsp_tsplib.tar.zst | tar -x
```

## 文件说明

- `manifest.json`：各压缩包、分卷大小与校验值
- `SHA256SUMS`：分卷校验值
- `restore.py`：下载、校验并还原数据

## 许可与署名

本仓库是第三方公开资料的非官方镜像，与原作者无隶属关系。所有内容的权利归原作者所有，各项内容分别适用其上游许可。使用时请引用原论文，并以原始来源为准。
