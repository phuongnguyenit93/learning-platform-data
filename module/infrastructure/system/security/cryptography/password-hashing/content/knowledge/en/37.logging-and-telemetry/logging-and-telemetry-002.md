# Không log password hash: giám sát hệ thống xác thực mà không làm lộ verifier

**Chương:** Log và telemetry  
**Chủ đề:** Không log password hash  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa hai chiều; so sánh Argon2id, bcrypt, scrypt và PBKDF2; dùng salt, điều chỉnh work factor, nâng cấp verifier và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **password verifier** vẫn là dữ liệu nhạy cảm dù được tạo bằng password KDF một chiều.
2. Phân biệt **plaintext password, encoded hash, salt, pepper, OTP, token** và metadata có thể xuất hiện trong log.
3. Nhận biết đường rò qua **logger, request middleware, ORM/SQL binds, APM, trace spans, exception, queue, crash dump và CI artifacts**.
4. Thiết kế **structured logging bằng danh sách trường cho phép (allowlist)** thay vì ghi nguyên credential object rồi cố che bằng regex.
5. Thu thập metric, security audit và distributed tracing đủ để phát hiện brute force, KDF DoS, rehash failures và migration progress mà **không lộ verifier**.
6. Viết mã ví dụ Python/Node.js ghi auth event an toàn, kiểm thử bằng fixture và phân tích rủi ro còn lại.
7. Xử lý khi log đã bị lộ credential material, xác định retention, phân quyền, incident response và các lớp phòng vệ bổ sung.

## 1. Vì sao phải tránh log password hash?

Một bản ghi password có thể chứa encoded verifier như:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
$2b$12$<bcrypt-encoded-salt-and-digest>
~~~

Đây chỉ là **placeholder minh họa cấu trúc**, không phải hash thật. Hash Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC không thể được “giải mã” thành password bằng thao tác decrypt thông thường. Nhưng việc verifier **một chiều** không biến nó thành dữ liệu công khai.

Nếu một người có được **salt + scheme/parameters + password hash**, họ thường có đủ thông tin để thử đoán mật khẩu ngoại tuyến:

~~~text
Verifier bị lấy cắp
  ├─ scheme / variant / cost
  ├─ salt
  └─ derived digest

Attacker chọn candidate
  → chạy cùng password KDF trên máy của mình
  → so kết quả với digest đã lấy
  → lặp với candidate khác
~~~

Các lần thử này **không đi qua login API**. Vì thế rate limit, khóa tạm thời và captcha trên máy chủ không chặn được việc attacker kiểm tra hàng triệu ứng viên trên hệ thống của riêng họ. Work factor của KDF làm tấn công tốn kém hơn, nhưng password phổ biến hoặc đã bị lộ ở nơi khác vẫn có thể bị đoán.

> **Không ghi nguyên password verifier vào log, trace, metric, audit event hay exception message.** Hash là dữ liệu nhạy cảm cần bảo vệ dù không phải plaintext.

### Bảng phân loại dữ liệu

| Dữ liệu | Vai trò | Có được log nguyên dạng? |
| --- | --- | --- |
| **Plaintext password** | Bí mật người dùng cung cấp | **Không** |
| **Argon2id PHC / bcrypt string / scrypt/PBKDF2 verifier** | Dữ liệu cho phép offline guessing | **Không** |
| **Salt** | Giá trị thường công khai, riêng cho từng verifier | Không cần thiết trong log thường; tránh tạo bản sao hoàn chỉnh cùng digest |
| **Pepper / HMAC key** | Secret bổ sung tách khỏi DB | **Tuyệt đối không** |
| **OTP / MFA recovery code** | Authenticator ngắn hạn hoặc một lần | **Không** |
| **Session/refresh token / API key** | Bearer credential có thể cấp quyền | **Không** |
| **Password scheme** | argon2id/bcrypt/scrypt/pbkdf2 | Có thể log qua allowlist |
| **KDF policy version** | Chính sách bảo mật ứng dụng | Có thể log nếu do server quản lý |
| **Cost bucket** | Nhóm cost đã được kiểm tra | Có thể log khi cần đánh giá migration |
| **Error code/outcome** | mismatch, throttled, backend_failure | Có thể log theo enum |

**Salt khác pepper:** salt không phải secret, nhưng password hash kèm salt tạo thành vật liệu để attacker thử đoán. Pepper là secret thực sự, quản lý ngoài DB và không được đưa vào logs. Salt riêng và KDF mạnh không có nghĩa có thể bỏ qua bảo mật của bản sao verifier.

## 2. Threat model: log storage tạo một bản sao database ngầm

Bản ghi credential thường nằm trong bảng có phân quyền chặt. Nhưng một lệnh debug có thể đưa nó sang hệ thống log tập trung:

~~~mermaid
flowchart LR
    U["User password"] --> A["Auth application"]
    A --> V["KDF verify"]
    V --> D[("Credential DB")]
    A --> L["App logger / stdout"]
    L --> C["Collector"]
    C --> S[("Central log storage")]
    S --> E["Search / dashboard / export"]
    A --> T["APM / tracing SDK"]
    T --> TS[("Trace storage")]
    A --> X["Exception reporter"]
    X --> XS[("Error reports")]
~~~

Log storage có thể:

- Cho phép nhiều nhân sự hơn truy cập so với credential database.
- Giữ dữ liệu hàng tuần/tháng, tạo bản sao lưu và index tìm kiếm.
- Đẩy sự kiện sang SIEM, analytics, vendor hoặc hệ thống ticket.
- Cho phép xuất CSV, chia sẻ dashboard hoặc đính kèm sự cố.
- Thu log từ nhiều tenant, region và service khác nhau.
- Có cấu hình retention, mã hóa, secret scanning và ACL không đồng nhất với DB.

Một attacker chỉ cần chiếm quyền đọc log viewer, account support hoặc integration token có thể lấy verifier mà không cần quyền SELECT trên bảng credentials.

### Những tác động có thể xảy ra

1. **Offline guessing:** bản hash hỗ trợ kiểm tra password candidates trên máy attacker.
2. **Phạm vi lộ mở rộng:** logs, archives, traces, vendor exports trở thành kho chứa credential material.
3. **Privacy/correlation:** log có thể nối account, algorithm, thời gian reset và session events.
4. **Lộ cả vật liệu mạnh hơn:** nếu log cả password, pepper, reset token hoặc bearer token thì mức độ nghiêm trọng lớn hơn.

Rủi ro thực tế phụ thuộc entropy password, work factor, pepper và phạm vi dữ liệu đã lộ. Không kết luận một hash bị lộ luôn tương đương tài khoản đã bị chiếm; nhưng cũng không xem đó là “chỉ dữ liệu kỹ thuật vô hại”.

## 3. Các kênh telemetry không có cùng mục đích

