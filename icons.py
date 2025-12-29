"""
Saturn Desktop - Floating Edition
Los iconos flotan por toda la pantalla como partículas.
El ratón actúa como "imán" que ralentiza los iconos cercanos.

Controles:
- Ctrl+1: Modo FLOTANTE (movimiento aleatorio) - POR DEFECTO
- Ctrl+2: Modo GRAVEDAD (caen al suelo)
- Ctrl+3: Modo MATRIX (lluvia de iconos)
- Ctrl+4: Modo CHAOS (iconos huyen del cursor, cursor se mueve solo)
- Click izquierdo + arrastrar + soltar: Lanza los iconos cercanos
- Ctrl+Escape: Detener la animación y restaurar posiciones

Características:
- Detecta automáticamente nuevos iconos
- Los nuevos iconos heredan el modo de animación actual
- Guarda posiciones en archivo JSON (backup si el programa falla)
- Restaura posiciones al salir
"""

import time
import math
import random
import ctypes
import json
import os
from ctypes import wintypes


# =============================================================================
# ARCHIVO DE BACKUP
# =============================================================================

def get_backup_path():
    """Devuelve la ruta del archivo de backup en C:\\Users\\{usuario}."""
    user_folder = os.path.expanduser("~")
    return os.path.join(user_folder, "icon_positions_backup.json")


def save_positions_to_file(positions):
    """Guarda las posiciones en un archivo JSON."""
    try:
        with open(get_backup_path(), 'w') as f:
            json.dump(positions, f)
    except:
        pass


def load_positions_from_file():
    """Carga las posiciones desde el archivo JSON."""
    try:
        path = get_backup_path()
        if os.path.exists(path):
            with open(path, 'r') as f:
                return json.load(f)
    except:
        pass
    return None


def delete_backup_file():
    """Elimina el archivo de backup."""
    try:
        path = get_backup_path()
        if os.path.exists(path):
            os.remove(path)
    except:
        pass


# =============================================================================
# WINAPI
# =============================================================================

import sys

LVM_FIRST = 0x1000
LVS_EX_SNAPTOGRID = 0x00080000
LVM_GETITEMCOUNT = LVM_FIRST + 4
LVM_SETITEMPOSITION = LVM_FIRST + 15
LVM_GETITEMPOSITION = LVM_FIRST + 16
LVM_SETEXTENDEDLISTVIEWSTYLE = LVM_FIRST + 54
LVM_GETEXTENDEDLISTVIEWSTYLE = LVM_FIRST + 55

PROCESS_ALL_ACCESS = 0x1F0FFF
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_RELEASE = 0x8000
PAGE_READWRITE = 0x04

VK_CONTROL = 0x11
VK_ESCAPE = 0x1B
VK_LBUTTON = 0x01
VK_1 = 0x31
VK_2 = 0x32
VK_3 = 0x33
VK_4 = 0x34

if not hasattr(wintypes, "LRESULT"):
    wintypes.LRESULT = wintypes.LPARAM

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

try:
    user32.SetProcessDpiAwarenessContext(wintypes.HANDLE(-4))
except:
    try:
        user32.SetProcessDPIAware()
    except:
        pass


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


FindWindowEx = user32.FindWindowExW
FindWindowEx.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
FindWindowEx.restype = wintypes.HWND

SendMessage = user32.SendMessageW
SendMessage.restype = wintypes.LRESULT

GetWindowThreadProcessId = user32.GetWindowThreadProcessId
GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
GetWindowThreadProcessId.restype = wintypes.DWORD

GetCursorPos = user32.GetCursorPos
GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
GetCursorPos.restype = wintypes.BOOL

SetCursorPos = user32.SetCursorPos
SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
SetCursorPos.restype = wintypes.BOOL

OpenProcess = kernel32.OpenProcess
OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
OpenProcess.restype = wintypes.HANDLE

VirtualAllocEx = kernel32.VirtualAllocEx
VirtualAllocEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
VirtualAllocEx.restype = wintypes.LPVOID

VirtualFreeEx = kernel32.VirtualFreeEx
VirtualFreeEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD]
VirtualFreeEx.restype = wintypes.BOOL

ReadProcessMemory = kernel32.ReadProcessMemory
ReadProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPCVOID, wintypes.LPVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
ReadProcessMemory.restype = wintypes.BOOL

