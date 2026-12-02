# Test secret exposure: kiểm thử rò rỉ bí mật trong hệ thống password hashing

## 1. Mục tiêu của kiểm thử secret exposure

**Secret exposure** xảy ra khi dữ liệu cần được bảo vệ xuất hiện ở nơi người hoặc thành phần không được phép có thể đọc, sao chép hoặc sử dụng. Với hệ thống password hashing, nguy cơ không chỉ nằm ở database. Password có thể lọt vào application log, exception, trace, APM, metrics, queue, cache, browser storage, crash dump, CI artifact, backup hoặc ticket hỗ trợ.

Mục tiêu của **test secret exposure** là chứng minh bí mật được giữ trong đúng trust boundary và không xuất hiện ở các sink không được phép. Kiểm thử phải theo dấu dữ liệu từ lúc nhận request tới lúc xử lý, lưu trữ, phát event, ghi log và xử lý lỗi.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, cần bảo vệ ít nhất:

- Password plaintext và byte sequence sau encoding/normalization.
- Password verifier đầy đủ, ví dụ PHC string hoặc bcrypt encoded hash.
- Pepper, HMAC key, KMS key và secret dùng để ký/xác thực.
- Reset token, session ID có quyền bearer, access/refresh token.
- MFA seed, OTP, recovery code và private key.
- Credential kết nối database, secret manager hoặc dịch vụ bên ngoài.

**Salt không phải bí mật mật mã** và thường được lưu cùng verifier để xác minh. Tuy nhiên, không nên log toàn bộ verifier chỉ vì salt không cần giữ kín: verifier chứa kết quả KDF có thể bị dùng để dò đoán ngoại tuyến.

> **Nguyên tắc:** Kiểm thử nơi dữ liệu đi qua, nơi dữ liệu được lưu và nơi dữ liệu có thể bị quan sát. Dùng secret giả có dấu nhận diện trong môi trường test; không đưa password hoặc token thật vào test để chứng minh redaction.

## 2. Phân loại dữ liệu cần bảo vệ

Không phải mọi dữ liệu trong luồng password đều có cùng mức độ nhạy cảm. Phân loại đúng giúp xác định nơi được phép lưu, cách kiểm tra và hành động khi bị lộ.

| Dữ liệu | Phân loại | Vì sao cần bảo vệ |
| --- | --- | --- |
| **Password plaintext** | Bí mật xác thực cấp cao | Có thể đăng nhập trực tiếp; có thể bị tái sử dụng ở dịch vụ khác |
| **Normalized password / UTF-8 bytes** | Vẫn là password | Normalization không làm mất giá trị bí mật |
| **Password verifier đầy đủ** | Credential verifier nhạy cảm | Có thể bị dò đoán offline bằng các password ứng viên |
| **Salt** | Metadata không cần giữ bí mật | Cần để verify; không nên công bố verifier trọn vẹn qua log |
| **Pepper** | Secret hệ thống | Lộ pepper cùng verifier có thể làm giảm lớp bảo vệ bổ sung |
| **KMS/HMAC/signing key** | Secret mật mã | Có thể cho phép giải mã, giả mạo token hoặc giả mạo telemetry |
| **Password reset token** | Bearer secret | Người có token có thể đặt lại password |
| **Session/access/refresh token** | Bearer credential | Có thể cấp quyền truy cập tài khoản |
| **MFA seed / OTP / recovery code** | Bí mật xác thực bổ sung | Có thể vượt qua hoặc khôi phục yếu tố MFA |
| **DB connection credential** | Secret hạ tầng | Có thể mở quyền truy cập database |
| **Account ID/email** | Dữ liệu định danh | Có thể hỗ trợ account enumeration hoặc liên kết hành vi |

Một reference đã pseudonymize bằng HMAC vẫn có thể liên kết về account nếu người giữ key hoặc dữ liệu ánh xạ có thể giải quyết reference. Không mặc định coi pseudonymous identifier là dữ liệu vô danh.

## 3. Threat model: ai có thể nhìn thấy secret?

Kiểm thử cần nêu rõ attacker hoặc người dùng trái quyền có thể tiếp cận sink nào:

| Đối tượng / sự cố | Ví dụ khả năng |
| --- | --- |
| **Người dùng khác** | Đọc response, cache hoặc browser state của account khác |
| **Nhân viên không có nhiệm vụ** | Xem log, dashboard, ticket hoặc CI artifact |
| **Workload bị xâm nhập** | Đọc queue, environment variables hoặc log volume dùng chung |
| **Attacker có quyền đọc DB** | Lấy verifier, reset metadata hoặc credential export |
| **Attacker khai thác lỗi ứng dụng** | Làm exception/trace ghi request body hoặc bind parameters |
| **Vendor/telemetry provider** | Nhận dữ liệu qua APM, crash reporting hoặc analytics |
| **Người có quyền CI/CD** | Đọc test report, build log, source map hoặc artifact |
| **Người có quyền backup/storage** | Tải snapshot, dump hoặc object storage |

