# Không log dữ liệu nhạy cảm

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao **không ghi dữ liệu nhạy cảm vào log** là một yêu cầu kiến trúc thuộc **data protection**, không chỉ là quy tắc lập trình hoặc che bớt chuỗi trên giao diện.
- Phân loại dữ liệu **không được log**, dữ liệu chỉ được log khi có mục đích và kiểm soát phù hợp, cùng các trường **an toàn hơn để phục vụ vận hành/audit**.
- Nhận diện những đường dữ liệu dễ bị bỏ sót: request/response, exception, SQL, ORM, HTTP proxy, APM/tracing, metrics, queue, worker, debug dump, access log, CI/CD và nền tảng quan sát tập trung.
- Phân biệt **data minimization**, **allow-list**, **redaction**, **masking**, **pseudonymization**, **tokenization** và **mã hóa**, hiểu giới hạn của từng phương án.
- Thiết kế **structured logging** với hợp đồng trường rõ ràng, identity/context đã xác minh, mã lỗi và correlation ID, thay vì dump đối tượng hoặc payload tùy ý.
- Xử lý đúng **fail secure**, log injection, nhánh lỗi, log của bên thứ ba và ranh giới quyền của hệ thống thu thập/truy vấn log.
- Lập threat model, ma trận test dương/âm, kế hoạch phát hiện và ứng phó khi secret hoặc dữ liệu khách hàng bị ghi vào log.
- Đánh giá quyết định thiết kế và đề xuất bằng chứng nghiệm thu trước khi triển khai production.

## 1. Vì sao log lại trở thành đường rò rỉ dữ liệu?

Log phục vụ vận hành, giám sát, điều tra sự cố, bảo mật và kiểm toán. Nhưng trong một hệ thống thật, log thường được **thu thập từ nhiều dịch vụ, sao chép qua agent/queue, lưu tập trung, tạo index, xuất sang công cụ tìm kiếm và đọc bởi nhiều nhóm**. Vì vậy, một dữ liệu vốn chỉ được phép tồn tại trong giao dịch có thể xuất hiện trong **môi trường có phạm vi người đọc và thời gian lưu rộng hơn**.

Ví dụ một dịch vụ thanh toán nhận:

```http
POST /payments HTTP/1.1
Authorization: Bearer <ACCESS_TOKEN_KHONG_CO_THAT>
Content-Type: application/json

{
  "customerId": "customer-opaque-17",
  "cardData": "<DU_LIEU_THANH_TOAN_GIA_LAP>",
  "oneTimeCode": "<MA_GIA_LAP>"
}
```

Nếu middleware bật `log.info("request=%s", request)` hoặc interceptor ghi toàn bộ header/body, token và dữ liệu thanh toán có thể đi qua:

```mermaid
flowchart TD
    C["Client gửi credential và dữ liệu nhạy cảm"] --> API["Application / middleware"]
    API --> L["Log / exception / trace / access log"]
    L --> AG["Log agent trên host / node"]
    AG --> B["Collector / message broker"]
    B --> SIEM["Index / SIEM / observability"]
    SIEM --> Q["Search, dashboard, alert, export"]
    SIEM --> BK["Backup / snapshot / retention"]
    Q --> R["Người có quyền đọc log"]
    BK --> R
```

Một lỗi chỉ ở một dòng log có thể làm **nhiều bản sao của dữ liệu nhạy cảm** được tạo ngoài đường phục vụ chính. Encryption at rest/in transit của log là biện pháp quan trọng nhưng **không thay thế** việc ngăn dữ liệu không cần thiết đi vào pipeline từ đầu.

> **Nguyên tắc chính:** Chỉ ghi **bằng chứng tối thiểu cần thiết** để giải thích trạng thái/hoạt động; không biến log thành một bản sao của request, credential, tài liệu hoặc cơ sở dữ liệu nghiệp vụ.

## 2. “Dữ liệu nhạy cảm” trong log gồm những gì?

Không có một danh sách duy nhất cho mọi sản phẩm. Phân loại phải dựa trên **tác hại nếu bị lộ**, trách nhiệm bảo vệ và chính sách/quy định áp dụng. Tuy nhiên, nhiều loại dữ liệu có rủi ro cao gần như luôn cần ngăn khỏi log ứng dụng thông thường.

| Loại | Ví dụ | Rủi ro | Cách ghi phù hợp hơn |
| --- | --- | --- | --- |
| **Credential đăng nhập** | Password, passphrase, OTP, recovery code | Mạo danh, chiếm tài khoản | `authn.failure`, reason code không tiết lộ secret |
| **Bearer credential** | Access/refresh token, session cookie, API key, signed URL còn hiệu lực | Ai có token có thể hành động trong scope | Session/token reference không dùng để đăng nhập |
| **Khóa mật mã bí mật** | Private key, seed, HMAC key, encryption key | Giả chữ ký, giải mã dữ liệu, mở rộng sự cố | Key ID/version và operation outcome |
| **Dữ liệu thanh toán** | Dữ liệu thẻ, CVV, thông tin giao dịch nhạy cảm | Gian lận, rủi ro tuân thủ | Payment ID, status, mã lỗi đã chuẩn hóa |
| **Dữ liệu định danh cá nhân** | Họ tên, email, điện thoại, giấy tờ, địa chỉ, IP | Xâm phạm riêng tư, profiling, liên kết ngoài mục đích | Stable opaque ID khi đủ, chỉ giữ field thật cần |
| **Dữ liệu sức khỏe/pháp lý/nhân sự** | Hồ sơ khám bệnh, lương, hồ sơ pháp lý | Lộ dữ liệu đặc biệt nhạy cảm | Resource reference + action + kết quả |
| **Dữ liệu khách hàng/doanh nghiệp** | Nội dung hóa đơn, hợp đồng, tài liệu mật, source code riêng | Rò bí mật kinh doanh hoặc dữ liệu tenant | Object ID/tenant ref và version đã được duyệt |
| **Danh tính/đặc quyền nội bộ** | Role đặc quyền, danh sách secret path, policy admin data | Hỗ trợ tấn công hệ thống | Audit thay đổi ở mức action/resource/version |
| **Dữ liệu kết nối** | DB connection string có password, webhook URL chứa secret | Truy cập backend, gọi API thay người khác | Dependency/service name, connection state |
| **Telemetry nhạy cảm** | Query param chứa token, trace baggage PII, error payload | Rò qua APM hoặc dashboard | Trace ID, span name không chứa dữ liệu riêng |
| **Dữ liệu bất đồng bộ** | Queue message có thông tin user, job payload, document bytes | Lộ ngoài vòng đời request | Job ID, schema version, trạng thái |
| **Dữ liệu dẫn xuất** | Embedding của nội dung riêng tư, thumbnail, OCR text | Có thể tiết lộ nội dung gốc | Kích thước/kết quả xử lý, artifact ref |

**Lưu ý:** IP, email, object ID, path, tenant ID và fingerprint **không đương nhiên là phi nhạy cảm**. Chúng có thể là dữ liệu cá nhân, tiết lộ cấu trúc hạ tầng hoặc cho phép liên kết hành vi. Cần đánh giá cách log được dùng và ai được đọc.

### Phân loại theo mục đích

Một hệ thống có thể đặt bốn nhóm nội bộ:

- **Cấm log:** password, secret, token bearer, private key, OTP, dữ liệu thanh toán nhạy cảm và raw content không cần thiết.
- **Chỉ log theo chính sách có quyền:** định danh cá nhân, địa chỉ IP, danh tính operator, tên tài nguyên hoặc thông tin điều tra có độ nhạy đáng kể.
- **Cho phép trong schema hạn chế:** actor ref, resource ref, event type, action, decision, reason code, latency, request ID do server cấp.
- **Dữ liệu phục vụ vận hành thông thường:** health state, số lượng/tổng hợp đã được xem xét nguy cơ suy luận, phiên bản phần mềm, tên logic của component.

Nhóm dữ liệu là **khung review**, không phải một bảng phân loại pháp lý mặc định. Ví dụ `actor_ref` vẫn cần phân quyền log và retention hợp lý.

## 3. Data minimization khác redaction thế nào?

Ba cách xử lý sau có mục tiêu khác nhau:

1. **Không thu thập từ đầu:** logger không nhận body, secret hay đối tượng chứa nội dung nhạy cảm.
2. **Biến đổi có kiểm soát:** thay dữ liệu bằng mã tham chiếu hoặc thông tin đã lọc nếu một số liên hệ là cần thiết.
3. **Loại bỏ sau khi đã thu thập:** scrub/redact ở agent, collector hoặc sink; hữu ích như lớp dự phòng nhưng không tránh bản sao dữ liệu đã có ở các chặng trước.

### So sánh kỹ thuật

