# Mô hình request–response của WSGI và giới hạn đồng bộ

> **Trọng tâm bài học:** Theo dõi hợp đồng WSGI từ `environ`, `start_response` đến lúc duyệt và đóng iterable body. **Nguyên tắc cốt lõi:** Trong mô hình worker đồng bộ thông thường, request vẫn giữ slot khi chờ I/O; streaming hay thêm worker không tự xóa giới hạn của các tài nguyên phía sau.

## Mục tiêu học tập

- Phân biệt vai trò của HTTP, máy chủ WSGI, middleware và ứng dụng Python.
- Tạo response có status, headers và iterable `bytes` đúng kiểu, đúng độ dài UTF-8.
- Đối chiếu các nhánh `GET`, `HEAD`, `404` và `405` bằng fixture hữu hạn trong bộ nhớ.
- Tính thông lượng trần lý tưởng và thời gian chờ từ số slot cùng thời gian chiếm slot.
- Giải thích giới hạn của streaming đồng bộ, thời điểm gửi header và trách nhiệm đóng tài nguyên.

Một ứng dụng web Python không trực tiếp nhận chuỗi byte từ kết nối TCP rồi tự giải mã toàn bộ HTTP. Trong một triển khai thông thường, máy chủ ứng dụng làm phần việc đó và gọi mã Python qua một giao diện thống nhất. Với WSGI, giao diện này có dạng một lời gọi đồng bộ: ứng dụng nhận dữ liệu của một request và trả lại một đối tượng có thể duyệt để tạo body của response.

Bài học tập trung vào hợp đồng WSGI, vòng đời request–response và ảnh hưởng của các thao tác chờ đến khả năng phục vụ đồng thời. Đây là nền tảng để đóng gói một ứng dụng Python thành dịch vụ web, chọn cấu hình triển khai phù hợp và tìm đúng điểm nghẽn khi tích hợp cơ sở dữ liệu hoặc API. Các ví dụ dùng dữ liệu hữu hạn trong bộ nhớ, không cần kết nối cơ sở dữ liệu, gọi API thật hay mở máy chủ mạng.

## 1. WSGI nằm ở đâu trong đường đi của request?

WSGI là viết tắt của **Web Server Gateway Interface**. Nó quy định cách máy chủ ứng dụng Python và ứng dụng web trao đổi với nhau, không phải một framework, bộ định tuyến hay giao thức truyền thông thay thế HTTP.

```mermaid
flowchart TD
    C["Client gửi HTTP request"] --> P["Reverse proxy (nếu có)"]
    P --> S["Máy chủ WSGI dựng environ"]
    S --> A["Ứng dụng hoặc middleware xử lý"]
    A --> H["start_response khai báo status và headers"]
    H --> I["Máy chủ duyệt iterable bytes"]
    I --> R["Máy chủ gửi HTTP response cho client"]
```

Reverse proxy là một thành phần triển khai có thể có, không phải điều kiện bắt buộc để một ứng dụng tuân thủ WSGI. Framework có thể cung cấp đối tượng request, response, router và cơ chế xử lý lỗi tiện dụng hơn; tại ranh giới WSGI, chúng vẫn phải chuyển thành đúng hợp đồng mà máy chủ hiểu.

| Thành phần | Trách nhiệm liên quan đến vòng đời request |
| --- | --- |
| Máy chủ WSGI | Nhận HTTP, dựng môi trường request, gọi ứng dụng, duyệt body và quản lý kết nối |
| Middleware WSGI | Bọc một ứng dụng khác để kiểm tra, bổ sung hoặc biến đổi dữ liệu request/response |
| Ứng dụng/framework | Áp dụng nghiệp vụ, chọn status, headers và nội dung body |
| Cơ sở dữ liệu/API phụ thuộc | Cung cấp dữ liệu; thời gian chờ chúng có thể kéo dài thời gian xử lý request |

Không nên đánh đồng WSGI với toàn bộ kiến trúc vận hành. Số process, số thread, cách phân phối kết nối, buffering và timeout còn phụ thuộc máy chủ cùng cấu hình triển khai.

## 2. Hợp đồng gọi ứng dụng

Một WSGI application là một callable có thể được gọi theo dạng:

```python
def application(environ, start_response):
    status = "200 OK"
    headers = [("Content-Type", "text/plain; charset=utf-8")]
    start_response(status, headers)
    return ["Xin chào từ Python.\n".encode("utf-8")]
```

Có ba phần cần phân biệt rõ:

1. `environ` chứa dữ liệu request và một số khả năng do máy chủ cung cấp.
2. `start_response` nhận status cùng danh sách header của response.
3. Giá trị trả về là **iterable sinh các đối tượng `bytes`** làm body.

### Status, headers và body không cùng kiểu dữ liệu

| Dữ liệu | Dạng tại ranh giới WSGI trên Python 3 | Ví dụ |
| --- | --- | --- |
| Status | `str`, gồm mã trạng thái và cụm mô tả | `"200 OK"` |
| Response headers | Danh sách các cặp `str` | `[("Content-Type", "text/plain")]` |
| Mỗi đoạn body | `bytes` | `b"ready\n"` |

Body Unicode phải được mã hóa trước khi trả về. Ngược lại, không chuyển các tên và giá trị response header thành `bytes`. Header còn phải tuân thủ giới hạn của WSGI/HTTP; không đưa trực tiếp chuỗi Unicode tùy ý hoặc ký tự xuống dòng từ đầu vào vào header.

Hai lỗi khác nhau thường bị nhầm thành một:

