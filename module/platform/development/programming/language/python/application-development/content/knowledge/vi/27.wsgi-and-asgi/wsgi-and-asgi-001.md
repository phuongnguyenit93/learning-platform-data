# Vai trò của giao thức ứng dụng giữa framework và máy chủ

> **Trọng tâm bài học:** WSGI và ASGI quy định cách máy chủ Python gọi ứng dụng/framework và nhận phản hồi, không thay thế HTTP trên mạng. **Nguyên tắc cốt lõi:** phải ghép đúng loại callable với máy chủ và giữ đúng kiểu dữ liệu, thứ tự trao đổi cùng vòng đời tài nguyên của giao diện đã chọn.

## Mục tiêu học tập

- Phân biệt trách nhiệm của reverse proxy, application server, framework và mã nghiệp vụ.
- Xác định một đối tượng ứng dụng là WSGI hay ASGI qua hợp đồng callable.
- Mô tả dữ liệu đi vào và đi ra khỏi ứng dụng, kể cả khi không dùng framework.
- Giải thích vì sao thêm `async def` chưa đủ để ứng dụng chạy đồng thời hiệu quả.
- Kiểm chứng hợp đồng ứng dụng bằng dữ liệu giả lập, không cần mở cổng mạng.
- Diễn giải cấu hình `module:app`, worker và timeout ở đúng lớp khi phát hành ứng dụng.

## 1. Bài toán: framework không phải là máy chủ mạng

Một ứng dụng Python cung cấp API có thể được viết bằng framework để định tuyến, kiểm tra dữ liệu, gọi cơ sở dữ liệu và tạo phản hồi. Nhưng trước khi hàm xử lý của framework chạy, phải có thành phần nhận kết nối, đọc dữ liệu từ mạng và hiểu thông điệp HTTP. Sau khi hàm xử lý kết thúc, cũng phải có thành phần biến kết quả thành dữ liệu gửi về cho bên gọi.

**WSGI và ASGI định nghĩa ranh giới làm việc giữa máy chủ ứng dụng Python và ứng dụng/framework.** Nhờ ranh giới này, framework không cần tự cài đặt toàn bộ máy chủ HTTP; máy chủ cũng không cần biết quy tắc nghiệp vụ hoặc hệ thống định tuyến riêng của từng framework.

Kiến thức nên có: hàm và đối tượng callable trong Python, `bytes` và `str`, cấu trúc một yêu cầu HTTP, mã trạng thái HTTP và ý nghĩa cơ bản của `async`/`await`. Các ví dụ dưới đây dùng thư viện chuẩn, chỉ là fixture học tập hữu hạn, không gửi yêu cầu tới dịch vụ bên ngoài.

## 2. Ranh giới giữa các thành phần

### 2.1. Một yêu cầu đi qua những đâu?

```mermaid
flowchart TD
    C["Bên gọi API hoặc trình duyệt"] -->|"HTTP qua mạng"| P["Reverse proxy (nếu có)"]
    P -->|"HTTP hoặc kênh upstream phù hợp"| S["Máy chủ ứng dụng Python"]
    C -->|"HTTP trực tiếp khi không có proxy"| S
    S -->|"Lời gọi WSGI hoặc ASGI trong Python"| M["Middleware giao diện (nếu có)"]
    M --> F["Ứng dụng hoặc framework"]
    F --> H["Hàm xử lý và dịch vụ nghiệp vụ"]
    H --> D["Cơ sở dữ liệu, API hoặc hàng đợi"]
```

Đường phản hồi đi theo chiều ngược lại. Middleware có thể bọc ứng dụng trước khi framework nhìn thấy yêu cầu, hoặc nằm trong chính framework. Một ứng dụng cũng có thể không dùng framework: chỉ cần cung cấp callable đúng hợp đồng mà máy chủ hỗ trợ.

| Thành phần | Trách nhiệm điển hình | Không nên nhầm với |
|---|---|---|
| Reverse proxy | Kết thúc TLS, chuyển tiếp yêu cầu, giới hạn truy cập hoặc kích thước, cân bằng tải | Framework xử lý nghiệp vụ |
| Máy chủ ứng dụng | Nhận kết nối, xử lý giao thức mạng mà nó hỗ trợ, gọi ứng dụng qua WSGI/ASGI, gửi phản hồi | Bộ định tuyến nghiệp vụ |
| WSGI hoặc ASGI | Quy định cách máy chủ biểu diễn đầu vào và cách ứng dụng trả đầu ra | Một framework hoặc sản phẩm máy chủ cụ thể |
| Framework | Chuyển dữ liệu giao diện thành request/response thuận tiện, định tuyến, cung cấp middleware và xử lý lỗi | Thành phần mặc nhiên quản lý mọi worker và kết nối mạng |
| Mã nghiệp vụ | Thực hiện quy tắc miền, phối hợp cơ sở dữ liệu và dịch vụ khác | Nơi tự mở socket để trả từng phản hồi HTTP |

Không phải triển khai nào cũng có reverse proxy riêng. Một nền tảng lưu trữ có thể cung cấp lớp này thay bạn. Ngược lại, có reverse proxy không làm cho một WSGI callable tự hiểu ASGI.

### 2.2. WSGI/ASGI không phải giao thức truyền trên dây thay thế HTTP

Tên gọi “giao thức ứng dụng” ở đây chỉ hợp đồng giữa hai thành phần phần mềm. Trình duyệt không gửi một “gói WSGI” tới ứng dụng. Máy chủ nhận thông điệp HTTP, rồi chuyển nó thành lời gọi WSGI hoặc các sự kiện ASGI trong Python.

Có hai đường biên khác nhau:

1. **Đường biên mạng:** client nói HTTP hoặc thực hiện kết nối WebSocket với máy chủ.
2. **Đường biên Python:** máy chủ gọi callable ứng dụng theo WSGI hoặc ASGI.

Chính vì vậy, không thể suy từ phiên bản HTTP mà client dùng ra loại callable Python cần nạp. Khả năng HTTP/2, TLS và việc đặt reverse proxy phụ thuộc máy chủ cùng cấu hình triển khai, không chỉ phụ thuộc việc ứng dụng mang nhãn WSGI hay ASGI.

