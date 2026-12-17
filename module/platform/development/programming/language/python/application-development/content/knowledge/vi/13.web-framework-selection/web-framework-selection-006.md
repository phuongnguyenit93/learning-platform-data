# Tổ chức project, app, settings, URL, view và template trong nhánh Django

> **Trọng tâm bài học:** Lần theo một request Django từ URLconf của project đến view và template của app, rồi kiểm tra các mối nối bằng test. **Nguyên tắc cốt lõi:** Project sở hữu cấu hình và cách ghép app, còn app sở hữu chức năng nghiệp vụ; ranh giới rõ ràng giúp đổi đường dẫn hoặc cách lưu dữ liệu mà không sửa lan toàn hệ thống.

## Mục tiêu học tập

- Phân biệt trách nhiệm của project, app, settings, URLconf, view và template qua vị trí file cụ thể.
- Ghép URLconf project với URLconf app, đặt namespace và tạo liên kết bằng tên URL.
- Xây dựng trang danh sách, tìm kiếm và chi tiết có context rõ ràng, trạng thái rỗng và phản hồi 404 đúng nghĩa.
- Kiểm chứng status, context, template và khả năng đảo ngược URL bằng Django test client.
- Chẩn đoán lỗi theo tầng và điều chỉnh đường dẫn settings khi tách cấu hình môi trường.

Django phù hợp với những ứng dụng cần một bộ khung tích hợp, từ xử lý HTTP và truy cập dữ liệu đến biểu mẫu, giao diện quản trị và kiểm thử. Tuy nhiên, có sẵn nhiều thành phần không có nghĩa là nên đặt mọi thứ vào một thư mục. Khả năng duy trì ứng dụng phụ thuộc khá nhiều vào việc phân biệt **cấu hình toàn hệ thống**, **chức năng nghiệp vụ** và **đường đi của một request**.

Bài học này xây dựng một danh mục sách nhỏ để làm rõ sáu thành phần: project, app, settings, URLconf, view và template. Dữ liệu được đặt tạm trong bộ nhớ để người học tập trung vào cấu trúc web; việc thay bằng cơ sở dữ liệu không làm thay đổi cách ghép URL, view và template.

## Bức tranh tổng thể: một project chứa nhiều app

Trong cách tổ chức của Django, **project** là tập cấu hình và điểm ghép các thành phần để tạo nên một website hoặc dịch vụ. **App** là một gói Python chứa một nhóm chức năng có liên quan. Một project thường dùng nhiều app, bao gồm app tự viết và app cài từ bên ngoài.

| Thành phần | Trách nhiệm chính | Ví dụ trong bài |
|---|---|---|
| Thư mục gốc repository | Chứa mã nguồn, công cụ chạy, tài liệu và cấu hình phát triển | `booksite/` |
| Gói cấu hình project | Chọn settings, ghép URL, cung cấp điểm vào WSGI/ASGI | `config/` |
| App nghiệp vụ | Đóng gói một vùng chức năng | `catalog/` |
| Settings | Khai báo cấu hình mà Django sử dụng | `config/settings.py` |
| URLconf | Ánh xạ đường dẫn vào view | `config/urls.py`, `catalog/urls.py` |
| View | Xử lý request và trả về response | `catalog/views.py` |
| Template | Biểu diễn dữ liệu thành HTML | `catalog/templates/catalog/` |

Tên `config` không có ý nghĩa đặc biệt đối với Django. Nó giúp người đọc phân biệt gói cấu hình với app nghiệp vụ. Tương tự, tên repository có thể là `booksite` trong khi gói cấu hình bên trong là `config`.

Không nên hiểu app là một tầng kỹ thuật rồi tạo các app tên `views`, `models`, `templates`. Mỗi app thường đã có những tầng đó. Cách chia có ích hơn là theo năng lực nghiệp vụ: `catalog`, `orders`, `accounts`. Một app không bắt buộc phải có model, template hoặc giao diện quản trị nếu chức năng của nó không cần chúng.

Cũng không cần tạo một app cho mỗi trang. Trang danh sách sách và trang chi tiết sách cùng thuộc `catalog`. Một app chỉ gồm một view vẫn hợp lệ, nhưng chia quá nhỏ sớm sẽ làm tăng số nơi phải tìm mã mà chưa tạo được ranh giới rõ ràng.

## Sản phẩm mẫu: danh mục sách Django từ cấu hình đến HTML

**Bối cảnh và đầu vào:** Một nhóm cần website danh mục chỉ đọc, gồm hai sách có mã `1` và `2`, tên, tác giả, mô tả như bộ dữ liệu `_BOOKS` bên dưới. Người xem mở danh sách, tìm tên bằng query string `q`, rồi chọn sách để đọc chi tiết. Chưa cần đăng nhập hay dữ liệu lưu bền; vẫn giữ các app Django mặc định để minh họa một project thực tế có nhiều thành phần.

**Đầu ra hoàn chỉnh:** Các tiểu mục trong phần sản phẩm mẫu này cung cấp lần lượt lệnh tạo project, settings cần sửa, hai URLconf, toàn bộ view, ba template và file test. Các file khác giữ nội dung do `startproject` và `startapp` sinh. Khi ghép đủ, `GET /` chuyển hướng tới `/books/`, danh sách tìm kiếm được và `/books/2/` trả trang HTML chi tiết. Bảng nghiệm thu ở cuối phần chỉ rõ kết quả cả luồng thành công lẫn ngoại lệ.

### Khởi tạo bộ khung có thể lần theo được

Trong một thư mục mới dành cho ví dụ, tạo môi trường ảo và bộ khung Django:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install Django
django-admin startproject config .
python manage.py startapp catalog
```

Trên PowerShell, lệnh kích hoạt môi trường tương ứng là `.venv\Scripts\Activate.ps1`. Trong dự án thực, dùng phiên bản Django được nhóm lựa chọn và ghi nhận phụ thuộc bằng công cụ quản lý môi trường của dự án; không lấy trạng thái cài đặt trên máy cá nhân làm đặc tả phụ thuộc.

Dấu chấm trong `startproject config .` yêu cầu đặt `manage.py` tại thư mục hiện tại. Nếu bỏ dấu chấm, lệnh sẽ tạo thêm thư mục bao ngoài. Hai bố cục đều dùng được, nhưng cần biết đâu là thư mục chứa `manage.py` để chạy lệnh và xác định đường dẫn.

Sau khi thêm các file của bài, cấu trúc mong muốn là:

```text
booksite/
├── manage.py
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── catalog/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── migrations/
│   │   └── __init__.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── views.py
│   └── templates/
│       └── catalog/
│           ├── book_list.html
│           └── book_detail.html
└── templates/
    └── layouts/
        └── base.html