| Kênh | Mục đích | Trường có thể hữu ích | Không nên chứa |
| --- | --- | --- | --- |
| **Application log** | Debug và xử lý sự cố | request_id, route, outcome, error_code | Password/hash/token, raw body |
| **Security audit** | Truy vết sự kiện bảo mật | account_id hạn quyền, event, version, timestamp | Raw verifier, OTP, pepper |
| **Metrics** | Đếm, latency, cảnh báo | outcome, scheme, cost bucket, p95 | Secret, account_id làm label |
| **Distributed trace** | Tìm latency qua các services | span name, duration, bounded attributes | Password, verifier, Authorization/Cookie |
| **APM/error report** | Quan sát lỗi và stack trace | mã lỗi, release, correlation ID | Locals chứa secrets, request dump |
| **DB/ORM logs** | Phân tích query | SQL template, duration, affected rows | Bind values của password_hash |
| **Crash/heap dump** | Điều tra lỗi sâu | Chỉ dưới cơ chế hạn quyền đặc biệt | Không tự chuyển sang kho log phổ thông |

Việc tắt log trong application **không tự tắt** body capture tại reverse proxy hoặc SQL parameter logging của ORM. Muốn bảo đảm, phải hiểu đường dữ liệu **từ nơi nhận request đến mọi hệ thống lưu trữ quan sát**.

### Chúng ta cần biết điều gì khi đăng nhập thất bại?

Thông thường đủ để biết:

~~~text
event = AUTH_PASSWORD_VERIFY
outcome = mismatch
scheme = argon2id
policy_version = kdf-policy-v4
duration_bucket = 100-250ms
request_id = server-generated-ID
~~~

Không cần biết ứng viên password đã nhập hay digest đã lưu. Nếu encoded verifier bị lỗi, chỉ cần **error_code=INVALID_VERIFIER_FORMAT** và correlation ID dẫn đến điều tra ở kho có quyền riêng.

## 4. Đường rò trực tiếp và gián tiếp

Một lệnh lộ dữ liệu trực tiếp:

~~~python
# SAI — không dùng trong production.
# logger.info("stored password hash: %s", stored_hash)
~~~

Nhưng các lỗi khó phát hiện hơn thường không gọi password_hash bằng tên.

| Điểm rò | Minh họa | Vì sao khó thấy |
| --- | --- | --- |
| Serialize nguyên object | logger.debug(account) | ORM/dataclass repr chứa mọi field |
| Dump JSON | json.dumps(account.__dict__) | Không có allowlist |
| Exception text | Error("bad hash: " + verifier) | Auto-reported lên APM |
| SQL bind logging | UPDATE password_hash = ?; params=[hash] | Bật ở ORM/driver chứ không ở auth handler |
| HTTP request capture | POST /login body có password | Thu bởi proxy/APM |
| Response capture | API/GraphQL trả thừa credential fields | Không nằm trong logging code |
| Trace attribute | span.set_attribute("auth.hash", hash) | Đi vào trace backend |
| MDC/log context | context["account"] = full_object | Auto-gắn vào mọi log sau |
| Event bus/outbox | Event PASSWORD_CHANGED chứa new_hash | Queue và DLQ giữ bản sao |
| Crash dump | Heap chứa password, hash, pepper | Snapshot được lưu như artifact |
| CI test failure | Assert in toàn bộ object có hash | Build logs được chia sẻ |
| Support ticket | Screenshot dashboard có verifier | Rời khỏi hệ thống bảo vệ DB |

**Threat model không chỉ tìm string có chữ password.** Các trường tên verifier, digest, credential, encodedPassword, pwd_hash, hash_value cũng cần được xem là credential material theo ngữ cảnh.

## 5. Không log toàn bộ model hoặc request DTO

Ví dụ Python:

~~~python
from dataclasses import dataclass

@dataclass
class AccountRecord:
    account_id: str
    email: str
    active: bool
    password_hash: str

account = AccountRecord(
    account_id="fixture-user-42",
    email="fixture@example.invalid",
    active=True,
    password_hash="[fake-verifier-fixture]",
)

# SAI: repr của dataclass có thể lộ password_hash.
# logger.debug("account=%r", account)

def safe_account_view(record: AccountRecord) -> dict:
    return {
        "record_type": "account",
        "active": bool(record.active),
    }
~~~

Đổi tên trường password_hash thành digest hay credential không làm nó an toàn hơn. Một serializer khác vẫn có thể lấy đầy đủ dữ liệu.

### Không dựa hoàn toàn vào __repr__/toString ẩn trường

Một model có thể đánh dấu field secret là “exclude repr”. Điều đó hữu ích nhưng **không đủ**:

- JSON serializer có thể vẫn đưa field vào output.
- ORM parameter logger không dùng repr của object.
- APM có thể lấy request DTO hoặc local variables trực tiếp.
- Một path khác có thể clone object sang event payload.

**Cách mặc định:** chỉ tạo log view từ **các trường cho phép**, không truyền nguyên credential object vào API logger.

## 6. Tránh lộ dữ liệu trong exception/error reporting

Một anti-pattern:

~~~python
# SAI:
try:
    result = hasher.verify(stored_hash, candidate)
except Exception as exc:
    logger.exception(
        "Verify failed: hash=%s candidate=%s error=%s",
        stored_hash,
        candidate,
        exc,
    )
~~~

Trong trường hợp này log có thể chứa **password + hash**, trong khi exception formatter có thể thêm nội dung khác.

### Xử lý đúng

- Phân biệt **PASSWORD_MISMATCH** với **INVALID_VERIFIER_FORMAT**, **UNSUPPORTED_SCHEME**, **KDF_COST_OUT_OF_BOUNDS**, **KDF_BACKEND_ERROR** và **PEPPER_UNAVAILABLE**.
- Log mã lỗi được allowlist, không log raw exception.message nếu thư viện có thể chèn verifier.
- Cấu hình exception reporter tránh capture request body, local variables và auth headers.
- Không dựng exception text có chứa encoded hash.
- Đưa response client qua lỗi chung để giảm account enumeration; telemetry nội bộ vẫn biết lỗi thuộc loại nào.
- Với lỗi hạ tầng, **fail closed**; không fallback sang SHA-256 hay bỏ pepper.

**Không khẳng định mọi stack trace mặc định đều chứa locals.** Tùy runtime/SDK, tính năng này có thể được bật/tắt. Vì thế cần review cấu hình cụ thể thay vì đoán.

## 7. Structured logging theo allowlist thay vì redaction hậu kỳ

Một event tốt có schema hữu hạn:

~~~json
{
  "event": "AUTH_PASSWORD_VERIFY",
  "outcome": "mismatch",
  "scheme": "argon2id",
  "policy_version": "kdf-policy-v4",
  "duration_bucket": "100-250ms",
  "error_code": "PASSWORD_MISMATCH",
  "request_id": "server-generated-ID"
}
~~~

Những field này trả lời câu hỏi “vì sao login thất bại và có cần xem KDF service không?” mà không cần lưu password/verifier.

