# Cấu hình import path, application factory, host và port

> **Trọng tâm bài học:** Cấu hình đúng import root, đích ứng dụng, chế độ factory và socket cho một dịch vụ WSGI hoặc ASGI cục bộ. **Nguyên tắc cốt lõi:** Mỗi lớp có hợp đồng riêng; chẩn đoán và sửa đúng lớp thay vì đổi đồng thời đường dẫn, hàm tạo và địa chỉ lắng nghe.

## Mục tiêu học tập

- Phân biệt import root, tên module, thuộc tính Python và tuyến HTTP từ một cấu hình khởi động.
- Viết đúng đích factory cho Gunicorn và Uvicorn theo bố cục `src`.
- Chọn host, port và working directory phù hợp với phạm vi thực hành cục bộ.
- Chẩn đoán lỗi nạp ứng dụng, bind socket và phản hồi HTTP bằng bằng chứng ở từng lớp.

Một dịch vụ Python có thể vượt qua toàn bộ kiểm thử nhưng vẫn không khởi động khi phát hành: máy chủ không tìm thấy package, nhận nhầm hàm tạo ứng dụng, hoặc lắng nghe ở địa chỉ khác với địa chỉ người dùng đang truy cập. Những lỗi này thuộc các lớp cấu hình khác nhau. Đổi cổng không sửa được lỗi import; đổi tên biến `app` cũng không làm một dịch vụ đang chỉ nghe trên loopback trở thành dịch vụ công khai.

Bài học này đặt bốn quyết định cạnh nhau: **Python tìm mã ở đâu**, **máy chủ lấy đối tượng ứng dụng nào**, **có cần gọi factory hay không**, và **socket lắng nghe tại đâu**. Đây là cầu nối giữa quản lý môi trường, tổ chức package và vận hành ứng dụng Python theo WSGI hoặc ASGI.

Các ví dụ chỉ dành cho dự án thực hành cục bộ, không kết nối cơ sở dữ liệu hay dịch vụ bên ngoài. Mọi lệnh khởi động đều ghi rõ `127.0.0.1` và cổng không đặc quyền. Không bật debug, không mở cổng mạng, không thay đổi firewall. Các lệnh là hướng dẫn để đọc và thực hành có kiểm soát, không phải bằng chứng rằng một dịch vụ đã được triển khai.

## 1. Phân biệt các lớp trước khi cấu hình

Luồng khởi động có thể hình dung như sau:

```mermaid
flowchart TD
    A["Python và dependency trong môi trường dự án"] --> B["Tìm và import module từ import root"]
    B --> C["Lấy thuộc tính đã khai báo"]
    C --> D{"Thuộc tính là factory?"}
    D -->|Có| E["Loader gọi factory để lấy app"]
    D -->|Không| F["Lấy app instance có sẵn"]
    E --> G["Đối chiếu hợp đồng WSGI hoặc ASGI"]
    F --> G
    G --> H["Khởi tạo và bind socket theo server"]
    H --> I["Nhận HTTP và chọn route"]
```

Đây là sơ đồ trách nhiệm, không khẳng định thứ tự mọi thao tác nội bộ. Chẳng hạn, máy chủ quản lý nhiều tiến trình có thể mở socket trước khi worker nạp xong ứng dụng. Một thông báo về socket vì vậy chưa đủ để kết luận ứng dụng đã sẵn sàng.

| Lớp | Ví dụ trong bài | Câu hỏi cần trả lời |
| --- | --- | --- |
| Môi trường thực thi | `.venv` của dự án | Tiến trình dùng Python và thư viện nào? |
| Import root | thư mục `src` | Python có thể tìm package `notes_app` không? |
| Module | `notes_app.asgi` | Mã ứng dụng nằm trong module nào? |
| Thuộc tính | `create_app` | Tên này có tồn tại trong module không? |
| Kiểu đầu vào | factory trả về ASGI app | Máy chủ lấy sẵn app hay cần gọi hàm tạo? |
| Địa chỉ socket | `127.0.0.1:8000` | Tiến trình nhận kết nối ở interface và cổng nào? |
| Tuyến HTTP | `/health` | Khi kết nối được rồi, ứng dụng xử lý đường dẫn nào? |

Không có quy tắc bắt buộc tên thuộc tính phải là `app`. `app`, `application` hoặc `create_app` chỉ có ý nghĩa khi chuỗi cấu hình trỏ đúng tới tên thật và máy chủ hiểu đúng kiểu đối tượng.

