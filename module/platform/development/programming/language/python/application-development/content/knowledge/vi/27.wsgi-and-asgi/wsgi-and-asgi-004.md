# Phân biệt HTTP, WebSocket và sự kiện lifespan trong ASGI

> **Trọng tâm bài học:** Phân biệt scope HTTP, WebSocket và lifespan bằng vòng đời cùng bộ thông điệp riêng của từng loại. **Nguyên tắc cốt lõi:** Phân nhánh theo `scope["type"]` trước khi đọc dữ liệu hoặc gửi phản hồi; không dùng thông điệp của giao thức này để hoàn tất giao thức khác.

## Mục tiêu học tập

- Phân loại một cuộc hội thoại ASGI thành HTTP, WebSocket hoặc lifespan dựa trên scope và sự kiện.
- Lập đúng trình tự nhận body HTTP nhiều phần, bắt tay WebSocket và startup/shutdown.
- Phân biệt tài nguyên dùng chung theo event loop với dữ liệu riêng của request và tài nguyên toàn cụm.
- Đối chiếu đầu ra của fixture ngoại tuyến với hợp đồng thông điệp, kể cả dữ liệu rỗng và disconnect.
- Chỉ ra giới hạn của kiểm tra ngoại tuyến trước khi kết luận về cấu hình triển khai thật.

Một ứng dụng Python chạy trên máy chủ ASGI có thể phục vụ API HTTP, duy trì phiên WebSocket và khởi tạo tài nguyên dùng chung. Cả ba đi qua cùng chữ ký ứng dụng, nhưng không có cùng vòng đời hay cùng bộ thông điệp. Nếu xử lý chúng như một luồng request/response duy nhất, ứng dụng dễ đọc sai sự kiện, gửi sai loại phản hồi hoặc tạo kết nối cơ sở dữ liệu ở sai thời điểm.

Bài học này tập trung vào ranh giới giữa ba loại scope, trình tự thông điệp hợp lệ và cách kiểm tra chúng bằng fixture ngoại tuyến. Ví dụ chỉ dùng thư viện chuẩn, dữ liệu nhỏ có giới hạn và tài nguyên trong bộ nhớ; không cần mở cổng mạng, kết nối cơ sở dữ liệu hay chạy máy chủ.

## 1. Mô hình chung: scope và hai kênh thông điệp

Ứng dụng ASGI theo giao diện bất đồng bộ hiện đại có dạng:

```python
async def app(scope, receive, send):
    """Điểm vào ASGI; phần thân hoàn chỉnh nằm ở mục 6."""
```

Ba đối số có vai trò khác nhau:

- `scope`: dictionary mô tả một lần gọi ứng dụng. Trường `scope["type"]` quyết định giao thức; những trường khác cung cấp ngữ cảnh như đường dẫn, phương thức hoặc phiên bản đặc tả.
- `receive`: hàm bất đồng bộ do máy chủ cung cấp. `await receive()` lấy một thông điệp đầu vào của **scope hiện tại**.
- `send`: hàm bất đồng bộ do máy chủ cung cấp. `await send(message)` gửi một thông điệp đầu ra hợp lệ cho scope đó.

ASGI server xử lý socket, phân tích giao thức và chuyển thành thông điệp Python. Ứng dụng không đọc trực tiếp khung WebSocket hay tự phân tích dòng yêu cầu HTTP từ socket.

```mermaid
flowchart TD
    C["Client HTTP hoặc WebSocket"] <-->|"Giao thức mạng"| S["ASGI server"]
    S -->|"scope, receive, send"| A["Ứng dụng Python: phân nhánh scope.type"]
    A -->|"http"| H["Handler HTTP: request và response"]
    A -->|"websocket"| W["Handler WebSocket: handshake và tin nhắn"]
    A -->|"lifespan"| L["Handler lifespan: startup và shutdown"]
    L --> R["Tài nguyên của event loop"]
    R -.-> H
    R -.-> W
```

Server cũng chủ động gọi nhánh lifespan, không cần client gửi request. Mũi tên từ tài nguyên đến handler chỉ việc sử dụng tài nguyên qua cơ chế trạng thái được hỗ trợ, không phải một kênh thông điệp ASGI mới.

Thông điệp là dictionary có khóa `type`. Phân biệt hai cấp:

```python
scope["type"] == "http"            # Loại cuộc hội thoại
message["type"] == "http.request"  # Một sự kiện trong cuộc hội thoại
```

`scope` không phải nơi nhận toàn bộ body HTTP hoặc mọi tin nhắn WebSocket. Các dữ liệu đó đến qua `receive()`. Cũng không có quy tắc rằng mỗi lần `receive()` phải đi kèm đúng một lần `send()`.

### Ranh giới với WSGI

WSGI mô hình hóa việc nhận một yêu cầu HTTP và trả về phản hồi HTTP bằng giao diện đồng bộ. ASGI đưa vào luồng sự kiện bất đồng bộ và nhiều loại scope, nên có thể mô tả WebSocket và vòng đời ứng dụng bên cạnh HTTP. Một ứng dụng WSGI không tự có khả năng nhận `websocket.receive` hay `lifespan.startup` chỉ vì đặt sau adapter.

Việc chuyển sang ASGI cũng không tự biến thư viện đồng bộ thành bất đồng bộ. Truy vấn cơ sở dữ liệu hoặc công việc CPU chặn event loop vẫn có thể làm chậm nhiều phiên đang dùng chung event loop đó.

## 2. Bảng phân biệt ba loại scope

| Đặc điểm | HTTP | WebSocket | Lifespan |
|---|---|---|---|
| `scope["type"]` | `"http"` | `"websocket"` | `"lifespan"` |
| Đại diện cho | Một yêu cầu HTTP | Một kết nối WebSocket | Vòng đời ứng dụng trên một event loop |
| Nguồn phát sinh | Yêu cầu từ client | Đề nghị kết nối từ client | Máy chủ khởi động hoặc dừng ứng dụng |
| Thời gian sống | Đến khi xử lý xong yêu cầu/phản hồi | Đến khi kết nối đóng | Từ startup đến shutdown của vòng đời đó |
| Đầu vào điển hình | `http.request`, `http.disconnect` | `websocket.connect`, `websocket.receive`, `websocket.disconnect` | `lifespan.startup`, `lifespan.shutdown` |
| Đầu ra điển hình | `http.response.start`, `http.response.body` | `websocket.accept`, `websocket.send`, `websocket.close` | Thông báo startup/shutdown hoàn tất hoặc thất bại |
| Có phương thức, đường dẫn không? | Có | Có đường dẫn, không xử lý như một route HTTP thông thường | Không có ngữ cảnh URL của client |
| Có body/tin nhắn từ người dùng không? | Body có thể chia nhiều phần | Chuỗi tin nhắn hai chiều | Không có body HTTP hay dữ liệu chat |
| Công việc phù hợp | REST API, HTML, tải tệp, streaming HTTP | Chat, cập nhật hai chiều, cộng tác thời gian thực | Mở/đóng pool, HTTP client, tài nguyên nền |