| Field | Được phép? | Ghi chú |
| --- | --- | --- |
| event, outcome, error_code | Có | Enum hữu hạn, do server định nghĩa |
| scheme | Có | argon2id/bcrypt/scrypt/pbkdf2/unknown |
| policy_version | Có | Policy ID do server quản lý |
| duration_bucket | Có | Không gắn account hoặc password |
| request_id | Có | ID ngẫu nhiên tạo bởi server; không dùng làm auth token |
| account_id | Có điều kiện | Chỉ ở audit store hạn quyền, retention phù hợp |
| email / raw IP | Có điều kiện | PII; mục đích, quyền và retention rõ |
| password / password_hash | **Không** | Credential material |
| salt / pepper / OTP / reset_token | **Không** | Không cần cho telemetry; nhiều giá trị là secret |
| headers.authorization/cookie | **Không** | Chứa bearer credentials |
| raw_exception / request_body | Không ở auth logs | Có thể gián tiếp chứa mọi dữ liệu trên |

**Không cho client tự thêm trường** vào log event hoặc nhận arbitrary dictionary từ request rồi serialize. Nếu cần event type mới, cập nhật schema và tests.

## 8. Python: emitter an toàn cho log đăng nhập

Đoạn dưới dùng Python standard logging và explicit allowlist. Nó không gọi KDF — mục đích duy nhất là mẫu **telemetry ít dữ liệu**.

~~~python
import json
import logging
import secrets

logger = logging.getLogger("auth.security")

EVENTS = {
    "AUTH_PASSWORD_VERIFY",
    "PASSWORD_CHANGED",
    "PASSWORD_RESET_COMPLETED",
    "PASSWORD_VERIFIER_REHASHED",
}
OUTCOMES = {"success", "mismatch", "failed", "throttled"}
SCHEMES = {"argon2id", "bcrypt", "scrypt", "pbkdf2", "unknown"}
ERROR_CODES = {
    "NONE",
    "PASSWORD_MISMATCH",
    "THROTTLED",
    "INVALID_VERIFIER_FORMAT",
    "UNSUPPORTED_SCHEME",
    "KDF_COST_OUT_OF_BOUNDS",
    "KDF_BACKEND_ERROR",
    "PEPPER_UNAVAILABLE",
    "MFA_REQUIRED",
}

def new_request_id() -> str:
    # Chỉ để correlate logs, không dùng như session token.
    return secrets.token_hex(12)

def emit_auth_event(
    *, event: str, outcome: str, scheme: str,
    error_code: str, request_id: str,
) -> None:
    if event not in EVENTS:
        raise ValueError("Invalid event type")
    if outcome not in OUTCOMES:
        raise ValueError("Invalid outcome")
    if scheme not in SCHEMES:
        raise ValueError("Invalid scheme")
    if error_code not in ERROR_CODES:
        raise ValueError("Invalid error code")
    if not isinstance(request_id, str) or len(request_id) != 24:
        raise ValueError("Invalid correlation ID")
    if any(c not in "0123456789abcdef" for c in request_id):
        raise ValueError("Invalid correlation ID")

    payload = {
        "event": event,
        "outcome": outcome,
        "scheme": scheme,
        "error_code": error_code,
        "request_id": request_id,
    }
    logger.info("%s", json.dumps(payload, separators=(",", ":")))

emit_auth_event(
    event="AUTH_PASSWORD_VERIFY",
    outcome="mismatch",
    scheme="argon2id",
    error_code="PASSWORD_MISMATCH",
    request_id=new_request_id(),
)
~~~

### Điểm tốt và giới hạn

**Điểm tốt:** hàm không nhận password/hash, mọi field value thuộc enum hoặc server-generated. Không có account object hay request body.

**Giới hạn:** mã nguồn khác vẫn có thể gọi logger với hash; reverse proxy và APM vẫn có thể tự ghi secret. Ví dụ này cần kết hợp kiểm thử trên **mọi sink**. Nếu một service nhận request_id từ header của client, không nên dùng trực tiếp làm correlation ID tin cậy mà không sanitize, ràng buộc độ dài và ngăn log injection.

Một library KDF có thể tạo verifier gồm algorithm/params/salt. **Không đưa toàn bộ encoded verifier vào log** dù API trả về một string tiện dùng.

## 9. Node.js: ghi trường đã kiểm duyệt

~~~javascript
// Pseudocode dùng logger hỗ trợ structured objects.
// API chính xác tùy package.
const schemeAllowlist = new Set([
  "argon2id", "bcrypt", "scrypt", "pbkdf2", "unknown"
]);

function emitAuthEvent(logger, outcome, scheme, requestId) {
  const validOutcomes = new Set([
    "success", "mismatch", "failed", "throttled"
  ]);
  if (!validOutcomes.has(outcome)) {
    throw new Error("Invalid telemetry outcome");
  }
  if (!/^[0-9a-f]{24}$/.test(requestId)) {
    throw new Error("Invalid correlation ID");
  }
  logger.info({
    event: "AUTH_PASSWORD_VERIFY",
    outcome,
    scheme: schemeAllowlist.has(scheme) ? scheme : "unknown",
    request_id: requestId
  }, "auth event");
}

// SAI:
// logger.error({ account, request: req, error: err }, "login failure");
// Nếu account chứa passwordHash hoặc request chứa password,
// serializer có thể đưa dữ liệu đó vào log.
~~~

**Không có thư viện logger nào tự chứng minh toàn hệ thống an toàn.** Cần hiểu cách logger xử lý objects, redaction paths, error serialization và middleware HTTP.

## 10. Redaction chỉ là defense-in-depth

Nhiều framework có tính năng xóa hoặc thay các field nhạy cảm trước khi gửi log:

~~~text
req.body.password
account.passwordHash
credential.encodedVerifier
headers.authorization
headers.cookie
reset.token
mfa.otp
~~~

Nhưng redaction theo tên/regex dễ bỏ sót:

- Các alias: pwd_hash, digest, secret_blob, tokenValue.
- Object được serialize thành chuỗi trước khi filter chạy.
- Property lồng nhau hoặc dữ liệu trong mảng.
- SQL bind values hoặc exception text không đi qua cùng filter.
- PHC/bcrypt hash ở format khác hoặc được base64-encoded.
- Dữ liệu đã gửi sang APM trước khi redactor chạy.
- Payload lỗi/độc hại quá dài khiến regex xử lý quá tải.

Do đó, thứ tự phòng vệ nên là:

1. **Không thu secret tại nguồn.**
2. **Allowlist field cần thiết**, định dạng value qua enum/bounds.
3. Dùng **redaction/filter dự phòng** tại logger và collector.
4. Áp dụng **ACL, encryption, retention** ở từng sink.
5. Kiểm thử với fixture và kiểm kê khả năng xuất dữ liệu từ dashboards/vendors.

Một regex che mọi đoạn bắt đầu bằng argon2id không đủ vì hệ thống có thể dùng bcrypt, scrypt, PBKDF2 format riêng, raw digest hoặc trường credential đã đổi tên.

## 11. SQL/ORM logs có thể làm lộ password hash khi UPDATE

Việc dùng prepared statement là đúng để chống SQL injection:

~~~sql
UPDATE account_credentials
SET password_verifier = :new_encoded_hash,
    password_scheme = 'argon2id'
WHERE account_id = :account_id;
~~~

Nhưng một số ORM hoặc driver có thể log bind values như:

~~~text
SQL: UPDATE ... password_verifier = ?
params: ["$argon2id$v=19$...", "user-42"]
~~~

Nếu bật debug SQL bind logging, dữ liệu credential có thể xuất hiện dù auth handler không log trực tiếp.