```

`startapp` không tạo sẵn `catalog/urls.py` hay các thư mục template trong ví dụ. Người học cần tạo những đường dẫn này. Thư mục `.venv/` và file cơ sở dữ liệu phát sinh sau khi migrate được lược khỏi sơ đồ vì không phải mã nguồn của app.

Các file được tạo có vai trò khác nhau:

- `manage.py` là tiện ích dòng lệnh gắn với project, dùng cho `check`, `migrate`, `test`, `runserver` và các management command khác. Đây không phải nơi viết nghiệp vụ.
- `config/settings.py` chứa các giá trị cấu hình. Django nạp module này khi khởi động lệnh hoặc ứng dụng.
- `config/urls.py` là URLconf gốc, đóng vai trò bản đồ cấp cao của website.
- `config/wsgi.py` và `config/asgi.py` cung cấp callable `application` cho máy chủ tương ứng. Chúng không thay thế URLconf hay view.
- `catalog/apps.py` mô tả cấu hình đăng ký app. `models.py` khai báo model khi cần dữ liệu lưu bền; `migrations/` lưu lịch sử biến đổi schema do Django quản lý.
- `catalog/admin.py` dành cho cấu hình quản trị của app. Đăng ký app trong settings không tự động đăng ký mọi model vào trang quản trị.

Cấu trúc thư mục không tự tạo quan hệ ghép nối. Có `catalog/views.py` chưa làm cho URL nào truy cập được view; có `catalog/templates/` cũng chưa đủ nếu bộ nạp template không tìm trong app đó.

### Settings: kết nối các thành phần ở cấp project

Ứng dụng mẫu tiếp tục dùng `config/settings.py` do `startproject` tạo. Giữ lại các phần cấu hình mặc định không được nhắc đến bên dưới, bao gồm cấu hình cơ sở dữ liệu, middleware và các app Django tích hợp.

#### Đăng ký app rõ ràng

Thêm `catalog.apps.CatalogConfig` vào `INSTALLED_APPS`:

```python
# config/settings.py
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "catalog.apps.CatalogConfig",
]
```

`CatalogConfig` là class được `startapp catalog` tạo trong `catalog/apps.py`. Trường `name` của cấu hình này trỏ tới đường dẫn import của app, ở đây là `catalog`.

`INSTALLED_APPS` giúp Django biết các app tham gia hệ thống để tìm model, migration, template theo app và các thành phần đăng ký khác. Nó **không** tự thêm đường dẫn vào `urlpatterns`. Muốn truy cập chức năng qua HTTP, vẫn phải ghép URL riêng.

#### Cấu hình nơi tìm template

Trong file settings được sinh, `BASE_DIR` trỏ tới thư mục chứa `manage.py`:

```python
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
```

Thay cấu hình `TEMPLATES` bằng đoạn sau:

```python
# config/settings.py
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
```

Hai cơ chế tìm template trong cấu hình này phục vụ hai mục đích:

- `DIRS` liệt kê thư mục template ở cấp project. Ta đặt khung giao diện dùng chung tại `templates/layouts/base.html`.
- `APP_DIRS=True` cho phép tìm trong thư mục `templates/` của các app đã đăng ký. Ta đặt trang riêng của danh mục tại `catalog/templates/catalog/`.

Với bộ nạp mặc định trong cấu hình trên, Django tìm trong các thư mục `DIRS` trước rồi mới đến các app. Thứ tự app trong `INSTALLED_APPS` có thể quyết định template nào được chọn khi nhiều app cung cấp cùng một đường dẫn tương đối. Khả năng này hữu ích để ghi đè giao diện, nhưng cũng dễ tạo lỗi nếu trùng tên ngoài ý muốn.

Đường dẫn `catalog/book_list.html` là tên template tính từ một thư mục gốc mà bộ nạp biết. Nó không phải đường dẫn hệ điều hành bắt đầu từ repository, nên không viết:

```python
# Không phải tên template cần truyền cho render().
"catalog/templates/catalog/book_list.html"
```

Thư mục `catalog` bên trong `templates` là quy ước tạo không gian tên cho giao diện. Django không tự thêm tiền tố tên app khi tìm một file tên `book_list.html`.

#### Phân biệt cấu hình với dữ liệu và hành vi

Settings phù hợp với các giá trị như backend cơ sở dữ liệu, host được phép, địa chỉ dịch vụ và nơi lưu file. Không nên đặt danh sách sách, quy tắc tính giá hay truy vấn cơ sở dữ liệu ở đó.

Settings được nạp trong nhiều ngữ cảnh, không chỉ khi người dùng mở trang web. Đặt truy vấn hoặc gọi mạng ở cấp module settings có thể khiến một lệnh như `migrate` hay `check` thất bại trước khi thực hiện được công việc chính.

Với ví dụ cục bộ, có thể giữ các giá trị phát triển do `startproject` sinh. `DEBUG=True` và khóa phát triển không phải cấu hình để đưa lên môi trường công khai. Việc chia môi trường được trình bày sau khi luồng trang mẫu đã hoàn chỉnh.

### URLconf: project ghép tuyến lớn, app đặt tuyến chi tiết

Một request vào `/books/2/` cần đi qua hai lớp URLconf. Project biết tiền tố `/books/`; app biết phần còn lại là mã sách.

#### URLconf của app

Tạo `catalog/urls.py`:

```python
from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.book_list, name="list"),
    path("<int:book_id>/", views.book_detail, name="detail"),
]
```

Ở đây:

- `""` tương ứng với đường dẫn rỗng còn lại sau tiền tố mà project đã ghép.
- `<int:book_id>` chỉ khớp một đoạn đường dẫn số nguyên không âm và truyền một giá trị Python kiểu `int` vào đối số `book_id` của view.
- `name` đặt tên cho tuyến, không phải tên của hàm Python và cũng không phải đường dẫn thật.
- `app_name` đặt namespace ứng dụng để có thể dùng tên `catalog:list` và `catalog:detail` khi đảo ngược URL.

Nếu một đoạn như `abc` không khớp bộ chuyển đổi `int`, Django không gọi `book_detail` để tự chuyển kiểu. Nếu không có tuyến nào khác khớp, kết quả là 404 ở bước phân giải URL. Ngược lại, `/books/999/` khớp kiểu số nhưng chưa chắc có sách tương ứng; view phải xử lý trường hợp đó.

#### URLconf gốc

Sửa `config/urls.py`:

```python
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "",
        RedirectView.as_view(
            pattern_name="catalog:list",
            permanent=False,
        ),
    ),
    path("books/", include("catalog.urls")),
]
```

Tuyến rỗng ở đây chỉ khớp trang gốc `/` và chuyển hướng tạm thời tới danh sách sách. Nó không nuốt mọi đường dẫn còn lại. Với `/books/2/`, `include()` chuyển tiếp phần `2/` cho URLconf của app.

Không lặp lại tiền tố trong app:

```python
# Nếu project đã ghép "books/", cấu hình dưới đây tạo /books/books/.
path("books/", views.book_list, name="list")
```

`include()` không di chuyển module và không tự đăng ký app. Đây là thao tác ghép các bảng định tuyến.

#### Đặt tên để giảm liên kết cứng

Trong Python, có thể tạo đường dẫn bằng:

```python
from django.urls import reverse