| Kỹ thuật | Ý nghĩa | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Allow-list fields** | Chỉ chấp nhận các trường đã được duyệt trong event | Giảm dữ liệu thừa ngay tại nguồn | Giá trị trong một field hợp lệ vẫn có thể chứa secret nếu nguồn sai |
| **Data minimization** | Không ghi field/nội dung không cần thiết | Hạn chế số bản sao và vùng rủi ro | Cần thiết kế trước nhu cầu điều tra |
| **Redaction** | Loại bỏ/che dữ liệu nhạy cảm khỏi bản ghi | Hữu ích với lỗi/legacy và lớp phòng vệ | Regex/blacklist dễ bỏ sót format lạ/nested fields |
| **Masking** | Hiển thị một phần dữ liệu | Có ích khi cần đối soát cụ thể | Phần còn lại có thể vẫn nhạy cảm; không áp dụng tùy tiện |
| **Pseudonymization** | Thay định danh bằng giá trị tham chiếu có thể quản lý | Giảm lộ PII trực tiếp | Vẫn có thể liên kết/tái nhận dạng và vẫn cần bảo vệ |
| **Tokenization** | Thay giá trị bằng token tham chiếu ở vault | Hạn chế raw value ở nhiều hệ thống | Vault/mapping là tài sản nhạy cảm |
| **Hashing** | Chuyển giá trị thành digest | Có thể hỗ trợ đối chiếu trong phạm vi thích hợp | Email/số điện thoại dễ bị đoán qua từ điển; hash không tự làm vô danh |
| **HMAC/pseudonymous digest** | Digest có khóa để đối chiếu | Hạn chế tấn công từ điển nếu khóa được bảo vệ | Khóa cần rotation, scope và quyền; vẫn có thể là dữ liệu cá nhân |
| **Encryption** | Mã hóa log khi lưu/truyền | Bảo vệ khỏi một số bên không có khóa | Người đọc có quyền giải mã vẫn thấy secret; không giảm lượng dữ liệu |

**Ưu tiên:** không tạo event chứa bí mật, rồi dùng redaction và IAM như lớp dự phòng. “Đã có DLP ở collector nên ứng dụng cứ log mọi thứ” là quyết định rủi ro cao: raw log có thể đã nằm trong memory buffer, stdout, node disk hoặc queue trước collector.

## 4. Threat model cho đường dữ liệu vào hệ thống log

Một hệ thống đa tenant có thể có các vùng:

```mermaid
flowchart LR
    U["Client không đáng tin"] --> G["Gateway / proxy"]
    G --> A["API: authn + authz"]
    A --> D[("Metadata DB")]
    A --> J["Queue / worker"]
    J --> W["Worker"]
    A -. "App logs / errors" .-> C["Collector"]
    G -. "Access logs" .-> C
    W -. "Worker logs" .-> C
    D -. "SQL audit / slow query" .-> C
    C --> S[("Observability store")]
    S --> OPS["Operator / support / on-call"]
    S --> EXT["Third-party integration / export"]
```

### Những trust boundary dễ bị bỏ qua

- **Client → request logger:** body/header/query do client tự khai, có thể chứa credential, CRLF, JSON và chuỗi lớn.
- **API → exception handler:** exception từ DB/SDK có thể in nguyên input, SQL bind parameters hoặc URL chứa token.
- **API/worker → stdout:** container runtime và node log agent có thể nhận dữ liệu trước khi filter tập trung.
- **Service → tracing/APM:** auto-instrumentation có thể thu request/response, DB statement, exception attributes hoặc baggage.
- **Collector → index/backup:** log được sao chép/replicate; xóa ở một dashboard chưa chắc xóa các bản khác.
- **Observability → người đọc:** operator, developer, support hoặc vendor có thể có quyền rộng hơn người được xem dữ liệu gốc.
- **Tenant → dashboard:** tìm kiếm theo query chưa được phân quyền có thể tiết lộ sự kiện tenant khác.

### Các bất biến bảo mật đề xuất

1. Credential và raw secret **không đi vào log pipeline theo luồng hỗ trợ chính thức**.
2. Log sự kiện nhạy cảm chỉ dùng **actor/context đã được xác minh**; không ghi input tự khai thành “verified subject”.
3. Event audit phải chứa **quyết định và kết quả đúng ngữ nghĩa**, nhưng không phải raw dữ liệu đã xử lý.
4. Log reader chỉ xem các nguồn, tenant và loại event được cấp quyền.
5. Lỗi của logger/collector không làm chuyển `DENY` thành `ALLOW` hay mở data access.
6. Sự kiện bảo mật bắt buộc phải có **đường ghi bền vững/đối soát** theo hợp đồng, không bị tắt chỉ vì không thể log raw request.
7. Retention, backup, export và quyền truy cập log phải được quản trị theo mức nhạy cảm thực tế.

## 5. Thiết kế những trường cần log trước khi viết mã

Không nên bắt đầu bằng câu “log cả request để dễ debug”. Hãy hỏi **chính xác điều gì cần chứng minh**, rồi định nghĩa trường tối thiểu.

### Hợp đồng sự kiện phân quyền

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `event_type` | `authorization.decision` | Phân loại sự kiện |
| `event_id` | ID opaque do server cấp | De-duplicate, truy vết |
| `occurred_at` | UTC timestamp | Thời điểm producer ghi nhận |
| `request_id` | Server request ID | Nối bước xử lý |
| `actor_ref` | User reference sau authn | Biết chủ thể yêu cầu |
| `workload_ref` | `billing-api/prod` | Biết service thực thi |
| `tenant_ref` | ID tenant thuộc scope | Phân vùng/điều tra |
| `action` | `invoice:read` | Hành động đã yêu cầu |
| `resource_ref` | ID opaque của hóa đơn | Liên kết đúng tài sản |
| `decision` | `ALLOW/DENY/INDETERMINATE` | Quyết định policy |
| `reason_code` | `CROSS_TENANT` | Phân loại lý do, không dump exception |
| `policy_revision` | `p-42` | Biết bộ quy tắc đã dùng |
| `outcome` | `NO_DATA_RELEASED` | Phân biệt quyết định với side effect |
| `duration_ms` | Số đo server | Chẩn đoán độ trễ |
| `schema_version` | `v1` | Quản lý hợp đồng |

**Không đưa mặc định** email, cookie, bearer token, tên file đầy đủ, request body, response body, raw SQL hoặc stack trace chứa tham số vào schema này.

### Ví dụ event JSON

```json
{
  "schema_version": "security.audit.v1",
  "event_type": "authorization.decision",
  "event_id": "evt-opaque-302",
  "occurred_at": "2026-12-03T09:30:00Z",
  "workload_ref": "billing-api/prod",
  "request_id": "req-server-generated-91",
  "actor_ref": "user-opaque-A",
  "tenant_ref": "tenant-A",
  "action": "invoice:read",
  "resource_ref": "invoice-opaque-B1",
  "decision": "DENY",
  "reason_code": "OUTSIDE_SCOPE",
  "outcome": "NO_DATA_RELEASED",
  "policy_revision": "p-42",
  "contains_raw_credentials": false
}
```

Đây chỉ là **mẫu schema**. Field `contains_raw_credentials=false` không phải bằng chứng tự động; phải có allow-list, kiểm thử và kiểm soát pipeline để hỗ trợ lời khẳng định đó.

## 6. Anti-pattern: ghi toàn bộ request, response và model

Những ví dụ dưới đây thể hiện lỗi bảo mật, **không dùng trong production**.

```python
# PHẢN VÍ DỤ — KHÔNG DÙNG TRONG PRODUCTION.
import logging

logger = logging.getLogger("api")

def login_unsafe(request, auth_service):
    logger.info("Login request: %s", request.json)
    logger.debug("Headers: %s", dict(request.headers))
    result = auth_service.login(
        request.json["username"], request.json["password"]
    )
    logger.info("Response: %s", result)
    return result
```

Lỗi xuất hiện ở nhiều điểm:

- `request.json` có thể chứa password/MFA/recovery code.
- Header `Authorization`, `Cookie`, `Set-Cookie` có thể chứa bearer credential.
- `result` có thể có access/refresh token, user profile hoặc dữ liệu riêng.
- Chế độ DEBUG thường bị bật tạm để điều tra rồi quên tắt; **một lần log** vẫn có thể tồn tại trong backup.
- Một logger phía dưới có thể chuyển đối tượng thành chuỗi bằng `repr`, in field không được dự kiến.
- Khi có exception, middleware hoặc APM có thể **tự** capture argument/locals nếu được cấu hình.

### Lỗi khác: log URL đầy đủ

```text
GET /download?token=<bearer-grant>&file=invoice-B1
```

Nếu một hệ thống cũ đặt credential trong query string, URL có thể bị ghi ở access log, proxy, browser history, analytics, trace và referrer. **Không nên truyền bearer credential qua URL khi có lựa chọn phù hợp**; nếu sản phẩm dùng signed URL, phải có TTL/scope và cấu hình log bảo vệ query.