### 2.3. Giá trị của hợp đồng chung

Giả sử mỗi framework đưa ra một chữ ký hàm riêng cho máy chủ. Khi có ba framework và bốn máy chủ, hệ sinh thái sẽ phải duy trì nhiều cặp tích hợp riêng. Một giao diện chung giúp hai phía phát triển tương đối độc lập:

- Máy chủ biết cách nạp và gọi một loại ứng dụng.
- Framework biết cách xuất ứng dụng theo loại giao diện đó.
- Middleware có thể bọc ứng dụng mà không cần sửa bộ định tuyến.
- Kiểm thử có thể dựng đầu vào ở ranh giới này thay vì mở kết nối thật.

Tính thay thế này **có điều kiện**. Cần khớp loại giao diện, phiên bản giao thức, phần mở rộng, khả năng máy chủ và yêu cầu vận hành. Hai máy chủ cùng hỗ trợ ASGI không có nghĩa là mọi tùy chọn timeout, lifespan, WebSocket hay header đều giống nhau.

## 3. WSGI: một lời gọi đồng bộ cho một yêu cầu HTTP

WSGI là viết tắt của *Web Server Gateway Interface*. Mô hình cơ bản của WSGI là một callable có dạng `application(environ, start_response)`, nhận hai tham số và trả về một iterable chứa các khối `bytes`.

Máy chủ tạo `environ`, truyền hàm `start_response`, rồi duyệt kết quả ứng dụng trả về để lấy các phần của thân phản hồi.

### 3.1. Đầu vào: `environ`

`environ` là một mapping chứa thông tin yêu cầu và những giá trị do môi trường WSGI quy định.

| Khóa | Ý nghĩa trong ví dụ thông thường |
|---|---|
| `REQUEST_METHOD` | Phương thức như `GET` hoặc `POST` |
| `SCRIPT_NAME` | Phần tiền tố đường dẫn nơi ứng dụng được gắn |
| `PATH_INFO` | Phần đường dẫn còn lại để ứng dụng định tuyến |
| `QUERY_STRING` | Chuỗi truy vấn không có dấu `?` ở đầu |
| `SERVER_NAME`, `SERVER_PORT` | Thông tin máy chủ theo môi trường yêu cầu |
| `wsgi.url_scheme` | Scheme mà môi trường cung cấp, chẳng hạn `http` |
| `wsgi.input` | Luồng nhị phân dùng để đọc thân yêu cầu |
| `wsgi.errors` | Luồng ghi thông tin lỗi của ứng dụng |
| `HTTP_ACCEPT` | Ví dụ ánh xạ một header HTTP thông thường |

Các giá trị CGI/header trong `environ` không được xử lý giống mọi chuỗi Unicode tùy ý. WSGI có quy tắc biểu diễn chuỗi riêng; framework thường xử lý phần giải mã để bạn làm việc với dữ liệu cấp ứng dụng. Riêng thân yêu cầu là dữ liệu nhị phân đọc qua `wsgi.input`.

Không đọc thân bằng một thao tác vô hạn mà không xét kích thước. Với ứng dụng thực tế, cần giới hạn ở máy chủ/proxy và ở lớp xử lý phù hợp; kiểm tra `CONTENT_LENGTH` nếu hợp lệ, đồng thời tuân theo khả năng của máy chủ. `CONTENT_TYPE` và `CONTENT_LENGTH` là hai khóa đặc biệt, không phải `HTTP_CONTENT_TYPE` và `HTTP_CONTENT_LENGTH`.

### 3.2. Đầu ra: trạng thái, header và các phần `bytes`

Một phản hồi WSGI có hai nhóm dữ liệu:

1. Gọi `start_response(status, headers)` để khai báo trạng thái và header. Ví dụ `status` là chuỗi `"200 OK"`; `headers` là danh sách cặp chuỗi như `[("Content-Type", "text/plain; charset=utf-8")]`.
2. Trả một iterable sinh ra các phần thân phản hồi kiểu `bytes`.

Cần khai báo trạng thái/header trước phần thân được phát ra. Không coi `start_response` là thao tác lập tức đẩy dữ liệu ra mạng: máy chủ quyết định thời điểm gửi thực tế khi tiêu thụ kết quả. Giao diện WSGI còn có cơ chế tương thích cũ trả về callable `write`; ví dụ mới nên ưu tiên iterable thay vì dùng cơ chế đó.

Những khác biệt nhỏ nhưng quan trọng:

```python
return [b"OK"]   # Đúng: một iterable chứa một khối bytes.
return b"OK"     # Sai: duyệt bytes trong Python tạo các số nguyên.
return ["OK"]    # Sai: thân phản hồi phải là bytes, không phải str.
```

Iterable có thể là danh sách hoặc generator. Máy chủ có trách nhiệm gọi `close()` nếu iterable cung cấp phương thức đó, kể cả khi quá trình gửi kết thúc sớm. Vì vậy, mã streaming mở tài nguyên cần bảo đảm đường đóng tài nguyên hoạt động đúng.

### 3.3. Ứng dụng WSGI không dùng framework

Lưu ví dụ này thành `wsgi_demo.py` khi tự thực hành. Ứng dụng chỉ phục vụ dữ liệu cố định, không đọc tệp, không gọi mạng và không truy cập cơ sở dữ liệu.

```python
import json


def app(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    extra_headers = []

    if method != "GET":
        status = "405 Method Not Allowed"
        payload = {"error": "method_not_allowed"}
        extra_headers.append(("Allow", "GET"))
    elif path == "/health":
        status = "200 OK"
        payload = {"status": "ok", "interface": "wsgi"}
    else:
        status = "404 Not Found"
        payload = {"error": "not_found"}

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        *extra_headers,
    ]
    start_response(status, headers)
    return [body]
```

Điểm cần nhìn thấy không nằm ở JSON mà ở ranh giới:

- Ứng dụng không nhận socket, chỉ nhận `environ` và callback.
- Ứng dụng không tự viết dòng trạng thái HTTP lên kết nối.
- `Content-Length` tính từ số byte sau khi mã hóa, không tính từ số ký tự của chuỗi JSON.
- Máy chủ nhận trạng thái/header qua callback và nhận thân qua iterable.
- Đối tượng `app` chỉ là callable. Không có yêu cầu rằng nó phải được tạo từ một lớp framework cụ thể.

