# Telemetry không chứa secret: quan sát hệ thống xác thực mà không làm lộ credential

## 1. Vì sao telemetry phải được thiết kế để không chứa secret?

Trong chương **Log và telemetry**, bài **“Telemetry không chứa secret”** hướng dẫn cách thu thập log, metrics, traces và sự kiện bảo mật để vận hành dịch vụ xác thực mà không biến hệ thống quan sát thành một kho credential thứ hai.

Module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** tập trung vào việc lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, sử dụng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Những thao tác này cần dữ liệu đầu vào nhạy cảm trong runtime. Nếu ứng dụng ghi request body, exception, header, local variables hoặc object người dùng vào telemetry, password và token có thể rời khỏi ranh giới bảo vệ của Auth service.

Ví dụ, endpoint POST /auth/login nhận password qua TLS, đọc password hash từ database, chạy Argon2id verify rồi phát session. Một dòng debug như “login request = request.json” có thể ghi password nguyên văn. Một APM agent tự thu request body hoặc exception locals cũng có thể làm điều tương tự dù code không có lệnh log password.

**Telemetry an toàn không phải là “xóa chữ password khỏi log sau khi đã ghi”.** Cần thiết kế event chỉ chứa những trường được cho phép ngay từ nguồn, kiểm soát các SDK/agent tự động thu dữ liệu và kiểm thử mọi đường export.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện password, password hash, token, pepper, key và dữ liệu định danh cần bảo vệ.
2. Phân biệt log, metrics, traces, audit events, crash reports và session replay.
3. Thiết kế event schema theo **allowlist** thay vì serialize toàn bộ request rồi blacklist.
4. Ghi nhận login success/failure, KDF latency, reset và MFA mà không đưa secret vào telemetry.
5. Hiểu rủi ro từ exception message, stack locals, headers, URL, baggage và ORM debug.
6. Dùng correlation ID ngẫu nhiên và metrics có cardinality được kiểm soát.
7. Tách telemetry vận hành khỏi security audit có yêu cầu truy vết tài khoản.
8. Cấu hình APM/OpenTelemetry và SDK để loại request body, credentials, locals và session replay nhạy cảm.
9. Kiểm thử bằng secret giả lập, canary và kiểm tra outbound payload.
10. Bảo vệ chính kho telemetry bằng phân quyền, mã hóa, retention, audit và incident response.

**Nguyên tắc:** chỉ thu dữ liệu cần để trả lời câu hỏi vận hành hoặc bảo mật cụ thể; không thu bí mật chỉ vì SDK có thể thu được.

## 2. Telemetry gồm những gì và mỗi loại có thể làm lộ gì?

| Loại dữ liệu | Mục đích chính | Ví dụ hữu ích | Nguy cơ secret |
|---|---|---|---|
| **Application logs** | Giải thích sự kiện trong code | AUTH_LOGIN_REJECTED, KDF_ERROR | Message, object serialization, request body, exception text |
| **Metrics** | Theo dõi số lượng, phân bố, xu hướng | Login failures, KDF latency p95, queue depth | Label chứa email, user ID, token hoặc hash tạo cardinality và rò rỉ |
| **Distributed traces** | Theo dõi request qua nhiều service | Span duration, dependency error | Attributes, baggage, URL, headers, SQL parameters |
| **Security audit events** | Ghi hành động cần truy vết | Password changed, MFA disabled, key rotated | Có thể chứa PII/token nếu schema không giới hạn |
| **Crash/error reports** | Điều tra exception và crash | Error class, stack summary, release | Exception message, locals, heap/core dump |
| **Session replay** | Tái hiện tương tác UI | Route, click, form flow | Password, OTP, recovery code, personal data trong DOM/state |
| **Profiling/diagnostics** | Tìm bottleneck và memory issue | CPU samples, allocation aggregates | Heap/object values, arguments, environment, process memory |

Không có loại telemetry nào tự động “an toàn”. Một metric counter với label email=user@example.com vẫn là nơi rò rỉ dữ liệu cá nhân. Một trace không chứa password nhưng có Authorization: Bearer token vẫn làm lộ quyền truy cập.

### 2.1. Phân biệt ba trạng thái dữ liệu

- **Secret nguyên bản:** password, OTP, reset token, API key, refresh token, signing key, pepper, plaintext DEK.
- **Credential verifier nhạy cảm:** password hash, salt/cost metadata đi cùng hash, token verifier, wrapped key. Salt thường không cần bí mật nhưng **full password hash vẫn nhạy cảm** vì có thể bị dò đoán ngoại tuyến.
- **Metadata có thể cho phép:** mã lỗi ổn định, phase, release, KDF profile ID, latency bucket, correlation ID độc lập — sau khi đánh giá privacy và cardinality.

Không đưa full encoded password hash vào log chỉ vì “đây không phải plaintext”. Khi hash database bị lộ, đối thủ có thể dùng salt/cost để thử từ điển ngoại tuyến. **Log không nên trở thành bản sao thứ hai của credential store.**

### 2.2. Ví dụ trường cần loại bỏ

~~~text
password
current_password
new_password
password_confirmation
otp
mfa_code
reset_token
magic_link
recovery_code
authorization
cookie
set-cookie
access_token
refresh_token
session_id
api_key
client_secret
pepper
private_key
database_url
password_hash
encoded_hash
wrapped_dek
~~~

Danh sách trên chỉ là điểm khởi đầu. Framework và domain có thể đặt tên khác như pwd, credential, auth_context, login_form, secret_value, token_response. Do đó **allowlist field** an toàn hơn việc chỉ tìm một vài tên phổ biến để redact.

## 3. Threat model: telemetry rời khỏi ranh giới nào?

Một luồng quan sát điển hình:

~~~mermaid
flowchart LR
    A["Browser / Mobile"]
    B["API Gateway"]
    C["Auth Service"]
    D["Credential DB"]
    E["Logger / APM SDK"]
    F["Collector / Agent"]
    G["Telemetry SaaS / Storage"]
    H["Dashboard / Alert / Export"]
    A --> B --> C
    C <--> D
    B -. "Access logs" .-> E
    C -. "App logs/traces" .-> E
    C -. "Crash / diagnostics" .-> E
    E --> F --> G --> H
~~~

Mỗi thành phần có thể tạo một bản sao dữ liệu:

- Gateway ghi URL, query string, headers hoặc request size.
- Framework ghi request body, validation errors hoặc object context.
- ORM ghi SQL và bind parameters.
- Auth service ghi exception hoặc login context.
- APM agent tự instrument HTTP/DB client.
- Collector bổ sung host/process metadata hoặc local variables.
- Vendor giữ event, backup, index và bản export.
- Dashboard, alert, ticket hoặc chatops bot nhân bản event sang nơi khác.

### 3.1. Các đối tượng có thể đọc telemetry

Threat model cần tính đến:

1. Nhân viên hỗ trợ có quyền xem dashboard lỗi nhưng không được đọc credential database.
2. Kỹ sư/vendor có quyền tải trace hoặc crash report.
3. Tài khoản telemetry bị chiếm hoặc public link bị chia sẻ.
4. Đối thủ xâm nhập bucket, collector, log pipeline hoặc backup.
5. Người có quyền trên máy host lấy agent buffer, spool file hoặc crash artifact.
6. Một công cụ phân tích/search/AI được kết nối để đọc nội dung event.

Một sự kiện có thể không nhạy cảm khi đứng riêng nhưng trở nên nhạy cảm khi kết hợp với IP, email, user ID, timestamp và hành vi đăng nhập. **Privacy và security cần được đánh giá trên cả tập dữ liệu**, không chỉ từng field.