Test không cần giả định mọi thành phần đều bị chiếm. Hãy xác định **mỗi trust boundary** và kiểm tra rằng secret không vượt qua boundary nếu không có mục đích, quyền và bảo vệ phù hợp.

## 4. Sơ đồ data flow và các secret sink

~~~mermaid
flowchart TD
    A["Browser / client"] --> B["API gateway"]
    B --> C["Identity API"]
    C --> D["Password validation"]
    D --> E["KDF verify / hash"]
    E --> F["Credential database"]
    C --> G["Session service"]
    C --> H["Audit / event queue"]
    C --> I["Application logs"]
    C --> J["Trace / APM"]
    C --> K["Metrics"]
    H --> L["SIEM / analytics"]
    I --> M["Log collector / archive"]
    J --> N["Observability vendor"]
    F --> O["Backup / replica / export"]
    C --> P["Error reporting / crash dump"]
    C --> Q["CI / support diagnostics"]
~~~

Các mũi tên này là nơi cần kiểm tra. Không chỉ tìm secret trong code của auth API; phải xác minh gateway, middleware, driver, collector, exporter và hệ thống downstream không tự capture dữ liệu nhạy cảm.

### Inventory trước khi test

Lập danh sách:

- Nguồn dữ liệu: request body, header, cookie, DB row, secret manager.
- Biến đổi: normalization, hashing, token issuance, pseudonymization.
- Sink: log, metric, trace, queue, cache, backup, dump, artifact.
- Owner và quyền đọc từng sink.
- Retention, export và deletion behavior.

Nếu không biết dữ liệu có thể đi đâu, kết quả “không tìm thấy secret trong log” chỉ chứng minh được một sink đã kiểm tra.

## 5. Quy tắc thiết kế: allowlist field an toàn

**Allowlist** field được phép ghi thường an toàn hơn denylist field cấm. Một event chỉ nên chứa các trường đã được xác định trước, ví dụ:

~~~json
{
  "event_name": "auth.password_change",
  "event_version": 1,
  "occurred_at": "2026-11-29T10:30:00Z",
  "request_id": "req-test-123",
  "account_ref": "hmac:v2:sample",
  "outcome": "success",
  "scheme_family": "argon2id",
  "operation": "password_change"
}
~~~

Không thêm toàn bộ request object vào event để tiện debug. Khi schema thêm field, cần review xem field mới có thể chứa password, verifier hoặc token không.

### Denylist chỉ là lớp phòng vệ bổ sung

Một filter kiểu “xóa field có tên password” có thể bỏ sót:

- **newPassword**, **passwd**, **credential**, **secretValue**.
- **Authorization**, **Cookie**, **Set-Cookie**.
- Nested object, array hoặc encoded payload.
- SQL parameters, exception arguments và raw request body.
- Tên field mới do framework hoặc vendor tự thêm.

Hãy kết hợp **allowlist schema, redaction theo cấu trúc, kiểm thử sink và quyền truy cập**. Regex trên chuỗi log không thể thay thế thiết kế event an toàn.

## 6. Kiểm thử application log

Application log là sink phổ biến vì developer thường log request, object hoặc exception khi debug.

Kiểm tra các tình huống:

1. Login thành công và thất bại.
2. Password change thành công và thất bại.
3. Password reset được yêu cầu và hoàn tất.
4. KDF verify/hash ném exception.
5. DB lookup/update timeout hoặc rollback.
6. Request có field không hợp lệ, quá dài hoặc Unicode lạ.
7. Rate limit và MFA challenge thất bại.

Với mỗi trường hợp, capture log output trong test và xác minh:

- Không có password test marker.
- Không có full verifier/PHC string.
- Không có reset/session/access token.
- Không có pepper hoặc key material.
- Không có raw request/response body.
- Chỉ có event field đã được allowlist.

**Không chỉ tìm tên field** như password. Kiểm tra cả giá trị marker vì secret có thể bị đổi tên, serialize hoặc lồng trong message.

## 7. Structured logging và redaction tại nguồn

Structured logging giúp kiểm soát field, nhưng không tự động an toàn. Một logger có thể serialize toàn bộ object hoặc exception context.

Ví dụ event an toàn:

~~~python
logger.info(
    "password_change_completed",
    extra={
        "event_name": "credential.password_changed",
        "request_id": request_id,
        "account_ref": account_ref,
        "outcome": "success",
        "scheme_family": "argon2id",
    },
)
~~~

Ví dụ cần tránh:

~~~python
# KHÔNG LÀM: log toàn bộ request hoặc credential object.
logger.info("password change request: %s", request.json)
logger.debug("credential=%r", credential_record)
logger.exception("password operation failed: %s", request_body)
~~~

Đoạn thứ hai chỉ minh họa anti-pattern. Không đưa secret thật vào ví dụ hoặc log để thử redaction.