Ví dụ này cố ý tối giản. Nó không phải bộ xử lý HTTP hoàn chỉnh: chẳng hạn chưa có định tuyến cho `HEAD`, xác thực, ghi log hay chính sách lỗi dùng trong sản phẩm.

### 3.4. WSGI đồng bộ không đồng nghĩa toàn bộ máy chủ chỉ xử lý một yêu cầu

Trong hợp đồng WSGI, lời gọi ứng dụng là đồng bộ. Tuy nhiên, máy chủ có thể chạy nhiều tiến trình, nhiều luồng hoặc những mô hình worker phù hợp để xử lý đồng thời nhiều yêu cầu.

Nếu một worker đồng bộ đang chờ một truy vấn cơ sở dữ liệu, năng lực xử lý của worker đó bị chiếm trong lúc chờ. Thêm worker có thể tăng khả năng phục vụ nhưng cũng tăng bộ nhớ và số kết nối cơ sở dữ liệu. Không được kết luận “WSGI chỉ phục vụ được một người dùng” hoặc “WSGI không thể streaming”. WSGI có thể trả iterable nhiều khối; giới hạn chính là cách giao diện biểu diễn tương tác và mô hình thực thi, không phải việc toàn bộ thân bắt buộc nằm sẵn trong bộ nhớ.

## 4. ASGI: phạm vi kết nối và trao đổi sự kiện bất đồng bộ

ASGI là viết tắt của *Asynchronous Server Gateway Interface*. Kiểu callable ASGI hiện đại thường được khai báo bằng `async def application(scope, receive, send)`, với ba tham số và phần thân coroutine xử lý các sự kiện.

ASGI giữ mục tiêu tách máy chủ khỏi ứng dụng, đồng thời biểu diễn giao tiếp bằng các sự kiện. Mô hình này phù hợp với HTTP bất đồng bộ, WebSocket và các sự kiện vòng đời ứng dụng.

### 4.1. Ba tham số có vai trò gì?

| Tham số | Vai trò |
|---|---|
| `scope` | Mapping mô tả phạm vi của lời gọi: loại giao thức, đường dẫn, phương thức, header và thông tin liên quan |
| `receive` | Async callable để ứng dụng nhận sự kiện từ máy chủ |
| `send` | Async callable để ứng dụng gửi sự kiện cho máy chủ |

Không có `start_response` riêng. Với HTTP, ứng dụng gửi sự kiện bắt đầu phản hồi rồi gửi một hoặc nhiều sự kiện thân phản hồi.

Độ dài của scope tùy giao thức:

- Với HTTP, scope gắn với một yêu cầu, không phải toàn bộ thời gian sống của kết nối TCP giữ lại để dùng tiếp.
- Với WebSocket, scope tồn tại trong thời gian của phiên WebSocket.
- Với lifespan, ứng dụng trao đổi sự kiện khởi động và dừng trong vòng đời event loop mà máy chủ quản lý.

Vì có nhiều loại scope, một ứng dụng ASGI không nên giả định mọi lời gọi đều có `scope["method"]`. Trước hết phải phân loại `scope["type"]` hoặc để framework đảm nhiệm việc đó.

### 4.2. Một lượt trao đổi HTTP

Luồng giản lược:

```text
Máy chủ                                  Ứng dụng ASGI
   |                                           |
   |--- gọi app(scope, receive, send) --------->|
   |<-- ứng dụng await receive() ---------------|
   |--- http.request, body, more_body ---------->|
   |<-- send(http.response.start) --------------|
   |<-- send(http.response.body) ---------------|
   |                                           |
```

Những trường thường gặp:

```python
# Một phần dữ liệu mô tả yêu cầu.
scope = {
    "type": "http",
    "method": "GET",
    "path": "/health",
    "query_string": b"",
    "headers": [(b"accept", b"application/json")],
}

# Một sự kiện nhận: có thể còn nhiều phần thân sau sự kiện này.
request_event = {
    "type": "http.request",
    "body": b"",
    "more_body": False,
}

# Các sự kiện gửi.
response_start = {
    "type": "http.response.start",
    "status": 200,
    "headers": [(b"content-type", b"application/json")],
}
response_body = {
    "type": "http.response.body",
    "body": b'{"status":"ok"}',
    "more_body": False,
}
```

Đây là các phần minh họa, chưa phải scope đầy đủ của một máy chủ thật. Header ASGI được biểu diễn bằng danh sách cặp `bytes`, không phải dictionary chuỗi tùy ý. Không chuyển mù quáng danh sách này thành dictionary vì header có thể lặp. `query_string` là `bytes`; trường `path` là chuỗi đã được xử lý theo quy tắc của giao thức.

Để đọc hết thân yêu cầu, ứng dụng nhận các sự kiện `http.request` cho tới khi `more_body` là `False`. Có thể gặp `http.disconnect`; không được giả định mọi lần `receive()` đều có khóa `body`. Với yêu cầu lớn, nên xử lý từng phần hoặc áp giới hạn rõ ràng thay vì ghép vô hạn vào bộ nhớ.

### 4.3. Ứng dụng ASGI HTTP tối giản

Lưu thành `asgi_demo.py` khi tự thực hành. Giống ví dụ WSGI, ứng dụng chỉ trả dữ liệu cố định. Ví dụ triển khai **chỉ phần HTTP**, không triển khai WebSocket hay lifespan.

```python
import json


async def app(scope, receive, send):
    if scope["type"] != "http":
        raise NotImplementedError("This demo supports HTTP scopes only")

    # Đọc các phần thân để minh họa receive; chỉ đếm, không lưu thân.
    body_size = 0
    too_large = False
    while True:
        event = await receive()
        if event["type"] == "http.disconnect":
            return
        if event["type"] != "http.request":
            raise RuntimeError("Unexpected HTTP event")

        body_size += len(event.get("body", b""))
        if body_size > 1024:
            too_large = True
            break
        if not event.get("more_body", False):
            break

    extra_headers = []
    if too_large:
        status = 413
        payload = {"error": "body_too_large"}
    elif scope["method"] != "GET":
        status = 405
        payload = {"error": "method_not_allowed"}
        extra_headers.append((b"allow", b"GET"))
    elif scope["path"] == "/health":
        status = 200
        payload = {"status": "ok", "interface": "asgi"}
    else:
        status = 404
        payload = {"error": "not_found"}

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            *extra_headers,
        ],
    })
    await send({
        "type": "http.response.body",
        "body": body,
        "more_body": False,
    })
```