### 3.2. Những câu hỏi cần trả lời

- Dữ liệu được tạo ở đâu: client, gateway, framework, service, DB driver, OS hay SDK?
- Ai có thể bổ sung context tự động?
- Những field nào được export ra ngoài process?
- Collector có spool cục bộ, retry queue hoặc dead-letter queue không?
- Vendor có backup/region replication/retention riêng không?
- Ai có quyền xem, download, query, share hoặc export?
- Khi xóa event, bản sao ở alert/ticket/backup có được xử lý không?

Không thể kết luận “telemetry không chứa secret” chỉ bằng cách tìm logger.info(password) trong source. Phải xem cả **SDK auto-capture và downstream pipeline**.

## 4. Allowlist schema: bắt đầu từ dữ liệu được phép

### 4.1. Blacklist dễ bỏ sót

Một cách làm yếu là serialize request rồi xóa một vài key:

~~~python
# MÃ GIẢ KHÔNG AN TOÀN
payload = request.json
payload.pop("password", None)
payload.pop("token", None)
logger.info("request=%s", payload)
~~~

Cách này có thể bỏ sót:

- new_password, currentPassword, pwd.
- Secret nằm sâu trong object lồng nhau.
- Header/cookie tự động được middleware thêm.
- Token trong query string hoặc URL.
- Exception/locals không nằm trong request.json.
- Trường mới được thêm trong một release sau.

**Allowlist** xây event từ những giá trị đã định nghĩa:

~~~json
{
  "event_code": "AUTH_LOGIN_REJECTED",
  "subsystem": "auth",
  "phase": "password_verification",
  "reason_code": "CREDENTIAL_MISMATCH",
  "kdf_profile": "argon2id-v3",
  "release": "auth-2026.11",
  "correlation_id": "random-independent-id"
}
~~~

Đây là event giả lập. Nó không có password, hash, email, username, raw IP, token hoặc request body. Các field có giá trị từ enum/constant được kiểm soát.

### 4.2. Thiết kế schema theo câu hỏi vận hành

| Câu hỏi | Field có thể dùng | Không cần thu |
|---|---|---|
| Login lỗi ở bước nào? | phase, reason_code | Password, username, body |
| KDF nào đang chậm? | kdf_profile, duration_bucket | Full encoded hash, salt, password |
| Queue có nghẽn? | queue_depth_bucket, wait_ms_bucket | Request object |
| Release nào phát sinh lỗi? | release, service_version | Environment dump |
| DB dependency lỗi? | dependency_code, error_class | SQL bind values, connection string |
| Reset flow lỗi? | recovery_phase, reason_code | Reset URL/token, email, OTP |
| MFA thất bại? | factor_type, outcome | TOTP code, recovery code, secret seed |
| Session issuance lỗi? | token_service_code | JWT, refresh token, cookie |

### 4.3. Tên field cũng cần ổn định

Ưu tiên enum nhỏ, tên rõ và có schema version. Không lấy nguyên chuỗi do người dùng gửi để làm reason_code, event_name, span_name hoặc metric label.

Một event có thể dùng reason_code=KDF_INTERNAL_ERROR; không nên dùng reason_code="Invalid password for alice@example.com". Field phải được kiểm tra cả **nội dung lẫn cardinality**, không chỉ tên.

### 4.4. Không để message tự do trở thành kho dữ liệu

Một message như “Login failed for user input” dễ đọc nhưng thường không cần thiết. Dùng event_code và field có cấu trúc giúp query, dashboard và kiểm thử dễ hơn, đồng thời tránh đưa dữ liệu đầu vào vào chuỗi.

Nếu cần thêm context cho điều tra, hãy thêm một **field có schema, owner, purpose, privacy classification và retention** đã được review. Không thêm extra=request hoặc debug_context=user như một đường tắt.

## 5. Ghi nhận login và password verification an toàn

### 5.1. Tách outcome xác thực khỏi lỗi hệ thống

Không nên ghi mọi trường hợp login thất bại thành một exception chung. Có thể phân loại nội bộ:

| Outcome nội bộ | Ý nghĩa | Telemetry phù hợp |
|---|---|---|
| CREDENTIAL_MISMATCH | Password ứng viên không khớp | Counter tổng hợp; không ghi password |
| ACCOUNT_POLICY_DENIED | Tài khoản khóa/disabled hoặc policy từ chối | Reason code theo policy; cân nhắc privacy |
| MFA_REQUIRED | Cần yếu tố bổ sung | Factor type và outcome |
| KDF_PROFILE_INVALID | Record hash malformed/không được phép | Error code, profile parser category |
| KDF_INTERNAL_ERROR | Thư viện/worker gặp lỗi | Error class allowlist, worker profile |
| CREDENTIAL_STORE_UNAVAILABLE | DB/credential service lỗi | Dependency code, latency bucket |
| RATE_LIMITED | Request bị giới hạn | Scope bucket, policy ID |
| SESSION_ISSUANCE_ERROR | Không phát hành được session | Service code, error class |

**Response gửi client** có thể được chuẩn hóa để giảm user enumeration. Telemetry nội bộ vẫn có thể phân biệt những nhóm lỗi cần vận hành, nhưng không cần gắn username/email vào event diện rộng.

### 5.2. Không log dữ liệu đầu vào của password KDF

Không ghi:

- Password ứng viên hoặc password mới.
- Full encoded password hash, salt/digest và pepper.
- Buffer đầu vào KDF, request body hoặc object credential.
- Exception message nếu message có thể nhúng input.
- Raw token/session cookie hoặc recovery code.

Thông tin thường đủ cho vận hành là **scheme/profile ID, phase, duration, queue wait, error category và release**.

### 5.3. Password mismatch không phải lỗi KDF

Một người dùng nhập sai password là kết quả xác minh bình thường. Không cần gửi exception chứa password tới crash tracker. Nếu thư viện KDF trả mismatch qua exception type, adapter nên map nó thành CREDENTIAL_MISMATCH theo contract của thư viện, không ghi chuỗi exception.

Ngược lại, hash record malformed, cost ngoài policy hoặc native worker crash là lỗi kỹ thuật riêng. Không được gộp tất cả thành “password sai” nếu đội vận hành cần biết có dữ liệu hỏng hoặc lỗi hệ thống.

### 5.4. Đừng dùng timing/telemetry làm kênh enumeration

Metrics hoặc dashboard công khai không được hiển thị event theo từng email/account nếu không có lý do. Endpoint response cũng không nên tiết lộ account tồn tại qua status/message khác nhau ngoài thiết kế đã đánh giá. Với security audit cần truy vết một tài khoản, dùng hệ thống riêng, quyền hạn và retention phù hợp.

## 6. Metrics: label ít, cardinality có giới hạn

Metrics thường được tổng hợp theo time series. Nếu mỗi label có rất nhiều giá trị duy nhất, hệ thống sẽ tạo cardinality lớn, tốn bộ nhớ/index và có thể làm lộ dữ liệu.

### 6.1. Ví dụ metric an toàn hơn

~~~text
auth_login_total{
  outcome="rejected",
  reason="credential_mismatch",
  client_type="web"
}

password_kdf_duration_seconds{
  scheme="argon2id",
  profile="argon2id-v3",
  operation="verify"
}

password_kdf_queue_wait_seconds{
  pool="auth-kdf",
  operation="rehash"
}

