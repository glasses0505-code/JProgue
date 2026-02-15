#!/usr/bin/env python3
"""
神道ローグ (Shinto Rogue) - 日本神話ローグライクゲーム

黄泉の国から地上へ帰還せよ。
イザナギとなり、妖怪を倒し、神器を集め、黄泉比良坂を目指せ。

操作: w/a/s/d or 矢印キー で移動, q で終了
"""

import random
import sys
import os
import copy

# ─── 定数 ───────────────────────────────────────────────

MAP_WIDTH = 50
MAP_HEIGHT = 20
MAX_ROOMS = 8
MIN_ROOM_SIZE = 4
MAX_ROOM_SIZE = 9
MAX_FLOOR = 5

# タイル
WALL = "█"
FLOOR = "."
STAIRS = ">"
PLAYER = "@"
ENEMY = "鬼"
ITEM = "宝"

# ─── 色 (ANSI) ──────────────────────────────────────────

class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    DIM = "\033[2m"


# ─── データ定義 ──────────────────────────────────────────

ENEMY_TABLE = {
    1: [
        {"name": "餓鬼",     "hp": 8,  "atk": 3,  "def": 1, "exp": 5,  "symbol": "餓"},
        {"name": "小鬼",     "hp": 12, "atk": 4,  "def": 1, "exp": 8,  "symbol": "小"},
    ],
    2: [
        {"name": "河童",     "hp": 18, "atk": 6,  "def": 2, "exp": 12, "symbol": "河"},
        {"name": "天狗",     "hp": 22, "atk": 7,  "def": 3, "exp": 15, "symbol": "天"},
    ],
    3: [
        {"name": "鬼",       "hp": 30, "atk": 9,  "def": 4, "exp": 20, "symbol": "鬼"},
        {"name": "雪女",     "hp": 20, "atk": 12, "def": 2, "exp": 22, "symbol": "雪"},
    ],
    4: [
        {"name": "大蛇",     "hp": 40, "atk": 13, "def": 5, "exp": 30, "symbol": "蛇"},
        {"name": "酒呑童子", "hp": 50, "atk": 15, "def": 6, "exp": 40, "symbol": "酒"},
    ],
    5: [
        {"name": "黄泉醜女", "hp": 60, "atk": 18, "def": 7, "exp": 50, "symbol": "醜"},
        {"name": "イザナミ", "hp": 99, "atk": 22, "def": 10, "exp": 100, "symbol": "泉"},
    ],
}

ITEM_TABLE = [
    {"name": "草薙剣の欠片",   "type": "weapon",  "value": 3,  "desc": "攻撃力+3"},
    {"name": "八咫鏡の破片",   "type": "armor",   "value": 3,  "desc": "防御力+3"},
    {"name": "勾玉",           "type": "heal",    "value": 20, "desc": "HP20回復"},
    {"name": "天照の祝福",     "type": "heal",    "value": 50, "desc": "HP50回復"},
    {"name": "須佐之男の力",   "type": "weapon",  "value": 5,  "desc": "攻撃力+5"},
    {"name": "月読の加護",     "type": "armor",   "value": 5,  "desc": "防御力+5"},
    {"name": "神酒",           "type": "heal",    "value": 999,"desc": "HP全回復"},
]

LEVEL_TABLE = [0, 15, 40, 80, 140, 220, 330, 500, 750, 999999]


# ─── ユーティリティ ──────────────────────────────────────

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def get_key():
    """キー入力を取得（Unix/Windows対応）"""
    try:
        if os.name == "nt":
            import msvcrt
            ch = msvcrt.getch()
            if ch in (b'\x00', b'\xe0'):
                ch2 = msvcrt.getch()
                arrow_map = {b'H': 'w', b'P': 's', b'K': 'a', b'M': 'd'}
                return arrow_map.get(ch2, '')
            return ch.decode('utf-8', errors='ignore')
        else:
            import tty
            import termios
            fd = sys.stdin.fileno()
            old = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                ch = sys.stdin.read(1)
                if ch == '\x1b':
                    ch2 = sys.stdin.read(1)
                    if ch2 == '[':
                        ch3 = sys.stdin.read(1)
                        arrow_map = {'A': 'w', 'B': 's', 'D': 'a', 'C': 'd'}
                        return arrow_map.get(ch3, '')
                return ch
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
    except Exception:
        return input("> ").strip()


