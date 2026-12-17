# Pony Widgets

Авторский каталог виджетов для Pony Launcher. Пакеты публикует владелец `@ynoqpx`. GitHub Actions собирает статический каталог из ветки `main` и размещает его на GitHub Pages.

- [Страница магазина](https://ynoqpx.github.io/pony-widgets/)
- [Индекс каталога](https://ynoqpx.github.io/pony-widgets/index.json)

## Выпуск виджета

Добавьте каталог `widgets/<id>/<версия>/` и положите в него `widget.json` и ресурсы. Идентификатор использует строчные латинские буквы, цифры и дефисы. Версия состоит из трёх чисел, например `1.0.0`. Имя, описание и версия движка попадают в публичный каталог. Если добавить `preview.png`, оно публикуется рядом с пакетом.

```json
{
  "schemaVersion": 1,
  "id": "clock",
  "version": "1.0.0",
  "name": "Часы",
  "description": "Текущее время на домашнем экране",
  "minEngineVersion": 1,
  "view": {
    "type": "column",
    "children": [
      {"type": "text", "text": "Местное время", "color": "accent"},
      {"type": "clock", "size": 36, "bold": true}
    ]
  }
}
```

Проверьте каталог локально с Python 3.11 или новее. Выберите пустой выходной каталог.

```sh
python3 tools/build_catalog.py --output dist
```

После отправки изменений в `main` откройте [Actions](https://github.com/ynoqpx/pony-widgets/actions). Сборка проверяет метаданные и пути, собирает ZIP для каждой версии и записывает относительный URL, размер и SHA-256 в `index.json`. Для обновления содержимого виджета создайте каталог новой версии.

Формат плитки v1 поддерживает `row`, `column`, `text`, местные `clock` и `date`, `battery` и `space`. Палитра `style` содержит цвета `background`, `foreground`, `accent` в формате `#RRGGBB`. Пример рабочего пакета находится в [widgets/clock/1.0.0](widgets/clock/1.0.0/widget.json).

Движок v2 добавляет поверхности `surface: app` и `surface: panel`. Они открываются через поиск, а панели также доступны в панели Pony. Для них укажите `minEngineVersion: 2`. С этой же версией доступны `progress` с `value` от 0 до 100 или `source: battery`, и `button` с `text` и действием `arch`, `files` или `store`.

На телефоне черновик можно выпустить из песочницы Pony. В настройках ключей автора укажите fine-grained GitHub token аккаунта `ynoqpx`, выданный на этот репозиторий с доступом **Contents: Read and write**. Кнопка публикации создаёт новый файл версии в `main` и запускает тот же GitHub Actions.