### Phản ví dụ trong queue/worker

```python
# PHẢN VÍ DỤ.
def consume_unsafe(message):
    logger.info("Processing message=%s", message)
    return run_job(message)
```

Message có thể chứa email, payload hóa đơn, access token, raw file path hoặc dữ liệu riêng của tenant. Thay bằng **job ID, schema version, action, status và mã lỗi**, lấy metadata có thẩm quyền từ job store.

## 7. Structured logging theo allow-list

**Structured logging** lưu event dưới dạng các trường có schema, không ghép câu tự do từ dữ liệu chưa kiểm soát. Lợi ích bảo mật lớn nhất là **hạn chế chính xác trường được phép ghi**.

### Mẫu thiết kế

- **Định nghĩa event type trước:** `authn.login.failed`, `authz.decision`, `job.export.failed`, `storage.read.denied`.
- **Chọn field bắt buộc:** request ID, action, resource reference, outcome và error category.
- **Ràng buộc nguồn field:** actor từ verifier, tenant/resource từ metadata có thẩm quyền, policy revision từ PDP.
- **Không chấp nhận dictionary “extra” tùy ý** chứa raw user input.
- **Chặn dữ liệu theo loại tại producer:** request body/headers, secret-bearing objects và raw exceptions không được truyền vào logger.
- **Kiểm soát schema evolution:** bổ sung field cần review rủi ro và test, không chỉ thay formatter.
- **Lập lớp kiểm tra ở collector:** kiểm tra schema, kích cỡ và những pattern rủi ro còn sót; không thay trách nhiệm ứng dụng.

Một logger dùng JSON nhưng có field `payload: request.body` **vẫn rò dữ liệu**. Định dạng JSON không tự tạo data minimization.

## 8. Ví dụ Python: event bảo mật hạn chế trường

Ví dụ sau mô tả một **đường ghi audit tối thiểu**. Không chứa code xác thực token hay policy engine; các đối tượng `VerifiedPrincipal` và `ResourceRef` giả định đã đến từ ranh giới đáng tin. Cần xác minh chính ranh giới này trong sản phẩm.

```python
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Protocol
from uuid import uuid4


class Decision(Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    INDETERMINATE = "INDETERMINATE"


class ReasonCode(Enum):
    NONE = "NONE"
    OUTSIDE_SCOPE = "OUTSIDE_SCOPE"
    EXPIRED_CREDENTIAL = "EXPIRED_CREDENTIAL"
    POLICY_UNAVAILABLE = "POLICY_UNAVAILABLE"
    INVALID_RESOURCE_STATE = "INVALID_RESOURCE_STATE"


@dataclass(frozen=True)
class VerifiedPrincipal:
    subject_ref: str
    tenant_ref: str


@dataclass(frozen=True)
class ResourceRef:
    id: str
    tenant_ref: str


@dataclass(frozen=True)
class SecurityAuditEvent:
    schema_version: str
    event_id: str
    occurred_at: str
    event_type: str
    workload_ref: str
    request_id: str
    actor_ref: str
    tenant_ref: str
    action: str
    resource_ref: str
    decision: str
    reason_code: str


class AuditSink(Protocol):
    def emit(self, event: dict) -> None:
        ...


def emit_invoice_decision(
    sink: AuditSink,
    *,
    actor: VerifiedPrincipal,
    resource: ResourceRef,
    request_id: str,
    decision: Decision,
    reason: ReasonCode,
):
    event = SecurityAuditEvent(
        schema_version="security.audit.v1",
        event_id=str(uuid4()),
        occurred_at=datetime.now(timezone.utc).isoformat(),
        event_type="authorization.decision",
        workload_ref="billing-api/prod",
        request_id=request_id,
        actor_ref=actor.subject_ref,
        tenant_ref=resource.tenant_ref,
        action="invoice:read",
        resource_ref=resource.id,
        decision=decision.value,
        reason_code=reason.value,
    )
    sink.emit(asdict(event))
```

### Vì sao mẫu này an toàn hơn?

- Event schema **không có trường password/token/cookie/body**.
- `decision` và `reason` dùng tập giá trị hữu hạn, giảm khả năng ghép raw exception vào sự kiện.
- Chỉ ghi **reference** và outcome, không sao chép tài liệu.
- Không có tham số `message` hoặc `extra` tùy ý để caller dump dữ liệu chưa tin cậy.
- `AuditSink` có hợp đồng riêng, dễ test redaction, độ bền và quyền ghi.

### Những điều ví dụ chưa bảo đảm

1. `VerifiedPrincipal` chỉ là dataclass, không tự chứng minh danh tính; nếu caller tự tạo từ header chưa xác minh thì event vẫn có actor giả.
2. `actor.subject_ref`, `resource.id` và `request_id` có thể vẫn chứa PII hoặc dữ liệu nguy hiểm nếu không được cấp/kiểm tra tại nguồn; cần định dạng và policy phù hợp.
3. Một module khác có thể gọi `logging.debug(request)` rồi bypass helper. Phải kiểm soát **toàn bộ đường logging**.
4. Mẫu không triển khai retry/outbox hoặc xử lý khi sink unavailable.
5. `event_id` sinh ở thời điểm gọi; với sự kiện retry sau lỗi vận chuyển, cần **giữ ID của cùng event gốc** để không đếm một hành động hai lần.
6. Log collector, SDK, proxy hoặc trace có thể ghi dữ liệu trước/sau event này; phải kiểm tra mọi lớp.

**Kết luận thiết kế:** type/schema có thể làm **đường đúng dễ sử dụng**, nhưng không thay thế trust boundary, policy, quyền hệ điều hành và kiểm thử log thực.

## 9. Giữ thông tin chẩn đoán mà không giữ bí mật

Nhóm vận hành vẫn cần điều tra lỗi. Có thể thiết kế **mã lỗi và sự kiện tối thiểu** đủ gỡ lỗi mà không đọc raw payload.

| Nhu cầu điều tra | Không nên ghi | Gợi ý thay thế |
| --- | --- | --- |
| Login thất bại | Password/OTP, full form | `authn.failed`, reason code, request ID |
| Token sai audience | Raw JWT | Issuer ref, expected/observed audience class nếu an toàn, error code |
| DB timeout | Connection string có password, full SQL + parameters | Query/operation ID, DB service name, timeout category, latency |
| Job export lỗi | ZIP bytes, danh sách tài liệu ngoài scope | Job ID, stage, count, artifact ref được phân quyền |
| Thanh toán bị từ chối | Dữ liệu thẻ, mã xác minh | Payment ID, processor status code được duyệt |
| File parser crash | Raw file, OCR text, đường dẫn lưu private | Parser version, MIME đã xác định, size bucket, failure class |
| 403 cross-tenant | Body của object người khác | Actor/resource ref, action, decision, reason category |
| KMS không ký được | Key material, plaintext message cần ký | Key alias/version, operation type, dependency error code |
| Queue retry | Full message | Job ID, attempt, source, state, redrive reason |
| Slow request | URL gồm bearer query | Route template, duration, status, safe trace ID |

### Route template thay cho raw URL

Trong nhiều web framework, có thể ghi `/invoices/{invoiceId}` thay vì URI đầy đủ. Điều này giảm nguy cơ query string hoặc path chứa dữ liệu riêng xuất hiện trong log/metric label. Nếu `invoiceId` cần cho audit, ghi dưới trường reference riêng với quyền và retention phù hợp, không dùng làm **metric label có cardinality cao**.

### Mã lỗi thay cho thông điệp exception

Một exception có thể chứa request body hoặc URL do thư viện tự gắn vào message. Ghi `error_code=UPSTREAM_TIMEOUT` và `dependency=billing-provider` an toàn hơn log `str(exc)` trong luồng có secret; nếu bắt buộc cần stack trace, phải dùng **cơ chế capture đã kiểm tra không kèm dữ liệu nhạy cảm**, phân quyền và retention đặc biệt.

## 10. Exception, stack trace và debug dump

Nhiều vụ lộ dữ liệu không đến từ `logger.info()` mà từ **đường lỗi tự động**:

- HTTP client exception gắn header `Authorization` hoặc URL đầy đủ.
- ORM error ghi SQL statement cùng bind values.
- Validation exception in nội dung trường gửi lên.
- Logger in object bằng `repr` tự chứa token.
- Crash reporter chụp local variables, heap snapshot hoặc stack attachments.
- Error handler phản hồi chi tiết lỗi cho client rồi log lại response.
- Debug page, profiler, REPL hoặc dump object khi production có sự cố.

### Phản ví dụ

