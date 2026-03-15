import sys, time, os, sqlite3, requests, ctypes
from pynput import keyboard
from PyQt6.QtWidgets import QApplication, QLabel, QWidget, QVBoxLayout, QLineEdit
from PyQt6.QtCore import Qt, pyqtSignal, QObject, QThread, QTimer
import pyautogui

# --- 1. 环境修复：DPI 与 权限 ---
try:
    # 解决高分屏坐标偏移和权限拒绝
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except:
    pass

# --- 2. 数据库管理 (本地词库) ---
class DatabaseManager:
    def __init__(self, db_path="copilot_data.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.cursor.execute('CREATE TABLE IF NOT EXISTS habits (raw_text TEXT PRIMARY KEY, corrected_text TEXT)')
        self.conn.commit()

    def get_habit(self, raw):
        self.cursor.execute("SELECT corrected_text FROM habits WHERE raw_text=?", (raw.lower(),))
        res = self.cursor.fetchone()
        return res[0] if res else None

    def save_habit(self, raw, corrected):
        if not corrected or not corrected.strip():
            return
        self.cursor.execute(
            'INSERT INTO habits (raw_text, corrected_text) VALUES (?, ?) ON CONFLICT(raw_text) DO UPDATE SET corrected_text=excluded.corrected_text',
            (raw.lower(), corrected)
        )
        self.conn.commit()

# --- 3. AI 纠错引擎 ---
# --- 3. AI 纠错引擎 (智商强化版：全选替换这个类) ---
class AIWorker(QThread):
    result_ready = pyqtSignal(str, str, int, int)

    def __init__(self):
        super().__init__()
        # ⚠️ 别忘了把你的 Key 重新填在这里
       self.api_key = os.getenv("DEEPSEEK_API_KEY", "在此输入你的API_KEY")
        self.text, self.x, self.y = "", 0, 0

    def set_task(self, text, x, y):
        self.text, self.x, self.y = text, x, y

    def run(self):
        if not self.api_key or "sk-" not in self.api_key:
            return
        try:
            # 这里的 system content 就是 AI 的“大脑逻辑”
            payload = {
                "model": "deepseek-chat",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "你是一个支持中英双语的顶级智能输入法内核。\n"
                            "请根据用户的输入（拼音、缩写或英文片段）进行秒速预测：\n\n"
                            "【核心规则】\n"
                            "1. 英文补全：如果输入看起来像未打完的英文单词（如 formatt, boun），"
                            "请直接输出补全后的正确英文单词（如 formatting, boundary）。\n"
                            "2. 中文预测：如果输入明显是拼音或中文首字母缩写（如 bsgm, pyq），"
                            "请预测最地道的中文口语或网络词汇。\n"
                            "3. 纪律：绝对不要输出任何标点符号、解释性文字或废话。只输出最终你预测的【一个词】。"
                        )
                    },
                    {"role": "user", "content": f"输入: {self.text}"}
                ],
                "temperature": 0.2,  # 降低温度，让它补全英文时严谨一点
                "max_tokens": 10
            }
            r = requests.post(
                "https://api.deepseek.com/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=4.0
            )
            if r.status_code == 200:
                data = r.json()
                # 防止接口响应格式问题导致KeyError
                if (
                    "choices" in data and
                    len(data["choices"]) > 0 and
                    "message" in data["choices"][0] and
                    "content" in data["choices"][0]["message"]
                ):
                    ans = data["choices"][0]["message"]["content"].strip()
                    # 简单清洗
                    for sep in ("：", ":"):
                        if sep in ans:
                            ans = ans.split(sep)[-1].strip()
                    ans = ans.replace('"', '').replace("'", "").replace("。", "").strip()
                    self.result_ready.emit(self.text, ans, self.x, self.y)
        except Exception as e:
            print(f"📡 AI联想暂时断开: {e}")

# --- 4. 手动纠正窗口 (Ctrl+F12) ---
class LearningDialog(QWidget):
    save_requested = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(300, 110)
        layout = QVBoxLayout(self)
        self.bg = QWidget()
        self.bg.setStyleSheet("background: #252526; border: 2px solid #007acc; border-radius: 8px;")
        inner = QVBoxLayout(self.bg)
        self.title = QLabel("录入词库:")
        self.title.setStyleSheet("color: #ccc; font-weight: bold; font-family: 'Microsoft YaHei';")
        self.input = QLineEdit()
        self.input.setStyleSheet("background: #3e3e42; color: #52adff; padding: 8px; font-size: 16px; border: none;")
        inner.addWidget(self.title)
        inner.addWidget(self.input)
        layout.addWidget(self.bg)
        self.raw = ""

    def pop_up(self, raw, x, y):
        self.raw = raw
        self.title.setText(f"将 '{raw}' 记为:")
        self.input.clear()
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.save_requested.emit(self.raw, self.input.text())
            self.hide()
        elif event.key() == Qt.Key.Key_Escape:
            self.hide()

