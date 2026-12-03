"""镁电池电解液 HOMO / LUMO 预测 —— Streamlit 网页界面

模型来自 dachuang-1.ipynb（重构版：只做 HOMO 与 LUMO，已不再预测结合能）：
  model_lumo.pkl / model_lumo_scaler.pkl / model_lumo_cols.pkl
  model_homo.pkl / model_homo_scaler.pkl / model_homo_cols.pkl

输入：分子化学式 + 3 个拓扑特征（双键 / 环 / 卤素）。
评估指标写在 model_metrics.json 里，界面直接读取，不在代码中写死。
"""

import json
import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent

BIN_COLS = ["Halogens", "Double", "Ring"]
ATOM_KEYS = ["C", "H", "O", "N", "Mg"]
METRICS_FILE = BASE_DIR / "model_metrics.json"

# 两个预测入口；stem 对应磁盘上的三件套（模型 / 标准化器 / 连续特征列）
TASKS = {
    "LUMO 能级": {
        "target": "LUMO (eV)",
        "stem": "model_lumo",
        "unit": "eV",
        "hint": "LUMO 越高越难被还原；本项目的优选区间为 0.5 – 1.5 eV。",
        "window": (0.5, 1.5),
        "ok_msg": "该分子落在本项目的 LUMO 优选区间（0.5 – 1.5 eV）内。",
        "bad_msg": "该分子的 LUMO 不在优选区间 0.5 – 1.5 eV 内。",
    },
    "HOMO 能级": {
        "target": "HOMO (eV)",
        "stem": "model_homo",
        "unit": "eV",
        "hint": "HOMO 越低（越负）越难被氧化；本项目的优选条件为 HOMO < −4.0 eV。",
        "window": (-15.0, -4.0),
        "ok_msg": "满足 HOMO < −4.0 eV，阳极稳定性较好。",
        "bad_msg": "HOMO 高于 −4.0 eV，阳极稳定性偏弱。",
    },
}


def parse_formula(text: str) -> dict:
    """按与训练脚本完全一致的规则解析化学式，只统计 C/H/O/N/Mg。"""
    counts = {k: 0 for k in ATOM_KEYS}
    for elem, num in re.findall(r"([A-Z][a-z]?)(\d*)", text or ""):
        if elem in counts:
            counts[elem] += int(num) if num else 1
    return counts


@st.cache_data(show_spinner=False)
def load_metrics() -> dict:
    if not METRICS_FILE.exists():
        return {}
    with open(METRICS_FILE, encoding="utf-8") as f:
        return json.load(f)


@st.cache_resource(show_spinner=False)
def load_bundle(stem: str):
    model = joblib.load(BASE_DIR / f"{stem}.pkl")
    scaler = joblib.load(BASE_DIR / f"{stem}_scaler.pkl")
    cont_cols = joblib.load(BASE_DIR / f"{stem}_cols.pkl")
    return model, scaler, cont_cols


st.set_page_config(page_title="镁电解液 HOMO/LUMO 预测", page_icon="🔋", layout="wide")
st.title("🔋 镁电池电解液轨道能级预测")
st.caption("输入分子化学式即可预测 HOMO / LUMO。模型基于 179 条 DFT 计算数据训练，用于候选体系初筛。")

metrics = load_metrics()

# ---------------------------------------------------------------- 侧边栏
with st.sidebar:
    st.header("⚙️ 预测设置")
    target_name = st.selectbox("预测目标", list(TASKS))
    task = TASKS[target_name]
    st.caption(task["hint"])

    info = metrics.get("targets", {}).get(task["target"])
    if info:
        st.divider()
        st.markdown(f"**模型指标**（{info.get('algo', 'RandomForest')}）")
        c1, c2 = st.columns(2)
        c1.metric("测试集 R²", f"{info['r2']:.3f}")
        c2.metric("CV R² (5折×3)", f"{info['cv_r2']:.3f}")
        c1.metric("MAE (eV)", f"{info['mae']:.3f}")
        c2.metric("RMSE (eV)", f"{info['rmse']:.3f}")
        st.caption(f"训练样本 {metrics.get('n_samples', '—')} 条 ｜ 更新于 {metrics.get('generated', '—')}")

