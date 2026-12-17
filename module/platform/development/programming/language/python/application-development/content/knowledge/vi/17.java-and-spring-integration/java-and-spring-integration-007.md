# Ánh xạ lỗi HTTP và gRPC, giới hạn retry và dùng khóa idempotency để tránh lặp tác động nghiệp vụ

> **Trọng tâm bài học:** Ánh xạ lỗi theo ý nghĩa nghiệp vụ giữa HTTP và gRPC, rồi dùng loại lỗi cùng ngân sách thời gian để quyết định retry. **Nguyên tắc cốt lõi:** Timeout không chứng minh thao tác chưa commit; mọi lần gửi lại cùng ý định phải giữ nguyên khóa và được chống trùng ngay tại nơi phát sinh tác động.

## Mục tiêu học tập

- Phân loại lỗi đầu vào, lỗi trạng thái, lỗi tạm thời và kết quả chưa biết để chọn mã HTTP/gRPC phù hợp.
- Thiết kế hợp đồng mã lỗi ổn định, không phụ thuộc thông điệp exception hoặc ngôn ngữ hiển thị.
- Tính giới hạn attempt, backoff và deadline tổng để tránh retry vô hạn hoặc nhân tải qua nhiều tầng.
- Triển khai phạm vi khóa, fingerprint và giao dịch nguyên tử để phát lại kết quả mà không tạo thêm đơn.
- Kiểm chứng nhánh mất phản hồi, xung đột nội dung và tác động ngoài cơ sở dữ liệu bằng fixture cô lập.

Trong một hệ thống tích hợp Java/Spring và Python, lỗi khó nhất không phải lúc dịch vụ trả về “thất bại” rõ ràng, mà là lúc bên gọi không biết thao tác đã thành công hay chưa. Một dịch vụ Python có thể đã ghi đơn hàng vào cơ sở dữ liệu, nhưng kết nối tới Spring bị ngắt trước khi phản hồi đến nơi. Nếu Spring gửi lại yêu cầu như một thao tác mới, người dùng có thể nhận hai đơn hàng.

Bài học này xây dựng một hợp đồng xuyên giao thức cho chuỗi minh họa:

```text
Ứng dụng gọi
  -- HTTP POST /orders --> Spring
  -- gRPC CreateOrder --> Python
  -- giao dịch --> Cơ sở dữ liệu
```

Đây là tình huống học tập với dữ liệu giả. Trọng tâm là bảo vệ tính đúng đắn nghiệp vụ: diễn đạt cùng một lỗi qua HTTP và gRPC, quyết định khi nào được thử lại, và làm cho những lần gửi lại của cùng một ý định không tạo thêm tác động. Các nguyên tắc cũng áp dụng khi Python gọi một API Spring qua HTTP, hoặc khi tác vụ nền Python gửi lại công việc sau khi mất kết nối.

## 1. Phân biệt lỗi được xác nhận với kết quả chưa biết

Cần tách ba câu hỏi:

1. **Lỗi thuộc nhóm nào?** Dữ liệu sai, thiếu quyền, xung đột trạng thái, quá tải hay lỗi nội bộ?
2. **Gửi lại có thể hữu ích không?** Lỗi tạm thời có thể hết; dữ liệu sai thường không tự đúng lên.
3. **Gửi lại có an toàn không?** Lần trước có thể đã ghi dữ liệu. Khả năng thành công ở lần sau không có nghĩa là được phép thực hiện lại tác động.

Ví dụ, `UNAVAILABLE` có thể xuất hiện khi phía nhận chưa xử lý yêu cầu, nhưng cũng có thể xuất hiện sau khi phía nhận đã hoàn tất mà phản hồi không tới bên gọi. Tương tự, timeout đọc HTTP không chứng minh rằng giao dịch bị rollback. Hủy lời gọi cũng không phải lệnh hoàn tác một giao dịch đã commit.

**Idempotency** nghĩa là thực hiện lại cùng một thao tác theo hợp đồng không làm tăng thêm tác động dự kiến. Điều này không đòi hỏi mọi phản hồi phải có byte giống hệt nhau. Ví dụ, một lần xóa đầu tiên có thể trả `204`, lần sau trả `404`, trong khi trạng thái cuối vẫn là “không còn tài nguyên”. Ngược lại, `POST /orders` thông thường không tự có tính chất này. Muốn thử lại an toàn, cần một hợp đồng idempotency hoặc một cơ chế chống trùng tương đương ở phía ghi dữ liệu.

Không đồng nhất idempotency với “chỉ nhận đúng một request”. Mạng vẫn có thể chuyển cùng một ý định nhiều lần. Mục tiêu thực tế là nhiều lần nhận nhưng chỉ một lần tác động trong phạm vi bảo đảm đã công bố.

## 2. Ánh xạ theo ý nghĩa, không thay mã máy móc

HTTP và gRPC không có quan hệ một-một cho mọi lỗi. Bảng dưới là **chính sách ứng dụng minh họa**, không phải một bảng chuyển đổi bắt buộc của giao thức. Hãy chọn mã từ lỗi miền nghiệp vụ và ghi lại trong hợp đồng API.

| Tình huống | HTTP ở biên REST | gRPC ở biên RPC | Hành động của bên gọi |
|---|---|---|---|
| Thiếu trường, sai kiểu hoặc giá trị đầu vào | `400 Bad Request` | `INVALID_ARGUMENT` | Sửa yêu cầu; không tự retry |
| Thiếu hoặc sai thông tin xác thực | `401 Unauthorized` | `UNAUTHENTICATED` | Xác thực lại theo luồng riêng; không lặp vô hạn |
| Đã xác thực nhưng không có quyền | `403 Forbidden` | `PERMISSION_DENIED` | Không retry cùng thông tin quyền |
| Không tìm thấy tài nguyên được phép truy cập | `404 Not Found` | `NOT_FOUND` | Xử lý trường hợp không tồn tại |
| Định danh nghiệp vụ đã tồn tại | `409 Conflict` | `ALREADY_EXISTS` | Tra cứu hoặc đổi dữ liệu theo nghiệp vụ |
| Trạng thái hiện tại không cho phép thao tác | `409 Conflict` trong hợp đồng này | `FAILED_PRECONDITION` | Thay đổi trạng thái/đầu vào trước khi gửi lại |
| Giao dịch bị hủy do tranh chấp đồng thời | `409 Conflict` trong hợp đồng này | `ABORTED` | Có thể chạy lại **toàn bộ đơn vị giao dịch** nếu chính sách cho phép |
| Vượt hạn mức hoặc giới hạn tốc độ | `429 Too Many Requests` | `RESOURCE_EXHAUSTED` | Phân biệt hạn mức cố định với giới hạn tạm thời |
| Phụ thuộc tạm thời không phục vụ được | `503 Service Unavailable` | `UNAVAILABLE` | Chỉ retry khi an toàn và còn ngân sách |
| Spring hết thời gian chờ phản hồi từ Python | `504 Gateway Timeout` | `DEADLINE_EXCEEDED` nếu biểu diễn tại biên RPC | Kết quả ghi có thể chưa biết; tra cứu hoặc gửi lại cùng khóa |
| Tính năng chưa được triển khai | `501 Not Implemented` | `UNIMPLEMENTED` | Sửa tương thích, không retry mù quáng |
| Lỗi bất ngờ hoặc mất tính toàn vẹn dữ liệu | `500 Internal Server Error` | `INTERNAL`, `UNKNOWN` hoặc `DATA_LOSS` theo bản chất | Báo lỗi; không mặc định retry mọi lỗi `500` |