password_rehash_total{
  from_profile="bcrypt-legacy",
  to_profile="argon2id-v3",
  result="deferred_capacity"
}
~~~

Tên metric và label ở trên là ví dụ. Các giá trị label phải là **tập hữu hạn được kiểm soát**.

### 6.2. Những label không nên dùng

~~~text
user_email="alice@example.com"
username="alice"
password_hash="encoded-password-hash"
session_id="..."
access_token="..."
raw_ip="203.0.113.10"
request_url="/reset?token=..."
exception_message="..."
~~~

Email, username và IP có thể là dữ liệu cá nhân; password hash là verifier nhạy cảm; session/token là credential; URL có thể mang reset token; exception message không có cardinality và privacy guarantee.

Không đưa user_id làm label mặc định cho metric Prometheus/OTel. Nếu cần điều tra account cụ thể, dùng audit event được phân quyền hoặc hệ thống abuse detection chuyên biệt.

### 6.3. Bucket thay cho giá trị thô

Thay vì lưu chính xác mọi giá trị có độ phân giải cao, có thể dùng bucket:

- duration_bucket=100_500_ms.
- queue_depth_bucket=10_25.
- request_size_bucket=1_4_kib.
- risk_band=low|medium|high.

Bucket cần đủ hữu ích để phát hiện vấn đề, không nên quá chi tiết để vô tình fingerprint người dùng hoặc tạo cardinality cao.

### 6.4. KDF profile là label hữu ích

scheme=argon2id, profile=argon2id-v3, operation=verify|hash|rehash là các label tương đối ổn định và hữu hạn. Không dùng cả encoded hash hoặc thông số tự do đọc từ record làm label.

Nếu có hàng trăm profile legacy, hãy chuẩn hóa chúng vào **nhóm profile được phê duyệt** hoặc dùng báo cáo aggregate riêng. Cần kiểm tra cost metadata trước khi gọi KDF; telemetry không phải nơi để dump nguyên record.

## 7. Traces và OpenTelemetry: đừng truyền secret qua context

### 7.1. Span attributes

Một span có thể ghi:

~~~text
span.name = "auth.password.verify"
auth.scheme = "argon2id"
auth.profile = "argon2id-v3"
auth.outcome = "success"
kdf.duration_ms = 143
~~~

Những field này mô tả operation mà không mang password. Không thêm auth.password, user.password_hash, http.request.body, http.request.header.authorization hoặc cookie vào span.

### 7.2. Baggage có thể lan qua nhiều service

Distributed tracing baggage/context propagation có thể chuyển dữ liệu giữa gateway, Auth service, session service và downstream. Nếu baggage chứa email, token hoặc secret, nó có thể xuất hiện trong nhiều span/log ngoài nơi tạo ban đầu.

Chỉ truyền correlation metadata cần thiết, có schema và quyền hạn phù hợp. **Không đặt password, OTP, API key, bearer token hoặc reset token vào baggage, trace state, span name hay correlation ID.**

### 7.3. URL và header capture

Auto-instrumentation có thể thu HTTP URL, route, headers, request/response metadata. Cần:

- Ưu tiên route template như POST /auth/login, không lưu raw query string.
- Không capture Authorization, Cookie, Set-Cookie hoặc custom auth headers.
- Không capture body của login, password change, reset, MFA và recovery routes.
- Nếu cần capture header khác, dùng allowlist rõ ràng.
- Kiểm tra cả ingress gateway và outbound HTTP client.

Một URL như /reset-password?token=... có thể là credential. Không coi query string vô hại.

### 7.4. Span event và exception recording

Một số SDK tự gọi recordException hoặc đính kèm stack trace. Exception message có thể chứa SQL, URL, header, input hoặc secret. Chỉ record exception sau khi kiểm soát message/context, hoặc map thành **error class/code** không chứa giá trị nhạy cảm.

Không bật “recording all attributes”, request-body capture hoặc local-variable capture trên Auth service chỉ để tăng độ chi tiết mà không đánh giá.

## 8. Logs, audit và traces không phải cùng một kho

- **Operational logs/metrics/traces:** giúp tìm latency, lỗi, capacity, dependency và trạng thái dịch vụ. Cần giảm PII, giới hạn retention và không chứa secret.
- **Security audit:** ghi các hành động có ý nghĩa bảo mật như password changed, MFA enrolled/disabled, recovery completed, session revoked, admin policy changed. Có thể cần subject/actor ID đã được kiểm soát để điều tra.
- **Credential store:** giữ password verifier và metadata; không dùng log như bản sao lưu verifier.
- **Secret manager/KMS:** quản lý secret/key có quyền riêng; không đưa raw value vào log/audit.
- **Incident evidence store:** có thể giữ dữ liệu nhạy cảm đặc biệt trong sự cố với quy trình phê duyệt, cách ly và retention riêng.

### 8.1. Audit có thể cần định danh, nhưng cần hạn chế

Một audit event PASSWORD_CHANGED có thể cần actor/account reference để đáp ứng điều tra. Dữ liệu đó không nhất thiết phải có mặt trong mọi metric hoặc trace. Có thể dùng opaque account reference, pseudonymous ID hoặc hệ thống audit riêng với access controls và retention rõ ràng.

Không HMAC/hash email tùy tiện rồi gọi là ẩn danh. Nếu cần pseudonymization, dùng HMAC với key chuyên biệt được quản lý riêng, xác định normalization, rotation, retention và ai có thể liên kết ngược. Giá trị pseudonymous vẫn có thể là dữ liệu cá nhân nếu liên kết được.

### 8.2. Không nhầm correlation ID với account ID

Correlation ID nên là giá trị ngẫu nhiên độc lập cho một request/trace, không tạo từ password, email, user ID hoặc token. Nó cho phép nối các span của cùng request mà không phải đưa danh tính vào mọi hệ thống.

Nếu audit cần truy vết theo account, dùng một cơ chế có mục đích rõ ràng thay vì nhúng định danh vào trace ID chung.

## 9. Ví dụ Python: chỉ phát event từ allowlist

Ví dụ dưới đây dùng logging chuẩn của Python để minh họa một event có schema nhỏ. Hàm reporter không nhận request, password, stored hash hoặc exception object. Đây là mẫu thiết kế, không phải một cấu hình production hoàn chỉnh.

~~~python
import json
import logging
import secrets
from enum import Enum

logger = logging.getLogger("auth.telemetry")

class AuthPhase(str, Enum):
    CREDENTIAL_LOOKUP = "credential_lookup"
    PASSWORD_VERIFY = "password_verification"
    SESSION_ISSUANCE = "session_issuance"

class AuthReason(str, Enum):
    CREDENTIAL_MISMATCH = "credential_mismatch"
    KDF_INTERNAL_ERROR = "kdf_internal_error"
    STORE_UNAVAILABLE = "credential_store_unavailable"
    SESSION_ERROR = "session_issuance_error"

ALLOWED_PHASES = {item.value for item in AuthPhase}
ALLOWED_REASONS = {item.value for item in AuthReason}

def emit_auth_event(phase: str, reason: str, profile: str) -> None:
    # Chỉ phát giá trị thuộc tập cho phép; không nhận arbitrary context.
    safe_phase = phase if phase in ALLOWED_PHASES else "unknown"
    safe_reason = reason if reason in ALLOWED_REASONS else "unknown"
    safe_profile = profile if profile in {
        "argon2id-v3", "bcrypt-legacy", "scrypt-v2", "pbkdf2-v4"
    } else "other"

    event = {
        "event_code": "AUTH_OPERATION",
        "phase": safe_phase,
        "reason": safe_reason,
        "kdf_profile": safe_profile,
        "correlation_id": secrets.token_hex(12),
    }
    # JSON serialization chỉ áp dụng trên event đã tạo từ allowlist.
    logger.info(json.dumps(event, separators=(",", ":")))