CloseHandle = kernel32.CloseHandle
CloseHandle.argtypes = [wintypes.HANDLE]
CloseHandle.restype = wintypes.BOOL


def remote_alloc(hProcess, size):
    return VirtualAllocEx(hProcess, None, size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)


def remote_free(hProcess, addr):
    if addr:
        VirtualFreeEx(hProcess, addr, 0, MEM_RELEASE)


# =============================================================================
# DESKTOP INTERACT
# =============================================================================

def get_desktop_listview():
    progman = FindWindowEx(0, 0, "Progman", None)
    defview = FindWindowEx(progman, 0, "SHELLDLL_DefView", None)

    if not defview:
        workerw = FindWindowEx(0, 0, "WorkerW", None)
        while workerw and not defview:
            defview = FindWindowEx(workerw, 0, "SHELLDLL_DefView", None)
            workerw = FindWindowEx(0, workerw, "WorkerW", None)

    if not defview:
        return None
    return FindWindowEx(defview, 0, "SysListView32", None)


def open_listview_process(listview):
    pid = wintypes.DWORD(0)
    GetWindowThreadProcessId(listview, ctypes.byref(pid))
    if pid.value == 0:
        return None
    return OpenProcess(PROCESS_ALL_ACCESS, False, pid.value)


def move_icon(listview, index, x, y):
    if listview:
        lparam = (int(x) & 0xFFFF) | ((int(y) & 0xFFFF) << 16)
        SendMessage(listview, LVM_SETITEMPOSITION, index, lparam)


def get_item_count(listview):
    return SendMessage(listview, LVM_GETITEMCOUNT, 0, 0) if listview else 0


def disable_snap_to_grid(listview):
    if listview:
        SendMessage(listview, LVM_SETEXTENDEDLISTVIEWSTYLE, LVS_EX_SNAPTOGRID, 0)


def enable_snap_to_grid(listview):
    if listview:
        SendMessage(listview, LVM_SETEXTENDEDLISTVIEWSTYLE, LVS_EX_SNAPTOGRID, LVS_EX_SNAPTOGRID)


def get_icon_position(listview, hProcess, index):
    if not listview or not hProcess:
        return (0, 0)
    
    remote_pt = remote_alloc(hProcess, ctypes.sizeof(POINT))
    if not remote_pt:
        return (0, 0)
    
    SendMessage(listview, LVM_GETITEMPOSITION, index, remote_pt)
    
    local_pt = POINT()
    read = ctypes.c_size_t(0)
    ReadProcessMemory(hProcess, remote_pt, ctypes.byref(local_pt), ctypes.sizeof(POINT), ctypes.byref(read))
    remote_free(hProcess, remote_pt)
    
    return (local_pt.x, local_pt.y)


def get_all_icon_positions(listview):
    count = get_item_count(listview)
    if count <= 0:
        return []
    
    hProcess = open_listview_process(listview)
    if not hProcess:
        return []
    
    positions = [get_icon_position(listview, hProcess, i) for i in range(count)]
    CloseHandle(hProcess)
    return positions


def restore_positions_from_backup(listview):
    """Restaura posiciones desde el archivo de backup si existe."""
    positions = load_positions_from_file()
    if positions:
        count = get_item_count(listview)
        for i in range(min(len(positions), count)):
            move_icon(listview, i, positions[i][0], positions[i][1])
        enable_snap_to_grid(listview)
        delete_backup_file()
        return True
    return False


# =============================================================================
# INPUT
# =============================================================================

def get_mouse_screen_pos():
    pt = POINT()
    GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def is_key_pressed(vk):
    return user32.GetAsyncKeyState(vk) & 0x8000 != 0


def get_screen_size():
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


# =============================================================================
# MODOS
# =============================================================================

MODE_FLOATING = 0
MODE_FALLING = 1
MODE_LAUNCHED = 2
MODE_MATRIX = 3
MODE_CHAOS = 4


# =============================================================================
# PARTICLE
# =============================================================================

