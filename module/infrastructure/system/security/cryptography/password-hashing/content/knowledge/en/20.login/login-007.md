# Audit đăng nhập

## 1. Tại sao đăng nhập cần audit?

**Audit đăng nhập** là việc tạo và bảo vệ những bản ghi sự kiện có cấu trúc để trả lời: *ai hoặc thực thể nào đã cố đăng nhập, vào thời điểm nào, qua luồng nào, ở giai đoạn nào, kết quả ra sao và hệ thống đã áp dụng quyết định bảo vệ nào?* Audit giúp điều tra sự cố, phát hiện thử mật khẩu hàng loạt, kiểm soát truy cập và chứng minh quy trình vận hành đã được thực thi.

Trong chương **Đăng nhập** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là nắm cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Audit là lớp **quan sát và truy vết** của hệ thống đó: nó không thay thế password hashing an toàn, MFA hay chống thử đoán trực tuyến, nhưng giúp xác định những lớp phòng vệ có hoạt động đúng hay không.

Ví dụ, một người dùng báo “tôi không đăng nhập lúc 02:00”. Điều tra viên cần biết có sự kiện đăng nhập thành công thực sự, chỉ có **mật khẩu đúng nhưng MFA chưa hoàn tất**, hay chỉ là một loạt đăng nhập thất bại. Nếu hệ thống chỉ ghi một dòng `LOGIN OK` ngay sau khi verify hash, đó là bằng chứng thiếu chính xác và có thể khiến phản ứng sự cố sai hướng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế bộ **loại sự kiện**, **mã kết quả** và **correlation ID** cho luồng đăng nhập nhiều bước.
2. Phân biệt *password verified*, *MFA verified*, *session issued* và *login succeeded*.
3. Chọn dữ liệu cần ghi, dữ liệu cần **giảm thiểu/giả danh**, và dữ liệu **không bao giờ được log**.
4. Thiết kế độ tin cậy, lưu trữ, phân quyền và khả năng phát hiện log bị thay đổi.
5. Xây chỉ số/cảnh báo chống brute force và credential stuffing mà không nhầm bất thường với kết luận tài khoản bị xâm nhập.
6. Kiểm thử tính đầy đủ, đúng thứ tự và riêng tư của audit trong tình huống lỗi, tải cao hoặc đổi thuật toán hash.

> **Nguyên tắc:** Audit là ghi nhận **sự kiện và quyết định bảo mật**, không phải lưu bản sao request/response đăng nhập. Mật khẩu rõ, verifier, pepper, OTP, session token và cookie **không phải dữ liệu audit**.

## 2. Phân biệt audit log, application log và metrics

| Dạng dữ liệu | Mục tiêu | Ví dụ | Cách sử dụng |
| --- | --- | --- | --- |
| **Audit event** | Truy vết hành vi/điều kiện xác thực và quyết định của hệ thống | `auth.login.failed`, `auth.session.issued` | Điều tra, đối chiếu chính sách, cảnh báo |
| **Application/diagnostic log** | Chẩn đoán lỗi của tiến trình | Kết nối DB timeout, pool cạn | Debug theo quyền hạn và chính sách riêng |
| **Security metrics** | Đếm, đo độ trễ, phát hiện xu hướng | Số lần đăng nhập thất bại/phút, tỷ lệ bị throttle | Dashboard, SLO, cảnh báo |
| **Distributed trace** | Liên kết các bước qua dịch vụ | `trace_id`, span tra DB hoặc KDF | Phân tích hệ thống; **không đính kèm bí mật** |

Một audit event nên đủ cấu trúc để điều tra, **không cần** chứa mọi dòng stack trace. Metrics thường được tổng hợp và ít nhận diện cá nhân hơn; audit event giữ ngữ cảnh có giới hạn theo quyền truy cập. Trace ID giúp liên kết nhưng không phải bằng chứng hoàn chỉnh nếu trace có sampling hoặc tự động hết hạn.

Đừng sử dụng chính một logger debug thông thường, không kiểm soát retention và quyền truy cập, làm nguồn audit pháp lý/bảo mật duy nhất. Ngược lại, cũng không nên tăng kích thước audit bằng cách nhồi toàn bộ headers, request body hay hash mật khẩu chỉ để “debug cho tiện”.

## 3. Xác định ranh giới: “đăng nhập thành công” là khi nào?

Đăng nhập không phải một phép so sánh duy nhất. Với hệ thống có mật khẩu, MFA và session, các bước có thể là:

```mermaid
flowchart TD
    A["Nhận request đăng nhập"] --> B["Chuẩn hóa identifier và kiểm tra tải"]
    B --> C{"Bị rate limit?"}
    C -- "Có" --> R["Audit auth.login.throttled"]
    C -- "Không" --> D["Tìm tài khoản và verifier tương ứng"]
    D --> E["Verify mật khẩu theo KDF + salt/cost đã lưu"]
    E --> F{"Mật khẩu hợp lệ và tài khoản được phép?"}
    F -- "Không" --> G["Audit auth.login.failed"]
    F -- "Có" --> H["Audit auth.factor.verified"]
    H --> I{"Cần MFA hoặc bước bổ sung?"}
    I -- "Có" --> J["Phát hành thử thách MFA"]
    J --> K{"MFA hoàn tất?"}
    K -- "Không" --> L["Audit MFA failed/expired; không cấp session"]
    K -- "Có" --> M["Audit auth.mfa.verified"]
    I -- "Không" --> N["Tạo và persist session"]
    M --> N
    N --> O{"Session đã được cấp hợp lệ?"}
    O -- "Không" --> P["Audit auth.login.error; không báo success"]
    O -- "Có" --> Q["Audit auth.session.issued và auth.login.succeeded"]
```

Sơ đồ giản lược để học; triển khai thực tế còn có kiểm tra trạng thái tài khoản, risk-based authentication, passkeys, chính sách về phiên và các trạng thái giao dịch đồng thời.

**Không nên log `auth.login.succeeded` ngay sau khi mật khẩu khớp** nếu còn MFA, policy gate hoặc tạo session. Các mốc độc lập cho phép phân biệt:

- **Password factor verified:** mật khẩu phù hợp với verifier đang lưu.
- **Additional factor verified:** một yếu tố MFA đã được xác thực; vẫn có thể chưa đủ yêu cầu đăng nhập.
- **Session issued:** session thực sự được tạo/ghi nhận theo cơ chế ứng dụng.
- **Login succeeded:** luồng xác thực đã hoàn tất theo chính sách và quyền truy cập được cấp.