```python
# Sai: iterable này sinh str thay vì bytes.
return ["ready\n"]

# Sai: bytes là iterable, nhưng khi duyệt nó sinh số nguyên trên Python 3.
return b"ready\n"

# Đúng: iterable sinh một đối tượng bytes.
return [b"ready\n"]
```

Danh sách header không phải một từ điển. Một số header có thể xuất hiện nhiều lần, chẳng hạn `Set-Cookie`; chuyển tất cả sang dictionary có thể làm mất dữ liệu.

## 3. Đọc request qua `environ`

`environ` là một dictionary do máy chủ cung cấp cho từng request. Những mục thường gặp gồm:

| Khóa | Ý nghĩa |
| --- | --- |
| `REQUEST_METHOD` | Phương thức, ví dụ `GET`, `POST`, `HEAD` |
| `SCRIPT_NAME` | Phần đường dẫn tương ứng điểm gắn ứng dụng |
| `PATH_INFO` | Phần đường dẫn còn lại để ứng dụng xử lý |
| `QUERY_STRING` | Chuỗi query, chưa phải dictionary tham số đã phân tích |
| `SERVER_NAME`, `SERVER_PORT` | Thông tin máy chủ theo môi trường request |
| `SERVER_PROTOCOL` | Phiên bản giao thức request mà máy chủ biểu diễn |
| `CONTENT_TYPE`, `CONTENT_LENGTH` | Loại và độ dài body request, khi có |
| `HTTP_ACCEPT`, `HTTP_USER_AGENT` và các khóa `HTTP_*` khác | Các HTTP request header theo cách ánh xạ CGI |
| `wsgi.input` | Luồng nhị phân để đọc body request |
| `wsgi.errors` | Luồng văn bản để ghi thông tin lỗi/chẩn đoán |
| `wsgi.url_scheme` | Lược đồ, thường là `http` hoặc `https` |
| `wsgi.multithread`, `wsgi.multiprocess` | Thông tin về khả năng gọi ứng dụng trên nhiều thread/process |

`CONTENT_TYPE` và `CONTENT_LENGTH` không dùng tiền tố `HTTP_`. Các header HTTP khác thường được đổi sang dạng viết hoa, thay dấu gạch nối bằng dấu gạch dưới và thêm tiền tố đó.

`PATH_INFO` và `QUERY_STRING` có vai trò khác nhau. Với đường dẫn `/items?page=2`, ứng dụng thường nhận `PATH_INFO` là `/items` và `QUERY_STRING` là `page=2`. Muốn lấy tham số phải dùng bộ phân tích thích hợp thay vì tự cắt chuỗi bằng những giả định đơn giản.

WSGI có quy tắc biểu diễn chuỗi kế thừa từ CGI. Vì thế, không nên coi mọi chuỗi trong `environ` là văn bản người dùng đã được giải mã Unicode hoàn chỉnh. Khi cần xử lý URL quốc tế hóa hoặc tên file, nên dựa vào quy tắc giải mã của framework, không tự mã hóa/giải mã lặp lại một cách tùy ý.

### Body request là một luồng, không phải dữ liệu có sẵn vô hạn

`wsgi.input` không được giả định là socket, file trên đĩa hay đối tượng có phương thức riêng như `getvalue()`. Ứng dụng nên dùng các thao tác đọc thuộc giao diện mà WSGI cung cấp hoặc bộ phân tích request của framework.

Khi tự đọc body, cần có chính sách giới hạn kích thước. Với trường hợp học tập có `Content-Length` hợp lệ, quy trình là:

```text
Lấy CONTENT_LENGTH
    → kiểm tra định dạng và giới hạn cho phép
    → đọc không quá số byte được chấp nhận
    → xác nhận dữ liệu nhận được phù hợp
    → giải mã/phân tích theo Content-Type
```

Không diễn giải việc thiếu `CONTENT_LENGTH` thành quyền gọi `read()` không giới hạn. Cách tiếp nhận request không có độ dài xác định cần theo khả năng được máy chủ/framework tài liệu hóa. Cũng không tự phân tích HTTP chunk framing trong nghiệp vụ: đó không phải nhiệm vụ của ứng dụng WSGI.

Đọc body có thể gây chờ. Với máy chủ chưa nạp sẵn toàn bộ body, thời gian chờ dữ liệu đầu vào là một phần của thời gian request chiếm tài nguyên phục vụ. Ngoài ra, middleware đọc hết luồng mà không chuyển tiếp lại đúng dữ liệu có thể khiến ứng dụng phía sau chỉ thấy body rỗng.

## 4. Vòng đời một response

Một request đi qua các mốc logic sau:

1. Máy chủ nhận và phân tích HTTP, chuẩn bị `environ`.
2. Máy chủ gọi `application(environ, start_response)`.
3. Ứng dụng kiểm tra request, thực hiện nghiệp vụ và chuẩn bị response.
4. Ứng dụng gọi `start_response(status, headers)`.
5. Máy chủ duyệt iterable mà ứng dụng trả về, lấy từng đoạn `bytes`.
6. Máy chủ gửi header và body theo khả năng buffering cùng quy tắc HTTP.
7. Khi kết thúc hoặc dừng sớm, máy chủ gọi `close()` nếu iterable cung cấp phương thức này.

Mốc 4 không đồng nghĩa header đã được truyền ra mạng ngay. `start_response` khai báo status và headers; thời điểm gửi thực tế còn liên quan đến lúc máy chủ nhận body, kết thúc iterable và cơ chế buffering. Vì vậy cần phân biệt **đã chọn response** với **đã gửi response đến client**.