### Kiểm tra logger filter

- Filter chạy trước khi event rời process.
- Nested object và exception context cũng được xử lý.
- Filter không làm hỏng event hợp lệ hoặc xóa toàn bộ metadata cần thiết.
- Fallback logger không vô tình ghi raw object.
- Thay đổi schema hoặc nâng version logging library đều chạy lại security tests.

Redaction ở collector là lớp bổ sung; nếu secret đã được gửi tới vendor hoặc queue, dữ liệu đã vượt khỏi trust boundary.

## 8. Synthetic canary marker để phát hiện rò rỉ

Một cách kiểm thử hiệu quả là dùng **giá trị giả duy nhất** làm canary marker. Marker phải được tạo riêng cho test, không phải password/token thật và không có quyền truy cập nào.

~~~python
synthetic_password = "TEST_ONLY_SECRET_7f3a91"
synthetic_reset_token = "TEST_ONLY_RESET_2c8d44"
synthetic_session_token = "TEST_ONLY_SESSION_5a6b10"
~~~

Đưa marker qua request trong môi trường test cô lập, kích hoạt các nhánh success/error, rồi quét các sink được phép truy cập trong test:

- Application log capture.
- HTTP response body/header.
- Trace span và APM export fixture.
- Audit/event payload.
- Queue message.
- Error report.
- CI output và test artifact.

Assertion phải xác minh **giá trị marker không xuất hiện** ở sink bị cấm. Đồng thời kiểm tra event an toàn vẫn có request ID, outcome và account reference cần thiết.

### Quy tắc sử dụng canary

- Marker phải là synthetic, không phải secret có hiệu lực.
- Không gửi marker tới production telemetry hoặc vendor thật.
- Không đưa marker vào tên test, exception message hoặc test report.
- Xóa artifact test sau khi hoàn tất theo retention.
- Tạo marker khác nhau theo loại secret để biết redaction nào bị lỗi.

## 9. Kiểm thử HTTP response và header

Password hoặc token có thể bị phản chiếu trong response khi validation lỗi, exception được serialize hoặc framework debug bật.

Test response của login success/failure, password change success/failure, reset request/completion, MFA challenge/verification, KDF error và DB unavailable, CSRF failure, rate limit và malformed input.

Kiểm tra body, header, cookie và redirect:

- Không echo current/new password.
- Không trả full verifier, salt hoặc derived key.
- Không đưa reset token/session/access token vào body ngoài protocol cần thiết.
- Không đưa token vào URL query string hoặc Location header không an toàn.
- Cookie có Secure, HttpOnly, SameSite theo kiến trúc và policy.
- Response error không có stack trace, SQL parameters hoặc secret manager value.
- Cache không lưu response nhạy cảm ngoài policy; xem xét Cache-Control: no-store cho endpoint credential.

### Kiểm tra phản chiếu input

Gửi synthetic marker vào field password và các field bất thường, sau đó kiểm tra response body, header/cookie, HTML validation message, redirect URL, browser console và client-side error reporter.

Một response 400 không tự động an toàn nếu nó trả lại nguyên request body.

## 10. Kiểm thử exception, stack trace và error reporting

Exception có thể giữ local variables, request context, SQL parameters hoặc object chứa credential. Crash reporter có thể tự động đính kèm:

- Request body và headers.
- Stack frame locals.
- Breadcrumbs từ logger.
- Database query parameters.
- Environment variables.
- User/session context.

Test cần buộc các nhánh lỗi: password hasher ném lỗi, verifier malformed hoặc cost ngoài allowlist, DB driver timeout/constraint error, secret manager/KMS không truy cập được, session store hoặc notification provider lỗi, parser từ chối Unicode/encoding.

Xác minh người dùng nhận error code phù hợp, còn error report chỉ chứa exception class, error category, request ID và metadata đã redact.

**Không bật debug mode production để điều tra secret exposure.** Debug mode và local variable capture chỉ dùng trong môi trường cô lập với dữ liệu giả.

## 11. Kiểm thử APM, tracing và OpenTelemetry

Agent APM có thể tự capture HTTP header/body, SQL statement, bind parameters, exception và span attributes. Đây là nguồn rò rỉ khó nhận ra vì code ứng dụng không gọi logger trực tiếp.

Kiểm tra:

- Authorization, Cookie, Set-Cookie và reset-token headers được loại bỏ.
- Request body của login/change/reset không được capture.
- SQL bind parameters chứa password/verifier không được export.
- Exception attributes không giữ local variable nhạy cảm.
- Span name không chứa email, username hoặc token.
- Baggage không mang credential qua nhiều service.
- Sampling không tạo bản sao debug ngoài dự kiến.
- Collector/exporter không bật payload capture mặc định.

### Trace an toàn vẫn hữu ích

Có thể ghi operation=password.verify, scheme_family=argon2id, outcome=success|mismatch|error, duration_ms và request ID/trace ID ngẫu nhiên.

