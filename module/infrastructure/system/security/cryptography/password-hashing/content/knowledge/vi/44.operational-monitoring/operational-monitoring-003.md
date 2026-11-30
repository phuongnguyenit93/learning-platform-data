# Đo login thất bại: giám sát vận hành luồng xác thực bằng mật khẩu

## 1. Vì sao phải đo login thất bại?

Login thất bại là tín hiệu vận hành và bảo mật quan trọng. Một vài lần nhập sai là hành vi bình thường: người dùng quên mật khẩu, bàn phím bật Caps Lock hoặc ứng dụng cũ gửi credential hết hạn. Nhưng một đợt tăng bất thường có thể báo hiệu brute force, password spraying, credential stuffing, bot hoặc một lỗi sau khi triển khai.

Nếu chỉ nhìn số HTTP 401, đội vận hành khó biết điều gì đang xảy ra. Một request bị từ chối có thể do mật khẩu sai, account bị vô hiệu hóa, rate limit, MFA chưa hoàn tất, verifier bị hỏng hoặc KMS/database không khả dụng. Các trường hợp này có nguyên nhân và cách xử lý khác nhau.

Bài **“Đo login thất bại”** thuộc chương **Giám sát vận hành** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, đồng thời phân biệt password hashing với mã hóa thông thường. Vì vậy, hệ thống giám sát phải giúp phát hiện hoạt động đoán mật khẩu và sự cố xác minh mà không làm lộ password, password verifier hoặc secret.

> **Nguyên tắc:** Đếm đúng sự kiện, phân loại đúng nguyên nhân, chọn đúng mẫu số và giữ dữ liệu định danh ở nơi có kiểm soát. Metric cho biết xu hướng; log/event bảo mật giúp điều tra; alert chỉ phát ra khi có tín hiệu đủ đáng tin cậy để hành động.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt password mismatch với lỗi account policy, rate limit và dependency.
2. Định nghĩa metric cho login attempts, failed verification, failure ratio và verify latency.
3. Thiết kế event schema không ghi password, verifier, token hoặc pepper.
4. Chọn label có cardinality thấp và bảo vệ dữ liệu định danh.
5. Xây dashboard theo service, region, auth method và KDF.
6. Phát hiện brute force, password spraying, credential stuffing và phân tán nguồn tấn công.
7. Thiết lập baseline, threshold và alert có xét lưu lượng bình thường.
8. Theo dõi KDF latency, CPU/RAM, queue, KMS và database để phân biệt tấn công với sự cố hạ tầng.
9. Xử lý metric/event phân tán, sampling, duplicate và mất dữ liệu.
10. Viết runbook và kiểm thử để xác minh telemetry hoạt động đúng.

## 2. Phân loại kết quả đăng nhập trước khi đo

Một metric “login failed” duy nhất thường không đủ. Trước hết, cần thống nhất outcome giữa auth service, gateway, dashboard và SIEM.

| Outcome nội bộ | Ý nghĩa | Có tính là password mismatch? | Hướng xử lý |
| --- | --- | --- | --- |
| **success** | Password được xác minh và các bước policy cần thiết hoàn tất | Không | Theo dõi login thành công và risk signals |
| **invalid_credentials** | Identifier/password không chứng minh được danh tính | Có | Đếm failed verification, áp dụng rate limit/risk policy |
| **throttled** | Request bị giới hạn trước hoặc trong quá trình xác minh | Không nhất thiết | Theo dõi abuse và capacity; không gọi đây là password sai |
| **account_policy_denied** | Account disabled, suspended hoặc không đủ điều kiện | Không | Theo dõi policy decision riêng |
| **mfa_failed** | Password có thể đúng nhưng bước MFA không hoàn tất | Không | Theo dõi MFA failure riêng |
| **invalid_verifier** | Stored verifier sai format, corrupt hoặc tham số không hợp lệ | Không | Fail closed, cảnh báo lỗi dữ liệu/triển khai |
| **dependency_unavailable** | KMS, pepper provider, database hoặc KDF service không khả dụng | Không | Theo dõi availability và incident |
| **validation_rejected** | Request thiếu field, sai type hoặc vượt giới hạn đầu vào | Không | Theo dõi API abuse/input quality |
| **cancelled/abandoned** | Người dùng rời flow hoặc request bị hủy | Không | Tách khỏi password mismatch |

Tên outcome ở trên là contract minh họa. Hệ thống có thể dùng enum khác, nhưng cần giữ được sự phân biệt giữa **credential không hợp lệ** và **hệ thống không thể xác minh credential**.

### 2.1. HTTP status không đủ để phân loại

Nhiều ứng dụng trả 401 cho password sai, account không tồn tại và token thiếu. Một số gateway lại trả 429 khi rate limit. Không nên suy ra nguyên nhân chỉ từ HTTP status:

- Một HTTP 401 có thể bao gồm password mismatch hoặc thiếu authentication header;
- Một HTTP 403 có thể là account policy deny sau khi password đúng;
- Một HTTP 429 có thể xảy ra trước khi KDF chạy;
- Một HTTP 500/503 có thể là KMS/database/KDF dependency failure;
- Một request bị client timeout có thể đã được server xử lý xong.

Instrument tại tầng auth service nơi kết quả xác minh được biết, sau đó liên kết request với gateway/edge telemetry bằng correlation ID.

### 2.2. Không gộp mismatch với verifier corrupt

Nếu password sai nhưng verifier hợp lệ, đó là mismatch bình thường. Nếu PHC string bị cắt, cost vượt giới hạn hoặc adapter không hỗ trợ format, đó là lỗi verifier. Gộp hai trường hợp thành một metric làm mất khả năng phát hiện corruption, lỗi migration hoặc dữ liệu bị can thiệp.

Tương tự, KMS timeout khi lấy pepper không phải là password sai. Hệ thống không chứng minh được password đúng nên phải fail closed, đồng thời phát tín hiệu availability.

### 2.3. Public response và internal outcome có thể khác nhau

Để giảm account enumeration, response công khai có thể dùng cùng một thông báo cho identifier không tồn tại và password sai. Internal telemetry vẫn cần phân biệt nguyên nhân ở nơi có quyền truy cập hạn chế.

Không đưa account existence, username hoặc trạng thái verifier vào response cho client. Chỉ event/log bảo mật nội bộ mới được giữ thông tin cần thiết để điều tra, theo chính sách riêng.

## 3. Định nghĩa những gì cần đo

Đừng bắt đầu bằng dashboard. Hãy viết định nghĩa metric trước để mọi service tính giống nhau.

### 3.1. Login attempt

Một login attempt là một lần server nhận yêu cầu xác thực theo contract đã chọn. Cần xác định điểm bắt đầu đếm:

- Đếm tại edge: đo toàn bộ request đến gateway, kể cả request bị chặn trước auth service;
- Đếm tại auth service: đo request đã tới logic đăng nhập;
- Đếm tại verifier: đo lần KDF/verify thực sự chạy.

Ba con số này không giống nhau. Nên có metric riêng nếu cần đo traffic, auth decision và KDF workload.

### 3.2. Failed verification count

Đếm số lần password verifier trả mismatch:

```text
failed_verification_count =
    count(outcome == invalid_credentials
          AND credential_verification_was_attempted)
```

Nếu một identifier không tồn tại được xử lý bằng dummy verifier, có thể gộp vào public/internal metric invalid_credentials để tránh lộ account existence. Một event điều tra hạn chế quyền có thể ghi thêm lookup result nếu cần.

Không cộng request bị throttle trước KDF vào failed verification count. Request đó là attempt bị giới hạn, không phải một lần password verify thất bại.

### 3.3. Failure ratio

Một định nghĩa hữu ích là tỷ lệ mismatch trong các lần credential verification đã hoàn tất:

\[
\text{verification failure ratio} =
\frac{\text{invalid credential verifications}}
{\text{successful verifications}+\text{invalid credential verifications}}
\]

