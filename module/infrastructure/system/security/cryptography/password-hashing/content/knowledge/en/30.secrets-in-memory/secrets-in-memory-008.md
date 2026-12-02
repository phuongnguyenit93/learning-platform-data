# Secret trong crash report: bảo vệ mật khẩu, token và khóa trong dữ liệu chẩn đoán

## 1. Vì sao crash report có thể làm lộ bí mật?

Trong chương **Secret và bộ nhớ**, bài **“Secret trong crash report”** tập trung vào một đường rò rỉ không hiển nhiên: **dữ liệu chẩn đoán lỗi có thể chứa mật khẩu nguyên văn, bearer token hoặc khóa bí mật đang nằm trong bộ nhớ tiến trình**, dù ứng dụng chỉ lưu password hash an toàn trong database.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, người học tìm hiểu việc lưu và xác minh mật khẩu chống dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh **Argon2id, bcrypt, scrypt, PBKDF2**; sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Những kỹ thuật này bảo vệ **credential đã lưu**, nhưng không khiến plaintext password vừa nhập tự biến mất khỏi RAM.

Ví dụ, người dùng đăng nhập qua TLS; Auth service nhận password ứng viên, lấy salt/cost đã lưu, chạy Argon2id và nhận kết quả khớp hoặc không khớp. Trong thời gian xử lý, password có thể tồn tại trong chuỗi HTTP, buffer UTF-8, bản sao native hoặc đối tượng request. Nếu worker crash, hệ điều hành hoặc error SDK có thể tạo **stack trace có local variables, heap snapshot hoặc core dump** và gửi lên nền tảng giám sát. Người có quyền đọc report có thể có ít quyền đối với database credential nhưng vẫn truy cập được secret vô tình xuất hiện trong đó.

**Mục tiêu sau bài:**

1. Phân biệt error event, stack trace, heap snapshot, minidump và full core dump.
2. Nhận diện thời điểm password, token, pepper và khóa hạ tầng tồn tại trong bộ nhớ.
3. Xây dựng threat model cho đường tạo, lưu, chuyển và chia sẻ crash report.
4. Thiết kế event **allowlist** không nhúng request body, token hoặc exception text.
5. Đánh giá chính sách dump theo runtime, hệ điều hành, container và collector.
6. Hiểu giới hạn của GC, immutable string, zeroization và memory locking.
7. Bảo vệ kho report bằng RBAC, mã hóa, retention, audit và quy trình ngoại lệ.
8. Kiểm thử với **secret giả lập** mà không phát tán credential thật.
9. Xây dựng quy trình ứng phó nếu report đã lộ password hoặc token.
10. Gắn việc quản lý RAM với password KDF, KDF worker pool và luồng xác thực.

**Thông điệp chính:** “Không ghi password vào logger” là cần thiết nhưng **chưa đủ** nếu tiến trình vẫn tự động xuất vùng nhớ chứa password sang crash collector.

## 2. Không phải mọi crash report đều giống nhau

Cần biết chính xác loại hiện vật mà môi trường đang thu. Tên “crash report” không tự nói lên lượng dữ liệu mà người nhận có thể đọc.

| Loại hiện vật | Thành phần thường gặp | Nguy cơ secret |
|---|---|---|
| **Error event có cấu trúc** | Mã lỗi, phase, release, trace ID, latency | Rò rỉ nếu người tạo event đính kèm object/request hoặc giá trị nhập |
| **Stack trace văn bản** | Hàm, file, line, exception message | Có thể có password nếu message, breadcrumbs hoặc formatter in input |
| **Trace kèm local variables** | Call stack và giá trị biến ở từng frame | Có thể ghi password ứng viên, token, buffer hoặc password hash |
| **Heap snapshot** | Object graph, string, buffer, tham chiếu | Có thể giữ nguyên bản sao secret còn trên heap |
| **Core dump / full process dump** | Các vùng nhớ, stack/heap/native memory và trạng thái máy tùy cấu hình | Có khả năng chứa plaintext password, key, JWT, token, credential |
| **Minidump** | Một phần register, stack hoặc memory được chọn | Nhỏ hơn không đồng nghĩa không có secret |
| **OOM diagnostic** | Heap dump hoặc profiler khi thiếu RAM | Có thể thu đúng thời điểm vùng nhớ chứa credential vẫn sống |
| **Breadcrumbs và request capture** | URL, header, HTTP body, sự kiện trước lỗi | Có thể ghi token, OTP, reset link hoặc password |
| **Browser/mobile crash analytics** | Component state, DOM/props, network trail, session replay | Có thể thu nội dung biểu mẫu nếu chưa mask từ nguồn |

**Stack trace thuần văn bản** thường không tương đương với full heap dump, nhưng một `ValueError` được tạo bằng cách nối `request_body` vào thông điệp lỗi cũng có thể mang password. Ngược lại, một heap dump có thể chứa secret ngay cả khi không có dòng log nào nhắc đến secret.

### 2.1. Dữ liệu đi xa hơn trang dashboard

Một sự kiện có thể được sao chép từ process vào agent, queue, object storage, SaaS, backup, email cảnh báo, chatops, ticket hỗ trợ và laptop của kỹ sư. Mỗi bước là một **ranh giới phân quyền và lưu trữ**. Xóa một sự kiện trên dashboard không bảo đảm những bản sao này đã biến mất.

### 2.2. Phạm vi lỗi phụ thuộc công cụ

Minidump, JVM heap dump, V8 heap snapshot và Linux core dump có format, mức thu và rủi ro khác nhau. Cần xác nhận **cấu hình thu thực tế**, bao gồm những tùy chọn tự động upload, thu local variables, headers, request body và mức memory capture. Không dùng chữ “mini”, “sanitized” hoặc “internal only” như một bằng chứng mật mã.

## 3. Secret đi qua bộ nhớ của luồng đăng nhập thế nào?

```mermaid
flowchart TD
    A["Client gửi password qua TLS"]
    B["Auth service giải mã / parse request"]
    C["Password ứng viên trong string/buffer"]
    D["DB trả stored hash, salt, cost"]
    E["KDF verify: Argon2id/bcrypt/scrypt/PBKDF2"]
    F["Đối chiếu kết quả, account/MFA policy"]
    G["Phát session/refresh/access token"]
    H["Crash handler / APM / OS collector"]
    I["Heap snapshot hoặc raw process dump"]
    J["Report storage / ticket / vendor"]
    A --> B --> C --> E
    D --> E
    E --> F --> G
    C -. "Secret có thể còn trong RAM" .-> I
    E -. "Native buffers" .-> I
    G -. "Bearer token trong RAM" .-> I
    H --> J
    I --> H
```

Nguồn bản sao secret có thể là:

