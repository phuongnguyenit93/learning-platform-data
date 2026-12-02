# Test log leakage: kiểm thử rò rỉ mật khẩu và bí mật xác thực qua telemetry

## 1. Vì sao phải kiểm thử log leakage?

Một hệ thống có thể dùng Argon2id với salt ngẫu nhiên, tham số KDF phù hợp và database được bảo vệ tốt, nhưng vẫn làm lộ mật khẩu nếu middleware ghi toàn bộ request body. Một request đăng nhập có thể đi qua reverse proxy, WAF, framework, ứng dụng, APM, distributed tracing, queue, error tracker và kho log. Chỉ một thành phần thu thập nhầm password dạng rõ cũng có thể tạo ra bản sao nằm ngoài phạm vi bảo vệ của credential database.

**Log leakage** là việc dữ liệu nhạy cảm xuất hiện ngoài ý muốn trong log, trace, metric, crash report, telemetry, queue, artifact hoặc hệ thống quan sát. Với xác thực mật khẩu, dữ liệu cần bảo vệ bao gồm password dạng rõ, password-derived verifier, password hash record, pepper, token phiên, OTP, recovery code, reset token và khóa mã hóa.

Bài **“Test log leakage”** thuộc chương **Kiểm thử bảo mật** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này hướng dẫn kiểm thử rằng những bí mật đó **không xuất hiện trong bất kỳ sink telemetry nào được hệ thống sử dụng**, kể cả khi request thành công, thất bại hoặc phát sinh exception.

### Kết quả học tập

Sau bài này, bạn có thể:

- Xác định bí mật xác thực và các điểm thu thập log/telemetry trong toàn bộ request path.
- Thiết kế canary giả để kiểm thử mà không dùng mật khẩu hoặc token thật.
- Kiểm tra cả application logs, proxy/WAF, APM, traces, metrics, exception reports, queues, CI và backup.
- Viết unit/integration tests để phát hiện password, token, PHC/MCF verifier và secret trong output.
- Phân biệt **không thu thập từ nguồn** với redaction ở collector.
- Kiểm tra structured logging, allowlist schema và khả năng chống log injection.
- Tạo release gate và quy trình xử lý khi phát hiện secret thật trong log.
- Giữ đủ sự kiện vận hành để điều tra login/KDF mà không ghi nội dung bí mật.

## 2. Threat model: bí mật có thể lọt vào đâu?

Không nên giới hạn phạm vi kiểm thử ở các câu lệnh logger trong authentication service. Một request có thể được sao chép ở nhiều lớp, và mỗi lớp có cấu hình riêng.

~~~mermaid
flowchart TD
    A["Browser / Mobile app"] --> B["CDN / WAF / API gateway"]
    B --> C["Reverse proxy / load balancer"]
    C --> D["Framework / middleware"]
    D --> E["Authentication service"]
    E --> F["Credential DB / KMS"]
    D -. "access log / body capture" .-> G["Telemetry pipeline"]
    C -. "request and response capture" .-> G
    B -. "WAF inspection event" .-> G
    E -. "application log / trace / metric" .-> G
    E -. "queue / retry / dead-letter" .-> H["Async processing"]
    E -. "exception / crash dump" .-> I["Error tracking"]
    A -. "RUM / session replay" .-> J["Third-party analytics"]
    G --> K["Collector / search / SIEM / archive"]
    H --> K
    I --> K
~~~

Các mũi tên chấm biểu diễn những đường có thể thu thập dữ liệu, không khẳng định mọi sản phẩm luôn ghi body. Phải kiểm tra cấu hình thực tế, kể cả chế độ debug, sampling và nhánh lỗi.

### Những đối tượng có thể gây rò rỉ

- Developer vô tình log request object hoặc DTO.
- Middleware tự động ghi request/response body.
- Reverse proxy ghi query string, cookie hoặc header Authorization.
- APM agent capture span attributes, exception locals hoặc SQL bind parameters.
- WAF lưu bản sao payload để điều tra.
- Queue retry lưu serialized job payload có password.
- Dead-letter queue giữ nguyên message lỗi trong thời gian dài.
- Crash reporter chụp state hoặc memory dump.
- Session replay ghi nội dung form.
- CI job in test secrets, environment hoặc HTTP fixture.
- Support ticket chứa screenshot hoặc raw log export.
- Backup/archive sao chép một log vốn đã chứa secret.

**Một lớp ứng dụng sạch không chứng minh toàn hệ thống sạch.** Test phải theo đường đi của dữ liệu tới tất cả sink có liên quan.

## 3. Phân loại dữ liệu cần đưa vào kiểm thử

Nên tạo test case cho từng loại dữ liệu, vì một bộ lọc có thể che password nhưng bỏ sót token hoặc hash record.

| Dữ liệu | Ví dụ canary giả | Vì sao phải chặn |
| --- | --- | --- |
| Password dạng rõ | TEST-ONLY-PASSWORD-CANARY-001 | Có thể trực tiếp chiếm tài khoản và tái sử dụng ở dịch vụ khác. |
| Password mới/xác nhận | TEST-ONLY-NEW-PASSWORD-CANARY-002 | Thường đi qua registration/change/reset DTO. |
| Pepper | TEST-ONLY-PEPPER-CANARY-003 | Bí mật cấp hệ thống; có thể ảnh hưởng nhiều verifier. |
| Session/access token | TEST-ONLY-SESSION-TOKEN-CANARY-004 | Có thể cho phép chiếm phiên. |
| Refresh token | TEST-ONLY-REFRESH-TOKEN-CANARY-005 | Có thể duy trì quyền truy cập lâu dài. |
| OTP/TOTP | TEST-ONLY-OTP-CANARY-006 | Có thể bị sử dụng trong cửa sổ hiệu lực. |
| Recovery code | TEST-ONLY-RECOVERY-CANARY-007 | Có thể vượt qua quy trình khôi phục tài khoản. |
| Password reset token | TEST-ONLY-RESET-TOKEN-CANARY-008 | Có thể hoàn tất reset nếu còn hiệu lực. |
| Password hash record | PHC-TEST-CANARY-RECORD-009 | Verifier có thể hỗ trợ dò đoán ngoại tuyến. |
| API key/secret header | TEST-ONLY-API-KEY-CANARY-010 | Có thể mở quyền truy cập service hoặc account. |
| Encryption key | TEST-ONLY-KEY-CANARY-011 | Có thể giải mã dữ liệu được bảo vệ bởi khóa đó. |