### Kiểm soát cần có

- Vẫn dùng **parameterized queries**.
- Không ghi giá trị bind của các trường password/verifier/pepper/token.
- Kiểm tra logger của ORM, JDBC/driver, DB proxy và SQL slow-query tracer.
- Giữ log **query template, duration, result count, lock wait, error code**, không bind secrets.
- Không dump DB row chứa hash khi debug metadata/corruption.
- Kiểm tra migration, admin console và scripts có tự in các rows.
- Giới hạn quyền của observability collector đối với query parameters và result sets.

**Không nhất thiết tắt mọi SQL log.** Tách metadata vận hành khỏi raw parameter values vẫn cho phép debug hiệu năng và CAS conflicts.

## 12. Distributed tracing và APM cũng là log

Một trace của login có thể gồm:

~~~text
HTTP /login
  → DB account lookup
  → Argon2id verify
  → MFA provider call
  → session issuance
~~~

Dùng traces để biết bottleneck ở đâu; **không cần ghi giá trị hash**.

### Span attributes không nên thu

~~~text
auth.password
auth.password_hash
auth.verifier
db.bind.password_verifier
http.request.body
http.request.header.authorization
http.request.header.cookie
reset.token
mfa.otp
~~~

### Span attributes có thể dùng

~~~text
auth.operation = login
auth.kdf.scheme = argon2id
auth.kdf.policy_version = kdf-policy-v4
auth.kdf.duration_bucket = 100-250ms
auth.result = mismatch
auth.error_code = PASSWORD_MISMATCH
~~~

Đây là **custom attribute names minh họa**, không khẳng định chúng đều là semantic conventions chính thức của OpenTelemetry.

**Sampling không bảo vệ secret.** Dù trace sampling chỉ 1%, các trace đã thu vẫn có thể chứa verifier của người dùng. Không thể dùng sampling thay cho việc không capture secrets ngay từ đầu.

## 13. Metrics: đánh giá bảo mật và hiệu năng, không đặt hash làm label

| Metric | Ý nghĩa |
| --- | --- |
| auth_login_attempts_total{outcome,route} | Phát hiện brute force và lỗi đăng nhập |
| auth_kdf_verify_duration_seconds{scheme,policy} | p50/p95/p99 hiệu năng KDF |
| auth_kdf_inflight{region} | Giám sát concurrency/RAM budget |
| auth_kdf_queue_depth{region} | Phát hiện backpressure |
| auth_kdf_resource_denied_total{scheme} | Record có cost quá lớn |
| auth_password_rehash_total{outcome,scheme} | Theo dõi migration và CAS conflicts |
| auth_password_policy_drift_total{region} | Các node dùng policy khác nhau |
| auth_mfa_challenge_total{outcome,method} | Theo dõi MFA/provider |
| auth_password_reset_total{outcome} | Phát hiện abuse reset |

Các tên chỉ số minh họa, cần theo naming conventions và quyền riêng tư của dự án.

### Không dùng hash hoặc account ID làm label

~~~text
SAI:
password_verify_total{
  password_hash="$argon2id$...",
  account_id="user-42",
  email="user@example.test"
}

Hậu quả:
  - Verifier có mặt trong time-series store.
  - Label cardinality bùng nổ khi có nhiều account/hash.
  - Dashboard/export có thể lộ dữ liệu.
  - Vi phạm data minimization.
~~~

Đối với cost, nếu có nhu cầu có thể log **cost bucket đã được phê duyệt**, không ghi nguyên encoded string. Các nhãn nên là giá trị hữu hạn từ server, không lấy arbitrary input của người dùng.

## 14. Security audit cần event và phiên bản, không cần hash

Một audit event có thể là:

~~~json
{
  "event_id": "evt-fixture-123",
  "event_type": "PASSWORD_VERIFIER_REHASHED",
  "account_id": "internal-user-id",
  "old_scheme": "bcrypt",
  "new_scheme": "argon2id",
  "policy_version": "kdf-policy-v4",
  "credential_revision": 19,
  "outcome": "committed"
}
~~~

Account ID ở đây chỉ phù hợp với **kho audit hạn quyền**; không đồng nghĩa nên dùng làm metric label hay gửi công khai. Không cần ghi old_hash/new_hash, password candidate, pepper, OTP hoặc reset token.

Phải phân biệt:

- **PASSWORD_CHANGED:** người dùng chọn secret mới.
- **PASSWORD_RESET_COMPLETED:** thay secret qua flow recovery.
- **PASSWORD_VERIFIER_REHASHED:** thay salt/cost/scheme nhưng vẫn là secret đã xác minh.
- **PASSWORD_VERIFY_FAILED:** xác minh sai.
- **AUTHENTICATION_COMPLETED:** vượt qua toàn bộ chính sách xác thực/MFA.

Rehash không mặc nhiên phải gửi email “mật khẩu đã đổi”, và không nên tạo event sai bản chất chỉ để phục vụ metrics.

### Transactional outbox cũng không được mang verifier

Outbox event có thể dùng event ID, account ID được bảo vệ, event type, version và timestamp. Không đưa hash vào message queue rồi hy vọng consumer sẽ không log. Queue, DLQ và backup của event bus là **các bản sao dữ liệu khác**.

## 15. Những thời điểm dễ log password hash trong vòng đời tài khoản

Password hashing không chỉ diễn ra ở login. Nó xuất hiện trong nhiều luồng, với các đối tượng chứa bí mật khác nhau.

### Đăng ký

~~~text
POST /signup → validate input → salt mới → password KDF
→ encoded verifier → database commit → account created event
~~~

Không log request body, password, salt, derived key hoặc encoded verifier. Có thể ghi nhận account-created outcome, scheme, policy version và transaction status theo privacy controls.

### Đăng nhập

~~~text
POST /login → source/account rate limit → DB verifier lookup
→ KDF verify → MFA/risk checks → session issuance
~~~

Log các kết quả enum như password_mismatch, backend_error, mfa_required và throttled. Không log password candidate, credential record hay session token.

### Đổi mật khẩu

~~~text
POST /password/change → fresh auth/step-up → new password
→ new salt + KDF → CAS transaction → session revocation
→ security audit/notification
~~~

Nếu CAS conflict do reset/change concurrent, log error_code=CAS_CONFLICT và credential revision được phép. **Không dump old_hash/new_hash** để “so xem thay đổi gì”.

### Reset mật khẩu và account recovery

Reset/recovery có thể dùng token/code entropy cao, dùng một lần. Không log reset token, mã recovery, URL chứa secret hoặc password vừa đặt. Sau commit có thể phát PASSWORD_RESET_COMPLETED event bằng metadata, không gửi verifier qua event bus.

### Rehash nâng work factor

~~~text
Old verifier verified → needs-upgrade policy → fresh salt/target KDF
→ CAS update → PASSWORD_VERIFIER_REHASHED audit
~~~

Log old_scheme/new_scheme, target policy, CAS outcome và duration bucket. Không log original/new encoded hashes.

**Lưu ý:** rehash verifier của cùng mật khẩu không phải hành động người dùng chọn password mới; audit/notification không được đánh đồng hai sự kiện.