Một số điểm cần giữ rõ:

- `FAILED_PRECONDITION` không phải lúc nào cũng thành `409`. Nếu API dùng điều kiện HTTP như `If-Match` và điều kiện đó không thỏa, `412 Precondition Failed` có thể phù hợp hơn. Chọn theo hợp đồng HTTP thực sự đang dùng.
- `RESOURCE_EXHAUSTED` không tự có nghĩa là “đợi một chút là được”. Hạn mức thuê bao đã hết khác với quá tải trong vài giây. Cần thêm mã lý do ổn định.
- `ABORTED` yêu cầu hiểu lại phạm vi giao dịch. Gửi lại riêng câu lệnh cuối mà bỏ qua bước đọc/kiểm tra trạng thái có thể tạo quyết định sai.
- `CANCELLED` cần được phân biệt với lỗi máy chủ. Nếu khách HTTP đã ngắt kết nối thì thường không còn phản hồi để gửi. Không coi mã `499` của một số proxy là mã HTTP chuẩn bắt buộc cho API công khai.
- gRPC thành công thường dùng HTTP/2 `200` ở lớp vận chuyển, còn kết quả RPC nằm trong `grpc-status`. Không đánh giá RPC chỉ bằng HTTP status của kết nối.
- Phản hồi HTML `502` từ một proxy không phải lỗi miền nghiệp vụ đáng tin cậy. Adapter cần nhận diện nó là lỗi biên/phụ thuộc, thay vì cố đọc nó như một thông báo `NOT_FOUND` của ứng dụng.

Đừng công khai nguyên văn exception của Python hoặc Java. Chi tiết SQL, stack trace, tên máy và token có thể lộ qua đó. Giữ chi tiết chẩn đoán ở phía máy chủ, trả mã lỗi ổn định cùng mã đối chiếu cho người gọi.

## 3. Dùng mã lỗi miền nghiệp vụ chung cho hai adapter

Định nghĩa lỗi độc lập với HTTP và gRPC. Ví dụ:

| Mã miền | Ý nghĩa | HTTP | gRPC |
|---|---|---|---|
| `ORDER_INPUT_INVALID` | Nội dung đơn không hợp lệ | `400` | `INVALID_ARGUMENT` |
| `ORDER_STATE_CONFLICT` | Đơn không ở trạng thái cho phép chuyển tiếp | `409` | `FAILED_PRECONDITION` |
| `IDEMPOTENCY_KEY_REUSED` | Cùng khóa nhưng nội dung nghiệp vụ khác | `409` | `ALREADY_EXISTS` |
| `DEPENDENCY_UNAVAILABLE` | Phụ thuộc tạm thời không phục vụ | `503` | `UNAVAILABLE` |

Mã `IDEMPOTENCY_KEY_REUSED` và cách ánh xạ trên là lựa chọn của hợp đồng ví dụ. Không diễn giải mọi `ALREADY_EXISTS` là có thể bỏ qua và coi như thành công: nó có thể là xung đột khóa, xung đột tên hoặc một ràng buộc khác.

Ở adapter HTTP Python, có thể dựng dữ liệu phản hồi mà không đưa framework vào miền nghiệp vụ:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class DomainFailure:
    code: str
    public_detail: str


HTTP_POLICY = {
    "ORDER_INPUT_INVALID": (400, "Bad Request"),
    "ORDER_STATE_CONFLICT": (409, "Conflict"),
    "IDEMPOTENCY_KEY_REUSED": (409, "Conflict"),
    "DEPENDENCY_UNAVAILABLE": (503, "Service Unavailable"),
}


def problem_body(error: DomainFailure, request_id: str) -> tuple[int, dict]:
    status, title = HTTP_POLICY[error.code]
    body = {
        "type": "about:blank",
        "title": title,
        "status": status,
        "detail": error.public_detail,
        "code": error.code,
        "request_id": request_id,
    }
    return status, body
```

Đây là phần tạo dữ liệu, không phải endpoint hoàn chỉnh. Adapter web đặt HTTP status thật bằng giá trị trả về và dùng `Content-Type: application/problem+json`. Với `type: about:blank`, ví dụ dùng reason phrase của HTTP cho `title`; chi tiết nghiệp vụ an toàn nằm trong `detail` và mã ổn định nằm trong `code`. Nếu dùng một loại vấn đề riêng qua trường `type`, hãy dùng URI ổn định do hệ thống quản lý thay vì tạo URI ngẫu nhiên cho từng lỗi. Lỗi ngoài danh mục phải được xử lý bằng nhánh fallback `500` với thông báo an toàn, không làm lộ lỗi tra cứu bảng ánh xạ cho người gọi.

Ở adapter gRPC, ánh xạ cùng `code` sang status thích hợp, trả thông điệp công khai và, nếu các bên cùng hỗ trợ, chi tiết có kiểu như `ErrorInfo` cho mã lý do hoặc `RetryInfo` cho gợi ý chờ. Không quyết định retry bằng cách dò chuỗi thông báo đã dịch sang tiếng Việt hay tiếng Anh.

Trong Spring:

- Tập trung ánh xạ HTTP ở lớp xử lý lỗi dùng chung, thay vì mỗi controller tự chọn một mã khác nhau.
- Adapter gRPC của Spring đọc status và chi tiết đã thỏa thuận từ Python, chuyển thành lỗi miền hoặc lỗi phụ thuộc có kiểu.
- Không biến mọi exception gRPC thành `400`, cũng không biến mọi lỗi Python thành `500` rồi retry tất cả.
- Phân biệt lỗi đầu vào của khách với lỗi Spring tạo request sai khi gọi Python. Nếu khách gửi dữ liệu hợp lệ nhưng adapter Spring làm hỏng request, đó là lỗi phía dịch vụ, không phải lý do đổ lỗi `400` cho khách.

## 4. Retry phải có điều kiện, số lần tối đa và deadline tổng

### 4.1. Ba cổng trước mỗi lần gửi lại

Chỉ retry khi cả ba điều kiện cùng đúng:

1. Lỗi nằm trong danh sách **được phép thử lại** của thao tác đó.
2. Thao tác có thể lặp an toàn, hoặc phía nhận bảo đảm xử lý cùng khóa idempotency trong thời gian còn hiệu lực.
3. Còn số lần thử và còn thời gian trong deadline tổng.

Không bật retry chỉ vì request có một header tên `Idempotency-Key`. Header chỉ hữu ích khi toàn bộ đường đi giữ nguyên khóa và dịch vụ thực hiện tác động có cơ chế bảo đảm thực sự.

Một chính sách minh họa cho lời gọi Spring → Python:

```text
Tối đa 3 lần gọi, tính cả lần đầu.
Deadline của toàn bộ lời gọi xuống Python: 2 giây.
Timeout mỗi lần không vượt thời gian còn lại.
Backoff cơ sở: 100 ms; trần backoff: 800 ms; dùng full jitter.
Chỉ retry UNAVAILABLE và giới hạn tốc độ tạm thời đã nhận diện.
Không mặc định retry DEADLINE_EXCEEDED của thao tác ghi.
```

Các con số này chỉ để học cách tính ngân sách, không phải cấu hình tối ưu cho mọi hệ thống. Nếu biên ngoài chỉ còn 600 ms, không được cấp lại 2 giây cho Python. Spring phải giữ lại một phần thời gian để tạo và gửi phản hồi cho khách.

Với `max_attempts = 3`, chỉ có tối đa hai lần chờ giữa các lần gọi. Theo full jitter, thời gian chờ sau lần thất bại thứ `k`, với `k = 1` cho thất bại đầu tiên, được lấy ngẫu nhiên trong:

```text
[0, min(backoff_cap, backoff_base × 2^(k - 1))]
```

Không cộng một khoảng chờ sau lần thử cuối. Dùng đồng hồ monotonic để tính thời gian đã trôi qua, không dùng giờ lịch có thể bị điều chỉnh.

### 4.2. Ví dụ bộ điều phối retry trong Python

Đoạn mã sau minh họa chính sách phía gọi. Nó không mở kết nối thật. Hàm `invoke` do adapter HTTP/gRPC cung cấp phải áp timeout từ `remaining_s` và gửi đúng khóa nhận được.

```python
import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class DownstreamFailure(Exception):
    def __init__(self, reason: str, retry_after_s: float | None = None):
        super().__init__(reason)
        self.reason = reason
        self.retry_after_s = retry_after_s


