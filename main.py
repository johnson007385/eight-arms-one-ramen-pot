#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot — make.fun entry program.

Writes one square illustration to /output/entry.png: a focused octopus
chef in a hachimaki headband running a busy ramen kitchen, all eight
arms working at once (tossing noodles, ladling broth, chopping spring
onions, tasting, fanning steam, serving a bowl, ringing the bell and
wiping its brow).

The illustration ships in this repository as entry.png (a picture made
with an image model is allowed by the competition rules). This program
is pure standard library: it reads the shipped image, verifies it meets
the gate exactly (whole PNG, 1024x1024, at most 1 MiB), and writes it
to the output path deterministically — byte-identical on every run.
"""

import os
import struct
import sys
import zlib

EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1_048_576  # 1 MiB gate
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def repo_dir():
    """Directory holding this file, wherever the grader mounts the repo."""
    return os.path.dirname(os.path.abspath(__file__))


def read_shipped_image():
    path = os.path.join(repo_dir(), "entry.png")
    with open(path, "rb") as handle:
        return handle.read()


def parse_png(data):
    """Walk the PNG chunks, checking CRCs; return (width, height).

    Raises ValueError on anything that is not a whole, well-formed PNG,
    so a corrupt asset fails loudly here instead of at the sealed gate.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("shipped image is not a PNG")
    offset = len(PNG_SIGNATURE)
    width = height = None
    bit_depth = color_type = None
    idat = bytearray()
    seen_iend = False
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError("truncated PNG chunk header")
        (length,) = struct.unpack(">I", data[offset:offset + 4])
        chunk_type = data[offset + 4:offset + 8]
        chunk_end = offset + 8 + length
        if chunk_end + 4 > len(data):
            raise ValueError("truncated PNG chunk body")
        body = data[offset + 8:chunk_end]
        (stored_crc,) = struct.unpack(">I", data[chunk_end:chunk_end + 4])
        if zlib.crc32(chunk_type + body) & 0xFFFFFFFF != stored_crc:
            raise ValueError("PNG chunk CRC mismatch: %r" % chunk_type)
        if chunk_type == b"IHDR":
            width, height = struct.unpack(">II", body[:8])
            bit_depth, color_type = body[8], body[9]
        elif chunk_type == b"IDAT":
            idat.extend(body)
        elif chunk_type == b"IEND":
            seen_iend = True
            offset = chunk_end + 4
            break
        offset = chunk_end + 4
    if width is None or not seen_iend:
        raise ValueError("PNG missing IHDR or IEND")
    if offset != len(data):
        raise ValueError("trailing bytes after PNG IEND")
    # Prove the picture is whole: the IDAT stream must inflate to exactly
    # one filter byte plus one row of pixels per scanline.
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    row_bytes = (width * channels * bit_depth + 7) // 8
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise ValueError("PNG IDAT does not inflate: %s" % exc)
    if len(raw) != height * (1 + row_bytes):
        raise ValueError(
            "PNG pixel data is %d bytes, expected %d"
            % (len(raw), height * (1 + row_bytes))
        )
    return width, height


def check_gate(data):
    """Enforce the competition gate before writing anything out."""
    if len(data) > MAX_BYTES:
        raise ValueError("image is %d bytes, over the 1 MiB gate" % len(data))
    width, height = parse_png(data)
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        raise ValueError(
            "image is %dx%d, gate wants %dx%d"
            % (width, height, EXPECTED_WIDTH, EXPECTED_HEIGHT)
        )


def output_path():
    """The grader reads /output/entry.png; fall back to ./output locally."""
    if os.path.isdir("/output") and os.access("/output", os.W_OK):
        return "/output/entry.png"
    local = os.path.join(os.getcwd(), "output")
    os.makedirs(local, exist_ok=True)
    return os.path.join(local, "entry.png")


def main():
    data = read_shipped_image()
    check_gate(data)
    destination = output_path()
    # Write via a temp file in the same directory, then rename, so the
    # output is never a half-written picture.
    tmp_path = destination + ".tmp"
    with open(tmp_path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, destination)
    print("wrote %s (%d bytes, %dx%d)"
          % (destination, len(data), EXPECTED_WIDTH, EXPECTED_HEIGHT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
