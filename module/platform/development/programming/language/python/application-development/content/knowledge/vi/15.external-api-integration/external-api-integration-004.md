# Phân loại lỗi kết nối, timeout, mã HTTP và lỗi dữ liệu thành kết quả ứng dụng có thể xử lý

> **Trọng tâm bài học:** Chuyển lỗi truyền nhận, timeout, phản hồi HTTP và dữ liệu sai hợp đồng thành các kết quả ổn định để CLI, web và tác vụ nền xử lý được. **Nguyên tắc cốt lõi:** Chỉ ghi nhận điều đã quan sát, xét status trước dữ liệu thành công và tách phân loại lỗi khỏi quyền thử lại một thao tác.

## Mục tiêu học tập

- Phân biệt lỗi truyền nhận, bốn giai đoạn timeout, lỗi HTTP và lỗi dữ liệu bằng dấu hiệu quan sát được.
- Thiết kế kết quả có mã ổn định, thông báo an toàn và ngữ cảnh chẩn đoán tối thiểu.
- Ánh xạ status theo hợp đồng endpoint, không đánh đồng mọi 2xx với dữ liệu hợp lệ.
- Kiểm chứng các nhánh của adapter bằng fixture và `MockTransport`, không gọi mạng thật.
- Lựa chọn hành động tiếp theo theo nơi sử dụng, tính an toàn của thao tác và ngân sách thử lại.

Một ứng dụng Python gọi API kho hàng để lấy số lượng còn lại của sản phẩm. Lời gọi thất bại có thể vì không kết nối được, chờ quá lâu, nhận HTTP 503, hoặc nhận HTTP 200 nhưng trường số lượng là chuỗi `"không rõ"`. Nếu mọi tình huống đều biến thành `None` hoặc thông báo “Có lỗi xảy ra”, phần còn lại của ứng dụng không biết nên chờ, hỏi người dùng sửa dữ liệu, cảnh báo vận hành hay dừng tác vụ.

Trong tích hợp API bên ngoài, nhiệm vụ của lớp kết nối không chỉ là gửi HTTP. Nó còn phải chuyển các biểu hiện kỹ thuật thành **kết quả có ý nghĩa với ứng dụng**, không làm lộ chi tiết của thư viện HTTP vào mọi nơi. Bài học này xây dựng ranh giới đó bằng Python và HTTPX, rồi dùng cùng kết quả cho công cụ dòng lệnh, dịch vụ web và tác vụ nền.

## 1. Phân loại để quyết định hành động

Một kết quả thất bại hữu ích cần trả lời được bốn câu hỏi:

- Điều gì đã được quan sát: lỗi kết nối, timeout, phản hồi HTTP không phù hợp hay dữ liệu không hợp lệ?
- Ứng dụng biết chắc điều gì, và điều gì vẫn chưa xác định?
- Có thể xử lý tại chỗ, hay cần người dùng hoặc người vận hành can thiệp?
- Có đủ điều kiện xem xét thử lại không?

Không nên bắt đầu bằng một biến `retry = True` cho mọi ngoại lệ. Lỗi tạm thời và quyền gửi lại một thao tác là hai vấn đề khác nhau. Một lần đọc tồn kho thường có thể gửi lại; một lần tạo giao dịch cần biết hợp đồng chống trùng trước khi gửi lại.

Ví dụ về kết quả mà phần nghiệp vụ có thể dùng:

```text
Thành công: Stock(sku="BOOK-01", available=12)
Không tìm thấy: NOT_FOUND
Chờ nhận phản hồi quá lâu: TIMEOUT, stage="read"
Nhà cung cấp giới hạn lưu lượng: RATE_LIMITED, upstream_status=429
Nhận dữ liệu không dùng được: BAD_RESPONSE, upstream_status=200
```

`NOT_FOUND` có thể là tình huống nghiệp vụ bình thường của một chức năng tra cứu. Cách biểu diễn nó trong nhánh thất bại không có nghĩa đây là sự cố cần báo động. Mức độ nghiêm trọng và cách hiển thị được quyết định ở lớp sử dụng kết quả.

## 2. Tách các tầng lỗi và giữ đúng thứ tự xử lý

Một lần gọi có thể được nhìn theo chuỗi sau:

```mermaid
flowchart TD
    A["Kiểm tra đầu vào và cấu hình"] --> B["Lấy kết nối và truyền nhận"]
    B --> C{"Nhận phản hồi hoàn chỉnh?"}
    C -->|Không| D["Phân loại ngoại lệ và giai đoạn"]
    C -->|Có| E{"Status được endpoint chấp nhận?"}
    E -->|Không| F["Ánh xạ lỗi HTTP theo hợp đồng"]
    E -->|Có| G["Giải mã và kiểm tra cấu trúc, kiểu, ràng buộc"]
    G --> H{"Dữ liệu hợp lệ?"}
    H -->|Không| I["BAD_RESPONSE, không tạo dữ liệu mặc định"]
    H -->|Có| J["Kiểm tra nghiệp vụ và trả mô hình nội bộ"]
    D --> K["Lớp sử dụng quyết định hành động"]
    F --> K
    I --> K
    J --> K
```

| Tầng | Ví dụ | Kết luận hợp lý |
|---|---|---|
| Đầu vào hoặc cấu hình | SKU rỗng, URL sai, giao thức không hỗ trợ | Sửa đầu vào hoặc cấu hình; gửi lại nguyên trạng không giải quyết được |
| Kết nối và truyền nhận | Không thiết lập được kết nối, luồng đọc bị ngắt | Chưa có phản hồi hoàn chỉnh để áp dụng hợp đồng HTTP |
| Timeout | Chờ kết nối, dữ liệu hoặc một chỗ trong pool quá lâu | Giới hạn chờ đã bị vượt; chưa thể kết luận mọi việc ở phía bên kia |
| HTTP | Đã nhận 404, 429 hoặc 503 | Phân loại theo status và hợp đồng riêng của endpoint |
| Dữ liệu | JSON hỏng, thiếu trường, sai kiểu, giá trị vô lý | Có phản hồi nhưng chưa có dữ liệu hợp lệ cho ứng dụng |

### Lỗi kết nối không phải HTTP 500

Nếu thư viện ném ngoại lệ trước khi trả về một `Response`, ứng dụng không nên bịa `upstream_status=500`. Có thể chưa có kết nối, hoặc đã nhận một phần dữ liệu nhưng phản hồi không hoàn tất. Lưu `upstream_status=None` trong trường hợp không có status đã xác nhận tại ranh giới này.