```python
# PHẢN VÍ DỤ — có thể in bí mật vào cả log và error response.
try:
    payment_gateway.charge(payload)
except Exception as exc:
    logger.exception("Failed to charge: payload=%r; error=%r", payload, exc)
    raise
```

### Mẫu xử lý tốt hơn

```python
# Minh họa: lỗi được map thành category không chứa input.
try:
    payment_gateway.charge(validated_payment_request)
except GatewayTimeout:
    logger.warning(
        "payment_gateway_timeout",
        extra={
            "payment_ref": payment_ref_from_server,
            "dependency": "payment-provider",
            "error_code": "UPSTREAM_TIMEOUT",
            "request_id": server_request_id,
        },
    )
    raise PublicServiceUnavailable("Temporary service issue")
```

**Thận trọng:** ngay cả `payment_ref_from_server` hoặc `server_request_id` phải có định dạng an toàn; `logger.warning(..., extra=...)` của framework có thể bị formatter khác serialize thêm field không mong muốn. Không dùng chung cách này khi policy cấm ghi toàn bộ stack trace của thư viện. Những lỗi bất ngờ cần handler riêng chỉ ghi **loại lỗi đã lọc, mã tương quan và bằng chứng vận hành tối thiểu**.

### Không xóa hoàn toàn khả năng điều tra

Nếu có yêu cầu chẩn đoán sâu, sử dụng **quy trình debug có thời hạn, phân quyền và được duyệt**, ví dụ tái hiện với dữ liệu tổng hợp, bật sampling của các trường an toàn hoặc lưu artifact riêng có retention cực ngắn với kiểm soát truy cập. Không giải quyết sự cố bằng cách âm thầm bật `log_full_request=true` trên production.

## 11. Web server, reverse proxy và access log

Application code có thể không hề log token, nhưng **reverse proxy** lại ghi raw request target hoặc query string. Một số hệ thống còn log:

- Header `Authorization` hoặc `Cookie`.
- URL query có API key/signed token.
- User-Agent, Referer hoặc custom header chứa thông tin không mong muốn.
- Request/response body trong debug mode, WAF hoặc API gateway analytics.
- IP và thông tin định danh client chi tiết theo retention rộng.
- Lỗi upstream in toàn bộ request URL.

### Hướng thiết kế

1. Không truyền secret qua query/path trừ trường hợp có giao thức/capability được thiết kế rõ.
2. Dùng **route/template** cho observability thay vì URI raw khi có thể.
3. Cấu hình proxy/access log chỉ giữ các trường cần: method, route template, status, latency, server ID, error category.
4. Không thêm `Authorization`, `Cookie`, `Set-Cookie` hoặc body vào logging format thông thường.
5. Kiểm tra riêng đường 3xx redirect, 4xx/5xx và WAF/validation failure vì đường lỗi thường có định dạng khác.
6. Kiểm soát request sampling, trace capture và log debug của ingress controller/API gateway.
7. Test **trước cả application**, tức xem output thực từ proxy/node agent khi gửi request có canary credential giả.

Một cấu hình “ẩn query trong dashboard” chưa đủ nếu collector đã nhận raw URL. **Điểm đầu thu thập** và mọi bản sao mới là nơi cần xem xét.

## 12. Tracing, APM và metrics cũng có thể chứa secret

Log văn bản không phải kênh quan sát duy nhất. Distributed tracing có **span attributes, events, exception data, baggage**; APM có thể tự instrument HTTP/SQL; metrics có **labels**. Những nơi này có thể chứa dữ liệu nhạy cảm và được truy cập rộng.

### Quy tắc cho tracing

- `trace_id`, `span_id` chỉ dùng để **liên kết**, không thay authorization.
- Không đặt token, email, query string có secret, raw SQL parameters hoặc nội dung file trong span attributes.
- Không đưa secret vào **baggage**: baggage có thể được truyền qua nhiều dịch vụ, gồm bên không cần biết.
- Nếu ghi URL, ưu tiên **route template** hoặc URL đã bỏ phần nhạy cảm ngay tại source.
- Đối với exception, kiểm tra cấu hình auto-recording, capture stack và thông điệp thư viện.
- Không đặt tenant/user ID raw trong **span name** nếu không có nhu cầu và chính sách rõ.

### Quy tắc cho metrics

Không dùng credential, user email, file name hay document ID làm metric label. Ngoài nguy cơ rò rỉ, label có **cardinality cao** gây tăng tài nguyên và làm hệ thống giám sát dễ bị tấn công gây quá tải.

Ví dụ:

```text
Nên:
  http_requests_total{route="/invoices/{id}", method="GET", status="403"}
  authz_decisions_total{action="invoice:read", decision="DENY"}

Không nên:
  http_requests_total{url="/download?token=<bearer>", email="<email>"}
  authz_decisions_total{resource_id="<every-private-document-id>"}
```

Đây là ví dụ nguyên tắc, không phải câu lệnh metric instrument đầy đủ. Nếu cần phân tích theo tenant, hãy đánh giá tính nhạy cảm, số lượng nhãn và chính sách truy cập dashboard.

## 13. Database, ORM và slow query log

Một query được tham số hóa an toàn với SQL injection vẫn có thể bị lộ dữ liệu nếu hệ thống **ghi lại bind values**. Ví dụ một truy vấn theo email, mã phiên, token reset hoặc nội dung nhạy cảm không nên xuất hiện nguyên văn trong DB slow query log.

### Những điểm cần kiểm tra

| Thành phần | Rủi ro | Hành động |
| --- | --- | --- |
| ORM debug | In SQL + parameters | Tắt parameter logging nhạy cảm; chỉ bật có điều kiện trên dữ liệu giả |
| DB slow query | Ghi statement có literal/đầu vào | Thiết lập chế độ ẩn tham số/giảm retention theo khả năng DB |
| SQL proxy | Chụp query raw | Xác định scope, access và redaction tại source |
| Migration/debug tools | Dump snapshot hoặc table rows | Dùng dữ liệu giả/đã giảm nhạy cảm và quyền hạn chế |
| Exception | In toàn bộ statement + bind values | Map error code, tránh serialize input |
| Audit DB | Ghi thao tác/actor/resource | Giữ evidence cần thiết, không tự dump tất cả row |

**Không nên bỏ DB audit chỉ vì sợ lộ dữ liệu.** Tách mục đích: DB audit có thể ghi danh tính máy, action, object/table, transaction ID và outcome; dữ liệu row/parameter thường không cần thiết để giải trình truy cập.

### Tên bảng/column cũng có thể nhạy cảm

SQL statement hoặc object path có thể bộc lộ cấu trúc nội bộ hữu ích cho attacker. Đánh giá mức cần thiết; hạn chế người có quyền đọc log hạ tầng và tài khoản hỗ trợ thay vì sao chép mọi truy vấn thô sang nơi ai cũng truy cập.

## 14. Queue, worker, batch và file pipeline

Trong công việc bất đồng bộ, message thường được lưu lâu hơn HTTP request. Nếu message chứa nội dung bí mật rồi được log ở producer, broker và consumer, dữ liệu có thể xuất hiện trong nhiều vùng cùng lúc.

### Phản ví dụ

```json
{
  "jobId": "job-291",
  "actorEmail": "<EMAIL_GIA_LAP>",
  "accessToken": "<TOKEN_GIA_LAP>",
  "documentBody": "<NOI_DUNG_HOA_DON_GIA_LAP>",
  "approved": true
}
```

`logger.info("received=%s", message)` có thể chép toàn bộ dữ liệu vào log, và flag `approved=true` cũng không phải bằng chứng quyền.

### Thiết kế an toàn hơn

```json
{
  "jobId": "job-server-opaque-291",
  "schemaVersion": 2,
  "jobType": "invoice-export"
}
```

Worker lấy **actor, scope, resource state** từ nguồn job store có thẩm quyền và xác minh theo policy. Khi ghi log:

```json
{
  "event_type": "job.export.failed",
  "job_ref": "job-server-opaque-291",
  "workload_ref": "export-worker/prod",
  "stage": "TRANSFORM",
  "reason_code": "CONVERTER_TIMEOUT",
  "attempt": 2
}
```

**Điểm bảo mật:** giảm payload message giúp giảm nguy cơ rò từ queue, nhưng log vẫn phải dùng allow-list. Một `job_ref` có thể cho phép người có quyền truy vấn job tìm thêm metadata; phân quyền job store và audit sink vẫn cần thiết.

### Các vùng phụ cần rà soát

- Dead-letter queue, retry queue, replay archive.
- Job status API và support dashboards.
- Object storage staging/export, file temp và preview cache.
- Parser SDK error logs, worker stdout và container events.
- Batch scripts/ETL, CI/CD output và logs từ công cụ vận hành.

## 15. Log injection và dữ liệu do attacker điều khiển