## 16. Metadata hữu ích không đòi ghi cả PHC string

Một encoded verifier có thể chứa:

| Scheme | Metadata cần cho verify | Điều nên log |
| --- | --- | --- |
| Argon2id | Variant, version, m/t/p, salt, digest | scheme, policy ID, cost bucket |
| bcrypt | Prefix, cost, salt/hash | scheme, legacy/current classification |
| scrypt | N/r/p, salt, dkLen, digest | scheme, cost policy status |
| PBKDF2-HMAC | PRF, iterations, salt, dkLen, digest | scheme, legacy/current classification |

Đừng lấy PHC string rồi cắt một phần để log:

~~~text
SAI:
  hash_prefix = verifier[:20]
  hash_suffix = verifier[-8:]

THAY THẾ:
  scheme = argon2id
  policy_version = kdf-policy-v4
  verifier_status = current
  credential_revision = 19
~~~

Hash prefix/suffix là dữ liệu dẫn xuất từ verifier và không cần cho đa số quy trình. Để nhận diện record, dùng record ID hoặc revision ở audit store hạn quyền.

### Tránh arbitrary metadata từ record hỏng

Nếu record có cost metadata bất thường, đừng ghi nguyên chuỗi đó làm metric label hoặc event attr. Một attacker có khả năng sửa dữ liệu hoặc trigger error có thể khiến log chứa ký tự điều khiển và chuỗi cực dài. Dùng error_code=KDF_COST_OUT_OF_BOUNDS và **cost bucket** đã validate.

## 17. Không thay password thật bằng một fingerprint hash nhanh

Một ý tưởng không an toàn:

~~~python
# SAI:
# logger.info("password_fingerprint=%s", hashlib.sha256(password).hexdigest())
~~~

Vì password của con người thường có entropy thấp, SHA-256(password) một vòng còn **dễ bị đoán ngoại tuyến** hơn verifier Argon2id có cost cao. Nó cũng tạo giá trị deterministic cho phép liên kết việc dùng lại password.

Ngay cả HMAC(password) có key bí mật cũng tạo thêm phụ thuộc khóa và cơ chế theo dõi secret không cần thiết; **không dùng password hoặc verifier làm correlation ID**.

Dùng random request_id do server sinh. Nếu cần liên kết sự kiện theo account để điều tra, dùng account ID nội bộ trong security audit có ACL, retention và privacy controls.

### Tại sao không log một phần password hash?

Một phần encoded verifier có thể bao gồm scheme/salt/digest fragments. Không phải cách định danh account ổn định và cần thiết. Dùng opaque record ID, credential revision hoặc event ID là đủ cho đa số debug.

## 18. Troubleshoot KDF migration mà không xem encoded verifier

Khi chuyển từ bcrypt/PBKDF2/scrypt legacy sang Argon2id, các lỗi phổ biến có thể là:

- Library API verify thay đổi phiên bản.
- Argon2id m/t/p không được đồng nhất giữa các nodes.
- Input profile Unicode khác raw UTF-8 và NFC.
- Pepper key version không khả dụng.
- Verifier format malformed hoặc unsupported.
- CAS rehash luôn thất bại hoặc bị race.
- Nodes dùng target policy khác nhau tạo rehash loop.

Những thông tin có thể dùng để debug:

~~~text
service_version = release-...
region = region-...
scheme = bcrypt
input_profile = utf8-raw-v0
kdf_policy = target-v4
verifier_status = legacy_allowed
outcome = backend_failure
error_code = KDF_BACKEND_ERROR
cas_outcome = conflict
~~~

Không cần đưa stored verifier, candidate password, pepper hay reset token vào log. Với record bị corrupt, điều tra **trong nguồn dữ liệu hạn quyền**, không dán hash vào ticket/chat/email.

### Không để lỗi thư viện mở đường yếu hơn

Nếu Argon2id verify lỗi do backend hay metadata bất thường, ứng dụng phải **fail closed**. Không chạy SHA-256 một vòng, không bỏ pepper, không thử tùy tiện mọi Unicode normalization profile. Log error code theo enum là đủ để nhận biết sự cố.

## 19. Độ trễ và KDF DoS: quan sát mà không log bí mật

Argon2id/scrypt memory-hard, bcrypt/PBKDF2 có chi phí CPU. Để duy trì khả dụng, ứng dụng cần giám sát:

~~~text
auth_kdf_inflight
auth_kdf_queue_depth
auth_kdf_verify_duration_seconds
auth_kdf_resource_denied_total
auth_login_throttled_total
auth_kdf_backend_failure_total
auth_policy_drift_total
~~~

Các nhãn có thể là scheme, region, policy version và outcome — **giá trị hữu hạn**, không có hash/account/email.

Với record metadata m/t/p quá lớn hoặc bất thường, **kiểm tra giới hạn trước KDF** và ghi error_code thay vì format dữ liệu gốc. Đừng dùng sự cố quá tải để tự động hạ work factor trong lúc tấn công.

**Cost metadata không bí mật như password, nhưng dùng nguyên văn dữ liệu chưa validate làm metric label có thể gây cardinality explosion, log injection hoặc rò privacy.**

## 20. Quyền riêng tư và retention còn áp dụng cho account ID/IP/email

Loại bỏ password hash chưa đủ để mọi log được coi an toàn. Một số thông tin phục vụ phòng brute force và account takeover vẫn có thể là PII:

- Account ID, username, email/phone.
- IP address, user-agent, device identifiers.
- Thời gian login và lịch sử reset.
- Trạng thái MFA, risk signals hoặc địa lý truy cập.

Security audit có thể cần account ID theo mục đích được phê duyệt, trong khi metrics nên dùng nhãn không định danh người dùng. Application log thường chỉ cần random correlation ID, event type và outcome.

### Access controls và retention

- Tách quyền developer/support/security/operations và vendor access.
- Mã hóa dữ liệu log trên đường truyền và khi lưu theo policy.
- Giới hạn retention/export/download và chia sẻ dashboard.
- Kiểm tra collector có spool xuống disk khi mạng lỗi không.
- Kiểm soát archives, backups và bản sao trong SIEM.
- Không chuyển credential material sang support tickets hoặc chat.
- Có quy trình phản ứng khi log đã chứa secret.

**Sampling 1% hoặc retention 24 giờ vẫn không làm một password hash được phép xuất hiện trong log.** Một bản sao trong cửa sổ đó vẫn có thể bị truy cập.

## 21. CI/CD và staging cũng phải có policy không log hash

Các bài test có thể sử dụng fixture giả nhưng output build/CI đôi khi được nhiều người xem hoặc được giữ lâu.

Quy tắc:

1. Dùng password và verifier **giả**, không import credential dump production.
2. Không chuyển pepper/key production sang CI.
3. Không in full credential model khi assertion failure.
4. Không bật verbose SQL bind logging với dữ liệu auth.
5. Chặn HTTP body capture trên signup/login/reset/change endpoints.
6. Kiểm tra APM/error reporter trong môi trường deployed, không chỉ unit test logger.
7. Không để screenshot/debug session chứa hash thật vào ticket.
8. Khi dùng synthetic fixtures, giữ mã đánh dấu đủ rõ để kiểm tra downstream.
9. Không tự động upload heap dump vào artifact chung.
10. Kiểm thử lại khi nâng logger, ORM, driver, KDF library hoặc telemetry collector.

