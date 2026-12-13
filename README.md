# ShotCut Scan

给剪辑师的离线粗拆工具：读入视频或素材文件夹，识别相邻镜头的硬切，导出可在 Excel 打开的 `shots.csv`，并为每个镜头保存一张中点缩略图。不上传素材、不改原视频。

## 使用

需要 Python 3.9+，以及 PATH 中带 scdet 滤镜的 FFmpeg 和 FFprobe。无需 pip 安装。Windows PowerShell 示例：

```powershell
python shotcut_scan.py "D:\你的素材" -o "D:\镜头切分结果"
```

输出必须是新目录。可加 `--no-thumbnails` 跳过缩略图。CSV 的起止时间以素材开头为零，单位为秒，结束点不含该点。阈值默认 8；误切多可调高（如 `--threshold 12`），漏切多可调低（如 5）。批量中单个文件失败时会写出 errors.json，进程返回非零，其他成功的结果不受影响。

## 首版范围

只做硬切候选，不负责找 BGM 节拍、理解画面语义或检测所有叠化。闪光、大幅运动可能误切，相似画面的硬切可能漏检。结果建议先看缩略图复核。首版在 Linux 的合成素材上测试，未在 Windows 或真实剪辑素材上验证。

本地回归：`python -m unittest -v`。用 FFmpeg 生成三色硬切和一段连续运动画面，无需下载视频。
