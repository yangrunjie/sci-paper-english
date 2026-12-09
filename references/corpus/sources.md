# 论文语料来源

按研究主题查阅下表，并结合[专业术语表](terminology.md)核对英文术语及其适用范围。

| 论文 | 检索主题 |
|---|---|
| [A direction-tunable Rayleigh wave transducer for inspection of rail web](https://doi.org/10.1016/j.ijmecsci.2025.109952) | Rayleigh 波、可调方向、单向激励、压电换能器、钢轨应力 |
| [A variable-frequency bidirectional shear horizontal (SH) wave transducer based on dual face-shear (d24) piezoelectric wafers](https://doi.org/10.1016/j.ultras.2018.04.010) | 双向 SH 波、d24 面剪切、双压电片、辐射方向图 |
| [Analytical modelling and analysis of the meander-line coil EMATs](https://doi.org/10.1016/j.ultras.2024.107493) | 蛇形线圈 EMAT、传递函数、系统模型、时空域、频率波数域 |
| [Calibration-free uniaxial stress measurement using two orthogonal pairs of obliquely propagating SV waves](https://doi.org/10.1016/j.measurement.2026.123408) | 声弹性、SV 波、单轴应力、应力方向、免标定、不确定度 |
| [Direction-enhanced guided wave transducer based on pulse compression technique](https://doi.org/10.1016/j.ijmecsci.2025.110814) | 方向增强、SH0、周期永磁体、线性调频、脉冲压缩 |
| [Improvement of pulse compression Rayleigh-wave EMATs](https://doi.org/10.1016/j.ndteint.2025.103427) | Rayleigh 波 EMAT、脉冲压缩、PWM、时间反演、匹配滤波 |
| [SH guided wave excitation by an apparent face-shear mode (d36) piezocomposite transducer: experiments and theory](https://doi.org/10.1088/1361-665X/ab4ab3) | 表观 d36、压电复合材料、本征应变、SH 波场、辐射方向图 |
| [Shear horizontal guided waves in rails: Theory and experiments](https://doi.org/10.1016/j.ijmecsci.2026.111630) | 钢轨类 SH0 模态、色散、波结构、轨腰、轨底、网格收敛 |
| [Shear horizontal wave transducers for structural health monitoring and nondestructive testing: A review](https://doi.org/10.1016/j.ultras.2021.106355) | SH 波综述、磁致伸缩、压电、周向波、扭转波、换能机理 |

## 建立本地语料

将已保存的论文 HTML 放在仓库外的目录中。在仓库根目录中用装有 [`requirements.txt`](../../requirements.txt) 所列依赖的 Python 环境运行以下命令，将 `path/to/html` 换成实际目录。

```powershell
python scripts/build_corpus.py --source-dir "path/to/html" --output-dir references/corpus
```

脚本按 DOI 识别论文，生成本地检索索引、Markdown 文本和来源定位文件。对照公式时，以保存的 HTML 为准。