def verify_login(candidate_password, stored_record, verifier):
    try:
        matched = verifier.verify(stored_record, candidate_password)
    except verifier.Mismatch:
        # Expected result: không gửi exception/password vào crash tracker.
        emit_auth_event(
            AuthPhase.PASSWORD_VERIFY.value,
            AuthReason.CREDENTIAL_MISMATCH.value,
            stored_record.profile_id,
        )
        return False
    except verifier.InternalError:
        # Không log str(exc), locals, candidate hoặc stored_record.
        emit_auth_event(
            AuthPhase.PASSWORD_VERIFY.value,
            AuthReason.KDF_INTERNAL_ERROR.value,
            stored_record.profile_id,
        )
        raise RuntimeError("Authentication temporarily unavailable") from None

    return bool(matched)
~~~

### 9.1. Những giới hạn của ví dụ Python

- Interface verifier.Mismatch và verifier.InternalError là **tên giả định**; phải ánh xạ exception theo thư viện thực tế.
- stored_record.profile_id phải được parse/chuẩn hóa từ metadata server-side đã được kiểm tra, không lấy từ client.
- Không log toàn bộ stored_record, kể cả khi nó chỉ là object ORM.
- Exception mới “Authentication temporarily unavailable” không chứa secret, nhưng traceback/debugger vẫn có thể capture frame locals. Cần cấu hình crash reporter độc lập.
- Mã mẫu không triển khai rate limiting, account policy, MFA, session issuance hoặc transaction.
- Python không bảo đảm zeroization của immutable string; event allowlist không xóa password khỏi RAM.
- Production cần structured logger/exporter có schema contract, kiểm thử serialized payload và quyền/retention của sink.

**Điểm quan trọng:** khi cần điều tra, log một mã lỗi ổn định và correlation ID độc lập; không thêm candidate password hoặc exception message để “có thêm context”.

## 10. Ví dụ Node.js: không gửi request/exception object vào logger

Trong Node.js, object request thường chứa body, headers, cookies và thông tin session. Một logger nhận cả object có thể serialize nhiều field ngoài dự kiến. Ví dụ dưới đây xây event mới từ enum và không truyền request hoặc exception object.

~~~javascript
const { randomBytes } = require("node:crypto");

const PHASES = new Set([
  "credential_lookup",
  "password_verification",
  "session_issuance",
]);

const REASONS = new Set([
  "credential_mismatch",
  "kdf_internal_error",
  "credential_store_unavailable",
  "session_issuance_error",
]);

const PROFILES = new Set([
  "argon2id-v3",
  "bcrypt-legacy",
  "scrypt-v2",
  "pbkdf2-v4",
]);

function buildSafeAuthEvent(phase, reason, profile) {
  return Object.freeze({
    eventCode: "AUTH_OPERATION",
    phase: PHASES.has(phase) ? phase : "unknown",
    reason: REASONS.has(reason) ? reason : "unknown",
    kdfProfile: PROFILES.has(profile) ? profile : "other",
    correlationId: randomBytes(12).toString("hex"),
  });
}

function logSafeAuthEvent(logger, event) {
  // Truyền đúng các field được cho phép.
  logger.info({
    eventCode: event.eventCode,
    phase: event.phase,
    reason: event.reason,
    kdfProfile: event.kdfProfile,
    correlationId: event.correlationId,
  });
}

// Ví dụ sử dụng:
const event = buildSafeAuthEvent(
  "password_verification",
  "kdf_internal_error",
  "argon2id-v3"
);
logSafeAuthEvent(logger, event);
~~~

Không dùng những lệnh dạng:

~~~javascript
// MẪU KHÔNG AN TOÀN
logger.error({ err, req });
logger.debug("login payload", req.body);
logger.info("authorization", req.headers.authorization);
~~~

Một logger có thể tự gọi serializer cho Error, request hoặc nested object. Cấu hình redact của logger là lớp phòng vệ bổ sung; **không truyền object nhạy cảm vào logger ngay từ đầu**.

## 11. Exception, stack trace và local variables

### 11.1. Exception message không phải nơi lưu dữ liệu đầu vào

Các mẫu nguy hiểm:

~~~python
# KHÔNG DÙNG
raise ValueError(f"Invalid credentials: {password}")
raise RuntimeError(f"Request failed: {request.json}")
~~~

~~~javascript
// KHÔNG DÙNG
throw new Error("Bad password: " + password);
throw new Error("Login body: " + JSON.stringify(req.body));
~~~

Khi SDK tự thu exception, các chuỗi trên có thể được gửi tới crash service. Exception message cũng có thể chứa SQL, connection string, URL có token hoặc dữ liệu do thư viện bên thứ ba đưa vào.

Thay bằng error code cố định, chẳng hạn AUTH_INPUT_REJECTED hoặc KDF_INTERNAL_ERROR. Nếu cần nhóm loại exception, map sang **class/category allowlist**, không dùng raw message.

### 11.2. Stack trace không tự động vô hại

Stack trace text thông thường có thể chỉ gồm file, function và line. Nhưng debugger/APM có thể đính kèm:

- Local variables và function arguments.
- Request/response context.
- Breadcrumbs và network headers.
- Chained exception message.
- Heap snapshot hoặc minidump.
- Environment/process configuration.

Không giả định “chỉ gửi stack trace” là an toàn nếu chưa biết formatter/SDK đang thu thêm những gì.

### 11.3. Tắt capture locals trong luồng xác thực

Với Auth service, các frame xử lý password, reset token, MFA seed hoặc DEK cần được đánh giá đặc biệt. Tắt hoặc giới hạn local-variable capture, debug pages và interactive debugger trên production. Nếu công cụ hỗ trợ scrub trước export, vẫn cần kiểm thử dữ liệu **sau cùng** ở collector và vendor.

### 11.4. Không ghi raw exception để phân biệt lỗi

Một taxonomy hữu hạn thường đủ:

~~~text
KDF_PROFILE_INVALID
KDF_RESOURCE_EXHAUSTED
KDF_LIBRARY_FAILURE
CREDENTIAL_STORE_TIMEOUT
SESSION_SIGNING_UNAVAILABLE
MFA_PROVIDER_UNAVAILABLE
RECOVERY_TOKEN_INVALID
~~~

Không kèm raw token, hash, SQL bind values hay user-submitted content. Với lỗi bất ngờ, có thể ghi một error class được chuẩn hóa và một opaque correlation ID; raw evidence cần quy trình riêng có phê duyệt.

## 12. Middleware, ORM, gateway và APM auto-capture

Một trong những nguyên nhân khó tìm là telemetry được tạo **trước hoặc ngoài business logic**.

### 12.1. HTTP gateway và access logs

Cần xem access log có lưu:

- Raw URL/query string, đặc biệt reset/magic-link token.
- Authorization/Cookie/Set-Cookie headers.
- Request body hoặc form values.
- Referer có query chứa token.
- Response body của endpoint đổi/reset password.
- Request IDs do client tự cung cấp có thể nhúng dữ liệu.

Ưu tiên route template, HTTP method, status bucket, duration và byte count. Không lưu raw URL nếu endpoint có token trong path/query.

### 12.2. ORM và SQL debug

