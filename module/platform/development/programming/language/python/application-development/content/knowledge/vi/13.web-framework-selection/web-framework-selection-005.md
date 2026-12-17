# Tích hợp cấu hình, extension, cơ sở dữ liệu và hook dọn tài nguyên khi Flask gặp lỗi

> **Trọng tâm bài học:** Tổ chức cấu hình, extension và tài nguyên theo đúng vòng đời để một API Flask vẫn nhất quán khi request, CLI hoặc truy cập DB thất bại. **Nguyên tắc cốt lõi:** Nạp cấu hình trước khi khởi tạo extension, để dịch vụ quyết định commit/rollback và để teardown chỉ dọn tài nguyên, không suy đoán thành công nghiệp vụ từ đối số lỗi.

## Mục tiêu học tập

- Phân biệt vòng đời application instance, application context, giao dịch nghiệp vụ và tài nguyên cục bộ.
- Thiết kế application factory có thứ tự ưu tiên cấu hình rõ ràng và từ chối cấu hình DB không hợp lệ trước `init_app`.
- Tích hợp extension SQLite lấy kết nối theo nhu cầu, dùng lại trong context và đóng an toàn khi context kết thúc.
- Kiểm chứng tính nguyên tử của hai thao tác ghi khi có lỗi đã xử lý, lỗi chưa xử lý và lỗi cleanup.
- Áp dụng cùng quy ước sở hữu tài nguyên cho HTTP, CLI, tác vụ nền và extension ORM.

## Bối cảnh và phạm vi

Một API Flask trả được JSON chưa chắc đã là một ứng dụng có thể vận hành lâu dài. Lỗi thường xuất hiện ở đường nối giữa các thành phần: extension đọc cấu hình quá sớm, kết nối cơ sở dữ liệu bị dùng chung giữa request, giao dịch bị lưu dù nghiệp vụ thất bại, hoặc hook dọn tài nguyên làm mất dấu lỗi ban đầu.

Bài này thuộc chương **Lựa chọn framework web** của nội dung xây dựng và phát hành ứng dụng Python. Mục đích không phải so sánh cú pháp route, mà là đánh giá và tổ chức phần tích hợp mà một dịch vụ Flask thực tế phải chịu trách nhiệm: cấu hình theo môi trường, khởi tạo extension, quản lý kết nối, quyết định commit/rollback, xử lý lỗi HTTP và đóng tài nguyên. Cùng một thiết kế còn phải dùng được từ lệnh quản trị và bộ kiểm thử, không chỉ từ request web.

Ví dụ xuyên suốt là API ghi chú. Mỗi lần tạo ghi chú phải lưu cả ghi chú và một sự kiện `created` trong cùng giao dịch. Ta dùng một extension SQLite nhỏ do ứng dụng định nghĩa để thấy rõ cơ chế; cuối bài đối chiếu với Flask-SQLAlchemy. Mã minh họa sử dụng **Python 3.12 trở lên** vì có tham số `sqlite3.connect(..., autocommit=...)`, và API Flask 3.1. Các đoạn mã là nội dung để người học tạo trong dự án riêng, không phải một ứng dụng production đã được kiểm thử hoặc triển khai sẵn.

## Tách bốn vòng đời trước khi viết hook

Đừng dùng một khái niệm “kết thúc ứng dụng” cho mọi việc. Có ít nhất bốn vòng đời khác nhau:

| Vòng đời | Ví dụ | Chủ thể chịu trách nhiệm |
| --- | --- | --- |
| Thiết lập một application instance | Nạp cấu hình, đăng ký extension, blueprint và handler | Application factory |
| Một application context | Kết nối lấy qua `g`, session ORM theo context | Extension hoặc lớp quản lý tài nguyên |
| Một giao dịch nghiệp vụ | Tạo ghi chú và ghi sự kiện cùng thành công | Hàm dịch vụ hoặc unit of work |
| Một khối sử dụng cục bộ | Cursor, file mở trong một hàm | `with`, `try/finally` trong hàm đó |

**Application factory** là hàm tạo đối tượng Flask đã cấu hình xong. Nó cho phép tạo app kiểm thử và app thật với cấu hình khác nhau mà không phải thay biến toàn cục. Extension nên được tạo độc lập, rồi gắn vào app bằng `init_app(app)`, thay vì giữ một app duy nhất ngay tại thời điểm import. Đây là mẫu được tài liệu Flask khuyến nghị. [Application Factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/).

