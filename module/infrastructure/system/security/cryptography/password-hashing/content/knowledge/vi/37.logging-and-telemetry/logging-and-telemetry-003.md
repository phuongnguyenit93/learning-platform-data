# Redact request body

Trong một hệ thống đăng nhập, **request body** thường chứa mật khẩu bản rõ do người dùng vừa nhập. Ứng dụng cần đọc giá trị này trong bộ nhớ để xác minh bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2**, nhưng không cần và **không được mặc định sao chép nó sang log, trace, metrics, crash report hay hệ thống giám sát**. Một dòng debug như `logger.info(request.body)` có thể vô tình phá hỏng toàn bộ mục tiêu của password hashing: database đã được bảo vệ bằng salt và work factor, nhưng bản rõ mật khẩu lại nằm trong một kho log dễ bị truy cập hơn.

Bài **“Redact request body”** thuộc chương **Log và telemetry** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là xác định dữ liệu nhạy cảm trên đường xử lý request, chọn chiến lược **không thu thập body ở các endpoint xác thực**, thực hiện redaction ở lớp tạo sự kiện, thiết kế schema telemetry theo allowlist, kiểm soát middleware/APM/proxy, viết ví dụ Python và Node.js, kiểm thử rò rỉ, giám sát an toàn và ứng phó khi log đã chứa bí mật.

> **Nguyên tắc:** Với `/login`, `/register`, `/password/change`, `/password/reset` và các endpoint nhận credential, phương án an toàn nhất thường là **không đưa request body vào telemetry ngay từ đầu**. Nếu có nhu cầu quan sát phục vụ vận hành, chỉ ghi **metadata được phép một cách tường minh**. Việc thay `password` bằng `"[REDACTED]"` sau khi giá trị gốc đã chảy qua nhiều logger/sink không còn bảo đảm mọi bản sao đã được xóa.

## 1. Redact request body nghĩa là gì?

**Redaction** là việc loại bỏ hoặc thay thế phần dữ liệu nhạy cảm trước khi thông tin được lưu, truyền tới hệ thống quan sát hoặc hiển thị cho người không cần biết. Ví dụ:

```json
{
  "email": "person@example.test",
  "password": "not-a-real-password-example",
  "remember_me": true
}
```

Đoạn trên là dữ liệu **giả để minh họa cấu trúc**. Trong thực tế, **không log đối tượng này rồi hy vọng pipeline log sẽ che chuỗi sau**.

Một sự kiện quan sát **không chứa body** có thể trông như:

```json
{
  "event": "auth.request.completed",
  "operation": "auth.login",
  "outcome_class": "credential_mismatch",
  "http_status_class": "4xx",
  "latency_bucket": "100-249ms",
  "correlation_id": "example-request-7c2"
}
```

Sự kiện sau vẫn giúp nhóm vận hành biết loại thao tác, kết quả và độ trễ mà **không chứa email, mật khẩu, hash, token hoặc nội dung request**.

### 1.1. Bốn cách xử lý cần phân biệt

| Kỹ thuật | Ý nghĩa | Lưu ý khi dùng với mật khẩu |
| --- | --- | --- |
| **Không thu thập** (*data minimization*) | Không lấy body để tạo log/trace | **Ưu tiên** cho auth endpoints |
| **Redaction** | Xóa giá trị hoặc thay bằng ký hiệu cố định | Cần thực hiện **trước** khi dữ liệu đi vào bất kỳ sink nào |
| **Masking** | Che một phần, ví dụ giữ bốn ký tự cuối | **Không phù hợp cho mật khẩu/token** vì vẫn tiết lộ một phần bí mật |
| **Hashing/pseudonymization** | Thay giá trị bằng digest hoặc identifier | Hash nhanh của mật khẩu trong log vẫn nguy hiểm: có thể bị dò hoặc liên kết dữ liệu |

Đừng nhầm một **digest trong log** với password hash lưu ở credential database. Mục tiêu lưu mật khẩu là kiểm tra bằng KDF có salt/cost; mục tiêu observability là **không thu thập bí mật**, không phải tạo một kho hash phụ.

### 1.2. Vì sao `password: "***"` vẫn chưa đủ?

Một bộ lọc theo tên trường `password` có thể bỏ sót:

- `newPassword`, `confirm_password`, `current_password`, `passwd`, `secret` hoặc tên mới do nhóm frontend tạo.
- Mật khẩu nằm trong `variables.input.credentials.password` của GraphQL.
- Chuỗi JSON lồng trong một trường string như `payload`.
- Body `application/x-www-form-urlencoded` hoặc `multipart/form-data`.
- Một API mới nhận `reset_token`, `otp`, `refresh_token`, `client_secret`.
- Nội dung lỗi validation được framework tự động gắn lại vào exception/trace.
- Các bản sao body ở gateway/APM **trước khi** filter ứng dụng chạy.

Đây là lý do **allowlist metadata** và **không đọc body để ghi telemetry** mạnh hơn một danh sách tên trường cấm ngày càng dài.

## 2. Mô hình đe dọa: ai có thể đọc log?

Log và tracing thường được đưa đến nhiều hệ thống: container stdout, collector, aggregator, SIEM, APM, dashboard, cảnh báo, kho lưu trữ dài hạn, công cụ hỗ trợ và bản sao dữ liệu.

```mermaid
flowchart TD
    A[Browser gửi password qua TLS] --> B[CDN / WAF / Edge]
    B --> C[Gateway / Reverse proxy]
    C --> D[Ứng dụng / Middleware]
    D --> E[Password KDF trong memory]
    E --> F[Credential database lưu hash + salt]
    B -. body capture không chủ đích .-> G[Log / APM / Trace collectors]
    C -. request debugging .-> G
    D -. logger / error reporting .-> G
    G --> H[SIEM / Dashboard / Archive / Backup]
    H --> I[Nhiều nhóm hoặc tài khoản dịch vụ có quyền đọc]
```

Nếu body chứa mật khẩu và bị log, kẻ tấn công không cần dò password hash trong database nữa. Họ có thể lấy **mật khẩu bản rõ từ telemetry**, sau đó thử đăng nhập vào cùng dịch vụ hoặc nơi người dùng tái sử dụng mật khẩu.

### 2.1. Tại sao độ nhạy của log khác credential DB?

| Credential database | Hệ thống logging/telemetry |
| --- | --- |
| Thiết kế để lưu encoded password hash | Thiết kế để phục vụ quan sát/tra cứu sự cố |
| Có thể giới hạn truy cập theo chức năng auth | Có thể có nhiều nhân sự, dashboard, công cụ được cấp quyền đọc |
| Mật khẩu không thể giải ngược trực tiếp từ Argon2id | Nếu body bị ghi, **bản rõ đã có sẵn** |
| Có schema và migration cụ thể | Dữ liệu có thể bị sao chép sang nhiều sink, archive và vendor |
| Thường có quy định rõ về salt/cost | Có thể có log retention dài, sampling và auto-capture bật sẵn |

**Một luồng lưu password hashing đúng không bù được việc rò request body.** Salt, pepper và work factor bảo vệ bản ghi băm, không mã hóa hay che một bản plaintext đã bị đưa vào log.

### 2.2. Dữ liệu có nguy cơ cao