list_url = reverse("catalog:list")
detail_url = reverse("catalog:detail", kwargs={"book_id": 2})
```

Nếu project đổi tiền tố từ `books/` thành `library/`, tên URL trong app có thể giữ nguyên. Những nơi sử dụng `reverse()` và thẻ `{% url %}` không cần sửa từng chuỗi đường dẫn.

Django xét các tuyến theo thứ tự. Một tuyến tổng quát dùng `<slug:slug>/` có thể bắt các từ như `new` trước khi tuyến `new/` được xét. Vì thế, cần đọc `urlpatterns` như một chuỗi quy tắc có thứ tự, không phải tập hợp không thứ tự.

### View: nhận request, điều phối và trả response

Thay nội dung `catalog/views.py` bằng:

```python
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET


# Dữ liệu minh họa, không phải nguồn lưu trữ bền của ứng dụng.
_BOOKS = (
    {
        "id": 1,
        "title": "Python thực dụng",
        "author": "Nhóm biên soạn A",
        "summary": "Từ chương trình dòng lệnh đến ứng dụng có kiểm thử.",
    },
    {
        "id": 2,
        "title": "Django có cấu trúc",
        "author": "Nhóm biên soạn B",
        "summary": "Tổ chức chức năng web thành các thành phần dễ hiểu.",
    },
)


@require_GET
def book_list(request):
    query = request.GET.get("q", "").strip()
    books = [
        book
        for book in _BOOKS
        if query.casefold() in book["title"].casefold()
    ]
    return render(
        request,
        "catalog/book_list.html",
        {"books": books, "query": query},
    )


@require_GET
def book_detail(request, book_id):
    book = next(
        (book for book in _BOOKS if book["id"] == book_id),
        None,
    )
    if book is None:
        raise Http404("Không tìm thấy sách")

    return render(request, "catalog/book_detail.html", {"book": book})
```

Đây là các function-based view. Mỗi hàm nhận `request` đầu tiên, sau đó nhận các đối số mà URLconf đã bắt. Tên `book_id` trong mẫu URL phải khớp tên đối số của `book_detail`.

Hàm `render()` tìm template, dựng nội dung với context và trả về `HttpResponse`. Nếu chỉ trả về một dictionary từ view thông thường, Django không tự hiểu rằng cần biến dictionary đó thành HTML hoặc JSON.

Một vài ranh giới quan trọng trong ví dụ:

- `request.GET` đọc query string. `/books/?q=django` vẫn đi vào tuyến danh sách; URLconf không cần một tuyến riêng cho tham số `q`.
- Dictionary context là giao ước dữ liệu giữa view và template. Template danh sách nhận `books`, `query`; template chi tiết nhận `book`.
- `require_GET` giới hạn phương thức. Một POST tới view này sẽ bị từ chối với 405, không được coi là thao tác tìm kiếm hợp lệ.
- Thiếu đối tượng trả về 404 bằng `Http404`, không dựng một trang “không tìm thấy” với status 200.
- Bộ dữ liệu không bị sửa trong request. Không dùng biến toàn cục của tiến trình để giữ giỏ hàng, phiên đăng nhập hoặc trạng thái nghiệp vụ của người dùng.

Dữ liệu tạm trong view chỉ là lựa chọn giảng giải. Khi có model `Book`, có thể thay bước tìm dữ liệu bằng QuerySet và dùng `get_object_or_404()` cho chi tiết. Không cần đổi nguyên tắc ghép URL hoặc di chuyển HTML trở lại view.

Khi nghiệp vụ lớn hơn, view nên giữ vai trò điều phối: đọc đầu vào, kiểm tra quyền hoặc dùng cơ chế kiểm tra quyền thích hợp, gọi xử lý nghiệp vụ rồi chọn response. Các quy tắc dùng lại giữa web, lệnh CLI và tác vụ nền không nên bị buộc vào một đối tượng HTTP request chỉ vì ban đầu chúng xuất hiện trong view.

### Template: giao diện chung ở project, giao diện riêng ở app

#### Khung trang dùng chung

Tạo `templates/layouts/base.html` tại thư mục gốc repository:

```html
<!doctype html>
<html lang="vi">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Thư viện mẫu{% endblock %}</title>
</head>
<body>
    <header>
        <nav aria-label="Điều hướng chính">
            <a href="{% url 'catalog:list' %}">Danh mục sách</a>
        </nav>
    </header>
    <main>
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

`block` là các điểm mà template con có thể thay thế. Khung trang không biết danh sách sách lấy từ đâu và không tự truy vấn dữ liệu.

#### Trang danh sách

Tạo `catalog/templates/catalog/book_list.html`:

```html
{% extends "layouts/base.html" %}

{% block title %}Danh mục sách{% endblock %}

{% block content %}
    <h1>Danh mục sách</h1>

    <form method="get" action="{% url 'catalog:list' %}">
        <label for="book-query">Tìm theo tên sách</label>
        <input id="book-query" type="search" name="q" value="{{ query }}">
        <button type="submit">Tìm</button>
    </form>

    {% if query %}
        <p>Kết quả cho: {{ query }}</p>
    {% endif %}

    <ul>
        {% for book in books %}
            <li>
                <a href="{% url 'catalog:detail' book_id=book.id %}">
                    {{ book.title }}
                </a>
                <span> — {{ book.author }}</span>
            </li>
        {% empty %}
            <li>Không có sách phù hợp.</li>
        {% endfor %}
    </ul>
{% endblock %}
```

`extends` được đặt trước các thẻ template khác. `book.title` trong ví dụ tra cứu được khóa `title` của dictionary; không có yêu cầu rằng `book` phải là model instance. Nhờ giao ước context rõ ràng, giao diện không bị gắn chặt với cách lưu trữ dữ liệu tạm thời.

Mẫu `{% empty %}` xử lý danh sách rỗng. Đây là trình bày trạng thái giao diện, không phải logic quyết định quyền truy cập hay nghiệp vụ.

Biểu mẫu tìm kiếm dùng GET vì chỉ đọc dữ liệu và có thể chia sẻ đường dẫn kết quả. Nếu bổ sung chức năng sửa dữ liệu bằng POST, cần thiết kế form, kiểm tra đầu vào, quyền truy cập và bảo vệ CSRF tương ứng; không chỉ đổi `method` rồi sửa danh sách toàn cục.

#### Trang chi tiết

Tạo `catalog/templates/catalog/book_detail.html`:

```html
{% extends "layouts/base.html" %}

{% block title %}{{ book.title }} | Thư viện mẫu{% endblock %}

{% block content %}
    <article>
        <h1>{{ book.title }}</h1>
        <p>Tác giả: {{ book.author }}</p>
        <p>{{ book.summary }}</p>
    </article>
    <p><a href="{% url 'catalog:list' %}">Về danh mục</a></p>
{% endblock %}
```

