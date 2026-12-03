# -*- coding: utf-8 -*-
"""Regenerate the three report figures from the 179-sample dataset and saved models."""
import re
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

BASE = Path(__file__).resolve().parent
OUT = BASE / "_report_figs"
OUT.mkdir(exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.facecolor"] = "white"
plt.rcParams["savefig.facecolor"] = "white"

# ------------------------------------------------------------------ data
raw = pd.read_excel(BASE / "镁盐计算结果6.10.xlsx").mask(lambda x: x == "failed")
df = raw.copy()
for c in ["Halogens", "Double", "Ring"]:
    df[c] = df[c].str.lower().map({"yes": 1, "no": 0})
for c in ["HOMO (eV)", "LUMO (eV)"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df = df.dropna(subset=["HOMO (eV)", "LUMO (eV)"])
df = df[df["HOMO (eV)"].between(-15, 0) & df["LUMO (eV)"].between(-15, 10)].reset_index(drop=True)


def atoms(formula):
    d = {k: 0 for k in ["C", "H", "O", "N", "Mg"]}
    for e, n in re.findall(r"([A-Z][a-z]?)(\d*)", str(formula)):
        if e in d:
            d[e] += int(n) if n else 1
    return d


parsed = df["component name"].apply(atoms)
for k in ["C", "H", "O", "N", "Mg"]:
    df["Num_" + k] = parsed.apply(lambda d: d[k])
df["Mol_Weight"] = (df.Num_C * 12 + df.Num_H + df.Num_O * 16
                    + df.Num_N * 14 + df.Num_Mg * 24)

STRUCT = ["Num_C", "Num_H", "Num_O", "Num_N", "Num_Mg", "Mol_Weight"]
BIN = ["Halogens", "Double", "Ring"]
FEATS = STRUCT + BIN

# ------------------------------------------------------------------ Fig 1 heatmap
labels = ["Num_C", "Num_H", "Num_O", "Num_N", "Num_Mg", "Mol_Weight",
          "Halogens", "Double", "Ring", "HOMO", "LUMO"]
corr = df[FEATS + ["HOMO (eV)", "LUMO (eV)"]].corr().values

fig, ax = plt.subplots(figsize=(8.4, 7.4), dpi=320)
norm = TwoSlopeNorm(vmin=-1.0, vcenter=0.0, vmax=1.0)
im = ax.imshow(corr, cmap="RdBu_r", norm=norm, interpolation="nearest")
ax.set_xticks(range(len(labels)))
ax.set_yticks(range(len(labels)))
ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
ax.set_yticklabels(labels, fontsize=8)
ax.set_title("9 维特征与 HOMO/LUMO 的 Pearson 相关系数矩阵（n = 179）", fontsize=10, pad=10)

for i in range(len(labels)):
    for j in range(len(labels)):
        v = corr[i, j]
        color = "white" if abs(v) > 0.55 else "black"
        ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                fontsize=6.2, color=color)
ax.set_xticks(np.arange(-.5, len(labels), 1), minor=True)
ax.set_yticks(np.arange(-.5, len(labels), 1), minor=True)
ax.grid(which="minor", color="white", linewidth=1.1)
ax.tick_params(which="minor", bottom=False, left=False)

# subtle box around the two target rows/columns
for k in (9, 10):
    ax.add_patch(plt.Rectangle((k - 0.5, -0.5), 1, len(labels),
                               fill=False, edgecolor="#444444", linewidth=1.0))
    ax.add_patch(plt.Rectangle((-0.5, k - 0.5), len(labels), 1,
                               fill=False, edgecolor="#444444", linewidth=1.0))

cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
cbar.set_label("Pearson r", fontsize=8)
cbar.ax.tick_params(labelsize=7)
fig.tight_layout()
fig.savefig(OUT / "fig3_1_correlation.png", bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------------ parity plots
for tgt, stem, fname, fig_label in [
    ("LUMO (eV)", "model_lumo", "fig4_1_lumo_parity.png", "LUMO"),
    ("HOMO (eV)", "model_homo", "fig4_2_homo_parity.png", "HOMO"),
]:
    X = df[FEATS]
    y = df[tgt].values
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=42)
    model = joblib.load(BASE / f"{stem}.pkl")
    scaler = joblib.load(BASE / f"{stem}_scaler.pkl")
    cols = joblib.load(BASE / f"{stem}_cols.pkl")
    Xte = np.hstack([scaler.transform(X_te[cols]), X_te[BIN].values])
    pred = model.predict(Xte)
    r2 = r2_score(y_te, pred)
    mae = mean_absolute_error(y_te, pred)

    fig, ax = plt.subplots(figsize=(5.6, 4.8), dpi=320)
    ax.scatter(y_te, pred, s=34, color="#1f77b4", edgecolor="white",
               linewidth=0.5, alpha=0.9, zorder=3)
    lo = min(y_te.min(), pred.min()) - 0.15
    hi = max(y_te.max(), pred.max()) + 0.15
    ax.plot([lo, hi], [lo, hi], "k--", lw=1.4, zorder=2)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("DFT 真实值 (eV)", fontsize=10)
    ax.set_ylabel("模型预测值 (eV)", fontsize=10)
    ax.set_title(f"{fig_label} 测试集：R² = {r2:.3f}，MAE = {mae:.3f} eV",
                 fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.55, zorder=0)
    ax.tick_params(labelsize=8)
    for spine in ax.spines.values():
        spine.set_linewidth(0.8)
    fig.tight_layout()
    fig.savefig(OUT / fname, bbox_inches="tight")
    plt.close(fig)
    print(f"{fig_label}: R2={r2:.4f}, MAE={mae:.4f}, n={len(y_te)}")

print("saved to", OUT)
