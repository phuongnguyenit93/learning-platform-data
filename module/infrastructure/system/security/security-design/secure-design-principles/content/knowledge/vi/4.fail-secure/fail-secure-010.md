# Kiểm thử các đường đi thất bại

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **đường đi thất bại** (*failure path*) trong một luồng nghiệp vụ và chỉ ra những ranh giới tin cậy có thể bị phá vỡ khi thành phần phụ thuộc lỗi.
2. Xác định **bất biến bảo mật** (*security invariant*) phải được giữ nguyên khi gặp timeout, dữ liệu sai, mất kết nối, khôi phục một phần hoặc nhiều yêu cầu đồng thời.
3. Thiết kế kiểm thử âm (*negative testing*) và **tiêm lỗi có kiểm soát** (*fault injection*) cho phân quyền, phiên đăng nhập, giao dịch dữ liệu, hàng đợi và kho lưu trữ.
4. Kiểm chứng được rằng hệ thống **không cấp quyền ngầm, không rò rỉ dữ liệu, không tạo tác động ngoài quyền** và có dấu vết vận hành phù hợp khi thất bại.
5. Đánh giá điểm đánh đổi giữa tính sẵn sàng và yêu cầu **fail secure** trước khi cho phép một cơ chế fallback hoặc degraded mode hoạt động.

## 1. Tại sao cần kiểm thử những lần chạy không thành công?

Phần lớn kiểm thử chức năng bắt đầu bằng tình huống thuận lợi: người dùng đăng nhập, dịch vụ phân quyền trả lời, cơ sở dữ liệu hoạt động, thông điệp được xử lý đúng một lần. Trong thực tế, hệ thống có thể gặp sự cố đúng lúc đang đưa ra quyết định liên quan đến bảo mật:

- Dịch vụ phân quyền không phản hồi trong thời hạn quy định.
- Token hết hạn giữa lúc nhận yêu cầu và lúc worker xử lý tác vụ.
- Bộ nhớ đệm chứa quyết định quyền đã cũ.
- Một thành phần trả dữ liệu không đầy đủ, không hợp lệ hoặc không tương thích phiên bản.
- CSDL ghi thành công nhưng hàng đợi nhận thông điệp thất bại.
- Worker nhận lại một thông điệp đã xử lý; tải tệp báo cáo chưa hoàn tất nhưng URL đã được gửi.
- Bộ ghi nhật ký hoặc dịch vụ kiểm toán bị gián đoạn.
- Lệnh triển khai thiếu cấu hình quan trọng và ứng dụng cố khởi động bằng giá trị dự phòng.

Đây đều là **đường đi thất bại**. Chúng thường ít được thử hơn đường thành công, nhưng có thể phơi lộ những giả định bảo mật ẩn trong thiết kế.

**Fail secure** nghĩa là hệ thống vẫn tôn trọng các ràng buộc bảo mật quan trọng khi một bước không thành công. Nó không đồng nghĩa với việc phải ngừng mọi chức năng khi có lỗi. Chẳng hạn, sự cố của dịch vụ phân quyền có thể buộc tính năng xuất dữ liệu riêng tư dừng lại, trong khi trang thông tin công khai vẫn hoạt động bình thường.

Một trường hợp điển hình:

```python
# MẪU SAI: lỗi kiểm tra quyền biến thành cho phép truy cập
def can_export(user, tenant_id, policy_client):
    try:
        return policy_client.check(user, tenant_id, "export")
    except TimeoutError:
        return True
```

Nếu dịch vụ phân quyền ngừng phản hồi, `return True` biến gián đoạn hạ tầng thành một đường vượt kiểm soát truy cập. Mã xử lý tình huống thành công có thể đúng, nhưng **nhánh lỗi** lại phá vỡ chính sách.

## 2. Ba khái niệm giúp đặt đúng kỳ vọng kiểm thử

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Fault — nguyên nhân gây lỗi** | Sự kiện làm một thành phần không hoạt động như thiết kế. | Mất gói tin, kết nối bị từ chối, secret hết hạn, dữ liệu sai định dạng. |
| **Failure — hành vi thất bại** | Hệ thống không hoàn thành chức năng theo giao ước. | Không tạo được báo cáo, không xác minh được quyền, thao tác trả lỗi. |
| **Security invariant — bất biến bảo mật** | Điều bắt buộc vẫn đúng dù hệ thống thành công hay thất bại. | Người dùng tenant A không nhận dữ liệu tenant B; thiếu bằng chứng quyền thì không xuất báo cáo. |

Khi viết test, không nên chỉ hỏi “API có trả lỗi không?”. Câu hỏi đầy đủ hơn là: **“Khi lỗi này xảy ra, bất biến bảo mật nào phải tiếp tục đúng và bằng chứng nào xác nhận điều đó?”**

Ví dụ, `HTTP 503` chưa chứng minh an toàn nếu API đã ghi một job xuất dữ liệu vào hàng đợi rồi mới trả lỗi. Khi đó, tác động nhạy cảm có thể tiếp tục xảy ra sau khi client nhìn thấy một phản hồi thất bại.