Thời điểm phát event `login.succeeded` nên gắn với một **sự kiện cấp quyền thực tế** (session/token được hệ thống chấp nhận), không chỉ là lời gọi hàm `verify` trả về `True`. Nếu việc cấp phiên thất bại sau khi xác thực đúng, audit **lỗi cấp phiên**, không báo thành công giả.

## 4. Taxonomy: các loại sự kiện nên có

Tên sự kiện là một **hợp đồng API nội bộ**. Định nghĩa cụ thể có thể khác giữa tổ chức, nhưng phải nhất quán giữa các service và phiên bản triển khai.

| Event type gợi ý | Thời điểm | Dữ liệu cần nêu | Không được suy diễn |
| --- | --- | --- | --- |
| `auth.login.started` | Tiếp nhận yêu cầu hợp lệ ở tầng API | Flow ID, nguồn, kênh, thời gian | Không có nghĩa tài khoản tồn tại |
| `auth.login.throttled` | Bị giới hạn tốc độ hoặc chống lạm dụng | Quy tắc bị kích hoạt, bucket/decision | Không kết luận mật khẩu đúng/sai |
| `auth.login.failed` | Luồng bị từ chối do thông tin đăng nhập hoặc chính sách | Kết quả chung, mã nguyên nhân **nội bộ** | Không tiết lộ user tồn tại cho client |
| `auth.login.error` | Luồng không thể hoàn tất vì lỗi hạ tầng, ví dụ lưu session thất bại | Mã lỗi kỹ thuật đã phân loại, flow ID | Không báo thành công khi chưa cấp quyền |
| `auth.factor.verified` | Một yếu tố (ví dụ mật khẩu) được xác minh | Factor type, bước hoàn tất, account ref theo quyền | **Chưa chắc** đăng nhập thành công |
| `auth.mfa.challenge_issued` | Tạo thử thách bổ sung | Challenge ref không phải mã OTP, phương thức | Không chứa OTP, seed hoặc link khôi phục |
| `auth.mfa.failed` | Bước MFA sai/hết hạn/bị khóa | Kết quả, loại MFA, mã lỗi | Không ghi giá trị OTP đã nhập |
| `auth.mfa.verified` | Bước MFA được kiểm chứng | Phương thức, policy version nếu cần | Chưa chắc session đã cấp |
| `auth.session.issued` | Session đã tạo thành công | Session **reference** không phải token, loại phiên | Không log cookie/access token |
| `auth.login.succeeded` | Hoàn tất yêu cầu xác thực và cấp quyền | Subject ref, assurance level, flow ID | Không đồng nghĩa tài khoản không có rủi ro |
| `auth.session.revoked` | Session bị thu hồi/đăng xuất bảo mật | Session reference, initiator, reason | Không log secret session |
| `auth.password.rehash_completed` | Hash được nâng cost/thuật toán sau verify hợp lệ | Nhóm thuật toán cũ/mới, policy version, outcome | Không log PHC/bcrypt hash, salt hay mật khẩu |
| `auth.credentials.changed` | Đổi/reset phương tiện xác thực | Actor ref, target ref, nguồn xác thực, outcome | Không log mật khẩu mới/cũ hoặc reset token |
| `auth.audit.delivery_failed` | Pipeline audit lỗi/buffer đầy | Số lượng lỗi, sink ID/queue depth | Không nhét bản ghi bị lỗi vào log public |

**Không cần tạo mọi event trên mọi đường**. Hãy chọn event contract đáp ứng khả năng điều tra, giới hạn mức chi tiết để tránh gây quá tải. Chẳng hạn một login có thể có `started`, `factor.verified`, `mfa.challenge_issued`, `mfa.verified`, `session.issued` và `succeeded`. Cần có **flow ID chung** để nối các bước, không suy rằng mọi event đều độc lập là sáu lần đăng nhập.

### 4.1. Mã nguyên nhân: nội bộ và thông điệp công khai

API có thể trả cùng một thông điệp:

```text
Đăng nhập không thành công. Vui lòng kiểm tra thông tin và thử lại.
```

Trong audit **được phân quyền**, mã nguyên nhân có thể chi tiết hơn: `invalid_credentials`, `policy_denied`, `mfa_failed`, `throttled`, `session_issue_error`. Cần đánh giá việc phân biệt `unknown_account` và `wrong_password`: thông tin này có thể hữu ích để phòng vệ nhưng cũng có thể làm lộ tập tài khoản nếu hệ thống audit hoặc dashboard bị chia sẻ không phù hợp.

**Không đưa mã nguyên nhân nội bộ nhạy cảm ra response cho người dùng chưa xác thực**. Cũng không đặt `reason=invalid_password` vào một trường mà người dùng tự xem công khai nếu nó làm lộ trạng thái tài khoản.

## 5. Thiết kế schema một audit event

Một schema nhỏ, có version và áp dụng từ server thường tốt hơn log tự do theo câu văn. Ví dụ JSON dưới đây là **dữ liệu giả** và được làm gọn cho mục đích học tập:

```json
{
  "schema_version": 1,
  "event_id": "c9e96ac1-63f5-4c14-b21c-4c9fed4a89da",
  "occurred_at": "2026-11-29T09:00:10.100Z",
  "event_type": "auth.login.failed",
  "flow_id": "d18a0dc3-52e7-405d-9b8d-6a6b884dd909",
  "service": "identity-api",
  "environment": "production",
  "actor_type": "unauthenticated_client",
  "account_ref": null,
  "identifier_ref": "hmac-v2:5f8d0f0b2a1c",
  "auth_method": "password",
  "auth_stage": "primary_factor",
  "outcome": "denied",
  "reason_code": "invalid_credentials",
  "network_region": "unknown",
  "risk_flags": ["rate_observed"],
  "policy_version": "login-policy-v4"
}
```

Chuỗi `identifier_ref` ở ví dụ chỉ là **minh họa hình dạng** chứ không phải HMAC thực đã tính; trường này có thể được dùng để nối các lần thử cùng identifier mà không lưu email/tên đăng nhập rõ. Trong hệ thống thật, cần dùng **HMAC có khóa bí mật được quản lý**, không dùng SHA-256 đơn thuần của email vì identifier có không gian đoán nhỏ.