### Crash dump là trường hợp đặc biệt

Heap/core dump có thể chứa plaintext password, verifier, pepper và token tại thời điểm chụp. Không phải một log line thông thường nhưng vẫn cần ACL mạnh, mã hóa, lưu ngắn và quy trình điều tra giới hạn.

Đừng tuyên bố xóa password từ biến String hay gọi garbage collector sẽ làm crash dump không còn secrets; immutable strings và runtime copies vẫn có thể tồn tại.

## 22. Sentinel test: tìm dữ liệu bị thu trước khi triển khai

Một chiến lược có ích là tạo **tài khoản và credentials fixture** với marker riêng trong môi trường được phép, sau đó kiểm tra tất cả sink.

### Quy trình

1. Tạo account giả và password marker dành riêng cho test.
2. Hash bằng Argon2id/bcrypt fixture trong môi trường test; ghi nhận hash **chỉ trong runner được bảo vệ**, không đẩy vào log.
3. Gọi signup, login đúng, login sai, change, reset và recovery.
4. Gây lỗi verifier malformed, KDF cost out of bounds và KMS unavailable trong môi trường test.
5. Kiểm tra app logs, ORM binds, API gateway, APM, tracing, error reports, metrics, queue/DLQ và CI artifacts.
6. Tìm password marker, encoded fixture verifier và các test bearer tokens.
7. Nếu phát hiện leak, sửa source capture rồi bổ sung regression test.
8. Chạy lại sau mỗi thay đổi serializer, SDK, ORM, auth library hoặc debug config.

Không dùng password thật của người dùng hoặc raw production DB dump để test. Một test không tìm thấy marker **không chứng minh toàn bộ pipeline tuyệt đối không thể lộ**, nhưng giúp ngăn regression ở những đường được kiểm tra.

### Giới hạn của redaction test

Một string bị mã hóa base64 hoặc serialize thành bytes có thể không trùng marker plaintext. Vì thế cần quan sát đường data flow, các cấu hình capture và loại dữ liệu từng sink lưu, không chỉ dùng một phép grep duy nhất.

## 23. Python unit test cho event emitter

Ví dụ sau tham chiếu **emit_auth_event** và **new_request_id** từ mục 8:

~~~python
import io
import logging

capture = io.StringIO()
handler = logging.StreamHandler(capture)
logger = logging.getLogger("auth.security")
old_level = logger.level
old_propagate = logger.propagate

logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False

fixture_password = "TEST-ONLY-password-never-use"
fixture_hash = "$argon2id$v=19$m=65536,t=3,p=1$FAKE-SALT$FAKE-DIGEST"

try:
    emit_auth_event(
        event="AUTH_PASSWORD_VERIFY",
        outcome="mismatch",
        scheme="argon2id",
        error_code="PASSWORD_MISMATCH",
        request_id=new_request_id(),
    )
finally:
    logger.removeHandler(handler)
    logger.setLevel(old_level)
    logger.propagate = old_propagate

output = capture.getvalue()

assert fixture_password not in output
assert fixture_hash not in output
assert "password_hash" not in output
assert "PASSWORD_MISMATCH" in output
~~~

**Kết luận được phép:** hàm emitter minh họa không log fixture secrets trong case trên.

**Kết luận không được phép:** “không có password nào trong mọi log production”. Unit test này không kiểm tra middleware, SQL driver, APM hoặc dump. Cần integration test và cấu hình bảo mật của từng sink.

## 24. Ma trận kiểm thử chống rò password hash

| Test case | Kết quả mong đợi |
| --- | --- |
| Signup Argon2id thành công | Không log password, salt, PHC string |
| Login Argon2id sai | Ghi mismatch enum, không in candidate/hash |
| Login bcrypt legacy | Không log bcrypt string/prefix kèm digest |
| Login scrypt/PBKDF2 legacy | Không log derived key/salt |
| Argon2id encoded record malformed | Fail closed, error code có kiểm soát |
| Argon2id memory cost quá cao | Chặn trước KDF, không dump full record |
| Bcrypt cost/prefix không được phép | Lỗi nội bộ, không log verifier |
| PBKDF2 PRF/iterations không hợp lệ | Không log toàn bộ metadata chưa validate |
| Rehash sau login thành công | Audit event rehash, không chứa old/new hash |
| Rehash CAS conflict | Chỉ log CAS_CONFLICT/revision hợp lệ |
| Password change | Không ghi old/new password/verifier |
| Reset password | Không log reset token và password mới |
| MFA recovery code dùng một lần | Không ghi recovery code hoặc OTP |
| WebAuthn/MFA provider lỗi | Không ghi secret/assertion nhạy cảm |
| Pepper key hoặc KMS unavailable | Không log pepper/key; fail closed |
| Rate limiter từ chối | Outcome throttled, không request body |
| MFA chưa hoàn tất | Không cấp full session, không log token |
| ORM dataclass repr | Không lộ encoded password hash |
| SQL UPDATE password_verifier | Bind values không bị log |
| HTTP gateway logging | Không capture auth request/response body |
| APM capture locals | Không có password, verifier hoặc pepper |
| Distributed trace | Không có Authorization/Cookie/hash |
| Metrics labels | Không có password/hash/account PII |
| Transactional outbox | Payload không chứa verifier/token |
| CI failure | Assertion không in credential object |
| Crash dump policy | ACL, retention, access audit phù hợp |
| Logger DEBUG bật tạm thời | Không tạo bản sao password/hash |
| SDK/ORM/driver upgraded | Allowlist và redaction vẫn hoạt động |
| Multi-region auth | Tất cả instances áp dụng policy giống nhau |
| Unicode composed/decomposed | Không log text/bytes của password |
| Breached-password checking | Không ghi input password/verifier vào telemetry |
| Online guessing simulation | Counters có ích, không chứa secret |
| Log export/archive | Phân quyền, retention và không có credential material |

### Các câu hỏi khi review test

- Test đã kiểm tra **đường ngoại lệ**, hay chỉ login thành công?
- Data model có thể serialize thêm field khi nâng version?
- SQL bind logger có bị bật bởi một debug flag chung?
- Có endpoint admin/legacy bypass cấu hình logger thông thường?
- APM/collector có thu dữ liệu ở phía proxy trước khi app scrub?
- Có thể xuất logs/traces sang vendor hoặc support ticket không?
- Có thống kê account-level trong security audit mà không đưa account ID vào metric labels?
- Có bằng chứng “request body không được thu” thay vì chỉ “sample log không thấy password”?

## 25. Khi phát hiện password hash đã bị log: incident response

Đừng chỉ xóa lệnh logger trong source rồi kết luận sự cố kết thúc. Một bản log có thể đã được gửi tới nhiều nơi, index, archive hoặc backup.

### Các bước đề xuất

