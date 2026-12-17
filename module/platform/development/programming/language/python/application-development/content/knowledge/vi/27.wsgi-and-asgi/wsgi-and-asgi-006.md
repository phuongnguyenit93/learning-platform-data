# Chạy ứng dụng ASGI với Uvicorn, Hypercorn hoặc Daphne

> **Trọng tâm bài học:** Chạy cùng một callable ASGI qua Uvicorn, Hypercorn và Daphne, rồi kiểm chứng hợp đồng HTTP bằng một phòng thực hành cục bộ có giới hạn. **Nguyên tắc cốt lõi:** Điểm vào, cấu hình và vòng đời phải khớp với máy chủ và phiên bản đang dùng; đổi executable không bảo đảm các tính năng hay tài nguyên hoạt động tương đương.

## Mục tiêu học tập

- Giải thích chuỗi `module:attribute` và chọn đúng đối tượng ASGI thay vì WSGI.
- Dùng cùng một ứng dụng nhỏ với cả ba máy chủ, nhận biết phần cấu hình không thể sao chép nguyên xi.
- Phân biệt tự nạp lại mã khi phát triển với quản lý nhiều tiến trình khi triển khai.
- Kiểm tra phản hồi, đọc lỗi khởi động và dừng tiến trình có kiểm soát.
- Nhận diện các điều kiện phải kiểm tra lại khi thay máy chủ: lifespan, WebSocket, HTTP/2, proxy và giới hạn tài nguyên.

Một ứng dụng Python có hàm `async def` chưa tự trở thành dịch vụ web. Cần có tiến trình mở socket, đọc giao thức mạng và chuyển yêu cầu thành lời gọi ứng dụng. Trong mô hình ASGI, Uvicorn, Hypercorn và Daphne đảm nhận vai trò máy chủ giao thức đó.

Bài này thuộc phần **WSGI và ASGI** của lộ trình xây dựng và phát hành ứng dụng Python. Trọng tâm là đưa một điểm vào ASGI từ mã nguồn thành tiến trình phục vụ được yêu cầu, quản lý đúng môi trường, cấu hình, vòng đời và tài nguyên. Các ví dụ không kết nối cơ sở dữ liệu, không gọi API ngoài và không phát sinh tác vụ nền thực tế.

## 1. Máy chủ chạy ứng dụng như thế nào?

```mermaid
flowchart LR
    C["Client cục bộ"] -->|"HTTP tới 127.0.0.1:8000"| S["Máy chủ ASGI đã chọn"]
    S -->|"scope, receive, send"| A["Callable ứng dụng"]
    A --> R["Định tuyến HTTP"]
    R -->|"GET hoặc HEAD /healthz"| H["200 và biểu diễn ok"]
    R -->|"Đường dẫn khác"| N["404 not found"]
    R -->|"Phương thức khác tại /healthz"| M["405 và Allow"]
    H --> E["Sự kiện start rồi body"]
    N --> E
    M --> E
    E --> S
    S -->|"Phản hồi HTTP"| C
```