| Loại dữ liệu | Ví dụ thường gặp | Quy tắc trong telemetry xác thực |
| --- | --- | --- |
| Mật khẩu hiện tại/mới | `password`, `old_password`, `new_password` | Không ghi giá trị hoặc một phần giá trị |
| Xác nhận mật khẩu | `confirm_password` | Không ghi; dù lặp lại vẫn là bí mật |
| Mật khẩu tạm | `temporary_password` | Không ghi; TTL ngắn không làm nó hết nhạy cảm |
| Reset/activation token | `token`, `recovery_code` | Không ghi raw hoặc digest/fingerprint trong trace công khai |
| Session/authorization | `Cookie`, `Authorization`, `refresh_token` | Không ghi; redaction cả headers, URL và exception |
| OTP/MFA code | `otp`, `totp_code` | Không ghi; thời hạn ngắn vẫn có thể bị dùng ngay |
| Khóa/secret của client | `client_secret`, `api_key` | Không ghi; dùng quản lý bí mật riêng |
| Encoded password hash | Chuỗi `$argon2id$...`, `$2b$...` | Không log; có thể bị đối thủ dùng để dò offline |
| Thông tin cá nhân | Email, số điện thoại, địa chỉ IP, username | Giảm tối thiểu, phân quyền và retention; tránh metric label |

Ngay cả trường **không phải mật khẩu** vẫn có thể gây hại: tên đăng nhập và trạng thái account có thể tạo oracle liệt kê tài khoản hoặc tạo dữ liệu định danh nhạy cảm. Mục tiêu bài này là **request body**, nhưng phạm vi phòng vệ thực tế bao gồm headers, URL, exception, SQL và trace attributes.

## 3. Request body đi qua những tầng nào?

Đừng giả định code controller là nơi đầu tiên có thể ghi body. Thực tế thường có các điểm capture:

1. **Browser/client:** plugin debug, SDK telemetry, analytics hoặc công cụ ghi session.
2. **CDN/WAF:** cấu hình inspection, security event và mẫu request bị chặn.
3. **Reverse proxy/API gateway:** access log tùy biến, body logging phục vụ chẩn đoán.
4. **Service mesh:** tap/debug, request mirroring hoặc tracing filter.
5. **HTTP framework:** request logger, body parser, middleware validation.
6. **Ứng dụng:** `logger.debug(req.body)`, log error hoặc audit không có schema.
7. **APM/error tracker:** capture request data, locals, breadcrumbs, exception context.
8. **Database/queue:** SQL bind values, message payload hoặc sự kiện audit chứa request.
9. **Log shipper/collector:** biến đổi, enrich hoặc sao chép sang nhiều sink.
10. **SIEM/dashboard/archive/backup:** nơi dữ liệu được giữ hoặc nhân bản dài hạn.

### 3.1. Redaction phải nằm ở đâu?

**Càng sớm càng tốt tại nguồn tạo telemetry**, và có thêm lớp kiểm soát ở sink:

```text
HTTP request body
    |
    +--> Auth handler trong memory (được phép xử lý để verify)
    |
    +--> Middleware quan sát
           KHÔNG đọc body
           chỉ tạo sự kiện metadata allowlist
                   |
                   v
             Collector kiểm tra schema/field policy
                   |
                   v
               Storage / SIEM
```

Collector vẫn nên có lớp lọc phòng vệ, nhưng **không được là nơi đầu tiên** thực hiện redaction. Trước đó, body có thể đã xuất hiện trong buffer, log file trên disk, exporter retries hoặc một nhánh khác của pipeline.

### 3.2. “Ứng dụng không log body” chưa chứng minh an toàn

Nếu reverse proxy có mẫu access log bao gồm `$request_body`, hoặc APM tự capture request payload, bí mật vẫn có thể rời khỏi auth service. Vì vậy kiểm thử cần chạy **từ edge tới sink**, bao gồm cả cấu hình runtime, sampling và xử lý lỗi.

## 4. Chính sách ưu tiên: không capture body của auth endpoints

Một chính sách dễ kiểm toán là:

```text
POST /auth/login               -> BODY_CAPTURE=DENY
POST /auth/register            -> BODY_CAPTURE=DENY
POST /auth/password/change     -> BODY_CAPTURE=DENY
POST /auth/password/reset      -> BODY_CAPTURE=DENY
POST /auth/activation          -> BODY_CAPTURE=DENY
POST /auth/mfa/verify          -> BODY_CAPTURE=DENY
POST /oauth/token              -> BODY_CAPTURE=DENY
UNKNOWN ROUTE                 -> BODY_CAPTURE=DENY
```

**Unknown route mặc định DENY** để endpoint mới hoặc đường dẫn lỗi không vô tình bật ghi body. Trong một hệ thống thu thập request body của các API khác, chỉ bật cho **use case đã được đánh giá riêng**, không phải tự động áp dụng cho mọi route không nằm trong danh sách bí mật.

### 4.1. Tại sao chỉ dùng blacklist route chưa đủ?

Giả sử nhóm phát triển thêm `POST /accounts/first-login` nhận `temporary_password` nhưng quên thêm route vào denylist. Nếu chính sách là “log body trừ các route liệt kê”, mật khẩu tạm có thể bị ghi.

Tốt hơn:

- **Mặc định không ghi body ở cấp toàn hệ thống**.
- Nếu có một route phải thu thập dữ liệu để debug, nó phải được **phê duyệt, giới hạn field và thời gian**.
- Kiểm tra quy tắc bằng regression tests.
- Khi endpoint mới được tạo, không cần thao tác đặc biệt để được bảo vệ theo mặc định.

### 4.2. Dữ liệu nào vẫn quan sát được?

Một endpoint login thường chỉ cần:

| Trường cho phép | Ví dụ dạng an toàn | Tác dụng |
| --- | --- | --- |
| `event` | `auth.request.completed` | Phân loại sự kiện |
| `operation` | `auth.login` | Nhóm route ổn định |
| `outcome_class` | `success`, `mismatch`, `rate_limited`, `infra_error` | Chẩn đoán kết quả |
| `http_status_class` | `2xx`, `4xx`, `5xx` | Phân tích dịch vụ |
| `latency_bucket` | `100-249ms` | Phân tích độ trễ không lộ giá trị chính xác nhạy cảm |
| `kdf_scheme` | `argon2id` (theo chính sách) | Phân tích migration/cost |
| `cost_profile` | `approved-v2` | Theo dõi hiệu năng theo profile |
| `region` | Danh mục region được phép | Xác định phụ thuộc mạng |
| `correlation_id` | ID ngẫu nhiên không chứa PII | Tìm trace/log nội bộ |

Ngay cả các trường trên cần **kiểm soát quyền truy cập và cardinality**. Chẳng hạn, `kdf_scheme` liên kết trực tiếp với account cụ thể trong log có thể tiết lộ tình trạng legacy; chỉ ghi nơi thật sự cần và hạn chế khả năng truy vấn theo người dùng.

## 5. Redaction theo allowlist tốt hơn blacklist

### 5.1. Blacklist thất bại thế nào?

```python
# MẪU KHÔNG AN TOÀN: chỉ nhận biết một tên field.
def unsafe_redact(payload: dict) -> dict:
    copy = dict(payload)
    if "password" in copy:
        copy["password"] = "[REDACTED]"
    return copy
```

Hàm trên bỏ sót `credentials.password` trong object lồng, `new_password`, tokens, mảng, JSON string và một số loại content type khác. Nó còn có thể để lộ các field nhạy cảm không mang tên “password”.

### 5.2. Allowlist giải quyết mục tiêu vận hành

Thay vì nhận cả request body rồi lọc những gì có vẻ bí mật, hãy xây **event mới** chỉ từ những giá trị vận hành được cho phép.