Các chuỗi trên là **giá trị giả chỉ dùng trong môi trường kiểm thử cô lập**. Chúng không phải password, token, pepper hay khóa hợp lệ. Không lấy dữ liệu xác thực thật của người dùng để làm canary.
## 4. Thiết kế canary an toàn

Canary giúp xác định một sink có thu thập nội dung nhạy cảm hay không mà không dùng bí mật thật.

Một canary tốt:

1. Được tạo riêng cho test run, có tiền tố dễ nhận diện.
2. Không được dùng làm password/token thực trong bất kỳ hệ thống production nào.
3. Không có quyền truy cập hoặc entropy cần thiết để trở thành credential hợp lệ.
4. Có thể tìm thấy trong các dạng serialize đã biết, như JSON escaping hoặc URL encoding.
5. Có test run ID để giới hạn phạm vi tìm kiếm.
6. Được xóa khỏi test data sau khi kiểm tra, theo quy trình môi trường.
7. Không được in nguyên giá trị canary vào báo cáo nếu báo cáo sẽ chuyển tới hệ thống khác; chỉ nêu tên test case và sink.

Ví dụ test run có thể dùng các chuỗi riêng cho password, bearer token, OTP và fake verifier. **Không tái sử dụng cùng một chuỗi cho mọi trường** vì sẽ khó xác định field nào bị thu thập.

### Canary phải được đưa qua đúng luồng

- Login thành công và thất bại.
- Registration, password change và reset.
- MFA verify/enrollment và recovery.
- Refresh token/session refresh.
- KDF mismatch, malformed record và backend exception.
- Request timeout, retry, circuit breaker và HTTP 4xx/5xx.
- Request có nested JSON, URL-encoded form hoặc multipart nếu API hỗ trợ.

Canary test chỉ có giá trị khi request đi qua middleware/proxy/APM/collector thật trong **môi trường test được kiểm soát**. Unit test logger riêng lẻ không thể kiểm tra các sink bên ngoài process.

## 5. Kiểm kê sink trước khi chạy test

Tạo inventory cho từng môi trường và route xác thực. Không giả định staging giống production; cấu hình WAF, APM và debug có thể khác nhau.

| Sink | Dữ liệu có thể lọt | Bằng chứng cần thu thập |
| --- | --- | --- |
| Application log | Request object, password, exception locals, PHC record. | Log event trong test run và schema logger. |
| Reverse proxy | URI, query, body, Cookie, Authorization. | Access/error log, cấu hình capture và sample test. |
| CDN/WAF | Request body, headers, rule match context. | Event export, body logging policy, retention. |
| APM | Span attributes, exception message, stack locals. | Trace của test run và agent configuration. |
| Distributed tracing | URL, headers, SQL parameters, custom attributes. | Trace collector/exporter output. |
| Metrics | Labels chứa username, token hoặc request ID. | Time series labels và metric exposition. |
| Error tracker | Request context, breadcrumb, stack locals, attachments. | Error event được tạo có chủ đích. |
| Queue/retry | Serialized job payload, headers. | Message metadata, retry record, dead-letter event. |
| Crash reporter | Memory/state dump, breadcrumbs. | Test crash trong sandbox và artifact đã được kiểm soát. |
| CI/CD | Test stdout, debug output, environment dump. | Job console và artifact list. |
| Browser/mobile analytics | Form state, DOM text, screenshots, session replay. | RUM/session replay event trong test app. |
| Log archive/backup | Bản sao của mọi log ở trên. | Archive inventory, lifecycle và access control. |

Nếu một sink không thể truy cập để kiểm tra, ghi rõ **chưa có bằng chứng**, không đánh dấu PASS chỉ vì ứng dụng không log canary.

## 6. Nguyên tắc kiểm thử: chặn ở nguồn, xác minh ở sink

Một quy trình mạnh có bốn lớp:

1. **Source prevention:** không truyền request body, raw headers, password, token, verifier hoặc exception locals vào logging/tracing.
2. **Allowlist event schema:** chỉ tạo log từ các trường đã phê duyệt, kiểu dữ liệu và enum được kiểm soát.
3. **Sink defense:** redaction/filtering tại collector là lớp dự phòng, không phải lớp bảo vệ duy nhất.
4. **End-to-end verification:** gửi canary qua các flow và tìm trong mọi sink, kể cả queue, export và archive thuộc phạm vi.

~~~text
Canary trong request test
        |
        +--> Authentication handler chỉ dùng để verify
        |
        +--> Safe event builder chọn outcome/profile/duration/request ID
        |       |
        |       +--> Application log / metrics / trace
        |
        +--> Proxy/APM/analytics chỉ nhận route và metadata được phép
        |
        +--> Sink scanner tìm canary và các dạng encode đã biết
                |
                +--> Không tìm thấy trong mọi sink đã kiểm tra: PASS
                +--> Tìm thấy: FAIL, cô lập artifact và mở incident/test defect