Trong HTTPX, các nhóm ngoại lệ cho kết nối, truyền nhận, timeout và giao thức được phân biệt trong cây kế thừa. `TimeoutException` thuộc `RequestError`; vì vậy phải bắt nhánh timeout trước nhánh tổng quát. Không suy nhóm lỗi bằng cách tìm từ `timeout` trong chuỗi thông báo. Xem [hệ thống ngoại lệ HTTPX](https://www.python-httpx.org/exceptions/).

### Timeout cần có giai đoạn

| Giai đoạn | Đã chờ điều gì? | Điểm cần chú ý |
|---|---|---|
| `connect` | Thiết lập kết nối | Kiểm tra đường kết nối và cấu hình |
| `read` | Nhận dữ liệu | Có thể bên kia đã xử lý yêu cầu |
| `write` | Gửi dữ liệu | Một phần nội dung có thể đã được gửi |
| `pool` | Lấy kết nối từ pool cục bộ | Có thể ứng dụng đang quá tải hoặc giữ kết nối quá lâu |

Các ngưỡng đọc và ghi của HTTPX áp dụng cho việc chờ từng phần dữ liệu, không phải một đồng hồ tổng cho toàn bộ thao tác. Muốn giới hạn cả tác vụ, kể cả các lần thử lại, cần thêm ngân sách thời gian ở lớp điều phối. Xem [cấu hình timeout của HTTPX](https://www.python-httpx.org/advanced/timeouts/).

`PoolTimeout` không tự chứng minh nhà cung cấp bị chậm. Gửi thêm nhiều yêu cầu ngay lúc pool cạn có thể làm tình hình xấu hơn. Tương tự, `ConnectError` không tự chứng minh đây là sự cố thoáng qua: lỗi chứng thư hoặc cấu hình cũng có thể xuất hiện ở đường thiết lập kết nối. Không tắt xác minh TLS để “sửa” lỗi này.

### HTTP phải được xét trước body thành công

Nếu nhận HTTP 503 với body HTML, kết quả chính là nhà cung cấp không phục vụ được yêu cầu, không phải lỗi JSON. Ngược lại, HTTP 200 với body HTML là vi phạm hợp đồng của endpoint vốn phải trả JSON.

Thứ tự xử lý nên là:

1. Nhận được phản hồi hoàn chỉnh hay có ngoại lệ truyền nhận?
2. Status có nằm trong tập được endpoint chấp nhận không?
3. Nội dung có đúng định dạng không?
4. Cấu trúc, kiểu và ràng buộc dữ liệu có đúng không?
5. Dữ liệu có biểu thị một kết quả nghiệp vụ riêng theo hợp đồng không?

## 3. Chuyển mã HTTP thành ý nghĩa của tích hợp

Bảng sau là **chính sách minh họa** cho một API tra cứu tồn kho, không phải quy tắc áp dụng nguyên xi cho mọi nhà cung cấp. Ngữ nghĩa phương thức và status cần đối chiếu với [RFC 9110 về HTTP](https://www.rfc-editor.org/rfc/rfc9110.html), sau đó cụ thể hóa bằng hợp đồng endpoint.

| Phản hồi | Cách ánh xạ trong ví dụ | Hành động của ứng dụng |
|---|---|---|
| 200, dữ liệu hợp lệ | Thành công | Dùng mô hình tồn kho đã kiểm tra |
| 202 hoặc 204 | `BAD_RESPONSE` vì endpoint này chỉ quy định 200 có JSON | Kiểm tra hợp đồng; không tự coi là “không còn hàng” |
| 3xx | `BAD_RESPONSE` vì ví dụ không theo redirect | Kiểm tra địa chỉ tích hợp |
| 401, 403 | `UPSTREAM_AUTH` | Kiểm tra thông tin hoặc quyền của tài khoản tích hợp |
| 404 | `NOT_FOUND` theo hợp đồng tra SKU này | Thông báo không tìm thấy SKU |
| 400, 409, 422 | `HTTP_REJECTED` mặc định | Kiểm tra yêu cầu và mã lỗi nghiệp vụ có tài liệu |
| 429 | `RATE_LIMITED` | Xem xét dời lịch, tôn trọng hướng dẫn chờ hợp lệ |
| 408, 500, 502, 503, 504 | `UPSTREAM_UNAVAILABLE` trong chính sách đọc này | Có thể xem xét thử lại có giới hạn |
| Status còn lại | `HTTP_REJECTED` | Giữ status để chẩn đoán, không mặc định thử lại |

Một số ranh giới quan trọng:

- Không chuyển 401 của tài khoản máy chủ gọi nhà cung cấp thành “người dùng cần đăng nhập lại” ở ứng dụng của mình.
- 404 cũng có thể do sai đường dẫn hoặc cấu hình phiên bản API. Chỉ ánh xạ thành không tìm thấy SKU khi hợp đồng hỗ trợ ý nghĩa đó; khi tỷ lệ 404 tăng bất thường vẫn cần điều tra.
- 409 có thể là xung đột nghiệp vụ cần đọc trạng thái hiện tại. 422 của nhà cung cấp có thể do lỗi ánh xạ nội bộ, không nhất thiết là lỗi của người dùng cuối.
- Không coi mọi 5xx là lỗi tạm thời. Ví dụ, gửi lại cùng yêu cầu không sửa được một khả năng giao thức không được hỗ trợ.
- Không coi mọi 2xx là dữ liệu đã sẵn sàng. API tạo tác vụ có thể dùng 202 để yêu cầu tra cứu tiếp; endpoint xóa có thể quy định 204 là thành công. Hai trường hợp này cần kiểu kết quả tương ứng, không dùng bộ giải mã tồn kho bên dưới.

Có thể dùng `raise_for_status()` rồi ánh xạ ngoại lệ HTTP, hoặc rẽ nhánh trên `response.status_code`. Ví dụ dưới chọn cách thứ hai để thể hiện rõ từng quyết định. Không cần vừa phân loại status, vừa bọc lại cùng thất bại qua một khối bắt ngoại lệ rộng khác.

## 4. Thiết kế kết quả ổn định ở ranh giới ứng dụng

Kết quả chuẩn hóa nên tách ba phần:

- **Mã ổn định** cho chương trình rẽ nhánh, chẳng hạn `TIMEOUT`.
- **Thông báo an toàn** cho người dùng hoặc lớp giao diện. Không dùng thông báo này làm điều kiện `if`.
- **Ngữ cảnh chẩn đoán có kiểm soát**, như status của nhà cung cấp và giai đoạn lỗi.

Không trả nguyên `Response`, body lỗi, token hoặc chuỗi ngoại lệ cho mọi lớp phía trên. Chúng gắn ứng dụng với thư viện và có thể chứa dữ liệu riêng tư. Ngoại lệ lập trình như dùng sai biến hoặc gọi sai đối tượng vẫn nên nổi lên để được phát hiện; không biến chúng thành “API tạm lỗi”.

Trong ví dụ, `retry_candidate=True` chỉ có nghĩa thất bại thuộc nhóm mà **một lần đọc an toàn** có thể được bộ điều phối cân nhắc gửi lại. Nó không tự tạo retry, không bỏ qua giới hạn số lần gọi và không dùng làm quyền gửi lại thao tác ghi.

## 5. Ví dụ hoàn chỉnh: adapter tra cứu tồn kho

### Hợp đồng dùng trong ví dụ

- Python 3.11 trở lên và thư viện HTTPX đã được khai báo trong phụ thuộc dự án.
- Máy chủ ví dụ là `https://inventory.example`; đây là địa chỉ minh họa, không phải dịch vụ để gọi thật.
- `GET /v1/stock?sku=BOOK-01` là thao tác chỉ đọc.
- Thành công chỉ gồm HTTP 200, media type `application/json`, body dạng object có `sku` khớp yêu cầu và `available` là số nguyên không âm.
- HTTP 404 biểu thị SKU không tồn tại. Trường bổ sung trong object được bỏ qua để tương thích mở rộng; trường bắt buộc không được bỏ qua.

Các khối Python trong mục này đặt liên tiếp trong một tệp ví dụ `inventory_adapter.py`.

### Mô hình kết quả

```python
from dataclasses import dataclass
from enum import Enum

import httpx


class ErrorKind(str, Enum):
    INVALID_INPUT = "INVALID_INPUT"
    CONFIGURATION = "CONFIGURATION"
    CONNECTION = "CONNECTION"
    TIMEOUT = "TIMEOUT"
    LOCAL_BUSY = "LOCAL_BUSY"
    TRANSPORT = "TRANSPORT"
    UPSTREAM_AUTH = "UPSTREAM_AUTH"
    NOT_FOUND = "NOT_FOUND"
    RATE_LIMITED = "RATE_LIMITED"
    UPSTREAM_UNAVAILABLE = "UPSTREAM_UNAVAILABLE"
    HTTP_REJECTED = "HTTP_REJECTED"
    BAD_RESPONSE = "BAD_RESPONSE"


@dataclass(frozen=True)
class IntegrationError:
    kind: ErrorKind
    message: str
    upstream_status: int | None = None
    stage: str | None = None
    retry_candidate: bool = False


@dataclass(frozen=True)
class Stock:
    sku: str
    available: int


@dataclass(frozen=True)
class Success:
    value: Stock


@dataclass(frozen=True)
class Failure:
    error: IntegrationError


StockResult = Success | Failure
```

`Success(Stock(sku="BOOK-01", available=0))` khác hoàn toàn một `Failure`. Không dùng `None`, danh sách rỗng hay số 0 để thay cho mọi lỗi kết nối. Nếu làm vậy, ứng dụng có thể thông báo hết hàng khi thực tế chưa lấy được dữ liệu.

### Ánh xạ phản hồi HTTP

```python
def status_failure(status: int) -> Failure:
    if status == 404:
        kind = ErrorKind.NOT_FOUND
        message = "Không tìm thấy sản phẩm trong kho."
    elif status in {401, 403}:
        kind = ErrorKind.UPSTREAM_AUTH
        message = "Kết nối kho chưa được cấp quyền phù hợp."
    elif status == 429:
        kind = ErrorKind.RATE_LIMITED
        message = "Dịch vụ kho đang giới hạn số lần tra cứu."
    elif status in {408, 500, 502, 503, 504}:
        kind = ErrorKind.UPSTREAM_UNAVAILABLE
        message = "Dịch vụ kho chưa thể trả kết quả."
    elif 200 <= status < 400:
        kind = ErrorKind.BAD_RESPONSE
        message = "Dịch vụ kho trả phản hồi ngoài hợp đồng tra cứu."
    else:
        kind = ErrorKind.HTTP_REJECTED
        message = "Dịch vụ kho không chấp nhận yêu cầu tra cứu."

    return Failure(IntegrationError(
        kind=kind,
        message=message,
        upstream_status=status,
        retry_candidate=kind in {
            ErrorKind.RATE_LIMITED,
            ErrorKind.UPSTREAM_UNAVAILABLE,
        },
    ))
```

Hàm này chỉ được gọi khi status không phải 200. Nó cố ý không đọc body lỗi. Nếu nhà cung cấp có mã nghiệp vụ trong body lỗi, có thể bổ sung bộ giải mã lỗi riêng, giới hạn kích thước và chỉ ánh xạ các mã đã biết. Nếu body lỗi đó không đọc được, vẫn giữ phân loại HTTP ban đầu thay vì làm mất nó trong một ngoại lệ JSON khác.

### Kiểm tra dữ liệu thành công

```python
def bad_data(status: int) -> Failure:
    return Failure(IntegrationError(
        kind=ErrorKind.BAD_RESPONSE,
        message="Dữ liệu tồn kho nhận được không hợp lệ.",
        upstream_status=status,
    ))


def decode_stock(response: httpx.Response, sku: str) -> StockResult:
    media_type = (
        response.headers.get("content-type", "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )
    if media_type != "application/json":
        return bad_data(response.status_code)

    try:
        payload = response.json()
    except ValueError:
        return bad_data(response.status_code)

    if not isinstance(payload, dict):
        return bad_data(response.status_code)
    if payload.get("sku") != sku:
        return bad_data(response.status_code)

    available = payload.get("available")
    if type(available) is not int or available < 0:
        return bad_data(response.status_code)

    return Success(Stock(sku=sku, available=available))
```

Đọc được JSON chỉ xác nhận cú pháp giải mã được. Nó chưa xác nhận dữ liệu là object, trường bắt buộc có mặt, kiểu đúng hay giá trị có nghĩa.

Ở đây dùng `type(available) is int` có chủ ý: trong Python, `bool` là lớp con của `int`, nhưng JSON `true` không được chấp nhận làm số lượng tồn kho. Không ép `"12"` thành `12` âm thầm khi hợp đồng yêu cầu số nguyên. Nếu hợp đồng thực sự cho phép chuỗi số, quy tắc chuyển đổi và xử lý giá trị sai cần được định nghĩa riêng.

Các API tiền tệ, thời gian và trạng thái cần kiểm tra tương ứng: đơn vị tiền, độ chính xác, múi giờ, tập giá trị hợp lệ. Không thêm giá trị mặc định để che trường bắt buộc bị mất. Dữ liệu trả `sku` khác yêu cầu cũng không được lưu nhầm vào cơ sở dữ liệu dưới SKU đang tra.

### Bắt ngoại lệ tại đúng biên gửi yêu cầu

```python
def fetch_stock(client: httpx.Client, sku: str) -> StockResult:
    if not isinstance(sku, str) or not sku.strip():
        return Failure(IntegrationError(
            kind=ErrorKind.INVALID_INPUT,
            message="Cần cung cấp mã sản phẩm.",
        ))

    try:
        response = client.get("/v1/stock", params={"sku": sku})
    except httpx.PoolTimeout:
        return Failure(IntegrationError(
            kind=ErrorKind.LOCAL_BUSY,
            message="Ứng dụng đang bận tra cứu kho.",
            stage="pool",
        ))
    except httpx.TimeoutException as exc:
        if isinstance(exc, httpx.ConnectTimeout):
            stage = "connect"
        elif isinstance(exc, httpx.ReadTimeout):
            stage = "read"
        elif isinstance(exc, httpx.WriteTimeout):
            stage = "write"
        else:
            stage = "unknown"
        return Failure(IntegrationError(
            kind=ErrorKind.TIMEOUT,
            message="Đã hết thời gian chờ tra cứu kho.",
            stage=stage,
            retry_candidate=True,
        ))
    except httpx.ConnectError:
        return Failure(IntegrationError(
            kind=ErrorKind.CONNECTION,
            message="Chưa thiết lập được kết nối đến kho.",
            stage="connect",
        ))
    except (httpx.InvalidURL, httpx.UnsupportedProtocol,
            httpx.LocalProtocolError):
        return Failure(IntegrationError(
            kind=ErrorKind.CONFIGURATION,
            message="Cấu hình kết nối kho không hợp lệ.",
        ))
    except httpx.DecodingError:
        return Failure(IntegrationError(
            kind=ErrorKind.BAD_RESPONSE,
            message="Không giải mã được nội dung phản hồi từ kho.",
        ))
    except (httpx.NetworkError, httpx.RemoteProtocolError):
        return Failure(IntegrationError(
            kind=ErrorKind.CONNECTION,
            message="Truyền nhận dữ liệu với kho bị gián đoạn.",
            stage="transfer",
            retry_candidate=True,
        ))
    except httpx.RequestError:
        return Failure(IntegrationError(
            kind=ErrorKind.TRANSPORT,
            message="Không hoàn tất được yêu cầu đến kho.",
        ))

    if response.status_code != 200:
        return status_failure(response.status_code)
    return decode_stock(response, sku)
```

Phân tích các quyết định thiết kế trong đoạn mã:

- Nhánh `PoolTimeout` đứng trước `TimeoutException`, giữ được tín hiệu quá tải cục bộ.
- `ConnectError` được phân loại nhưng chưa cho tự động thử lại vì chưa tách được nguyên nhân tạm thời khỏi cấu hình hoặc TLS. Đây là lựa chọn bảo thủ của ví dụ.
- `DecodingError` khi thư viện xử lý mã hóa nội dung được tách khỏi JSON có cú pháp sai ở `response.json()`.
- Nhánh `RequestError` cuối cùng giữ một kết quả dự phòng cho lỗi gửi yêu cầu đã biết thuộc thư viện; không dùng `except Exception` quanh toàn bộ nghiệp vụ.
- Lỗi trong `decode_stock()` ngoài `ValueError` ở đúng bước đọc JSON không bị che bằng thông báo “mất kết nối”. Lỗi lập trình phải được phát hiện và sửa.

Ví dụ này dùng phản hồi nhỏ, đọc toàn bộ, không dùng streaming. Ứng dụng thực tế nhận body lớn hoặc không đáng tin cần thêm cơ chế giới hạn số byte đã đọc trước giải mã; chỉ kiểm tra `Content-Length` là chưa đủ. Đây là giới hạn tài nguyên riêng, không được coi là đã giải quyết chỉ nhờ có timeout.

### Tạo client và sử dụng kết quả

```python
def describe(result: StockResult) -> str:
    if isinstance(result, Success):
        return f"{result.value.sku}: còn {result.value.available} sản phẩm"

    error = result.error
    if error.kind == ErrorKind.NOT_FOUND:
        return "Mã sản phẩm chưa có trong kho."
    if error.kind in {
        ErrorKind.TIMEOUT,
        ErrorKind.RATE_LIMITED,
        ErrorKind.UPSTREAM_UNAVAILABLE,
    }:
        return "Chưa tra cứu được tồn kho. Vui lòng thử lại sau."
    return error.message


def demo_handler(request: httpx.Request) -> httpx.Response:
    sku = request.url.params.get("sku")
    if sku == "BOOK-01":
        return httpx.Response(200, json={"sku": sku, "available": 12})
    if sku == "BROKEN-01":
        return httpx.Response(503, text="Kho đang bảo trì")
    return httpx.Response(404, text="Không tìm thấy")


# Fixture cục bộ: MockTransport không gửi yêu cầu ra mạng.
if __name__ == "__main__":
    timeout = httpx.Timeout(3.0, connect=1.0, pool=0.2)
    with httpx.Client(
        base_url="https://inventory.example",
        timeout=timeout,
        follow_redirects=False,
        transport=httpx.MockTransport(demo_handler),
    ) as client:
        for sku in ("BOOK-01", "MISSING-01", "BROKEN-01"):
            result = fetch_stock(client, sku)
            print(describe(result))
```

Đầu vào demo lần lượt là ba SKU trên; fixture trả tồn kho 12, HTTP 404 và HTTP 503 có body không phải JSON. Ghép các khối của mục 5 thành `inventory_adapter.py`, chạy tệp trong môi trường đã có HTTPX sẽ cho đầu ra dự kiến:

```text
BOOK-01: còn 12 sản phẩm
Mã sản phẩm chưa có trong kho.
Chưa tra cứu được tồn kho. Vui lòng thử lại sau.
```

Đường đi đầu-cuối là SKU → `fetch_stock()` → `Success` hoặc `Failure` → `describe()` → thông báo. Nhánh ngoại lệ `BROKEN-01` giữ `UPSTREAM_UNAVAILABLE` với status 503, không bị lỗi giải mã JSON ghi đè; nhánh 404 có thông báo nghiệp vụ riêng. Việc tiêm transport giữ nguyên logic adapter nhưng tách demo khỏi mạng và thông tin xác thực thật, theo cơ chế [Mock transports của HTTPX](https://www.python-httpx.org/advanced/transports/#mock-transports).

Các con số timeout là giả định để minh họa, cần điều chỉnh theo ngân sách phản hồi và đo đạc của dự án. Trong dịch vụ web, quản lý vòng đời client để tái sử dụng kết nối thay vì tạo client mới cho từng yêu cầu. Cấu hình URL, thông tin xác thực và chứng thư nên được kiểm tra khi khởi động; lỗi lúc tạo client không nằm trong `fetch_stock()`.

Với dịch vụ ASGI, có thể giữ nguyên các hàm phân loại và mô hình kết quả, dùng `httpx.AsyncClient` rồi `await client.get("/v1/stock", params={"sku": sku})` trong adapter bất đồng bộ. Không gọi client đồng bộ trực tiếp trên event loop. Không chuyển tín hiệu hủy tác vụ thành lỗi API rồi tiếp tục retry; việc hủy cần được truyền theo cơ chế điều phối đang sử dụng.

## 6. Cùng kết quả, cách xử lý khác nhau theo nơi dùng

| Kết quả nội bộ | Công cụ dòng lệnh | API web của ứng dụng | Tác vụ nền |
|---|---|---|---|
| `Success` | In số lượng, kết thúc thành công | Trả dữ liệu hợp lệ | Ghi nhận lần đồng bộ thành công |
| `INVALID_INPUT` | Báo tham số thiếu, kết thúc khác 0 | Phản hồi lỗi đầu vào theo hợp đồng của mình | Đánh dấu công việc sai dữ liệu, không gửi lại nguyên trạng |
| `NOT_FOUND` | Báo không tìm thấy | Chỉ trả 404 nếu đúng ý nghĩa tài nguyên của endpoint mình | Ghi trạng thái không tồn tại, không coi là mất kết nối |
| `TIMEOUT` | Báo hết thời gian chờ, không in tồn kho giả | Có thể ánh xạ 504 khi ứng dụng đang làm trung gian | Cân nhắc dời lịch trong ngân sách cho phép |
| `LOCAL_BUSY` | Báo hệ thống đang bận | Có thể dùng 503 theo chính sách tải | Giảm đồng thời, kiểm tra pool và vòng đời client |
| `UPSTREAM_AUTH` | Báo cấu hình tích hợp cần kiểm tra | Không đẩy 401 của tài khoản tích hợp cho người dùng | Dừng vòng gửi lại, báo vận hành |
| `BAD_RESPONSE` | Báo không đọc được dữ liệu kho | Có thể dùng 502 cho phản hồi phụ thuộc không hợp lệ | Không ghi dữ liệu lỗi; lưu tín hiệu chẩn đoán |

Status trả cho khách của mình do hợp đồng của mình quyết định. Không chuyển tiếp mù quáng status, header hoặc body của nhà cung cấp. Tương tự, không lưu một `Failure` thành bản ghi tồn kho có `available=0` chỉ để hoàn tất giao dịch cơ sở dữ liệu.

Nếu sản phẩm cho phép dùng cache khi nhà cung cấp lỗi, trả rõ dữ liệu từ cache và thời điểm cập nhật. Đó là một chính sách suy giảm chức năng có chủ ý, không phải đổi lỗi thành thành công mới mà không cho người dùng biết dữ liệu đã cũ.

## 7. Phân loại lỗi không thay thế chính sách thử lại

Trước khi gửi lại, bộ điều phối cần xét đồng thời:

1. Nhóm lỗi có đáng thử lại không?
2. Thao tác có an toàn khi thực hiện lại không? Với thao tác ghi, có khóa chống trùng hoặc cơ chế đối soát được nhà cung cấp hỗ trợ không?
3. Còn đủ số lần thử, ngân sách thời gian và hạn mức lưu lượng không?
4. Cần chờ bao lâu, có hướng dẫn chờ hợp lệ từ nhà cung cấp không?
5. Tác vụ còn được yêu cầu hay đã bị hủy?

Ví dụ mã chỉ trả tín hiệu, không có vòng retry ẩn. Nên có một lớp chịu trách nhiệm điều phối; nếu client, service và hàng đợi đều tự thử nhiều lần, tổng số yêu cầu có thể tăng ngoài dự kiến.

Với 429 hoặc 503, có thể gặp `Retry-After`. Bộ điều phối phải kiểm tra giá trị, hỗ trợ dạng số giây hoặc ngày HTTP nếu hợp đồng dùng chúng, và đối chiếu với hạn chót của công việc. Nếu thời gian chờ vượt hạn chót, trả lỗi hoặc dời công việc thay vì chờ ít hơn rồi gọi sớm. Đừng dùng `retry_candidate=True` để bỏ qua thông tin này.

Đặc biệt, timeout khi tạo giao dịch không đồng nghĩa giao dịch thất bại. Máy chủ có thể đã ghi dữ liệu nhưng phản hồi chưa đến. Khi đó, một kết quả ứng dụng như `PENDING_CONFIRMATION` hoặc `OUTCOME_UNKNOWN` hữu ích hơn “hãy tạo lại”. Cần tra cứu theo mã tham chiếu hoặc dùng cơ chế chống trùng đã thỏa thuận. Mô hình tra cứu chỉ đọc trong bài không đủ để mô tả sự mơ hồ của mọi thao tác ghi.

## 8. Kiểm thử theo nhánh kết quả, không phụ thuộc mạng thật

Kiểm thử cần xác nhận loại kết quả, mã, status và giai đoạn, không chỉ khớp một câu thông báo. Với HTTPX, có thể tiêm `MockTransport` vào client để không gọi nhà cung cấp thật.

Đoạn sau minh họa tệp kiểm thử riêng cho các hàm ở trên:

```python
import httpx
import pytest

from inventory_adapter import (
    ErrorKind, Failure, Success, fetch_stock,
)


def test_zero_stock_is_success():
    def handler(request):
        return httpx.Response(
            200, json={"sku": "BOOK-01", "available": 0}
        )

    with httpx.Client(
        base_url="https://inventory.example",
        transport=httpx.MockTransport(handler),
    ) as client:
        result = fetch_stock(client, "BOOK-01")

    assert isinstance(result, Success)
    assert result.value.available == 0


@pytest.mark.parametrize("status, expected", [
    (403, ErrorKind.UPSTREAM_AUTH),
    (404, ErrorKind.NOT_FOUND),
    (429, ErrorKind.RATE_LIMITED),
    (503, ErrorKind.UPSTREAM_UNAVAILABLE),
    (204, ErrorKind.BAD_RESPONSE),
])
def test_http_status_precedes_json(status, expected):
    def handler(request):
        return httpx.Response(status, text="not-json")

    with httpx.Client(
        base_url="https://inventory.example",
        transport=httpx.MockTransport(handler),
    ) as client:
        result = fetch_stock(client, "BOOK-01")

    assert isinstance(result, Failure)
    assert result.error.kind == expected
    assert result.error.upstream_status == status


def test_read_timeout_has_no_invented_http_status():
    def handler(request):
        raise httpx.ReadTimeout("simulated", request=request)

    with httpx.Client(
        base_url="https://inventory.example",
        transport=httpx.MockTransport(handler),
    ) as client:
        result = fetch_stock(client, "BOOK-01")

    assert isinstance(result, Failure)
    assert result.error.kind == ErrorKind.TIMEOUT
    assert result.error.stage == "read"
    assert result.error.upstream_status is None
```

Không dùng `sleep()` trong mock để mong HTTPX tự phát timeout mạng: mock không tái hiện bộ đếm thời gian của transport thật. Chủ động ném ngoại lệ kiểm tra nhánh phân loại; dùng kiểm thử tích hợp riêng khi cần kiểm tra cấu hình timeout và đường truyền. Cách tiêm transport được mô tả trong [tài liệu transport của HTTPX](https://www.python-httpx.org/advanced/transports/).

Bổ sung các ca sau vào bộ kiểm thử của dự án:

| Ca | Kỳ vọng |
|---|---|
| HTTP 200, JSON bị cắt cụt | `BAD_RESPONSE`, status 200 |
| HTTP 200, body là danh sách | `BAD_RESPONSE` |
| HTTP 200, thiếu `available` | `BAD_RESPONSE`, không mặc định thành 0 |
| `available` là `true`, chuỗi số hoặc số âm | `BAD_RESPONSE` |
| SKU trong body khác SKU tra cứu | `BAD_RESPONSE` |
| Ném `PoolTimeout` | `LOCAL_BUSY`, giai đoạn `pool`, không tự bật retry |
| Ném `ConnectError` | `CONNECTION`, không gán status giả |
| Phản hồi 302 trong hợp đồng không redirect | `BAD_RESPONSE`, không tự đi theo địa chỉ mới |
| Đầu vào rỗng | `INVALID_INPUT`, handler HTTP không được gọi |
| Lỗi lập trình trong phần ánh xạ | Không bị che thành lỗi kết nối |

## 9. Giữ khả năng chẩn đoán mà không làm lộ dữ liệu

Mã kết quả phục vụ ứng dụng không cần mang toàn bộ ngoại lệ gốc. Ở ranh giới tích hợp, có thể ghi sự kiện có cấu trúc gồm:

```text
provider=inventory
operation=get_stock
error_kind=TIMEOUT
stage=read
upstream_status=null
duration_ms=3012
attempt=1
trace_id=<mã truy vết do ứng dụng quản lý>
```

Thời lượng trong ví dụ là số đo minh họa, không phải bảo đảm rằng timeout 3 giây luôn hoàn tất sau đúng 3000 mili giây. Dùng đồng hồ đơn điệu để đo thời lượng.

Không ghi mặc định `Authorization`, cookie, URL có tham số nhạy cảm, body nguyên vẹn hay `str(exc)` chưa lọc. Mã truy vết do nhà cung cấp trả cũng là dữ liệu bên ngoài, cần giới hạn và làm sạch trước khi đưa vào log. Metrics nên dùng nhãn ổn định như nhà cung cấp, thao tác và nhóm lỗi; không dùng SKU hoặc thông báo lỗi thay đổi liên tục làm nhãn.

Nhờ phân loại, vận hành có thể phân biệt tỷ lệ timeout đọc tăng, pool cục bộ cạn, quyền tích hợp hết hiệu lực và hợp đồng JSON bị thay đổi. Nếu chỉ đếm “API lỗi”, rất khó chọn đúng hành động khắc phục.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bắt `RequestError` trước `TimeoutException`, mọi lỗi đều thành `TRANSPORT` | Lớp cha nhận cả timeout, làm mất giai đoạn cần chẩn đoán | Bắt `PoolTimeout`, rồi `TimeoutException`, sau đó mới đến nhánh tổng quát; kiểm thử riêng từng nhánh |
| Không có phản hồi nhưng tự ghi status 500 | Trộn lỗi truyền nhận với phản hồi HTTP đã xác nhận, khiến báo cáo sai nguồn sự cố | Giữ `upstream_status=None`; ghi `kind` và `stage` từ ngoại lệ có kiểu rõ ràng |
| Đọc JSON trước khi xét status, 503 HTML thành `BAD_RESPONSE` | Bộ giải mã thành công che mất lý do HTTP chính | Rẽ nhánh status trước; với endpoint này, chỉ gọi `decode_stock()` sau status 200 |
| Dùng `payload.get("available", 0)` hoặc chấp nhận `True` như số nguyên | Giá trị mặc định che trường thiếu; `bool` là lớp con của `int`, nên có thể ghi tồn kho giả | Yêu cầu trường có giá trị `type(value) is int` và không âm; thiếu, boolean hay chuỗi số đều trả `BAD_RESPONSE` |
| Thấy `retry_candidate=True` là lập tức gửi lại mọi thao tác | Trộn tín hiệu phân loại với chính sách điều phối, có thể tạo bản ghi trùng hoặc vượt hạn chót | Kiểm tra tính an toàn, chống trùng, số lần thử, hạn chót và hướng dẫn chờ trước khi gửi lại |
| Trả `str(exc)` hoặc body lỗi nguyên vẹn cho giao diện và log | Chi tiết thư viện có thể chứa URL, token hoặc dữ liệu riêng tư | Dùng thông báo cố định của `IntegrationError`; log các trường cho phép như `kind`, `stage`, status và mã truy vết đã làm sạch |

## Bài thực hành

Các bài dùng hợp đồng và mô hình ở mục 5 nhưng giải độc lập. Chỉ dùng fixture cục bộ; không cần URL, token hay dữ liệu khách hàng thật.

### Bài 1. Lập bảng kết quả quan sát được

Đầu vào là năm lần tra cứu `BOOK-01`: (a) HTTP 200 với JSON `{"sku":"BOOK-01","available":7}`; (b) HTTP 404 có body văn bản; (c) HTTP 200 có media type `text/html`; (d) ném `httpx.WriteTimeout`; (e) ném `httpx.ConnectError`. Các trường không nêu thêm giữ đúng hợp đồng.

Lập bảng đầu ra gồm `Success/Failure`, giá trị hoặc `kind`, `upstream_status`, `stage` và `retry_candidate`. Không suy diễn status nếu chỉ có ngoại lệ.

### Bài 2. Kiểm tra ranh giới dữ liệu

Mọi phản hồi đều status 200, `Content-Type: application/json`, SKU yêu cầu là `BOOK-01`. Sáu body lần lượt là `{"sku":"BOOK-01","available":0}`, `{"sku":"BOOK-01"}`, `{"sku":"BOOK-01","available":"12"}`, `{"sku":"OTHER-01","available":12}`, `[]` và chuỗi JSON bị cắt `{"sku":`.

Với mỗi body, ghi kết quả mong đợi của `decode_stock()` và quy tắc kiểm tra phát hiện vấn đề. Chỉ rõ trường hợp nào được phép ghi mô hình `Stock` vào bộ nhớ đệm; không sửa body bằng giá trị mặc định.

### Bài 3. Kiểm thử nhánh trước và trong transport

Cho adapter `fetch_stock()` ở mục 5. Viết kiểm thử có handler đếm số lần được gọi để xác nhận SKU chỉ chứa ba dấu cách trả `INVALID_INPUT` mà không gọi transport. Viết thêm kiểm thử tham số hóa cho `PoolTimeout`, `ReadTimeout` và `ConnectError`, do handler chủ động ném.

Đầu ra cần có các assert về `Failure`, `kind`, `stage`, status không tồn tại và cờ thử lại. Không dùng `sleep()` hay mạng thật để tạo timeout.

### Bài 4. Thiết kế bảng hành động của bộ điều phối

Xét bốn công việc độc lập, không cộng ngân sách giữa các ca:

| Ca | Thao tác và kết quả | Ràng buộc |
|---|---|---|
| A | GET tồn kho, `RATE_LIMITED`, `Retry-After: 8` đã được kiểm tra hợp lệ | Hạn chót còn 3 giây; tác vụ đồng bộ không có cơ chế chuyển hàng đợi |
| B | POST tạo giao dịch, hết thời gian chờ đọc | Chưa có khóa chống trùng, chưa biết kết quả máy chủ |
| C | GET tồn kho, `UPSTREAM_UNAVAILABLE` status 503 | Còn hai lần thử, hạn chót còn 10 giây; chính sách cho phép chờ 1 giây, không có `Retry-After` |
| D | GET tồn kho, `TIMEOUT` | Tác vụ đã bị hủy, dù còn ngân sách |

Đầu ra là bảng hành động tiếp theo và lý do cho A–D. Chỉ thiết kế quyết định, không thực hiện gửi lại. Với B, xác định kết quả ứng dụng ngoài mô hình tra cứu mà chức năng tạo giao dịch cần biểu diễn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng theo đúng chính sách adapter:

| Ca | Kết quả | Giá trị hoặc kind | upstream_status | stage | retry_candidate |
|---|---|---|---|---|---|
| a | `Success` | `Stock("BOOK-01", 7)` | Không áp dụng | Không áp dụng | Không áp dụng |
| b | `Failure` | `NOT_FOUND` | 404 | `None` | `False` |
| c | `Failure` | `BAD_RESPONSE` | 200 | `None` | `False` |
| d | `Failure` | `TIMEOUT` | `None` | `write` | `True` |
| e | `Failure` | `CONNECTION` | `None` | `connect` | `False` |

Status 200 chưa bảo đảm đúng media type. `WriteTimeout` chỉ tạo tín hiệu cân nhắc thử lại cho thao tác đọc của ví dụ; `ConnectError` bị giữ bảo thủ vì chưa biết nguyên nhân. `Success` không có trường lỗi nên không tự thêm status hay cờ thử lại vào nó.

**Bài 2.** Chỉ body thứ nhất cho `Success(Stock("BOOK-01", 0))` và được ghi cache, vì tồn kho 0 là dữ liệu hợp lệ. Năm body còn lại cho `BAD_RESPONSE`, status 200: lần lượt thiếu số lượng, số lượng sai kiểu, SKU không khớp, gốc JSON không phải object và JSON sai cú pháp. Không body lỗi nào được thay bằng bản ghi tồn kho 0, vì chưa có quan sát tồn kho hợp lệ.

**Bài 3.** Có thể thêm các kiểm thử sau vào tệp kiểm thử đã có `httpx`, `pytest` và các import từ `inventory_adapter` ở mục 8:

```python
def test_blank_sku_never_calls_transport():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(500)

    with httpx.Client(
        base_url="https://inventory.example",
        transport=httpx.MockTransport(handler),
    ) as client:
        result = fetch_stock(client, "   ")

    assert calls == 0
    assert isinstance(result, Failure)
    assert result.error.kind == ErrorKind.INVALID_INPUT
    assert result.error.upstream_status is None
    assert result.error.stage is None
    assert result.error.retry_candidate is False


@pytest.mark.parametrize("exc_type, kind, stage, retry", [
    (httpx.PoolTimeout, ErrorKind.LOCAL_BUSY, "pool", False),
    (httpx.ReadTimeout, ErrorKind.TIMEOUT, "read", True),
    (httpx.ConnectError, ErrorKind.CONNECTION, "connect", False),
])
def test_transport_classification(exc_type, kind, stage, retry):
    def handler(request):
        raise exc_type("fixture", request=request)

    with httpx.Client(
        base_url="https://inventory.example",
        transport=httpx.MockTransport(handler),
    ) as client:
        result = fetch_stock(client, "BOOK-01")

    assert isinstance(result, Failure)
    assert result.error.kind == kind
    assert result.error.stage == stage
    assert result.error.upstream_status is None
    assert result.error.retry_candidate is retry
```

Đếm lời gọi kiểm chứng bước kiểm tra đầu vào thật sự đứng trước HTTP. Chủ động ném ngoại lệ kiểm chứng thứ tự bắt và ánh xạ, không khẳng định rằng bộ đếm timeout mạng thật đã hoạt động.

**Bài 4.**

| Ca | Hành động | Lý do |
|---|---|---|
| A | Kết thúc lần tra cứu với thông báo tạm chưa có kết quả; không gửi lại trong công việc này | Chờ tối thiểu 8 giây vượt hạn chót 3 giây; không được rút ngắn thời gian chờ để gọi sớm |
| B | Biểu diễn `OUTCOME_UNKNOWN` hoặc `PENDING_CONFIRMATION`, chuyển sang quy trình đối soát được thiết kế riêng | Timeout đọc không chứng minh thao tác ghi chưa xảy ra; gửi lại không chống trùng có nguy cơ tạo hai giao dịch |
| C | Cho phép lên lịch một lần thử sau 1 giây, trừ ngân sách và kiểm tra lại hạn chót trước khi gửi | Thao tác đọc, nhóm lỗi và chính sách đều cho phép cân nhắc thử lại; số lần còn lại không phải bảo đảm lần sau thành công |
| D | Truyền trạng thái hủy, không lên lịch thử lại | Yêu cầu tiếp tục không còn tồn tại; ngân sách không ghi đè việc hủy |

</details>

## Câu hỏi tự kiểm tra

1. Nhận HTTP 503 có body HTML thay vì JSON: vì sao phải xét status trước khi giải mã body thành công?
2. Nhận HTTP 200 với `{"sku": "BOOK-01", "available": true}`: nhóm kết quả nào đúng và vì sao `isinstance(value, int)` chưa đủ?
3. Một lần tạo giao dịch hết thời gian chờ đọc phản hồi: có thể kết luận giao dịch thất bại và tạo lại ngay không? Vì sao?
4. Nhận HTTP 403 bằng token máy chủ của ứng dụng: nên kiểm tra tài khoản nào, có nên tự yêu cầu người dùng cuối đăng nhập lại không?
5. Chờ lấy kết nối trong pool vượt giới hạn: vì sao chưa đủ để kết luận nhà cung cấp chậm? Nên kiểm tra gì trước?
6. Nhận HTTP 200 với số lượng bằng 0 khác gì so với thiếu trường số lượng? Nếu gộp hai trường hợp thì điều gì xảy ra?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lỗi HTTP của nhà cung cấp, trong chính sách ví dụ là `UPSTREAM_UNAVAILABLE`; không đổi thành lỗi JSON vì hợp đồng dữ liệu thành công chỉ áp dụng sau status 200. Chỉ cân nhắc thử lại khi thao tác và ngân sách cho phép.
2. `BAD_RESPONSE`; giá trị boolean không thỏa hợp đồng số nguyên tồn kho. Trong Python, `bool` kế thừa `int`, nên dùng phép kiểm tra kiểu chính xác của ví dụ thay vì vô tình nhận `true` là tồn kho 1.
3. Không. Kết quả thao tác ghi chưa chắc đã thất bại vì máy chủ có thể đã ghi dữ liệu nhưng phản hồi bị trễ. Cần đối soát hoặc cơ chế chống trùng, không tạo lại mù quáng.
4. `UPSTREAM_AUTH`; kiểm tra tài khoản và quyền tích hợp của máy chủ, không yêu cầu người dùng cuối đăng nhập lại một cách vô căn cứ vì họ không sở hữu token bị từ chối đó.
5. `LOCAL_BUSY`; pool nằm ở ứng dụng gọi. Kiểm tra tải, giới hạn pool và cách giải phóng kết nối trước khi tăng số yêu cầu, vì tạo thêm lưu lượng có thể làm nghẽn nặng hơn.
6. Số lượng 0 đúng kiểu là thành công, không phải thất bại truyền nhận. Thiếu trường là `BAD_RESPONSE`; gộp thành 0 sẽ biến dữ liệu chưa biết thành thông báo hết hàng sai và có thể làm bẩn cache.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng endpoint ghi rõ status thành công, media type, trường bắt buộc và ý nghĩa 404.
- [ ] Mỗi nhánh trả mã ổn định để lớp trên rẽ nhánh, không phân tích chuỗi thông báo.
- [ ] Ngoại lệ riêng được bắt trước lớp cha; `PoolTimeout` còn phân biệt với timeout truyền nhận.
- [ ] Khi chưa có phản hồi được xác nhận, kết quả không tự tạo `upstream_status`.
- [ ] Status được xét trước body thành công; ca 503 HTML vẫn giữ phân loại HTTP.
- [ ] Kiểm thử từ chối JSON hỏng, trường thiếu, boolean, sai SKU và giá trị ngoài miền.
- [ ] Tồn kho 0 được kiểm thử như thành công; không dùng 0 để thay lỗi hoặc trường thiếu.
- [ ] Bộ điều phối xét an toàn thao tác, số lần, hạn chót, hủy tác vụ và hướng dẫn chờ trước retry.
- [ ] Demo và kiểm thử đơn vị dùng fixture cục bộ; không yêu cầu token và không gọi dịch vụ thật.
- [ ] Thông báo và log không chứa body nguyên vẹn, token, cookie hay URL nhạy cảm chưa lọc.

## Tổng kết

Một ranh giới tích hợp tốt giữ được thông tin đủ để ứng dụng quyết định, nhưng không bắt mọi nơi hiểu cây ngoại lệ HTTPX hoặc định dạng lỗi của nhà cung cấp. Khi tách rõ truyền nhận, HTTP và dữ liệu, cùng một module Python có thể phục vụ CLI, web và tác vụ nền mà không đánh đồng lỗi phụ thuộc với kết quả nghiệp vụ.

## Tài liệu tham khảo

- [HTTPX — Exceptions](https://www.python-httpx.org/exceptions/): Tra cứu cây kế thừa và ý nghĩa các ngoại lệ để sắp thứ tự bắt lỗi đúng.
- [HTTPX — Timeouts](https://www.python-httpx.org/advanced/timeouts/): Tra cứu bốn giai đoạn timeout và phạm vi chờ từng phần dữ liệu.
- [HTTPX — Transports](https://www.python-httpx.org/advanced/transports/): Tra cứu cách tiêm transport và dùng `MockTransport` cho fixture không phụ thuộc mạng.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra cứu ngữ nghĩa status, phương thức, tính idempotent và trường `Retry-After` để xây chính sách riêng cho endpoint.