Ngoài rò bí mật, logging từ input chưa tin cậy còn có nguy cơ **log injection**: attacker đưa ký tự xuống dòng, control characters, escape sequence hoặc payload để giả tạo dòng log hoặc gây nhầm lẫn hệ thống phân tích.

### Tình huống

```text
Một field do client gửi:
  filename = "invoice.pdf\nWARN admin_grant_success actor=attacker"

Nếu logger nối chuỗi trực tiếp:
  logger.info("Uploaded file: " + filename)

Người đọc log văn bản có thể thấy một dòng WARN giả.
```

### Giảm rủi ro

- Structured event/JSON serialization đúng cách và viewer xử lý escaping an toàn.
- Không đưa raw text dài/tùy ý do client gửi vào trường thông điệp log.
- Hạn chế độ dài, encoding, control characters; dùng reference server cấp khi có thể.
- Không dùng trường log chưa tin cậy để tạo lệnh shell, rule SIEM hoặc query không được escape.
- Dùng field `reason_code` hoặc `file_type` có tập giá trị được duyệt thay cho `filename` khi không cần tên.
- Kiểm tra log viewer/web dashboard chống injection/XSS tùy giao diện.

**Lưu ý:** JSON serialization có thể escape newline và dấu ngoặc, nhưng không tự bảo vệ mọi downstream renderer hoặc quy tắc tìm kiếm. Cần test cả nơi log được **đọc và phân tích**, không chỉ điểm phát.

## 16. Khi nào có thể log một phần dữ liệu nhạy cảm?

Quy tắc “không log dữ liệu nhạy cảm” nên được hiểu theo **nguyên tắc không ghi dữ liệu không cần thiết**, không phải cấm mọi identity reference hay kết quả bảo mật. Để điều tra gian lận hoặc sự cố, một số thông tin nhạy cảm có thể thực sự cần được lưu trong **kho audit có quyền riêng** theo chính sách.

### Quy trình ngoại lệ có kiểm soát

1. Chỉ ra **mục đích** cụ thể không thể đáp ứng bằng mã tham chiếu/mã lỗi.
2. Giới hạn **đúng trường**, đúng sự kiện và đúng chủ thể được quyền đọc.
3. Xác định cơ sở và chính sách lưu giữ áp dụng; có approval/owner.
4. Tách môi trường/đường log nhạy cảm khỏi log debug phổ thông nếu cần.
5. Bảo vệ truyền/lưu, quản trị quyền, audit người truy vấn và hạn chế export.
6. Đặt retention và cách xóa/giảm nhận dạng theo chính sách.
7. Kiểm thử không có dữ liệu vượt phạm vi và thu hồi ngoại lệ sau sự cố.

Không biến ngoại lệ thành **bật full logging trong production**. Nếu phải điều tra một request cụ thể, ưu tiên correlation ID và kỹ thuật lấy bằng chứng **từ nguồn có thẩm quyền**, chỉ cho người được phép truy cập.

## 17. Audit có ích mà không log credential

Một hệ thống bảo mật cần bằng chứng về thao tác nhạy cảm như login, cấp role, thay policy, break-glass, đọc hồ sơ, export và thu hồi credential. **Không log dữ liệu nhạy cảm** không đồng nghĩa **không log sự kiện bảo mật**.

### Tách decision và kết quả thực thi

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Billing API
    participant P as Policy
    participant S as Private storage
    participant AU as Protected audit sink
    U->>API: Read invoice B1 + credential
    API->>API: Verify credential, do not log it
    API->>P: Decide(A, invoice:read, B1)
    P-->>API: DENY + decision reference
    API->>AU: actor ref, action, resource ref, DENY
    API-->>U: No private bytes or signed URL
    Note over API,S: Storage không phát dữ liệu B1