- HTTP parser/validation tạo string hoặc JSON object `password`.
- Middleware nhận `new_password`, `current_password`, `otp`, `reset_token` hoặc `Authorization` header.
- Unicode/UTF-8 conversion tạo thêm `bytes` hoặc `Buffer`.
- KDF wrapper chuyển password sang thư viện native.
- Closure, promise, callback hoặc queue giữ request object lâu hơn cần thiết.
- Error formatter in local variables hoặc biểu diễn toàn bộ object.
- GC chưa thu hồi vùng nhớ, hoặc vùng nhớ đã giải phóng nhưng chưa được ghi đè.

Một hệ thống có thể không giữ secret ở **mọi** vị trí trên, nhưng chỉ cần **một bản sao** còn hiện hữu lúc crash là đủ để tạo rủi ro. Không thể suy từ việc hàm đã `return` rằng mọi chuỗi password đã được xóa khỏi memory.

### 3.1. Stored hash và plaintext là hai loại dữ liệu khác nhau

Stored hash Argon2id/scrypt/bcrypt/PBKDF2 chứa dữ liệu cần verify như salt, cost, digest và scheme. Nó không phải plaintext và không có “giải mã” thông thường để lấy lại password. Tuy vậy, người lấy được hash có thể thực hiện **dò đoán ngoại tuyến**; vì thế không đưa toàn bộ password hash vào crash report hoặc debug object.

Password ứng viên hiện diện khi verify lại nguy hiểm theo cách khác: nếu lộ nguyên văn, đối thủ **không cần đoán offline** nữa. Họ có thể thử đăng nhập hoặc tái sử dụng mật khẩu ở nơi khác. KDF mạnh không xử lý được một bản sao plaintext đã lộ.

### 3.2. Những bí mật ngoài password

| Bí mật | Dạng xuất hiện trong RAM | Tác động tiềm tàng khi lộ |
|---|---|---|
| Password hiện tại/mới | HTTP body, string hoặc native buffer | Login trái phép, credential stuffing, mất quyền kiểm soát tài khoản |
| Session ID và access JWT | Header, cookie, token issuer, auth middleware | Truy cập API cho tới khi token bị thu hồi/hết hạn |
| Refresh token | Session store client, token endpoint, response buffer | Có thể xin access token mới nếu chưa revoke |
| Reset token, magic link, recovery code | Recovery endpoint và flow xử lý | Có thể thay password hoặc khôi phục quyền truy cập |
| Pepper, HMAC key, JWT signing key | Cấu hình, key cache hoặc thư viện native | Có thể gây ảnh hưởng rộng tùy thiết kế và quyền đi kèm |
| DB/KMS/API credentials | Client config, environment, connection pool | Rủi ro truy cập hạ tầng và kho credential |
| Dữ liệu cá nhân | Email, thiết bị, địa chỉ, recovery contact | Hỗ trợ phishing, liên kết hoặc lộ quyền riêng tư |

Không chỉ tìm trường tên `password`: một refresh token hoặc signing key có thể mang quyền lớn hơn nhiều so với password của một người.

## 4. Mô hình đe dọa cho crash-report pipeline

Một hệ thống cần xác định người nào có thể **tạo, thu, lưu, xem, tải, chia sẻ, xóa** báo cáo.

### 4.1. Các đối thủ và điểm yếu quyền truy cập

1. **Kỹ sư/support có quyền xem error dashboard** nhưng không được quyền đọc credential DB.
2. **Nhà cung cấp APM/crash SaaS** nhận dữ liệu để phân tích lỗi nhưng không cần raw password/token.
3. **Đối thủ xâm nhập report storage** hoặc có được public/presigned link.
4. **Người có đặc quyền trên container host** có thể truy cập raw dump, snapshot hoặc memory.
5. **Nhà cung cấp công cụ phụ** đọc attachment từ ticket, email, chat hoặc bộ phân tích tự động.
6. **Browser extension/script/session replay** thu input phía client trước khi gửi TLS.

Mỗi nhóm có năng lực và mức rủi ro khác nhau. Một bản dump được khóa trong môi trường khép kín có thể ít rủi ro hơn bản dump bị gửi tự động tới nhiều hệ thống, nhưng cả hai vẫn phải được phân loại là dữ liệu có khả năng chứa credential.

### 4.2. Ba câu hỏi bắt buộc

- **Report được tạo ở đâu?** Auth API, KDF worker, DB connector, gateway, mobile/web client, OS hoặc host?
- **Nó chứa những gì?** Event schema, error message, locals, body/header, heap, stack hoặc full process memory?
- **Ai có thể truy cập và retention bao lâu?** RBAC, vendor, backup, attachment, quyền download, thời hạn xóa?

Chỉ khi trả lời được cả ba câu hỏi mới có thể đánh giá đầy đủ nguy cơ. Thêm TLS cho collector là cần nhưng không làm endpoint nhận hoặc người có quyền xem dashboard không còn thấy secret.

## 5. Những lỗi lập trình làm lộ password qua exception

### 5.1. Ghép input vào message

```python
# MÃ GIẢ SAI — KHÔNG TRIỂN KHAI
raise ValueError("Bad login payload: " + str(request_body))
```

Nếu `request_body` chứa `password`, `otp` hoặc `reset_token`, exception message có thể đi vào stack trace được gửi lên bên thứ ba.

```javascript
// MÃ GIẢ SAI
throw new Error("Password rejected: " + newPassword);
```

Một error tracker có thể biến chuỗi này thành **nội dung tìm kiếm được** trong dashboard. Không gửi dữ liệu credential vào exception message ngay từ nguồn.

### 5.2. Chụp nguyên request hoặc ORM entity

```text
# MÃ GIẢ SAI
captureException(error, { requestBody: request.body })
log.error({ headers: request.headers, user: userEntity })
trace.setAttribute("password", candidatePassword)
```

Cả `Authorization`, `Cookie`, `password_hash` và `reset_token` đều có thể xuất hiện trong object. Kể cả ứng dụng không gọi trực tiếp, HTTP middleware, APM và error SDK có thể **tự động attach request/body/local variables**. Cần kiểm tra default setting và phiên bản thư viện.

### 5.3. Trace, baggage và query string

OpenTelemetry span attributes, baggage, correlation IDs hoặc exception breadcrumbs có thể đi qua nhiều service. Không tạo tag từ password/email/token; không ghi toàn bộ raw URL khi URL có reset token. Baggage đặc biệt có thể được chuyển tiếp sang các dịch vụ khác ngoài Auth service.

**Thay thế:** dùng route template `POST /auth/login`, mã lỗi ổn định và trace ID **độc lập**, không dẫn xuất từ thông tin tài khoản hay secret.

### 5.4. Expected mismatch không phải crash

Password sai là trạng thái thường gặp. Không gửi mọi `VerifyMismatchError` đến hệ thống crash reporting như một exception nghiêm trọng. Tách:

- **MISMATCH:** password ứng viên không khớp, xử lý login fail, chống user enumeration.
- **MALFORMED HASH:** credential data lỗi hoặc scheme không hỗ trợ, cần telemetry kỹ thuật.
- **KDF INTERNAL ERROR:** thư viện lỗi, resource policy fail hoặc bộ nhớ cạn.
- **DB ERROR:** lỗi đọc credential.
- **ACCOUNT POLICY FAILURE:** tài khoản khóa, MFA chưa hoàn tất, session bị thu hồi.

