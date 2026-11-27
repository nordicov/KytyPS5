#!/usr/bin/env python3
"""Compare two already-matched PNG captures locally; requires Pillow.

Usage: python tools/compare_capture_pair.py baseline.png candidate.png [--threshold 8] [--diff new.png]
No auto-alignment, resizing, color-management or game-pass verdict. Compare
captures of the same completed flip, resolution and color space. Alpha is ignored.
Metric and diff visualization adapted from superkeka/KytyPS5-Native
91a9bd59e8b7a4c0726a9ee372ef5cd30c5b6486, tools/bc250-frame-diff/frame_diff.py
(GPL-2.0-only). No native GPU backend or BC-250 capture layout required.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops


def load_rgb(path):
    with Image.open(path, formats=('PNG',)) as image:
        if getattr(image, 'n_frames', 1) != 1 or image.mode not in ('RGB', 'RGBA'):
            raise ValueError(f'{path}: expected one RGB or RGBA PNG frame')
        return image.convert('RGB')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--threshold', type=int, default=8)
    parser.add_argument('--diff', type=Path, help='write a new PNG; refuses to overwrite')
    args = parser.parse_args()
    if not 0 <= args.threshold <= 255:
        parser.error('threshold must be in [0, 255]')
    try:
        before, after = load_rgb(args.baseline), load_rgb(args.candidate)
        if before.size != after.size:
            raise ValueError(f'capture dimensions differ: {before.size} vs {after.size}')
        red, green, blue = ImageChops.difference(before, after).split()
        delta = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        histogram = delta.histogram()
        mask = delta.point(lambda d: 255 if d > args.threshold else 0)
        if args.diff:
            zero = Image.new('L', delta.size)
            amplified = delta.point([min(255, v * 8) for v in range(256)])
            hot = Image.merge('RGB', (amplified, zero, zero))
            dimmed = before.point([v // 4 for v in range(256)] * 3)
            preview = Image.composite(hot, dimmed, mask)
            with args.diff.open('xb') as out:
                preview.save(out, format='PNG')
        print(json.dumps({'width': before.width, 'height': before.height,
                          'pixels_compared': sum(histogram), 'threshold': args.threshold,
                          'pixels_above_threshold': sum(histogram[args.threshold + 1:]),
                          'max_rgb_delta': delta.getextrema()[1],
                          'mean_max_rgb_delta': sum(i * n for i, n in enumerate(histogram)) / sum(histogram),
                          'bbox_right_bottom_exclusive': mask.getbbox()}))
    except (OSError, ValueError) as error:
        parser.exit(2, f'capture comparison failed: {error}\n')


if __name__ == '__main__':
    main()