| Trường | Mục đích | Quy tắc |
| --- | --- | --- |
| `schema_version` | Đảm bảo bộ phân tích biết cấu trúc event | Thay schema có kiểm soát, hỗ trợ backward compatibility |
| `event_id` | Nhận diện duy nhất để loại trùng | Tạo ở nguồn phát; không sử dụng như token đăng nhập |
| `occurred_at` | Thời điểm sự kiện xảy ra | Dùng UTC ISO 8601/RFC 3339 và đồng bộ đồng hồ |
| `received_at` (collector) | Thời điểm pipeline nhận sự kiện | Cho phép phát hiện chậm/trễ và sai lệch thời gian |
| `event_type` | Loại hành động | Chỉ chấp nhận từ danh sách server-side |
| `flow_id` | Liên kết các bước cùng một lần đăng nhập | Sinh bằng CSPRNG/UUID và chuyển nội bộ có kiểm soát |
| `account_ref` | Định danh nội bộ khi đã xác định tài khoản | Xem như dữ liệu có khả năng nhận diện; phân quyền |
| `identifier_ref` | Nhóm thử đăng nhập khi account chưa được xác định | HMAC có khóa, phiên bản khóa và retention rõ ràng |
| `auth_stage`/`outcome` | Biết bước nào hoàn tất hoặc thất bại | Không nhầm `password_verified` với `login_success` |
| `reason_code` | Điều tra/rule detection | Enum nội bộ, không lấy thông điệp lỗi raw từ exception |
| `source network` | Phát hiện bùng nổ từ nguồn truy cập | Chỉ dùng IP từ proxy tin cậy; giảm thiểu, bảo vệ theo chính sách |
| `risk_flags` | Giải thích quyết định kiểm soát | Chỉ dùng tín hiệu có nguồn rõ và phạm vi công khai phù hợp |

### 5.1. Timestamp, flow ID và tính thứ tự

**Thời gian sự kiện** (`occurred_at`) và **thời gian collector nhận** (`received_at`) không giống nhau khi queue bị chậm hoặc offline. Nên dùng UTC, đồng bộ clock, quan sát clock skew, bổ sung ID/sequence nội bộ khi cần xác định thứ tự. Không coi thứ tự đến của message queue là thứ tự chắc chắn của hoạt động khi có retry, nhiều partition hoặc nhiều node.

`flow_id` là một định danh tương quan cho **một luồng đăng nhập**. Một request retry có thể có request ID mới nhưng phải có chính sách rõ ràng về việc có cùng flow hay là lần thử mới. Không dùng địa chỉ email hay session token làm flow ID. `trace_id` có thể kèm theo nhưng phải được bảo vệ trước việc client tự giả mạo nếu nó được dùng làm khóa điều tra.

### 5.2. Subject và actor là hai vai trò khác nhau

- **Actor:** ai/hệ thống nào khởi phát hành động — người dùng, nhân viên hỗ trợ, tác vụ tự động hay một client.
- **Subject/target:** tài khoản hoặc session đang được tác động.

Trong login thất bại, actor **chưa được xác thực**, vì vậy không được xem tên đăng nhập do request cung cấp là bằng chứng “người này đã thực hiện hành động”. Với đổi mật khẩu bởi nhân viên hỗ trợ, cần phân biệt **actor nội bộ** và **account bị thay đổi**; hai trường không thể thay thế cho nhau.

## 6. Những dữ liệu tuyệt đối không nên đưa vào audit

Audit là kho dữ liệu có thể được truy vấn rộng hơn DB xác thực; càng nhiều người hoặc hệ thống được đọc thì hậu quả lộ bí mật càng lớn. Không sao chép payload đăng nhập nguyên văn.

| Dữ liệu | Vì sao không log | Thay thế phù hợp |
| --- | --- | --- |
| Mật khẩu người dùng nhập, mật khẩu cũ/mới | Lộ ngay bí mật; vi phạm nguyên tắc password hashing | `auth_method=password`, outcome |
| Password hash: bcrypt, PHC Argon2id, PBKDF2 verifier | Bị lộ sẽ hỗ trợ dò đoán ngoại tuyến | Tên thuật toán hoặc policy version ở mức cần thiết |
| Salt/pepper bytes, HMAC key, KMS secret | Không cần cho điều tra, tăng nguy cơ lộ khóa | Key **ID** không bí mật nếu cần |
| OTP/TOTP, backup code, recovery token, magic link | Có thể bị tái sử dụng hoặc dùng chiếm tài khoản | Loại yếu tố, challenge ref vô hại |
| Cookie, session ID bí mật, access/refresh token | Có thể cho phép chiếm phiên | Session **reference** riêng không có quyền truy cập |
| Full Authorization header, full request body | Dễ chứa token/mật khẩu và dữ liệu cá nhân | Trường được allowlist |
| Stack trace có raw arguments | Có thể mang bí mật hoặc PII | Error category, internal error ID được kiểm soát |
| Email, số điện thoại, IP nguyên dạng trong mọi trường hợp | Dữ liệu cá nhân cần kiểm soát theo mục đích | ID nội bộ, keyed pseudonym, vùng mạng/nhóm IP khi phù hợp |
| User-Agent, referrer hoặc identifier raw không được làm sạch | Có thể chứa dữ liệu độc hại, CRLF hoặc PII | Chuẩn hóa/giới hạn chiều dài, enum hoặc fingerprint có kiểm soát |

**Không phải mọi IP hoặc account ID đều bị cấm tuyệt đối trong tất cả hệ thống audit.** Có những nhu cầu điều tra bảo mật chính đáng để giữ IP nguồn, user-agent hoặc account ID dưới quyền truy cập nghiêm ngặt. Cần **lý do sử dụng, retention, phân quyền, mức chi tiết và kiểm soát truy xuất** rõ ràng. Một địa chỉ IP có thể là dữ liệu cá nhân; việc băm IP hoặc email **không tự động biến chúng thành vô danh**, đặc biệt nếu còn có thể liên kết hoặc dò đoán.

### 6.1. Không dùng SHA-256(email) để giả danh một cách ngây thơ

Danh sách email/tên người dùng có thể đoán được. Nếu lưu `SHA256(lowercase(email))`, một người có bảng email ứng viên có thể tự tính và đối chiếu. Khi cần nối các lần thử mà không lưu identifier rõ, có thể dùng:

```text
identifier_ref = HMAC-SHA-256(
    key = audit_pseudonymization_key,
    message = canonical_login_identifier
)
```

Khóa phải được quản lý ngoài kho audit, có quyền truy cập tối thiểu và lịch luân chuyển. **HMAC cũng chỉ là giả danh (pseudonymization), không phải ẩn danh tuyệt đối**. Nếu dùng cùng khóa lâu dài, các event vẫn liên kết được; nếu đổi khóa, cần có quy tắc version/retention để tránh phá các cuộc điều tra đang diễn ra.

Chuẩn hóa `canonical_login_identifier` phải **đúng quy tắc identity service đã dùng để lookup**. Không tự `lowercase`, xóa dấu, bỏ ký tự Unicode hoặc cắt identifier ở riêng pipeline audit nếu điều đó thay đổi ý nghĩa tài khoản. Không bao giờ dùng HMAC audit để **xác minh mật khẩu** thay cho password KDF.

