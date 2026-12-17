# Mô hình request response và vòng đời xử lý một yêu cầu

> **Trọng tâm bài học:** Theo dõi một request từ client qua máy chủ, middleware và nghiệp vụ đến khi response được gửi và tài nguyên được giải phóng. **Nguyên tắc cốt lõi:** Tách biệt ba mốc nghiệp vụ hoàn tất, ứng dụng chuẩn bị xong phản hồi và client nhận đủ phản hồi; không suy ra mốc sau chỉ từ việc handler đã return.

## Mục tiêu học tập

- Chỉ ra phần nào của request là method, đường dẫn, query, header và body.
- Phân biệt máy chủ HTTP, giao diện WSGI/ASGI, framework và mã nghiệp vụ.
- Lập sơ đồ một yêu cầu từ lúc được tiếp nhận tới lúc dữ liệu phản hồi được gửi đi.
- Giải thích vì sao lỗi kết nối hoặc timeout không cho biết chắc giao dịch nghiệp vụ đã thất bại.
- Tổ chức dữ liệu theo từng request, xử lý lỗi và đóng tài nguyên đúng ranh giới.

Một API trả về JSON, một trang HTML được render trên máy chủ và một biểu mẫu gửi dữ liệu đều dựa trên cùng một mô hình: client gửi một **request** mô tả điều mình muốn; hệ thống phía máy chủ xử lý và trả một **response**. Trong ứng dụng Python, hàm xử lý route chỉ là một đoạn của quá trình đó. Trước nó còn có kết nối mạng, máy chủ HTTP, middleware; sau nó còn có tuần tự hóa dữ liệu, truyền phản hồi và giải phóng tài nguyên.

Bài học này xây dựng cách đọc toàn bộ vòng đời ấy để thiết kế, kiểm thử và vận hành ứng dụng Python. Ví dụ dùng một ứng dụng WSGI đồng bộ, chỉ với thư viện chuẩn. Các nguyên tắc về ranh giới xử lý, lỗi, trạng thái và tài nguyên cũng áp dụng khi ứng dụng chạy qua ASGI.

## 1. Request và response là các thông điệp

### 1.1. Mô hình tối thiểu

```text
Client                         Hệ thống máy chủ
  |                                   |
  | -------- HTTP request ----------> |
  |                                   | kiểm tra, đọc/ghi dữ liệu,
  |                                   | thực hiện nghiệp vụ
  | <------- HTTP response ---------- |
  |                                   |
```

Client có thể là trình duyệt, ứng dụng di động, chương trình Python hoặc một dịch vụ khác. Máy chủ có thể trả nội dung trực tiếp, gọi cơ sở dữ liệu, gọi một API bên ngoài hoặc đọc một cache.

Trong một trao đổi HTTP thông thường, một request dẫn tới một phản hồi cuối cùng. HTTP còn có các phản hồi thông tin `1xx` trước phản hồi cuối cùng. Một response cũng có thể được gửi dần theo nhiều phần; các phần ấy vẫn thuộc cùng một response, không phải nhiều response cuối cùng độc lập.

Một trang web thường tạo nhiều request: lấy HTML, CSS, JavaScript, ảnh và dữ liệu API. Việc người dùng chỉ thấy một trang không có nghĩa phía máy chủ chỉ xử lý một yêu cầu.

### 1.2. Request không đồng nhất với kết nối

Kết nối là phương tiện vận chuyển; request là một công việc ở tầng HTTP. Một kết nối có thể được tái sử dụng cho nhiều request. HTTP/2 có thể ghép nhiều luồng trên cùng một kết nối; HTTP/3 sử dụng QUIC làm nền tảng vận chuyển. Vì vậy:

- Không dùng kết nối mạng làm định danh của một phiên đăng nhập.
- Không giả định mỗi request phải thực hiện lại toàn bộ thiết lập kết nối.
- Không suy rằng một kết nối tương ứng với một người dùng hoặc một hàm Python đang chạy.

HTTP được gọi là giao thức không lưu trạng thái theo nghĩa mỗi request mang ngữ nghĩa độc lập; bản thân HTTP không tự nhớ tiến trình nghiệp vụ của người dùng. Ứng dụng vẫn có thể lưu trạng thái trong cơ sở dữ liệu, cache hoặc kho session. Cookie có thể mang một mã session để ứng dụng tra cứu trạng thái ấy trong các request sau.

## 2. Đọc một request và một response

Ví dụ người dùng gọi:

```text
http://127.0.0.1:8000/greetings?name=Lan
```

Cách biểu diễn gần với HTTP/1.1 để dễ đọc:

```http
GET /greetings?name=Lan HTTP/1.1
Host: 127.0.0.1:8000
Accept: application/json

```

Phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Request-ID: 6f2c9d40

{"message":"Xin chào, Lan!"}
```

Các ví dụ văn bản trên lược bớt những header do máy chủ quản lý, chẳng hạn thông tin xác định độ dài nội dung. HTTP/2 và HTTP/3 không truyền thông điệp theo đúng dạng dòng văn bản này, nhưng vẫn giữ các khái niệm method, header, status và nội dung.

### 2.1. Những phần ứng dụng cần hiểu

| Thành phần | Vai trò trong ví dụ | Điều cần lưu ý |
|---|---|---|
| Method | `GET` | Mô tả ý định theo ngữ nghĩa HTTP; route phải kiểm tra method, không chỉ đường dẫn. |
| Đường dẫn | `/greetings` | Dùng để chọn tài nguyên hoặc route. |
| Query string | `name=Lan` | Là dữ liệu đầu vào, phải giải mã và kiểm tra; một khóa có thể xuất hiện nhiều lần. |
| Header request | `Accept: application/json` | Truyền metadata, thông tin xác thực hoặc yêu cầu biểu diễn dữ liệu. |
| Body request | Không có trong ví dụ | Thường mang JSON, dữ liệu biểu mẫu hoặc tệp, tùy hợp đồng endpoint. |
| Status response | `200` | Cho client biết kết quả xử lý ở mức HTTP. |
| Header response | `Content-Type`, `X-Request-ID` | Mô tả nội dung, chính sách hoặc thông tin theo dõi. |
| Body response | Một đối tượng JSON | Nội dung mà client sẽ đọc và diễn giải. |

`Accept` nói client muốn nhận kiểu dữ liệu nào. `Content-Type` nói phần nội dung đang gửi có kiểu gì. Đặt `Content-Type: application/json` không tự biến một chuỗi Python thành JSON; ứng dụng vẫn phải tuần tự hóa dữ liệu đúng định dạng.

URL có thể có fragment như `#details`. Fragment được client dùng và không được gửi như một phần của request target tới máy chủ. Ngược lại, query được gửi tới máy chủ và có thể đi vào lịch sử truy cập hoặc log. Không đặt mật khẩu, token hay dữ liệu nhạy cảm vào query.

### 2.2. Method và status phải phù hợp với kết quả

Để theo dõi vòng đời, trước hết chỉ cần nắm một số trường hợp:

- `GET` dùng để lấy một biểu diễn; không thiết kế nó để tạo đơn hàng hoặc thực hiện thay đổi nghiệp vụ mà người dùng yêu cầu.
- `HEAD` có ngữ nghĩa gần với `GET`, nhưng response không chứa body.
- `POST` thường dùng để gửi dữ liệu cho máy chủ xử lý hoặc tạo tài nguyên theo hợp đồng endpoint.
- `200` biểu thị xử lý thành công; `201` phù hợp khi đã tạo tài nguyên; `204` biểu thị thành công mà không có nội dung phản hồi.
- `400` có thể dùng khi đầu vào không hợp lệ; `404` khi không tìm thấy route hoặc tài nguyên; `405` khi đường dẫn có tồn tại nhưng không hỗ trợ method đó. Phản hồi `405` cần có header `Allow`.
- `500` dành cho lỗi không mong đợi trong hệ thống. Lỗi đã biết do dữ liệu đầu vào không nên bị gom hết thành `500`.

Không gắn một body JSON vào mọi status một cách máy móc. Chẳng hạn `204` không có nội dung phản hồi. Framework thường hỗ trợ các quy tắc này, nhưng người viết handler vẫn phải chọn đúng kết quả nghiệp vụ.

## 3. Toàn bộ đường đi của một request Python

Một cấu hình triển khai có thể có dạng:

```mermaid
flowchart TD
    C["Client gửi request"] --> P["Proxy hoặc cổng tiếp nhận"]
    P --> S["Máy chủ chuyển sang WSGI hoặc ASGI"]
    S --> M["Middleware tạo ngữ cảnh request"]
    M --> R["Router chọn đường dẫn và method"]
    R --> V["Kiểm tra đầu vào, danh tính và quyền"]
    V --> H["Handler gọi service nghiệp vụ"]
    H --> D["Cơ sở dữ liệu, cache hoặc dịch vụ ngoài"]
    D --> J["Chọn status, header và tuần tự hóa body"]
    V -->|"Đầu vào không hợp lệ"| E["Tạo phản hồi lỗi có kiểm soát"]
    H -->|"Ngoại lệ trước khi gửi"| E
    E --> O["Response đi ngược middleware tới máy chủ"]
    J --> O
    O --> T["Máy chủ gửi phản hồi cho client"]
    T --> F["Đóng hoặc trả tài nguyên về pool"]
```

Không phải ứng dụng nào cũng có mọi lớp. Máy chủ ứng dụng có thể nhận HTTP trực tiếp; nền tảng triển khai cũng có thể quản lý phần proxy cho bạn. Quan trọng là biết lớp nào đang chịu trách nhiệm trong cấu hình thực tế.

Sơ đồ mô tả luồng ứng dụng điển hình, không phải bảo đảm mọi request đi tới handler. Proxy, middleware hoặc router có thể trả lỗi sớm; mỗi lớp phải dọn tài nguyên mà chính nó đã cấp. Với streaming, một phần dữ liệu có thể đã tới client trước khi tài nguyên được đóng; với phản hồi được buffer, một số tài nguyên có thể được giải phóng trước bước gửi.

### Bước 1: Client chuẩn bị và gửi yêu cầu

Client tạo URL, method, header và body theo hợp đồng API. Nếu cần, nó phân giải tên miền, thiết lập kết nối và thực hiện bắt tay TLS cho HTTPS. Các bước kết nối có thể đã hoàn thành từ trước nếu đang tái sử dụng kết nối.

HTTPS bảo vệ dữ liệu trên chặng kết nối được mã hóa. Nếu TLS kết thúc tại proxy, chặng từ proxy tới ứng dụng là một chặng khác và cần được cấu hình riêng. Ứng dụng không nên tự tin tưởng mọi header tự nhận là “đã chuyển tiếp từ HTTPS”; chỉ tin các proxy được cấu hình là đáng tin cậy.

### Bước 2: Lớp tiếp nhận áp dụng giới hạn

Proxy hoặc máy chủ có thể từ chối request trước khi mã Python được gọi, ví dụ vì nội dung quá lớn, định dạng HTTP không được chấp nhận hoặc hệ thống đang quá tải. Một trang lỗi người dùng nhìn thấy vì thế chưa chắc do framework tạo ra.

Cần có giới hạn thời gian và kích thước hợp lý ở lớp tiếp nhận, bên cạnh kiểm tra dữ liệu trong ứng dụng. Kiểm tra nghiệp vụ không thay thế được giới hạn tài nguyên.

### Bước 3: Máy chủ chuyển HTTP sang giao diện Python

Máy chủ HTTP phân tích thông điệp và chuyển dữ liệu sang giao diện mà ứng dụng hiểu:

- **WSGI:** ứng dụng nhận `environ` cùng hàm `start_response`; trả về một iterable chứa các phần body dạng `bytes`. `environ` chứa method, đường dẫn, query và các thông tin của request.
- **ASGI:** ứng dụng nhận `scope`, `receive`, `send`; đọc và gửi các sự kiện. Với HTTP, sự kiện có thể mô tả các phần body đến hoặc đi. ASGI còn có các loại scope khác như WebSocket và lifespan.

WSGI/ASGI là giao diện giữa máy chủ và ứng dụng, không phải framework, cũng không phải cơ sở dữ liệu. Framework tạo lớp trừu tượng thuận tiện hơn, chẳng hạn đối tượng `request`, bộ định tuyến và đối tượng `response`.

Một hàm `async def` không tự làm mọi thao tác bên trong trở thành không chặn. Trong ứng dụng bất đồng bộ, gọi I/O đồng bộ chậm ngay trên event loop vẫn có thể giữ chân các request khác. Phải chọn thư viện và cách chạy phù hợp với mô hình máy chủ.

### Bước 4: Tạo ngữ cảnh và chạy middleware

Middleware là lớp xử lý bao quanh handler. Các nhiệm vụ thường gặp gồm tạo mã theo dõi, đo thời gian, phục hồi ngữ cảnh xác thực và chuyển ngoại lệ thành phản hồi lỗi thống nhất.

Nếu request đi qua middleware A, rồi B, rồi handler, phần xử lý response thường đi ngược B rồi A. Middleware có thể kết thúc sớm, ví dụ trả `401` trước khi gọi handler. Thứ tự middleware vì thế ảnh hưởng tới cả hành vi và khả năng quan sát lỗi.

Ngữ cảnh của request có thể chứa:

- Mã request để tìm log liên quan.
- Danh tính đã được xác thực, nếu endpoint yêu cầu.
- Thông tin về transaction hoặc tài nguyên được cấp cho yêu cầu đó.
- Mốc thời gian và các metadata phục vụ đo đạc.

Các dữ liệu này phải được cách ly giữa các request. Không lưu “người dùng hiện tại” trong một biến global có thể bị request khác ghi đè. Biến global chỉ phù hợp với dữ liệu hoặc đối tượng dùng chung đã được thiết kế an toàn cho mô hình đồng thời, chẳng hạn cấu hình bất biến hoặc một pool kết nối được quản lý đúng cách.

### Bước 5: Chọn route, đọc và kiểm tra đầu vào