ORM debug có thể ghi SQL và bind parameters. Nếu query có email, reset token hoặc encoded password hash, log sẽ giữ dữ liệu đó.

- Không bật bind-parameter logging trên production Auth service nếu không có chính sách đã review.
- Không dùng SELECT * và serialize entity vào log.
- Tách metadata query (table, operation, duration, error class) khỏi giá trị cột.
- Dùng parameterized query để chống SQL injection; nhưng **parameterized query không tự ngăn ORM logger ghi bind values**.
- Không đưa connection string có password vào error context.

### 12.3. APM agent và auto-instrumentation

Kiểm tra cài đặt theo từng SDK/agent:

- Request/response body capture.
- Header capture và allow/deny lists.
- URL query capture.
- SQL statement/parameter capture.
- Exception recording và stack locals.
- Breadcrumbs, user context, custom attributes.
- Profiling, heap snapshot, crash dump và environment capture.
- Session replay/DOM recording ở browser/mobile.

Không mặc định setting của một SDK giống setting của SDK khác hoặc không đổi qua các phiên bản. Cần pin/version, review release notes và chạy test với sentinel sau mỗi lần nâng agent.

### 12.4. Browser và mobile

Mask password/OTP/recovery fields từ **nguồn** trong session replay, không chỉ ẩn khỏi dashboard. Không đưa form state vào Redux/Vuex devtools hoặc analytics event. Không gửi credential vào URL, browser history, referrer hay crash breadcrumbs.

Đối với mobile, kiểm tra crash SDK, network inspector, breadcrumbs và native dump. Một input field có type=password không tự bảo đảm mọi công cụ capture sẽ bỏ qua giá trị của nó.

## 13. Redaction là lớp phòng vệ bổ sung, không phải thiết kế chính

Redaction có ích khi dữ liệu có thể chứa PII/secret ngoài dự kiến, nhưng có các giới hạn:

1. Chỉ nhận ra tên field đã biết; secret có thể nằm trong text tự do hoặc object lồng nhau.
2. Có thể bỏ sót encoding, URL escaping, binary buffers hoặc biến thể tên.
3. Có thể chạy **sau khi** agent đã ghi/spool event cục bộ.
4. Có thể làm sạch dashboard nhưng không làm sạch bản copy đã gửi tới vendor.
5. Có thể che dữ liệu trong message nhưng bỏ sót header, baggage, local variables hoặc attachments.
6. Regex quá rộng có thể xóa context vận hành cần thiết mà vẫn bỏ lọt secret.

Thứ tự ưu tiên:

1. **Không tạo event chứa secret** — schema allowlist.
2. **Không thu tự động** body/header/locals cho route nhạy cảm.
3. **Chặn field không được phép tại SDK/collector**.
4. Dùng redaction/DLP để phát hiện và giảm thiểu phần rò rỉ còn sót.
5. Kiểm tra event cuối cùng tại sink và downstream copy.

Nếu một secret đã được gửi tới vendor, việc bật redaction hôm nay không xóa được event cũ; cần incident response và xử lý retention/copy theo phạm vi thực tế.

## 14. Safe events cho password change, reset, MFA và session

Một event schema phải bao phủ toàn bộ vòng đời xác thực, không chỉ login.

### 14.1. Password change

Có thể ghi:

~~~json
{
  "event_code": "PASSWORD_CHANGED",
  "actor_type": "authenticated_user",
  "flow": "settings",
  "result": "success",
  "credential_profile": "argon2id-v3",
  "session_revocation": "completed",
  "correlation_id": "random-request-id"
}
~~~

Không ghi current password, new password, password confirmation, full password hash, salt, pepper hoặc request body. Nếu cần điều tra account cụ thể, event có thể tham chiếu một opaque subject ID trong **security audit store** riêng, theo policy và quyền truy cập đã phê duyệt.

### 14.2. Password reset và recovery

Reset flow thường chứa token có quyền thay credential. Không đưa reset URL, token, OTP, email hoặc recovery code vào log. Có thể ghi phase và kết quả:

~~~text
PASSWORD_RESET_REQUESTED
PASSWORD_RESET_CHALLENGE_SENT
PASSWORD_RESET_TOKEN_REJECTED
PASSWORD_RESET_COMPLETED
RECOVERY_RATE_LIMITED
~~~

Tránh phân biệt quá chi tiết trong telemetry mà nhiều người có thể xem nếu nó tiết lộ account tồn tại. Nếu cần phân biệt token expired, invalid, already used để vận hành, dùng reason code nội bộ có kiểm soát và response public đã được đánh giá chống enumeration.

### 14.3. MFA enrollment và verification

Không log TOTP code, seed/secret, recovery code, QR provisioning URI, push approval token hoặc WebAuthn private material. Event phù hợp có thể ghi:

- factor type: TOTP, WebAuthn/passkey, push.
- phase: enrollment, challenge, verification, recovery.
- outcome: success, rejected, provider unavailable.
- policy ID hoặc risk band hữu hạn.
- timestamp và correlation ID độc lập.

Không ghi raw assertion/challenge payload nếu nó chứa credential hoặc thông tin nhạy cảm. Security audit riêng có thể cần actor reference và thay đổi trạng thái factor, nhưng không cần seed hoặc mã dùng một lần.

### 14.4. Session và token lifecycle

Ghi event như SESSION_CREATED, SESSION_REVOKED, REFRESH_REUSE_DETECTED hoặc TOKEN_SIGNING_ERROR ở mức mã sự kiện. Không ghi JWT, refresh token, cookie, session ID có thể dùng trực tiếp hoặc private signing key.

Nếu cần đối chiếu một token cụ thể trong incident response, thiết kế một **token fingerprint** có chủ đích, ví dụ HMAC của token bằng key chuyên dụng và thuật toán đã được review, với retention ngắn và quyền audit riêng. Không dùng hash nhanh không khóa làm fingerprint cho bearer token nếu điều đó cho phép đối chiếu offline hoặc tạo liên kết ngoài ý muốn. Cũng không ghi fingerprint vào metric label; nó có cardinality cao.

### 14.5. Pepper và KMS events

Có thể ghi key ID/version, operation category, service principal và allow/deny result. Không ghi pepper, raw DEK/KEK, KMS plaintext response, wrapped secret payload hoặc full environment. Key ID có thể không bí mật nhưng vẫn cần phân loại theo policy của tổ chức.

## 15. Pseudonymization và định danh trong telemetry

Telemetry đôi khi cần liên hệ nhiều sự kiện để phát hiện abuse. Nhưng đưa email hoặc user ID trực tiếp vào mọi event làm tăng phạm vi dữ liệu cá nhân.

### 15.1. Ưu tiên aggregate trước

Nếu mục tiêu là phát hiện login failures tăng, metrics theo outcome, client class, region hoặc risk band có thể đủ. Không cần ghi từng email hoặc account ID. Nếu mục tiêu là điều tra một chuỗi hành vi của một account, dùng audit store riêng với access control, retention và purpose rõ.

### 15.2. Pseudonymous reference không phải anonymous

Một mã giả danh có thể vẫn liên kết lại người dùng nếu có key/bảng ánh xạ hoặc nếu timestamp và các trường khác đủ nhận diện. Cần xác định:

- Ai có thể liên kết mã với account?
- Key HMAC/pseudonymization được lưu ở đâu và ai có quyền?
- Chuẩn hóa email/identifier thế nào trước khi tạo reference?
- Rotation key có làm đứt liên kết lịch sử không?
- Thời gian lưu có thực sự cần dài như credential store không?
- Có thể dùng cohort/aggregate thay thế không?