Một callable ASGI 3 nhận ba đối số: `scope` chứa thông tin giao thức; `receive` nhận sự kiện; `send` gửi sự kiện. Với HTTP, một lần gọi ứng dụng tương ứng một yêu cầu, không phải toàn bộ kết nối TCP keep-alive. Với WebSocket, lần gọi thường kéo dài theo kết nối WebSocket. Đây là hợp đồng giữa máy chủ và ứng dụng, không phải định dạng mà trình duyệt gửi trực tiếp. [Đặc tả ASGI 3](https://asgi.readthedocs.io/en/stable/specs/main.html).

Phân chia trách nhiệm:

| Lớp | Chịu trách nhiệm chính | Không tự cung cấp |
|---|---|---|
| Máy chủ ASGI | Socket, phân tích giao thức, gọi ứng dụng, gửi phản hồi | Nghiệp vụ, mô hình dữ liệu, phân quyền theo người dùng |
| Framework/ứng dụng | Route, middleware, kiểm tra dữ liệu, nghiệp vụ | Khả năng phục vụ giao thức mà máy chủ không triển khai |
| Bộ quản lý tiến trình | Khởi động, khởi động lại, thu log, giới hạn tài nguyên | Tính đúng đắn của phản hồi ứng dụng |
| Reverse proxy khi có | Điểm vào TLS, định tuyến, các chính sách ở biên | Sự an toàn của việc tin mọi header do client gửi |

Không truyền `project.wsgi:application` cho một lệnh đang mong ASGI rồi hy vọng `async` tự xuất hiện. Khi framework tạo cả hai điểm vào, cần chọn `project.asgi:application`. Bộ chuyển đổi WSGI/ASGI là một cơ chế riêng, không phải cách biến toàn bộ mã đồng bộ thành bất đồng bộ.

## 2. Chọn máy chủ và chốt phiên bản

Không có kết luận “máy chủ A luôn nhanh nhất” độc lập với ứng dụng. Nên chọn theo hệ sinh thái, vòng đời, giao thức cần dùng và khả năng vận hành của nhóm:

| Máy chủ | Khi đáng cân nhắc | Điểm cần để ý |
|---|---|---|
| Uvicorn | Dịch vụ ASGI dùng hệ sinh thái asyncio, cần CLI phát triển đơn giản | Có chế độ reload, worker và tùy chọn chọn backend giao thức |
| Hypercorn | Muốn cấu hình TOML hoặc cần cân nhắc asyncio, uvloop, Trio | Backend phải phù hợp với thư viện của ứng dụng; đổi sang Trio không làm mã asyncio tương thích tự động |
| Daphne | Ứng dụng gắn với Django Channels, HTTP và WebSocket | Dùng Twisted; cần xem riêng cách quản lý tiến trình và hỗ trợ lifespan |

Các căn cứ lựa chọn là [cài đặt Uvicorn](https://uvicorn.dev/installation/), [worker của Hypercorn](https://hypercorn.readthedocs.io/en/latest/discussion/workers.html) và [giới thiệu Daphne](https://github.com/django/daphne). Bài thực hành dùng backend asyncio cho Hypercorn, không dùng Trio hay uvloop để giảm số biến môi trường cần giải thích.

### Mốc phiên bản của ví dụ

Dùng **CPython 3.12** làm nền chung. Các phiên bản sau là mốc đối chiếu cú pháp và metadata, không phải lời hứa rằng chúng sẽ luôn là bản mới nhất:

| Gói máy chủ | Phiên bản đối chiếu | Yêu cầu Python của chính bản đó |
|---|---|---|
| Uvicorn | `0.58.0` | `>=3.11` |
| Hypercorn | `0.18.0` | `>=3.10` |
| Daphne | `4.2.3` | `>=3.9` |

Yêu cầu phiên bản được đối chiếu với [metadata Uvicorn 0.58.0](https://github.com/Kludex/uvicorn/blob/0.58.0/pyproject.toml), [metadata Hypercorn](https://pypi.org/project/Hypercorn/0.18.0/) và [metadata Daphne 4.2.3](https://github.com/django/daphne/blob/4.2.3/pyproject.toml). Nhánh `main` và trang tài liệu `latest` có thể đi trước bản phát hành đang cài; không suy yêu cầu Python của một bản cũ từ `main`.

Cũng không nên học thuộc ma trận giao thức mà bỏ qua phiên bản. Hypercorn và Daphne có hỗ trợ HTTP/2, nhưng yêu cầu cấu hình và phụ thuộc phải xem riêng. Tài liệu Uvicorn tại mốc đối chiếu mô tả HTTP/2 là tính năng **thử nghiệm, không bật mặc định**. Vì vậy, khẳng định tuyệt đối “Uvicorn không hỗ trợ HTTP/2” không còn phù hợp cho mọi phiên bản. Bài này chỉ dùng HTTP/1.1 cục bộ; không cấu hình TLS, HTTP/2 hoặc HTTP/3. [HTTP/2 của Uvicorn](https://uvicorn.dev/concepts/http2/), [HTTP/2 của Hypercorn](https://hypercorn.readthedocs.io/en/latest/discussion/http2.html), [HTTP/2 của Daphne](https://github.com/django/daphne#http2-support).

## 3. Chuẩn bị phòng thực hành tách biệt

Các lệnh dưới đây là hướng dẫn để người học tự chạy trong thư mục thử nghiệm của mình. Chúng không phải bằng chứng rằng máy chủ đã được khởi động hay kiểm thử trong quá trình biên soạn.

Phạm vi an toàn của bài:

- Chỉ dùng ứng dụng tự viết, dữ liệu giả và địa chỉ `127.0.0.1`.
- Không mở cổng trên router, không dùng tunnel và không thử trên dịch vụ của người khác.
- Chạy một máy chủ tại một thời điểm; dừng bằng `Ctrl+C` trước khi chuyển máy chủ.
- Các lần kiểm tra chỉ gồm một số yêu cầu xác định, không chạy benchmark hay tạo tải.
- Không dùng quyền quản trị hệ thống để cài gói hoặc chiếm cổng.

Tạo thư mục trống `asgi-local-lab`, chuyển vào đó rồi tạo môi trường ảo. Trên Linux/macOS với Python 3.12 đã được cài:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python --version
python -m pip install "uvicorn[standard]==0.58.0" "hypercorn==0.18.0" "daphne==4.2.3"
python -m pip check
```

Trên Windows PowerShell, hai bước tạo/kích hoạt tương ứng là:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Nếu chính sách của máy không cho kích hoạt script, không tự hạ chính sách bảo mật. Có thể gọi trực tiếp `.venv\Scripts\python.exe` và các executable trong `.venv\Scripts\` thay cho tên lệnh ngắn.

Extra `standard` của Uvicorn bổ sung các phụ thuộc tùy chọn như trình theo dõi thay đổi tệp và thư viện WebSocket; một số phụ thuộc được chọn theo hệ điều hành. Nó không đồng nghĩa với việc mọi tính năng thử nghiệm đều đã được bật. [Phụ thuộc tùy chọn Uvicorn](https://uvicorn.dev/installation/#optional-dependencies).

Xác nhận đúng môi trường trước khi phân tích lỗi máy chủ:

```bash
python -m pip show uvicorn hypercorn daphne
uvicorn --help
hypercorn --help
daphne --help
```

Ghim ba gói trực tiếp chưa khóa toàn bộ phụ thuộc gián tiếp. Với dự án phát hành, lưu Python/OS, khóa cả tập phụ thuộc bằng quy trình của dự án và tái tạo trong môi trường sạch. Không nâng gói tùy tiện giữa lúc so sánh ba máy chủ. Kiểm tra bản vá và tương thích trước khi dùng bất kỳ mốc ví dụ nào cho sản phẩm thực tế.

## 4. Ví dụ hoàn chỉnh: một ứng dụng ASGI cho ba máy chủ

**Kịch bản:** Nhóm cần so sánh ba cách khởi chạy mà không đổi mã ứng dụng. Đầu vào là CPython 3.12, môi trường ảo ở mục 3 và bốn yêu cầu `GET /healthz`, `HEAD /healthz`, `GET /missing`, `POST /healthz`. Không có DB, API ngoài hoặc tài nguyên bắt buộc lúc startup.

**Sản phẩm:** Tệp `main.py` tự chứa dưới đây, các lệnh thay thế nhau ở mục 5–7 và bảng nghiệm thu ở mục 8. Quy trình đầu-cuối là tạo môi trường → lưu tệp → chạy một máy chủ → đối chiếu bốn yêu cầu → dừng đúng tiến trình → chuyển máy chủ. Tổng cộng chỉ 12 yêu cầu HTTP cho ba lượt; kết quả từ mã được ghi là kỳ vọng cho tới khi người học tự quan sát. Ví dụ cố ý không dùng framework để làm rõ ranh giới máy chủ/ứng dụng.

```python
import logging

logger = logging.getLogger("asgi_local_lab")


async def app(scope, receive, send):
    scope_type = scope["type"]

    if scope_type == "lifespan":
        while True:
            event = await receive()
            if event["type"] == "lifespan.startup":
                # Khong mo DB, goi API hay tao tac vu ben ngoai.
                logger.info("lab startup")
                await send({"type": "lifespan.startup.complete"})
            elif event["type"] == "lifespan.shutdown":
                logger.info("lab shutdown")
                await send({"type": "lifespan.shutdown.complete"})
                return

    elif scope_type == "http":
        extra_headers = []
        if scope["path"] != "/healthz":
            status, body = 404, b"not found\n"
        elif scope["method"] not in {"GET", "HEAD"}:
            status, body = 405, b"method not allowed\n"
            extra_headers.append((b"allow", b"GET, HEAD"))
        else:
            status, body = 200, b"ok\n"

        headers = [
            (b"content-type", b"text/plain; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
        ]
        headers.extend(extra_headers)
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": headers,
        })
        await send({
            "type": "http.response.body",
            "body": b"" if scope["method"] == "HEAD" else body,
            "more_body": False,
        })

    elif scope_type == "websocket":
        # Lab nay khong cong bo endpoint WebSocket.
        event = await receive()
        if event["type"] == "websocket.connect":
            await send({"type": "websocket.close", "code": 1008})

    else:
        raise RuntimeError(f"Unsupported scope type: {scope_type}")
```

**Phân tích thiết kế:**

1. Tên đối tượng là `app`, tên module là `main`, nên điểm vào là **`main:app`**. Không viết `main.py:app`, không đưa URL vào vị trí này.
2. HTTP gửi sự kiện bắt đầu phản hồi trước sự kiện body. Header và body trong ASGI dùng `bytes`; đường dẫn và phương thức trong `scope` là chuỗi.
3. `HEAD` giữ độ dài biểu diễn như `GET` nhưng không gửi body. Với `/healthz`, `Content-Length` là `3`, còn body của `HEAD` rỗng.
4. Không đọc request body vì route này chỉ cung cấp một kiểm tra trạng thái nhỏ, không xử lý upload hay JSON đầu vào. Khi mở rộng API nhận body, phải bổ sung đọc sự kiện có giới hạn và xử lý ngắt kết nối; không ghép body vô hạn vào bộ nhớ.
5. Một máy chủ hỗ trợ WebSocket không tự tạo route WebSocket cho ứng dụng. Ví dụ từ chối bắt tay thay vì mở một dịch vụ echo không cần thiết. Đóng trước `websocket.accept` được ánh xạ thành phản hồi từ chối bắt tay, không phải phiên WebSocket đã mở thành công.

Định dạng sự kiện HTTP, `HEAD` và quy tắc từ chối WebSocket được mô tả trong [đặc tả HTTP/WebSocket của ASGI](https://asgi.readthedocs.io/en/stable/specs/www.html). Mã trên là ví dụ học tập tự chứa, không phải khung API đầy đủ.

`/healthz` ở đây chỉ chứng minh tiến trình trả lời được HTTP. Nó **không chứng minh** cơ sở dữ liệu sẵn sàng, hàng đợi hoạt động hay ứng dụng có thể xử lý nghiệp vụ. Trong sản phẩm, cần phân biệt kiểm tra sống của tiến trình với kiểm tra sẵn sàng nhận lưu lượng.

### Tại sao có nhánh lifespan?

Lifespan diễn tả khởi tạo và giải phóng tài nguyên gắn với event loop. Ứng dụng xác nhận bằng `lifespan.startup.complete` và `lifespan.shutdown.complete`; lỗi khởi tạo bắt buộc phải được báo rõ bằng cơ chế thất bại thích hợp, không được che lỗi rồi báo sẵn sàng. [Đặc tả lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html).

Uvicorn và Hypercorn hỗ trợ lifespan. **Không dựa vào nhánh này để khởi tạo bắt buộc khi chạy cùng ví dụ bằng Daphne 4.2.3**, vốn chưa triển khai giao thức lifespan. Điểm khác biệt này không làm kiểm tra HTTP bên trên sai vì ví dụ không có tài nguyên bắt buộc cần startup. Một ứng dụng thật phụ thuộc vào startup phải chọn máy chủ hỗ trợ hoặc có thiết kế vòng đời khác được xác minh, không chỉ đổi tên executable. Xem [lifespan Uvicorn](https://uvicorn.dev/concepts/lifespan/), [cấu hình thời hạn lifespan Hypercorn](https://hypercorn.readthedocs.io/en/latest/how_to_guides/configuring.html) và [theo dõi hỗ trợ lifespan của Daphne](https://github.com/django/daphne/issues/264), đối chiếu [mã máy chủ bản 4.2.3](https://github.com/django/daphne/blob/4.2.3/daphne/server.py).

Vòng lặp lifespan chờ sự kiện trong suốt đời tiến trình, không phải vòng lặp tạo yêu cầu mạng. Khi nhận shutdown, ứng dụng trả về. Không thêm vòng lặp tác vụ nền không có cơ chế hủy vào ví dụ này.

## 5. Chạy bằng Uvicorn

Từ thư mục chứa `main.py`, trong môi trường ảo vừa tạo:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --workers 1
```

Đây là một tiến trình phục vụ HTTP/1.1 trên loopback. `--lifespan on` yêu cầu xử lý lifespan thay vì để chế độ tự nhận diện bỏ qua ứng dụng không hỗ trợ. `--no-proxy-headers` phù hợp bài kiểm tra trực tiếp không có proxy.

Trong lúc phát triển cục bộ, thay lệnh trên bằng:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --reload
```

`--reload` theo dõi mã và khởi động lại tiến trình phục vụ khi tệp đổi. Hệ quả là trạng thái trong RAM và tài nguyên của tiến trình cũ không được giữ nguyên. Không coi reload là cập nhật nóng không mất kết nối.

Các cờ, dạng import và giới hạn kết hợp được mô tả tại [Uvicorn Settings](https://uvicorn.dev/settings/). Đặc biệt, **không kết hợp `--reload` và `--workers`**. Reload phục vụ vòng lặp sửa mã; worker phục vụ mô hình nhiều tiến trình. [Uvicorn Deployment](https://uvicorn.dev/deployment/).

### Đối tượng sẵn có và application factory

`main:app` là đối tượng được import. Nếu dự án dùng hàm không tham số để tạo ứng dụng, đó là factory. Ví dụ có thể thêm hàm sau vào chính `main.py`:

```python
def create_app():
    return app
```

Sau đó điểm vào Uvicorn tương ứng là:

```bash
uvicorn main:create_app --factory --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --workers 1
```

Factory trả về callable; nó không phải handler nhận ba đối số ASGI. Không thêm `--factory` vào mọi lệnh theo thói quen và không giả định Hypercorn/Daphne có cùng cờ. Factory cũng không thay thế startup bất đồng bộ: không mở pool DB gắn với một event loop tùy ý ngay trong lúc import.

## 6. Chạy bằng Hypercorn

Dừng Uvicorn bằng `Ctrl+C`, đợi tiến trình thoát, rồi dùng cùng tệp và cùng cổng:

```bash
hypercorn main:app --bind 127.0.0.1:8000 --worker-class asyncio --workers 1 --access-logfile - --error-logfile -
```

Ở đây địa chỉ và cổng nằm chung trong `--bind`, khác với hai cờ `--host` và `--port` của Uvicorn. Các dấu `-` gửi access log ra stdout và error log ra stderr. Dạng điểm vào cũng là module và thuộc tính, được giải thích trong [Hypercorn Usage](https://hypercorn.readthedocs.io/en/latest/tutorials/usage.html).

Để phát triển cục bộ, có thể dùng `--reload` với một worker. Không mang chế độ này vào cấu hình triển khai. Các tùy chọn cấu hình không phải là một API chung giữa ba máy chủ.

### Đưa cấu hình vào TOML

Ví dụ tệp **`hypercorn-local.toml`** trong thư mục thực hành:

```toml
bind = ["127.0.0.1:8000"]
worker_class = "asyncio"
workers = 1
use_reloader = false
accesslog = "-"
errorlog = "-"
loglevel = "INFO"
backlog = 64
keep_alive_timeout = 5
read_timeout = 10
graceful_timeout = 10
startup_timeout = 5
shutdown_timeout = 5
websocket_max_message_size = 1024
```

Lệnh thay thế:

```bash
hypercorn --config hypercorn-local.toml main:app
```

Tên thuộc tính TOML có thể khác cờ CLI: chẳng hạn `use_reloader` tương ứng `--reload`, `accesslog` tương ứng `--access-logfile`. Đơn vị thời hạn bên trên là giây; kích thước thông điệp WebSocket là byte. Đây là các giá trị phòng thực hành được chọn rõ ràng, không phải mặc định của mọi bản hay cấu hình khuyến nghị chung cho sản phẩm. Xem [Hypercorn Configuring](https://hypercorn.readthedocs.io/en/latest/how_to_guides/configuring.html) và [định nghĩa cấu hình bản 0.18.0](https://github.com/pgjones/hypercorn/blob/0.18.0/src/hypercorn/config.py).

Không đổi thành worker Trio chỉ để so sánh tốc độ. Nếu ứng dụng hoặc driver dùng primitive của asyncio, phải xác minh tương thích trước. `uvloop` cũng không có trên mọi hệ điều hành. Lựa chọn event loop là một quyết định của cả tập phụ thuộc, không chỉ riêng máy chủ.

## 7. Chạy bằng Daphne

Dừng Hypercorn, sau đó chạy:

```bash
daphne -b 127.0.0.1 -p 8000 --access-log - main:app
```

Daphne dùng `-b` cho địa chỉ và `-p` cho cổng. Tên `app` không bắt buộc; với dự án Django đã có đúng điểm vào, đối số thường có dạng `myproject.asgi:application`. Daphne không chỉ chạy được Django, miễn đối tượng đáp ứng giao diện ASGI mà máy chủ hỗ trợ. [Hướng dẫn chạy Daphne](https://github.com/django/daphne#running).

Không sao chép `--reload`, `--workers` hay `--factory` của Uvicorn vào lệnh Daphne. Với bài thực hành, sửa mã rồi dừng/chạy lại thủ công. Với vận hành lâu dài, tài liệu Channels khuyên đặt Daphne dưới bộ quản lý tiến trình hoặc hệ điều phối, thay vì dựa vào terminal của người dùng. Mở rộng nhiều tiến trình cần thiết kế socket/cổng và định tuyến phù hợp, không phải khởi chạy nhiều bản độc lập cùng chiếm một cổng. [Triển khai Channels](https://channels.readthedocs.io/en/stable/deploying.html).

Nếu cần xem các giới hạn thời gian của bản đang cài, đọc `daphne --help` và đối chiếu đúng bản. Chẳng hạn `--application-close-timeout` là thời gian ứng dụng được phép thoát sau khi client ngắt kết nối; nó **không phải** hạn mức chung cho mọi HTTP request. [CLI Daphne 4.2.3](https://github.com/django/daphne/blob/4.2.3/daphne/cli.py).

## 8. Kiểm tra cục bộ với số yêu cầu hữu hạn

Mở terminal thứ hai. Chỉ kiểm tra sau khi terminal máy chủ không báo lỗi import, lỗi bind hoặc lỗi startup. Trên Windows, dùng `curl.exe` nếu `curl` đang là bí danh PowerShell.

```bash
curl --noproxy '*' --http1.1 --connect-timeout 2 --max-time 5 -i http://127.0.0.1:8000/healthz
curl --noproxy '*' --http1.1 --connect-timeout 2 --max-time 5 -I http://127.0.0.1:8000/healthz
curl --noproxy '*' --http1.1 --connect-timeout 2 --max-time 5 -i http://127.0.0.1:8000/missing
curl --noproxy '*' --http1.1 --connect-timeout 2 --max-time 5 -i -X POST http://127.0.0.1:8000/healthz
```

Kết quả **kỳ vọng từ mã nguồn**, không phải log đã đo:

| Yêu cầu | Mã trạng thái | Nội dung cần đối chiếu |
|---|---|---|
| `GET /healthz` | `200` | Body `ok` kèm ký tự xuống dòng; `Content-Length: 3` |
| `HEAD /healthz` | `200` | Có header độ dài như GET, không có body |
| `GET /missing` | `404` | Body `not found` kèm xuống dòng |
| `POST /healthz` | `405` | Có `Allow: GET, HEAD` |

Header `Server`, `Date`, thứ tự header và cách trình bày access log có thể khác nhau. Không lấy sự giống nhau từng byte của toàn bộ header làm tiêu chí tương thích. Kiểm tra hợp đồng nghiệp vụ và các header do ứng dụng quyết định.

Lặp lại đúng bốn yêu cầu này cho từng máy chủ, không chạy đồng thời ba máy chủ trên cổng 8000. Ghi lại executable, phiên bản gói, lệnh, mã trạng thái và kết quả dừng. Trước khi chuyển máy chủ, nhấn `Ctrl+C` ở terminal đang sở hữu tiến trình và đợi trả về dấu nhắc. Không dùng lệnh dừng hàng loạt mọi tiến trình Python.

Một phản hồi HTTP thành công không kiểm thử được WebSocket, TLS hay HTTP/2. `curl` ở đây cố ý dùng HTTP/1.1. Nếu ứng dụng thật cần WebSocket, phải bổ sung bài kiểm tra handshake, xác thực, origin, gửi/nhận có kích thước giới hạn và đóng kết nối. Với ví dụ hiện tại, **không kỳ vọng** kết nối WebSocket thành công vì ứng dụng chủ động từ chối.

## 9. Từ phát triển sang tiến trình triển khai

Một cấu hình không reload để khảo sát **ngay trên máy của mình** có thể là:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --workers 2 --limit-concurrency 32 --backlog 64 --timeout-keep-alive 5 --timeout-graceful-shutdown 10
```

Đây không phải hướng dẫn công bố ứng dụng lên Internet. Các giới hạn là điểm khởi đầu minh họa để giải thích vận hành:

- Worker là các tiến trình riêng, không chia sẻ biến Python trong RAM.
- `--limit-concurrency` giới hạn mức đồng thời mà worker chấp nhận theo cơ chế của Uvicorn; khi vượt giới hạn, máy chủ có thể trả `503`. Nó không phải bộ giới hạn tốc độ theo tài khoản người dùng.
- Backlog là hàng chờ kết nối ở tầng socket, không phải hàng đợi công việc nghiệp vụ.
- Keep-alive là thời gian giữ kết nối HTTP nhàn rỗi, không phải thời gian tối đa để xử lý một tác vụ.
- Graceful-shutdown timeout giới hạn thời gian chờ khi dừng, không phải hạn mức chung cho từng request đang chạy bình thường.

Ý nghĩa các cờ được đối chiếu với [CLI Uvicorn 0.58.0](https://github.com/Kludex/uvicorn/blob/0.58.0/uvicorn/main.py). Không chuyển số liệu này sang Hypercorn/Daphne chỉ dựa vào tên gần giống nhau.

### Worker, pool và tác vụ nền

Nếu mỗi worker tạo pool tối đa 5 kết nối DB thì hai worker có thể cần tới 10 kết nối chỉ cho dịch vụ đó. Nếu đang rolling deploy và giữ cả hai bộ cũ/mới, ngân sách tức thời có thể lên 20, chưa tính dịch vụ khác. Đây là phép tính dung lượng, không có kết nối DB nào được tạo trong bài.

Lifespan chạy riêng ở mỗi instance/worker hỗ trợ nó, không phải một lần cho toàn bộ cụm. Không đặt tác vụ “chạy đúng một lần”, migration toàn cụm hoặc lịch gửi thông báo vào startup của mọi worker. Cần cơ chế điều phối riêng. [Vòng đời mỗi worker trong Uvicorn](https://uvicorn.dev/concepts/lifespan/).

Bất đồng bộ giúp chồng lấp thời gian chờ I/O khi thư viện thực sự nhường quyền điều khiển. Đưa `time.sleep`, truy vấn DB đồng bộ hoặc phép tính CPU dài vào `async def` không làm chúng tự nhường event loop. Với ứng dụng thật, chọn driver phù hợp, giới hạn thời gian chờ I/O, đưa phần đồng bộ sang cơ chế thích hợp của framework và đưa công việc dài cần độ bền sang hàng đợi tác vụ. Tăng worker không sửa được mọi điểm nghẽn.

### Khởi chạy từ Python khi cần nhúng

Thông thường CLI dễ vận hành hơn. Nếu cần một chương trình khởi chạy riêng, Uvicorn có thể dùng import string:

```python
# run_uvicorn.py, nam cung thu muc main.py
import uvicorn


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        loop="asyncio",
        http="h11",
        lifespan="on",
        proxy_headers=False,
        workers=1,
    )
```

Giữ guard `if __name__ == "__main__"` để tránh khởi chạy ngoài ý muốn khi import; guard đặc biệt quan trọng khi dùng reload hoặc nhiều worker. [Chạy Uvicorn từ Python](https://uvicorn.dev/deployment/#running-programmatically).

Hypercorn có API `serve(app, config)` cho asyncio hoặc Trio. Khi dùng `serve`, cấu hình số worker và worker class **không có tác dụng** như CLI vì chương trình gọi đang tự quản lý event loop. Không bọc `asyncio.run()` bên trong một event loop đã chạy, chẳng hạn một số môi trường notebook. Không cần dùng API nhúng để hoàn thành bài thực hành. [Hypercorn API Usage](https://hypercorn.readthedocs.io/en/latest/how_to_guides/api_usage.html).

## 10. Ranh giới proxy và an toàn triển khai

Tất cả ví dụ bind `127.0.0.1`, chỉ để truy cập trên cùng máy. Bind địa chỉ mọi giao diện làm phạm vi truy cập thay đổi; không thay địa chỉ chỉ để “sửa connection refused”. Trong container, loopback thuộc không gian mạng của container, không phải tự động là loopback máy chủ. Cần hiểu rõ mạng và cơ chế xuất cổng trước khi triển khai; bài này không mở rộng sang thao tác đó.

Khi có reverse proxy được quản trị:

1. Giới hạn đường tới cổng backend để client không đi vòng qua proxy.
2. Proxy phải loại bỏ hoặc ghi đè header chuyển tiếp do client đưa vào.
3. Chỉ tin thông tin chuyển tiếp từ proxy được chỉ định, không tin mọi nguồn.
4. Kiểm tra scheme, địa chỉ client và đường dẫn gốc sau proxy bằng dữ liệu không nhạy cảm.
5. Kiểm tra riêng WebSocket upgrade, timeout kết nối dài và TLS nếu sản phẩm dùng các tính năng đó.

Đây là điều kiện thiết kế, không phải cấu hình proxy đã hoàn tất. Với Uvicorn, cần xem đồng thời `--proxy-headers` và danh sách địa chỉ được tin cậy, thay vì dùng wildcard để làm cảnh báo biến mất. [Proxy và forwarded headers của Uvicorn](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers). Các máy chủ khác có cách cấu hình khác, không dùng chung bộ cờ.

`root_path` mô tả tiền tố triển khai mà ứng dụng cần biết khi nằm sau cơ chế mount/proxy; nó không tự tạo route mới, xác thực hay bộ lọc truy cập. Không tùy ý bật chế độ debug để sửa URL. Với bản phát hành cần thêm tài khoản chạy không đặc quyền, bí mật qua cấu hình an toàn, tắt debug/reload, giới hạn body và thời gian, log không chứa token hoặc dữ liệu riêng tư, giám sát lỗi và quy trình rollback.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Không tìm thấy lệnh máy chủ | Gói chưa cài trong môi trường đang dùng hoặc sai PATH; CLI không khởi động | Đối chiếu `python -m pip show`, kích hoạt đúng môi trường hoặc gọi executable trong `.venv` |
| Không import được `main` | Đứng sai thư mục hoặc sai tên module; máy chủ chưa gọi được ứng dụng | Chuyển tới thư mục chứa module; `demo/api.py` → `demo.api:application` nếu đó là thuộc tính thật |
| Không có thuộc tính `app` | Module đã import nhưng tên đối tượng khác; khởi động thất bại | Mở mã của mình và lấy đúng tên; `app` → `application` chỉ khi đối tượng thực sự tên như vậy |
| Lỗi số đối số callable | Truyền WSGI hoặc factory như một callable ASGI; hợp đồng gọi không khớp | Chọn điểm vào ASGI; factory không tham số với Uvicorn dùng `--factory`, không áp cờ đó cho mọi máy chủ |
| Address already in use | Máy chủ trước vẫn giữ cổng; tiến trình mới không bind được | Dừng đúng tiến trình do mình khởi chạy; hoặc chọn cổng trống rồi sửa đồng bộ URL kiểm tra |
| Connection refused | Máy chủ đã thoát, startup lỗi hoặc gọi nhầm cổng; chưa có bên nhận kết nối | Đọc terminal khởi động và đối chiếu địa chỉ/cổng; giữ loopback, không mở bind toàn mạng để thử |
| Startup thất bại hoặc không chạy | Khởi tạo lỗi hoặc máy chủ không hỗ trợ lifespan; tài nguyên bắt buộc chưa sẵn sàng | Sửa nguyên nhân; chọn hỗ trợ vòng đời phù hợp, không tắt lifespan để che lỗi DB |
| HTTP 404 ở `/` | Ví dụ chỉ định nghĩa `/healthz`; gọi sai route chứ không phải máy chủ hỏng | Đổi yêu cầu sang `/healthz`; giữ kiểm tra `/missing` để xác nhận nhánh 404 có chủ đích |
| HTTP chạy, WebSocket thất bại | Máy chủ hỗ trợ giao thức nhưng ứng dụng không accept; ví dụ chủ động từ chối handshake | Đối chiếu nhánh `websocket`; giữ kết quả từ chối cho lab, chỉ thêm route khi có yêu cầu sản phẩm |
| RAM tăng khi thêm worker | Bộ nhớ và pool được nhân theo tiến trình; có thể vượt ngân sách | Tính tổng theo số worker và cả bộ cũ/mới trước khi tăng, không xem RAM là vùng chia sẻ |
| Reload không thấy đổi mã | Sửa sai tệp/thư mục hoặc thiếu bộ theo dõi; tiến trình vẫn chạy mã cũ | Đối chiếu log, đường dẫn import và dependency theo dõi; không dùng reload trong sản phẩm |
| Dừng lâu | Request, WebSocket hoặc tác vụ chưa thoát; tiến trình chờ tài nguyên | Thiết kế hủy/đóng tài nguyên và thời hạn shutdown; không nhầm với timeout cho từng request |

Thứ tự xử lý hữu ích là **môi trường → import → socket → vòng đời → phản hồi → tài nguyên**. Nếu chưa import được ứng dụng thì tối ưu event loop chưa giải quyết vấn đề.

## Bài thực hành

Chỉ dùng phòng thực hành cục bộ đã mô tả, không gửi yêu cầu tới dịch vụ ngoài phạm vi của mình. Các bài 1, 3, 4 và 5 giải trên giấy; bài 2 chỉ có số yêu cầu hữu hạn, không tạo tải.

1. **Điểm vào cơ bản.** Dự án có tệp `demo/api.py` chứa callable ASGI có hỗ trợ lifespan tên `application`; thư mục cha của `demo` là thư mục chạy. Viết import string và một lệnh Uvicorn không reload tại `127.0.0.1:8000`. Nếu đối tượng thực ra là WSGI, nêu vì sao chỉ đổi executable chưa đủ.
2. **Đối chiếu và trường hợp biên.** Với `main.py` ở mục 4, viết một lệnh không reload cho mỗi máy chủ, cùng bind `127.0.0.1:8000`. Tạo bảng gồm máy chủ, yêu cầu, mã kỳ vọng, header/body cần kiểm tra, kết quả quan sát. Mỗi lượt dùng đúng bốn yêu cầu ở mục 8 rồi dừng máy chủ. Nếu cổng đang bị lượt trước giữ, ghi cách xử lý an toàn trước khi tiếp tục; chưa chạy thì ghi rõ “chưa quan sát”.
3. **Sửa cấu hình xung đột.** Đầu vào là lệnh `uvicorn main:app --host 127.0.0.1 --port 8000 --reload --workers 4`. Viết hai lệnh thay thế: một cho phát triển tự nạp mã, một không reload cho bốn worker cục bộ; giữ HTTP/1.1 và không tin proxy header. Giải thích trạng thái RAM khi mã được nạp lại.
4. **Ngân sách tài nguyên.** Một dịch vụ có 3 worker, mỗi worker một pool tối đa 4 kết nối DB; rolling deploy cho phép đủ bộ cũ và bộ mới cùng tồn tại. Tính trần kết nối trong hai tình huống, rồi đối chiếu ngân sách 20 kết nối dành riêng cho dịch vụ. Đề xuất một giới hạn số worker mỗi bộ để hai bộ đầy đủ vẫn nằm trong ngân sách. Không mở kết nối thật.
5. **Quyết định thay máy chủ.** Ứng dụng khởi tạo pool DB bắt buộc trong lifespan startup. Nhóm muốn đổi từ Uvicorn sang Daphne 4.2.3 vì mẫu `/healthz` không có DB vẫn trả 200. Viết quyết định chấp thuận hay chưa, lý do và ba điều kiện nghiệm thu về startup, readiness và shutdown. Chỉ thiết kế tiêu chí, không tạo DB hay triển khai dịch vụ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Điểm vào là `demo.api:application`, không phải `demo/api.py:application`. Lệnh hợp lệ cho callable ASGI hỗ trợ lifespan là:

   `uvicorn demo.api:application --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --workers 1`

   `--lifespan on` phù hợp vì dữ kiện xác nhận ứng dụng hỗ trợ lifespan. Nếu là WSGI, hợp đồng hai đối số khác ASGI ba đối số; đổi executable không tự chuyển mã thành bất đồng bộ.
2. Ba lệnh không reload là:

   - `uvicorn main:app --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --workers 1`
   - `hypercorn main:app --bind 127.0.0.1:8000 --worker-class asyncio --workers 1 --access-logfile - --error-logfile -`
   - `daphne -b 127.0.0.1 -p 8000 --access-log - main:app`

   Mỗi máy chủ có bốn dòng bảng: GET healthz → 200, body `ok\n`, độ dài 3; HEAD healthz → 200, độ dài 3 và không body; GET missing → 404; POST healthz → 405, `Allow: GET, HEAD`. Bảng đủ 12 dòng, phân biệt kỳ vọng và quan sát. Dừng đúng terminal giữ lượt trước, đợi dấu nhắc rồi mới chạy lượt sau; không dừng mọi tiến trình Python. Cách này tách lỗi chiếm cổng khỏi tính đúng của phản hồi.
3. Tách thành hai lệnh, chỉ chạy một lệnh mỗi lần:

   - Phát triển: `uvicorn main:app --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --reload`
   - Bốn worker cục bộ: `uvicorn main:app --host 127.0.0.1 --port 8000 --loop asyncio --http h11 --lifespan on --no-proxy-headers --workers 4`

   Reload tạo lại tiến trình phục vụ nên trạng thái RAM cũ không được giữ. Bốn worker cũng có bốn vùng RAM riêng; số 4 là dữ kiện bài tập, không phải khuyến nghị chung.
4. Một bộ có trần `3 × 4 = 12`; hai bộ có trần `2 × 3 × 4 = 24`, vượt ngân sách 20 là 4 kết nối. Với pool vẫn là 4, mỗi bộ tối đa 2 worker để `2 × 2 × 4 = 16 ≤ 20`; 3 worker mỗi bộ không đạt. Đây là trần dung lượng, không phải số kết nối chắc chắn đang mở; cần kiểm tra thêm hiệu năng khi giảm worker.
5. Chưa chấp thuận đổi trực tiếp vì Daphne 4.2.3 không triển khai lifespan, còn mẫu 200 không phụ thuộc pool. Ba tiêu chí: (a) chỉ báo startup thành công khi tạo pool xong, lỗi bắt buộc phải ngăn phục vụ; (b) readiness phản ánh tài nguyên cần thiết, không chỉ HTTP liveness; (c) shutdown đóng pool trong thời hạn và không nhận thêm công việc khi đang thoát. Chọn máy chủ hỗ trợ vòng đời hoặc thiết kế cơ chế khác được kiểm chứng đủ ba tiêu chí trước khi đổi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một hàm `async def` đơn lẻ chưa tự phục vụ được HTTP trên một cổng?
2. Phản hồi 200 của mẫu `/healthz` chứng minh điều gì, và vì sao chưa chứng minh readiness có DB hay WebSocket hoạt động?
3. Tại sao `HEAD /healthz` có `Content-Length: 3` dù body gửi đi rỗng?
4. Keep-alive timeout, graceful-shutdown timeout và `--application-close-timeout` của Daphne có phải ba cách đặt cùng một hạn mức request không?
5. Điều gì xảy ra nếu đặt `time.sleep` hoặc phép tính CPU dài trong `async def`? Tăng worker có biến phần đó thành I/O bất đồng bộ không?
6. Trình duyệt báo HTTP/2 khi đi qua proxy có đủ để kết luận backend ASGI cũng nhận HTTP/2 không? Cần kiểm tra gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hàm không tự mở socket hoặc phân tích HTTP. Máy chủ nhận giao thức mạng rồi gọi ứng dụng theo hợp đồng ASGI; từ khóa `async` chỉ mô tả cách thực thi callable.
2. Nó chứng minh tiến trình nhận và trả lời được yêu cầu HTTP đó. Mẫu không dùng DB và chủ động từ chối WebSocket, nên cần tiêu chí kiểm chứng riêng cho phụ thuộc và các giao thức khác.
3. HEAD mang metadata của biểu diễn GET tương ứng; `ok\n` dài 3 byte nhưng không có body trong phản hồi HEAD. Độ dài biểu diễn không đồng nghĩa số byte body thực gửi cho mọi phương thức.
4. Không. Keep-alive chờ kết nối HTTP nhàn rỗi; graceful shutdown chờ công việc khi máy chủ dừng; application-close timeout cho ứng dụng thoát sau client disconnect. Chúng không thay thế hạn mức xử lý một request bình thường.
5. Mã không nhường quyền làm chặn event loop trong worker đó, gây chậm các yêu cầu khác. Thêm worker thêm tiến trình và tiêu tốn tài nguyên, không thay được driver I/O phù hợp hoặc cơ chế đưa việc đồng bộ/CPU dài ra khỏi event loop.
6. Không. Chặng client–proxy có thể là HTTP/2 còn chặng proxy–backend là HTTP/1.1. Đối chiếu cấu hình, log và `scope["http_version"]` của chặng backend trong môi trường kiểm thử được phép, không suy từ giao thức trình duyệt thấy.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi Python, OS và phiên bản ba gói; kiểm tra môi trường ảo và xung đột phụ thuộc.
- [ ] Đối chiếu import string với tên tệp, thuộc tính thật và hợp đồng ASGI hoặc factory tương ứng.
- [ ] Có cấu hình riêng cho ba máy chủ, chỉ bind loopback trong lab và không trộn các bộ cờ.
- [ ] Không kết hợp reload và nhiều worker; bản phát hành tắt debug và reload.
- [ ] Đối chiếu đủ GET 200, HEAD không body/độ dài 3, đường dẫn 404 và phương thức 405 có Allow.
- [ ] Ghi kỳ vọng riêng với kết quả quan sát; không coi HTTP/1.1 thành công là bằng chứng WebSocket hay HTTP/2.
- [ ] Xác minh máy chủ hỗ trợ vòng đời cần dùng; startup lỗi không bị che bằng trạng thái sẵn sàng giả.
- [ ] Tính pool và RAM theo worker, kể cả bộ cũ/mới cùng tồn tại; đặt giới hạn trong ngân sách.
- [ ] Phân biệt timeout nhàn rỗi, shutdown và xử lý request; có kế hoạch hủy và đóng tài nguyên.
- [ ] Nếu có proxy, kiểm soát nguồn header được tin, đường tới backend và kiểm tra từng chặng giao thức.
- [ ] Log không chứa bí mật/dữ liệu riêng tư; có cách theo dõi lỗi và rollback trước khi phát hành thật.
- [ ] Dừng đúng các tiến trình do mình khởi chạy và đóng môi trường lab sau khi đối chiếu.

## Kết luận

Chạy ASGI đúng không chỉ là ghi nhớ một lệnh. Cần nối đúng môi trường Python, module import được, callable đúng giao diện, địa chỉ bind phù hợp và vòng đời có kiểm chứng. Uvicorn, Hypercorn và Daphne cùng đưa ứng dụng ASGI ra mạng, nhưng khác nhau ở cấu hình, quản lý tiến trình và các tính năng cụ thể. Hãy xác nhận hợp đồng ứng dụng bằng một kiểm tra cục bộ nhỏ trước, rồi mới quyết định cách quản lý pool, proxy và phát hành dịch vụ thật.

## Tài liệu tham khảo

- [ASGI 3 — Đặc tả chính](https://asgi.readthedocs.io/en/stable/specs/main.html): Tra hợp đồng callable, scope và sự kiện giữa máy chủ với ứng dụng.
- [ASGI — HTTP và WebSocket](https://asgi.readthedocs.io/en/stable/specs/www.html): Tra kiểu dữ liệu header/body, phản hồi HEAD và từ chối bắt tay WebSocket.
- [ASGI — Lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html): Tra startup, shutdown và thông báo lỗi vòng đời.
- [Uvicorn Settings](https://uvicorn.dev/settings/): Tra import string, factory, bind, reload, worker và giới hạn; luôn đối chiếu phiên bản đang cài.
- [Hypercorn Configuring](https://hypercorn.readthedocs.io/en/latest/how_to_guides/configuring.html): Tra cách nạp TOML và ánh xạ thuộc tính với cờ CLI; mã bản 0.18.0 được dẫn tại mục 6 để kiểm tra mốc ví dụ.
- [Daphne — Kho chính thức](https://github.com/django/daphne): Tra cách chạy HTTP/WebSocket; mã CLI và server của tag 4.2.3 được dẫn tại mục 4 và 7 để xác minh giới hạn vòng đời và tùy chọn.