class RetryBudgetExhausted(Exception):
    pass


def call_with_retry(
    invoke: Callable[[float, str | None], T],
    *,
    deadline: float,  # Mốc tuyệt đối theo time.monotonic().
    inherently_safe: bool,
    replay_guaranteed: bool,
    idempotency_key: str | None,
) -> T:
    safe_to_repeat = inherently_safe or (
        replay_guaranteed and bool(idempotency_key)
    )
    max_attempts = 3

    for attempt in range(1, max_attempts + 1):
        remaining_s = deadline - time.monotonic()
        if remaining_s <= 0:
            raise RetryBudgetExhausted("Không còn thời gian gọi phụ thuộc")

        try:
            return invoke(remaining_s, idempotency_key)
        except DownstreamFailure as exc:
            retryable = exc.reason in {
                "UNAVAILABLE",
                "TEMPORARY_RATE_LIMIT",
            }
            if not safe_to_repeat or not retryable or attempt == max_attempts:
                raise

            cap_s = min(0.8, 0.1 * (2 ** (attempt - 1)))
            delay_s = random.uniform(0.0, cap_s)
            if exc.retry_after_s is not None:
                # Adapter đã xác minh đây là số giây hữu hạn, không âm.
                delay_s = max(delay_s, exc.retry_after_s)

            remaining_s = deadline - time.monotonic()
            if delay_s >= remaining_s:
                raise RetryBudgetExhausted(
                    "Không đủ thời gian chờ theo chính sách"
                ) from exc
            time.sleep(delay_s)

    raise AssertionError("Vòng lặp phải trả kết quả hoặc ném lỗi")
```

Những giới hạn của ví dụ cần được giữ khi đưa vào ứng dụng:

- Đây là mã đồng bộ. Trong tác vụ bất đồng bộ, dùng cơ chế chờ bất đồng bộ và cho phép cancellation lan truyền; không chặn event loop bằng `time.sleep`.
- `deadline` phải được tạo một lần từ ngân sách còn lại hoặc nhận từ lớp gọi ngoài, không tạo lại trước từng attempt.
- `invoke` phải ràng buộc tổng thời gian của attempt. Chỉ đặt timeout đọc từng chunk của HTTP không bảo đảm giới hạn tổng thời gian của một phản hồi kéo dài. Các chặng lấy kết nối, gửi, đọc và chờ pool đều cần nằm trong ngân sách phù hợp.
- gRPC có cơ chế truyền deadline; khi chuyển HTTP sang gRPC, Spring phải thiết lập ngân sách còn lại rõ ràng. Không truyền giá trị monotonic tuyệt đối giữa hai máy: mỗi máy có mốc riêng.
- Việc hết deadline dừng chờ ở phía gọi, không chứng minh rằng phía nhận chưa commit. Nhánh lỗi phải giữ được thông tin “kết quả chưa biết”.
- Bên nhận cần kiểm tra cancellation/deadline ở các điểm thích hợp, nhất là trước tác động chưa bắt đầu. Dù vậy, vẫn không thể hứa rollback một commit đã xảy ra.

Nếu HTTP trả `Retry-After`, adapter phải phân tích cả dạng số giây và ngày giờ HTTP theo hợp đồng, kiểm tra giá trị rồi chuyển thành khoảng chờ. Nếu gRPC có `RetryInfo` được hỗ trợ, cũng phải giới hạn nó bởi ngân sách tổng. Khi máy chủ yêu cầu chờ lâu hơn thời gian còn lại, dừng hoặc chuyển sang luồng xử lý về sau; không rút ngắn gợi ý chờ rồi tiếp tục dồn tải. Không coi `grpc-timeout` là hướng dẫn chờ trước retry.

### 4.3. Tránh nhân số lần thử qua nhiều tầng

Nếu khách thử tối đa 3 lần, Spring 3 lần và Python tiếp tục thử phụ thuộc 3 lần, một ý định ban đầu có thể tạo tới `3 × 3 × 3 = 27` lời gọi ở tầng sâu nhất. Một số SDK, proxy hoặc service mesh còn có retry riêng.

Chỉ định rõ tầng nào sở hữu retry cho mỗi chặng. Ưu tiên quyết định ở nơi hiểu cả nghiệp vụ, kết quả chưa biết và ngân sách. Kiểm tra retry có sẵn của thư viện thay vì bọc thêm một vòng lặp. Circuit breaker giúp giảm dồn tải khi phụ thuộc hỏng kéo dài, nhưng không thay thế giới hạn thời gian, số lần thử hay idempotency.

## 5. Hợp đồng khóa idempotency xuyên Spring và Python

### 5.1. Khóa đại diện cho một ý định nghiệp vụ

Với `POST /orders`, quy ước của ví dụ là:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 59eb67a3-2d77-4f05-898c-7b15e7d14d3d

{"product_id":"DEMO-BOOK","quantity":1}
```

`Idempotency-Key` ở đây là hợp đồng API cần được tài liệu hóa, không phải khả năng tự động có ở mọi máy chủ HTTP. Spring chuyển khóa sang metadata gRPC `idempotency-key` theo thỏa thuận với Python. Cả hai biên kiểm tra định dạng và kích thước. Ví dụ có thể chỉ nhận chuỗi ASCII dài tối đa 128 ký tự; đây là giới hạn ứng dụng lựa chọn.

Quy tắc quan trọng:

- Tạo khóa trước lần gửi đầu tiên, bằng nguồn ngẫu nhiên đủ mạnh như UUID v4; giữ nguyên trong mọi retry của cùng ý định.
- Một ý định mua khác phải có khóa khác, ngay cả khi JSON giống hệt nhau. Hash payload không thay thế khóa ý định.
- Không tạo khóa mới trong interceptor chạy lại ở mỗi attempt.
- Khóa không phải mật khẩu hay bằng chứng quyền. Phải xác thực và kiểm tra quyền trước khi cho phép xem lại kết quả đã lưu.
- Ràng buộc khóa với phạm vi như `(tenant, subject, operation, key)` theo mô hình ủy quyền. Không tra bằng `key` toàn cục rồi trả nhầm đơn của người khác.
- `request_id` dùng để theo dõi từng request không có cùng vai trò với idempotency key. Một ý định có thể có nhiều request ID.

Giả sử Python tạo đơn rồi phát một công việc nền, khóa cho công việc cần gắn với đúng tác động đó. Khi tách một ý định thành nhiều thao tác con, hãy định danh riêng từng thao tác con một cách ổn định; không dùng một khóa không phân biệt cho mọi endpoint và mọi tác động.

### 5.2. Chống dùng cùng khóa với nội dung khác

Máy chủ lưu một fingerprint của nội dung nghiệp vụ. Ví dụ fingerprint bao gồm phiên bản thao tác, `product_id`, `quantity` và định danh tài nguyên liên quan. Khi nhận lại cùng phạm vi và cùng khóa:

| Bản ghi đã có | Yêu cầu mới | Xử lý |
|---|---|---|
| Đã hoàn tất | Fingerprint giống | Trả lại kết quả đã lưu; không tạo đơn mới |
| Đã hoàn tất | Fingerprint khác | Lỗi `IDEMPOTENCY_KEY_REUSED`; không ghi thêm |
| Thao tác đang giữ quyền xử lý | Cùng ý định | Chờ có giới hạn, trả trạng thái đang xử lý hoặc hướng dẫn tra cứu theo hợp đồng |
| Chưa có | Yêu cầu hợp lệ | Giành quyền xử lý nguyên tử rồi mới tác động |

Fingerprint phải được tạo sau khi xác định cách chuẩn hóa dữ liệu. Chuỗi JSON khác thứ tự khóa không nên vô tình thành hai nội dung khác nhau. Ngược lại, thay `quantity` không được bỏ sót chỉ vì bộ hash chỉ lấy `product_id`. Quy định rõ giá trị mặc định, đơn vị, phiên bản và cách biểu diễn số. Dùng digest mật mã ổn định của biểu diễn chuẩn hóa; không dùng `hash()` có sẵn của Python để làm dấu vết bền vững giữa các tiến trình.

Lưu trữ ít dữ liệu nhạy cảm nhất cần thiết. Không ghi token xác thực vào fingerprint đầu vào hay bản kết quả. Nếu dữ liệu có miền giá trị dễ đoán, một digest không tự biến nó thành dữ liệu vô danh.

## 6. Bảo đảm nguyên tử tại nơi phát sinh tác động

### 6.1. Tạo đơn và ghi kết quả trong cùng giao dịch cơ sở dữ liệu

Một cache trong bộ nhớ của tiến trình Python không đủ: hai worker WSGI/ASGI không cùng bộ nhớ, và restart làm mất trạng thái. Cách “SELECT trước, không thấy thì INSERT” cũng có race condition. Cần ràng buộc duy nhất và giao dịch tại nơi bảo vệ dữ liệu nghiệp vụ.

Lược đồ minh họa theo cú pháp PostgreSQL:

```sql
CREATE TABLE idempotency_record (
    tenant_id     text NOT NULL,
    subject_id    text NOT NULL,
    operation     text NOT NULL,
    idem_key      text NOT NULL,
    request_hash  bytea NOT NULL,
    state         text NOT NULL CHECK (state IN ('IN_PROGRESS', 'COMPLETE')),
    result_code   text,
    result_body   jsonb,
    expires_at    timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, subject_id, operation, idem_key)
);
```

Bản ghi `result_body` chứa kết quả nghiệp vụ tối thiểu như `order_id`, không phải stack trace hay toàn bộ phản hồi có header nhạy cảm. Nếu cần phát lại chính xác status thành công ở HTTP, hãy lưu thêm thông tin cần thiết trong thiết kế thật. Không sinh lại đơn mới để dựng phản hồi. Mỗi adapter có thể dựng lại phản hồi của giao thức từ cùng kết quả đã lưu.

Thuật toán sau giả định mọi thay đổi tạo đơn đều nằm trong **một cơ sở dữ liệu giao dịch**, và dùng mức cô lập/phương thức khóa đã được thiết kế cho truy cập đồng thời:

```text
Xác thực, kiểm tra quyền và xác nhận dữ liệu đầu vào.
Tạo scope và request_hash ổn định.

BEGIN
  INSERT bản ghi IN_PROGRESS theo khóa duy nhất.
  Nếu đã tồn tại:
    đọc bản ghi đã commit;
    nếu hash khác: kết thúc không ghi thêm và trả lỗi xung đột;
    nếu COMPLETE: kết thúc không ghi thêm và trả kết quả đã lưu.

  Nếu lần này giành được khóa:
    kiểm tra các ràng buộc nghiệp vụ trong giao dịch;
    tạo đơn;
    ghi kết quả nghiệp vụ và đổi bản ghi thành COMPLETE;
COMMIT

Chỉ sau commit mới thông báo thành công ra ngoài.
```

Không bắt lỗi unique constraint rồi tiếp tục dùng một transaction đã bị đánh dấu lỗi. Có thể dùng cơ chế chèn khi không trùng, savepoint hoặc rollback và mở transaction thích hợp theo cơ sở dữ liệu/thư viện được chọn. Với PostgreSQL và mức `READ COMMITTED`, một cách triển khai là `INSERT ... ON CONFLICT DO NOTHING RETURNING ...`, rồi đọc bản ghi đã commit nếu không giành được khóa. Vẫn phải xử lý cạnh tranh, giới hạn chờ khóa và trường hợp lỗi giao dịch.

Trong mô hình **cùng một transaction** này, `IN_PROGRESS` mới chèn chưa được công bố riêng ra ngoài. Lần gọi đồng thời có thể chờ ràng buộc duy nhất hoặc hết thời gian chờ khóa. Không mô tả nó như một hàng `IN_PROGRESS` đã commit mà mọi client đều đọc được. Nếu bị timeout khi chờ, rollback transaction đó rồi mới trả lỗi/trạng thái theo hợp đồng; không tự giành xử lý lại mà bỏ qua khóa.

Điểm phục hồi cần hiểu:

- Tiến trình dừng trước commit: cơ sở dữ liệu rollback cả bản ghi idempotency và tác động tạo đơn của transaction.
- Commit thành công nhưng phản hồi mất: lần gọi sau đọc `COMPLETE`, nhận lại cùng `order_id` và không tạo đơn nữa.
- Hai request cùng khóa đến hai worker: ràng buộc duy nhất phân xử; mutex của một tiến trình không đủ.
- Cơ sở dữ liệu hủy giao dịch do tranh chấp/serialization: nếu được retry, chạy lại toàn bộ giao dịch với cùng khóa và trong ngân sách. Không cộng thêm một vòng retry không giới hạn dưới vòng retry mạng.

