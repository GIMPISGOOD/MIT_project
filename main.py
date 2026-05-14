import json
import sys
import time
import tkinter as tk
from tkinter import ttk
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import os

# 尝试导入 Pillow，若无法导入则图片功能不可用
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# ====== 强力中文字体修复 ======
def set_chinese_font():
    preferred_fonts = ['Microsoft YaHei', 'SimHei', 'WenQuanYi Micro Hei', 'Noto Sans CJK SC', 'Source Han Sans SC']
    available_fonts = [f.name for f in fm.fontManager.ttflist]
    chosen_font = None
    for font in preferred_fonts:
        if font in available_fonts:
            chosen_font = font
            break
    if not chosen_font:
        windows_font_dir = os.environ.get('WINDIR', 'C:\\Windows') + '\\Fonts'
        if os.path.exists(windows_font_dir):
            font_files = fm.findSystemFonts(fontpaths=[windows_font_dir])
            for fpath in font_files:
                try:
                    prop = fm.FontProperties(fname=fpath)
                    if any('\u4e00' <= c <= '\u9fff' for c in prop.get_name()):
                        available_fonts.append(prop.get_name())
                except:
                    pass
            for font in preferred_fonts:
                if font in available_fonts:
                    chosen_font = font
                    break
    if chosen_font:
        plt.rcParams['font.sans-serif'] = [chosen_font]
        plt.rcParams['axes.unicode_minus'] = False
        print(f"已设置中文字体: {chosen_font}")
    else:
        plt.rcParams['font.sans-serif'] = preferred_fonts + ['sans-serif']
        plt.rcParams['axes.unicode_minus'] = False
        print("未找到理想中文字体，尝试使用 sans-serif 回退方案。")

set_chinese_font()
cache_dir = matplotlib.get_cachedir()
cache_file = os.path.join(cache_dir, 'fontlist-v330.json')
if os.path.exists(cache_file):
    os.remove(cache_file)
    print("已清除 matplotlib 字体缓存，重启后生效（仅需一次）。")

def load_config():
    try:
        with open("questions.json", "r", encoding="utf-8") as f:
            questions = json.load(f)
        with open("ideologies.json", "r", encoding="utf-8") as f:
            ideologies = json.load(f)
        return questions, ideologies
    except FileNotFoundError as e:
        print(f"配置文件缺失: {e}")
        sys.exit(1)

questions, IDEOLOGIES = load_config()

# ================= 常量 =================
CHOICES_VALUES = {
    1: ("强烈同意", 1.0),
    2: ("同意", 0.5),
    3: ("中立/不确定", 0.0),
    4: ("不同意", -0.5),
    5: ("强烈不同意", -1.0),
}
AXES = ["eco", "dip", "civ", "soc"]
AXIS_NAMES = {"eco": "经济", "dip": "外交", "civ": "公民", "soc": "社会"}
AXIS_POLES = {
    "eco": ("平等", "市场"),
    "dip": ("国家", "世界"),
    "civ": ("自由", "权威"),
    "soc": ("传统", "进步"),
}

# ================= 计算逻辑 =================
def calculate_axes(scores_per_axis, weights_per_axis=None):
    results = {}
    for axis in AXES:
        scores = scores_per_axis[axis]
        if scores:
            if weights_per_axis and weights_per_axis[axis]:
                weights = weights_per_axis[axis]
                weighted_sum = sum(s * w for s, w in zip(scores, weights))
                avg = weighted_sum / sum(weights)
            else:
                avg = sum(scores) / len(scores)
        else:
            avg = 0.5
        results[axis] = avg * 100
    return results