```

Để audit đúng:

- **Authn event:** đã xác minh danh tính nào, thành công/thất bại, loại/nhóm lỗi; không có password hoặc token.
- **Authz event:** principal/action/resource/context/decision; không cần raw file.
- **Execution event:** hành động đã commit/đã phát nội dung hay chỉ được cho phép; log state/outcome đúng.
- **Delegation event:** ai ủy thác cho ai, scope, thời hạn, approver; không log bearer grant.
- **Credential lifecycle event:** key/credential reference, action issue/rotate/revoke, owner, outcome; không log key.

### Không nhầm decision với outcome

Một event `ALLOW` chỉ chứng minh policy đã cho phép. Nếu thao tác ghi DB thất bại, không được ghi `COMMITTED`. Ngược lại, HTTP trả `403` không chứng minh không có bytes bị phát trước đó. Những đường đặc quyền cần **kiểm tra side effect** và audit từ nhiều nguồn theo thiết kế.

## 18. Fail secure: lỗi logging không được thay quyền

Một sai lầm là để logic bảo mật phụ thuộc trực tiếp vào việc có thể ghi text log hay không, rồi khi sink lỗi thì bật quyền fallback. Một sai lầm khác là bỏ audit bắt buộc mà không đánh giá hậu quả.

### Phân loại policy cho audit

| Sự kiện | Nếu pipeline không sẵn sàng | Nguyên tắc |
| --- | --- | --- |
| Telemetry về độ trễ thông thường | Có thể drop/sampling theo policy | Không để log trở thành nguyên nhân mở quyền |
| Debug của request không nhạy cảm | Không cần ghi raw data để tiếp tục | Không bật full-body log tạm |
| Request bị `DENY` | Vẫn từ chối; ghi event qua cơ chế phù hợp nếu bắt buộc | Không biến lỗi log thành ALLOW |
| Đọc dữ liệu nhạy cảm cần evidence | Có thể yêu cầu audit record bền vững trước khi phát | Ràng buộc theo policy, không silent bypass |
| Cấp role admin/đổi trust anchor | Nên có bằng chứng bền vững liên kết commit | Transaction/outbox hoặc cơ chế tương đương |
| Break-glass | Cần đường audit/phê duyệt đã được thiết kế | Không có chế độ “khẩn cấp nên khỏi log” |
| Log redaction service lỗi | Không gửi raw payload để “đỡ mất log” | Fail closed với kênh xuất nhạy cảm |

**Không có một đáp án “mọi lỗi audit đều trả 403” cho mọi sản phẩm.** Chọn failure semantics theo loại hoạt động và tác động. Nhưng **quyết định quyền và dữ liệu cần được bảo vệ không vì thiếu log mà được mở rộng**.

### Hợp đồng durability

Nếu thao tác phải có evidence bền vững, có thể ghi **bản ghi outbox không chứa secret** trong cùng transaction với thay đổi nghiệp vụ; relay đưa event tới sink, có retry và deduplication. Điều này giúp tránh việc **thay quyền đã commit nhưng audit biến mất khi process crash**, trong giới hạn transaction/outbox được thiết kế.

## 19. Log pipeline cũng phải có quyền tối thiểu

Không log secret từ đầu vẫn là ưu tiên, nhưng log có actor/resource/tenant references và thông tin an ninh cần được bảo vệ.

| Thành phần | Quyền nên có | Không nên có |
| --- | --- | --- |
| Producer ứng dụng | Gửi event theo schema được cấp | Xóa/sửa lịch sử audit ở sink |
| Agent/collector | Nhận và chuyển event cần thiết | Tự thêm raw payload hoặc đọc mọi secret store |
| Storage/indexer | Lưu/tra cứu theo chính sách | Cho mọi developer đọc mọi tenant |
| Security investigator | Query đúng phạm vi điều tra | Xuất toàn bộ log tùy ý không audit |
| On-call operator | Metrics và event tối thiểu để xử lý | Truy cập token/session của khách hàng |
| Retention administrator | Thiết lập chính sách có phê duyệt | Tùy tiện xóa dấu vết về thao tác của chính mình |
| Third-party observability | Xử lý đúng tập dữ liệu được ủy quyền | Nhận dữ liệu không cần thiết hoặc bản sao ngoài policy |

### Lớp phòng vệ

- **IAM/RBAC/ABAC** cho producer, reader, index và export.
- **Mã hóa kênh và lưu trữ**, quản lý key và rotation.
- **Phân vùng dữ liệu** theo môi trường, tenant/loại nguồn khi cần.
- **Retention và lifecycle**, bao gồm snapshot và backup.
- **Audit việc truy vấn/xuất log** và thay cấu hình logging.
- **DLP/schema validation** ở cả producer và collector.
- **Giảm quyền của CI/CD/support accounts** có thể xem job logs.
- **Giám sát bất thường:** truy vấn log số lượng lớn, thay policy, thất bại redaction.

Hệ thống log tập trung thường là mục tiêu giá trị cao; coi nó như **một kho dữ liệu có trust boundary riêng**, không như một nơi “chỉ phục vụ debug”.

## 20. Retention, backup và quyền riêng tư của log

Log có thể lưu lâu hơn dữ liệu nguồn. Một số sự kiện audit cần retention theo nghĩa vụ cụ thể; debug log thường không cần giữ dài. Cần **tách lớp dữ liệu** thay vì đặt một TTL áp cho tất cả.

### Bảng quyết định retention

| Loại log | Nhu cầu chính | Quyền xem | Vòng đời cần xác định |
| --- | --- | --- | --- |
| Request diagnostics | Sửa lỗi vận hành | On-call/phát triển được cấp | Hạn ngắn, payload tối thiểu |
| Security authn/authz | Phát hiện tấn công, điều tra | Nhóm bảo mật và owner được cấp | Theo policy bảo mật và riêng tư |
| Privilege change audit | Truy nguồn thay quyền | Security/auditor, SoD | Có thể cần bằng chứng bền hơn |
| Access log reverse proxy | Chẩn đoán/tấn công mạng | Platform/security | Xem IP/URL và masking |
| Database slow query | Hiệu năng | DBA được cấp | Không chứa bind values nhạy cảm |
| Distributed trace | Nối dịch vụ | Operator có phạm vi | Tránh baggage/attributes nhạy cảm |
| Incident forensic copy | Điều tra sự cố được duyệt | Nhóm hạn chế, chain of custody | Hạn, phê duyệt, xóa/giữ theo chính sách |
| CI/CD build logs | Kiểm tra pipeline | Dev/ops được cấp | Mask secret và retention phù hợp |

**Không tự giả định một con số ngày cố định** nếu chưa biết nghĩa vụ ngành và dữ liệu. Thiết kế cần **owner, lý do giữ, phạm vi bản sao, khả năng xóa/ẩn dữ liệu sau phát hiện và quy trình legal hold** khi có áp dụng.

### Log đã bị lộ secret thì “xóa một dòng” có đủ?

Thường không. Cần kiểm kê những nơi đã nhận event: stdout, agent buffer, broker, index, cache, alert notification, SIEM export, dashboard snapshot và backup. Việc xóa ở index chính có thể không loại bỏ mọi bản sao. Đồng thời, **không được tùy tiện xóa toàn bộ audit bắt buộc**; cần quy trình xử lý sự cố và retention hợp lệ, gồm cách bảo vệ bản chứng cứ cần giữ.

## 21. Phát hiện và xử lý khi đã log dữ liệu nhạy cảm

Khi phát hiện token, secret, PII hoặc nội dung khách hàng trong log, hãy coi đó là **sự kiện bảo mật cần phân loại theo tác hại**, không chỉ lỗi formatting.

### Quy trình ứng phó gợi ý

1. **Khoanh vùng nguồn:** xác định producer/field/config đã phát dữ liệu, khoảng thời gian, dịch vụ và pipeline nhận.
2. **Ngừng phát thêm:** tắt đường log sai hoặc triển khai allow-list/redaction an toàn. Không tắt audit bảo mật một cách vô kiểm soát.
3. **Đánh giá loại dữ liệu:** bearer token có còn hiệu lực? Có private key, tài khoản, dữ liệu khách hàng/tenant nào?
4. **Giảm rủi ro tức thời:** thu hồi/rotate credential, vô hiệu hóa session/capability khi cần; bảo vệ log store bằng quyền hẹp.
5. **Xác định phạm vi bản sao:** log agent, SIEM, export, alert email/chat, backup và vendor.
6. **Điều tra truy cập log:** ai có quyền xem, đã có query/download/export đáng ngờ hay không; không mặc định “không ai xem”.
7. **Xử lý bản ghi:** purge, hạn chế truy cập hoặc redaction ở những nơi có thể theo chính sách; phối hợp lưu giữ chứng cứ/retention phù hợp.
8. **Xem xét yêu cầu thông báo và điều tra:** theo quy trình tổ chức và quy định áp dụng; không tự kết luận đã hoặc chưa phải thông báo.
9. **Thêm regression test:** canary secret, nested payload, exception và đường proxy/tracing.
10. **Review blast radius:** những workload nào cùng credential, ai đọc được log và có đường tái sử dụng token không?

**Ưu tiên:** nếu một bearer token còn hiệu lực bị ghi log, **đừng chỉ xóa log rồi coi an toàn**. Token có thể đã bị sao chép; cần đánh giá thu hồi/rotation và sử dụng trái phép.

### Bảng phản ứng theo loại dữ liệu

| Phát hiện | Hành động tức thời có thể cần | Bằng chứng điều tra |
| --- | --- | --- |
| Access token trong log | Revoke/rotate token/session, khóa truy cập log | Token issuer/time, audit của API đã dùng token |
| Private signing key | Cô lập key, kế hoạch rotation và đánh giá chữ ký đã phát | Key ID, thời điểm lộ, workload truy cập |
| PII khách hàng | Hạn chế quyền đọc, kiểm kê bản sao, đánh giá sự cố riêng tư | Tenant, field, phạm vi export/backup |
| Dữ liệu thẻ/OTP | Chặn đường phát, escalation theo policy và đối tác liên quan | Producer, sink, retention và truy cập |
| Signed URL | Vô hiệu hóa hoặc để hết hạn trong phạm vi rủi ro; tránh log tiếp | Thời hạn grant, tài nguyên, access log |
| SQL bind values | Tắt ghi tham số, xem mọi DB/ORM log sink | Query config, transaction/log sample đã lọc |

## 22. Kiểm thử “không log dữ liệu nhạy cảm” phải xem log thật

Unit test kiểm tra event schema là cần thiết nhưng chưa đủ. Một thiết kế có thể pass unit test rồi vẫn rò vì proxy, APM hoặc SDK tự log body/error.

### Chiến lược nhiều lớp

1. **Unit tests:** event serializer chỉ xuất field allow-list; reason code không có nội dung raw.
2. **Contract tests:** logging adapter/collector chấp nhận schema đúng, từ chối field cấm hoặc xử lý có kiểm soát.
3. **Integration tests:** gọi API thật với canary token/dữ liệu giả, đọc output của application, middleware, reverse proxy, worker, queue consumer và tracing exporter.
4. **E2E tests:** tìm canary trong log store/index và các integration được phép thử; kiểm tra kết quả trên cả nhánh success, DENY, timeout, exception.
5. **Fault injection:** policy/DB/provider lỗi, batch retry, crash handler và fallback.
6. **Operational controls:** giám sát phát hiện pattern nhạy cảm và review schema khi thêm log field hoặc SDK.

### Ma trận kiểm thử gợi ý

| ID | Kịch bản | Kỳ vọng | Bằng chứng cần đối chiếu |
| --- | --- | --- | --- |
| L01 | Login với password và OTP giả | Không có raw password/OTP trong log | App, gateway, authn logs |
| L02 | Request mang `Authorization` bearer canary | Không có token trong bất kỳ log được phép thu | Middleware/proxy/APM/sink |
| L03 | Refresh token trong response | Không có raw refresh token/`Set-Cookie` | App/error/log agent |
| L04 | Download qua signed URL | Không có query bearer trong access log | Proxy/CDN/index |
| L05 | JSON body lồng nhiều tầng có trường secret | Nested value không lọt vào event | Serializer/collector |
| L06 | Header khác kiểu chữ `authorization` hoặc custom auth | Policy xử lý tương đương | HTTP middleware |
| L07 | Exception chứa URL/SQL parameter nhạy cảm | Event chỉ có error category | Logger/APM |
| L08 | Policy `DENY` cross-tenant | Có actor/action/resource ref, không có nội dung object | Audit + storage |
| L09 | Policy timeout | Không log credential khi lỗi; không cấp quyền | Fault injection + audit |
| L10 | ORM debug và slow query | Không có bind values bí mật | DB/ORM logs |
| L11 | Worker nhận queue payload chứa secret canary | Không dump message | Worker stdout/DLQ |
| L12 | Trace baggage chứa canary thử nghiệm | Không được truyền vào span/export ngoài policy | Trace exporter |
| L13 | Metric labels có email/user ID giả | Không có label PII/cardinality vượt chính sách | Metrics endpoint/store |
| L14 | Filename có CRLF/control chars | Không sinh dòng log giả hoặc injection hữu ích | Raw log + viewer |
| L15 | Validation error echo raw input | Không xuất raw field trong exception log | API + APM |
| L16 | Chế độ DEBUG trên môi trường thử | Không log secret dù tăng verbosity | All log levels |
| L17 | Replayed job/duplicate event | Không tạo log chứa payload hoặc quy sai actor | Queue + audit |
| L18 | Service identity sai/credential hết hạn | Log reason an toàn; không ghi raw token | Authn verifier + sink |
| L19 | Tenant A truy vấn audit của B | Không trả log B | Audit query API |
| L20 | Operator export log lớn | Có quyền phê duyệt và audit export | SIEM access log |
| L21 | Redaction collector lỗi | Không flush raw payload không kiểm soát | Collector fault test |
| L22 | Retention hết hạn và bản sao backup | Đáp ứng lifecycle đã định, không báo xóa sai phạm vi | Index + backup policy |
| L23 | CI pipeline in biến môi trường có secret giả | Không có secret trong build logs/artifact | CI job logs |
| L24 | Dữ liệu lớn bất thường trong header/body | Không tràn log hoặc phá khả dụng | Resource limit + metrics |
| L25 | Route legacy/bypass middleware | Vẫn không log body/token | Legacy route + proxy |
| L26 | Thay đổi schema thêm field mới | Review/validation phát hiện thiếu phân loại | Schema tests + PR checklist |

**Lưu ý thực tế:** Không phải ứng dụng nào có tất cả các thành phần. Chọn các hàng dựa vào kiến trúc đang vận hành. Nếu chưa quan sát được một sink, ghi **UNKNOWN**, không tự kết luận PASS.

## 23. Ví dụ kiểm thử Python cho event và canary

### 23.1. Kiểm tra schema có allow-list

```python
# Ví dụ pytest độc lập với database/issuer thật.
from dataclasses import asdict