Một scope HTTP không tương đương một kết nối TCP. Với HTTP keep-alive, nhiều request có thể lần lượt dùng chung kết nối; với HTTP/2, nhiều request có thể cùng tồn tại trên một kết nối. ASGI vẫn gọi ứng dụng với scope HTTP riêng cho từng request.

Ngược lại, một kết nối WebSocket thường tương ứng một lần gọi ứng dụng kéo dài. Nhiều tin nhắn đi qua lần gọi đó; không tạo scope mới cho mỗi tin nhắn.

Lifespan không phải request gửi tới `/startup` hoặc `/shutdown`. Nó là cuộc hội thoại quản lý vòng đời giữa server và ứng dụng.

## 3. HTTP: một request, body nhiều phần, một phản hồi

### 3.1. Dữ liệu nằm trong scope HTTP

Một scope dùng trong fixture có thể mang các trường sau:

```python
http_scope = {
    "type": "http",
    "asgi": {"version": "3.0", "spec_version": "2.0"},
    "http_version": "1.1",
    "method": "POST",
    "scheme": "http",
    "path": "/inspect",
    "raw_path": b"/inspect",
    "root_path": "",
    "query_string": b"source=demo",
    "headers": [
        (b"host", b"offline.test"),
        (b"content-type", b"text/plain; charset=utf-8"),
    ],
    "server": ("offline.test", 80),
    "client": ("127.0.0.1", 50000),
}
```

Các chi tiết đáng chú ý:

- `method` là chuỗi như `"GET"` hoặc `"POST"`.
- `path` là đường dẫn dạng chuỗi đã được giải mã; `raw_path`, nếu server cung cấp, giữ đường dẫn gốc dạng bytes, không gồm query string.
- `query_string` là bytes, không chứa dấu `?` ở đầu.
- `headers` là danh sách các cặp bytes. Không tùy tiện đổi toàn bộ thành dictionary: header có thể lặp và việc giữ các giá trị riêng biệt có ý nghĩa.
- `root_path` hỗ trợ trường hợp ứng dụng được gắn dưới một tiền tố đường dẫn.
- Một số trường như `raw_path`, thông tin client/server hoặc `state` có thể không có đầy đủ trong mọi môi trường. Chỉ dựa vào các trường đã được giao diện hoặc cấu hình triển khai bảo đảm.

`asgi.version` mô tả giao diện ASGI; `asgi.spec_version` trong scope HTTP/WebSocket mô tả phiên bản đặc tả con HTTP/WebSocket mà server hỗ trợ. Hai giá trị không phải phiên bản Python, phiên bản HTTP hay phiên bản thư viện framework.

### 3.2. Body đến qua nhiều `http.request`

Thông điệp body có dạng:

```python
{
    "type": "http.request",
    "body": b"hello ",
    "more_body": True,
}
```

Sau đó có thể đến:

```python
{
    "type": "http.request",
    "body": b"ASGI",
    "more_body": False,
}
```

Ứng dụng ghép được `b"hello ASGI"`. `more_body=False`, hoặc không có trường này, đánh dấu phần cuối body. `body` có thể rỗng; rỗng không tự đồng nghĩa đã kết thúc nếu `more_body=True`.

Server đã xử lý framing truyền tải HTTP, chẳng hạn giải mã transfer encoding `chunked`, trước khi đưa các phần body cho ứng dụng. Điều đó không có nghĩa server tự giải mã JSON, tự chuyển bytes thành chuỗi hay tự giải nén mọi content encoding. Những việc này thuộc tầng ứng dụng hoặc middleware phù hợp.

Với tệp lớn, nên xử lý từng phần hoặc ghi dần đến nơi lưu trữ thay vì gom không giới hạn vào RAM. Nếu gom để phân tích JSON, vẫn cần giới hạn kích thước. Ranh giới phần body do server quyết định không phải ranh giới bản ghi nghiệp vụ.

### 3.3. Phản hồi: start trước, body sau

Phản hồi HTTP cơ bản gồm:

```python
await send({
    "type": "http.response.start",
    "status": 200,
    "headers": [(b"content-type", b"text/plain; charset=utf-8")],
})
await send({
    "type": "http.response.body",
    "body": b"OK",
    "more_body": False,
})
```

`status` là số nguyên. Body và tên/giá trị header ở đây là bytes, không phải `str`. Tên header phản hồi phải ở dạng chữ thường theo đặc tả ASGI HTTP.

Ứng dụng gửi `http.response.start` một lần. Sau đó có thể gửi nhiều `http.response.body`; các phần trước dùng `more_body=True`, phần cuối dùng `False` hoặc bỏ trường này. Trong luồng cơ bản không dùng trailer, phần cuối kết thúc phản hồi. Trailer là khả năng bổ sung cần xử lý theo đặc tả và hỗ trợ của server, không nằm trong ví dụ này.

```text
Server -> App: http.request (more_body=True)
Server -> App: http.request (more_body=False)
App -> Server: http.response.start
App -> Server: http.response.body (more_body=True)
App -> Server: http.response.body (more_body=False)
App kết thúc lần gọi xử lý request
```

Streaming HTTP vẫn là HTTP. Ví dụ Server-Sent Events có thể giữ một phản hồi mở lâu và gửi nhiều phần body, nhưng không vì thế trở thành WebSocket. Lifespan cũng không thay thế cơ chế streaming này.

### 3.4. Ngắt kết nối HTTP

`http.disconnect` cho biết kết nối đã đóng hoặc phía server không còn xem cuộc hội thoại HTTP đó là đang mở. Nó không phải một phần body và không có nghĩa người dùng đã gửi body rỗng.

Ứng dụng đọc body có thể gặp disconnect trước khi đọc xong. Ứng dụng streaming có thể cần đồng thời theo dõi disconnect để dừng công việc không còn người nhận. Với máy chủ hỗ trợ hành vi tương ứng trong đặc tả, `send()` sau khi kết nối đóng có thể phát sinh lớp con của `OSError`.