### 6.2. Nguồn địa chỉ IP phải đáng tin

Trong kiến trúc có reverse proxy/CDN, một giá trị `X-Forwarded-For` do client tùy ý gửi có thể bị giả mạo nếu proxy chain không được cấu hình đúng. Đối với detection, hãy lấy IP từ **nguồn mạng hoặc proxy đã được tin cậy**, biết đúng hop, sau đó áp dụng chính sách giảm thiểu dữ liệu (ví dụ vùng mạng hoặc phân đoạn địa chỉ phù hợp). Không quyết định khóa tài khoản chỉ từ một IP vì NAT, VPN, mạng di động và proxy doanh nghiệp có thể đại diện cho rất nhiều người.

## 7. Ví dụ Python: structured audit event không chứa bí mật

Đây là ví dụ **chuẩn hóa và dựng sự kiện**, không phải một dịch vụ audit hoàn chỉnh. Thư viện chuẩn dùng `uuid`, `datetime`, `hmac`, `hashlib`; audit collector/storage trong production cần được cấu hình riêng. Việc dựng event được tách khỏi việc thực hiện KDF và quản lý session.

```python
from datetime import datetime, timezone
import hashlib
import hmac
import uuid

# Khóa này phải được inject từ secret manager/KMS, không hardcode.
# Giá trị giả để mô tả contract của hàm, không phải khóa production.
DEMO_KEY = b"replace-with-a-secret-managed-audit-key"

EVENT_TYPES = {
    "auth.login.started",
    "auth.login.failed",
    "auth.login.error",
    "auth.login.throttled",
    "auth.factor.verified",
    "auth.mfa.challenge_issued",
    "auth.mfa.failed",
    "auth.mfa.verified",
    "auth.session.issued",
    "auth.login.succeeded",
    "auth.session.revoked",
    "auth.password.rehash_completed",
    "auth.credentials.changed",
    "auth.audit.delivery_failed",
}

OUTCOMES = {"started", "denied", "allowed", "completed"}
REASON_CODES = {
    "none",
    "invalid_credentials",
    "policy_denied",
    "throttled",
    "mfa_failed",
    "session_issue_error",
}


def pseudonymize_identifier(canonical_id: str, secret_key: bytes) -> str:
    """canonical_id đã do identity service chuẩn hóa giống lookup."""
    tag = hmac.new(
        secret_key, canonical_id.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return "audit-key-v1:" + tag


def new_login_event(
    *,
    event_type: str,
    flow_id: str,
    outcome: str,
    reason_code: str,
    identifier_ref: str | None,
    account_ref: str | None,
) -> dict:
    if event_type not in EVENT_TYPES:
        raise ValueError("event type không được phép")
    if outcome not in OUTCOMES or reason_code not in REASON_CODES:
        raise ValueError("outcome/reason code không được phép")

    # flow_id/account_ref phải được tạo/kiểm soát bởi service đáng tin.
    # Không đính kèm request body, mật khẩu, hash, cookie hay OTP.
    return {
        "schema_version": 1,
        "event_id": str(uuid.uuid4()),
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "flow_id": flow_id,
        "service": "identity-api",
        "identifier_ref": identifier_ref,
        "account_ref": account_ref,
        "auth_method": "password",
        "outcome": outcome,
        "reason_code": reason_code,
    }


# Test với identifier giả, đã được identity service chuẩn hóa.
flow = str(uuid.uuid4())
identifier_ref = pseudonymize_identifier(
    "demo@example.invalid", DEMO_KEY
)
event = new_login_event(
    event_type="auth.login.failed",
    flow_id=flow,
    outcome="denied",
    reason_code="invalid_credentials",
    identifier_ref=identifier_ref,
    account_ref=None,
)

assert event["event_type"] == "auth.login.failed"
assert event["identifier_ref"].startswith("audit-key-v1:")
assert "password" not in event
assert "password_hash" not in event
```

**Giới hạn có chủ ý của ví dụ:**

1. `DEMO_KEY` chỉ là khóa giả trong tài liệu. Production phải lấy khóa từ secret manager/KMS, có key ID/version và chính sách luân chuyển.
2. `str | None` cần Python 3.10+; điều chỉnh cú pháp type hint cho runtime cũ nếu cần.
3. Hàm minh họa **tạo cấu trúc event**, chưa bảo đảm event được ghi bền vững hoặc gửi đến collector. Không gọi `print(event)` rồi xem stdout như audit store đáng tin cậy.
4. `flow_id`, `account_ref`, `identifier_ref` trong code được giả định đã qua bước kiểm tra và nguồn tin cậy. Tại boundary thực tế phải giới hạn độ dài/ký tự và tránh chèn ký tự điều khiển.
5. Nếu phải ghi thêm network/device/risk metadata, chỉ dùng **trường allowlist đã được chuẩn hóa**, không gộp tùy ý mọi header vào event.
6. Việc audit có dữ liệu giả danh không tự cho phép truy cập tự do; các event vẫn có thể liên kết với cá nhân.

### 7.1. Audit và việc tạo session cần có ranh giới giao dịch

Ví dụ **mã giả**, không phải một framework đăng nhập hoàn chỉnh:

```text
flow_id = generate_server_flow_id()
emit(auth.login.started, flow_id)

if throttled_by_policy:
    emit(auth.login.throttled, flow_id, reason="throttled")
    deny_login()

record = lookup_account(canonical_identifier)
verifier = record.password_hash if record else DUMMY_VERIFIER
password_ok = verify_password_using_stored_kdf(verifier, candidate)

if not record or not password_ok or not account_allowed(record):
    emit(auth.login.failed, flow_id, reason="invalid_credentials")
    deny_login()

emit(auth.factor.verified, flow_id, method="password")
if additional_factor_required(record):
    challenge = issue_mfa_challenge_without_logging_code()
    emit(auth.mfa.challenge_issued, flow_id, ref=challenge.safe_ref)
    # Luồng tạm dừng qua request/callback khác cho đến khi thử thách được verify.
    mfa_ok = await_verified_mfa_completion(challenge, record, flow_id)
    if not mfa_ok:
        emit(auth.mfa.failed, flow_id, reason="mfa_failed")
        deny_login()
    emit(auth.mfa.verified, flow_id)

session_ref = create_and_commit_session(record)
if session_ref is None:
    emit(auth.login.error, flow_id, reason="session_issue_error")
    deny_login()
emit(auth.session.issued, flow_id, session_ref=session_ref)
emit(auth.login.succeeded, flow_id)
return_session_secret_to_client_without_logging_it()
```