Template dùng tên URL thay vì viết cứng `/books/`. Tên biến `book` thống nhất với context của view chi tiết. Không tự đổi sang `object` hoặc `item` chỉ trong một phía rồi mong Django suy ra mối liên hệ.

Django template tự escape các giá trị thông thường khi xuất vào HTML. Không dùng bộ lọc `safe` để “sửa lỗi hiển thị” với chuỗi do người dùng cung cấp. Template cũng không phải nơi thích hợp để làm sạch đầu vào cho mọi ngữ cảnh: dữ liệu nhúng vào JavaScript cần cơ chế phù hợp, không đơn giản nối chuỗi HTML.

#### Template, static và file tải lên là ba loại khác nhau

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Template | Dựng HTML từ context | `catalog/templates/catalog/book_list.html` |
| Static | Tài nguyên của ứng dụng như CSS, JavaScript, ảnh giao diện | `catalog/static/catalog/catalog.css` |
| Media | File do người dùng tải lên | Ảnh bìa sách được người dùng gửi |

Không đặt CSS vào `templates` rồi mong bộ tìm static tìm thấy. Không đặt file tải lên vào thư mục mã nguồn của app. Trong môi trường phát hành, việc phục vụ static và media cần cấu hình riêng với việc nạp template; máy chủ WSGI/ASGI không tự giải quyết mọi loại file chỉ vì ứng dụng đã render được HTML.

### Lần theo một request từ đầu đến cuối

Với request `GET /books/2/`, có thể hình dung luồng chính như sau:

```mermaid
flowchart TD
    A["Trình duyệt gửi GET /books/2/"] --> B["Máy chủ HTTP và điểm vào WSGI hoặc ASGI"]
    B --> C["Middleware phía request"]
    C --> D["config/urls.py ghép tiền tố books/"]
    D --> E["catalog/urls.py chuyển book_id thành int"]
    E --> F["book_detail tìm sách theo mã"]
    F --> G{"Có sách tương ứng?"}
    G -->|Có| H["render với context book"]
    H --> I["book_detail.html kế thừa layouts/base.html"]
    I --> J["HttpResponse HTML status 200"]
    G -->|Không| K["Http404 và cơ chế tạo response lỗi 404"]
    J --> L["Middleware phía response"]
    K --> L
    L --> M["Trình duyệt nhận status và nội dung"]
```

Đây là luồng bình thường để định vị trách nhiệm. Middleware có thể kết thúc request sớm, chuyển hướng hoặc trả lỗi; không phải request nào cũng tới view. Nếu URL không khớp hoặc view phát sinh lỗi, luồng xử lý lỗi cũng có thể không nạp các template trên.

Có thể dùng sáu câu hỏi khi thêm một tính năng:

1. Tính năng thuộc app nghiệp vụ nào?
2. Project nên ghép app đó dưới tiền tố nào?
3. Tên URL và các tham số đường dẫn là gì?
4. View cần đầu vào nào và sẽ trả status nào?
5. Context chứa dữ liệu gì, được lấy hoặc tính ở đâu?
6. Template nào hiển thị dữ liệu, kế thừa khung trang nào?

Nếu phải sửa cả settings, URLconf gốc và nhiều app không liên quan cho mọi trang nhỏ, cần xem lại ranh giới hiện tại. Thông thường, sau khi app được đăng ký và ghép một lần, thêm một trang cùng chức năng chủ yếu chỉ tác động vào app đó.

### Chạy ví dụ và kiểm thử các mối nối

Từ thư mục chứa `manage.py`, với môi trường ảo đã kích hoạt:

```bash
python manage.py check
python manage.py migrate
python manage.py runserver
```

`migrate` tạo các bảng mà những app mặc định như auth, admin và sessions cần. Dù danh mục mẫu không có model, project vẫn đang cài các app đó. Không cần chạy `makemigrations catalog` khi chưa khai báo hoặc thay đổi model.

`runserver` phục vụ phát triển, không phải máy chủ phát hành. Truy cập các đường dẫn sau trên địa chỉ cục bộ mà lệnh thông báo:

| Request | Kết quả mong đợi |
|---|---|
| `GET /` | Chuyển hướng tạm thời 302 tới `/books/` |
| `GET /books/` | 200, hiển thị hai sách |
| `GET /books/?q=django` | 200, chỉ hiện sách có tên chứa “django”, không phân biệt hoa thường |
| `GET /books/2/` | 200, hiển thị chi tiết “Django có cấu trúc” |
| `GET /books/999/` | 404 vì không có sách tương ứng |
| `GET /books/abc/` | 404 vì không khớp tuyến chi tiết dạng số |
| `POST /books/` | 405 nếu request qua được các kiểm tra middleware trước view |

Hàng POST cần phân biệt hai tầng: `require_GET` từ chối phương thức tại view, còn `CsrfViewMiddleware` mặc định có thể chặn một POST thiếu CSRF token trước đó và trả 403. Không suy ra view đã chạy chỉ từ một trang lỗi trong trình duyệt.

#### Kiểm thử URL, view và template cùng nhau

Thay `catalog/tests.py` bằng:

```python
from django.test import SimpleTestCase
from django.urls import reverse


class CatalogPageTests(SimpleTestCase):
    def test_list_uses_app_template_and_shared_layout(self):
        response = self.client.get(reverse("catalog:list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/book_list.html")
        self.assertTemplateUsed(response, "layouts/base.html")
        self.assertContains(response, "Python thực dụng")
        self.assertContains(response, "Django có cấu trúc")

    def test_search_filters_the_context(self):
        response = self.client.get(
            reverse("catalog:list"),
            {"q": "django"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["books"]), 1)
        self.assertEqual(response.context["query"], "django")
        self.assertContains(response, "Django có cấu trúc")
        self.assertNotContains(response, "Python thực dụng")

    def test_detail_uses_named_url(self):
        url = reverse("catalog:detail", kwargs={"book_id": 2})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/book_detail.html")
        self.assertEqual(response.context["book"]["id"], 2)

    def test_missing_book_returns_404(self):
        url = reverse("catalog:detail", kwargs={"book_id": 999})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)
```

Chạy riêng nhóm kiểm thử:

```bash
python manage.py test catalog
```

Các phép kiểm tra này không truy cập cơ sở dữ liệu nên dùng `SimpleTestCase`. Khi thay dữ liệu tạm bằng model và cần tạo, đọc dữ liệu trong bài kiểm thử, chuyển sang `TestCase` cùng dữ liệu kiểm thử phù hợp.

Django test client không phải trình duyệt thật và không đánh giá bố cục CSS hoặc thực thi JavaScript. Nó phù hợp để kiểm tra các mối nối server-side đang học: tên URL đảo được, view trả đúng status, template tìm thấy và context đúng. Test client mặc định cũng không ép kiểm tra CSRF như một request trình duyệt thật; nếu kiểm thử bảo vệ CSRF, cần cấu hình client và kịch bản riêng.

### Phân tích thiết kế và trường hợp biên của sản phẩm mẫu

