"""
多功能答题与雷达图查看脚本
- 模式1：随机自动答题（原有功能）
- 模式2：手动输入四维分数，快速查看雷达图
- 模式3：选择预设意识形态，直接观察典型雷达图
"""

import time
import random
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import os

# 从 main 导入核心数据和函数
from main import (
    PoliticalTestApp, questions,
    IDEOLOGIES, AXES, AXIS_NAMES, AXIS_POLES,
    match_ideology, check_contradictions
)

# 选项序号
CHOICES = [1, 2, 3, 4, 5]


# ========= 独立的雷达图绘制函数（避免依赖 app 实例） =========
def draw_radar(results, top_ideologies=None, best_name=""):
    """根据分数数据绘制雷达图，返回 matplotlib Figure"""
    import matplotlib
    matplotlib.use('TkAgg')

    categories = [f"{AXIS_NAMES[ax]}\n({AXIS_POLES[ax][0]}↔{AXIS_POLES[ax][1]})" for ax in AXES]
    values = [results[ax] for ax in AXES]
    values += values[:1]
    angles = np.linspace(0, 2 * np.pi, len(AXES), endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(5.5, 5), subplot_kw=dict(polar=True))
    fig.patch.set_facecolor('#1a1f2b')
    ax.set_facecolor('#1a1f2b')
    fig.subplots_adjust(left=0.05, right=0.95, top=0.85, bottom=0.15)

    getattr(ax, 'set_theta_offset')(np.pi / 2)
    getattr(ax, 'set_theta_direction')(-1)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=10, color='white')
    ax.set_ylim(0, 100)
    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels([str(v) for v in [20, 40, 60, 80, 100]], fontsize=7, color='#bdc3c7')
    getattr(ax, 'set_rlabel_position')(30)

    # 用户曲线
    ax.plot(angles, values, 'o-', linewidth=2, color='#3498db')
    ax.fill(angles, values, alpha=0.25, color='#3498db')

    # 相似意识形态轮廓
    if top_ideologies:
        colors = ['#e74c3c', '#f39c12', '#2ecc71']
        for i, ideo in enumerate(top_ideologies):
            eco_r = ideo.get("eco", [0, 100])
            dip_r = ideo.get("dip", [0, 100])
            civ_r = ideo.get("civ", [0, 100])
            soc_r = ideo.get("soc", [0, 100])
            ideo_vals = [
                (eco_r[0] + eco_r[1]) / 2,
                (dip_r[0] + dip_r[1]) / 2,
                (civ_r[0] + civ_r[1]) / 2,
                (soc_r[0] + soc_r[1]) / 2,
            ]
            ideo_vals += ideo_vals[:1]
            ax.plot(angles, ideo_vals, '--', linewidth=1.2, color=colors[i % len(colors)], alpha=0.7,
                    label=ideo.get("name", "未知"))
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.08), ncol=3, fontsize=8,
                  frameon=False, labelcolor='white')

    chart_title = "政治倾向雷达图"
    if best_name:
        chart_title += f"\n（最接近：{best_name}）"
    ax.set_title(chart_title, fontsize=13, pad=20, color='white', fontweight='bold')

    ax.xaxis.grid(color='#34495e', linestyle='--')
    ax.yaxis.grid(color='#34495e', linestyle='--')
    ax.spines['polar'].set_color('#2c3e50')

    return fig


# ========= 自定义结果显示窗口（不依赖 PoliticalTestApp 实例） =========
def show_result_window(scores_dict):
    """根据给定的四维分数，创建新窗口展示雷达图和分析文字"""
    win = tk.Toplevel()
    win.title("政治倾向分析结果")
    win.geometry("1200x800")
    win.configure(bg="#1a1f2b")

    # 计算匹配
    best_name, top_ideos = match_ideology(scores_dict, topk=3)
    best_ideo = top_ideos[0] if top_ideos else None
    contradictions = check_contradictions(scores_dict)

    # 左侧信息区域
    left_frame = ttk.Frame(win, style="TFrame")
    left_frame.pack(side="left", padx=10, fill="both", expand=True)

    ttk.Label(left_frame, text="分析结果", font=("微软雅黑", 16, "bold"),
              foreground="white", background="#1a1f2b").pack(anchor="w", pady=(0, 10))
    ttk.Label(left_frame, text=f"最接近的意识形态：{best_name}", font=("微软雅黑", 13, "bold"),
              foreground="#f1c40f", background="#1a1f2b").pack(anchor="w", pady=(0, 15))

    text_info = ""
    for ax in AXES:
        left, right = AXIS_POLES[ax]
        val = scores_dict[ax]
        if val < 30:
            desc = f"强烈倾向于「{left}」"
        elif val < 42:
            desc = f"温和倾向于「{left}」"
        elif val <= 58:
            desc = "立场居中"
        elif val < 70:
            desc = f"温和倾向于「{right}」"
        else:
            desc = f"强烈倾向于「{right}」"
        text_info += f"{AXIS_NAMES[ax]}轴 ({left} ↔ {right}): {val:.1f}%  {desc}\n"

    if best_ideo:
        desc = best_ideo.get("description", "")
        if desc:
            text_info += f"\n【{best_ideo['name']}】简介：\n{desc}\n"
        figures = best_ideo.get("famous_figures", [])
        if figures:
            text_info += "\n代表人物：\n"
            for fig in figures:
                name = fig.get("name", "未知")
                brief = fig.get("brief", "")
                text_info += f"  · {name}：{brief}\n"
    if contradictions:
        text_info += "\n【矛盾提示】\n"
        for ct in contradictions:
            text_info += "• " + ct + "\n"

    # 滚动文本框
    canvas_frame = ttk.Frame(left_frame, style="TFrame")
    canvas_frame.pack(fill="both", expand=True)
    canvas = tk.Canvas(canvas_frame, bg="#1a1f2b", highlightthickness=0)
    scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
    scrollable = ttk.Frame(canvas, style="TFrame")
    scrollable.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=scrollable, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    ttk.Label(scrollable, text=text_info, font=("微软雅黑", 10),
              foreground="#ecf0f1", background="#1a1f2b", justify="left").pack(anchor="w")
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # 右侧雷达图
    right_frame = ttk.Frame(win, style="TFrame")
    right_frame.pack(side="right", padx=10)
    fig = draw_radar(scores_dict, top_ideos, best_name)
    canvas_radar = FigureCanvasTkAgg(fig, master=right_frame)
    canvas_radar.draw()
    canvas_radar.get_tk_widget().pack()

    return win