Không đưa throttled, malformed request, MFA failure hoặc KMS outage vào mẫu số này. Các nhóm đó có metric riêng.

Nếu cần đo tỷ lệ request đăng nhập không thành công nói chung, hãy đặt tên khác, ví dụ request rejection ratio:

\[
\text{request rejection ratio} =
\frac{\text{all rejected login requests}}
{\text{all login requests}}
\]

Hai tỷ lệ trả lời hai câu hỏi khác nhau. Không dùng tên chung “failure rate” mà không ghi rõ numerator/denominator.

### 3.4. Failure rate theo thời gian

Đo tốc độ sự kiện, ví dụ số mismatch mỗi phút:

\[
\text{failed verifications per minute} =
\frac{\text{mismatch events in window}}{\text{window minutes}}
\]

Rate hữu ích để phát hiện spike, nhưng cần đặt cạnh traffic volume. 100 mismatch/phút có ý nghĩa khác nhau với hệ thống nhận 120 hay 100.000 lần verify/phút.

### 3.5. Distinct principals và distinct sources

Để phát hiện spraying hoặc credential stuffing, cần biết:

- Có bao nhiêu account pseudonym khác nhau bị thử;
- Một account nhận thử từ bao nhiêu source khác nhau;
- Một source thử bao nhiêu account;
- Một device/client fingerprint có tái sử dụng nhiều account không;
- Có credential success sau một chuỗi failure hay không.

Đây thường là phép phân tích trên security event stream/SIEM hoặc truy vấn log có kiểm soát, không phải Prometheus label cho từng username/IP.

## 4. Chọn điểm instrument trong login flow

Để đếm đúng, cần instrument các giai đoạn riêng:

1. **Request received:** request tới edge hoặc auth endpoint;
2. **Input validation:** request có cấu trúc hợp lệ không;
3. **Rate-limit decision:** cho phép, challenge hay throttle;
4. **Principal lookup:** tìm record theo identifier;
5. **Verifier parse:** format, algorithm và cost có hợp lệ không;
6. **Password verify:** KDF trả MATCH/MISMATCH hoặc lỗi;
7. **Account policy:** trạng thái account và yêu cầu MFA;
8. **Session issue:** cấp session/token thành công hay thất bại;
9. **Audit publish:** event được ghi vào pipeline hay không.

```mermaid
flowchart TD
    A["Request received"] --> B["Validate input"]
    B --> C{"Rate limit"}
    C -- "Blocked" --> D["throttled event"]
    C -- "Allowed" --> E["Lookup principal / dummy path"]
    E --> F["Parse bounded verifier"]
    F --> G["Run password KDF"]
    G --> H{"Verify result"}
    H -- "Mismatch" --> I["invalid_credentials event"]
    H -- "Verifier error" --> J["invalid_verifier event"]
    H -- "Dependency error" --> K["dependency_unavailable event"]
    H -- "Match" --> L["Account policy / MFA"]
    L --> M{"Allowed?"}
    M -- "No" --> N["account_policy_denied or mfa_failed"]
    M -- "Yes" --> O["Issue session"]
    O --> P["success event"]
```

### 4.1. Đếm một attempt đúng một lần

Một login request có thể đi qua nhiều service hoặc retry. Nếu mỗi layer tự tăng cùng một counter, số liệu sẽ bị nhân lên. Chọn một owner cho mỗi metric:

- Edge owns request ingress/rejection;
- Auth service owns credential verification outcome;
- Session service owns session issuance;
- KDF worker owns execution latency/resource metrics.

Dùng request ID/event ID để liên kết sự kiện, nhưng không đưa ID duy nhất vào metric label.

### 4.2. Retry và idempotency

Nếu client retry sau timeout, server có thể đã xử lý request trước. Nên phân biệt:

- Request attempt mới;
- Retry cùng logical request;
- Internal retry khi gọi database/KMS;
- Duplicate event do message broker redelivery.

Metric ingress có thể đếm mọi HTTP request. Event logical outcome cần idempotency key hoặc deduplication để tránh đếm một quyết định xác thực hai lần.

## 5. Thiết kế metric có cardinality thấp

Metric label phải có số giá trị hữu hạn và ổn định. Label cardinality cao làm tăng bộ nhớ, chi phí query và có thể gây mất dữ liệu monitoring.

### 5.1. Label phù hợp

Ví dụ:

- service;
- environment;
- region;
- auth_method (password, passkey, client_credential);
- outcome (success, invalid_credentials, throttled, system_error);
- algorithm_family (argon2id, bcrypt, scrypt, pbkdf2, unknown);
- client_type (web, mobile, service);
- tenant_tier nếu số lượng nhóm được giới hạn rõ.

### 5.2. Không dùng label không giới hạn

Không đưa các giá trị sau làm metric label:

- username/email;
- raw account ID;
- raw IP address;
- session ID;
- request/correlation ID;
- raw user-agent;
- device ID duy nhất;
- password, token hoặc verifier.

Các giá trị này tạo cardinality rất lớn, và một số còn là dữ liệu nhạy cảm.

### 5.3. Tách metrics và security event

| Dữ liệu | Dùng cho | Cách lưu |
| --- | --- | --- |
| Aggregate counter | Dashboard, alert, trend | Metrics backend, label hữu hạn |
| Histogram | Latency, KDF duration | Metrics backend, bucket có chủ đích |
| Security event | Điều tra account/source pattern | Log/SIEM hạn chế quyền, retention rõ |
| Trace | Phân tích latency giữa service | Trace backend, scrub credential attributes |
| Audit record | Bằng chứng hành động xác thực | Audit store có integrity/access control |

Nếu cần phân tích một account bị thử nhiều lần, dùng event store/SIEM với account reference pseudonymized hoặc ID nội bộ được kiểm soát. Không chuyển account ID vào label chỉ để query dễ hơn.

### 5.4. Pseudonymization

Trong security event, có thể tạo account reference bằng HMAC của canonical identifier với key chỉ dùng cho mục đích telemetry:

```text
principal_ref = HMAC-SHA-256(telemetry_key, canonical_identifier)
```

Không dùng SHA-256(identifier) đơn thuần nếu identifier dễ đoán; attacker có thể dò dictionary để suy ra email/username. HMAC key phải được quản lý riêng, có rotation và quyền truy cập hạn chế.

Pseudonymization không biến dữ liệu thành vô danh tuyệt đối. Cần giới hạn người đọc, retention, export và mục đích sử dụng. Không ghi canonical identifier hoặc HMAC key vào metric.

## 6. Event schema cho login thất bại

Một event nên đủ để phân tích nhưng không chứa credential.

### 6.1. Ví dụ event an toàn

```json
{
  "event_name": "auth.login.failed",
  "event_id": "evt-unique-id",
  "timestamp": "2026-11-29T10:30:00Z",
  "service": "auth-api",
  "environment": "production",
  "region": "ap-southeast",
  "outcome": "invalid_credentials",
  "auth_method": "password",
  "algorithm_family": "argon2id",
  "principal_ref": "hmac:v3:opaque-value",
  "source_network": "203.0.113.0/24",
  "client_type": "web",
  "request_id": "req-opaque-id",
  "verify_duration_ms": 184,
  "rate_limit_decision": "allowed"
}
```

Các giá trị trong ví dụ là dữ liệu giả. Trong production, cân nhắc có cần lưu source network hay không, dùng subnet/bucket phù hợp và áp dụng access control/retention. Request ID chỉ thuộc log/event, không thuộc metric label.

### 6.2. Những trường tuyệt đối không ghi

- Password candidate, dù đúng hay sai;
- Password verifier/PHC string/modular crypt string;
- Salt hoặc digest đầy đủ nếu không có nhu cầu được phê duyệt;
- Pepper, HMAC key, KMS response chứa key material;
- Authorization header, API key, bearer token;
- Session cookie, refresh token, reset token;
- Toàn bộ request body của login endpoint.

