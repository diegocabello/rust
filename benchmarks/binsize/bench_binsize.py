#!/usr/bin/env python3
"""Measure user-produced binary sizes across real Rust CLI apps.

Builds a suite of real-world Rust binaries in --release (default opt-level=3)
and --opt-z (opt-level=z) using a given stage1 rustc, measures:
  - unstripped binary size
  - stripped binary size (via `strip -o` to a temp copy)
  - Mach-O `Segment __TEXT` and `Section __text` bytes
  - sum of `core::`/`alloc::`/`std::` text symbols (via `nm -n` + `llvm-cxxfilt`)
and deletes each temp target dir immediately after measuring to save disk.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

BENCH_ROOT = Path("/Users/diego/mystuff/Coding/rustc-perf/collector/compile-benchmarks")
CXXFILT = "/Users/diego/mystuff/Coding/rust/build/aarch64-apple-darwin/ci-llvm/bin/llvm-cxxfilt"

TARGETS = [
    ("helloworld", "helloworld", []),
    ("ripgrep-14.1.1", "rg", []),
    ("eza-0.21.2", "eza", []),
]


def measure_macho(bin_path: Path) -> dict:
    total = bin_path.stat().st_size
    size_out = subprocess.check_output(["size", "-m", str(bin_path)], text=True)
    seg_text = 0
    sec_text = 0
    m1 = re.search(r"Segment __TEXT:\s+(\d+)", size_out)
    if m1:
        seg_text = int(m1.group(1))
    m2 = re.search(r"Section __text:\s+(\d+)", size_out)
    if m2:
        sec_text = int(m2.group(1))

    # Stripped size
    stripped_tmp = bin_path.with_suffix(".stripped")
    subprocess.run(["strip", "-o", str(stripped_tmp), str(bin_path)], check=True)
    stripped = stripped_tmp.stat().st_size
    stripped_tmp.unlink(missing_ok=True)

    # core/alloc/std bytes inside __text
    nm = subprocess.check_output(["nm", "-n", str(bin_path)], text=True, errors="replace")
    syms = []
    for line in nm.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[1] in ("t", "T"):
            try:
                syms.append((int(parts[0], 16), parts[2]))
            except ValueError:
                pass
    raw = [s[1][1:] if s[1].startswith("__R") else s[1] for s in syms]
    dem = subprocess.check_output([CXXFILT], input="\n".join(raw), text=True, errors="replace").splitlines()
    disambig = re.compile(r"\[[0-9a-f]{10,20}\]")
    lib_bytes = 0
    for i in range(len(syms) - 1):
        sz = syms[i + 1][0] - syms[i][0]
        if 0 < sz < 1_000_000:
            name = disambig.sub("", dem[i] if i < len(dem) else raw[i])
            if name.startswith(("core::", "alloc::", "std::", "<core::", "<alloc::", "<std::")):
                lib_bytes += sz

    return {
        "total_bytes": total,
        "stripped_bytes": stripped,
        "seg_text_bytes": seg_text,
        "sec_text_bytes": sec_text,
        "std_text_bytes": lib_bytes,
    }


def build_and_measure(crate_name: str, bin_name: str, extra_rustflags: list[str], rustc: Path, label: str) -> dict:
    src = BENCH_ROOT / crate_name
    work = Path(tempfile.mkdtemp(prefix=f"binsz_{crate_name}_"))
    try:
        copy = work / crate_name
        shutil.copytree(src, copy, symlinks=True)
        td = work / "target"
        env = os.environ.copy()
        env["RUSTC"] = str(rustc)
        env["RUSTC_BOOTSTRAP"] = "1"
        env["CARGO_INCREMENTAL"] = "0"
        if extra_rustflags:
            env["RUSTFLAGS"] = " ".join(extra_rustflags)
        else:
            env.pop("RUSTFLAGS", None)
        env.pop("CARGO_ENCODED_RUSTFLAGS", None)

        cmd = ["cargo", "build", "--release", "--target-dir", str(td), "--manifest-path", str(copy / "Cargo.toml")]
        res = subprocess.run(cmd, cwd=str(copy), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            return {"name": f"{crate_name}({label})", "error": res.stderr[-800:]}
        bin_path = td / "release" / bin_name
        if not bin_path.exists():
            # fallback: find executable in release/
            cands = [p for p in (td / "release").iterdir() if p.is_file() and os.access(p, os.X_OK) and not p.suffix]
            if cands:
                bin_path = cands[0]
            else:
                return {"name": f"{crate_name}({label})", "error": f"binary {bin_name} not found"}
        m = measure_macho(bin_path)
        m["name"] = f"{crate_name}({label})"
        return m
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rustc", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rustc = Path(args.rustc)

    rows = []
    print(f"{'TARGET':<30} {'TOTAL':>10} {'STRIPPED':>10} {'__TEXT':>10} {'__text':>10} {'std/core':>10}", flush=True)
    print("-" * 86, flush=True)
    for crate, bname, _ in TARGETS:
        for label, flags in [("rel", []), ("opt-z", ["-C", "opt-level=z"])]:
            if label == "opt-z" and crate not in ("helloworld", "ripgrep-14.1.1"):
                continue
            r = build_and_measure(crate, bname, flags, rustc, label)
            rows.append(r)
            if "error" in r:
                print(f"{r['name']:<30} ERROR: {r['error'].splitlines()[-1]}", flush=True)
            else:
                print(
                    f"{r['name']:<30} {r['total_bytes']:>10,} {r['stripped_bytes']:>10,} "
                    f"{r['seg_text_bytes']:>10,} {r['sec_text_bytes']:>10,} {r['std_text_bytes']:>10,}",
                    flush=True,
                )
    Path(args.out).write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
