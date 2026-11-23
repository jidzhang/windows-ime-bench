#!/usr/bin/env python3
"""Short-utterance ruler for windows-ime-bench (P0, 74-方案 §5).

Re-buckets any blackbox run's per-sentence CSVs by gold character length and
reports per-IME top-1 exact hit rate, with the user's main metric = gold <= 10
chars (71 §9.2 ruling). Optionally attributes the subject's gap vs a reference
IME into [cloud] / [offline] using the WeChat online/offline flip list, and
diffs a used run against a clean run.

No keyboard, no new runs, zero machine-specific paths: everything is derived
from the arguments and this file's location. Reads already-persisted CSVs.

Example:
  python scripts/short_ruler.py results/run/online_used \
      --flip results/wechat_online_anatomy/flip_report.txt \
      --clean results/run/online3 --out results/short_ruler_online_used.md
"""
import argparse
import csv
import glob
import os
import sys

BUCKETS = [(1, 4, "成语/短词"), (5, 7, "五七言级"), (8, 10, "短句"),
           (11, 12, "边界"), (13, 999, ">12 诊断")]


def latest_csvs(sent_dir):
    """Return {vendor: path} keeping the newest timestamp per vendor."""
    files = {}
    for f in glob.glob(os.path.join(sent_dir, "benchmark_*_zhihu120_*.csv")):
        bn = os.path.basename(f)
        if "_long" in bn or "_summary" in bn:
            continue
        vendor = bn[len("benchmark_"):].rsplit("_zhihu120_", 1)[0]
        ts = bn.rsplit("_zhihu120_", 1)[1]
        if vendor not in files or ts > files[vendor][0]:
            files[vendor] = (ts, f)
    return {v: p for v, (ts, p) in files.items()}


def load_run(run_dir):
    sent = os.path.join(run_dir, "sentences")
    data = {}
    for v, f in latest_csvs(sent).items():
        rows = list(csv.DictReader(open(f, encoding="utf-8")))
        data[v] = {r["gold"]: (r[v + "_sentence_correct"] == "1",
                               r.get(v + "_prediction", "")) for r in rows}
    if not data:
        sys.exit("no sentence CSVs found under %s" % sent)
    return data


def parse_flips(path):
    flips = set()
    for line in open(path, encoding="utf-8"):
        s = line.strip()
        if "|" in s and s and s[0].isdigit():
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 5:
                flips.add(parts[2])
    return flips