Giới hạn 1.024 byte là lựa chọn minh họa của ứng dụng, không phải giới hạn mặc định của ASGI. Khi vượt giới hạn, ứng dụng không tiếp tục nhận thêm thân. Việc hủy phần đọc còn lại, tiêu thụ dữ liệu hoặc tái sử dụng kết nối thuộc cách phối hợp với máy chủ; một sản phẩm cần cấu hình giới hạn đầu vào và kiểm thử hành vi của máy chủ đã chọn. Giới hạn trong ứng dụng không ngăn mọi bộ đệm phía trước nó tiêu thụ tài nguyên.

Điểm khác so với WSGI:

- Trạng thái ASGI là số nguyên `200`, không phải chuỗi `"200 OK"`.
- Header và thân phản hồi dùng `bytes` tại các trường được giao thức quy định.
- `receive` và `send` là các hàm bất đồng bộ cần `await`.
- Không trả `[body]` làm phản hồi; phản hồi được phát qua `send`.
- Việc trả về từ coroutine không thay thế sự kiện kết thúc thân phản hồi.

### 4.4. ASGI mở rộng được những kiểu tương tác nào?

**WebSocket:** ứng dụng có thể nhận sự kiện kết nối, chấp nhận hoặc từ chối, trao đổi nhiều thông điệp rồi đóng. Đây không còn là mô hình một HTTP request tạo một HTTP response. Một HTTP-only callable không tự có WebSocket chỉ vì được viết theo chữ ký ASGI.

**Lifespan:** máy chủ gửi sự kiện startup/shutdown để ứng dụng có thể tạo và đóng tài nguyên, ví dụ pool kết nối bất đồng bộ. Việc khởi tạo phải xét mỗi worker và mỗi event loop; không giả định toàn bộ cụm triển khai chỉ startup một lần.

**HTTP streaming:** ứng dụng gửi nhiều sự kiện `http.response.body`, dùng `more_body=True` ở các phần chưa kết thúc. `await send(message)` tạo điểm phối hợp với máy chủ nhưng không có nghĩa client đã nhận hoặc xử lý dữ liệu. Bộ đệm, proxy và trạng thái kết nối vẫn ảnh hưởng đường gửi.

Ví dụ HTTP-only phía trên không có các nhánh này. Trong ứng dụng thật, framework thường cung cấp giao diện cao hơn và xử lý phần giao thức cho bạn.

## 5. So sánh ở đúng lớp, không so nhãn “cũ” và “mới”

| Khía cạnh | WSGI | ASGI |
|---|---|---|
| Callable nền tảng | `app(environ, start_response)` | `await app(scope, receive, send)` |
| Cách nhận yêu cầu | Mapping `environ`, thân qua luồng | `scope` cùng các sự kiện nhận |
| Cách tạo phản hồi HTTP | Callback trạng thái/header và iterable `bytes` | Sự kiện bắt đầu phản hồi và sự kiện thân |
| Mô hình giao diện | Đồng bộ | Bất đồng bộ, dựa trên sự kiện |
| HTTP streaming | Có thể sinh nhiều phần bằng iterable | Có thể gửi nhiều sự kiện thân |
| WebSocket | Không nằm trong giao diện WSGI chuẩn | Có mô hình giao thức dành cho WebSocket |
| Vòng đời startup/shutdown | Không có giao thức lifespan tương đương trong chuẩn WSGI | Có giao thức lifespan riêng |
| Đồng thời | Tùy mô hình worker/luồng/tiến trình của máy chủ | Có thể phối hợp nhiều tác vụ I/O trên event loop, cùng worker/tiến trình tùy máy chủ |
| Điều không bảo đảm | Không tự bảo đảm an toàn luồng hay hiệu năng | Không tự biến thư viện chặn thành bất đồng bộ hay tăng tốc tính toán CPU |

### 5.1. WSGI vẫn hợp lý khi nào?

Một dịch vụ HTTP chủ yếu xử lý request/response ngắn, dùng framework và thư viện đồng bộ ổn định, có lưu lượng được đáp ứng bởi mô hình worker phù hợp thì WSGI có thể là lựa chọn hợp lý. Không cần di chuyển chỉ vì thấy từ “async” trong một bài giới thiệu.

Điều cần đo là thời gian chờ, số yêu cầu đồng thời, mức dùng bộ nhớ, giới hạn kết nối cơ sở dữ liệu và yêu cầu vận hành. WSGI không bắt buộc nghiệp vụ phải đơn giản; nó chỉ quy định một ranh giới phục vụ cụ thể.

### 5.2. ASGI có lợi khi nào?

ASGI đáng cân nhắc khi ứng dụng cần WebSocket, nhiều kết nối chờ I/O hoặc hệ sinh thái bất đồng bộ xuyên suốt. “Xuyên suốt” ở đây nghĩa là đường xử lý dùng các thư viện phù hợp, nhường event loop ở các thao tác chờ, và được chạy trên máy chủ ASGI đúng cấu hình.

Ví dụ một endpoint cần chờ nhiều API độc lập có thể hưởng lợi từ việc phối hợp I/O. Nhưng lợi ích còn phụ thuộc giới hạn đồng thời, timeout, pool kết nối và năng lực dịch vụ đích. Không nên tạo tác vụ không giới hạn chỉ vì đã dùng `asyncio`.

### 5.3. `async def` không phải lời hứa về hiệu năng

```python
# Chỉ để nhận diện lỗi thiết kế; không phải mẫu nên dùng.
import time


async def bad_handler():
    time.sleep(2)  # Chặn luồng đang chạy event loop.
    return {"ok": True}
```