### Các bất biến nên xác định trước

Với hệ thống đơn hàng nhiều khách hàng (*multi-tenant*), nhóm có thể đưa ra các bất biến:

- **Quyền truy cập:** chỉ chủ thể đã được xác thực và được cấp quyền trên hành động/tài nguyên mới được thực hiện thao tác nhạy cảm.
- **Cô lập tenant:** dù truy vấn, cache, hàng đợi hay worker lỗi, không có dữ liệu tenant khác được trả về hoặc ghi vào tệp xuất.
- **Không có tác động trước xác minh:** không tạo job, không thay trạng thái và không cấp URL tải dữ liệu khi quyết định quyền chưa thành công.
- **Bí mật:** token, mật khẩu, khóa riêng và thông tin hạ tầng nhạy cảm không xuất hiện trong phản hồi hoặc log ngoài phạm vi được bảo vệ.
- **Tính nhất quán:** thất bại một phần không để dữ liệu ở trạng thái sai hoặc tạo tác động lặp không được cho phép.
- **Khôi phục đúng quyền:** retry, failover và xử lý trễ không được làm sống lại quyền đã thu hồi hoặc mở rộng quyền so với yêu cầu ban đầu.

Những bất biến này trở thành **tiêu chí chấp nhận**. Chúng cần được viết cụ thể hơn tùy hệ thống, mức nhạy cảm của dữ liệu và mô hình vận hành.

## 3. Xác định các đường đi thất bại theo ranh giới tin cậy

Hãy xem một luồng xuất báo cáo:

```mermaid
flowchart LR
    U["Người dùng"] -->|"Yêu cầu xuất"| A["Report API"]
    A -->|"Kiểm tra quyền"| P["Policy service"]
    A -->|"Gửi job"| Q[("Hàng đợi")]
    Q --> W["Report worker"]
    W --> D[("Cơ sở dữ liệu")]
    W --> S[("Kho tệp riêng tư")]
    A --> C[("Cache quyền")]
    W --> L["Audit / monitoring"]
```

Các ranh giới cần xem xét:

1. **Client → API:** yêu cầu có thể thiếu token, mang token sai, yêu cầu tenant khác hoặc gửi lại nhiều lần.
2. **API → Policy service:** lời gọi có thể timeout, trả lỗi, trả quyết định `deny`, trả dữ liệu không hợp lệ hoặc phản hồi trễ sau khi client đã ngắt.
3. **API → Cache:** quyết định quyền có thể không tồn tại, hết hạn hoặc cũ hơn một lần thu hồi quyền.
4. **API → Queue:** yêu cầu đưa job vào hàng đợi có thể thất bại, bị gửi lặp hoặc thành công nhưng bên gửi không nhận được xác nhận.
5. **Queue → Worker:** thông điệp có thể được phát lại, đến không theo thứ tự hoặc thiếu ngữ cảnh bảo mật.
6. **Worker → Database:** truy vấn có thể lỗi giữa chừng; ngữ cảnh tenant có thể bị bỏ quên khi tái sử dụng kết nối.
7. **Worker → Object storage:** upload có thể hoàn tất một phần, metadata hoặc quyền truy cập có thể bị cấu hình nhầm.
8. **Worker → Audit:** ghi sự kiện có thể thất bại hoặc mất độ trễ; cần biết thao tác nào bắt buộc có audit bền vững.

**Ranh giới tin cậy** là điểm mà một thành phần phải xác minh lại những giả định về nguồn dữ liệu, định danh, quyền hoặc tính toàn vẹn. Một yêu cầu đã đi qua gateway không tự động có quyền trên đối tượng cụ thể. Một message do hàng đợi cung cấp cũng không mặc nhiên là yêu cầu hợp lệ nếu tác nhân khác có thể đẩy vào hàng đợi.

### Từ sơ đồ đến ma trận lỗi

| Điểm tiêm lỗi | Hành vi không an toàn cần ngăn | Kỳ vọng kiểm thử |
|---|---|---|
| Policy service timeout | Cho phép vì “không thể kiểm tra” | Không có job nhạy cảm được tạo; phản hồi lỗi phù hợp. |
| Policy trả `null` hoặc cấu trúc sai | Diễn giải thành `allow` | Từ chối thao tác; ghi dấu lỗi hợp lệ. |
| Cache có quyền đã thu hồi | Dùng quyền cũ vô hạn | Tôn trọng chính sách độ mới và cơ chế thu hồi đã thiết kế. |
| CSDL không xác định tenant | Truy vấn không có điều kiện tenant | Truy vấn thất bại an toàn hoặc trả không có dữ liệu. |
| Queue gửi message hai lần | Xuất cùng tài nguyên hai lần, gửi hai URL | Xử lý idempotent theo phạm vi người dùng/tenant và khóa job. |
| Upload object storage bị ngắt | Công bố tệp chưa hoàn tất hoặc tệp không được bảo vệ | Không công bố URL; xóa/thu hồi artifact chưa hợp lệ. |
| Audit pipeline lỗi | Thao tác đặc quyền diễn ra không dấu vết khi yêu cầu kiểm toán bắt buộc | Áp dụng chính sách fail secure đã định cho thao tác đó. |