```python
from typing import Literal

Outcome = Literal[
    "success",
    "mismatch",
    "rate_limited",
    "policy_rejected",
    "infra_error",
]


def build_auth_event(
    operation: str,
    outcome: Outcome,
    latency_bucket: str,
) -> dict[str, str]:
    operations = {
        "auth.login",
        "auth.register",
        "auth.password_change",
        "auth.password_reset",
    }
    outcomes = {
        "success", "mismatch", "rate_limited",
        "policy_rejected", "infra_error",
    }
    buckets = {"under_100ms", "100_249ms", "250_999ms", "1s_plus"}

    return {
        "event": "auth.request.completed",
        "operation": operation if operation in operations else "other",
        "outcome_class": outcome if outcome in outcomes else "infra_error",
        "latency_bucket": (
            latency_bucket if latency_bucket in buckets else "unknown"
        ),
    }
```

Hàm này **không có tham số `request_body`**. Những field được sinh đều có danh mục hữu hạn, nên một request độc hại không thể tự đưa chuỗi mật khẩu vào `operation` hoặc `outcome_class`. Đây là lớp phòng vệ tốt hơn một filter nhận object tùy ý.

### 5.3. Khi đội ngũ thực sự cần biết request bị từ chối vì sao

Thay vì ghi:

```text
Validation failed:
  {"email": "...", "password": "...", "reset_token": "..."}
```

hãy ghi:

```json
{
  "event": "auth.validation_failed",
  "operation": "auth.password_reset",
  "reason_code": "NEW_PASSWORD_POLICY_REJECTED",
  "field_category": "credential",
  "correlation_id": "example-request-f04"
}
```

Chỉ cho phép `reason_code` và `field_category` từ một **enum đã định nghĩa**; không ghi `rejected_value`, `input_preview`, thông điệp lỗi gốc có chứa giá trị, hay danh sách toàn bộ key client gửi.

## 6. Python ASGI: middleware chỉ ghi metadata, không đọc body

Ví dụ áp dụng với ứng dụng ASGI như FastAPI/Starlette ở lớp middleware thuần. Mục đích là **giữ `receive` nguyên vẹn**, không tiêu thụ hoặc copy body chỉ để ghi log.

### 6.1. Middleware minh họa

```python
import logging
import time
from typing import Any, Awaitable, Callable


LOGGER = logging.getLogger("security.auth.http")

AUTH_ROUTE_LABELS = {
    ("POST", "/auth/login"): "auth.login",
    ("POST", "/auth/register"): "auth.register",
    ("POST", "/auth/password/change"): "auth.password_change",
    ("POST", "/auth/password/reset"): "auth.password_reset",
    ("POST", "/auth/activation"): "auth.activation",
}


def classify_route(method: str, path: str) -> str:
    return AUTH_ROUTE_LABELS.get((method, path), "other")


def classify_status(status: int | None, failed: bool) -> str:
    if failed or status is None:
        return "5xx"
    if 200 <= status < 300:
        return "2xx"
    if 300 <= status < 400:
        return "3xx"
    if 400 <= status < 500:
        return "4xx"
    return "5xx"


def latency_bucket_ms(duration_ms: float) -> str:
    if duration_ms < 100:
        return "under_100ms"
    if duration_ms < 250:
        return "100_249ms"
    if duration_ms < 1000:
        return "250_999ms"
    return "1s_plus"


class SafeAuthHttpTelemetry:
    def __init__(self, app: Callable[..., Awaitable[Any]]) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)

        start_ns = time.perf_counter_ns()
        method = scope.get("method", "")
        path = scope.get("path", "")
        operation = classify_route(method, path)
        response_status = None
        failed = False

        async def safe_send(message):
            nonlocal response_status
            if message.get("type") == "http.response.start":
                response_status = message.get("status")
            await send(message)

        try:
            # Không đọc scope["headers"], query_string,
            # không chạm vào receive/body để tạo telemetry.
            await self.app(scope, receive, safe_send)
        except Exception:
            failed = True
            raise
        finally:
            duration_ms = (time.perf_counter_ns() - start_ns) / 1e6
            LOGGER.info(
                "auth_http_request",
                extra={
                    "event_code": "auth.request.completed",
                    "operation": operation,
                    "status_class": classify_status(
                        response_status, failed
                    ),
                    "latency_bucket": latency_bucket_ms(duration_ms),
                },
            )
```

Đây là **middleware minh họa**, chưa tự giải quyết toàn bộ security/observability:

- Không sử dụng `scope["path"]` làm **giá trị log**; chỉ dùng nó để chọn một nhãn cố định trong `AUTH_ROUTE_LABELS`. Route động cần mapping từ **route template**, không đưa ID từ URL vào metric.
- Không đọc `receive` hoặc gọi `request.body()` trong middleware; handler bên trong vẫn cần được phép xử lý body để verify mật khẩu.
- Không ghi `str(exc)`, `repr(scope)`, `request.headers` hay toàn bộ payload khi có exception.
- Middleware chỉ kiểm soát **logger này**. Access logs, error handlers, APM và reverse proxy khác vẫn phải được cấu hình an toàn.
- Nếu response bị ngắt giữa chừng, status và sự kiện cần được phân loại theo thực tế vận hành; code trên chưa có hệ thống outcome riêng cho client disconnect hoặc lỗi khi gửi response.

### 6.2. Tại sao không dùng middleware đọc `await request.body()` rồi sửa?

Một middleware thực hiện:

```python
# KHÔNG làm thế này để phục vụ logging:
body_bytes = await request.body()
LOGGER.debug("incoming payload=%r", body_bytes)
```

vừa tạo bản sao của bí mật, vừa có thể ảnh hưởng stream, bộ nhớ, độ trễ và đường xử lý của framework. Nếu code sau đó mới `replace` mật khẩu ở một logger khác, bản rõ đã bị ghi hoặc copy.

**Điểm đúng:** lớp quan sát nhìn thấy **operation và outcome**, không cần nhìn thấy nội dung credential. Việc handler/PasswordHasher tạm giữ mật khẩu trong memory để tính KDF là một mục đích xử lý khác, được giới hạn riêng.

## 7. Node.js/Express: ghi sự kiện khi response hoàn tất

Trong Express, body thường có sẵn ở `req.body` sau middleware `express.json()`. Một logger kiểu `logger.info({ request: req })` có thể serialize cả object và headers; không nên dựa vào việc mặc định formatter “có lẽ không log body”.

### 7.1. Middleware metadata-only

```javascript
import express from "express";

const app = express();

const ROUTE_LABELS = new Map([
  ["POST /auth/login", "auth.login"],
  ["POST /auth/register", "auth.register"],
  ["POST /auth/password/change", "auth.password_change"],
  ["POST /auth/password/reset", "auth.password_reset"],
]);

function classifyOperation(method, path) {
  return ROUTE_LABELS.get(method + " " + path) ?? "other";
}

function bucketDurationMs(ms) {
  if (ms < 100) return "under_100ms";
  if (ms < 250) return "100_249ms";
  if (ms < 1000) return "250_999ms";
  return "1s_plus";
}

function safeHttpTelemetry(logger) {
  return function (req, res, next) {
    const started = process.hrtime.bigint();
    const operation = classifyOperation(req.method, req.path);
    let emitted = false;

    function emit(outcome) {
      if (emitted) return;
      emitted = true;
      const elapsedMs = Number(process.hrtime.bigint() - started) / 1e6;
      logger.info({
        event: "auth.request.completed",
        operation,
        outcome_class: outcome,
        latency_bucket: bucketDurationMs(elapsedMs),
      });
    }

    res.once("finish", () => {
      emit(String(Math.floor(res.statusCode / 100)) + "xx");
    });
    res.once("close", () => {
      if (!res.writableFinished) emit("aborted");
    });
    next();
  };
}

// logger là logger đã được cấu hình trong ứng dụng.
app.use(safeHttpTelemetry(logger));
app.use(express.json({ limit: "16kb" })); // Chỉ minh họa body cap.
```