Do có cạnh tranh thời điểm, một task gửi có thể nhận lỗi trước khi task nhận thấy `http.disconnect`. Đừng giả định luôn có thứ tự cố định “nhận disconnect rồi mọi send mới thất bại”. Cũng không nên coi một lần `await send()` thành công là bằng chứng người dùng đã đọc dữ liệu.

## 4. WebSocket: handshake rồi trao đổi hai chiều

### 4.1. Scope WebSocket và sự kiện mở đầu

Scope WebSocket có `type="websocket"`, cùng các trường đường dẫn, query string, headers và danh sách `subprotocols` do client đề nghị. Scheme thường là `ws` hoặc `wss`. Không có chuỗi body HTTP cần ghép theo `more_body`.

Sự kiện đầu vào mở đầu là:

```python
{"type": "websocket.connect"}
```

Đây mới là đề nghị kết nối. Ứng dụng phải quyết định chấp nhận hoặc từ chối trước khi trao đổi dữ liệu WebSocket.

```python
await send({"type": "websocket.accept"})
```

Nếu cần subprotocol, ứng dụng chọn một giá trị phù hợp trong các giá trị client đề nghị và đặt vào trường `subprotocol` của `websocket.accept`. Không tự thêm header `sec-websocket-protocol` vào danh sách headers để thay thế trường này.

Có thể từ chối trước khi accept bằng `websocket.close`. Theo luồng chuẩn, server từ chối handshake bằng phản hồi HTTP 403; client chưa bước vào phiên WebSocket nên không nên kỳ vọng nhận một close frame WebSocket với mã do ứng dụng đặt. Việc trả phản hồi HTTP tùy biến trong giai đoạn này cần khả năng mở rộng từ chối handshake mà server hỗ trợ.

### 4.2. Tin nhắn sau khi chấp nhận

Sau accept, ứng dụng nhận các thông điệp:

```python
{"type": "websocket.receive", "text": "xin chao"}
{"type": "websocket.receive", "bytes": b"abc"}
```

Một tin nhắn dữ liệu dùng `text` hoặc `bytes`. Khi kiểm tra, dùng `is not None`, không dùng kiểm tra truthiness để phân loại. Chuỗi rỗng `""` và bytes rỗng `b""` vẫn là dữ liệu hợp lệ.

```python
text_value = event.get("text")
bytes_value = event.get("bytes")

if text_value is not None:
    await send({"type": "websocket.send", "text": text_value})
elif bytes_value is not None:
    await send({"type": "websocket.send", "bytes": bytes_value})
```

Thông điệp `websocket.send` phải cung cấp đúng một dạng dữ liệu, không gửi cả `text` lẫn `bytes` có giá trị cùng lúc. Khung dữ liệu bị phân mảnh ở tầng WebSocket được server ráp thành thông điệp cho ứng dụng. Cơ chế ping/pong của giao thức cũng thuộc trách nhiệm server; không nhầm nó với thông điệp heartbeat nghiệp vụ do ứng dụng tự thiết kế.

### 4.3. Đóng phiên và disconnect

Hai hướng kết thúc cần phân biệt:

```python
# Ứng dụng chủ động yêu cầu đóng một phiên đã accept.
await send({"type": "websocket.close", "code": 1000})
```

```python
# Ứng dụng được thông báo rằng phiên đã đóng.
{"type": "websocket.disconnect", "code": 1000}
```

`websocket.close` đi từ app đến server. `websocket.disconnect` đi từ server đến app. Chúng không phải hai tên thay thế cho cùng một lệnh.

Sau disconnect, thoát vòng lặp nhận và dọn tài nguyên gắn với phiên: đăng ký kênh, task gửi cập nhật, hàng đợi riêng. Không cố gửi thêm tin nhắn trên phiên đã đóng. Nếu ứng dụng có hai task độc lập cho nhận và gửi, khi một task kết thúc phải phối hợp dừng task còn lại, tránh để task tiếp tục giữ tham chiếu đến phiên.

```text
Server -> App: websocket.connect
App -> Server: websocket.accept
Server -> App: websocket.receive (text)
App -> Server: websocket.send (text)
Server -> App: websocket.receive (bytes)
App -> Server: websocket.send (bytes)
Server -> App: websocket.disconnect
App dọn tài nguyên phiên và trả về
```

WebSocket không buộc phải trả lời một tin nhắn ngay sau mỗi lần nhận. Server có thể chủ động gửi cập nhật nghiệp vụ trên phiên đã mở. Đổi lại, ứng dụng phải kiểm soát hàng đợi, client chậm và quyền truy cập trong suốt thời gian sống của phiên, không chỉ ở thời điểm handshake.

### 4.4. Ranh giới triển khai cần nhớ

- Xác thực, kiểm tra quyền và chính sách Origin thuộc thiết kế ứng dụng. Việc chấp nhận handshake không tự chứng minh client được phép đọc mọi kênh dữ liệu.
- Không dùng bộ nhớ một worker làm hệ thống phát tin toàn cụm. Các worker không tự chia sẻ danh sách WebSocket; bài toán nhiều worker thường cần tầng phân phối thông điệp dùng chung.
- Giới hạn kích thước tin nhắn, độ dài hàng đợi và thời gian không hoạt động phải rõ ràng. `await send()` giúp phối hợp điều tiết luồng, nhưng không thay thế các giới hạn tài nguyên đó.
- Các trường bổ sung, chẳng hạn `reason` trên một số thông điệp, phụ thuộc phiên bản đặc tả con. Đọc `scope["asgi"]` và khả năng mở rộng đã công bố trước khi phụ thuộc vào tính năng mới. Ví dụ trong bài chỉ dùng tập thông điệp cơ bản.

## 5. Lifespan: quản lý tài nguyên theo vòng đời ứng dụng

### 5.1. Trình tự startup và shutdown

Luồng thành công:

```text
Server gọi app với scope type="lifespan"
Server -> App: lifespan.startup
App khởi tạo tài nguyên
App -> Server: lifespan.startup.complete
Server có thể bắt đầu phục vụ các cuộc hội thoại client
Ứng dụng xử lý HTTP và WebSocket trong giai đoạn phục vụ
Server ngừng nhận kết nối mới và xử lý việc dừng theo chính sách của nó
Server -> App: lifespan.shutdown
App đóng tài nguyên
App -> Server: lifespan.shutdown.complete
App trả về
```

Các thông điệp chính:

| Chiều | Loại thông điệp | Ý nghĩa |
|---|---|---|
| Server → App | `lifespan.startup` | Yêu cầu chuẩn bị tài nguyên |
| App → Server | `lifespan.startup.complete` | Tài nguyên cần thiết đã sẵn sàng |
| App → Server | `lifespan.startup.failed` | Khởi tạo thất bại, không nên tiếp tục khởi động ứng dụng |
| Server → App | `lifespan.shutdown` | Yêu cầu giải phóng tài nguyên |
| App → Server | `lifespan.shutdown.complete` | Dọn tài nguyên đã hoàn tất |
| App → Server | `lifespan.shutdown.failed` | Quá trình dừng gặp lỗi |

Hai thông điệp `*.failed` có thể kèm `message` là chuỗi mô tả lỗi. Thông tin này phục vụ log vận hành, không phải phản hồi HTTP trực tiếp cho client. Tránh đưa mật khẩu hoặc chuỗi kết nối chứa bí mật vào message.

Trả về từ hàm mà không gửi `startup.complete` không tương đương “đã sẵn sàng”. Với ứng dụng có hỗ trợ lifespan, cần gửi kết quả startup rõ ràng. Nếu khởi tạo bắt buộc thất bại, gửi `lifespan.startup.failed` thay vì báo complete rồi hy vọng request đầu tiên tự sửa được.

ASGI có cơ chế tương thích cho ứng dụng không hỗ trợ lifespan: server có thể tiếp tục mà không phát thêm sự kiện lifespan khi phát hiện ứng dụng không hỗ trợ giao thức này qua lỗi. Vì vậy, không dựa vào một exception tùy ý để bảo đảm server luôn dừng khởi động. Cấu hình server và thông điệp thất bại tường minh cần phù hợp với yêu cầu sẵn sàng của ứng dụng.

### 5.2. Không đồng nhất lifespan với một lần cho toàn hệ thống

Lifespan chạy theo event loop xử lý request. Trong cấu hình nhiều process worker, mỗi worker có vòng đời và tài nguyên riêng; trong cấu hình nhiều luồng/event loop, cũng phải tôn trọng ranh giới vòng lặp tương ứng.

Ví dụ, bốn worker, mỗi worker mở một pool tối đa năm kết nối, có thể tạo tổng mức tối đa hai mươi kết nối cho các pool này. Đây là phép tính theo cấu hình minh họa, không phải bảo đảm về số kết nối thực tế đang mở. Pool có thể mở lười, có giới hạn tối thiểu hoặc chịu giới hạn từ cơ sở dữ liệu.

Phù hợp với lifespan:

- Mở pool cơ sở dữ liệu gắn với event loop của worker.
- Tạo HTTP client bất đồng bộ để tái sử dụng kết nối.
- Nạp cấu hình hoặc mô hình cần thiết trước khi nhận tải.
- Khởi động tác vụ nền có cơ chế quản lý, hủy và chờ kết thúc rõ ràng.
- Đóng các tài nguyên trên khi shutdown.

Không phù hợp để mặc định đặt trong lifespan:

- Một migration chỉ được phép chạy một lần cho toàn đợt phát hành mà không có cơ chế điều phối.
- Một tác vụ định kỳ “duy nhất toàn cụm” nhưng lại khởi động giống nhau ở mọi worker.
- Công việc dài không có giới hạn dừng, khiến shutdown không bao giờ hoàn tất.

Đưa một câu lệnh vào startup không làm nó có tính duy nhất toàn hệ thống. Cần phân biệt khởi tạo tài nguyên của worker với công việc triển khai dùng chung.

### 5.3. `scope["state"]` và bản sao nông

Nếu server hỗ trợ namespace trạng thái lifespan, nó cung cấp dictionary `scope["state"]` để ứng dụng lưu tài nguyên cần dùng về sau. Khi tạo scope xử lý request/kết nối, server truyền bản sao nông của namespace đó.

Giả sử lifespan lưu:

```python
scope["state"]["resources"] = {"ready": True}
```

Tại một handler, `scope["state"]` có thể là dictionary khác, nhưng giá trị `resources` vẫn tham chiếu đến cùng đối tượng bên trong:

```text
state của lifespan  ----[resources]----+
                                      v
                              {"ready": True}
                                      ^
state của request   ----[resources]----+
```

Hệ quả:

1. Gán khóa cấp ngoài mới trong state của một request không có nghĩa các request khác đều thấy khóa mới đó.
2. Sửa đối tượng mutable dùng chung bên trong có thể ảnh hưởng các handler khác.
3. Pool dùng chung phải an toàn cho cách truy cập đồng thời dự kiến. Dữ liệu riêng của request, như người dùng hiện tại hoặc giao dịch đang mở, không nên nhét vào đối tượng dùng chung đó.
4. `state` không phải bộ nhớ chia sẻ giữa các process. Nó cũng không biến đối tượng gắn với event loop này thành đối tượng có thể dùng ở event loop khác.

Hỗ trợ namespace này là tùy chọn của server. Nếu ứng dụng phụ thuộc vào nó, xác minh hỗ trợ hoặc dùng cơ chế quản lý tài nguyên tương đương mà framework bảo đảm. Không lấy `.get("state", {})`, ghi tài nguyên vào dictionary tạm rồi tưởng rằng server sẽ truyền tài nguyên ấy đi.

### 5.4. Shutdown không phải bảo đảm lưu dữ liệu cuối cùng

Graceful shutdown cho ứng dụng cơ hội dọn dẹp, nhưng tiến trình có thể bị dừng đột ngột hoặc vượt quá thời hạn cho phép. Không đợi đến lifespan shutdown mới lưu toàn bộ trạng thái nghiệp vụ quan trọng. Ghi bền dữ liệu theo giao dịch hoặc theo cơ chế lưu trữ phù hợp trong quá trình xử lý.

Khi dùng tác vụ nền, cần quyết định thứ tự: ngừng nhận việc mới, dừng hoặc hoàn tất việc đang làm, chờ các task kết thúc, rồi đóng tài nguyên mà chúng còn sử dụng. Đóng pool trước khi task đang chạy kết thúc thường tạo lỗi khó phân biệt với lỗi kết nối thật.

## 6. Sản phẩm mẫu: ứng dụng ASGI và fixture ngoại tuyến

**Kịch bản đầu-cuối:** Một công cụ học giao thức cần ghi nhận số bytes của yêu cầu `POST /inspect`, lặp lại dữ liệu của phiên `/echo` và đánh dấu tài nguyên trong bộ nhớ khi startup/shutdown. Toàn bộ đầu vào do fixture cung cấp; không có client mạng hoặc dịch vụ thật. Các phần mã ở mục 6 và 7 hợp thành một tệp Python dùng thư viện chuẩn, từ ứng dụng đến bộ điều khiển và assertion đầu ra.