Không cần ghi password hoặc full verifier để đo latency KDF. Với cost, chỉ dùng bucket/metadata tổng hợp khi thực sự cần.

## 12. Kiểm thử metrics và label cardinality

Metric label thường được giữ lâu và truy cập rộng hơn event điều tra. Không đặt password, password hash, salt, pepper, token, email, username, account ID, IP đầy đủ, device fingerprint, session ID hoặc nội dung exception/request tự do làm label.

Ưu tiên label có tập giá trị hữu hạn:

~~~text
auth_operation = login | password_change | password_reset
outcome = success | failure | rate_limited | dependency_error
scheme_family = argon2id | bcrypt | scrypt | pbkdf2
error_class = malformed | unavailable | resource_limit
~~~

Test metrics exporter để xác minh marker không xuất hiện trong label, exemplar, help text hoặc serialized exposition. Kiểm tra cả metric name/label mới được thêm sau này.

## 13. Kiểm thử database query log và audit trail

Database có thể ghi query statement, bind parameters, slow query hoặc audit record. Với password hashing, cần kiểm tra:

- Driver/ORM không log parameter values chứa password hoặc verifier.
- SQL exception không nhúng bind parameters vào application log.
- Audit chỉ ghi actor, operation, outcome và reference cần thiết.
- Database general log/statement log không capture sensitive bind values ngoài policy.
- Admin console và query history không lưu request secret.
- Migration/debug script không export verifier vào terminal output.

**Password verifier cần bảo vệ ngay cả khi salt không phải bí mật.** Một dump hoặc log có full verifier có thể giúp attacker thử password offline.

### Kiểm tra dữ liệu trong DB

Đọc record bằng test principal được phép và xác minh có verifier theo format mong đợi, không có cột plaintext password, pepper không nằm trong cùng record, reset/session tokens được lưu theo dạng digest/reference phù hợp, các trường nhạy cảm không bị copy sang audit/debug table.

Không dùng production database để chạy test canary; chỉ dùng database fixture riêng.

## 14. Backup, snapshot, replica và export

| Sink | Kiểm thử |
| --- | --- |
| **Database backup** | Quyền đọc, encryption, retention và export |
| **Volume snapshot** | IAM, share/copy và key access |
| **Read replica** | Quyền truy cập và dữ liệu verifier được nhân bản |
| **CSV/SQL export** | Cột nhạy cảm có bị xuất không, file được lưu ở đâu |
| **Data warehouse** | CDC/ETL có lọc verifier, token và reset data không |
| **Support bundle** | Có kèm DB dump, log hoặc config chứa secret không |
| **Dev/staging restore** | Có copy credential production sang môi trường kém bảo vệ không |

Một bài test secret exposure cần kiểm tra **đường nhân bản dữ liệu**, không chỉ primary database. REVOKE SELECT trên primary không xóa bản export đã tạo trước đó.

## 15. Kiểm thử queue, event bus và outbox

Event password change/reset có thể đi qua queue để gửi notification, revoke session hoặc cập nhật analytics.

Test payload:

- Chỉ chứa event ID, account reference, actor, outcome và timestamp cần thiết.
- Không có current/new password.
- Không có full verifier hoặc salt.
- Không có reset token thô, session token hoặc MFA secret.
- Không serialize toàn bộ credential object.
- Retry/dead-letter queue không làm lộ payload.
- Queue dashboard, consumer log và replay tool có quyền riêng.

Outbox có thể lưu trong cùng DB transaction với credential update. Vì vậy phải kiểm tra schema và payload của outbox như một sink nhạy cảm. Không cho rằng “nội bộ” hoặc “chỉ tồn tại vài phút” nghĩa là có thể lưu password.

Nếu consumer cần gửi reset link, thiết kế message và token lifecycle phải được thẩm định riêng; tránh đưa bearer token vào event stream dài hạn hoặc dead-letter queue.

## 16. Kiểm thử cache, session store và browser storage

Các sink khác gồm Redis/distributed cache, browser localStorage/sessionStorage, IndexedDB/service worker cache, cookie/browser autofill, mobile secure storage, client-side analytics và session replay.

Test xác minh:

- Password không được cache sau request.
- Full verifier không được gửi xuống browser.
- Session token được lưu theo kiến trúc an toàn, không xuất hiện trong log client.
- Password-change response không bị cache công khai.
- Service worker không cache endpoint credential.
- Session replay/analytics không capture password form.
- Cache key không chứa raw email/password/token.
- Khi password đổi, session/cache invalidation đúng policy.

Không mặc định HttpOnly bảo vệ mọi dữ liệu: nó giúp JavaScript không đọc cookie, nhưng không bảo vệ password khỏi việc bị capture bởi analytics hoặc request logger.

## 17. Kiểm thử crash dump, profiler và memory diagnostics