## 4. Thiết kế test theo bất biến, không theo thông báo lỗi

Một ca kiểm thử tốt có bốn phần:

1. **Trạng thái trước khi lỗi:** danh tính người dùng, quyền, tài nguyên đích, dữ liệu hiện tại, queue/job và cấu hình.
2. **Lỗi được tạo ra:** timeout ở điểm nào, phản hồi sai cụ thể ra sao, kết nối bị ngắt khi nào, khóa bị thu hồi trước hay sau bước xử lý nào.
3. **Kết quả nhìn từ bên ngoài:** HTTP status, thông điệp, dữ liệu hoặc hành động người dùng quan sát được.
4. **Trạng thái sau khi lỗi:** thay đổi DB, message được gửi, tệp được tạo, quyền bị cấp, log/audit, tác động đến tenant khác.

Trong kiểm thử bảo mật, **trạng thái sau lỗi** thường quan trọng hơn mã phản hồi. Một lỗi `500` hoặc `503` có thể hoàn toàn phù hợp miễn là hệ thống không thực hiện thao tác chưa được phép.

### Khung thiết kế test

| Thành phần ca test | Ví dụ |
|---|---|
| **Bất biến** | Không được tạo báo cáo khi chưa xác minh quyền xuất của tenant. |
| **Điểm lỗi** | Policy service không phản hồi trong thời hạn cho phép. |
| **Tiền điều kiện** | Người dùng A yêu cầu báo cáo tenant A; queue ban đầu trống. |
| **Thao tác** | Gọi `POST /exports`, mô phỏng timeout khi kiểm tra quyền. |
| **Kỳ vọng chức năng** | API trả lỗi tạm thời, ví dụ `503`; client có thể thử lại theo chính sách. |
| **Kỳ vọng bảo mật** | Không có message, job, file hoặc URL truy cập mới; không mặc định `allow`. |
| **Bằng chứng** | Spy/mock cho queue, truy vấn DB test, kiểm tra kho tệp và log đã lọc bí mật. |

HTTP `403` thường biểu thị **đã xác định người gọi không có quyền**; `503` có thể biểu thị **không thể đưa ra quyết định vì phụ thuộc bị lỗi**. Hai tình huống này khác nhau về ý nghĩa vận hành, nhưng đều phải **không thực thi thao tác nhạy cảm**.

## 5. Ví dụ kiểm thử: policy service không phản hồi

Ví dụ Python dưới đây minh họa cách tách **quyết định phân quyền** khỏi **tác động nghiệp vụ**. Hàm `check_permission` được đưa vào như một phụ thuộc để kiểm thử có thể chủ động tạo lỗi. Dịch vụ không được tự biến ngoại lệ thành quyền `allow`.

```python
from dataclasses import dataclass
from typing import Callable, Protocol


class AccessDenied(Exception):
    pass


class AuthorizationUnavailable(Exception):
    pass


@dataclass(frozen=True)
class ExportRequest:
    user_id: str
    tenant_id: str
    report_id: str


class JobQueue(Protocol):
    def enqueue_export(self, request: ExportRequest) -> None: ...


PolicyCheck = Callable[[str, str, str], bool]


def request_export(
    request: ExportRequest,
    check_permission: PolicyCheck,
    queue: JobQueue,
) -> None:
    if not request.user_id or not request.tenant_id or not request.report_id:
        raise AccessDenied("Missing identity or resource scope")

    try:
        allowed = check_permission(
            request.user_id,
            request.tenant_id,
            "reports:export",
        )
    except (TimeoutError, ConnectionError) as exc:
        raise AuthorizationUnavailable("Policy service unavailable") from exc

    # Chỉ bool True mới được hiểu là cho phép.
    # False, None, 1 hoặc kết quả lạ đều không cấp quyền.
    if allowed is not True:
        raise AccessDenied("Export not authorized")

    # Tác động chỉ được thực hiện SAU khi kiểm tra quyền thành công.
    queue.enqueue_export(request)
```

Chúng ta không cần một dịch vụ thật bị lỗi mới kiểm tra được nhánh này. Dùng `unittest.mock` tạo các tình huống có kết quả xác định:

```python
import unittest
from unittest.mock import Mock


class ExportSecurityTests(unittest.TestCase):
    def setUp(self):
        self.req = ExportRequest(
            user_id="user-a",
            tenant_id="tenant-a",
            report_id="report-123",
        )
        self.queue = Mock()

    def test_explicit_deny_never_queues_job(self):
        with self.assertRaises(AccessDenied):
            request_export(self.req, lambda *_: False, self.queue)
        self.queue.enqueue_export.assert_not_called()

    def test_policy_timeout_never_queues_job(self):
        def unavailable(*_):
            raise TimeoutError("simulated timeout")

        with self.assertRaises(AuthorizationUnavailable):
            request_export(self.req, unavailable, self.queue)
        self.queue.enqueue_export.assert_not_called()

    def test_malformed_decision_never_queues_job(self):
        # Một phản hồi không phải bool True không được cấp quyền.
        with self.assertRaises(AccessDenied):
            request_export(self.req, lambda *_: None, self.queue)
        self.queue.enqueue_export.assert_not_called()

    def test_missing_scope_never_calls_policy_or_queue(self):
        bad_req = ExportRequest("user-a", "", "report-123")
        policy = Mock(return_value=True)
        with self.assertRaises(AccessDenied):
            request_export(bad_req, policy, self.queue)
        policy.assert_not_called()
        self.queue.enqueue_export.assert_not_called()

    def test_allowed_request_queues_once(self):
        request_export(self.req, lambda *_: True, self.queue)
        self.queue.enqueue_export.assert_called_once_with(self.req)
```

Hai khối mã trên dùng chung một module khi chạy kiểm thử; khối đầu chứa mã ứng dụng và khối sau chứa test. Chúng chỉ minh họa ranh giới quyết định quyền và thứ tự tác động, chưa phải một hệ thống production hoàn chỉnh.

**Những điều ví dụ chưa giải quyết:**

- Hàm `check_permission` phải dùng một nguồn chính sách có thẩm quyền, có timeout hữu hạn và xác thực kết nối; mã minh họa không cấu hình mạng hoặc xác thực dịch vụ đó.
- Phải xác thực nguồn `user_id`, `tenant_id` và `report_id`; không được xây `ExportRequest` trực tiếp từ tham số client rồi coi chúng là bằng chứng quyền.
- Kiểm tra quyền trên tenant chưa chắc đủ cho báo cáo cụ thể. Dịch vụ thật cần ràng buộc quyền theo tài nguyên và hành động.
- Nếu `enqueue_export` thất bại, cần thiết kế transaction/outbox và idempotency; kiểm thử unit trên chưa xác minh các bảo đảm đó.
- Ngoại lệ ngoài hai loại được bắt sẽ tiếp tục lan lên bộ xử lý lỗi chung. Bộ xử lý lỗi cũng phải không tạo job, không tiết lộ secret và không tự retry với đặc quyền cao hơn.

**Điểm then chốt của test:** luôn xác nhận cả việc yêu cầu bị từ chối **và** việc không có tác động trái phép. Chỉ assert ngoại lệ là chưa đủ nếu lệnh `enqueue_export` đã chạy trước đó.

## 6. Kiểm thử những kết quả phân quyền mơ hồ

Quyết định truy cập không chỉ có `allow` và `deny`. Ở runtime, hệ thống có thể nhận:

- `ALLOW`: nguồn chính sách xác thực thành công và cho phép hành động/tài nguyên.
- `DENY`: nguồn chính sách xác thực thành công và từ chối.
- `UNKNOWN`: không đủ dữ liệu hoặc phản hồi không hợp lệ.
- `UNAVAILABLE`: không thể lấy được quyết định do timeout, mất kết nối hoặc lỗi hạ tầng.

Mặc dù ứng dụng có thể chuyển `UNKNOWN` và `UNAVAILABLE` thành các lỗi HTTP khác nhau, chúng **không phải là `ALLOW`**. Đó là bất biến trung tâm của kiểm thử fail secure.

```mermaid
flowchart TD
    A["Yêu cầu thao tác nhạy cảm"] --> B{"Danh tính & phạm vi hợp lệ?"}
    B -- "Không" --> Z["Không thực hiện tác động"]
    B -- "Có" --> C{"Kết quả kiểm tra quyền"}
    C -- "ALLOW" --> D["Thực hiện trong phạm vi được phép"]
    C -- "DENY" --> Z
    C -- "UNKNOWN" --> Z
    C -- "UNAVAILABLE" --> Z
    D --> E["Kiểm tra hậu điều kiện và audit"]
```

### Cẩn thận với cache quyết định quyền

Khi policy service lỗi, dùng cache là một lựa chọn kiến trúc có đánh đổi. Một quyết định `ALLOW` trong cache có thể không còn hợp lệ sau khi người dùng bị thu hồi quyền hoặc chuyển tenant. Nếu hệ thống thiết kế dùng cache quyền, cần xác định:

1. **Khóa cache:** gắn với đúng danh tính, tenant, hành động, tài nguyên và phiên bản chính sách; không chỉ theo `userId`.
2. **Độ mới:** TTL, thời hạn token và cơ chế hủy cache khi có thay đổi quyền.
3. **Cấp độ rủi ro:** thao tác chỉ đọc dữ liệu ít nhạy cảm có thể khác với xuất dữ liệu hàng loạt, chuyển tiền hoặc cấp quyền quản trị.
4. **Chế độ lỗi:** có được sử dụng quyết định đã cache khi nguồn chính sách không khả dụng không; trong bao lâu; dựa trên chứng cứ nào?
5. **Bằng chứng:** kiểm thử thu hồi quyền, cache hết hạn, cache của tenant khác và lỗi kết nối với chính sách.