Nhánh `DUMMY_VERIFIER` là kỹ thuật tùy chọn để giảm khác biệt thời gian giữa tài khoản không tồn tại và mật khẩu sai, **không thay thế rate limiting** và có chi phí CPU/RAM. Luồng MFA thực tế thường tách thành nhiều request/callback, cần lưu trạng thái challenge an toàn và tương quan bằng flow ID được kiểm soát. **Không dùng đoạn mã giả làm đường đăng nhập trực tiếp**.

Khi gặp Argon2id, bcrypt hoặc PBKDF2 legacy, verifier phải đọc **thuật toán/salt/cost đã lưu**. Audit có thể phát sự kiện nâng cấp hash **sau khi xác minh thành công**, nhưng không được lưu mật khẩu, salt hoặc giá trị hash đã tính vào event.

## 8. Đảm bảo audit event đáng tin và không bị mất

Trong hệ thống phân tán, **gọi hàm `emit()` không đồng nghĩa event chắc chắn đã được lưu**. Collector có thể lỗi, network có thể chia cắt, service có thể crash sau khi session được cấp, queue có thể ghi trùng hoặc giao event sai thứ tự.

### 8.1. Đường phát sự kiện và các điểm lỗi

```mermaid
flowchart LR
    A["Identity service"] --> B["Durable outbox/buffer"]
    B --> C["Transport bảo mật"]
    C --> D["Collector"]
    D --> E["Audit store append-only / hạn chế sửa"]
    E --> F["Detection, truy vấn điều tra"]
    B --> G["Retry có giới hạn + theo dõi backlog"]
    G --> C
```

Một kiến trúc có thể dùng **transactional outbox** khi event audit bắt buộc gắn với thay đổi dữ liệu trong cùng database transaction (ví dụ cấp một loại session được persist hoặc thay đổi thông tin xác thực). Nhờ đó, việc ghi trạng thái và ghi outbox xảy ra **nguyên tử**; worker khác chuyển event đi sau commit.

**Nhưng outbox không phải phép màu exactly-once**: transport có thể phát trùng, collector có thể nhận lại. Cần `event_id` duy nhất, **deduplication/idempotency**, retry có backoff, kiểm soát poison message và giám sát backlog. Đối với login không ghi trạng thái trong cùng DB, có thể cần chiến lược durable event pipeline khác phù hợp kiến trúc.

### 8.2. Audit sink lỗi thì có từ chối đăng nhập không?

Không có đáp án duy nhất cho mọi hệ thống. Cần phân loại sự kiện và nghĩa vụ kinh doanh:

| Chính sách | Ưu điểm | Rủi ro và điều kiện |
| --- | --- | --- |
| **Fail closed** với thao tác bảo mật trọng yếu | Không cho tiếp tục khi thiếu bằng chứng audit bắt buộc | Audit outage có thể làm dịch vụ không sẵn sàng; phải có quy trình sự cố |
| **Cho tiếp tục với durable local/outbox buffer** | Duy trì login và chuyển audit sau | Cần bảo đảm buffer bền vững, theo dõi độ đầy, tránh mất event khi crash |
| **Best-effort cho telemetry phụ** | Không cản trở luồng chính vì metric/debug | Không phù hợp làm **bằng chứng audit duy nhất** nếu có yêu cầu độ tin cậy |

Quyết định phải được **phê duyệt theo threat model, mức quan trọng, yêu cầu pháp lý/hợp đồng và SLO**. Không im lặng bỏ event rồi vẫn đánh dấu pipeline “healthy”. Cũng không làm KDF nặng thêm không giới hạn chỉ vì cố retry audit trong request.

### 8.3. Tính toàn vẹn và chống sửa log

Các biện pháp có thể kết hợp:

- **Transport xác thực và mã hóa**, phân quyền dịch vụ nào được phát event vào chủ đề/bảng nào.
- **Storage append-only** về mặt quyền ứng dụng, tách vai trò ghi/đọc/quản trị, hạn chế xóa/sửa.
- Sử dụng **WORM/immutable retention** nếu môi trường hỗ trợ và chính sách yêu cầu.
- Ghi thời điểm collector nhận, ID/sequence, kiểm soát số event bị mất hoặc trùng.
- Lưu **digest/chữ ký hoặc chuỗi kiểm tra toàn vẹn** khi cần bằng chứng chống sửa; khóa HMAC/ký phải ở miền tin cậy tách khỏi kho log và có kế hoạch rotation.
- Gửi bản sao/bằng chứng ra hệ thống tập trung mà tài khoản ứng dụng không có quyền xóa.

**Một hash chain không tự bảo đảm log bất biến** nếu kẻ tấn công vừa sửa bản ghi vừa tính lại chain và có quyền truy cập cùng khóa/kho lưu. Cần phân tách quyền và nơi bảo vệ khóa/bằng chứng. Audit vẫn có thể thiếu sự kiện nếu nguồn phát bị chiếm **trước lúc tạo event**; độ tin cậy luôn có giới hạn.

## 9. Dùng audit để phát hiện tấn công đăng nhập

### 9.1. Các kiểu bất thường cần theo dõi

| Dấu hiệu | Cách đặt giả thuyết | Tránh kết luận vội |
| --- | --- | --- |
| Nhiều lần thất bại với **một account ref** | Đoán mật khẩu có mục tiêu | Người dùng quên mật khẩu cũng có thể gây nhiều lỗi |
| Một nguồn mạng thử **nhiều identifier** | Password spraying / username enumeration | Proxy/NAT doanh nghiệp có thể gộp nhiều người |
| Nhiều nguồn thử cùng identifier trong thời gian ngắn | Botnet hoặc credential stuffing phân tán | Cần phối hợp thiết bị, ASN, phiên và tín hiệu khác |
| Tỷ lệ `throttled` tăng đột biến | Có chiến dịch thử đoán hoặc cấu hình rate limit sai | Chính sách mới cũng có thể gây tăng |
| `factor.verified` nhưng MFA thất bại lặp lại | Có thể mật khẩu đúng nhưng yếu tố thứ hai chặn truy cập | Không mặc định đây là bằng chứng compromise |
| `login.succeeded` từ ngữ cảnh bất thường | Rủi ro chiếm tài khoản | Vị trí địa lý/IP thay đổi có thể do VPN hoặc đi lại |
| Nhiều lần `rehash_completed` thất bại | Lỗi nâng cấp hoặc xung đột ghi DB | Không đánh đồng với mật khẩu sai |
| Audit volume giảm về 0 trong khi login traffic vẫn cao | Có thể hỏng pipeline audit | Có thể do deploy, routing hoặc thay đổi tải; cần điều tra |