def match_ideology(results, topk=3):
    """返回最匹配的意识形态名称，以及前topk个相似意识形态列表（用于雷达图叠加）"""
    eco, dip, civ, soc = results["eco"], results["dip"], results["civ"], results["soc"]
    ideo_distances = []
    for ideo in IDEOLOGIES:
        name = ideo["name"]
        eco_r = ideo.get("eco", [0, 100])
        dip_r = ideo.get("dip", [0, 100])
        civ_r = ideo.get("civ", [0, 100])
        soc_r = ideo.get("soc", [0, 100])
        c_eco = (eco_r[0] + eco_r[1]) / 2
        c_dip = (dip_r[0] + dip_r[1]) / 2
        c_civ = (civ_r[0] + civ_r[1]) / 2
        c_soc = (soc_r[0] + soc_r[1]) / 2
        dist = ((eco - c_eco)**2 + (dip - c_dip)**2 + (civ - c_civ)**2 + (soc - c_soc)**2) ** 0.5
        in_interval = True
        for val, rng in [(eco, eco_r), (dip, dip_r), (civ, civ_r), (soc, soc_r)]:
            if val < rng[0] - 6 or val > rng[1] + 6:
                in_interval = False
                break
        ideo_distances.append((name, dist, in_interval))
    # 优先选落在区间内的最小距离
    in_interval_list = [item for item in ideo_distances if item[2]]
    if in_interval_list:
        best = min(in_interval_list, key=lambda x: x[1])
    else:
        best = min(ideo_distances, key=lambda x: x[1])
    # 按距离排序取topk
    sorted_ideos = sorted(ideo_distances, key=lambda x: x[1])[:topk]
    top_ideologies = []
    for name, dist, _ in sorted_ideos:
        # 从IDEOLOGIES中找到完整对象
        ideo_obj = next((i for i in IDEOLOGIES if i["name"] == name), None)
        if ideo_obj:
            top_ideologies.append(ideo_obj)
    return best[0], top_ideologies

def check_contradictions(results):
    """返回矛盾分析文本列表"""
    conflicts = []
    if results["eco"] > 80 and results["dip"] < 20:
        conflicts.append("您在经济上强烈支持自由市场，但外交上偏国家主义，这种组合在现实中相对少见，可能存在内部张力。")
    if results["soc"] > 80 and results["civ"] < 20:
        conflicts.append("您在社会文化上非常进步，但倾向于权威秩序，进步与管制之间有时会产生矛盾。")
    if results["eco"] < 20 and results["civ"] > 80:
        conflicts.append("您在经济上极度倾向平等，但公民自由方面却主张自由放任，这两个维度在实践中可能冲突。")
    return conflicts

