#!/usr/bin/env python3
"""Interleaved A/B/C benchmark driver for rustc-perf crates on macOS.

Fixes vs v1:
  - Forces CARGO_INCREMENTAL=0 and strips any `-C incremental=...` flags so
    every timed run is a TRUE full check compilation (never incremental-unchanged!).
  - Redirects stderr to DEVNULL during timed runs so >64KB JSON warning streams
    (e.g. `syn-2.0.101`) never deadlock the pipe buffer.
  - Supports 2-way (A vs B) or 3-way (A=baseline, B=patched-with-cache,
    C=patched-no-cache) interleaved benchmarking with alternating order to
    cancel thermal drift.
"""
import argparse
import json
import math
import os
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BENCH_ROOT = Path("/Users/diego/mystuff/Coding/rustc-perf/collector/compile-benchmarks")
COMPILERS = {
    "base": Path("/Users/diego/mystuff/Coding/rustc-perf/stage1-baseline/bin/rustc"),
    "cache": Path("/Users/diego/mystuff/Coding/rustc-perf/stage1-patched-cache/bin/rustc"),
    "nocache": Path("/Users/diego/mystuff/Coding/rust/build/host/stage1/bin/rustc"),
}

DEFAULT_CRATES = [
    # Const generics / fold_const / ArgFolder / Generalizer
    "bitmaps-3.2.1",
    "bitmaps-3.2.1-new-solver",
    "nalgebra-0.33.0",
    "nalgebra-0.33.0-new-solver",
    "typenum-1.18.0",
    "typenum-1.18.0-new-solver",
    "ctfe-stress-5",
    # Normalization / AssocTypeNormalizer / trait solver / TypeFreshener
    "wg-grammar",
    "wg-grammar-new-solver",
    "projection-caching",
    "wf-projection-stress-65510",
    "many-assoc-items",
    "unify-linearly",
    "deeply-nested-multi",
    "deeply-nested-multi-new-solver",
    "next-solver-stress",
    "diesel-2.2.10",
    "diesel-2.2.10-new-solver",
    # Borrowck / NLL / ChunkedBitSet / NllTypeRelating
    "serde-1.0.219-nll",
    "ripgrep-14.1.1-nll",
    "clap_derive-4.5.32-nll",
    # Large real-world primary crates
    "serde-1.0.219",
    "syn-2.0.101",
    "syn-2.0.101-new-solver",
    "html5ever-0.31.0",
    "html5ever-0.31.0-new-solver",
    "stm32f4-0.15.1",
    "hyper-1.6.0",
    "regex-automata-0.4.8",
    "cranelift-codegen-0.119.0",
]

WRAPPER_SCRIPT = """#!/usr/bin/env python3
import json, os, sys
rustc = sys.argv[1]
args = sys.argv[2:]
capture = os.environ.get("AB_CAPTURE_FILE")
if capture and os.environ.get("CARGO_PRIMARY_PACKAGE") == "1":
    is_build_script = any(a == "build_script_build" for a in args)
    if not is_build_script:
        rec = {
            "rustc": rustc,
            "args": args,
            "cwd": os.getcwd(),
            "env": dict(os.environ),
        }
        with open(capture, "w") as f:
            json.dump(rec, f)
os.execv(rustc, [rustc] + args)
"""


def strip_incremental(args: list[str]) -> list[str]:
    out = []
    i = 0
    while i < len(args):
        if args[i] == "-C" and i + 1 < len(args) and args[i + 1].startswith("incremental="):
            i += 2
            continue
        if args[i].startswith("-Cincremental="):
            i += 1
            continue
        out.append(args[i])
        i += 1
    return out


