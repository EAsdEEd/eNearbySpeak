from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict
import uvicorn
import requests
import time
import threading
import pygame
import os

# Настройки сервера
SERVER_PORT = 8000
SERVER_HOST = "127.0.0.1"
BASE_URL = f"http://{SERVER_HOST}:{SERVER_PORT}"


# Хранилище чатов (на сервере)
chats: Dict[float, List[Dict]] = {}

# Пути к звуковым файлам (в папке программы)
SOUND_CONNECTED = os.path.join("sounds", "Frequency-connected.ogg")
SOUND_CREATED = os.path.join("sounds", "Frequency-created.ogg")
SOUND_RECONNECTED = os.path.join("sounds", "Frequency-reconnected.ogg")


# Инициализация FastAPI
app = FastAPI()

# Модель сообщения
class Message(BaseModel):
    sender: str
    text: str

# Серверные роуты
@app.post("/chat/{frequency}/send")
def send_message(frequency: float, message: Message):
    if not 1.00 <= frequency <= 100.00:
        raise HTTPException(status_code=400, detail="Частота должна быть от 1.00 до 100.00")
    if frequency not in chats:
        chats[frequency] = []
    chats[frequency].append({
        "sender": message.sender,
        "text": message.text,
        "timestamp": time.time()
    })
    return {"status": "ok", "message": message}

@app.get("/chat/{frequency}/messages")
def get_messages(frequency: float):
    if not 1.00 <= frequency <= 100.00:
        raise HTTPException(status_code=400, detail="Частота должна быть от 1.00 до 100.00")
    return chats.get(frequency, [])

# Клиентская логика
def start_client():
    print("Добро пожаловать в eNearbyChat!")
    sender = input("Ваше имя: ").strip()
    if not sender:
        print("Имя не может быть пустым!")
        return

    frequency = None

    def connect_to_frequency(freq, is_reconnect=False):
        """Подключение к частоте. Воспроизводит звук в зависимости от типа подключения."""
        nonlocal frequency
        frequency = freq
        print(f"\nПодключение к частоте {frequency:.2f}...")
        time.sleep(1)

        # Переинициализация pygame mixer при каждом подключении
        if pygame.mixer.get_init():
            pygame.mixer.quit()
        pygame.mixer.init()

        try:
            response = requests.get(f"{BASE_URL}/chat/{frequency}/messages", timeout=5)
            response.raise_for_status()
            messages = response.json()

            if messages:
                print(f"Успешно подключено к частоте {frequency:.2f}")
                sound = SOUND_RECONNECTED if is_reconnect else SOUND_CONNECTED
            else:
                print(f"Создана новая точка на частоте {frequency:.2f}")
                sound = SOUND_CREATED


            # Проверка существования звукового файла
            if not os.path.exists(sound):
                print(f"Звук не найден: {sound}. Пропускаем воспроизведение.")
            else:
                # Воспроизведение звука
                pygame.mixer.music.load(sound)
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    time.sleep(0.1)


            print("Чат подключён:")
            print("/commands — посмотреть команды")


        except requests.exceptions.RequestException as e:
            print(f"Ошибка подключения: {e}. Проверьте сервер.")
            return False
        return True

    # Ввод начальной частоты
    while True:
        try:
            freq_input = input("Частота (1.00–100.00): ").strip()
            freq = float(freq_input)
            if 1.00 <= freq <= 100.00:
                freq = round(freq, 2)
                if connect_to_frequency(freq, is_reconnect=False):
                    break
            else:
                print("Ошибка: частота должна быть от 1.00 до 100.00.")
        except ValueError:
            print("Ошибка: введите число (например, 42.50).")

    # Основной цикл чата
    last_message_count = 0  # Для отслеживания новых сообщений


    while True:
        try:
            text = input("> ").strip()

            # Обработка команд
            if text.lower() == "/exit":
                print("Выход из чата...")
                break

            elif text.lower() == "/reconnect":
                if frequency is not None:
                    print(f"Переподключение к частоте {frequency:.2f}...")
                    if connect_to_frequency(frequency, is_reconnect=True):
                        last_message_count = 0  # Сброс счётчика после переподключения
                        continue
                    else:
                        print("Не удалось переподключиться.")
                else:
                    print("Частота не задана. Используйте /change frequency.")

            elif text.lower() == "/commands":
                print("Доступные команды:")
                print("  /change frequency — сменить частоту")
                print("  /reconnect — переподключиться")
                print("  /exit — выход")
                print("  /commands — справка")

            elif text.lower().startswith("/change frequency"):
                try:
                    new_freq_input = text.split()[-1]
                    new_freq = float(new_freq_input)  # Исправлено: было new_freqinput
                    if 1.00 <= new_freq <= 100.00:
                        new_freq = round(new_freq, 2)
                        if connect_to_frequency(new_freq, is_reconnect=False):
                            last_message_count = 0
                            continue
                        else:
                            print("Не удалось подключиться.")
                    else:
                        print("Частота должна быть от 1.00 до 100.00.")
                except (ValueError, IndexError):
                    print("Укажите частоту (например, /change frequency 42.50).")


            elif not text:
                continue

            else:  # Отправка сообщения
                try:
                    response = requests.post(
                        f"{BASE_URL}/chat/{frequency}/send",
                        json={"sender": sender, "text": text},
                        timeout=5
                    )
                    if response.status_code == 200:
                        print("Сообщение отправлено!")
                    else:
                        print(f"Ошибка: {response.status_code} — {response.text}")
                except requests.exceptions.RequestException as e:
                    print(f"Ошибка отправки: {e}")

            # Получение и вывод новых сообщений (без дублирования)
            try:
                response = requests.get(f"{BASE_URL}/chat/{frequency}/messages", timeout=5)
                response.raise_for_status()
                messages = response.json()
                # Выводим только новые сообщения
                if len(messages) > last_message_count:
                    for msg in messages[last_message_count:]:
                        if msg["sender"] != sender:  # Не дублируем своё сообщение
                            print(f"[{msg['sender']}] {msg['text']}")
                    last_message_count = len(messages)
            except requests.exceptions.RequestException as e:
                print(f"Не удалось получить сообщения: {e}")


        except (KeyboardInterrupt, EOFError):
            break
        time.sleep(0.5)

# Запуск сервера и клиента
if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "server":
        print(f"Сервер запущен на {BASE_URL}")
        uvicorn.run(app, host=SERVER_HOST, port=SERVER_PORT, log_level="info")
    else:
        print("Запускаем встроенный сервер...")
        server_thread = threading.Thread(
            target=lambda: uvicorn.run(
                app,
                host=SERVER_HOST,
                port=SERVER_PORT,
                log_level="warning"
            )
        )
        server_thread.daemon = True
        server_thread.start()

        # Ждём 2 секунды, чтобы сервер успел запуститься
        time.sleep(2)
        
        # Запускаем клиентскую часть
        start_client()