| Đầu vào cụ thể | Đầu ra kỳ vọng |
|---|---|
| HTTP: `b"hello "`, `b"ASGI"`, phần cuối có `more_body=False` | Một response status 200; JSON có method POST, path /inspect, body_bytes 10 |
| WebSocket: connect, text `"xin chao"`, bytes `b"abc"`, text rỗng `""`, disconnect | Một accept, ba thông điệp echo đúng kiểu dữ liệu; không gửi sau disconnect |
| Lifespan: startup rồi shutdown, có dictionary state | Startup complete rồi shutdown complete; tài nguyên cuối cùng có ready=False |

Ví dụ sau minh họa luồng bình thường của cả ba loại scope. Nhánh HTTP giới hạn body ở 64 KiB; nhánh WebSocket lặp lại tin nhắn; nhánh lifespan chỉ tạo và đóng một tài nguyên giả trong bộ nhớ. Đây không phải ứng dụng sản xuất, không thực hiện xác thực hay kết nối dịch vụ ngoài.

```python
import json

MAX_BODY_BYTES = 64 * 1024


async def send_json(send, status, data):
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
        ],
    })
    await send({
        "type": "http.response.body",
        "body": body,
        "more_body": False,
    })


async def handle_http(scope, receive, send):
    body = bytearray()
    while True:
        event = await receive()
        event_type = event["type"]

        if event_type == "http.disconnect":
            return
        if event_type != "http.request":
            raise RuntimeError("Unexpected event for HTTP scope")

        chunk = event.get("body", b"")
        if len(body) + len(chunk) > MAX_BODY_BYTES:
            await send_json(send, 413, {"error": "body_too_large"})
            return
        body.extend(chunk)

        if not event.get("more_body", False):
            break

    await send_json(send, 200, {
        "method": scope["method"],
        "path": scope["path"],
        "body_bytes": len(body),
    })


async def handle_websocket(scope, receive, send):
    event = await receive()
    if event["type"] != "websocket.connect":
        raise RuntimeError("Expected websocket.connect")

    await send({"type": "websocket.accept"})
    while True:
        event = await receive()
        if event["type"] == "websocket.disconnect":
            return
        if event["type"] != "websocket.receive":
            raise RuntimeError("Unexpected event for WebSocket scope")

        if event.get("text") is not None:
            await send({
                "type": "websocket.send",
                "text": event["text"],
            })
        elif event.get("bytes") is not None:
            await send({
                "type": "websocket.send",
                "bytes": event["bytes"],
            })
        else:
            raise RuntimeError("Expected text or bytes")


async def handle_lifespan(scope, receive, send):
    event = await receive()
    if event["type"] != "lifespan.startup":
        raise RuntimeError("Expected lifespan.startup")

    # Tài nguyên giả, không có socket hay cơ sở dữ liệu thực.
    resources = {"ready": True}
    if "state" in scope:
        scope["state"]["resources"] = resources
    await send({"type": "lifespan.startup.complete"})

    event = await receive()
    if event["type"] != "lifespan.shutdown":
        raise RuntimeError("Expected lifespan.shutdown")

    resources["ready"] = False
    await send({"type": "lifespan.shutdown.complete"})


async def app(scope, receive, send):
    scope_type = scope["type"]
    if scope_type == "http":
        await handle_http(scope, receive, send)
    elif scope_type == "websocket":
        await handle_websocket(scope, receive, send)
    elif scope_type == "lifespan":
        await handle_lifespan(scope, receive, send)
    else:
        raise RuntimeError(f"Unsupported scope type: {scope_type}")
```

### Phân tích thiết kế và trường hợp biên

- Dispatcher xét `scope["type"]` trước. Không truy cập `scope["method"]` hoặc `scope["path"]` khi chưa biết đang xử lý HTTP/WebSocket.
- Nhánh HTTP chỉ đếm bytes, không giả định body là UTF-8 hay JSON. Nếu body quá lớn, nó trả 413 và dừng đọc; khi triển khai cần hiểu chính sách server về phần request còn lại và khả năng tái sử dụng kết nối.
- Chuỗi WebSocket rỗng là trường hợp biên của sản phẩm: dùng `is not None` để vẫn echo `""` thay vì bỏ mất dữ liệu. Nhánh WebSocket không có task gửi độc lập nên luồng đóng đơn giản. Với nhiều task, cần quản lý hủy và dọn tài nguyên đồng bộ.
- Lifespan ở đây chỉ minh họa đường đi thành công với dictionary. Khi thay bằng tài nguyên thật, cần xử lý startup thất bại, tài nguyên khởi tạo dở dang, lỗi shutdown và hủy task bằng cơ chế dọn dẹp phù hợp.
- Không có lời gọi `asyncio.run()` bên trong ứng dụng. Event loop thuộc quyền quản lý của ASGI server hoặc bộ điều khiển fixture ở ngoài.
- Không bắt mọi exception rồi trả JSON. JSON qua `http.response.*` chỉ hợp lệ cho scope HTTP; xử lý lỗi WebSocket và lifespan phải dùng giao thức tương ứng.

## 7. Fixture ngoại tuyến: quan sát đúng thông điệp, không mở mạng

Có thể kiểm tra sự khác nhau giữa các giao thức bằng cách cung cấp sẵn danh sách sự kiện cho `receive()` và thu thập những gì ứng dụng gửi. Đây là kiểm tra hợp đồng ở biên ASGI, không phải kiểm tra wire protocol của HTTP/WebSocket.

Fixture sau chỉ dành cho ứng dụng minh họa ở trên. Đầu vào là những cuộc hội thoại bình thường, mỗi ca có tối đa 12 sự kiện đầu vào và 12 thông điệp đầu ra; bộ đếm chặn việc gửi vượt giới hạn. Thời hạn chờ hỗ trợ phát hiện coroutine bị treo khi đang nhường quyền cho event loop, không phải cơ chế cô lập mã tùy ý hay ngắt được mọi vòng lặp CPU.

```python
import asyncio
from collections import deque


async def run_fixture(scope, incoming):
    if len(incoming) > 12:
        raise ValueError("Fixture input is limited to 12 events")
    pending = deque(dict(event) for event in incoming)
    sent = []

    async def receive():
        if not pending:
            raise AssertionError("App received beyond fixture transcript")
        return pending.popleft()

    async def send(message):
        if len(sent) >= 12:
            raise AssertionError("Fixture output limit exceeded")
        sent.append(dict(message))

    await asyncio.wait_for(app(scope, receive, send), timeout=1.0)
    assert not pending, "App left expected fixture events unread"
    return sent
```