1. **Ghép tuyến ở project, giữ chi tiết trong app:** `include("catalog.urls")` chỉ để project chọn tiền tố. Các tên `catalog:list` và `catalog:detail` giúp template và test tiếp tục hoạt động khi đổi tiền tố, thay vì phải tìm mọi chuỗi `/books/`.
2. **Tách khung trang và giao diện nghiệp vụ:** `DIRS` phục vụ `layouts/base.html`, còn `APP_DIRS` phục vụ các template có tiền tố `catalog/`. Cách này vừa dùng chung điều hướng vừa tránh va chạm với `book_list.html` của app khác.
3. **View có giao ước nhỏ và kiểm chứng được:** View đọc đầu vào, chọn dữ liệu và trả response; template chỉ trình bày `books`, `query` hoặc `book`. Test đồng thời xác nhận status, template và context nên không coi một trang 200 nhưng rỗng dữ liệu là thành công.
4. **Dữ liệu chỉ đọc theo quy ước trong ví dụ:** Tuple `_BOOKS` đủ để kiểm tra luồng HTTP mà không cần database; tuple không làm các dictionary bên trong tự trở thành bất biến. Các view không sửa dữ liệu này, và nó không thay thế model, giao dịch hay kho dữ liệu dùng chung khi triển khai nhiều worker.

**Ngoại lệ và biên:** Với `q=khong-co-sach`, danh sách rỗng vẫn là kết quả tìm kiếm hợp lệ, trả 200 với thông báo từ `{% empty %}`. Với mã `999`, URL vẫn khớp nhưng view phát sinh `Http404`; với `abc`, bộ phân giải URL không chọn view chi tiết. Truy vấn `q` chỉ chứa khoảng trắng được `strip()` thành chuỗi rỗng và trả cả hai sách. Các hành vi này phân biệt rõ lỗi định tuyến, đối tượng không tồn tại và kết quả tìm kiếm rỗng.

## Khi project lớn hơn: tách vừa đủ, không tách theo cảm tính

### Giữ đường dẫn import ổn định

Với ứng dụng nhỏ, một file `views.py` là đủ. Khi file thực sự khó tìm, có thể chuyển thành package:

```text
catalog/
├── urls.py
└── views/
    ├── __init__.py
    ├── public.py
    └── staff.py
```

Sau khi chuyển, URLconf có thể import rõ module cần dùng:

```python
from django.urls import path

from .views import public

app_name = "catalog"

urlpatterns = [
    path("", public.book_list, name="list"),
    path("<int:book_id>/", public.book_detail, name="detail"),
]
```

Đây là một phương án thay thế cấu trúc `views.py`, không đặt đồng thời file `views.py` và thư mục `views/` rồi để người đọc đoán Python sẽ import cái nào. Giữ các tên URL ổn định giúp việc thay tổ chức nội bộ không lan sang template và bên gọi.

Tương tự, không bắt buộc mọi app phải có `services.py`, `selectors.py` hay `repositories/`. Chỉ thêm nơi chứa logic khi có trách nhiệm cụ thể cần tách, chẳng hạn một quy trình đặt sách được gọi cả từ HTTP lẫn tác vụ nền. Tránh tạo nhiều lớp chỉ để chuyển nguyên tham số qua lại.

### Tách settings theo môi trường một cách có kiểm soát

Một file settings thường đủ trong giai đoạn đầu. Khi cấu hình phát triển và phát hành khác nhau đáng kể, có thể chuyển sang:

```text
config/
├── settings/
│   ├── __init__.py
│   ├── base.py
│   ├── dev.py
│   └── prod.py
├── urls.py
├── asgi.py
└── wsgi.py
```

Đây là một bước tái tổ chức riêng sau ví dụ chính, không phải thư mục cần tạo thêm bên cạnh `config/settings.py` rồi bỏ cả hai cùng tồn tại.

- `base.py` chứa các cấu hình chung như danh sách app, middleware, bộ nạp template, `ROOT_URLCONF`.
- `dev.py` nạp phần chung và bổ sung cấu hình chỉ dành cho phát triển.
- `prod.py` nạp phần chung, tắt debug và đọc các giá trị triển khai được cấp từ môi trường hoặc hệ thống quản lý bí mật.
- `__init__.py` có thể để rỗng nếu mọi điểm chạy đều chọn cụ thể `config.settings.dev` hoặc `config.settings.prod`.

Khi chuyển `BASE_DIR` từ `config/settings.py` sang `config/settings/base.py`, phải điều chỉnh số cấp cha:

```python
# config/settings/base.py
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
```

Nếu vẫn giữ hai lần `.parent`, đường dẫn template và cơ sở dữ liệu có thể trỏ vào `config/` thay vì thư mục gốc repository. Đây là lỗi đường dẫn, không phải lỗi của `APP_DIRS`.

Django chọn module settings bằng `DJANGO_SETTINGS_MODULE`. Giá trị này là **đường dẫn import Python**, không phải đường dẫn file:

```bash
# Chạy một lệnh với settings phát triển sau khi đã hoàn tất việc tách.
python manage.py check --settings=config.settings.dev
```

Các điểm vào do `startproject` sinh thường đặt giá trị mặc định bằng `os.environ.setdefault(...)`. Sau khi tách, cần kiểm tra `manage.py`, `wsgi.py`, `asgi.py` và cấu hình chạy kiểm thử hoặc tác vụ nền để tất cả chọn được module settings có thật. Không để mặc định cũ `config.settings` trỏ vào một package rỗng rồi tưởng rằng Django đã nạp `base.py`.

Ở môi trường phát hành, cấu hình tiến trình phải chọn rõ module sản xuất trước khi nạp ứng dụng:

```bash
export DJANGO_SETTINGS_MODULE=config.settings.prod
```

Lệnh export trên dành cho shell kiểu POSIX và chỉ đặt biến cho shell hiện tại cùng tiến trình con của nó. Với dịch vụ được trình quản lý tiến trình khởi động, đặt biến trong cấu hình dịch vụ đó, không dựa vào một lần export trên terminal của người triển khai.

Một phần cấu hình sản xuất có thể đọc giá trị bắt buộc như sau:

```python
# Trích đoạn trong config/settings/prod.py.
# Các cấu hình chung cần được nạp trước trích đoạn này.
import os

from django.core.exceptions import ImproperlyConfigured

DEBUG = False
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ["DJANGO_ALLOWED_HOSTS"].split(",")
    if host.strip()
]

if not SECRET_KEY or not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Thiếu khóa bí mật hoặc danh sách host")
```

Đây chỉ là trích đoạn minh họa cách đọc và kiểm tra cấu hình, không phải toàn bộ settings sản xuất. Khi biến môi trường bắt buộc bị thiếu, ví dụ dừng ngay lúc nạp cấu hình thay vì âm thầm dùng giá trị phát triển. `ALLOWED_HOSTS` nhận hostname hoặc địa chỉ host, không phải URL có `https://` và đường dẫn.

