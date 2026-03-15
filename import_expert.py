import sqlite3
import os

def run_import():
    # 1. 确认文件在不在
    txt_file = "dictionary.txt"
    db_file = "copilot_data.db"
    
    if not os.path.exists(txt_file):
        print(f"❌ 错误：没找到 {txt_file}！请先从 GitHub 下载并放到这里。")
        return

    # 2. 连接数据库（如果没有会自动创建）
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    # 3. 创建专门存这 6 万条规则的表
    print("🛠️ 正在初始化数据库表...")
    cursor.execute("DROP TABLE IF EXISTS codespell_dict")
    cursor.execute("CREATE TABLE codespell_dict (wrong TEXT PRIMARY KEY, [right] TEXT)")

    # 4. 读取并解析 TXT
    print("📖 正在读取 6 万条纠错规则...")
    data_list = []
    with open(txt_file, "r", encoding="utf-8") as f:
        for line in f:
            if "->" in line:
                parts = line.strip().split("->")
                if len(parts) == 2:
                    wrong = parts[0].strip().lower()
                    # 有的词有多个纠正项，比如 a->b,c，我们只取第一个 b
                    right = parts[1].strip().split(",")[0].lower()
                    data_list.append((wrong, right))

    # 5. 批量写入（这比一条条写快 100 倍）
    print(f"🚀 正在往数据库里塞数据 (共 {len(data_list)} 条)...")
    cursor.executemany("INSERT OR IGNORE INTO codespell_dict VALUES (?, ?)", data_list)
    
    # 6. 【核心】建立索引，不然查起来会卡
    cursor.execute("CREATE INDEX idx_wrong ON codespell_dict(wrong)")
    
    conn.commit()
    conn.close()
    print("✅ 搞定！现在你的 copilot_data.db 已经升级为“满血版”了。")

if __name__ == "__main__":
    run_import()