Nếu quyết định giữ lại một lỗi nghiệp vụ cuối cùng để phát lại, hãy quy định rõ lỗi nào được lưu và lưu nó mà không vô tình commit thay đổi nghiệp vụ dở dang. Không lưu mọi timeout/`503` thành kết quả vĩnh viễn, vì lần thực hiện chưa bắt đầu có thể vẫn hợp lệ sau khi phụ thuộc hồi phục.

### 6.2. Khi tác động nằm ngoài cơ sở dữ liệu

Mô hình trên không thể tự rollback việc đã gửi email, gọi dịch vụ bên ngoài hay ghi vào một cơ sở dữ liệu độc lập. Không giữ transaction cơ sở dữ liệu mở trong suốt một lời gọi mạng dài rồi kết luận rằng hai bên đã nguyên tử.

Với công việc nền, một lựa chọn là **transactional outbox**:

1. Ghi đơn, kết quả idempotency và sự kiện outbox trong cùng transaction.
2. Worker nền chuyển sự kiện sau commit; một sự kiện có ID ổn định.
3. Bên nhận lưu dấu sự kiện đã xử lý cùng tác động của mình, hoặc hỗ trợ khóa idempotency tương ứng.
4. Việc gửi/nhận có thể lặp. Cần theo dõi lỗi, xử lý lại có giới hạn và đối soát tác động chưa xác định.

Outbox không tự tạo bảo đảm “exactly once” trên mọi hệ thống. Nếu dịch vụ ngoài không hỗ trợ chống trùng và không thể tra cứu kết quả, trường hợp mất phản hồi có thể cần đối soát thay vì tự gửi lại tác động.

Một thiết kế khác là commit `IN_PROGRESS` trước rồi xử lý lâu ở ngoài transaction. Thiết kế này cần thêm quyền sở hữu, lease, cơ chế phục hồi và kiểm tra kết quả khi worker chết. Lease hết hạn không chứng minh tác động cũ chưa xảy ra. Không cho worker mới thực hiện lại chỉ dựa vào tuổi bản ghi; cần cơ chế chặn chủ cũ tiếp tục hoặc đối soát với nơi đã nhận tác động.

### 6.3. Thời hạn lưu và giới hạn tài nguyên

Công bố thời gian bảo vệ idempotency. Ví dụ, nếu giữ kết quả 24 giờ thì một client không được giả định cùng khóa sẽ được bảo vệ mãi mãi sau 24 giờ. Khoảng giữ phải bao phủ cửa sổ retry, hàng đợi và xử lý chậm mà sản phẩm cam kết.

Không dọn bản ghi đang xử lý chỉ vì vừa chạm `expires_at`. Không tái sử dụng cùng khóa cho ý định mới. Với bất biến quan trọng như “mỗi mã giao dịch nghiệp vụ chỉ tạo một đơn”, nên có thêm ràng buộc nghiệp vụ bền vững, thay vì chỉ dựa vào TTL của bảng idempotency.

Giới hạn độ dài khóa, kích thước phản hồi lưu, số khóa theo tài khoản và tốc độ tạo khóa mới. Chống lặp tác động không có nghĩa là cho phép một client làm đầy kho lưu trữ bằng vô hạn khóa khác nhau.

## 7. Ghép hợp đồng xuyên chuỗi Spring → Python

Một luồng xử lý nhất quán có thể đi như sau:

1. Khách tạo khóa `K`, gửi yêu cầu tạo một đơn giả đến Spring.
2. Spring xác thực, gán request ID cho lần nhận, kiểm tra khóa và tính ngân sách còn lại.
3. Spring chuyển cùng ý định sang gRPC, giữ `K`, danh tính đã xác minh và mã theo dõi theo hợp đồng nội bộ. Python không tin tenant/subject chỉ vì client tự đặt chúng trong metadata; danh tính nội bộ phải được xác thực.
4. Python giành khóa tại cơ sở dữ liệu, tạo đơn `DEMO-O-42`, lưu kết quả và commit.
5. Kết nối hỏng trước khi Spring nhận phản hồi. Spring coi kết quả là chưa biết, không đổi `K`.
6. Nếu còn ngân sách và chính sách cho phép, Spring gọi lại với `K` và cùng nội dung. Python trả lại `DEMO-O-42` từ bản ghi `COMPLETE`.
7. Spring trả thành công theo hợp đồng ban đầu. Nếu hợp đồng phát lại HTTP `201` cùng tài nguyên, giữ nhất quán điều đó; đừng phát sinh một ID mới hay tự đổi thành thông báo “đơn thứ hai đã tạo”.

Nếu hết ngân sách ở bước 5, Spring không được giả vờ đơn đã thất bại chắc chắn. Tùy hợp đồng, có thể trả lỗi timeout kèm cách tra cứu, hoặc chuyển sang mô hình chấp nhận xử lý bất đồng bộ. `202 Accepted` chỉ thích hợp khi hệ thống thực sự đã nhận và theo dõi công việc, có định danh/trạng thái để tra cứu; không dùng nó như một cách che mọi timeout chưa biết.

Trong mọi nhánh, client phải có hướng dẫn cụ thể: gửi lại cùng khóa trong cửa sổ bảo vệ, hoặc tra cứu trạng thái bằng tài nguyên được cấp quyền. Nếu khách tự thay khóa sau timeout, cơ chế phía Python không thể biết hai request là cùng ý định.

```mermaid
flowchart TD
    A["Khách gửi POST cùng khóa K"] --> B["Spring xác thực và tính ngân sách"]
    B --> C["Python nhận gRPC cùng K và fingerprint"]
    C --> D{"Bản ghi cùng scope và K đã có?"}
    D -->|Chưa có| E["Ghi đơn và kết quả trong một transaction"]
    D -->|Có, hash khác| X["Trả xung đột, không ghi thêm"]
    D -->|Có, hash giống| R["Đọc kết quả đã commit"]
    E --> F{"Phản hồi đến Spring?"}
    F -->|Có| Z["Trả cùng định danh đơn"]
    F -->|Mất| G{"An toàn, lỗi cho phép và còn ngân sách?"}
    G -->|Có| C
    G -->|Không| U["Giữ kết quả chưa biết và hướng dẫn tra cứu"]
    R --> Z
```

## 8. Sản phẩm mẫu: mất phản hồi nhưng chỉ tạo một đơn

**Đầu vào:** Tài khoản giả `tenant-demo/user-demo` mua một `DEMO-BOOK`, số lượng `1`, khóa `demo-order-001`. Lần gọi đầu commit rồi giả lập mất phản hồi. Bộ gọi cho phép tối đa ba attempt và deadline hai giây theo hàm `call_with_retry` ở mục 4.2. Lần gọi sau phải nhận lại cùng ID; dùng cùng khóa cho số lượng `2` phải bị từ chối.