Không dùng `bool(os.getenv("DEBUG"))` để đọc boolean: chuỗi `"False"` vẫn có giá trị truthy trong Python. Với cấu hình sản xuất, đặt `DEBUG=False` tường minh hoặc dùng bộ phân tích giá trị có quy tắc rõ ràng.

File `.env` cũng không được Django tự đọc chỉ vì nằm cạnh `manage.py`. Nếu dự án dùng một thư viện hoặc cơ chế nạp `.env`, phải cấu hình nó cụ thể và không đưa bí mật vào repository. Dù settings nằm ở một hay nhiều file, các yêu cầu bảo mật không đổi: không lộ khóa, không bật debug công khai và không cấu hình wildcard host chỉ để che lỗi triển khai.

### App độc lập không có nghĩa là không được liên hệ với app khác

Một app có thể sử dụng model hoặc dịch vụ của app khác khi quan hệ nghiệp vụ đòi hỏi. Điều cần tránh là phụ thuộc vòng và việc mọi app đều phải import một module khổng lồ trong `config`.

Ví dụ, `orders` cần biết sách nào được đặt có thể là quan hệ hợp lý. Nhưng để `catalog` import view của `orders`, đồng thời `orders` lại import URLconf gốc để tìm một hằng số giá, là dấu hiệu đặt sai trách nhiệm. Cấu hình gốc nên ghép các thành phần, không trở thành kho nghiệp vụ dùng chung.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo đúng tầng trước khi đổi cấu trúc. Mỗi hàng dưới đây nêu dấu hiệu, nguyên nhân cùng hệ quả và thao tác sửa có thể kiểm chứng.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `/books/` trả 404 hoặc chỉ `/books/books/` mới mở được | Chưa ghép URLconf, thiếu tuyến rỗng hoặc lặp tiền tố ở cả project và app; request không tới view mong muốn | Trong `config/urls.py`, dùng `path("books/", include("catalog.urls"))`; trong app dùng `path("", views.book_list, name="list")`. Kiểm tra lại `reverse("catalog:list")` cho đúng `/books/`. |
| `/books/2/` gây lỗi đối số không mong đợi | URL bắt `book_id` nhưng view khai báo tên khác, chẳng hạn `id`; Django truyền keyword nên lời gọi view thất bại | Đổi chữ ký thành `book_detail(request, book_id)` và giữ cùng tên khi truyền `kwargs` cho `reverse()`. Kiểm thử chi tiết với mã `2`. |
| `TemplateDoesNotExist` | Sai tên tương đối, app chưa đăng ký hoặc đặt file sai chỗ; view không render được HTML | Sai: truyền `catalog/templates/catalog/book_list.html`. Đúng: truyền `catalog/book_list.html`, đặt file tại `catalog/templates/catalog/book_list.html`, đăng ký `CatalogConfig` và bật `APP_DIRS`; kiểm tra `DIRS` riêng cho layout project. |
| `NoReverseMatch` khi dựng trang hoặc test | Thiếu namespace, sai tên tuyến hoặc thiếu mã sách; Django không tạo được đường dẫn từ tên | Đối chiếu `app_name="catalog"`, `name="detail"`; dùng `reverse("catalog:detail", kwargs={"book_id": 2})` và thẻ `{% url 'catalog:detail' book_id=book.id %}`. Không chữa bằng URL viết cứng. |
| Trang trả 200 nhưng danh sách rỗng ngoài dự kiến | View truyền `books`, template lại lặp `items`; biến thiếu có thể hiển thị rỗng nên lỗi giao ước bị che | Giữ cùng tên `books` ở context và `{% for book in books %}`. Test cả `len(response.context["books"])` và một tên sách trong HTML, không chỉ kiểm tra status. |
| Trang mở được nhưng CSS không tải | Đặt CSS trong `templates` hoặc coi media như static; bộ tìm tài nguyên không tìm thấy file | Đặt tài nguyên app tại `catalog/static/catalog/`, nạp `{% load static %}` và dùng `{% static 'catalog/catalog.css' %}` trong template. Cấu hình phục vụ static riêng khi phát hành; không chuyển HTML sang static. |
| `DisallowedHost` hoặc response 400 liên quan host | Host của request không nằm trong `ALLOWED_HOSTS` ở settings thực sự đang chạy; request bị từ chối trước luồng trang mong đợi | Thêm đúng hostname cần phục vụ, không kèm scheme hoặc path. Xác nhận tiến trình đã nạp settings đó; không dùng wildcard host hay bật `DEBUG` chỉ để né lỗi. |
| Không import được settings hoặc mất cấu hình sau khi tách file | Dùng đường dẫn file thay cho module, chọn package rỗng `config.settings`, hoặc `BASE_DIR` thiếu một cấp cha; lệnh thất bại hay tìm sai template/database | Chọn `config.settings.dev` thay vì `config/settings/dev.py`; cho `dev.py` nạp `base.py`, điều chỉnh `BASE_DIR` thành ba lần `.parent` và cập nhật cả CLI, test, WSGI, ASGI. Chạy `check` với đúng module được chọn. |

Không nên sửa mọi lỗi bằng cách thêm đường dẫn vào `sys.path`, bật debug hoặc chuyển toàn bộ template ra ngoài app. Những thay đổi đó có thể làm lỗi biến mất tạm thời trong khi cấu trúc vẫn sai.

Cũng cần phân biệt “không có tuyến” với “không có đối tượng”. `/books/abc/` không qua được bước khớp URL; `/books/999/` vào được view nhưng dữ liệu không tồn tại. Cả hai có thể là 404, nhưng bước chẩn đoán khác nhau.

## Bài thực hành

Mỗi bài bắt đầu từ **một bản riêng của sản phẩm mẫu gốc**, không kế thừa thay đổi của bài trước. Không cần thêm database hoặc framework API.