Không log giá trị password sau khi hash hoặc sau khi encode. Hash password vẫn là credential verifier nhạy cảm, có thể bị dùng để dò đoán ngoại tuyến.

### 6.3. Event outcome và lý do chi tiết

Có thể giữ outcome công khai ở mức nhóm, còn failure reason chi tiết nằm trong field nội bộ có giới hạn:

| Public/metric outcome | Restricted event reason |
| --- | --- |
| invalid_credentials | password_mismatch / principal_not_found_dummy_path |
| system_error | verifier_parse_error / kdf_library_error / pepper_kms_timeout |
| throttled | source_bucket_limit / principal_risk_limit / global_kdf_capacity |
| account_policy_denied | account_disabled / account_suspended |

Không để restricted reason đi ra API client. Giới hạn field và enum; tránh ghi exception message có thể chứa input hoặc secret.

## 7. Instrumentation trong ứng dụng

Ví dụ dưới đây minh họa cách đếm kết quả ở tầng auth service bằng Python Prometheus client. Cần điều chỉnh theo framework và chuẩn telemetry của hệ thống.

### 7.1. Khai báo counter và histogram

```python
from contextlib import contextmanager
from prometheus_client import Counter, Gauge, Histogram

LOGIN_ATTEMPTS = Counter(
    "auth_login_attempts_total",
    "Login requests classified by outcome",
    ["service", "environment", "region", "auth_method", "outcome"],
)

PASSWORD_VERIFY_DURATION = Histogram(
    "auth_password_verify_duration_seconds",
    "Time spent verifying a stored password verifier",
    ["service", "algorithm_family", "outcome"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0),
)

PASSWORD_VERIFICATIONS = Counter(
    "auth_password_verifications_total",
    "Completed password verifier outcomes",
    ["service", "region", "algorithm_family", "outcome"],
)

KDF_VERIFY_STARTED = Counter(
    "auth_kdf_verify_started_total",
    "Number of KDF verification operations started",
    ["service", "algorithm_family"],
)

KDF_IN_FLIGHT = Gauge(
    "auth_kdf_in_flight",
    "Number of KDF verification operations currently running",
    ["service", "region"],
)


@contextmanager
def track_kdf_in_flight(service, region):
    current = KDF_IN_FLIGHT.labels(service=service, region=region)
    current.inc()
    try:
        yield
    finally:
        current.dec()
```

Counter chỉ tăng; không dùng counter để lưu giá trị hiện tại của số request đang chạy. Với in-flight concurrency, dùng Gauge và tăng/giảm bằng context manager hoặc instrumentation có bảo đảm cleanup.

### 7.2. Ghi outcome sau khi phân loại

```python
ALLOWED_OUTCOMES = {
    "success",
    "invalid_credentials",
    "throttled",
    "account_policy_denied",
    "mfa_failed",
    "invalid_verifier",
    "dependency_unavailable",
    "validation_rejected",
}


def record_login_outcome(
    *,
    service,
    environment,
    region,
    auth_method,
    outcome,
):
    safe_outcome = (
        outcome if outcome in ALLOWED_OUTCOMES else "system_error"
    )
    LOGIN_ATTEMPTS.labels(
        service=service,
        environment=environment,
        region=region,
        auth_method=auth_method,
        outcome=safe_outcome,
    ).inc()
```

Chỉ nhận enum do ứng dụng kiểm soát, không đưa exception text hoặc client-provided value vào label. Nếu metric outcome không có nhãn riêng cho một lỗi mới, map về system_error và ghi reason trong restricted event.

Trong ví dụ này, outcome success của LOGIN_ATTEMPTS biểu thị toàn bộ login flow đã hoàn tất policy/MFA; outcome match của PASSWORD_VERIFICATIONS chỉ biểu thị password KDF khớp. Hai khái niệm này không thay thế nhau.

### 7.3. Đo duration chỉ khi KDF thực sự chạy

```python
import time


def verify_with_metrics(hasher, parsed_verifier, candidate, algorithm, region):
    KDF_VERIFY_STARTED.labels(
        service="auth-api",
        algorithm_family=algorithm,
    ).inc()
    started = time.perf_counter()
    outcome = "error"
    try:
        with track_kdf_in_flight(service="auth-api", region=region):
            matched = hasher.verify(parsed_verifier, candidate)
        outcome = "match" if matched else "mismatch"
        PASSWORD_VERIFICATIONS.labels(
            service="auth-api",
            region=region,
            algorithm_family=algorithm,
            outcome=outcome,
        ).inc()
        return matched
    except PasswordMismatch:
        outcome = "mismatch"
        PASSWORD_VERIFICATIONS.labels(
            service="auth-api",
            region=region,
            algorithm_family=algorithm,
            outcome="mismatch",
        ).inc()
        return False
    finally:
        elapsed = time.perf_counter() - started
        PASSWORD_VERIFY_DURATION.labels(
            service="auth-api",
            algorithm_family=algorithm,
            outcome=outcome,
        ).observe(elapsed)
```

Các exception trong ví dụ là tên giả để minh họa adapter. Đoạn này giả định verifier đã được parse/validate và pepper đã được lấy thành công trước khi gọi hàm; vì vậy counter KDF chỉ tăng khi sắp thực thi KDF. Production phải dùng đúng exception của thư viện đã pin và bắt mismatch trước exception tổng quát. Không bắt mọi lỗi rồi trả False; điều đó sẽ làm metric sai và che giấu dependency outage.

Nếu verifier parse thất bại trước khi KDF chạy, không ghi duration vào histogram password verify như thể KDF đã được thực thi. Có thể tạo metric parse riêng.

### 7.4. Dùng monotonic clock cho duration

Đo thời gian xử lý bằng monotonic clock như perf_counter, không dùng wall-clock có thể bị NTP chỉnh lùi/tiến. Timestamp của event dùng UTC wall-clock; duration dùng monotonic clock.

## 8. Bộ metric tối thiểu

Một bộ giám sát thực dụng nên có các nhóm:

| Metric | Loại | Mục đích |
| --- | --- | --- |
| auth_login_requests_total | Counter | Request login tới service |
| auth_login_attempts_total | Counter | Outcome đã phân loại |
| auth_password_verifications_total | Counter | Kết quả KDF hoàn tất: match/mismatch |
| auth_password_verify_duration_seconds | Histogram | Latency của verify KDF |
| auth_kdf_verify_started_total | Counter | Số lần bắt đầu chạy KDF verify |
| auth_kdf_in_flight | Gauge | Số KDF đang chạy |
| auth_kdf_queue_depth | Gauge | Số tác vụ chờ |
| auth_kdf_rejected_total | Counter | Tác vụ bị từ chối do capacity/rate policy |
| auth_verifier_parse_errors_total | Counter | Verifier malformed/unsupported |
| auth_pepper_provider_errors_total | Counter | Lỗi lấy pepper/KMS |
| auth_session_issue_failures_total | Counter | Password match nhưng session issue lỗi |
| auth_rate_limit_decisions_total | Counter | Allowed/throttled/challenged |
| auth_login_event_publish_failures_total | Counter | Event pipeline không nhận được event |
| auth_login_event_lag_seconds | Gauge | Tuổi của event chưa được xử lý lâu nhất |

Tên metric cần theo convention của hệ thống. Tránh tạo nhiều metric gần giống nhau nhưng có định nghĩa khác nhau.

### 8.1. Counter

Counter phù hợp với số lần sự kiện tích lũy: request, mismatch, throttled, parse error. Khi process restart, counter có thể reset; backend metrics xử lý rate trên counter theo semantics của hệ thống.

### 8.2. Gauge

Gauge dùng cho trạng thái hiện tại: KDF đang chạy, queue depth, số worker khỏe, connection pool usage. Không dùng gauge thay cho số lần login thất bại.

### 8.3. Histogram