def rate(data, vendor, golds):
    if not golds:
        return (0, 0, 0.0)
    hit = sum(data[vendor][g][0] for g in golds if g in data[vendor])
    tot = sum(1 for g in golds if g in data[vendor])
    return (hit, tot, 100.0 * hit / tot if tot else 0.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", help="run dir containing sentences/ (e.g. results/run/online_used)")
    ap.add_argument("--subject", default="moqi_pinyin")
    ap.add_argument("--ref", default="wechat_pinyin", help="reference IME for gap attribution")
    ap.add_argument("--flip", help="WeChat flip_report.txt to split gap into cloud/offline")
    ap.add_argument("--clean", help="clean run dir for used-clean dual-state diff")
    ap.add_argument("--maxlen", type=int, default=10, help="main metric length cut (default 10)")
    ap.add_argument("--out", help="write markdown report here (default stdout only)")
    args = ap.parse_args()

    data = load_run(args.run_dir)
    subj, ref = args.subject, args.ref
    if subj not in data:
        sys.exit("subject %s not in run (have: %s)" % (subj, ", ".join(sorted(data))))
    golds = list(data[subj])
    short = [g for g in golds if len(g) <= args.maxlen]
    clean = load_run(args.clean) if args.clean else None
    flips = parse_flips(args.flip) if args.flip else None

    L = []
    L.append("# 短句量具报告（short_ruler，74-方案 §5 P0）")
    L.append("")
    L.append("- run: `%s`" % args.run_dir)
    L.append("- 主口径: gold ≤%d 字（%d 句）；全卷 %d 句" % (args.maxlen, len(short), len(golds)))
    if args.clean:
        L.append("- clean 对照: `%s`" % args.clean)
    L.append("- 口径: 整句全拼、句末一次空格取首选（methodology.md）；CI 见 methodology。")
    L.append("")

    # per-vendor main + long + all
    L.append("## 各家命中率（≤%d 字 / >%d 字 / 全卷）" % (args.maxlen, args.maxlen))
    L.append("")
    L.append("| 输入法 | ≤%d 字 | >%d 字 | 全卷 |" % (args.maxlen, args.maxlen))
    L.append("|---|---|---|---|")
    rows = []
    for v in data:
        s = [g for g in data[v] if len(g) <= args.maxlen]
        lg = [g for g in data[v] if len(g) > args.maxlen]
        sh, st, sr = rate(data, v, s)
        lh, lt, lr = rate(data, v, lg)
        ah, at, ar = rate(data, v, list(data[v]))
        rows.append((sr, v, sh, st, lh, lt, lr, ah, at, ar))
    for sr, v, sh, st, lh, lt, lr, ah, at, ar in sorted(rows, reverse=True):
        mark = " **←subject**" if v == subj else (" (ref)" if v == ref else "")
        L.append("| %s%s | %.2f%% (%d/%d) | %.2f%% (%d/%d) | %.2f%% (%d/%d) |" %
                 (v, mark, sr, sh, st, lr, lh, lt, ar, ah, at))
    L.append("")

    # length buckets for subject + ref
    L.append("## 按字数分桶（命中/句数）")
    L.append("")
    show = [v for v in [subj, ref] if v in data]
    L.append("| 长度 | " + " | ".join(show) + " | 说明 |")
    L.append("|---|" + "---|" * (len(show) + 1))
    for lo, hi, note in BUCKETS:
        bg = [g for g in golds if lo <= len(g) <= hi]
        cells = []
        for v in show:
            h, t, _ = rate(data, v, bg)
            cells.append("%d/%d" % (h, t) if t else "-")
        hi_label = str(hi) if hi < 999 else "+"
        L.append("| %d–%s 字 | %s | %s |" % (lo, hi_label, " | ".join(cells), note))
    L.append("")

    # gap attribution
    if ref in data:
        gap = [g for g in short if data[ref].get(g, (False,))[0] and not data[subj][g][0]]
        L.append("## ≤%d 字差距归因：%s 对 / %s 错（%d 句）" % (args.maxlen, ref, subj, len(gap)))
        L.append("")
        if flips is not None:
            cloud = [g for g in gap if g in flips]
            offline = [g for g in gap if g not in flips]
            L.append("- **[云] %d 句**：%s 离线也错、靠云翻转才对（云 LM 差距，离线不可直接追）。" % (len(cloud), ref))
            L.append("- **[离线差] %d 句**：%s 离线即对、%s 错（真·离线排序/生成差距，P1 可攻）。" % (len(offline), ref, subj))
            ref_off = sum(1 for g in short if data[ref].get(g, (False,))[0] and g not in flips)
            sh, st, sr = rate(data, subj, short)
            L.append("- 重算 %s 离线 ≤%d 字 = %d/%d = %.1f%%；%s = %d/%d = %.1f%%。" %
                     (ref, args.maxlen, ref_off, st, 100.0 * ref_off / st if st else 0,
                      subj, sh, st, sr))
            L.append("")
            L.append("| 类型 | gold | %s 输出 | %s 输出 |" % (subj, ref))
            L.append("|---|---|---|---|")
            for g in gap:
                tag = "云" if g in flips else "离线差"
                L.append("| %s | %s | %s | %s |" % (tag, g, data[subj][g][1], data[ref][g][1]))
        else:
            L.append("| gold | %s 输出 | %s 输出 |" % (subj, ref))
            L.append("|---|---|---|")
            for g in gap:
                L.append("| %s | %s | %s |" % (g, data[subj][g][1], data[ref][g][1]))
        L.append("")

    # dual-state diff
    if clean:
        L.append("## used − clean 双态差（百分点）")
        L.append("")
        L.append("| 输入法 | ≤%d 字 used | clean | Δ | 全卷 used | clean | Δ |" % args.maxlen)
        L.append("|---|---|---|---|---|---|---|")
        for v in sorted(data):
            if v not in clean:
                continue
            s = [g for g in data[v] if len(g) <= args.maxlen]
            cs = [g for g in clean[v] if len(g) <= args.maxlen]
            _, _, ur = rate(data, v, s)
            _, _, cr = rate(clean, v, cs)
            _, _, ua = rate(data, v, list(data[v]))
            _, _, ca = rate(clean, v, list(clean[v]))
            L.append("| %s | %.2f | %.2f | %+.2f | %.2f | %.2f | %+.2f |" %
                     (v, ur, cr, ur - cr, ua, ca, ua - ca))
        L.append("")

    text = "\n".join(L) + "\n"
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("saved:", args.out, file=sys.stderr)


if __name__ == "__main__":
    main()