1. **Đổi địa chỉ, giữ giao ước tên URL:** Đầu vào là project ghép app ở `books/`, có hai sách mã `1`, `2` và các test dùng `reverse()` như mẫu. Đổi tiền tố duy nhất sang `library/`. Đầu ra: dòng cấu hình cần sửa; bảng kết quả của `reverse("catalog:list")`, `reverse("catalog:detail", kwargs={"book_id": 2})`, `GET /` và `GET /books/`; giải thích có phải sửa template hay không.
2. **Bổ sung trang trong cùng app:** Đầu vào là project gốc vẫn dùng `books/`, chưa có trang giới thiệu. Thêm `GET /books/about/`, tên `catalog:about`, nội dung “Danh mục thử nghiệm gồm hai sách”, chỉ cho phép GET. Đầu ra: view, dòng URL, file template kế thừa layout, liên kết điều hướng bằng tên và test xác nhận 200, template, nội dung. Không xóa test chi tiết sách tồn tại và thiếu sách.
3. **Chẩn đoán dữ liệu rỗng và phân biệt hai loại 404:** Đầu vào là project gốc nhưng một người đổi riêng khóa context danh sách thành `items`, giữ template lặp `books`. Dữ liệu sách không đổi. Đầu ra: sửa giao ước về `books`, giải thích vì sao 200 chưa đủ, viết test cho `q="  dJaNgO  "`, `q="   "`, `q="khong-co-sach"`, `/books/999/` và `/books/abc/`. Với hai 404, chỉ rõ bước nào không tìm thấy đối tượng và bước nào không khớp URL.
4. **Thiết kế cấu hình sau khi tách môi trường:** Đầu vào là project gốc đã chuyển `settings.py` thành `config/settings/base.py`, có `__init__.py` rỗng, `dev.py` và `prod.py` chưa có nội dung; `BASE_DIR` trong `base.py` vẫn dùng hai lần `.parent`. Yêu cầu production không dùng bí mật mặc định, host chỉ lấy từ `DJANGO_ALLOWED_HOSTS`. Đầu ra: biểu thức `BASE_DIR` đúng, cách nạp phần chung ở hai module, cách chọn settings cho CLI và WSGI/ASGI, cùng bảng kết quả khi thiếu biến bắt buộc, khi host rỗng và khi cấu hình hợp lệ. Không cần triển khai máy chủ thật.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài thực hành 1–4</summary>

**Bài 1.** Chỉ sửa dòng ghép app trong `config/urls.py` thành:

```python
path("library/", include("catalog.urls")),
```

| Phép kiểm tra | Kết quả |
|---|---|
| `reverse("catalog:list")` | `/library/` |
| `reverse("catalog:detail", kwargs={"book_id": 2})` | `/library/2/` |
| `GET /` | 302, `Location` là `/library/` |
| `GET /books/` | 404 vì không còn tuyến khớp |

Không sửa các template và test vốn dùng tên URL vì `app_name`, `name` và tham số không đổi. Trang gốc dùng `pattern_name="catalog:list"` nên cũng tìm đích mới tự động. Chuỗi đường dẫn viết cứng trong mã ngoài mẫu, nếu có, phải được rà riêng.

**Bài 2.** Thêm vào `catalog/views.py` vốn đã import `render` và `require_GET`:

```python
@require_GET
def about(request):
    return render(request, "catalog/about.html")
```

Thêm `path("about/", views.about, name="about"),` vào `urlpatterns` của app. Nếu sau này thêm tuyến `<slug:slug>/`, đặt `about/` trước tuyến tổng quát đó để từ `about` không bị hiểu là mã slug. Không cần đăng ký app lần nữa vì đây vẫn là `catalog`.

Nội dung file mới `catalog/templates/catalog/about.html`:

```html
{% extends "layouts/base.html" %}

{% block title %}Giới thiệu danh mục{% endblock %}

{% block content %}
    <h1>Giới thiệu danh mục</h1>
    <p>Danh mục thử nghiệm gồm hai sách</p>
{% endblock %}
```

Trong `nav` của layout, thêm liên kết `<a href="{% url 'catalog:about' %}">Giới thiệu</a>`. Thêm phương thức sau vào class `CatalogPageTests`, giữ các test đã có:

```python
def test_about_page(self):
    response = self.client.get(reverse("catalog:about"))

    self.assertEqual(response.status_code, 200)
    self.assertTemplateUsed(response, "catalog/about.html")
    self.assertTemplateUsed(response, "layouts/base.html")
    self.assertContains(response, "Danh mục thử nghiệm gồm hai sách")
```

Các kiểm tra này xác nhận trang mới đi qua đúng view và giao diện. Test chỉ có 200 sẽ bỏ lọt trường hợp chọn nhầm template nhưng vẫn trả một trang hợp lệ.

**Bài 3.** Sửa context của `book_list` về `{"books": books, "query": query}`. Template không nhất thiết báo lỗi Python khi thiếu biến, vì vậy trang có thể dùng nhánh `{% empty %}` dù view đã lọc ra dữ liệu. Thêm các phương thức sau vào class test gốc:

```python
def test_query_edges(self):
    cases = [
        ("  dJaNgO  ", "dJaNgO", [2]),
        ("   ", "", [1, 2]),
        ("khong-co-sach", "khong-co-sach", []),
    ]
    for query, normalized, expected_ids in cases:
        with self.subTest(query=query):
            response = self.client.get(
                reverse("catalog:list"), {"q": query}
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["query"], normalized)
            self.assertEqual(
                [book["id"] for book in response.context["books"]],
                expected_ids,
            )
            if not expected_ids:
                self.assertContains(response, "Không có sách phù hợp.")

def test_missing_object_and_unmatched_path(self):
    missing_url = reverse("catalog:detail", kwargs={"book_id": 999})
    self.assertEqual(self.client.get(missing_url).status_code, 404)
    self.assertEqual(self.client.get("/books/abc/").status_code, 404)
```

`strip()` bỏ khoảng trắng; `casefold()` dùng để so sánh nên vẫn giữ cách viết `dJaNgO` trong context. Mã `999` được converter nhận rồi view không tìm thấy sách; `abc` không khớp converter `int` nên không gọi view chi tiết. Hai status giống nhau không chứng minh cùng nguyên nhân; test thứ hai kiểm tra hợp đồng phản hồi, còn việc xác định tầng dựa trên URLconf và view.

**Bài 4.** Trong `base.py`, dùng `Path(__file__).resolve().parent.parent.parent`. `base.py` nằm sâu hơn file settings cũ một cấp nên cần thêm một lần `.parent` để `BASE_DIR / "templates"` vẫn trỏ đúng thư mục gốc.

Với cách chia file đơn giản này, `dev.py` có thể là:

```python
from .base import *

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
```

Trong `prod.py`, đặt `from .base import *` trước trích đoạn production đã nêu ở phần lý thuyết; trích đoạn đó ghi đè `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS` và kiểm tra giá trị rỗng. Không để bí mật phát triển của phần chung trở thành phương án dự phòng khi thiếu biến môi trường. Import `*` ở đây chỉ ghép các hằng cấu hình trong họ module settings; không phải lời khuyên dùng import `*` ở mã nghiệp vụ.

CLI phát triển dùng `python manage.py check --settings=config.settings.dev`. Các lệnh test cần chọn cùng module phát triển; tiến trình WSGI/ASGI production phải được cấp `DJANGO_SETTINGS_MODULE=config.settings.prod` trước khi import `application`. Sửa mặc định phát triển trong `manage.py` nếu muốn chạy không cần cờ; rà cả mặc định trong `wsgi.py`, `asgi.py` để không còn dựa vào `config.settings` rỗng.

