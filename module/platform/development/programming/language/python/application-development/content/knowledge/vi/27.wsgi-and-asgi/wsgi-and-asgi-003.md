# Mô hình `scope`, `receive`, `send` và vòng đời kết nối của ASGI

> **Trọng tâm bài học:** Đọc ASGI như một hợp đồng sự kiện, trong đó `scope` xác định ngữ cảnh còn `receive` và `send` xác định hai hướng giao tiếp. **Nguyên tắc cốt lõi:** Luôn gắn thứ tự sự kiện và quyền sở hữu tài nguyên với đúng vòng đời HTTP, WebSocket hoặc lifespan, không đồng nhất chúng với kết nối TCP hay xác nhận nghiệp vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thời gian sống của `scope` HTTP, WebSocket và lifespan.
2. Đọc một chuỗi sự kiện và xác định bên tạo ra từng sự kiện.
3. Ghép thân HTTP đúng với `more_body`, không giả định mỗi lần `receive()` là một yêu cầu mới.
4. Giải thích các trạng thái kết nối, đóng kết nối và hủy tác vụ.
5. Đặt tài nguyên dùng chung và tài nguyên theo yêu cầu vào đúng vòng đời.
6. Thiết kế kiểm thử giao thức nhỏ, ngoại tuyến, dựa trên sự kiện thay vì dựa vào mạng thật.

## 1. ASGI giải quyết bài toán gì?

Một ứng dụng Python phục vụ web không trực tiếp nhận từng gói tin TCP. Máy chủ giao thức nhận kết nối, xử lý HTTP hoặc WebSocket rồi chuyển công việc sang ứng dụng bằng một giao diện thống nhất. Với ASGI, giao diện đó có ba thành phần:

Chữ ký coroutine có dạng `async def application(scope, receive, send)`; phần thân sẽ triển khai giao thức tương ứng.

- `scope` mô tả ngữ cảnh của một lần gọi ứng dụng.
- `receive` là hàm bất đồng bộ để lấy sự kiện đi vào ứng dụng.
- `send` là hàm bất đồng bộ để gửi sự kiện từ ứng dụng về máy chủ.

Trong quá trình xây dựng và phát hành ứng dụng Python, hiểu giao diện này giúp giải thích được nhiều hiện tượng mà chỉ nhìn vào hàm xử lý của framework sẽ khó thấy: vì sao một yêu cầu có nhiều phần thân, vì sao WebSocket giữ tài nguyên lâu, vì sao client đóng trang nhưng tác vụ vẫn chạy, hoặc vì sao kết nối cơ sở dữ liệu nên được mở và đóng theo vòng đời của từng tiến trình phục vụ.

Bài học tập trung vào hợp đồng giao tiếp và thứ tự sự kiện. Các đoạn mã chỉ minh họa trên dữ liệu hữu hạn trong bộ nhớ; không cần mở cổng mạng, kết nối dịch vụ thật hoặc chạy một máy chủ để theo dõi bài.

## 2. Hai lớp cần phân biệt: máy chủ và ứng dụng

```text
Client
  │ HTTP / WebSocket qua mạng
  ▼
Máy chủ ASGI
  │ chuyển giao thức thành scope và sự kiện
  ▼
Ứng dụng ASGI, middleware, framework
  │ logic nghiệp vụ, API, truy cập dữ liệu
  ▼
Cơ sở dữ liệu hoặc dịch vụ khác
```

Máy chủ ASGI chịu trách nhiệm về kết nối mạng và việc chuyển đổi giữa giao thức truyền tải với các từ điển sự kiện. Ứng dụng quyết định phản hồi, trạng thái nghiệp vụ và tài nguyên của mình. Framework thường bọc các từ điển này thành đối tượng request, response hoặc websocket, nhưng hợp đồng ở ranh giới máy chủ vẫn tồn tại.

So với một lời gọi WSGI thông thường, ASGI không chỉ nhận môi trường rồi trả một iterable phản hồi HTTP. Ứng dụng ASGI có thể chờ sự kiện đến và gửi sự kiện đi nhiều lần trong cùng một lời gọi. Điều này phù hợp với phản hồi truyền dần và WebSocket, bên cạnh HTTP thông thường.

Tuy nhiên, từ khóa `async` không tự biến thao tác đồng bộ thành không chặn. Một truy vấn cơ sở dữ liệu đồng bộ hoặc thao tác tính toán dài đặt trực tiếp trong coroutine vẫn có thể chặn event loop. Giao diện ASGI và chiến lược thực thi công việc là hai vấn đề liên quan nhưng không đồng nhất.

## 3. Hợp đồng gọi ứng dụng

### 3.1. Một lần gọi là một tác vụ có ngữ cảnh

Ở dạng ứng dụng ASGI hiện đại dùng trong bài, máy chủ gọi ứng dụng và chờ awaitable do nó trả về:

```python
await application(scope, receive, send)
```

Điều này không có nghĩa máy chủ chỉ phục vụ được một yêu cầu tại một thời điểm. Máy chủ có thể tạo nhiều tác vụ ứng dụng đồng thời trên một event loop; triển khai cũng có thể có nhiều tiến trình worker. Mỗi lần gọi có `scope`, luồng sự kiện nhận và luồng sự kiện gửi tương ứng.

Một đối tượng ứng dụng dùng chung có thể phục vụ nhiều lần gọi. Vì vậy, không lưu thân yêu cầu hiện tại hoặc người dùng hiện tại vào một thuộc tính dùng chung rồi mặc định rằng chỉ có một yêu cầu truy cập nó. Dữ liệu riêng của lần gọi nên nằm trong biến cục bộ hoặc ngữ cảnh được quản lý thích hợp.

### 3.2. Hướng đi của dữ liệu

| Thành phần | Bên cung cấp hoặc gọi | Ý nghĩa |
|---|---|---|
| `scope` | Máy chủ cung cấp khi gọi ứng dụng | Ngữ cảnh của lần gọi |
| `await receive()` | Ứng dụng gọi | Chờ một sự kiện từ máy chủ |
| `await send(message)` | Ứng dụng gọi | Giao một sự kiện cho máy chủ xử lý |
| `return` | Ứng dụng kết thúc coroutine | Kết thúc tác vụ ứng dụng, không phải một sự kiện giao thức |

`receive` và `send` là các callable, không phải hàng đợi công khai để ứng dụng tự truy cập. Một sự kiện là một từ điển có khóa `type`; ý nghĩa các khóa còn lại phụ thuộc loại sự kiện.

Không nhầm `scope["type"]` với `message["type"]`:

```python
scope["type"] == "http"                  # Loại ngữ cảnh
message["type"] == "http.request"        # Loại sự kiện nhận
message["type"] == "http.response.body"  # Loại sự kiện gửi
```