Đây là chương trình fixture Python 3.10+ chỉ dùng thư viện chuẩn và SQLite `:memory:`, không mở HTTP/gRPC, không gửi thông báo và không tạo tệp dữ liệu. Hàm `spring_boundary` mô phỏng adapter Spring; `python_service` mô phỏng dịch vụ gRPC Python. Để chạy trọn ví dụ, đặt mã `DownstreamFailure`, `RetryBudgetExhausted` và `call_with_retry` ở mục 4.2 trước đoạn dưới trong cùng một tệp thử nghiệm. Đây là một sản phẩm lắp ghép đầy đủ từ các thành phần của bài, không cần dịch vụ thật.

```python
import hashlib
import json
import sqlite3
import time


class DomainError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


ERROR_MAP = {
    "ORDER_INPUT_INVALID": (400, "INVALID_ARGUMENT"),
    "IDEMPOTENCY_KEY_REUSED": (409, "ALREADY_EXISTS"),
}

db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
CREATE TABLE replay (
    scope TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    digest TEXT NOT NULL,
    order_id INTEGER REFERENCES orders(id),
    PRIMARY KEY (scope, idem_key)
);
""")


def python_service(verified_identity, key, payload):
    # Danh tính do adapter đã xác thực cung cấp, không lấy từ JSON khách gửi.
    valid_key = isinstance(key, str) and key.isascii() and 1 <= len(key) <= 128
    valid_payload = (
        isinstance(payload, dict)
        and set(payload) == {"product_id", "quantity"}
        and payload["product_id"] == "DEMO-BOOK"
        and type(payload["quantity"]) is int
        and payload["quantity"] > 0
    )
    if not valid_key or not valid_payload:
        raise DomainError("ORDER_INPUT_INVALID")

    tenant, subject = verified_identity
    scope = json.dumps([tenant, subject, "CreateOrder:v1"])
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    # Fixture một connection, gọi tuần tự; không chia sẻ connection qua thread.
    # BEGIN IMMEDIATE giành quyền ghi trước khi kiểm tra/chèn trong SQLite.
    db.execute("BEGIN IMMEDIATE")
    try:
        row = db.execute(
            "SELECT digest, order_id FROM replay WHERE scope=? AND idem_key=?",
            (scope, key),
        ).fetchone()
        if row is not None:
            if row[0] != digest:
                raise DomainError("IDEMPOTENCY_KEY_REUSED")
            order_id = row[1]
            assert order_id is not None
        else:
            db.execute(
                "INSERT INTO replay(scope, idem_key, digest) VALUES (?, ?, ?)",
                (scope, key, digest),
            )
            cursor = db.execute(
                "INSERT INTO orders(product_id, quantity) VALUES (?, ?)",
                (payload["product_id"], payload["quantity"]),
            )
            order_id = cursor.lastrowid
            db.execute(
                "UPDATE replay SET order_id=? WHERE scope=? AND idem_key=?",
                (order_id, scope, key),
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"order_id": order_id}


identity = ("tenant-demo", "user-demo")
payload = {"product_id": "DEMO-BOOK", "quantity": 1}
key = "demo-order-001"
calls = 0


def spring_boundary(remaining_s, forwarded_key):
    global calls
    assert remaining_s > 0  # Adapter thật phải áp timeout cho RPC.
    calls += 1
    result = python_service(identity, forwarded_key, payload)
    if calls == 1:
        # Điểm chèn lỗi cục bộ: commit rồi mới làm mất phản hồi.
        raise DownstreamFailure("UNAVAILABLE")
    return result


result = call_with_retry(
    spring_boundary,
    deadline=time.monotonic() + 2.0,
    inherently_safe=False,
    replay_guaranteed=True,
    idempotency_key=key,
)
assert result == {"order_id": 1}
assert calls == 2
assert db.execute("SELECT count(*) FROM orders").fetchone()[0] == 1
assert python_service(identity, key, dict(reversed(list(payload.items())))) == result

try:
    python_service(identity, key, {"product_id": "DEMO-BOOK", "quantity": 2})
except DomainError as exc:
    http_status, grpc_status = ERROR_MAP[exc.code]
    assert (http_status, grpc_status) == (409, "ALREADY_EXISTS")
    print(http_status, grpc_status, exc.code)
else:
    raise AssertionError("Phải từ chối cùng khóa với nội dung khác")

assert db.execute("SELECT count(*) FROM orders").fetchone()[0] == 1
print("attempts=", calls, "result=", result, "orders=1")
db.close()
```

**Đầu ra kỳ vọng:** Dòng đầu là `409 ALREADY_EXISTS IDEMPOTENCY_KEY_REUSED`; dòng sau biểu diễn `attempts=2`, `result={'order_id': 1}` và `orders=1` (khoảng trắng do `print` không mang ý nghĩa hợp đồng). Đây là kết quả cần kiểm chứng khi chạy fixture, không phải số đo hiệu năng hoặc bằng chứng đã kiểm thử triển khai Spring/PostgreSQL.

Ba quyết định thiết kế cần phân tích:

1. **Đặt điểm mất phản hồi sau commit:** Fixture tái hiện đúng tình huống kết quả chưa biết. Nếu chỉ ném lỗi trước khi gọi dịch vụ, ta chưa kiểm chứng nguy cơ lặp tác động sau commit.
2. **Gắn scope, khóa và digest trong transaction bảo vệ đơn:** Scope là biểu diễn có cấu trúc của danh tính và phiên bản thao tác; digest chuẩn hóa không đổi khi thứ tự trường JSON đổi. Khóa vẫn biểu diễn ý định, không phải chính digest.
3. **Tách bảng ánh xạ khỏi lỗi miền và giữ ngân sách từ bên gọi:** Xung đột có cùng mã miền qua hai biên; lỗi transport chỉ được retry có giới hạn với cùng khóa. Không dò thông điệp lỗi để đưa ra quyết định.

**Nhánh biên:** Cùng khóa nhưng số lượng `2` rollback và trả xung đột; số đơn vẫn bằng một. Khi đưa vào nhiều worker thật, thay kho `:memory:` bằng cơ sở dữ liệu dùng chung, giữ ràng buộc duy nhất và kiểm thử cạnh tranh như mục 6; không suy ra SQLite fixture này có độ bền qua restart, TTL hay quyền truy cập đầy đủ của hệ thống sản xuất. `BEGIN IMMEDIATE` là lựa chọn riêng của fixture SQLite, không phải câu lệnh để chép sang PostgreSQL. Không retry mọi lỗi `database is locked`; cần chính sách chờ khóa và ngân sách cụ thể.

## 9. Kiểm thử và dấu hiệu vận hành

Dùng một kho dữ liệu thử nghiệm cô lập, một loại sản phẩm giả `DEMO-BOOK` và số lượng `1`. Cấu hình chính sách ba lần gọi tối đa, deadline tổng hai giây, một kho idempotency dùng chung giữa các worker. Không dùng tài khoản, đơn hàng hay dịch vụ gửi thông báo thật.

Khi kiểm thử tích hợp, ngoài status phản hồi hãy đối chiếu số bản ghi nghiệp vụ thực sự, định danh kết quả phát lại, số attempt và thời gian toàn luồng. Kiểm tra cả cạnh tranh giữa nhiều tiến trình, restart, timeout chờ khóa, hết TTL và việc truyền nguyên khóa qua Spring. Kiểm thử lỗi chỉ dùng điểm chèn lỗi và dữ liệu giả trong môi trường được phép.