Cách sửa không phải đổi tên máy chủ mà là chọn thao tác bất đồng bộ tương ứng, hoặc chuyển công việc chặn sang cơ chế thực thi có giới hạn phù hợp. Với tính toán CPU nặng, thường cần tiến trình/worker chuyên biệt hoặc hàng đợi công việc tùy bài toán. Việc `await` một coroutine không tự đưa phần tính toán Python trong coroutine sang lõi CPU khác.

Ngược lại, framework có thể cho phép khai báo handler đồng bộ trong ứng dụng ASGI rồi đưa handler đó sang thread pool. Đây là hành vi của framework, không phải cam kết rằng mọi lời gọi đồng bộ bên trong `async def` sẽ tự động được chuyển đi.

## 6. Từ đối tượng `app` đến cấu hình máy chủ

### 6.1. `module:app` trỏ tới đâu?

Trong nhiều máy chủ Python, chuỗi dạng:

```text
wsgi_demo:app
asgi_demo:app
```

có nghĩa là import module bên trái rồi lấy đối tượng tên bên phải. Đây là quy ước nạp ứng dụng của công cụ, không phải một URL. Tệp phải nằm trong đường dẫn import thích hợp, môi trường Python phải có đủ phụ thuộc, và đối tượng phải đúng loại mà máy chủ mong đợi.

Không phải mọi máy chủ đều nhận cùng cú pháp và tùy chọn. Một số cấu hình cần factory tạo ứng dụng thay vì đối tượng đã được tạo. Đọc cấu hình ứng dụng và tài liệu đúng phiên bản của công cụ trước khi dùng lệnh triển khai.

### 6.2. Nạp đúng loại giao diện

```text
Máy chủ/worker mong WSGI -> đối tượng WSGI
Máy chủ/worker mong ASGI -> đối tượng ASGI
```

Nếu nạp sai, các lỗi có thể xuất hiện dưới dạng thiếu tham số, đối tượng không await được, coroutine không được await hoặc đầu ra không đúng kiểu. Tên biến `app` giống nhau không làm hai hợp đồng tương thích.

Adapter có thể nối hai thế giới trong những phạm vi nhất định, nhưng không làm biến mất giới hạn:

- Bọc một ứng dụng WSGI để chạy bên trong ASGI vẫn phải xử lý mã đồng bộ theo một chiến lược thực thi thích hợp.
- Adapter không tự bổ sung WebSocket vào framework chỉ hiểu request/response WSGI.
- Các tính năng streaming, thread-local/context, hủy tác vụ và vòng đời tài nguyên cần được kiểm tra riêng.
- Không suy rằng thêm adapter sẽ làm mọi endpoint nhanh hơn.

Ưu tiên xuất ứng dụng theo giao diện mà framework hỗ trợ trực tiếp và chọn máy chủ tương thích. Chỉ dùng adapter khi có lý do tích hợp rõ ràng và có bài kiểm thử cho giới hạn liên quan.

### 6.3. Giao thức không thay bạn giải quyết vận hành

Bất kể chọn WSGI hay ASGI, bản phát hành còn cần:

- Môi trường và phụ thuộc tái lập được, cấu hình tách khỏi mã, bí mật không nằm trong repository.
- Số worker, giới hạn đồng thời và pool kết nối cơ sở dữ liệu có tổng ngân sách rõ ràng. Bốn worker, mỗi worker tối đa năm kết nối, có thể tạo nhu cầu tới hai mươi kết nối cho riêng nhóm pool đó.
- Timeout phù hợp trên từng chặng, đóng tài nguyên khi dừng và thời gian shutdown đủ để hoàn tất hoặc hủy công việc đúng cách.
- Log và số đo để phân biệt thời gian ở proxy, máy chủ, framework và dịch vụ phụ thuộc.
- Kiểm soát header chuyển tiếp từ proxy tin cậy; không mặc nhiên tin giá trị client tự gửi về scheme, host hoặc địa chỉ nguồn.
- Kiểm tra health/readiness có ý nghĩa, không đồng nhất “import được app” với “dịch vụ sẵn sàng phục vụ”.

Tác vụ nền cần bền vững, có retry hoặc tồn tại lâu hơn một request không nên được coi là đã bảo đảm chỉ vì ứng dụng tạo được coroutine. Có thể cần hàng đợi và worker độc lập; đó là lớp kiến trúc khác với việc chọn WSGI/ASGI.

## 7. Sản phẩm mẫu: cặp ứng dụng /health và kiểm thử offline

**Kịch bản:** nhóm phát triển cần kiểm chứng ranh giới máy chủ–ứng dụng trước khi ghép một dịch vụ health vào môi trường chạy. Sản phẩm gồm `wsgi_demo.py` ở mục 3.3, `asgi_demo.py` ở mục 4.3 và hai tệp kiểm thử hoàn chỉnh dưới đây, đặt cùng thư mục. Không cần cài framework hay máy chủ ngoài thư viện chuẩn.

**Đầu vào cố định:** cả hai ca chính dùng `GET /health` với thân rỗng; WSGI nhận `environ`, còn ASGI nhận HTTP scope và một sự kiện `http.request` kết thúc thân. Fixture đóng vai phía máy chủ: dựng đầu vào → gọi đúng callable → thu trạng thái/header/thân → đối chiếu JSON và số byte. **Đầu ra kỳ vọng:** WSGI trả `200 OK` với `{"status": "ok", "interface": "wsgi"}`; ASGI gửi trạng thái `200` với `{"status": "ok", "interface": "asgi"}`, rồi kết thúc thân. Các kiểm thử tương ứng chỉ in `WSGI fixture: PASS` và `ASGI fixture: PASS` nếu mọi assertion đạt.

Ba quyết định thiết kế:

- Giữ hai callable riêng nhưng cùng nghiệp vụ `/health` để quan sát khác biệt giao diện mà không lẫn với khác biệt xử lý nghiệp vụ.
- Tính `Content-Length` sau mã hóa UTF-8 và kiểm tra lại trên thân đã thu, vì máy chủ gửi byte chứ không gửi số ký tự Python.
- Dùng danh sách sự kiện hữu hạn, chặn đọc thừa và timeout cho fixture ASGI; dùng `finally` đóng iterable WSGI để kiểm tra có điểm thu hồi tài nguyên ngay cả khi assertion lỗi.