Ứng dụng có thể dùng generator. Khi đó, một phần hoặc toàn bộ nghiệp vụ chưa chạy ở thời điểm hàm trả về đối tượng generator:

```python
def application(environ, start_response):
    def body():
        start_response(
            "200 OK",
            [("Content-Type", "text/plain; charset=utf-8")],
        )
        yield b"first\n"
        yield b"second\n"

    return body()
```

Đây là cách gọi `start_response` hợp lệ: nó xảy ra trong lúc máy chủ bắt đầu duyệt, trước khi iterable sinh đoạn body đầu tiên. Đo thời gian chỉ bao quanh lời gọi `application(...)` sẽ bỏ sót công việc nằm trong quá trình duyệt generator.

### `Content-Length` là số byte, không phải số ký tự

```python
text = "Dữ liệu đã sẵn sàng.\n"
payload = text.encode("utf-8")
headers = [
    ("Content-Type", "text/plain; charset=utf-8"),
    ("Content-Length", str(len(payload))),
]
```

`len(text)` và `len(payload)` không nhất thiết bằng nhau. Nếu middleware nén hoặc thay đổi body, độ dài cũ có thể không còn đúng. Ứng dụng không bắt buộc phải tự đặt `Content-Length` trong mọi response, nhưng một khi đặt thì phải chính xác.

Ứng dụng WSGI không tự đặt các header điều khiển theo từng kết nối như `Transfer-Encoding`. Việc phân khung truyền tải thuộc máy chủ. Một đoạn `yield` cũng không bảo đảm tương ứng với một gói TCP, một lần hiển thị trên trình duyệt hoặc một HTTP chunk mà client nhìn thấy.

## 5. Sản phẩm mẫu: endpoint kiểm tra trạng thái

Bối cảnh: một ứng dụng cần công bố trạng thái tại `/health`. Đầu vào là phương thức và đường dẫn trong `environ`; đầu ra là status, headers và body UTF-8 theo bảng đối chiếu bên dưới. Ví dụ xử lý `GET` và `HEAD`, có nhánh đường dẫn không tồn tại và phương thức không được hỗ trợ. Toàn bộ fixture hữu hạn nằm trong bộ nhớ, không truy cập mạng, file hay cơ sở dữ liệu.

```python
def application(environ, start_response):
    method = environ["REQUEST_METHOD"]
    path = environ.get("PATH_INFO", "")
    extra_headers = []

    if method not in {"GET", "HEAD"}:
        status = "405 Method Not Allowed"
        message = "Chỉ chấp nhận GET và HEAD.\n"
        extra_headers.append(("Allow", "GET, HEAD"))
    elif path == "/health":
        status = "200 OK"
        message = "Ứng dụng đang hoạt động.\n"
    else:
        status = "404 Not Found"
        message = "Không tìm thấy tài nguyên.\n"

    payload = message.encode("utf-8")
    headers = [
        ("Content-Type", "text/plain; charset=utf-8"),
        ("Content-Length", str(len(payload))),
        *extra_headers,
    ]
    start_response(status, headers)

    # HEAD có metadata như GET tương ứng nhưng không có body.
    return [] if method == "HEAD" else [payload]
```

Đối chiếu các nhánh bằng bảng, không cần chạy một máy chủ:

| Method | `PATH_INFO` | Status | Body mà ứng dụng trả về |
| --- | --- | --- | --- |
| `GET` | `/health` | `200 OK` | Thông báo hoạt động, đã mã hóa UTF-8 |
| `HEAD` | `/health` | `200 OK` | Không có đoạn body |
| `GET` | `/missing` | `404 Not Found` | Thông báo không tìm thấy |
| `POST` | `/health` | `405 Method Not Allowed` | Thông báo phương thức không hỗ trợ |

Với `HEAD /health`, `Content-Length` vẫn mô tả số byte của body mà `GET /health` tương ứng sẽ trả. Nó không buộc ứng dụng phải gửi body trong response HEAD.

### Một fixture minh họa ranh giới WSGI

Đoạn dưới ghi nhận cách ứng dụng trên được gọi bằng dữ liệu trong bộ nhớ. Đây chỉ là fixture cho ví dụ này, không phải một WSGI server hoàn chỉnh và không mô phỏng truyền HTTP, timeout hay mọi quy tắc của `start_response`.

```python
from io import BytesIO, StringIO


environ = {
    "REQUEST_METHOD": "GET",
    "SCRIPT_NAME": "",
    "PATH_INFO": "/health",
    "QUERY_STRING": "",
    "SERVER_NAME": "fixture.invalid",
    "SERVER_PORT": "80",
    "SERVER_PROTOCOL": "HTTP/1.1",
    "CONTENT_LENGTH": "0",
    "wsgi.version": (1, 0),
    "wsgi.url_scheme": "http",
    "wsgi.input": BytesIO(b""),
    "wsgi.errors": StringIO(),
    "wsgi.multithread": False,
    "wsgi.multiprocess": False,
    "wsgi.run_once": False,
}
recorded = {}
legacy_writes = []


def capture_start_response(status, headers, exc_info=None):
    # Fixture chỉ phục vụ nhánh gọi start_response đúng một lần ở trên.
    recorded["status"] = status
    recorded["headers"] = list(headers)
    return legacy_writes.append


result = application(environ, capture_start_response)
try:
    body = b"".join(result)
finally:
    close = getattr(result, "close", None)
    if close is not None:
        close()
```

Với dữ kiện trên, `recorded["status"]` là `"200 OK"`, còn `body.decode("utf-8")` là `"Ứng dụng đang hoạt động.\n"`. Header `Content-Length` phải bằng `str(len(body))`. `legacy_writes` rỗng vì ứng dụng dùng iterable thay vì cơ chế `write()` cũ mà `start_response` trả về.