Không dùng MD5(email) hoặc SHA256(email) rồi gọi là ẩn danh. Email có không gian đoán nhỏ và có thể bị dò từ điển. Nếu thực sự cần pseudonymization ổn định, dùng keyed HMAC với key chuyên biệt và policy rõ; giá trị vẫn là dữ liệu cần bảo vệ.

### 15.3. IP address và thiết bị

IP, device ID, user agent và fingerprint có thể là dữ liệu cá nhân hoặc nhạy cảm theo bối cảnh. Có thể cần để chống abuse, nhưng nên giảm độ chính xác/retention, giới hạn quyền và không đưa vào metric label có cardinality cao. Không lưu toàn bộ fingerprint chỉ vì thư viện analytics cung cấp sẵn.

### 15.4. Không tạo correlation ID từ secret

Correlation ID phải được tạo độc lập bằng CSPRNG hoặc cơ chế trace context phù hợp. Không hash password, ghép email với timestamp, lấy token prefix hoặc dùng session cookie làm trace ID. Nếu client gửi request ID tùy ý, validate độ dài/charset và không tin rằng nó không chứa PII/secret.

## 16. Bảo vệ telemetry sink: log an toàn vẫn cần kho an toàn

Ngay cả event allowlist cũng có thể chứa dữ liệu vận hành nhạy cảm, thông tin nội bộ hoặc metadata hỗ trợ tấn công. Kho telemetry cần bảo vệ theo phân loại dữ liệu.

### 16.1. Access control

- RBAC/IAM theo vai trò: dashboard tổng hợp, raw event search, audit export và admin cấu hình có quyền khác nhau.
- Tách người quản trị pipeline khỏi người xem nội dung nhạy cảm khi có thể.
- Dùng service identity cho collector/exporter, không chia sẻ API key giữa team.
- Audit truy cập, truy vấn hàng loạt, export và thay đổi retention.
- Hạn chế public link và quyền tải xuống.
- Review vendor support access và quyền impersonation.
- Thu hồi quyền khi nhân sự hoặc nhà cung cấp không còn cần truy cập.

### 16.2. Mã hóa và truyền tải

Dùng TLS cho collector/exporter và mã hóa storage/backup theo policy. Quản lý API keys/ingest tokens của telemetry trong secret manager, có rotation và scope tối thiểu. Không đặt ingest key trong source code, URL, client-side bundle hoặc log.

Mã hóa telemetry at rest **không biến secret trong event thành an toàn để thu**. Người có quyền xem dashboard hoặc dịch vụ được phép giải mã vẫn có thể đọc nội dung. Phòng ngừa ở nguồn vẫn là lớp quan trọng nhất.

### 16.3. Retention và bản sao

Đặt retention theo mục đích:

- Metrics aggregate có thể cần lịch sử dài để quan sát xu hướng.
- Operational logs có thời hạn theo yêu cầu vận hành và điều tra.
- Security audit có retention riêng theo chính sách/quy định.
- Debug traces có thể có retention ngắn hơn.
- Crash dumps và raw diagnostics cần kiểm soát đặc biệt, không mặc định giữ lâu.

Xem xét collector spool, queue, dead-letter queue, object storage, replica, backup, search index, alert, ticket và file download. Xóa trên dashboard không chứng minh đã xóa mọi bản sao.

### 16.4. Sampling không phải redaction

Sampling giảm số lượng trace/event được giữ, nhưng event được chọn vẫn có thể chứa secret. Không dựa vào “chỉ sample 1%” để cho phép gửi password/token. Hãy loại field nhạy cảm trước khi export, rồi mới áp dụng sampling.

## 17. Kiểm thử telemetry bằng secret giả lập

### 17.1. Canary secret

Dùng các chuỗi sentinel không có giá trị xác thực:

~~~text
FAKE-PASSWORD-TELEMETRY-ONLY-001
FAKE-ACCESS-TOKEN-TELEMETRY-ONLY-002
FAKE-RESET-TOKEN-TELEMETRY-ONLY-003
FAKE-PEPPER-TELEMETRY-ONLY-004
FAKE-OTP-TELEMETRY-ONLY-005
~~~

Chỉ dùng trong môi trường test. Không dùng password/token production hoặc credential của nhân viên làm canary.

### 17.2. Kiểm tra ở nhiều điểm

Một kiểm thử tốt kiểm tra:

1. Event object ngay tại code.
2. Serialized JSON do logger tạo.
3. Payload gửi từ SDK tới collector.
4. Collector output sau processor/redaction.
5. Event cuối cùng ở telemetry sink.
6. Alert/ticket/chat integration và export nếu có.

Không chỉ assert rằng object ban đầu không có key password. Secret có thể bị SDK tự thêm từ request, header, exception hoặc baggage.

### 17.3. Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
|---|---|
| Login thành công bằng password giả | Không có password/hash/token trong event |
| Password mismatch | Chỉ outcome code, không có input |
| KDF ném lỗi synthetic | Error category ổn định, không có exception message/locals |
| Password change/reset | Không có current/new password hoặc reset URL/token |
| MFA challenge | Không có OTP, seed, recovery code |
| Authorization header giả | Không xuất hiện trong logs, traces, breadcrumbs |
| Query URL có reset token giả | Không ghi raw query/path token |
| ORM query | Không có bind parameters hoặc credential columns trong debug output |
| APM auto-capture | Body/headers/locals bị tắt hoặc loại từ nguồn |
| Session replay | Password/OTP fields được mask và không gửi trong replay |
| Crash/heap diagnostic | Không tự động upload raw memory chứa secret |
| Collector retry/DLQ | Payload giữ đúng schema; không có bản copy thừa nhạy cảm |
| Metric labels | Không có email, user ID, token hoặc hash; cardinality hữu hạn |
| Alert/chat integration | Message chỉ có code và link tới dashboard được phân quyền |
| Retention/deletion | Bản sao trong phạm vi quản lý bị xóa theo policy |

### 17.4. Ví dụ test serialized event

~~~python
import json

CANARY_PASSWORD = "FAKE-PASSWORD-TELEMETRY-ONLY-001"
CANARY_TOKEN = "FAKE-ACCESS-TOKEN-TELEMETRY-ONLY-002"

def build_event():
    return {
        "event_code": "AUTH_LOGIN_REJECTED",
        "phase": "password_verification",
        "reason_code": "CREDENTIAL_MISMATCH",
        "kdf_profile": "argon2id-v3",
    }

payload = json.dumps(build_event(), sort_keys=True)

assert CANARY_PASSWORD not in payload
assert CANARY_TOKEN not in payload
assert "password_hash" not in payload
assert "authorization" not in payload.lower()
~~~

Test này chỉ chứng minh **một payload mẫu** không chứa sentinel. Integration test cần gửi request synthetic qua hệ thống thật và kiểm tra exporter/sink trong môi trường test được phép.

### 17.5. Secret scanning và DLP

Có thể dùng scanner/DLP để phát hiện pattern như JWT, private key, credential URL hoặc canary. Nhưng scanner có false positive/negative và không thể nhận diện mọi password tùy ý. Không coi việc pipeline scan “không phát hiện” là chứng minh không có secret.

Kết hợp:

- Schema validation tại producer/collector.
- Secret scanner trên log samples và export.
- Canary tests trong CI/staging.
- Regression tests khi đổi SDK/agent.
- Review quyền và retention định kỳ.
- Incident response khi phát hiện secret thật.

## 18. Ứng phó khi secret đã xuất hiện trong telemetry

