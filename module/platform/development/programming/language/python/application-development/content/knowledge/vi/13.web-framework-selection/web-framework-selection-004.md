# Ghép template, static file và session vào luồng request response có bảo vệ biểu mẫu Flask

> **Trọng tâm bài học:** ghép view, template Jinja, static file và cookie session thành luồng GET → POST → redirect → GET có thể kiểm chứng. **Nguyên tắc cốt lõi:** chỉ ghi trạng thái sau khi CSRF và dữ liệu đều hợp lệ; chữ ký cookie, autoescape, CSRF và PRG bảo vệ các ranh giới khác nhau, không thay thế cho nhau.

## Mục tiêu học tập

- Phân biệt công việc của view, template, static file và session trong một request.
- Theo dõi GET hiển thị biểu mẫu và POST cập nhật trạng thái bằng method, status và header.
- Áp dụng Flask-WTF để kiểm tra dữ liệu và bảo vệ CSRF mà không tự chế cơ chế token.
- Giải thích giới hạn của cookie session, autoescape và mẫu Post/Redirect/Get.
- Viết kiểm thử tích hợp giữ nguyên CSRF, rồi xác định cấu hình còn thiếu trước khi phát hành bằng máy chủ WSGI.

Trong chương **Lựa chọn framework web** của module **PYTHON_APPLICATION_DEVELOPMENT**, Flask là một lựa chọn cho ứng dụng trả HTML từ máy chủ khi nhóm muốn tự chọn các thành phần đi kèm. Một route trả được chuỗi HTML chưa phải một luồng biểu mẫu hoàn chỉnh: cần tách giao diện, phục vụ tài nguyên tĩnh, giữ trạng thái giữa các request và kiểm tra mọi thay đổi ở phía máy chủ.

Bài này xây dựng ứng dụng tùy chọn đọc sách nhỏ, không có đăng nhập và không kết nối cơ sở dữ liệu. Người dùng đặt tên hiển thị, chọn giao diện sáng hoặc tối, rồi quay về trang chủ. Đây là dữ liệu minh họa không nhạy cảm, phù hợp để quan sát request, response, cookie và token CSRF mà không tác động hệ thống bên ngoài.

Cần biết trước: hàm Python, package, môi trường ảo, HTTP method, status code và HTML form cơ bản. Các đoạn mã bên dưới tạo thành một ví dụ liền mạch; đường dẫn trong tiêu đề mỗi đoạn là vị trí tệp trong dự án minh họa.

## 1. Ghép đúng trách nhiệm trước khi ghép mã

| Thành phần | Nhận gì, tạo gì | Không nên chịu trách nhiệm |
| --- | --- | --- |
| View Flask | Nhận request, điều phối kiểm tra, cập nhật trạng thái, chọn response | Ghép HTML bằng chuỗi với dữ liệu nhập vào |
| Form Flask-WTF/WTForms | Chuyển dữ liệu nhập thành field, kiểm tra và cung cấp lỗi | Quyết định quyền truy cập tài khoản |
| Template Jinja | Nhận dữ liệu đã chuẩn bị, tạo HTML | Ghi cơ sở dữ liệu hoặc quyết định nghiệp vụ |
| Static file | CSS, ảnh, JavaScript đã phát hành cùng ứng dụng | Chứa khóa bí mật hay dữ liệu riêng của người dùng |
| Session | Giữ một ít trạng thái gắn với trình duyệt qua nhiều request | Thay thế cơ sở dữ liệu hoặc kho bí mật |