Các kiểm thử sau không khởi động máy chủ, không mở cổng và không dùng dữ liệu thật. Chúng gọi trực tiếp fixture trong bộ nhớ. Mục đích là làm lộ hợp đồng giữa hai phía, không chứng nhận một triển khai sẵn sàng production.

### 7.1. Gọi trực tiếp ứng dụng WSGI

Đặt đoạn này trong `check_wsgi.py`, cùng thư mục với `wsgi_demo.py` khi tự thực hành:

```python
import json
from wsgiref.util import setup_testing_defaults

from wsgi_demo import app


environ = {}
setup_testing_defaults(environ)
environ["REQUEST_METHOD"] = "GET"
environ["PATH_INFO"] = "/health"

captured = {}


def start_response(status, headers, exc_info=None):
    captured["status"] = status
    captured["headers"] = headers
    # Fixture này chỉ nhận ứng dụng dùng iterable, không dùng write().
    return None


result = app(environ, start_response)
try:
    chunks = list(result)
    assert all(isinstance(chunk, bytes) for chunk in chunks)
    body = b"".join(chunks)
finally:
    close = getattr(result, "close", None)
    if close is not None:
        close()

assert captured["status"] == "200 OK"
headers = dict(captured["headers"])
assert int(headers["Content-Length"]) == len(body)
assert json.loads(body) == {"status": "ok", "interface": "wsgi"}
print("WSGI fixture: PASS")
```

`setup_testing_defaults` dựng môi trường để kiểm thử; không dùng nó thay cho môi trường yêu cầu thật. `start_response` ở fixture chỉ ghi lại thông tin mà ứng dụng truyền ra. Callback tối giản này không phải bản cài đặt đầy đủ cho mọi ứng dụng WSGI: nó không hỗ trợ đường tương thích `write()` hay mô phỏng toàn bộ quy tắc xử lý lỗi `exc_info`.

Việc đổi danh sách header thành dictionary ở đây chỉ phục vụ kiểm tra header không lặp do chính fixture tạo ra. Không dùng thao tác đó như bộ phân tích header tổng quát.

### 7.2. Gọi trực tiếp ứng dụng ASGI

Đặt đoạn này trong `check_asgi.py`, cùng thư mục với `asgi_demo.py` khi tự thực hành:

```python
import asyncio
import json
from collections import deque

from asgi_demo import app


async def check():
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/health",
        "raw_path": b"/health",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"fixture.invalid")],
        "client": ("127.0.0.1", 12345),
        "server": ("fixture.invalid", 80),
    }
    incoming = deque([
        {"type": "http.request", "body": b"", "more_body": False},
    ])
    outgoing = []

    async def receive():
        if not incoming:
            raise AssertionError("Ứng dụng đọc quá số sự kiện của fixture")
        return incoming.popleft()

    async def send(message):
        outgoing.append(message)

    await asyncio.wait_for(app(scope, receive, send), timeout=1.0)

    assert len(outgoing) == 2
    start, finish = outgoing
    assert start["type"] == "http.response.start"
    assert start["status"] == 200
    assert finish["type"] == "http.response.body"
    assert finish.get("more_body", False) is False
    body = finish["body"]
    headers = dict(start["headers"])
    assert int(headers[b"content-length"]) == len(body)
    assert json.loads(body) == {"status": "ok", "interface": "asgi"}
    print("ASGI fixture: PASS")


asyncio.run(check())
```

`fixture.invalid` chỉ là tên minh họa trong một mapping, không được phân giải hay truy cập. Danh sách sự kiện có một phần tử và kiểm thử có timeout để giữ ví dụ hữu hạn. Kiểm thử này cố ý yêu cầu đúng hai sự kiện đầu ra vì ứng dụng mẫu chỉ gửi một phần thân; ứng dụng ASGI nói chung có thể gửi nhiều phần.

**Nhánh ngoại lệ để đối chiếu với cùng sản phẩm:** mỗi hàng là một ca độc lập, dựng mới đầu vào và dữ liệu thu; không cộng dồn thân giữa các ca.

| Đầu vào thay thế | Kết quả theo ứng dụng mẫu | Lý do thiết kế |
|---|---|---|
| `GET /missing`, thân rỗng | `404`, JSON `{"error": "not_found"}` ở cả hai giao diện | Đường dẫn không tồn tại không được báo health thành công |
| `POST /health`, thân rỗng | `405`, header `Allow: GET`, JSON `{"error": "method_not_allowed"}` | Mẫu chỉ cho phép `GET`, thay vì âm thầm bỏ qua phương thức |
| ASGI `GET /health`, một sự kiện có `body=b"x" * 1025`, `more_body=False` | `413`, JSON `{"error": "body_too_large"}` | Vượt ngưỡng 1.024 byte; không áp ngưỡng này cho WSGI vì mẫu WSGI không đọc thân |
| ASGI nhận `{"type": "http.disconnect"}` ngay lần đầu | Không gửi sự kiện phản hồi nào | Dừng xử lý khi bên gọi đã ngắt; fixture phải kiểm tra `outgoing == []` thay vì dùng assertion ca thành công |

### 7.3. Kiểm thử trực tiếp chứng minh và chưa chứng minh điều gì?

| Quan sát được trong fixture | Cần kiểm thử tích hợp hoặc triển khai riêng |
|---|---|
| Chữ ký callable và kiểu dữ liệu cơ bản | Máy chủ nạp đúng module trong môi trường phát hành |
| Định tuyến fixture và nội dung JSON | Proxy chuyển tiếp đúng đường dẫn, host và scheme |
| Thứ tự sự kiện phản hồi ở ca mẫu | Hành vi khi client ngắt kết nối trong lúc gửi |
| Độ dài thân tương ứng header | Buffering, timeout và streaming xuyên qua các lớp mạng |
| Không đọc quá số sự kiện giả lập | Giới hạn đầu vào, tải đồng thời và dọn tài nguyên thật |