Histogram phù hợp cho duration và size phân phối. Với KDF, bucket nên bao phủ vùng latency kỳ vọng và tail latency để phát hiện queueing hoặc regression.

Không chỉ xem average. Một số ít request có p99 rất cao có thể làm trải nghiệm login tệ hoặc tạo điều kiện DoS dù trung bình vẫn bình thường.

## 9. Tính tỷ lệ và truy vấn metric

Ví dụ PromQL dưới đây dùng label hữu hạn như service, region và outcome.

### 9.1. Mismatch mỗi phút

```promql
sum by (service, region) (
  rate(auth_password_verifications_total{outcome="mismatch"}[5m])
) * 60
```

Đây là tốc độ mismatch trung bình trên cửa sổ 5 phút. Nó không phải số account duy nhất hoặc số attacker.

### 9.2. Verification failure ratio

```promql
sum by (service, region) (
  rate(auth_password_verifications_total{outcome="mismatch"}[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(auth_password_verifications_total{outcome=~"match|mismatch"}[5m])
  ),
  1e-9
)
```

Mẫu số chỉ gồm kết quả verify thành công và mismatch. Throttled, MFA, policy deny và dependency errors không nằm trong tỷ lệ này.

### 9.3. Verify latency p95

```promql
histogram_quantile(
  0.95,
  sum by (le, service, algorithm_family) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
```

Histogram có thể được chia theo algorithm family vì số giá trị bị giới hạn. Không chia theo account ID hoặc IP.

### 9.4. KDF concurrency và queue

```promql
max by (service, region) (auth_kdf_in_flight)

max by (service, region) (auth_kdf_queue_depth)
```

Hai metric này giúp xác định failure spike có đi cùng saturation hay không. Nếu queue tăng, latency tăng và throttled tăng, có thể đang quá tải KDF hoặc có traffic abuse.

### 9.5. Event pipeline lag

```promql
max by (service, region) (auth_login_event_lag_seconds)
```

Nếu event lag tăng, dashboard bảo mật có thể trễ dù auth service vẫn xử lý request. Alert pipeline telemetry riêng, tránh hiểu “không có alert” là “không có tấn công”.

## 10. Dashboard đo login thất bại

Dashboard nên giúp trả lời câu hỏi vận hành trong vài phút, không phải hiển thị mọi field có thể thu thập.

### 10.1. Hàng tổng quan

Hiển thị:

- Login requests/minute;
- Successful verifications/minute;
- Invalid credentials/minute;
- Verification failure ratio;
- Throttled/challenged requests;
- System errors và verifier parse errors;
- p50/p95/p99 password verify latency;
- KDF in-flight, queue depth, worker availability.

### 10.2. Hàng phân tích

Chia theo:

- Service/region/environment;
- Auth method;
- Algorithm family;
- Client type;
- Outcome;
- Source/network bucket trong SIEM (không phải metric label raw).

### 10.3. Hàng dependency

Hiển thị:

- Pepper/KMS latency và errors;
- Database lookup latency/errors;
- Session issuer failures;
- Rate-limit backend availability;
- Event publish failure/lag;
- CPU, memory, worker pool và container restarts.

### 10.4. Dashboard theo thời gian

Cho phép so sánh:

- 5 phút gần nhất với 1 giờ trước;
- Cùng khung giờ hôm trước;
- Cùng ngày trong tuần trước;
- Baseline theo service/region;
- Trước và sau deploy;
- Trước và sau thay đổi KDF cost hoặc thư viện.

Một đợt tăng failure ngay sau deploy có thể do bug encoding, password normalization hoặc client compatibility; không mặc định đó là brute force.

## 11. Baseline: thế nào là bất thường?

Không có một ngưỡng failed login chung cho mọi hệ thống. Login consumer app, admin portal và service-to-service có traffic, user behavior và risk khác nhau.

### 11.1. Baseline theo nhóm

Thiết lập baseline riêng cho:

- Production/staging;
- Web/mobile/service account;
- Region;
- Login endpoint hoặc tenant tier;
- Auth method;
- Khung giờ/ngày làm việc;
- Nhóm account nhạy cảm (qua security event analytics, không phải metric label).

Nếu gộp toàn bộ traffic, một service lớn có thể che giấu spike ở admin portal nhỏ.

### 11.2. Kết hợp absolute count và ratio

Một tỷ lệ mismatch 90% trên 10 request có thể chỉ là một người dùng nhập sai nhiều lần. Một tỷ lệ 5% trên hàng triệu request có thể tương đương rất nhiều sự kiện. Alert nên kết hợp:

- Absolute mismatch rate;
- Failure ratio;
- Số principal/source khác nhau;
- Tốc độ tăng so với baseline;
- KDF/CPU/queue signals;
- Thời lượng duy trì;
- Tỷ lệ login success sau chuỗi failure.

### 11.3. Baseline theo mùa vụ

Traffic có thể tăng vào giờ bắt đầu ca làm, đầu tuần hoặc sau một đợt thông báo. Dùng seasonal baseline hoặc so sánh cùng thời điểm, không dùng average 24 giờ làm chuẩn duy nhất.

### 11.4. Ví dụ ngưỡng ban đầu

Các ngưỡng dưới đây chỉ minh họa cách bắt đầu hiệu chỉnh, không phải chuẩn áp dụng chung:

| Tín hiệu | Ví dụ điều kiện ban đầu | Điều cần kiểm tra |
| --- | --- | --- |
| Mismatch spike | Mismatch rate cao hơn baseline 3 lần trong 5 phút và có volume tối thiểu | Có deploy/client outage hay không |
| Nhiều account từ một source | Hàng chục principal pseudonym khác nhau trong cửa sổ ngắn | Có NAT/shared proxy hoặc scanner hợp lệ không |
| Một account từ nhiều source | Nhiều source network thử cùng principal trong vài phút | Có credential stuffing phân tán không |
| Verify latency tăng | p95 tăng rõ cùng KDF queue/memory pressure | Có cost change, noisy neighbor hoặc DoS không |
| Dependency errors | Pepper/KMS/database error vượt baseline | Có outage hoặc cấu hình key/version sai không |

Hiệu chỉnh ngưỡng dựa trên traffic thật, test load và incident history. Không dùng các con số ví dụ như một lockout rule mặc định.

## 12. Nhận diện các kiểu tấn công qua failure pattern

Một metric đơn lẻ hiếm khi phân biệt được attack. Cần phân tích pattern giữa principal, source, thời gian và outcome.

### 12.1. Brute force nhắm một account

Đặc điểm thường gặp:

- Một principal nhận nhiều lần mismatch;
- Thời gian giữa các lần thử ngắn hoặc đều;
- Một hoặc nhiều source tập trung vào account;
- Có thể có nhiều password candidate khác nhau nhưng không được log plaintext.

Tín hiệu: mismatch count theo principal pseudonym, source diversity và rate-limit decision.

### 12.2. Password spraying

Attacker thử một vài password phổ biến trên nhiều account để tránh ngưỡng lockout của từng account.

Đặc điểm:

- Một source/device thử nhiều principal;
- Mỗi principal chỉ có một hoặc vài mismatch;
- Pattern xuất hiện trong một cửa sổ thời gian;
- Có thể tập trung vào một tenant hoặc domain.

Tín hiệu: distinct principal count theo source bucket, failure rate và phân phối attempts/account.

### 12.3. Credential stuffing

Attacker dùng username/password bị lộ từ dịch vụ khác:

- Nhiều principal bị thử;
- Source có thể phân tán qua proxy/botnet;
- Một số login có thể thành công;
- User-agent/device/network có thể thay đổi;
- Traffic thường tăng theo batch.

Tín hiệu: distinct principals, source/device reuse, success-after-failure, risk score và anomalous geography. Không lưu password candidate để tìm xem danh sách nào bị dùng.

### 12.4. Distributed brute force

Một principal bị thử từ nhiều IP/ASN/device. Chỉ rate limit theo IP sẽ bỏ sót pattern. Cần correlation theo principal pseudonym, source diversity, tenant và thời gian.