`render_template()` tạo HTML trên máy chủ. Trình duyệt nhận HTML rồi mới yêu cầu CSS qua URL trong thẻ `link`. Do đó, tải trang HTML thành công và tải stylesheet thành công là hai việc cần quan sát riêng. Flask cung cấp endpoint `static` cho tài nguyên trong thư mục tương ứng; dùng `url_for('static', filename='style.css')` thay vì tự nối đường dẫn. Xem [hướng dẫn static file của Flask](https://flask.palletsprojects.com/en/stable/tutorial/static/).

Việc lựa chọn Flask cũng đồng nghĩa với lựa chọn các thành phần bổ sung. Trong bài, Flask xử lý HTTP và template, Flask-WTF nối form với request và CSRF, WTForms định nghĩa field và validator. Cơ sở dữ liệu, xác thực, tác vụ nền và triển khai WSGI là các quyết định riêng, không xuất hiện chỉ vì đã cài Flask.

## 2. Hai lượt đi qua ứng dụng

```mermaid
flowchart TD
    A["GET /preferences"] --> B["Đọc session và tạo form có token"]
    B --> C["Render HTML bằng Jinja"]
    C --> D["Trình duyệt yêu cầu CSS qua endpoint static"]
    C --> E["Người dùng gửi POST /preferences"]
    E --> F{"CSRF hợp lệ?"}
    F -->|Không| G["400: không ghi tùy chọn; mở form mới"]
    F -->|Có| H{"Các field hợp lệ?"}
    H -->|Không| I["422: giữ dữ liệu form và hiển thị lỗi"]
    H -->|Có| J["Ghi session và flash"]
    J --> K["Redirect 303 tới GET /"]
    K --> L["Render kết quả; tiêu thụ flash"]
```

Hai nhánh `400` và `422` đều không ghi tùy chọn nhưng có nguyên nhân và đường phục hồi khác nhau. Request CSS không tham gia quyết định lưu form; nó tải tài nguyên công khai sau khi trình duyệt đọc HTML.

### GET: lấy biểu mẫu

```text
Trình duyệt -- GET /preferences, kèm cookie nếu có --> Flask
    Flask mở session trong request context
    View tạo PreferencesForm và điền giá trị hiện tại
    Jinja render preferences.html, kế thừa base.html
    Response 200: HTML có hidden CSRF token
    Session có thể được ghi lại qua Set-Cookie
Trình duyệt -- GET URL stylesheet --> Endpoint static
    Response CSS, hoặc được dùng lại từ bộ nhớ đệm
```

Ở lượt đầu, việc tạo token có thể làm session thay đổi dù đây là GET. Quy tắc thiết kế là **GET không sửa dữ liệu nghiệp vụ**, không phải GET tuyệt đối không được có `Set-Cookie`.

### POST: kiểm tra rồi mới cập nhật

```text
POST /preferences
    |
    +-- Không qua kiểm tra CSRF --> Trang lỗi 400, không lưu tùy chọn
    |
    +-- CSRF hợp lệ
           |
           +-- Field không hợp lệ --> Render lại form, 422, không lưu
           |
           +-- Field hợp lệ --> Ghi session, tạo flash
                                    |
                                    +--> Redirect 303 tới GET /
                                             |
                                             +--> HTML mới có tùy chọn và thông báo
```

Mã `422` cho lỗi field là quy ước của ví dụ, không phải mặc định bắt buộc của Flask. Với lỗi CSRF, ta giữ mã `400`. Không trả `200` chỉ vì trang lỗi đã render được.

**Post/Redirect/Get (PRG)** tách bước ghi khỏi trang kết quả. Refresh trang kết quả lặp lại GET, không tự gửi lại POST cũ. PRG không ngăn hai POST liên tiếp trước khi redirect; với thanh toán hoặc tạo đơn, vẫn cần thiết kế chống ghi trùng ở tầng nghiệp vụ.

## 3. Những lớp bảo vệ không thay thế nhau

### Session mặc định là cookie có chữ ký

Với cấu hình mặc định, Flask lưu dữ liệu session trong cookie có chữ ký, không mã hóa nội dung. Người giữ cookie có thể đọc dữ liệu. Chữ ký giúp phát hiện việc sửa dữ liệu khi khóa vẫn bí mật. Vì vậy, ví dụ chỉ lưu tên hiển thị và giao diện; không lưu mật khẩu, khóa API hay hồ sơ riêng. Xem [phần Sessions trong Flask Quickstart](https://flask.palletsprojects.com/en/stable/quickstart/#sessions).

Tên hiển thị do người dùng tự nhập **không chứng minh danh tính**. Sau này, nếu bổ sung đăng nhập, phải xác thực người dùng và kiểm tra quyền trên máy chủ cho từng thao tác. Việc có một cookie hoặc có token CSRF không thực hiện thay hai việc đó.

### CSRF bảo vệ request thay đổi trạng thái

Trình duyệt quản lý việc gửi cookie. Chỉ yêu cầu POST không đủ để chứng minh thao tác xuất phát từ biểu mẫu của ứng dụng. Ta dùng `CSRFProtect` cho toàn ứng dụng và đặt token trong form bằng `hidden_tag()`. Không viết thuật toán tạo hay so sánh token thủ công. Khi kiểm tra CSRF thất bại, Flask-WTF phát sinh `CSRFError`; ứng dụng có thể định nghĩa trang lỗi riêng. Xem [CSRF Protection của Flask-WTF](https://flask-wtf.readthedocs.io/en/1.2.x/csrf/).

Token CSRF không phải mật khẩu và không phải mã dùng một lần cho mỗi lần bấm nút. Một token hợp lệ vẫn không bảo đảm giá trị field đúng, người gửi có quyền hay thao tác không bị lặp. Giữ token khỏi URL, log và tài nguyên tĩnh; để thư viện quản lý thời hạn và quan hệ với session.

### Kiểm tra dữ liệu và escape đầu ra

- Validator phía máy chủ quyết định tên dài bao nhiêu và giao diện nào được phép lưu.
- `required` hoặc `maxlength` của HTML chỉ hỗ trợ trải nghiệm nhập liệu.
- Autoescape giữ giá trị văn bản thành văn bản trong HTML; không dùng `|safe` để làm tên hiển thị trông “đúng định dạng”.
- Mọi thuộc tính HTML động phải được đặt trong dấu nháy. Không coi escape HTML là kiểm tra tính an toàn của một URL, CSS hay mã JavaScript động.

Flask bật autoescape cho template `.html` khi dùng `render_template()`. Dữ liệu đưa vào template không được đánh dấu an toàn tùy tiện. Xem [tích hợp Jinja trong Flask](https://flask.palletsprojects.com/en/stable/templating/).

## 4. Sản phẩm mẫu: ứng dụng tùy chọn đọc sách

**Kịch bản đầu-cuối:** một trình duyệt mới chưa có cookie mở `/preferences`, nhập `  Minh Anh  ` và chọn `dark`. Đầu vào được strip thành `Minh Anh`; kết quả phải là POST `303` về `/`, GET kết quả có lời chào và lớp `theme-dark`, kèm flash đúng một lần. Một client khác vẫn thấy `Bạn đọc/light`. Các tệp từ mục 4 đến mục 10 tạo thành một dự án hoàn chỉnh, không cần database hay dịch vụ ngoài.

**Sản phẩm bàn giao:** package `demo`, bốn template, stylesheet dùng chung và bộ kiểm thử tích hợp trong cây dưới đây. Mục 9 nêu cách khởi động và dấu hiệu quan sát được; mục 10 cung cấp các assertion cho hợp đồng đó.

Ba quyết định thiết kế chính:

1. **Form là cổng ghi duy nhất:** strip và validator phía máy chủ chạy trước khi ghi cả tên lẫn theme, tránh trạng thái lưu dở khi một field sai.
2. **Dữ liệu nghiệp vụ trong session chỉ gồm hai tùy chọn nhỏ:** ngoài metadata do thư viện quản lý như CSRF và flash, không đưa nội dung lớn vào cookie. Ví dụ không cần kho phía server cho các tùy chọn này, nhưng cũng không coi cookie có chữ ký là kho bí mật hay bằng chứng đăng nhập.
3. **HTML cá nhân hóa tách khỏi CSS công khai:** template kế thừa giữ khung trang thống nhất; `no-store` áp dụng cho HTML, còn stylesheet không thay đổi theo từng phiên.

**Nhánh biên:** POST có token hợp lệ nhưng tên chỉ gồm khoảng trắng hoặc theme là `sepia` trả `422`, giữ nguyên tùy chọn đã lưu và hiển thị lỗi. Nếu thiếu hoặc hết hạn token, trả trang `400` với đường về GET lấy form mới, không ghi dữ liệu và không tự lặp POST.

### Bố cục dự án và môi trường chạy thử

```text
reading-demo/
├── demo/
│   ├── __init__.py
│   ├── forms.py
│   ├── templates/
│   │   ├── base.html
│   │   ├── index.html
│   │   ├── preferences.html
│   │   └── csrf_error.html
│   └── static/
│       └── style.css
└── tests/
    └── test_preferences.py
```

Từ thư mục `reading-demo`, tạo môi trường riêng rồi cài thư viện:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install Flask Flask-WTF pytest
```

Trên Windows PowerShell, bước kích hoạt tương ứng là `.venv\Scripts\Activate.ps1`. Các lệnh sau dùng cú pháp shell POSIX. Khi đưa vào dự án thực, khóa phiên bản phụ thuộc theo quy trình của nhóm và chạy lại kiểm thử khi nâng cấp; không coi một lệnh cài không ghim phiên bản là bản phát hành tái lập được.

Không đặt tệp ứng dụng là `flask.py`, vì tên đó có thể che khuất package Flask khi import. Không đặt `.env`, tệp cơ sở dữ liệu hoặc thư mục sao lưu trong `static/`.

## 5. Định nghĩa hợp đồng dữ liệu bằng form

Tệp `demo/forms.py`:

```python
from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length


def strip_text(value):
    return value.strip() if isinstance(value, str) else value


class PreferencesForm(FlaskForm):
    display_name = StringField(
        "Tên hiển thị",
        filters=[strip_text],
        validators=[
            DataRequired(message="Hãy nhập tên hiển thị."),
            Length(min=1, max=60, message="Tên phải có từ 1 đến 60 ký tự."),
        ],
    )
    theme = SelectField(
        "Giao diện",
        choices=[("light", "Sáng"), ("dark", "Tối")],
        validators=[DataRequired(message="Hãy chọn giao diện.")],
    )
    submit = SubmitField("Lưu tùy chọn")
```

Ở đây, khoảng trắng hai đầu được bỏ trước khi kiểm tra độ dài và lưu. `DataRequired` phù hợp với hợp đồng tên văn bản phải còn nội dung sau xử lý. Không áp dụng máy móc validator này cho số mà `0` là giá trị hợp lệ; `InputRequired` kiểm tra đầu vào gửi lên có ý nghĩa khác. Xem [phân biệt validator trong WTForms](https://wtforms.readthedocs.io/en/3.2.x/validators/).

`SelectField` mặc định kiểm tra giá trị có trong `choices`. Không tắt việc kiểm tra này: server chỉ chấp nhận `light` hoặc `dark`, bất kể giao diện trình duyệt hiển thị lựa chọn gì. Mặc định thông báo lỗi lựa chọn của thư viện có thể là tiếng Anh; bản sản phẩm cần cấu hình bản dịch phù hợp.

Hợp đồng tên này cho phép Unicode và dấu câu, không cố đoán tên thật. Giới hạn 60 là độ dài chuỗi Python sau khi strip, không phải giới hạn byte hay số cụm ký tự hiển thị theo mọi quy tắc Unicode. Nếu sản phẩm có quy tắc chuẩn hóa khác, hãy định nghĩa và kiểm thử rõ ràng.

## 6. Tạo ứng dụng, cấu hình cookie và điều phối request

Tệp `demo/__init__.py`:

```python
import os
from datetime import timedelta

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFError, CSRFProtect

from .forms import PreferencesForm


csrf = CSRFProtect()


def read_preferences():
    name = session.get("display_name")
    if not isinstance(name, str) or not 1 <= len(name) <= 60:
        name = "Bạn đọc"

    theme = session.get("theme")
    if theme not in ("light", "dark"):
        theme = "light"

    return {"display_name": name, "theme": theme}


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("APP_SECRET_KEY"),
        SESSION_COOKIE_NAME="reading_demo_session",
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False,
        WTF_CSRF_TIME_LIMIT=timedelta(minutes=20),
        MAX_CONTENT_LENGTH=16 * 1024,
    )

    # Chỉ bật ngoại lệ này cho thử nghiệm HTTP trên máy cá nhân.
    if os.environ.get("APP_LOCAL_HTTP") == "1":
        app.config["SESSION_COOKIE_SECURE"] = False

    if test_config is not None:
        app.config.update(test_config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Cần cấu hình APP_SECRET_KEY trước khi khởi động.")

    csrf.init_app(app)

    @app.context_processor
    def inject_preferences():
        return {"preferences": read_preferences()}

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.route("/preferences", methods=["GET", "POST"])
    def edit_preferences():
        form = PreferencesForm()

        if form.validate_on_submit():
            session["display_name"] = form.display_name.data
            session["theme"] = form.theme.data
            session.permanent = True
            flash("Đã lưu tùy chọn.")
            return redirect(url_for("index"), code=303)

        if request.method == "GET":
            current = read_preferences()
            form.display_name.data = current["display_name"]
            form.theme.data = current["theme"]

        status = 422 if request.method == "POST" else 200
        return render_template("preferences.html", form=form), status

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return render_template("csrf_error.html"), 400

    @app.after_request
    def protect_personalized_responses(response):
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    return app
```

### Vì sao các dòng này nằm ở đây?

**Khởi tạo có kiểm soát.** `create_app()` cho phép truyền cấu hình kiểm thử trước khi dùng extension. Khóa thật được cấp từ môi trường, không có khóa dự phòng cố định. Không sinh khóa mới mỗi lần khởi động một worker: các worker cùng đợt triển khai phải dùng cấu hình khóa nhất quán, nếu không cookie và token có thể hợp lệ ở request này nhưng lỗi ở request khác.

**Không dùng biến toàn cục giữ tùy chọn người dùng.** `csrf` là đối tượng extension, không phải nơi lưu dữ liệu của trình duyệt. Tên và giao diện được lấy từ `session` đang gắn với request. Một dictionary toàn cục thay session sẽ gây lẫn dữ liệu giữa người dùng, đồng thời không đồng bộ được giữa nhiều process.

**Chỉ ghi sau khi toàn bộ form hợp lệ.** Không lưu tên trước rồi mới kiểm tra giao diện. Không copy cả `request.form` vào session. `FlaskForm()` tự nhận dữ liệu form của request; `validate_on_submit()` kiểm tra việc gửi form và chạy validation. Xem [cách Flask-WTF nối form với request](https://flask-wtf.readthedocs.io/en/1.2.x/form/).

**Không ghi đè dữ liệu POST lỗi bằng giá trị cũ.** Việc gán `form.display_name.data` và `form.theme.data` chỉ diễn ra với GET. Khi POST sai, form giữ dữ liệu đã xử lý và các lỗi để người dùng sửa, thay vì âm thầm thay bằng dữ liệu session.

**Dữ liệu hiển thị có mặc định.** `read_preferences()` giúp trang vẫn đọc được khi chưa lưu hoặc khi cấu trúc session cũ không còn phù hợp. Kiểm tra lại `theme` trước khi đưa vào lớp CSS giữ giao diện trong hai giá trị mà ứng dụng hiểu. Hàm này không thay thế validation trước khi ghi.

### Đọc cấu hình theo mục đích

| Cấu hình | Mục đích trong ví dụ | Giới hạn cần nhớ |
| --- | --- | --- |
| `SESSION_COOKIE_SECURE=True` | Chỉ gửi session cookie qua HTTPS | Môi trường phát hành phải thật sự có HTTPS |
| `SESSION_COOKIE_HTTPONLY=True` | Hạn chế JavaScript đọc cookie | Không thay thế escape HTML hoặc CSRF |
| `SESSION_COOKIE_SAMESITE="Lax"` | Hạn chế gửi cookie trong một số ngữ cảnh khác site | Là lớp bổ sung, không bỏ token CSRF |
| `PERMANENT_SESSION_LIFETIME` | Đặt thời hạn session permanent | Không phải cơ chế thu hồi riêng từng phiên trên server |
| `WTF_CSRF_TIME_LIMIT` | Giới hạn tuổi token form | Tách biệt với thời hạn cookie session |
| `MAX_CONTENT_LENGTH` | Giới hạn thân request ở 16 KiB cho form nhỏ này | Không phải giới hạn kích thước cookie hay độ dài từng field |

Ý nghĩa các cờ cookie và session được mô tả trong [cấu hình Flask](https://flask.palletsprojects.com/en/stable/config/). Ở ví dụ, session được đặt permanent khi lưu thành công. `SESSION_REFRESH_EACH_REQUEST=False` tránh gia hạn chỉ vì đọc trang; một lần ghi session mới vẫn có thể gửi cookie mới. Đây không phải thiết kế thời hạn đăng nhập cho ứng dụng có tài khoản.

Không đặt `SESSION_COOKIE_DOMAIN` trong ví dụ để tránh mở rộng cookie sang các subdomain. Chọn tên cookie riêng cũng giúp tránh nhầm với ứng dụng local khác trên cùng host.

## 7. Template dùng chung, trang kết quả và biểu mẫu

### Khung trang: `demo/templates/base.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}Góc đọc{% endblock %}</title>
  <link rel="stylesheet"
        href="{{ url_for('static', filename='style.css') }}">
</head>
<body class="theme-{{ preferences.theme }}">
  <main>
    <nav aria-label="Điều hướng chính">
      <a href="{{ url_for('index') }}">Trang chủ</a>
      <a href="{{ url_for('edit_preferences') }}">Tùy chọn</a>
    </nav>

    {% for message in get_flashed_messages() %}
      <p class="notice" role="status">{{ message }}</p>
    {% endfor %}

    {% block content %}{% endblock %}
  </main>
</body>
</html>
```

Kế thừa template tránh sao chép CSS link, điều hướng và vị trí thông báo ở mọi trang. Context processor chỉ đưa một cấu trúc hiển thị nhỏ vào template; không truyền cả dữ liệu nhạy cảm chỉ vì template có thể nhận dictionary.

Flash là thông báo ngắn cho request kế tiếp. Với session mặc định, flash cũng chiếm dung lượng cookie. Không flash toàn bộ form, traceback hoặc nội dung lỗi chứa dữ liệu riêng. Lời xác nhận trong ví dụ cố định, không ghép thêm tên người dùng.

### Trang kết quả: `demo/templates/index.html`

```html
{% extends "base.html" %}
{% block title %}Góc đọc của bạn{% endblock %}
{% block content %}
  <h1>Chào {{ preferences.display_name }}</h1>
  <p>Tùy chọn hiện được lưu trong session của trình duyệt này.</p>
  <p>Tên hiển thị không phải tài khoản đã xác thực.</p>
  <a href="{{ url_for('edit_preferences') }}">Đổi tùy chọn</a>
{% endblock %}
```

`display_name` đi vào vị trí văn bản HTML, không vào mã JavaScript, CSS hay URL tùy ý. Nếu tên chứa ký tự giống thẻ HTML, trang phải hiển thị chúng như văn bản. Không đổi template sang `{{ preferences.display_name|safe }}` để làm mất cơ chế này.

### Biểu mẫu: `demo/templates/preferences.html`

```html
{% extends "base.html" %}
{% block title %}Tùy chọn đọc{% endblock %}
{% block content %}
  <h1>Tùy chọn đọc</h1>
  <p>Chỉ dùng tên hiển thị không nhạy cảm cho ví dụ này.</p>

  {% if form.errors %}
    <p class="error" role="alert">
      Chưa lưu. Hãy kiểm tra các trường bên dưới.
    </p>
  {% endif %}

  <form method="post" action="{{ url_for('edit_preferences') }}">
    {{ form.hidden_tag() }}

    <p>
      {{ form.display_name.label }}
      {{ form.display_name(autocomplete="nickname", maxlength=60) }}
    </p>
    {% for error in form.display_name.errors %}
      <p class="error">{{ error }}</p>
    {% endfor %}

    <p>
      {{ form.theme.label }}
      {{ form.theme() }}
    </p>
    {% for error in form.theme.errors %}
      <p class="error">{{ error }}</p>
    {% endfor %}

    {{ form.submit() }}
  </form>
{% endblock %}
```

Không bỏ `hidden_tag()` khi tách form sang template con. Field ẩn vẫn phải nằm **bên trong** đúng thẻ `form` được gửi. Ứng dụng này không cần `multipart/form-data` vì không có file upload.

### Trang lỗi CSRF: `demo/templates/csrf_error.html`

```html
{% extends "base.html" %}
{% block title %}Cần tải lại biểu mẫu{% endblock %}
{% block content %}
  <h1>Không thể xác nhận biểu mẫu</h1>
  <p>Biểu mẫu có thể đã hết hạn hoặc thiếu thông tin xác nhận.</p>
  <p>Thay đổi chưa được lưu. Hãy mở lại biểu mẫu rồi nhập lại.</p>
  <a href="{{ url_for('edit_preferences') }}">Mở biểu mẫu mới</a>
{% endblock %}
```

Không tự gửi lại POST thất bại. Không nhúng token cũ, cookie hoặc chi tiết nội bộ vào trang lỗi. Người dùng được dẫn về GET để lấy form mới; lỗi CSRF không trở thành lý do để miễn bảo vệ endpoint.

## 8. Static file không chứa dữ liệu phiên

Tệp `demo/static/style.css`:

```css
body {
  margin: 0;
  font-family: system-ui, sans-serif;
  line-height: 1.6;
}
body.theme-light {
  background: #fafafa;
  color: #202124;
}
body.theme-dark {
  background: #202124;
  color: #f5f5f5;
}
main {
  max-width: 42rem;
  margin: 2rem auto;
  padding: 1rem;
}
a { color: inherit; }
nav a { margin-right: 1rem; }
label { display: block; }
input, select, button {
  max-width: 100%;
  font: inherit;
}
.notice {
  border: 1px solid currentColor;
  padding: 0.5rem;
}
.error { color: #b00020; }
.theme-dark .error { color: #ffb3ba; }
```

CSS chứa cả hai giao diện; HTML chỉ chọn một lớp từ danh sách cho phép. Không ghi lại `style.css` theo mỗi session. Nếu làm vậy, hai người dùng có thể nhận nhầm nội dung hoặc bị ảnh hưởng bởi bộ nhớ đệm của nhau.

Các trang HTML cá nhân hóa trong ví dụ nhận `Cache-Control: no-store`. Static file được tách riêng để sau này áp dụng cache và tên tệp có fingerprint theo quy trình phát hành. Đừng cache dùng chung HTML có token/session chỉ vì CSS có thể cache lâu. Cũng không nên tắt cache toàn bộ static chỉ để che một lỗi URL hoặc lỗi triển khai tài nguyên.

## 9. Chạy và quan sát một lượt hoàn chỉnh

Tạo khóa ngẫu nhiên cho buổi thử trên máy cá nhân, bật ngoại lệ cookie chỉ cho HTTP local rồi khởi động:

```bash
export APP_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export APP_LOCAL_HTTP=1
python -m flask --app demo:create_app run --host 127.0.0.1
```

Mở `http://127.0.0.1:5000/preferences`. Không dùng máy chủ phát triển hoặc debugger để phát hành dịch vụ. Khóa vừa tạo chỉ phục vụ môi trường học; không dùng lại cho production và không đưa nó vào kho mã.

Trong công cụ Network của trình duyệt, quan sát:

1. GET `/preferences` trả `200` và HTML có trường ẩn `csrf_token`.
2. Stylesheet được tải bằng request riêng. Lần sau có thể được phục vụ từ cache.
3. Gửi tên `Minh Anh`, chọn `dark`: POST trả `303` với `Location` trỏ về trang chủ.
4. Trình duyệt đi tiếp bằng GET và hiện thông báo đã lưu. Response khi session thay đổi có thể chứa `Set-Cookie`.
5. Refresh trang kết quả: không có POST mới và thông báo flash không xuất hiện lại.
6. Mở một hồ sơ trình duyệt riêng chưa có cookie: tùy chọn quay về mặc định.

Không chép giá trị cookie hoặc token vào báo cáo chia sẻ. Chỉ cần ghi method, URL không có dữ liệu riêng, status và tên header. Nếu khởi tạo lại `APP_SECRET_KEY`, các phiên/token cũ có thể không còn dùng được; tải lại form thay vì bỏ kiểm tra.

## 10. Kiểm thử tích hợp bằng dữ liệu trơ

Các kiểm thử dưới đây chỉ chạy với test client của ứng dụng mẫu, không gửi lưu lượng tới website bên ngoài. CSRF vẫn bật. Helper lấy token từ form mà chính client vừa GET, thay vì đặt cứng token hoặc sửa cơ chế bảo vệ.

Tệp `tests/test_preferences.py`:

```python
from html.parser import HTMLParser

import pytest

from demo import create_app


TEST_KEY = "only-for-isolated-tests-not-a-deployment-secret"


class TokenParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.token = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "input" and attributes.get("name") == "csrf_token":
            self.token = attributes.get("value")


def get_token(client):
    response = client.get("/preferences")
    assert response.status_code == 200
    parser = TokenParser()
    parser.feed(response.get_data(as_text=True))
    assert parser.token
    return parser.token


@pytest.fixture
def app():
    return create_app({
        "TESTING": True,
        "SECRET_KEY": TEST_KEY,
        "SESSION_COOKIE_SECURE": False,
        "WTF_CSRF_ENABLED": True,
    })


@pytest.fixture
def client(app):
    return app.test_client()


def test_form_get_has_token_and_stylesheet(client):
    response = client.get("/preferences")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'name="csrf_token"' in html
    assert "/static/style.css" in html
    assert response.headers["Cache-Control"] == "no-store"


def test_valid_post_uses_prg_and_keeps_preferences(client, app):
    token = get_token(client)
    response = client.post("/preferences", data={
        "csrf_token": token,
        "display_name": "  Minh Anh  ",
        "theme": "dark",
    })
    assert response.status_code == 303
    assert response.headers["Location"] == "/"

    with client.session_transaction() as saved:
        assert saved["display_name"] == "Minh Anh"
        assert saved["theme"] == "dark"

    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "Chào Minh Anh" in page
    assert 'class="theme-dark"' in page
    assert "Đã lưu tùy chọn." in page
    assert "Đã lưu tùy chọn." not in client.get("/").get_data(as_text=True)

    separate_client = app.test_client()
    other_page = separate_client.get("/").get_data(as_text=True)
    assert "Chào Bạn đọc" in other_page
    assert "Minh Anh" not in other_page


@pytest.mark.parametrize("name, theme", [
    ("   ", "light"),
    ("A" * 61, "light"),
    ("An", "sepia"),
])
def test_invalid_fields_do_not_save(client, name, theme):
    token = get_token(client)
    response = client.post("/preferences", data={
        "csrf_token": token,
        "display_name": name,
        "theme": theme,
    })
    assert response.status_code == 422
    assert "Chưa lưu." in response.get_data(as_text=True)
    with client.session_transaction() as saved:
        assert "display_name" not in saved
        assert "theme" not in saved


def test_missing_csrf_is_rejected_without_saving(client):
    response = client.post("/preferences", data={
        "display_name": "An",
        "theme": "light",
    })
    assert response.status_code == 400
    with client.session_transaction() as saved:
        assert "display_name" not in saved
        assert "theme" not in saved


def test_harmless_markup_stays_text(client):
    token = get_token(client)
    response = client.post("/preferences", data={
        "csrf_token": token,
        "display_name": "<b>Ban doc</b>",
        "theme": "light",
    })
    assert response.status_code == 303
    html = client.get("/").get_data(as_text=True)
    assert "&lt;b&gt;Ban doc&lt;/b&gt;" in html
    assert "<b>Ban doc</b>" not in html


def test_static_css_is_available(client):
    response = client.get("/static/style.css")
    assert response.status_code == 200
    assert response.mimetype == "text/css"


def test_https_session_cookie_has_expected_flags():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": TEST_KEY,
        "SESSION_COOKIE_SECURE": True,
        "WTF_CSRF_ENABLED": True,
    })
    response = app.test_client().get(
        "/preferences", base_url="https://localhost"
    )
    cookies = response.headers.getlist("Set-Cookie")
    cookie = next(c for c in cookies if c.startswith("reading_demo_session="))
    assert "Secure" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
```

Có thể đặt helper và fixture chung trong `tests/conftest.py` khi bộ kiểm thử lớn hơn. Ở đây chúng nằm cùng một tệp để dễ theo dõi. Chạy từ thư mục gốc dự án:

```bash
python -m pytest -q
```

Test client không cần bật máy chủ thật; `session_transaction()` cho phép kiểm tra session của client đó. Xem [công cụ kiểm thử Flask](https://flask.palletsprojects.com/en/stable/testing/). Khóa cố định `TEST_KEY` chỉ tồn tại trong bộ kiểm thử cô lập, không được dùng làm khóa mặc định khi phát hành.

Chuỗi `<b>Ban doc</b>` chỉ là mẫu đánh dấu HTML trơ để kiểm tra cách hiển thị, không chứa mã thực thi. Bộ kiểm thử chứng minh một số hợp đồng cụ thể, không phải chứng nhận an toàn toàn bộ ứng dụng. Kiểm tra header cookie cũng không thay thế kiểm thử cách trình duyệt thực sự gửi cookie qua HTTPS.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `TemplateNotFound` khi trả HTML | `templates/` sai vị trí so với package `demo` hoặc sai tên; request không tạo được trang | Đặt bốn template đúng cây thư mục, dùng tên cố định trong `render_template()` và GET lại từng route |
| HTML có nhưng CSS mất | URL nối tay, sai hoa thường hoặc thiếu file khi phát hành; giao diện không có stylesheet | Dùng `url_for('static', filename='style.css')`, đối chiếu URL/status trong Network và phát hành đủ `static/style.css` |
| POST luôn trả `400` | Token nằm ngoài form, cookie không được giữ hoặc form quá hạn; CSRF chặn trước khi lưu | Giữ `hidden_tag()` trong form, tải form mới bằng cùng client/host, kiểm tra cookie và khóa; không miễn CSRF cho route |
| Local HTTP không giữ session | Cookie có `Secure` hoặc đổi host giữa `localhost` và `127.0.0.1`; request kế tiếp mất trạng thái mong đợi | Chỉ bật `APP_LOCAL_HTTP=1` cho demo HTTP local, dùng một host nhất quán; bỏ ngoại lệ khi phát hành HTTPS |
| Production lỗi phiên lúc được lúc không | Khóa khác nhau giữa các worker làm cùng cookie/token được chấp nhận không nhất quán | Cấp khóa nhất quán từ nguồn bí mật cho các worker; không tạo khóa mỗi lần một worker khởi động |
| POST có token nhưng trả `422` | Tên rỗng sau strip, quá 60 ký tự hoặc theme ngoài `choices`; CSRF hợp lệ không đồng nghĩa dữ liệu hợp lệ | Đọc `form.errors`, hiển thị lỗi đúng field, sửa dữ liệu theo hợp đồng; chỉ ghi sau `validate_on_submit()` thành công |
| Dữ liệu sai biến mất khỏi form | Điền lại từ session trên cả POST làm đè dữ liệu vừa nhập; người dùng khó sửa lỗi | Chuyển thao tác gán `form.*.data` vào riêng nhánh GET, giữ form và lỗi từ POST để render lại |
| Session không lưu hoặc cảnh báo cookie lớn | Danh sách dài, nội dung lớn hoặc quá nhiều flash làm phình cookie, có thể vượt giới hạn trình duyệt | Chỉ giữ tùy chọn nhỏ và thông báo ngắn; chuyển dữ liệu lớn sang kho server, đo lại kích thước cookie |
| `413` với form lớn | Body vượt giới hạn ứng dụng hoặc reverse proxy; request bị từ chối trước luồng form thông thường | Đối chiếu `MAX_CONTENT_LENGTH=16 * 1024` với giới hạn proxy, giảm dữ liệu về hợp đồng hoặc điều chỉnh giới hạn có căn cứ; không tăng vô hạn |

Khi quan sát lỗi, không log cả `request.form`, cookie hay header xác thực. Ghi mã lỗi, route, thời điểm và mã liên kết request là đủ cho bước khoanh vùng đầu tiên. Các giới hạn kích thước và lớp hạ tầng cần được phối hợp; [hướng dẫn bảo mật Flask](https://flask.palletsprojects.com/en/stable/web-security/) nêu rõ giới hạn tài nguyên phải xét cả ngoài ứng dụng.

## 11. Từ ví dụ local tới dịch vụ có thể phát hành

Ví dụ đã ghép được luồng HTML có trạng thái và form được bảo vệ, nhưng chưa phải hệ thống tài khoản hoàn chỉnh. Trước khi phát hành:

- Cấp khóa qua hệ thống quản lý bí mật; bỏ `APP_LOCAL_HTTP=1` và dùng HTTPS thật. Không công khai máy chủ phát triển hoặc bật debugger.
- Dùng máy chủ WSGI phù hợp với Flask, có giám sát, timeout và quy trình restart. Không coi việc thêm `async def` là tự chuyển ứng dụng này thành dịch vụ ASGI.
- Nếu có reverse proxy, chỉ tin các header proxy từ hạ tầng đã kiểm soát. Cấu hình HTTPS, host và cookie phải khớp với đường đi thật của request.
- Giữ token và HTML cá nhân hóa khỏi cache dùng chung. Triển khai static file cùng phiên bản ứng dụng; có thể dùng proxy/CDN cho tài nguyên công khai.
- Nếu thêm dữ liệu nghiệp vụ, ghi bền vững trong database bằng transaction, chỉ flash thành công sau khi ghi thành công. Không đưa công việc nền dài vào cùng chu kỳ trả form.
- Nếu thêm đăng nhập, tách rõ xác thực, phân quyền và vòng đời phiên. Cookie session mặc định không cung cấp sẵn cơ chế thu hồi riêng từng cookie đã phát hành; khi cần yêu cầu đó, thiết kế lưu trạng thái phiên phía server.
- Bổ sung chính sách header bảo mật, giới hạn request và giám sát theo hệ thống thật. Các cờ cookie, CSRF và autoescape giải quyết những ranh giới khác nhau.

Nếu sau này chuyển nút gửi sang JavaScript cùng origin, token phải được truyền theo cơ chế Flask-WTF hỗ trợ và vẫn phải kiểm tra dữ liệu phía server. Không miễn CSRF chỉ vì request được gọi là “API”. Với dịch vụ dùng loại thông tin xác thực khác cookie, cần phân tích lại cách trình duyệt gửi thông tin đó trước khi chọn cơ chế bảo vệ.

## Bài thực hành

Chỉ làm trên ứng dụng mẫu và dùng dữ liệu giả. Mỗi bài bắt đầu từ phiên bản gốc trong bài học, không cộng dồn thay đổi của bài thực hành trước.

1. **Lần theo request:** client mới chưa có cookie, nhập `  Linh  ` và chọn `dark`. Vẽ luồng GET form → POST → redirect → GET kết quả, tách request CSS. Đầu ra phải ghi method, URL, status, nơi render HTML, nơi đọc/ghi session và tên chuẩn hóa dự kiến; nêu thêm kết quả khi refresh trang cuối.
2. **Đổi hợp đồng độ dài:** đổi giới hạn tên từ 60 xuống 40, vẫn strip hai đầu. Dữ kiện kiểm tra là tên dài 39, 40, 41 ký tự sau strip, chuỗi toàn khoảng trắng và một session cũ có tên 50 ký tự. Đầu ra gồm danh sách vị trí cần sửa, bảng chấp nhận/từ chối và chính sách đọc tên cũ. Không sửa trực tiếp dữ liệu người dùng chỉ để làm test pass.
3. **Mở rộng giao diện:** yêu cầu mới cho phép `light`, `dark`, `system`; `system` theo chế độ sáng/tối của hệ điều hành, không sinh CSS riêng theo session. Với lựa chọn `system` hợp lệ và lựa chọn ngoài danh sách `sepia`, đề xuất bản thay đổi cho form, hàm đọc session, CSS và bộ test. Đầu ra phải nêu cả kết quả POST, lớp HTML và hai trạng thái hiển thị của `system`.
4. **Giữ dữ liệu khi POST lỗi:** trên một client của fixture hiện có, lưu thành công `An/light`, rồi gửi tên `   ` và theme `dark` với token lấy từ GET của chính client. Viết một test tích hợp khẳng định POST thứ hai trả `422`, có thông báo lỗi và session vẫn là `An/light`. Không tắt CSRF để đi tới nhánh validation.
5. **Nghiệm thu HTTPS và phục hồi form:** môi trường thử nghiệm thuộc quyền kiểm soát của bạn dùng HTTPS, `SESSION_COOKIE_SECURE=True`, token có thời hạn 20 phút và session permanent 30 phút như ví dụ. Lập bảng nghiệm thu cho GET form mới, POST hợp lệ, POST bằng form đã quá hạn token nhưng phiên còn tồn tại, rồi GET form mới sau lỗi. Ghi status, ba cờ cookie cần kiểm tra khi có `Set-Cookie`, trạng thái tùy chọn và đường phục hồi; không ghi giá trị cookie/token vào báo cáo. Không giảm thời hạn hay thay cấu hình bảo vệ của dịch vụ đang phục vụ người dùng thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. GET `/preferences` → `200`: đọc tùy chọn mặc định, tạo form/token rồi Jinja render HTML. Trình duyệt GET `/static/style.css` riêng → `200` khi lấy file mới; cache có thể được dùng cho những lần sau. POST `/preferences` với token hợp lệ → strip thành `Linh`, kiểm tra tên và theme, ghi `Linh/dark` rồi trả `303` với `Location: /`. GET `/` → `200`, đọc session, render lời chào và tiêu thụ flash. Refresh kết quả chỉ lặp GET và không hiện lại flash, vì PRG đưa trình duyệt ra khỏi response của POST. Static không đọc/ghi tùy chọn từng người.

2. Đổi `Length(max=40)` cùng thông báo lỗi, `maxlength=40` trong template, giới hạn trong `read_preferences()` và các kiểm thử đang dựa vào 60/61. Với hợp đồng sau strip: 39 và 40 ký tự được nhận, 41 bị từ chối, toàn khoảng trắng bị từ chối. Chọn chính sách rõ ràng cho dữ liệu cũ: ví dụ hàm đọc trả `Bạn đọc` nếu tên dài hơn 40, rồi yêu cầu người dùng lưu tên mới hợp lệ. Không tự cắt tên hoặc xóa dữ liệu cũ âm thầm; mặc định hiển thị không đồng nghĩa đã sửa cookie. Chính sách đó giữ nhất quán giữa dữ liệu được nhập mới và dữ liệu được hiển thị.

3. Thêm `("system", "Theo hệ thống")` vào `choices`; chấp nhận `system` trong allowlist của `read_preferences()`. Khung trang hiện có tự tạo `class="theme-system"`. Thêm CSS công khai, chẳng hạn:

   ```css
   body.theme-system {
     background: #fafafa;
     color: #202124;
   }
   @media (prefers-color-scheme: dark) {
     body.theme-system {
       background: #202124;
       color: #f5f5f5;
     }
     .theme-system .error { color: #ffb3ba; }
   }
   ```

   POST `system` với tên/token hợp lệ phải trả `303`, session giữ `system` và GET kết quả có lớp `theme-system`; kiểm tra giao diện trong hai chế độ hệ điều hành. POST `sepia` vẫn trả `422` và không ghi. Bổ sung test cho session cũ có `system` để tránh đọc thành `light`. Chỉ thêm thẻ `option` là thiếu vì server vẫn từ chối giá trị mới, hoặc hàm đọc/CSS chưa biết cách hiển thị.

4. Một test dùng lại fixture và helper ở mục 10:

   ```python
   def test_invalid_post_preserves_existing_preferences(client):
       first = client.post("/preferences", data={
           "csrf_token": get_token(client),
           "display_name": "An",
           "theme": "light",
       })
       assert first.status_code == 303

       failed = client.post("/preferences", data={
           "csrf_token": get_token(client),
           "display_name": "   ",
           "theme": "dark",
       })
       assert failed.status_code == 422
       assert "Chưa lưu." in failed.get_data(as_text=True)
       with client.session_transaction() as saved:
           assert saved["display_name"] == "An"
           assert saved["theme"] == "light"
   ```

   Token thật đưa request đến nhánh kiểm tra field; hai assertion session chứng minh không có cập nhật một phần. Chỉ kiểm tra `422` chưa đủ chứng minh trạng thái cũ được bảo toàn.

5. Bảng nghiệm thu tối thiểu:

   | Bước | Status và trạng thái mong đợi | Kiểm tra / phục hồi |
   | --- | --- | --- |
   | GET form mới | `200`, chưa thay đổi tùy chọn nghiệp vụ | HTML có hidden token; cookie session được tạo có `Secure`, `HttpOnly`, `SameSite=Lax` |
   | POST tên/theme hợp lệ | `303` về `/`, tùy chọn được lưu; GET sau đó `200` | Khi có `Set-Cookie`, kiểm tra ba cờ trên; flash xuất hiện một lần |
   | POST form quá hạn token, phiên vẫn còn | `400`, giữ tùy chọn cũ | Trang lỗi không lộ token/cookie và có link GET form mới; không tự gửi lại POST |
   | GET form mới sau lỗi | `200`, hiển thị tùy chọn đã lưu | Lấy token hợp lệ bằng GET rồi người dùng chủ động gửi lại dữ liệu |

   Tuổi token và tuổi session là hai hợp đồng khác nhau; còn session không làm token hết hạn trở nên hợp lệ. Kiểm thử header chỉ xác nhận cấu hình response; cần kiểm tra trình duyệt thật trên HTTPS để xác nhận việc gửi cookie. Ghi method/status/tên cờ là đủ cho báo cáo, không cần chép giá trị bí mật.

</details>

## Câu hỏi tự kiểm tra

1. Cookie session có chữ ký khác cookie được mã hóa ở điểm nào? Có nên lưu khóa API vào session mặc định không?
2. Vì sao POST có token CSRF hợp lệ vẫn có thể trả `422`? Token có chứng minh người dùng đã đăng nhập không?
3. GET `/preferences` có `Set-Cookie` có nhất thiết vi phạm nguyên tắc không sửa dữ liệu nghiệp vụ không?
4. PRG ngăn việc gì khi refresh trang, và vì sao vẫn chưa đủ chống hai lần tạo cùng một đơn hàng?
5. Vì sao autoescape của template không phải lý do để đưa tên người dùng vào CSS hoặc JavaScript động? Với tên có ký tự giống thẻ HTML nên làm gì?
6. Vì sao HTML chứa token phải tránh cache dùng chung trong khi `style.css` có thể dùng cache? Có nên tạo lại file CSS cho từng phiên không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chữ ký giúp phát hiện nội dung bị sửa khi khóa bí mật còn được giữ kín, nhưng không che nội dung khỏi người giữ cookie. Không lưu khóa API hay thông tin riêng trong session mặc định; đây là dữ liệu ở phía client, không phải kho bí mật.
2. CSRF và validation kiểm tra hai điều khác nhau: token hợp lệ nhưng tên sau strip rỗng hoặc theme ngoài danh sách thì vẫn bị từ chối `422`. Token không chứng minh danh tính hay quyền truy cập; xác thực và phân quyền cần thiết kế riêng.
3. Không nhất thiết. Tạo token CSRF có thể làm session thay đổi và phát sinh `Set-Cookie`; điều cần giữ là GET không cập nhật tùy chọn nghiệp vụ. Không suy ra mọi GET có cookie đều là thao tác ghi nghiệp vụ.
4. Redirect `303` đưa trang kết quả sang GET nên refresh không gửi lại POST cũ. Hai POST riêng vẫn có thể cùng đến trước hoặc ngoài luồng redirect, vì vậy nghiệp vụ như tạo đơn cần thêm cơ chế chống ghi trùng ở tầng lưu trữ/điều phối.
5. Escape HTML phù hợp ngữ cảnh HTML, không tự xác nhận URL, CSS hay JavaScript là an toàn. Đặt tên ở vị trí văn bản như `{{ preferences.display_name }}`, giữ autoescape và không dùng `|safe`; chuỗi đánh dấu trơ phải hiện thành chữ, không thành phần tử HTML.
6. HTML có token và dữ liệu phiên là response cá nhân hóa; cache dùng chung có thể phân phối nhầm nội dung giữa client. CSS của ví dụ là tài nguyên công khai giống nhau cho mọi người, nên tách chính sách cache được. Không viết lại file CSS theo phiên vì các client dùng chung URL và cache; chỉ chọn lớp từ allowlist trong HTML.

</details>

## Checklist trước khi xuất bản

- [ ] Package `demo` có đủ bốn template và `static/style.css`; GET form và GET stylesheet đều trả đúng loại nội dung.
- [ ] `hidden_tag()` nằm trong đúng form POST; test client lấy token từ GET của chính nó và giữ CSRF bật.
- [ ] Tên được strip, kiểm tra rỗng/độ dài phía server; theme ngoài allowlist bị từ chối.
- [ ] POST hợp lệ trả `303` về GET kết quả; flash xuất hiện một lần và refresh không tạo POST mới.
- [ ] POST sai field trả `422`, giữ dữ liệu form để sửa và không thay đổi tùy chọn đã lưu.
- [ ] POST thiếu hoặc hết hạn token trả `400`, không ghi tùy chọn và có đường GET lấy form mới.
- [ ] Tên được render như văn bản có autoescape, không qua `|safe`; thuộc tính HTML động có dấu nháy.
- [ ] Session chỉ chứa dữ liệu nhỏ không nhạy cảm; một client mới không nhận tùy chọn của client khác.
- [ ] HTML cá nhân hóa có `Cache-Control: no-store`; static không chứa token, khóa, file môi trường hay dữ liệu phiên.
- [ ] Khóa do nguồn bí mật cấp và nhất quán giữa các worker; HTTPS bật ba cờ cookie, không còn ngoại lệ `APP_LOCAL_HTTP=1`.
- [ ] Giới hạn body đã đối chiếu với proxy; dịch vụ dùng WSGI server phù hợp, không dùng development server/debugger để phát hành.
- [ ] Bộ test cho luồng hợp lệ, dữ liệu biên, CSRF, static và cờ cookie đều đạt trong môi trường kiểm thử của nhóm; log/báo cáo không chứa cookie hoặc token.

## Tổng kết

**Điểm cốt lõi:** một luồng Flask đáng tin cậy nối đúng các ranh giới: nhận request, kiểm tra CSRF, kiểm tra dữ liệu, ghi trạng thái, tạo response và render văn bản an toàn. Template dùng chung và static file giúp giao diện dễ bảo trì; session giữ trạng thái nhỏ; PRG làm rõ kết quả ghi. Không thành phần nào trong số đó tự thay thế xác thực, phân quyền, lưu bền vững hoặc cấu hình phát hành.

## Tài liệu tham khảo

1. [Flask Quickstart — Sessions](https://flask.palletsprojects.com/en/stable/quickstart/#sessions): tra cơ chế cookie session có chữ ký, yêu cầu khóa bí mật và giới hạn dữ liệu lưu trong cookie.
2. [Flask — Templates](https://flask.palletsprojects.com/en/stable/templating/): tra cách tích hợp Jinja, context processor và quy tắc autoescape của template HTML.
3. [Flask — Configuration Handling](https://flask.palletsprojects.com/en/stable/config/): tra các cờ session cookie, thời hạn session và giới hạn kích thước request dùng trong ví dụ.
4. [Flask — Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/): tra test client, cấu hình kiểm thử và `session_transaction()` để xác nhận trạng thái sau request.
5. [Flask-WTF — CSRF Protection](https://flask-wtf.readthedocs.io/en/1.2.x/csrf/): tra `CSRFProtect`, token biểu mẫu và xử lý `CSRFError` mà không tự triển khai thuật toán bảo vệ.
6. [WTForms — Validators](https://wtforms.readthedocs.io/en/3.2.x/validators/): tra `DataRequired`, `InputRequired` và `Length` để chọn validator đúng hợp đồng dữ liệu.