### 3.3. Phiên bản giao diện và phiên bản giao thức con

Trong `scope`, `asgi` có thể chứa các trường như:

```python
"asgi": {
    "version": "3.0",
    "spec_version": "2.0",
}
```

Đây là ví dụ cho một ngữ cảnh HTTP sử dụng tập tính năng cơ bản, không phải tuyên bố về phiên bản mới nhất của mọi máy chủ.

- `version` nói về phiên bản giao diện ASGI.
- `spec_version` nói về phiên bản đặc tả giao thức con mà máy chủ hỗ trợ cho ngữ cảnh đó.
- `http_version`, nếu có, lại mô tả giao thức HTTP của yêu cầu, chẳng hạn `"1.1"` hoặc `"2"`.

Không dùng một số phiên bản thay cho cả ba. Một máy chủ hỗ trợ giao diện ASGI không có nghĩa nó hỗ trợ mọi trường bổ sung của mọi phiên bản WebSocket hoặc mọi extension.

## 4. `scope`: ngữ cảnh sống trong bao lâu?

### 4.1. Đơn vị vòng đời không giống nhau

| `scope["type"]` | Đơn vị vòng đời | Kết thúc thông thường |
|---|---|---|
| `http` | Một yêu cầu HTTP | Ứng dụng hoàn tất xử lý yêu cầu và phản hồi |
| `websocket` | Một kết nối WebSocket, gồm cả giai đoạn thương lượng | Kết nối được từ chối hoặc phiên WebSocket kết thúc |
| `lifespan` | Vòng đời ứng dụng trên event loop phục vụ tương ứng | Hoàn tất shutdown |

Điểm dễ nhầm nhất: một kết nối TCP giữ sống có thể mang nhiều yêu cầu HTTP nối tiếp, nhưng mỗi yêu cầu vẫn có một HTTP scope riêng. Với HTTP/2, nhiều luồng yêu cầu có thể cùng đi trên một kết nối; không được đồng nhất kết nối mạng với một lần gọi ứng dụng HTTP.

Ngược lại, một WebSocket scope thường tồn tại qua nhiều thông điệp. Nhận thông điệp thứ hai không tạo một WebSocket scope mới.

### 4.2. Các trường HTTP thường gặp

| Trường | Dạng dữ liệu điển hình | Cách hiểu |
|---|---|---|
| `type` | `str` | `"http"` |
| `method` | `str` | Phương thức, chẳng hạn `"POST"` |
| `scheme` | `str` | Chẳng hạn `"http"` hoặc `"https"` |
| `path` | `str` | Đường dẫn Unicode đã được giải mã theo quy tắc của giao thức |
| `raw_path` | `bytes`, tùy chọn | Đường dẫn gốc dạng byte, không bao gồm query string |
| `query_string` | `bytes` | Phần truy vấn chưa được phân tích thành tham số |
| `headers` | Chuỗi cặp `bytes` | Tên và giá trị header, không phải từ điển chuỗi đơn giản |
| `root_path` | `str` | Tiền tố nơi ứng dụng được gắn, khi có |
| `client`, `server` | Thông tin địa chỉ, có thể không có giá trị | Không thay thế cho danh tính đã xác thực |

Header có thể lặp lại. Chuyển toàn bộ `headers` thành một từ điển thông thường có thể làm mất dữ liệu. Cũng không được giải mã mọi header bằng UTF-8 một cách máy móc; cách diễn giải cần phù hợp với trường header và thư viện HTTP đang dùng.

`scope` không chứa toàn bộ thân yêu cầu. Thân được chuyển qua các sự kiện `http.request`.

### 4.3. Scope không phải nơi lưu trạng thái toàn hệ thống

Các trường giao thức nên được xem là ngữ cảnh đầu vào. Middleware cần sửa ngữ cảnh nên tạo bản sao phù hợp trước khi chuyển tiếp để tránh thay đổi ngoài ý muốn. Sao chép nông một từ điển không tự sao chép các danh sách hoặc đối tượng bên trong nó.

Một số máy chủ hỗ trợ `scope["state"]` để chuyển trạng thái được chuẩn bị ở lifespan sang các scope yêu cầu. Cơ chế này có các điểm cần nhớ:

- Hỗ trợ namespace `state` là tùy chọn ở cấp máy chủ.
- Các scope yêu cầu nhận bản sao nông của namespace, không phải bản sao sâu của các pool hoặc client bên trong.
- Thay một khóa trong namespace cục bộ khác với thay đổi một đối tượng dùng chung được tham chiếu bởi khóa đó.
- Trạng thái này không tự được chia sẻ giữa các tiến trình worker.

Không lấy một ví dụ dùng `state` làm bằng chứng rằng mọi máy chủ đều hỗ trợ hoặc rằng nó là kho dữ liệu bền vững.

## 5. `receive`: chờ sự kiện, không phải đọc gói tin

`await receive()` trả về một sự kiện kế tiếp của ngữ cảnh hiện tại. Nó có thể tạm dừng coroutine trong khi event loop phục vụ công việc khác.

Ba điều không nên suy diễn:

1. Một sự kiện không tương ứng bắt buộc với một gói TCP.
2. Một sự kiện HTTP không nhất thiết chứa toàn bộ thân yêu cầu.
3. Một lần chờ `receive()` không có nghĩa ứng dụng sẽ nhận được mọi thay đổi kết nối ngay lập tức theo thời gian thực.

Máy chủ có thể đệm dữ liệu. Nếu ứng dụng không đọc tiếp, cơ chế kiểm soát luồng của máy chủ có thể làm chậm phía gửi. Chi tiết bộ đệm và thời gian chờ thuộc cấu hình triển khai, không phải lý do để ứng dụng giả định dữ liệu luôn có sẵn.

Một ngữ cảnh nên có một nơi sở hữu việc nhận sự kiện. Nếu hai tác vụ cùng gọi `receive()` mà không có thiết kế phân phối rõ ràng, tác vụ này có thể lấy mất sự kiện tác vụ kia đang chờ. Nếu cần vừa xử lý dữ liệu vừa theo dõi ngắt kết nối, nên có một bộ nhận trung tâm rồi phân phối sự kiện hoặc dùng cơ chế đã được framework thiết kế cho việc đó.

## 6. Vòng đời HTTP

### 6.1. Yêu cầu có thể đi vào thành nhiều phần

Một yêu cầu có thân `Python` có thể được chuyển thành hai sự kiện:

```python
{"type": "http.request", "body": b"Py", "more_body": True}
{"type": "http.request", "body": b"thon", "more_body": False}
```

