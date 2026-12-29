
import math
import os
import random
import struct
import wave
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget

Window.clearcolor = (0.36, 0.62, 0.96, 1)

class SoundBank:
    def __init__(self, cache_dir):
        self.sounds = {}
        try:
            os.makedirs(cache_dir, exist_ok=True)
            for kind, dur in (("jump", 0.14), ("hit", 0.12), ("coin", 0.11), ("hurt", 0.22), ("win", 0.35)):
                path = os.path.join(cache_dir, f"{kind}.wav")
                self._gen_wav(path, dur, kind)
                s = SoundLoader.load(path)
                if s:
                    s.volume = 0.65
                    self.sounds[kind] = s
        except Exception:
            pass

    def _gen_wav(self, path, duration, kind):
        if os.path.exists(path):
            return
        sr = 16000
        n = int(sr * duration)
        frames = bytearray()
        for i in range(n):
            t = i / sr
            env = max(0.0, 1.0 - (t / duration))
            noise = random.uniform(-1.0, 1.0)
            if kind == "jump":
                freq = 220 + 360 * (t / duration)
                val = math.sin(2 * math.pi * freq * t) * env * 0.6
            elif kind == "hit":
                val = (noise * 0.7 + math.sin(2 * math.pi * 150 * t) * 0.4) * (env ** 1.5)
            elif kind == "coin":
                freq = 780 if t < duration * 0.45 else 1040
                val = math.sin(2 * math.pi * freq * t) * env * 0.55
            elif kind == "hurt":
                freq = 190 * (1.0 - 0.5 * (t / duration))
                val = (math.sin(2 * math.pi * freq * t) * 0.6 + noise * 0.4) * env
            else:
                freq = 440 + 440 * (t / duration)
                val = math.sin(2 * math.pi * freq * t) * env * 0.6
            sample = max(-32767, min(32767, int(val * 26000)))
            frames.extend(struct.pack("<h", sample))
        with wave.open(path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(bytes(frames))

    def play(self, key):
        s = self.sounds.get(key)
        if s:
            try:
                if s.state == "play":
                    s.stop()
                s.play()
            except Exception:
                pass

class Enemy:
    def __init__(self, kind, x, y, min_x, max_x):
        self.kind = kind  # "guard", "archer", "tugarin"
        self.x = x
        self.y = y
        self.min_x = min_x
        self.max_x = max_x
        self.dir = -1
        self.cd = random.uniform(0.8, 1.8)
        self.hurt_timer = 0.0
        if kind == "tugarin":
            self.w = dp(38)
            self.h = dp(52)
            self.hp = 180
            self.max_hp = 180
            self.speed = dp(55)
        elif kind == "archer":
            self.w = dp(24)
            self.h = dp(38)
            self.hp = 40
            self.max_hp = 40
            self.speed = dp(30)
        else:
            self.w = dp(24)
            self.h = dp(38)
            self.hp = 50
            self.max_hp = 50
            self.speed = dp(52)
            
class AleshaWorld(Widget):
    def __init__(self, hud_callback, sound_bank, **kwargs):
        super().__init__(**kwargs)
        self.hud_callback = hud_callback
        self.sfx = sound_bank
        self.level_idx = 0
        self.score = 0
        self.lives = 3
        self.hp = 100
        self.max_hp = 100

        self.px = dp(60)
        self.py = dp(120)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.on_ground = False
        self.attack_timer = 0.0
        self.invuln_timer = 0.0
        self.walk_phase = 0.0

        self.move_left = False
        self.move_right = False

        self.cam_x = 0.0
        self.level_width = dp(2200)
        self.platforms = []
        self.slopes = []
        self.trees = []
        self.signs = []
        self.clouds = []
        self.items = []
        self.enemies = []
        self.arrows = []
        self.julius_pos = (dp(340), dp(100))
        self.game_over = None
        self.initialized = False

        self.bind(size=self.on_resize)
        Clock.schedule_interval(self.update, 1.0 / 30.0)

    def on_resize(self, *_):
        if not self.initialized and self.width > 100 and self.height > 100:
            self.load_level(0)

    def restart_game(self):
        self.score = 0
        self.lives = 3
        self.load_level(0)

    def load_level(self, idx):
        self.initialized = True
        self.level_idx = idx % 2
        self.hp = self.max_hp
        self.game_over = None
        self.vx = 0.0
        self.vy = 0.0
        self.attack_timer = 0.0
        self.invuln_timer = 0.0
        self.arrows.clear()

        ground_y = dp(76)
        self.px = dp(60)
        self.py = ground_y
        self.cam_x = 0.0

        self.clouds = [[dp(120 + i * 260), self.height * random.uniform(0.65, 0.88), dp(42)] for i in range(10)]

        if self.level_idx == 0:
            self.level_width = dp(2200)
            self.platforms = [
                (0, 0, dp(680), ground_y, False),
                (dp(740), 0, dp(520), ground_y, False),
                (dp(1320), 0, dp(880), ground_y, False),
                (dp(220), dp(155), dp(150), dp(22), True),
                (dp(440), dp(225), dp(140), dp(22), True),
                (dp(670), dp(130), dp(90), dp(16), True),
                (dp(860), dp(170), dp(165), dp(22), True),
                (dp(1120), dp(235), dp(150), dp(22), True),
                (dp(1460), dp(165), dp(170), dp(22), True),
                (dp(1700), dp(230), dp(150), dp(22), True),
            ]
            self.trees = [
                (dp(160), ground_y, dp(95)),
                (dp(530), ground_y, dp(110)),
                (dp(930), dp(192), dp(85)),
                (dp(1540), ground_y, dp(115)),
                (dp(1980), ground_y, dp(105)),
            ]
            self.signs = [(dp(110), ground_y), (dp(1400), ground_y)]
            self.julius_pos = (dp(380), ground_y)
            self.items = [
                ["coin", dp(250), dp(190)], ["coin", dp(295), dp(190)], ["coin", dp(340), dp(190)],
                ["apple", dp(495), dp(260)],
                ["coin", dp(705), dp(165)],
                ["coin", dp(900), dp(205)], ["coin", dp(950), dp(205)],
                ["apple", dp(1185), dp(270)],
                ["coin", dp(1510), dp(200)], ["coin", dp(1560), dp(200)],
                ["cup", dp(1765), dp(268)],
            ]
            self.enemies = [
                Enemy("guard", dp(480), ground_y, dp(360), dp(630)),
                Enemy("archer", dp(490), dp(247), dp(445), dp(565)),
                Enemy("guard", dp(980), ground_y, dp(760), dp(1220)),
                Enemy("archer", dp(1180), dp(257), dp(1125), dp(1255)),
                Enemy("guard", dp(1580), ground_y, dp(1360), dp(1780)),
                Enemy("tugarin", dp(2040), ground_y, dp(1860), dp(2140)),
            ]
        else:
            self.level_width = dp(2500)
            self.platforms = [
                (0, 0, dp(520), ground_y, False),
                (dp(590), 0, dp(480), ground_y, False),
                (dp(1140), 0, dp(540), ground_y, False),
                (dp(1750), 0, dp(750), ground_y, False),
                (dp(190), dp(155), dp(140), dp(22), True),
                (dp(400), dp(220), dp(140), dp(22), True),
                (dp(680), dp(165), dp(155), dp(22), True),
                (dp(920), dp(235), dp(145), dp(22), True),
                (dp(1240), dp(165), dp(160), dp(22), True),
                (dp(1500), dp(230), dp(150), dp(22), True),
                (dp(1860), dp(175), dp(160), dp(22), True),
            ]
            self.trees = [
                (dp(140), ground_y, dp(105)),
                (dp(740), dp(187), dp(90)),
                (dp(1310), ground_y, dp(115)),
                (dp(2100), ground_y, dp(110)),
            ]
            self.signs = [(dp(95), ground_y), (dp(1200), ground_y)]
            self.julius_pos = (dp(1220), ground_y)
            self.items = [
                ["coin", dp(225), dp(190)], ["coin", dp(275), dp(190)],
                ["apple", dp(455), dp(255)],
                ["coin", dp(730), dp(200)], ["coin", dp(780), dp(200)],
                ["cup", dp(985), dp(270)],
                ["apple", dp(1310), dp(200)],
                ["coin", dp(1550), dp(265)], ["coin", dp(1600), dp(265)],
                ["apple", dp(1930), dp(210)],
            ]
            self.enemies = [
                Enemy("guard", dp(390), ground_y, dp(240), dp(490)),
                Enemy("archer", dp(450), dp(242), dp(405), dp(525)),
                Enemy("guard", dp(850), ground_y, dp(610), dp(1040)),
                Enemy("archer", dp(970), dp(257), dp(925), dp(1050)),
                Enemy("guard", dp(1450), ground_y, dp(1180), dp(1640)),
                Enemy("archer", dp(1550), dp(252), dp(1505), dp(1635)),
                Enemy("tugarin", dp(2320), ground_y, dp(2080), dp(2440)),
            ]
            
    def jump(self):
        if self.game_over:
            self.load_level(self.level_idx + 1) if "ПОБЕДА" in self.game_over else self.restart_game()
            return
        if self.on_ground:
            self.vy = dp(430)
            self.on_ground = False
            self.sfx.play("jump")

    def attack(self):
        if self.game_over:
            self.load_level(self.level_idx + 1) if "ПОБЕДА" in self.game_over else self.restart_game()
            return
        if self.attack_timer > 0:
            return
        self.attack_timer = 0.28
        self.sfx.play("hit")
        hit_x = self.px + self.facing * dp(32)
        hit_y = self.py + dp(20)
        for en in list(self.enemies):
            if abs((en.x + en.w * 0.5) - hit_x) < dp(38) and abs((en.y + en.h * 0.5) - hit_y) < dp(36):
                en.hp -= 25
                en.hurt_timer = 0.18
                en.x += self.facing * dp(12)
                if en.hp <= 0:
                    self.score += 150 if en.kind == "tugarin" else 30
                    self.enemies.remove(en)
                    if en.kind == "tugarin":
                        self.sfx.play("win")
                        self.game_over = "ПОБЕДА! Тугарин Змей повержен!"

    def hurt_player(self, dmg):
        if self.invuln_timer > 0 or self.game_over:
            return
        self.hp -= dmg
        self.invuln_timer = 1.0
        self.sfx.play("hurt")
        if self.hp <= 0:
            self.lives -= 1
            if self.lives > 0:
                self.hp = self.max_hp
                self.px = max(dp(40), self.px - dp(80))
                self.py = dp(240)
                self.vy = 0
            else:
                self.hp = 0
                self.game_over = "ПОРАЖЕНИЕ! Нажмите УДАР для рестарта"

    def update(self, dt):
        if not self.initialized:
            return
        if self.game_over:
            self.draw_scene()
            return

        if self.attack_timer > 0:
            self.attack_timer = max(0.0, self.attack_timer - dt)
        if self.invuln_timer > 0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)

        for cl in self.clouds:
            cl[0] -= dp(12) * dt
            if cl[0] < -dp(90):
                cl[0] = self.level_width + dp(60)

        speed = dp(175)
        self.vx = 0.0
        if self.move_left:
            self.vx = -speed
            self.facing = -1
        if self.move_right:
            self.vx = speed
            self.facing = 1

        if self.vx != 0 and self.on_ground:
            self.walk_phase = (self.walk_phase + dt * 14.0) % (2 * math.pi)
        else:
            self.walk_phase = 0.0

        self.px = max(dp(12), min(self.level_width - dp(32), self.px + self.vx * dt))
        prev_y = self.py
        self.vy -= dp(980) * dt
        self.py += self.vy * dt
        self.on_ground = False

        pw = dp(22)
        if self.vy <= 0:
            for plat_x, plat_y, plat_w, plat_h, _ in self.platforms:
                top_y = plat_y + plat_h
                if self.px + pw > plat_x + dp(4) and self.px < plat_x + plat_w - dp(4):
                    if prev_y >= top_y - dp(6) and self.py <= top_y:
                        self.py = top_y
                        self.vy = 0.0
                        self.on_ground = True
                        break

        if self.py < -dp(40):
            self.hurt_player(100)

        # Камера плавно следит за Алёшей
        target_cam = self.px - self.width * 0.38
        self.cam_x = max(0.0, min(max(0.0, self.level_width - self.width), target_cam))

        # Сбор монет, яблок и кубков
        for it in list(self.items):
            kind, ix, iy = it
            if abs((self.px + dp(11)) - ix) < dp(24) and abs((self.py + dp(22)) - iy) < dp(28):
                self.sfx.play("coin")
                if kind == "coin":
                    self.score += 10
                elif kind == "apple":
                    self.hp = min(self.max_hp, self.hp + 35)
                    self.score += 15
                elif kind == "cup":
                    self.score += 100
                self.items.remove(it)

        # Движение врагов и стрельба лучников
        for en in list(self.enemies):
            if en.hurt_timer > 0:
                en.hurt_timer = max(0.0, en.hurt_timer - dt)
            en.x += en.dir * en.speed * dt
            if en.x <= en.min_x:
                en.x = en.min_x
                en.dir = 1
            elif en.x + en.w >= en.max_x:
                en.x = en.max_x - en.w
                en.dir = -1

            if en.kind == "archer":
                en.cd -= dt
                if en.cd <= 0 and abs(en.x - self.px) < dp(280):
                    en.cd = 2.2
                    adir = -1 if self.px < en.x else 1
                    en.dir = adir
                    self.arrows.append([en.x + en.w * 0.5, en.y + dp(22), adir * dp(240), 3.0])

            if abs((en.x + en.w * 0.5) - (self.px + dp(11))) < dp(22) and abs((en.y + en.h * 0.5) - (self.py + dp(20))) < dp(28):
                self.hurt_player(22 if en.kind == "tugarin" else 14)

        for ar in list(self.arrows):
            ar[0] += ar[2] * dt
            ar[3] -= dt
            if abs(ar[0] - (self.px + dp(11))) < dp(16) and abs(ar[1] - (self.py + dp(20))) < dp(24):
                self.hurt_player(15)
                self.arrows.remove(ar)
            elif ar[3] <= 0:
                self.arrows.remove(ar)

        self.draw_scene()
        if self.hud_callback:
            self.hud_callback()
          
    def draw_scene(self):
        self.canvas.clear()
        ox = -self.cam_x
        with self.canvas:
            # Сказочное голубое небо и облака
            Color(0.38, 0.65, 0.98, 1)
            Rectangle(pos=self.pos, size=self.size)

            for cx, cy, cr in self.clouds:
                sx = cx + ox * 0.45
                if -dp(120) < sx < self.width + dp(120):
                    Color(1, 1, 1, 0.85)
                    Ellipse(pos=(sx, cy), size=(cr * 1.6, cr * 0.85))
                    Ellipse(pos=(sx + cr * 0.7, cy + cr * 0.2), size=(cr * 1.4, cr * 0.9))
                    Ellipse(pos=(sx + cr * 1.3, cy), size=(cr * 1.3, cr * 0.75))

            # Далёкие синие холмы и ёлочки на горизонте
            Color(0.24, 0.52, 0.44, 0.65)
            for hx in range(0, int(self.level_width), int(dp(260))):
                sx = hx + ox * 0.6
                Ellipse(pos=(sx, dp(60)), size=(dp(290), dp(110)))

            # Берёзы с белыми стволами, чёрными полосками и золотой листвой
            for tx, ty, th in self.trees:
                sx = tx + ox
                if -dp(120) < sx < self.width + dp(120):
                    Color(0.95, 0.94, 0.90, 1)
                    Rectangle(pos=(sx - dp(6), ty), size=(dp(12), th))
                    Color(0.15, 0.14, 0.14, 0.85)
                    for step_y in range(int(dp(10)), int(th - dp(15)), int(dp(14))):
                        Line(points=[sx - dp(5), ty + step_y, sx + dp(2), ty + step_y + dp(2)], width=1.5)
                    # Золотая крона
                    cy_tr = ty + th
                    Color(0.82, 0.54, 0.08, 1)
                    Ellipse(pos=(sx - dp(38), cy_tr - dp(32)), size=(dp(76), dp(68)))
                    Color(0.96, 0.72, 0.12, 0.95)
                    Ellipse(pos=(sx - dp(30), cy_tr - dp(22)), size=(dp(60), dp(54)))
                    Color(0.85, 0.18, 0.14, 1)
                    Ellipse(pos=(sx - dp(14), cy_tr - dp(6)), size=(dp(7), dp(7)))
                    Ellipse(pos=(sx + dp(12), cy_tr + dp(8)), size=(dp(7), dp(7)))

            # Земля и парящие островки с травой
            for px, py, pw, ph, is_float in self.platforms:
                sx = px + ox
                if sx + pw < -dp(40) or sx > self.width + dp(40):
                    continue
                Color(0.56, 0.34, 0.16, 1)
                Rectangle(pos=(sx, py), size=(pw, ph))
                Color(0.38, 0.21, 0.09, 1)
                Line(rectangle=(sx, py, pw, ph), width=1.4)
                # Зелёная трава сверху
                Color(0.24, 0.72, 0.22, 1)
                Rectangle(pos=(sx, py + ph - dp(7)), size=(pw, dp(7)))
                Color(0.42, 0.88, 0.32, 1)
                Line(points=[sx, py + ph, sx + pw, py + ph], width=1.6)

            # Деревянные указатели
            for sg_x, sg_y in self.signs:
                sx = sg_x + ox
                Color(0.45, 0.26, 0.12, 1)
                Rectangle(pos=(sx - dp(2), sg_y), size=(dp(4), dp(24)))
                Rectangle(pos=(sx - dp(10), sg_y + dp(14)), size=(dp(24), dp(9)))

            # Конь Юлий (напарник на уровне)
            jx = self.julius_pos[0] + ox
            jy = self.julius_pos[1]
            if -dp(80) < jx < self.width + dp(80):
                Color(0.58, 0.34, 0.16, 1)
                Rectangle(pos=(jx, jy), size=(dp(5), dp(16)))
                Rectangle(pos=(jx + dp(16), jy), size=(dp(5), dp(16)))
                Rectangle(pos=(jx, jy + dp(14)), size=(dp(24), dp(13)))
                Rectangle(pos=(jx + dp(17), jy + dp(24)), size=(dp(9), dp(18)))
                Ellipse(pos=(jx + dp(16), jy + dp(36)), size=(dp(16), dp(11)))
                Color(0.95, 0.95, 0.95, 1)
                Ellipse(pos=(jx + dp(23), jy + dp(40)), size=(dp(5), dp(5)))

            # Монеты, яблоки, кубки
            for kind, ix, iy in self.items:
                sx = ix + ox
                if -dp(40) < sx < self.width + dp(40):
                    if kind == "coin":
                        Color(1.0, 0.85, 0.12, 1)
                        Ellipse(pos=(sx - dp(7), iy - dp(7)), size=(dp(14), dp(14)))
                        Color(0.75, 0.52, 0.05, 1)
                        Line(circle=(sx, iy, dp(7)), width=1.3)
                    elif kind == "apple":
                        Color(0.90, 0.16, 0.14, 1)
                        Ellipse(pos=(sx - dp(8), iy - dp(8)), size=(dp(16), dp(16)))
                        Color(0.20, 0.75, 0.20, 1)
                        Ellipse(pos=(sx, iy + dp(6)), size=(dp(7), dp(4)))
                    else:
                        Color(1.0, 0.82, 0.15, 1)
                        Rectangle(pos=(sx - dp(6), iy - dp(8)), size=(dp(12), dp(16)))

            # Враги и Тугарин Змей
            for en in self.enemies:
                sx = en.x + ox
                if -dp(80) < sx < self.width + dp(80):
                    if en.kind == "tugarin":
                        Color(0.28, 0.24, 0.26, 1) if en.hurt_timer <= 0 else Color(1, 0.3, 0.3, 1)
                        Rectangle(pos=(sx, en.y), size=(en.w, en.h * 0.72))
                        Color(0.88, 0.66, 0.50, 1)
                        Ellipse(pos=(sx + dp(6), en.y + en.h * 0.68), size=(dp(24), dp(22)))
                        Color(0.85, 0.18, 0.18, 1)
                        Rectangle(pos=(sx + dp(8), en.y + en.h * 0.88), size=(dp(20), dp(7)))
                    else:
                        Color(0.55, 0.16, 0.22, 1) if en.hurt_timer <= 0 else Color(1, 0.4, 0.4, 1)
                        Rectangle(pos=(sx + dp(3), en.y + dp(8)), size=(dp(18), dp(20)))
                        Color(0.18, 0.18, 0.22, 1)
                        Rectangle(pos=(sx + dp(4), en.y), size=(dp(6), dp(9)))
                        Rectangle(pos=(sx + dp(13), en.y), size=(dp(6), dp(9)))
                        Color(0.92, 0.72, 0.56, 1)
                        Ellipse(pos=(sx + dp(5), en.y + dp(27)), size=(dp(14), dp(14)))
                        Color(0.85, 0.18, 0.18, 1)
                        Rectangle(pos=(sx + dp(5), en.y + dp(36)), size=(dp(14), dp(5)))
                        if en.kind == "guard":
                            Color(0.85, 0.88, 0.92, 1)
                            Line(points=[sx + dp(12), en.y + dp(18), sx + dp(12) + en.dir * dp(18), en.y + dp(26)], width=2.2)

                    # Полоска HP врага
                    bw = en.w
                    ratio = max(0.0, en.hp / en.max_hp)
                    Color(0.1, 0.1, 0.1, 0.8)
                    Rectangle(pos=(sx, en.y + en.h + dp(6)), size=(bw, dp(4)))
                    Color(0.95, 0.22, 0.20, 1)
                    Rectangle(pos=(sx, en.y + en.h + dp(6)), size=(bw * ratio, dp(4)))

            # Стрелы
            for ax, ay, adir, _ in self.arrows:
                sx = ax + ox
                Color(0.35, 0.20, 0.08, 1)
                Line(points=[sx - dp(8), ay, sx + dp(8), ay], width=1.8)

            # Алёша Попович (белая рубаха, красный пояс, красные сапоги, русые волосы)
            if int(self.invuln_timer * 14) % 2 == 0:
                ax = self.px + ox
                ay = self.py
                leg_off = math.sin(self.walk_phase) * dp(4)
                # Красные сапоги
                Color(0.86, 0.16, 0.14, 1)
                Rectangle(pos=(ax + dp(3), ay + max(0, leg_off)), size=(dp(7), dp(11)))
                Rectangle(pos=(ax + dp(12), ay + max(0, -leg_off)), size=(dp(7), dp(11)))
                # Белая рубаха
                Color(0.96, 0.96, 0.94, 1)
                Rectangle(pos=(ax + dp(2), ay + dp(10)), size=(dp(18), dp(20)))
                # Красный кушак
                Color(0.88, 0.16, 0.14, 1)
                Rectangle(pos=(ax + dp(2), ay + dp(11)), size=(dp(18), dp(4)))
                # Голова и русые волосы
                Color(0.95, 0.76, 0.58, 1)
                Ellipse(pos=(ax + dp(4), ay + dp(29)), size=(dp(14), dp(14)))
                Color(0.94, 0.78, 0.22, 1)
                Ellipse(pos=(ax + dp(3), ay + dp(37)), size=(dp(16), dp(8)))
                # Удар богатырским кулаком / дубиной
                if self.attack_timer > 0:
                    Color(0.98, 0.88, 0.35, 0.92)
                    punch_x = ax + dp(11) + self.facing * dp(22)
                    Ellipse(pos=(punch_x - dp(10), ay + dp(14)), size=(dp(20), dp(16)))

            # Верхняя панель в стиле игры: портрет Алёши, HP, жизни x3
            Color(0.18, 0.13, 0.08, 0.85)
            Rectangle(pos=(self.x + dp(8), self.top - dp(44)), size=(dp(34), dp(36)))
            Color(0.95, 0.76, 0.58, 1)
            Ellipse(pos=(self.x + dp(14), self.top - dp(36)), size=(dp(22), dp(22)))
            Color(0.94, 0.78, 0.22, 1)
            Ellipse(pos=(self.x + dp(13), self.top - dp(22)), size=(dp(24), dp(10)))

            Color(0.15, 0.15, 0.15, 0.9)
            Rectangle(pos=(self.x + dp(48), self.top - dp(22)), size=(dp(92), dp(10)))
            Color(0.92, 0.20, 0.18, 1)
            Rectangle(pos=(self.x + dp(48), self.top - dp(22)), size=(dp(92) * max(0.0, self.hp / self.max_hp), dp(10)))

