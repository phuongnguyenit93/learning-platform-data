# Tổ chức application factory, Blueprint, application context và request context trong nhánh Flask

> **Trọng tâm bài học:** Tách nơi lắp ráp ứng dụng khỏi nơi khai báo chức năng, đồng thời xác định đúng vòng đời của cấu hình, request và kết nối cơ sở dữ liệu. **Nguyên tắc cốt lõi:** Hoàn tất setup trước khi phục vụ; mỗi hoạt động chỉ dùng tài nguyên trong context sở hữu nó và phải giải phóng tài nguyên khi context kết thúc.

## Mục tiêu học tập

- Phân biệt trách nhiệm của application factory, Blueprint, application context và request context qua từng tình huống HTTP, CLI và tác vụ nền.
- Tổ chức factory nạp cấu hình trước khi tích hợp, đăng ký Blueprint và CLI mà không tạo vòng import.
- Triển khai kết nối SQLite theo application context bằng `g` và `teardown_appcontext`, tách việc commit khỏi cleanup.
- Kiểm chứng route, endpoint và ranh giới context bằng test client, CLI runner và kiểm thử hai app độc lập.
- Chẩn đoán lỗi context, cấu hình kiểm thử và chia sẻ tài nguyên sai phạm vi; chọn cách sửa không làm rò rỉ trạng thái giữa các hoạt động.

Một ứng dụng Flask nhỏ có thể bắt đầu với một tệp chứa `app = Flask(__name__)` và vài route. Khi thêm cơ sở dữ liệu, lệnh quản trị, API và kiểm thử, câu hỏi quan trọng không còn là đặt thêm route ở đâu. Ta phải xác định **ai tạo ứng dụng, ai đăng ký chức năng, dữ liệu sống bao lâu và ai giải phóng tài nguyên**.

Bài học này thuộc nhánh Flask trong quá trình xây dựng và phát hành ứng dụng Python. Mục tiêu là tổ chức một ứng dụng có thể khởi tạo từ CLI, được máy chủ WSGI nạp, kiểm thử với cấu hình riêng và tích hợp cơ sở dữ liệu mà không phụ thuộc vào một biến `app` toàn cục. Flask là framework WSGI; cách tổ chức dưới đây không tự biến ứng dụng thành ASGI hay tạo cơ chế thực thi tác vụ nền.

## 1. Bốn khái niệm giải quyết bốn việc khác nhau

| Thành phần | Trách nhiệm | Không nên dùng để làm gì |
| --- | --- | --- |
| Application factory | Tạo và cấu hình một đối tượng `Flask`, nối các thành phần rồi trả về ứng dụng | Chạy công việc nghiệp vụ của từng request hoặc tự khởi động máy chủ khi được import |
| Blueprint | Gom các khai báo route, hook và tài nguyên theo một khu vực chức năng | Thay thế một ứng dụng triển khai độc lập hoặc tạo vùng dữ liệu riêng cho người dùng |
| Application context | Xác định ứng dụng đang được sử dụng trong một hoạt động | Lưu dữ liệu tồn tại vĩnh viễn cho cả tiến trình |
| Request context | Cung cấp dữ liệu của HTTP request đang được xử lý | Mang nguyên trạng request sang tiến trình tác vụ nền |

Hãy hình dung factory là nơi lắp ráp ứng dụng; Blueprint là bản khai báo một nhóm chức năng; context là phạm vi sử dụng thông tin trong một hoạt động cụ thể.

Ví dụ, một dịch vụ ghi chú có thể có Blueprint `notes`, lệnh `init-db` và hàm `get_db()`. Factory đăng ký tất cả chúng. Khi nhận request tạo ghi chú, Flask thiết lập context để `get_db()` biết phải dùng cấu hình của ứng dụng nào. Khi chạy lệnh quản trị, chỉ cần application context, không cần giả lập HTTP request.

Một ứng dụng có thể phục vụ rất nhiều request trong suốt vòng đời tiến trình. **Đối tượng ứng dụng và application context không có cùng vòng đời.** Cũng không có quy tắc “một Blueprint tương ứng một context riêng”.

## 2. Factory: lắp ráp trước, xử lý sau

### 2.1. Hợp đồng của `create_app`

Factory thường có dạng:

```python
from flask import Flask


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(SERVICE_LABEL="Notebook")

    if test_config is not None:
        app.config.from_mapping(test_config)

    # Khởi tạo tích hợp, đăng ký Blueprint và CLI tại đây.
    return app
```

Một hợp đồng hữu ích cho factory là:

- Mỗi lần gọi trả về một đối tượng `Flask` mới.
- Cấu hình được nạp trước khi thành phần phụ thuộc đọc nó.
- Factory hoàn thành việc đăng ký trước khi ứng dụng nhận request.
- Import package không tự mở máy chủ, xóa dữ liệu hoặc gửi công việc ra bên ngoài.
- Kiểm thử có thể truyền cấu hình thay thế, đặc biệt là đường dẫn cơ sở dữ liệu.