Router chọn handler dựa trên đường dẫn và method. Sau đó, hoặc xen kẽ qua các thành phần của framework, ứng dụng thực hiện:

1. Giải mã query, header, path parameter và body theo định dạng đã thỏa thuận.
2. Kiểm tra kiểu, miền giá trị, độ dài và các quy tắc cần thiết.
3. Xác thực danh tính, nếu có yêu cầu đăng nhập.
4. Kiểm tra quyền thực hiện hành động trên tài nguyên cụ thể.

Thứ tự chi tiết phụ thuộc framework và hợp đồng endpoint, nhưng không được thực hiện tác dụng phụ nghiệp vụ trước các kiểm tra bắt buộc. “Đã đăng nhập” cũng không đồng nghĩa với “được phép xem đơn hàng này”.

Phân tích JSON thành công chỉ chứng minh dữ liệu có cú pháp JSON hợp lệ. Nó chưa chứng minh có đủ field, field đúng kiểu, hoặc người gửi có quyền dùng các giá trị ấy.

### Bước 6: Thực hiện nghiệp vụ và làm việc với dữ liệu

Handler nên điều phối việc đọc đầu vào, gọi service nghiệp vụ và chọn response. Các quy tắc tính toán, quyền hạn hoặc thay đổi trạng thái phức tạp nên nằm trong lớp nghiệp vụ có thể kiểm thử độc lập với HTTP.

Nếu request cập nhật cơ sở dữ liệu, cần xác định rõ phạm vi transaction. Với một tác vụ cập nhật thông thường:

```text
kiểm tra đầu vào và quyền
  -> bắt đầu đơn vị công việc
  -> đọc / ghi dữ liệu
  -> commit khi thành công hoặc rollback khi thất bại
  -> trả kết quả đã thống nhất
```

Không commit chỉ vì handler đã chạy tới cuối một nhánh nếu trước đó có lỗi bị nuốt mất. Cũng không giữ transaction mở trong lúc gửi một tệp lớn cho client nếu không có lý do rõ ràng.

Một transaction cơ sở dữ liệu không tự bao trùm được một lệnh gọi sang hệ thống khác. Nếu vừa lưu đơn hàng vừa gửi thông báo qua dịch vụ bên ngoài, cần thiết kế cách xử lý trường hợp chỉ một trong hai thao tác thành công. Đây là ranh giới nghiệp vụ, không phải vấn đề có thể giải quyết bằng cách đổi status HTTP.

### Bước 7: Tạo response và tuần tự hóa dữ liệu

Ứng dụng chọn status, header và dữ liệu trả về, rồi chuyển dữ liệu thành JSON, HTML hoặc dạng bytes khác. Bước này vẫn có thể lỗi, chẳng hạn trả một kiểu dữ liệu mà bộ mã hóa JSON không hỗ trợ.

Không trả trực tiếp mọi field của một bản ghi cơ sở dữ liệu. Hãy chọn rõ dữ liệu được công khai. Đối tượng nội bộ có thể chứa thông tin riêng tư hoặc cấu trúc mà client không nên phụ thuộc.

Nếu endpoint báo thành công cho một thay đổi bền vững, việc xác nhận thay đổi đó phải diễn ra trước khi bắt đầu gửi phản hồi thành công. Khi phù hợp, có thể chuẩn bị trước nội dung cần tuần tự hóa để phát hiện lỗi sớm, nhưng không đưa nội dung thành công ra mạng khi thao tác quyết định vẫn có thể thất bại.

### Bước 8: Bắt đầu gửi phản hồi

Sau khi status và header đã thực sự được gửi, ứng dụng không thể quay lại thay `200` thành `500` trong cùng response. Với phản hồi được buffer, nhiều framework có thể thay phản hồi lỗi trước thời điểm này. Với streaming, lỗi ở giữa luồng có thể chỉ còn được biểu hiện bằng luồng bị ngắt hoặc một thông điệp lỗi theo giao thức ứng dụng đã định trước.

Trong WSGI, việc gọi `start_response` cung cấp status và header cho máy chủ; đừng xem riêng lời gọi đó là bằng chứng client đã nhận header. Máy chủ còn phải tiêu thụ iterable và ghi dữ liệu ra kết nối. Tương tự, “handler đã return” không đồng nghĩa “client đã nhận đủ body”.

### Bước 9: Hoàn tất và giải phóng tài nguyên

Đóng hoặc trả lại pool những tài nguyên thuộc request: session cơ sở dữ liệu, file, response từ dịch vụ bên ngoài và ngữ cảnh theo dõi. Dùng context manager hoặc cơ chế teardown của framework, bảo đảm cả nhánh thành công lẫn nhánh ngoại lệ đều được xử lý.

Tài nguyên phục vụ streaming cần tồn tại cho tới khi luồng kết thúc hoặc bị đóng. Mở file trong một khối `with` rồi trả về một generator đọc file sau khi đã thoát khối đó sẽ khiến file bị đóng quá sớm.

Ghi nhận kết quả, thời gian xử lý và lỗi theo đúng lớp đo. Log ở handler chỉ thấy thời gian xử lý handler; log ở máy chủ có thể phản ánh thêm quá trình gửi body. Không gán cả hai cùng một ý nghĩa “thời gian người dùng chờ”.

## 4. Sản phẩm mẫu: ứng dụng WSGI nhìn rõ ranh giới xử lý

Ví dụ dưới đây chạy với Python 3.10 trở lên và không cần cài thêm gói. Endpoint duy nhất là `GET /greetings?name=Lan`; hỗ trợ thêm `HEAD` để lấy metadata mà không nhận body. `name` phải có đúng một giá trị không rỗng, tối đa 50 ký tự sau khi bỏ khoảng trắng đầu cuối. Endpoint chỉ chấp nhận query `name`.

Ứng dụng minh họa ba lớp: xử lý HTTP ở `app`, chọn route và kiểm tra đầu vào ở `dispatch`, nghiệp vụ đơn giản ở `make_greeting`.