1. **Containment:** tắt nguồn capture mới, hạn chế read/export log không cần thiết, không làm hỏng bằng chứng.
2. **Xác định phạm vi:** tìm mốc thời gian, auth endpoints, tenants, services, regions, log sinks, exports và vendors liên quan.
3. **Phân loại vật liệu:** plaintext password, encoded verifier, salt, pepper, reset token hay session token? Có lộ kết hợp không?
4. **Đánh giá khả năng truy cập:** ai được xem, có truy vấn/export bất thường, log storage có bị công khai không?
5. **Bảo toàn bằng chứng tối thiểu:** tuân thủ incident response, legal hold và quyền riêng tư; không xóa mù evidence cần điều tra.
6. **Giảm tác hại:** nếu session/reset tokens bị lộ, thu hồi theo loại; nếu verifier bị lộ, đánh giá forced reset, MFA và mật khẩu yếu dựa trên threat model.
7. **Xử lý pepper nếu lộ:** rotation và migration theo scheme/version, không quên pepper có thể bảo vệ thêm khi chỉ DB hash bị lộ.
8. **Làm sạch bản sao:** phối hợp log provider, collector, backup/archives, retention và quy trình xóa có kiểm soát.
9. **Giám sát tiếp diễn:** credential stuffing, login anomalies, unexpected reset và account takeover.
10. **Root cause:** xác định nguồn capture, schema, serializer/SDK/ORM config và vì sao test không phát hiện.
11. **Regression:** xây sentinel tests trên mọi sink, thêm review gate cho auth telemetry.
12. **Thông báo theo policy và quy định áp dụng:** không tự tuyên bố nghĩa vụ nếu chưa xác minh phạm vi và yêu cầu.

### Không phải mọi sự cố lộ hash đều có mức độ giống nhau

Một Argon2id verifier với cost phù hợp, mật khẩu khó đoán và pepper không lộ có rủi ro khác với legacy hash yếu hoặc plaintext password. Nhưng sự khác biệt này chỉ ảnh hưởng **đánh giá tác động**, không làm thay đổi nguyên tắc “không nên log verifier”.

### Không sao chép hash sang ticket khi điều tra

Dùng incident ID, correlation ID, scheme/cost bucket và đường dẫn bằng chứng ở kho hạn quyền. Không paste PHC string vào chat, email hoặc dashboard screenshot để chứng minh leak — sẽ tạo thêm bản sao.

## 26. Checklist triển khai

### Trong code

- [ ] Không gọi logger với password, password_hash, encoded verifier, salt, pepper, token.
- [ ] Auth event dùng allowlist fields/enum values.
- [ ] Không truyền full credential/account/request object vào logger.
- [ ] Không đưa raw exception.message vào auth logs.
- [ ] Không log toàn bộ KDF parameters/digest chỉ để biết migration progress.
- [ ] Không dùng SHA-256(password) hoặc substring(hash) làm fingerprint.
- [ ] Không lưu password/hash trong event/outbox/notification payload.

### Trong hạ tầng

- [ ] Proxy/gateway không log body các auth routes.
- [ ] ORM/SQL driver không log bind values của credential fields.
- [ ] APM/tracing không capture Authorization/Cookie/body/local secrets.
- [ ] Error reporting/stack trace có sensitive-data policy.
- [ ] Log collector/spool/cache được mã hóa và hạn quyền.
- [ ] Metrics không dùng account ID/email/hash làm labels.
- [ ] Auditing có mục đích/retention/quyền phù hợp.
- [ ] Log exports, archives và vendor access được kiểm soát.
- [ ] Debug flags không thay đổi cam kết never-log-secrets.

### Trong kiểm thử và vận hành

- [ ] Test với fixture giả cho signup/login/change/reset/rehash/recovery.
- [ ] Kiểm tra exception paths và malformed verifier records.
- [ ] Kiểm tra SQL binds, proxy, trace, APM, event queue và CI output.
- [ ] Test lại sau khi nâng thư viện/logger/ORM/runtime.
- [ ] Có runbook xử lý rò password verifier.
- [ ] Vẫn duy trì KDF cost bounds, rate limits, MFA và session revocation.

## 27. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Hash một chiều nên công khai được” | Hỗ trợ offline guessing | Không log verifier |
| In PHC string khi verify sai | Dễ lấy salt/cost/digest từ SIEM | Log outcome/error_code |
| In salt cùng verifier | Hoàn chỉnh dữ liệu thử password | Chỉ lưu ở credential store |
| Log pepper/key khi KMS lỗi | Mất lớp bảo vệ bổ sung | Fail closed, log KMS status |
| Log raw request body để debug | Lộ password/OTP/token | Tắt capture ở auth paths |
| Dump ORM account object | Encoded verifier đi vào repr/JSON | Explicit safe projection |
| Dựa vào regex che argon2id | Bỏ sót bcrypt/scrypt/PBKDF2/aliases | Allowlist, scrub dự phòng |
| Chỉ che ở log collector | Dữ liệu có thể đã bị capture trước | Chặn tại nguồn |
| Sample APM 1% rồi thu secret | Một trace vẫn làm lộ hash | Tắt sensitive attributes |
| Log SHA-256(password) | Bị đoán ngoại tuyến rất nhanh | Random correlation ID |
| Gắn hash/account ID vào metric label | Rò dữ liệu, high cardinality | Nhãn hữu hạn |
| Prepared statement nhưng in SQL binds | Lộ new_hash trên UPDATE | Tắt sensitive bind logging |
| Đẩy hash vào PASSWORD_CHANGED outbox | Queue/DLQ giữ credential | Metadata event only |
| Gộp rehash và password change audit | Thông báo/forensics sai | Phân biệt event semantics |
| Chỉ test emitter trong unit test | APM/ORM/gateway chưa được kiểm tra | End-to-end sentinel |
| Cho support xem full auth logs | Tăng bề mặt lộ credential | Role-based access và retention |
| Xóa tất cả log khi phát hiện leak | Mất bằng chứng điều tra | Containment có kiểm soát |
| Coi mã hóa log là được phép ghi hash | Người có quyền vẫn đọc được | Data minimization |
| Lộ hash rồi bỏ qua vì Argon2id mạnh | Có thể có weak/reused passwords | Incident risk assessment |
| KMS lỗi thì bỏ pepper cho login | Authentication downgrade | Fail closed |

## 28. Bài tập tình huống

Một ứng dụng dùng Argon2id cho tài khoản mới và bcrypt/PBKDF2 cho legacy. Hệ thống có ORM, API gateway, APM, SIEM và security audit. Sau một lần bật DEBUG, đội vận hành phát hiện một số log có encoded password verifier.

Có các đề xuất:

- **A:** Giữ nguyên vì verifier không phải plaintext.
- **B:** Bỏ trường verifier khỏi log source, chỉ để outcome, scheme, policy, error_code và request_id.
- **C:** Tắt sensitive SQL bind logging và API gateway body capture cho auth routes.
- **D:** Dùng regex xóa đoạn bắt đầu bằng argon2id, không cần sửa logger.
- **E:** Log SHA-256(password) để tìm người dùng nhập lại cùng password.
- **F:** Kiểm tra APM/error reports/exports và xử lý sự cố các bản sao đã tồn tại.
- **G:** Ghi audit event có account ID hạn quyền, event type và credential version, không hash.