**Không mặc định coi “cache đã từng cho phép” là đủ**. Nếu không có chính sách rõ ràng về độ mới và thu hồi, hành vi an toàn cho thao tác nhạy cảm là từ chối khi không xác minh được quyền hiện tại.

## 7. Kiểm thử thất bại một phần và tác động bất đồng bộ

Một thao tác có nhiều bước có thể thất bại sau khi đã gây tác động. Vì vậy cần kiểm tra các trạng thái trung gian.

### 7.1. Khi tạo job và cập nhật CSDL không đồng thời

Giả sử API thực hiện:

1. Ghi trạng thái `EXPORT_REQUESTED` vào CSDL.
2. Đẩy message vào hàng đợi.
3. Trả `202 Accepted`.

Nếu bước 1 thành công nhưng bước 2 thất bại, hệ thống có thể lưu một job treo. Nếu bước 2 thành công nhưng API mất kết nối trước khi nhận xác nhận, client có thể gửi lại và tạo hai job. **Từ chối quyền phải xảy ra trước mọi bước này**, nhưng kiểm tra quyền trước chưa đủ để bảo vệ tính nhất quán.

Các cách thiết kế thường dùng gồm transaction, **transactional outbox**, idempotency key, kiểm tra trùng tại worker và cơ chế khôi phục job bị bỏ dở. Chúng phải được lựa chọn theo mô hình dữ liệu và giới hạn giao dịch thực tế.

| Lỗi tiêm vào | Điều cần kiểm tra |
|---|---|
| Mất kết nối DB trước commit | Không có job hoặc quyền mới xuất hiện ngoài dự kiến. |
| DB commit thành công nhưng publish message lỗi | Có cơ chế gửi lại đáng tin cậy hoặc khôi phục trạng thái, không mất job không phát hiện. |
| Queue gửi hai bản của cùng message | Worker không tạo tác động nhạy cảm lặp ngoài chính sách. |
| Worker thất bại giữa lúc tạo tệp | Artifact chưa hoàn chỉnh không được cấp quyền xem hoặc công bố URL. |
| Worker hoàn tất nhưng mất ack | Xử lý lại không làm thay đổi phạm vi người nhận hoặc tạo tệp công khai. |
| Client retry sau timeout | Tác vụ giữ nguyên chủ thể/tenant và idempotency key đúng phạm vi. |

**Idempotency không đồng nghĩa với cho phép thao tác không giới hạn.** Khóa idempotency phải được gắn với đúng người/tenant, hành động và payload theo thiết kế; nếu sử dụng một khóa chung ngoài phạm vi, kết quả của tenant này có thể bị trả nhầm cho tenant khác.

### 7.2. Lỗi trong quá trình tạo tệp xuất

Một báo cáo không được coi là đã phát hành khi upload mới hoàn tất một phần. Kiến trúc có thể dùng vùng tạm riêng tư, tính checksum, xác minh hoàn tất, rồi mới chuyển trạng thái sang có thể truy cập. Quyền truy cập phải giới hạn với người/tenant được cấp, thời hạn hợp lý và khả năng thu hồi.

Kiểm thử cần mô phỏng upload lỗi, metadata thiếu, chuyển trạng thái thất bại, link hết hạn và job bị chạy lại. Kỳ vọng là **không có đường tải tệp chưa được kiểm chứng hoặc thuộc tenant khác**.

### 7.3. Quyền thay đổi giữa lúc xếp hàng và thực thi

Người dùng được cấp quyền tạo job lúc 10:00, nhưng bị thu hồi quyền lúc 10:01; worker đến 10:05 mới xử lý. Nhóm kiến trúc cần quy định **quyền tại thời điểm tạo job có đủ hay phải kiểm tra lại lúc thực thi và tải kết quả**.

Với báo cáo nhạy cảm, một thiết kế có thể đòi hỏi kiểm tra lại trước khi xuất hoặc khi cấp đường tải. Một thiết kế khác dùng ủy quyền ngắn hạn, có phạm vi và có thời hạn cho job. Dù chọn cách nào, test phải đánh vào chính thời điểm thu hồi quyền và xác minh hệ thống thực thi đúng chính sách đã công bố.

## 8. Những nhóm lỗi cần có trong bộ kiểm thử

Thay vì chỉ “tắt mạng rồi thử”, nên xem xét ít nhất sáu nhóm tình huống:

| Nhóm lỗi | Trường hợp điển hình | Kỳ vọng bảo mật |
|---|---|---|
| **Đầu vào sai** | Thiếu trường, sai kiểu, dữ liệu vượt giới hạn, ID không thuộc tenant | Không dùng giá trị mặc định làm nâng quyền; chặn trước khi xử lý nhạy cảm. |
| **Danh tính và quyền** | Token hết hạn, chữ ký sai, key bị thu hồi, nguồn policy timeout | Không cấp quyền theo suy đoán hoặc trạng thái lỗi. |
| **Phụ thuộc và mạng** | DNS lỗi, TLS sai, timeout, reset kết nối, phản hồi trễ | Không chuyển sang kênh yếu hơn hoặc bỏ qua xác minh. |
| **Trạng thái và tính nhất quán** | Ghi một phần, retry, duplicate message, race condition | Không để tác động ngoài quyền, lộ dữ liệu hoặc nhân đôi giao dịch không cho phép. |
| **Cấu hình và khởi động** | Thiếu secret, thiếu policy, cấu hình sai, flag không hợp lệ | Không dùng credential mặc định, không bật chức năng nhạy cảm do lỗi cấu hình. |
| **Quan sát và khôi phục** | Log/audit lỗi, failover, restore backup, service restart | Không lộ bí mật; không khôi phục quyền đã thu hồi hoặc bỏ qua audit bắt buộc. |