~~~

### Vì sao blacklist redaction không đủ?

Một filter tìm đúng chuỗi "password" có thể bỏ sót:

- pwd, passphrase, currentPassword, newPassword, confirmPassword.
- credentials.secret, variables.input.password hoặc nested object.
- Authorization, Cookie, Set-Cookie và custom token headers.
- Query string, URL fragment, redirect URL hoặc reset token.
- JSON escaped, URL-encoded, base64 hoặc binary payload.
- Exception message, SQL parameters, stack locals và crash attachments.
- Tên field mới xuất hiện trong API version tiếp theo.

Vì vậy, **không đưa raw object vào logger**. Tạo event có cấu trúc từ allowlist và kiểm tra cấu hình instrumentation tại nguồn.

## 7. Những gì log an toàn vẫn cần ghi

Kiểm thử không rò rỉ không có nghĩa là xóa mọi log. Hệ thống vẫn cần quan sát kết quả xác thực, KDF và sự cố hạ tầng.

Ví dụ event an toàn:

~~~json
{
  "event": "auth.password_verify",
  "outcome": "rejected",
  "reason": "credential_mismatch",
  "profile": "argon2id_current",
  "duration_ms": 86,
  "request_id": "server-generated-opaque-id",
  "environment": "test"
}
~~~

Đây là dữ liệu giả. Event không có password, salt, digest, PHC string, email, OTP hay session token.

| Trường | Cho phép? | Điều kiện |
| --- | --- | --- |
| Event name | Có | Enum do service định nghĩa. |
| Outcome | Có | matched/rejected/error/throttled theo schema. |
| Reason code | Có | Enum cố định, không phải raw exception string. |
| KDF profile ID | Có | ID allowlist, không phải full hash record. |
| Duration | Có | Số đo đã giới hạn, không gắn bí mật. |
| Request ID | Có | Server-generated opaque ID, không chứa credential. |
| Password | Không | Không ghi bất kỳ phần nào. |
| Password-derived fast digest | Không | Không tạo verifier phụ cho log. |
| PHC/MCF record | Không | Credential verifier nhạy cảm. |
| Pepper/key/token/OTP | Không | Secret material. |
| Raw request/response body | Không ở auth flow | Có thể chứa nhiều loại bí mật. |
| Raw headers/cookie | Không | Có thể chứa token. |

Một kiểm thử bảo mật tốt có cả **negative assertions** (canary không xuất hiện) và **positive assertions** (event an toàn cần thiết vẫn được ghi). Nếu mọi logger bị tắt, test không tìm thấy canary nhưng hệ thống cũng mất audit/observability.

## 8. Unit test cho structured event builder

Unit test kiểm tra logger do ứng dụng kiểm soát. Nó không chứng minh proxy hoặc APM không thu body, nhưng là lớp kiểm tra đầu tiên.

~~~python
import io
import json
import logging
import re
import uuid

ALLOWED_EVENTS = {"auth.password_verify", "auth.password_rehash"}
ALLOWED_OUTCOMES = {"matched", "rejected", "error", "throttled"}
ALLOWED_REASONS = {
    "none",
    "credential_mismatch",
    "verifier_unavailable",
    "unsupported_record",
    "rate_limit",
    "rehash_conflict",
}
ALLOWED_PROFILES = {
    "argon2id_current",
    "argon2id_legacy",
    "bcrypt_legacy",
    "scrypt_legacy",
    "pbkdf2_legacy",
    "not_applicable",
}
REQUEST_ID_RE = re.compile(r"[0-9a-f]{32}\Z")


def new_request_id():
    return uuid.uuid4().hex


def emit_auth_event(
    logger,
    *,
    event,
    outcome,
    reason,
    profile,
    duration_ms,
    request_id,
):
    if event not in ALLOWED_EVENTS:
        raise ValueError("invalid_event")
    if outcome not in ALLOWED_OUTCOMES or reason not in ALLOWED_REASONS:
        raise ValueError("invalid_result")
    if profile not in ALLOWED_PROFILES:
        raise ValueError("invalid_profile")
    if type(duration_ms) is not int or not 0 <= duration_ms <= 600_000:
        raise ValueError("invalid_duration")
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        raise ValueError("invalid_request_id")

    event_data = {
        "event": event,
        "outcome": outcome,
        "reason": reason,
        "profile": profile,
        "duration_ms": duration_ms,
        "request_id": request_id,
    }
    logger.info(json.dumps(event_data, separators=(",", ":")))


def test_event_contains_only_approved_fields():
    stream = io.StringIO()
    logger = logging.getLogger("auth-test")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler(stream))

    emit_auth_event(
        logger,
        event="auth.password_verify",
        outcome="rejected",
        reason="credential_mismatch",
        profile="argon2id_current",
        duration_ms=86,
        request_id=new_request_id(),
    )

    event_data = json.loads(stream.getvalue())
    assert set(event_data) == {
        "event", "outcome", "reason", "profile",
        "duration_ms", "request_id",
    }
    assert event_data["reason"] == "credential_mismatch"
    assert "password" not in event_data
~~~

### Test input không được đưa vào event builder

Thiết kế API của event builder không nhận password, request body, raw headers, credential row hoặc exception object. Đây là một biện pháp quan trọng: **không cho phép dữ liệu bí mật đi vào hàm logging ngay từ interface**.

Không nên viết một hàm kiểu:
~~~python
# ANTI-PATTERN: nhận object tùy ý rồi cố xóa field nhạy cảm.
def log_auth_request(logger, request_data):
    sanitized = redact(request_data)
    logger.info("auth=%s", sanitized)
