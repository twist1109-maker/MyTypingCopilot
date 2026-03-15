# 🚀 MyTyping Copilot (AI 驱动的智能输入助手)

这是一个为提升中英混输效率而开发的轻量级桌面辅助工具。它通过结合本地高性能索引与云端大语言模型的语义能力，实现了流畅、智能的输入补全体验。

[![GitHub Stars](https://img.shields.io/github/stars/twist1109-maker/MyTypingCopilot?style=flat-square)](https://github.com/twist1109-maker/MyTypingCopilot/stargazers)
[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue?style=flat-square)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

## 🌟 核心亮点 (Key Features)

* **⚡ 毫秒级极速响应**：核心算法基于 SQLite3 构建 B-Tree 索引，对 6 万条核心词汇实现 <5ms 的本地检索，确保打字无感延迟。
* **🧠 智能语义联想**：自动识别输入场景，当本地词库未命中时，异步调用 DeepSeek-V3 API，提供精准的整句补全与语义预测。
* **🛠️ 工程化架构设计**：
    * **异步并发处理**：采用 QThread 将 GUI 线程与网络请求彻底隔离，彻底解决 API 阻塞导致的界面卡顿问题。
    * **系统级交互**：基于键盘钩子 (Keyboard Hook) 技术，实现非侵入式的全局浮窗提醒，兼容各种文本编辑器。
* **🔒 安全性设计**：项目不硬编码任何敏感信息，API Key 需通过环境变量配置，符合生产级开发规范。

## 🛠️ 技术栈 (Tech Stack)

* **Language**: Python
* **GUI Framework**: PyQt6
* **Database**: SQLite3
* **AI Engine**: DeepSeek-V3 API
* **System Hook**: Pynput
该项目是我在大二期间为了解决实际输入痛点而进行的完整工程实践。通过这个项目，我不仅深化了对 Python 语言的理解，更在 数据库设计优化、多线程并发编程 以及 大模型接口工程化落地 等核心领域积累了宝贵的实战经验。