Kiểm thử ở ranh giới WSGI/ASGI là một lớp kiểm thử có giá trị, không thay thế unit test nghiệp vụ, kiểm thử cơ sở dữ liệu, integration test với máy chủ đã chọn hoặc thử nghiệm tải có phạm vi được cho phép.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Báo thiếu `start_response` hoặc thiếu `send` | Máy chủ/worker nạp sai loại callable nên không thể gọi ứng dụng | Đối chiếu chữ ký hai hoặc ba tham số; cấu hình worker WSGI cho app WSGI, worker ASGI cho app ASGI, hoặc dùng adapter có phạm vi rõ |
| Thông báo coroutine chưa được await | Đường gọi đồng bộ nhận coroutine nhưng không thực thi nó | Với fixture ASGI, gọi `await app(scope, receive, send)` trong coroutine; nếu phía gọi là WSGI, sửa loại ứng dụng/adapter thay vì thêm `await` tùy tiện |
| Lỗi thân phản hồi phải là bytes | Trả `str`, hoặc trả thẳng `bytes` trong WSGI khiến vòng duyệt thu số nguyên | Sai: `return "OK"` hoặc `return b"OK"`; đúng: `return ["OK".encode("utf-8")]` sau `start_response` |
| ASGI treo khi đọc thân yêu cầu | Vòng lặp bỏ qua `more_body` nên chờ sự kiện không còn tồn tại, hoặc fixture thiếu phần cuối | Dừng khi `more_body=False`, phân nhánh `http.disconnect` trước khi đọc `body`; giữ giới hạn byte và timeout trong fixture |
| Một endpoint chậm làm các yêu cầu khác cùng chậm | I/O đồng bộ hoặc CPU nặng chặn event loop; pool cạn cũng khiến yêu cầu chờ | Thay `time.sleep(2)` bằng `await asyncio.sleep(2)` nếu chỉ cần chờ; với I/O thật dùng client async hoặc cơ chế offload có giới hạn, còn CPU nặng dùng worker phù hợp; kiểm tra ngân sách pool |
| WebSocket không hoạt động dù HTTP bình thường | HTTP-only app hoặc một lớp máy chủ/proxy không hỗ trợ đường WebSocket | Dùng handler xử lý scope `websocket`, máy chủ hỗ trợ ASGI/WebSocket và cấu hình chuyển tiếp tương ứng; adapter WSGI không tự sinh handler này |
| Lỗi lúc startup nhưng HTTP fixture chạy | Máy chủ gửi lifespan mà fixture không bao phủ; tài nguyên không được tạo/đóng đúng lúc | Triển khai startup/shutdown bằng framework có lifespan; với demo HTTP-only, cấu hình máy chủ đúng phạm vi hỗ trợ thay vì coi HTTP fixture là kiểm thử lifespan |
| Thêm worker làm tăng lỗi cơ sở dữ liệu | Tổng số kết nối pool vượt ngân sách của cơ sở dữ liệu | Tính `số replica × số worker × giới hạn pool mỗi worker` cho từng pool; giảm một trong các giới hạn để tổng nằm trong ngân sách đã dành cho dịch vụ |

Không xử lý mọi lỗi bằng cách tăng worker hoặc timeout. Hai thay đổi đó có thể che triệu chứng trong khi làm tăng tranh chấp tài nguyên hoặc kéo dài thời gian chờ lỗi.

## Bài thực hành

Dùng đúng các fixture cố định trong bài. Không cần mở máy chủ mạng hoặc truy cập hệ thống bên ngoài.

### Bài 1: xác định thành phần chịu trách nhiệm

Một API có bốn yêu cầu kỹ thuật:

1. Nhận kết nối và phân tích yêu cầu HTTP.
2. Ánh xạ `/orders` vào hàm tạo đơn.
3. Biểu diễn trạng thái và header để máy chủ tạo phản hồi.
4. Kiểm tra đơn hàng không vượt hạn mức nghiệp vụ.

Lập bảng bốn hàng chỉ ra trách nhiệm chính thuộc máy chủ, framework, hợp đồng giao diện hay mã nghiệp vụ. Nếu có nhiều lớp cùng tham gia, giải thích ranh giới thay vì chỉ chọn một từ khóa.

### Bài 2: sửa một phản hồi WSGI sai

```python
def broken(environ, start_response):
    start_response(200, {"Content-Type": "text/plain"})
    return "Xin chào"
```

Nêu ít nhất bốn điểm cần sửa để có phản hồi WSGI đơn giản hợp lệ, có độ dài thân chính xác. Không sửa bằng cách biến hàm thành `async def`.

### Bài 3: đọc một yêu cầu ASGI nhiều phần

Trong fixture ASGI, thay đầu vào bằng hai sự kiện:

```python
[
    {"type": "http.request", "body": b"ab", "more_body": True},
    {"type": "http.request", "body": b"cd", "more_body": False},
]
```

Giữ `GET /health`. Dự đoán số lần `receive()` được gọi, tổng `body_size` và mã trạng thái. Sau đó lập một ca riêng có phần thân 1.025 byte để kiểm tra nhánh giới hạn. Không cộng dồn dữ liệu của hai ca độc lập.

### Bài 4: chọn giao diện theo nhu cầu

- Dịch vụ A có các endpoint HTTP ngắn, thư viện cơ sở dữ liệu đồng bộ và không có nhu cầu kết nối hai chiều.
- Dịch vụ B cần phiên WebSocket để nhận và gửi thông điệp nhiều lần trên cùng phiên.
- Dịch vụ C tính toán CPU nặng trong một yêu cầu dù handler được khai báo `async def`.

Nêu lựa chọn hoặc điều cần làm rõ cho mỗi dịch vụ. Đặc biệt, giải thích vì sao đổi C sang máy chủ ASGI không phải giải pháp đầy đủ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** máy chủ xử lý kết nối và HTTP; framework thường định tuyến; hợp đồng WSGI/ASGI quy định cách chuyển trạng thái/header/thân giữa ứng dụng với máy chủ; mã nghiệp vụ kiểm tra hạn mức. Framework tạo một response cấp cao nhưng vẫn phải chuyển nó qua hợp đồng để máy chủ gửi ra mạng.

**Bài 2:** `status` cần là chuỗi như `"200 OK"`; header cần là danh sách cặp chuỗi; thân cần mã hóa UTF-8 thành `bytes`; phải trả một iterable chứa khối `bytes`, chẳng hạn `[body]`, thay vì chuỗi hoặc `bytes` trần. Khi thêm `Content-Length`, dùng `str(len(body))` sau khi mã hóa. Ví dụ đúng còn cần giữ `Content-Type` có charset phù hợp.