`b"".join(...)` chỉ phù hợp để thu một body hữu hạn, nhỏ trong fixture. Không dùng cách này trong middleware quan sát mọi response: nó sẽ gom toàn bộ streaming vào bộ nhớ, thay đổi độ trễ và có thể làm mất lợi ích truyền từng phần.

### Phân tích thiết kế và trường hợp biên

1. **Tách lựa chọn response khỏi mã hóa:** mọi nhánh chọn `status` và `message` trước, sau đó dùng chung bước mã hóa và tạo headers, tránh nhánh lỗi vô tình trả `str`.
2. **Tính độ dài sau mã hóa:** `Content-Length` dùng số byte UTF-8 của biểu diễn, nên đúng cả với thông báo tiếng Việt và với metadata của `HEAD`.
3. **Chính sách phương thức rõ ràng:** `POST /health` trả `405` kèm `Allow: GET, HEAD`; không giả vờ thành công khi thao tác chưa được hỗ trợ. Ví dụ ưu tiên kiểm tra phương thức trước đường dẫn.
4. **Thu và đóng kết quả có giới hạn:** fixture chỉ gom body nhỏ đã biết và luôn gọi `close()` nếu có, kể cả khi quá trình duyệt phát sinh lỗi; nó không thay thế máy chủ hay kiểm thử tải.

Trường hợp biên `HEAD /missing` phải trả `404 Not Found`, không có body và vẫn khai báo độ dài biểu diễn mà `GET /missing` sẽ trả. Với `POST /missing`, chính sách kiểm tra phương thức trước ở ví dụ cho kết quả `405`; một router có chính sách khác cần đặc tả và kiểm thử riêng, không suy luận từ đường dẫn đơn lẻ.

## 6. “Đồng bộ” giới hạn điều gì?

Ở ranh giới WSGI, máy chủ gọi một callable thông thường rồi duyệt một iterable đồng bộ. Không có thao tác `await receive()` hay `await send()` trong hợp đồng này.

Xét một luồng xử lý nghiệp vụ:

```text
Nhận request
    → kiểm tra dữ liệu
    → truy vấn cơ sở dữ liệu, chờ kết quả
    → gọi API phụ thuộc, chờ kết quả
    → dựng body
    → kết thúc response
```

Với mô hình worker đồng bộ thông thường, slot thực thi phục vụ request vẫn bị chiếm trong khi chờ. “Slot” ở đây là một đơn vị thực thi có thể xử lý một request tại một thời điểm, chẳng hạn một process sync hoặc một thread xử lý request. Đây là cách tính tài nguyên trong ví dụ, không phải một thuật ngữ bắt buộc của đặc tả WSGI.

Nếu một truy vấn mất 200 ms nhưng chỉ dùng 5 ms CPU, phần lớn thời gian request đang chờ I/O. CPU có thể còn rảnh, nhưng slot đó chưa sẵn sàng nhận request tiếp theo theo mô hình đồng bộ đang xét.

### WSGI không có nghĩa toàn máy chủ chỉ xử lý một request

Một máy chủ WSGI có thể dùng nhiều process, nhiều thread hoặc các mô hình worker khác. Do đó, hai khẳng định sau khác nhau:

- **Đúng:** Trong mô hình worker đồng bộ thông thường, một request chờ I/O vẫn giữ slot đang phục vụ nó.
- **Sai:** Vì ứng dụng dùng WSGI nên toàn hệ thống luôn chỉ xử lý được một request.

Các cờ `wsgi.multithread` và `wsgi.multiprocess` mô tả khả năng có nhiều lời gọi ứng dụng trong những bối cảnh đó. Chúng không tự cung cấp khóa, transaction hay cơ chế bảo vệ dữ liệu dùng chung.

Khi có nhiều thread, biến toàn cục có thể được nhiều request truy cập. Khi có nhiều process, dữ liệu trong RAM của một process thường không phải trạng thái được chia sẻ tự động với process khác. Vì vậy, không dùng một dictionary toàn cục làm nguồn dữ liệu nghiệp vụ bền vững chỉ vì nó hoạt động trong fixture một request.

## 7. Từ thời gian chờ đến hàng đợi

Giả sử một dịch vụ có bốn slot đồng bộ. Mỗi request thực hiện 10 ms tính toán và 190 ms chờ I/O, tổng thời gian chiếm slot là 200 ms. Tạm bỏ qua chi phí HTTP, tranh chấp tài nguyên, truyền body và biến động độ trễ.

```text
Số slot:                         C = 4
Thời gian chiếm slot/request:    S = 0,2 giây
Thông lượng trần lý tưởng:       C / S = 20 request/giây
```

Đây là ước lượng theo các giả định, không phải cam kết hiệu năng của WSGI hoặc một máy chủ cụ thể. Đặc biệt, 200 ms là thời gian chiếm slot, chưa bao gồm thời gian một request đứng chờ được cấp slot.

Nếu 30 request/giây tiếp tục đến đều mà năng lực phục vụ không đổi, hàng đợi sẽ tăng cho đến khi một giới hạn hoặc timeout phát huy tác dụng. Tốc độ đến thấp hơn mức ước lượng cũng chưa bảo đảm độ trễ tốt: các đợt tăng tải và một vài request rất chậm vẫn có thể kéo dài thời gian chờ.

Có thể quan sát một lát cắt đơn giản khi năm request đến cùng lúc:

```text
Thời gian       Slot 1   Slot 2   Slot 3   Slot 4   Hàng đợi
0–200 ms          A        B        C        D         E
200–400 ms        E        -        -        -         -
```

A đến D mất khoảng 200 ms; E mất khoảng 400 ms tính từ lúc đến, dù nghiệp vụ của E vẫn chỉ chiếm slot trong 200 ms. Độ trễ phía client là tổng của nhiều thành phần:

```text
Thời gian phản hồi
    ≈ thời gian chờ vào slot
    + thời gian xử lý nghiệp vụ và chờ phụ thuộc
    + thời gian truyền dữ liệu
```

### Tăng slot không xóa điểm nghẽn phía sau

Nếu tăng lên tám slot, phép tính lý tưởng thành 40 request/giây. Nhưng giả sử mỗi request giữ một kết nối cơ sở dữ liệu trong 190 ms và pool chỉ có bốn kết nối. Khi đó, riêng giới hạn pool đã cho mức trần xấp xỉ `4 / 0,19 ≈ 21` request/giây trong mô hình này. Các slot còn lại có thể chỉ chuyển sang chờ lấy kết nối.

Tương tự, thêm worker có thể làm tăng RAM, số kết nối hoặc áp lực lên API phụ thuộc. Cần xem chuỗi giới hạn từ đầu đến cuối thay vì coi worker là một con số có thể tăng vô hạn.

## 8. Streaming đồng bộ không phải I/O bất đồng bộ

Ứng dụng có thể sinh body thành nhiều đoạn để tránh giữ toàn bộ kết quả trong RAM:

```python
from io import BytesIO


def report_application(environ, start_response):
    start_response(
        "200 OK",
        [("Content-Type", "text/csv; charset=utf-8")],
    )

    def chunks():
        # Nguồn dữ liệu hữu hạn trong bộ nhớ, không mở file bên ngoài.
        with BytesIO(b"code,quantity\nA,3\nB,5\n") as source:
            while True:
                block = source.read(8)
                if not block:
                    break
                yield block

    return chunks()
```

Generator trên cho phép máy chủ nhận từng đoạn. Tài nguyên được tạo bên trong generator và khối `with` chịu trách nhiệm đóng nó khi quá trình duyệt kết thúc hoặc generator được đóng sau khi đã bắt đầu.

Lợi ích và giới hạn cần tách biệt:

| Thuộc tính | Streaming WSGI mang lại điều gì? |
| --- | --- |
| Bộ nhớ | Có thể giảm bộ nhớ body nếu nguồn và middleware cũng xử lý từng phần |
| Thời gian có dữ liệu đầu tiên | Có thể tốt hơn nếu có thể sinh sớm và các tầng sau không gom lại |
| Slot thực thi | Trong mô hình sync thông thường, vẫn phục vụ response cho đến khi hoàn tất |
| Chờ I/O giữa các đoạn | Không tự trở thành một điểm nhường điều khiển bất đồng bộ theo hợp đồng WSGI |
| Client đọc chậm | Có thể kéo dài thời gian phục vụ, tùy buffering và thiết kế máy chủ |

`yield b""` không biến ứng dụng thành một event loop. Tương tự, dùng generator thay cho list không khiến truy vấn cơ sở dữ liệu đồng bộ tự chạy nền.

Một reverse proxy có thể đệm response rồi gửi dần tới client, làm thay đổi nơi chịu chi phí của client chậm. Vì vậy phải quan sát cấu hình thực tế trước khi kết luận một request dài luôn giữ đúng một thread theo một cách giống nhau ở mọi máy chủ.

## 9. Lỗi, thời điểm gửi header và giải phóng tài nguyên

Ứng dụng có thể phát sinh lỗi trước khi chọn response, trong lúc tạo body hoặc giữa hai đoạn streaming. Ba thời điểm này không có cùng khả năng phục hồi.

| Thời điểm | Cách suy nghĩ đúng |
| --- | --- |
| Chưa khai báo/gửi response | Có thể tạo response lỗi thích hợp, chẳng hạn `400 Bad Request` cho đầu vào không hợp lệ |
| Đã gọi `start_response`, chưa thực sự gửi header | Cơ chế xử lý ngoại lệ của WSGI có thể cho phép thay response theo quy tắc `exc_info` |
| Header/body đã gửi một phần | Không thể quay lại đổi mã status mà client đã nhận; cần ghi nhận lỗi và xử lý kết thúc theo máy chủ |

Tham số thứ ba `exc_info` của `start_response` phục vụ tình huống xử lý ngoại lệ theo hợp đồng WSGI. Nó không phải quyền ghi đè response bất cứ lúc nào. Nếu header đã được gửi, máy chủ phải xử lý theo quy tắc truyền lại ngoại lệ; tự gọi `start_response("500 Internal Server Error", headers)` lần nữa mà bỏ qua quy tắc này không sửa được response đã đi ra ngoài.

Đối với streaming, lỗi có thể xuất hiện sau khi một số dữ liệu hợp lệ đã được gửi. Không nên nối một trang HTML báo lỗi vào giữa file CSV rồi coi response đã thành công. Phần theo dõi cần phân biệt response hoàn tất với response bị cắt giữa chừng.

Tài nguyên gắn với request cần có chủ sở hữu rõ ràng:

- Đóng cursor và trả kết nối về pool khi không còn dùng.
- Không kết thúc context quá sớm nếu generator vẫn còn cần truy cập tài nguyên đó.
- Thiết kế `close()`/`finally` cho iterable khi cần dọn dẹp, vì máy chủ có thể dừng duyệt trước khi hết body.
- Không dựa vào biến toàn cục hoặc bộ thu gom rác để xác định thời điểm hoàn tất request.