Theo dõi riêng các chỉ số: số lần gọi ban đầu, số retry, tỷ lệ phát lại kết quả, số xung đột fingerprint, thời gian chờ khóa, số lần hết ngân sách và số tác động nghiệp vụ đã commit. Không dùng khóa idempotency hay request ID làm nhãn metric vì số giá trị có thể tăng không giới hạn. Log có cấu trúc nên gắn attempt với trace/request, mã lỗi ổn định và dấu vết khóa đã rút gọn hoặc bảo vệ phù hợp, thay vì ghi payload nhạy cảm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy HTTP/2 `200` là báo RPC thành công | Bỏ qua `grpc-status`; lỗi nghiệp vụ bị che khuất | Adapter đọc status RPC qua thư viện gRPC và kiểm thử `200` vận chuyển kèm `INVALID_ARGUMENT` |
| Retry mọi `500` hoặc `DEADLINE_EXCEEDED` | Không phân biệt lỗi vĩnh viễn và kết quả ghi chưa biết; có thể lặp đơn | Dùng allowlist theo thao tác; yêu cầu bảo đảm chống trùng và còn ngân sách, hoặc chuyển sang tra cứu |
| Sinh khóa mới trong từng attempt | Mỗi lần gửi được coi là ý định mới; bảng idempotency không nhận ra bản sao | Tạo khóa trước vòng retry, giữ nguyên qua HTTP và metadata gRPC; kiểm tra hai attempt dùng cùng giá trị |
| Tra cứu bằng khóa toàn cục, không kiểm tra quyền | Khóa không phải danh tính; có thể phát lại đơn của tài khoản khác | Xác thực trước khi tra cứu; khóa duy nhất theo tenant, subject, operation và key; kiểm thử tách tenant |
| Dùng cache RAM hoặc `SELECT` rồi ghi ở transaction khác | Hai worker đều thấy chưa có; restart xóa dấu chống trùng | Dùng kho chung, unique constraint và transaction chứa cả tác động lẫn kết quả; xử lý tranh chấp đúng cơ sở dữ liệu |
| Reset deadline mỗi attempt hoặc bật retry ở cả SDK và Spring | Ngân sách kéo dài và số lần gọi nhân lên khi dịch vụ đang quá tải | Tạo một deadline tổng, truyền thời gian còn lại; chỉ rõ chủ sở hữu retry và kiểm tra cấu hình SDK/proxy |
| Coi outbox hoặc lease hết hạn là bằng chứng gửi ngoài chưa xảy ra | Commit nội bộ không nguyên tử với hệ thống ngoài; gửi lại có thể lặp tác động | Dùng ID sự kiện ổn định và chống trùng ở bên nhận; nếu không tra cứu được thì đối soát, không tự gửi lại |

## Bài thực hành

Các bài độc lập, khởi tạo lại dữ liệu giữa các bài. Chỉ dùng kho và điểm chèn lỗi cục bộ; bài thiết kế không yêu cầu tạo lưu lượng hay tác động ngoài hệ thống thử nghiệm.

1. **Phân loại lỗi và tính ngân sách.** Có hai ca độc lập: (a) Python trả `INVALID_ARGUMENT` vì thiếu `product_id`; (b) phụ thuộc trả giới hạn tạm thời, yêu cầu chờ ba giây nhưng Spring chỉ còn 500 ms. Với chính sách mục 4, lập bảng mã HTTP/gRPC, có retry hay không và hành động tiếp theo. Nêu riêng trường hợp Spring làm mất trường dù khách gửi đúng.
2. **Phát lại sau mất phản hồi.** Một đơn `DEMO-O-42` đã commit với khóa `K-B`, payload `DEMO-BOOK/1`; phản hồi đầu mất, Spring còn ngân sách. Viết chuỗi hai attempt cùng khóa và ba assertion về ID kết quả, số đơn và số request. Chỉ ra trạng thái trả về nếu ngân sách đã hết trước attempt thứ hai.
3. **Cạnh tranh và xung đột nội dung.** Trong kho chung có unique constraint của mục 6, cho hai worker cùng nhận `(tenant-demo, user-demo, CreateOrder:v1, K-C)` với số lượng `1`. Ở một ca mới, gửi số lượng `1` rồi `2` với `K-D`. Viết kết quả được phép ở từng ca, giới hạn số đơn và cách xử lý timeout chờ khóa; không gộp dữ liệu hai ca.
4. **Phục hồi trước commit.** Kho thử nghiệm ban đầu rỗng. Chèn điểm dừng sau khi tạo đơn nhưng trước commit, trong mô hình một transaction. Lập bảng trạng thái `orders` và bản ghi idempotency sau rollback được cơ sở dữ liệu xác nhận, rồi mô tả lần gọi tiếp với cùng khóa. Nêu bằng chứng cần thu thập, không chỉ dựa vào log ứng dụng.
5. **Thiết kế tác vụ ngoài cơ sở dữ liệu.** Đơn và outbox đã commit; worker gửi một thông báo giả qua stub, stub ghi nhận tác động rồi làm mất phản hồi. Stub không có API chống trùng hoặc tra cứu. Đề xuất trạng thái vận hành và quy trình đối soát, đồng thời nêu thay đổi hợp đồng tối thiểu để sau này có thể tự retry an toàn. Đầu ra là sơ đồ hoặc quy trình 4–6 bước, không gọi dịch vụ thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Phân loại:** (a) `400/INVALID_ARGUMENT`, không retry, sửa đầu vào vì lỗi không tự biến mất; nếu Spring dựng request sai thì ghi nhận lỗi adapter phía dịch vụ, không đổ `400` cho khách. (b) Theo hợp đồng giới hạn tốc độ tạm thời: `429/RESOURCE_EXHAUSTED`; không còn ngân sách để tuân thủ chờ ba giây. Dừng trong 500 ms hoặc chuyển sang luồng xử lý về sau đã thiết kế, không đợi ba giây hay rút xuống 100 ms để tiếp tục dồn tải.
2. **Phát lại:** Attempt 1 gửi `K-B`, tạo và commit `DEMO-O-42`, mất phản hồi; attempt 2 gửi `K-B` cùng fingerprint, đọc `COMPLETE`. Assertion: ID vẫn `DEMO-O-42`, số đơn bằng `1`, số request bằng `2`. Nếu đã hết ngân sách thì không có attempt 2; trả timeout theo hợp đồng kèm cách tra cứu hoặc retry cùng khóa trong cửa sổ bảo vệ, không tuyên bố chắc chắn chưa tạo đơn.
3. **Cạnh tranh:** Ca `K-C` tạo tối đa một đơn. Request còn lại chờ có giới hạn rồi nhận kết quả cũ, hoặc nhận trạng thái/lỗi tạm thời đúng hợp đồng. Khi timeout chờ khóa, rollback transaction của bên chờ, không bỏ qua unique constraint. Ca `K-D` tạo đúng một đơn từ request hợp lệ đầu; request số lượng `2` trả `IDEMPOTENCY_KEY_REUSED` ánh xạ `409/ALREADY_EXISTS`, không coi payload mới là phát lại.
4. **Phục hồi:** Sau rollback được xác nhận, cả `orders` lẫn idempotency đều không có bản ghi của transaction này, vì chúng cùng ranh giới commit. Lần gọi mới có thể giành khóa và tạo một đơn. Cần kiểm tra bằng connection mới tới cơ sở dữ liệu thử nghiệm, trạng thái transaction/kết nối và số bản ghi sau phục hồi. Log bị dừng trước dòng “commit thành công” không đủ chứng minh rollback; nếu trạng thái commit chưa rõ phải tra cứu theo khóa.
5. **Tác động ngoài:** (1) Giữ đơn/outbox đã commit; (2) ghi nhận trạng thái gửi là kết quả chưa biết; (3) ngừng tự gửi lại tác động đó; (4) đối chiếu với dấu nhận của stub hoặc quy trình đối soát đã được phê duyệt; (5) chỉ chốt đã gửi hoặc thử lại khi có bằng chứng phù hợp. Để tự retry an toàn, bên nhận cần nhận ID sự kiện/khóa ổn định và ghi chống trùng cùng tác động, hoặc cung cấp tra cứu có bảo đảm đủ để giải quyết kết quả chưa biết. Outbox riêng của bên gửi không thể lấp khoảng trống này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thao tác có thể idempotent dù hai lần gọi trả mã HTTP khác nhau?
2. Khác biệt giữa `FAILED_PRECONDITION` và `ABORTED` ảnh hưởng phạm vi retry thế nào?
3. Vì sao fingerprint payload không thay thế được khóa biểu diễn ý định?
4. Tại sao không truyền trực tiếp mốc `time.monotonic()` từ Spring sang Python?
5. Điều gì xảy ra với bảo đảm chống trùng khi bản ghi hết TTL nhưng client vẫn gửi lại khóa cũ?
6. Circuit breaker và `Retry-After` có thay thế giới hạn attempt, deadline và idempotency được không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Idempotency nói về tác động dự kiến lên trạng thái, không đòi phản hồi giống từng byte. Xóa lần đầu trả `204`, lần sau trả `404` vẫn có thể cùng trạng thái cuối là không còn tài nguyên.
2. `FAILED_PRECONDITION` thường đòi thay đổi trạng thái/đầu vào trước khi thử lại. `ABORTED` có thể cho phép chạy lại toàn bộ đơn vị giao dịch do tranh chấp; chỉ gửi lại câu lệnh cuối có thể bỏ qua dữ liệu đã thay đổi.
3. Hai ý định mua độc lập có thể có payload giống hệt nhưng phải tạo hai đơn. Khóa phân biệt ý định; fingerprint chỉ phát hiện cùng khóa bị tái sử dụng cho nội dung khác, nên không được dùng digest làm khóa thay thế.
4. Đồng hồ monotonic có mốc riêng trên mỗi máy/tiến trình. Truyền ngân sách còn lại hoặc cơ chế deadline của giao thức rồi tính tại phía nhận, có tính đến thời gian chuyển tiếp; số tuyệt đối ở máy này không có ý nghĩa ở máy khác.
5. Nếu bản ghi đã bị dọn, khóa cũ có thể bị coi là mới và tác động lặp. Client chỉ được dựa vào cửa sổ bảo vệ đã công bố; bất biến nghiệp vụ dài hạn cần ràng buộc bền vững hoặc đối soát, không chỉ TTL.
6. Không. Circuit breaker giảm tải khi phụ thuộc hỏng; `Retry-After` gợi ý khoảng chờ. Vẫn cần trần attempt và deadline để giới hạn chi phí, cùng idempotency để việc gửi lại không tạo thêm tác động.