Trong snippet trên, `logger` là dependency được **cấu hình bên ngoài**; không coi đây là một ứng dụng Express hoàn chỉnh để chạy nguyên khối. Giới hạn `16kb` chỉ minh họa kiểm soát request size và cần chọn phù hợp với payload thực tế.

**Không có dòng nào đọc `req.body` để tạo log**. `req.path` chỉ được dùng để ánh xạ vào operation đã biết; request lạ cho kết quả `"other"`, không ghi đường dẫn chứa định danh/token.

### 7.2. Cấu hình thư viện HTTP logger

Nếu dùng `pino-http`, `morgan` hoặc SDK khác, phải kiểm tra các trường được serialize theo **phiên bản package và cấu hình thực**. Không giả định “thư viện mặc định an toàn” nếu team đã bổ sung serializers/hook ghi toàn bộ request:

```javascript
// MẪU NGUY HIỂM: chỉ để nhận diện khi review.
logger.info({ body: req.body }, "login_request");
logger.debug({ request: req }, "request_dump");
```

Ngay cả khi dùng một **redact path** của logger như `req.body.password`, nó vẫn có thể bỏ sót `newPassword`, JSON nested, GraphQL variables hoặc trường bí mật mới. Với auth endpoints, hãy cấu hình **không serialize body** thay vì chỉ dựa vào blacklist field.

## 8. Tình huống bắt buộc phải có redaction: thiết kế fail closed

Trong một số hệ thống, tác vụ debug một API **không phải auth** có thể yêu cầu thu thập một phần payload. Khi đó cần một lớp chính sách độc lập, thay vì dùng cùng hàm `JSON.stringify(req.body)` cho toàn bộ endpoint.

### 8.1. Phân loại ở cấp endpoint và schema

```text
Route: /auth/*                   -> body_telemetry = DISABLED
Route: /oauth/token             -> body_telemetry = DISABLED
Route: /internal/credential/*   -> body_telemetry = DISABLED
Route chưa khai báo             -> body_telemetry = DISABLED

Route công khai không nhạy cảm, đã được duyệt:
  -> chỉ log các field tĩnh thuộc allowlist,
     có kiểm tra kiểu, kích thước và tính riêng tư
  -> không log toàn bộ payload
```

Nếu một route có schema và trường được phép, nên **dựng một object mới từ các field được duyệt**. Không khởi đầu bằng bản sao body rồi xóa một số field.

### 8.2. Ví dụ chỉ log thông tin cấu trúc không bí mật

```python
def safe_validation_diagnostic(
    route_class: str,
    reason_code: str,
) -> dict[str, str]:
    routes = {"auth.login", "auth.register", "auth.password_reset"}
    reasons = {
        "INVALID_FORMAT",
        "PASSWORD_POLICY_REJECTED",
        "REQUEST_TOO_LARGE",
        "UNSUPPORTED_MEDIA_TYPE",
    }
    return {
        "event": "auth.input_rejected",
        "operation": route_class if route_class in routes else "other",
        "reason_code": (
            reason_code if reason_code in reasons else "OTHER_REJECTION"
        ),
        "body": "[OMITTED]",
    }
```

Đây là **schema dựng mới**, không phải một thao tác redaction “đảm bảo” cho bất kỳ object tùy ý. Trường `body` được thay bằng ký hiệu **mà không đọc body**. Có thể bỏ hẳn trường này để tránh hiểu nhầm rằng body đã từng được capture.

### 8.3. Bốn quy tắc fail closed

1. **Unknown field:** không log giá trị; không tự đưa field mới vào allowlist.
2. **Unknown content type:** không cố parse/serialize để debug; ghi `UNSUPPORTED_MEDIA_TYPE` nếu phù hợp.
3. **Redactor gặp lỗi:** **bỏ sự kiện chứa body**, không fallback ghi raw request.
4. **Sự cố telemetry:** không làm thay đổi quyết định xác thực hoặc cấp quyền; nhưng hệ thống phải có cảnh báo độc lập khi pipeline quan sát mất hiệu lực.

“Fail closed” ở đây nghĩa là **không để body lọt vào sink khi bộ lọc hỏng**. Nó khác với chính sách của **bộ xác minh mật khẩu**, nơi KDF/DB lỗi phải **không cấp phiên**.

## 9. Nested JSON, GraphQL, form và multipart

Định dạng body có thể làm redaction field-name trở nên phức tạp. Vì vậy **đừng tạo nhu cầu parse body chỉ để ghi log**.

### 9.1. Nested JSON

```json
{
  "user": {
    "credentials": {
      "old_password": "demo-current-only",
      "new_password": "demo-new-only"
    }
  },
  "metadata": {
    "client": "web"
  }
}
```

Một bộ lọc chỉ xét `payload.password` sẽ bỏ sót đường dẫn dài hơn. Nếu cần nhật ký, ghi `operation=auth.password_change` và `outcome_class`, không log toàn bộ object.

### 9.2. GraphQL variables

```json
{
  "operationName": "Login",
  "query": "mutation Login($input: LoginInput!) { login(input: $input) { ok } }",
  "variables": {
    "input": {
      "email": "person@example.test",
      "password": "demo-only"
    }
  }
}
```

Không được coi `POST /graphql` là “không nhạy cảm” chỉ vì route không mang tên `/login`. Password có thể nằm trong `variables`, và nội dung GraphQL query có thể đi kèm **literal secrets** khi client không dùng variables đúng cách. Hãy log **operation ID/tên đã được xác nhận** từ một allowlist, không log toàn query string hoặc variables.

### 9.3. Form URL-encoded

```text
Content-Type: application/x-www-form-urlencoded

username=example&password=demo-only&remember=true
```

Một middleware chỉ redact JSON sẽ bỏ sót form. Đừng tạo công cụ `decodeURIComponent(body)` để ghi debug trên auth route; chỉ ghi loại content type từ danh sách đã chuẩn hóa.

### 9.4. Multipart và binary

`multipart/form-data` có thể chứa field bí mật bên cạnh file. Body còn có ranh giới MIME và byte không phải UTF-8; phép `toString()` có thể làm rò dữ liệu, tăng cấp phát bộ nhớ hoặc làm hỏng định dạng. Với auth và recovery endpoints, **không dump multipart** để theo dõi lỗi validation.

### 9.5. Protocol Buffers và message envelope

Trong gRPC/Protobuf, field mật khẩu có thể nằm trong nested message. Một interceptor gọi `message.toString()` hoặc JSON serializer để trace có thể ghi toàn bộ giá trị. Cần thiết kế telemetry **theo RPC method + outcome enum**, không serialize request message.

## 10. Error handling và validation là nguồn rò phổ biến

Nhiều framework có tính năng debug rất tiện: khi validation thất bại, chúng ghi object input, exception context hoặc stack trace. Với mật khẩu, “tiện debug” có thể biến thành lỗ hổng.