```python
# app.py
import json
import logging
import time
from http import HTTPStatus
from urllib.parse import parse_qs
from uuid import uuid4
from wsgiref.simple_server import make_server

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("greetings")


class HTTPError(Exception):
    def __init__(self, status, code, message, headers=()):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = list(headers)


def make_greeting(name):
    # Nghiệp vụ không phụ thuộc environ hay start_response.
    return {"message": f"Xin chào, {name}!"}


def dispatch(environ):
    if environ.get("PATH_INFO", "") != "/greetings":
        raise HTTPError(404, "not_found", "Không tìm thấy đường dẫn.")

    if environ.get("REQUEST_METHOD", "") not in {"GET", "HEAD"}:
        raise HTTPError(
            405,
            "method_not_allowed",
            "Phương thức không được hỗ trợ.",
            headers=[("Allow", "GET, HEAD")],
        )

    try:
        query = parse_qs(
            environ.get("QUERY_STRING", ""),
            keep_blank_values=True,
            max_num_fields=20,
        )
    except ValueError:
        raise HTTPError(400, "invalid_query", "Query không hợp lệ.") from None

    names = query.get("name", [])
    if set(query) != {"name"} or len(names) != 1:
        raise HTTPError(400, "invalid_name", "Cần đúng một tham số name.")

    name = names[0].strip()
    if not 1 <= len(name) <= 50:
        raise HTTPError(400, "invalid_name", "name cần có từ 1 đến 50 ký tự.")

    return 200, make_greeting(name), []


def app(environ, start_response):
    started = time.perf_counter()
    request_id = uuid4().hex

    try:
        status, payload, extra_headers = dispatch(environ)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    except HTTPError as exc:
        status = exc.status
        extra_headers = exc.headers
        payload = {
            "error": {"code": exc.code, "message": exc.message},
            "request_id": request_id,
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    except Exception:
        logger.exception("unhandled_error request_id=%s", request_id)
        status = 500
        extra_headers = []
        payload = {
            "error": {
                "code": "internal_error",
                "message": "Không thể xử lý yêu cầu.",
            },
            "request_id": request_id,
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("X-Request-ID", request_id),
        *extra_headers,
    ]
    status_line = f"{status} {HTTPStatus(status).phrase}"
    start_response(status_line, headers)

    logger.info(
        "request_prepared request_id=%s status=%d duration_ms=%.2f",
        request_id,
        status,
        (time.perf_counter() - started) * 1000,
    )

    # HEAD giữ metadata nhưng không gửi phần nội dung.
    if environ.get("REQUEST_METHOD") == "HEAD":
        return [b""]
    return [body]


if __name__ == "__main__":
    with make_server("127.0.0.1", 8000, app) as server:
        print("Đang nghe tại http://127.0.0.1:8000")
        server.serve_forever()
```

### 4.1. Đọc ví dụ theo vòng đời

1. Máy chủ nhận HTTP và tạo `environ`. Mã ứng dụng không tự đọc socket hoặc phân tích dòng request.
2. `app` tạo mã theo dõi và mốc thời gian riêng cho lần gọi hiện tại.
3. `dispatch` chọn đường dẫn trước, kiểm tra method, rồi phân tích và kiểm tra query.
4. `make_greeting` tạo kết quả nghiệp vụ dưới dạng đối tượng Python.
5. `app` mã hóa JSON và UTF-8 trước khi gọi `start_response`. Trong nhánh thành công, lỗi tuần tự hóa cũng được nhánh `except Exception` xử lý.
6. Một lỗi có chủ đích dùng `HTTPError` để ánh xạ thành status và mã lỗi ổn định. Lỗi không mong đợi được ghi ở phía máy chủ, không đưa traceback vào response.
7. Ứng dụng cung cấp metadata cho máy chủ và trả về bytes. Máy chủ chịu trách nhiệm ghi ra kết nối.

`Content-Length` là số **byte** của nội dung, không phải số ký tự Unicode. Vì vậy ví dụ tính `len(body)` sau bước `.encode("utf-8")`, thay vì tính độ dài chuỗi JSON trước khi mã hóa. Với `HEAD`, giá trị này mô tả nội dung mà phản hồi `GET` tương ứng sẽ có, dù không gửi body.

Tên log `request_prepared` có chủ ý: thời gian ở đó đo tới lúc ứng dụng chuẩn bị xong phản hồi, không chứng minh toàn bộ nội dung đã tới client. Mã request dùng để đối chiếu log, không phải thông tin xác thực hay bí mật dùng để cấp quyền.

### 4.2. Phạm vi của ví dụ

`wsgiref.simple_server` chỉ dùng để học và thử cục bộ trong bài này, không phải lựa chọn triển khai production. Chương trình chưa có xác thực, cơ sở dữ liệu, giới hạn tài nguyên đầy đủ hay cơ chế vận hành nhiều worker. Không thêm logic tự phân tích toàn bộ HTTP vào handler để bù các phần ấy; hãy dùng máy chủ, framework và middleware phù hợp khi xây dựng ứng dụng thật.

Ví dụ cũng không nhận body request. Khi chuyển sang endpoint nhận JSON, cần bổ sung giới hạn kích thước, xử lý kiểu nội dung, lỗi giải mã, lỗi cú pháp và schema. Không coi việc gọi một hàm đọc JSON là đã hoàn tất kiểm tra đầu vào.

### 4.3. Kịch bản đầu-cuối và lý do thiết kế

**Đầu vào:** lưu toàn bộ mã trên thành `app.py`, chạy tại máy học tập với cổng 8000 còn trống. Client gửi `GET /greetings?name=Lan` đến `127.0.0.1`. **Đầu ra nghiệm thu:** HTTP `200`, header `Content-Type: application/json; charset=utf-8`, một `X-Request-ID` và body `{"message": "Xin chào, Lan!"}`. Log `request_prepared` chứa cùng mã request; mục 5 đưa các lệnh gửi request và kiểm thử để đối chiếu toàn bộ đường đi.

Ba quyết định thiết kế quan trọng:

1. **Tách HTTP khỏi nghiệp vụ:** `make_greeting` chỉ nhận tên đã kiểm tra và trả dữ liệu Python. Vì không phụ thuộc socket hay WSGI, có thể kiểm thử quy tắc lời chào độc lập; `dispatch` chịu trách nhiệm chọn route và ánh xạ đầu vào.
2. **Chuẩn bị bytes trước khi khai báo response:** mã hóa JSON và UTF-8 trước `start_response` giúp bắt lỗi tuần tự hóa ở ranh giới ứng dụng. Tính độ dài trên bytes giữ `Content-Length` đúng với tiếng Việt; nhánh `HEAD` tái sử dụng metadata nhưng không gửi body.
3. **Tách lỗi dự kiến khỏi lỗi nội bộ:** `HTTPError` giữ status, mã lỗi và header `Allow` theo hợp đồng. Nhánh lỗi bất ngờ ghi traceback phía máy chủ, còn client nhận thông báo chung cùng mã theo dõi, tránh lộ chi tiết nội bộ.

**Nhánh biên:** với `GET /greetings?name=Lan&name=Minh`, có hai giá trị tên nên `dispatch` dừng trước nghiệp vụ. Kết quả là `400`, body có `error.code` bằng `invalid_name` và `request_id` khớp `X-Request-ID`; không được chọn tùy tiện tên đầu tiên. Với `HEAD` hợp lệ, status vẫn là `200`, `Content-Length` mô tả JSON tương ứng nhưng body nhận được rỗng. Có thể đối chiếu hai trường hợp này bằng các lệnh ở mục 5, không chỉ dựa vào quan sát mã nguồn.

## 5. Quan sát và kiểm thử một vòng xử lý

Lưu mã ví dụ thành `app.py`, rồi chạy trong môi trường học tập:

```bash
python app.py
```

Ở terminal khác, gửi các yêu cầu:

```bash
# Thành công: 200 và body JSON có lời chào.
curl -i 'http://127.0.0.1:8000/greetings?name=Lan'

# Thiếu name: 400, mã lỗi invalid_name.
curl -i 'http://127.0.0.1:8000/greetings'

# Lặp name: 400; ứng dụng không tự chọn một giá trị bất kỳ.
curl -i 'http://127.0.0.1:8000/greetings?name=Lan&name=Minh'

# Đúng đường dẫn, sai method: 405 với Allow: GET, HEAD.
curl -i -X POST 'http://127.0.0.1:8000/greetings?name=Lan'

# Sai đường dẫn: 404.
curl -i 'http://127.0.0.1:8000/unknown'

# HEAD: chỉ nhận header, không có body.
curl -I 'http://127.0.0.1:8000/greetings?name=Lan'
```

Mỗi response có `X-Request-ID`. Dùng giá trị ấy tìm bản ghi `request_prepared` tương ứng. Với lỗi không mong đợi, cùng mã đó còn gắn với log ngoại lệ. Không cần ghi nguyên body hoặc token vào log để theo dõi một yêu cầu.

### 5.1. Kiểm thử giao diện ứng dụng không cần mở cổng mạng

Một lợi ích của WSGI là có thể gọi ứng dụng trực tiếp. Ví dụ sau đặt trong tệp kiểm thử riêng ở môi trường học tập, cùng thư mục với `app.py`:

```python
import json
from wsgiref.util import setup_testing_defaults

from app import app


def invoke(method, path, query=""):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(
        REQUEST_METHOD=method,
        PATH_INFO=path,
        QUERY_STRING=query,
    )
    captured = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status
        captured["headers"] = dict(headers)

    chunks = app(environ, start_response)
    try:
        body = b"".join(chunks)
    finally:
        close = getattr(chunks, "close", None)
        if close is not None:
            close()

    return captured, body


response, body = invoke("GET", "/greetings", "name=Lan")
assert response["status"].startswith("200 ")
assert json.loads(body)["message"] == "Xin chào, Lan!"
assert int(response["headers"]["Content-Length"]) == len(body)
assert response["headers"]["X-Request-ID"]

response, body = invoke("GET", "/greetings")
assert response["status"].startswith("400 ")
assert json.loads(body)["error"]["code"] == "invalid_name"

response, _ = invoke("POST", "/greetings", "name=Lan")
assert response["status"].startswith("405 ")
assert response["headers"]["Allow"] == "GET, HEAD"

response, body = invoke("HEAD", "/greetings", "name=Lan")
assert response["status"].startswith("200 ")
assert body == b""
assert int(response["headers"]["Content-Length"]) > 0
```

Phép kiểm thử này xác minh xử lý trong ứng dụng. Nó không kiểm tra DNS, TLS, cấu hình reverse proxy hay hành vi khi client mất kết nối. Kiểm thử nghiệp vụ, kiểm thử giao diện WSGI/ASGI và kiểm thử HTTP xuyên suốt là các lớp bổ sung cho nhau.

## 6. Những chỗ dễ hiểu sai trong vòng đời

### 6.1. Timeout không đồng nghĩa với chưa thực hiện

Giả sử client gửi yêu cầu tạo đơn hàng. Máy chủ lưu đơn thành công nhưng kết nối bị gián đoạn trước khi client nhận response. Client chỉ biết mình chưa nhận được câu trả lời; nó không biết chắc đơn hàng có tồn tại hay chưa.

Nếu client tự gửi lại một thao tác tạo mới mà không có cơ chế chống trùng, có thể tạo thêm đơn. Thiết kế retry cho thao tác có tác dụng phụ cần cơ chế nghiệp vụ phù hợp, ví dụ khóa idempotency gắn với kết quả đã lưu và ràng buộc duy nhất trong cơ sở dữ liệu. Một `X-Request-ID` chỉ để theo dõi không tự cung cấp cơ chế đó.

Tương tự, khi proxy hết thời gian chờ, mã Python hoặc một dịch vụ bên ngoài vẫn có thể tiếp tục làm việc. Không dùng việc client ngắt kết nối như bằng chứng rằng mọi thay đổi đã rollback.

### 6.2. Chọn timeout theo cả chuỗi xử lý

Một request có thể phải chờ ở hàng đợi máy chủ, chờ pool kết nối, truy vấn cơ sở dữ liệu rồi gọi API bên ngoài. Nếu chỉ giới hạn thời gian của một truy vấn nhưng bỏ qua những đoạn còn lại, tổng thời gian vẫn có thể vượt mức chấp nhận.

Cần phân bổ ngân sách thời gian cho toàn bộ yêu cầu, dành phần dự phòng để xử lý lỗi và gửi phản hồi. Lời gọi ra bên ngoài cần có timeout riêng. Khi có retry, tổng số lần thử và tổng thời gian phải nằm trong ngân sách ấy; không retry vô hạn.

Ở phía tiếp nhận, `502` thường cho thấy gateway nhận phản hồi không hợp lệ từ upstream; `504` biểu thị gateway không nhận phản hồi kịp thời. Khi điều tra, phải xác định status đến từ lớp nào thay vì chỉ tìm trong handler.

### 6.3. Trả response không phải cách bảo đảm tác vụ nền

Gửi email, xử lý ảnh hoặc tạo báo cáo lâu có thể được chuyển sang worker nền. Khi trả `202 Accepted`, máy chủ mới xác nhận đã tiếp nhận yêu cầu xử lý, chưa khẳng định tác vụ hoàn tất.

Hợp đồng nên cho client một cách theo dõi kết quả, chẳng hạn mã tác vụ và endpoint xem trạng thái. Nếu cần cam kết tiếp nhận bền vững, phải ghi nhận công việc vào kho hoặc hàng đợi phù hợp trước khi báo đã tiếp nhận. Một thread tạm trong tiến trình web có thể mất khi worker khởi động lại.

Khi có cả cập nhật cơ sở dữ liệu và đưa việc vào hàng đợi, vẫn cần xử lý ranh giới giữa hai thao tác. Không giữ request mở quá lâu chỉ để che giấu rằng công việc nền chưa có trạng thái rõ ràng.

### 6.4. Startup và shutdown khác với xử lý request

Nạp cấu hình, khởi tạo pool hoặc kiểm tra kết nối dịch vụ thường thuộc vòng đời tiến trình ứng dụng. Lấy một kết nối từ pool, dùng nó cho một yêu cầu rồi trả lại pool thuộc vòng đời request.

Nếu tạo pool mới trong mỗi request, chi phí thiết lập sẽ lặp lại. Nếu giữ mãi một transaction của người dùng trong biến global, request sau có thể dùng nhầm trạng thái. Khi chạy nhiều tiến trình worker, bộ nhớ Python cũng không mặc nhiên được chia sẻ giữa chúng. Session, cache hoặc hàng đợi cần được đặt đúng nơi theo yêu cầu nhất quán của ứng dụng.

## 7. Dùng mô hình vòng đời để tìm lỗi

Khi một API “không chạy”, hãy đặt câu hỏi theo ranh giới thay vì sửa ngay hàm nghiệp vụ:

| Quan sát | Câu hỏi đầu tiên | Bằng chứng cần tìm |
|---|---|---|
| Không có status HTTP | Client đã tới được điểm tiếp nhận chưa? | Lỗi phân giải tên, kết nối, TLS hoặc timeout ở client. |
| Có lỗi ở proxy nhưng không có log ứng dụng | Request đã được chuyển tới worker chưa? | Log proxy, tình trạng upstream, giới hạn hoặc hàng đợi ở máy chủ. |
| Handler không chạy nhưng ứng dụng có log | Request dừng ở middleware hay router? | Mã request, kết quả xác thực, đường dẫn và method đã chọn. |
| Có `400` | Đầu vào vi phạm hợp đồng nào? | Mã lỗi ổn định, lỗi phân tích dữ liệu hoặc validation; tránh log dữ liệu nhạy cảm. |
| Có `500` | Ngoại lệ xảy ra trước bước nào? | Traceback nội bộ và mã request; không hiển thị chi tiết nội bộ cho client. |
| Chậm bất thường | Thời gian nằm ở ứng dụng hay thời gian chờ? | Đo riêng handler, truy vấn, lời gọi ngoài, pool và hàng đợi. |
| Client thiếu body | Phản hồi đã bắt đầu rồi mới lỗi hay mất kết nối? | Log máy chủ, lỗi streaming và thời điểm đóng kết nối. |

Thông tin quan sát hữu ích gồm mã request, route đã chuẩn hóa, method, status, thời lượng và mã lỗi. Dùng tên route như `/orders/{order_id}` làm nhãn thống kê thay vì một nhãn riêng cho mọi mã đơn, tránh số lượng nhãn tăng không kiểm soát. Nếu log giá trị đầu vào, phải có quy tắc chọn lọc và che dữ liệu; không ghi toàn bộ cookie, thông tin xác thực hoặc body theo mặc định.

Mã request giúp nối các bản ghi. Metric cho biết tần suất và xu hướng. Trace phân tán có thể nối những đoạn xử lý qua nhiều dịch vụ. Ba công cụ trả lời các câu hỏi khác nhau; không công cụ nào thay thế được việc hiểu request đã đi qua những lớp nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mọi lỗi đều trả `200` kèm `{"error": true}`. | Chỉ thay body mà bỏ qua status; client và hệ thống giám sát khó phân biệt thất bại với thành công. | Ánh xạ lỗi đầu vào sang `400`, route thiếu sang `404`, method sai sang `405` kèm `Allow`; chỉ dùng `500` cho lỗi không mong đợi. |
| `Content-Length` tính bằng `len(json_text)`. | Đếm ký tự thay vì byte; với tiếng Việt, độ dài khai báo có thể khác lượng dữ liệu thật. | Mã hóa trước bằng `body = json_text.encode("utf-8")`, rồi dùng `len(body)`; kiểm thử với tên có dấu. |
| Lưu `current_user` trong biến global của tiến trình. | Hai request đồng thời ghi đè cùng trạng thái; có thể dùng nhầm danh tính hoặc transaction. | Dùng ngữ cảnh theo request của framework hoặc biến cục bộ truyền qua các hàm; chỉ dùng chung pool an toàn đồng thời, không dùng chung transaction hiện tại. |
| Bắt ngoại lệ streaming rồi cố đổi `200` thành `500` sau khi body đã gửi. | Status và header đã ra mạng không thể viết lại cho cùng response; client có thể nhận nội dung dở dang. | Kiểm tra điều kiện quan trọng trước bước gửi, ghi nhận lỗi giữa luồng, đóng tài nguyên và dùng quy ước lỗi trong luồng nếu hợp đồng hỗ trợ. |
| Client timeout thì gửi lại ngay lệnh tạo đơn như một giao dịch mới. | Không biết máy chủ đã commit hay chưa; retry có thể tạo đơn trùng. | Dùng khóa idempotency gắn cùng kết quả được lưu bền vững, kiểm tra trùng một cách nguyên tử và cho phép tra cứu trạng thái; không lấy request ID làm cơ chế chống trùng. |
| Trả generator đọc file sau khi đã thoát `with open(path, "rb")`. | File đã đóng khi máy chủ bắt đầu tiêu thụ iterable; phản hồi lỗi hoặc bị ngắt. | Giữ context manager trong generator suốt thời gian lặp; bảo đảm iterable được đóng khi hoàn tất hoặc client ngắt kết nối. |
| Thấy log `request_prepared` rồi khẳng định client đã nhận đủ response. | Log chỉ đo đoạn xử lý ứng dụng, không xác nhận việc gửi body qua mạng. | Tách tên và phạm vi phép đo; đối chiếu thêm log máy chủ, lỗi kết nối và quan sát phía client khi cần xác minh việc nhận dữ liệu. |

## Bài thực hành

Các bài độc lập, đi từ đọc thông điệp đến xử lý biên, quản lý tài nguyên và thiết kế một yêu cầu có tác dụng phụ. Chỉ chạy mã trên máy học tập hoặc hệ thống bạn được phép kiểm thử.

### Bài 1. Tách thông điệp và xác định kết quả

Client gửi thông điệp sau; máy chủ đã ghi bền vững công việc `job-17` vào hàng đợi và trả `202` với body `{"job_id":"job-17","state":"queued"}`:

```http
POST /reports?format=csv HTTP/1.1
Host: localhost:8000
Content-Type: application/json
Accept: application/json

{"month":"2025-04"}
```

Lập bảng gồm method, path, query, kiểu nội dung gửi, kiểu nội dung muốn nhận và body đầu vào. Viết hai câu giải thích client biết gì và chưa biết gì từ `202`, rồi nêu một phần cần bổ sung vào hợp đồng API để tra cứu kết quả.

### Bài 2. Thiết kế ma trận kiểm thử biên

Dùng đúng hợp đồng endpoint lời chào ở mục 4. Có sáu đầu vào độc lập, tất cả dùng đường dẫn `/greetings`:

| Ca | Method | Query |
|---|---|---|
| A | `GET` | `name=%20Lan%20` |
| B | `GET` | `name=` |
| C | `GET` | `name=Lan&lang=vi` |
| D | `GET` | `name=` theo sau bởi đúng 51 ký tự `A` |
| E | `PUT` | `name=Lan` |
| F | `HEAD` | `name=Lan` |

Lập bảng kết quả cho từng ca: status, điều kiện của body và header đặc biệt cần kiểm tra. Viết thêm hai assertion bằng lời cho một request `GET` có query `name=H%C3%A0`: một assertion về lời chào sau giải mã JSON, một assertion về độ dài body thực nhận. Không tính byte bằng cách đếm ký tự hiển thị.

### Bài 3. Sửa phạm vi tài nguyên streaming

Một hàm tạo iterable trả về file báo cáo do ứng dụng sở hữu; đường dẫn đã được chọn nội bộ, không lấy từ người dùng:

```python
def report_chunks(path):
    with open(path, "rb") as source:
        return (line for line in source)
```

Máy chủ chỉ bắt đầu lặp sau khi hàm trả về. Giả định file có sẵn và đọc được. Giải thích vì sao mã trên thất bại, thay bằng generator đọc từng khối tối đa 8192 byte, rồi mô tả trách nhiệm đóng iterable khi client ngắt kết nối giữa luồng. Đầu ra cần có mã hàm hoàn chỉnh và một diễn giải phân biệt vòng đời hàm với vòng đời iterable.