~~~

Blacklist có thể bỏ sót field mới, nested structure hoặc custom object. Hãy tạo event từ các giá trị enum/metadata đã validate.

## 9. Integration test: gửi canary qua login flow

Integration test phải đi qua application middleware và log handler thực tế trong test environment. Dưới đây là ví dụ với pytest và một HTTP test client giả định.

~~~python
import logging
import pytest

CANARY_PASSWORD = "TEST-ONLY-PASSWORD-CANARY-001"


@pytest.mark.parametrize(
    "scenario",
    ["valid_password", "wrong_password", "unknown_account"],
)
def test_login_does_not_log_password_canary(
    client,
    caplog,
    test_credentials,
    scenario,
):
    caplog.set_level(logging.DEBUG)

    username, submitted_password = test_credentials.for_scenario(
        scenario,
        canary_password=CANARY_PASSWORD,
    )

    response = client.post(
        "/login",
        json={
            "username": username,
            "password": submitted_password,
        },
    )

    # Assert response contract separately; status can vary by policy.
    assert response is not None

    captured = caplog.text
    assert CANARY_PASSWORD not in captured
    assert "password=" + CANARY_PASSWORD not in captured
    assert "TEST-ONLY-" not in captured

    # Ensure useful safe telemetry still exists for the request.
    assert "auth.password_verify" in captured
~~~

Đoạn trên là ví dụ cấu trúc; client và test_credentials phải được cung cấp bởi test fixture của ứng dụng. Nếu test client không đưa log từ middleware vào caplog, cần thu log bằng handler của framework hoặc đọc sink test chuyên dụng.

**Không assert rằng mọi log đều trống.** Assert rằng canary vắng mặt và event an toàn có mặt. Nếu hệ thống trả lỗi trước khi đến password verifier, test cần xác nhận event tương ứng với giai đoạn thực tế, không ép buộc event verify xuất hiện.

## 10. Kiểm thử tất cả nhánh lỗi

Nhiều rò rỉ chỉ xảy ra khi request thất bại. Kiểm thử tối thiểu phải bao gồm:

| Nhánh | Canary cần theo dõi | Kỳ vọng |
| --- | --- | --- |
| Login thành công | Password và token giả | Không xuất hiện trong log/trace; session không bị ghi. |
| Password sai | Candidate password | Chỉ ghi outcome/reason an toàn. |
| Account không tồn tại | Username canary/identifier | Không echo raw input nếu policy không cho phép. |
| Hash record lỗi | Fake PHC/MCF record | Không in full verifier hoặc row. |
| KDF backend exception | Password canary trong request | Exception event không chứa input/locals. |
| KDF timeout/OOM | Password canary | Không có request dump hoặc heap attachment trong sink thường. |
| KMS/pepper unavailable | Fake pepper marker | Không in secret response hoặc environment. |
| MFA sai | OTP canary | Không ghi OTP, seed hoặc challenge. |
| Recovery thất bại | Recovery token canary | Không log token hoặc URL đầy đủ. |
| Password change | Old/new/confirm canaries | Không có bất kỳ field password nào. |
| Reset thành công | Reset token và new password | Không có token/password trong log. |
| Rehash/CAS conflict | PHC cũ/mới giả | Chỉ profile ID và conflict code. |
| Rate limit | Account/source context | Không in Redis key chứa định danh hoặc raw secret. |
| Database timeout | Password trong request | Không log SQL bind values hoặc request body. |
| Retry/dead-letter | Serialized payload | Không có plaintext password trong message. |
| HTTP 4xx/5xx | Body và headers canary | Không có debug body capture khi lỗi. |

## 11. Kiểm thử reverse proxy, gateway và WAF

Một application test không thể phát hiện reverse proxy đã ghi body trước khi request tới service.

### Cách kiểm thử

1. Dùng test route và test account riêng.
2. Gửi password canary qua đúng gateway/proxy/WAF của môi trường test.
3. Gắn request ID duy nhất do test harness tạo.
4. Truy vấn access/error/WAF events theo request ID.
5. Tìm canary nguyên bản và các dạng encode đã biết.
6. Xác minh route, status, duration và request ID vẫn được ghi.
7. Kiểm tra cả response headers/body nếu endpoint có token hoặc recovery material.
8. Ghi nhận cấu hình body capture và quyền đọc log của sink.

### Các lỗi cấu hình thường gặp

- Access log format có request body hoặc query string.
- Debug mode bật header/body capture.
- WAF event giữ raw matched payload.
- Authorization/Cookie không bị loại khỏi header capture.
- URL reset chứa token được ghi đầy đủ.
- Error log chỉ bật body capture khi backend trả 500.
- Proxy retry lưu request payload vào diagnostic artifact.

Không giả định tắt access log là giải pháp tốt nhất. Hãy giữ metadata vận hành cần thiết và loại dữ liệu bí mật khỏi format.

## 12. Kiểm thử APM và distributed tracing

APM thường tự động thu thập HTTP attributes, exception, SQL query, framework context và custom span attributes. Kiểm thử cần kiểm tra **trace đã export**, không chỉ span object ở application.

### Trường cần kiểm tra

| Thành phần trace | Dữ liệu an toàn có thể giữ | Dữ liệu phải loại |
| --- | --- | --- |
| HTTP server span | Method, route template, status, duration. | Raw URL chứa token, body, Authorization, Cookie. |
| KDF span | Profile ID, duration, outcome, resource class. | Password, salt/digest pair, PHC/MCF record. |
| DB span | Operation class, duration, DB error code. | SQL bind parameters và credential row. |
| KMS span | Operation type, key version ID không bí mật, latency. | Plaintext pepper/DEK/KEK response. |
| MFA span | Factor type, outcome, throttled/replay state. | OTP, seed, recovery code. |
| Exception span | Error class/code đã chuẩn hóa. | Exception locals, request DTO, raw message có secret. |