### 10.1. Những hành vi cần tránh

```python
# MẪU KHÔNG AN TOÀN:
try:
    login_request = parse_request(raw_body)
except Exception as exc:
    logger.exception("invalid body=%r error=%r", raw_body, exc)
    raise
```

Ngay cả khi template log không chứa `raw_body`, nhiều error tracker có thể tự thu thập **local variables** như `raw_body`, `password` hoặc `request`. Cấu hình **không capture locals và HTTP body** trên auth endpoints theo khả năng SDK, và kiểm thử collector thật.

### 10.2. Log reason code do server kiểm soát

```python
def report_auth_validation_failure(logger, reason_code: str) -> None:
    allowed = {
        "REQUEST_TOO_LARGE",
        "INVALID_JSON",
        "INVALID_SCHEMA",
        "PASSWORD_POLICY_REJECTED",
    }
    logger.warning(
        "auth_input_rejected",
        extra={
            "event_code": "auth.input_rejected",
            "reason_code": (
                reason_code if reason_code in allowed else "OTHER"
            ),
        },
    )
```

Không truyền `str(exc)` từ lỗi validation chưa được đánh giá vào log, vì thông điệp có thể chứa input thực. Client cũng không cần nhận echo nguyên password trong error response.

### 10.3. Phân loại lỗi password KDF

| Outcome nội bộ | Nghĩa | Sự kiện quan sát an toàn |
| --- | --- | --- |
| `MATCH` | Password đúng với hash được lưu | `auth.verify.match` |
| `MISMATCH` | Password không khớp | `auth.verify.mismatch` |
| `INVALID_HASH` | Encoded hash/cost metadata hỏng | `auth.verify.invalid_hash` |
| `UNSUPPORTED_SCHEME` | Bản ghi không thuộc allowlist | `auth.verify.unsupported_scheme` |
| `KDF_RESOURCE_ERROR` | KDF hết RAM/CPU hoặc runtime lỗi | `auth.verify.infrastructure_error` |
| `DB_UNAVAILABLE` | Không đọc được credential đáng tin | `auth.credential_store.unavailable` |

Khi ghi sự kiện, **không kèm password, salt, digest hoặc PHC string**. Hash đã lưu tuy không phải plaintext vẫn là mục tiêu dò đoán ngoại tuyến; việc đưa encoded hash vào log có thể mở rộng phạm vi sự cố nếu kho log bị xâm nhập.

## 11. APM, tracing và log collector phải được kiểm tra riêng

### 11.1. Instrumentation tự động không phải lúc nào cũng riêng tư

SDK APM có thể capture các trường tùy cấu hình:

- HTTP headers và query parameters.
- Request/response body.
- Exception local variables và breadcrumbs.
- SQL query text, SQL bind parameters.
- GraphQL operation và variables.
- Custom spans từ wrapper nội bộ.

Không thể khẳng định tên một package cụ thể **luôn bật hoặc luôn tắt** body capture, vì phiên bản/config thay đổi. Khi chọn công cụ, phải xác minh **cấu hình đang chạy**, không chỉ đọc cấu hình mẫu.

### 11.2. Quy trình rà soát APM

1. Liệt kê các đường capture: HTTP, exception, query, logging integration, profiling.
2. Với auth paths, tắt request body capture **trước exporter**; không chỉ ẩn khỏi UI.
3. Vô hiệu hóa capture local variables hoặc cấu hình bộ lọc đủ sớm, đặc biệt với exception chứa `password`.
4. Gắn allowlist cho span attributes, tránh `http.request.body` hoặc attribute tùy ý.
5. Kiểm tra exporter retries, collector buffers, sampling và error-only traces.
6. Dùng **canary secret giả** để kiểm tra dữ liệu đến **sink thật**.
7. Đảm bảo error path, 4xx, 5xx và timeout đều áp dụng cùng policy.

Một số hệ thống chỉ redact ở dashboard nhưng raw payload vẫn nằm trong backend storage hoặc exporter debug. Phải kiểm tra **dữ liệu lưu thực tế**, không chỉ màn hình hiển thị.

### 11.3. Trace ID có được dùng không?

Trace ID hoặc correlation ID ngẫu nhiên có thể hữu ích để nối log với request, **miễn là không được tạo từ mật khẩu/email/token**. Nó vẫn có thể là dữ liệu liên kết hoạt động của một người dùng, nên cần retention và quyền truy cập phù hợp.

## 12. Reverse proxy, gateway, WAF và access log

### 12.1. Rủi ro từ template log tùy biến

Ví dụ trong một số reverse proxy, quản trị viên có thể cấu hình ghi request body hoặc header thành log. Một mẫu tương tự `$request_body`, `request_dump` hoặc “include all headers” có thể vô tình ghi mật khẩu và token.

Không phải **mọi access log mặc định đều ghi body**. Vấn đề là **cấu hình thực tế** và các plugin bổ sung. Khi kiểm tra cần xác minh cả:

- Access log và error log của edge/reverse proxy.
- WAF request sample, rules và blocked-request diagnostics.
- Service mesh tap/mirroring và traffic capture.
- CDN/third-party analytics tích hợp vào edge.
- Phân phối logs đến nơi lưu và hệ thống hỗ trợ.

### 12.2. Body redaction không thay thế header/URL redaction

Token có thể bị đặt sai chỗ trong:

```text
GET /reset?token=<secret>
Authorization: Bearer <secret>
Cookie: session=<secret>
X-API-Key: <secret>
```

Nếu đã tránh log body nhưng vẫn log toàn URL/headers, hệ thống vẫn có thể lộ credential. Nên log **route template** như `/password/reset` thay vì raw query string, và **không ghi authorization/cookie headers**.

Một số hành vi client/SDK có thể gửi token trong query parameter; thiết kế API nên giảm sự xuất hiện của bí mật trong URL, áp dụng Referrer-Policy thích hợp và không để token bị gửi vào analytics.

### 12.3. Kiểm tra theo chiều outbound

Đừng chỉ xem server console. Phải kiểm tra thực tế **payload mà collector/exporter gửi đi** khi request đăng nhập thất bại, parser báo lỗi hoặc hệ thống trả 5xx. Có thể bật môi trường kiểm thử có sink được kiểm soát để nhìn schema sự kiện, không cần dùng mật khẩu thật.

## 13. Logging và password hashing: các bí mật không được “debug”

### 13.1. Argon2id/bcrypt/scrypt/PBKDF2 có thể cần quan sát gì?

| Mục đích vận hành | Dữ liệu phù hợp | Dữ liệu không phù hợp |
| --- | --- | --- |
| Đo thời gian KDF | Duration histogram, cost profile label | Password, raw input bytes |
| Theo dõi migration | Tỷ lệ scheme/cost, rehash success/conflict | Encoded hash từng account |
| Phân loại verify | MATCH/MISMATCH/INVALID/ERROR | Salt, digest, password prefix |
| Khắc phục lỗi OOM | Memory budget, concurrency, error code | Raw request body hoặc local vars |
| Điều tra đăng nhập bất thường | Counters, limiter decisions, ID nội bộ được kiểm soát | Password/token, fingerprint password |
| Đánh giá input quá lớn | `REQUEST_TOO_LARGE` count, route | Payload, preview, password length từng account khi không cần |

**Không log salt chỉ vì nó không bí mật**: việc ghi salt và digest có thể tạo một **bản sao password hash** ở nơi kém bảo vệ hơn. Chỉ những metadata aggregate cần thiết nên xuất hiện trong telemetry.