| Đầu vào môi trường của production | Kết quả mong đợi với trích đoạn đã cho |
|---|---|
| Thiếu `DJANGO_SECRET_KEY` hoặc `DJANGO_ALLOWED_HOSTS` | Dừng lúc import bằng `KeyError` vì biến bắt buộc được đọc bằng `os.environ[...]` |
| Có khóa nhưng host là `" , "` | Danh sách host thành rỗng, dừng bằng `ImproperlyConfigured` |
| Khóa là chuỗi rỗng, host hợp lệ | Dừng bằng `ImproperlyConfigured`, không dùng khóa phát triển |
| Khóa riêng được cấp an toàn, host là `"example.com,www.example.com"` | `DEBUG=False`, hai hostname được nạp; vẫn cần rà bảo mật triển khai ngoài phạm vi bài |

Không thêm scheme `https://` vào host và không dùng `bool("False")` để quyết định debug. Hai cách làm đó không diễn đạt cấu hình production mong muốn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao project và app không nên được chia theo các tầng `views`, `models`, `templates` thành những app riêng?
2. Đăng ký `CatalogConfig` trong `INSTALLED_APPS` có thay được `include("catalog.urls")` không? Mỗi thao tác nối phần nào?
3. Vì sao query string `q=django` không cần URL pattern riêng và không được truyền vào view như `book_id`?
4. Nếu cùng có `templates/catalog/book_list.html` ở project và một file cùng tên tương đối trong app, cấu hình mẫu ưu tiên file nào? Autoescape có cho phép nối dữ liệu người dùng trực tiếp vào JavaScript không?
5. Một view Django thông thường trả dictionary thay vì response thì có tự render thành HTML không? Đâu là khác biệt giữa context và response?
6. Test client báo POST tới view chỉ đọc là 405, nhưng trình duyệt nhận 403 khi gửi POST thiếu token. Kết quả có mâu thuẫn không, và test client có chứng minh CSS/JavaScript chạy đúng không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. App nên gom chức năng nghiệp vụ có liên quan để có thể tìm URL, view, model và template của chức năng đó tại cùng một vùng mã. Tách mỗi tầng thành app riêng khiến một thay đổi nhỏ phải đi qua nhiều app mà không tạo ranh giới nghiệp vụ hữu ích.
2. Không. `INSTALLED_APPS` đăng ký app cho các cơ chế như model, migration và template theo app; `include()` ghép URLconf để request có đường tới view. Hai cơ chế phục vụ hai trách nhiệm khác nhau, không tự thay thế nhau.
3. URLconf khớp phần path, còn query string nằm trong `request.GET`. `book_id` được URL converter bắt và truyền bằng keyword; `q` do view chủ động đọc, chuẩn hóa rồi dùng để lọc nên không cần nhân đôi tuyến danh sách.
4. Với cấu hình mẫu, bộ nạp tìm trong `DIRS` trước nên file ở project được ưu tiên. Autoescape hỗ trợ xuất giá trị HTML thông thường, không tự làm mọi phép nối chuỗi JavaScript an toàn; không dùng `safe` để bỏ qua vấn đề ngữ cảnh và cần cơ chế chuyên dụng khi nhúng dữ liệu vào script.
5. Không. Context là dữ liệu đầu vào cho template; response là đối tượng HTTP trả về với status, header và nội dung. `render(request, tên_template, context)` ghép dữ liệu với template rồi trả `HttpResponse`, còn dictionary đơn lẻ không đáp ứng hợp đồng của view thông thường.
6. Không mâu thuẫn: middleware CSRF có thể chặn request trước view và trả 403; khi request tới được view, `require_GET` trả 405 cho POST. Test client mặc định không ép kiểm tra CSRF nên phải thiết kế test riêng nếu cần kiểm tra lớp đó; nó cũng không thực thi JavaScript hay kiểm tra bố cục CSS như trình duyệt thật.

</details>

## Checklist nghiệm thu

- [ ] `config` chỉ ghép cấu hình và điểm vào, còn các trang danh mục nằm trong `catalog`; không đặt nghiệp vụ trong `manage.py` hoặc settings.
- [ ] `CatalogConfig` có trong `INSTALLED_APPS`, URLconf gốc có `include()` và tiền tố không bị lặp trong app.
- [ ] `reverse("catalog:list")` và `reverse("catalog:detail", kwargs={"book_id": 2})` tạo được URL đúng; điều hướng dùng tên thay vì chuỗi tiền tố viết cứng.
- [ ] `DIRS`, `APP_DIRS` và đường dẫn file tìm được cả layout project lẫn template có namespace của app; không dùng đường dẫn repository làm tên template.
- [ ] Context `books`, `query`, `book` khớp biến trong template; test kiểm tra dữ liệu và template chứ không chỉ status 200.
- [ ] Tìm kiếm không phân biệt hoa thường, bỏ khoảng trắng hai đầu; truy vấn rỗng và kết quả không có sách có giao diện rõ ràng với status 200.
- [ ] Sách không tồn tại trả 404 từ view; path không khớp converter cũng trả 404 nhưng được chẩn đoán ở tầng URL.
- [ ] Không dùng `safe` cho đầu vào người dùng, không dùng biến toàn cục làm kho trạng thái người dùng; phân biệt template, static và media.
- [ ] Nếu tách settings, `BASE_DIR` vẫn trỏ tới thư mục chứa `manage.py`, các điểm CLI/test/WSGI/ASGI chọn được module có thật và production thiếu bí mật hoặc host sẽ dừng sớm.
- [ ] Đã kiểm tra `manage.py check` và bộ test với settings được chọn trong môi trường học; hiểu giới hạn CSRF của test client và không dùng `runserver`, debug hay khóa phát triển để phát hành công khai.

## Tổng kết

Một cấu trúc Django tốt giúp người mới lần theo tính năng mà không phải đoán: project chọn cấu hình và ghép app; app sở hữu chức năng; URL chọn view; view chọn dữ liệu và response; template trình bày dữ liệu. Khi những ranh giới này rõ ràng, việc nối cơ sở dữ liệu, API, tác vụ nền hoặc đổi máy chủ triển khai sẽ ít làm xáo trộn phần còn lại của ứng dụng hơn.

## Tài liệu tham khảo

Chọn phiên bản tài liệu khớp Django đang dùng bằng bộ chọn phiên bản trên trang chính thức.

- [Django Tutorial, phần 1](https://docs.djangoproject.com/en/stable/intro/tutorial01/): Tra cấu trúc do `startproject`, `startapp` sinh và cách nối view đầu tiên vào URLconf.
- [Django URL dispatcher](https://docs.djangoproject.com/en/stable/topics/http/urls/): Tra thứ tự khớp tuyến, path converter, `include()`, namespace và đảo ngược URL.
- [Django Templates](https://docs.djangoproject.com/en/stable/topics/templates/): Tra template engine, context, cơ chế nạp template và cú pháp kế thừa giao diện.
- [Django settings](https://docs.djangoproject.com/en/stable/topics/settings/): Tra cách chọn module bằng `DJANGO_SETTINGS_MODULE`, nạp cấu hình và truyền lựa chọn qua CLI.
- [Django Testing tools](https://docs.djangoproject.com/en/stable/topics/testing/tools/): Tra test client, kiểm tra template/context, CSRF và sự khác biệt với kiểm thử trong trình duyệt.