Các message trong ca dưới đây chỉ có giá trị chuỗi, bytes, số và cờ đơn giản. Việc sao chép dictionary nông trong bộ thu là đủ cho ví dụ vì ứng dụng không sửa lại các message đã gửi. Không dùng cách này như một công cụ thu thập tổng quát cho dữ liệu mutable tùy ý.

### 7.1. Ca HTTP: hai phần body thuộc cùng request

```python
async def check_http():
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/inspect",
        "raw_path": b"/inspect",
        "root_path": "",
        "query_string": b"",
        "headers": [(b"host", b"offline.test")],
        "server": ("offline.test", 80),
        "client": ("127.0.0.1", 50000),
    }
    sent = await run_fixture(scope, [
        {"type": "http.request", "body": b"hello ", "more_body": True},
        {"type": "http.request", "body": b"ASGI", "more_body": False},
    ])

    assert [event["type"] for event in sent] == [
        "http.response.start", "http.response.body",
    ]
    assert sent[0]["status"] == 200
    assert json.loads(sent[1]["body"]) == {
        "method": "POST", "path": "/inspect", "body_bytes": 10,
    }
    assert sent[1]["more_body"] is False
```

Kết quả cần suy ra trước khi xem assertion: `b"hello "` có 6 bytes và `b"ASGI"` có 4 bytes, tổng 10 bytes. Chỉ có một `http.response.start`, không có phản hồi riêng cho mỗi phần body.

### 7.2. Ca WebSocket: accept một lần, gửi nhiều tin nhắn

```python
async def check_websocket():
    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0", "spec_version": "2.0"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": "/echo",
        "raw_path": b"/echo",
        "root_path": "",
        "query_string": b"",
        "headers": [(b"host", b"offline.test")],
        "subprotocols": [],
        "server": ("offline.test", 80),
        "client": ("127.0.0.1", 50001),
    }
    sent = await run_fixture(scope, [
        {"type": "websocket.connect"},
        {"type": "websocket.receive", "text": "xin chao"},
        {"type": "websocket.receive", "bytes": b"abc"},
        {"type": "websocket.receive", "text": ""},
        {"type": "websocket.disconnect", "code": 1000},
    ])

    assert sent == [
        {"type": "websocket.accept"},
        {"type": "websocket.send", "text": "xin chao"},
        {"type": "websocket.send", "bytes": b"abc"},
        {"type": "websocket.send", "text": ""},
    ]
```

Không có `http.response.start`. Không gửi thêm `websocket.close` để “trả lời” `websocket.disconnect`: phiên đã được thông báo đóng, handler chỉ cần kết thúc và dọn tài nguyên của nó.

### 7.3. Ca lifespan: startup và shutdown trong cùng lần gọi

```python
async def check_lifespan():
    state = {}
    scope = {
        "type": "lifespan",
        "asgi": {"version": "3.0", "spec_version": "2.0"},
        "state": state,
    }
    sent = await run_fixture(scope, [
        {"type": "lifespan.startup"},
        {"type": "lifespan.shutdown"},
    ])

    assert sent == [
        {"type": "lifespan.startup.complete"},
        {"type": "lifespan.shutdown.complete"},
    ]
    assert state["resources"]["ready"] is False
```

Fixture này kiểm tra thứ tự hai thông điệp và trạng thái sau shutdown. Nó đưa startup và shutdown liên tiếp, không mô phỏng server chờ startup thành công rồi chạy request ở giữa. Do đó nó không chứng minh tài nguyên đã được chuyển vào scope của request, không kiểm tra tác vụ nền và không chứng minh khả năng graceful shutdown của một server cụ thể.

Ba coroutine kiểm tra có thể được gọi bởi test runner bất đồng bộ trong dự án. Chúng dùng chung định nghĩa `app`, `json`, `asyncio` và `run_fixture` ở các khối trước; không cần host hay dịch vụ ngoài. Khi tích hợp thật, bổ sung kiểm tra trên server và framework đã chọn, nhưng không nhầm kết quả fixture với bằng chứng mạng hay cấu hình triển khai đã đúng.

Để ghép thành sản phẩm có điểm vào hoàn chỉnh, đặt các khối định nghĩa Python ở mục 6 và 7 trong cùng tệp theo thứ tự trình bày; khối `http_scope` ở mục 3 chỉ là minh họa, không bắt buộc. Cuối tệp thêm bộ điều khiển sau. Dòng in là kết quả kỳ vọng khi cả ba nhóm assertion đều đạt; không phải kết luận đã kiểm thử server thật.

```python
async def main():
    await check_http()
    await check_websocket()
    await check_lifespan()
    print("3 fixture: PASS")


if __name__ == "__main__":
    asyncio.run(main())
```

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `KeyError: 'method'` lúc startup | Coi mọi scope là HTTP nên đọc trường không tồn tại; startup không hoàn tất | Phân nhánh theo `scope["type"]` trước khi đọc method/path |
| Server báo loại message không hợp lệ | Gửi `http.response.*` trong scope WebSocket/lifespan; cuộc hội thoại không nhận được kết quả hợp lệ | Dùng `websocket.close` khi đóng phiên hoặc `lifespan.startup.failed` khi startup thất bại, thay vì JSON HTTP |
| Body HTTP bị thiếu | Chỉ gọi `receive()` một lần nên bỏ phần body sau | Lặp đến `more_body=False`, giới hạn tổng bytes và thoát riêng khi gặp disconnect |
| WebSocket không vào phiên dữ liệu | Không phản hồi `websocket.connect` nên handshake chưa được quyết định | Nhận connect rồi gửi một accept hoặc close trước khi trao đổi dữ liệu |
| Mất tin nhắn rỗng | `if event.get("text")` coi `""` là không có; nội dung hợp lệ bị bỏ | Dùng `event.get("text") is not None`; kiểm tra bytes tương tự |
| Worker bắt đầu nhưng API lỗi thiếu pool | Lifespan bị tắt hoặc báo sẵn sàng quá sớm; handler dùng tài nguyên chưa tồn tại | Kiểm tra cấu hình lifespan; chỉ gửi startup.complete sau khi mở xong tài nguyên bắt buộc, thất bại thì gửi startup.failed |
| Công việc định kỳ bị chạy nhiều lần | Coi lifespan là singleton toàn cụm nên mỗi worker tạo thêm một lịch chạy | Điều phối tác vụ toàn cụm riêng; chỉ để lifespan quản lý tài nguyên của từng worker |
| Request này thấy dữ liệu của request khác | Đặt trạng thái cá nhân vào đối tượng mutable dùng chung; bản sao nông không cách ly dữ liệu đó | Giữ pool trong state dùng chung, nhưng để người dùng/giao dịch hiện tại trong ngữ cảnh riêng của request |
| Task gửi WebSocket vẫn chạy sau khi đóng | Chỉ thoát task nhận; task gửi tiếp tục giữ phiên và tài nguyên | Phối hợp hủy hoặc báo dừng, chờ task gửi kết thúc rồi giải phóng tài nguyên phiên |