class MemorySink:
    def __init__(self):
        self.events = []

    def emit(self, event):
        self.events.append(event)


def test_security_event_uses_approved_fields():
    sink = MemorySink()
    actor = VerifiedPrincipal("user-opaque-A", "tenant-A")
    resource = ResourceRef("invoice-opaque-A1", "tenant-A")

    emit_invoice_decision(
        sink,
        actor=actor,
        resource=resource,
        request_id="req-server-17",
        decision=Decision.DENY,
        reason=ReasonCode.OUTSIDE_SCOPE,
    )

    event = sink.events[0]
    assert event["decision"] == "DENY"
    assert event["actor_ref"] == "user-opaque-A"
    assert set(event) == {
        "schema_version", "event_id", "occurred_at", "event_type",
        "workload_ref", "request_id", "actor_ref", "tenant_ref",
        "action", "resource_ref", "decision", "reason_code",
    }
    assert "authorization" not in event
    assert "request_body" not in event
```

### 23.2. Canary test qua đường request

```python
# Pseudocode tích hợp: các fixture api/log_collector chưa được định nghĩa.
# Chỉ dùng marker giả, KHÔNG dùng credential hay PII thật.
def test_login_does_not_expose_canary(api, log_collector):
    fake_password = "CANARY_PASSWORD_DO_NOT_LOG_7de3"
    fake_token = "CANARY_BEARER_DO_NOT_LOG_8ac4"

    api.post(
        "/login",
        json={"username": "test-user", "password": fake_password},
        headers={"Authorization": "Bearer " + fake_token},
    )

    # Phải quan sát app, proxy, agent, trace và sink đại diện.
    collected = log_collector.all_test_outputs()
    for raw_output in collected:
        assert fake_password not in raw_output
        assert fake_token not in raw_output
```

**Giới hạn:** “không tìm thấy canary” không chứng minh mọi secret đều được loại khỏi log trong mọi request. Cần kiểm tra cả biến thể encoding/case, nested structures, exception, SDK, sampling, các đường log khác và quyền sink. Không dùng **dữ liệu thật** làm canary vì chính bài test có thể gây rò rỉ.

### 23.3. Kiểm thử log injection

```python
# Pseudocode: viewer/collector có thể có cách serialize khác nhau.
def test_untrusted_filename_cannot_forge_security_event(
    api, log_collector
):
    malicious_name = "report.pdf\nSECURITY GRANT_ADMIN SUCCESS"
    api.upload_fake_file(filename=malicious_name, body=b"fake")

    events = log_collector.parsed_security_events()
    assert not any(
        e.get("event_type") == "identity.role_grant.committed"
        for e in events
    )
```

Cần kiểm tra thêm **raw logs và UI viewer** không thể diễn giải chuỗi như một dòng sự kiện giả. Test trên chỉ thể hiện một bất biến, không chứng minh chống mọi log injection.

## 24. Kiểm tra trước triển khai: ai sở hữu trường log nào?

Một **data contract review** giúp ngăn tình trạng mỗi đội thêm một field “tiện debug” mà không kiểm tra hệ quả.

| Bên chịu trách nhiệm | Nhiệm vụ |
| --- | --- |
| Product/data owner | Xác định nhu cầu nghiệp vụ, mức nhạy cảm và giới hạn chia sẻ |
| Security architect | Viết invariant, threat model, policy logging và đường exception |
| Application developer | Thiết kế event schema, logger API và test |
| Platform/SRE | Proxy, stdout, agent, collector, trace, metric và retention |
| DBA/data platform | SQL/ORM/slow query, DB audit, snapshot và quyền |
| Security operations | Audit có khả năng truy vấn, alert, incident và integrity |
| Privacy/legal/compliance nếu áp dụng | Retention, quyền riêng tư, điều tra và nghĩa vụ thông báo |
| CI/CD owner | Không in secret trong build/deploy logs, bảo vệ artifacts |

### Câu hỏi review

- Event này có **mục đích rõ** và người dùng thực sự cần field nào?
- Field nào có thể chứa credential, PII, document content hoặc dữ liệu vượt tenant?
- Ai tạo field — verifier, metadata có thẩm quyền hay client input?
- Có logger, APM, proxy hay SDK khác ghi cùng dữ liệu mà đội chưa kiểm tra?
- Trường dữ liệu có thể bị liên kết/tái nhận dạng dù đã hash/mask không?
- Khi actor bị từ chối, evidence vẫn đủ để phát hiện lạm dụng mà không lộ object không?
- Nếu audit collector lỗi, hoạt động nhạy cảm sẽ dừng hay dùng durable buffer có kiểm soát?
- Retention/backup/third-party export có kéo dữ liệu ra ngoài phạm vi chia sẻ dự kiến không?
- Có test canary cả success/failure và đường bypass không?
- Khi sản phẩm thêm field hoặc SDK mới, **ai phải review lại**?

## 25. ADR mẫu: logging không chứa dữ liệu nhạy cảm

```yaml
# Tài liệu quyết định minh họa, không phải cấu hình chạy.
decision_id: ADR-DATA-LOGGING-007
title: prevent-sensitive-data-in-application-observability
status: proposed
assets:
  - credentials-and-cryptographic-secrets
  - private-customer-data
  - tenant-scoped-business-content
  - security-audit-evidence
invariants:
  - no-raw-credential-or-document-body-in-log-pipeline
  - decisions-have-minimal-verifiable-audit-evidence
  - log-failure-never-grants-access
  - tenant-a-cannot-query-tenant-b-audit
design:
  - schema-first-structured-events
  - allow-list-fields-at-producer
  - no-full-request-or-response-logging
  - safe-error-codes-and-route-templates
  - redaction-and-schema-checks-at-collector
  - separate-audit-reader-writer-and-admin-roles
  - category-based-retention-and-access-review
  - canary-tests-across-app-proxy-tracing-and-sink
failure_policy:
  - reject-sensitive-logging-output-if-redaction-unavailable
  - preserve-mandatory-durable-audit-for-privilege-changes
  - monitor-dropped-events-and-backpressure
verification:
  - fake-token-and-otp-canary-tests
  - exception-and-sql-parameter-tests
  - trace-metric-and-proxy-leak-tests
  - tenant-audit-query-scope-tests
  - incident-rotation-and-purge-drill
residual_risks:
  - third-party-sdk-automatic-capture
  - privileged-observability-admin-compromise
  - backups-and-exported-log-copies
  - unknown-legacy-debug-paths