`more_body=True` nghĩa là còn phải đọc thêm để hoàn tất thân. Giá trị `False`, hoặc không có khóa này, nghĩa là đây là phần cuối. `body` có thể là `b""`; một thân rỗng không đồng nghĩa với ngắt kết nối.

Máy chủ chịu trách nhiệm xử lý cách đóng khung HTTP, chẳng hạn tách phần thân khỏi cơ chế truyền chunked. Ứng dụng nhận các byte của thân, không tự phân tích các dòng kích thước chunk của HTTP/1.1. Điều đó không có nghĩa máy chủ đã tự giải mã JSON, giải nén mọi loại nội dung hay kiểm tra cấu trúc dữ liệu cho ứng dụng.

Khi ghép các phần thân, ứng dụng vẫn cần giới hạn dung lượng phù hợp với nghiệp vụ. ASGI cho phép truyền dần; nó không yêu cầu phải giữ toàn bộ dữ liệu trong RAM.

### 6.2. Phản hồi được gửi thành hai nhóm sự kiện

Phản hồi HTTP cơ bản bắt đầu bằng đúng một `http.response.start`, sau đó là một hoặc nhiều `http.response.body`:

```python
await send({
    "type": "http.response.start",
    "status": 200,
    "headers": [(b"content-type", b"text/plain; charset=utf-8")],
})
await send({
    "type": "http.response.body",
    "body": b"first\n",
    "more_body": True,
})
await send({
    "type": "http.response.body",
    "body": b"last\n",
    "more_body": False,
})
```

Trường `status` là số nguyên. Các header phản hồi ở giao diện này dùng byte và tên header chữ thường. Phần thân cũng là byte, không phải đối tượng Python hoặc chuỗi Unicode chưa mã hóa.

Với phản hồi thông thường không khai báo trailer, phần thân có `more_body=False` kết thúc phản hồi; nếu bỏ khóa này thì mặc định cũng là `False`. Không gửi thêm phần thân hay bắt đầu phản hồi thứ hai sau đó. Trường hợp trailer có thương lượng là một biến thể khác, không được tự chèn vào chuỗi cơ bản này.

Sau khi bắt đầu phản hồi, không nên thiết kế logic dựa trên khả năng đổi lại mã trạng thái. Máy chủ có thể trì hoãn việc chuyển header cho đến phần thân đầu tiên, nhưng ứng dụng không nên coi đó là quyền gửi lại `http.response.start` khi đổi ý.

### 6.3. Trình tự thông thường

```mermaid
flowchart TD
    A["Máy chủ tạo HTTP scope"] --> B["Ứng dụng await receive()"]
    B --> C{"Loại sự kiện?"}
    C -->|http.request| D["Nhận byte thân"]
    D --> E{"more_body là True?"}
    E -->|Có| B
    E -->|Không| F["send http.response.start"]
    F --> G["send http.response.body, more_body=False"]
    G --> H["Dọn dẹp và return"]
    C -->|http.disconnect| H
```

Đây là một thứ tự phổ biến, không phải quy tắc rằng mọi ứng dụng phải đọc hết thân trước khi gửi phản hồi. Một ứng dụng có thể quyết định từ chối yêu cầu sớm. Khi đó, việc xử lý phần thân còn lại và tái sử dụng kết nối cần dựa vào hợp đồng của máy chủ/framework; không tự viết vòng đọc vô hạn để cố “dọn” kết nối.

### 6.4. Ví dụ HTTP có giới hạn thân

Ví dụ sau chỉ xử lý scope HTTP. Nó đọc tối đa 64 KiB rồi trả về số byte đã nhận. Giới hạn này là lựa chọn của ví dụ, không phải giới hạn do ASGI đặt ra.

```python
MAX_BODY_BYTES = 64 * 1024


class ClientDisconnected(Exception):
    pass


class BodyTooLarge(Exception):
    pass


async def read_http_body(receive):
    result = bytearray()

    while True:
        message = await receive()
        kind = message["type"]

        if kind == "http.disconnect":
            raise ClientDisconnected
        if kind != "http.request":
            raise RuntimeError("Unexpected HTTP event")

        chunk = message.get("body", b"")
        if len(result) + len(chunk) > MAX_BODY_BYTES:
            raise BodyTooLarge
        result.extend(chunk)

        if not message.get("more_body", False):
            return bytes(result)


async def http_app(scope, receive, send):
    if scope["type"] != "http":
        raise RuntimeError("This example accepts HTTP scopes only")

    try:
        body = await read_http_body(receive)
    except ClientDisconnected:
        return
    except BodyTooLarge:
        status = 413
        payload = b"request body is too large\n"
    else:
        status = 200
        payload = f"received={len(body)}\n".encode("ascii")

    try:
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"content-length", str(len(payload)).encode("ascii")),
            ],
        })
        await send({
            "type": "http.response.body",
            "body": payload,
            "more_body": False,
        })
    except OSError:
        # Kênh gửi có thể đã đóng giữa lúc xử lý và lúc gửi.
        return
```

Các điểm cần đọc ra từ ví dụ:

- Vòng lặp nhận thân kết thúc dựa trên `more_body`, không dựa trên số lần gọi cố định.
- Sự kiện ngắt kết nối được phân biệt với thân rỗng.
- Giới hạn được kiểm tra trước khi nối thêm dữ liệu vào bộ đệm của ứng dụng.
- Khi vượt giới hạn, ứng dụng chọn phản hồi sớm; nó không cố đọc hết phần còn lại bằng một vòng lặp không giới hạn.
- `content-length` tính bằng số byte thực sự gửi, không tính bằng số ký tự Unicode.
- Hai lần `send` không được đặt vào các tác vụ độc lập vì thứ tự start trước body là bắt buộc.
- `OSError` trên đường gửi được xử lý như tình huống kênh truyền không còn dùng được, không thử gửi thêm một phản hồi lỗi vào chính kênh đó.

Đoạn mã không phải một bộ máy chủ đầy đủ: không xử lý lifespan, WebSocket, định tuyến hay quản lý cơ sở dữ liệu. Nó cũng không tự đặt thời hạn chờ thân; thời hạn và giới hạn đồng thời cần được phối hợp ở tầng ứng dụng và máy chủ khi triển khai thật.

## 7. `send`: điều khiển luồng và ý nghĩa hoàn tất

`await send(message)` cho phép máy chủ gây áp lực ngược khi đường gửi chưa sẵn sàng. Nếu máy chủ cần chờ bộ đệm truyền tải thoát bớt, coroutine ứng dụng có thể phải chờ. Vì vậy:

```python
await send(first_part)
await send(second_part)
```