Nếu phát hiện password, token, hash hoặc key trong log/APM, coi đây là **sự cố rò rỉ dữ liệu có thể xảy ra**. Việc xóa một dòng log không làm credential đã sao chép mất hiệu lực.

### 18.1. Các bước xử lý

1. **Ngăn phát sinh mới:** tắt field capture hoặc integration gây lộ, deploy allowlist fix; giữ lại metrics an toàn cần thiết.
2. **Khoanh phạm vi:** loại secret, service, release, thời gian, sink, vendor và downstream copies.
3. **Hạn chế quyền:** revoke public links, thu hẹp IAM, khóa export/search nếu cần.
4. **Bảo toàn chứng cứ có kiểm soát:** dùng incident evidence store được phê duyệt, không copy raw secret vào chat/ticket.
5. **Đánh giá khả năng sử dụng:** password, bearer token, reset token, pepper, signing key có tác động khác nhau.
6. **Revoke/rotate:** session/refresh/reset token, API key, pepper hoặc signing key theo threat model.
7. **Password response:** nếu plaintext password lộ, đánh giá reset bắt buộc, password reuse, account takeover và thông báo.
8. **Kiểm tra bản sao:** collector, spool, queue, vendor, backup, index, alert, ticket và file download.
9. **Xóa theo phạm vi xác minh:** làm việc với vendor/backup owner; ghi rõ nơi nào đã xác nhận và nơi nào còn pending.
10. **Kiểm chứng khắc phục:** chạy lại canary test end-to-end và audit truy cập sau sự cố.

### 18.2. Mức độ theo loại dữ liệu

| Dữ liệu lộ | Rủi ro | Hướng ứng phó |
|---|---|---|
| Plaintext password | Có thể dùng ngay hoặc tái sử dụng | Đánh giá/reset, phát hiện login bất thường |
| Password hash + salt/cost | Dò đoán ngoại tuyến | Xác định scheme/profile, đánh giá password yếu và phạm vi |
| Access/refresh token | Truy cập API hoặc kéo dài phiên | Revoke token/grant, kiểm tra reuse |
| Reset/magic-link token | Đổi password/chiếm tài khoản | Vô hiệu token, kiểm tra thời điểm sử dụng |
| OTP/recovery code | Hoàn tất MFA/recovery | Revoke/rotate recovery material, kiểm tra account |
| Pepper | Ảnh hưởng verifier tùy thiết kế | Đánh giá key rotation và hash database đồng thời |
| Signing/private key | Giả mạo token/chữ ký | Rotate key, xử lý token đã phát hành |
| KMS/API credential | Truy cập data hoặc key operations | Revoke/rotate, audit quyền và thao tác |

### 18.3. Không tuyên bố đã xóa hết khi chưa kiểm tra

Telemetry vendor có thể có backup/retention riêng. Một event có thể đã được tải xuống trước khi bị xóa. Báo cáo sự cố cần phân biệt **đã xác nhận xóa**, **đang yêu cầu xóa** và **không thể xác minh**; không nói “đã xóa mọi nơi” khi chỉ ẩn event khỏi dashboard.

## 19. Triển khai chính sách telemetry không chứa secret

### 19.1. Định nghĩa policy trước khi sửa từng logger

Một policy hữu ích ghi rõ:

- Data classification và các nhóm secret.
- Allowed event schemas và owner.
- Disallowed fields/patterns.
- Những route/operation không được capture body/headers/locals.
- Metric label/cardinality rules.
- Trace propagation/baggage rules.
- Exception/error handling contract.
- Sink, vendor, access control, encryption và retention.
- Kiểm thử, monitoring, incident response và người phê duyệt ngoại lệ.

### 19.2. Thứ tự rollout

1. **Inventory:** liệt kê logger, middleware, APM agent, gateway, ORM, crash SDK và session replay.
2. **Classify:** đánh dấu password/hash/token/key/PII và câu hỏi vận hành cần trả lời.
3. **Schema:** tạo event allowlist và taxonomy lỗi ổn định.
4. **Source fix:** ngừng serialize request/object, loại header/body, tránh exception message tự do.
5. **SDK/collector fix:** tắt auto-capture không cần thiết, thêm processor allowlist.
6. **Test:** canary secret qua toàn bộ pipeline.
7. **Access/retention:** giảm quyền, mã hóa, TTL và xử lý downstream copies.
8. **Observe:** đo lỗi instrumentation, event drop, cardinality và khả năng điều tra.
9. **Enforce:** đưa schema/secret scan vào CI và release gate.
10. **Review:** kiểm tra lại khi thêm field, đổi SDK, framework, endpoint hoặc vendor.

### 19.3. Đừng làm mất khả năng vận hành

Khi loại raw body/exception, đội vận hành vẫn cần biết **phase, error code, dependency, release, latency, queue wait và correlation ID**. Hãy thay dữ liệu nguy hiểm bằng metadata hữu ích, không tắt mọi telemetry mà không có phương án quan sát thay thế.

Một event bị drop vì schema không hợp lệ cũng cần counter aggregate, ví dụ TELEMETRY_SCHEMA_REJECTED, để phát hiện producer lỗi mà không log payload bị từ chối.

### 19.4. Kiểm soát thay đổi schema

Mỗi event schema nên có version, owner và compatibility policy. Thay đổi thêm field phải qua review privacy/security, kiểm thử secret scanning và xác nhận retention. Không để một thư viện tiện ích thêm toàn bộ request context vào mọi log qua một lần refactor.

## 20. Case study: login telemetry làm lộ password dù database chỉ lưu Argon2id

Một dịch vụ giả định:

- Password trong database được lưu bằng Argon2id với salt riêng.
- Login endpoint nhận JSON body có password.
- Middleware ghi toàn bộ request khi status là 401.
- APM tự thu Authorization header và exception locals.
- Dashboard được chia sẻ cho nhiều nhóm kỹ thuật/support.
- Một người dùng tái sử dụng password ở dịch vụ khác.
- Một event lỗi đã lưu password nguyên văn trong log và được export vào ticket.

### 20.1. Vì sao KDF không bảo vệ được tình huống này?

Argon2id bảo vệ **stored verifier** trước đoán offline. Middleware lại ghi **password ứng viên ở dạng plaintext** trước hoặc sau khi verify. Đối thủ/người có quyền xem telemetry có thể đọc password ngay mà không phải chạy KDF.

Nếu cùng event còn chứa full password hash, token hoặc email, sự cố có thể mở rộng hơn. TLS chỉ bảo vệ đường truyền client-server; nó không bảo vệ dữ liệu sau khi middleware ghi vào log.

### 20.2. Khắc phục

- Gỡ request body khỏi access/error logs của route xác thực.
- Tắt capture Authorization/Cookie, exception locals và session replay nhạy cảm.
- Thay raw exception bằng error class/code allowlist.
- Dùng event schema với phase, outcome, KDF profile, release và correlation ID.
- Kiểm tra collector, vendor, alert, ticket và export; xử lý bản sao theo incident response.
- Đánh giá password/token đã lộ, revoke/reset phù hợp và theo dõi reuse.
- Thêm canary test trong CI/staging, kiểm tra payload ở sink sau khi nâng SDK.
- Giữ metrics về login failures, KDF latency, queue depth và rate limit để vận hành.

**Bài học:** password hashing mạnh không cứu được một pipeline telemetry chủ động ghi password plaintext. Cần bảo vệ cả credential store, runtime và hệ thống quan sát.