</details>

## Checklist trước khi xuất bản

- [ ] Bảng hợp đồng phân biệt lỗi khách gửi sai với lỗi adapter Spring dựng request sai.
- [ ] Adapter HTTP đặt status thật và `application/problem+json`; adapter gRPC đọc `grpc-status`, không chỉ HTTP/2 status.
- [ ] Các mã lỗi miền có ánh xạ ổn định và nhánh fallback an toàn, không lộ stack trace/token/SQL.
- [ ] Retry có allowlist theo thao tác, trần attempt tính cả lần đầu và một deadline tổng không reset.
- [ ] Backoff có jitter; `Retry-After` hoặc `RetryInfo` vượt ngân sách dẫn tới dừng, không bị phớt lờ.
- [ ] Khóa không đổi qua mọi attempt và mọi biên; thao tác mới dùng khóa mới.
- [ ] Scope gắn với danh tính đã xác thực, quyền được kiểm tra trước khi phát lại và fingerprint bao phủ đủ trường nghiệp vụ.
- [ ] Kho dùng chung có unique constraint; đơn và kết quả idempotency commit/rollback cùng transaction.
- [ ] Fixture kiểm tra mất phản hồi sau commit, khác fingerprint, tranh chấp nhiều worker và timeout chờ khóa bằng số bản ghi thật.
- [ ] Cửa sổ TTL được công bố; cơ chế dọn không xóa bản ghi đang xử lý hoặc làm mất bất biến nghiệp vụ dài hạn.
- [ ] Tác động ngoài cơ sở dữ liệu có chống trùng ở bên nhận hoặc quy trình xử lý kết quả chưa biết; không tuyên bố exactly-once chỉ nhờ outbox.
- [ ] Log/metric đo số attempt và tác động commit nhưng không đưa khóa, request ID hay payload nhạy cảm thành nhãn không giới hạn.

## Tổng kết

Điều cần giữ xuyên suốt là: **status mô tả điều đã biết, retry tiêu ngân sách có giới hạn, còn idempotency bảo vệ tác động nghiệp vụ tại nơi tác động xảy ra**. Chỉ khi cả ba thống nhất giữa Spring, Python, cơ sở dữ liệu và tác vụ nền, một lần mất phản hồi mới không dễ biến thành hai lần thực hiện.

## Tài liệu tham khảo

1. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra ngữ nghĩa phương thức idempotent, các mã trạng thái HTTP và trường `Retry-After`; không suy diễn rằng mọi `POST` đều được retry.
2. [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): Tra cấu trúc `type`, `title`, `status`, trường mở rộng và cách biểu diễn lỗi qua `application/problem+json` mà không lộ chi tiết nội bộ.
3. [gRPC — Status Codes](https://grpc.io/docs/guides/status-codes/): Đối chiếu ý nghĩa `INVALID_ARGUMENT`, `FAILED_PRECONDITION`, `ABORTED`, `UNAVAILABLE` và các mã RPC khác trước khi chọn ánh xạ ứng dụng.
4. [gRPC — Retry](https://grpc.io/docs/guides/retry/): Tra cấu hình retry, giới hạn attempt, backoff và hành vi retry của thư viện để tránh chồng nhiều vòng thử lại.
5. [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/): Tra deadline, cancellation và truyền ngân sách giữa các lời gọi; hết deadline không có nghĩa tác động đã commit được hoàn tác.
6. [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): Tra `ON CONFLICT`, `DO NOTHING`, `RETURNING` và ràng buộc phân xử xung đột cho thuật toán giành khóa ở cơ sở dữ liệu dùng chung.