không tương đương với việc tạo hàng nghìn tác vụ gửi rồi bỏ mặc chúng. Trình tự tuần tự vừa giữ thứ tự vừa tránh để ứng dụng tự tích lũy quá nhiều dữ liệu chờ gửi.

Khi `send` hoàn tất, không thể kết luận người dùng cuối đã đọc dữ liệu. Đối với thân HTTP, hợp đồng yêu cầu dữ liệu được chuyển vào bộ đệm gửi trước khi lời gọi trở về; nó không phải xác nhận ở tầng nghiệp vụ từ phía client. Nếu cần biết một tác vụ quan trọng đã được xử lý ở phía bên kia, phải thiết kế cơ chế xác nhận tương ứng.

Gửi hết phản hồi và kết thúc coroutine cũng là hai mốc khác nhau. Ứng dụng có thể còn một đoạn dọn dẹp sau phần thân cuối, nhưng không nên giữ tác vụ lâu tùy tiện. Công việc cần bền vững sau khi HTTP kết thúc nên được giao cho hệ thống tác vụ nền thích hợp; ASGI không tự cung cấp hàng đợi bền vững hoặc bảo đảm chạy lại khi worker dừng.

## 8. Vòng đời WebSocket

### 8.1. Từ thương lượng đến phiên hai chiều

WebSocket dùng cùng cấu trúc gọi ứng dụng nhưng khác máy trạng thái:

```text
Đã tạo scope websocket
        │
        ▼
Nhận websocket.connect
        │
        ├── gửi websocket.close ──> Từ chối trước khi chấp nhận
        │
        └── gửi websocket.accept
                    │
                    ▼
             Phiên đã chấp nhận
                    │
             nhận/gửi thông điệp
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
nhận websocket.disconnect  gửi websocket.close
          │                   │
          └─────────┬─────────┘
                    ▼
             Dọn dẹp và return
```

Ứng dụng phải phản hồi bước kết nối bằng cách chấp nhận hoặc đóng trước khi trao đổi dữ liệu thông thường. `websocket.connect` không đồng nghĩa với “đã accept”.

Nếu đóng trước khi chấp nhận, máy chủ từ chối bước nâng cấp HTTP, thông thường bằng phản hồi HTTP 403 theo giao thức cơ bản. Đây không phải một close frame gửi trong phiên WebSocket đã mở. Các cơ chế phản hồi từ chối tùy biến có thể cần extension; không giả định chúng luôn có sẵn.

### 8.2. Nhận và gửi thông điệp

Các sự kiện cơ bản:

| Hướng | `type` | Nội dung chính |
|---|---|---|
| Nhận | `websocket.connect` | Đề nghị mở kết nối |
| Gửi | `websocket.accept` | Chấp nhận, có thể chọn subprotocol được đề nghị |
| Nhận | `websocket.receive` | Thông điệp có `text` hoặc `bytes` |
| Gửi | `websocket.send` | Thông điệp có `text` hoặc `bytes` |
| Nhận | `websocket.disconnect` | Kết nối đã kết thúc, có mã đóng |
| Gửi | `websocket.close` | Chủ động kết thúc hoặc từ chối kết nối |

Trong một thông điệp dữ liệu, đúng một trong hai giá trị `text` và `bytes` mang dữ liệu khác `None`. Chuỗi rỗng `""` và byte rỗng `b""` vẫn là dữ liệu hợp lệ. Không dùng kiểm tra `if message.get("text")` để phân biệt văn bản với nhị phân vì cách đó bỏ sót văn bản rỗng.

Ở mức sự kiện ASGI, máy chủ chuyển một thông điệp WebSocket hoàn chỉnh, không yêu cầu ứng dụng tự ghép các frame phân mảnh. `more_body` là trường của HTTP trong các ví dụ trước, không phải cơ chế phân mảnh WebSocket ở giao diện này. Ping/pong thuộc xử lý giao thức của máy chủ; không trông đợi chúng xuất hiện như một thông điệp nghiệp vụ thông thường trong `receive()`.

### 8.3. Một phiên hữu hạn để đọc bằng mắt

Ví dụ dưới đây là bản ghi sự kiện, không phải mã mở kết nối:

```text
Nhận:  {"type": "websocket.connect"}
Gửi:   {"type": "websocket.accept"}
Nhận:  {"type": "websocket.receive", "text": "xin chao"}
Gửi:   {"type": "websocket.send", "text": "da nhan"}
Gửi:   {"type": "websocket.close", "code": 1000}
Sau đó: ứng dụng dọn dẹp và kết thúc
```

Ứng dụng cũng có thể nhận `websocket.disconnect` trước khi kịp gửi câu trả lời. Khi đã biết kết nối kết thúc, không tiếp tục xử lý nó như một phiên còn mở. Không có nghĩa vụ chờ thêm một sự kiện disconnect vô thời hạn sau khi ứng dụng đã chủ động đóng và có thể kết thúc tác vụ.

Các trường bổ sung như lý do đóng ở một số sự kiện phụ thuộc phiên bản giao thức con. Nếu dùng chúng trong middleware hoặc thư viện, cần đối chiếu hỗ trợ của máy chủ thay vì truy cập khóa bắt buộc theo suy đoán.

### 8.4. Ranh giới tài nguyên của phiên

Không nên giữ một giao dịch cơ sở dữ liệu mở từ lúc accept đến lúc đóng WebSocket chỉ vì cả hai nằm trong cùng một scope. Phiên có thể kéo dài; giao dịch nên gắn với một đơn vị nghiệp vụ ngắn và có giới hạn. Tương tự, một client ngừng gửi không có nghĩa socket đã đóng. Thời hạn im lặng, giới hạn số phiên, xác thực và chính sách tái kết nối là quyết định thiết kế riêng.

## 9. Ngắt kết nối, lỗi gửi và hủy tác vụ

### 9.1. Ba tín hiệu khác nhau

| Tín hiệu | Đến từ đâu? | Không được suy ra điều gì? |
|---|---|---|
| `http.disconnect` hoặc `websocket.disconnect` | Sự kiện do máy chủ cung cấp qua `receive` | Không bảo đảm ứng dụng đã dừng mọi công việc liên quan |
| Lỗi khi `await send(...)` | Kênh gửi đã đóng hoặc lỗi truyền tải | Không bảo đảm trước đó ứng dụng đã nhận disconnect |
| Hủy coroutine | Cơ chế điều phối của máy chủ hoặc thư viện bất đồng bộ | Không nhất thiết đồng nghĩa chỉ có client đóng kết nối |