Một request thông thường có request context và application context tương ứng. `request` đại diện dữ liệu HTTP; `current_app` trỏ tới app đang hoạt động; `g` là nơi giữ dữ liệu theo application context. `g` không phải bộ nhớ dùng chung cho mọi người dùng, cũng không phải nơi lưu dữ liệu bền vững. Khi tự mở một `app.app_context()` dài hơn một request, tài nguyên trên `g` cũng có thể sống lâu hơn dự kiến. [The Application Context](https://flask.palletsprojects.com/en/stable/appcontext/).

Từ đó suy ra một nguyên tắc thiết kế:

> Factory lắp ghép thành phần. Dịch vụ quyết định giao dịch. Handler tạo phản hồi lỗi. Teardown giải phóng tài nguyên còn lại.

Không giao cả bốn nhiệm vụ cho một hook cuối request.

### Hook nào làm việc gì?

| Điểm tích hợp | Công việc phù hợp | Không nên dùng để |
| --- | --- | --- |
| `before_request` | Xác thực, gắn thông tin request, kiểm tra điều kiện sớm | Khởi tạo lại extension hoặc migration |
| `after_request` | Điều chỉnh response, thêm header | Làm điểm đóng kết nối bắt buộc duy nhất |
| `errorhandler` | Chuyển một lỗi thành HTTP response phù hợp | Quyết định thay mọi dịch vụ có commit hay không |
| `teardown_request` | Dọn tài nguyên có phạm vi request | Trả response mới |
| `teardown_appcontext` | Dọn tài nguyên gắn với application context | Commit nghiệp vụ chỉ vì không nhận được exception |

Teardown gắn với việc context được tháo, nên vẫn có ý nghĩa khi xử lý request thất bại. Nó cũng cần hoạt động khi một bước khởi tạo trước đó chưa chạy. Không coi `after_request` là cơ chế thay thế cho `finally`; một lỗi trong chính quá trình hoàn tất response có thể phá vỡ chuỗi xử lý thông thường. [The Request Context](https://flask.palletsprojects.com/en/stable/reqcontext/).

Sơ đồ tư duy cho ví dụ:

```mermaid
flowchart TD
    A["Factory: mặc định, settings, môi trường, test config"] --> B["Kiểm tra cấu hình"]
    B --> C["Gắn extension; đăng ký route, handler, CLI"]
    C --> D["Request hoặc CLI mở application context"]
    D --> E{"Có cần DB không?"}
    E -->|Có| F["Mở kết nối theo nhu cầu; lưu trên g"]
    F --> G["Thực hiện giao dịch nghiệp vụ"]
    G --> H{"Hai thao tác ghi thành công?"}
    H -->|Có| I["Dịch vụ commit"]
    H -->|Không| J["Dịch vụ rollback; ném lại lỗi"]
    I --> K["Tạo response hoặc kết quả CLI"]
    J --> L["Handler HTTP hoặc đường báo lỗi CLI"]
    K --> M["Context kết thúc: lấy kết nối ra khỏi g"]
    L --> M
    E -->|Không| M
    M --> N["Nếu có kết nối: rollback phần chưa lưu; luôn thử close"]
```

## Nạp cấu hình trước khi gắn extension

Cấu hình phải có thứ tự ưu tiên rõ ràng. Trong ví dụ này, giá trị đến sau ghi đè giá trị trước:

1. Mặc định an toàn trong mã nguồn.
2. `settings.py` nằm trong instance folder, nếu có.
3. Biến môi trường mang tiền tố `NOTES_`.
4. Dictionary truyền trực tiếp cho factory, dành cho kiểm thử hoặc nơi gọi có kiểm soát.

`from_prefixed_env(prefix="NOTES")` đưa `NOTES_DATABASE` thành khóa `DATABASE`. Giá trị được thử phân tích như JSON, vì vậy `NOTES_SQLITE_TIMEOUT=2.5` có thể thành số thay vì chuỗi. Tuy nhiên, việc nạp được giá trị không thay thế kiểm tra kiểu và miền hợp lệ. Cấu hình cần nạp sớm, trước `init_app`, vì extension có thể đọc và lưu thiết lập ngay lúc khởi tạo. [Configuration Handling](https://flask.palletsprojects.com/en/stable/config/).

Các quyết định riêng của ví dụ:

- `DATABASE` phải là đường dẫn tuyệt đối tới một file SQLite. Không dùng `:memory:` vì mỗi kết nối độc lập thường sẽ có cơ sở dữ liệu bộ nhớ riêng, không phù hợp mẫu mở kết nối theo context này.
- `SQLITE_TIMEOUT` phải là số hữu hạn, dương. Đừng nhầm nó với timeout tổng của một HTTP request.
- Tạo thư mục lưu DB ở bước thiết lập. Không tự tạo bảng khi request đầu tiên đến.
- Giới hạn kích thước body để API mẫu không nhận dữ liệu không giới hạn.
- Không bật debug trong cấu hình triển khai. API này không dùng cookie session của Flask nên không cần đặt `SECRET_KEY` cho chức năng hiện tại; nếu bổ sung session hoặc extension cần khóa bí mật, phải cấp khóa từ nguồn bí mật và kiểm tra ngay khi khởi động.

Không ghi toàn bộ `app.config` vào log: khi thêm thông tin đăng nhập DB, API token hoặc khóa ký, cách debug này sẽ làm lộ bí mật. Khi dùng cùng factory cho CLI và WSGI server, cũng cần bảo đảm cả hai nhận cùng môi trường cấu hình, tránh lệnh khởi tạo chạy vào một DB nhưng web đọc DB khác.

## Ví dụ hoàn chỉnh: API ghi chú và extension SQLite

**Kịch bản đầu-cuối:** Một dịch vụ nội bộ nhận `POST /notes` với JSON `{"title":"Hoàn thiện cấu hình"}`. Bắt đầu bằng DB file mới chưa có bảng; lệnh CLI tạo schema, request hợp lệ tạo một hàng `notes` và một hàng `note_events`, sau đó GET đọc lại ghi chú. Gửi trùng tiêu đề phải trả 409 mà không thêm hàng nào; body có tiêu đề rỗng phải trả 400 trước khi mở DB. Sản phẩm gồm bốn file ứng dụng và file kiểm thử dưới đây, cùng lệnh cài đặt, khởi tạo và gọi API.

Cấu trúc dự án minh họa:

```text
notes-project/
├── notes_app/
│   ├── __init__.py
│   ├── database.py
│   ├── services.py
│   └── views.py
└── tests/
    └── test_lifecycle.py
```

Extension nội bộ dưới đây chủ ý nhỏ: nó không phải ORM, không có connection pool và không thực hiện migration. Đối tượng `store` dùng chung chỉ chứa hành vi. Nó không giữ `self.app` hay một kết nối sống chung cho mọi request. Các extension Flask thường cung cấp `init_app` và đọc thiết lập từ `app.config`; chi tiết lưu trạng thái và cleanup phải xem theo từng extension. [Extensions](https://flask.palletsprojects.com/en/stable/extensions/).

### Lớp sở hữu kết nối: `notes_app/database.py`

```python
import sqlite3
from contextlib import closing

from flask import current_app, g


_RESOURCE_KEY = "_notes_sqlite_connection"


def rollback_safely(connection):
    """Cố rollback nhưng không thay lỗi nghiệp vụ bằng lỗi cleanup."""
    try:
        connection.rollback()
    except Exception:
        current_app.logger.exception("database_rollback_failed")


class SQLiteStore:
    def init_app(self, app):
        if "notes_sqlite" in app.extensions:
            raise RuntimeError("SQLiteStore đã được đăng ký trên app này")
        app.extensions["notes_sqlite"] = self
        app.teardown_appcontext(self.close)

    def get(self):
        connection = g.get(_RESOURCE_KEY)
        if connection is None:
            # Bật foreign_keys trước khi bắt đầu giao dịch.
            connection = sqlite3.connect(
                current_app.config["DATABASE"],
                timeout=current_app.config["SQLITE_TIMEOUT"],
                autocommit=True,
            )
            try:
                with closing(connection.cursor()) as cursor:
                    cursor.execute("PRAGMA foreign_keys = ON")
                connection.row_factory = sqlite3.Row
                # Từ đây dùng giao dịch theo cơ chế PEP 249.
                connection.autocommit = False
            except Exception:
                try:
                    connection.close()
                except Exception:
                    current_app.logger.exception("database_setup_close_failed")
                raise
            # Chỉ công bố tài nguyên sau khi thiết lập xong.
            setattr(g, _RESOURCE_KEY, connection)
        return connection

    def close(self, error=None):
        # Không gọi self.get(): cleanup không được mở tài nguyên mới.
        connection = g.pop(_RESOURCE_KEY, None)
        if connection is None:
            return
        try:
            rollback_safely(connection)
        finally:
            try:
                connection.close()
            except Exception:
                current_app.logger.exception("database_close_failed")


store = SQLiteStore()


def init_schema():
    connection = store.get()
    try:
        with closing(connection.cursor()) as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL UNIQUE
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS note_events (
                    id INTEGER PRIMARY KEY,
                    note_id INTEGER NOT NULL REFERENCES notes(id),
                    action TEXT NOT NULL
                )
            """)
        connection.commit()
    except Exception:
        rollback_safely(connection)
        raise
```

`autocommit=False` trong `sqlite3` của Python 3.12 duy trì cơ chế giao dịch PEP 249: sau `commit()` hoặc `rollback()`, một giao dịch mới được mở. Vì thế teardown ở ví dụ rollback cả giao dịch trống còn lại cũng không phải là “hủy dữ liệu vừa commit”. Khối thiết lập ban đầu dùng `autocommit=True` để thực hiện `PRAGMA foreign_keys` ngoài giao dịch, sau đó mới chuyển chế độ. Không trộn mẫu này với mã dựa vào mặc định `LEGACY_TRANSACTION_CONTROL` mà không xem lại ngữ nghĩa. [sqlite3: transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute), [SQLite foreign key support](https://www.sqlite.org/foreignkeys.html#fk_enable).

Mẫu “lấy kết nối khi cần, lưu trên `g`, lấy ra bằng `pop` rồi đóng ở `teardown_appcontext`” cũng được sử dụng trong hướng dẫn cơ sở dữ liệu của Flask. Ở đây ta bổ sung lớp extension và chính sách rollback rõ ràng. [Define and Access the Database](https://flask.palletsprojects.com/en/stable/tutorial/database/).

Các chi tiết có chủ đích:

- Nếu request bị từ chối trước khi dùng DB, teardown không làm gì.
- Nếu thiết lập kết nối thất bại trước khi gán vào `g`, khối cục bộ chịu trách nhiệm đóng nó.
- `g.pop(..., None)` làm lần dọn tiếp theo không đóng lại cùng đối tượng.
- Rollback lỗi không ngăn việc thử đóng kết nối.
- Cleanup ghi nhận lỗi của chính nó thay vì ném lỗi mới làm che nguyên nhân ban đầu.
- Đối số `error` không quyết định có đóng hoặc rollback hay không.

Không nuốt mọi exception ở mọi nơi. Việc giữ lỗi lại trong `rollback_safely` và `close` chỉ dành cho **đường dọn tài nguyên**. Trong nghiệp vụ, lỗi vẫn được ném lại hoặc chuyển thành một lỗi miền cụ thể.

### Ranh giới giao dịch: `notes_app/services.py`

```python
import sqlite3
from contextlib import closing

from .database import rollback_safely, store


class NoteConflict(Exception):
    pass


def create_note(title):
    connection = store.get()
    try:
        with closing(connection.cursor()) as cursor:
            cursor.execute(
                "INSERT INTO notes (title) VALUES (?)",
                (title,),
            )
            note_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO note_events (note_id, action) VALUES (?, ?)",
                (note_id, "created"),
            )
        # Cả hai thao tác phải xong trước khi lưu giao dịch.
        connection.commit()
    except sqlite3.IntegrityError as error:
        rollback_safely(connection)
        if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise NoteConflict() from error
        raise
    except Exception:
        rollback_safely(connection)
        raise

    return {"id": note_id, "title": title}
```

Giao dịch ở đây thuộc về một ca sử dụng: **tạo ghi chú và sự kiện**. Không commit riêng sau câu `INSERT` đầu, cũng không bắt lỗi rồi trả thành công. Tham số SQL được truyền riêng qua placeholder, không nối chuỗi từ dữ liệu người dùng.

Chỉ lỗi vi phạm `UNIQUE` được chuyển thành `NoteConflict`. Trong schema nhỏ này, ràng buộc đó chính là tiêu đề trùng. Khi schema có thêm ràng buộc duy nhất khác, việc phân loại cần chi tiết hơn. Không chuyển mọi `IntegrityError`, `OperationalError` hay mọi lỗi DB thành “ghi chú đã tồn tại”; lỗi schema hoặc storage phải được nhận diện khác với xung đột dữ liệu.

Hàm này sở hữu việc commit trên kết nối của context. Vì vậy nó không phù hợp để gọi lồng tùy ý bên trong một nghiệp vụ lớn hơn cũng cần giao dịch riêng. Khi cần tạo nhiều ghi chú nguyên tử trong một lần gọi, hãy nâng ranh giới giao dịch lên một hàm điều phối, hoặc thiết kế unit of work/savepoint có quy ước rõ ràng. Đừng để helper cấp thấp tự commit bất ngờ.

### Lớp HTTP: `notes_app/views.py`

```python
from contextlib import closing

from flask import Blueprint, request
from werkzeug.exceptions import BadRequest

from .database import store
from .services import create_note


bp = Blueprint("notes", __name__)


@bp.get("/notes")
def list_notes():
    with closing(store.get().cursor()) as cursor:
        cursor.execute("SELECT id, title FROM notes ORDER BY id")
        rows = cursor.fetchall()
    return {"items": [dict(row) for row in rows]}


@bp.post("/notes")
def post_note():
    payload = request.get_json()
    if not isinstance(payload, dict):
        raise BadRequest("Body phải là một JSON object.")

    title = payload.get("title")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
        raise BadRequest("title phải có từ 1 đến 200 ký tự sau khi bỏ khoảng trắng.")

    result = create_note(title.strip())
    return result, 201
```

Validation xảy ra trước khi lấy kết nối. Cấu trúc này làm đường dữ liệu sai rẻ hơn và tránh một giao dịch không cần thiết. `request.get_json()` cũng có thể phát sinh lỗi HTTP nếu media type không phù hợp hoặc body JSON hỏng; không cần biến các lỗi đó thành 500 bằng một khối `except Exception` quanh toàn route.

Endpoint danh sách chỉ nhằm giữ ví dụ gọn. Trong ứng dụng có nhiều dữ liệu, cần phân trang thay vì `fetchall()` toàn bảng. API mẫu cũng chưa có xác thực, phân quyền và các chính sách chống lạm dụng, nên không nên mở công khai chỉ vì đã có cleanup đúng.

### Factory, handler và CLI: `notes_app/__init__.py`

```python
import math
from pathlib import Path

import click
from flask import Flask
from werkzeug.exceptions import HTTPException

from .database import init_schema, store
from .services import NoteConflict


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=str(Path(app.instance_path) / "notes.sqlite"),
        SQLITE_TIMEOUT=5.0,
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.config.from_pyfile("settings.py", silent=True)
    app.config.from_prefixed_env(prefix="NOTES")
    if test_config is not None:
        app.config.update(test_config)

    database = app.config["DATABASE"]
    if not isinstance(database, str) or not database.strip():
        raise ValueError("DATABASE phải là chuỗi đường dẫn tuyệt đối")
    if not Path(database).is_absolute():
        raise ValueError("DATABASE phải là đường dẫn tuyệt đối tới file SQLite")

    timeout = app.config["SQLITE_TIMEOUT"]
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ValueError("SQLITE_TIMEOUT phải là số hữu hạn lớn hơn 0")

    Path(database).parent.mkdir(parents=True, exist_ok=True)
    store.init_app(app)

    from .views import bp
    app.register_blueprint(bp)

    @app.errorhandler(NoteConflict)
    def note_conflict(error):
        return {
            "error": "note_conflict",
            "message": "Tiêu đề ghi chú đã tồn tại.",
        }, 409

    @app.errorhandler(HTTPException)
    def http_error(error):
        # Giữ status và các header gốc, chẳng hạn Allow của lỗi 405.
        response = error.get_response()
        response.set_data(app.json.dumps({
            "error": error.name,
            "message": error.description,
        }))
        response.content_type = "application/json"
        return response

    @app.errorhandler(500)
    def internal_error(error):
        # Không gửi traceback, câu SQL hay đường dẫn DB cho client.
        return {
            "error": "internal_error",
            "message": "Không thể xử lý yêu cầu.",
        }, 500

    @app.cli.command("init-db")
    def init_db_command():
        init_schema()
        click.echo("Database initialized.")

    return app
```

Thứ tự quan trọng hơn tên file: cấu hình hoàn tất rồi mới `store.init_app`, đăng ký route và handler trong giai đoạn thiết lập, không sửa chúng trong request. Với extension thật, cũng phải tìm hiểu xem nó tạo client/engine ngay lúc `init_app` hay chỉ khi dùng lần đầu. Extension mẫu chỉ đăng ký hook, chưa mở DB; kiểm tra cấu hình thành công không chứng minh DB đã truy cập được.

Handler `HTTPException` chỉnh phần body nhưng giữ status và header từ exception. Handler 500 riêng trả thông báo chung. Flask truyền đối tượng `InternalServerError` cho handler 500; lỗi gốc, nếu có, nằm ở `original_exception`, chứ không phải lúc nào đối số handler cũng là exception nghiệp vụ ban đầu. Ở chế độ debug, xử lý 500 còn khác vì debugger có thể được dùng. [Handling Application Errors](https://flask.palletsprojects.com/en/stable/errorhandling/).

### Chạy thử từ dự án riêng

Ví dụ lệnh cho shell POSIX, chạy từ thư mục `notes-project` sau khi tạo các file mã trên:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install 'Flask>=3.1,<3.2' pytest

# Có thể bỏ dòng này để dùng file mặc định trong instance folder.
export NOTES_DATABASE="$PWD/instance/notes.sqlite"
export NOTES_SQLITE_TIMEOUT=2.5

flask --app notes_app:create_app init-db
flask --app notes_app:create_app run
```

Ở một terminal khác:

```bash
curl -i http://127.0.0.1:5000/notes

curl -i -X POST http://127.0.0.1:5000/notes \
  -H 'Content-Type: application/json' \
  -d '{"title":"Hoàn thiện cấu hình"}'
```

Kỳ vọng với DB mới: GET trả danh sách rỗng; POST đầu trả 201; gửi lại cùng tiêu đề trả 409; tiêu đề rỗng trả 400. Lệnh `init-db` trên chỉ tạo bảng còn thiếu, không xóa dữ liệu, nhưng cũng **không nâng cấp cấu trúc bảng đã có**. Việc đổi schema sau khi phát hành cần cơ chế migration riêng. Khoảng phiên bản cài đặt ở trên phục vụ ví dụ; dự án phát hành cần khóa và kiểm tra phiên bản phụ thuộc cụ thể theo quy trình của nó.

Đầu ra có thể đối chiếu sau lần POST đầu trên DB mới:

```json
{"id": 1, "title": "Hoàn thiện cấu hình"}
```

GET kế tiếp trả `{"items":[{"id":1,"title":"Hoàn thiện cấu hình"}]}`; kiểm tra trực tiếp DB trong test phải cho số hàng `(notes, note_events) = (1, 1)`. Nếu tái sử dụng DB cũ, không mặc định ID luôn là 1; hãy đối chiếu ID trả về và nội dung thực tế.

**Phân tích thiết kế:**

1. Factory nạp và kiểm tra cấu hình trước `init_app` để CLI, web và test dùng đúng DB, không phụ thuộc một app toàn cục được tạo lúc import.
2. Extension giữ hành vi dùng chung nhưng kết nối nằm trên `g`, vì phạm vi kết nối là application context chứ không phải toàn tiến trình. Chưa cần DB thì không mở kết nối.
3. Dịch vụ commit sau cả hai lần ghi để ghi chú và sự kiện cùng tồn tại hoặc cùng bị rollback. Handler chỉ ánh xạ lỗi miền sang HTTP, không sở hữu giao dịch.
4. Teardown lấy kết nối bằng `pop` và luôn thử đóng sau rollback, vì lỗi đã xử lý có thể đi kèm `error=None`, còn chính rollback cũng có thể thất bại.

**Nhánh ngoại lệ:** Nếu lần ghi `note_events` lỗi trước commit, dịch vụ rollback cả ghi chú vừa tạo rồi ném lại lỗi. Nếu lỗi xảy ra sau commit, ví dụ lúc tạo response, dữ liệu đã lưu vẫn còn; cleanup không thể biến tình huống đó thành “chưa ghi”, nên client retry cần chính sách idempotency riêng như phân tích ở phần sau.

`flask run` chỉ là cách chạy phát triển. Khi đóng gói để phát hành, dùng WSGI server phù hợp và trỏ nó tới factory theo cú pháp của server đó; không dùng debugger như một tính năng production. Việc dọn context thuộc ứng dụng, còn vòng đời worker, timeout xử lý và restart thuộc cấu hình máy chủ.

## Tình huống dễ sai nhất: lỗi được xử lý nhưng teardown nhận `None`

Một cách viết hấp dẫn nhưng nguy hiểm:

```python
# PHẢN VÍ DỤ: không dùng làm chính sách giao dịch.
@app.teardown_appcontext
def finish_transaction(error):
    connection = store.get()
    if error is None:
        connection.commit()
    else:
        connection.rollback()
    connection.close()
```

Đoạn này có nhiều lỗi thiết kế:

- `store.get()` có thể mở một kết nối ngay trong lúc dọn tài nguyên.
- Một lỗi đã được `errorhandler` xử lý có thể không được truyền vào teardown. `error is None` không chứng minh nghiệp vụ đã thành công.
- Request trả 400 hoặc 409 vẫn là một response hợp lệ về mặt vòng đời Flask. Điều đó không có nghĩa mọi thay đổi DB trước đó nên được commit.
- Nếu commit hoặc rollback phát sinh lỗi, `close()` ở dòng sau có thể không chạy.
- Không có ranh giới cho hai nghiệp vụ khác nhau cùng dùng một context.

Tài liệu API Flask nêu rõ: lỗi đã được handler xử lý sẽ không được đưa vào teardown theo cách một lỗi chưa xử lý được đưa vào. Callback teardown phải tránh phát sinh exception, và giá trị trả về của chúng bị bỏ qua. Vì vậy không thể sửa status HTTP bằng cách `return {...}, 500` trong teardown. [Flask API: teardown_appcontext](https://flask.palletsprojects.com/en/stable/api/#flask.Flask.teardown_appcontext).

Trong thiết kế của bài:

| Tình huống | Quyết định dữ liệu | Dọn tài nguyên |
| --- | --- | --- |
| Tạo ghi chú hợp lệ | Dịch vụ commit hai bản ghi cùng lúc | Rollback giao dịch còn lại rồi đóng |
| Tiêu đề trùng | Dịch vụ rollback, phát `NoteConflict` | Vẫn đóng dù handler đã trả 409 |
| Body không hợp lệ trước khi mở DB | Không có giao dịch DB của request | `g.pop` không thấy kết nối, không làm gì |
| Lỗi bất ngờ khi đang ghi | Dịch vụ rollback rồi ném lại lỗi | Vẫn thử đóng khi context kết thúc |
| Route lỗi trước khi tới dịch vụ hoặc quên rollback | Không có commit nghiệp vụ | Teardown rollback phần chưa lưu như lớp bảo vệ cuối |
| Lỗi sau khi commit đã hoàn tất | Dữ liệu đã lưu không tự bị hủy | Cleanup không thể đảo ngược commit |

Hàng cuối rất quan trọng. “Client nhận 500” không luôn đồng nghĩa “không có dữ liệu nào được lưu”. Chẳng hạn lỗi tạo response có thể xảy ra sau commit. Với thao tác cần chống tạo trùng khi client retry, phải thiết kế idempotency key và ràng buộc dữ liệu tương ứng; không thể giải quyết chỉ bằng teardown.

Tương tự, transaction DB không rollback được email đã gửi hoặc công việc đã đẩy sang hệ thống khác. Khi cần nhất quán giữa thay đổi dữ liệu và tác vụ nền, có thể dùng transactional outbox: ghi ý định gửi trong cùng giao dịch, rồi để worker xử lý riêng. Không gửi email trong cleanup và coi đó là một phần của rollback.

## Khi dùng Flask-SQLAlchemy hoặc các tài nguyên khác

Với ứng dụng cần ORM, không bắt buộc tự xây extension DB như ví dụ. Cách lắp Flask-SQLAlchemy vẫn giữ nguyên thứ tự: tạo đối tượng độc lập, nạp cấu hình app, rồi `init_app`. Cấu hình của Flask-SQLAlchemy được đọc ở thời điểm khởi tạo, không phải cứ sửa `app.config` về sau là engine tự thay đổi. [Flask-SQLAlchemy Configuration](https://flask-sqlalchemy.palletsprojects.com/en/stable/config/).

Đoạn thay thế mang tính cấu trúc, không dùng đồng thời như một phần tiếp nối của extension SQLite trên:

```python
from flask import Flask
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def create_orm_app(database_uri):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
    db.init_app(app)
    return app
```

Session của Flask-SQLAlchemy có phạm vi application context và được extension loại bỏ khi context kết thúc. Truy vấn, `db.session` và `db.engine` cần application context phù hợp. **Loại bỏ session không phải tự commit nghiệp vụ**. Không thêm một hook tự commit, cũng không `engine.dispose()` sau mỗi request để “đóng DB”; hãy để extension quản lý session/pool theo hợp đồng của nó. [Flask-SQLAlchemy Application Context](https://flask-sqlalchemy.palletsprojects.com/en/stable/contexts/), [Flask-SQLAlchemy API](https://flask-sqlalchemy.palletsprojects.com/en/stable/api/).

Ở cấp dịch vụ ORM, vẫn phải xác định ai sở hữu giao dịch. Nếu bắt lỗi flush/commit rồi định tiếp tục dùng session trong cùng context, cần rollback để đưa nó về trạng thái dùng được; đừng chỉ nuốt lỗi và mong cleanup cuối request sẽ sửa ngay lập tức. Tránh chồng hai cơ chế độc lập cùng sở hữu việc đóng một session hoặc một kết nối.

Với tài nguyên không phải DB, chọn phạm vi nhỏ nhất đủ dùng:

```python
from contextlib import ExitStack


def read_two_files(first_path, second_path):
    with ExitStack() as stack:
        first = stack.enter_context(open(first_path, "rb"))
        second = stack.enter_context(open(second_path, "rb"))
        return first.read() + second.read()
```

Nếu mở file thứ hai thất bại, tài nguyên đầu vẫn nằm trong phạm vi quản lý của stack. Không cần đẩy mọi file vào `g` rồi chờ teardown. Với nhiều tài nguyên theo context, nếu một bước release lỗi, các release còn lại vẫn phải được thử; đừng đặt một chuỗi `close_a(); close_b(); close_c()` không có bảo vệ.

Một số ranh giới cần giữ rõ:

- **CLI:** lệnh đăng ký qua `app.cli` có application context, nên có thể dùng cùng lớp truy cập DB và cleanup. Ngoài request/CLI, tự mở `with app.app_context():` quanh công việc cần context, không giữ một context toàn cục vô thời hạn.
- **Tác vụ nền:** không chuyển `g`, request proxy hay kết nối hiện tại sang thread/job khác. Truyền dữ liệu định danh cần thiết; tác vụ mở phạm vi tài nguyên của chính nó và đóng trong `finally` hoặc context manager.
- **Streaming response:** code generator có thể còn chạy sau khi view đã trả về. Không trả một iterator đang dựa vào cursor mà teardown có thể đóng mất; phải thiết kế rõ vòng đời stream và giải phóng tài nguyên của generator, kể cả khi client ngắt kết nối. Ví dụ bài này đọc dữ liệu xong mới tạo response, không thực hiện streaming.
- **Process bị kết thúc cưỡng bức:** hook không phải cơ chế bảo đảm chạy qua mất điện, crash tiến trình hoặc kill cưỡng bức. Tính nguyên tử và phục hồi dữ liệu còn phải dựa vào DB và thiết kế giao dịch, không chỉ callback Python.

## Kiểm thử đường lỗi và thời điểm đóng kết nối

Chỉ kiểm tra status 200 không chứng minh ứng dụng không rò rỉ kết nối. Các test cần hỏi cả ba câu: response có đúng không, dữ liệu có được lưu đúng không, và tài nguyên có thực sự bị đóng không?

Ví dụ sau là nội dung `tests/test_lifecycle.py` trong dự án minh họa. Dùng DB file tạm riêng cho mỗi test, không dùng DB thật. Không bọc toàn test trong một application context chung, vì cách đó có thể kéo dài vòng đời kết nối qua nhiều request và che lỗi cleanup. Flask cung cấp test client và CLI runner để thực hiện các kiểm tra này mà không mở máy chủ HTTP thật. [Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/).

```python
import sqlite3
from contextlib import closing

import pytest
from werkzeug.exceptions import BadRequest

from notes_app import create_app
from notes_app.database import store


@pytest.fixture()
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.sqlite"),
    })
    result = application.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0, result.output
    return application


def counts(app):
    with app.app_context():
        with closing(store.get().cursor()) as cursor:
            cursor.execute("SELECT COUNT(*) FROM notes")
            note_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM note_events")
            event_count = cursor.fetchone()[0]
        return note_count, event_count


def assert_closed(connection):
    with pytest.raises(sqlite3.ProgrammingError):
        connection.execute("SELECT 1")


def test_success_and_conflict(app):
    client = app.test_client()
    response = client.post("/notes", json={"title": "Một ghi chú"})
    assert response.status_code == 201
    response = client.post("/notes", json={"title": "Một ghi chú"})
    assert response.status_code == 409
    assert counts(app) == (1, 1)


def test_connection_is_cached_then_closed(app):
    with app.app_context():
        connection = store.get()
        assert store.get() is connection
    assert_closed(connection)


def test_context_without_database_is_safe(app):
    with app.app_context():
        pass


def test_handled_error_does_not_commit(app):
    opened = []
    seen_errors = []

    @app.post("/_test/handled")
    def handled_failure():
        connection = store.get()
        opened.append(connection)
        with closing(connection.cursor()) as cursor:
            cursor.execute(
                "INSERT INTO notes (title) VALUES (?)",
                ("Không được lưu",),
            )
        # Cố ý không rollback để kiểm tra lớp bảo vệ cuối.
        raise BadRequest("Lỗi chủ động trong test")

    @app.teardown_appcontext
    def remember_error(error):
        seen_errors.append(error)

    response = app.test_client().post("/_test/handled")
    assert response.status_code == 400
    assert seen_errors[-1] is None
    assert_closed(opened[0])
    assert counts(app) == (0, 0)


def test_unhandled_error_still_closes_connection(app):
    opened = []

    @app.get("/_test/broken")
    def broken():
        connection = store.get()
        opened.append(connection)
        with closing(connection.cursor()) as cursor:
            cursor.execute(
                "INSERT INTO notes (title) VALUES (?)",
                ("Giao dịch bị bỏ dở",),
            )
        raise RuntimeError("Lỗi bất ngờ để kiểm thử")

    # TESTING=True cho lỗi chưa xử lý truyền ra test client.
    with pytest.raises(RuntimeError, match="Lỗi bất ngờ"):
        app.test_client().get("/_test/broken")

    assert_closed(opened[0])
    assert counts(app) == (0, 0)
```

Chạy trong dự án riêng bằng:

```bash
python -m pytest -q
```

Các route `/_test/...` chỉ được đăng ký trong test, không đưa vào ứng dụng triển khai. Các assert thể hiện kết quả mong đợi, không phải báo cáo rằng bộ test này đã được chạy ở một môi trường cụ thể.

Trong test lỗi đã được xử lý, handler HTTP chuyển `BadRequest` thành response 400, teardown có thể nhận `None`, nhưng dữ liệu vẫn phải bị rollback và kết nối phải đóng. Đây là phép kiểm tra trực tiếp cho lý do không được commit theo điều kiện `error is None`.

Để kiểm tra phản hồi 500 thay vì exception truyền ra test client, tạo một test riêng đặt `PROPAGATE_EXCEPTIONS=False`, vẫn giữ `DEBUG=False`, rồi khẳng định body chung không lộ thông tin nội bộ. Đừng tắt propagation ở mọi test chỉ để tránh thấy traceback: khi đó lỗi lập trình có thể bị che dưới những response 500 không được kiểm tra kỹ.

## Vận dụng khi chọn và phát hành ứng dụng Flask

Flask trao quyền tự chọn nhiều thành phần, nên phần “nhẹ” của framework không làm biến mất trách nhiệm tích hợp. Với một nhóm phát triển, câu hỏi hữu ích là: đội ngũ đã có quy ước chung cho factory, cấu hình, migration, giao dịch, cleanup và kiểm thử đường lỗi chưa? Nếu chưa, mỗi route hoặc extension tự chọn một cách làm sẽ tạo ra chi phí vận hành lớn hơn phần mã ban đầu tiết kiệm được.

Trước khi phát hành API theo mẫu này, cần giải quyết các điểm còn tùy hệ thống:

- Đóng gói module và khóa phụ thuộc để CLI, test và WSGI worker dùng cùng mã nguồn.
- Chạy thay đổi schema như một bước phát hành có kiểm soát, không để mỗi worker cùng tự sửa DB khi khởi động.
- Chọn storage bền vững phù hợp. DB SQLite trên filesystem tạm của container không tự trở thành DB dùng chung giữa nhiều replica; nhu cầu ghi đồng thời cao có thể đòi hỏi kiến trúc DB khác.
- Đặt timeout DB, giới hạn request, số worker và khả năng chịu tải trong cùng một kế hoạch, thay vì chỉ tăng số worker khi xuất hiện lỗi khóa DB.
- Ghi log lỗi gốc ở nơi xử lý lỗi thích hợp, log riêng lỗi rollback/close, gắn mã truy vết nếu có và tránh dữ liệu nhạy cảm. Cleanup “không ném lỗi” không có nghĩa “không cần theo dõi”.

Điểm cốt lõi không nằm ở việc chọn `teardown_request` hay `teardown_appcontext` theo thói quen. Hãy xác định ai sở hữu tài nguyên, nó sống trong phạm vi nào, ai có quyền commit, và đường thất bại nào vẫn phải giải phóng nó. Khi bốn câu hỏi đó có câu trả lời rõ ràng, Flask mới trở thành một nền tảng tích hợp dễ kiểm soát thay vì một tập hợp hook khó đoán.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi `init_app` rồi mới nạp URI hoặc đường dẫn DB | Extension có thể đã chốt cấu hình; CLI và web truy cập nhầm storage dù `app.config` trông đã đúng | Nạp defaults → settings → biến môi trường → test config, kiểm tra hợp lệ rồi mới `init_app`; tạo hai app với DB khác nhau để kiểm tra cách ly |
| Đặt kết nối SQLite vào biến toàn cục hoặc `self.connection` của extension | Nhiều context dùng chung trạng thái giao dịch; đóng ở một nơi có thể làm hỏng request khác | Chỉ giữ hành vi trên extension; lấy kết nối theo nhu cầu và lưu trên `g`, đóng khi application context kết thúc |
| Commit trong teardown khi `error is None` | Lỗi HTTP đã có handler có thể không đi vào đối số teardown; thay đổi dở dang bị lưu dù client nhận 400/409 | Commit rõ ràng sau khi toàn ca sử dụng thành công; rollback khi dịch vụ lỗi và rollback phần còn lại trong cleanup, không dùng HTTP status làm tiêu chí commit |
| Viết `rollback(); close()` liền nhau hoặc gọi `store.get()` để dọn | Rollback lỗi khiến close bị bỏ qua; `get()` lại có thể mở DB trong request chưa từng dùng DB | Lấy bằng `g.pop(key, None)`; nếu có thì rollback trong `try`, thử close trong `finally`, log lỗi cleanup mà không che lỗi gốc |
| Chuyển mọi `IntegrityError` hay mọi lỗi DB thành 409 “trùng tiêu đề” | Lỗi ràng buộc khác, schema hoặc storage bị báo sai thành xung đột người dùng, làm mất dấu sự cố thật | Chỉ ánh xạ ràng buộc `UNIQUE` liên quan sang `NoteConflict`; rollback rồi ném lại lỗi ngoài dự kiến để đường xử lý 500 ghi nhận |
| Dùng `:memory:` cho mẫu một kết nối mỗi context rồi thấy “no such table” | Lệnh tạo bảng và request thường không dùng cùng DB bộ nhớ khi kết nối khác nhau | Dùng đường dẫn DB file tạm riêng cho từng test, khởi tạo schema bằng CLI cùng cấu hình và kiểm tra dữ liệu sau khi context request đã đóng |
| Tự thêm hook đóng session ORM hoặc truyền `g`/kết nối sang job nền | Hai chủ thể cùng sở hữu cleanup, hoặc job chạy khi context gốc đã kết thúc; session/kết nối bị dùng sai phạm vi | Để Flask-SQLAlchemy quản lý session/pool theo hợp đồng của nó; job nhận ID/dữ liệu thuần và mở phạm vi tài nguyên riêng, không `engine.dispose()` mỗi request |

## Bài thực hành

1. **Thứ tự cấu hình và fail-fast.** Dùng factory trong ví dụ, một đường dẫn DB file tạm tuyệt đối và môi trường `NOTES_SQLITE_TIMEOUT=7`. Truyền test config `SQLITE_TIMEOUT=0.2`, rồi thử tạo app khác với giá trị `"nhanh"`. Đầu ra: hai kiểm tra tự động cho giá trị cấu hình cuối và loại lỗi cấu hình; ghi rõ `init_app` có được phép chạy ở ca không hợp lệ không. Giải thích vì sao sửa cấu hình sau `init_app` không phải giao thức cấu hình lại đáng tin cho mọi extension.

2. **Thất bại giữa hai lần ghi.** Dùng DB file tạm mới, tạo schema rồi cài trigger chỉ trong test dưới đây; commit bước thiết lập trigger trước khi gửi request. Đặt `TESTING=True`, `PROPAGATE_EXCEPTIONS=False`, `DEBUG=False`; POST tiêu đề `"Không được lưu"`. Đầu ra: kiểm tra status/body lỗi, số hàng của cả hai bảng sau request và bằng chứng kết nối request đã đóng. Chỉ kiểm tra response 500 có đủ chứng minh nguyên tử không?

   ```sql
   CREATE TRIGGER reject_test_event
   BEFORE INSERT ON note_events
   BEGIN
       SELECT RAISE(ABORT, 'test_event_failure');
   END;
   ```

   Có thể bọc `store.get` trong test để ghi lại kết nối trả về, nhưng phải kiểm tra đóng **trước** khi mở context mới để đếm hàng. Không đưa trigger này vào schema ứng dụng hoặc DB thật.

3. **Lỗi cleanup và gọi lặp.** Không cần schema hay DB thật. Dùng fake connection có `rollback()` phát `RuntimeError("rollback failed")` và `close()` tăng bộ đếm. Gắn fake vào khóa `_notes_sqlite_connection` của `g` trong một application context mới. Đầu ra: test xác nhận `store.close()` không ném lỗi rollback, có log `database_rollback_failed`, close được thử đúng một lần dù gọi cleanup hai lần. Thêm ca context chưa có kết nối và chứng minh cleanup không mở tài nguyên mới. Giải thích cách kiểm tra lỗi route gốc không bị thay thế bằng lỗi cleanup.

4. **Thiết kế giao dịch cho lệnh nhập theo lô.** DB ban đầu có một ghi chú `"Đã có"` và một sự kiện của nó. Cần lệnh CLI `batch-create` nhận danh sách `['Mới', 'Đã có']`, yêu cầu toàn bộ lô nguyên tử. Đầu ra: giả mã hoặc thiết kế hàm điều phối thể hiện ai sở hữu commit/rollback, cách trả mã thoát khác 0 khi xung đột, và ma trận kiểm thử cho lô hợp lệ `['A', 'B']`, lô xung đột đã cho, lô rỗng. Mỗi test bắt đầu từ DB ban đầu riêng; nêu số hàng kỳ vọng của cả hai bảng và cách dọn tài nguyên. Không gọi nối tiếp `create_note` hiện tại mà bỏ qua việc hàm đó tự commit.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Thứ tự cấu hình:** App hợp lệ có `app.config["SQLITE_TIMEOUT"] == 0.2` vì dictionary kiểm thử được áp dụng cuối cùng, ghi đè giá trị 7 từ môi trường. App nhận `"nhanh"` phải phát `ValueError` tại bước kiểm tra kiểu, trước khi `store.init_app` chạy. Có thể dùng spy cho `init_app` ở ca thứ hai và khẳng định số lần gọi bằng 0. Mỗi ca dùng đường dẫn tạm tuyệt đối để không thất bại vì điều kiện không liên quan. Extension có thể lưu cấu hình hoặc tạo engine ngay lúc khởi tạo, nên đổi dictionary về sau không bảo đảm thành phần đã cấu hình lại.

2. **Thất bại giữa hai lần ghi:** Trigger làm `INSERT note_events` thất bại trước commit; đây không phải lỗi `UNIQUE` của tiêu đề nên không được biến thành 409. Request trả 500 với `error="internal_error"`, không chứa `test_event_failure`, traceback hay đường dẫn DB. Đếm hàng qua context mới phải được `(0, 0)`: dịch vụ đã rollback ghi chú dù câu INSERT đầu chạy thành công. Với kết nối request đã ghi lại, `execute("SELECT 1")` sau request phải phát `sqlite3.ProgrammingError`, chứng minh nó đã đóng. Status 500 riêng lẻ không chứng minh được rollback hoặc cleanup; một ứng dụng sai vẫn có thể trả đúng status nhưng lưu nửa nghiệp vụ hoặc rò rỉ kết nối.

3. **Cleanup:** Một lõi kiểm tra cho fake có thể viết như sau trong file test riêng:

   ```python
   import logging

   from flask import g

   from notes_app.database import store


   def test_cleanup_failure_is_contained(app, caplog):
       class FakeConnection:
           def __init__(self):
               self.close_calls = 0

           def rollback(self):
               raise RuntimeError("rollback failed")

           def close(self):
               self.close_calls += 1

       fake = FakeConnection()
       with caplog.at_level(logging.ERROR):
           with app.app_context():
               g._notes_sqlite_connection = fake
               store.close()
               store.close()
       assert fake.close_calls == 1
       assert "database_rollback_failed" in caplog.text
   ```

   `pop` loại fake khỏi `g` trước khi rollback nên lần gọi thứ hai và teardown tự động không xử lý lại nó. Ca chưa có kết nối phải không gọi `get`/`sqlite3.connect`; có thể gắn spy và kiểm tra số lần gọi bằng 0. Để kiểm tra giữ lỗi gốc, đăng ký route test gắn fake rồi phát `RuntimeError("route failed")`, bật propagation và khẳng định test client vẫn phát lỗi có thông điệp `route failed`, còn lỗi rollback chỉ xuất hiện trong log. Đây là kiểm tra riêng cho việc cleanup không che lỗi nghiệp vụ.

4. **Nhập theo lô:** Hàm điều phối kiểm tra đầu vào, trả sớm nếu lô rỗng, rồi mới lấy một kết nối và lặp qua từng tiêu đề, ghi `notes` và `note_events` bằng tham số SQL. Chỉ commit **một lần sau vòng lặp**; nếu bất kỳ lần ghi nào lỗi thì rollback toàn lô và ném lại lỗi miền thích hợp. Tách helper “ghi nhưng không commit” nếu muốn dùng lại mã, không gọi nguyên `create_note` vì lần ghi đầu sẽ được lưu quá sớm. Lệnh đăng ký bằng `app.cli.command` có application context; bắt xung đột ở biên CLI, báo thông điệp an toàn bằng `click.ClickException` để mã thoát khác 0. Teardown vẫn chỉ rollback phần còn lại và đóng kết nối, không commit.

   | Ca độc lập, mỗi DB bắt đầu từ `(1, 1)` | Kết quả mong đợi | Số hàng cuối `(notes, note_events)` |
   | --- | --- | --- |
   | Lô `['A', 'B']` | Thành công, commit cả hai ghi chú và hai sự kiện | `(3, 3)` |
   | Lô `['Mới', 'Đã có']` | Xung đột, mã thoát khác 0; không giữ ghi chú `Mới` | `(1, 1)` |
   | Lô `[]` | Quy ước chọn: thành công không thao tác; không cần mở DB | `(1, 1)` |

   Ca rỗng cần được quy định rõ như trên thay vì để kết quả phụ thuộc việc có chạy vòng lặp hay không. Kiểm tra kết nối đã đóng sau khi CLI runner hoàn tất và dùng context mới để đếm, tránh giữ một context ngoài bao trùm toàn bộ lệnh.

</details>

## Câu hỏi tự kiểm tra

1. `current_app`, `request` và `g` khác nhau ở vai trò nào? Vì sao `g` không phải nơi lưu dữ liệu bền vững cho người dùng?
2. Vì sao `after_request` không phải chỗ duy nhất đáng tin để đóng tài nguyên, và teardown có thể trả một response mới hay không?
3. Một lỗi đã được handler chuyển thành 409 khác gì lỗi chưa được xử lý khi quan sát đối số teardown? Có thể suy ra thành công nghiệp vụ từ `error is None` không?
4. Với `sqlite3` trong ví dụ, tại sao bật `foreign_keys` khi `autocommit=True` rồi mới đặt `autocommit=False`? Rollback ở teardown có hủy dữ liệu đã commit không?
5. Client nhận 500 sau khi dịch vụ commit có bảo đảm DB chưa thay đổi không? Vì sao cần cân nhắc idempotency hoặc outbox thay vì chỉ thêm hook?
6. Session được Flask-SQLAlchemy loại bỏ khi context kết thúc có đồng nghĩa nghiệp vụ được commit không? Vì sao không nên tự `dispose` engine sau từng request?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `current_app` truy cập application instance đang hoạt động; `request` cung cấp dữ liệu HTTP của request hiện tại; `g` giữ dữ liệu tạm theo application context. Khi context kết thúc, dữ liệu gắn với `g` không được giữ như kho lưu bền vững; một application context tự mở cũng có thể dài hơn request nên không được đồng nhất hai phạm vi một cách máy móc.
2. `after_request` phục vụ điều chỉnh response và có thể bị ảnh hưởng bởi lỗi trong chuỗi hoàn tất response. Cleanup bắt buộc nên dựa vào phạm vi tài nguyên, chẳng hạn `teardown_appcontext` hoặc `finally`. Giá trị trả về của teardown bị bỏ qua; muốn tạo phản hồi lỗi phải dùng handler hoặc lớp HTTP thích hợp.
3. Lỗi đã được handler xử lý có thể không được đưa vào teardown như lỗi chưa xử lý; đối số có thể là `None` dù nghiệp vụ thất bại. Vì vậy thành công phải được quyết định ở dịch vụ sau khi các thao tác cần thiết hoàn tất, không dựa vào đối số này hay việc đã tạo được một response.
4. `PRAGMA foreign_keys` cần được thiết lập ngoài giao dịch; sau đó `autocommit=False` dùng cơ chế PEP 249 cho nghiệp vụ. Commit/rollback trong chế độ này mở giao dịch tiếp theo. Teardown rollback giao dịch chưa lưu còn lại, không đảo ngược giao dịch đã commit trước đó.
5. Không bảo đảm: lỗi dựng response có thể xảy ra sau khi DB đã lưu. Idempotency xử lý rủi ro tạo trùng khi client retry trong trạng thái chưa biết kết quả; outbox xử lý việc ghi ý định tác vụ ngoài cùng giao dịch với dữ liệu. Hai cơ chế giải quyết vấn đề khác nhau và đều không thể thay bằng cleanup cuối context.
6. Không: cleanup session giải phóng phạm vi tài nguyên, không xác nhận nghiệp vụ thành công. Extension sở hữu session/pool; tự `dispose` mỗi request vừa chồng quyền sở hữu vừa phá mục đích tái sử dụng kết nối. Dịch vụ vẫn phải xác định ranh giới giao dịch và rollback sau lỗi flush/commit nếu còn dùng session trong context đó.

</details>

## Checklist trước khi xuất bản

- [ ] Factory áp dụng đúng thứ tự cấu hình và từ chối `DATABASE` không tuyệt đối hoặc timeout sai kiểu/miền trước `init_app`.
- [ ] Extension không giữ app/kết nối request toàn cục; hai app test dùng hai DB riêng mà không lẫn dữ liệu.
- [ ] CLI khởi tạo schema và WSGI worker dùng cùng nguồn cấu hình; migration không chạy trong request hoặc cạnh tranh giữa các worker.
- [ ] Ca tạo ghi chú hợp lệ lưu đúng một ghi chú và một sự kiện; lỗi giữa hai lần ghi không để lại nửa nghiệp vụ.
- [ ] Lỗi đã xử lý với teardown nhận `None` vẫn rollback phần chưa lưu; không có hook tự commit theo đối số lỗi hoặc status HTTP.
- [ ] Cleanup không mở kết nối mới, an toàn khi chưa có tài nguyên và khi gọi lại, luôn thử close sau lỗi rollback.
- [ ] Test quan sát kết nối đã đóng sau HTTP/CLI và kiểm tra dữ liệu bằng context mới, không giữ context ngoài che lỗi.
- [ ] Handler giữ status/header HTTP cần thiết; lỗi 500 không lộ traceback, SQL, đường dẫn DB hoặc bí mật cấu hình.
- [ ] Quy ước retry sau commit, giao tiếp với job nền và phạm vi tài nguyên streaming được xác định nếu triển khai các tính năng đó.
- [ ] Phát hành dùng WSGI server thay `flask run`, tắt debug, khóa phụ thuộc, chọn storage bền vững và theo dõi log rollback/close.

## Tài liệu tham khảo

- [Flask: Application Factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/) và [Configuration Handling](https://flask.palletsprojects.com/en/stable/config/): tra mẫu factory, `init_app` và cơ chế nạp cấu hình trước khi lắp ghép thành phần.
- [Flask: The Application Context](https://flask.palletsprojects.com/en/stable/appcontext/) và [API — teardown_appcontext](https://flask.palletsprojects.com/en/stable/api/#flask.Flask.teardown_appcontext): tra phạm vi `g`, thời điểm tháo context và hợp đồng callback dọn tài nguyên.
- [Flask: Handling Application Errors](https://flask.palletsprojects.com/en/stable/errorhandling/) và [Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/): tra handler HTTP/500, propagation, test client và CLI runner khi kiểm chứng đường lỗi.
- [Python 3.12: sqlite3 — Transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute): tra ý nghĩa `autocommit`, commit và rollback trong đúng phiên bản Python mà ví dụ sử dụng.
- [SQLite: Foreign Key Support](https://www.sqlite.org/foreignkeys.html#fk_enable): tra điều kiện bật kiểm tra khóa ngoại trên từng kết nối và quan hệ với giao dịch.
- [Flask-SQLAlchemy: Configuration](https://flask-sqlalchemy.palletsprojects.com/en/stable/config/) và [Application Context](https://flask-sqlalchemy.palletsprojects.com/en/stable/contexts/): tra thời điểm đọc cấu hình, phạm vi session/engine và việc cleanup khi dùng ORM thay extension SQLite tự viết.