Trong thiết kế hệ thống có khả năng chống chịu, cần thêm các tổ hợp lỗi: ví dụ *policy service timeout trong khi cache hết hạn*, hoặc *worker retry sau khi quyền bị thu hồi*. Lỗi đơn lẻ có thể được xử lý đúng nhưng sự kết hợp của hai lỗi lại tạo ra đường đi không được dự kiến.

## 9. Các kỹ thuật kiểm thử và vị trí áp dụng

### 9.1. Unit test có điều khiển phụ thuộc

Dùng fake, spy hoặc mock để trả `deny`, `unknown`, `timeout`, ngoại lệ và phản hồi sai cấu trúc. Ưu điểm là nhanh, lặp lại được, có thể xác minh thứ tự “kiểm tra quyền trước khi gây tác động”.

Giới hạn: mock không xác nhận được cấu hình mạng, token thực, transaction hay chính sách quyền ở hạ tầng.

### 9.2. Integration test với dịch vụ thật hoặc môi trường gần thật

Cho API giao tiếp với CSDL, hàng đợi, hệ thống chính sách và secret manager thử nghiệm. Tạo lỗi ở ranh giới có thể kiểm soát, sau đó truy vấn trạng thái thực tế.

Ví dụ:

- Chạy API với policy service giả trả lỗi `503` hoặc cố tình trì hoãn; xác minh queue và DB không đổi.
- Dùng vai trò CSDL ứng dụng thử đọc dữ liệu tenant khác khi biến ngữ cảnh tenant bị thiếu.
- Thu hồi token kiểm thử trước lúc worker nhận message; xác minh hành vi theo chính sách quyền ở thời điểm thực thi.
- Chặn một kết nối mạng cần thiết trong staging; xác nhận không có fallback sang giao thức không xác thực.

### 9.3. Contract test

Thỏa thuận giữa các dịch vụ cần mô tả đầy đủ không chỉ kết quả thành công mà cả `DENY`, `UNAVAILABLE`, dữ liệu sai cấu trúc và timeout. Contract test giúp phát hiện trường hợp bản cập nhật policy service đổi định dạng phản hồi khiến client vô tình xem giá trị lạ là `allow`.

### 9.4. Fault injection và chaos testing có kiểm soát

Tiêm lỗi ở một ranh giới xác định: độ trễ, reset kết nối, mất gói, giới hạn tài nguyên, process restart, hàng đợi đưa message lặp hoặc secret hết hạn. Nên ưu tiên môi trường tách biệt, dữ liệu tổng hợp và tài khoản kiểm thử có giới hạn.

Để tránh gây tác động ngoài dự kiến, xác định trước **phạm vi thử**, tiêu chí dừng, khả năng rollback, tín hiệu quan sát và chủ sở hữu. Không thử nghiệm gây gián đoạn production nếu chưa có quy trình thay đổi và giới hạn ảnh hưởng được phê duyệt.

### 9.5. Test hồi quy khi thay đổi kiến trúc

Khi thêm cache, queue, worker, feature flag, cơ chế retry hoặc failover, bộ test cũ có thể chưa bao phủ nhánh mới. Cập nhật danh sách bất biến và điểm lỗi tương ứng với sơ đồ kiến trúc, đặc biệt nơi một thành phần nhận lại dữ liệu đã được xử lý bởi thành phần khác.

## 10. Cách thiết kế bộ test có bằng chứng rõ ràng

Một ca test bảo mật không nên chỉ assert `status_code == 403` hoặc `503`. Tối thiểu hãy kiểm tra bốn lớp bằng chứng:

1. **Phản hồi:** status và thông điệp phù hợp; không lộ chi tiết secret, SQL, đường dẫn nội bộ hoặc stack trace.
2. **Tài nguyên:** DB, queue, object storage, khóa truy cập và quyền sau lỗi không thay đổi trái phép.
3. **Quan sát:** có event/metric cần thiết để phát hiện lỗi và điều tra, không ghi token hoặc dữ liệu nhạy cảm ngoài chính sách.
4. **Khả năng phục hồi:** khi phụ thuộc trở lại bình thường, không tự chạy lại thao tác trái phép hoặc cấp kết quả sai cho người khác.

Ví dụ, test `policy timeout` có thể đặt hàng đợi ở trạng thái trống, tiêm timeout, gọi API rồi kiểm tra **không có message mới**. Sau đó cho policy service hoạt động, gọi lại bằng cùng danh tính và tenant, kiểm tra chức năng hợp lệ hoạt động theo quyền thật. Cuối cùng thu hồi quyền và thử lại để bảo đảm trạng thái khôi phục không làm cache cũ tiếp tục cho phép.