Khi chẩn đoán, log loại scope, loại sự kiện và trạng thái chuyển tiếp là đủ cho bước đầu. Không cần ghi toàn bộ header xác thực, body hay nội dung WebSocket. Log phải giúp nhìn thấy trình tự mà không làm lộ dữ liệu người dùng.

## 9. Chọn đúng cơ chế trong ứng dụng Python

### Tình huống A: API tạo đơn hàng

Client gửi JSON, chờ mã đơn hàng rồi kết thúc. Chọn HTTP. Handler đọc body, kiểm tra dữ liệu, thực hiện giao dịch cơ sở dữ liệu và trả phản hồi. Pool có thể được mở ở lifespan, nhưng mỗi giao dịch vẫn thuộc công việc của request; không dùng một giao dịch đang mở chung cho mọi request.

### Tình huống B: bảng điều khiển nhận tiến độ và gửi lệnh tạm dừng

Khi client và server đều cần chủ động gửi thông điệp trong một phiên, WebSocket là lựa chọn phù hợp. Thiết kế thêm xác thực, quyền theo phiên, giới hạn hàng đợi và cách khôi phục trạng thái sau kết nối lại. Nếu chỉ cần server đẩy tiến độ một chiều, hãy cân nhắc streaming HTTP như SSE thay vì mặc định chọn WebSocket.

### Tình huống C: tạo HTTP client tái sử dụng kết nối

Đây là công việc lifecycle. Tạo client bất đồng bộ trong startup của đúng event loop, đưa nó đến các handler bằng cơ chế trạng thái được hỗ trợ và đóng khi shutdown. Không tạo client mới cho mỗi tin nhắn WebSocket nếu mục tiêu là tái sử dụng tài nguyên; cũng không tùy tiện tạo từ thời điểm import nếu thư viện yêu cầu event loop đang chạy.

### Tình huống D: gửi email sau khi trả HTTP 202

Không coi việc trả phản hồi là bằng chứng tác vụ nền đã hoàn tất. Với công việc cần bảo đảm thực thi qua khởi động lại hoặc nhiều worker, cần hàng đợi bền và worker xử lý phù hợp. Lifespan có thể quản lý kết nối đến hàng đợi, nhưng không tự cung cấp độ bền, cơ chế thử lại hay tính duy nhất cho công việc.

## Bài thực hành

Bốn bài độc lập dưới đây chỉ dùng dữ liệu và transcript ngoại tuyến có giới hạn; không mở cổng hoặc gọi dịch vụ ngoài.

1. **HTTP cơ bản:** Với scope HTTP có method `POST`, path `/count`, raw_path `b"/count"` và các trường còn lại như ca 7.1, nhận lần lượt `http.request` chứa `b"Py"`/more_body=True, `b""`/more_body=True, `b"thon"`/more_body=False. Dùng logic mục 6, viết thứ tự loại thông điệp đầu ra, status và nội dung JSON đã giải mã. Chỉ rõ lúc nào được kết thúc đọc.
2. **Biên WebSocket:** Một scope WebSocket nhận đúng bốn sự kiện: connect, receive với `text=""`, receive với `bytes=b""`, disconnect mã 1000. Viết toàn bộ danh sách thông điệp gửi ra bởi handler mẫu và một assertion phát hiện lỗi bỏ mất dữ liệu rỗng. Không thêm sự kiện mạng khác.
3. **Phạm vi state:** Cho `state={"resources": {"ready": True}}`, tạo `r1=state.copy()`, `r2=state.copy()`; sau đó gán `r1["tag"]="r1"` và `r1["resources"]["ready"]=False`. Viết giá trị cuối của `state`, `r1`, `r2`; giải thích chỗ nào dùng chung. Đề xuất nơi lưu mã người dùng của một request để không lẫn giữa hai request.
4. **Thiết kế tổng hợp:** Thiết kế hợp đồng cho ứng dụng giả lập trên một event loop, có cờ cấu hình `resource_ok`. Startup chỉ báo sẵn sàng khi cờ là True; khi False phải báo thất bại và server không phục vụ các ca client. Trường hợp thành công nhận một HTTP POST /count với body rỗng kết thúc ngay, một WebSocket gồm connect → text rỗng → disconnect 1000, rồi shutdown. Đầu ra cần có bảng quyết định phân nhánh ba loại scope và năm tiêu chí Given–When–Then: startup thành công, startup thất bại, HTTP rỗng, WebSocket rỗng, shutdown. Nêu thông điệp đầu ra của từng tiêu chí, thời điểm tạo/đóng tài nguyên; không cần cài server.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Nhận đủ ba phần vì phần giữa rỗng nhưng more_body vẫn True. Gửi `http.response.start` status 200 rồi `http.response.body` với more_body=False; JSON giải mã là `{"method": "POST", "path": "/count", "body_bytes": 6}`. Độ dài là 2 + 0 + 4 bytes; không tạo phản hồi riêng cho mỗi phần.
2. Danh sách đầy đủ dưới đây chứa accept và hai lần echo. Dừng khi nhận disconnect vì phiên đã đóng; không gửi close để trả lời disconnect.

   ```python
   expected = [
       {"type": "websocket.accept"},
       {"type": "websocket.send", "text": ""},
       {"type": "websocket.send", "bytes": b""},
   ]
   assert sent == expected
   ```

   Assertion so sánh cả danh sách sẽ bắt việc mất một trong hai tin nhắn rỗng. Cách phân loại phải dùng `is not None` vì cả hai giá trị rỗng đều hợp lệ.