### 12.5. Enumeration

Attacker thử identifier để tìm account tồn tại. Có thể quan sát:

- Khác biệt response status/body/size;
- Khác biệt timing;
- Khác biệt challenge hoặc redirect;
- Khác biệt rate-limit behavior.

Monitoring nên theo dõi tỷ lệ identifier lookup miss và request volume ở restricted telemetry, đồng thời public response vẫn trung tính.

### 12.6. Password reset abuse

Một spike login failure có thể đi cùng reset request bất thường. Correlate các event:

- Login mismatch;
- Reset request;
- Reset token issuance/consumption;
- Password changed;
- New device/session.

Không gộp reset failure vào password mismatch; giữ metric riêng và liên kết bằng event ID/pseudonymous principal.

## 13. Phân tích event theo cửa sổ thời gian

Để phát hiện pattern, cần aggregate event trong window. Ví dụ SQL giả định event store có principal_ref và source_bucket đã được pseudonymize:

```sql
SELECT
    source_network,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT principal_ref) AS distinct_principals,
    MIN(event_time) AS first_seen,
    MAX(event_time) AS last_seen
FROM auth_security_events
WHERE event_time >= NOW() - INTERVAL '5 minutes'
  AND outcome = 'invalid_credentials'
GROUP BY source_network
HAVING COUNT(*) >= 30
   AND COUNT(DISTINCT principal_ref) >= 10;
```

Đây là truy vấn minh họa cho một dạng spraying signal. Cần điều chỉnh theo database, volume, privacy policy, NAT và traffic baseline. Không tạo index hoặc dashboard cho raw account identifiers nếu không cần.

### 13.1. Một account từ nhiều nguồn

```sql
SELECT
    principal_ref,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT source_network) AS distinct_sources
FROM auth_security_events
WHERE event_time >= NOW() - INTERVAL '10 minutes'
  AND outcome = 'invalid_credentials'
GROUP BY principal_ref
HAVING COUNT(*) >= 15
   AND COUNT(DISTINCT source_network) >= 5;
```

Đây là tín hiệu phân tán, không tự động chứng minh account đã bị compromise. Kết hợp với device, success, MFA và known network behavior.

### 13.2. Success sau nhiều failure

Một login success ngay sau chuỗi mismatch có thể là người dùng nhớ ra password, nhưng cũng có thể là attacker đã đoán đúng. Correlate:

- Principal reference;
- Khoảng thời gian giữa failure và success;
- Source/device thay đổi;
- MFA outcome;
- Session risk;
- Hành động nhạy cảm sau login.

Không kết luận compromise chỉ từ một success. Tạo risk event hoặc step-up policy theo threat model.

## 14. Alerting: từ tín hiệu đến hành động

Alert tốt cần có:

- Condition và window rõ;
- Severity;
- Service/region/environment bị ảnh hưởng;
- Link tới dashboard và runbook;
- Dữ liệu đã aggregate, không chứa credential;
- Owner/team nhận alert;
- Hướng dẫn xác minh false positive.

### 14.1. Các nhóm alert

| Alert | Severity gợi ý | Ý nghĩa |
| --- | --- | --- |
| Invalid credential spike | Warning | Mismatch tăng khác baseline |
| Password spraying suspected | High | Một source/bucket thử nhiều principal |
| Distributed attack suspected | High | Một principal nhận thử từ nhiều source |
| Successful login after suspicious failures | High | Cần xem xét nguy cơ credential bị đoán |
| KDF saturation | Warning/Critical | KDF queue, RAM hoặc latency vượt SLO |
| Verifier parse errors | High | Có thể có corruption, incompatible migration hoặc input manipulation |
| Pepper/KMS outage | Critical | Không thể verify đầy đủ credential có pepper |
| Auth event pipeline lag/loss | Warning/High | Security telemetry không đáng tin hoặc bị trễ |
| Login success collapse after deploy | High | Có thể regression auth/KDF/encoding |

### 14.2. Multi-window alert

Để tránh alert do spike ngắn, có thể dùng điều kiện nhiều cửa sổ:

- Cửa sổ ngắn phát hiện spike đột ngột;
- Cửa sổ dài xác nhận xu hướng duy trì;
- Điều kiện volume tối thiểu tránh alert từ vài request;
- Baseline theo service/region giúp tránh một threshold áp cho tất cả.

Ví dụ: failure ratio vượt baseline trên cửa sổ 5 phút và mismatch rate vẫn cao trên cửa sổ 30 phút. Đây là mẫu thiết kế; chọn window và threshold theo SLO/traffic thực.

### 14.3. Alert fatigue

Nếu mỗi lần người dùng nhập sai password đều tạo page alert, đội vận hành sẽ bỏ qua cảnh báo. Dùng:

- Metrics aggregate cho dashboard;
- Warning cho anomaly chưa xác minh;
- High/Critical cho pattern có rủi ro hoặc availability impact;
- Grouping/deduplication theo incident;
- Suppression có thời hạn cho known maintenance;
- Review false-positive và false-negative sau incident.

Không suppress alert vô thời hạn chỉ vì “login sai là bình thường”.

## 15. Tránh biến monitoring thành công cụ DoS

Một phản ứng sai là khóa account vĩnh viễn sau vài lần mismatch. Attacker có thể cố ý gửi password sai để khóa tài khoản nạn nhân.

### 15.1. Phản ứng theo risk

Có thể phối hợp:

- Rate limit theo source và account bucket;
- Progressive delay;
- CAPTCHA/challenge khi có tín hiệu bot phù hợp;
- MFA/step-up cho hành động rủi ro;
- Block source có độ tin cậy cao;
- Tạm hạn chế request theo tenant/service capacity;
- Alert để analyst điều tra.

Không dựa duy nhất IP vì NAT/proxy/VPN có thể gom nhiều người dùng hợp lệ. Không khóa account chỉ vì attacker tạo nhiều lần mismatch.

### 15.2. Không cho client biết trạng thái nội bộ

Response public nên giữ thông tin tối thiểu. Không trả:

- “Account đã bị lock do 17 lần sai”;
- “Username tồn tại nhưng password sai”;
- “Verifier đang dùng bcrypt cost 10”;
- “Pepper key K3 không truy cập được”;
- “Account có reset token đang active”.

Các chi tiết này chỉ dành cho telemetry nội bộ có kiểm soát.

## 16. Theo dõi KDF và tài nguyên xác minh

Password KDF được thiết kế tốn tài nguyên để làm chậm dò đoán ngoại tuyến. Vì vậy, login thất bại có thể gây tải CPU/RAM lớn ngay cả khi attacker không bao giờ đăng nhập thành công.

### 16.1. Metric cần theo dõi

- Verify duration theo algorithm family;
- p50/p95/p99;
- KDF in-flight concurrency;
- Worker pool utilization;
- Queue depth và wait time;
- CPU utilization/throttling;
- Process/container RSS và peak memory;
- OOM/restart;
- KDF timeout/error;
- Rehash operations riêng;
- Pepper/KMS latency và error.

### 16.2. Phân biệt attack với regression

| Quan sát | Khả năng | Cần xác minh |
| --- | --- | --- |
| Mismatch tăng, latency ổn định, queue thấp | Guessing/traffic bình thường | Pattern principal/source và baseline |
| Mismatch tăng, queue/RAM/CPU tăng | KDF DoS hoặc quá tải | Source distribution, request rate, cost profile |
| Success giảm mạnh ngay sau deploy | Auth regression | Version, encoding, KDF adapter, client compatibility |
| Verifier parse error tăng | Dữ liệu corrupt/migration hoặc input manipulation | Deployment, DB changes, malformed record rate |
| KMS errors tăng cùng login failures | Dependency outage | KMS health, IAM policy, key version, network |
| Latency tăng nhưng attempts ổn định | Infrastructure contention hoặc cost change | CPU throttling, noisy neighbor, KDF config |