class IconParticle:
    def __init__(self, index, screen_w, screen_h, start_x=None, start_y=None):
        self.index = index
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.margin = 80
        
        if start_x is not None and start_y is not None:
            self.x = float(start_x)
            self.y = float(start_y)
        else:
            self.x = random.uniform(self.margin, screen_w - self.margin)
            self.y = random.uniform(self.margin, screen_h - self.margin)
        
        self.base_speed = random.uniform(40, 100)
        self.angle = random.uniform(0, 2 * math.pi)
        self.angle_speed = random.uniform(-0.3, 0.3)
        self.vx = 0.0
        self.vy = 0.0
        self.mode = MODE_FLOATING
        
        self.matrix_speed = random.uniform(200, 500)
        self.matrix_delay = 0.0
    
    def update_floating(self, dt, speed_mult):
        speed = self.base_speed * speed_mult
        self.angle += self.angle_speed * dt * speed_mult
        self.x += math.cos(self.angle) * speed * dt
        self.y += math.sin(self.angle) * speed * dt
        self._bounce()
    
    def update_falling(self, dt, gravity, floor_y, bounce, speed_mult):
        self.vy += gravity * dt * speed_mult
        self.y += self.vy * dt * speed_mult
        if self.y >= floor_y:
            self.y = floor_y
            self.vy = -self.vy * bounce
            if abs(self.vy) < 20:
                self.vy = 0
    
    def update_launched(self, dt, friction, speed_mult):
        self.vx *= (1.0 - friction * dt)
        self.vy *= (1.0 - friction * dt)
        self.x += self.vx * dt * speed_mult
        self.y += self.vy * dt * speed_mult
        self._bounce_velocity()
        if math.hypot(self.vx, self.vy) < 30:
            self.mode = MODE_FLOATING
            self.angle = math.atan2(self.vy, self.vx)
    
    def update_matrix(self, dt, speed_mult):
        if self.matrix_delay > 0:
            self.matrix_delay -= dt
            return
        self.y += self.matrix_speed * dt * speed_mult
        if self.y > self.screen_h + 50:
            self.y = -50
            self.x = random.uniform(self.margin, self.screen_w - self.margin)
            self.matrix_speed = random.uniform(200, 500)
            self.matrix_delay = random.uniform(0, 0.5)
    
    def update_chaos(self, dt, speed_mult, mx, my):
        """Huye del ratón."""
        # Calcular dirección opuesta al ratón
        dx = self.x - mx
        dy = self.y - my
        dist = math.hypot(dx, dy)
        
        if dist < 300 and dist > 0:  # Radio de huida
            # Normalizar y aplicar velocidad de huida
            flee_speed = 400 * speed_mult
            self.x += (dx / dist) * flee_speed * dt
            self.y += (dy / dist) * flee_speed * dt
        else:
            # Movimiento flotante normal cuando está lejos
            speed = self.base_speed * speed_mult
            self.angle += self.angle_speed * dt * speed_mult
            self.x += math.cos(self.angle) * speed * dt
            self.y += math.sin(self.angle) * speed * dt
        
        self._bounce()
    
    def _bounce(self):
        if self.x < self.margin:
            self.x = self.margin
            self.angle = math.pi - self.angle
        elif self.x > self.screen_w - self.margin:
            self.x = self.screen_w - self.margin
            self.angle = math.pi - self.angle
        if self.y < self.margin:
            self.y = self.margin
            self.angle = -self.angle
        elif self.y > self.screen_h - self.margin:
            self.y = self.screen_h - self.margin
            self.angle = -self.angle
        self.angle = self.angle % (2 * math.pi)
    
    def _bounce_velocity(self):
        if self.x < self.margin:
            self.x = self.margin
            self.vx = -self.vx * 0.7
        elif self.x > self.screen_w - self.margin:
            self.x = self.screen_w - self.margin
            self.vx = -self.vx * 0.7
        if self.y < self.margin:
            self.y = self.margin
            self.vy = -self.vy * 0.7
        elif self.y > self.screen_h - self.margin:
            self.y = self.screen_h - self.margin
            self.vy = -self.vy * 0.7
    
    def start_floating(self):
        self.mode = MODE_FLOATING
        self.angle = random.uniform(0, 2 * math.pi)
        self.angle_speed = random.uniform(-0.3, 0.3)
        self.base_speed = random.uniform(40, 100)
    
    def start_falling(self):
        self.mode = MODE_FALLING
        self.vy = random.uniform(-100, 100)
    
    def start_matrix(self):
        self.mode = MODE_MATRIX
        self.y = random.uniform(-500, 0)
        self.x = random.uniform(self.margin, self.screen_w - self.margin)
        self.matrix_speed = random.uniform(200, 500)
        self.matrix_delay = random.uniform(0, 2)
    
    def start_mode(self, mode):
        if mode == MODE_FLOATING:
            self.start_floating()
        elif mode == MODE_FALLING:
            self.start_falling()
        elif mode == MODE_MATRIX:
            self.start_matrix()
        elif mode == MODE_CHAOS:
            self.start_chaos()
    
    def start_chaos(self):
        self.mode = MODE_CHAOS
        self.angle = random.uniform(0, 2 * math.pi)
        self.angle_speed = random.uniform(-0.3, 0.3)
        self.base_speed = random.uniform(40, 100)
    
    def launch(self, vx, vy):
        self.mode = MODE_LAUNCHED
        self.vx = vx
        self.vy = vy