# ========= 主菜单窗口 =========
def main_menu():
    root = tk.Tk()
    root.title("政治倾向测试工具集")
    root.geometry("500x350")
    root.configure(bg="#1a1f2b")

    ttk.Label(root, text="请选择功能", font=("微软雅黑", 16, "bold"),
              foreground="white", background="#1a1f2b").pack(pady=30)

    btn_frame = ttk.Frame(root, style="TFrame")
    btn_frame.pack(pady=20)

    def start_auto_test():
        root.destroy()                     # 关闭菜单
        new_root = tk.Tk()
        new_root.title("政治倾向深度测试 - 自动答题模式")
        app = PoliticalTestApp(new_root)
        total = app.total_questions
        print(f"共 {total} 题，开始自动答题...")
        for i in range(total):
            choice = random.choice(CHOICES)
            app.select_answer(choice)
            app.go_next()
            if (i+1) % 10 == 0:
                print(f"已完成 {i+1}/{total} 题")
        print("答题完毕，结果窗口已生成。")
        new_root.mainloop()

    def start_custom_scores():
        # 简易输入对话框
        dialog = tk.Toplevel(root)
        dialog.title("输入四维分数")
        dialog.geometry("300x250")
        dialog.configure(bg="#2c3e50")
        entries = {}
        for i, (ax, name) in enumerate(AXIS_NAMES.items()):
            ttk.Label(dialog, text=f"{name}维度 (0-100):", background="#2c3e50",
                      foreground="white").grid(row=i, column=0, padx=10, pady=5, sticky="e")
            entry = ttk.Entry(dialog, width=10)
            entry.grid(row=i, column=1, padx=10, pady=5)
            entry.insert(0, "50")
            entries[ax] = entry

        def submit():
            try:
                scores = {ax: float(entries[ax].get()) for ax in AXES}
                if any(v < 0 or v > 100 for v in scores.values()):
                    messagebox.showerror("错误", "分数必须在0到100之间")
                    return
                dialog.destroy()
                # 隐藏菜单，在新顶层窗口显示结果
                show_result_window(scores)
            except ValueError:
                messagebox.showerror("错误", "请输入有效数字")

        ttk.Button(dialog, text="查看雷达图", command=submit).grid(row=4, column=0, columnspan=2, pady=15)
        dialog.transient(root)
        dialog.grab_set()
        root.wait_window(dialog)

    def start_preset_ideo():
        # 下拉选择意识形态
        dialog = tk.Toplevel(root)
        dialog.title("选择预设意识形态")
        dialog.geometry("350x150")
        dialog.configure(bg="#2c3e50")
        ttk.Label(dialog, text="选择一个意识形态:", background="#2c3e50",
                  foreground="white").pack(pady=10)
        ideo_names = [ideo["name"] for ideo in IDEOLOGIES]
        combo = ttk.Combobox(dialog, values=ideo_names, state="readonly", width=30)
        combo.pack(pady=5)
        combo.current(0)

        def view_ideo():
            name = combo.get()
            ideo = next((i for i in IDEOLOGIES if i["name"] == name), None)
            if ideo:
                scores = {}
                for ax in AXES:
                    r = ideo.get(ax, [50, 50])
                    scores[ax] = (r[0] + r[1]) / 2
                dialog.destroy()
                show_result_window(scores)

        ttk.Button(dialog, text="显示雷达图", command=view_ideo).pack(pady=15)
        dialog.transient(root)
        dialog.grab_set()
        root.wait_window(dialog)

    # 三个功能按钮
    ttk.Button(btn_frame, text="随机自动答题", command=start_auto_test,
               width=20).pack(pady=10)
    ttk.Button(btn_frame, text="自定义四维分数", command=start_custom_scores,
               width=20).pack(pady=10)
    ttk.Button(btn_frame, text="查看预设意识形态", command=start_preset_ideo,
               width=20).pack(pady=10)

    root.mainloop()


if __name__ == "__main__":
    main_menu()