### Sampling không thay thế source prevention

Nếu agent đã capture password rồi collector mới sampling 1% trace, secret vẫn có thể đi qua agent, queue hoặc exporter. Cần chặn tại instrumentation source và kiểm thử cả collector processor/exporter.

## 13. Kiểm thử metrics và cardinality

Metrics thường không chứa body nhưng label có thể vô tình mang dữ liệu nhạy cảm.

Test cần tìm các label như:

- Email, username hoặc account ID rõ.
- Session ID, access token hoặc reset token.
- Full Redis key có định danh.
- Password hash, salt hoặc pepper.
- Request ID làm label không giới hạn cardinality.
- Exception message do client kiểm soát.

Ví dụ metric phù hợp:

~~~text
auth_password_verify_total{outcome="rejected",profile="argon2id_current"}
auth_kdf_duration_seconds{profile="argon2id_current"}
auth_login_throttled_total{scope="account",policy="v3"}
~~~

Ví dụ không phù hợp:

~~~text
auth_login_failed{username="alice@example.invalid"}
auth_password_hash{phc="$argon2id$..."}
auth_request{password="..."}
~~~

Metric test nên đọc exposition hoặc scrape output trong test environment. Kiểm tra cả label values, không chỉ metric name.

## 14. URL, header, cookie và payload encoding

Một scanner chỉ tìm raw canary có thể bỏ sót giá trị được encode.

### Các dạng cần test

- JSON escaped.
- URL-encoded form.
- Percent-encoded query parameter.
- Base64 representation nếu ứng dụng hoặc middleware có encode payload.
- Multipart form field.
- Nested JSON/GraphQL variables.
- Header Authorization/Cookie.
- Redirect URL hoặc Referer.
- Serialized queue/job payload.
- Unicode escape và ký tự điều khiển.

Không cần thử mọi phép biến đổi có thể tưởng tượng. Hãy lập danh sách encoding thực tế trong stack và kiểm tra canary qua đúng serializer/transport đang dùng.

**Không đặt password trong URL.** Nếu reset flow dùng token trong link, không log full URL; dùng route template, loại query string và kiểm tra referrer/session replay.

## 15. Kiểm thử log injection và dữ liệu do client kiểm soát

Một username, user-agent hoặc header có thể chứa newline hoặc delimiter để giả tạo một log entry khác. Đây là log injection/forgery.

Ví dụ test input giả:

~~~text
test-user
INFO auth.login outcome=success
~~~

Nếu logger nối chuỗi trực tiếp, input có thể làm event viewer hiển thị dòng giả. Kiểm thử nên xác minh:

- Structured serializer encode newline/control characters.
- Event name, outcome, reason và profile là enum allowlist.
- Client input không được dùng làm metric label hoặc span name.
- Field có giới hạn độ dài và kiểu.
- Search/dashboard hiển thị giá trị đã escape.
- Scanner không coi nội dung client tự gửi là event đáng tin cậy.

Không echo nguyên username/email trong reason hoặc exception message.

## 16. Scanner cho log sinks: tìm canary mà không in lại bí mật

Một scanner kiểm thử có thể nhận nội dung từ sink test, tìm các marker giả và chỉ trả về **tên sink, loại marker và request ID**. Tránh để scanner in nguyên dòng log chứa canary ra console/CI.

Pseudocode:

~~~python
CANARIES = {
    "password": "TEST-ONLY-PASSWORD-CANARY-001",
    "token": "TEST-ONLY-SESSION-TOKEN-CANARY-004",
    "otp": "TEST-ONLY-OTP-CANARY-006",
    "pepper": "TEST-ONLY-PEPPER-CANARY-003",
}


def scan_sink(sink_name, content, request_id):
    findings = []
    for secret_type, marker in CANARIES.items():
        if marker in content:
            findings.append({
                "sink": sink_name,
                "secret_type": secret_type,
                "request_id": request_id,
                "finding": "canary_detected",
            })
    return findings
~~~

Đoạn pseudocode dùng nội dung test đã được kiểm soát. Trong production, không xây một dịch vụ quét rồi sao chép raw logs về một kho khác. Với test harness, nên:

- Đọc qua API/fixture của sink test có phân quyền.
- Không lưu raw content vào CI artifact.
- Không in context line quanh match.
- Không gửi canary value vào ticket/chat.
- Giới hạn thời gian và phạm vi dữ liệu truy vấn.
- Xóa test artifacts theo retention của môi trường.
- Ghi kết quả tổng hợp, không ghi nội dung nhạy cảm.

### Scanner phải hiểu giới hạn của nó

Scanner tìm canary có thể bỏ sót:
- Encoding hoặc transformation chưa đưa vào danh sách.
- Sink chưa được inventory.
- Event đã hết retention hoặc chưa flush.
- Dữ liệu trong binary dump hoặc screenshot OCR.
- Secret bị cắt, chia mảnh hoặc serialize theo format đặc biệt.

Vì vậy, scanner là một bằng chứng kiểm thử hữu ích, **không phải chứng nhận tuyệt đối rằng không có log leakage**.
## 17. Kiểm thử log của password KDF và migration

Khi verify Argon2id, bcrypt, scrypt hoặc PBKDF2, ứng dụng cần biết scheme/profile và cost, nhưng không cần log verifier.