Các trạng thái có thể có **response chung** trước client nhưng phải phân biệt trong metrics nội bộ bằng **mã ổn định**, không gửi giá trị nhạy cảm.

## 6. Allowlist telemetry: dữ liệu tối thiểu vẫn đủ chẩn đoán

Không nên serialize toàn bộ request rồi cố xóa `password` bằng blacklist. Blacklist có thể bỏ qua `newPassword`, `pwd`, `secret`, `refreshCredential`, `authContext`, các bản sao lồng nhau hoặc tên do framework tự đặt.

**Allowlist** nghĩa là event chỉ có những field đã được thiết kế và kiểm tra:

```json
{
  "event_code": "AUTH_SERVICE_ERROR",
  "subsystem": "auth",
  "phase": "password_verification",
  "error_category": "KDF_INTERNAL_ERROR",
  "release": "build-2026-11",
  "correlation_id": "independent-random-id",
  "duration_bucket_ms": "100-500"
}
```

Đây là **ví dụ sự kiện giả**, không lấy từ người dùng thật. Nó cho phép nhóm vận hành nhận biết loại lỗi và thời điểm mà không thu raw password/hash.

| Loại dữ liệu | Quyết định mặc định |
|---|---|
| Event code, phase, release, latency bucket | Cho phép sau khi chuẩn hóa |
| Trace ID ngẫu nhiên không gắn PII | Có thể cho phép với quyền và retention phù hợp |
| Exception class theo nhóm cho phép | Có thể, không dùng raw `str(exc)` |
| Route template | Có thể, không dùng URL có token/query |
| Account ID/email | Chỉ khi có mục đích, phân quyền, retention riêng |
| Request body và form fields | **Không** |
| Authorization/Cookie headers | **Không** |
| Full password hash/salt/pepper | **Không** |
| OTP/reset token/session/access/refresh token | **Không** |
| Stack local variables | **Không** mặc định |
| Heap snapshot/core dump | **Không** mặc định |

**Lưu ý:** một event allowlist không bảo đảm crash collector riêng đã được tắt. Đó là hai luồng dữ liệu phải kiểm soát độc lập.
## 7. Thực hành Python: event lỗi chỉ có field được phép

Đoạn mã dưới đây minh họa việc **không nhận request hoặc exception object vào reporter**. Reporter chỉ biết các giá trị enum ổn định và tự tạo correlation ID ngẫu nhiên. Đây là ví dụ về **đường sự kiện do ứng dụng chủ động gửi**, không phải một giải pháp làm sạch heap dump.

```python
import secrets
from dataclasses import dataclass

PHASES = frozenset({
    "credential_lookup",
    "password_verification",
    "session_issuance",
})
CATEGORIES = frozenset({
    "DB_UNAVAILABLE",
    "KDF_INTERNAL_ERROR",
    "TOKEN_STORE_ERROR",
    "UNKNOWN_INTERNAL_ERROR",
})

@dataclass(frozen=True)
class SafeAuthEvent:
    code: str
    phase: str
    category: str
    correlation_id: str

def make_safe_event(phase: str, category: str) -> SafeAuthEvent:
    # Không thêm request body, exception message, password hoặc hash.
    if phase not in PHASES:
        phase = "password_verification"
    if category not in CATEGORIES:
        category = "UNKNOWN_INTERNAL_ERROR"
    return SafeAuthEvent(
        code="AUTH_SERVICE_ERROR",
        phase=phase,
        category=category,
        correlation_id=secrets.token_hex(12),
    )

class DemoReporter:
    def __init__(self):
        self.events: list[SafeAuthEvent] = []

    def emit(self, event: SafeAuthEvent) -> None:
        self.events.append(event)

def verify_password_step(candidate: str, encoded_hash: str,
                         verifier, reporter: DemoReporter) -> bool:
    # Production cần kiểm tra hash profile/cost, rate limit, KDF pool.
    try:
        return bool(verifier.verify(encoded_hash, candidate))
    except Exception:
        # Ví dụ đơn giản hóa nhánh lỗi thư viện. Password mismatch
        # phải được xử lý riêng khi triển khai verifier thật.
        reporter.emit(make_safe_event(
            "password_verification", "KDF_INTERNAL_ERROR"
        ))
        # Không serialize exception cũ hoặc request.
        raise RuntimeError("Authentication service unavailable") from None

class FailingTestVerifier:
    def verify(self, stored_hash: str, supplied: str) -> bool:
        raise RuntimeError("Synthetic failure")

reporter = DemoReporter()
try:
    verify_password_step(
        "FAKE-PASSWORD-TEST-ONLY",
        "$not-a-real-stored-hash",
        FailingTestVerifier(),
        reporter,
    )
except RuntimeError:
    pass

assert len(reporter.events) == 1
assert reporter.events[0].code == "AUTH_SERVICE_ERROR"
assert "FAKE-PASSWORD" not in repr(reporter.events)
```

**Điểm đúng trong phạm vi ví dụ:** `SafeAuthEvent` không có chỗ đặt password, hash, token hoặc raw exception. Người vận hành vẫn thấy `KDF_INTERNAL_ERROR`, phase và correlation ID để điều tra.

**Giới hạn phải hiểu rõ:**

- `raise ... from None` **không zeroize** exception hoặc password; nó chỉ thay cách hiển thị chained exception.
- Một error SDK toàn cục có thể tự thu `locals`, request hoặc heap **ngoài** sự kiện do `DemoReporter` tạo.
- Unit test `repr(reporter.events)` không chứng minh tất cả hệ thống chẩn đoán đã sạch.
- Mã mẫu chưa có DB, Argon2id/bcrypt, MFA, session hoặc chống brute-force.
- Trong production, **password mismatch bình thường** phải được xử lý riêng; không biến mọi lần nhập sai thành KDF crash.
- Một `except Exception` bao quát chỉ minh họa đường báo lỗi; hệ thống thật cần taxonomy và cách xử lý exception cụ thể.

### 7.1. Đừng đặt secret vào `error.context`

Dù `message` của exception an toàn, các trường `context`, `extra`, `tags`, breadcrumbs, request URL và HTTP headers vẫn có thể chứa secret. Hợp đồng dữ liệu của reporter phải bao gồm **mọi field mà SDK có thể tự thêm**, không chỉ phần code truyền vào.

## 8. Thực hành Node.js: ngăn object request lan sang telemetry

JavaScript/Node có thể giữ password trong string, `Buffer`, closure hoặc request body. Một exception có thể kéo theo object chứa những trường đó khi một framework gọi `captureException` tự động.

Mẫu dưới đây chỉ cho phép năm field chẩn đoán, không nhận `req`, `res`, `error` hoặc object bất kỳ:

```javascript
const { randomBytes } = require("node:crypto");

const VALID_PHASES = new Set([
  "credential_lookup",
  "password_verification",
  "session_issuance",
]);

const VALID_ERRORS = new Set([
  "DB_UNAVAILABLE",
  "KDF_INTERNAL_ERROR",
  "TOKEN_STORE_ERROR",
  "UNKNOWN_INTERNAL_ERROR",
]);

function makeSafeAuthDiagnostic(phase, category) {
  return Object.freeze({
    code: "AUTH_SERVICE_ERROR",
    subsystem: "auth",
    phase: VALID_PHASES.has(phase)
      ? phase : "password_verification",
    category: VALID_ERRORS.has(category)
      ? category : "UNKNOWN_INTERNAL_ERROR",
    traceId: randomBytes(12).toString("hex"),
  });
}

function exportSafeDiagnostic(event) {
  // Stub minh họa: chỉ nhận field do ứng dụng định nghĩa.
  return {
    code: event.code,
    subsystem: event.subsystem,
    phase: event.phase,
    category: event.category,
    traceId: event.traceId,
  };
}

const event = exportSafeDiagnostic(
  makeSafeAuthDiagnostic(
    "password_verification", "KDF_INTERNAL_ERROR"
  )
);
if ("password" in event || "authorization" in event) {
  throw new Error("Telemetry schema violation");
}
```

Không nên gọi `console.error(error, request)` trong Auth handler: runtime hoặc logger có thể in cả object, bao gồm password, JWT hoặc cookie. Không để error middleware mặc định log body của những route như `/login`, `/password/change`, `/reset` và `/mfa/recovery`.

**Mẫu Node.js chỉ kiểm soát explicit event.** Một V8 heap snapshot, inspector hoặc crash reporter có quyền đọc process vẫn có thể thấy string/buffer từ request. Do đó vẫn phải thực hiện kiểm soát thu raw dump ở tầng khác.

## 9. Giảm core dump tại hệ điều hành và container

Không có một công tắc duy nhất dành cho mọi hệ điều hành, runtime hoặc nền tảng cloud. Cần xác định đường thu dữ liệu **từ process tới host collector**.

### 9.1. Linux: giới hạn theo tiến trình

Một cách giảm khả năng tạo core file trong một shell khởi chạy dịch vụ là:

```sh
# Ví dụ cho process này và các tiến trình con của nó;
# KHÔNG đồng nghĩa tắt mọi cơ chế dump/heap snapshot của host.
ulimit -c 0
exec ./auth-service
```

Trong cấu hình **systemd** có thể xét:

```ini
# Ví dụ phần thiết lập service unit.
[Service]
LimitCORE=0
```

Cần kiểm tra kết quả trên **môi trường triển khai thực**, không suy rằng tài liệu cấu hình chắc chắn đã được áp dụng. Những cơ chế như core collector, `core_pattern`, systemd-coredump, công cụ có quyền `ptrace`, container host và heap profiler độc lập vẫn cần xem xét.

**Không chạy những thay đổi toàn host để “tắt mọi coredump” mà chưa phối hợp vận hành**: nhiều dịch vụ khác có thể cần điều tra lỗi. Ưu tiên chính sách theo workload/nhóm service và quy trình ngoại lệ được phê duyệt.

### 9.2. Container và Kubernetes

Một container có thể không có full quyền trên host, nhưng **collector trên host** có thể thu dữ liệu khi process gặp lỗi. Bản dump có thể xuất ra thư mục host hoặc được một agent upload trước khi pod bị xóa.

Các điểm cần xác nhận:

- Process limit thực sự có hiệu lực ở entrypoint/worker, kể cả khi service manager khởi chạy khác shell.
- Debug/observability sidecar và crash collection có được bật không?
- Pod logs, node-level agent, volume mount hoặc diagnostic attachment có nhận secret không?
- Service account, cluster RBAC và quyền download hiện vật có được giới hạn?
- Khi pod bị OOM-killed, thành phần nào tạo report và dữ liệu được giữ bao lâu?

**Một pod không giữ file `core` không chứng minh host hoặc vendor không giữ bản sao**.

### 9.3. Windows và macOS

Windows Error Reporting, LocalDumps hoặc công cụ diagnostic có thể tạo **minidump hoặc full dump** theo policy. macOS có crash diagnostics và các dạng dump khác nhau. Phải biết dạng report đang bật, đường lưu, quyền truy cập và cách đồng bộ/upload.

Không gửi process dump từ Auth service qua email, ticket hay công cụ chia sẻ file thông thường. Nếu cần giữ, xếp nó vào **dữ liệu có khả năng chứa secret có đặc quyền cao**, có phê duyệt, mã hóa, audit và retention.

### 9.4. Các công tắc giảm dump không thay bảo vệ logger

`ulimit -c 0` có thể giảm một loại core dump của tiến trình liên quan, nhưng **không tắt** ứng dụng tự gửi request body, APM tự ghi local variables, heap snapshot bằng profiler hoặc một SaaS crash SDK. Cấu hình phòng vệ phải kết hợp **app + runtime + OS + host + data pipeline**.

## 10. Runtime và framework: nơi bí mật được capture ngoài ý muốn

| Môi trường | Điểm cần kiểm tra | Cách giảm rủi ro |
|---|---|---|
| **Python** | Exception middleware, traceback formatter, include locals, interactive debugger | Không ghi body/locals, tắt debug mode công khai, dùng event schema |
| **Node.js/V8** | `process.report`, heap snapshot, inspector, uncaught exception SDK | Kiểm soát auto report, quyền inspector và upload |
| **JVM/Java** | Error logger, `-XX:+HeapDumpOnOutOfMemoryError`, `jcmd`, profiler | Xem heap dump flags, đường dẫn, quyền và retention |
| **Go** | Panic trace, runtime debug, core dump của OS | Tránh `fmt` object có secret, quản lý traceback/dump |
| **.NET** | Exception tracking, managed dump, profiler, request enrichment | Giới hạn context, tắt dump rộng mặc định, phân quyền công cụ |
| **Browser** | Session replay, DOM capture, analytics, component state | Mask input từ nguồn, giảm third-party script, CSP |
| **Mobile** | Crash SDK, breadcrumbs, network request capture, native dump | Không thu password/OTP/token, giới hạn attachment |
| **KDF worker native** | Native allocator, buffer IPC, exception hoặc OOM | Giới hạn work queue/RAM, kiểm soát dump như Auth API |

### 10.1. Python locals và debug exception page

Một traceback văn bản thông thường chỉ liệt kê file, dòng và hàm; **không mặc nhiên hiển thị toàn bộ local variables**. Nhưng framework hoặc IDE/debugger có thể bật hiển thị locals. Với route chứa password, điều đó có thể đưa `password_candidate` hoặc `new_password` vào giao diện debug.

Không mở interactive debugger ra mạng công khai. Kiểm tra riêng hành vi exception handler của framework ở chế độ production.

### 10.2. JVM heap dump khi OOM

Heap dump có ích để tìm memory leak, nhưng có thể chứa string và byte array từ request. Một tính năng tự động tạo dump khi `OutOfMemoryError` không nên mặc định tải dump tới shared bucket của cả tổ chức.