Đối với credential stuffing, một kẻ tấn công có thể biết sẵn mật khẩu đúng đã bị lộ nơi khác. **Hash cost cao không ngăn đăng nhập bằng mật khẩu đúng**; audit giúp phát hiện hành vi bất thường và đánh giá hiệu quả của MFA, rate limiting và cảnh báo người dùng.

### 9.2. Chỉ số và cảnh báo có ý nghĩa

- Số `auth.login.failed` theo cửa sổ thời gian, tài khoản giả danh và **nguồn mạng có độ tin cậy**.
- **Tỷ lệ** login thất bại/thành công theo ứng dụng, vùng hoạt động và phương thức xác thực, với ngưỡng linh hoạt theo baseline.
- Số flow bị chặn bởi `throttled` hoặc yêu cầu MFA bổ sung.
- Số `factor.verified` không tiếp tục đến `login.succeeded` trong TTL hợp lệ của flow.
- Tỷ lệ hash legacy đã được rehash, lỗi verify vì format/cost, độ trễ p95/p99 của KDF và tình trạng login queue.
- Độ trễ ingest audit, lượng event đang backlog, tỷ lệ duplicate và chênh lệch giữa **login traffic** với event count.

Ngưỡng cảnh báo phải được **đo và hiệu chỉnh** theo sản phẩm; ví dụ “10 lần sai mỗi phút” không phải quy tắc vạn năng. Tách cảnh báo điều tra khỏi **tự động khóa tài khoản**: khóa cứng do kẻ tấn công kích hoạt có thể gây DoS đối với người dùng hợp lệ. Kết hợp tín hiệu rủi ro, giới hạn thử và biện pháp xác thực mạnh.

### 9.3. Phân biệt password attack với DB leak

**Tấn công trực tuyến:** event xuất hiện tại API, rate limiting có thể giảm số lần thử và audit giúp quan sát hành vi.

**Tấn công ngoại tuyến:** nếu DB hash bị sao chép, kẻ tấn công tính ứng viên trên máy của họ; **không có một audit event login cho mỗi lần đoán ngoại tuyến**. Vì vậy audit đăng nhập phải được bổ sung bằng kiểm soát/giám sát truy cập DB và backup, password KDF có cost đủ cao, salt ngẫu nhiên, chính sách mật khẩu và ứng phó sự cố rò rỉ.

## 10. Bảo vệ riêng tư, quyền truy cập và retention

Audit đăng nhập chứa dữ liệu nhạy cảm về hành vi và có thể phản ánh địa chỉ mạng, lịch sinh hoạt, thiết bị hoặc danh tính. Cần nguyên tắc **thu thập tối thiểu theo mục đích**:

1. Định nghĩa *vì sao* cần một trường và ai được truy vấn trường đó.
2. Dùng ID nội bộ hoặc keyed pseudonym khi đủ đáp ứng mục tiêu, thay vì giữ dữ liệu rõ không cần thiết.
3. Phân quyền theo vai trò: đội vận hành chỉ cần số liệu tổng hợp, đội điều tra được cấp quyền chi tiết có kiểm soát và có audit của chính hoạt động truy vấn/xuất dữ liệu.
4. Mã hóa đường truyền và lưu trữ khi cần, tách khóa và secret manager khỏi audit DB.
5. Đặt retention phù hợp với yêu cầu hợp đồng/pháp luật/chính sách và nhu cầu điều tra; sau thời hạn áp dụng xóa/ẩn danh có kiểm soát.
6. Hạn chế export, chia sẻ sang môi trường phát triển hoặc công cụ analytics không đủ bảo vệ.
7. Có quy trình cho yêu cầu về quyền dữ liệu cá nhân nếu quy định áp dụng, cân đối với nghĩa vụ bảo toàn chứng cứ.

**Không có con số retention mặc định đúng cho mọi khu vực và loại hệ thống.** Thời gian lưu có thể khác với debug log, khác giữa sự kiện thành công, thất bại và thao tác quản trị. Đừng tự kéo dài thời hạn vô hạn chỉ vì chi phí lưu trữ rẻ.

### 10.1. Log injection và kiểm soát dữ liệu do client gửi

Tên đăng nhập, user-agent, URL, header và trường free-text có thể chứa newline, ký tự điều khiển hoặc payload khiến log dạng text bị giả mạo nhiều dòng. Dùng **structured logging**, JSON serialization của thư viện uy tín, giới hạn độ dài, sanitize/allowlist đầu vào, và không ghép chuỗi như:

```text
INSECURE:
log("login failed: " + raw_username + " " + raw_user_agent)
```

Đừng dùng exception message hoặc SQL error raw làm `reason_code`. Các mã lỗi phải thuộc tập giá trị đã biết; chi tiết debug cần đi qua kênh riêng, không kèm bí mật.

## 11. Kiểm thử audit end-to-end

Kiểm thử không dừng ở việc “event đã được in ra console”. Cần kiểm chứng đúng **ngữ nghĩa, riêng tư và độ tin cậy** qua các tình huống:

| Kịch bản | Audit mong đợi | Điều phải kiểm tra |
| --- | --- | --- |
| Mật khẩu sai với user tồn tại | `auth.login.failed` | Không có `login.succeeded`, không log password/hash |
| Username không tồn tại | Event thất bại theo chính sách | Response không tự tiết lộ user tồn tại; identifier được giả danh nếu cần |
| Đúng mật khẩu nhưng MFA sai | `factor.verified`, `mfa.failed` | **Không** xuất hiện `login.succeeded` hoặc session issued |
| Đúng mật khẩu và MFA, tạo session thành công | Event từng bước và `login.succeeded` | Các event cùng flow ID, session secret không xuất hiện |
| Đúng mật khẩu nhưng DB/session store lỗi | `auth.login.error` hoặc event tương đương | Không báo success khi chưa cấp session |
| Bị rate limit trước verify | `auth.login.throttled` | Không cần tính KDF nếu chính sách chặn sớm; tránh lộ dữ liệu account |
| Hash hỏng hoặc cost vượt ngưỡng | Mã lỗi nội bộ phù hợp | Fail closed, không cấp phát CPU/RAM bất thường, không log PHC |
| Rehash bcrypt/PBKDF2 sang Argon2id | `auth.password.rehash_completed` sau verify đúng | Chỉ tên thuật toán/policy; không log hash, salt |
| Hai request đổi mật khẩu/rehash đồng thời | Event xung đột có kiểm soát | Không ghi đè mật khẩu mới, không báo sự kiện rehash thành công giả |
| Collector mất kết nối | Outbox/buffer/retry/cảnh báo theo chính sách | Không mất sự kiện âm thầm; phân biệt pending với delivered |
| Queue giao trùng hoặc sai thứ tự | Cùng event ID được deduplicate | Thứ tự tái dựng từ timestamp/sequence có cảnh báo |
| Nhiều request login phân tán | Chỉ số/cảnh báo theo nguồn và subject ref | Giới hạn noise, không vô tình khóa hàng loạt |
| Header có newline/ký tự đặc biệt | Event có cấu trúc và field được làm sạch | Không tạo dòng log giả hoặc phá parser |
| Thay đổi schema v1 → v2 | Consumer đọc tương thích hoặc chuyển đổi | Không mất các field phục vụ điều tra |

