"""Offline FFmpeg-based hard-cut scanner."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mts", ".mxf"}
MATCH = re.compile(r"lavfi\.scd\.time:\s*([-+\d.eE]+)")

def run(*args):
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise ValueError(p.stderr.strip().splitlines()[-1] if p.stderr.strip() else f"{args[0]} failed")
    return p

def boundaries(path, threshold, gap):
    info = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "format=duration:stream=duration",
                          "-of", "json", str(path)).stdout)
    if not info.get("streams"):
        raise ValueError("no video stream")
    duration = next((float(v) for v in (info["streams"][0].get("duration"),
                    info.get("format", {}).get("duration"))
                    if v not in (None, "N/A") and math.isfinite(float(v)) and float(v) > 0), None)
    if duration is None:
        raise ValueError("video duration not available")
    result = run("ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "info",
                 "-filter_threads", "1", "-i", str(path), "-map", "0:v:0",
                 "-an", "-sn", "-dn", "-vf",
                 f"setpts=PTS-STARTPTS,scale=640:-2,format=rgb24,scdet=threshold={threshold}",
                 "-f", "null", "-")
    points = [0.0]
    for value in MATCH.findall(result.stderr):
        t = float(value)
        if t > points[-1] and t - points[-1] >= gap and t < duration and duration - t >= gap:
            points.append(t)
    return points + [duration]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True, help="new output folder")
    p.add_argument("--threshold", type=float, default=8, help="scene score, 0–100 (default 8)")
    p.add_argument("--min-gap", type=float, default=0.12, help="minimum spacing in seconds")
    p.add_argument("--no-thumbnails", action="store_true")
    a = p.parse_args()
    if not (0 < a.threshold <= 100 and math.isfinite(a.min_gap) and a.min_gap >= 0):
        p.error("threshold must be >0 and <=100; min-gap must be finite and nonnegative")
    if not all(shutil.which(exe) for exe in ("ffmpeg", "ffprobe")):
        p.error("ffmpeg and ffprobe must be installed and on PATH")
    root, dest = a.input.resolve(), a.output.resolve()
    if dest.exists():
        p.error("output folder already exists; choose a new folder")
    if root.is_file():
        videos = [root]
    elif root.is_dir():
        videos = sorted(x for x in root.rglob("*") if x.is_file() and x.suffix.lower() in EXT)
    else:
        p.error("input not found")
    if not videos:
        p.error("no supported videos found")
    dest.mkdir(parents=True)
    errors = []
    total = 0
    with (dest / "shots.csv").open("w", encoding="utf-8-sig", newline="") as file:
        csvout = csv.writer(file)
        csvout.writerow(("source", "shot", "start_s", "end_s", "duration_s", "thumbnail"))
        for idx, path in enumerate(videos, 1):
            name = path.relative_to(root).as_posix() if root.is_dir() else path.name
            # Avoid interpreting arbitrary filenames as formulas in spreadsheet applications.
            csvname = "'" + name if name.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else name
            try:
                cuts = boundaries(path, a.threshold, a.min_gap)
                rows = []
                with tempfile.TemporaryDirectory(dir=dest) as temp:
                    key = f"video-{idx:04d}"
                    for n, (start, end) in enumerate(zip(cuts, cuts[1:]), 1):
                        image = f"thumbnails/{key}/{n:04d}.jpg"
                        if not a.no_thumbnails:
                            target = Path(temp) / f"{n:04d}.jpg"
                            run("ffmpeg", "-nostdin", "-v", "error", "-filter_threads", "1",
                                "-ss", f"{(start+end)/2:.6f}", "-i", str(path), "-map", "0:v:0",
                                "-frames:v", "1", "-vf", "scale=480:-2", "-threads", "1", str(target))
                            if not target.is_file():
                                raise ValueError("could not extract a thumbnail")
                        rows.append((csvname, n, f"{start:.6f}", f"{end:.6f}",
                                     f"{end-start:.6f}", "" if a.no_thumbnails else image))
                    if not a.no_thumbnails:
                        (dest / "thumbnails").mkdir(exist_ok=True)
                        shutil.copytree(temp, dest / "thumbnails" / key)
                csvout.writerows(rows)
                total += len(rows)
            except (ValueError, OSError) as e:
                errors.append({"source": name, "error": str(e)})
    if errors:
        (dest / "errors.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(videos)-len(errors)}/{len(videos)} videos, {total} shots, {len(errors)} errors: {dest}")
    return int(bool(errors))

if __name__ == "__main__":
    sys.exit(main())
