import csv
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("shotcut_scan.py")
def run(*args):
    return subprocess.run(args, check=True, capture_output=True)

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class Smoke(unittest.TestCase):
    def test_cut_and_continuous(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            source = root / "输入 素材"
            source.mkdir()
            run("ffmpeg", "-loglevel", "error", *sum([["-f", "lavfi", "-i",
                f"color={c}:s=160x120:r=30:d=3"] for c in ("red", "green", "blue")], []),
                "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0",
                "-c:v", "mpeg4", str(source / "三段.mp4"))
            run("ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                "testsrc2=s=160x120:r=30:d=3", "-c:v", "mpeg4", str(source / "连续.mp4"))
            for name, options in [("out", []), ("repeat", ["--no-thumbnails"])]:
                out = root / name
                run(sys.executable, str(SCRIPT), str(source), "-o", str(out), *options)
                with (out / "shots.csv").open(encoding="utf-8-sig", newline="") as f:
                    rows = list(csv.DictReader(f))
                cuts = [x for x in rows if x["source"] == "三段.mp4"]
                self.assertEqual(len(rows), 4)
                self.assertEqual(len(cuts), 3)
                for row, start, end in zip(cuts, (0, 3, 6), (3, 6, 9)):
                    self.assertAlmostEqual(float(row["start_s"]), start, delta=1/30)
                    self.assertAlmostEqual(float(row["end_s"]), end, delta=1/30)
                if not options:
                    for row in rows:
                        img = out / row["thumbnail"]
                        self.assertTrue(img.is_file())
                        run("ffmpeg", "-v", "error", "-i", str(img), "-f", "null", "-")
                    for row, channel in zip(cuts, (0, 1, 2)):
                        raw = run("ffmpeg", "-v", "error", "-i", str(out / row["thumbnail"]),
                                  "-vf", "scale=1:1,format=rgb24", "-frames:v", "1",
                                  "-f", "rawvideo", "-").stdout
                        self.assertGreater(raw[channel], max(v for i,v in enumerate(raw) if i != channel))
                result = subprocess.run([sys.executable, str(SCRIPT), str(source), "-o", str(out)],
                                        capture_output=True)
                self.assertNotEqual(result.returncode, 0)

if __name__ == "__main__":
    unittest.main()
