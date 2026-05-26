# Импорт необходимых библиотек и модулей
import flet as ft                  # Фреймворк для создания пользовательского интерфейса
from ui.styles import AppStyles    # Импорт стилей приложения
import asyncio                     # Библиотека для асинхронного программирования
from utils.cache import ChatCache               # Импорт баз данных приложения
from api.openrouter import OpenRouterClient     # Импорт проверки валидности ключа
import random # Библиотека для рандомной генерации ключа


class MessageBubble(ft.Container):
    """
    Компонент "пузырька" сообщения в чате.
    
    Наследуется от ft.Container для создания стилизованного контейнера сообщения.
    Отображает сообщения пользователя и AI с разными стилями и позиционированием.
    
    Args:
        message (str): Текст сообщения для отображения
        is_user (bool): Флаг, указывающий, является ли это сообщением пользователя
    """
    def __init__(self, message: str, is_user: bool):
        # Инициализация родительского класса Container
        super().__init__()
        
        # Настройка отступов внутри пузырька
        self.padding = 10
        
        # Настройка скругления углов пузырька
        self.border_radius = 10
        
        # Установка цвета фона в зависимости от отправителя:
        # - Синий для сообщений пользователя
        # - Серый для сообщений AI
        self.bgcolor = ft.Colors.BLUE_700 if is_user else ft.Colors.GREY_700
        
        # Установка выравнивания пузырька:
        # - Справа для сообщений пользователя
        # - Слева для сообщений AI
        self.alignment = ft.alignment.center_right if is_user else ft.alignment.center_left
        
        # Настройка внешних отступов для создания эффекта диалога:
        # - Отступ слева для сообщений пользователя
        # - Отступ справа для сообщений AI
        # - Небольшие отступы сверху и снизу для разделения сообщений
        self.margin = ft.margin.only(
            left=50 if is_user else 0,      # Отступ слева
            right=0 if is_user else 50,      # Отступ справа
            top=5,                           # Отступ сверху
            bottom=5                         # Отступ снизу
        )
        
        # Создание содержимого пузырька
        self.content = ft.Column(
            controls=[
                # Текст сообщения с настройками отображения
                ft.Text(
                    value=message,                    # Текст сообщения
                    color=ft.Colors.WHITE,            # Белый цвет текста
                    size=16,                         # Размер шрифта
                    selectable=True,                 # Возможность выделения текста
                    weight=ft.FontWeight.W_400       # Нормальная толщина шрифта
                )
            ],
            tight=True  # Плотное расположение элементов в колонке
        )


class ModelSelector(ft.Dropdown):
    """
    Выпадающий список для выбора AI модели с функцией поиска.
    
    Наследуется от ft.Dropdown для создания кастомного выпадающего списка
    с дополнительным полем поиска для фильтрации моделей.
    
    Args:
        models (list): Список доступных моделей в формате:
                      [{"id": "model-id", "name": "Model Name"}, ...]
    """
    def __init__(self, models: list):
        # Инициализация родительского класса Dropdown
        super().__init__()
        
        # Применение стилей из конфигурации к компоненту
        for key, value in AppStyles.MODEL_DROPDOWN.items():
            setattr(self, key, value)
            
        # Настройка внешнего вида выпадающего списка
        self.label = None                    # Убираем текстовую метку
        self.hint_text = "Выбор модели"      # Текст-подсказка
        
        # Создание списка опций из предоставленных моделей
        self.options = [
            ft.dropdown.Option(
                key=model['id'],             # ID модели как ключ
                text=model['name']           # Название модели как отображаемый текст
            ) for model in models
        ]
        
        # Сохранение полного списка опций для фильтрации
        self.all_options = self.options.copy()
        
        # Установка начального значения (первая модель из списка)
        self.value = models[0]['id'] if models else None
        
        # Создание поля поиска для фильтрации моделей
        self.search_field = ft.TextField(
            on_change=self.filter_options,        # Функция обработки изменений
            hint_text="Поиск модели",            # Текст-подсказка в поле поиска
            **AppStyles.MODEL_SEARCH_FIELD       # Применение стилей из конфигурации
        )

    def filter_options(self, e):
        """
        Фильтрация списка моделей на основе введенного текста поиска.
        
        Args:
            e: Событие изменения текста в поле поиска
        """
        # Получение текста поиска в нижнем регистре
        search_text = self.search_field.value.lower() if self.search_field.value else ""
        
        # Если поле поиска пустое - показываем все модели
        if not search_text:
            self.options = self.all_options
        else:
            # Фильтрация моделей по тексту поиска
            # Ищем совпадения в названии или ID модели
            self.options = [
                opt for opt in self.all_options
                if search_text in opt.text.lower() or search_text in opt.key.lower()
            ]
        
        # Обновление интерфейса для отображения отфильтрованного списка
        e.page.update()

