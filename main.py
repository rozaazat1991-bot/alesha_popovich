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
        self.kind = kind
        self.x = x
        self.y = y
        self.min_x = min_x
        self.max_x = max_x
        self.dir = -1
        self.cd = random.uniform(0.8, 1.8)
        self.hurt_timer = 0.0
        self.anim = random.uniform(0, 6.28)
        if kind == "tugarin":
            self.w = dp(42)
            self.h = dp(58)
            self.hp = 180
            self.max_hp = 180
            self.speed = dp(55)
        elif kind == "archer":
            self.w = dp(26)
            self.h = dp(42)
            self.hp = 40
            self.max_hp = 40
            self.speed = dp(30)
        else:
            self.w = dp(26)
            self.h = dp(42)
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

        self.px = dp(65)
        self.py = dp(180)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.on_ground = False
        self.crouching = False
        self.has_stone = False
        self.crouch_timer = 0.0
        self.attack_timer = 0.0
        self.invuln_timer = 0.0
        self.walk_phase = 0.0
        self.anim_time = 0.0

        self.move_left = False
        self.move_right = False

        self.cam_x = 0.0
        self.level_width = dp(2400)
        self.base_y = dp(116)
        self.platforms = []
        self.bridges = []
        self.trees = []
        self.grass_tufts = []
        self.flowers = []
        self.soil_stones = []
        self.ground_boulders = []
        self.falling_leaves = []
        self.signs = []
        self.clouds = []
        self.items = []
        self.enemies = []
        self.arrows = []
        self.stones = []
        self.julius_pos = (dp(380), dp(168))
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
        self.crouching = False
        self.has_stone = False
        self.crouch_timer = 0.0
        self.attack_timer = 0.0
        self.invuln_timer = 0.0
        self.arrows.clear()
        self.stones.clear()

        by = dp(116)
        gh = dp(54)
        gy = by + gh
        self.base_y = by
        self.px = dp(65)
        self.py = gy
        self.cam_x = 0.0

        self.clouds = [[dp(100 + i * 240), self.height * random.uniform(0.62, 0.86), dp(42)] for i in range(11)]

        if self.level_idx == 0:
            self.level_width = dp(2400)
            self.platforms = [
                (0, by, dp(820), gh, False),
                (dp(890), by, dp(640), gh, False),
                (dp(1600), by, dp(800), gh, False),
                (dp(230), gy + dp(68), dp(160), dp(24), True),
                (dp(440), gy + dp(132), dp(155), dp(24), True),
                (dp(960), gy + dp(70), dp(165), dp(24), True),
                (dp(1200), gy + dp(135), dp(160), dp(24), True),
                (dp(1720), gy + dp(70), dp(170), dp(24), True),
                (dp(1950), gy + dp(132), dp(160), dp(24), True),
            ]
            self.bridges = [(dp(820), gy, dp(70)), (dp(1530), gy, dp(70))]
            self.trees = [
                (dp(165), gy, dp(98)),
                (dp(560), gy, dp(112)),
                (dp(1030), gy + dp(94), dp(86)),
                (dp(1670), gy, dp(116)),
                (dp(2160), gy, dp(106)),
            ]
            self.signs = [(dp(115), gy), (dp(1640), gy)]
            self.julius_pos = (dp(380), gy)
            self.ground_boulders = [
                [dp(210), gy], [dp(410), gy], [dp(680), gy],
                [dp(940), gy], [dp(1350), gy], [dp(1710), gy], [dp(2020), gy]
            ]
            self.items = [
                ["coin", dp(260), gy + dp(106)], ["coin", dp(305), gy + dp(106)], ["coin", dp(350), gy + dp(106)],
                ["apple", dp(510), gy + dp(170)],
                ["coin", dp(1000), gy + dp(108)], ["coin", dp(1050), gy + dp(108)],
                ["apple", dp(1275), gy + dp(173)],
                ["coin", dp(1760), gy + dp(108)], ["coin", dp(1810), gy + dp(108)],
                ["cup", dp(2025), gy + dp(170)],
            ]
            self.enemies = [
                Enemy("guard", dp(520), gy, dp(420), dp(760)),
                Enemy("archer", dp(500), gy + dp(156), dp(450), dp(585)),
                Enemy("guard", dp(1140), gy, dp(920), dp(1480)),
                Enemy("archer", dp(1260), gy + dp(159), dp(1210), dp(1350)),
                Enemy("guard", dp(1820), gy, dp(1640), dp(2040)),
                Enemy("tugarin", dp(2240), gy, dp(2080), dp(2350)),
            ]
        else:
            self.level_width = dp(2600)
            self.platforms = [
                (0, by, dp(720), gh, False),
                (dp(790), by, dp(740), gh, False),
                (dp(1600), by, dp(1000), gh, False),
                (dp(200), gy + dp(68), dp(150), dp(24), True),
                (dp(415), gy + dp(132), dp(150), dp(24), True),
                (dp(860), gy + dp(70), dp(160), dp(24), True),
                (dp(1100), gy + dp(135), dp(155), dp(24), True),
                (dp(1680), gy + dp(70), dp(165), dp(24), True),
                (dp(1920), gy + dp(135), dp(160), dp(24), True),
            ]
            self.bridges = [(dp(720), gy, dp(70)), (dp(1530), gy, dp(70))]
            self.trees = [
                (dp(145), gy, dp(106)),
                (dp(920), gy + dp(94), dp(90)),
                (dp(1660), gy, dp(116)),
                (dp(2280), gy, dp(112)),
            ]
            self.signs = [(dp(105), gy), (dp(1630), gy)]
            self.julius_pos = (dp(830), gy)
            self.ground_boulders = [
                [dp(180), gy], [dp(370), gy], [dp(620), gy],
                [dp(910), gy], [dp(1320), gy], [dp(1730), gy], [dp(2150), gy]
            ]
            self.items = [
                ["coin", dp(235), gy + dp(106)], ["coin", dp(285), gy + dp(106)],
                ["apple", dp(480), gy + dp(170)],
                ["coin", dp(910), gy + dp(108)], ["coin", dp(960), gy + dp(108)],
                ["cup", dp(1175), gy + dp(173)],
                ["apple", dp(1750), gy + dp(108)],
                ["coin", dp(1980), gy + dp(173)], ["coin", dp(2030), gy + dp(173)],
            ]
            self.enemies = [
                Enemy("guard", dp(460), gy, dp(320), dp(680)),
                Enemy("archer", dp(470), gy + dp(156), dp(425), dp(555)),
                Enemy("guard", dp(1050), gy, dp(830), dp(1460)),
                Enemy("archer", dp(1160), gy + dp(159), dp(1110), dp(1245)),
                Enemy("guard", dp(1840), gy, dp(1640), dp(2120)),
                Enemy("archer", dp(1980), gy + dp(159), dp(1930), dp(2070)),
                Enemy("tugarin", dp(2440), gy, dp(2220), dp(2550)),
            ]

        self.grass_tufts.clear()
        self.flowers.clear()
        self.soil_stones.clear()
        for plat_x, plat_y, plat_w, plat_h, _ in self.platforms:
            top_y = plat_y + plat_h
            gx_pos = plat_x + dp(6)
            while gx_pos < plat_x + plat_w - dp(6):
                self.grass_tufts.append((gx_pos, top_y, random.uniform(dp(5), dp(9))))
                if random.random() < 0.25:
                    f_col = random.choice([(1.0, 0.92, 0.20, 1), (1.0, 0.45, 0.55, 1), (0.98, 0.98, 1.0, 1)])
                    self.flowers.append((gx_pos + dp(3), top_y + dp(4), f_col))
                gx_pos += random.uniform(dp(11), dp(18))
            for _ in range(max(3, int(plat_w / dp(45)))):
                sx_st = random.uniform(plat_x + dp(10), plat_x + plat_w - dp(10))
                sy_st = random.uniform(plat_y + dp(6), plat_y + plat_h - dp(12))
                self.soil_stones.append((sx_st, sy_st, random.uniform(dp(3), dp(6))))

        self.falling_leaves = [
            [random.uniform(0, self.level_width), random.uniform(gy + dp(20), self.height - dp(50)), random.uniform(0, 6.28)]
            for _ in range(32)
        ]
        
    def jump(self):
        if self.game_over:
            self.load_level(self.level_idx + 1) if "ПОБЕДА" in self.game_over else self.restart_game()
            return
        if self.on_ground:
            self.crouching = False
            self.vy = dp(535)
            self.on_ground = False
            self.sfx.play("jump")

    def crouch_or_throw(self):
        if self.game_over:
            self.load_level(self.level_idx + 1) if "ПОБЕДА" in self.game_over else self.restart_game()
            return
        if self.has_stone:
            self.has_stone = False
            self.crouching = False
            self.attack_timer = 0.22
            self.sfx.play("hit")
            sx = self.px + dp(12) + self.facing * dp(14)
            sy = self.py + dp(26)
            self.stones.append([sx, sy, self.facing * dp(340), dp(220), 2.5])
        elif self.on_ground:
            self.crouching = True
            self.crouch_timer = 0.65
            # Проверяем, есть ли рядом на земле булыжник (или поднимаем камень с земли)
            picked = False
            for b in list(self.ground_boulders):
                if abs((self.px + dp(12)) - b[0]) < dp(48) and abs(self.py - b[1]) < dp(24):
                    self.ground_boulders.remove(b)
                    picked = True
                    break
            self.has_stone = True
            self.sfx.play("coin" if picked else "jump")

    def attack(self):
        if self.game_over:
            self.load_level(self.level_idx + 1) if "ПОБЕДА" in self.game_over else self.restart_game()
            return
        if self.attack_timer > 0:
            return
        self.crouching = False
        self.attack_timer = 0.28
        self.sfx.play("hit")
        hit_x = self.px + self.facing * dp(34)
        hit_y = self.py + dp(20)
        for en in list(self.enemies):
            if abs((en.x + en.w * 0.5) - hit_x) < dp(40) and abs((en.y + en.h * 0.5) - hit_y) < dp(36):
                self.damage_enemy(en, 28, self.facing * dp(14))

    def damage_enemy(self, en, dmg, knock_x):
        en.hp -= dmg
        en.hurt_timer = 0.18
        en.x = max(en.min_x, min(en.max_x - en.w, en.x + knock_x))
        if en.hp <= 0 and en in self.enemies:
            self.score += 150 if en.kind == "tugarin" else 35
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
                self.py = self.base_y + dp(180)
                self.vy = 0
            else:
                self.hp = 0
                self.game_over = "ПОРАЖЕНИЕ! Нажмите УДАР для рестарта"

    def update(self, dt):
        if not self.initialized:
            return
        self.anim_time = (self.anim_time + dt * 3.0) % (2 * math.pi)
        if self.game_over:
            self.draw_scene()
            return

        if self.attack_timer > 0:
            self.attack_timer = max(0.0, self.attack_timer - dt)
        if self.invuln_timer > 0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.crouch_timer > 0:
            self.crouch_timer = max(0.0, self.crouch_timer - dt)
            if self.crouch_timer <= 0:
                self.crouching = False

        for cl in self.clouds:
            cl[0] -= dp(12) * dt
            if cl[0] < -dp(90):
                cl[0] = self.level_width + dp(60)

        for lf in self.falling_leaves:
            lf[2] += dt * 3.5
            lf[0] += math.sin(lf[2]) * dp(22) * dt - dp(8) * dt
            lf[1] -= dp(24) * dt
            if lf[1] < self.base_y + dp(45):
                lf[1] = self.height - dp(45)
                lf[0] = random.uniform(0, self.level_width)

        speed = dp(185)
        self.vx = 0.0
        if self.move_left:
            self.vx = -speed
            self.facing = -1
            self.crouching = False
        if self.move_right:
            self.vx = speed
            self.facing = 1
            self.crouching = False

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
            if not self.on_ground:
                for bx, by_top, bw in self.bridges:
                    if self.px + pw > bx and self.px < bx + bw:
                        if prev_y >= by_top - dp(6) and self.py <= by_top:
                            self.py = by_top
                            self.vy = 0.0
                            self.on_ground = True
                            break

        if self.py < self.base_y - dp(50):
            self.hurt_player(100)

        target_cam = self.px - self.width * 0.35
        self.cam_x = max(0.0, min(max(0.0, self.level_width - self.width), target_cam))

        for it in list(self.items):
            kind, ix, iy = it
            if abs((self.px + dp(11)) - ix) < dp(26) and abs((self.py + dp(22)) - iy) < dp(30):
                self.sfx.play("coin")
                if kind == "coin":
                    self.score += 10
                elif kind == "apple":
                    self.hp = min(self.max_hp, self.hp + 35)
                    self.score += 15
                elif kind == "cup":
                    self.score += 100
                self.items.remove(it)

        for st in list(self.stones):
            st[0] += st[2] * dt
            st[1] += st[3] * dt
            st[3] -= dp(640) * dt
            st[4] -= dt
            hit_any = False
            for en in list(self.enemies):
                if abs(st[0] - (en.x + en.w * 0.5)) < en.w * 0.65 and abs(st[1] - (en.y + en.h * 0.5)) < en.h * 0.65:
                    self.sfx.play("hit")
                    self.damage_enemy(en, 35, (1 if st[2] > 0 else -1) * dp(12))
                    hit_any = True
                    break
            if hit_any or st[4] <= 0 or st[1] < self.base_y:
                self.stones.remove(st)

        for en in list(self.enemies):
            en.anim += dt * 6.0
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
                    self.arrows.append([en.x + en.w * 0.5, en.y + dp(24), adir * dp(240), 3.0])

            if abs((en.x + en.w * 0.5) - (self.px + dp(11))) < dp(22) and abs((en.y + en.h * 0.5) - (self.py + dp(20))) < dp(28):
                self.hurt_player(22 if en.kind == "tugarin" else 14)

        player_h = dp(18) if self.crouching else dp(38)
        for ar in list(self.arrows):
            ar[0] += ar[2] * dt
            ar[3] -= dt
            if abs(ar[0] - (self.px + dp(11))) < dp(16) and self.py <= ar[1] <= self.py + player_h:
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
            Color(0.36, 0.64, 0.97, 1)
            Rectangle(pos=self.pos, size=self.size)

            for cx, cy, cr in self.clouds:
                sx = cx + ox * 0.45
                if -dp(120) < sx < self.width + dp(120):
                    Color(1, 1, 1, 0.88)
                    Ellipse(pos=(sx, cy), size=(cr * 1.6, cr * 0.85))
                    Ellipse(pos=(sx + cr * 0.7, cy + cr * 0.2), size=(cr * 1.4, cr * 0.9))
                    Ellipse(pos=(sx + cr * 1.3, cy), size=(cr * 1.3, cr * 0.75))

            Color(0.22, 0.50, 0.42, 0.68)
            for hx in range(0, int(self.level_width), int(dp(250))):
                sx = hx + ox * 0.6
                Ellipse(pos=(sx, self.base_y + dp(30)), size=(dp(280), dp(115)))

            for tx, ty, th in self.trees:
                sx = tx + ox
                if -dp(120) < sx < self.width + dp(120):
                    Color(0.95, 0.94, 0.90, 1)
                    Rectangle(pos=(sx - dp(6), ty), size=(dp(12), th))
                    Color(0.45, 0.32, 0.16, 1)
                    Line(points=[sx, ty + th * 0.65, sx - dp(18), ty + th * 0.88], width=2.0)
                    Line(points=[sx, ty + th * 0.72, sx + dp(18), ty + th * 0.94], width=2.0)
                    Color(0.14, 0.14, 0.14, 0.88)
                    for step_y in range(int(dp(10)), int(th - dp(15)), int(dp(13))):
                        Line(points=[sx - dp(5), ty + step_y, sx + dp(2), ty + step_y + dp(2)], width=1.6)
                    cy_tr = ty + th
                    Color(0.76, 0.48, 0.06, 1)
                    Ellipse(pos=(sx - dp(42), cy_tr - dp(34)), size=(dp(84), dp(72)))
                    Color(0.94, 0.68, 0.10, 0.96)
                    Ellipse(pos=(sx - dp(32), cy_tr - dp(24)), size=(dp(64), dp(58)))
                    Color(1.0, 0.84, 0.22, 0.85)
                    Ellipse(pos=(sx - dp(20), cy_tr - dp(10)), size=(dp(40), dp(36)))
                    Color(0.85, 0.16, 0.12, 1)
                    Ellipse(pos=(sx - dp(16), cy_tr - dp(6)), size=(dp(7), dp(7)))
                    Ellipse(pos=(sx + dp(13), cy_tr + dp(9)), size=(dp(7), dp(7)))

            for lx, ly, lph in self.falling_leaves:
                sx = lx + ox
                if -dp(20) < sx < self.width + dp(20):
                    Color(0.96, 0.74, 0.14, 0.9)
                    Ellipse(pos=(sx, ly), size=(dp(6), dp(3.5)))

            for bx, by_top, bw in self.bridges:
                sx = bx + ox
                Color(0.10, 0.44, 0.82, 0.90)
                Rectangle(pos=(sx, self.base_y), size=(bw, dp(26)))
                Color(0.35, 0.72, 0.98, 0.65)
                Line(points=[sx + dp(4), self.base_y + dp(20), sx + bw - dp(4), self.base_y + dp(20)], width=1.4)
                Color(0.58, 0.34, 0.14, 1)
                Rectangle(pos=(sx - dp(4), by_top - dp(8)), size=(bw + dp(8), dp(8)))
                Color(0.38, 0.21, 0.08, 1)
                Line(points=[sx, by_top, sx, by_top + dp(14), sx + bw, by_top + dp(14), sx + bw, by_top], width=1.6)

            for px, py, pw, ph, is_float in self.platforms:
                sx = px + ox
                if sx + pw < -dp(40) or sx > self.width + dp(40):
                    continue
                Color(0.48, 0.28, 0.13, 1)
                Rectangle(pos=(sx, py), size=(pw, ph))
                Color(0.58, 0.36, 0.18, 0.85)
                Rectangle(pos=(sx + dp(2), py + ph * 0.45), size=(pw - dp(4), ph * 0.45))
                Color(0.34, 0.18, 0.08, 1)
                Line(rectangle=(sx, py, pw, ph), width=1.5)
                Color(0.18, 0.62, 0.18, 1)
                Rectangle(pos=(sx, py + ph - dp(9)), size=(pw, dp(9)))
                Color(0.34, 0.84, 0.26, 1)
                Rectangle(pos=(sx, py + ph - dp(4)), size=(pw, dp(4)))

            for st_x, st_y, st_r in self.soil_stones:
                sx = st_x + ox
                if -dp(20) < sx < self.width + dp(20):
                    Color(0.36, 0.33, 0.30, 0.85)
                    Ellipse(pos=(sx - st_r, st_y - st_r * 0.7), size=(st_r * 2, st_r * 1.4))

            for bx_st, by_st in self.ground_boulders:
                sx = bx_st + ox
                if -dp(30) < sx < self.width + dp(30):
                    Color(0.56, 0.54, 0.50, 1)
                    Ellipse(pos=(sx - dp(8), by_st - dp(2)), size=(dp(16), dp(12)))
                    Color(0.75, 0.73, 0.68, 0.85)
                    Ellipse(pos=(sx - dp(5), by_st + dp(3)), size=(dp(8), dp(5)))
                    Color(0.24, 0.23, 0.21, 1)
                    Line(ellipse=(sx - dp(8), by_st - dp(2), dp(16), dp(12)), width=1.4)

            for gx_p, gy_p, gh_p in self.grass_tufts:
                sx = gx_p + ox
                if -dp(20) < sx < self.width + dp(20):
                    sway = math.sin(self.anim_time + gx_p * 0.05) * dp(2)
                    Color(0.24, 0.78, 0.22, 0.95)
                    Line(points=[sx, gy_p, sx - dp(2) + sway, gy_p + gh_p], width=1.3)
                    Line(points=[sx + dp(2), gy_p, sx + dp(3) + sway, gy_p + gh_p * 0.85], width=1.3)

            for fx_p, fy_p, fcol in self.flowers:
                sx = fx_p + ox
                if -dp(20) < sx < self.width + dp(20):
                    Color(*fcol)
                    Ellipse(pos=(sx - dp(2.5), fy_p - dp(2.5)), size=(dp(5), dp(5)))

            for sg_x, sg_y in self.signs:
                sx = sg_x + ox
                Color(0.45, 0.26, 0.12, 1)
                Rectangle(pos=(sx - dp(2), sg_y), size=(dp(4), dp(26)))
                Rectangle(pos=(sx - dp(10), sg_y + dp(16)), size=(dp(26), dp(10)))

            # Конь Юлий с фирменной мордой, выпученными глазами, ушами и улыбкой
            jx = self.julius_pos[0] + ox
            jy = self.julius_pos[1]
            if -dp(80) < jx < self.width + dp(80):
                Color(0.32, 0.18, 0.08, 1)
                Line(points=[jx, jy + dp(26), jx - dp(8), jy + dp(14)], width=2.4)
                Line(points=[jx + dp(17), jy + dp(46), jx + dp(14), jy + dp(28)], width=2.6)
                Color(0.58, 0.34, 0.16, 1)
                Rectangle(pos=(jx, jy), size=(dp(5), dp(18)))
                Rectangle(pos=(jx + dp(16), jy), size=(dp(5), dp(18)))
                Rectangle(pos=(jx, jy + dp(16)), size=(dp(26), dp(14)))
                Rectangle(pos=(jx + dp(18), jy + dp(26)), size=(dp(10), dp(21)))
                Ellipse(pos=(jx + dp(17), jy + dp(38)), size=(dp(20), dp(13)))
                # Уши Юлия
                Line(points=[jx + dp(19), jy + dp(49), jx + dp(17), jy + dp(56)], width=2.0)
                Line(points=[jx + dp(23), jy + dp(49), jx + dp(23), jy + dp(56)], width=2.0)
                # Большие комичные глаза
                Color(1, 1, 1, 1)
                Ellipse(pos=(jx + dp(24), jy + dp(44)), size=(dp(6.5), dp(6.5)))
                Ellipse(pos=(jx + dp(29), jy + dp(43.5)), size=(dp(5.5), dp(5.5)))
                Color(0.1, 0.1, 0.1, 1)
                Ellipse(pos=(jx + dp(26.5), jy + dp(46)), size=(dp(2.5), dp(2.5)))
                Ellipse(pos=(jx + dp(31), jy + dp(45.5)), size=(dp(2.2), dp(2.2)))
                # Ноздри и хитрая улыбка с зубами
                Ellipse(pos=(jx + dp(34), jy + dp(42)), size=(dp(2), dp(2)))
                Color(1, 1, 1, 1)
                Rectangle(pos=(jx + dp(28), jy + dp(39.5)), size=(dp(7), dp(2.2)))
                Color(0.2, 0.1, 0.05, 1)
                Line(points=[jx + dp(27), jy + dp(40.5), jx + dp(36), jy + dp(40.5)], width=1.1)

            for kind, ix, iy in self.items:
                sx = ix + ox
                if -dp(40) < sx < self.width + dp(40):
                    if kind == "coin":
                        Color(1.0, 0.85, 0.12, 1)
                        Ellipse(pos=(sx - dp(8), iy - dp(8)), size=(dp(16), dp(16)))
                        Color(0.75, 0.52, 0.05, 1)
                        Line(circle=(sx, iy, dp(8)), width=1.3)
                    elif kind == "apple":
                        Color(0.90, 0.16, 0.14, 1)
                        Ellipse(pos=(sx - dp(9), iy - dp(9)), size=(dp(18), dp(18)))
                        Color(0.20, 0.75, 0.20, 1)
                        Ellipse(pos=(sx, iy + dp(7)), size=(dp(8), dp(4)))
                    else:
                        Color(1.0, 0.82, 0.15, 1)
                        Rectangle(pos=(sx - dp(7), iy - dp(9)), size=(dp(14), dp(18)))

            # Враги и Тугарин Змей с грозными лицами и усами
            for en in self.enemies:
                sx = en.x + ox
                if -dp(80) < sx < self.width + dp(80):
                    if en.kind == "tugarin":
                        Color(0.28, 0.24, 0.26, 1) if en.hurt_timer <= 0 else Color(1, 0.3, 0.3, 1)
                        Rectangle(pos=(sx, en.y), size=(en.w, en.h * 0.72))
                        Color(0.88, 0.66, 0.50, 1)
                        hx_t, hy_t = sx + dp(7), en.y + en.h * 0.66
                        Ellipse(pos=(hx_t, hy_t), size=(dp(28), dp(26)))
                        Color(0.85, 0.18, 0.18, 1)
                        Rectangle(pos=(sx + dp(8), en.y + en.h * 0.90), size=(dp(26), dp(8)))
                        # Лицо Тугарина: нахмуренные брови, глаза, усы
                        ex_t = hx_t + (dp(14) if en.dir > 0 else dp(5))
                        Color(1, 1, 1, 1)
                        Ellipse(pos=(ex_t, hy_t + dp(12)), size=(dp(5), dp(4)))
                        Ellipse(pos=(ex_t + dp(6), hy_t + dp(12)), size=(dp(5), dp(4)))
                        Color(0.1, 0.1, 0.1, 1)
                        Ellipse(pos=(ex_t + dp(1.5), hy_t + dp(13)), size=(dp(2.5), dp(2.5)))
                        Ellipse(pos=(ex_t + dp(7.5), hy_t + dp(13)), size=(dp(2.5), dp(2.5)))
                        Line(points=[ex_t - dp(1), hy_t + dp(18), ex_t + dp(5), hy_t + dp(16), ex_t + dp(11), hy_t + dp(18)], width=1.8)
                        Line(points=[ex_t, hy_t + dp(7), ex_t + dp(5), hy_t + dp(9), ex_t + dp(11), hy_t + dp(7)], width=2.0)
                    else:
                        Color(0.55, 0.16, 0.22, 1) if en.hurt_timer <= 0 else Color(1, 0.4, 0.4, 1)
                        Rectangle(pos=(sx + dp(3), en.y + dp(9)), size=(dp(20), dp(22)))
                        Color(0.18, 0.18, 0.22, 1)
                        Rectangle(pos=(sx + dp(4), en.y), size=(dp(6), dp(10)))
                        Rectangle(pos=(sx + dp(15), en.y), size=(dp(6), dp(10)))
                        Color(0.92, 0.72, 0.56, 1)
                        hx_e, hy_e = sx + dp(4), en.y + dp(28)
                        Ellipse(pos=(hx_e, hy_e), size=(dp(18), dp(17)))
                        Color(0.85, 0.18, 0.18, 1)
                        Rectangle(pos=(sx + dp(4), en.y + dp(40)), size=(dp(18), dp(5)))
                        # Лицо врага: злые глаза, брови и чёрные усы
                        ex_e = hx_e + (dp(8) if en.dir > 0 else dp(2))
                        Color(1, 1, 1, 1)
                        Ellipse(pos=(ex_e, hy_e + dp(8)), size=(dp(3.5), dp(3.5)))
                        Ellipse(pos=(ex_e + dp(4.5), hy_e + dp(8)), size=(dp(3.5), dp(3.5)))
                        Color(0.1, 0.1, 0.1, 1)
                        Ellipse(pos=(ex_e + dp(1), hy_e + dp(9)), size=(dp(1.8), dp(1.8)))
                        Ellipse(pos=(ex_e + dp(5.5), hy_e + dp(9)), size=(dp(1.8), dp(1.8)))
                        Line(points=[ex_e - dp(1), hy_e + dp(13), ex_e + dp(4), hy_e + dp(11.5), ex_e + dp(9), hy_e + dp(13)], width=1.4)
                        Line(points=[ex_e, hy_e + dp(4.5), ex_e + dp(4), hy_e + dp(6), ex_e + dp(8), hy_e + dp(4.5)], width=1.6)
                        if en.kind == "guard":
                            Color(0.85, 0.88, 0.92, 1)
                            Line(points=[sx + dp(13), en.y + dp(20), sx + dp(13) + en.dir * dp(20), en.y + dp(28)], width=2.4)

                    bw = en.w
                    ratio = max(0.0, en.hp / en.max_hp)
                    Color(0.1, 0.1, 0.1, 0.8)
                    Rectangle(pos=(sx, en.y + en.h + dp(6)), size=(bw, dp(4)))
                    Color(0.95, 0.22, 0.20, 1)
                    Rectangle(pos=(sx, en.y + en.h + dp(6)), size=(bw * ratio, dp(4)))

            for ax, ay, adir, _ in self.arrows:
                sx = ax + ox
                Color(0.35, 0.20, 0.08, 1)
                Line(points=[sx - dp(8), ay, sx + dp(8), ay], width=1.8)

            for st_x, st_y, _, _, _ in self.stones:
                sx = st_x + ox
                Color(0.56, 0.54, 0.50, 1)
                Ellipse(pos=(sx - dp(7), st_y - dp(7)), size=(dp(14), dp(14)))
                Color(0.22, 0.21, 0.20, 1)
                Line(circle=(sx, st_y, dp(7)), width=1.4)

            # Алёша Попович с живым лицом в стиле мультфильма (глаза, улыбка, румянец, брови)
            if int(self.invuln_timer * 14) % 2 == 0:
                ax = self.px + ox
                ay = self.py
                crouch_shift = dp(10) if self.crouching else 0
                leg_off = 0 if self.crouching else math.sin(self.walk_phase) * dp(4)
                Color(0.86, 0.16, 0.14, 1)
                Rectangle(pos=(ax + dp(3), ay + max(0, leg_off)), size=(dp(8), dp(12) - crouch_shift * 0.4))
                Rectangle(pos=(ax + dp(13), ay + max(0, -leg_off)), size=(dp(8), dp(12) - crouch_shift * 0.4))
                Color(0.96, 0.96, 0.94, 1)
                Rectangle(pos=(ax + dp(2), ay + dp(11) - crouch_shift * 0.3), size=(dp(20), dp(22) - crouch_shift * 0.5))
                Color(0.88, 0.16, 0.14, 1)
                Rectangle(pos=(ax + dp(2), ay + dp(12) - crouch_shift * 0.3), size=(dp(20), dp(4)))

                hx_a = ax + dp(3)
                hy_a = ay + dp(31) - crouch_shift
                Color(0.96, 0.77, 0.60, 1)
                Ellipse(pos=(hx_a, hy_a), size=(dp(18), dp(18)))
                # Русые волосы и чёлка
                Color(0.94, 0.78, 0.22, 1)
                Ellipse(pos=(hx_a - dp(1), hy_a + dp(10)), size=(dp(20), dp(10)))
                # Лицо Алёши: глаза, голубые зрачки, брови и широкая улыбка
                eye_x = hx_a + (dp(8) if self.facing > 0 else dp(2))
                Color(1, 1, 1, 1)
                Ellipse(pos=(eye_x, hy_a + dp(8)), size=(dp(4), dp(4.5)))
                Ellipse(pos=(eye_x + dp(4.8), hy_a + dp(8)), size=(dp(4), dp(4.5)))
                Color(0.16, 0.48, 0.86, 1)
                Ellipse(pos=(eye_x + dp(1.2), hy_a + dp(9)), size=(dp(2), dp(2.2)))
                Ellipse(pos=(eye_x + dp(6.0), hy_a + dp(9)), size=(dp(2), dp(2.2)))
                Color(0.68, 0.48, 0.12, 1)
                Line(points=[eye_x, hy_a + dp(13.5), eye_x + dp(3.5), hy_a + dp(14.2)], width=1.3)
                Line(points=[eye_x + dp(5), hy_a + dp(14.2), eye_x + dp(8.5), hy_a + dp(13.5)], width=1.3)
                Color(0.92, 0.45, 0.42, 0.55)
                Ellipse(pos=(eye_x - dp(1.5), hy_a + dp(5.5)), size=(dp(3), dp(2)))
                Color(0.55, 0.16, 0.14, 1)
                Line(points=[eye_x + dp(1), hy_a + dp(4.5), eye_x + dp(4.2), hy_a + dp(2.8), eye_x + dp(7.5), hy_a + dp(4.5)], width=1.4)

                if self.has_stone:
                    Color(0.56, 0.54, 0.50, 1)
                    Ellipse(pos=(ax + dp(6) + self.facing * dp(12), ay + dp(18) - crouch_shift * 0.5), size=(dp(13), dp(13)))
                    Color(0.22, 0.21, 0.20, 1)
                    Line(circle=(ax + dp(12.5) + self.facing * dp(12), ay + dp(24.5) - crouch_shift * 0.5, dp(6.5)), width=1.3)

                if self.attack_timer > 0:
                    Color(0.88, 0.92, 0.98, 0.95)
                    Line(points=[ax + dp(12), ay + dp(20), ax + dp(12) + self.facing * dp(32), ay + dp(26)], width=3.2)
                    Color(0.98, 0.88, 0.35, 0.85)
                    punch_x = ax + dp(12) + self.facing * dp(26)
                    Ellipse(pos=(punch_x - dp(10), ay + dp(15)), size=(dp(20), dp(16)))

            # Большой детальный портрет Алёши Поповича в левом верхнем углу
            px0, py0 = self.x + dp(8), self.top - dp(46)
            Color(0.24, 0.16, 0.09, 0.92)
            Rectangle(pos=(px0, py0), size=(dp(38), dp(40)))
            Color(0.92, 0.74, 0.22, 1)
            Line(rectangle=(px0, py0, dp(38), dp(40)), width=1.5)
            Color(0.96, 0.77, 0.60, 1)
            Ellipse(pos=(px0 + dp(7), py0 + dp(5)), size=(dp(24), dp(25)))
            Color(0.94, 0.78, 0.22, 1)
            Ellipse(pos=(px0 + dp(5), py0 + dp(21)), size=(dp(28), dp(13)))
            Color(1, 1, 1, 1)
            Ellipse(pos=(px0 + dp(12), py0 + dp(16)), size=(dp(5.5), dp(6)))
            Ellipse(pos=(px0 + dp(20.5), py0 + dp(16)), size=(dp(5.5), dp(6)))
            Color(0.16, 0.48, 0.86, 1)
            Ellipse(pos=(px0 + dp(13.8), py0 + dp(17.5)), size=(dp(2.6), dp(2.8)))
            Ellipse(pos=(px0 + dp(22.3), py0 + dp(17.5)), size=(dp(2.6), dp(2.8)))
            Color(0.68, 0.48, 0.12, 1)
            Line(points=[px0 + dp(11.5), py0 + dp(23), px0 + dp(17), py0 + dp(24)], width=1.5)
            Line(points=[px0 + dp(21), py0 + dp(24), px0 + dp(26.5), py0 + dp(23)], width=1.5)
            Color(0.92, 0.45, 0.42, 0.55)
            Ellipse(pos=(px0 + dp(10), py0 + dp(12)), size=(dp(4), dp(2.5)))
            Ellipse(pos=(px0 + dp(24), py0 + dp(12)), size=(dp(4), dp(2.5)))
            Color(0.65, 0.16, 0.14, 1)
            Line(points=[px0 + dp(14), py0 + dp(10.5), px0 + dp(19), py0 + dp(8), px0 + dp(24), py0 + dp(10.5)], width=1.7)

            Color(0.15, 0.15, 0.15, 0.9)
            Rectangle(pos=(self.x + dp(52), self.top - dp(22)), size=(dp(92), dp(10)))
            Color(0.92, 0.20, 0.18, 1)
            Rectangle(pos=(self.x + dp(52), self.top - dp(22)), size=(dp(92) * max(0.0, self.hp / self.max_hp), dp(10)))