Trước khi thu raw heap, thử metrics, allocation profile có giới hạn, sampling và tái hiện sự cố bằng **synthetic credentials** trên môi trường cách ly.

### 10.3. Node diagnostic report và biến môi trường

Một diagnostic report dạng JSON thường khác V8 heap snapshot, nhưng vẫn có thể thu command line, process configuration hoặc context khác tùy runtime/cấu hình. Không truyền password hoặc signing key trong **command-line argument**.

Environment variables cũng có thể bị lộ qua một số công cụ chẩn đoán hoặc quyền truy cập process. Chúng không phải vùng nhớ “bất khả xâm phạm”. Nếu phải dùng secrets từ environment, phải kiểm soát reporter, quyền process và cách phát hành/rotation.

## 11. Zeroization: hữu ích nhưng không thể bảo đảm mọi bản sao đã biến mất

### 11.1. Immutable strings và garbage collection

Trong Python, JavaScript và nhiều ngôn ngữ quản lý bộ nhớ tự động, password thường đi qua string immutable:

```python
password = request_payload["password"]
password_bytes = password.encode("utf-8")
password = None
```

Việc gán `None` chỉ thay một tham chiếu. Nó không bảo đảm `password_bytes`, object request, frame exception, bản sao native hay vùng nhớ đã giải phóng đều đã bị ghi đè.

GC quản lý object lifetime và thu hồi memory, **không phải giao thức xóa bí mật an toàn ngay lập tức**. Crash có thể xảy ra trước bất kỳ bước cleanup nào.

### 11.2. Buffer mutable và giới hạn xóa bộ nhớ

Một số API/native library cho phép sử dụng buffer mutable rồi zeroize bằng primitive được thiết kế cho việc đó. Biện pháp này có thể giảm thời gian tồn tại của **buffer đúng đang được kiểm soát**, nhưng:

- Các bản sao trước đó có thể còn.
- Runtime/JIT có thể copy hoặc tối ưu một số thao tác.
- HTTP parser vẫn có thể giữ string bất biến.
- Native KDF có thể có buffer riêng.
- Heap/core dump có thể được thu đúng lúc buffer còn đang sử dụng.

Không dùng lời hứa “đã zeroize” thay cho chính sách hạn chế crash dump và quyền truy cập báo cáo.

### 11.3. Memory locking không tự chống dump

Một số cơ chế memory locking giúp giảm rủi ro swap ra đĩa trong điều kiện cụ thể, nhưng không ngăn debugger/core dump đọc vùng nhớ đang sống. Khi triển khai, phải hiểu giới hạn OS, resource quotas, fallback và các bản sao ở vùng khác.

### 11.4. Giảm lifetime, số bản sao và scope

Những biện pháp thực tế:

1. Không giữ password trong request-scoped object lâu hơn cần.
2. Không đưa password vào cache, queue bền vững, trace context hoặc retry job.
3. Giảm chuyển đổi encoding/copy không cần thiết.
4. Tách worker KDF theo ngân sách tài nguyên nhưng bảo vệ cả IPC và dump policy.
5. Không gắn secret với exception/message hoặc closure sống lâu.
6. Sử dụng thư viện mật mã chính thống, không tự viết zeroization hoặc thuật toán KDF khi chưa có yêu cầu/đánh giá phù hợp.

## 12. Pepper, signing key và các secret dài hạn

Password ứng viên thường chỉ cần dùng trong một thao tác verify. **Pepper, signing key hoặc DB credentials** có thể tồn tại lâu hơn trong memory vì được dùng xuyên suốt vòng đời process.

### 12.1. Giảm raw key material trong tiến trình

Khi phù hợp, có thể giữ key trong **KMS/HSM hoặc dịch vụ thực hiện phép mật mã**, để Auth service không nhận raw key. Điều này phụ thuộc thiết kế pepper, HMAC/signature, latency, quyền và availability.

**Không khẳng định dùng KMS nghĩa là key không thể lộ**, nếu ứng dụng gọi API để lấy raw key rồi cache nó trong process. Cần phân biệt mô hình “remote cryptographic operation” với “fetch secret as bytes”.

### 12.2. Tách khóa dài hạn và password theo policy

- Password hash nên được bảo vệ bằng Argon2id/bcrypt/scrypt/PBKDF2 với salt/cost phù hợp.
- Salt thường không bí mật; bản ghi hash vẫn có khả năng bị dò offline nếu bị lộ.
- Pepper nếu có là bí mật **ngoài password hash DB**, phải có quy trình rotation tương thích.
- Signing key hoặc token minting key ảnh hưởng đến khả năng giả mạo session và cần kiểm soát đặc quyền riêng.
- Không đưa secret vào exception, env dump, process argument, telemetry hoặc attachment.

Khi crash report chứa signing key, phạm vi xử lý sự cố có thể lớn hơn việc yêu cầu một người dùng đổi password.

## 13. Vận hành mà không cần full dump trong mỗi sự cố

Không thu raw heap/process dump theo mặc định **không đồng nghĩa đội vận hành không có số liệu**.

| Mục tiêu debug | Dữ liệu thay thế tương đối an toàn hơn | Điều không nên thu |
|---|---|---|
| KDF chậm | p50/p95/p99 verify latency, queue wait, worker active | Password ứng viên hoặc digest |
| OOM | RSS/memory usage, KDF concurrency, allocation class tổng hợp | Heap dump tự động lên dashboard rộng |
| DB timeout | Pool saturation, timeout count, latency | SQL statement có credential hoặc bind args |
| Login mismatch | Counter tổng hợp, rate limiting, anti-abuse | Full request, password, email ở tag public |
| Token issuance error | Mã lỗi token store, TTL bucket | Access/refresh token raw |
| Recovery failure | Event code, phase, lỗi kỹ thuật | Reset link, OTP, recovery code |
| Crash theo release | Build ID, stack summary đã kiểm soát | Request locals/body/Authorization header |
| Bảo mật phiên | Số lần revoke, stale epoch rejection | Session ID hoặc JWT nguyên văn |

### 13.1. Quy trình tăng chi tiết theo nhu cầu

1. Bắt đầu bằng metrics và structured events.
2. So sánh release và biểu đồ tài nguyên; tái hiện lỗi với tài khoản **giả lập**.
3. Nếu cần profiler, ưu tiên profile tổng hợp không chứa giá trị object khi có thể.
4. Nếu phải có raw dump, mở quy trình **phê duyệt ngoại lệ**, kho cách ly, người chịu trách nhiệm và thời hạn lưu.
5. Sau điều tra, xác minh việc xóa hiện vật và downstream copies theo chính sách.

**Không bật collect-all rồi mới dùng regex để làm sạch**. Bảo vệ mạnh nhất là không tạo ra hoặc không phát tán những hiện vật chứa secret khi không thật sự cần.
## 14. Phân quyền, lưu trữ và xóa crash report nhạy cảm