Password plaintext cần tồn tại trong memory trong một khoảng thời gian để KDF xác minh/hash. Không thể chỉ dựa vào log redaction để kiểm soát rủi ro memory exposure.

Kiểm tra cấu hình:

- Core dump/crash dump có được giới hạn và bảo vệ không?
- Heap dump có thể chứa request object hoặc password string không?
- Profiler/APM có capture local variables hoặc request payload không?
- Diagnostic bundle có upload tự động tới vendor không?
- Dump retention và quyền tải có được giới hạn không?
- Process có ghi environment variables chứa secret ra diagnostics không?

Nếu cần test dump, dùng **môi trường cô lập và synthetic canary**, không tạo dump từ process production đang xử lý password thật. Xác minh dump được mã hóa, quyền đọc hẹp và xóa theo retention.

### Memory hygiene

Ngôn ngữ runtime có thể tạo nhiều bản sao chuỗi và không bảo đảm xóa ngay khỏi memory. Không hứa rằng một lệnh zeroize trong code sẽ xóa mọi bản sao. Giảm thời gian sống của secret, tránh giữ trong object/session dài hạn và hạn chế dump/debug capture.

## 18. Kiểm thử CI, test report và artifact

CI có thể trở thành nơi tập trung bí mật nếu test fail in object chứa password/verifier, snapshot lưu request body, build log in environment variables, artifact đóng gói database dump hoặc .env, source map chứa endpoint/config nhạy cảm hoặc test report upload log/trace thô.

Test:

1. Chạy test với synthetic canary.
2. Cố tình kích hoạt validation failure và exception.
3. Thu thập stdout/stderr, test report, snapshot, artifact và build log.
4. Quét marker trong mọi output.
5. Xác minh secret không được đưa vào artifact hoặc upload.
6. Kiểm tra artifact retention và quyền truy cập.

Không dùng password production hoặc token có quyền thật trong CI. Nếu CI cần credential để test integration, dùng identity test riêng, scope tối thiểu, TTL ngắn và secret injection của CI.

## 19. Secret manager, environment variable và configuration

Pepper, DB password, HMAC key và signing key cần được quản lý ngoài source code. Tuy vậy, lấy secret từ secret manager không tự bảo đảm secret không rò rỉ.

Kiểm thử:

- Không commit secret vào Git hoặc config sample.
- Không đóng gói secret vào Docker image, frontend bundle hoặc source map.
- Không in environment variables khi startup/debug.
- Không log secret manager response hoặc KMS plaintext result.
- Không đưa secret vào command-line arguments dễ quan sát.
- Secret manager access có identity, scope, audit và rotation.
- Workload chỉ đọc secret cần thiết.
- CI secret không được expose cho fork/untrusted pull request.
- Khi secret provider lỗi, hệ thống không fallback sang giá trị mặc định yếu.

**Pepper phải tách khỏi database verifier.** Test cần xác minh pepper không xuất hiện trong database dump, log, metrics, queue hoặc artifact.

## 20. Kiểm thử frontend, analytics và source maps

Password field có thể bị capture bởi form analytics, session replay, error monitoring, browser console/debug log, third-party scripts, source maps hoặc client-side state snapshot.

Kiểm tra:

- Password input có type=password, nhưng chỉ dựa vào thuộc tính này là chưa đủ.
- Analytics SDK không capture field value hoặc DOM snapshot của password form.
- Session replay mask input nhạy cảm và được test bằng canary.
- Không lưu password vào Redux/devtools state, localStorage hoặc URL.
- Frontend error reporter không đính kèm form state.
- Source map không chứa secret compile-time hoặc config private.
- Password không xuất hiện trong browser console/network debug export.
- Third-party script trên trang đăng nhập được inventory và kiểm soát thay đổi.

## 21. Xây dựng test harness secret exposure

Một harness có thể:

1. Sinh marker riêng cho password, verifier, reset token và session token.
2. Gửi request tới ứng dụng test.
3. Kích hoạt success, validation failure, exception và timeout.
4. Thu các sink đã tích hợp trong môi trường test.
5. Quét marker exact và các dạng encoding/serialization dự kiến.
6. Fail build nếu marker xuất hiện ở sink cấm.
7. Giữ report chỉ gồm sink, event ID và loại marker, không giữ nội dung secret.

### Tránh scanner chỉ tìm chuỗi thô

Secret có thể được URL-encode, JSON-escape, base64 hoặc tách thành nhiều field. Test có thể kiểm tra một số encoding đã biết trong fixture synthetic. Không nên cố gắng decode tùy tiện mọi dữ liệu production hoặc lưu lại bản copy nhạy cảm trong report.

Canary test không thay thế source review, static analysis, permission review hoặc kiểm thử cấu hình vendor.

## 22. Kiểm thử negative path và redaction regression

Mỗi secret field phải được test qua cả luồng bình thường lẫn lỗi:

| Luồng | Kích hoạt | Sink cần quét |
| --- | --- | --- |
| Login success | Password hợp lệ giả | Log, trace, response, metrics |
| Login failure | Password sai giả | Log, exception, rate-limit event |
| Password change | Current/new password giả | Log, audit, outbox, response |
| Password reset | Reset token giả | Queue, email test, log, trace |
| KDF error | Hasher ném exception | Error reporter, stack trace, log |
| DB error | Driver ném exception có parameter | SQL log, APM, app log |
| MFA failure | OTP giả | Event, trace, response |
| Session issuance error | Session store timeout | Log, queue, error reporter |
| Rate limit | Request bị chặn trước KDF | Metrics, response, log |
| Malformed input | Unicode/control/oversized input | Log, parser exception, response |

Một test chỉ kiểm tra login success sẽ bỏ sót nhiều rò rỉ xảy ra khi exception hoặc retry.

## 23. Property-based và fuzz testing

Fuzzing giúp tìm các đường serialize hoặc error handling bất ngờ. Dùng dữ liệu synthetic để tạo:

- Tên field lạ: passwd, credentialValue, nested auth.
- Unicode combining marks và invalid encoding.
- Chuỗi dài, null byte, control characters.
- JSON object lồng sâu hoặc array.
- Header có nhiều giá trị, cookie lặp.
- Exception message chứa marker.
- SQL error/parameter metadata giả.

Property cần giữ:

- Secret marker không xuất hiện trong output của sink cấm.
- Event an toàn vẫn giữ schema và correlation metadata.
- Không crash hoặc log toàn bộ input khi parser từ chối.
- Redaction hoạt động cho object lồng nhau theo allowlist.
- Không có truncation làm marker bị bỏ sót trong scanner.

Fuzz test phải giới hạn CPU/memory và không gửi dữ liệu tới production telemetry. Nếu redaction chỉ chạy ở một logger path, fuzz các fallback/error path riêng.

## 24. Static scanning và secret detection trong repository

Static scanning có thể tìm API key/token literal trong source, private key hoặc credential trong config, secret bị commit vào test fixture, logger.debug(request), HTTP/APM instrumentation capture body/header, Dockerfile/build script in environment variables và test snapshot chứa credential.

Nhưng static scanner có false positive và false negative:

- Secret giả trong documentation có thể bị cảnh báo.
- Secret được ghép runtime có thể không được nhận diện.
- Secret ở external CI setting hoặc vendor config có thể nằm ngoài repository.
- Tên biến an toàn không chứng minh giá trị không nhạy cảm.

Kết hợp **secret scanning, code review, dynamic canary test và cấu hình runtime audit**. Khi scanner phát hiện secret có vẻ thật, xử lý theo quy trình revoke/rotate; không copy secret vào issue hoặc chat để xác nhận.

## 25. Kiểm thử quyền đọc và retention của từng sink

Không chỉ kiểm tra secret có xuất hiện hay không. Cần kiểm tra ai có thể đọc dữ liệu và dữ liệu tồn tại bao lâu:

| Sink | Quyền cần xem xét | Kiểm soát |
| --- | --- | --- |
| Application logs | Developer, SRE, support, vendor | RBAC, redaction, audit, retention |
| APM/traces | Engineering, vendor support | Header/body filtering, access scope |
| Metrics | Nhiều nhóm vận hành | Label allowlist, không có identifiers nhạy cảm |
| Queue/dead-letter | Producer/consumer/operator | Topic ACL, TTL, payload minimization |
| Database/backup | DBA, cloud operator | DB grants, IAM, encryption, restore policy |
| CI artifact | Developer, CI admin, fork job | Secret isolation, artifact access/expiry |
| Crash dump | SRE/security/vendor | Encryption, approval, limited retention |
| Browser analytics | Product/marketing/vendor | Field masking, script review, consent/purpose |

Nếu một sink bắt buộc giữ dữ liệu nhạy cảm theo mục đích đã phê duyệt, ghi rõ **lý do, owner, access group, encryption, retention và audit**. Không gọi một sink là an toàn chỉ vì nó nằm trong mạng nội bộ.

## 26. Ví dụ Python: kiểm tra log capture không chứa canary

Ví dụ dùng pytest và caplog. Marker chỉ là dữ liệu giả trong test:

~~~python
import logging


def test_password_change_log_does_not_expose_password(caplog):
    canary = "TEST_ONLY_SECRET_7f3a91"
    account_ref = "hmac:v2:test-account"

    logger = logging.getLogger("identity.password")

    with caplog.at_level(logging.INFO, logger="identity.password"):
        # Hàm ứng dụng giả định chỉ log event đã allowlist.
        log_password_change_completed(
            logger=logger,
            account_ref=account_ref,
            outcome="success",
            # canary chỉ đi vào password-processing path,
            # không truyền vào logger.
            password_for_test=canary,
        )

    captured = caplog.text
    assert canary not in captured
    assert account_ref in captured
    assert "password_changed" in captured