### 11.1. Một phép kiểm tra bất biến hữu ích

Trong integration test, sau một flow chỉ **verify được mật khẩu nhưng MFA thất bại**, có thể đặt các bất biến:

```text
exists(auth.factor.verified, flow_id) == true
exists(auth.mfa.failed, flow_id) == true
exists(auth.session.issued, flow_id) == false
exists(auth.login.succeeded, flow_id) == false
```

Khi thử điều kiện trên với sink bất đồng bộ, test phải **đợi hệ thống ingest đạt trạng thái phù hợp có timeout**; không dùng thứ tự thời gian rất ngắn để tuyên bố event bị mất. Cũng cần test một luồng thành công sau khi session đã commit để chắc `login.succeeded` không được phát quá sớm.

### 11.2. Kiểm tra độ bao phủ và tính nhất quán

So sánh số lượng login request và số event theo từng dịch vụ, kiểm tra sự kiện thiếu flow ID, duplicate event ID, event có trạng thái mâu thuẫn, backlog tăng kéo dài và sự kiện đến quá muộn. Không mặc định tỉ lệ phải là 1:1 vì một flow có thể gồm nhiều event và một số request bị chặn trước khi vào tầng xác thực — điều quan trọng là **hợp đồng event được định nghĩa rõ**.

## 12. Những lỗi thiết kế thường gặp

| Sai lầm | Cách làm đúng |
| --- | --- |
| Log “login success” ngay khi `PasswordHasher.verify()` trả True | Chỉ báo success sau các yếu tố/policy/session bắt buộc đã hoàn tất |
| Ghi raw request body để điều tra dễ | Dùng field allowlist, không lưu mật khẩu/OTP/token |
| Ghi toàn bộ bcrypt/PHC Argon2id hash trong audit | Chỉ lưu algorithm/policy info khi thực sự cần, không tạo bản sao verifier |
| Dùng `SHA256(email)` và coi như dữ liệu vô danh | Cân nhắc HMAC có key, đánh giá khả năng liên kết và chính sách dữ liệu |
| Xem IP từ `X-Forwarded-For` client là địa chỉ thật | Chỉ tin header được proxy đáng tin thiết lập theo chuỗi hop đã cấu hình |
| Lưu mỗi dòng log text `user login failed` | Dùng schema/version/event ID/flow ID/outcome rõ ràng |
| Cứ `emit()` là coi audit đã ghi bền vững | Có outbox/queue/retry/dedup/metric theo yêu cầu độ tin cậy |
| Dùng retry vô hạn trong request login | Giới hạn tải, durable buffer, circuit breaker và chính sách lỗi được phê duyệt |
| Chuỗi hash bị lộ thì audit login sẽ ghi nhận kẻ tấn công đoán | Dò ngoại tuyến không đi qua login API; cần giám sát DB/backup |
| Tất cả từ một IP đều là bot | NAT, proxy, mạng di động dùng chung IP; cần kết hợp nhiều tín hiệu |
| Tăng rate-limit quá mạnh và khóa mọi account bị thử | Có thể bị lạm dụng gây khóa tài khoản; thiết kế defense theo rủi ro |
| Lưu audit mãi mãi cho “an toàn” | Retention theo mục đích/quy định và kiểm soát dữ liệu cá nhân |
| Log lỗi bằng string do user kiểm soát | Structured logging, enum mã lỗi, giới hạn/sanitize |
| Một hash chain tự bảo đảm không ai sửa event | Phải tách quyền, khóa và nơi lưu bằng chứng; có thể vẫn mất event ở nguồn |

## 13. Bài tập thực hành và hướng giải

### Bài 1 — Khi nào login thực sự thành công?

**Đề:** Một API verify mật khẩu đúng, phát `auth.login.succeeded`, sau đó bắt đầu MFA. Người dùng nhập OTP sai. Điều gì sai trong audit?

**Hướng giải:** Event success được phát **quá sớm**. Chỉ ghi `auth.factor.verified` sau khi password đúng; ghi `auth.mfa.failed` khi OTP sai; không có `auth.session.issued` hoặc `auth.login.succeeded`.

### Bài 2 — Dữ liệu nào tuyệt đối cần loại bỏ?

**Đề:** Log JSON chứa `email`, `password`, `argon2_phc`, `otp`, `ip`, `flow_id` và `result`. Hãy phân loại.

**Hướng giải:** **Không log** `password`, `argon2_phc`, `otp`; email/IP là dữ liệu nhận diện cần đánh giá mục đích, phân quyền và giảm thiểu hoặc giả danh; `flow_id` server-generated và `result` enum phù hợp là trường audit hữu ích. Không lưu toàn bộ request JSON.

### Bài 3 — Tại sao `SHA256(email)` chưa đủ bảo vệ riêng tư?

**Đề:** Một nhóm thay email rõ bằng SHA-256 của email rồi công bố bảng audit rộng rãi. Có thể xem email đã được ẩn danh hoàn toàn không?

**Hướng giải:** Không. Email có thể đoán và tính SHA-256 hàng loạt để đối chiếu. Nếu cần nối sự kiện mà tránh email rõ, cân nhắc **HMAC có khóa bí mật**, quản lý key version, retention và phân quyền; kết quả vẫn là dữ liệu có khả năng liên kết.

### Bài 4 — Event bị giao hai lần

**Đề:** Service phát event, collector ghi thành công nhưng ACK bị mất. Service retry và collector nhận lại cùng event. Cần xử lý thế nào?

**Hướng giải:** Dùng `event_id` cố định xuyên suốt retry, deduplicate/idempotent insert phía sink, metric duplicate và theo dõi retry. Không giả định queue bảo đảm exactly-once trong mọi trường hợp.

### Bài 5 — Audit sink ngừng hoạt động

**Đề:** Login thành công nhưng collector tạm mất kết nối. Có nên lập tức bỏ mọi log và trả success như bình thường?