# --- 5. 主控制中心 ---
class CopilotApp(QObject):
    sig_show_overlay = pyqtSignal(str, int, int)
    sig_hide_overlay = pyqtSignal()
    sig_show_learner = pyqtSignal(str, int, int)
    sig_start_timer = pyqtSignal()
    sig_stop_timer = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.app = QApplication(sys.argv)
        self.db = DatabaseManager()
        self.buffer = ""
        self.current_suggestion = None

        # UI 1: 提示框
        self.overlay = QWidget()
        self.overlay.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.overlay.setFixedSize(400, 100)  # 固定大小防止溢出
        self.label = QLabel(self.overlay)
        self.label.setStyleSheet("background: #1e1e23; color: #00ffaa; border: 2px solid #00ffaa; border-radius: 6px; padding: 12px; font-size: 18px; font-weight: bold;")

        # UI 2: 学习窗口
        self.learner = LearningDialog()

        # 信号绑定
        self.sig_show_overlay.connect(self.display_overlay)
        self.sig_hide_overlay.connect(self.overlay.hide)
        self.sig_show_learner.connect(self.learner.pop_up)
        self.learner.save_requested.connect(self.db.save_habit)

        self.ai = AIWorker()
        self.ai.result_ready.connect(self.on_ai_success)

        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.call_ai)
        self.sig_start_timer.connect(lambda: self.timer.start(750))
        self.sig_stop_timer.connect(self.timer.stop)

        self.ctrl = keyboard.Controller()
        self.listener = keyboard.Listener(on_press=self.on_press)
        self.hotkeys = keyboard.GlobalHotKeys({'<ctrl>+<f12>': self.open_manual_learner})
        self.hotkeys.start()

    def display_overlay(self, text, x, y):
        self.label.setText(f"🤖 {text} [→]")
        self.label.adjustSize()
        self.overlay.move(x + 20, y + 40)
        self.overlay.show()

        # 🔥 关键修复：必须将 winId() 强制转换为 int 类型！
        hwnd = int(self.overlay.winId())
        ctypes.windll.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)

    def open_manual_learner(self):
        if self.buffer:
            x, y = pyautogui.position()
            self.sig_show_learner.emit(self.buffer, int(x), int(y))

    def on_ai_success(self, raw, ans, x, y):
        if self.buffer:
            print(f"✨ AI 联想: {ans}")
            self.current_suggestion = ans
            self.sig_show_overlay.emit(ans, x, y)

    def call_ai(self):
        if len(self.buffer) >= 2:
            x, y = pyautogui.position()
            print(f"📡 联网请求: {self.buffer}")
            self.ai.set_task(self.buffer, int(x), int(y))
            self.ai.start()

    def on_press(self, key):
        try:
            if key == keyboard.Key.right and self.current_suggestion:
                self.execute_replace()
                return

            self.sig_stop_timer.emit()

            if hasattr(key, 'char') and key.char:
                self.buffer += key.char
                print(f"📝 Buffer: {self.buffer}")
                self.current_suggestion = None
                self.sig_hide_overlay.emit()
            elif key == keyboard.Key.backspace:
                self.buffer = self.buffer[:-1]
                self.current_suggestion = None
                self.sig_hide_overlay.emit()
            elif key in [keyboard.Key.space, keyboard.Key.enter]:
                self.buffer = ""
                self.current_suggestion = None
                self.sig_hide_overlay.emit()
                return
            else:
                return

            # 纠错
            if len(self.buffer) >= 2:
                try:
                    local_res = None

                    # 1. 绝对优先：查你亲手存的习惯
                    res_habit = self.db.cursor.execute(
                        "SELECT corrected_text FROM habits WHERE raw_text=?",
                        (self.buffer.lower(),)
                    ).fetchone()
                    if res_habit:
                        local_res = res_habit[0]

                    # 2. 第二优先级：查 6 万大词库的【精准匹配】(比如打全了 formmat)
                    if not local_res:
                        res_exact = self.db.cursor.execute(
                            "SELECT [right] FROM codespell_dict WHERE wrong=?",
                            (self.buffer.lower(),)
                        ).fetchone()
                        if res_exact:
                            local_res = res_exact[0]

                    # 3. ⭐️ 新增的终极防御：查大词库的【前缀补全】(比如只打了 formatt)
                    # 这样你打一半的英文就不会去烦 AI 了！
                    if not local_res:
                        res_prefix = self.db.cursor.execute(
                            "SELECT [right] FROM codespell_dict WHERE wrong LIKE ? LIMIT 1",
                            (self.buffer.lower() + "%",)
                        ).fetchone()
                        if res_prefix:
                            local_res = res_prefix[0]

                    # 4. 决策：到底用本地还是调 AI？
                    if local_res:
                        print(f"📦 本地库拦截成功: {self.buffer} -> {local_res}")
                        self.current_suggestion = local_res
                        x, y = pyautogui.position()
                        self.sig_show_overlay.emit(local_res, int(x), int(y))
                        self.sig_stop_timer.emit()  # 停止 AI 计时，省钱！
                    else:
                        self.sig_start_timer.emit()  # 本地彻底没招了，呼叫 AI

                except sqlite3.OperationalError as e:
                    print(f"❌ 数据库表丢失: {e} (兄弟，你可能没运行 import_expert.py)")
                    self.sig_start_timer.emit()  # 数据库挂了就让 AI 顶上
                except Exception as e:
                    print(f"❌ 发生未知逻辑错误: {e}")
        except Exception as e:
            print(f"❌ 键盘监听异常: {e}")

    def execute_replace(self):
        print(f"🚀 执行替换: {self.buffer} -> {self.current_suggestion}")
        for _ in range(len(self.buffer)):
            self.ctrl.press(keyboard.Key.backspace)
            self.ctrl.release(keyboard.Key.backspace)
            time.sleep(0.01)
        self.ctrl.type(self.current_suggestion)
        self.db.save_habit(self.buffer, self.current_suggestion)
        self.buffer = ""
        self.current_suggestion = None
        self.sig_hide_overlay.emit()

    def run(self):
        self.listener.start()
        sys.exit(self.app.exec())

if __name__ == "__main__":
    CopilotApp().run()