## 21. Các nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng |
|---|---|
| “Chỉ cần không gọi logger(password)” | Middleware/APM/ORM/SDK có thể tự thu request, headers, locals |
| “Password hash không phải secret nên log được” | Full hash có thể bị dò đoán offline |
| “Salt công khai nên có thể log cả encoded hash” | Salt không bí mật, nhưng hash vẫn là verifier nhạy cảm |
| “Redact sau khi ingest là đủ” | Agent/spool/vendor có thể đã nhận bản gốc |
| “Sampling 1% làm event an toàn” | Event được chọn vẫn có thể chứa secret |
| “Stack trace luôn chỉ có file và line” | Có thể có message, locals, request context và attachments |
| “TLS bảo vệ log” | TLS chỉ bảo vệ đường truyền, không bảo vệ sink và người đọc |
| “Metric label có thể là email vì chỉ nội bộ” | Metric có thể được export rộng và tạo cardinality/PII |
| “Hash email bằng SHA-256 là anonymous” | Email dễ dò từ điển; pseudonym vẫn có thể liên kết |
| “Trace ID có thể tạo từ user ID” | Correlation ID nên độc lập; audit identity cần hệ thống riêng |
| “Parameterized SQL không log bind values” | ORM/driver có thể ghi bind values riêng |
| “Input type=password sẽ tự bị session replay bỏ qua” | Phải xác nhận mask behavior của SDK thực tế |
| “Exception message giúp debug nên có thể chứa input” | Dùng error code/class và synthetic reproduction |
| “KDF mismatch là crash” | Password mismatch là outcome xác thực bình thường |
| “Audit và metrics dùng cùng schema” | Audit có mục đích, quyền và retention khác |
| “KMS key ID là plaintext key” | Key ID thường là metadata; raw key material vẫn phải bảo vệ |
| “Xóa dashboard event là xóa mọi bản sao” | Backup, alert, ticket và file download có thể còn |
| “Không thu telemetry là an toàn nhất” | Allowlist và aggregate metrics vẫn hỗ trợ vận hành |
| “Argon2id ngăn password lộ trong log” | KDF bảo vệ verifier lưu trữ, không bảo vệ plaintext input |
| “Secret scanner không phát hiện nghĩa là sạch” | Scanner có false negative; cần schema + canary end-to-end |

## 22. Checklist triển khai

### 22.1. Thiết kế và source

- [ ] Đã phân loại password, password hash, salt, pepper, OTP, reset token, JWT, session cookie, key và PII.
- [ ] Event schema dùng allowlist, enum và field có owner/purpose.
- [ ] Không serialize request, response, ORM entity hoặc exception object vào log.
- [ ] Password mismatch được ghi như outcome, không gửi crash exception có input.
- [ ] KDF errors được phân loại bằng error code/class đã chuẩn hóa.
- [ ] Không ghi full password hash, salt+digest record, pepper hoặc token.
- [ ] Correlation ID độc lập và không dẫn xuất từ email/user ID/password/token.
- [ ] Metrics label có cardinality hữu hạn; không dùng email, user ID, token hoặc hash.
- [ ] Trace attributes/baggage/span names không mang secret hoặc raw URL/query.
- [ ] SQL/ORM bind parameters và connection strings không bị log.
- [ ] Gateway access logs không ghi body, Authorization/Cookie hoặc reset query.
- [ ] Session replay/browser/mobile crash SDK đã mask password, OTP và recovery fields.

### 22.2. SDK, pipeline và sink

- [ ] APM/error SDK không auto-capture body/headers/locals cho route nhạy cảm.
- [ ] Crash reporter không tự upload raw heap/core dump nếu không có quy trình ngoại lệ.
- [ ] Collector processor/schema validation chặn field ngoài allowlist.
- [ ] Redaction/DLP là lớp bổ sung và được test trên event cuối cùng.
- [ ] Secret canary được kiểm tra qua producer, exporter, collector và sink.
- [ ] Log/trace storage có RBAC/IAM tối thiểu, audit và mã hóa.
- [ ] Vendor access, export, backup, region replication và retention được review.
- [ ] Alert/ticket/chat integration không copy raw event nhạy cảm.
- [ ] Có quy trình xóa downstream copies và phân biệt trạng thái đã xác minh.

### 22.3. Vận hành và incident response

- [ ] Có dashboard aggregate cho login outcome, KDF profile/latency, queue và overload.
- [ ] Security audit được tách khỏi operational telemetry.
- [ ] Có runbook khi lộ password/hash/token/pepper/key.
- [ ] Có thể revoke token/session và rotate secret theo loại dữ liệu.
- [ ] Có quy trình reset password khi plaintext bị lộ.
- [ ] Có kiểm thử sau khi nâng SDK/agent/framework hoặc thêm instrumentation.
- [ ] Schema change được review privacy/security và kiểm tra cardinality.
- [ ] Có owner và lịch review retention/access định kỳ.

## 23. Câu hỏi tự kiểm tra

1. Vì sao Argon2id không ngăn password ứng viên bị ghi vào request log?
2. Password hash khác password plaintext thế nào, và vì sao full hash vẫn nhạy cảm?
3. Salt có cần bí mật không? Điều đó có cho phép log toàn bộ encoded hash không?
4. Khác biệt giữa application logs, metrics, traces, security audit và crash reports là gì?
5. Vì sao allowlist an toàn hơn serialize request rồi blacklist một vài key?
6. Những field nào không nên xuất hiện trong login telemetry?
7. Vì sao URL query string có thể chứa credential?
8. Baggage và span attributes có thể lan truyền secret ra sao?
9. Tại sao không dùng email hoặc user ID làm metric label?
10. Cardinality cao ảnh hưởng gì đến hệ thống metrics?
11. Khi nào một audit event có thể cần account reference mà metric không cần?
12. Vì sao HMAC(email) vẫn là pseudonymous data chứ không mặc nhiên anonymous?
13. Làm thế nào tạo correlation ID không phụ thuộc account identity?
14. Vì sao password mismatch không nên gửi như crash exception?
15. Exception message và local-variable capture có thể làm lộ gì?
16. Parameterized SQL có tự ngăn ORM logger ghi bind parameters không?
17. Vì sao redaction sau ingest có thể quá muộn?
18. Sampling 1% có làm một event chứa bearer token an toàn không?
19. Những cấu hình nào cần xem trong APM/session replay SDK?
20. Vì sao log kho telemetry vẫn cần RBAC, encryption và retention?
21. Có những bản sao telemetry nào ngoài dashboard chính?
22. Làm sao kiểm tra outbound payload bằng synthetic canary?
23. Secret scanner có thể bỏ sót những dạng dữ liệu nào?
24. Nếu plaintext password đã vào vendor log, những bước incident response nào cần thực hiện?
25. Làm thế nào duy trì khả năng debug KDF/DB latency mà không ghi credential?

**Ghi nhớ:** **Telemetry không chứa secret phải được bảo đảm từ lúc tạo event đến mọi nơi nhận và lưu event.** Hãy dùng schema allowlist, error code ổn định, metrics label hữu hạn, correlation ID độc lập và trace context không mang credential. Kiểm soát middleware, ORM, gateway, APM, crash reporter và session replay; không ghi password, full password hash, token, OTP, pepper hoặc key. Redaction và secret scanning chỉ là lớp bổ sung. Kho telemetry vẫn cần quyền tối thiểu, mã hóa, audit, retention và quy trình ứng phó nếu một secret thật bị lộ. Password KDF mạnh bảo vệ verifier trong database; nó không thể cứu một pipeline ghi password plaintext vào log.