### 13.2. Vì sao fingerprint mật khẩu cũng nguy hiểm?

Một đề xuất debug thường là:

```python
# KHÔNG NÊN dùng trong log đăng nhập.
fingerprint = hashlib.sha256(password.encode("utf-8")).hexdigest()
logger.info("password_fingerprint=%s", fingerprint)
```

Nếu password có entropy thấp, SHA-256 của nó có thể bị đoán bằng danh sách ứng viên ngoại tuyến. Một fingerprint ổn định còn cho phép **liên kết người dùng dùng cùng mật khẩu** giữa các yêu cầu hoặc tài khoản. Salt của KDF thật không sửa được fingerprint vừa ghi ở log.

Nếu cần phát hiện reuse/breached password, hãy dùng **cơ chế kiểm tra được thiết kế riêng** và không xuất fingerprint vào telemetry chung.

### 13.3. KDF latency và tài nguyên

Argon2id/scrypt cố ý tốn tài nguyên; việc log cả body không giúp giải thích latency. Những chỉ số nên đo:

- `auth_password_verify_duration_seconds` theo scheme/cost profile.
- `auth_kdf_queue_wait_duration_seconds`.
- `auth_kdf_inflight` và giới hạn số phép đồng thời.
- KDF `VERIFY_ERROR`, OOM hoặc admission rejection.
- `auth_password_rehash_duration_seconds` và CAS conflict.

Không đưa `password_length` từ từng tài khoản vào labels hoặc spans. Nếu cần thống kê chất lượng mật khẩu, phải thiết kế chương trình đo riêng có quyền, mục đích và giới hạn dữ liệu phù hợp.

## 14. Tránh account enumeration và rò rỉ qua telemetry

Ngay cả log “không có body” vẫn có thể chứa dữ liệu liên kết danh tính. Một endpoint login có thể xử lý account có thật khác account không tồn tại; nếu người không có quyền xem dashboard có thể query theo email hoặc username, họ sẽ biết tài khoản nào đang tồn tại.

### 14.1. Tách outcome nội bộ và response công khai

```text
Internal:
  PASSWORD_MISMATCH
  ACCOUNT_NOT_FOUND
  KDF_ERROR
  DB_UNAVAILABLE
  RATE_LIMITED

Public:
  thông điệp lỗi xác thực đủ chung theo chính sách
  không tiết lộ scheme/cost/account state
```

Log nội bộ **không tự động phải dùng cùng thông điệp public**, nhưng cần giảm PII và giới hạn quyền. Không gắn email vào metric label để mỗi account tạo một chuỗi thời gian riêng.

### 14.2. Rate limiting cần khóa nội bộ, không cần log khóa đó

Hệ thống rate limiting có thể dùng HMAC-derived account key trong Redis để chống để lộ trực tiếp identifier. Nhưng **không nên mặc nhiên xuất HMAC key ra dashboard**: nó vẫn có thể giúp liên kết hành vi. Dùng metric tổng hợp theo outcome, region và operation; khi cần điều tra đối tượng cụ thể, dùng kho audit có kiểm soát.

## 15. Kiểm thử redaction bằng canary secret giả

Một lời khẳng định “đã cài redact” chưa đủ nếu chưa kiểm tra đầu ra của **mọi sink liên quan**. Thực hành an toàn là tạo các **secret giả, duy nhất, không dùng để đăng nhập thật** trong môi trường test rồi kiểm tra chúng **không xuất hiện** ở logs/traces/APM/analytics.

### 15.1. Canary nên chứa cấu trúc nào?

```text
TEST_ONLY_PASSWORD_DO_NOT_LOG_6f1b9a
TEST_ONLY_RESET_TOKEN_DO_NOT_LOG_83e20c
TEST_ONLY_API_SECRET_DO_NOT_LOG_d8124e
```

Các chuỗi là ví dụ giả cho kiểm thử, không phải mật khẩu production. Mục tiêu là phát hiện cả trường hợp payload bị serialize nguyên văn hoặc bị nhét vào exception message.

### 15.2. Ma trận injection kiểm thử

| Trường hợp | Payload giả | Điều cần xác nhận |
| --- | --- | --- |
| Login thành công | Body có `password` giả | Không xuất hiện trong log/sink |
| Login mismatch | Body có `password` giả khác | Không xuất hiện kể cả khi logger warning |
| Password change | `current_password`, `new_password`, `confirm_password` | Không log bất kỳ giá trị nào |
| Password reset | `reset_token` + `new_password` | Không log token/password |
| Initial credential | `temporary_password` hoặc `invitation_token` | Không log, kể cả lỗi TTL |
| JSON nested | `credentials.password` | Không lộ qua object serialization |
| GraphQL | `variables.input.password` | Không log variables hoặc query chứa literal secrets |
| Form URL-encoded | `password=...` | Không log decoded form |
| Multipart | Field text + file | Không dump raw multipart |
| Validation error | Trường không hợp lệ có canary | Không echo input vào exception/error tracker |
| Body quá lớn | Payload lớn có canary | Không ghi payload trước khi reject |
| SQL/DB error | Lỗi ở transaction có bind values | Không log password/hash/parameters |
| 429 từ limiter | Body login có canary | Không ghi body dù request bị từ chối sớm |
| 500/KDF error | Thư viện throw khi verify | Không log locals/stack kèm giá trị |
| Token trong query/header | URL/authorization có canary | Không log URL raw/headers |
| APM exporter retry | Sự kiện gửi lại khi collector chậm | Không có canary trong buffer/export |

### 15.3. Unit test cho builder allowlist

```python
def test_auth_event_builder_never_uses_body() -> None:
    canary = "TEST_ONLY_PASSWORD_DO_NOT_LOG_6f1b9a"
    event = build_auth_event(
        "auth.login",
        "mismatch",
        "100_249ms",
    )

    serialized = __import__("json").dumps(event)
    assert canary not in serialized
    assert "password" not in serialized
    assert set(event) == {
        "event", "operation", "outcome_class", "latency_bucket"
    }
    assert event["operation"] == "auth.login"


def test_unknown_operation_does_not_become_a_label() -> None:
    injected = "auth.login:secret-supplied-by-client"
    event = build_auth_event(injected, "mismatch", "under_100ms")
    assert event["operation"] == "other"
    assert injected not in __import__("json").dumps(event)
```

**Giới hạn của unit test:** builder không nhận body nên không thể log canary qua chính builder, nhưng test đó **không chứng minh** reverse proxy, framework logger hoặc APM không ghi dữ liệu. Cần integration/e2e test kiểm tra thật sự dữ liệu đến sink.

### 15.4. Kiểm thử ở cấp hệ thống

```text
GIVEN môi trường thử nghiệm có proxy, auth service, APM và collector
AND một login request với password canary giả
WHEN request trả 401, 429, 500 hoặc thành công giả lập
THEN tất cả log/trace/event đã xuất đều KHÔNG chứa canary
AND không chứa encoded/raw password hash hoặc token khác
AND metrics vẫn có operation/outcome/latency đúng
AND hệ thống không echo password trong HTTP response
```

Trong bài test thực tế, nên kiểm tra cả **dữ liệu thô trước dashboard**, file log container, exporter debug và kho lưu trữ được phép truy cập. Không sử dụng secret thật để làm canary.

## 16. Redaction dưới tải, khi lỗi và khi debug khẩn cấp

Một chức năng bảo mật phải hoạt động tốt cả khi hệ thống vận hành bất thường.