### 16.3. Không tự giảm KDF cost khi có tải

Không tự động giảm memory/time cost của Argon2id, scrypt hoặc cost của bcrypt chỉ để giảm latency khi bị tấn công. Việc này làm yếu password storage và tạo downgrade. Thay vào đó:

- Rate limit trước KDF;
- Giới hạn KDF concurrency;
- Backpressure/queue có ngân sách;
- Validate verifier parameters trước allocation;
- Tách pool KDF khỏi request worker chung;
- Tăng capacity hoặc giảm traffic theo policy;
- Giữ security profile đã được phê duyệt.

### 16.4. Theo dõi thuật toán trong dữ liệu

Đếm số verifier theo algorithm family/version/cost bucket để theo dõi migration. Không gắn từng user vào metric. Nếu bcrypt/PBKDF2 legacy còn nhiều, dashboard giúp đo tốc độ rehash sau login thành công và lên kế hoạch decommission.

## 17. Phân biệt lỗi người dùng với lỗi hệ thống

Dashboard cần đặt failed login cạnh dependency health:

| Tín hiệu | Có phải password mismatch? | Hành động |
| --- | --- | --- |
| Password sai trên verifier hợp lệ | Có | Đếm mismatch, áp risk policy |
| Account không tồn tại, dummy verify trả mismatch | Publicly gộp invalid_credentials | Dùng internal event hạn chế quyền để phân tích enumeration |
| Verifier malformed | Không | Alert data integrity/security |
| KDF library exception | Không | Theo dõi lỗi runtime, fail closed |
| Pepper/KMS unavailable | Không | Alert dependency, không bỏ pepper |
| Database timeout | Không | Alert DB/service availability |
| Rate limit chặn trước verify | Không | Đếm throttled |
| Account disabled sau khi password đúng | Không | Policy denied |
| MFA sai sau khi password đúng | Không | MFA failure |
| Session store lỗi sau verify thành công | Không | Session issue failure |

Nếu tất cả đều được tính thành failed password, dashboard có thể báo “brute force” khi thực tế KMS outage đang khiến mọi login thất bại.

## 18. Đo lường phân tán và độ tin cậy telemetry

Auth service thường chạy nhiều instance, region và worker. Metric/event cần có semantics rõ để tránh đếm thiếu hoặc đếm trùng.

### 18.1. Aggregate counter từ nhiều instance

Mỗi instance có counter riêng; metrics backend cần aggregate rate/sum trên các series cùng label. Không cộng trực tiếp giá trị counter sau restart nếu không xử lý reset theo semantics của backend.

### 18.2. Event delivery

Nếu event được gửi qua queue:

- Event có event_id duy nhất;
- Consumer deduplicate theo idempotency key;
- Retry có backoff;
- Dead-letter queue được giám sát;
- Event lag có metric;
- Không để broker failure làm login service fail open;
- Có policy cho durable audit khi security event không gửi được.

### 18.3. Sampling

Không sample ngẫu nhiên security failure events nếu mục tiêu là đếm chính xác và phát hiện tấn công hiếm. Nếu volume quá lớn:

- Dùng aggregate counters tại nguồn;
- Giữ toàn bộ high-severity/security anomaly events;
- Sampling chỉ áp dụng cho telemetry phụ, có trọng số/ước lượng rõ;
- Ghi sampling rate và thời điểm;
- Không dùng sampled logs làm số liệu tuyệt đối.

### 18.4. Event loss

Theo dõi:

- Publish failures;
- Queue lag;
- Consumer errors;
- Dropped events;
- Backpressure;
- Dead-letter count;
- Gap giữa auth counters và security event counts.

Nếu metrics báo 10.000 mismatch nhưng SIEM chỉ nhận 1.000 event, cần biết pipeline đã sampling có chủ đích hay đang mất dữ liệu.

### 18.5. Timestamp và clock skew

Dùng UTC cho timestamp và đồng bộ clock giữa service. Dùng monotonic clock cho duration. Khi phát hiện pattern nhiều region, clock skew có thể làm sai thứ tự event; lưu ingestion timestamp nếu cần so sánh với event timestamp.

## 19. Privacy và access control cho telemetry

Login events có thể tiết lộ hành vi người dùng, account existence và mạng nguồn. Dữ liệu giám sát phải có chính sách.

### 19.1. Nguyên tắc dữ liệu tối thiểu

- Chỉ thu thập field cần cho detection/operations;
- Pseudonymize principal reference;
- Bucket hoặc rút gọn source network nếu đủ cho mục đích;
- Không log password/verifier/token;
- Hạn chế raw IP và identifier;
- Đặt retention theo mục đích;
- Mã hóa log/event khi lưu và truyền;
- Audit việc truy cập/export;
- Tách quyền dashboard tổng hợp khỏi quyền truy vấn security event chi tiết.

### 19.2. Phân quyền

| Vai trò | Quyền phù hợp |
| --- | --- |
| On-call SRE | Dashboard aggregate, service health, alert |
| Security analyst | Security event pseudonymized, truy vấn theo incident |
| Identity operations | Account event chi tiết theo nhiệm vụ |
| Developer | Metrics/log của service trong phạm vi cần debug, đã redaction |
| Auditor | Evidence/audit theo scope và thời hạn được duyệt |

Không cấp quyền đọc toàn bộ authentication event cho mọi người chỉ vì log nằm trong cùng observability platform.

## 20. SLO và chỉ số chất lượng đăng nhập

Đừng đặt SLO cho “tỷ lệ password sai phải thấp”. Người dùng nhập sai là hành vi hợp lệ và phụ thuộc vào nhiều yếu tố ngoài hệ thống. Nên đặt SLO cho khả năng hệ thống xử lý đúng và kịp thời:

- Login endpoint availability;
- Password verification latency;
- Tỷ lệ lỗi hệ thống (KMS/DB/KDF);
- Tỷ lệ event pipeline delivery;
- Thời gian phát hiện bất thường;
- Thời gian xử lý alert;
- Tỷ lệ login thành công của synthetic test account.

### 20.1. Tách success rate và failure ratio

Login success rate có thể biến động vì traffic bot. Theo dõi đồng thời:

- User-facing login availability;
- Credential verification failure ratio;
- System error ratio;
- Throttled ratio;
- MFA completion ratio.

Không dùng success rate đơn độc làm SLO vì attack traffic có thể kéo nó xuống dù hệ thống vẫn phục vụ người dùng hợp lệ.

### 20.2. Synthetic monitoring

Dùng tài khoản synthetic riêng trong môi trường phù hợp:

- Một login hợp lệ theo lịch;
- Một login sai có chủ đích để xác minh event mismatch;
- Xác nhận không có session khi password sai;
- Xác nhận event pipeline nhận được outcome;
- Không dùng tài khoản production đặc quyền hoặc password thật;
- Không để synthetic failure tạo alert tấn công giả; gắn nguồn synthetic bằng label hữu hạn hoặc event category rõ.

## 21. Runbook xử lý spike login thất bại

Khi alert invalid credential spike hoặc suspicious login pattern:

1. Xác nhận alert có dữ liệu mới và telemetry pipeline không lag/drop;
2. Kiểm tra login request rate, mismatch rate và failure ratio;
3. So sánh baseline theo service, region, client type và khung giờ;
4. Kiểm tra deploy/config/KDF cost changes gần thời điểm bắt đầu;
5. Phân biệt mismatch với verifier parse, KMS, DB và session errors;
6. Xem pattern principal/source trong security event store có quyền hạn;
7. Xác định brute force, spraying, stuffing hay hành vi hợp lệ;
8. Kiểm tra login success sau chuỗi failure và MFA outcome;
9. Áp dụng rate limit/challenge/network control theo risk; tránh khóa account hàng loạt chỉ dựa trên số lần sai;
10. Nếu nghi credential compromise, phối hợp incident response để revoke session/reset credential theo impact;
11. Ghi lại timeline, scope, actions và evidence;
12. Sau incident, điều chỉnh baseline, detection và runbook.