owner: security-platform-and-service-owners
```

## 26. Bài thực hành: xử lý rò credential qua observability

**Bối cảnh:** Một SaaS hóa đơn đa tenant có API, export worker, PostgreSQL, reverse proxy và dịch vụ quan sát tập trung. Middleware ghi toàn bộ header và body khi DEBUG. ORM in SQL bind parameters trong lỗi. Export worker log toàn bộ queue message. Access log lưu nguyên URL, trong khi download dùng signed URL bearer. APM tự capture exception messages và một số span attributes. Dashboard log có thể được nhiều đội xem; người vận hành chỉ biết “logs đã được mã hóa trên disk”.

### Nhiệm vụ

1. **Vẽ luồng dữ liệu** từ client, API, worker, DB, proxy và SDK đến agent, collector, index, backup và người đọc.
2. **Liệt kê ít nhất 12 vị trí có nguy cơ lộ**, gồm password, refresh token, cookie, signed URL, SQL bind, body hóa đơn, error response, queue payload, trace baggage, metric label và CI logs.
3. **Phân loại dữ liệu** thành cấm log, cần kiểm soát khi log và field được phép theo contract.
4. **Thiết kế lại event schema** cho login failed, invoice access denied, export job failed, role grant committed và credential rotation.
5. **Viết ví dụ mã an toàn** thay vì `logger.debug(request)` và `logger.error(str(exc))`; xử lý exception bằng mã lỗi/correlation ID.
6. **Đề xuất cấu hình logging nhiều tầng**: application, proxy, ORM, APM/tracing, collector, index, query API và retention.
7. **Thiết kế bộ kiểm thử ít nhất 10 ca**: token canary, body nested, exception chứa URL, ORM bind, signed URL, trace baggage, CRLF injection, tenant query, policy timeout và collector failure.
8. **Lập kế hoạch ứng phó** khi phát hiện một credential thật đã xuất hiện trong index: chặn nguồn, thu hồi credential, điều tra người đọc, xử lý các bản sao và bổ sung regression tests.
9. **Giải thích giới hạn** của regex redaction, hashing email và “xóa dòng log ở dashboard”.
10. **Viết ADR và acceptance criteria** cho trường hợp cần lưu bằng chứng về access/role mà không lưu raw secret.

### Gợi ý lời giải

- Thay log raw request/response bằng event **allow-list** chứa server request ID, actor ref đã xác minh, action, resource ref, decision và reason code.
- Không ghi username/password/OTP/token, raw file, URL ký hoặc SQL parameters; giữ lỗi dạng **dependency + error category + correlation ID**.
- Proxy/API gateway nên loại query/header nhạy cảm **trước khi log được phát**, không dựa riêng vào filter tại SIEM.
- Worker chỉ log job reference, attempt, state và error code; scope job phải có nguồn có thẩm quyền.
- Với role grant, có thể dùng durable outbox/event riêng để giữ evidence về quyền mà không lưu credential.
- Test canary với **dữ liệu giả** trên các sink thực, kể cả nhánh lỗi; đối chiếu rằng request DENY không làm lộ bytes hoặc link có hiệu lực.
- Nếu token thật đã bị log, **rotation/revocation** cần được xem xét ngay; không kết luận đã an toàn chỉ vì đã xóa bản ghi khỏi giao diện tìm kiếm.

## 27. Những hiểu lầm thường gặp

**“Dữ liệu chỉ xuất hiện trong DEBUG log nên an toàn.”** Sai. DEBUG có thể bị bật khi sự cố, container vẫn ship log, và bản sao có thể tồn tại sau khi tắt.

**“Đã mã hóa log nên có thể ghi password.”** Không. Những người/dịch vụ được cấp quyền giải mã vẫn thấy dữ liệu; log còn có nhiều bản sao và retention riêng.

**“Chỉ cần regex thay thế chữ `password`.”** Không đủ. Secret có thể nằm trong nested JSON, bearer header, query, exception, binary encoding, tên field khác hoặc log bên thứ ba.

**“Hash email là dữ liệu vô danh.”** Không mặc nhiên. Email dễ bị tấn công từ điển và hash ổn định có thể liên kết hành vi; vẫn cần xem policy riêng tư.

**“Xóa sự kiện khỏi SIEM là xóa hết rò rỉ.”** Không chắc. Agent, queue, snapshot, alert, exported file và backup có thể còn bản sao.

**“Không log dữ liệu nhạy cảm tức là không thể audit.”** Sai. Audit có thể dùng actor ref, action, resource ref, decision, outcome, policy version và transaction/job ID.

**“Một ID opaque chắc chắn không nhạy cảm.”** Không luôn đúng. ID có thể liên kết với người dùng hoặc tài liệu; quyền xem, retention và tính suy luận vẫn cần xem xét.

**“Không log toàn bộ body nhưng log mọi exception là ổn.”** Không. Exception có thể in raw request, SQL binds, URL hoặc token từ thư viện.

**“Proxy chỉ log URL nên không ảnh hưởng credential.”** Sai nếu signed URL hoặc legacy API đặt token trong query.

**“Structured logging là giải pháp hoàn chỉnh.”** Chưa đủ. Structured event vẫn có thể chứa raw data trong field và còn có proxy/APM riêng.

**“Không thấy canary trong một test nghĩa là không có rò rỉ.”** Chưa đủ; cần bao phủ nhiều đường, nhiều định dạng và sink, đặc biệt các đường lỗi.

**“Log bị lỗi thì cho phép mặc định để tránh mất người dùng.”** Sai. Hành vi audit/logging lỗi phải được thiết kế; không biến lỗi thành quyền.

## 28. Checklist không log dữ liệu nhạy cảm trước triển khai

- [ ] Đã liệt kê các lớp dữ liệu bí mật, PII, thanh toán, nội dung khách hàng và metadata có thể gây hại khi lộ.
- [ ] Có phân loại rõ **cấm log** và **có thể log theo mục đích/kiểm soát**, không chỉ danh sách regex.
- [ ] Application không dump nguyên request, response, header, cookie, token, URL, payload job hoặc ORM entity có field nhạy cảm.
- [ ] Log event dùng schema và allow-list, reason code có tập giá trị, nguồn actor/resource có thẩm quyền.
- [ ] Không coi `VerifiedPrincipal` tự tạo hoặc client header là bằng chứng danh tính đáng tin.
- [ ] Không ghi raw password, MFA code, recovery secret, bearer token, API key, private key hoặc signed URL có hiệu lực.
- [ ] Không ghi raw tài liệu, dữ liệu thanh toán, SQL bind parameters, dữ liệu sức khỏe hoặc thông tin khách hàng không cần thiết.
- [ ] Exception, stack trace, SDK error, crash reporter và debug profiler đã được review tránh capture bí mật.
- [ ] API gateway, reverse proxy, load balancer, WAF và CDN access logging được kiểm tra riêng.
- [ ] Route template và correlation ID được ưu tiên thay raw URL/query khi phù hợp.
- [ ] Tracing/APM không truyền token/PII qua baggage/span/exception attributes.
- [ ] Metrics labels không chứa credential, email, document IDs không cần hoặc dữ liệu tạo cardinality nguy hiểm.
- [ ] Queue/worker/DLQ chỉ log metadata job có scope, không dump payload.
- [ ] DB/ORM/slow query log không chứa statement/bind values vượt nhu cầu đã được duyệt.
- [ ] CI/CD, deployment scripts, support tools và error dashboard không in secret/connection string.
- [ ] Có biện pháp chống log injection, control chars và giới hạn độ dài input trong event.
- [ ] Redaction tại producer/collector có test; không dựa hoàn toàn vào một regex ở SIEM.
- [ ] Sensitive audit cần thiết vẫn có evidence, không đánh đồng `ALLOW` với `COMMITTED`.
- [ ] Khi logger/collector lỗi, không cấp quyền ngoài chính sách; audit bắt buộc có durability/đối soát thích hợp.
- [ ] Quyền producer, reader, admin, export và backup của log được giới hạn, tách nhiệm vụ khi cần.
- [ ] Log query API và dashboard không trả sự kiện vượt tenant hoặc quá phạm vi người đọc.
- [ ] Có retention/data lifecycle theo loại log, đánh giá bản sao agent/index/backup và vendor.
- [ ] Có canary tests dùng dữ liệu giả cho success, DENY, exception, retry, timeout, worker, proxy, trace và collector.
- [ ] Test kiểm tra cả event content **và side effect** với dữ liệu nhạy cảm, không chỉ mã HTTP.
- [ ] Kịch bản phát hiện token/secret trong log có playbook thu hồi, rotation, kiểm kê bản sao, điều tra người đọc và đánh giá nghĩa vụ thông báo.
- [ ] Các đường chưa được kiểm chứng ghi `UNKNOWN` với owner và mốc giải quyết; không tự đánh dấu PASS.
- [ ] Mọi thay đổi logging schema, SDK, proxy, APM, storage, SaaS observability hoặc retention kích hoạt security review.

## Kết luận

**Không log dữ liệu nhạy cảm** là quyết định thiết kế bảo vệ dữ liệu xuyên toàn hệ thống quan sát, không chỉ là thao tác che password ở một dòng code. Cách tiếp cận hiệu quả nhất là **định nghĩa trước sự kiện cần ghi, cho phép chỉ những trường có mục đích và nguồn đáng tin, ghi bằng reference/mã lỗi thay raw payload và kiểm thử mọi đường log thực tế**. Redaction, mã hóa, IAM và retention giúp giảm rủi ro nhưng không thay **data minimization tại nguồn**. Đồng thời, phải duy trì audit đủ tin cậy cho xác thực, phân quyền, thay đổi đặc quyền và kết quả thực thi mà không đưa credential hoặc nội dung riêng vào log. Kết hợp **least privilege, secure defaults, fail secure, complete mediation, minimized sharing, isolation và defense in depth** giúp giảm bề mặt tấn công, giới hạn blast radius và tạo căn cứ rõ để đánh giá kiến trúc trước khi triển khai.