Một lưu ý về giao thức: Flask cung cấp ứng dụng WSGI; FastAPI là framework ASGI. Bài dùng Gunicorn theo chế độ WSGI cho Flask và Uvicorn cho FastAPI, không hoán đổi hai lệnh cho nhau. Xem [tài liệu triển khai FastAPI](https://fastapi.tiangolo.com/deployment/manually/) về vai trò của máy chủ ASGI.

## 2. Import path không phải đường dẫn URL hay tên tệp

### 2.1. Đọc chuỗi `module:attribute`

Giả sử một ứng dụng có chuỗi định vị:

```text
notes_app.asgi:create_app
└──────┬─────┘ └────┬────┘
     module       thuộc tính
```

Phần trước dấu hai chấm là tên module theo cách import của Python. Dấu chấm thể hiện cấp package. Phần sau dấu hai chấm là tên cần lấy ra từ module. Trong trường hợp đơn giản này, thao tác tương ứng về ý nghĩa là:

```python
from notes_app.asgi import create_app
```

Đây mới là bước lấy hàm, chưa phải gọi hàm. `create_app` và `create_app()` là hai biểu thức khác nhau: biểu thức đầu tham chiếu đối tượng hàm; biểu thức sau thực thi hàm rồi lấy kết quả.

Không tự biến chuỗi định vị thành một trong các dạng sau:

```text
src/notes_app/asgi.py:create_app
notes_app.asgi.py:create_app
http://127.0.0.1:8000/create_app
```

Dạng đầu trộn đường dẫn tệp vào cú pháp module của các lệnh đang học. Dạng thứ hai coi `py` là một thành phần import. Dạng thứ ba là URL và không chỉ ra đối tượng Python. Một số công cụ có cú pháp đầu vào riêng; không suy từ khả năng nhận tên tệp của công cụ này sang máy chủ khác. Cách diễn giải `module:app` được minh họa trong [tài liệu FastAPI về import string](https://fastapi.tiangolo.com/deployment/manually/#run-the-server-program).

### 2.2. Hiểu đúng bố cục `src`

Dự án minh họa:

```text
notes-demo/
├── .venv/
└── src/
    └── notes_app/
        ├── __init__.py
        ├── wsgi.py
        └── asgi.py
```

`__init__.py` trong ví dụ để trống. Bài sử dụng regular package, không dựa vào namespace package. `src` là thư mục chứa package, không phải thành phần của tên package đã chọn. Khi `src` được đưa vào vùng tìm kiếm module, tên cần import là `notes_app.asgi`, không phải `src.notes_app.asgi`.

Python dùng `sys.path` để tìm module. Môi trường ảo quyết định bộ thư viện đã cài; nó không tự biết mọi thư mục mã nguồn trong dự án. Cách khởi chạy cũng ảnh hưởng mục đầu trong vùng tìm kiếm: chạy tệp và chạy bằng `python -m` không hoàn toàn giống nhau. `PYTHONPATH` có thể thêm thư mục nhưng không nên đặt toàn cục chỉ để chữa một dự án. Xem [quy tắc khởi tạo `sys.path` của Python](https://docs.python.org/3/library/sys_path_init.html).

Ba hướng giải quyết thường gặp:

- **Chỉ định import root khi khởi động:** rõ ràng cho ví dụ nhỏ chưa đóng gói.
- **Chọn working directory phù hợp:** có ích nhưng cũng tác động cách phân giải các đường dẫn tương đối khác.
- **Cài package của dự án vào môi trường:** phù hợp khi dự án đã có cấu hình đóng gói đúng. Khi phát hành nên kiểm tra artifact đã cài, không dựa vào việc tình cờ đứng trong checkout.

Không đặt các lệnh chỉnh `sys.path` rải rác trong các module nghiệp vụ. Cách đó giấu lỗi cấu hình, làm kiểm thử và máy chủ có thể import hai bản mã khác nhau. Cũng không đổi tên package chỉ vì tên bản phân phối trên trình cài đặt khác tên import: hai khái niệm này không bắt buộc trùng nhau.

### 2.3. Working directory và import root là hai quyết định

Một tệp dữ liệu mở bằng `open("settings.json")` được tìm theo working directory của tiến trình, không tự động theo thư mục chứa module. Vì vậy, sửa lỗi import bằng cách đổi thư mục có thể làm phát sinh lỗi đọc tệp.

Trong cấu hình Gunicorn, `--chdir` thay working directory trước khi nạp ứng dụng; `--pythonpath` thêm thư mục tìm module. Chúng không phải hai tên gọi của cùng một thao tác. Bài ưu tiên giữ working directory ở gốc `notes-demo` và thêm `src` qua `--pythonpath`. Xem [Gunicorn: chdir](https://gunicorn.org/reference/settings/#chdir) và [pythonpath](https://gunicorn.org/reference/settings/#pythonpath).

Với tài nguyên đi kèm package, dùng cơ chế tài nguyên package; với tệp cấu hình do người vận hành cung cấp, định nghĩa đường dẫn đầu vào rõ ràng. Không để việc tìm cấu hình phụ thuộc vào terminal cuối cùng người vận hành đã mở.

## 3. Application object và application factory

### 3.1. Hai hợp đồng khác nhau

Ứng dụng WSGI thông thường là callable nhận `environ` và `start_response`, trả về iterable chứa các phần thân phản hồi dạng byte. Ứng dụng ASGI hiện đại là async callable làm việc với `scope`, `receive`, `send`. Framework che bớt chi tiết này nhưng đối tượng cuối cùng vẫn phải phù hợp giao thức máy chủ mong đợi.

Factory là một callable ở **lớp tạo ứng dụng**, không phải lớp xử lý yêu cầu:

```text
create_app() → application
application → được máy chủ gọi theo WSGI hoặc ASGI cho các tương tác tiếp theo
```

Không thể chỉ kiểm tra `callable(x)` rồi kết luận `x` là ứng dụng đúng. Hàm factory, ứng dụng WSGI, ứng dụng ASGI đều có thể là callable nhưng hợp đồng gọi khác nhau.

Hai phong cách xuất đối tượng:

```python
# Phong cách đối tượng có sẵn: tạo ứng dụng khi import module.
app = create_app()
```

```python
# Phong cách factory: module chỉ công bố hàm tạo.
from fastapi import FastAPI


def create_app():
    app = FastAPI()
    return app
```

Đây là hai đoạn minh họa riêng, không phải hướng dẫn đặt đồng thời vào ví dụ bên dưới. Nếu chọn phong cách đối tượng, server lấy `app`. Nếu chọn factory, loader cần biết phải gọi `create_app` để nhận ứng dụng.

### 3.2. Vì sao tách factory?

Factory giúp tạo các instance với cấu hình khác nhau trong kiểm thử và làm rõ thời điểm gắn extension, route hoặc middleware. Đây cũng là lợi ích được nêu trong [mẫu application factory của Flask](https://flask.palletsprojects.com/en/stable/patterns/appfactories/).

Trong ứng dụng thực tế, một trình tự dễ kiểm soát là:

1. Đọc và kiểm tra cấu hình ứng dụng.
2. Tạo instance framework.
3. Gắn extension, route, middleware và trình xử lý lỗi.
4. Đăng ký cơ chế khởi tạo, đóng tài nguyên phù hợp vòng đời.
5. Trả về instance đã cấu hình.

Không đặt vòng lặp chạy máy chủ trong factory. Factory không được chặn mãi ở `app.run()` hoặc `uvicorn.run()`, vì loader đang chờ nó trả về app. Factory cũng không nên tự chạy migration, gửi email, tạo tác vụ nền định kỳ hoặc ghi dữ liệu chỉ vì một tiến trình vừa import mã.

Factory không bảo đảm “chạy đúng một lần trên toàn hệ thống”. Kiểm thử có thể tạo nhiều instance; reloader và nhiều worker có thể khiến mã khởi tạo được thực hiện nhiều lần. Những thao tác cần duy nhất trên toàn dịch vụ phải có quy trình riêng. Với kết nối cơ sở dữ liệu hoặc HTTP client, phải tính đến tiến trình, vòng đời và việc đóng tài nguyên; không mặc định chia sẻ một kết nối mở sẵn giữa các worker.

Đối với ASGI, factory ở ví dụ là hàm `def` bình thường trả về ASGI app. Việc ứng dụng có route `async def` không khiến factory phải là coroutine. Tài nguyên cần khởi tạo bất đồng bộ nên được quản lý bằng vòng đời ứng dụng thay vì trả về coroutine từ factory không tương thích loader.

## 4. Sản phẩm mẫu: WSGI và ASGI có cùng mục tiêu

### 4.1. Điều kiện của ví dụ

**Kịch bản đầu-cuối:** Nhóm phát triển cần bàn giao endpoint `/health` của dự án `notes-demo` theo một trong hai giao thức. Đầu vào là cây `src/notes_app` ở mục 2.2, tệp `__init__.py` rỗng và hai tệp mã hoàn chỉnh dưới đây; đầu ra là hợp đồng khởi động cùng phản hồi HTTP `200` có JSON phân biệt WSGI/ASGI. Chọn một nhánh để kiểm tra, không chạy cả hai trên cùng socket.

Giả định Python trong `.venv` đã có dependency phù hợp: Flask và Gunicorn cho nhánh WSGI; FastAPI và Uvicorn cho nhánh ASGI. Không dùng Python hệ thống thay cho môi trường dự án. Gunicorn hướng tới hệ Unix; nhánh Gunicorn ở đây dành cho môi trường Linux/macOS phù hợp, không phải lệnh chạy trực tiếp trên Windows thuần.

Mọi lệnh bên dưới giả định terminal đang ở gốc `notes-demo`, trừ khi nói khác. Không cần chạy hai nhánh cùng lúc. Dừng nhánh đang chạy bằng `Ctrl+C` trước khi dùng lại cổng `8000`. Nội dung phản hồi không chứa secret hay chi tiết hạ tầng.

### 4.2. Nhánh WSGI: Flask factory

Tệp minh họa `src/notes_app/wsgi.py`:

```python
from flask import Flask


def create_app():
    app = Flask(__name__)

    @app.get("/health")
    def health():
        return {"status": "ok", "interface": "wsgi"}

    return app
```

Lệnh dành cho Gunicorn trong môi trường dự án:

```bash
gunicorn --pythonpath src --bind 127.0.0.1:8000 'notes_app.wsgi:create_app()'
```

Dấu ngoặc đơn yêu cầu loader gọi factory. Dấu nháy giữ nguyên biểu thức cho shell; đây không phải lời gọi mà shell tự thực thi. Cú pháp factory này được mô tả trong [hướng dẫn chạy Gunicorn](https://gunicorn.org/run/).

Không thay bằng `notes_app.wsgi:create_app` rồi mong máy chủ tự hiểu mọi hàm không tham số là factory. Nếu dùng đối tượng `app` đã được tạo trong module, đích mới là `notes_app.wsgi:app`; đó là hợp đồng khác và phải có biến `app` thật.

Một phương án thay thế cho dự án minh họa là:

```bash
gunicorn --chdir src --bind 127.0.0.1:8000 'notes_app.wsgi:create_app()'
```

Chỉ chọn một phương án. Lệnh thứ hai đổi working directory thành `src`, nên không xem là tương đương hoàn toàn với lệnh thứ nhất nếu ứng dụng dùng đường dẫn tệp tương đối.

### 4.3. Nhánh ASGI: FastAPI factory

Tệp minh họa `src/notes_app/asgi.py`:

```python
from fastapi import FastAPI


def create_app():
    app = FastAPI()

    @app.get("/health")
    async def health():
        return {"status": "ok", "interface": "asgi"}

    return app
```

Lệnh dành cho Uvicorn trong môi trường dự án:

```bash
python -m uvicorn notes_app.asgi:create_app --factory --app-dir src --host 127.0.0.1 --port 8000
```

Ở đây `--factory` khai báo hàm tạo; `--app-dir src` thêm import root nhưng không đổi working directory; `--host` và `--port` xác định socket. Không thêm `()` vào chuỗi đích theo cú pháp Gunicorn. Tham chiếu cờ tại [Uvicorn Settings](https://uvicorn.dev/settings/).

Nếu module xuất sẵn `app = create_app()`, dùng đích `notes_app.asgi:app` và bỏ `--factory`. Không vừa yêu cầu loader gọi factory vừa đưa cho nó một app instance.

Các máy chủ có thể khác cú pháp dù cùng nạp mã Python. Đừng chuyển máy móc dấu ngoặc, cờ `--factory` hay tên tùy chọn giữa các công cụ.

### 4.4. Đầu ra mong đợi và giới hạn của phép kiểm tra

Sau khi một nhánh đã khởi động thành công trong môi trường thực hành, có thể kiểm tra duy nhất endpoint cục bộ đã định nghĩa:

```bash
curl --max-time 3 --include http://127.0.0.1:8000/health
```

Kỳ vọng là mã HTTP `200` và nội dung JSON có `status` bằng `ok`. Trường `interface` phân biệt nhánh đang chạy. Không phụ thuộc thứ tự khóa JSON hoặc những header tự động do từng server bổ sung.

Đây là kiểm tra đường đi tối thiểu: kết nối cục bộ, tuyến và việc nạp đúng nhánh. Endpoint này không kiểm tra database, hàng đợi hay độ sẵn sàng của một hệ thống thực, vì ví dụ không có các thành phần đó. Không suy từ một phản hồi `200` rằng ứng dụng đã đủ điều kiện phát hành.

### 4.5. Phân tích thiết kế và nhánh ngoại lệ

1. **Cùng route và cấu trúc JSON:** Chỉ trường `interface` thay đổi, giúp đối chiếu nhánh đang nạp mà không lẫn khác biệt nghiệp vụ với khác biệt giao thức.
2. **Factory không có tác dụng phụ bên ngoài:** Mỗi lần tạo app chỉ đăng ký route và trả instance; kiểm thử hoặc nhiều worker không vô tình gửi email hay tạo bảng dữ liệu.
3. **Giữ gốc dự án, thêm `src` rõ ràng:** `--pythonpath` hoặc `--app-dir` giải quyết việc tìm mã mà không thay nghĩa các đường dẫn tệp tương đối.
4. **Socket chỉ ở loopback:** Một cổng không đặc quyền đủ để kiểm tra đường đi HTTP cục bộ mà không biến bài học thành cấu hình công bố dịch vụ.

**Ngoại lệ có tiêu chí xử lý:** Nếu `8000` đã được tiến trình chưa rõ chủ sở hữu sử dụng, không dừng tiến trình đó. Chọn `8001` khi khả dụng, sửa cổng trong đúng lệnh server và URL kiểm tra; đầu ra vẫn phải là HTTP `200` với JSON của nhánh đã chọn. Nếu `/health` đúng nhưng `/ready` trả `404`, giữ nguyên import root và xác nhận route vì ví dụ không khai báo `/ready`.

## 5. Host và port: địa chỉ lắng nghe không phải địa chỉ công khai

### 5.1. Bind host chọn nơi nhận kết nối

Host trong lệnh máy chủ xác định địa chỉ cục bộ mà socket gắn vào. Nó không phải tên package, không phải header HTTP `Host`, cũng không tự cấu hình tên miền.

| Giá trị | Cách hiểu | Cách sử dụng trong bài |
| --- | --- | --- |
| `127.0.0.1` | Loopback IPv4 của môi trường mạng hiện tại | Mặc định cho mọi ví dụ |
| `::1` | Loopback IPv6 | Chỉ cân nhắc nếu chủ động kiểm tra IPv6 |
| `localhost` | Tên thường phân giải về loopback | Có thể dẫn đến chọn IPv4/IPv6 khác phía server |
| `0.0.0.0` | Địa chỉ bind wildcard IPv4 | Không dùng làm đích trình duyệt hay ví dụ mở dịch vụ |
| `::` | Địa chỉ bind wildcard IPv6 | Không mặc định tương đương hành vi dual-stack ở mọi hệ điều hành |

Trong bài này, URL truy cập là `http://127.0.0.1:8000/health`. Việc ghi rõ cùng địa chỉ IPv4 ở hai phía tránh một nhóm lỗi do `localhost` chọn `::1` trong khi server chỉ nghe trên IPv4.

Wildcard làm phạm vi lắng nghe rộng hơn, nhưng khả năng truy cập thực còn phụ thuộc interface, firewall, cơ chế chuyển tiếp cổng và các lớp mạng khác. Không dùng đổi host sang wildcard như thao tác chữa cháy cho mọi lỗi kết nối. Bind cũng không cung cấp TLS, xác thực hay phân quyền.

Với container hoặc máy ảo, `127.0.0.1` thuộc môi trường mạng của chính tiến trình. Trình duyệt trên máy chủ và ứng dụng trong container có thể không cùng loopback. Đây là vấn đề ranh giới mạng, không phải lỗi import. Ví dụ bài này không cấu hình container hay công bố cổng; khi triển khai phải thiết kế riêng đường đi từ client tới ứng dụng.

### 5.2. Port chọn cổng TCP

Trong `127.0.0.1:8000`, `8000` là cổng TCP của tiến trình. Nó không liên quan tên route và không quyết định WSGI hay ASGI. Hai giao thức là hợp đồng giữa máy chủ Python với ứng dụng; client vẫn gửi HTTP tới socket trong ví dụ.

- Với bài thực hành, dùng cổng cố định không đặc quyền như `8000` hoặc `8001`.
- Nếu hai tiến trình muốn chiếm cùng địa chỉ và cổng theo cấu hình thông thường, tiến trình sau có thể báo địa chỉ đã được sử dụng. Không dừng tiến trình lạ khi chưa xác định chủ sở hữu.
- Không nâng quyền chỉ để bind cổng thấp. Chọn cổng không đặc quyền cho bài học.
- Cổng `0` có ý nghĩa đặc biệt trong một số máy chủ: hệ điều hành chọn cổng còn trống. Cách này không phù hợp nếu sau đó vẫn mặc định gửi yêu cầu tới `8000`.

Nếu chủ động chọn `8001`, phải đổi cả cấu hình server lẫn URL kiểm tra thành `http://127.0.0.1:8001/health`. Đổi riêng cổng phía client chỉ khiến client gọi một socket khác.

### 5.3. Ba loại “host” dễ nhầm

Một cấu hình phát hành thường có:

1. **Bind address** của tiến trình, có thể chỉ là loopback sau reverse proxy.
2. **Tên miền công khai** mà người dùng truy cập, do DNS và lớp phục vụ phía trước quyết định.
3. **Kiểm tra host của ứng dụng**, dùng để giới hạn các giá trị HTTP `Host` được chấp nhận khi framework hoặc middleware hỗ trợ.

Thay bind address không tự sửa hai phần còn lại. Tương tự, đường dẫn `/health` là route ứng dụng, không được nối vào chuỗi `module:attribute`.

## 6. Làm cấu hình khởi động rõ ràng và có thể tái tạo

### 6.1. Tách cấu hình server khỏi cấu hình ứng dụng

Cấu hình server gồm đích import, factory mode, working directory, bind address và số tiến trình. Cấu hình ứng dụng gồm những giá trị như chế độ nghiệp vụ, URL database, cấu hình API hay khóa bí mật. Chúng có thể cùng đi qua biến môi trường nhưng được đọc bởi những thành phần khác nhau.

Việc factory đọc biến `APP_MODE` không khiến server biết cổng cần dùng. Ngược lại, đổi port của server không tự thay URL được ứng dụng tạo ra trong nội dung phản hồi. Không truyền mật khẩu hoặc token trong biểu thức factory trên dòng lệnh vì chúng có thể xuất hiện trong lịch sử shell, cấu hình tiến trình hoặc log.

Với Uvicorn, tùy chọn CLI và tham số gọi chương trình ưu tiên hơn biến `UVICORN_*`; `--env-file` dành cho cấu hình ứng dụng, không dùng để nạp các biến `UVICORN_*` cấu hình server. Xem [quy tắc cấu hình Uvicorn](https://uvicorn.dev/settings/#configuration-methods).

### 6.2. Đóng băng hợp đồng khởi động, không đóng băng đường dẫn máy cá nhân

Trước khi bàn giao một bản phát hành, cần mô tả được bằng vài dòng:

```text
Giao thức ứng dụng: ASGI
Python: môi trường của bản phát hành đã chọn
Working directory: thư mục gốc của dự án minh họa
Import root: src
Module: notes_app.asgi
Thuộc tính: create_app
Kiểu thuộc tính: factory đồng bộ trả về ASGI app
Địa chỉ lắng nghe: 127.0.0.1:8000
Endpoint kiểm tra cục bộ: /health
```

Đây là hợp đồng của ví dụ nguồn `src`, không phải cấu hình dùng nguyên xi cho mọi artifact. Khi chuyển sang wheel đã cài, package không còn cần được tìm qua `src` trong checkout. Khi chuyển sang process manager, phải khai báo working directory và môi trường trong cấu hình của process manager; nó không thừa hưởng chắc chắn terminal của người triển khai.

Trước khi dùng một cờ server với phiên bản khác, đối chiếu tài liệu đúng phiên bản và phần trợ giúp của executable trong chính môi trường đó. Không suy rằng một lệnh lấy từ bài cũ vẫn hợp lệ chỉ vì tên gói chưa đổi.

### 6.3. Không nhầm khả năng import với khả năng khởi tạo an toàn

Import thành công chỉ chứng minh Python tìm và nạp được module, chưa chứng minh cấu hình hợp lệ hoặc app đã sẵn sàng. Ngay cả việc import cũng có thể chạy mã top-level, vì vậy chỉ kiểm tra mã cục bộ đã biết, không import một module không tin cậy chỉ để xem nó chứa gì.

Giữ mã top-level nhẹ. Không để việc kiểm tra import vô tình khởi động server hoặc tạo tác vụ nền. Nếu dự án có điểm vào chạy máy chủ bằng mã Python, giữ lời gọi chạy ở điểm vào có bảo vệ `if __name__ == "__main__":`, không đặt nó trong module được server import.

Khi phát triển có reloader, cần nhớ nó có thể nạp lại mã. Với Uvicorn, không kết hợp `--reload` và `--workers`; khi chạy bằng mã và dùng reload hoặc workers, cần cấu trúc điểm vào theo hướng dẫn chính thức. Bài không cần bật các chế độ này. Xem [Uvicorn Deployment](https://uvicorn.dev/deployment/).

## Lỗi thường gặp và cách sửa

Không có một thứ tự nội bộ duy nhất cho mọi server, nhưng có một thứ tự điều tra hiệu quả: xác nhận môi trường, xác nhận tên import, xác nhận hợp đồng app, rồi xác nhận socket và HTTP.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `ModuleNotFoundError: notes_app`; đổi host/port để chữa | Thiếu import root hoặc package chưa được cài; loader chưa nạp được mã | Với cây bài học, giữ gốc dự án và thêm `--app-dir src` ở Uvicorn hoặc `--pythonpath src` ở Gunicorn; không đổi socket |
| `ModuleNotFoundError: flask` hoặc `fastapi`; thêm thư mục nghiệp vụ vào `sys.path` | Python đang chạy thiếu dependency; import root không cung cấp thư viện framework | Chọn đúng môi trường dự án, đối chiếu dependency và cài bộ phụ thuộc đã khóa của dự án vào chính môi trường đó |
| Import đích được tìm thấy nhưng traceback lỗi sâu bên trong; tiếp tục thêm `src` | Dependency bên trong hoặc import vòng bị lỗi; thêm path che khuất nguyên nhân gốc | Đọc chuỗi traceback, sửa dependency hoặc tách import vòng tại module được chỉ ra; kiểm tra tệp trùng tên thư viện |
| Không tìm thấy `create_app`; đổi tên hàm tùy ý | Chuỗi đích sai thuộc tính hoặc đang nạp nhầm bản mã | Đối chiếu tên được xuất trong tệp đích rồi sửa chuỗi `module:attribute` cho khớp |
| `TypeError` liên quan đối số gọi app; thêm/bớt `async` tùy tiện | Nhầm factory với app hoặc nhầm giao thức nên loader gọi sai hợp đồng | Với FastAPI factory dùng `notes_app.asgi:create_app --factory`; với Flask dùng Gunicorn và `'notes_app.wsgi:create_app()'`; app instance thì bỏ chế độ factory |
| Báo địa chỉ đã được sử dụng; tắt mọi tiến trình Python | Socket đã bị chiếm; dừng hàng loạt có thể ảnh hưởng dịch vụ khác | Giữ `127.0.0.1`, chọn `8001` khả dụng và đổi cả cổng server lẫn URL; không dừng tiến trình chưa rõ chủ sở hữu |
| Kết nối bị từ chối; thêm route mới | Chưa có listener đúng địa chỉ/cổng hoặc server đã thoát; yêu cầu chưa tới lớp route | Kiểm tra log khởi động và đối chiếu host/port với URL trước khi sửa route |
| HTTP `404`; sửa import root ngay | Đã tới HTTP server nhưng có thể sai route hoặc sai ứng dụng | So sánh `/health` với bảng route và kiểm tra trường `interface` ở phản hồi thành công trước khi đổi mã nạp app |
| HTTP `500`; tăng port để chữa | Lỗi nằm trong ứng dụng hoặc middleware; port không sửa được nghiệp vụ | Đọc traceback cục bộ của yêu cầu, sửa phần xử lý gây lỗi và giữ phản hồi không lộ secret |

Tên và cách trình bày thông báo tùy phiên bản. Đọc traceback đầy đủ ở terminal cục bộ, bắt đầu từ nguyên nhân gốc; không chỉ sao chép dòng cuối vào một lần sửa cấu hình khác.

### Một tình huống cụ thể

Người học đứng ở `notes-demo` và thấy lỗi `No module named 'notes_app'` với một lệnh thiếu import root. Cây thư mục vẫn là bố cục `src` ở trên.

Cách suy luận:

1. `notes_app` không ở ngay gốc dự án; nó nằm dưới `src`.
2. Xác nhận Python/môi trường đúng, sau đó dùng cơ chế thêm `src` của server tương ứng hoặc cài package đúng cách.
3. Không thêm tiền tố `src.` vào chuỗi import để né vấn đề bố cục.
4. Giữ nguyên host và port vì lỗi đang ở bước tìm mã.
5. Nếu lỗi tiếp theo báo thiếu thư viện framework, xử lý dependency trong môi trường đó, không tiếp tục chồng nhiều bản vá import.

Một lỗi khó phát hiện hơn là tệp cục bộ có tên `flask.py`, `fastapi.py` hoặc `uvicorn.py` che khuất thư viện thật. Khi module được tìm thấy nhưng hành vi không đúng dự kiến, kiểm tra tên tệp và bản mã đang nạp trước khi thay các cờ server.

## Bài thực hành

Chỉ viết mã hoặc cấu hình cho các tình huống cục bộ sau, không cần chạy server hay kết nối hệ thống bên ngoài.

1. **Cấu hình cơ bản:** Dự án `label-demo` có `src/label_app/wsgi.py` xuất Flask factory `create_app()`, route `/health`; dependency đã có trong môi trường Unix phù hợp. Viết bộ bốn giá trị import root/module/thuộc tính/giao thức, lệnh Gunicorn từ gốc dự án tại `127.0.0.1:8002` và URL kiểm tra.
2. **Nhánh lỗi và cổng bận:** Dự án `probe-demo` có `src/probe_app/asgi.py` xuất FastAPI factory đồng bộ `create_app`, route `/health`. Lệnh nháp dùng đích `probe_app.asgi:create_app()` và thiếu import root; cổng `8000` đang bị tiến trình không thuộc bài giữ, `8003` được giả định khả dụng. Viết lệnh Uvicorn đã sửa, URL kiểm tra và nêu ba thay đổi cần thiết.
3. **Đổi hợp đồng xuất ứng dụng:** Tệp `src/ping_app/asgi.py` chỉ xuất factory `create_app` đã có sẵn. Yêu cầu mới là công bố app instance dưới tên `application` bằng factory đó, giữ route `/health`, working directory ở gốc dự án và cổng `8004`. Viết dòng mã cần thêm, lệnh Uvicorn tương ứng và giải thích vì sao bỏ factory mode.
4. **Thiết kế bàn giao:** Một wheel đã cài vào môi trường phát hành xuất `handoff_app.wsgi:create_app()` trả Flask app, route `/health`, không cần checkout `src`. Chính sách yêu cầu loopback, cổng `8010`, không reload/debug, không truyền secret trên dòng lệnh. Viết hợp đồng khởi động gồm giao thức, nguồn import, thuộc tính/kiểu, working directory do người vận hành chọn rõ ràng, socket và URL kiểm tra; kèm lệnh Gunicorn và phương án nếu nhận `404` tại `/ready` nhưng `/health` vẫn đúng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Bốn giá trị là `src`, `label_app.wsgi`, `create_app`, WSGI. Lệnh: `gunicorn --pythonpath src --bind 127.0.0.1:8002 'label_app.wsgi:create_app()'`. URL: `http://127.0.0.1:8002/health`. `src` là nơi tìm package, còn dấu `()` yêu cầu Gunicorn gọi factory.
2. Lệnh: `python -m uvicorn probe_app.asgi:create_app --factory --app-dir src --host 127.0.0.1 --port 8003`. URL: `http://127.0.0.1:8003/health`. Ba thay đổi là dùng đúng cặp đích không có `()` và `--factory`, thêm import root `src`, đổi đồng bộ cổng server/client sang `8003`; không ảnh hưởng tiến trình đang giữ `8000`.
3. Thêm `application = create_app()` sau định nghĩa factory trong module. Lệnh: `python -m uvicorn ping_app.asgi:application --app-dir src --host 127.0.0.1 --port 8004`. Bỏ `--factory` vì thuộc tính đã là app instance; giữ `--app-dir src` để tìm package và không đổi working directory. Cách này tạo app khi import nên factory vẫn phải không có tác dụng phụ bên ngoài.
4. Hợp đồng: WSGI; package `handoff_app` từ wheel đã cài trong môi trường được chọn; thuộc tính `create_app` là factory đồng bộ; working directory là thư mục vận hành được ghi rõ khi bàn giao, không giả định terminal hiện tại; socket `127.0.0.1:8010`; URL `http://127.0.0.1:8010/health`. Lệnh trong môi trường đó: `gunicorn --bind 127.0.0.1:8010 'handoff_app.wsgi:create_app()'`. Không thêm đường dẫn `src` vì mã đến từ artifact đã cài. Nếu `/health` đúng, đối chiếu danh sách route vì `/ready` chưa được yêu cầu triển khai; không sửa import hoặc mở rộng bind. Phản hồi này chưa chứng minh dependency ngoài hay toàn bộ chất lượng phát hành.

</details>

## Câu hỏi tự kiểm tra

Các câu sau dùng đúng cây `notes-demo` và hai factory trong bài. Chỉ cần giải thích hoặc viết cấu hình; không cần mở dịch vụ ra mạng.

1. Với tệp `src/notes_app/asgi.py`, đâu là import root, đâu là tên module, đâu là tên thuộc tính? Vì sao không dùng đuôi `.py` trong tên module?
2. Một người viết `notes_app.asgi:create_app()` cho Uvicorn vì thấy cú pháp đó trong ví dụ Gunicorn. Cần sửa hợp đồng khởi động thế nào?
3. Cần giữ working directory tại `notes-demo` để ứng dụng đọc tệp cấu hình tương đối. Trong hai lựa chọn `--pythonpath src` và `--chdir src` của Gunicorn, chọn cách nào cho mục tiêu này?
4. Dịch vụ minh họa đang dùng `127.0.0.1:8001` và route `/health`, nhưng client gọi `http://127.0.0.1:8000/create_app`. Có mấy thành phần phía client sai? Sửa chúng mà không đổi server.
5. Một server khác đang giữ cổng `8000` và chưa rõ chủ sở hữu. Nêu cách tiếp tục bài thực hành mà không dừng server đó.
6. Factory chứa thao tác tạo bảng dữ liệu và đăng ký lịch gửi báo cáo, với giả định “factory chỉ gọi một lần”. Vì sao giả định này nguy hiểm khi kiểm thử hoặc thêm worker?
7. Một ứng dụng trả `404` tại `/ready` nhưng trả đúng JSON tại `/health`. Có đủ bằng chứng để đổi import root không? Phép kiểm tra này đã chứng minh điều gì và chưa chứng minh điều gì?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Import root là `src`; module là `notes_app.asgi`; thuộc tính là `create_app`. Chuỗi dùng cú pháp import module, không phải tên tệp hệ thống.
2. Dùng đích `notes_app.asgi:create_app` với `--factory`, giữ các tùy chọn import root và socket của ví dụ. Không chuyển nguyên cú pháp gọi factory của Gunicorn sang Uvicorn.
3. Chọn `--pythonpath src` vì mục tiêu chỉ là thêm nơi tìm module. `--chdir src` làm thay đổi working directory và có thể đổi nghĩa đường dẫn tương đối.
4. Sai cổng và sai route. URL đúng là `http://127.0.0.1:8001/health`. Tên factory không phải tuyến HTTP.
5. Chọn `8001` nếu cổng đó khả dụng, đổi đồng bộ cổng của server thực hành và URL kiểm tra. Không cần mở interface khác, nâng quyền hay dừng tiến trình không thuộc bài.
6. Factory có thể được gọi nhiều lần theo cách nạp app, số tiến trình và các lần kiểm thử. Tác vụ có tác dụng phụ hoặc yêu cầu duy nhất toàn hệ thống không được dựa vào giả định đó.
7. Chưa có lý do đổi import root. Đã có đường đi HTTP tới ứng dụng ở `/health`; `/ready` có thể chưa được định nghĩa. Chưa chứng minh dependency bên ngoài sẵn sàng, tải cao ổn định hay cấu hình phát hành an toàn.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đúng Python và môi trường chứa dependency của nhánh đã chọn.
- [ ] Xác định working directory; không dựa vào vị trí terminal tình cờ.
- [ ] Đích dùng tên module và thuộc tính có thật, không có đuôi `.py` hoặc tuyến HTTP.
- [ ] Import root `src` được khai báo cho checkout, hoặc package đã được cài từ artifact tương ứng.
- [ ] Chọn đúng hợp đồng WSGI/ASGI và cú pháp factory của máy chủ đang dùng.
- [ ] Factory trả app, không chạy server, migration, email hoặc lịch tác vụ khi nạp mã.
- [ ] Ví dụ chỉ bind `127.0.0.1` với cổng không đặc quyền; không bật debug/reload hay công bố cổng.
- [ ] Khi cổng bị chiếm, không dừng tiến trình lạ; đổi đồng bộ server và URL sang cổng khả dụng.
- [ ] Tiêu chí nghiệm thu phân biệt lỗi kết nối, `404`, `500` và JSON `/health` đúng nhánh; không coi `200` là chứng minh toàn hệ thống sẵn sàng.
- [ ] Đối chiếu cờ với tài liệu đúng phiên bản; cấu hình và phản hồi không chứa secret.

## 7. Kết luận

Một lệnh chạy đáng tin cậy phải nói rõ bốn điều: **import root**, **đích module và thuộc tính**, **cách tạo app**, **host và port**. Sau đó mới có cơ sở kiểm tra route và nghiệp vụ.

Giữ mỗi lớp có một trách nhiệm: package cho mã nguồn, factory cho việc tạo ứng dụng, server cho giao thức và socket, quy trình phát hành cho môi trường và tài nguyên vận hành. Khi gặp lỗi, sửa đúng lớp thay vì đổi đồng thời đường dẫn, tên hàm và cổng. Với thực hành cục bộ, loopback và một cổng không đặc quyền là điểm khởi đầu đủ rõ ràng và ít rủi ro.

## Tài liệu tham khảo

- [Python: The initialization of the sys.path module search path](https://docs.python.org/3/library/sys_path_init.html): Tra cách khởi tạo đường tìm module và ảnh hưởng của `PYTHONPATH`.
- [Gunicorn: Running Gunicorn](https://gunicorn.org/run/): Tra cú pháp `module:attribute`, factory có dấu ngoặc và tùy chọn bind.
- [Gunicorn: Settings](https://gunicorn.org/reference/settings/): Phân biệt `chdir`, `pythonpath` và cấu hình socket.
- [Uvicorn: Settings](https://uvicorn.dev/settings/): Tra `--factory`, `--app-dir`, host/port và độ ưu tiên nguồn cấu hình; khi đổi phiên bản cần kiểm tra lại các cờ.
- [Flask: Application Factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/): Tra lợi ích tạo nhiều instance và cách tổ chức hàm tạo ứng dụng.