class AleshaApp(App):
    def build(self):
        self.title = "Alesha Popovich 2.2"
        self.sfx = SoundBank(os.path.join(self.user_data_dir, "sfx_alesha"))

        root = BoxLayout(orientation="vertical", padding=(0, dp(32), 0, dp(48)))

        top_bar = BoxLayout(size_hint_y=None, height=dp(42), padding=(dp(8), dp(2)), spacing=dp(6))
        self.hud_lbl = Label(text="x3 | Очки: 0", font_size=sp(13), bold=True, color=(1.0, 0.92, 0.25, 1), halign="right", valign="middle")
        self.hud_lbl.bind(size=self.hud_lbl.setter("text_size"))

        lvl_btn = Button(text="Уровень", size_hint_x=None, width=dp(68), font_size=sp(11))
        lvl_btn.bind(on_release=lambda *_: self.world.load_level(self.world.level_idx + 1))
        rst_btn = Button(text="Заново", size_hint_x=None, width=dp(62), font_size=sp(11))
        rst_btn.bind(on_release=lambda *_: self.world.restart_game())

        top_bar.add_widget(self.hud_lbl)
        top_bar.add_widget(lvl_btn)
        top_bar.add_widget(rst_btn)
        root.add_widget(top_bar)

        self.world = AleshaWorld(hud_callback=self.refresh_hud, sound_bank=self.sfx)
        root.add_widget(self.world)

        controls = BoxLayout(size_hint_y=None, height=dp(68), padding=dp(3), spacing=dp(4))
        btn_left = Button(text="< ВЛЕВО", font_size=sp(12.5), bold=True)
        btn_left.bind(on_press=lambda *_: setattr(self.world, "move_left", True))
        btn_left.bind(on_release=lambda *_: setattr(self.world, "move_left", False))

        btn_right = Button(text="ВПРАВО >", font_size=sp(12.5), bold=True)
        btn_right.bind(on_press=lambda *_: setattr(self.world, "move_right", True))
        btn_right.bind(on_release=lambda *_: setattr(self.world, "move_right", False))

        self.btn_stone = Button(text="КАМЕНЬ", font_size=sp(12), bold=True, background_color=(0.55, 0.45, 0.32, 1))
        self.btn_stone.bind(on_press=lambda *_: self.world.crouch_or_throw())

        btn_jump = Button(text="ПРЫЖОК", font_size=sp(12.5), bold=True, background_color=(0.25, 0.75, 0.35, 1))
        btn_jump.bind(on_press=lambda *_: self.world.jump())

        btn_hit = Button(text="УДАР", font_size=sp(12.5), bold=True, background_color=(0.90, 0.30, 0.22, 1))
        
        btn_hit.bind(on_press=lambda *_: self.world.attack())

        controls.add_widget(btn_left)
        controls.add_widget(btn_right)
        controls.add_widget(self.btn_stone)
        controls.add_widget(btn_jump)
        controls.add_widget(btn_hit)
        root.add_widget(controls)

        return root

    def refresh_hud(self):
        if self.world.game_over:
            self.hud_lbl.text = self.world.game_over
        else:
            self.hud_lbl.text = f"x{self.world.lives} | Ур.{self.world.level_idx + 1} | Очки: {self.world.score}"
        if self.world.has_stone:
            self.btn_stone.text = "БРОСИТЬ"
            self.btn_stone.background_color = (0.95, 0.72, 0.15, 1)
        else:
            self.btn_stone.text = "КАМЕНЬ"
            self.btn_stone.background_color = (0.55, 0.45, 0.32, 1)

if __name__ == "__main__":
    AleshaApp().run()
    