Factory cho phép cùng mã nguồn tạo ra ứng dụng phát triển và ứng dụng kiểm thử mà không phải sửa một biến toàn cục. Với extension hỗ trợ mẫu này, thường tạo đối tượng extension chưa gắn ứng dụng, rồi gọi `extension.init_app(app)` trong factory. Cách tổ chức này được mô tả trong [Application Factories của Flask](https://flask.palletsprojects.com/en/stable/patterns/appfactories/).

`init_app(app)` là quy ước tích hợp, không phải phép thuật tự động áp dụng cho mọi thư viện. Đối tượng extension dùng chung phải quản lý trạng thái riêng theo từng ứng dụng; không được coi nó là chỗ đặt một kết nối cơ sở dữ liệu dùng chung cho mọi request.

### 2.2. Thứ tự cấu hình là một phần của thiết kế

Một thứ tự rõ ràng:

```mermaid
flowchart TD
    A["Tạo Flask instance"] --> B["Nạp cấu hình mặc định"]
    B --> C["Nạp cấu hình triển khai (nếu có)"]
    C --> D["Áp dụng cấu hình kiểm thử (nếu có)"]
    D --> E["Khởi tạo tích hợp và đăng ký cleanup"]
    E --> F["Đăng ký Blueprint, CLI và error handler"]
    F --> G["Trả về app cho CLI hoặc máy chủ WSGI"]
```

Nếu gọi `db.init_app(app)` trước khi đặt địa chỉ cơ sở dữ liệu, extension có thể đọc cấu hình sai. Nếu kiểm thử chỉ thay cấu hình sau khi tài nguyên đã được khởi tạo, việc đổi giá trị trong `app.config` chưa chắc thay đổi tài nguyên ấy.

Trong ví dụ hoàn chỉnh ở dưới, chỉ có mặc định và cấu hình truyền vào để người học nhìn rõ thứ tự. Khi bổ sung cấu hình triển khai, cần quy định rõ nguồn nào ghi đè nguồn nào; không đưa mật khẩu hay khóa bí mật vào mã nguồn.

### 2.3. Tránh vòng import bằng hướng phụ thuộc

Mẫu khó bảo trì:

```python
# Minh họa cách tổ chức cần tránh.
# routes.py import app, trong khi app.py cũng import routes.py.
from app import app
```

Một hướng phụ thuộc tốt hơn:

```text
create_app()
    ├── gọi db.init_app(app)
    └── đăng ký notes.bp

notes.py → gọi db.get_db()
db.py    → dùng current_app và g khi hàm thực sự chạy
```

`notes.py` không import một ứng dụng đã được tạo sẵn. `db.py` cũng không import factory chỉ để lấy `app`. Factory nhập các thành phần cần lắp ráp; các thành phần chỉ tìm ứng dụng hiện hành ở thời điểm thực thi khi thật sự cần.

Import Blueprint bên trong factory là lựa chọn hữu ích để làm rõ điểm lắp ráp. Tuy vậy, chuyển một dòng import xuống dưới không tự sửa được thiết kế nếu module đó vẫn đọc `current_app.config` ngay ở cấp module.

### 2.4. Không đăng ký chức năng trong request

Không đặt `app.register_blueprint(bp)`, khai báo route mới hay gọi `init_app()` trong view. Khi chạy nhiều worker, thay đổi ở một worker không tự lan sang worker khác. Hoàn tất setup trước khi phục vụ là yêu cầu của vòng đời ứng dụng Flask, không chỉ là quy ước định dạng mã. Xem [Application Structure and Lifecycle](https://flask.palletsprojects.com/en/stable/lifecycle/).

Tương tự, không đặt migration hoặc thao tác xóa và tạo lại bảng trong factory. Máy chủ có thể nạp ứng dụng ở nhiều tiến trình; bộ nạp lại khi phát triển cũng có thể khiến mã khởi tạo chạy nhiều lần. Thay đổi schema cần một bước quản trị hoặc phát hành có chủ đích.

## 3. Blueprint: tổ chức chức năng, không tổ chức bộ nhớ

Một Blueprint ghi nhận các thao tác để áp dụng khi được đăng ký vào ứng dụng. Bản thân Blueprint không phải máy chủ web và không có cấu hình ứng dụng độc lập. Hai Blueprint trong một app vẫn dùng cấu hình của app đó. Đây là ranh giới được giải thích trong [Modular Applications with Blueprints](https://flask.palletsprojects.com/en/stable/blueprints/).

Ví dụ tối giản:

```python
from flask import Blueprint

bp = Blueprint("notes", __name__)


@bp.get("/notes")
def list_notes():
    return {"items": []}
```

Trong factory:

```python
app.register_blueprint(bp, url_prefix="/api")
```

Kết quả có hai định danh khác nhau:

- URL cho client: `/api/notes`.
- Endpoint trong Flask: `notes.list_notes`.

Tên Blueprint `notes` tạo tiền tố cho endpoint, không tự tạo tiền tố URL. `url_prefix` mới tác động đến đường dẫn. Dùng `url_for("notes.list_notes")` thay vì rải chuỗi `"/api/notes"` khắp ứng dụng sẽ giúp thay đổi vị trí gắn Blueprint dễ hơn.

Nên chia Blueprint theo năng lực hoặc nhóm giao diện: `notes`, `auth`, `admin`, `billing`. Không bắt buộc mỗi bảng cơ sở dữ liệu hay mỗi hàm phải có một Blueprint. Khi một chức năng chỉ vài dòng và không có ranh giới riêng, tách thêm tầng có thể chỉ làm việc đọc mã khó hơn.

### Hook theo phạm vi

Phân biệt các phạm vi sau khi thiết kế:

| Cách đăng ký | Phạm vi thông thường |
| --- | --- |
| `app.before_request` | Request đi vào ứng dụng |
| `bp.before_request` | Request được định tuyến tới Blueprint đó |
| `bp.before_app_request` | Request của toàn ứng dụng sau khi Blueprint được đăng ký |
| `app.teardown_appcontext` | Mỗi application context được tháo khỏi phạm vi sử dụng |

Ví dụ nạp người dùng phục vụ một vùng quản trị có thể thuộc `admin.before_request`. Việc giải phóng kết nối được dùng cả từ CLI lẫn HTTP phù hợp hơn với `teardown_appcontext`.

Đừng giả định error handler của Blueprint bắt mọi lỗi chỉ vì URL bắt đầu bằng `/api`. Với một URL không khớp route, Flask có thể chưa xác định được Blueprint sở hữu request. Nếu cần định dạng JSON thống nhất cho lỗi định tuyến toàn API, hãy thiết kế handler cấp ứng dụng và quy tắc phạm vi rõ ràng.

## 4. Application context và request context trong thực thi

### 4.1. Proxy là tên truy cập, không phải dữ liệu cố định

Flask cung cấp những tên thường thấy:

| Tên | Ý nghĩa | Context cần có |
| --- | --- | --- |
| `current_app` | Ứng dụng đang phục vụ hoạt động hiện tại | Application context |
| `g` | Không gian lưu tạm cho hoạt động thuộc application context | Application context |
| `request` | Đường dẫn, header, body và thông tin HTTP request hiện tại | Request context |
| `session` | Giao diện dữ liệu phiên của request hiện tại | Request context |

`current_app` và `request` là các proxy theo context. Import chúng ở đầu module là bình thường; truy cập thuộc tính của chúng khi chưa có context tương ứng mới là vấn đề.

```python
from flask import current_app

# Không làm ở cấp module:
# DATABASE = current_app.config["DATABASE"]


def database_path():
    # Chỉ gọi hàm trong một application context phù hợp.
    return current_app.config["DATABASE"]
```

Không thay việc truyền tham số bằng `current_app` cho mọi thứ. Một hàm thuần tính giới hạn phân trang nên nhận `limit` như đối số. Chỉ tầng tích hợp cần biết giá trị đó đến từ cấu hình Flask.

### 4.2. `g` không phải biến toàn cục dùng chung cho tất cả request

`g` gắn với application context. Trong luồng HTTP thông thường, application context được tạo và kết thúc cùng hoạt động xử lý request. Dữ liệu trên `g` không phải kho lưu lâu dài. Flask mô tả rõ mô hình lưu tài nguyên và cleanup này trong [The Application Context](https://flask.palletsprojects.com/en/stable/appcontext/).

Chọn nơi lưu theo mục đích:

| Dữ liệu | Nơi phù hợp trong thiết kế thông thường |
| --- | --- |
| Cấu hình đường dẫn database | `app.config`, thiết lập trước khi phục vụ |
| Kết nối tạm đang dùng trong hoạt động hiện tại | `g`, kèm cleanup |
| Tiêu đề ghi chú người dùng vừa gửi | Biến cục bộ sau khi kiểm tra `request` |
| Nội dung ghi chú phải còn ở request sau | Cơ sở dữ liệu |
| Thông tin phiên cần qua nhiều request | Cơ chế session được cấu hình thích hợp |
| Cache dùng chung giữa nhiều worker | Dịch vụ cache ngoài tiến trình hoặc giải pháp có chủ đích |

Flask session không phải SQLAlchemy session. Một bên là giao diện phiên HTTP; bên kia là khái niệm của ORM và giao dịch. Với cơ chế session cookie mặc định của Flask, dữ liệu được ký chứ không được mã hóa; không dùng nó làm nơi cất bí mật. Ví dụ bên dưới không cần session nên không cấu hình `SECRET_KEY`.

Nếu một đoạn mã chủ động giữ một application context bên ngoài nhiều thao tác, dữ liệu `g` tồn tại theo context bên ngoài đó. Vì vậy, không viết fixture kiểm thử mở một application context toàn cục cho cả bộ test rồi cho rằng đã mô phỏng sự tách biệt của từng request.

### 4.3. Request cần app, nhưng app không nhất thiết cần request

Trong trường hợp HTTP thông thường:

```text
Nhận request
    → kích hoạt application context
    → kích hoạt request context
    → chạy hook trước request
    → gọi view hoặc error handler
    → tạo và xử lý response
    → teardown request context
    → teardown application context
```

Request context bảo đảm có application context phù hợp. Chiều ngược lại không đúng: `with app.app_context()` cho phép dùng `current_app` và `g`, nhưng không làm xuất hiện một `request`. Proxy request cũng không tự mang được sang thread khác. Xem [The Request Context](https://flask.palletsprojects.com/en/stable/reqcontext/).

Context chỉ xác định phạm vi truy cập; nó không phải khóa đồng bộ, không phải quyền truy cập dữ liệu và không phải giao dịch cơ sở dữ liệu. Có request context không có nghĩa người gọi đã được xác thực.

Các callback teardown cần chịu được trường hợp view chưa chạy hoặc tài nguyên chưa được tạo. Không dựa vào một `before_request` chắc chắn đã hoàn thành. Trong cleanup, lấy tài nguyên bằng `g.pop("db", None)` giúp trường hợp không có kết nối trở thành thao tác không làm gì.

## 5. Sản phẩm mẫu: API ghi chú có factory và kết nối theo context

Ví dụ dùng Flask, thư viện chuẩn `sqlite3`, Click do Flask phụ thuộc và pytest cho phần kiểm thử. Mã phục vụ mục đích học cấu trúc: chưa có xác thực, phân quyền, phân trang hoặc migration. Không mở API này công khai với dữ liệu thật mà chưa bổ sung các lớp cần thiết.

**Kịch bản đầu-cuối:** Một công cụ ghi chú cục bộ cần cho phép khởi tạo database qua CLI, nhận JSON qua HTTP và đọc lại bản ghi vừa tạo. Đầu vào nghiệm thu là một database mới, tiền tố `/api` và body `{"title":"Learn Flask contexts"}`. Sản phẩm gồm ba module ứng dụng bên dưới cùng bộ kiểm thử ở mục 6: chạy `init-db`, POST nhận `201` và `Location`, GET theo `Location` nhận cùng `id` và `title`, còn GET danh sách thấy bản ghi đó. Body có `title` chỉ gồm khoảng trắng phải bị từ chối mà không thêm dòng vào database.

Cấu trúc dự án để người học tạo trong thư mục thực hành:

```text
notebook-project/
├── notebook_app/
│   ├── __init__.py
│   ├── db.py
│   └── notes.py
└── tests/
    └── test_notebook.py
```

Chạy lệnh từ `notebook-project`, nơi có package `notebook_app`. Tạo môi trường ảo và cài phụ thuộc theo cách phù hợp với hệ điều hành:

```bash
python -m venv .venv
# Kích hoạt .venv trước khi cài gói.
python -m pip install Flask pytest
```

Đây là lệnh thiết lập môi trường học, không phải tệp khóa phụ thuộc cho phát hành. Một dự án phát hành cần khai báo và khóa phiên bản theo quy trình của dự án đó.

### 5.1. Factory trong `notebook_app/__init__.py`

```python
from pathlib import Path

from flask import Flask


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=str(Path(app.instance_path) / "notebook.sqlite"),
        API_PREFIX="/api",
        MAX_CONTENT_LENGTH=16 * 1024,
    )

    if test_config is not None:
        app.config.from_mapping(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    from . import db
    from .notes import bp as notes_bp

    db.init_app(app)
    app.register_blueprint(
        notes_bp,
        url_prefix=app.config["API_PREFIX"],
    )

    return app
```

Factory chỉ tạo thư mục instance, cấu hình và đăng ký thành phần. Nó không kết nối database ngay, không tự tạo bảng và không gọi `app.run()`. `DATABASE` mặc định nằm trong instance folder, tách dữ liệu chạy khỏi các module mã nguồn. Nếu truyền đường dẫn database ở thư mục khác, nơi triển khai hoặc kiểm thử phải chuẩn bị thư mục cha đó.

`MAX_CONTENT_LENGTH` giới hạn kích thước body; nó không thay cho kiểm tra nội dung trường `title` ở tầng API.

### 5.2. Kết nối và lệnh quản trị trong `notebook_app/db.py`

```python
import sqlite3

import click
from flask import current_app, g


def get_db():
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"])
        connection.row_factory = sqlite3.Row
        g.db = connection

    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    connection = get_db()
    with connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS note (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL
                    CHECK (length(title) BETWEEN 1 AND 120)
            )
            """
        )


def init_app(app):
    app.teardown_appcontext(close_db)

    @app.cli.command("init-db")
    def init_db_command():
        init_db()
        click.echo("Database ready.")
```

Có ba thời điểm khác nhau:

1. `db.init_app(app)` đăng ký cleanup và lệnh CLI lúc setup.
2. `get_db()` mở kết nối lần đầu khi một hoạt động thật sự cần database.
3. `close_db()` đóng kết nối khi application context tương ứng kết thúc.

Nhiều lần gọi `get_db()` trong cùng context nhận cùng kết nối. Lệnh đăng ký bằng `@app.cli.command` được Flask chạy trong application context nên có thể dùng `get_db()` mà không giả lập request.

`with connection:` quản lý commit khi khối thành công và rollback khi khối lỗi theo cơ chế của `sqlite3`. Nó **không đóng kết nối**. Việc đóng thuộc cleanup của context. `CREATE TABLE IF NOT EXISTS` giúp lệnh khởi tạo không xóa bảng đã tồn tại; nó không cập nhật schema cũ khi định nghĩa bảng thay đổi và không thay thế migration.

Cách quản lý kết nối lười bằng `g` và teardown có thể đối chiếu với [Define and Access the Database trong Flask Tutorial](https://flask.palletsprojects.com/en/stable/tutorial/database/). Khi chuyển sang ORM hoặc pool kết nối, phải dùng quy tắc tài nguyên của thư viện đó, không sao chép máy móc một kết nối SQLite sang mô hình khác.

### 5.3. Blueprint trong `notebook_app/notes.py`

```python
from flask import Blueprint, jsonify, request, url_for

from .db import get_db

bp = Blueprint("notes", __name__)


@bp.get("/notes")
def list_notes():
    rows = get_db().execute(
        "SELECT id, title FROM note ORDER BY id"
    ).fetchall()
    return jsonify({"items": [dict(row) for row in rows]})


@bp.get("/notes/<int:note_id>")
def get_note(note_id):
    row = get_db().execute(
        "SELECT id, title FROM note WHERE id = ?",
        (note_id,),
    ).fetchone()

    if row is None:
        return jsonify({"error": "note_not_found"}), 404

    return jsonify(dict(row))


@bp.post("/notes")
def create_note():
    if not request.is_json:
        return jsonify({"error": "json_required"}), 415

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "json_object_required"}), 400

    title = payload.get("title")
    if not isinstance(title, str):
        return jsonify({"error": "title_must_be_string"}), 400

    title = title.strip()
    if not 1 <= len(title) <= 120:
        return jsonify({"error": "title_length_invalid"}), 400

    connection = get_db()
    with connection:
        cursor = connection.execute(
            "INSERT INTO note (title) VALUES (?)",
            (title,),
        )
        note_id = cursor.lastrowid

    return (
        jsonify({"id": note_id, "title": title}),
        201,
        {"Location": url_for("notes.get_note", note_id=note_id)},
    )
```

View đọc request, kiểm tra đầu vào, thực hiện thao tác và tạo response. Các câu SQL dùng tham số `?`, không ghép trực tiếp dữ liệu người dùng vào chuỗi truy vấn. `url_for()` sử dụng endpoint của Blueprint để tạo đường dẫn tài nguyên mới.

Trong ví dụ này, `silent=True` được dùng có chủ đích: JSON sai cú pháp trả về `None`, rồi bị nhánh kiểm tra object từ chối bằng lỗi `400`. JSON hợp lệ nhưng là array, chuỗi hoặc `null` cũng không được chấp nhận. Nhánh `415` dành cho request không khai báo kiểu JSON được chấp nhận. Không dùng `silent=True` rồi lặng lẽ coi đầu vào lỗi là một object rỗng và tiếp tục ghi dữ liệu.

Ở ứng dụng lớn hơn, phần truy vấn và nghiệp vụ nên được tách khỏi view. Tuy nhiên, ngay cả ví dụ nhỏ này cũng giữ được ranh giới quan trọng: module Blueprint không sở hữu đối tượng ứng dụng và không mở kết nối ở thời điểm import.

### 5.4. Chạy qua CLI

```bash
python -m flask --app notebook_app:create_app init-db
python -m flask --app notebook_app:create_app routes
python -m flask --app notebook_app:create_app run --debug
```

Flask nạp factory được chỉ định. `init-db` tạo bảng nếu chưa có. `routes` cho phép đối chiếu tên endpoint và URL đã đăng ký. Development server chỉ dùng cho phát triển cục bộ, không dùng thay máy chủ production.

Có thể gửi request từ terminal khác:

```bash
curl -i http://127.0.0.1:5000/api/notes

curl -i -X POST http://127.0.0.1:5000/api/notes \
  -H 'Content-Type: application/json' \
  -d '{"title":"Learn Flask contexts"}'

curl -i http://127.0.0.1:5000/api/notes/1
```

Nếu dùng một database mới, GET đầu tiên có `items` rỗng; POST trả `201` và header `Location: /api/notes/1`; GET cuối trả ghi chú vừa tạo. Nếu database đã có dữ liệu, ID có thể khác. Dùng giá trị `Location` trong response thực tế thay vì luôn giả định ID bằng `1`.

### 5.5. Phân tích thiết kế và nhánh ngoại lệ

- **Factory nhận cấu hình thay thế:** Cùng package có thể tạo app phát triển và app kiểm thử dùng database khác nhau. Nạp cấu hình trước `db.init_app()` bảo đảm tích hợp nhìn thấy đúng giá trị ngay từ bước setup.
- **Blueprint chỉ khai báo giao diện:** `notes.py` không import một `app` đã tồn tại. Endpoint `notes.get_note` giữ nguyên khi đổi tiền tố URL, nên `Location` được tạo theo nơi gắn Blueprint thay vì một chuỗi cố định.
- **Kết nối mở lười và đóng theo context:** Request không cần database thì không mở connection; CLI và HTTP cùng dùng được `get_db()`. Khối `with connection:` sở hữu giao dịch, còn teardown chỉ sở hữu cleanup, tránh việc response lỗi vẫn dẫn tới commit ngầm.
- **Từ chối đầu vào trước khi ghi:** Kiểm tra kiểu JSON, kiểu trường và độ dài sau `strip()` diễn ra trước `get_db()`. Nhánh `title` rỗng trả `400`, không tạo ghi chú; body không có kiểu JSON trả `415`. Nếu GET một ID không tồn tại, API trả `404` với `note_not_found`, không trả một object rỗng dễ bị hiểu nhầm là thành công.

## 6. Kiểm thử đúng cấp: hàm, context hay request đầy đủ?

Không phải bài kiểm thử Flask nào cũng cần chạy một HTTP request. Chọn phạm vi nhỏ nhất nhưng vẫn thực sự đi qua hành vi cần kiểm tra:

| Mục tiêu | Công cụ phù hợp |
| --- | --- |
| Hàm nghiệp vụ thuần | Gọi trực tiếp, không cần Flask context |
| Hàm đọc cấu hình hoặc dùng `g` | `with app.app_context()` |
| Hàm cần dữ liệu `request` nhưng không kiểm tra luồng dispatch | `with app.test_request_context("/api/notes")` |
| Route, hook, status code và response | `app.test_client()` |
| Lệnh đã đăng ký qua Flask CLI | `app.test_cli_runner()` |

`test_request_context()` tạo context, **không tự chạy view hoặc `before_request`**. Nếu đang kiểm tra đăng nhập được thực hiện trong hook mà chỉ tạo context, kết quả chưa phản ánh luồng HTTP thật. Tài liệu [Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/) phân biệt rõ các công cụ này.

Đặt nội dung sau trong `tests/test_notebook.py` của dự án thực hành:

```python
import pytest
from flask import (
    g,
    has_app_context,
    has_request_context,
    request,
    url_for,
)

from notebook_app import create_app
from notebook_app.db import get_db


@pytest.fixture()
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.sqlite"),
    })
    result = application.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0, result.output
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def test_create_and_fetch_note(client):
    response = client.post(
        "/api/notes",
        json={"title": "  Factory example  "},
    )
    assert response.status_code == 201
    assert response.json["title"] == "Factory example"

    location = response.headers["Location"]
    detail = client.get(location)
    assert detail.status_code == 200
    assert detail.json == response.json

    listing = client.get("/api/notes")
    assert listing.status_code == 200
    assert listing.json["items"] == [response.json]


def test_invalid_input_does_not_create_note(client):
    response = client.post("/api/notes", json={"title": "   "})
    assert response.status_code == 400
    assert client.get("/api/notes").json == {"items": []}


def test_context_boundaries(app):
    assert not has_app_context()
    assert not has_request_context()

    with app.app_context():
        assert has_app_context()
        assert not has_request_context()
        g.marker = "temporary"

    with app.app_context():
        assert "marker" not in g

    with app.test_request_context("/api/notes?format=short"):
        assert has_app_context()
        assert has_request_context()
        assert request.args["format"] == "short"
        assert url_for("notes.list_notes") == "/api/notes"

    assert not has_app_context()
    assert not has_request_context()


def test_connection_is_reused_only_in_its_context(app):
    with app.app_context():
        first = get_db()
        assert get_db() is first

    with app.app_context():
        second = get_db()
        assert second is not first
        assert get_db() is second


def test_two_applications_have_independent_data(tmp_path):
    first = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "first.sqlite"),
        "API_PREFIX": "/one",
    })
    second = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "second.sqlite"),
        "API_PREFIX": "/two",
    })
    assert first is not second

    for application in (first, second):
        result = application.test_cli_runner().invoke(args=["init-db"])
        assert result.exit_code == 0, result.output

    first_client = first.test_client()
    second_client = second.test_client()
    created = first_client.post("/one/notes", json={"title": "Only first"})
    assert created.status_code == 201
    assert len(first_client.get("/one/notes").json["items"]) == 1
    assert second_client.get("/two/notes").json == {"items": []}
    assert second_client.get("/one/notes").status_code == 404
```

Chạy trong dự án thực hành:

```bash
python -m pytest -q
```

Các ca trên kiểm tra hợp đồng cấu trúc, không chỉ JSON đầu ra: CLI có thể truy cập database; factory tạo hai app độc lập; cùng một Blueprint có thể được gắn vào hai app với tiền tố khác nhau; kết nối được lấy theo context; dữ liệu trên `g` không tồn tại sang context mới.

Database kiểm thử là tệp trong `tmp_path`. Không đổi đơn giản thành `":memory:"` rồi kỳ vọng bảng tạo bởi lệnh CLI còn tồn tại ở request sau: SQLite in-memory thông thường thuộc kết nối tạo nó, trong khi ví dụ đóng và mở lại kết nối theo context.

Không cần mở application context bao quanh mọi lần gọi test client. Client tự đi qua vòng đời HTTP. Nếu dùng `with client:` để quan sát context sau một request, đó là cơ chế giữ context phục vụ kiểm thử; cần tránh diễn giải nó như vòng đời của request production.

## 7. Khi rời HTTP: CLI, tác vụ nền và phát hành

### 7.1. Script quản trị cần context nào?

Một script ngoài Flask CLI có thể tạo app rồi mở application context cho đúng phần công việc:

```python
from notebook_app import create_app
from notebook_app.db import get_db

app = create_app()

with app.app_context():
    row = get_db().execute("SELECT COUNT(*) AS total FROM note").fetchone()
    total = row["total"]

print(total)
```

Đoạn này giả định database đã được khởi tạo. Không cần request context vì thao tác không đọc header, cookie hay body HTTP. Có thể truy cập trực tiếp `app.config` khi đang cầm đối tượng app; chỉ những đoạn sử dụng proxy hoặc tài nguyên theo context mới cần phạm vi tương ứng.

Không khắc phục mọi lỗi context bằng cách đặt `app.app_context().push()` ở đầu chương trình và không bao giờ pop. Dùng `with` giúp kết thúc phạm vi kể cả khi có lỗi, đồng thời cho cleanup cơ hội chạy.

### 7.2. Không chuyển proxy sang tác vụ nền

Tác vụ được hàng đợi chạy sau khi request kết thúc không thể dựa vào `request`, `g` hoặc kết nối đang dùng của request trước đó. Một hướng thiết kế là:

```text
View
    → xác thực và phân quyền người gọi
    → kiểm tra đầu vào
    → lưu thay đổi cần thiết và commit
    → gửi payload đơn giản: note_id, actor_id, correlation_id

Worker nền
    → dùng cấu hình triển khai của worker để tạo app
    → mở application context cho một tác vụ nếu cần tích hợp Flask
    → tự lấy kết nối, đọc lại dữ liệu và xử lý
    → giải phóng tài nguyên khi kết thúc tác vụ
```

Payload nên chứa các giá trị có thể tuần tự hóa và lượng thông tin tối thiểu cần thiết, không chứa proxy Flask hoặc connection đang mở. Worker phải xử lý trường hợp bản ghi đã thay đổi hay không còn tồn tại. Nếu lưu database và gửi job phải bảo đảm nhất quán, cần một thiết kế giao dịch phù hợp, chẳng hạn transactional outbox; application context không giải quyết tính nguyên tử giữa hai hệ thống.

Một thread trong cùng tiến trình cũng không mặc nhiên được quyền dùng connection của thread xử lý HTTP. Sao chép context không biến tài nguyên thành thread-safe. Giải pháp bền vững là truyền dữ liệu rõ ràng và để công việc sở hữu tài nguyên của nó.

### 7.3. Điểm nạp cho máy chủ

Máy chủ WSGI cần nhận được ứng dụng hoặc biết cách gọi factory theo cú pháp của máy chủ đó. Một module điểm nạp có thể đơn giản như:

```python
# Ví dụ nội dung wsgi.py trong dự án phát hành.
from notebook_app import create_app

application = create_app()
```

Module này tạo ứng dụng khi máy chủ nạp nó, nhưng không gọi development server. Không đưa `init_db()` vào đây để ngầm sửa database mỗi lần worker khởi động. Bước migration và chuẩn bị dữ liệu thuộc quy trình phát hành riêng.

Factory không có nghĩa cả cụm chỉ có một app instance. Nhiều tiến trình có thể có nhiều đối tượng app. Biến Python cấp module, `app.config` và `g` không phải cơ chế chia sẻ trạng thái giữa các tiến trình. Dữ liệu cần thống nhất phải nằm trong hệ thống được thiết kế để chia sẻ.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Working outside of application context` khi import | Truy cập `current_app` hoặc `g` ở cấp module | Chuyển truy cập vào hàm thực thi; truyền `app` trực tiếp cho bước setup |
| Có `app.app_context()` nhưng vẫn lỗi request context | Mã đang đọc `request` hoặc `session` ngoài HTTP | Tách dữ liệu đầu vào thành tham số; chỉ tạo request context trong kiểm thử cần nó |
| `BuildError` khi gọi `url_for` | Nhầm URL với endpoint hoặc quên tiền tố Blueprint | Kiểm tra danh sách `routes`, dùng `notes.get_note` cùng tham số bắt buộc |
| Route của Blueprint luôn trả 404 | Chưa đăng ký Blueprint hoặc gọi sai URL prefix | Kiểm tra factory và `app.url_map` trước khi điều tra view |
| Request sau vẫn thấy dữ liệu cũ trên `g` trong test | Test giữ một application context bên ngoài quá lâu | Thu hẹp context; để test client quản lý request bình thường |
| Database kiểm thử làm thay đổi dữ liệu phát triển | Cấu hình kiểm thử được áp dụng quá muộn hoặc dùng chung đường dẫn | Nạp cấu hình trước tích hợp, tạo database riêng cho từng test |
| `no such table` sau khi dùng database in-memory | Bảng được tạo trên kết nối đã đóng | Dùng tệp tạm như ví dụ hoặc thiết kế quản lý kết nối in-memory có chủ đích |
| Bắt đầu lỗi khi dùng nhiều thread | Chia sẻ connection hoặc proxy qua ranh giới thực thi | Tạo phạm vi tài nguyên riêng; không tắt kiểm tra thread chỉ để che lỗi |
| Cấu hình hoặc route thay đổi không nhất quán giữa worker | Thực hiện setup trong lúc đang phục vụ | Đưa setup về factory và triển khai lại đồng nhất |

Teardown là nơi giải phóng tài nguyên, không phải nơi quyết định thành công nghiệp vụ. Đặc biệt, không “commit mọi thứ nếu `error is None`”: một lỗi có thể đã được handler chuyển thành response nên tham số teardown không còn diễn đạt kết quả nghiệp vụ. Đặt ranh giới commit/rollback tại thao tác có chủ đích hoặc dùng cơ chế giao dịch được thiết kế rõ ràng.

## Bài thực hành

Mỗi bài dùng một app và tệp SQLite tạm mới, đã chạy `init-db`, trừ khi đề quy định khác. Có thể đặt các kiểm thử bổ sung trong `tests/test_notebook.py`; không dùng database phát triển.

1. **Cơ bản, thay vị trí gắn Blueprint.** Tạo app với `API_PREFIX="/v2"` và database trống. Giữ nguyên `notes.py`, POST `{"title":"First v2 note"}`. Đầu ra cần có: kiểm thử xác nhận status `201`, `Location` bắt đầu bằng `/v2/notes/`, GET theo header trả cùng dữ liệu, GET `/api/notes` trả `404`. Giải thích vì sao endpoint vẫn là `notes.get_note`.
2. **Biên đầu vào HTTP.** Với client mặc định, gửi độc lập ba POST tới `/api/notes`: body thô `{"title":` kèm `application/json`; JSON array `[]`; body `title=abc` kèm `text/plain`. Đầu ra là ba kiểm thử xác nhận lần lượt mã `400`, `400`, `415`, đúng mã lỗi JSON của ví dụ và danh sách vẫn rỗng sau từng request.
3. **Tài nguyên khi có ngoại lệ.** Trong một application context mới, gọi `get_db()` hai lần, giữ tham chiếu connection bên ngoài, rồi chủ động ném `ValueError("abort operation")`. Bắt lỗi bên ngoài khối `with`. Đầu ra là kiểm thử chứng minh hai lần gọi trong context dùng cùng connection, connection cũ đã đóng dù có lỗi và context kế tiếp lấy connection khác. Không tắt teardown hoặc mở context bao trùm cả test.
4. **Tổng hợp CLI và cô lập ứng dụng.** Thêm lệnh `count-notes` vào `db.init_app(app)`; lệnh chỉ in số bản ghi và không đọc `request`. Tạo hai app dùng hai tệp database riêng và tiền tố `/one`, `/two`; thêm hai ghi chú vào app thứ nhất, để app thứ hai trống. Đầu ra gồm mã lệnh và kiểm thử CLI runner: kết quả lần lượt `2` và `0`, exit code đều `0`, dữ liệu không đổi sau khi đếm. Nêu nơi mở và đóng connection trong mỗi lần gọi lệnh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**1. Thay tiền tố URL**

```python
def test_v2_prefix(tmp_path):
    application = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "v2.sqlite"),
        "API_PREFIX": "/v2",
    })
    result = application.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0, result.output
    client = application.test_client()
    response = client.post("/v2/notes", json={"title": "First v2 note"})
    assert response.status_code == 201
    location = response.headers["Location"]
    assert location.startswith("/v2/notes/")
    fetched = client.get(location)
    assert fetched.status_code == 200
    assert fetched.json == response.json
    assert client.get("/api/notes").status_code == 404
```

Tên Blueprint và tên view quyết định endpoint; `url_prefix` chỉ thay URL khi đăng ký. Vì view dùng `url_for("notes.get_note", note_id=note_id)`, header tự theo tiền tố mới.

**2. Ba nhánh từ chối đầu vào**

```python
@pytest.mark.parametrize(
    "body, content_type, expected_status, expected_error",
    [
        ('{"title":', "application/json", 400, "json_object_required"),
        ('[]', "application/json", 400, "json_object_required"),
        ('title=abc', "text/plain", 415, "json_required"),
    ],
)
def test_rejected_bodies(
    client, body, content_type, expected_status, expected_error
):
    response = client.post(
        "/api/notes", data=body, content_type=content_type
    )
    assert response.status_code == expected_status
    assert response.json == {"error": expected_error}
    assert client.get("/api/notes").json == {"items": []}
```

`silent=True` biến lỗi giải mã thành `None`, còn array giải mã thành list; cả hai đều không phải dict. Nhánh kiểm tra content type chạy trước nên body `text/plain` nhận `415`. Fixture `client` tạo app và database mới cho mỗi ca tham số hóa.

**3. Cleanup vẫn chạy khi khối công việc lỗi**

Thêm `import sqlite3` vào đầu tệp kiểm thử.

```python
def test_connection_closes_on_error(app):
    with pytest.raises(ValueError, match="abort operation"):
        with app.app_context():
            first = get_db()
            assert get_db() is first
            raise ValueError("abort operation")

    with pytest.raises(sqlite3.ProgrammingError):
        first.execute("SELECT 1")

    with app.app_context():
        second = get_db()
        assert second is not first
        assert get_db() is second
        assert second.execute("SELECT 1").fetchone()[0] == 1
```

Khối `with app.app_context()` tháo context kể cả khi có ngoại lệ, nên callback đã đăng ký đóng connection. Tham chiếu Python `first` vẫn tồn tại nhưng không còn là kết nối sử dụng được; không cần kiểm tra chuỗi thông báo lỗi phụ thuộc phiên bản.

**4. Lệnh quản trị và hai app độc lập**

Thêm khối sau bên trong hàm `init_app(app)` của `db.py`, ngang mức với phần đăng ký `init-db`:

```python
    @app.cli.command("count-notes")
    def count_notes_command():
        row = get_db().execute("SELECT COUNT(*) AS total FROM note").fetchone()
        click.echo(row["total"])
```

Kiểm thử không cần tạo request context cho lệnh:

```python
def test_count_command_isolated(tmp_path):
    first = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "count-first.sqlite"),
        "API_PREFIX": "/one",
    })
    second = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "count-second.sqlite"),
        "API_PREFIX": "/two",
    })
    for application in (first, second):
        result = application.test_cli_runner().invoke(args=["init-db"])
        assert result.exit_code == 0, result.output

    first_client = first.test_client()
    second_client = second.test_client()
    for title in ("A", "B"):
        assert first_client.post(
            "/one/notes", json={"title": title}
        ).status_code == 201

    before_first = first_client.get("/one/notes").json
    before_second = second_client.get("/two/notes").json
    assert len(before_first["items"]) == 2
    assert before_second == {"items": []}
    for application, expected in ((first, "2"), (second, "0")):
        result = application.test_cli_runner().invoke(args=["count-notes"])
        assert result.exit_code == 0, result.output
        assert result.output.strip() == expected

    assert first_client.get("/one/notes").json == before_first
    assert second_client.get("/two/notes").json == before_second