Với HTTP, máy chủ có thể trả `http.disconnect` khi ứng dụng gọi `receive()` sau khi phản hồi đã kết thúc hoặc kết nối đã đóng. Vì vậy, không dùng mọi sự kiện này sau phản hồi để khẳng định client bỏ đi sớm. Thông thường, ứng dụng không cần tiếp tục gọi `receive()` sau khi đã làm xong công việc.

Từ phiên bản 2.4 của đặc tả HTTP/WebSocket ASGI, việc gửi trên kết nối đã đóng được quy định phải phát sinh một lớp con của `OSError`. Máy chủ theo đặc tả cũ có thể không bảo đảm hành vi này. Ngoài ra, do xử lý đồng thời, lỗi gửi có thể đến trước khi ứng dụng kịp nhận sự kiện disconnect.

Không lập trình theo giả định cứng rằng thứ tự luôn là “nhận disconnect, rồi mọi send mới lỗi”.

### 9.2. Dọn dẹp phải có chủ sở hữu

Dùng `try/finally` hoặc context manager để giải phóng tài nguyên theo phạm vi. Ví dụ hữu hạn dưới đây chỉ ghi nhận quyền sở hữu phiên trong một tập hợp ở bộ nhớ, không đăng ký dịch vụ ngoài:

```python
async def handle_one_scope(scope, receive, send, active_sessions):
    session_token = object()
    active_sessions.add(session_token)
    try:
        await http_app(scope, receive, send)
    finally:
        active_sessions.discard(session_token)
```

Hàm này bọc `http_app` ở mục 6.4 và chỉ nhận HTTP scope; `active_sessions` là tập hợp do bên gọi quản lý trên cùng event loop. `discard` không lỗi nếu phần tử đã được gỡ, và không có `await` trong bước thu hồi dấu phiên này. Với tài nguyên thật, việc dọn dẹp phải có thời hạn và chịu được gọi sau lỗi. Không tạo một tác vụ con bằng `create_task()` rồi bỏ mất tham chiếu. Nếu một phiên tạo tác vụ con, phiên hoặc một bộ quản lý rõ ràng phải chịu trách nhiệm kết thúc và chờ chúng.

Không nuốt tín hiệu hủy chỉ để tiếp tục công việc vô thời hạn. Với `asyncio`, nếu bắt riêng `CancelledError` để bổ sung dọn dẹp, thông thường cần phát lại tín hiệu sau đó. Dọn dẹp có `await` cũng có thể bị hủy hoặc vượt thời hạn shutdown, nên cần thiết kế hữu hạn; không mặc định mọi `finally` đều được chạy đến cùng khi tiến trình bị dừng cưỡng bức.

### 9.3. Mất kết nối không hoàn tác nghiệp vụ

Client mất kết nối sau khi một giao dịch đã commit không làm giao dịch tự rollback. Client cũng có thể không biết phản hồi đã được tạo nên gửi lại yêu cầu. Với thao tác thay đổi dữ liệu quan trọng, tính lặp an toàn, khóa nghiệp vụ và trạng thái giao dịch cần được thiết kế ở tầng ứng dụng. Sự kiện ASGI chỉ cho biết tình trạng kênh giao tiếp, không thay thế mô hình nhất quán dữ liệu.

## 10. Lifespan: khởi động và dừng ứng dụng

### 10.1. Vì sao cần một giao thức riêng?

Mở pool cơ sở dữ liệu mỗi lần có request gây tốn kém; mở một pool toàn cục ở thời điểm import lại có thể làm tài nguyên gắn sai event loop hoặc sai tiến trình. Lifespan cung cấp điểm phối hợp để chuẩn bị và đóng tài nguyên ở vòng đời phục vụ tương ứng.

Lifespan diễn ra trên event loop xử lý các yêu cầu của ứng dụng. Khi triển khai nhiều tiến trình hoặc nhiều event loop phục vụ, mỗi đơn vị đó có vòng đời và tài nguyên riêng phù hợp với mô hình máy chủ. Không xem một lần startup là một khóa toàn cụm đảm bảo chỉ chạy đúng một lần cho mọi worker.

### 10.2. Chuỗi sự kiện bình thường

```text
Máy chủ                                  Ứng dụng
   │ gọi với scope type=lifespan             │
   │ lifespan.startup                       │
   ├───────────────────────────────────────>│
   │                         tạo tài nguyên │
   │ lifespan.startup.complete              │
   │<───────────────────────────────────────┤
   │                                        │
   │ phục vụ các scope HTTP / WebSocket     │
   │                                        │
   │ lifespan.shutdown                      │
   ├───────────────────────────────────────>│
   │                         đóng tài nguyên│
   │ lifespan.shutdown.complete             │
   │<───────────────────────────────────────┤
   │                                        │ return
```

Khi lifespan được sử dụng, máy chủ chờ startup hoàn tất trước khi bắt đầu phục vụ yêu cầu. Khi dừng, máy chủ điều phối ngừng nhận công việc và chờ hoặc đóng các kết nối theo chính sách graceful shutdown trước khi thực hiện giai đoạn shutdown. Các thời hạn của máy chủ vẫn có thể giới hạn thời gian ứng dụng được dọn dẹp.

### 10.3. Hoàn tất và thất bại là các sự kiện khác nhau

| Ứng dụng gửi | Ý nghĩa |
|---|---|
| `lifespan.startup.complete` | Tài nguyên cần thiết đã sẵn sàng |
| `lifespan.startup.failed` | Khởi động thất bại có chủ đích, kèm thông báo |
| `lifespan.shutdown.complete` | Dọn dẹp theo giao thức đã hoàn tất |
| `lifespan.shutdown.failed` | Dọn dẹp thất bại, kèm thông báo |

Không gửi `startup.complete` rồi mới thử mở tài nguyên bắt buộc. Nếu khởi tạo một phần rồi thất bại, ứng dụng cần giải phóng những phần đã tạo; không dựa vào giả định rằng luôn có một lượt shutdown bình thường sau startup thất bại.

Một ngoại lệ văng ra khi ứng dụng không hiểu lifespan không đồng nghĩa với việc gửi `lifespan.startup.failed`. Đặc tả có cơ chế tương thích cho ứng dụng không hỗ trợ lifespan; việc gửi rõ sự kiện thất bại mới diễn đạt ý định dừng do lỗi khởi động. Khi phát hành, cần biết máy chủ đang bật, tắt hay tự nhận diện lifespan để tránh tưởng rằng tài nguyên đã được khởi tạo.

### 10.4. Đặt tài nguyên vào đúng vòng đời