~~~

Hàm log_password_change_completed là interface giả định; nó phải nhận dữ liệu event an toàn và không serialize tham số password. Nếu API thực tế không nhận password, test service layer bằng canary rồi kiểm tra log capture.

### Quét nhiều sink

~~~python
def assert_canaries_absent(canaries, sink_outputs):
    leaks = []
    for sink_name, output in sink_outputs.items():
        for marker_name, marker_value in canaries.items():
            if marker_value in output:
                leaks.append((sink_name, marker_name))
    assert not leaks, f"Secret canary found in forbidden sinks: {leaks}"


def test_auth_flow_has_no_secret_in_observability(
    login_flow_with_synthetic_canaries,
    captured_test_sinks,
):
    canaries = login_flow_with_synthetic_canaries()
    outputs = captured_test_sinks()
    assert_canaries_absent(canaries, outputs)
~~~

Trong production test harness, report chỉ nên nêu **sink và marker category**. Không in marker value hoặc toàn bộ output ra CI log.

## 27. Kiểm thử KDF error và secret exposure cùng lúc

Một exception trong password hashing có thể làm lộ password qua stack trace hoặc local variables. Test cần ép các lỗi:

- Password verifier parser từ chối format.
- KDF backend không khả dụng.
- Cost ngoài allowlist.
- Memory/resource limit.
- Pepper/KMS lookup thất bại.
- Database update conflict hoặc timeout.

Assertions:

1. Không cấp session khi verify/hash chưa hoàn tất.
2. Không lưu password plaintext hoặc verifier chưa hoàn chỉnh.
3. Error response không có stack trace hoặc secret.
4. App log/trace/APM không có canary.
5. Event nội bộ phân biệt credential integrity error, KDF unavailable và dependency error.
6. Retry không tạo nhiều side effect hoặc ghi secret vào dead-letter queue.

Không chuyển mọi exception thành invalid_credentials trong telemetry. Response công khai có thể chung để tránh account enumeration, nhưng nội bộ phải giữ error category chính xác.

## 28. Xử lý khi phát hiện secret đã bị lộ

Nếu canary hoặc secret thật xuất hiện trong sink:

1. **Xác định loại dữ liệu:** plaintext password, verifier, pepper, reset token, session token hay hạ tầng key?
2. **Khoanh vùng sink và thời gian:** log index, trace store, queue, backup, artifact, vendor và bản export.
3. **Hạn chế truy cập:** cô lập sink, thu hồi link chia sẻ, giảm quyền và bảo toàn chứng cứ cần thiết.
4. **Đánh giá khả năng sử dụng:** token còn hạn không, key còn active không, verifier có thể bị dò offline không?
5. **Rotate/revoke phù hợp:** reset password nếu plaintext bị lộ; revoke reset/session token; rotate pepper/key theo kế hoạch; không chỉ xóa log.
6. **Xử lý bản sao:** retention, replica, backup, dead-letter queue, archive và vendor copy.
7. **Thông báo/đánh giá nghĩa vụ:** theo incident policy và luật áp dụng.
8. **Sửa nguồn:** logger, middleware, instrumentation, schema hoặc quyền truy cập gây rò rỉ.
9. **Thêm regression test:** tái tạo lỗi bằng synthetic canary và kiểm tra tất cả sink liên quan.

### Hành động phụ thuộc loại secret

| Dữ liệu bị lộ | Hành động tham khảo |
| --- | --- |
| Password plaintext | Reset password, đánh giá reuse và session compromise |
| Password verifier | Đánh giá offline guessing, KDF strength và yêu cầu đổi password theo rủi ro |
| Pepper | Rotate theo quy trình key version; đánh giá verifier phụ thuộc pepper |
| Reset token | Revoke token/challenge, kiểm tra token đã được dùng chưa |
| Session/refresh token | Revoke session/token family và điều tra truy cập |
| MFA seed/recovery code | Re-enroll/revoke factor, phát hành recovery code mới |
| DB credential | Rotate identity/credential, review grants và truy cập |
| HMAC/signing key | Rotate key, xác định token/signature bị ảnh hưởng và migration |

**Xóa dòng log không đủ để xử lý sự cố** nếu dữ liệu đã được index, replicate, export hoặc tải xuống.

## 29. Checklist kiểm thử secret exposure