class Authorization:
    """ 
    Класс для отображения окна аутентификации
    
    Создает два режима
    - Первый вход: запрос API ключа, проверка баланса и генерации 4-значного PIN c cохранением в БД
    - При повторном входе, запрашивает PIN, проверяет его и при успехе вызывает on_succes
    
    Так же добавляет кнопку "Сброс ключа", которая очищает данные аутентификации и переводит приложение  в режим
    первого входа
    """
    
    def __init__(self, page: ft.Page, on_success):
        """ 
        Инициализация окна аутентификации
        
        Args:
            page (ft.Page): Объект страницы Flet
            on_succes (callable): Функция без аргументов, вызывается после успешного входа.
        """
        self.page = page # Страница flet
        self.on_success  = on_success # Колбэк успешной аутентификации
        self.cache = ChatCache() # Экземпляр класса для работы с Бд
        self.openrouter = OpenRouterClient() # Экземпляр класса для проверки валидности ключа и баланса
        
        # Проверка есть ли уже сохранненый API-ключ
        if  self.cache.get_api_key() is None:
            # Если ключа нет, первый запуск
            self.first_open()
        else:
            # Ключ есть, запрос PIN
            self.pin_entry()
    
    def first_open(self):
        """
        Отображает экран для ввода API-ключа.
        Пользователь вводит ключ, нажимает кнопку "проверить"
        При успешной проверке (валидный ключ, баланс не отрицательный)
        Генерирует случайный 4-х значный PIN и сохраняет его вместе с API в базу данных
        Так же выводит этот PIN на экран.
        После закрытия сообщения с PIN вызывает on_success/
        """
        self.page.title = "Аутентификация, первый вход"
        
        # Создаем поле для ввода API-ключа
        key_field = ft.TextField(
            label="API-ключ",
            password=True,
            can_reveal_password=True,
            width=400,
            hint_text="Введите ваш API-ключ"
        )
        
        # Текст для отображения статуса ошибки или успеха
        status_text = ft.Text("", color=ft.Colors.RED_400)
        
        # Кнопка отправки ключа на проверку
        check_bth = ft.ElevatedButton("Проверить и продолжить")
        
        # Обработка нажатия кнопки
        async def on_submit(e):
            # На время проверки кнопка блокируется
            check_bth.disabled = True
            check_bth.text = "Проверка..."
            self.page.update()
            
            # Проверяем ключ
            api_key = key_field.value.strip()
            if not api_key:
                # Пустой ключ - ошибка
                status_text.value = "Введите API-ключ"
                status_text.color = ft.Colors.RED_400
                check_bth.disabled = False
                check_bth.text = "Проверить и продолжить"
                self.page.update()
                return
            
            
            # Выполняем проверку ключа через метод в OpenRouterClient
            # run_in_executor что бы не блокировать цикл
            
            loop = asyncio.get_event_loop()
            succes, msg = await loop.run_in_executor(
                None,
                self.openrouter.verify_api_key,
                api_key
            )
            if not succes:
                # Ошибка, неверный ключ или отрицательный баланс
                status_text.value = msg
                status_text.color = ft.Colors.RED_400
                check_bth.disabled = False
                check_bth.text = "Проверить и продолжить"
                self.page.update()
                return
            
            # Генерируем 4-х значный PIN 
            pin = str(random.randint(1000, 9999))
            # Сохраняем ключ и PIN в базе данных
            self.cache.save_auth(api_key, pin)
            
            # Показываем диалог с сгенерированным ключом для пользователя
            dialog = ft.AlertDialog(
                title= ft.Text("Успешная авторизация"),
                content = ft.Column([
                    ft.Text("Ваш PIN-код для последующих входов:"),
                    ft.Text(pin, size=32, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_400),
                    ft.Text("Сохраните его, при потере PIN-кода, потребуется новая авторизация ")
                ]),
                actions = [
                    ft.TextButton("OK", on_click=lambda _ : self.close_dialog_and_continue(dialog)),
                ],
            )
            self.page.dialog = dialog
            dialog.open = True
            self.page.update()
        
        # Привязываем обработчик к кнопке
        check_bth.on_click = on_submit   
        
        # Создаем контейнер с центрироваемым содержимым
        container = ft.Container(
            content= ft.Column([
                ft.Text("Добро пожаловать!", size=24, weight=ft.FontWeight.BOLD),
                ft.Text("Для первого входа необходим API-ключ openrouter."),
                key_field,
                status_text,
                check_bth,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=20,
            ),
            alignment=ft.alignment.center,
            expand=True
        )
        self.page.add(container)
        
    def close_dialog_and_continue(self, dialog):
        """ 
        Закрывае диалог  с PIN и вызывает on_success для перехода к приложению
        
        Args:
            dialog (ft.AlterDialog): Диалоговое окно, для закрытия
        """
        dialog.open = False
        self.page.dialog = None
        self.on_success()
    
    def pin_entry(self):
        """ 
        Отображает экран для ввода PIN-кода.
        
        Пользователь должен ввести 4 цифры. Если они совпадут с сохраненным хешем
        вызывается on_success. Иначе ошибка
        Так же кнопка "Сбросить ключ", которая удалит данные аутентификации и переключит на экран
        первого входа
        """
        self.page.title = "Аутентификация - Введите 4-х значный PIN-код"
        
        # Поле ввода PIN-кода
        pin_field = ft.TextField(
            label="PIN-код",
            password=True,
            can_reveal_password=True,
            width=200,
            hint_text="4 цифры",
            max_length=4,
            input_filter=ft.InputFilter(r"[0-9]")
        )
        
        # Текст для ошибки
        error_text = ft.Text("", color=ft.Colors.RED_400)
        
        # Кнопка входа и сброса
        check_bth = ft.ElevatedButton("Войти")
        reset_bth = ft.ElevatedButton("Сброс ключа")
        
        # Проверка PIN-кода
        async def check_pin(e):
            pin = pin_field.value.strip()
            # Валидация: 4 символа
            if not pin or not pin.isdigit() or len(pin) != 4:
                error_text.value = "PIN-код должен содержать 4 цифры"
                error_text.color = ft.Colors.RED_400
                self.page.update()
                return
            
            # Блок кнопки на время проверки
            check_bth.disabled = True
            self.page.update()
            
            # Cравниваем введеный ключ с хешем в БД
            if self.cache.check_pin(pin):
                # Верный, запуск приложения
                self.on_success()
            else:
                # Неверный пин
                error_text.value = "Неверный PIN-код"
                error_text.color = ft.Colors.RED_400
                check_bth.disabled = False
                self.page.update()
        
        def reset_key(e):
            """Удаляем запись аутентификации из БД"""
            self.cache.clear_auth()
            # Очищаем страницу и включаем вход с регистрацией  ключа
            self.page.clean()
            self.first_open()
        
        # Обработчики кнопок
        check_bth.on_click = check_pin
        reset_bth.on_click = reset_key
        
        # Создаем контейнер 
        container = ft.Container(
            content=ft.Column([
                ft.Text("Вход в приложение", size=24, weight=ft.FontWeight.BOLD),
                pin_field,
                error_text,
                ft.Row(
                    [check_bth, reset_bth],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=20
                ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=20
            ),
            alignment=ft.alignment.center,
            expand=True,
        )
        self.page.add(container)