### Bài 4. Thiết kế vòng đời tạo đơn hàng

Một endpoint `POST /orders` nhận JSON gồm danh sách sản phẩm và số lượng. Người gọi phải đăng nhập. Ứng dụng cần kiểm tra quyền mua, kiểm tra dữ liệu, lưu đơn hàng trong cơ sở dữ liệu và giao việc gửi email cho worker nền. Khi tạo thành công, API trả `201` với mã đơn hàng.

Dữ kiện cụ thể: người dùng `u17` đã đăng nhập, có quyền mua sản phẩm `PEN-01` còn đủ hàng; body là `{"items":[{"sku":"PEN-01","quantity":2}]}`. Đây là lần gửi đầu tiên với khóa idempotency `demo-order-17`; cơ sở dữ liệu chưa có kết quả cho khóa này. Xét riêng hai nhánh lỗi: kết nối client ngắt sau commit, hoặc hàng đợi email không sẵn sàng. Không giả định hai lỗi luôn xảy ra cùng nhau.

Hãy tạo một sơ đồ hoặc chuỗi bước có đánh dấu ranh giới transaction, kèm trả lời sáu yêu cầu trên giấy trước khi viết mã:

1. Vẽ đường đi qua client, proxy, máy chủ Python, middleware, router, handler, cơ sở dữ liệu và hàng đợi. Đánh dấu lớp nào có thể từ chối yêu cầu trước handler.
2. Chỉ ra thời điểm kiểm tra danh tính, quyền và nội dung; thời điểm có tác dụng phụ đầu tiên.
3. Xác định dữ liệu nào thuộc từng request và tài nguyên nào có thể dùng chung qua pool.
4. Mô tả kết quả khi cơ sở dữ liệu đã commit nhưng kết nối tới client bị ngắt.
5. Nếu dịch vụ hàng đợi không sẵn sàng, ứng dụng có được báo “email đã được xếp hàng” không? Cần lưu thông tin gì để không đánh mất công việc?
6. Liệt kê ba phép đo hoặc bản ghi giúp phân biệt một lỗi validation với một lần chờ cơ sở dữ liệu quá lâu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Bảng tách thông điệp:

| Trường | Giá trị |
|---|---|
| Method | `POST` |
| Path | `/reports` |
| Query | `format=csv` |
| Kiểu nội dung gửi | `application/json`, từ `Content-Type` |
| Kiểu nội dung muốn nhận | `application/json`, từ `Accept` |
| Body đầu vào | `{"month":"2025-04"}` |

`202` cùng dữ kiện hàng đợi cho biết công việc đã được tiếp nhận, không chứng minh báo cáo đã tạo xong hoặc sẽ chắc chắn thành công. Client cần hợp đồng tra cứu như `GET /jobs/job-17` với các trạng thái `queued`, `running`, `succeeded`, `failed` và cách lấy báo cáo khi thành công; endpoint này là đề xuất thiết kế cho bài, không phải tính năng đã có trong mã lời chào.

**Bài 2.** Kết quả theo thứ tự kiểm tra trong `dispatch`:

| Ca | Status | Điều kiện body và header |
|---|---|---|
| A | `200` | JSON có `message` bằng `Xin chào, Lan!` vì bỏ khoảng trắng đầu cuối. |
| B | `400` | `error.code` là `invalid_name` vì giữ giá trị rỗng để kiểm tra. |
| C | `400` | `error.code` là `invalid_name` vì query có khóa ngoài `name`. |
| D | `400` | `error.code` là `invalid_name` vì vượt 50 ký tự sau chuẩn hóa. |
| E | `405` | Body lỗi `method_not_allowed`, header `Allow: GET, HEAD` vì method bị kiểm tra trước query. |
| F | `200` | Body rỗng, `Content-Length` bằng độ dài bytes của JSON mà `GET` tương ứng sẽ trả. |

Mỗi ca còn phải có `Content-Type` JSON và `X-Request-ID`; với các ca lỗi có body, `request_id` trong JSON phải khớp header. Với `name=H%C3%A0`, hai assertion là `message == "Xin chào, Hà!"` sau khi phân tích JSON và `int(Content-Length) == len(body_bytes)` của response `GET`. Cách kiểm tra thứ hai đo dữ liệu thực truyền, nên không phụ thuộc số byte của từng ký tự Unicode.

**Bài 3.** Hàm cũ trả generator expression nhưng khối `with` đã kết thúc, khiến file đóng trước lần lặp đầu tiên. Một cách sửa:

```python
def report_chunks(path):
    with open(path, "rb") as source:
        while True:
            chunk = source.read(8192)
            if not chunk:
                break
            yield chunk
```

Đây là generator function: thân hàm và `with` chạy khi bắt đầu lặp; tài nguyên sống qua các lần `yield`. Máy chủ WSGI phải gọi `close()` của iterable nếu có khi kết thúc hoặc ngừng xử lý sớm, kể cả khi client ngắt kết nối; việc đó cho phép generator thoát context manager và đóng file. Hàm trả về iterable không có nghĩa file đã được gửi xong. Trong ứng dụng thật, nếu muốn chuyển lỗi mở file thành response khác, cần xác minh việc mở trước khi gửi header; generator này không tự bảo đảm điều đó.

**Bài 4.** Một thiết kế nhất quán là: tiếp nhận → xác thực và kiểm tra đầu vào → bắt đầu transaction → kiểm tra quyền/quy tắc phụ thuộc dữ liệu hiện tại và khóa idempotency → ghi đơn, kết quả idempotency và bản ghi outbox → commit → chuẩn bị response `201` chứa mã đơn → gửi response và dọn tài nguyên. Tiến trình chuyển tiếp đọc outbox rồi đưa thông báo sang hàng đợi; worker gửi email có cơ chế chống xử lý trùng. Outbox là bảng lưu công việc cần chuyển tiếp cùng transaction với đơn hàng, không phải bằng chứng email đã được gửi.

Đối chiếu lần lượt sáu yêu cầu:

1. Lớp tiếp nhận có thể từ chối vì giới hạn tài nguyên; middleware có thể từ chối vì chưa đăng nhập; router có thể trả lỗi đường dẫn hoặc method. Không phải mọi thất bại đều đi vào handler.
2. Chỉ thực hiện thay đổi sau các kiểm tra bắt buộc. Các quy tắc phụ thuộc trạng thái hiện tại của dữ liệu có thể cần được kiểm tra trong transaction cùng với cơ chế bảo vệ tính nhất quán.
3. Danh tính hiện tại, dữ liệu đơn và đơn vị công việc phải được cách ly theo request. Pool có thể dùng chung nếu thư viện hỗ trợ mô hình chạy đã chọn; kết nối và transaction lấy từ pool vẫn phải được quản lý đúng phạm vi.
4. Client chưa nhận được response không chứng minh đơn chưa tạo. Cần cách tra cứu kết quả và thiết kế chống tạo trùng khi retry; dùng lại `demo-order-17` phải trả kết quả đã lưu thay vì tạo đơn thứ hai. Cùng khóa nhưng payload khác phải được phát hiện và từ chối theo hợp đồng.
5. Không được khẳng định đã xếp hàng nếu chưa có bằng chứng phù hợp. Một thiết kế có thể lưu đơn và bản ghi công việc cần gửi trong cùng transaction, rồi có tiến trình chuyển tiếp công việc sang hàng đợi. Cần thêm cơ chế thử lại và chống xử lý trùng ở các bước liên quan. Khi hàng đợi chưa sẵn sàng, response có thể báo đơn đã tạo và email đang chờ chuyển tiếp nếu hợp đồng công khai trạng thái này; không báo email đã gửi hoặc đã vào hàng đợi.
6. Mã lỗi validation, thời lượng truy vấn và thời gian chờ pool là những dấu hiệu khác nhau. Gắn chúng với mã request hoặc trace để xem cùng một lần xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng một kết nối mạng làm định danh cho một phiên đăng nhập?
2. `Accept` và `Content-Type` mô tả hai điều gì khác nhau? Nếu đã có `Content-Type: application/json`, ứng dụng còn phải làm gì với một `dict` Python?
3. WSGI khác framework ở trách nhiệm nào, và vì sao gọi `start_response` không chứng minh client đã nhận header?
4. Nếu middleware A gọi B rồi tới handler, thứ tự xử lý response thông thường là gì? Điều gì xảy ra nếu B trả lỗi trước handler?
5. Vì sao phản hồi `HEAD` có thể có `Content-Length` lớn hơn 0 dù không được gửi body?
6. Một handler ASGI là `async def` nhưng gọi thư viện I/O đồng bộ chậm trên event loop. Vì sao các request khác vẫn có thể chậm, và cần thay đổi gì?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Kết nối chỉ là phương tiện vận chuyển: có thể tái sử dụng cho nhiều request và ghép nhiều luồng. Session cần định danh ở tầng ứng dụng và kiểm tra xác thực phù hợp trên từng request, không dựa vào tuổi thọ socket.
2. `Accept` nêu kiểu biểu diễn client muốn nhận; `Content-Type` nêu kiểu của nội dung đang gửi. Header không chuyển đổi dữ liệu, nên `dict` vẫn phải được tuần tự hóa thành JSON và mã hóa thành bytes để truyền đi.
3. WSGI quy định giao diện máy chủ–ứng dụng; framework cung cấp router và các đối tượng thuận tiện ở phía ứng dụng. `start_response` cung cấp status/header cho máy chủ, còn máy chủ phải tiêu thụ iterable và ghi dữ liệu ra mạng sau đó; client có thể mất kết nối ở giữa.
4. Thông thường request đi A → B → handler và response trở ra B → A. Nếu B trả sớm, handler không chạy; A vẫn có thể xử lý phản hồi của B, nên vị trí lớp đo thời gian hoặc xử lý lỗi ảnh hưởng điều quan sát được.
5. `HEAD` không có body, nhưng metadata có thể mô tả biểu diễn của `GET` tương ứng. Nếu gửi `Content-Length` cho `HEAD`, giá trị phải đúng với số byte mà `GET` tương ứng sẽ gửi, không phải đặt 0 chỉ vì đang bỏ body.
6. `async def` không biến lời gọi đồng bộ thành không chặn; event loop bị giữ trong lúc chờ thư viện đó. Dùng thư viện I/O bất đồng bộ tương thích hoặc cơ chế chuyển tác vụ chặn sang thread pool do framework hỗ trợ, cùng giới hạn thời gian và mức đồng thời phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi route có hợp đồng method, path, query/body, kiểu dữ liệu và các status thành công/lỗi cụ thể.
- [ ] Đã kiểm tra request thiếu, rỗng, lặp và vượt giới hạn đầu vào; dữ liệu sai không gây tác dụng phụ nghiệp vụ.
- [ ] `405` có `Allow`, `HEAD` không gửi body, `204` không chứa nội dung phản hồi.
- [ ] JSON được tuần tự hóa và mã hóa UTF-8; nếu tự đặt `Content-Length`, giá trị khớp số byte, có ca thử tiếng Việt.
- [ ] Có request ID riêng cho mỗi lần xử lý; log phân biệt phản hồi đã chuẩn bị với việc truyền dữ liệu, không ghi token/cookie/body nhạy cảm mặc định.
- [ ] Không có danh tính hoặc transaction hiện tại trong biến global; pool dùng chung có cấu hình phù hợp mô hình máy chủ.
- [ ] Phạm vi commit/rollback rõ ràng; chỉ công bố thay đổi thành công sau khi thao tác bền vững đã xác nhận.
- [ ] Timeout lời gọi ngoài và ngân sách toàn request được giới hạn; retry thao tác có tác dụng phụ có cơ chế chống trùng.
- [ ] File, kết nối và iterable streaming được đóng ở cả nhánh thành công, lỗi và ngắt kết nối; không cố đổi status sau khi đã gửi header.
- [ ] Đã phân biệt kết quả kiểm thử trực tiếp WSGI với kiểm thử HTTP qua mạng; máy chủ học tập chỉ lắng nghe cục bộ, không dùng như cấu hình production.

## Kết luận

Vòng đời một yêu cầu gồm nhiều ranh giới: từ mạng vào máy chủ, từ máy chủ vào WSGI/ASGI, qua middleware và route tới nghiệp vụ, rồi từ dữ liệu Python thành phản hồi truyền về client. Mỗi ranh giới có thể lỗi và có trách nhiệm riêng.

Khi xây dựng ứng dụng Python, hãy luôn phân biệt ba mốc: **nghiệp vụ đã hoàn tất**, **ứng dụng đã chuẩn bị phản hồi**, và **client đã nhận được phản hồi**. Phân biệt được ba mốc đó giúp bạn chọn status đúng, đặt transaction đúng chỗ, retry an toàn hơn và tìm lỗi có căn cứ.

## Tài liệu tham khảo

1. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
   Tra cứu mô hình thông điệp, ngữ nghĩa method (`GET`, `HEAD`, `POST`), `Content-Length`, `Allow` và các status được dùng trong bài, đặc biệt mục 6, 8, 9, 10 và 15.
2. [Python PEP 3333 — Web Server Gateway Interface v1.0.1](https://peps.python.org/pep-3333/)
   Tra cứu hợp đồng `environ`, `start_response`, iterable bytes, thời điểm gửi header, streaming và trách nhiệm gọi `close()` khi kết thúc hoặc dừng xử lý sớm.
3. [Python — wsgiref: WSGI Utilities and Reference Implementation](https://docs.python.org/3/library/wsgiref.html)
   Tra cứu `make_server`, `setup_testing_defaults` và phạm vi sử dụng bản triển khai tham chiếu trong ví dụ học tập, không thay cho máy chủ production.
4. [ASGI — HTTP & WebSocket Message Format](https://asgi.readthedocs.io/en/stable/specs/www.html)
   Tra cứu scope theo từng request HTTP, sự kiện nhận/gửi body, bắt đầu response và xử lý ngắt kết nối để đối chiếu vòng đời ASGI với WSGI.