Trong một số sự cố phức tạp, thu raw dump có thể cần thiết để xác định lỗi native hoặc memory corruption. Khi đó nó phải là **ngoại lệ có kiểm soát**, không phải quyền mặc định của mọi kỹ sư hoặc dịch vụ giám sát.

### 14.1. Quy trình thu được phê duyệt

Trước khi tạo dump từ Auth service production, cần ghi rõ:

- **Mục đích:** câu hỏi điều tra nào không thể giải đáp bằng telemetry ít nhạy cảm hơn?
- **Phạm vi:** tiến trình/instance, loại dump, vùng nhớ, khoảng thời gian và điều kiện kích hoạt.
- **Rủi ro:** password, refresh token, signing key, pepper hoặc dữ liệu người dùng có thể xuất hiện.
- **Người phê duyệt:** chủ sở hữu hệ thống, security/privacy và người chịu trách nhiệm xử lý.
- **Nơi lưu:** kho tách biệt, mã hóa, không chia sẻ công khai, tài khoản truy cập tối thiểu.
- **Thời hạn:** khi nào xóa báo cáo và các bản sao, tiêu chí đóng điều tra.
- **Phương án thay thế:** tái hiện với synthetic credential trên môi trường cô lập.

Nếu không đáp ứng được các điều kiện này, ưu tiên **không thu raw dump** trong production.

### 14.2. Kiểm soát truy cập

| Kiểm soát | Tại sao cần? |
|---|---|
| IAM/RBAC theo vai trò | Người có quyền xem lỗi tổng hợp chưa chắc được đọc dump |
| Quyền download riêng | Giảm sao chép hiện vật sang laptop/ticket |
| Mã hóa khi truyền và lưu | Bảo vệ đường truyền, thiết bị lưu trữ và backup trong phạm vi phù hợp |
| Audit truy cập | Biết ai đã xem/tải/xuất dữ liệu |
| TTL và retention ngắn | Giảm thời gian hiện vật nhạy cảm tồn tại |
| Không public link | Tránh một URL bị lộ trở thành quyền đọc dump |
| Quản lý vendor/processor | Làm rõ bên nào lưu, backup, xuất, xóa và hỗ trợ điều tra |
| Cách ly máy phân tích | Không đồng bộ dump sang thư mục cá nhân hoặc công cụ ngoài được phép |

**Lưu ý:** một liên kết tải xuống đã ký tạm thời vẫn là **bearer capability**. Nếu nó tồn tại quá lâu hoặc xuất hiện trong log/chat, người khác có thể dùng để tải dump.

### 14.3. Xóa không chỉ là nút “Delete”

Cần xác định các bản sao ở collector, queue, object storage, backup, ticket/chat attachment, máy cá nhân và hệ thống index. Một nhà cung cấp có thể có retention hoặc backup riêng. Không khẳng định “đã xóa khỏi mọi nơi” nếu chỉ xác nhận dashboard không hiển thị report.

Mọi bản sao phải được quản lý theo chính sách và hợp đồng cho phép. Với một sự cố đang điều tra, cần phối hợp bảo toàn chứng cứ được cấp phép trước khi xóa; không tùy tiện hủy mọi dữ liệu làm mất khả năng điều tra hoặc nghĩa vụ lưu giữ.

## 15. Kiểm thử bằng secret giả lập, không dùng credential thật

### 15.1. Dùng sentinel an toàn

Một phép kiểm thử có thể tạo các chuỗi **hoàn toàn giả** để theo dõi xem đường telemetry có vô tình sao chép secret:

```text
FAKE-AUTH-PASSWORD-TEST-ONLY-001
FAKE-REFRESH-TOKEN-TEST-ONLY-002
FAKE-RESET-TOKEN-TEST-ONLY-003
FAKE-PEPPER-TEST-ONLY-004
```

Đây là **nhãn kiểm thử**, không dùng làm password/token mặc định hoặc seed thực tế. Không đưa credential production vào test, screenshot hay ticket.

### 15.2. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Người dùng nhập password sai | Không tạo crash report có password |
| Argon2id verifier ném lỗi synthetic | Event có mã lỗi, không có candidate/stored hash |
| DB timeout ở login | Không serialize request, SQL bind args hoặc password hash |
| Reset token hết hạn | Không ghi link/OTP hoặc dữ liệu recovery |
| Session issuance lỗi | Không ghi JWT, refresh token hoặc session cookie |
| Browser SDK bật session replay | Input password/OTP được mask từ nguồn, không gửi qua mạng |
| Crash handler thu locals | Cấu hình production không tự gửi local variables của Auth handler |
| Node/JVM OOM synthetic | Dump policy đúng, không auto upload raw heap lên dashboard rộng |
| Container/pod gặp lỗi | Host collector và sidecar không tạo bản sao ngoài chính sách |
| Kỹ sư support truy cập kho dump | Không được phép nếu không có vai trò riêng |
| Storage retention job | Hiện vật và bản sao trong phạm vi quản lý bị xóa đúng policy |
| KDF worker có native error | Không đính kèm raw password buffer hoặc full process image |

### 15.3. Unit test với event schema

```python
import json

TEST_SECRET = "FAKE-AUTH-PASSWORD-TEST-ONLY-001"

event = {
    "event_code": "AUTH_SERVICE_ERROR",
    "phase": "password_verification",
    "error_category": "KDF_INTERNAL_ERROR",
}
payload = json.dumps(event, ensure_ascii=False)

assert TEST_SECRET not in payload
assert "password_candidate" not in payload
assert "request_body" not in payload
```

Đây chỉ là một kiểm tra cục bộ trên **event mẫu**, không phải chứng minh mọi reporter hoặc memory dump an toàn. Cần thực hiện thêm integration tests với **request giả** và mock APM/exporter để xác nhận toàn bộ outbound payload, headers, URL, breadcrumbs, exception context và attachment.

### 15.4. Không dùng dump thật để kiểm thử đại trà

Một core dump production có thể chứa secret đang có giá trị. Không tải nó về laptop cá nhân hoặc gửi cho bộ phân tích thứ ba chỉ để grep chuỗi `password`. Thử nghiệm raw dump phải nằm trong **môi trường cô lập với secret giả** và công cụ được phê duyệt.

Ngay cả khi không tìm thấy sentinel trong dump, không được kết luận chắc chắn **không có bất kỳ secret nào**: dữ liệu có thể xuất hiện ở encoding khác, vùng nhớ bị tách, bản sao native hoặc thời điểm khác.

## 16. Ứng phó sự cố khi crash report đã lộ credential

Nếu phát hiện một báo cáo có password nguyên văn, bearer token, pepper hoặc signing key, hãy xem đây là **sự cố rò rỉ secret có thể xảy ra**, không chỉ lỗi định dạng log.

### 16.1. Các bước xử lý có thứ tự