```

Flask tạo application context cho mỗi lệnh đã đăng ký; `get_db()` mở connection khi câu SELECT cần nó và teardown đóng connection khi context kết thúc. Hai đường dẫn database bảo đảm dữ liệu độc lập; `API_PREFIX` chỉ kiểm soát URL, không phải cơ chế phân vùng database.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao import `current_app` ở đầu module hợp lệ nhưng đọc `current_app.config` ngay khi import có thể gây lỗi?
2. `g` và `app.config` khác nhau thế nào về phạm vi sống? Có thể dùng chúng để chia sẻ dữ liệu giữa nhiều tiến trình WSGI không?
3. Khi đã có `with app.app_context()`, có thể đọc `request.headers` chưa? Giải thích chiều phụ thuộc giữa hai loại context.
4. Vì sao `app.test_request_context()` không đủ để kiểm chứng một hook xác thực `before_request`?
5. `with connection:` và `teardown_appcontext` giải quyết hai việc gì khác nhau? Vì sao không nên commit vô điều kiện trong teardown?
6. Khi đưa việc xử lý ghi chú sang worker nền, nên truyền dữ liệu nào thay cho `request` và connection hiện tại? Điều gì xảy ra nếu ghi chú đã bị xóa trước lúc worker chạy?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Import chỉ lấy tên proxy; truy cập thuộc tính mới yêu cầu proxy tìm app hiện hành. Trong import thông thường chưa có application context, nên hãy truy cập bên trong hàm được gọi đúng phạm vi hoặc dùng đối tượng `app` trực tiếp lúc setup.
2. `g` sống theo application context, còn `app.config` thuộc đối tượng app và được thiết lập trước khi phục vụ. Cả hai đều không tạo bộ nhớ chung giữa các tiến trình; dữ liệu cần nhất quán phải nằm trong database, cache ngoài tiến trình hoặc hệ thống chia sẻ phù hợp.
3. Chưa thể đọc header chỉ với application context: không có HTTP request để cung cấp `request`. Request context bảo đảm có app context tương ứng, nhưng app context cũng phục vụ CLI nên không bắt buộc có request.
4. Công cụ đó chỉ tạo phạm vi dữ liệu request, không tự dispatch qua hook hay view. Dùng test client gửi request tới route chịu hook và kiểm tra response thì mới kiểm chứng được luồng xác thực thực tế.
5. Khối connection trong ví dụ quản lý commit/rollback; teardown giải phóng kết nối. Một lỗi nghiệp vụ có thể đã được chuyển thành response, nên `error is None` ở teardown không chứng minh giao dịch cần commit. Quyết định ghi dữ liệu phải nằm ở ranh giới nghiệp vụ có chủ đích.
6. Truyền payload có thể tuần tự hóa như `note_id`, `actor_id`, `correlation_id`, rồi worker tự lấy kết nối trong phạm vi công việc của nó. Nếu không còn bản ghi, worker phải có nhánh kết thúc an toàn hoặc báo kết quả không còn dữ liệu theo chính sách tác vụ; không dùng lại object hay connection cũ để che việc dữ liệu đã đổi.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi factory hai lần tạo hai đối tượng app khác nhau, không khởi động máy chủ hoặc tạo lại bảng ngầm.
- [ ] Cấu hình kiểm thử và đường dẫn database được áp dụng trước khi khởi tạo tích hợp.
- [ ] Import module không đọc thuộc tính của proxy context hoặc mở kết nối database.
- [ ] Blueprint và CLI được đăng ký trước request đầu tiên; `routes` hiển thị đúng endpoint và URL prefix.
- [ ] POST hợp lệ trả `201`; `Location` theo prefix cấu hình và GET theo header đọc lại đúng ghi chú.
- [ ] Các ca JSON lỗi, array, thiếu kiểu JSON và title rỗng trả đúng lỗi, không tạo bản ghi.
- [ ] Hai lần lấy connection trong một context dùng cùng tài nguyên; context mới không dùng lại connection đã đóng.
- [ ] Teardown an toàn khi chưa có connection và khi có ngoại lệ; commit/rollback không bị dồn vào cleanup.
- [ ] CLI dùng được database mà không giả lập request; hai app dùng tệp database riêng không nhìn thấy dữ liệu của nhau.
- [ ] Test dùng client để kiểm chứng hook/route, không giữ application context toàn cục làm sai vòng đời `g`.
- [ ] Payload tác vụ nền không mang proxy hay connection; worker có nhánh xử lý bản ghi không còn tồn tại.
- [ ] Trước triển khai thật, đã tách migration khỏi WSGI entry point và bổ sung xác thực, phân quyền; không dùng development server để phục vụ production.

## Ghi nhớ

Thiết kế đạt mục đích khi có thể tạo app mà không khởi động máy chủ, gắn các Blueprint trước khi phục vụ, truy cập đúng context và để mỗi hoạt động chịu trách nhiệm về tài nguyên của mình. Đây là nền tảng để nhánh Flask mở rộng từ API nhỏ sang ứng dụng có CLI, database, tác vụ nền và quy trình kiểm thử, đóng gói, phát hành rõ ràng.

## Tài liệu tham khảo

- [Flask: Application Factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/): Tra cứu cách tạo nhiều app, truyền cấu hình kiểm thử và tích hợp extension qua `init_app`.
- [Flask: Modular Applications with Blueprints](https://flask.palletsprojects.com/en/stable/blueprints/): Tra cứu đăng ký Blueprint, URL prefix, tên endpoint và phạm vi hook/error handler.
- [Flask: The Application Context](https://flask.palletsprojects.com/en/stable/appcontext/): Tra cứu vòng đời `current_app`, `g`, context của CLI và mẫu giải phóng tài nguyên.
- [Flask: The Request Context](https://flask.palletsprojects.com/en/stable/reqcontext/): Tra cứu quan hệ app/request context, thứ tự teardown và giới hạn khi chuyển sang thread khác.
- [Flask: Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/): Tra cứu fixture, test client, CLI runner và khác biệt giữa context thử nghiệm với dispatch request.
- [Flask Tutorial: Define and Access the Database](https://flask.palletsprojects.com/en/stable/tutorial/database/): Đối chiếu mẫu kết nối lười qua `g`, đăng ký cleanup và lệnh quản trị database.