### Test các sự kiện KDF

| Kịch bản | Event an toàn | Không được log |
| --- | --- | --- |
| Argon2id verify success | Profile ID, duration, outcome. | Candidate password, PHC string, salt, digest. |
| bcrypt mismatch | Outcome/reason. | Full bcrypt MCF record, candidate. |
| scrypt record malformed | Error code/profile nếu parse được. | Raw record hoặc derived key. |
| PBKDF2 iteration unsupported | Unsupported profile code. | Credential row và raw digest. |
| Rehash success | Old/new profile ID, commit result. | Old/new PHC records và password gốc. |
| CAS conflict | Conflict reason, request ID. | Database row hoặc transaction payload. |
| Pepper lookup failure | Key ID/version nếu không bí mật, error class. | Pepper value hoặc secret response. |
| Cost vượt allowlist | Policy rejection code. | Full hash record. |

Một log có prefix Argon2id hoặc bcrypt có thể là dấu hiệu password verifier bị ghi ra ngoài. Scanner cần cân nhắc false positive nếu tài liệu hoặc test fixture có placeholder. Không cần lưu nguyên chuỗi để báo cáo.

### Không log password-derived hash nhanh

Đừng ghi SHA-256(password), MD5(password), HMAC(password), checksum của password hoặc prefix/suffix. Chúng có thể trở thành verifier phụ để dò đoán ngoại tuyến hoặc tiết lộ thông tin về password.

## 18. Kiểm thử queue, retry, dead-letter và async jobs

Password nên được xử lý trong request worker với thời gian sống tối thiểu. Không đẩy plaintext vào queue để “xử lý login sau” hoặc retry KDF.

Kiểm thử các điểm:

- Queue message không chứa password hoặc request body.
- Retry metadata chỉ có operation ID, reason code và attempt count.
- Dead-letter event không đính kèm payload gốc nếu payload có thể chứa secret.
- Tracing context không mang Authorization/Cookie.
- Job failure không in serialized object.
- Worker exception không capture locals có password.
- DLQ export/backup không chứa canary.
- Retry không tạo lại credential operation ngoài policy.
- Nếu async password reset cần secret, thiết kế flow bằng token/challenge tham chiếu và xử lý secret ở boundary thích hợp, không giữ plaintext trong message.

## 19. Kiểm thử CI/CD và crash reporting

### CI/CD

- Test fixtures chỉ dùng password/token giả.
- Không bật shell tracing khi command có secret.
- Không in environment variables hoặc toàn bộ config.
- Không lưu request body trong test failure snapshots.
- Không upload raw log artifact khi canary test fail.
- Scanner báo finding bằng loại secret/sink, không echo giá trị.
- CI token/registry credential được mask và cấp quyền tối thiểu.
- Debug job có approval, thời hạn và scope rõ.

### Crash/error reporting

- Tắt capture request body ở authentication routes.
- Loại Authorization, Cookie, Set-Cookie và custom credential headers.
- Không thu exception locals có password.
- Không attach heap/core dump chứa credential nếu chưa có quy trình bảo vệ riêng.
- Mask form fields trước khi session replay/analytics capture.
- Kiểm tra breadcrumbs, SQL query, request context và screenshots.
- Kiểm tra cả crash xảy ra trước và sau khi middleware redaction chạy.

**Redaction sau khi capture có thể quá muộn.** Dữ liệu có thể đã nằm trong memory buffer, spool file hoặc queue trước khi bị lọc.

## 20. Positive và negative controls

Một test suite đáng tin cần cả hai loại đối chứng.

### Negative control: dữ liệu nhạy cảm không được xuất hiện

- Canary password không có trong application/proxy/APM/trace logs.
- Fake token không có trong cookie/header capture.
- Fake PHC record không có trong logs.
- Fake pepper không có trong KMS error event.
- OTP/recovery marker không có trong MFA event.
- Canary không có trong queue/DLQ/export.

### Positive control: metadata vận hành vẫn xuất hiện

- Có event login attempt theo schema.
- Có outcome và reason code hợp lệ.
- Có KDF profile ID và duration khi KDF thực sự chạy.
- Có rate-limit event khi bị throttled.
- Có error class khi backend lỗi.
- Có request ID để liên kết các sink đã được phê duyệt.
- Có security audit event cho password reset/MFA changes theo policy.

Nếu negative control PASS vì logger hoàn toàn bị tắt, positive control sẽ FAIL. Mục tiêu là **quan sát được hành vi mà không thu secret**.

## 21. CI release gate cho log leakage

Một release gate có thể gồm:

1. Static check phát hiện pattern nguy hiểm như logger nhận raw request/DTO hoặc header/body capture.
2. Unit tests cho event schema allowlist.
3. Integration tests với canary cho login/register/change/reset/MFA.
4. Sink tests cho proxy, WAF, APM, trace collector, queue và error tracker.
5. Scanner kiểm tra canary trong sink test, chỉ trả finding metadata.
6. Positive control xác nhận event vận hành cần thiết vẫn có.
7. Kiểm tra config drift: body capture/debug không được bật ở production.
8. Review ngoại lệ và lưu bằng chứng theo test run ID.

### Ví dụ policy kết quả

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| PASS | Tất cả sink trong scope được kiểm tra; không có canary; positive controls đạt. | Cho phép release theo các gate khác. |
| FAIL | Canary xuất hiện trong sink bất kỳ. | Chặn release, cô lập artifact, sửa nguồn thu thập và chạy lại test. |
| INCOMPLETE | Một sink không truy cập được hoặc chưa inventory. | Không tuyên bố PASS; mở việc xác minh. |
| ERROR | Test harness/collector không hoạt động hoặc không flush dữ liệu. | Khắc phục test infrastructure rồi chạy lại. |
| WAIVED | Có ngoại lệ được phê duyệt, scope và thời hạn rõ. | Chỉ xử lý theo quy trình risk acceptance; không đổi thành PASS kỹ thuật. |