1. **Ngăn thu thêm:** dừng upload raw report hoặc cấu hình gây lộ; duy trì metrics/event an toàn nếu có thể.
2. **Khoanh vùng:** xác định service, release, thời điểm, loại report, loại secret và đường phân phối.
3. **Giới hạn truy cập:** khóa public link, giảm quyền vendor/dashboard, kiểm tra quyền download.
4. **Bảo vệ chứng cứ:** giữ mẫu cần thiết trong kho cách ly được phê duyệt, không copy nội dung secret vào ticket.
5. **Đánh giá năng lực của đối thủ:** loại secret bị lộ, thời hạn, phạm vi tài khoản và khả năng credential đã bị sử dụng.
6. **Thu hồi hoặc luân chuyển:** access/refresh token, reset token, service credential, pepper hoặc signing key theo kế hoạch riêng.
7. **Bảo vệ người dùng:** cân nhắc yêu cầu đổi password, thu hồi session, step-up MFA và thông báo theo chính sách/giới hạn pháp lý.
8. **Khắc phục nguyên nhân:** tắt dump tự động, event allowlist, bảo vệ SDK, giảm secret lifetime/copy, phân quyền report.
9. **Kiểm chứng bằng synthetic secret:** xác minh đường lỗi mới không làm lộ dữ liệu.
10. **Theo dõi hậu sự cố:** audit truy cập báo cáo, bất thường đăng nhập, sử dụng token cũ và sự cố tái diễn.

### 16.2. Không xử lý tất cả secret như nhau

| Secret bị lộ | Nguy cơ đặc trưng | Hướng ứng phó |
|---|---|---|
| **Plaintext password** | Có thể đăng nhập ngay hoặc tái sử dụng ở nơi khác | Đánh giá phạm vi, buộc thay khi cần, xem xét đăng nhập trái phép |
| **Password hash + salt/cost** | Dò đoán offline bằng phần cứng đối thủ | Đánh giá KDF/profile và password yếu, xử lý theo mức rủi ro |
| **Refresh token** | Xin access token mới, duy trì phiên | Revoke token family/grant, kiểm tra reuse |
| **Access JWT** | Gọi API tới hạn hoặc cho tới khi state check từ chối | Revoke qua epoch/denylist/introspection nếu có, giới hạn cửa sổ còn lại |
| **Reset/recovery token** | Thay password/MFA trước khi hết hạn | Vô hiệu token chưa dùng, kiểm tra lịch sử sử dụng |
| **Pepper** | Ảnh hưởng cơ chế bảo vệ credential ở phạm vi rộng hơn | Kế hoạch key rotation, đánh giá bản dump hash cùng thời điểm |
| **Signing key** | Có thể giả mạo token/chữ ký trong phạm vi key | Luân chuyển signing key, kiểm soát trust, thu hồi token phù hợp |
| **DB credential** | Có thể truy cập credential store trực tiếp | Rotate secret, đánh giá quyền và audit DB |

**Xóa report không làm token đã bị sao chép mất hiệu lực.** Cơ chế revocation/rotation phải thực sự được áp dụng tại những service sử dụng credential. Đối với JWT tự xác minh, đổi password hash không tự thu hồi JWT cũ nếu resource server chỉ kiểm tra chữ ký và `exp`.

### 16.3. Thông báo phải đúng mức độ xác minh

Có thể cần phối hợp với đội security/privacy/pháp lý để quyết định phạm vi và nội dung thông báo. Không tuyên bố “không ai đã xem report” chỉ vì không có log download đầy đủ; cũng không giả định mọi report đã được phát tán nếu chưa có bằng chứng.

Ghi rõ dữ liệu được **xác nhận đã lộ**, dữ liệu **có thể có trong dump**, người có quyền truy cập và những giới hạn của điều tra.

## 17. Case study: Auth service dùng Argon2id nhưng báo cáo OOM làm lộ password

Một nền tảng giả định có cấu hình sau:

- Password hash mới sử dụng **Argon2id**, salt ngẫu nhiên riêng và cost đã benchmark.
- Auth service nhận password qua TLS, verify ở worker pool.
- Access token có TTL ngắn, refresh token có thời hạn dài hơn.
- Mỗi pod có nhiều worker KDF chạy đồng thời nhưng không có **memory budget** toàn pod.
- Khi pod OOM, một công cụ chẩn đoán sinh **full process dump** và tự upload lên dashboard SaaS.
- Dashboard được chia sẻ cho cả nhân viên support và nhóm vận hành.
- Dump có thể chứa password vừa nhập, refresh token và một số thông tin cấu hình.

### 17.1. Phân tích các lỗi

**Lỗi thứ nhất: đánh đồng stored hash với toàn bộ secret.** Argon2id bảo vệ password verifier trong database trước việc đoán offline; nó không mã hóa raw password mà Auth service vừa nhận để verify.

**Lỗi thứ hai: tự động thu memory của workload nhạy cảm.** Full dump có thể chụp các vùng RAM chứa secret trước khi được giải phóng.

**Lỗi thứ ba: quyền dashboard rộng hơn quyền credential store.** Người không được phép xem password hash trong DB lại có thể đọc dữ liệu nhạy cảm qua crash pipeline.

**Lỗi thứ tư: cấu hình KDF thiếu ngân sách tài nguyên.** Nếu một phép Argon2id dùng phần memory cost `m`, số tác vụ đồng thời nhân với `m` có thể làm pod vượt giới hạn RAM, chưa tính overhead và memory của tiến trình.

**Lỗi thứ năm: không giới hạn bản sao và retention.** Report có thể được nhân bản sang backup, ticket hoặc máy cá nhân mà không có quy trình xóa.

### 17.2. Khắc phục theo từng lớp

- Giới hạn **KDF concurrency** theo ngân sách RAM/CPU toàn host/pod, có queue hữu hạn và backpressure.
- Không tự sinh/upload full dump từ Auth service khi OOM; xác minh cấu hình từ runtime tới collector trên host.
- Thay bằng metrics: KDF duration, queue wait, active workers, RSS, OOM counter và request rate.
- Nếu cần raw dump để điều tra, dùng synthetic workload hoặc quy trình ngoại lệ ở kho cách ly.
- Hạn chế RBAC, mã hóa/retention và audit truy cập report.
- Điều tra credential đã bị lộ; thu hồi/rotate các token/key phù hợp.
- Kiểm thử reporter/middleware bằng fake password và fake token.

### 17.3. Vì sao không chỉ giảm cost Argon2id?

Giảm work factor không được xem là cách sửa duy nhất cho OOM. Cần xem số tác vụ đồng thời, pool size, request flooding, memory limits, retry behavior, native buffers và capacity. Một cấu hình KDF tốt phải cân bằng **chi phí đoán ngoại tuyến đối với đối thủ** với **khả năng phục vụ và ngân sách server**.

Cùng lúc, không được để lỗi tài nguyên khiến ứng dụng fallback sang hash nhanh hoặc cho phép login khi verify thất bại.

**Bài học:** bảo vệ password hash khi lưu và bảo vệ secret trong bộ nhớ/report là hai lớp phòng vệ độc lập, đều cần thiết.

## 18. Các sai lầm phổ biến