### 16.1. Khi parser báo lỗi

Ví dụ request không phải JSON hợp lệ. Đừng ghi “full request” để tìm dấu phẩy sai. Ghi `INVALID_JSON`, content type được chuẩn hóa, kích thước request dưới dạng **bucket nếu cần**, và correlation ID.

### 16.2. Khi password verifier lỗi

Một encoded hash hỏng, KDF bị OOM hoặc DB timeout **không phải** lý do ghi `password` vào exception. Phân loại nội bộ:

```text
INVALID_HASH
UNSUPPORTED_SCHEME
KDF_RESOURCE_ERROR
DATABASE_UNAVAILABLE
COMMIT_OUTCOME_UNKNOWN
```

Không biến tất cả thành `MISMATCH` vì có thể làm người dùng bị rate-limit sai và che sự cố. Nhưng cũng không cấp phiên khi verifier không thể kết luận.

### 16.3. Khi người vận hành bật debug

Một nút “debug all HTTP payloads for 10 minutes” là nguy cơ cao với auth endpoints. Cần thiết kế **chặn từ cấu hình**:

- Tùy chọn debug toàn cục **không được ghi body trên auth routes**.
- Nếu bật log mới, vẫn chỉ cho phép **schema hữu hạn**.
- Quyền bật debug, thời hạn, audit và người phê duyệt phải rõ.
- Không gửi password/hash/token vào ticket hoặc chat hỗ trợ để tái hiện lỗi.
- Dùng synthetic account/credential cho điều tra, không yêu cầu người dùng gửi mật khẩu thật.

### 16.4. Khi collector hoặc logger lỗi

Một collector outage không nên khiến backend fallback sang file chứa body hoặc bật formatter `repr(request)`. Với event telemetry thất bại, có thể mất một phần số liệu và phát cảnh báo theo cơ chế độc lập; **không khôi phục bằng cách ghi bí mật ra nơi khác**.

## 17. Nếu request body đã bị ghi vào log thì làm gì?

Rò rỉ mật khẩu vào log là **sự cố bảo mật tiềm tàng**, không chỉ là lỗi format. Cần xử lý theo quy trình incident response của tổ chức.

### 17.1. Ưu tiên ứng phó

1. **Chặn nguồn rò:** tắt body capture hoặc loại bỏ formatter/hook ngay, sau khi lưu bằng chứng cần thiết theo quy trình.
2. **Xác định phạm vi:** endpoint, khoảng thời gian, sink, bản sao, tài khoản được ảnh hưởng, secret type và người/hệ thống đã truy cập.
3. **Hạn chế truy cập:** giảm quyền xem log, tạm khóa export/share và phân quyền điều tra.
4. **Thu hồi bí mật:** reset password hoặc yêu cầu đổi theo mức độ lộ; thu hồi reset token, API key, session/refresh token nếu liên quan.
5. **Xóa/purge bản sao khi được phép:** collector, index, archive, cache và backup theo chính sách pháp lý/retention; ghi rõ phạm vi không thể xóa ngay.
6. **Điều tra và giám sát:** kiểm tra truy cập trái phép, đăng nhập bất thường, lạm dụng token và hành vi sau thời điểm rò.
7. **Thông báo:** thực hiện nghĩa vụ nội bộ/pháp lý và thông báo người dùng khi cần theo mức độ ảnh hưởng.
8. **Ngăn tái diễn:** bổ sung tests canary, policy body-capture deny, kiểm tra APM/proxy và code review.

**Không khẳng định đã xóa sạch** chỉ vì một index search không còn trả kết quả. Dữ liệu có thể nằm trong snapshot, bản backup, exporter retries hoặc hệ thống thứ ba với chu kỳ retention khác.

### 17.2. Thay password hash có đủ không?

Không. Nếu **mật khẩu bản rõ** đã nằm trong log và bị truy cập, việc rehash cùng mật khẩu với Argon2id cost cao hơn không làm giá trị đó trở lại bí mật. Cần **đổi mật khẩu** hoặc thực hiện chính sách bắt buộc reset phù hợp, kết hợp thu hồi phiên và MFA.

Ngược lại, nếu chỉ **encoded hash** bị lộ, đối thủ có thể thử đoán offline; vẫn cần đánh giá tính mạnh của KDF, salt/cost, mật khẩu người dùng và phạm vi sự cố. Cả hai loại rò đều nghiêm trọng, nhưng mô hình đe dọa khác nhau.

## 18. Bài tập tình huống

### Tình huống A: middleware log mọi request để debug

Một lập trình viên thêm `logger.debug(JSON.stringify(req.body))` trước controller đăng nhập. Database vẫn lưu Argon2id với salt riêng.

**Phân tích:** Password hashing không bảo vệ bản rõ đang bị ghi vào log. Bỏ body capture ở middleware, ghi event operation/outcome theo allowlist và xác minh mọi log sink đã từng nhận dữ liệu có cần incident response hay không.

### Tình huống B: chỉ redact `password`

Một thư viện tự thay `password` bằng `***` trước khi log, nhưng form đổi mật khẩu có `currentPassword` và `newPassword`.

**Phân tích:** Blacklist theo tên trường bỏ sót thay đổi schema. Không serialize body của auth endpoints; nếu có yêu cầu đặc biệt, dùng schema allowlist được review và kiểm thử nested/alternate content type.

### Tình huống C: error tracker tự capture locals

KDF ném lỗi cấp phát bộ nhớ. Ứng dụng không log password, nhưng error tracker upload local variable `password` kèm exception.

**Phân tích:** Redaction ở logger chính không bảo vệ error tracker. Cần tắt hoặc lọc local variables/request body **trước exporter**, kiểm tra SDK/version thực, dùng canary test đường lỗi.

### Tình huống D: gateway không log body nhưng log URL reset

Backend đặt lại mật khẩu qua link có token ở query parameter. Gateway log raw URL đầy đủ.

**Phân tích:** Dù body đã được bảo vệ, reset token vẫn có thể rò. Log route template không có query, kiểm soát Referrer và thiết kế luồng token; thu hồi token bị lộ theo incident process.

### Tình huống E: debug bằng SHA-256(password)

Nhóm hỗ trợ không muốn log plaintext nên ghi `sha256(password)` để biết người dùng gõ giống nhau qua nhiều lần thử.

**Phân tích:** Password do người dùng chọn có thể dễ đoán; digest nhanh trong log giúp dò offline và liên kết tài khoản. Không ghi fingerprint. Nếu cần chẩn đoán, dùng result/reason code và request correlation không phụ thuộc bí mật.

### Tình huống F: APM chỉ ẩn giá trị trên dashboard

UI của nhà cung cấp hiển thị `"[REDACTED]"` cho trường mật khẩu, nhưng raw exporter gửi toàn body sang collector rồi mới lọc ở dashboard.

**Phân tích:** Bí mật đã vượt ranh giới tin cậy và có thể nằm trong buffer/storage. Phải thực hiện redaction/no-capture **trước khi xuất** và kiểm tra dữ liệu lưu ở từng sink. Đừng xem việc che ở UI là bằng chứng.

### Tình huống G: GraphQL login ở route chung

Ứng dụng cấm body logging cho `/auth/login` nhưng logger toàn cục vẫn capture `POST /graphql`, trong đó `variables.input.password` chứa password.

**Phân tích:** Chỉ bảo vệ theo URL cụ thể là thiếu, nhất là với endpoint multiplexed. Mặc định **không capture body** cho toàn hệ thống và phân loại operation với schema đã duyệt.