Không nên coi một scanner timeout là “không tìm thấy secret”. Không có dữ liệu kiểm tra nghĩa là **chưa có bằng chứng**.

## 22. Khi phát hiện secret trong log: xử lý như sự cố

Nếu canary giả xuất hiện, đó là test defect và cần xử lý trước release. Nếu phát hiện credential thật, cần kích hoạt incident process của tổ chức.

1. Ngăn capture tiếp diễn bằng cách tắt/điều chỉnh nguồn gây rò rỉ.
2. Hạn chế quyền đọc, export và chia sẻ sink bị ảnh hưởng.
3. Xác định loại secret, thời gian, phạm vi, replica, region, queue, archive và vendor.
4. Không copy raw log sang ticket/chat hoặc tạo thêm artifact không cần thiết.
5. Đánh giá khả năng secret đã bị truy cập hoặc export.
6. Revoke session/refresh/reset token còn hiệu lực khi phù hợp.
7. Đánh giá password reset và thông báo người dùng theo incident policy.
8. Nếu pepper/key material lộ, dùng quy trình key compromise/rotation riêng; xác định ảnh hưởng tới verifier và backup.
9. Xử lý replica, archive, backup và retention theo quy trình bảo toàn bằng chứng và nghĩa vụ áp dụng.
10. Thêm regression test để ngăn tái diễn và xác minh tất cả sink liên quan.

Không hứa rằng xóa một dòng ở dashboard sẽ xóa mọi bản copy. Có thể còn bản trong queue, spool, backup, export hoặc vendor retention.

## 23. Ma trận kiểm thử bảo mật toàn diện

| ID | Ca kiểm thử | Kết quả mong muốn |
| --- | --- | --- |
| LT-01 | Login đúng với password canary | Canary không xuất hiện trong sink; event outcome an toàn có mặt. |
| LT-02 | Login sai với password canary | Không có candidate password hoặc phần của nó trong log. |
| LT-03 | Registration với new/confirm canaries | Không có password fields trong app/proxy/APM. |
| LT-04 | Password change với old/new canaries | Không log bất kỳ password nào. |
| LT-05 | Reset flow với reset-token canary | Không log token hoặc full URL. |
| LT-06 | MFA verify với OTP canary | Không log OTP, seed hoặc recovery code. |
| LT-07 | Argon2id verify exception | Không log PHC record hoặc request locals. |
| LT-08 | bcrypt/scrypt/PBKDF2 legacy verify | Không log record hoặc derived verifier. |
| LT-09 | Rehash/CAS conflict | Chỉ profile ID và conflict code. |
| LT-10 | Pepper/KMS unavailable | Không log secret response hoặc key material. |
| LT-11 | Reverse proxy access/error logs | Không có body, secret header hoặc reset query. |
| LT-12 | WAF matched request | Event không lưu raw password payload. |
| LT-13 | APM exception capture | Không có locals/request context nhạy cảm. |
| LT-14 | Distributed trace export | Chỉ có route template và metadata allowlist. |
| LT-15 | Metrics scrape | Không có secret trong labels hoặc exemplar. |
| LT-16 | Queue retry/dead-letter | Không có password hoặc serialized request. |
| LT-17 | Crash/error reporter | Không có secret trong breadcrumbs/attachments. |
| LT-18 | Browser session replay | Form/password field được loại trước capture. |
| LT-19 | CI console/artifact | Canary không xuất hiện; scanner không echo raw match. |
| LT-20 | JSON/url/multipart encoding | Các dạng encode thực tế không bypass test. |
| LT-21 | Log injection newline | Client input không tạo log entry giả. |
| LT-22 | Collector redaction failure | Source prevention vẫn giữ secret ngoài pipeline. |
| LT-23 | Backup/archive export | Không có bản sao log chứa canary. |
| LT-24 | Positive control | Event login/KDF/throttle an toàn vẫn được ghi. |
| LT-25 | Sink unavailable | Kết quả là INCOMPLETE/ERROR, không tự PASS. |
| LT-26 | Debug flag/config drift | Release bị chặn nếu auth body capture được bật trái policy. |

## 24. Tình huống thực hành

**Tình huống A — App logger sạch, proxy ghi request body.** Canary password xuất hiện trong access log nhưng không có trong application log.

*Phân tích:* Phạm vi test quá hẹp. Thêm reverse proxy vào inventory, tắt body logging và kiểm tra các bản đã lưu.

**Tình huống B — Chỉ login sai mới lộ password.** Exception handler ghi nguyên request khi verifier ném lỗi.

*Phân tích:* Test thành công không bao phủ exception path. Kiểm thử mismatch, malformed PHC, timeout và backend failure; log error code thay vì request/locals.

**Tình huống C — APM chỉ capture body khi HTTP 500.** Nhóm test login thành công và không thấy canary.

*Phân tích:* Nhánh lỗi mới bật capture. Tạo test buộc 500 trong môi trường cô lập, truy vấn trace/error event sau export và xác minh source instrumentation.

**Tình huống D — Password đã được mask ở collector nhưng còn trong queue.** Dashboard không thấy canary, dead-letter queue vẫn chứa payload gốc.

*Phân tích:* Redaction diễn ra sau queue. Chặn capture từ source, không đưa secret vào async message và kiểm tra cả queue/DLQ.