# ---------------------------------------------------------------- 输入
st.subheader(f"📊 输入分子特征（当前目标：{target_name}）")

col1, col2 = st.columns([1, 1])
with col1:
    formula = st.text_input(
        "分子化学式", value="C4H8MgO6S2",
        help="例如 C4H8MgO6S2。只统计 C/H/O/N/Mg 的个数，S/Cl/F 等不参与特征。",
    )
with col2:
    atoms = parse_formula(formula)
    mol_weight = (atoms["C"] * 12 + atoms["H"] * 1 + atoms["O"] * 16
                  + atoms["N"] * 14 + atoms["Mg"] * 24)
    st.text_input("解析结果（自动）",
                  value="  ".join(f"{k}{atoms[k]}" for k in ATOM_KEYS),
                  disabled=True)
    st.caption(f"估算分子量：{mol_weight:.0f}")

with st.expander("拓扑特征（分类变量）", expanded=True):
    t1, t2, t3 = st.columns(3)
    halogens = t1.selectbox("含卤素 (Halogens)?", [0, 1],
                            format_func=lambda x: "是" if x else "否")
    double_bond = t2.selectbox("含双键 (Double)?", [0, 1],
                               format_func=lambda x: "是" if x else "否")
    ring = t3.selectbox("含环 (Ring)?", [0, 1],
                        format_func=lambda x: "是" if x else "否")

st.markdown("---")

# ---------------------------------------------------------------- 预测
if st.button("🚀 一键预测", type="primary", width="stretch"):
    if sum(atoms.values()) == 0:
        st.error("化学式解析失败：请输入类似 C4H8MgO6S2 的式子（至少含 C/H/O/N/Mg 之一）。")
        st.stop()

    try:
        model, scaler, cont_cols = load_bundle(task["stem"])
    except Exception as exc:
        st.error(f"模型加载失败：{exc}\n\n请先运行 dachuang-1.ipynb 的 C11 单元，"
                 f"重新生成 {task['stem']}.pkl 系列文件。")
        st.stop()

    row = {f"Num_{k}": atoms[k] for k in ATOM_KEYS}
    row["Mol_Weight"] = mol_weight
    row["Halogens"] = halogens
    row["Double"] = double_bond
    row["Ring"] = ring
    input_df = pd.DataFrame([row])

    missing = [c for c in cont_cols if c not in row]
    if missing:
        st.error(f"界面缺少模型需要的特征：{missing}")
        st.stop()

    x_cont = scaler.transform(input_df[cont_cols])
    x_bin = input_df[BIN_COLS].values
    pred = float(model.predict(np.hstack([x_cont, x_bin]))[0])

    st.success("🎯 预测完成")
    st.metric(label=f"预测 {target_name}", value=f"{pred:.3f} {task['unit']}")

    # 与训练数据范围对比，提示外推风险
    if info:
        lo, hi = info.get("y_min"), info.get("y_max")
        if lo is not None and hi is not None and not (lo <= pred <= hi):
            st.warning(f"预测值超出训练数据范围 [{lo:.2f}, {hi:.2f}] eV，属外推，可信度下降。")
        st.caption(f"模型：{info.get('algo')}；训练样本 {metrics.get('n_samples')} 条；"
                   f"测试集 R²={info['r2']:.3f}，MAE={info['mae']:.3f} eV。")

    w_lo, w_hi = task["window"]
    if w_lo <= pred <= w_hi:
        st.info(task["ok_msg"])
    else:
        st.caption(task["bad_msg"])

    with st.expander("查看本次输入与所用特征"):
        st.write("模型实际使用的特征：", cont_cols + BIN_COLS)
        st.dataframe(input_df[cont_cols + BIN_COLS], width="stretch")