Một điểm dễ nhầm: `finally` đặt trong thân generator chưa chắc đã chạy nếu generator chưa từng được bắt đầu. Vì thế, khi dùng generator để quản lý tài nguyên, cần cân nhắc tạo tài nguyên bên trong phạm vi thực sự được duyệt, như ví dụ `BytesIO` ở trên, hoặc dùng một đối tượng iterable có cơ chế `close()` sở hữu tài nguyên một cách tường minh.

## 10. Chọn biện pháp theo loại công việc

Không phải cứ gặp giới hạn đồng bộ là phải viết lại toàn bộ ứng dụng.

| Tình huống | Hướng xử lý phù hợp để đánh giá |
| --- | --- |
| CRUD ngắn, truy vấn có chỉ mục, tải vừa phải | WSGI cùng cấu hình worker hợp lý thường là phương án đơn giản |
| Thời gian chờ cơ sở dữ liệu tăng | Kiểm tra truy vấn, pool, transaction và timeout trước khi chỉ tăng worker |
| API phụ thuộc chậm | Giới hạn thời gian chờ, giới hạn đồng thời và có cách trả lỗi rõ ràng |
| Tác vụ nặng không cần trả kết quả ngay | Chuyển sang hàng đợi công việc, trả mã công việc để theo dõi |
| Nhiều kết nối chờ lâu hoặc giao tiếp hai chiều | Đánh giá mô hình ASGI và thư viện I/O bất đồng bộ phù hợp |
| Công việc chủ yếu dùng CPU | Cân nhắc tách xử lý, số process và tài nguyên CPU; đổi giao diện web không tự làm phép tính nhanh hơn |

Thêm thread có thể hữu ích cho tải chờ I/O, nhưng hiệu quả còn phụ thuộc máy chủ, thư viện và tài nguyên dùng chung. Với công việc CPU, cần xét môi trường thực thi Python và khả năng song song thực tế thay vì suy luận đơn giản từ số thread.

Đưa công việc ra nền cần một cơ chế vận hành thật sự: lưu trạng thái, xử lý lỗi, thử lại có kiểm soát và tránh thực hiện lặp tác động nghiệp vụ. Khởi tạo một thread tùy tiện rồi trả response không tương đương một hệ thống hàng đợi bền vững; process có thể khởi động lại trước khi thread hoàn thành.

### Ranh giới với ASGI

WSGI biểu diễn tương tác qua `environ`, `start_response` và iterable body đồng bộ. ASGI dùng giao diện trao đổi sự kiện với các thao tác nhận/gửi có thể chờ bất đồng bộ, phù hợp hơn cho các trường hợp cần nhiều tác vụ I/O chồng lấp hoặc kết nối sống lâu.

Tuy nhiên, chuyển hàm sang `async def` không đủ:

```python
async def application(environ, start_response):
    return [b"ready\n"]
```

Định nghĩa trên trả về coroutine khi được gọi, không phải iterable `bytes` như một WSGI server thông thường mong đợi. Cần giao diện triển khai hoặc lớp chuyển đổi phù hợp. Ngược lại, một lớp chuyển đổi không tự loại bỏ mọi lời gọi đồng bộ đang chặn ở tầng cơ sở dữ liệu, API hay filesystem.

WSGI cũng không có hợp đồng WebSocket chuẩn tương đương ASGI. Không suy ra khả năng hỗ trợ giao tiếp hai chiều chỉ từ việc một HTTP response có thể streaming.

## 11. Quan sát và kiểm thử đúng ranh giới

Một fixture một request xác nhận được định dạng response và các nhánh xử lý, nhưng không chứng minh được thông lượng, an toàn đồng thời hay hành vi khi client ngắt kết nối.

Khi đánh giá một dịch vụ thật trong phạm vi được phép, cần phân biệt các câu hỏi:

- **Tính đúng hợp đồng:** Status và headers có đúng kiểu không? Mọi đoạn body có là `bytes` không?
- **Tính đúng nghiệp vụ:** Đường dẫn, phương thức, kiểm tra dữ liệu và mã lỗi có đúng không?
- **Vòng đời:** Có lỗi khi duyệt generator không? Tài nguyên có được đóng khi dừng sớm không?
- **Hiệu năng:** Thời gian chờ slot, chờ pool và chờ API chiếm bao nhiêu? Có request bị timeout không?
- **Triển khai:** Số process/thread, buffering và giới hạn kết nối có đúng với giả định thiết kế không?

Đo request streaming phải bao phủ cả quá trình duyệt và đóng iterable. Chỉ ghi “hàm ứng dụng trả về sau 1 ms” có thể che mất 5 giây sinh và gửi body. Cũng không nên chỉ nhìn thời gian trung bình: một nhóm nhỏ request rất chậm có thể giữ nhiều slot và làm cả hàng đợi tăng lên.