| Tài nguyên | Vòng đời thường phù hợp | Lý do |
|---|---|---|
| Pool kết nối cơ sở dữ liệu | Lifespan của từng worker/event loop | Dùng lại, nhưng không chia sẻ tùy tiện qua tiến trình |
| Giao dịch cho một thao tác API | Đơn vị nghiệp vụ trong request | Commit/rollback rõ, không giữ quá lâu |
| Đăng ký nhận sự kiện của một WebSocket | Phiên hoặc phần công việc có giới hạn | Gỡ đăng ký khi phiên kết thúc |
| Bộ đệm thân HTTP | Request hiện tại | Không trộn dữ liệu giữa các request |
| Công việc nền cần bền vững | Hệ thống tác vụ nền ngoài vòng đời request | Có quản lý lưu trữ, thử lại và trạng thái riêng |

Không chạy tác vụ di trú dữ liệu cần độc quyền chỉ vì có hook startup ở mỗi worker. Những thao tác toàn hệ thống như vậy cần quy trình triển khai riêng hoặc cơ chế phối hợp phù hợp.

## 11. Sản phẩm mẫu: kiểm chứng HTTP bằng fixture hữu hạn

**Kịch bản đầu-cuối:** Một yêu cầu `POST /demo` cung cấp `b"Py"` rồi `b"thon"` qua hai sự kiện. Sản phẩm cần đọc đủ 6 byte, gửi đúng một response start trạng thái 200 rồi một body `b"received=6\n"`, và kết thúc sau hai lần nhận.

**Bộ mã hoàn chỉnh:** Đặt toàn bộ mã ở mục 6.4 (`MAX_BODY_BYTES`, hai lớp ngoại lệ, `read_http_body`, `http_app`) và fixture bên dưới trong cùng một module Python, theo thứ tự đó. Hàm `check_two_chunk_request` là điểm vào bất đồng bộ của phép kiểm tra; không cần thư viện ngoài. Fixture thay máy chủ bằng hai hàm nhỏ: một hàm cấp đúng hai sự kiện và một hàm lưu sự kiện gửi. Bài học chỉ định nghĩa và phân tích mã, không thực thi hay mở mạng.

```python
async def check_two_chunk_request():
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/demo",
        "raw_path": b"/demo",
        "root_path": "",
        "query_string": b"",
        "headers": [],
    }
    incoming = [
        {"type": "http.request", "body": b"Py", "more_body": True},
        {"type": "http.request", "body": b"thon", "more_body": False},
    ]
    outgoing = []
    cursor = 0

    async def receive():
        nonlocal cursor
        if cursor >= len(incoming):
            raise AssertionError("Unexpected extra receive()")
        message = incoming[cursor]
        cursor += 1
        return dict(message)

    async def send(message):
        outgoing.append(dict(message))

    await http_app(scope, receive, send)

    assert cursor == 2
    assert len(outgoing) == 2
    assert outgoing[0]["type"] == "http.response.start"
    assert outgoing[0]["status"] == 200
    assert (b"content-length", b"11") in outgoing[0]["headers"]
    assert outgoing[1] == {
        "type": "http.response.body",
        "body": b"received=6\n",
        "more_body": False,
    }
```

Kết quả được suy ra trực tiếp: `b"Py"` có 2 byte, `b"thon"` có 4 byte, tổng là 6. Phản hồi `b"received=6\n"` có 11 byte. Một lần `receive()` thứ ba là sai với thuật toán này nên fixture báo lỗi ngay, thay vì treo mãi vì hết dữ liệu.

Ba quyết định thiết kế của sản phẩm:

1. **Tách bộ đọc thân khỏi bộ tạo phản hồi:** Có thể đối chiếu riêng việc ghép các phần và giới hạn 64 KiB; nhánh lỗi không bị trộn vào cách tính payload thành công.
2. **Dùng con trỏ và bản sao từ điển cho fixture:** Số lần nhận được quan sát trực tiếp, dữ liệu gốc không bị sửa khóa ngoài ý muốn, và việc đọc quá dữ kiện bị phát hiện ngay. Đây là sao chép nông, đủ cho các sự kiện thân dạng byte trong ca này.
3. **Kiểm tra cả thứ tự lẫn số byte:** Chỉ kiểm tra trạng thái 200 sẽ bỏ lọt lỗi gửi body trước start hoặc tính sai `content-length`; các assertion ràng buộc đầu ra cụ thể.

**Nhánh ngoại lệ:** Nếu đầu vào duy nhất là `{"type": "http.disconnect"}`, `read_http_body` báo `ClientDisconnected`; `http_app` kết thúc mà không gửi gì. Đầu ra mong đợi là danh sách sự kiện gửi rỗng, không phải phản hồi `received=0`. Ngược lại, một `http.request` có `body=b""` là thân hợp lệ và cho phản hồi 200. Các nhánh này chỉ là fixture hữu hạn trong bộ nhớ.

Fixture không mô phỏng mọi đặc tính của máy chủ: không có bộ đệm mạng, áp lực ngược thật, điều phối nhiều tác vụ hoặc thời hạn đóng kết nối. Nó kiểm tra được thứ tự và nội dung sự kiện ở một đường đi cụ thể. Kiểm thử tích hợp về máy chủ thực là lớp khác, không thể được tuyên bố là đã vượt qua chỉ từ ví dụ trong bộ nhớ này.

Các tình huống nhỏ có thể tự phân tích thêm mà không tạo lưu lượng mạng:

| Đầu vào hữu hạn | Điều cần quan sát |
|---|---|
| Một `http.request` có `body=b""`, không có `more_body` | Ứng dụng kết thúc đọc thân và trả `received=0` |
| Một `http.disconnect` trước khi hoàn tất thân | Không gửi phản hồi trong `http_app` |
| Hai phần thân như fixture trên | Chỉ một phản hồi, tổng thân là 6 byte |
| WebSocket connect, accept, một thông điệp rồi close | Không trộn tên sự kiện HTTP vào phiên WebSocket |
| Lifespan startup rồi shutdown | Mỗi bước có sự kiện hoàn tất tương ứng |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Coi một HTTP scope bằng một kết nối TCP | Nhầm đơn vị yêu cầu với kết nối; dễ giữ nhầm dữ liệu người dùng giữa các request | Để bộ đệm và thông tin request trong biến cục bộ của mỗi lần gọi; đếm scope theo yêu cầu, kể cả keep-alive hoặc HTTP/2 |
| Tìm toàn bộ thân HTTP trong `scope` | Scope là ngữ cảnh, không phải kho thân; có thể bỏ mất dữ liệu gửi nhiều phần | Đọc các sự kiện `http.request`, nối hoặc xử lý từng phần đến khi `more_body` là False |
| Coi `body=b""` là client đóng | Dùng độ dài thân thay cho loại sự kiện; từ chối nhầm yêu cầu rỗng hợp lệ | Sai: `if not body: return`. Đúng: kiểm tra `message["type"] == "http.disconnect"` để nhận ngắt kết nối; dùng `more_body` để biết hết thân |
| Coi `await send()` xong là người dùng đã nhận và đọc | Nhầm hoàn tất bàn giao dữ liệu với xác nhận nghiệp vụ; có thể đánh dấu tác vụ hoàn thành sai | Ghi nhận đây là hoàn tất lời gọi gửi; nếu nghiệp vụ cần xác nhận từ client thì thiết kế thông điệp xác nhận riêng |
| Chỉ `return` và trông chờ phản hồi 200 tự xuất hiện | Kết thúc coroutine không tạo sự kiện; máy chủ thiếu phản hồi hợp lệ | Gửi một `http.response.start` rồi body kết thúc trước khi return ở đường đi thành công |
| Gửi dữ liệu ngay sau `websocket.connect` mà chưa accept | Đề nghị kết nối chưa phải phiên đã mở; vi phạm trạng thái giao thức | Chọn `websocket.accept` hoặc `websocket.close` trước; chỉ gửi dữ liệu nghiệp vụ sau accept |
| Khởi tạo lại tài nguyên phiên cho mỗi WebSocket message | Nhầm thông điệp với scope; rò rỉ đăng ký hoặc làm mất trạng thái phiên | Giữ tài nguyên theo cùng scope kết nối và gỡ trong `finally`; chỉ mở giao dịch ngắn cho từng thao tác nghiệp vụ |
| Chỉ xử lý lỗi gửi sau khi đã nhận disconnect | Hai tín hiệu có thể đến theo thứ tự khác; `OSError` có thể thoát khỏi nhánh dự kiến | Bắt lỗi kênh gửi tại chỗ `await send(...)`, dọn dẹp hữu hạn và không gửi phản hồi lỗi lần nữa trên kênh đã đóng |
| Chạy thao tác độc quyền toàn cụm trong startup mỗi worker | Startup gắn với từng worker/event loop, không phải khóa toàn cụm; có thể thực hiện trùng thao tác | Tạo pool riêng theo lifespan; đưa di trú độc quyền vào bước triển khai riêng có cơ chế phối hợp |
| Gọi I/O đồng bộ chậm trong `async def` rồi cho rằng không chặn | Từ khóa async không thay đổi thư viện bên trong; event loop bị giữ làm chậm các scope khác | Chọn client bất đồng bộ phù hợp hoặc chuyển I/O đồng bộ sang cơ chế chạy ngoài loop được quản lý; công việc CPU dài cần chiến lược thực thi riêng |

## Bài thực hành

Các bài độc lập, giải bằng bảng hoặc bản ghi sự kiện hữu hạn trên giấy; không mở máy chủ hay chạy mã bài học. Mức độ đi từ phân biệt vòng đời đến xử lý ngắt kết nối và thiết kế tài nguyên.

### Bài 1: Phân biệt các vòng đời

Một kết nối HTTP/1.1 được tái sử dụng để gửi ba yêu cầu nối tiếp. Một client khác mở một WebSocket và gửi năm thông điệp. Bỏ qua lifespan, có bao nhiêu HTTP scope và WebSocket scope? Có thể suy ra có đúng bao nhiêu tiến trình worker từ các dữ kiện đó không?

**Đầu ra:** Bảng gồm loại scope, số lượng, đơn vị vòng đời và một câu kết luận về số worker.

### Bài 2: Đọc thân và kết thúc phản hồi

Ứng dụng nhận hai sự kiện:

```python
{"type": "http.request", "body": b"ab", "more_body": True}
{"type": "http.request", "body": b"cd"}
```

1. Thân hoàn chỉnh là gì?
2. Có cần đợi `http.disconnect` mới được xử lý thân không?
3. Nếu ứng dụng gửi một `http.response.body` không có `more_body`, phản hồi thông thường đã kết thúc chưa?

**Đầu ra:** Thân hoàn chỉnh dạng byte và ba câu trả lời có căn cứ từ trường sự kiện; giả định phản hồi không khai báo trailer.

### Bài 3: Xác định thứ tự và xử lý ngắt kết nối

Đánh giá hai chuỗi sau ở mức hợp đồng cơ bản:

```text
A. websocket.connect → websocket.accept → websocket.send → websocket.close
B. http.request → http.response.body → http.response.start
```

Mũi tên chỉ thứ tự quan sát; hướng nhận/gửi được xác định bởi tên sự kiện. Với một lần gọi HTTP độc lập khác, `http_app` ở mục 6.4 nhận `http.request` có `body=b"a", more_body=True`, rồi `http.disconnect`.

**Đầu ra:** Đánh dấu A/B hợp lệ hay sai và sửa chuỗi sai; liệt kê danh sách sự kiện mà `http_app` gửi trong ca ngắt kết nối, kèm lý do không đọc tiếp.

### Bài 4: Thiết kế nơi sở hữu tài nguyên

Ứng dụng có pool cơ sở dữ liệu, một giao dịch cập nhật hồ sơ và một đăng ký thông báo theo WebSocket. Đặt ba tài nguyên vào vòng đời phù hợp. Sau khi client rời đi, nếu giao dịch đã commit thì có thể mặc định dữ liệu quay lại như cũ không?

**Đầu ra:** Bảng ba hàng với thời điểm tạo, chủ sở hữu và thời điểm thu hồi; thêm một quy tắc xử lý yêu cầu cập nhật bị client gửi lại sau khi mất phản hồi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Số scope và đơn vị tương ứng:

   | Loại scope | Số lượng | Đơn vị vòng đời |
   |---|---|---|
   | HTTP | 3 | Một yêu cầu HTTP |
   | WebSocket | 1 | Toàn bộ kết nối WebSocket qua năm thông điệp |

   Không suy ra số worker từ số scope; nhiều scope có thể cùng được phục vụ bởi một worker.