### 21.1. Câu hỏi chẩn đoán nhanh

| Câu hỏi | Nếu câu trả lời là “có” |
| --- | --- |
| Mismatch tăng nhưng KDF latency/queue bình thường? | Xem source/principal pattern để xác định guessing |
| Mismatch và KDF saturation tăng cùng lúc? | Kiểm tra KDF DoS/traffic surge và capacity |
| System errors tăng nhiều hơn mismatch? | Kiểm tra KMS/DB/library/deploy |
| Success giảm ngay sau release? | Kiểm tra regression client/encoding/verifier compatibility |
| Một source thử nhiều principal? | Điều tra password spraying |
| Một principal bị thử từ nhiều source? | Điều tra distributed brute force |
| Có success sau chuỗi failure từ source/device mới? | Đánh giá credential compromise và step-up |
| Event pipeline lag/drop? | Xử lý telemetry integrity trước khi kết luận không có attack |

## 22. Kiểm thử hệ thống monitoring

Monitoring cũng cần test. Nếu event bị thiếu hoặc metric phân loại sai, alert có thể không hoạt động dù dashboard vẫn hiển thị.

### 22.1. Unit test cho classifier

```python
def classify_login_result(result):
    if result == "MATCH":
        return "success"
    if result == "MISMATCH":
        return "invalid_credentials"
    if result == "THROTTLED":
        return "throttled"
    if result == "INVALID_VERIFIER":
        return "invalid_verifier"
    if result in {"KMS_UNAVAILABLE", "DB_UNAVAILABLE"}:
        return "dependency_unavailable"
    return "system_error"


def test_password_mismatch_is_not_system_error():
    assert classify_login_result("MISMATCH") == "invalid_credentials"


def test_kms_failure_is_not_password_mismatch():
    assert classify_login_result("KMS_UNAVAILABLE") == "dependency_unavailable"


def test_throttled_request_is_not_counted_as_verify_failure():
    assert classify_login_result("THROTTLED") == "throttled"
```

Ví dụ minh họa mapping; adapter thực cần phân loại exception cụ thể và bảo đảm mismatch không bị bắt nhầm vào nhóm error.

### 22.2. Integration test cho event

Tạo account fixture và thực hiện:

1. Login sai password;
2. Xác nhận auth service từ chối;
3. Xác nhận counter invalid_credentials tăng đúng một lần;
4. Xác nhận security event có event ID và outcome đúng;
5. Xác nhận không có session/token;
6. Xác nhận event không chứa candidate password/verifier;
7. Xác nhận KDF duration được ghi nếu KDF thực sự chạy;
8. Xác nhận event publish failure được báo nếu broker giả lập lỗi.

### 22.3. Test không đếm trùng

- Gửi một request qua gateway và auth service;
- Kích hoạt internal retry;
- Redeliver cùng event qua broker;
- Kiểm tra request counter, verify counter và logical outcome counter theo đúng semantics;
- Xác nhận consumer deduplicate event khi cần.

### 22.4. Test cardinality

Sinh nhiều account ID, IP, request ID và user-agent giả:

- Metric series count không tăng theo số account/request;
- Label chỉ chứa enum/nhóm có giới hạn;
- Identifier chi tiết chỉ xuất hiện trong security event đã pseudonymize;
- Không có secret trong labels, exemplars hoặc trace attributes.

### 22.5. Test alert

Dùng synthetic event stream để xác nhận:

- Một mismatch bình thường không page on-call;
- Spike có volume và duration phù hợp tạo warning;
- Pattern nhiều principal từ một source tạo spraying alert;
- Pattern một principal từ nhiều source tạo distributed attack alert;
- KMS outage tạo dependency alert riêng;
- Event pipeline lag tạo telemetry alert;
- Recovery condition đóng alert sau khi tín hiệu trở lại baseline.

## 23. Ma trận tình huống vận hành

| Tình huống | Metric/event mong đợi | Phản ứng |
| --- | --- | --- |
| Người dùng nhập sai một lần | invalid_credentials tăng nhẹ | Không cần page |
| Client cũ gửi password sai hàng loạt sau deploy | Mismatch spike theo client/version bucket | Điều tra compatibility/release |
| Password spraying | Một source bucket, nhiều principal_ref | Security alert, rate limit/challenge |
| Distributed brute force | Một principal_ref, nhiều source bucket | Risk response theo principal |
| Credential stuffing | Nhiều principal, source phân tán, một số success | Điều tra success/MFA/session |
| Account enumeration | Lookup miss/mismatch pattern, response giống nhau | Giảm side channel và rate limit |
| KDF cost tăng sau config | Verify latency/RAM tăng | Kiểm tra benchmark/capacity |
| KDF queue saturation | Queue/in-flight/throttle tăng | Backpressure/capacity, không hạ cost |
| Verifier malformed | invalid_verifier tăng | Kiểm tra DB/migration/restore |
| Pepper KMS outage | dependency_unavailable tăng | Dependency incident |
| DB outage | lookup errors tăng | Database incident |
| Session store outage | Session issue failures tăng | Session infrastructure incident |
| Event broker lag | event lag/publish failure tăng | Telemetry pipeline incident |
| Duplicate delivery | Event ID lặp | Consumer deduplicate |
| Raw identifier xuất hiện trong metric | Cardinality tăng bất thường | Sửa instrumentation và access review |
| Synthetic test sai password | Event có synthetic classification | Không tạo attack alert giả |

## 24. Những lỗi giám sát thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gộp mọi 401 thành password sai | Sai số mismatch, bỏ sót system error | Instrument outcome tại auth service |
| Tính throttled là failed verify | Failure ratio bị thổi phồng | Metric riêng cho throttled |
| Dùng tổng request làm mẫu số verify failure | Ratio không có ý nghĩa | Mẫu số chỉ gồm completed verifications |
| Label theo username/IP/request ID | Cardinality bùng nổ, lộ dữ liệu | Label hữu hạn, event store riêng |
| Log password hoặc verifier | Tạo kho dò đoán ngoại tuyến | Redaction tại nguồn |
| Chỉ đo average latency | Bỏ qua tail latency | Histogram p50/p95/p99 |
| Chỉ rate limit theo IP | Bỏ sót distributed attack | Correlate principal/source/device |
| Khóa account sau vài lần sai | Attacker có thể DoS nạn nhân | Risk-based throttling/challenge |
| Alert mọi mismatch | Alert fatigue | Baseline, aggregation, severity |
| Giảm KDF cost khi tải tăng | Làm yếu password storage | Rate limit, concurrency và capacity |
| Coi KMS timeout là password sai | Che giấu dependency outage | Outcome dependency_unavailable |
| Chỉ scan dashboard, không kiểm tra event delivery | Telemetry mất mà không biết | Monitor publish failures/lag |
| Sampling security events tùy tiện | Bỏ sót attack hiếm | Aggregate counters, giữ anomaly events |
| Dùng timestamp không đồng bộ | Sai correlation giữa region | UTC, clock sync và ingestion time |
| Không theo dõi sau deploy | Không phát hiện regression login | Deploy annotations và release correlation |

## 25. Bài tập tình huống kèm lời giải

### Bài 1 — HTTP 401 tăng đột biến

**Đề:** Dashboard cho thấy 401 tăng gấp 5 lần. Có thể kết luận brute force không?

**Lời giải:** Chưa. Phân loại outcome ở auth service; kiểm tra mismatch, missing token, account policy, throttling và dependency errors. So sánh với deploy/client version và baseline.

### Bài 2 — Failure ratio tăng nhưng số request thấp

**Đề:** Failure ratio tăng từ 20% lên 90% nhưng chỉ có 10 attempt trong 5 phút. Có nên page Critical?