# ================= GUI 主程序 =================
class PoliticalTestApp:
    def __init__(self, root):
        self.root = root
        self.root.title("政治倾向深度测试")
        width = root.winfo_screenwidth()
        height = root.winfo_screenheight()
        self.root.geometry(f"{width}x{height}")
        self.root.resizable(True, True)
        self.root.configure(bg="#1a1f2b")

        # 自定义主题样式
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#1a1f2b")
        style.configure("Header.TLabel", background="#2c3e50", foreground="white", font=("微软雅黑", 18, "bold"))
        style.configure("Subtitle.TLabel", background="#2c3e50", foreground="#bdc3c7", font=("微软雅黑", 10))
        style.configure("Axis.TLabel", background="#1a1f2b", foreground="#3498db", font=("微软雅黑", 12, "bold"))
        style.configure("Question.TLabel", background="#1a1f2b", foreground="white", font=("微软雅黑", 13), wraplength=700)
        style.configure("Guide.TLabel", background="#1a1f2b", foreground="#95a5a6", font=("微软雅黑", 9, "italic"))
        style.configure("Progress.TLabel", background="#1a1f2b", foreground="#ecf0f1", font=("微软雅黑", 9))
        style.configure("TButton", font=("微软雅黑", 10), padding=8)
        style.map("Selected.TButton",
                  foreground=[("active", "white"), ("!active", "white")],
                  background=[("active", "#2980b9"), ("!active", "#2c3e50")],
                  relief=[("pressed", "sunken"), ("!pressed", "raised")])

        # 用户数据
        self.answers = [None] * len(questions)
        self.scores_per_axis = {axis: [] for axis in AXES}
        self.weights_per_axis = {axis: [] for axis in AXES}
        self.current_index = 0
        self.total_questions = len(questions)

        # 改进1：加权计分相关（已在上面预留 weights_per_axis）

        # 改进2：答题时间 / 修改次数
        self.response_times = [0.0] * len(questions)   # 秒
        self.change_counts = [0] * len(questions)     # 修改次数
        self.start_time = time.time()

        # 界面组件
        # 顶部标题栏
        header = ttk.Frame(root, style="TFrame", padding=10)
        header.pack(fill="x")
        header.configure(style="Header.TLabel")
        ttk.Label(header, text="政治倾向深度分析", style="Header.TLabel").pack(anchor="center")
        ttk.Label(header, text="—— 基于日常生活场景的价值取向测评 ——", style="Subtitle.TLabel").pack(anchor="center")

        # 进度条与百分比
        progress_frame = ttk.Frame(root, style="TFrame")
        progress_frame.pack(fill="x", padx=40, pady=(10, 0))
        self.progress = ttk.Progressbar(progress_frame, orient="horizontal", length=600, mode="determinate")
        self.progress.pack(side="left", padx=(0, 10))
        self.progress_label = ttk.Label(progress_frame, text="0 / 120", style="Progress.TLabel")
        self.progress_label.pack(side="left")
        self.progress_frame = progress_frame  # 保存引用以便后续显示隐藏

        # 问题显示区域
        self.question_frame = ttk.Frame(root, style="TFrame")
        self.question_frame.pack(pady=20, padx=40, fill="both", expand=True)

        self.axis_label = ttk.Label(self.question_frame, text="", style="Axis.TLabel")
        self.axis_label.pack(anchor="w", pady=(0, 5))

        self.question_label = ttk.Label(self.question_frame, text="", style="Question.TLabel")
        self.question_label.pack(pady=10)

        # 引导语
        self.guide_label = ttk.Label(self.question_frame, text="请根据您的真实生活经验选择，答案没有对错之分。", style="Guide.TLabel")
        self.guide_label.pack(pady=(0, 10))

        # 选项按钮
        self.button_frame = ttk.Frame(self.question_frame, style="TFrame")
        self.button_frame.pack(pady=10)

        self.choice_buttons = []
        for i in range(1, 6):
            text = CHOICES_VALUES[i][0]
            btn = ttk.Button(self.button_frame, text=text, width=15,
                             command=lambda val=i: self.select_answer(val))
            btn.pack(side="left", padx=5)
            self.choice_buttons.append(btn)

        # 导航按钮
        nav_frame = ttk.Frame(self.question_frame, style="TFrame")
        nav_frame.pack(pady=15)
        self.prev_btn = ttk.Button(nav_frame, text="◀ 上一题", command=self.go_prev, state="disabled")
        self.prev_btn.pack(side="left", padx=10)
        self.next_btn = ttk.Button(nav_frame, text="下一题 ▶", command=self.go_next, state="disabled")
        self.next_btn.pack(side="left", padx=10)

        # 结果界面（初始隐藏）
        self.result_frame = ttk.Frame(root, style="TFrame")

        self.show_question()

    def load_image(self, image_name):
        """尝试从 assets 文件夹加载图片，返回 PhotoImage 或 None"""
        if not PIL_AVAILABLE:
            return None
        try:
            assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
            img_path = os.path.join(assets_dir, image_name)
            if not os.path.exists(img_path):
                return None
            pil_img = Image.open(img_path)
            # 统一高度处理，保持比例，宽度自适应
            pil_img.thumbnail((120, 120))  # 限制最大尺寸
            return ImageTk.PhotoImage(pil_img)
        except Exception as e:
            print(f"无法加载图片 {image_name}: {e}")
            return None

    def show_question(self):
        """刷新当前题目显示"""
        if self.current_index >= self.total_questions:
            self.show_results()
            return

        q = questions[self.current_index]
        self.axis_label.config(text=f"【{AXIS_NAMES[q['axis']]}】维度")
        self.question_label.config(text=q["text"])
        self.guide_label.config(text="请根据您的真实生活经验选择，答案没有对错之分。")

        # 恢复之前的选择高亮
        prev_ans = self.answers[self.current_index]
        for idx, btn in enumerate(self.choice_buttons, start=1):
            if idx == prev_ans:
                btn.configure(style="Selected.TButton")
            else:
                btn.configure(style="TButton")

        # 更新导航按钮状态
        self.prev_btn["state"] = "normal" if self.current_index > 0 else "disabled"
        if self.answers[self.current_index] is not None:
            self.next_btn["state"] = "normal"
        else:
            self.next_btn["state"] = "disabled"

        # 更新进度条
        answered = sum(1 for a in self.answers if a is not None)
        self.progress["value"] = (answered / self.total_questions) * 100
        self.progress_label.config(text=f"{answered} / {self.total_questions}")

        # 记录本题开始时间
        self.start_time = time.time()

    def select_answer(self, choice_val):
        """用户选择一个选项，记录修改次数和反应时间"""
        idx = self.current_index
        # 记录反应时间（仅首次选择时记录）
        if self.response_times[idx] == 0 and self.answers[idx] is None:
            self.response_times[idx] = time.time() - self.start_time
        # 如果已经有答案且与新选择不同，增加修改次数
        if self.answers[idx] is not None and self.answers[idx] != choice_val:
            self.change_counts[idx] += 1
        # 记录答案
        self.answers[idx] = choice_val

        # 高亮按钮
        for i, btn in enumerate(self.choice_buttons, start=1):
            if i == choice_val:
                btn.configure(style="Selected.TButton")
            else:
                btn.configure(style="TButton")

        # 启用下一题按钮
        self.next_btn["state"] = "normal"

    def go_next(self):
        """进入下一题"""
        if self.answers[self.current_index] is None:
            return
        if self.current_index < self.total_questions - 1:
            self.current_index += 1
            self.show_question()
        else:
            self.show_results()

    def go_prev(self):
        """回退到上一题（不会重复记录反应时间）"""
        if self.current_index > 0:
            self.current_index -= 1
            self.show_question()

    def show_results(self):
        # 隐藏问题界面
        self.question_frame.pack_forget()
        self.progress_frame.pack_forget()

        # 重新计算各轴分数（带权重）
        self.scores_per_axis = {axis: [] for axis in AXES}
        self.weights_per_axis = {axis: [] for axis in AXES}
        for idx, ans in enumerate(self.answers):
            if ans is not None:
                q = questions[idx]
                axis = q["axis"]
                reverse = q.get("reverse", False)
                score = CHOICES_VALUES[ans][1]
                if reverse:
                    score = -score
                normalized = (score + 1) / 2
                self.scores_per_axis[axis].append(normalized)
                w = q.get("discrimination", 1.0)
                self.weights_per_axis[axis].append(w)

        results = calculate_axes(self.scores_per_axis, self.weights_per_axis)
        best_ideo_name, top_ideologies = match_ideology(results, topk=3)
        # 最佳匹配的完整意识形态对象（即 top_ideologies[0]）
        best_ideo = top_ideologies[0] if top_ideologies else None

        # 改进6：矛盾分析
        contradictions = check_contradictions(results)

        # 改进4：一致性检测（基于 twin_id）
        consistency_msg = self._check_twin_consistency()

        # 改进3：社会期望压力提示
        sd_msg = self._social_desirability_warning()

        # 改进2：时间/修改统计
        avg_time = np.mean([t for t in self.response_times if t > 0]) if self.response_times else 0
        total_changes = sum(self.change_counts)
        time_msg = f"平均每题反应时间：{avg_time:.1f} 秒；总修改次数：{total_changes} 次"

        # 构建结果显示
        self.result_frame.pack(fill="both", expand=True, padx=30, pady=20)

        left_frame = ttk.Frame(self.result_frame, style="TFrame")
        left_frame.pack(side="left", padx=10, fill="both", expand=True)

        ttk.Label(left_frame, text="测试结果", font=("微软雅黑", 16, "bold"),
                  foreground="white", background="#1a1f2b").pack(anchor="w", pady=(0, 10))
        ttk.Label(left_frame, text=f"最接近的意识形态：{best_ideo_name}", font=("微软雅黑", 13, "bold"),
                  foreground="#f1c40f", background="#1a1f2b").pack(anchor="w", pady=(0, 15))

        text_result = ""
        for axis in AXES:
            left, right = AXIS_POLES[axis]
            val = results[axis]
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
            text_result += f"{AXIS_NAMES[axis]}轴 ({left} ↔ {right}): {val:.1f}%  {desc}\n"

        # 附加最佳匹配意识形态的详细信息
        if best_ideo:
            description = best_ideo.get("description", "")
            if description:
                text_result += f"\n【{best_ideo['name']}】简介：\n{description}\n"
            figures = best_ideo.get("famous_figures", [])
            if figures:
                text_result += "\n代表人物：\n"
                for fig in figures:
                    name = fig.get("name", "未知")
                    brief = fig.get("brief", "")
                    text_result += f"  · {name}：{brief}\n"

        # 附加其他分析信息
        if consistency_msg:
            text_result += "\n" + consistency_msg + "\n"
        if sd_msg:
            text_result += "\n" + sd_msg + "\n"
        if contradictions:
            text_result += "\n【矛盾提示】\n"
            for ct in contradictions:
                text_result += "• " + ct + "\n"
        text_result += "\n" + time_msg

        # 主结果标签（使用Canvas+滚动条以便长文本）
        canvas_frame = ttk.Frame(left_frame, style="TFrame")
        canvas_frame.pack(fill="both", expand=True)
        canvas = tk.Canvas(canvas_frame, bg="#1a1f2b", highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas, style="TFrame")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        ttk.Label(scrollable_frame, text=text_result, font=("微软雅黑", 10),
                  foreground="#ecf0f1", background="#1a1f2b", justify="left").pack(anchor="w")

        # ----- 新增：显示代表人物图片 -----
        if best_ideo and PIL_AVAILABLE:
            figures = best_ideo.get("famous_figures", [])
            if figures:
                people_frame = ttk.Frame(scrollable_frame, style="TFrame")
                people_frame.pack(fill="x", pady=(20, 0), padx=10)
                ttk.Label(people_frame, text="代表人物画像", font=("微软雅黑", 12, "bold"),
                          foreground="#f39c12", background="#1a1f2b").pack(anchor="w", pady=(0, 10))

                for fig in figures:
                    name = fig.get("name", "未知")
                    brief = fig.get("brief", "")
                    image_name = fig.get("image", "")
                    photo = self.load_image(image_name) if image_name else None

                    card = ttk.Frame(people_frame, style="TFrame")
                    card.pack(fill="x", pady=5)

                    if photo:
                        img_label = tk.Label(card, image=photo, bg="#1a1f2b")
                        setattr(img_label, "image", photo)  # 保持引用，避免被垃圾回收
                        img_label.pack(side="left", padx=(0, 10))

                    info_frame = ttk.Frame(card, style="TFrame")
                    info_frame.pack(side="left", fill="both", expand=True)
                    tk.Label(info_frame, text=name, font=("微软雅黑", 10, "bold"),
                             fg="#ecf0f1", bg="#1a1f2b", justify="left").pack(anchor="w")
                    tk.Label(info_frame, text=brief, font=("微软雅黑", 9),
                             fg="#bdc3c7", bg="#1a1f2b", wraplength=500, justify="left").pack(anchor="w", pady=(2, 0))

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 雷达图（右侧）
        right_frame = ttk.Frame(self.result_frame, style="TFrame")
        right_frame.pack(side="right", padx=10)
        fig = self.create_radar_chart(results, top_ideologies, best_ideo_name)
        canvas_radar = FigureCanvasTkAgg(fig, master=right_frame)
        canvas_radar.draw()
        canvas_radar.get_tk_widget().pack()

        # 重新显示进度条（满格）
        self.progress["value"] = 100
        self.progress_frame.pack(fill="x", padx=40, pady=(10, 0))
        self.progress_label.config(text=f"{self.total_questions} / {self.total_questions}")

    def _check_twin_consistency(self):
        """基于 twin_id 检查成对题目的一致性"""
        twin_map = {}
        for idx, q in enumerate(questions):
            tid = q.get("twin_id")
            if tid is not None:
                if tid not in twin_map:
                    twin_map[tid] = []
                twin_map[tid].append(idx)
        diffs = []
        for tid, indices in twin_map.items():
            if len(indices) == 2:
                i1, i2 = indices
                ans1 = self.answers[i1]
                ans2 = self.answers[i2]
                if ans1 is not None and ans2 is not None:
                    q1 = questions[i1]
                    q2 = questions[i2]
                    score1 = CHOICES_VALUES[ans1][1]
                    if q1.get("reverse", False): score1 = -score1
                    norm1 = (score1 + 1) / 2
                    score2 = CHOICES_VALUES[ans2][1]
                    if q2.get("reverse", False): score2 = -score2
                    norm2 = (score2 + 1) / 2
                    diffs.append(abs(norm1 - norm2))
        if diffs:
            avg_diff = np.mean(diffs)
            if avg_diff < 0.2:
                level = "高"
            elif avg_diff < 0.5:
                level = "中等"
            else:
                level = "较低"
            return f"回答一致性：{level}（成对题目平均差异 {avg_diff:.2f}）"
        else:
            return ""  # 没有配置成对题目

    def _social_desirability_warning(self):
        """统计各轴社会期望压力并生成警告"""
        axis_counts = {ax: {"total": 0, "flagged": 0} for ax in AXES}
        for q in questions:
            ax = q["axis"]
            axis_counts[ax]["total"] += 1
            if q.get("social_desirability", False):
                axis_counts[ax]["flagged"] += 1
        warnings = []
        for ax in AXES:
            if axis_counts[ax]["total"] > 0:
                ratio = axis_counts[ax]["flagged"] / axis_counts[ax]["total"]
                if ratio > 0.5:
                    warnings.append(f"{AXIS_NAMES[ax]}轴存在较高的社会期望压力（{ratio*100:.0f}%题目），您的回答可能受“应然”思维影响。")
        return "\n".join(warnings) if warnings else ""

    def create_radar_chart(self, results, top_ideologies=None, best_name=""):
        categories = [f"{AXIS_NAMES[ax]}\n({AXIS_POLES[ax][0]}↔{AXIS_POLES[ax][1]})" for ax in AXES]
        values = [results[ax] for ax in AXES]
        values += values[:1]
        angles = np.linspace(0, 2 * np.pi, len(AXES), endpoint=False).tolist()
        angles += angles[:1]

        # 增大图形尺寸，为图例和标签留出空间
        fig, ax = plt.subplots(figsize=(5.5, 5), subplot_kw=dict(polar=True))
        fig.patch.set_facecolor('#1a1f2b')
        ax.set_facecolor('#1a1f2b')

        # 调整子图区域，进一步避免裁剪
        fig.subplots_adjust(left=0.05, right=0.95, top=0.85, bottom=0.15)

        getattr(ax, 'set_theta_offset')(np.pi / 2)
        getattr(ax, 'set_theta_direction')(-1)

        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(categories, fontsize=9, color='white')

        ax.set_ylim(0, 100)
        ax.set_yticks([20, 40, 60, 80, 100])
        ax.set_yticklabels([str(v) for v in [20, 40, 60, 80, 100]], fontsize=7, color='#bdc3c7')

        getattr(ax, 'set_rlabel_position')(30)

        # 用户曲线
        ax.plot(angles, values, 'o-', linewidth=2, color='#3498db')
        ax.fill(angles, values, alpha=0.25, color='#3498db')

        # 叠加最相似意识形态轮廓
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
            # 图例放到雷达图下方，避免右侧裁切
            ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.08), ncol=3, fontsize=8,
                      frameon=False, labelcolor='white')

        # 标题
        chart_title = "政治倾向雷达图"
        if best_name:
            chart_title += f"\n（最接近：{best_name}）"
        ax.set_title(chart_title, fontsize=13, pad=20, color='white', fontweight='bold')

        # 网格颜色
        ax.xaxis.grid(color='#34495e', linestyle='--')
        ax.yaxis.grid(color='#34495e', linestyle='--')
        ax.spines['polar'].set_color('#2c3e50')

        return fig

if __name__ == "__main__":
    root = tk.Tk()
    app = PoliticalTestApp(root)
    root.mainloop()