# ─── 部屋生成 ────────────────────────────────────────────

class Room:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def center(self):
        return self.x + self.w // 2, self.y + self.h // 2

    def intersects(self, other):
        return (self.x <= other.x + other.w and self.x + self.w >= other.x and
                self.y <= other.y + other.h and self.y + self.h >= other.y)


def generate_map():
    """ダンジョンマップを生成"""
    tiles = [[WALL for _ in range(MAP_WIDTH)] for _ in range(MAP_HEIGHT)]
    rooms = []

    for _ in range(MAX_ROOMS * 3):
        w = random.randint(MIN_ROOM_SIZE, MAX_ROOM_SIZE)
        h = random.randint(MIN_ROOM_SIZE, MAX_ROOM_SIZE - 2)
        x = random.randint(1, MAP_WIDTH - w - 1)
        y = random.randint(1, MAP_HEIGHT - h - 1)
        room = Room(x, y, w, h)

        if any(room.intersects(r) for r in rooms):
            continue

        # 部屋を掘る
        for ry in range(room.y, room.y + room.h):
            for rx in range(room.x, room.x + room.w):
                tiles[ry][rx] = FLOOR

        # 通路を掘る
        if rooms:
            cx, cy = room.center
            px, py = rooms[-1].center
            if random.random() < 0.5:
                _hcorridor(tiles, cx, px, cy)
                _vcorridor(tiles, cy, py, px)
            else:
                _vcorridor(tiles, cy, py, cx)
                _hcorridor(tiles, cx, px, py)

        rooms.append(room)
        if len(rooms) >= MAX_ROOMS:
            break

    if len(rooms) < 2:
        return generate_map()

    return tiles, rooms


def _hcorridor(tiles, x1, x2, y):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        if 0 <= y < MAP_HEIGHT and 0 <= x < MAP_WIDTH:
            tiles[y][x] = FLOOR


def _vcorridor(tiles, y1, y2, x):
    for y in range(min(y1, y2), max(y1, y2) + 1):
        if 0 <= y < MAP_HEIGHT and 0 <= x < MAP_WIDTH:
            tiles[y][x] = FLOOR


# ─── エンティティ ────────────────────────────────────────

class Player:
    def __init__(self):
        self.x = 0
        self.y = 0
        self.hp = 50
        self.max_hp = 50
        self.atk = 5
        self.base_def = 2
        self.defense = 2
        self.level = 1
        self.exp = 0
        self.floor = 1
        self.inventory = []
        self.weapon_bonus = 0
        self.armor_bonus = 0

    @property
    def total_atk(self):
        return self.atk + self.weapon_bonus

    @property
    def total_def(self):
        return self.base_def + self.armor_bonus

    def gain_exp(self, amount):
        self.exp += amount
        leveled = False
        while self.level < len(LEVEL_TABLE) and self.exp >= LEVEL_TABLE[self.level]:
            self.level += 1
            self.max_hp += 8
            self.hp = min(self.hp + 15, self.max_hp)
            self.atk += 2
            self.base_def += 1
            leveled = True
        return leveled


class Enemy:
    def __init__(self, template, x, y):
        self.name = template["name"]
        self.hp = template["hp"]
        self.max_hp = template["hp"]
        self.atk = template["atk"]
        self.defense = template["def"]
        self.exp = template["exp"]
        self.symbol = template["symbol"]
        self.x = x
        self.y = y


class Item:
    def __init__(self, template, x, y):
        self.name = template["name"]
        self.type = template["type"]
        self.value = template["value"]
        self.desc = template["desc"]
        self.x = x
        self.y = y


# ─── ゲーム本体 ──────────────────────────────────────────

