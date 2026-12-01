import time
from machine import Pin, time_pulse_us
import neopixel

# --- Hardware Configuration ---
NUM_LEDS = 8
LED_PIN = 4

HORIZ_TRIG_PIN = 5
HORIZ_ECHO_PIN = 18

VERT_TRIG_PIN = 19
VERT_ECHO_PIN = 21

# --- Gesture Distance Ranges (cm) ---
HORIZ_MIN_CM = 5.0    # Nearest hand -> full 8 LEDs at max brightness
HORIZ_MAX_CM = 65.0   # Farthest hand -> 0 LEDs lit

VERT_MIN_CM = 5.0     # Lowest / closest vertical position -> hue 0.0
VERT_MAX_CM = 45.0    # Highest / farthest vertical position -> hue 1.0

MAX_BRIGHTNESS = 255  # Cap lower (e.g., 128) if powering ring directly from USB/ESP32
SMOOTHING = 0.35      # 0.0 (heavy smoothing) to 1.0 (instant, no smoothing)

ring = neopixel.NeoPixel(Pin(LED_PIN, Pin.OUT), NUM_LEDS)


class UltrasonicSensor:
    def __init__(self, trig_pin, echo_pin, max_cm=100.0):
        self.trig = Pin(trig_pin, Pin.OUT)
        self.echo = Pin(echo_pin, Pin.IN)
        self.trig.value(0)
        # Round-trip timeout in microseconds (~58.2 us per cm)
        self.timeout_us = int(max_cm * 2 * 29.1) + 2000

    def read_cm(self):
        self.trig.value(0)
        time.sleep_us(5)
        self.trig.value(1)
        time.sleep_us(10)
        self.trig.value(0)

        duration_us = time_pulse_us(self.echo, 1, self.timeout_us)
        if duration_us <= 0:
            return None

        # Speed of sound ~0.0343 cm/us; divide by 2 for round trip
        return (duration_us * 0.0343) / 2.0


def clamp(val, low, high):
    if val < low:
        return low
    if val > high:
        return high
    return val


def hsv_to_rgb(h, s, v):
    """Convert h in [0.0, 1.0), s in [0.0, 1.0], v in [0.0, 255.0] to (r, g, b)."""
    h = h % 1.0
    i = int(h * 6.0)
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    sector = i % 6

    if sector == 0:
        r, g, b = v, t, p
    elif sector == 1:
        r, g, b = q, v, p
    elif sector == 2:
        r, g, b = p, v, t
    elif sector == 3:
        r, g, b = p, q, v
    elif sector == 4:
        r, g, b = t, p, v
    else:
        r, g, b = v, p, q

    return int(r), int(g), int(b)


def main():
    print("runnung main...")
    
    horiz_sensor = UltrasonicSensor(HORIZ_TRIG_PIN, HORIZ_ECHO_PIN, max_cm=HORIZ_MAX_CM + 20)
    vert_sensor = UltrasonicSensor(VERT_TRIG_PIN, VERT_ECHO_PIN, max_cm=VERT_MAX_CM + 20)

    smooth_progress = 0.0
    smooth_hue = 0.0

    while True:
        # 1. Read horizontal distance and map to progressive LED count + intensity
        d_horiz = horiz_sensor.read_cm()
        if d_horiz is not None:
            norm_h = (HORIZ_MAX_CM - clamp(d_horiz, HORIZ_MIN_CM, HORIZ_MAX_CM)) / (
                HORIZ_MAX_CM - HORIZ_MIN_CM
            )
            target_progress = norm_h * NUM_LEDS
            smooth_progress = (SMOOTHING * target_progress) + (
                (1.0 - SMOOTHING) * smooth_progress
            )

        # Stagger reads slightly to reduce ultrasonic cross-talk
        time.sleep_ms(30)

        # 2. Read vertical distance and map to full HSV color spectrum
        d_vert = vert_sensor.read_cm()
        if d_vert is not None:
            norm_v = (clamp(d_vert, VERT_MIN_CM, VERT_MAX_CM) - VERT_MIN_CM) / (
                VERT_MAX_CM - VERT_MIN_CM
            )
            smooth_hue = (SMOOTHING * norm_v) + ((1.0 - SMOOTHING) * smooth_hue)

        # 3. Compute each LED's brightness and color
        full_count = int(smooth_progress)
        partial_level = smooth_progress - full_count

        for i in range(NUM_LEDS):
            if i < full_count:
                level = 1.0
            elif i == full_count and full_count < NUM_LEDS:
                level = partial_level
            else:
                level = 0.0

            brightness = level * MAX_BRIGHTNESS
            if brightness <= 0.5:
                ring[i] = (0, 0, 0)
            else:
                ring[i] = hsv_to_rgb(smooth_hue, 1.0, brightness)

        ring.write()
        time.sleep_ms(30)

if __name__ == "__main__":
    main()