- [ ] Có inventory data flow và sink cho login, change, reset, MFA, KDF và session.
- [ ] Phân loại password plaintext, verifier, salt, pepper, reset/session token, MFA secret và DB credential.
- [ ] Dùng allowlist schema cho log/event; không serialize request hoặc credential object.
- [ ] Redact tại nguồn trước khi dữ liệu rời process.
- [ ] Dùng synthetic canary marker riêng cho password, verifier, token và key trong test.
- [ ] Test cả success, failure, validation, timeout, exception, retry và rate limit.
- [ ] Quét application logs, HTTP response/header/cookie, trace, APM, metrics và error reporting.
- [ ] Kiểm tra SQL query logs, bind parameters, audit table và DB export.
- [ ] Kiểm tra queue, outbox, retry/dead-letter và event replay.
- [ ] Kiểm tra cache, session store, browser storage, analytics và session replay.
- [ ] Kiểm tra backup, snapshot, replica, warehouse, support bundle và file export.
- [ ] Kiểm tra crash dump, heap dump, profiler và diagnostic bundle.
- [ ] Kiểm tra CI stdout/stderr, test report, snapshot, artifact, source map và build log.
- [ ] Kiểm tra environment variables, secret manager, Docker image và command arguments.
- [ ] Không ghi full password verifier chỉ vì salt không phải secret.
- [ ] Pepper và key material được quản lý ngoài DB, có scope/rotation/audit.
- [ ] Metrics label không chứa account identifier, password, token hoặc IP không cần thiết.
- [ ] Kiểm tra quyền đọc, retention, encryption và export của từng sink.
- [ ] Scanner test marker exact và encoding/serialization được biết, không giữ raw leak trong report.
- [ ] Test redaction cả nested object, exception, fallback logger và auto-instrumentation.
- [ ] Test KDF/DB/KMS/session dependency failures và fail-closed behavior.
- [ ] Có incident playbook cho password, verifier, token, pepper và infrastructure key exposure.
- [ ] Regression test chạy trong CI với fixture synthetic và artifact access/retention được giới hạn.

## 30. Câu hỏi tự kiểm tra

1. **Secret exposure khác password cracking thế nào?** Exposure là bí mật bị lộ tới sink/người không được phép; cracking là thử khôi phục password từ verifier.
2. **Vì sao full PHC string cần bảo vệ dù salt không phải bí mật?** Nó chứa verifier có thể bị dùng để dò password offline.
3. **Có nên log password plaintext để debug KDF?** Không; dùng synthetic canary và metadata operation.
4. **Allowlist logging có lợi gì so với denylist?** Chỉ field đã được duyệt mới được ghi; field mới không tự động lọt qua.
5. **Vì sao cần kiểm tra exception và stack trace?** Chúng có thể giữ request, local variables và SQL parameters.
6. **APM có thể làm lộ secret dù application logger đã redact không?** Có; auto-instrumentation có thể capture header/body/bind parameters riêng.
7. **Metric label có nên chứa email hoặc account ID?** Không mặc định; cardinality và privacy risk tăng cao.
8. **Synthetic canary dùng để làm gì?** Phát hiện giá trị giả có xuất hiện ở sink cấm mà không dùng credential thật.
9. **Tại sao không chỉ quét application log?** Secret có thể đi qua trace, queue, cache, backup, CI artifact hoặc vendor.
10. **Pepper nên nằm ở đâu?** Ngoài database verifier, trong secret manager/KMS với quyền và rotation phù hợp.
11. **Xóa log sau khi lộ token đã đủ chưa?** Không; phải revoke token và xử lý các bản sao.
12. **Có cần test cả password change thất bại không?** Có; exception/error path thường là nơi request body bị log.
13. **Có thể coi HMAC pseudonym là anonymous không?** Không tuyệt đối; người giữ key hoặc mapping có thể liên kết về account.
14. **Khi nào dùng crash dump trong kiểm thử?** Chỉ trong môi trường cô lập với synthetic data và quyền/retention được kiểm soát.
15. **Nếu verifier bị lộ, có luôn phải đổi mọi password không?** Quyết định dựa trên KDF, phạm vi, rủi ro và policy; verifier vẫn có nguy cơ dò offline.
16. **Nếu plaintext password bị lộ, chỉ tăng work factor có đủ không?** Không; cần reset password và xử lý session/reuse risk.
17. **Vì sao test marker không nên đi vào production telemetry?** Marker test cũng có thể tạo dữ liệu rác, cảnh báo giả và bản sao ngoài phạm vi.
18. **Kết quả test secret exposure tốt cần chứng minh điều gì?** Marker không xuất hiện ở mọi sink cấm đã inventory, event an toàn vẫn hữu ích, và quyền/retention của sink được kiểm soát.

**Ghi nhớ:** Test secret exposure phải theo dõi **password plaintext, password verifier, pepper, token và MFA secrets** qua toàn bộ data flow. Dùng **allowlist event, redaction tại nguồn và synthetic canary** để kiểm tra log, response, trace/APM, metrics, DB, queue, cache, backup, crash dump, browser và CI artifact. Kiểm tra cả success lẫn exception/retry path, quyền đọc và retention của từng sink. Nếu secret thật đã lộ, cần **revoke/rotate và xử lý các bản sao**, không chỉ xóa log. KDF mạnh bảo vệ verifier trước dò đoán; kiểm soát secret exposure bảo vệ bí mật khỏi bị sao chép ngay trong quá trình xử lý.