class AleshaApp(App):
    def build(self):
        self.title = "Alesha Popovich"
        self.sfx = SoundBank(os.path.join(self.user_data_dir, "sfx_alesha"))

        root = BoxLayout(orientation="vertical", padding=(0, dp(32), 0, dp(48)))

        top_bar = BoxLayout(size_hint_y=None, height=dp(42), padding=(dp(8), dp(2)), spacing=dp(6))
        self.hud_lbl = Label(text="Жизни x3 | Очки: 0", font_size=sp(13), bold=True, color=(1.0, 0.92, 0.25, 1), halign="right", valign="middle")
        self.hud_lbl.bind(size=self.hud_lbl.setter("text_size"))

        lvl_btn = Button(text="Уровень", size_hint_x=None, width=dp(72), font_size=sp(11))
        lvl_btn.bind(on_release=lambda *_: self.world.load_level(self.world.level_idx + 1))
        rst_btn = Button(text="Заново", size_hint_x=None, width=dp(66), font_size=sp(11))
        rst_btn.bind(on_release=lambda *_: self.world.restart_game())

        top_bar.add_widget(self.hud_lbl)
        top_bar.add_widget(lvl_btn)
        top_bar.add_widget(rst_btn)
        root.add_widget(top_bar)

        self.world = AleshaWorld(hud_callback=self.refresh_hud, sound_bank=self.sfx)
        root.add_widget(self.world)

        controls = BoxLayout(size_hint_y=None, height=dp(68), padding=dp(4), spacing=dp(6))
        btn_left = Button(text="< ВЛЕВО", font_size=sp(14), bold=True)
        btn_left.bind(on_press=lambda *_: setattr(self.world, "move_left", True))
        btn_left.bind(on_release=lambda *_: setattr(self.world, "move_left", False))

        btn_right = Button(text="ВПРАВО >", font_size=sp(14), bold=True)
        btn_right.bind(on_press=lambda *_: setattr(self.world, "move_right", True))
        btn_right.bind(on_release=lambda *_: setattr(self.world, "move_right", False))

        btn_jump = Button(text="ПРЫЖОК", font_size=sp(14), bold=True, background_color=(0.25, 0.75, 0.35, 1))
        btn_jump.bind(on_press=lambda *_: self.world.jump())

        btn_hit = Button(text="УДАР", font_size=sp(14), bold=True, background_color=(0.90, 0.30, 0.22, 1))
        btn_hit.bind(on_press=lambda *_: self.world.attack())

        controls.add_widget(btn_left)
        controls.add_widget(btn_right)
        controls.add_widget(btn_jump)
        controls.add_widget(btn_hit)
        root.add_widget(controls)

        return root

    def refresh_hud(self):
        if self.world.game_over:
            self.hud_lbl.text = self.world.game_over
        else:
            self.hud_lbl.text = f"x{self.world.lives} | Ур.{self.world.level_idx + 1} | Очки: {self.world.score}"

if __name__ == "__main__":
    AleshaApp().run()
    