3. `state` và `r2` đều bằng `{"resources": {"ready": False}}`; `r1` bằng `{"resources": {"ready": False}, "tag": "r1"}`. Ba dictionary cấp ngoài khác nhau nhưng cùng tham chiếu dictionary resources, nên sửa ready ảnh hưởng cả ba, còn khóa tag chỉ có ở r1. Mã người dùng nên nằm trong ngữ cảnh riêng của request, không đặt trong resources dùng chung.
4. Một phương án hợp đồng:

   | scope.type | Nhánh | Ràng buộc |
   |---|---|---|
   | http | Đếm bytes và trả JSON | Chỉ đọc method/path sau phân nhánh; không quản lý startup ở đây |
   | websocket | Accept rồi echo đúng kiểu | Chỉ gửi dữ liệu sau accept, thoát khi disconnect |
   | lifespan | Tạo/đóng tài nguyên giả | Startup complete chỉ sau khi sẵn sàng; shutdown đóng trước khi complete |

   | Given | When | Then |
   |---|---|---|
   | resource_ok=True, chưa có tài nguyên | Nhận lifespan.startup | Tạo tài nguyên ready=True rồi gửi lifespan.startup.complete |
   | resource_ok=False | Nhận lifespan.startup | Gửi lifespan.startup.failed với message không chứa bí mật; không gửi startup.complete và không chạy ca client |
   | Startup thành công, HTTP POST /count | Nhận http.request body rỗng, more_body=False | Gửi response.start status 200 rồi response.body; JSON có method POST, path /count, body_bytes 0 |
   | Startup thành công, WebSocket chưa accept | Nhận connect, text rỗng, disconnect | Gửi websocket.accept rồi websocket.send có text=""; sau disconnect không gửi nữa |
   | Tài nguyên đã được tạo | Nhận lifespan.shutdown sau các ca client | Đóng tài nguyên, đặt ready=False rồi gửi lifespan.shutdown.complete |

   Phân nhánh giữ thông điệp đúng giao thức; điều kiện startup ngăn handler dùng tài nguyên chưa sẵn sàng. Đây là hợp đồng mở rộng cho bài tập, không phải hành vi thất bại đã có trong tài nguyên giả luôn thành công của sản phẩm mẫu.

</details>

## Câu hỏi tự kiểm tra

Trước khi xem phần đối chiếu, hãy trả lời:

1. Ba request HTTP đi qua cùng kết nối keep-alive tạo một hay ba scope HTTP?
2. Nhận `http.request` có `body=b""` và `more_body=True` có được kết luận body đã hết không?
3. Client gửi hai tin nhắn WebSocket sau một lần handshake. Có cần gửi hai lần `websocket.accept` không?
4. Có thể dùng `http.response.start` để báo startup thất bại không?
5. Hai worker cùng chạy lifespan startup. Một dictionary lưu ở `scope["state"]` có được tự động dùng chung giữa hai process không?
6. Fixture lifespan chỉ chứa startup rồi shutdown có chứng minh API dùng pool thành công không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ba scope. Scope HTTP gắn với request, không gắn với toàn bộ kết nối TCP.
2. Không. Phải xét `more_body`; phần dữ liệu rỗng chưa chắc là phần cuối.
3. Không. Accept thuộc giai đoạn thiết lập phiên. Hai tin nhắn được xử lý trong cùng scope đã mở.
4. Không. Dùng `lifespan.startup.failed`; message HTTP không hợp lệ trong scope lifespan.
5. Không. Namespace trạng thái và đối tượng Python thuộc phạm vi process/event loop tương ứng, không tạo bộ nhớ dùng chung toàn cụm.
6. Không. Nó chỉ kiểm tra một transcript vòng đời đơn giản. Cần phép kiểm tra khác có request trong giai đoạn tài nguyên đang sẵn sàng để xác nhận việc cấp tài nguyên cho handler.

</details>

## Checklist nghiệm thu

- [ ] Dispatcher kiểm tra scope.type trước khi đọc method/path hoặc gọi handler giao thức.
- [ ] HTTP đọc đủ các phần đến more_body=False, kể cả phần rỗng ở giữa.
- [ ] HTTP có giới hạn tổng bytes; disconnect trước khi đọc xong dẫn đến thoát, không bị coi là body rỗng.
- [ ] Response HTTP gửi start đúng một lần trước body; bytes và header phản hồi đúng dạng yêu cầu.
- [ ] WebSocket có quyết định handshake trước dữ liệu và chỉ gửi một kiểu text hoặc bytes mỗi thông điệp.
- [ ] Hai ca text rỗng và bytes rỗng không bị kiểm tra truthiness làm mất dữ liệu.
- [ ] Sau disconnect, handler kết thúc và các task của phiên được dừng/chờ nếu có.
- [ ] Startup chỉ báo complete khi tài nguyên bắt buộc sẵn sàng; nhánh lỗi dùng startup.failed, không dùng JSON HTTP.
- [ ] Tài nguyên event loop và dữ liệu riêng của request được tách; không coi state là bộ nhớ dùng chung đa process.
- [ ] Fixture có giới hạn sự kiện và đầu ra, kiểm tra transcript còn thừa; kết quả không bị diễn giải thành bảo đảm mạng/triển khai.

## Kết luận

Phân loại bằng `scope["type"]`, rồi tuân thủ bộ sự kiện và vòng đời của loại đó:

- **HTTP:** một request, body có thể nhiều phần, phản hồi gồm start và body.
- **WebSocket:** một phiên kéo dài, quyết định handshake trước khi trao đổi nhiều tin nhắn hai chiều, dọn tài nguyên khi đóng.
- **Lifespan:** startup và shutdown do server điều phối để quản lý tài nguyên của từng vòng đời ứng dụng, không phải route của client hay singleton toàn hệ thống.

Ba cơ chế bổ sung cho nhau. Một dịch vụ Python có thể dùng HTTP cho API, WebSocket cho tương tác trực tiếp và lifespan để quản lý các tài nguyên mà cả hai cần dùng.

## Tài liệu tham khảo

- [ASGI — Asynchronous Server Gateway Interface specification](https://asgi.readthedocs.io/en/stable/specs/main.html)
  Tra cứu giao diện ứng dụng, scope và hai callable receive/send để phân biệt loại cuộc hội thoại với loại sự kiện.
- [ASGI — HTTP & WebSocket specification](https://asgi.readthedocs.io/en/stable/specs/www.html)
  Tra cứu trường scope, chuỗi thông điệp HTTP/WebSocket, disconnect và khác biệt phiên bản đặc tả con.
- [ASGI — Lifespan specification](https://asgi.readthedocs.io/en/stable/specs/lifespan.html)
  Tra cứu startup/shutdown, thông điệp thất bại và cơ chế sao chép nông namespace state theo vòng đời event loop.
