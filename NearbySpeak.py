import sys
import asyncio
sys.coinit_flags = 0
from bleak import BleakScanner
async def scan_bluetooth():
    devices = await BleakScanner.discover()
    for d in devices:
        print(d.name, d.address)
asyncio.run(scan_bluetooth())
import hashlib
import uuid
import pygame
from bleak import BleakClient, BleakScanner, BleakError
import os  # добавлен импорт для работы с путями

# Настройки
SOUND_DIR = "F:/Медиа/eNearbyNetwork/"  # Исправлен путь (слэши в стиле Python)
CHAR_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # Характеристика для чата


# Инициализация звука
pygame.mixer.init()


async def play_sound(filename):
    try:
        # Формируем полный путь к файлу
        full_path = os.path.join(SOUND_DIR, filename)
        
        # Проверяем существование файла
        if not os.path.exists(full_path):
            print(f"Ошибка: файл не найден: {full_path}")
            return
        
        pygame.mixer.music.load(full_path)
        pygame.mixer.music.play()
        
        while pygame.mixer.music.get_busy():
            await asyncio.sleep(0.1)
            
    except pygame.error as e:
        print(f"Ошибка pygame при воспроизведении {filename}: {e}")
    except Exception as e:  # Обработка других возможных ошибок
        print(f"Неожиданная ошибка при воспроизведении {filename}: {e}")

def validate_and_format_frequency(freq_str):
    """Проверяет и нормализует частоту."""
    try:
        if '.' not in freq_str:
            freq_str += ".00"
        else:
            freq_str = freq_str[:freq_str.find('.') + 3]  # Оставляем 2 знака после точки
        freq = float(freq_str)
        return round(freq, 2) if 1.00 <= freq <= 100.00 else None
    except ValueError:
        return None

def generate_service_uuid(frequency):
    """Создаёт UUID сервиса из частоты."""
    key = f"freq_{frequency:.2f}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, key))

async def scan_for_point(target_uuid, timeout=10):
    """Искать точку (сервер) с заданным UUID."""
    try:
        devices = await BleakScanner.discover(timeout=timeout)
        for device in devices:
            if device.metadata.get("uuids", []):
                if target_uuid in device.metadata["uuids"]:
                    return device
    except Exception as e:
        print(f"Ошибка при сканировании устройств: {e}")
        return None

async def join_frequency(frequency, service_uuid):
    """Попытка подключиться к точке на заданной частоте."""
    point = await scan_for_point(service_uuid)
    if not point:
        await create_point(frequency, service_uuid)
        return

    try:
        async with BleakClient(point.address, timeout=10.0) as client:
            await client.connect()
            await play_sound("Frequency-connected.ogg")
            print(f"Успешно подключено к частоте {frequency:.2f}")

            print("Введите сообщения (exit — выход):")
            while True:
                msg = input("> ")
                if msg.lower() == "exit":
                    break
                await client.write_gatt_char(CHAR_UUID, msg.encode('utf-8'))
                try:
                    response = await client.read_gatt_char(CHAR_UUID)
                    if response:
                        print(f"< {response.decode('utf-8', errors='ignore')}")
                except Exception as e:
                    print(f"Ошибка чтения данных: {e}")
    except BleakError as e:
        print(f"Ошибка при подключении к частоте {frequency:.2f}: {e}")
    except Exception as e:
        print(f"Непредвиденная ошибка при работе с устройством: {e}")

async def create_point(frequency, service_uuid):
    """Создать точку (сервер) на заданной частоте."""
    await play_sound("Frequency-created.ogg")
    print(f"Успешно создана точка на частоте {frequency:.2f}")
    await asyncio.sleep(30)  # Имитация работы сервера


async def main():
    while True:
        freq_input = input("Выберите частоту 01.00 – 100.00: ")
        frequency = validate_and_format_frequency(freq_input)
        if frequency is not None:
            break
        print("Ошибка: частота должна быть в диапазоне 01.00 – 100.00. Используйте формат: XX, XX.X или XX.XX")

    service_uuid = generate_service_uuid(frequency)
    await join_frequency(frequency, service_uuid)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Программа завершена по запросу пользователя.")
    except Exception as e:
        print(f"Произошла непредвиденная ошибка: {e}")