class Game:
    def __init__(self):
        self.player = Player()
        self.enemies = []
        self.items = []
        self.tiles = []
        self.rooms = []
        self.messages = []
        self.turn = 0
        self.game_over = False
        self.victory = False
        self.stairs_x = 0
        self.stairs_y = 0
        self._generate_floor()

    def _generate_floor(self):
        self.tiles, self.rooms = generate_map()
        self.enemies = []
        self.items = []

        # プレイヤー配置
        start = self.rooms[0].center
        self.player.x, self.player.y = start

        # 階段配置
        end = self.rooms[-1].center
        self.stairs_x, self.stairs_y = end
        self.tiles[end[1]][end[0]] = STAIRS

        # 敵配置
        floor = min(self.player.floor, MAX_FLOOR)
        enemy_templates = ENEMY_TABLE[floor]
        num_enemies = random.randint(3, 5 + floor)
        for _ in range(num_enemies):
            room = random.choice(self.rooms[1:])
            ex = random.randint(room.x + 1, room.x + room.w - 2)
            ey = random.randint(room.y + 1, room.y + room.h - 2)
            if (ex, ey) != (self.player.x, self.player.y):
                tmpl = random.choice(enemy_templates)
                self.enemies.append(Enemy(tmpl, ex, ey))

        # アイテム配置
        num_items = random.randint(2, 4)
        for _ in range(num_items):
            room = random.choice(self.rooms)
            ix = random.randint(room.x + 1, room.x + room.w - 2)
            iy = random.randint(room.y + 1, room.y + room.h - 2)
            if (ix, iy) != (self.player.x, self.player.y):
                tmpl = random.choice(ITEM_TABLE)
                self.items.append(Item(tmpl, ix, iy))

    def add_message(self, msg):
        self.messages.append(msg)
        if len(self.messages) > 4:
            self.messages.pop(0)

    def render(self):
        clear_screen()
        p = self.player

        # タイトルバー
        print(f"{Color.YELLOW}{Color.BOLD}═══ 神道ローグ ～黄泉からの帰還～ ═══{Color.RESET}")
        print(f"{Color.CYAN}地下{p.floor}階{Color.RESET}  "
              f"ターン:{self.turn}  "
              f"{Color.RED}HP:{p.hp}/{p.max_hp}{Color.RESET}  "
              f"Lv:{p.level}  "
              f"攻:{p.total_atk}  "
              f"守:{p.total_def}  "
              f"EXP:{p.exp}")
        print(f"{Color.DIM}{'─' * MAP_WIDTH}{Color.RESET}")

        # マップ描画
        enemy_pos = {(e.x, e.y): e for e in self.enemies}
        item_pos = {(i.x, i.y): i for i in self.items}

        for y in range(MAP_HEIGHT):
            line = []
            for x in range(MAP_WIDTH):
                if x == p.x and y == p.y:
                    line.append(f"{Color.GREEN}{Color.BOLD}{PLAYER}{Color.RESET}")
                elif (x, y) in enemy_pos:
                    e = enemy_pos[(x, y)]
                    line.append(f"{Color.RED}{e.symbol}{Color.RESET}")
                elif (x, y) in item_pos:
                    line.append(f"{Color.YELLOW}{ITEM}{Color.RESET}")
                elif self.tiles[y][x] == STAIRS:
                    line.append(f"{Color.MAGENTA}{Color.BOLD}{STAIRS}{Color.RESET}")
                elif self.tiles[y][x] == WALL:
                    line.append(f"{Color.DIM}{WALL}{Color.RESET}")
                else:
                    line.append(f"{Color.DIM}{FLOOR}{Color.RESET}")
            print("".join(line))

        print(f"{Color.DIM}{'─' * MAP_WIDTH}{Color.RESET}")

        # メッセージ
        for msg in self.messages[-3:]:
            print(f"  {msg}")

        # 凡例
        print(f"\n{Color.DIM}[w/a/s/d:移動] [i:持ち物] [q:終了]  "
              f"{Color.GREEN}@:自分{Color.RESET} "
              f"{Color.RED}漢字:敵{Color.RESET} "
              f"{Color.YELLOW}宝:道具{Color.RESET} "
              f"{Color.MAGENTA}>:階段{Color.RESET}")

    def move_player(self, dx, dy):
        nx, ny = self.player.x + dx, self.player.y + dy
        if not (0 <= nx < MAP_WIDTH and 0 <= ny < MAP_HEIGHT):
            return
        if self.tiles[ny][nx] == WALL:
            return

        # 敵との戦闘
        for enemy in self.enemies:
            if enemy.x == nx and enemy.y == ny:
                self._combat(enemy)
                self.turn += 1
                self._enemy_turn()
                return

        self.player.x, self.player.y = nx, ny
        self.turn += 1

        # アイテム拾得
        for item in self.items[:]:
            if item.x == nx and item.y == ny:
                self._pickup_item(item)

        # 階段
        if nx == self.stairs_x and ny == self.stairs_y:
            if self.player.floor >= MAX_FLOOR:
                self.victory = True
                self.game_over = True
                return
            self.player.floor += 1
            self.add_message(f"{Color.MAGENTA}地下{self.player.floor}階へ降りた...{Color.RESET}")
            self._generate_floor()
            return

        self._enemy_turn()

    def _combat(self, enemy):
        # プレイヤー攻撃
        damage = max(1, self.player.total_atk - enemy.defense + random.randint(-2, 2))
        enemy.hp -= damage
        self.add_message(f"{Color.GREEN}➤ {enemy.name}に{damage}のダメージ！{Color.RESET}")

        if enemy.hp <= 0:
            self.enemies.remove(enemy)
            self.add_message(f"{Color.YELLOW}★ {enemy.name}を倒した！ (EXP+{enemy.exp}){Color.RESET}")
            if self.player.gain_exp(enemy.exp):
                self.add_message(f"{Color.CYAN}【レベルアップ！】Lv.{self.player.level} HP・攻撃・防御が上昇！{Color.RESET}")
            return

        # 敵の反撃
        self._enemy_attack(enemy)

    def _enemy_attack(self, enemy):
        damage = max(1, enemy.atk - self.player.total_def + random.randint(-1, 1))
        self.player.hp -= damage
        self.add_message(f"{Color.RED}✦ {enemy.name}から{damage}のダメージ！{Color.RESET}")

        if self.player.hp <= 0:
            self.player.hp = 0
            self.game_over = True
            self.add_message(f"{Color.RED}{Color.BOLD}あなたは黄泉の闇に飲まれた...{Color.RESET}")

    def _enemy_turn(self):
        for enemy in self.enemies:
            dx = 0
            dy = 0
            dist = abs(enemy.x - self.player.x) + abs(enemy.y - self.player.y)
            if dist > 8:
                continue

            # プレイヤーに向かって移動
            if random.random() < 0.6:
                if enemy.x < self.player.x:
                    dx = 1
                elif enemy.x > self.player.x:
                    dx = -1
                if enemy.y < self.player.y:
                    dy = 1
                elif enemy.y > self.player.y:
                    dy = -1

                # 斜め移動はランダムに軸を選ぶ
                if dx != 0 and dy != 0:
                    if random.random() < 0.5:
                        dx = 0
                    else:
                        dy = 0

                nx, ny = enemy.x + dx, enemy.y + dy

                # プレイヤーに隣接 → 攻撃
                if nx == self.player.x and ny == self.player.y:
                    self._enemy_attack(enemy)
                    continue

                # 移動可能か確認
                if (0 <= nx < MAP_WIDTH and 0 <= ny < MAP_HEIGHT
                        and self.tiles[ny][nx] != WALL
                        and not any(e.x == nx and e.y == ny for e in self.enemies)):
                    enemy.x, enemy.y = nx, ny

    def _pickup_item(self, item):
        self.items.remove(item)
        if item.type == "heal":
            healed = min(item.value, self.player.max_hp - self.player.hp)
            self.player.hp = min(self.player.hp + item.value, self.player.max_hp)
            self.add_message(f"{Color.GREEN}♦ {item.name}を使った！ HP+{healed}{Color.RESET}")
        elif item.type == "weapon":
            self.player.weapon_bonus += item.value
            self.player.inventory.append(item.name)
            self.add_message(f"{Color.YELLOW}♦ {item.name}を手に入れた！ {item.desc}{Color.RESET}")
        elif item.type == "armor":
            self.player.armor_bonus += item.value
            self.player.inventory.append(item.name)
            self.add_message(f"{Color.YELLOW}♦ {item.name}を手に入れた！ {item.desc}{Color.RESET}")

    def show_inventory(self):
        clear_screen()
        p = self.player
        print(f"{Color.YELLOW}{Color.BOLD}═══ 身の上 ═══{Color.RESET}")
        print(f"  名前: イザナギ")
        print(f"  Lv: {p.level}  EXP: {p.exp}")
        print(f"  HP: {p.hp}/{p.max_hp}")
        print(f"  攻撃力: {p.total_atk} (基礎:{p.atk} + 装備:{p.weapon_bonus})")
        print(f"  防御力: {p.total_def} (基礎:{p.base_def} + 装備:{p.armor_bonus})")
        print(f"  現在地: 地下{p.floor}階")
        print()
        print(f"{Color.YELLOW}{Color.BOLD}═══ 所持品 ═══{Color.RESET}")
        if p.inventory:
            for i, name in enumerate(p.inventory, 1):
                print(f"  {i}. {name}")
        else:
            print(f"  （何も持っていない）")
        print(f"\n{Color.DIM}何かキーを押して戻る...{Color.RESET}")
        get_key()

    def show_title(self):
        clear_screen()
        print(f"""{Color.YELLOW}{Color.BOLD}
    ╔══════════════════════════════════════╗
    ║                                      ║
    ║      神 道 ロ ー グ                  ║
    ║      ～ 黄泉からの帰還 ～            ║
    ║                                      ║
    ║   Shinto Rogue                       ║
    ║   - Return from Yomi -               ║
    ║                                      ║
    ╚══════════════════════════════════════╝{Color.RESET}

    {Color.CYAN}あなたはイザナギ。
    愛するイザナミを追い黄泉の国へ降りたが、
    その変わり果てた姿を見て逃げ出した。

    黄泉の軍勢が追ってくる。
    地下5階から地上を目指し、脱出せよ。{Color.RESET}

    {Color.DIM}─────────────────────────{Color.RESET}
    {Color.GREEN}@{Color.RESET} : あなた（イザナギ）
    {Color.RED}漢字{Color.RESET} : 妖怪・敵
    {Color.YELLOW}宝{Color.RESET} : 道具・神器
    {Color.MAGENTA}>{Color.RESET} : 次の階への階段

    操作: {Color.BOLD}w/a/s/d{Color.RESET} or 矢印キーで移動
          {Color.BOLD}i{Color.RESET} で持ち物確認
          {Color.BOLD}q{Color.RESET} で終了

    {Color.YELLOW}何かキーを押して始める...{Color.RESET}""")
        get_key()

    def show_game_over(self):
        clear_screen()
        p = self.player
        if self.victory:
            print(f"""{Color.YELLOW}{Color.BOLD}
    ╔══════════════════════════════════════╗
    ║                                      ║
    ║         黄 泉 比 良 坂 突 破 ！      ║
    ║                                      ║
    ║     あなたは地上へ帰還した！         ║
    ║                                      ║
    ╚══════════════════════════════════════╝{Color.RESET}

    {Color.CYAN}イザナギは黄泉の国から無事帰還し、
    禊を行い、三貴子を生んだ...

      天照大御神 ── 太陽の女神
      月読命 ──── 月の神
      須佐之男命 ── 嵐の神{Color.RESET}

    {Color.GREEN}最終レベル: {p.level}
    討伐ターン: {self.turn}
    獲得経験値: {p.exp}{Color.RESET}
""")
        else:
            print(f"""{Color.RED}{Color.BOLD}
    ╔══════════════════════════════════════╗
    ║                                      ║
    ║          黄 泉 に 堕 ち た ...       ║
    ║                                      ║
    ║    あなたは黄泉の闇に飲まれた       ║
    ║                                      ║
    ╚══════════════════════════════════════╝{Color.RESET}

    {Color.DIM}到達階: 地下{p.floor}階
    レベル: {p.level}
    ターン: {self.turn}{Color.RESET}
""")
        print(f"    {Color.DIM}何かキーを押して終了...{Color.RESET}")
        get_key()

    def run(self):
        self.show_title()
        self.add_message(f"{Color.CYAN}黄泉の国の入口に立っている...{Color.RESET}")

        while not self.game_over:
            self.render()
            key = get_key()

            if key == 'q':
                break
            elif key == 'i':
                self.show_inventory()
            elif key == 'w':
                self.move_player(0, -1)
            elif key == 's':
                self.move_player(0, 1)
            elif key == 'a':
                self.move_player(-1, 0)
            elif key == 'd':
                self.move_player(1, 0)

        if self.game_over:
            self.show_game_over()

        clear_screen()
        print(f"{Color.YELLOW}ご冥福をお祈りします... また挑戦してください！{Color.RESET}")


# ─── エントリーポイント ──────────────────────────────────

if __name__ == "__main__":
    try:
        game = Game()
        game.run()
    except KeyboardInterrupt:
        clear_screen()
        print("終了しました。")