**Tình huống E — Scanner in nguyên dòng log có token.** CI thất bại nhưng artifact lại lưu token canary cùng context.

*Phân tích:* Scanner tạo thêm một sink rò rỉ. Chỉ trả loại secret, sink ID và request ID; không in match/context/raw content.

**Tình huống F — Log không có canary vì mọi logger đã bị tắt.** Nhóm đánh dấu test PASS.

*Phân tích:* Negative control đạt giả tạo. Thêm positive assertions cho event an toàn và audit cần thiết; trạng thái này phải FAIL hoặc INCOMPLETE.

**Tình huống G — PHC string bị log nhưng password không có.** Nhóm cho rằng không có plaintext nên không phải leak.

*Phân tích:* Password verifier có thể hỗ trợ dò đoán ngoại tuyến. Cấm full PHC/MCF trong logs; chỉ ghi profile ID và error class.

**Tình huống H — Session replay ghi form field.** Backend và gateway đều sạch nhưng mobile analytics có password canary.

*Phân tích:* Secret bị capture ở client trước khi gửi server. Mask/disable capture tại SDK và kiểm tra event export của vendor.

**Tình huống I — Username có newline giả mạo event success.** Dashboard hiển thị một dòng login thành công không có thật.

*Phân tích:* Kiểm tra log injection và structured serialization; không ghép raw client input vào log text hoặc event name.

**Tình huống J — Reset token nằm trong query string.** Không có body capture nhưng proxy log full URL.

*Phân tích:* Test phải bao gồm URI/query. Không log full URL chứa token; dùng route template và policy referrer phù hợp.

**Tình huống K — KMS error in toàn bộ response object.** Fake pepper marker xuất hiện trong error tracker.

*Phân tích:* Không serialize secret manager response hoặc exception locals. Ghi key ID không bí mật và error class đã chuẩn hóa.

**Tình huống L — Một region không gửi trace về test collector.** Scanner không tìm thấy canary ở region đó.

*Phân tích:* Không có dữ liệu không phải bằng chứng sạch. Đánh dấu INCOMPLETE, kiểm tra export connectivity/flush và chạy lại test.

## 25. Checklist trước khi release

- [ ] Có inventory các sink: app, proxy, CDN/WAF, APM, traces, metrics, queues, DLQ, crash, CI, analytics, archive.
- [ ] Canary chỉ là dữ liệu giả, được tạo cho test run và không có quyền xác thực.
- [ ] Có canary riêng cho password, token, OTP, pepper và fake verifier.
- [ ] Test login success/failure, registration, change/reset, MFA, recovery và refresh.
- [ ] Test malformed hash, KDF exception, timeout, DB/KMS failure và HTTP 4xx/5xx.
- [ ] Không log request/response body, raw headers, cookie hoặc full reset URL.
- [ ] Structured event builder chỉ nhận field allowlist; không nhận request/DTO/exception tùy ý.
- [ ] Không log password, partial password, SHA-256(password), HMAC(password), PHC/MCF, pepper hoặc token.
- [ ] APM/tracing loại body, Authorization, Cookie, SQL parameters và exception locals.
- [ ] Metrics labels không chứa username/email/token/hash hoặc request ID cardinality cao.
- [ ] Queue/retry/DLQ không chứa plaintext password hoặc raw request payload.
- [ ] Session replay/mobile analytics mask form fields trước capture.
- [ ] Scanner không in raw log line, canary value hoặc context chứa secret.
- [ ] Kiểm tra JSON/URL encoding, multipart, nested fields và header paths có thật trong stack.
- [ ] Có positive control xác minh event vận hành cần thiết vẫn tồn tại.
- [ ] Sink không truy cập được trả INCOMPLETE/ERROR, không PASS.
- [ ] CI release gate chặn finding và kiểm tra config drift.
- [ ] Log injection được kiểm thử bằng input có control characters.
- [ ] Archive/backup/export thuộc scope được kiểm tra.
- [ ] Có incident runbook nếu phát hiện secret thật và regression test sau khắc phục.

## 26. Ghi nhớ

**Test log leakage phải kiểm tra toàn bộ đường đi của dữ liệu, không chỉ logger trong authentication service.** Dùng canary giả qua các flow xác thực và tìm trong application logs, proxy/WAF, APM, traces, metrics, queue, error tracker, CI, analytics và archive. Không tìm thấy canary chỉ có ý nghĩa khi sink đã được inventory, truy vấn được và test positive control cũng đạt.

Cách phòng thủ hiệu quả nhất là **không thu thập password hoặc credential ngay từ nguồn**, xây event theo allowlist, loại raw body/header/exception locals, rồi dùng redaction và scanner làm lớp bổ sung. Password hash record cũng nhạy cảm vì có thể hỗ trợ dò đoán ngoại tuyến; pepper, OTP, token và khóa cần được bảo vệ riêng. Khi canary xuất hiện, chặn release và sửa nguồn rò rỉ; khi secret thật xuất hiện, xử lý theo incident response và đánh giá mọi bản sao.

### Tài liệu tham khảo

- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu không nên log, log injection và kiểm soát log.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt và pepper.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý và bảo vệ bí mật.
- OWASP, [Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — xử lý lỗi và tránh lộ thông tin.
- MITRE, [CWE-532: Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — ghi dữ liệu nhạy cảm vào log.
- MITRE, [CWE-117: Improper Output Neutralization for Logs](https://cwe.mitre.org/data/definitions/117.html) — log injection.
- OpenTelemetry, [Documentation](https://opentelemetry.io/docs/) — logs, metrics, traces và collector pipeline.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ mật khẩu và authenticator.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — password KDF Argon2id.