**Lời giải:** Thường chưa đủ. Kết hợp absolute volume, duration, distinct principal/source và risk. Ngưỡng phải được hiệu chỉnh theo service.

### Bài 3 — Một source thử nhiều account

**Đề:** Một source network thử 50 principal khác nhau, mỗi principal một lần. Pattern nào?

**Lời giải:** Có thể là password spraying hoặc enumeration. Correlate source bucket, principal diversity, response/timing và rate limit; không khóa từng account ngay.

### Bài 4 — Một account bị thử từ nhiều IP

**Đề:** Account A nhận 30 mismatch từ 12 source network. Rate limit theo IP không phát hiện. Cần metric gì?

**Lời giải:** Distinct source count theo principal pseudonym và mismatch rate theo cửa sổ. Dùng security event analytics, không tạo account ID metric label.

### Bài 5 — KMS outage làm login thất bại

**Đề:** Mọi login có pepper đều thất bại, dashboard ghi invalid_credentials. Sai ở đâu?

**Lời giải:** Phân loại sai. KMS unavailable phải có outcome dependency_unavailable, không được cộng vào mismatch. Tạo alert availability riêng.

### Bài 6 — KDF queue tăng

**Đề:** Mismatch rate tăng cùng CPU/RAM và queue. Có nên giảm Argon2id memory cost ngay?

**Lời giải:** Không. Rate limit trước KDF, giới hạn concurrency, backpressure và tăng capacity theo policy. Cost chỉ thay đổi sau security review/benchmark.

### Bài 7 — Log có password candidate

**Đề:** Developer log request body để debug login failure. Cần làm gì?

**Lời giải:** Ngừng log body, xóa/giới hạn bản sao theo incident/privacy policy, rotate credential nếu secret thật có thể bị lộ, thêm redaction test.

### Bài 8 — Metric cardinality tăng mạnh

**Đề:** Sau release, series count tăng theo số username. Nguyên nhân?

**Lời giải:** Username bị dùng làm label. Thay bằng enum/label hữu hạn; chuyển principal correlation sang security event pseudonymized có access control.

### Bài 9 — Không thấy attack trong SIEM

**Đề:** Metrics báo 20.000 mismatch nhưng SIEM chỉ có 500 event. Kết luận không có attack?

**Lời giải:** Không. Kiểm tra sampling, event publish failures, queue lag, consumer drop và deduplication. Telemetry integrity chưa được xác nhận.

### Bài 10 — Success sau nhiều failure

**Đề:** Một account có 25 mismatch rồi success từ device mới. Có thể tự động kết luận account đã bị chiếm?

**Lời giải:** Không. Đây là risk signal mạnh cần correlate MFA, source/device, session và hành động sau login. Có thể yêu cầu step-up hoặc analyst review theo policy.

### Bài 11 — Synthetic test tạo alert

**Đề:** Synthetic monitor cố tình login sai mỗi phút, khiến alert spraying liên tục. Cách sửa?

**Lời giải:** Đánh dấu synthetic traffic bằng classification/label hữu hạn, tách khỏi detection production user nhưng vẫn kiểm tra event pipeline. Không dùng username riêng làm metric label.

### Bài 12 — Client retry làm đếm trùng

**Đề:** Client retry cùng request sau timeout; counter invalid_credentials tăng hai lần. Cần làm rõ gì?

**Lời giải:** Phân biệt HTTP request count với logical authentication decision. Dùng request/event ID và deduplication cho event outcome; document semantics của từng counter.

### Bài 13 — Deploy mới làm success rate giảm

**Đề:** Mismatch tăng ngay sau nâng thư viện KDF. Cần điều tra attack hay regression trước?

**Lời giải:** Kiểm tra release annotation, verifier compatibility, encoding, input length, exception behavior và KDF config. Correlate source/principal pattern trước khi phân loại là attack.

### Bài 14 — Account lockout tăng

**Đề:** Nhiều account bị khóa sau một đợt login failure từ cùng source. Rủi ro?

**Lời giải:** Có thể attacker đang lợi dụng lockout để DoS. Điều chỉnh policy theo risk, tránh lock vĩnh viễn do input từ bên ngoài và điều tra source pattern.

### Bài 15 — Event timestamp lệch

**Đề:** Event từ hai region xuất hiện sai thứ tự, làm correlation không chính xác. Cần xử lý?

**Lời giải:** Đồng bộ clock, dùng UTC, giữ ingestion timestamp và monotonic duration. Cho phép cửa sổ correlation có tolerance phù hợp clock skew.

## 26. Checklist triển khai đo login thất bại

- [ ] Đã định nghĩa login attempt và điểm đếm tại edge/auth/verifier.
- [ ] Có outcome riêng cho success, invalid_credentials, throttled, policy denied, MFA failure, invalid verifier và dependency error.
- [ ] Failure ratio có numerator/denominator rõ; không gộp throttled hoặc system error vào mismatch.
- [ ] Có counter, histogram, gauge cho request, verify duration, KDF concurrency và queue.
- [ ] Metric labels có cardinality thấp; không có username, IP, request ID, token hoặc verifier.
- [ ] Security event có event ID, UTC timestamp, outcome, service và principal reference được pseudonymize.
- [ ] Không log password candidate, password verifier, salt/digest nhạy cảm, pepper, token hoặc request body.
- [ ] Dashboard hiển thị volume, ratio, p95/p99, throttling, system errors và dependency health.
- [ ] Baseline được tách theo service, region, auth method và client type.
- [ ] Alert kết hợp absolute count, ratio, distinct principals/sources và thời gian duy trì.
- [ ] Có detection cho brute force, spraying, stuffing, distributed attempts và success-after-failure.
- [ ] Có kiểm tra account enumeration nhưng không lộ account existence qua response.
- [ ] Rate limit/challenge không biến thành account-lockout DoS.
- [ ] KDF latency, memory, CPU, queue, worker pool và KMS được giám sát.
- [ ] Không tự giảm KDF cost khi có tải hoặc attack.
- [ ] Event pipeline có publish failure, lag, drop, dead-letter và duplicate monitoring.
- [ ] Sampling có chủ đích; anomaly/security events quan trọng không bị bỏ mất.
- [ ] Có SLO cho login availability, latency, system errors và event delivery.
- [ ] Synthetic login đúng/sai được tách khỏi attack detection nhưng vẫn kiểm tra telemetry.
- [ ] Có runbook, owner, severity và cách xác minh false positive.
- [ ] Có unit/integration test cho classifier, event, counter, cardinality, dedupe và alert.
- [ ] Retention, encryption, access control và audit cho telemetry được xác định.
- [ ] Sau deploy hoặc KDF migration, dashboard có annotation để correlate thay đổi với failure spike.

**Tiêu chí hoàn thành:** Bạn có thể đo chính xác login thất bại mà không nhầm password mismatch với rate limit hoặc dependency outage; theo dõi được tỷ lệ, xu hướng, latency và tài nguyên KDF; phát hiện brute force, password spraying và credential stuffing từ các pattern phù hợp; đồng thời bảo vệ dữ liệu định danh và credential trong metrics/logs. Alert phải dẫn tới một hành động vận hành rõ ràng, có runbook và được kiểm thử để không tạo lockout DoS hoặc bỏ sót sự cố telemetry.

### Tài liệu tham khảo

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thông báo lỗi, account enumeration và kiểm soát đăng nhập.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu nhạy cảm không nên ghi log và bảo vệ audit.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): phát hiện và giảm credential stuffing.
- [OWASP Automated Threats to Web Applications](https://owasp.org/www-project-automated-threats-to-web-applications/): phân loại hành vi tự động và abuse.
- [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu xác thực và quản lý authenticator.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metric, counter, gauge, histogram và PromQL.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): metrics, logs, traces và instrumentation.
- [Google SRE Workbook](https://sre.google/workbook/alerting-on-slos/): thiết kế alert theo SLO và giảm alert fatigue.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, pepper và work factor.