| Sai lầm | Giải thích đúng |
|---|---|
| “Không log password là không thể lộ” | Heap/core dump hoặc exception locals vẫn có thể chứa secret |
| “Mọi stack trace đều chứa toàn RAM” | Stack trace text và memory dump khác nhau; nội dung còn tùy SDK |
| “Stack trace không bao giờ có password” | Message, locals hoặc request enrichment có thể chứa |
| “Minidump nhỏ nên vô hại” | Vẫn có thể chụp stack/register/buffer chứa token |
| “Dùng regex che password sau khi dump là đủ” | Dump nhị phân có bản sao/encoding khác, không thể chứng minh đã sạch |
| “Gán password bằng None nghĩa là xóa khỏi RAM” | Immutable string, GC và native buffer không bảo đảm zeroization |
| “Argon2id bảo vệ password đang nằm trong RAM” | KDF bảo vệ stored verifier, không bảo vệ plaintext ứng viên khỏi dump |
| “Hash không phải secret nên log được” | Hash có thể bị đoán ngoại tuyến |
| “Có TLS thì vendor nhận report không thấy dữ liệu” | TLS bảo vệ truyền tải; bên nhận vẫn xử lý plaintext report |
| “Tắt core limit ở shell là tắt mọi heap dump” | Runtime profiler, APM, host collector hoạt động độc lập |
| “Container không có file core nên an toàn” | Host/sidecar/vendor có thể có bản sao |
| “Dashboard không hiển thị locals là SDK không thu locals” | Có thể ẩn ở giao diện nhưng vẫn thu/upload ở nguồn |
| “Support cần full dump để xử lý ticket” | Chỉ người điều tra được phê duyệt mới nên truy cập |
| “Xóa báo cáo trên dashboard là xóa hết bản sao” | Backup, attachments, download và index có retention riêng |
| “Tắt mọi telemetry mới bảo mật” | Event allowlist và metrics vẫn giúp chẩn đoán |
| “Dùng passkey là không còn secret trong RAM” | Session token, signing key, recovery secret vẫn hiện diện |
| “Zeroization thay thế IAM” | Crash xảy ra trước cleanup và dump vẫn cần quyền tối thiểu |
| “Có thể test bằng dump production” | Phải ưu tiên synthetic secrets và môi trường cô lập |

## 19. Checklist triển khai và câu hỏi tự kiểm tra

### 19.1. Checklist

- [ ] Kiểm kê mọi nơi tạo error event, stack trace, locals, heap snapshot, minidump và full core dump.
- [ ] Nhận diện nơi password, OTP, reset token, JWT, refresh token, pepper và signing key xuất hiện trong memory.
- [ ] Không mặc định tự thu/upload full process dump của Auth service vào kho report rộng.
- [ ] Error reporter dùng **allowlist**; không serialize request/body/user entity vào event.
- [ ] Exception message, breadcrumbs, trace tags/baggage và URL không chứa credential.
- [ ] Tắt hoặc giới hạn capture locals, request body, headers và interactive debugger trên production.
- [ ] Xác minh core dump policy tại process, service manager, container, host collector và crash SDK.
- [ ] Không mặc định lưu heap dump OOM ở bucket/dashboard dùng chung.
- [ ] Code giảm lifetime, copy và scope của password; hiểu rõ giới hạn GC/zeroization.
- [ ] Các thư viện/native KDF worker và IPC không để password vào queue bền vững.
- [ ] KDF concurrency, RAM budget, CPU và backpressure được cấu hình phù hợp để giảm OOM/DoS.
- [ ] Signing key/pepper có quản lý secret thích hợp, cân nhắc KMS/HSM theo thiết kế.
- [ ] Report raw chỉ được tạo theo quy trình ngoại lệ với phê duyệt, người chịu trách nhiệm và thời hạn.
- [ ] Storage có mã hóa, RBAC/IAM, audit download, TTL và kiểm soát vendor.
- [ ] Không chia sẻ dump qua email, ticket, chat hoặc máy cá nhân không được quản lý.
- [ ] Xóa và kiểm chứng downstream copies theo retention, không đưa ra lời hứa vượt dữ liệu đã kiểm tra.
- [ ] Test bằng synthetic password/token và mock exporter; không dùng credential production.
- [ ] Có runbook ứng phó khi lộ password, password hash, bearer token hoặc signing key.
- [ ] Sau password change/recovery/incident, session/token revocation hoạt động tại API tiêu thụ.
- [ ] Có structured metrics đủ để điều tra lỗi mà không cần raw dump mặc định.

### 19.2. Câu hỏi tự kiểm tra

1. Vì sao lưu Argon2id hash trong DB vẫn có thể lộ plaintext password qua crash report?
2. Stack trace, heap snapshot, minidump và core dump khác nhau như thế nào?
3. Một exception message có thể làm lộ password bằng cách nào nếu không có lệnh log password?
4. Vì sao gửi nguyên `request.body` tới APM là rủi ro ngay cả khi dùng HTTPS?
5. Những loại credential ngoài password nào có thể xuất hiện trong memory của Auth service?
6. Vì sao full password hash vẫn là dữ liệu nhạy cảm?
7. Sự khác nhau giữa **allowlist event schema** và **blacklist redaction** là gì?
8. Vì sao `raise ... from None` trong Python không bảo đảm secret được xóa khỏi memory?
9. GC và immutable string ảnh hưởng thế nào tới việc zeroize password?
10. Memory locking có tự ngăn core dump đọc secret không?
11. `ulimit -c 0` trong một shell Linux có tự tắt mọi dump trên host không?
12. Vì sao phải kiểm tra cả host core collector và APM SDK khi app chạy trong container?
13. JVM OOM heap dump hoặc V8 heap snapshot có thể chứa những thông tin gì?
14. Vì sao không nên đặt token/key vào command-line arguments của service?
15. Những metrics nào giúp debug Argon2id/scrypt OOM mà không cần full dump?
16. Nếu một report chứa refresh token, xóa file report có đủ ngăn kẻ tấn công tiếp tục xin access token không?
17. Tại sao pepper/signing key lộ trong dump có thể ảnh hưởng nhiều tài khoản?
18. Những bản sao nào cần kiểm tra khi xóa một report khỏi SaaS dashboard?
19. Làm thế nào kiểm thử khả năng redaction với secret giả mà không tạo nguy cơ mới?
20. Khi nào nên phê duyệt một raw dump ở production và phải có những lớp bảo vệ nào?

**Ghi nhớ:** **Crash report là một bề mặt rò rỉ secret độc lập với password database.** Stored hash được bảo vệ bằng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt/work factor phù hợp không ngăn raw password hoặc bearer token bị chụp từ RAM. Hãy ưu tiên event allowlist và metrics, không thu full dump mặc định, giới hạn lifetime/copy của secret, kiểm soát runtime–OS–host collector, bảo vệ kho report bằng quyền tối thiểu và retention, kiểm thử synthetic và có quy trình thu hồi/luân chuyển credential nếu sự cố xảy ra.