Các bài đối chiếu dưới đây chỉ sử dụng dữ kiện hữu hạn. Không cần chạy tải hay gửi request đến hệ thống bên ngoài.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Trả `["ready"]` hoặc `b"ready"` trực tiếp | Lần lượt sinh `str` hoặc số nguyên, không phải các đoạn `bytes` mà WSGI yêu cầu | Mã hóa văn bản thành `payload` rồi trả `[payload]`; duyệt từng đoạn để đối chiếu kiểu |
| Đặt `Content-Length` bằng `len(message)` trước mã hóa | Số ký tự khác số byte UTF-8, khiến độ dài khai báo sai | Tạo `payload = message.encode("utf-8")`, dùng `str(len(payload))`; tính lại khi biến đổi body |
| Gọi `wsgi.input.read()` không giới hạn khi thiếu độ dài | Có thể chờ dữ liệu hoặc giữ body quá lớn trong bộ nhớ | Kiểm tra định dạng, giới hạn `CONTENT_LENGTH`, đọc số byte đã chấp nhận và xử lý dữ liệu thiếu; trường hợp không có độ dài phải theo hợp đồng máy chủ/framework |
| Gọi lại `start_response` để đổi `500` sau khi đã gửi một phần CSV | Status đã truyền không thể thu hồi; chèn HTML còn làm hỏng định dạng CSV | Bắt lỗi đầu vào trước khi gửi; với lỗi streaming, ghi nhận response bị cắt, dọn tài nguyên và tuân thủ cơ chế lỗi của máy chủ thay vì ghép trang lỗi |
| Chỉ đo lời gọi `application(...)`, bỏ qua duyệt và đóng generator | Công việc thực có thể diễn ra lúc duyệt; số đo thấp giả tạo, tài nguyên có thể còn bị giữ | Bao phủ cả lời gọi, vòng duyệt và `close()` trong theo dõi vòng đời; dùng `finally` bảo đảm dọn dẹp |
| Coi `yield` hoặc tăng worker là đã hết chờ I/O | Generator WSGI vẫn đồng bộ; thêm slot có thể chỉ tăng số request chờ pool | Tính thời gian giữ slot và giới hạn pool theo giả định cụ thể; tối ưu phụ thuộc, giới hạn đồng thời hoặc đánh giá ASGI với thư viện I/O phù hợp |

## Bài thực hành

**Bài 1 — Kiểu dữ liệu và body.** Một ứng dụng trả `return ["Đã lưu"]`, đồng thời đặt `Content-Length` bằng `len("Đã lưu")`. Nêu hai vấn đề tại ranh giới WSGI và viết ba biểu thức sửa: tạo payload, tạo độ dài header và trả body. Chỉ dùng chuỗi đã cho, không cần máy chủ.

**Bài 2 — Giới hạn đồng bộ.** Một dịch vụ có ba slot sync. Mỗi request chiếm slot 150 ms, gồm 15 ms CPU và 135 ms chờ API. Bỏ qua các chi phí khác và giả sử API không có giới hạn riêng:

1. Ước lượng thông lượng trần lý tưởng.
2. Nếu bốn request đến cùng lúc và đều mất 150 ms xử lý, request thứ tư hoàn tất sau bao lâu kể từ lúc đến?
3. Vì sao CPU chưa đầy vẫn có thể xuất hiện hàng đợi?

Đầu ra là hai kết quả có đơn vị và một lời giải thích theo slot, không phải số liệu đo tải.

**Bài 3 — Streaming và ngoại lệ.** Một generator trả được một đoạn CSV rồi gặp lỗi truy vấn. Header đã được gửi. Có thể đổi status thành `500` và chèn trang lỗi HTML vào body không? Viết phương án xử lý gồm quyết định về status/body, việc dọn dẹp và cách ghi nhận response chưa hoàn tất. Chỉ phân tích dữ kiện đã cho, không cần truy vấn thật.

**Bài 4 — Chọn mô hình.** Endpoint X chỉ đọc một bản ghi và trả JSON trong một request ngắn; endpoint Y giữ nhiều kết nối mở để trao đổi dữ liệu hai chiều. Lập bảng hai dòng: lựa chọn giao diện triển khai cần đánh giá, lý do và một điều kiện kỹ thuật phải kiểm chứng cho mỗi endpoint. Giải thích vì sao hai endpoint không nhất thiết cùng lựa chọn và vì sao đổi sang `async def` đơn thuần chưa đủ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Body đang sinh `str` thay vì `bytes`; độ dài đang tính theo ký tự thay vì byte UTF-8. Tạo `payload = "Đã lưu".encode("utf-8")`, tạo header `("Content-Length", str(len(payload)))` và trả `return [payload]`. Cả body và độ dài cùng dựa trên một payload nên không lệch khi có dấu tiếng Việt.

**Bài 2.** Thông lượng trần lý tưởng là `3 / 0,15 = 20 request/giây`. Ba request đầu hoàn tất khoảng 150 ms; request thứ tư chờ một slot rồi xử lý 150 ms, nên hoàn tất khoảng 300 ms. Trong 135 ms chờ API của mỗi request, slot vẫn đang được giữ theo mô hình sync đã cho, dù không dùng nhiều CPU. Hai con số là kết quả lý tưởng của giả định, không phải cam kết triển khai.

**Bài 3.** Không thể đổi status đã gửi. Chèn HTML vào CSV làm sai định dạng mà vẫn không thay được status ban đầu. Cần để cơ chế xử lý lỗi của máy chủ quản lý việc kết thúc response, ghi nhận response chưa hoàn tất và bảo đảm tài nguyên được giải phóng khi iterable bị đóng. Không ghi nhận thành công chỉ vì đã chọn status ban đầu; biện pháp cụ thể phải phù hợp hợp đồng máy chủ/framework.

**Bài 4.** Một bảng đáp án phù hợp:

| Endpoint | Giao diện cần đánh giá | Lý do | Điều kiện phải kiểm chứng |
| --- | --- | --- | --- |
| X | WSGI | Request đọc một bản ghi và trả JSON có vòng đời ngắn, có thể triển khai đơn giản | Truy vấn, pool và số slot đáp ứng độ trễ mong muốn |
| Y | ASGI với giao thức hai chiều phù hợp | Nhiều kết nối sống lâu cần hợp đồng nhận/gửi sự kiện, không chỉ streaming HTTP một chiều | Máy chủ, framework và thư viện I/O hỗ trợ giao thức và cách chờ bất đồng bộ cần thiết |