**Bài 3:** ca hai phần đọc hai lần, đếm bốn byte, trả `200`. Ca riêng 1.025 byte vượt giới hạn 1.024 nên trả `413`. Nếu sự kiện đầu tiên là `http.disconnect`, ứng dụng mẫu kết thúc mà không gửi phản hồi.

**Bài 4:** A có thể tiếp tục dùng WSGI nếu đáp ứng yêu cầu vận hành; B phù hợp với một chuỗi triển khai có hỗ trợ ASGI/WebSocket; C cần phân tích thời gian CPU, tách công việc hoặc dùng cơ chế thực thi phù hợp cùng giới hạn tài nguyên. Cũng phải làm rõ timeout, thời gian chờ chấp nhận được và cách trả kết quả, không chỉ thay chữ ký handler.

</details>

## Câu hỏi tự kiểm tra

1. Trình duyệt có gửi một “gói WSGI” trên mạng không? Hợp đồng WSGI nằm ở ranh giới nào?
2. Vì sao `len(text)` không luôn phù hợp để ghi `Content-Length` của một chuỗi tiếng Việt?
3. HTTP scope có sống lâu bằng kết nối TCP keep-alive không? So sánh với scope WebSocket.
4. Vì sao không nên chuyển mọi danh sách header ASGI thành dictionary, dù fixture trong bài làm vậy?
5. Nếu một coroutine ASGI chỉ `return` dữ liệu JSON mà không gọi `send`, máy chủ đã có phản hồi HTTP hoàn chỉnh chưa?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Không. Trình duyệt trao đổi HTTP với máy chủ; máy chủ mới biểu diễn yêu cầu thành `environ` và gọi ứng dụng Python qua WSGI. Hợp đồng tách xử lý mạng khỏi framework/nghiệp vụ.
2. `len(text)` đếm ký tự, còn HTTP cần độ dài byte của thân sau mã hóa. Với UTF-8, một số ký tự dùng nhiều byte nên cần tính `len(text.encode("utf-8"))` nếu đó là dữ liệu thực sự gửi.
3. Không. HTTP scope ứng với một yêu cầu ngay cả khi TCP còn mở phục vụ yêu cầu khác; WebSocket scope theo suốt phiên WebSocket vì nhiều thông điệp cùng thuộc một phiên.
4. Dictionary có thể làm mất các header trùng tên và thông tin thứ tự giá trị, chẳng hạn nhiều `Set-Cookie`. Fixture chỉ đổi các header do chính nó tạo và biết không lặp để kiểm tra đơn giản, không phải quy tắc tổng quát.
5. Chưa. Máy chủ nhận phản hồi qua các sự kiện `http.response.start` và `http.response.body`, không lấy giá trị `return` làm thân. Với mẫu không có trailer, phần thân cuối cần có `more_body=False` hoặc dùng mặc định tương đương.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu chữ ký app với loại WSGI/ASGI mà máy chủ hoặc worker được cấu hình để nạp.
- [ ] Xác nhận `module:app` trỏ tới module import được và đúng đối tượng, không nhầm với URL.
- [ ] Với WSGI, kiểm tra chuỗi trạng thái, danh sách cặp header và iterable chỉ sinh `bytes`; đóng iterable nếu có `close()`.
- [ ] Với ASGI HTTP, kiểm tra scope đúng loại, `receive`/`send` được await và sự kiện bắt đầu phản hồi đứng trước thân kết thúc.
- [ ] Kiểm tra `Content-Length` bằng độ dài thân byte thực tế; giữ nguyên header lặp thay vì làm mất qua dictionary.
- [ ] Bao phủ ca nhiều phần, ngắt kết nối và vượt ngưỡng thân; fixture có đầu vào hữu hạn, chặn đọc thừa và timeout.
- [ ] Rà đường xử lý async để không chặn event loop; ghi rõ giới hạn worker, pool và cơ chế tách CPU nặng nếu có.
- [ ] Khai báo rõ app HTTP-only hay hỗ trợ thêm WebSocket/lifespan; xác định nơi tạo và đóng tài nguyên theo worker/event loop.
- [ ] Phân biệt kết quả fixture offline với kiểm thử máy chủ/proxy thật; trước phát hành phải kiểm tra riêng timeout, giới hạn đầu vào và nguồn header chuyển tiếp đáng tin cậy.

## 8. Kết luận

WSGI và ASGI là hai cách quy định cuộc đối thoại giữa máy chủ Python với ứng dụng. WSGI trao đổi qua `environ`, `start_response` và iterable `bytes`; ASGI trao đổi qua `scope`, `receive` và `send`. Framework giúp bạn ít phải viết trực tiếp các chi tiết này nhưng không xóa bỏ ranh giới đó.

Khi chuẩn bị phát hành một ứng dụng Python, hãy bắt đầu từ bốn câu hỏi: **ứng dụng xuất giao diện nào, máy chủ chấp nhận giao diện nào, đường xử lý có chặn tài nguyên dùng chung không, và vòng đời tài nguyên được quản lý ở đâu?** Trả lời đúng các câu hỏi ấy hữu ích hơn việc mặc định ASGI luôn nhanh hơn hoặc WSGI đã hết giá trị.

## Tài liệu tham khảo

- [PEP 3333 — Python Web Server Gateway Interface v1.0.1](https://peps.python.org/pep-3333/): tra cứu hợp đồng WSGI giữa máy chủ và ứng dụng, quy tắc chuỗi/byte, `start_response`, iterable và đóng tài nguyên.
- [ASGI — Asynchronous Server Gateway Interface Specification](https://asgi.readthedocs.io/en/stable/specs/main.html): tra cứu callable ASGI hiện đại, scope và vai trò của `receive`/`send` tại ranh giới máy chủ–ứng dụng.
- [HTTP & WebSocket ASGI Message Format](https://asgi.readthedocs.io/en/stable/specs/www.html): tra cứu thời gian sống HTTP/WebSocket scope, kiểu header và thứ tự các sự kiện yêu cầu/phản hồi.