def run_timed(rec: dict) -> tuple[float, float, float]:
    env = dict(rec["env"])
    env.pop("AB_CAPTURE_FILE", None)
    env.pop("RUSTC_WRAPPER", None)
    env["CARGO_INCREMENTAL"] = "0"
    cmd = [rec["rustc"]] + rec["args"]

    t0 = time.perf_counter()
    p = subprocess.Popen(
        cmd,
        cwd=rec["cwd"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _, status, rusage = os.wait4(p.pid, 0)
    t1 = time.perf_counter()

    exit_code = os.waitstatus_to_exitcode(status)
    if exit_code != 0:
        err = subprocess.run(cmd, cwd=rec["cwd"], env=env, capture_output=True, text=True)
        raise RuntimeError(f"rustc exited {exit_code}: {err.stderr[-600:]}")

    wall_ms = (t1 - t0) * 1000.0
    cpu_ms = (rusage.ru_utime + rusage.ru_stime) * 1000.0
    max_rss_mb = rusage.ru_maxrss / (1024.0 * 1024.0)
    return wall_ms, cpu_ms, max_rss_mb


def prepare_compiler(
    crate_dir: Path,
    target_dir: Path,
    rustc_path: Path,
    wrapper_path: Path,
    capture_file: Path,
    cfg: dict,
    profile: str,
) -> dict:
    cargo_toml = crate_dir / cfg.get("cargo_toml", "Cargo.toml")
    cargo_opts = shlex.split(cfg.get("cargo_opts", "") or "")
    rustc_opts = shlex.split(cfg.get("cargo_rustc_opts", "") or "")

    cmd = [
        "cargo",
        "rustc",
        "--manifest-path",
        str(cargo_toml),
        "--target-dir",
        str(target_dir),
    ]
    if profile == "check":
        cmd.extend(["--profile", "check"])
    elif profile == "opt":
        cmd.append("--release")
    cmd.extend(cargo_opts)
    artifact = cfg.get("artifact", "")
    if artifact == "library" and "--lib" not in cargo_opts and "--bin" not in cargo_opts:
        cmd.append("--lib")
    cmd.append("--")
    cmd.extend(rustc_opts)

    env = os.environ.copy()
    env["RUSTC"] = str(rustc_path)
    env["RUSTC_WRAPPER"] = str(wrapper_path)
    env["AB_CAPTURE_FILE"] = str(capture_file)
    env["RUSTC_BOOTSTRAP"] = "1"
    env["CARGO_INCREMENTAL"] = "0"
    env.pop("RUSTFLAGS", None)
    env.pop("CARGO_ENCODED_RUSTFLAGS", None)

    res = subprocess.run(
        cmd,
        cwd=str(crate_dir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"cargo rustc failed ({res.returncode}) for {crate_dir.name}:\n{res.stderr[-1200:]}"
        )
    if not capture_file.exists():
        raise RuntimeError(f"Primary package rustc invocation not captured for {crate_dir.name}")
    rec = json.loads(capture_file.read_text())
    rec["args"] = strip_incremental(rec["args"])
    return rec


def paired_ci95_pct(base_vals: list[float], cand_vals: list[float]) -> tuple[float, float]:
    diffs = [((p - b) / b) * 100.0 for b, p in zip(base_vals, cand_vals)]
    n = len(diffs)
    mean = statistics.mean(diffs)
    if n < 2:
        return mean, 0.0
    sd = statistics.stdev(diffs)
    t_crit = {
        1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45,
        7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23, 11: 2.20, 12: 2.18,
        13: 2.16, 14: 2.14,
    }.get(n - 1, 2.09)
    return mean, t_crit * sd / math.sqrt(n)


def bench_crate(crate_name: str, fixed_iters: int, profile: str, modes: list[str], wrapper_path: Path) -> dict:
    src_dir = BENCH_ROOT / crate_name
    if not src_dir.exists():
        return {"crate": crate_name, "error": "not found"}

    cfg_path = src_dir / "perf-config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}

    work_dir = Path(tempfile.mkdtemp(prefix=f"ab_{crate_name}_"))
    try:
        crate_copy = work_dir / crate_name
        shutil.copytree(src_dir, crate_copy, symlinks=True)

        recs = {}
        for m in modes:
            td = work_dir / f"target_{m}"
            cap = work_dir / f"cmd_{m}.json"
            recs[m] = prepare_compiler(crate_copy, td, COMPILERS[m], wrapper_path, cap, cfg, profile)

        # Warmup all once
        w_warm, _, _ = run_timed(recs[modes[0]])
        for m in modes[1:]:
            run_timed(recs[m])

        if fixed_iters > 0:
            iters = fixed_iters
        elif w_warm < 250:
            iters = 9
        elif w_warm < 1500:
            iters = 7
        elif w_warm < 4000:
            iters = 5
        else:
            iters = 3

        samples = {m: {"wall": [], "cpu": [], "rss": []} for m in modes}
        for i in range(iters):
            order = modes if i % 2 == 0 else list(reversed(modes))
            for m in order:
                w, c, r = run_timed(recs[m])
                samples[m]["wall"].append(w)
                samples[m]["cpu"].append(c)
                samples[m]["rss"].append(r)

        def pct(new, old):
            return ((new - old) / old) * 100.0 if old else 0.0

        base_m = modes[0]
        base_cpu_med = statistics.median(samples[base_m]["cpu"])
        base_wall_med = statistics.median(samples[base_m]["wall"])
        base_rss_med = statistics.median(samples[base_m]["rss"])

        out = {
            "crate": crate_name,
            "iters": iters,
            "base_cpu_ms": base_cpu_med,
            "base_wall_ms": base_wall_med,
            "base_rss_mb": base_rss_med,
            "variants": {},
        }
        for m in modes[1:]:
            c_med = statistics.median(samples[m]["cpu"])
            w_med = statistics.median(samples[m]["wall"])
            r_med = statistics.median(samples[m]["rss"])
            c_mean_pct, c_ci = paired_ci95_pct(samples[base_m]["cpu"], samples[m]["cpu"])
            out["variants"][m] = {
                "cpu_ms": c_med,
                "wall_ms": w_med,
                "rss_mb": r_med,
                "cpu_pct": pct(c_med, base_cpu_med),
                "cpu_mean_pct": c_mean_pct,
                "cpu_ci95": c_ci,
                "wall_pct": pct(w_med, base_wall_med),
                "rss_pct": pct(r_med, base_rss_med),
                "cpu_samples": [round(x, 1) for x in samples[m]["cpu"]],
            }
        out["base_cpu_samples"] = [round(x, 1) for x in samples[base_m]["cpu"]]
        return out
    except Exception as e:
        return {"crate": crate_name, "error": str(e)}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters", type=int, default=0, help="0 = adaptive")
    ap.add_argument("--profile", choices=["check", "debug", "opt"], default="check")
    ap.add_argument("--modes", default="base,cache,nocache", help="comma-separated compiler keys")
    ap.add_argument("--out", type=str, default="")
    ap.add_argument("crates", nargs="*")
    args = ap.parse_args()

    modes = [m.strip() for m in args.modes.split(",")]
    crates = args.crates if args.crates else DEFAULT_CRATES
    wrapper_dir = Path(tempfile.mkdtemp(prefix="ab_wrapper_"))
    wrapper_path = wrapper_dir / "wrapper.py"
    wrapper_path.write_text(WRAPPER_SCRIPT)
    wrapper_path.chmod(0o755)

    results = []
    try:
        cols = [f"{'CRATE':<30} {'N':>2} {'BASE CPU':>9}"]
        for m in modes[1:]:
            cols.append(f"{m.upper() + ' %':>9} {'±CI95':>6} {'RSS%':>6}")
        hdr = " ".join(cols)
        print(hdr, flush=True)
        print("-" * len(hdr), flush=True)

        for name in crates:
            res = bench_crate(name, args.iters, args.profile, modes, wrapper_path)
            results.append(res)
            if "error" in res:
                print(f"{name:<30} ERROR: {res['error'].splitlines()[0]}", flush=True)
            else:
                parts = [f"{name:<30} {res['iters']:>2} {res['base_cpu_ms']:8.1f}ms"]
                for m in modes[1:]:
                    v = res["variants"][m]
                    sig = "*" if (abs(v["cpu_mean_pct"]) > v["cpu_ci95"] and v["cpu_ci95"] > 0) else " "
                    parts.append(f"{v['cpu_pct']:+8.2f}%{sig}±{v['cpu_ci95']:4.1f}% {v['rss_pct']:+5.2f}%")
                print(" ".join(parts), flush=True)

        ok = [r for r in results if "error" not in r]
        if ok:
            print("-" * len(hdr), flush=True)
            parts = [f"{'GEOMEAN (' + str(len(ok)) + ' crates)':<30} {'':>2} {'':>9}"]
            for m in modes[1:]:
                geo = (math.prod(r["variants"][m]["cpu_ms"] / r["base_cpu_ms"] for r in ok) ** (1.0 / len(ok)) - 1.0) * 100.0
                rgeo = (math.prod(r["variants"][m]["rss_mb"] / r["base_rss_mb"] for r in ok) ** (1.0 / len(ok)) - 1.0) * 100.0
                parts.append(f"{geo:+8.2f}% {'':>6} {rgeo:+5.2f}%")
            print(" ".join(parts), flush=True)

            tot_b = sum(r["base_cpu_ms"] for r in ok)
            parts = [f"{'TOTAL CPU SUM':<30} {'':>2} {tot_b:8.1f}ms"]
            for m in modes[1:]:
                tot_v = sum(r["variants"][m]["cpu_ms"] for r in ok)
                tpct = ((tot_v - tot_b) / tot_b) * 100.0
                parts.append(f"{tpct:+8.2f}% {'':>6} {'':>6}")
            print(" ".join(parts), flush=True)
    finally:
        shutil.rmtree(wrapper_dir, ignore_errors=True)

    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