**Hướng giải:** Không có quy tắc duy nhất cho mọi hệ thống; **không được im lặng bỏ event nếu audit là yêu cầu bắt buộc**. Cân nhắc transactional outbox/durable buffer, retry có giới hạn và cảnh báo; hành động trọng yếu có thể fail closed theo chính sách đã phê duyệt. Cần đánh đổi tính sẵn sàng và nghĩa vụ ghi bằng chứng.

### Bài 6 — Có phải tấn công brute force?

**Đề:** Nhiều lần login sai từ cùng một IP vào nhiều tài khoản. Hệ thống định khóa mọi tài khoản được thử và ghi là “đã bị xâm nhập”.

**Hướng giải:** Đây là **tín hiệu cần điều tra**, không tự chứng minh compromise. IP có thể là NAT/proxy chung và kẻ tấn công có thể cố gây khóa tài khoản. Kết hợp tốc độ, pattern identifier, MFA, known device, ASN, kết quả đăng nhập và risk policy; dùng throttling hợp lý.

### Bài 7 — Vì sao không có event khi DB hash bị dò ngoại tuyến?

**Đề:** DB chứa bcrypt hash bị sao chép, nhưng audit login không ghi thêm lần thất bại nào. Điều đó có chứng minh không ai thử đoán mật khẩu không?

**Hướng giải:** **Không.** Kẻ tấn công có thể thử hash ngoại tuyến, ngoài API. Cần kiểm soát và audit quyền truy cập DB/backup, chọn KDF/cost phù hợp, salt riêng và có quy trình phản ứng sự cố.

### Bài 8 — Thao tác rehash nên log gì?

**Đề:** Sau khi verify bcrypt cũ, dịch vụ rehash sang Argon2id. Một lập trình viên muốn log cả chuỗi bcrypt cũ lẫn PHC mới để chứng minh thành công.

**Hướng giải:** Không log verifier. Event có thể ghi `auth.password.rehash_completed`, `from_algorithm=bcrypt`, `to_algorithm=argon2id`, `policy_version`, `flow_id`, outcome và account ref được phân quyền. Chỉ ghi thành công khi cập nhật DB đúng, không bị xung đột.

### Bài 9 — Điều tra sai do giờ và thứ tự

**Đề:** Event MFA được nhận trước event password verified do queue retry, nhưng `occurred_at` cho thấy password trước MFA. Audit có bị sai ngay không?

**Hướng giải:** Chưa chắc. Thứ tự **collector nhận** khác thứ tự sự kiện **xảy ra**. Dùng `occurred_at`, `received_at`, flow ID, sequence hoặc causal reference được kiểm soát; theo dõi clock skew và event trễ. Không dùng duy nhất thứ tự đến của queue để kết luận.

### Bài 10 — Kiểm thử rò rỉ thông tin vào log

**Đề:** Nhóm kiểm thử muốn chứng minh hệ thống không ghi password/OTP/token vào audit. Chỉ tìm trong một log file của ứng dụng có đủ không?

**Hướng giải:** Chưa đủ. Kiểm tra tất cả sink có liên quan — collector, queue, DLQ, trace, error tracker, backup, test fixtures — trên dữ liệu giả, kiểm soát lỗi/retry và các nhánh xác thực. Áp dụng field allowlist ở nguồn và kiểm tra quyền truy cập/retention.

## 14. Checklist triển khai audit đăng nhập

- [ ] Có taxonomy event và schema version dùng nhất quán giữa các service.
- [ ] `login.succeeded` chỉ được ghi sau khi **toàn bộ yếu tố và session bắt buộc** đã hoàn tất.
- [ ] Mỗi flow có ID tương quan server-generated; mỗi event có ID riêng để deduplicate.
- [ ] Có timestamp UTC, thời gian collector nhận và chính sách xác định thứ tự/trễ khi cần.
- [ ] Không ghi mật khẩu, verifier bcrypt/PHC/PBKDF2, salt/pepper, OTP, reset token, session cookie hoặc access token.
- [ ] Các trường nhận diện (account ID, IP, email, user-agent) được giảm thiểu, phân quyền và retention theo mục đích.
- [ ] Identifier giả danh sử dụng keyed HMAC khi phù hợp, không lạm dụng hash không khóa hay tuyên bố ẩn danh tuyệt đối.
- [ ] Địa chỉ mạng chỉ lấy qua tầng proxy đã được tin cậy; không tin header client tự gửi.
- [ ] Event type/reason/outcome dùng enum được allowlist; không nhúng raw request/exception tự do.
- [ ] Có đường phát event đáng tin cậy, phát hiện sink lỗi, retry/backpressure/dedup theo chính sách.
- [ ] Audit store được tách quyền đọc/ghi, bảo vệ truyền và lưu; có chiến lược chống sửa/chống xóa phù hợp.
- [ ] Có giám sát tỷ lệ audit event, backlog, độ trễ ingest, lỗi không ghi được, duplicate và dấu hiệu bất thường login.
- [ ] Luồng rehash KDF cũ → mới có event outcome **không chứa hash thật**; không ghi success nếu DB CAS thất bại.
- [ ] Có rate limiting, MFA/passkeys, chống credential stuffing và giám sát DB/backup song song với audit login.
- [ ] Có integration test cho login sai, MFA sai, success, session error, throttling, collector outage, retry và concurrent update.
- [ ] Thời gian lưu, quyền export và quy trình điều tra đáp ứng chính sách/quy định hiện hành.

**Tiêu chí hoàn thành:** Bạn thiết kế được **audit đăng nhập theo sự kiện**, phân biệt các trạng thái mật khẩu/MFA/session, ghi đủ thông tin để truy vết và cảnh báo nhưng **không làm lộ bí mật xác thực**; đồng thời hiểu giới hạn của audit trước dò đoán ngoại tuyến, cách đảm bảo độ tin cậy của pipeline và cách sử dụng dữ liệu audit để bảo vệ luồng đăng nhập an toàn.

### Tài liệu tham khảo

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): các trường sự kiện bảo mật, dữ liệu không nên log, tính toàn vẹn, bảo vệ log và xử lý input không tin cậy.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực nhiều bước, phản hồi lỗi chung, giảm user enumeration và bảo vệ đăng nhập.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, PBKDF2, salt, pepper, chi phí tính toán và nâng cấp hash.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): nguyên tắc kiểm chứng danh tính, cơ chế xác thực và vòng đời phiên.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): tổ chức thu thập, phân tích, bảo vệ và lưu giữ log bảo mật.
- [MITRE ATT&CK — Brute Force (T1110)](https://attack.mitre.org/techniques/T1110/): nhận diện hành vi đoán mật khẩu và các dạng password spraying/credential stuffing.