Quyết định còn phụ thuộc tải và vận hành. `async def` trả coroutine thay vì iterable WSGI; cần giao diện triển khai hoặc lớp chuyển đổi phù hợp. Lớp chuyển đổi cũng không tự loại bỏ lời gọi đồng bộ đang chặn ở tầng dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. WSGI là giao thức HTTP, framework hay giao diện giữa máy chủ và ứng dụng? Vì sao phải phân biệt?
2. Gọi `start_response` có đồng nghĩa headers đã tới client không? Điều gì thay đổi nếu headers thực sự đã được gửi?
3. `wsgi.multithread = True` có làm dictionary toàn cục tự an toàn trước truy cập đồng thời không? Vì sao?
4. Vì sao response `HEAD /health` có thể không có body nhưng vẫn có `Content-Length` khác 0?
5. Vì sao một fixture hoàn tất một request không chứng minh được thông lượng hoặc khả năng chịu client chậm của dịch vụ?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. WSGI là giao diện giữa máy chủ ứng dụng và ứng dụng Python. HTTP là giao thức trao đổi với client, còn framework cung cấp tiện ích nghiệp vụ; phân biệt giúp đặt đúng trách nhiệm phân tích HTTP, định tuyến và tạo response.
2. Không. `start_response` khai báo status và headers, còn việc gửi phụ thuộc quá trình duyệt và máy chủ. Khi headers đã thực sự gửi, ứng dụng không thể quay lại đổi status; lỗi phải được xử lý theo vòng đời response đã bắt đầu.
3. Không. Cờ này mô tả bối cảnh có thể gọi ứng dụng từ nhiều thread, không cung cấp khóa hoặc bảo vệ thao tác nhiều bước; dữ liệu dùng chung vẫn cần thiết kế đồng thời phù hợp.
4. `HEAD` trả metadata của biểu diễn `GET` tương ứng nhưng không truyền body. Vì vậy độ dài có thể là số byte của thông báo `GET`, không phải số byte thực gửi trong body của `HEAD`.
5. Fixture không mô phỏng hàng đợi, chờ pool, buffering, timeout hoặc nhiều client. Nó chỉ đối chiếu hợp đồng và nhánh xử lý trong dữ kiện hữu hạn; kết luận hiệu năng cần dữ kiện triển khai riêng, không thể suy ra từ một lần gọi trong bộ nhớ.

</details>

## Checklist trước khi xuất bản

- [ ] Status là `str`, response headers là danh sách cặp `str`, mọi đoạn body là `bytes`.
- [ ] `Content-Length` nếu có được tính từ payload byte cuối cùng, kể cả thông báo tiếng Việt.
- [ ] Bảng đối chiếu nêu rõ kết quả của `GET /health`, `HEAD /health`, đường dẫn thiếu và phương thức không hỗ trợ.
- [ ] Nhánh `HEAD` không sinh body; nhánh `405` có header `Allow` đúng chính sách.
- [ ] Mọi cách đọc body đều có giới hạn rõ, không dùng thiếu `CONTENT_LENGTH` để biện minh cho đọc vô hạn.
- [ ] Luồng lỗi phân biệt trước và sau khi gửi headers, không ghép HTML lỗi vào body CSV đang truyền.
- [ ] Vòng đời quan sát bao gồm duyệt iterable và gọi `close()` khi có, kể cả kết thúc sớm.
- [ ] Ước lượng thông lượng ghi đủ số slot, thời gian giữ slot, đơn vị và các giả định về phụ thuộc.
- [ ] Phân biệt fixture bộ nhớ với máy chủ thật, streaming đồng bộ với I/O bất đồng bộ và khả năng hai chiều.

## Kết luận

WSGI chuẩn hóa một ranh giới nhỏ nhưng quan trọng: máy chủ đưa request qua `environ`, ứng dụng khai báo response bằng `start_response` và sinh body dưới dạng iterable `bytes`. Phải theo dõi toàn bộ vòng đời, bao gồm quá trình duyệt và đóng iterable, mới hiểu request đã thực sự hoàn tất hay chưa.

Giới hạn đồng bộ chủ yếu bộc lộ khi request giữ slot lâu để chờ I/O hoặc truyền dữ liệu. Nhiều process/thread có thể tăng mức đồng thời nhưng không xóa giới hạn cơ sở dữ liệu, API, bộ nhớ hay CPU. Nắm rõ điểm này giúp lựa chọn giữa tối ưu ứng dụng WSGI, điều chỉnh triển khai, tách tác vụ nền và sử dụng ASGI theo đúng nhu cầu.

## Tài liệu tham khảo

- [PEP 3333 — Python Web Server Gateway Interface v1.0.1](https://peps.python.org/pep-3333/)
  Tra cứu hợp đồng `environ`, `start_response`, iterable `bytes`, `exc_info`, streaming và trách nhiệm `close()`.
- [Python Standard Library — wsgiref](https://docs.python.org/3/library/wsgiref.html)
  Tra cứu triển khai tham chiếu, tiện ích WSGI và bộ kiểm tra giao diện; fixture nhỏ trong bài không thay thế các thành phần này.
- [Gunicorn — Tài liệu chính thức](https://docs.gunicorn.org/)
  Tra cứu mục Design về worker sync, threads và buffering để phân biệt giới hạn giao diện WSGI với lựa chọn cấu hình máy chủ.