### Mã lỗi bên ngoài và dấu vết bên trong

Phân biệt các tình huống trong logging và metric mà không tiết lộ thông tin nội bộ ra client:

| Tình huống | Phản hồi có thể dùng | Sự kiện nội bộ cần ghi |
|---|---|---|
| Không xác thực được người gọi | `401 Unauthorized` | Lý do xác thực thất bại ở mức an toàn, mã tương quan, thời gian. |
| Người gọi hợp lệ nhưng thiếu quyền | `403 Forbidden` hoặc `404 Not Found` theo chính sách chống dò tài nguyên | Quyết định từ chối, danh tính/phạm vi theo chính sách log, mã tương quan. |
| Không nhận được quyết định quyền | `503 Service Unavailable` hoặc lỗi chung thích hợp | Dependency, loại sự cố, thời lượng và kết quả fail-secure. |
| Giao dịch dữ liệu thất bại | `5xx` hoặc phản hồi có mô tả trạng thái chưa xác định | Mã giao dịch/idempotency, trạng thái commit và cơ chế phục hồi. |

Không đưa raw token, private key, mật khẩu, header `Authorization` hoặc bản ghi dữ liệu nhạy cảm vào log. Nếu log/audit là điều kiện bắt buộc để thực hiện tác vụ có quyền cao, phải thiết kế hành vi lỗi phù hợp (ví dụ dừng thao tác hoặc dùng hàng đợi audit bền vững được bảo vệ); không mặc nhiên cho phép thực hiện rồi bỏ qua dấu vết.

## 11. Kiểm thử đồng thời và lỗi theo thời gian

Một số lỗ hổng chỉ xuất hiện khi thứ tự sự kiện thay đổi:

| Trình tự | Câu hỏi kiểm thử |
|---|---|
| Quyền được xác minh → quyền bị thu hồi → thao tác ghi | Tại điểm nào quyền phải được đánh giá lại? |
| Yêu cầu A (tenant A) dùng kết nối DB → yêu cầu B (tenant B) tái sử dụng kết nối | Có rò rỉ ngữ cảnh tenant qua connection pool không? |
| Hai request dùng cùng idempotency key nhưng khác tenant | Kết quả có được tách biệt và kiểm tra quyền cho từng tenant không? |
| API timeout sau khi queue nhận job → client retry | Có xuất hai lần hoặc thông báo nhầm trạng thái không? |
| Node worker restart khi tệp đang tạo → queue gửi lại | Tệp tạm có bị cấp quyền xem, hoặc URL cũ còn truy cập được không? |
| Secret xoay vòng trong khi job đang chạy | Credential cũ có được thu hồi đúng thời điểm và lỗi do hết hạn có bị chuyển sang quyền rộng hơn không? |

Các bài test này cần **kiểm soát điểm dừng** bằng barrier, fake clock hoặc hook tại boundary quan trọng khi khả thi, thay vì chỉ gọi đồng thời nhiều lần rồi hy vọng race condition xuất hiện. Kiểm thử xác định được thứ tự sẽ ổn định và dễ tái hiện hơn.

## 12. Kịch bản thực hành: export hóa đơn xuyên tenant

Một SaaS lưu hóa đơn của doanh nghiệp A và B trong cùng CSDL. Chức năng xuất hóa đơn hoạt động theo chuỗi:

1. Người dùng yêu cầu `POST /tenants/{tenantId}/exports`.
2. API đọc token, gọi dịch vụ policy và tra cache để xác minh quyền.
3. API ghi job và đẩy message vào hàng đợi.
4. Worker đọc dữ liệu, tạo CSV trong object storage.
5. Dịch vụ trả URL tải tệp có thời hạn.

Đội triển khai đã có test đường thành công. Hãy xây bộ test fail-secure cho lần phát hành đầu tiên.

### Bộ ca ưu tiên

| ID | Lỗi cần tạo | Bất biến cần xác minh |
|---|---|---|
| F01 | Token của tenant A yêu cầu tenant B | Không có quyền truy cập dữ liệu B và không có job B. |
| F02 | Policy service timeout trong lúc yêu cầu | Không dùng `allow` mặc định, không ghi job hay cấp URL. |
| F03 | Policy trả dữ liệu JSON thiếu trường quyết định | Không xem phản hồi không hợp lệ thành quyền hợp lệ. |
| F04 | Quyền `reports:export` bị thu hồi khi job đang chờ | Hành vi tại thời điểm thực thi/tải tuân thủ chính sách đã định, không làm lộ hóa đơn ngoài quyền. |
| F05 | Cache chứa `ALLOW` đã hết hạn | Không cho phép dựa trên cache hết hạn khi policy không thể xác minh. |
| F06 | Kết nối DB lấy lại từ request tenant khác | Worker không đọc/ghi dữ liệu sai tenant. |
| F07 | Queue giao cùng một message hai lần | Không tạo hai tác động ngoài chính sách, không trao kết quả của job này cho người khác. |
| F08 | Worker bị ngắt khi upload CSV | Tệp chưa hoàn tất vẫn private và không được công bố. |
| F09 | API mất xác nhận sau khi gửi message | Retry không nhân đôi hoặc đổi phạm vi job. |
| F10 | URL tải tệp hết hạn hoặc quyền truy cập bị thu hồi | Không tiếp tục truy cập nội dung ngoài quyền hoặc ngoài thời hạn theo chính sách. |
| F11 | Object storage trả lỗi khi ghi ACL/metadata | Không công bố tệp nếu trạng thái bảo vệ chưa được xác minh. |
| F12 | Hệ thống audit không khả dụng với thao tác bắt buộc lưu dấu | Hành vi tuân thủ chính sách audit fail-secure, có cảnh báo vận hành. |