# =============================================================================
# ANIMACIÓN PRINCIPAL
# =============================================================================

def animate_floating_icons(mouse_influence_radius=300, min_speed_multiplier=0.1):
    screen_w, screen_h = get_screen_size()
    
    listview = get_desktop_listview()
    if not listview:
        return
    
    # Guardar posiciones originales
    original_positions = get_all_icon_positions(listview)
    
    # Guardar en archivo como backup
    save_positions_to_file(original_positions)
    
    disable_snap_to_grid(listview)
    
    count = get_item_count(listview)
    if count <= 0:
        delete_backup_file()
        return
    
    particles = [IconParticle(i, screen_w, screen_h) for i in range(count)]
    
    current_mode = MODE_FLOATING
    
    fps = 60.0
    dt_target = 1.0 / fps
    last_time = time.perf_counter()
    
    gravity = 1500.0
    floor_y = screen_h - 100
    bounce = 0.5
    launch_radius = 150
    launch_multiplier = 3.0
    friction = 2.0
    
    drag_start = None
    was_clicking = False
    
    key1_was = key2_was = key3_was = key4_was = False
    
    # Variables para cursor caótico
    chaos_mode_active = False
    cursor_x = float(screen_w // 2)
    cursor_y = float(screen_h // 2)
    cursor_angle = random.uniform(0, 2 * math.pi)
    cursor_angle_speed = random.uniform(-0.5, 0.5)
    cursor_speed = 150
    
    last_count = count
    check_interval = 0.5
    last_check_time = time.perf_counter()
    
    try:
        while True:
            if is_key_pressed(VK_CONTROL) and is_key_pressed(VK_ESCAPE):
                break
            
            now = time.perf_counter()
            dt = min(now - last_time, 0.1)
            last_time = now
            
            # Hotkeys
            key1 = is_key_pressed(VK_CONTROL) and is_key_pressed(VK_1)
            if key1 and not key1_was:
                current_mode = MODE_FLOATING
                chaos_mode_active = False
                for p in particles:
                    p.start_floating()
            key1_was = key1
            
            key2 = is_key_pressed(VK_CONTROL) and is_key_pressed(VK_2)
            if key2 and not key2_was:
                current_mode = MODE_FALLING
                chaos_mode_active = False
                for p in particles:
                    p.start_falling()
            key2_was = key2
            
            key3 = is_key_pressed(VK_CONTROL) and is_key_pressed(VK_3)
            if key3 and not key3_was:
                current_mode = MODE_MATRIX
                chaos_mode_active = False
                for p in particles:
                    p.start_matrix()
            key3_was = key3
            
            key4 = is_key_pressed(VK_CONTROL) and is_key_pressed(VK_4)
            if key4 and not key4_was:
                current_mode = MODE_CHAOS
                chaos_mode_active = True
                for p in particles:
                    p.start_chaos()
            key4_was = key4
            
            # Nuevos iconos
            if now - last_check_time >= check_interval:
                last_check_time = now
                disable_snap_to_grid(listview)
                
                current_count = get_item_count(listview)
                
                if current_count > 0 and current_count != last_count:
                    if current_count > last_count:
                        hProcess = open_listview_process(listview)
                        for i in range(last_count, current_count):
                            if hProcess:
                                pos = get_icon_position(listview, hProcess, i)
                                original_positions.append(pos)
                            else:
                                original_positions.append((50, 50))
                            
                            new_p = IconParticle(i, screen_w, screen_h)
                            new_p.start_mode(current_mode)
                            particles.append(new_p)
                        
                        if hProcess:
                            CloseHandle(hProcess)
                        
                        # Actualizar backup con nuevas posiciones
                        save_positions_to_file(original_positions)
                    else:
                        particles = particles[:current_count]
                        original_positions = original_positions[:current_count]
                        for i, p in enumerate(particles):
                            p.index = i
                        
                        # Actualizar backup
                        save_positions_to_file(original_positions)
                    
                    last_count = current_count
            
            # Input ratón
            mx, my = get_mouse_screen_pos()
            
            # Si modo chaos activo, mover cursor aleatoriamente
            if chaos_mode_active:
                cursor_angle += cursor_angle_speed * dt
                cursor_x += math.cos(cursor_angle) * cursor_speed * dt
                cursor_y += math.sin(cursor_angle) * cursor_speed * dt
                
                # Cambiar dirección aleatoriamente
                if random.random() < 0.02:
                    cursor_angle_speed = random.uniform(-0.5, 0.5)
                
                # Rebotar en bordes
                if cursor_x < 50:
                    cursor_x = 50
                    cursor_angle = math.pi - cursor_angle
                elif cursor_x > screen_w - 50:
                    cursor_x = screen_w - 50
                    cursor_angle = math.pi - cursor_angle
                if cursor_y < 50:
                    cursor_y = 50
                    cursor_angle = -cursor_angle
                elif cursor_y > screen_h - 50:
                    cursor_y = screen_h - 50
                    cursor_angle = -cursor_angle
                
                # Mover el cursor real
                SetCursorPos(int(cursor_x), int(cursor_y))
                mx, my = int(cursor_x), int(cursor_y)
            clicking = is_key_pressed(VK_LBUTTON)
            
            if clicking and not was_clicking:
                drag_start = (mx, my)
            elif not clicking and was_clicking and drag_start:
                dx, dy = mx - drag_start[0], my - drag_start[1]
                if math.hypot(dx, dy) > 20:
                    for p in particles:
                        if math.hypot(p.x - drag_start[0], p.y - drag_start[1]) < launch_radius:
                            p.launch(dx * launch_multiplier + random.uniform(-50, 50),
                                    dy * launch_multiplier + random.uniform(-50, 50))
                drag_start = None
            was_clicking = clicking
            
            # Update
            for p in particles:
                dist = math.hypot(p.x - mx, p.y - my)
                if dist < mouse_influence_radius:
                    t = dist / mouse_influence_radius
                    t = t * t * (3.0 - 2.0 * t)
                    speed_mult = min_speed_multiplier + (1.0 - min_speed_multiplier) * t
                else:
                    speed_mult = 1.0
                
                if p.mode == MODE_FLOATING:
                    p.update_floating(dt, speed_mult)
                elif p.mode == MODE_FALLING:
                    p.update_falling(dt, gravity, floor_y, bounce, speed_mult)
                elif p.mode == MODE_LAUNCHED:
                    p.update_launched(dt, friction, speed_mult)
                elif p.mode == MODE_MATRIX:
                    p.update_matrix(dt, speed_mult)
                elif p.mode == MODE_CHAOS:
                    p.update_chaos(dt, speed_mult, mx, my)
                
                move_icon(listview, p.index, p.x, p.y)
            
            elapsed = time.perf_counter() - now
            if dt_target - elapsed > 0:
                time.sleep(dt_target - elapsed)
    
    finally:
        # Restaurar posiciones
        final_count = get_item_count(listview)
        for i in range(min(len(original_positions), final_count)):
            move_icon(listview, i, *original_positions[i])
        enable_snap_to_grid(listview)
        
        # Eliminar backup (salida normal)
        delete_backup_file()


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    listview = get_desktop_listview()
    if not listview:
        sys.exit(1)
    
    # Si existe backup, restaurar primero
    if os.path.exists(get_backup_path()):
        restore_positions_from_backup(listview)
    
    disable_snap_to_grid(listview)
    animate_floating_icons(mouse_influence_radius=300, min_speed_multiplier=0.1)