### Câu hỏi 1. Những đề xuất nào hợp lý nhất?

**Gợi ý:** B, C, F và G. Chúng ngăn capture mới, giữ metadata cần thiết, quản lý sự cố và audit theo mục đích.

### Câu hỏi 2. Vì sao A sai?

**Gợi ý:** Verifier với salt/parameters cho phép offline guessing, dù không có phép decrypt trực tiếp.

### Câu hỏi 3. D có thể là lớp phụ nhưng không đủ vì sao?

**Gợi ý:** Bỏ sót format khác, values đã serialized, SQL binds, APM capture trước filter; phải chặn ở nguồn và dùng allowlist.

### Câu hỏi 4. E có thể làm tình hình tệ hơn thế nào?

**Gợi ý:** SHA-256(password) rất nhanh để dò từ điển; nó cũng theo dõi reuse của secret qua sự kiện.

### Câu hỏi 5. Nếu chỉ 1% trace được sample, có cần sửa APM không?

**Gợi ý:** Có. Mọi trace chứa secret được thu vẫn là một bản lộ; sampling không phải bảo vệ dữ liệu.

### Câu hỏi 6. Tại sao prepared statements không giải quyết việc ORM log encoded hash?

**Gợi ý:** Parameterization chống SQL injection, không tự tắt logging của bind values.

### Câu hỏi 7. Nếu log có cả pepper thật, nhóm bảo mật nên chú ý điều gì?

**Gợi ý:** Pepper là secret dùng để bổ sung bảo vệ khi DB hash lộ. Khi pepper lộ, cần đánh giá key rotation và migration cùng impact đối với account.

### Câu hỏi 8. Vì sao audit PASSWORD_VERIFIER_REHASHED không chứa old/new hash?

**Gợi ý:** Audit chỉ cần biết đã nâng scheme/policy/revision và commit, không cần sao chép credential material sang hệ thống khác.

### Câu hỏi 9. Có thể chỉ tìm hash bằng regex trong application logs rồi kết luận không leak?

**Gợi ý:** Không. Phải kiểm tra gateway, ORM, traces, error reports, queue, CI, exports và các format không khớp regex.

### Câu hỏi 10. Nếu người dùng có password khó đoán, có thể cho log verifier riêng người này không?

**Gợi ý:** Không. Không thể khẳng định entropy mọi password; data minimization và telemetry policy nên áp dụng chung, không tùy vào suy đoán độ mạnh.

## 29. Câu hỏi tự kiểm tra

**1. Vì sao encoded Argon2id hash vẫn cần được bảo vệ?**  
Vì người có hash/salt/parameters có thể thử password candidates ngoại tuyến.

**2. Online rate limiting có chặn offline cracking từ log dump không?**  
Không. Attacker thử tại máy riêng; cần KDF có chi phí đủ cao và password khó đoán.

**3. Salt có phải secret như pepper không?**  
Không. Salt thường công khai, còn pepper là secret. Nhưng không cần nhân bản salt/verifier vào logs.

**4. Có nên log verifier khi KDF lỗi để debug?**  
Không. Dùng error code, scheme, policy/version và điều tra hạn quyền.

**5. Vì sao allowlist logging tốt hơn dump object rồi redact?**  
Vì object không có các trường không được phép ngay từ đầu, giảm rủi ro field/serializer biến thể.

**6. Dùng prepared SQL có ngăn ORM log password_hash?**  
Không. ORM vẫn có thể in bind values, phải cấu hình riêng.

**7. Sampling trace có thay thế redaction không?**  
Không. Một trace chứa secret vẫn là leak.

**8. Có nên log fast hash của password để nhận diện lặp lại không?**  
Không. Nó tạo một giá trị dễ dò đoán và liên kết bí mật.

**9. Metrics có nên gắn password hash hoặc account_id làm label?**  
Không. Dùng enum/nhãn hữu hạn và audit riêng với quyền phù hợp.

**10. Rehash có phải password changed không?**  
Không. Rehash thay verifier cho cùng password đã xác minh, cần event semantics riêng.

**11. Khi nào một test không thấy marker trong log đủ để chứng minh toàn hệ thống an toàn?**  
Không có test đơn lẻ nào chứng minh tuyệt đối; cần kiểm thử từng sink và kiểm soát data flow.

**12. Nếu hash từng lọt vào SIEM, chỉ sửa code có đủ không?**  
Không. Phải khoanh vùng, xử lý bản sao đã lưu, đánh giá sự cố và ngăn tái diễn.

**13. Pepper/KMS không khả dụng có được verify bỏ pepper không?**  
Không. Fail closed.

**14. Có thể log scheme và cost bucket không?**  
Có nếu cần, bằng giá trị giới hạn và không kèm verifier hay PII không cần thiết.

**15. Vì sao cần kiểm tra exception reporter?**  
Nó có thể tự thu error.message, request body, local variables hoặc context nhạy cảm.

**16. Log policy có thay thế Argon2id/salt/work factor không?**  
Không. Log minimization giảm các bản sao nhạy cảm; KDF làm offline guessing đắt hơn nếu verifier vẫn lộ.

## Ghi nhớ cốt lõi

**Password hash là dữ liệu nhạy cảm dù password KDF là một chiều.** Một encoded verifier Argon2id/bcrypt/scrypt/PBKDF2 cùng salt/parameters có thể giúp attacker thử đoán password ngoại tuyến. Vì vậy **không log password, verifier, salt, pepper, OTP, recovery/reset token và session token**. Giữ tính quan sát bằng **structured events theo allowlist**: outcome, error_code, scheme, policy version, duration bucket, request_id và audit revision có phân quyền. Ngăn capture tại nguồn trong **application logger, SQL/ORM binds, proxy, APM/traces, exception reports, queues và CI**; redaction chỉ là lớp dự phòng. Kiểm thử với fixture giả trên mọi sink, giới hạn quyền đọc/retention, có incident runbook khi log bị lộ. Tiếp tục dùng **KDF mạnh, salt riêng, work factor phù hợp, MFA, rate limiting và quản lý phiên**: bảo vệ log và bảo vệ password verifier là hai lớp bổ sung, không thay thế nhau.

## Tài liệu tham khảo

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu nhạy cảm không nên log, bảo vệ log storage và security events.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper và cost.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limit, MFA, chống enumeration và luồng xác thực.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý secret, quyền và rotation.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — xử lý lỗi và tránh lộ thông tin.
- [MITRE CWE-532 — Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — rủi ro secret trong log.
- [MITRE CWE-209 — Generation of Error Message Containing Sensitive Information](https://cwe.mitre.org/data/definitions/209.html) — tiết lộ qua error message.
- [Python logging documentation](https://docs.python.org/3/library/logging.html) — logger, handler và formatter.
- [Python Logging Cookbook](https://docs.python.org/3/howto/logging-cookbook.html) — ngữ cảnh, structured logs và patterns.
- [OpenTelemetry — Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/) — bảo vệ dữ liệu nhạy cảm trong telemetry pipeline.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — metadata và attributes trong traces.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — thiết kế Argon2id và tham số.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets và bảo vệ authenticator.