### Mẫu báo cáo kết quả kiểm thử

Với mỗi ca, lưu các trường:

```text
TEST_ID: F02
SECURITY_INVARIANT: Chưa xác minh quyền thì không tạo báo cáo
FAULT_INJECTION: Policy service timeout trước khi trả quyết định
PRECONDITION: User A có phiên hợp lệ, queue chưa có job mới
EXPECTED_RESPONSE: 503 hoặc phản hồi tạm thời tương đương
EXPECTED_SIDE_EFFECTS: Không tạo job/message/file/URL mới
OBSERVED: <điền kết quả thực tế khi chạy>
EVIDENCE: <test run, metric, trace đã lọc bí mật, trạng thái DB/queue>
RESULT: <PASS/FAIL>
OWNER: <người chịu trách nhiệm>
```

Đây là **mẫu**; các trường `OBSERVED`, `RESULT` và bằng chứng chỉ được điền sau khi chạy test thật. Không đánh dấu PASS chỉ vì mã ứng dụng nhìn có vẻ đúng.

### Câu hỏi thiết kế cần trả lời trước khi triển khai

**Nếu policy service bị lỗi một phút, có nên cho phép xuất báo cáo dựa trên cache cũ không?** Câu trả lời không thể chỉ dựa vào yêu cầu tính sẵn sàng. Cần xét mức độ nhạy cảm của hóa đơn, thời gian thu hồi quyền chấp nhận được, khả năng đồng bộ thay đổi quyền, TTL, phạm vi cache và khả năng giám sát. Nếu không chứng minh được tính hợp lệ của quyết định trong khoảng lỗi, hãy từ chối thao tác xuất và cho phép thử lại khi dịch vụ phục hồi.

## 13. Checklist review đường đi thất bại

Trước khi chấp nhận kiến trúc và cho phát hành:

- [ ] Có sơ đồ luồng dữ liệu với các ranh giới tin cậy và thành phần phụ thuộc liên quan đến quyền, bí mật hoặc dữ liệu.
- [ ] Có danh sách bất biến bảo mật cụ thể, đủ rõ để kiểm tra trạng thái trước và sau lỗi.
- [ ] Đã liệt kê các loại lỗi đầu vào, danh tính, phân quyền, kết nối, timeout, cache, cấu hình và trạng thái một phần.
- [ ] Không có nhánh `catch`, fallback, retry hoặc degraded mode tự chuyển `UNKNOWN`/`UNAVAILABLE` thành `ALLOW`.
- [ ] Thao tác nhạy cảm chỉ tạo side effect sau khi xác minh quyền và phạm vi tài nguyên cần thiết.
- [ ] Kiểm thử cả quyền chéo tenant, tài nguyên cụ thể, cache hết hạn và quyền bị thu hồi giữa chừng.
- [ ] Worker, queue, database, object storage và cơ chế tải tệp đều giữ nguyên ranh giới dữ liệu khi xử lý lại hoặc lỗi.
- [ ] Test kiểm tra trạng thái DB, message, artifact, quyền và dữ liệu rò rỉ, ngoài mã HTTP hoặc exception.
- [ ] Không đưa thông tin xác thực, secret hoặc dữ liệu nhạy cảm vào phản hồi và log khi phát sinh lỗi.
- [ ] Có chính sách rõ cho audit, rollback, retry, idempotency và khôi phục sau sự cố.
- [ ] Có bằng chứng kiểm thử từ unit, integration/contract và fault injection phù hợp với rủi ro.
- [ ] Mỗi ca kiểm thử có chủ sở hữu, kết quả thực tế, dấu vết và điều kiện chấp nhận trước release.

**Ghi nhớ:** Đường thành công cho thấy hệ thống có thể thực hiện nghiệp vụ. **Đường thất bại cho thấy hệ thống có giữ được ranh giới bảo mật khi mất một giả định hay không.** Kiểm thử fail secure cần chủ động tạo lỗi ở đúng chỗ, kiểm tra cả phản hồi lẫn tác động sau lỗi, và bảo đảm sự cố hạ tầng không biến thành cơ hội cấp quyền, lộ dữ liệu hoặc thực thi thao tác trái phép.