2. Thân là `b"abcd"`. Sự kiện thứ hai không có `more_body` nên mặc định kết thúc thân. Không cần đợi disconnect. Một body phản hồi không có `more_body` cũng kết thúc phản hồi thông thường không khai báo trailer.
3. A hợp lệ về thứ tự cơ bản nếu dữ liệu sự kiện phù hợp và kênh chưa đóng. B sai vì gửi body trước response start; sửa thành `http.request → http.response.start → http.response.body` với body cuối kết thúc phản hồi. Trong ca ngắt kết nối, đầu ra là `[]`: bộ đọc báo `ClientDisconnected`, ứng dụng return ngay nên không đọc thêm và không gửi phần phản hồi thành công.
4. Bảng sở hữu gợi ý:

   | Tài nguyên | Tạo khi nào? | Chủ sở hữu | Thu hồi khi nào? |
   |---|---|---|---|
   | Pool | Trong startup, trước khi gửi `lifespan.startup.complete` | Lifespan của worker/event loop tương ứng | Shutdown; nếu startup lỗi một phần thì thu hồi ngay phần đã tạo |
   | Giao dịch cập nhật | Bắt đầu thao tác nghiệp vụ trong request | Khối xử lý giao dịch ngắn | Commit hoặc rollback rồi trả kết nối, không chờ cả phiên WebSocket |
   | Đăng ký thông báo | Khi phiên đã được chấp nhận và cần nhận thông báo | Scope WebSocket | Gỡ khi phiên kết thúc hoặc có lỗi, trong đường dọn dẹp có giới hạn |

   Commit không tự bị hoàn tác do client mất kết nối. Có thể dùng khóa lặp an toàn gắn với thao tác và lưu kết quả trong cùng ranh giới giao dịch, để lần gửi lại tra kết quả thay vì cập nhật trùng; sự kiện disconnect không thay thế quy tắc nghiệp vụ này.

</details>

## Câu hỏi tự kiểm tra

1. `scope["type"]` và `message["type"]` khác nhau thế nào? Vì sao không thể dùng giá trị `"http"` thay cho `"http.request"`?
2. Phân biệt `asgi.version`, `asgi.spec_version` và `http_version`. Điều gì xảy ra nếu middleware giả định mọi máy chủ hỗ trợ mọi extension?
3. Vì sao `if message.get("text")` có thể phân loại sai thông điệp WebSocket? Nêu điều kiện thay thế để nhận cả chuỗi rỗng.
4. Áp lực ngược tại `await send(...)` giúp kiểm soát điều gì, và vì sao hoàn tất send vẫn chưa phải xác nhận nghiệp vụ của client?
5. Khi coroutine bị hủy, vì sao không nên nuốt `CancelledError` hoặc bỏ mặc tác vụ con của phiên?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `scope["type"]` chọn giao thức và đơn vị vòng đời của lần gọi; `message["type"]` chọn loại sự kiện trong giao thức đó. `"http"` là loại scope, còn `"http.request"` là sự kiện đưa thân vào ứng dụng, nên đổi chỗ sẽ phá việc phân loại sự kiện.
2. `asgi.version` là phiên bản giao diện gọi; `asgi.spec_version` là phiên bản đặc tả giao thức con; `http_version` là phiên bản HTTP của yêu cầu. Extension cần được kiểm tra hỗ trợ riêng; giả định luôn có sẽ dẫn đến truy cập trường thiếu hoặc gửi sự kiện không được máy chủ hỗ trợ.
3. Chuỗi rỗng là dữ liệu hợp lệ nhưng có giá trị logic False. Dùng `message.get("text") is not None` để chọn dữ liệu văn bản, sau khi đã xác nhận đây là sự kiện `websocket.receive`; không dùng độ dài để suy ra loại dữ liệu.
4. Áp lực ngược cho phép lời gọi gửi chờ khi bộ đệm truyền tải chưa thoát bớt, hạn chế việc tích lũy dữ liệu chờ gửi. Hoàn tất bàn giao cho máy chủ không chứng minh client đã đọc hoặc xử lý, nên xác nhận nghiệp vụ cần hợp đồng riêng ở tầng ứng dụng.
5. Hủy là tín hiệu điều phối để tác vụ kết thúc, có thể phục vụ shutdown chứ không chỉ client rời đi. Cần dọn dẹp tài nguyên hữu hạn, kết thúc và chờ tác vụ con do phiên sở hữu; nếu bắt `CancelledError` để dọn dẹp thì thường phát lại để không phá cơ chế hủy của bên gọi.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi lần gọi được phân loại đúng `http`, `websocket` hoặc `lifespan`; đường xử lý không trộn tên sự kiện giữa các giao thức.
- [ ] Bộ đọc thân dừng theo `more_body`, nhận đúng thân rỗng và có giới hạn dung lượng trước khi tăng bộ đệm.
- [ ] Mỗi phản hồi HTTP thông thường có đúng một start trước body, với body cuối kết thúc phản hồi và không gửi thêm sau đó.
- [ ] Header/phần thân dùng đúng byte; `content-length` nếu đặt khớp số byte payload, không phải số ký tự.
- [ ] WebSocket được accept hoặc từ chối trước khi gửi dữ liệu; phân biệt được văn bản rỗng với dữ liệu không có.
- [ ] Nhánh disconnect, lỗi gửi và hủy đều có chủ sở hữu dọn dẹp; không thử gửi lỗi lần nữa vào kênh đã đóng.
- [ ] Pool và namespace state được quản lý theo lifespan của từng worker/event loop; không coi startup là khóa toàn cụm.
- [ ] Fixture hữu hạn có đầu vào và đầu ra mong đợi, phát hiện nhận quá dữ kiện; kết luận chỉ giới hạn ở hợp đồng sự kiện, không tuyên bố đã kiểm thử mạng thật.

## 12. Những điều cần nhớ khi đọc hoặc viết ứng dụng ASGI

`scope` trả lời “lần gọi này thuộc ngữ cảnh nào và sống bao lâu”. `receive` trả lời “sự kiện tiếp theo từ máy chủ là gì”. `send` diễn đạt “ứng dụng muốn máy chủ thực hiện hành động giao thức nào”. Ba thành phần này phải được đọc cùng một máy trạng thái, không phải như ba biến độc lập.

Với HTTP, theo dõi một yêu cầu, các phần thân và một phản hồi hợp lệ. Với WebSocket, theo dõi thương lượng, phiên hai chiều và đóng phiên. Với lifespan, theo dõi việc chuẩn bị và thu hồi tài nguyên của đơn vị phục vụ. Khi những ranh giới này rõ ràng, việc tích hợp API, cơ sở dữ liệu, tác vụ nền và triển khai máy chủ ASGI sẽ ít dựa vào phỏng đoán hơn.

## Tài liệu tham khảo

1. [ASGI — Main Specification](https://asgi.readthedocs.io/en/stable/specs/main.html): Tra cứu mô hình callable bất đồng bộ, connection scope, sự kiện và vai trò middleware.
2. [ASGI — HTTP & WebSocket Message Format](https://asgi.readthedocs.io/en/stable/specs/www.html): Đối chiếu các trường HTTP/WebSocket, thứ tự sự kiện, ngắt kết nối và khác biệt theo phiên bản giao thức con.
3. [ASGI — Lifespan Protocol](https://asgi.readthedocs.io/en/stable/specs/lifespan.html): Tra cứu startup/shutdown, sự kiện thành công hoặc thất bại và cách truyền namespace state bằng bản sao nông.