### Tình huống H: redactor lỗi thì log raw để không mất dữ liệu

Một middleware có `try redact(body) except: logger.error(body)`. Khi gặp multipart bất thường, filter ném lỗi và ghi toàn request.

**Phân tích:** Đây là **fail open của pipeline quan sát**. Khi không thể xử lý an toàn, **bỏ phần body** hoặc bỏ event, ghi mã lỗi chung không có input, rồi cảnh báo. Không khôi phục raw để “không mất debug”.

### Tình huống I: bot spam password làm cardinality tăng

Một team đưa email vào metric label và password length vào trace attribute. Bot gửi hàng triệu giá trị khác nhau, làm metric backend quá tải và tăng nguy cơ lộ thông tin.

**Phân tích:** Chỉ dùng nhãn có danh mục hữu hạn như operation/outcome/region. Limiter có thể cần account/actor key trong hệ thống state có quyền, nhưng **không xuất chúng thành metric label**.

### Tình huống J: bật debug trong sự cố database

DB credential timeout, đội ngũ bật “log all SQL parameters” để xác định lỗi, khiến mật khẩu mới trong một câu lệnh debug hoặc encoded hash bị đưa vào log.

**Phân tích:** Không log bind values; thay bằng query name, DB error class, latency, connection pool metrics và correlation ID. Khi commit outcome không rõ, đối soát trạng thái DB theo transaction/operation ID, không dùng secret như chìa khóa debug.

## 19. Ma trận kiểm thử tổng hợp

| Vị trí kiểm tra | Trường hợp | Tiêu chí đạt |
| --- | --- | --- |
| HTTP middleware | Request login bình thường | Không đọc/serialize body cho telemetry |
| HTTP middleware | JSON malformed | Log error code, không echo payload |
| Controller | Mismatch | Không log supplied password |
| Password KDF adapter | Argon2id/bcrypt/scrypt/PBKDF2 exception | Không log password, salt, hash |
| Validation | Mật khẩu quá ngắn/đã lộ | Không echo password hoặc fingerprint |
| Error tracker | Exception có local vars | Không upload password/req body |
| API gateway | Auth request 2xx/4xx/5xx | Access log không có body |
| WAF | Request bị chặn | Không xuất raw payload nhạy cảm vào SIEM |
| Reverse proxy | Reset token ở query | Route label không chứa token |
| GraphQL | Login mutation variables | Không log query/variables chứa secret |
| gRPC | Credential message | Không serialize entire message |
| DB/ORM | Password change CAS | Không log SQL bind values/hash |
| Metrics | Bot gửi email ngẫu nhiên | Label cardinality hữu hạn |
| Tracing | Sampled error trace | Không có secret trong attributes/breadcrumbs |
| Collector | Exporter retry | Không lưu bản body gốc |
| Archive | Retention và quyền truy cập | Chính sách phân quyền/kiểm tra bản sao |
| Incident drill | Canary giả xuất hiện trong sink | Phát hiện, khoanh vùng và chặn nguồn |
| Library upgrade | Logger/APM đổi version | Regression tests không bị mất bảo vệ |
| Debug flag | Bật log mức DEBUG | Auth body vẫn bị bỏ qua |
| Rate limit | 429 trước verify | Không log body vì request bị từ chối |

### 19.1. Pseudocode acceptance test

```text
GIVEN hệ thống test có gateway, auth service, log collector và APM
AND các giá trị canary giả trong password/reset_token/Authorization
WHEN gửi login/register/change/reset với 2xx/401/429/500
THEN các sink và request logs không chứa canary
AND không có raw request body, encoded hash hay session token
AND vẫn có event code, route label, outcome class, latency hợp lệ
AND không thay đổi kết quả xác minh mật khẩu do telemetry lỗi
```

### 19.2. Kiểm thử hồi quy khi thay schema

Khi thêm field mới như `currentPassword`, `recoveryCode` hoặc một nested GraphQL input, test vẫn phải đạt **mà không cần sửa danh sách các trường nhạy cảm**. Đây là ưu thế của mô hình **không capture body / allowlist event** so với blacklist field.

## 20. Checklist triển khai Redact request body

- [ ] Có chính sách **không ghi request body theo mặc định**, đặc biệt với login, register, change, reset, MFA, activation và OAuth token endpoints.
- [ ] Tách **xử lý mật khẩu trong memory để verify** khỏi **thu thập dữ liệu quan sát**; middleware logging không đọc body.
- [ ] Tạo event mới theo **allowlist schema**, không sao chép body rồi xóa một số field.
- [ ] Không dùng masking một phần hoặc `SHA256(password)` làm “redaction an toàn” trong log.
- [ ] Không log password cũ/mới/confirm, temporary password, OTP, reset token, API key, cookie, Authorization hoặc pepper.
- [ ] Không ghi encoded Argon2id/bcrypt/scrypt/PBKDF2 hash, digest/salt hoặc credential DB record vào telemetry.
- [ ] Route và outcome labels là **danh mục hữu hạn**; không log raw URL/query, username hoặc email trong metrics.
- [ ] Với GraphQL/gRPC/multipart/form, không dựa vào tên route JSON đơn giản để đoán body an toàn.
- [ ] Review access/error logs của CDN/WAF/gateway/reverse proxy, middleware, APM và collector.
- [ ] Exception/validation không tự echo input; error tracker không capture local variables chứa mật khẩu.
- [ ] Redactor hoặc collector gặp lỗi thì **không fallback ghi body gốc**; phân loại lỗi và cảnh báo.
- [ ] Logger DEBUG, hotfix và sự cố production không được vượt chính sách no-body-capture.
- [ ] Quan sát bằng event code, outcome class, latency histogram, KDF cost profile và resource metrics; không cần bí mật.
- [ ] Phân biệt password mismatch với invalid hash/KDF/DB error; **fail closed** cho xác thực không thể kiểm tra.
- [ ] Rate limiting/backoff và KDF concurrency control bảo vệ hệ thống trước đoán online/DoS; log không có secret.
- [ ] Dùng **canary giả** kiểm thử mọi outcome/sink, bao gồm 401, 429, 500, parser error và exporter retries.
- [ ] Có kiểm soát retention, access control, SIEM/vendor sharing và quyền truy cập dashboard.
- [ ] Có quy trình incident response, thu hồi credential/token và xử lý bản sao nếu phát hiện log chứa secret.
- [ ] Có regression tests cho field mới, nested JSON, GraphQL variables và thay phiên bản logger/APM.
- [ ] Bảo đảm redaction hoạt động **trước khi dữ liệu được lưu hoặc xuất khỏi trust boundary**, không chỉ che ở giao diện dashboard.

**Kết luận:** **Redact request body** trong hệ thống xác thực là một yêu cầu bảo mật của **toàn bộ pipeline logging và telemetry**, không phải một lệnh tìm–thay từ `password` thành `***`. Cách tiếp cận bền vững là **không thu thập body của các endpoint xử lý credential**, chỉ xuất event theo **schema allowlist**, kiểm soát cả gateway, middleware, APM, collector và error handler, rồi kiểm thử end-to-end bằng canary giả. Khi hệ thống đã dùng **Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt và work factor phù hợp**, việc bảo vệ request body khỏi log mới giữ được ý nghĩa của password hashing: **mật khẩu bản rõ chỉ được dùng tạm thời để xác minh, không biến thành dữ liệu quan sát có thể bị sao chép và dò tìm về sau**.
