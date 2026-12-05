# Che dữ liệu nhạy cảm trong log, trace và trang quản trị

> **Học phần:** DATA_CACHING · **Chương:** Bảo mật

Một hệ thống đào tạo dùng Spring Boot, Caffeine và Redis để tăng tốc truy vấn hồ sơ học viên. Nhóm phát triển đặt cache key `profile:{email}`, ghi log mỗi lần cache hit bằng `log.info("cache hit key={}", key)` và cho nhân viên hỗ trợ tìm kiếm Redis key trong trang quản trị. Khi điều tra lỗi, họ còn đính toàn bộ payload vào OpenTelemetry span. Hệ thống cache vẫn chạy đúng chức năng và có hit ratio rất cao; tuy nhiên **email, token, tiến độ học tập và nội dung riêng tư** đã bị sao chép sang log tập trung, hệ thống trace, bản xuất CSV và màn hình mà nhiều người không cần quyền xem dữ liệu gốc vẫn có thể truy cập.

**Che dữ liệu nhạy cảm** không chỉ là thay một chuỗi bằng `***` trong log. Đây là thiết kế xuyên suốt từ **nguồn dữ liệu → khóa cache/value → lớp quan sát → hệ lưu trữ log/trace → giao diện hỗ trợ/operations → export/audit**. Cách an toàn nhất là **không đưa dữ liệu nhạy cảm vào những kênh này khi không cần thiết**; masking/redaction là lớp phòng vệ bổ sung khi dữ liệu có khả năng xuất hiện.

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn mà vẫn giữ đúng đắn, độ mới và dung lượng: cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis và Spring Cache. Bài này tập trung vào **bảo vệ dữ liệu nhạy cảm khi quan sát và vận hành cache**, với ví dụ Java/Spring, Redis, Micrometer/OpenTelemetry, giao diện quản trị, kiểm thử và kịch bản ứng phó sự cố.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Xác định nơi **PII, thông tin xác thực, secrets và dữ liệu nghiệp vụ nhạy cảm** có thể xuất hiện trên đường cache.
2. Phân biệt **data minimization, masking, redaction, tokenization, pseudonymization, HMAC và encryption**; biết giới hạn của từng cách.
3. Thiết kế Redis/Caffeine cache key **không chứa email, token, số điện thoại hoặc tham số nhạy cảm ở dạng thô**.
4. Ghi structured logs bằng **allowlist field** thay vì log nguyên key/value/request/exception context.
5. Bảo vệ trace spans, events, baggage, metrics tags, exemplars và hệ thống thu thập quan sát.
6. Thiết kế giao diện quản trị cache chỉ trả **metadata đã phân quyền**, hạn chế lộ giá trị và chống export/screenshot vô ý.
7. Áp dụng **RBAC/ABAC, audit, time-limited access, TLS, retention** và kiểm soát truy vấn admin.
8. Xử lý an toàn lỗi Redis, serialization và invalidation mà vẫn giữ dữ liệu chẩn đoán cần thiết.
9. Viết test tự động phát hiện canary secrets/PII trong log, trace và API quản trị.
10. Xây runbook khi phát hiện dữ liệu đã lọt vào logs/traces và đưa redaction vào quy trình phát hành.

## 2. Vì sao cache khiến phạm vi lộ dữ liệu rộng hơn?

Cache thường chứa **bản sao** của dữ liệu nguồn, nhưng thêm các bề mặt quan sát mới:

~~~mermaid
flowchart LR
    Request["HTTP request/session"] --> App["Spring use case"]
    App --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["Database/authority"]
    App --> Log["App logs"]
    L1 --> Trace["Trace spans"]
    L2 --> Metrics["Metrics/cardinality"]
    L2 --> Admin["Cache admin UI/API"]
    Log --> LogStore["Log platform/backups"]
    Trace --> TraceStore["Tracing collector/storage"]
    Admin --> Export["CSV, screenshot, browser cache"]
~~~

Một tài khoản chỉ có quyền đọc metrics/logs có thể không có quyền đọc bảng `student_profiles`. Nếu ứng dụng log toàn JSON cache result, quyền đọc log **trở thành đường truy cập gián tiếp vào hồ sơ**. Tương tự, trang admin “chỉ để debug Redis” vẫn có thể là một **data access API** thực sự.

### 2.1. Tài sản cần bảo vệ

| Nhóm | Ví dụ trên nền tảng học | Hậu quả nếu lộ |
| --- | --- | --- |
| Định danh cá nhân | Email, điện thoại, họ tên, địa chỉ | Rò rỉ riêng tư, liên kết danh tính |
| Session/authentication | Access token, refresh token, session cookie, OTP | Chiếm quyền truy cập |
| Secrets hạ tầng | Redis password, TLS private key, DB URI kèm credential | Lateral movement, truy cập dữ liệu |
| Dữ liệu học tập riêng | Điểm số, hồ sơ tiến độ, chứng chỉ, lịch sử học | Xâm phạm quyền riêng tư |
| Dữ liệu tài chính | Hóa đơn, phương thức thanh toán, doanh thu theo user | Lộ thông tin kinh doanh/tài chính |
| Quyết định phân quyền | User–resource permission mapping | Suy luận quyền/tấn công mục tiêu |
| Cấu hình nội bộ | Feature flags, tenant tiers, rollout cohorts | Lộ kế hoạch, bypass logic |
| Metadata vận hành | Full cache keys, tenant IDs, resource IDs | Correlation, enumerate đối tượng |

**Mức độ nhạy cảm phụ thuộc ngữ cảnh.** Một courseId công khai có thể ít nhạy cảm; chính courseId đó gắn vào `myProgress:user123:course735` có thể tiết lộ một người tham gia khóa học cụ thể. Không gắn nhãn “an toàn” cho một field chỉ dựa trên tên của nó.

### 2.2. Những người có thể nhìn thấy dữ liệu

Hãy xem xét quyền của:

- Developer/QA xem application logs.
- SRE/operations đọc dashboards và Redis diagnostics.
- Support staff dùng admin UI.
- Bên thứ ba cung cấp logging/tracing/monitoring.
- Người có quyền tải export CSV hoặc đọc object storage lưu backup.
- Người có thể truy cập CI logs, exception tracker, support ticket và screenshot.

Không đồng nhất “được quyền vận hành hệ thống” với “được xem toàn bộ dữ liệu học viên”. Mọi kênh quan sát cần **least privilege** phù hợp mục đích.

## 3. Phân loại dữ liệu trước khi chọn cách che

Một chính sách đơn giản:

| Classification | Ví dụ | Log/trace mặc định | Admin UI |
| --- | --- | --- | --- |
| **Public** | Cache family name, operation, fixed status | Có nếu cần và giới hạn cardinality | Hiển thị |
| **Internal operational** | Tier, duration, payload bytes bucket, TTL range | Cho phép có kiểm soát | Hiển thị theo vai trò |
| **Sensitive identifier** | Subject ID, tenant ID, internal resource ID | Chỉ dạng opaque/HMAC hoặc theo quyền | Ẩn/giảm độ chi tiết theo role |
| **Personal data** | Email, tên, số điện thoại, điểm số | **Không log raw** | Chỉ trả trường được ủy quyền cho công việc |
| **Credential/secret** | Bearer token, Cookie, Redis password | **Không log, không export** | Không có nút xem raw |
| **Highly restricted** | Dữ liệu đặc biệt nhạy cảm, private key | Không vào kênh observability phổ thông | Bảo vệ ở hệ chuyên biệt |

Đây là **ví dụ khung phân loại kỹ thuật**, không phải bảng quy định pháp lý đầy đủ. Tổ chức phải áp classification và retention theo yêu cầu áp dụng, kèm security/privacy owner và quy trình review.

### 3.1. Phân loại cả metadata

Các string như:

~~~text
enrollment:user=alice@example.test:course=735
tenant=enterprise-x:billing:2026-12
permission:subject=123:resource=private-course-735
~~~

có thể lộ thông tin ngay trong **key**, dù cache value đã mã hóa. Redis keys thường hiện trong command traces, debug logs, admin search, diagnostic export và alert. Đừng chỉ bảo vệ value.

### 3.2. Nhãn dữ liệu theo nguồn

Có thể gắn metadata vào DTO/type:

~~~java
public record StudentProgress(
    String studentId,
    long courseId,
    int completionPercent,
    Instant lastActivityAt
) {}
~~~

Mọi field trên có thể trở nên nhạy cảm khi gắn với studentId. **Không dùng `toString()` của record** làm nội dung log mặc định. Trong Java, record thường sinh `toString()` chứa mọi component; khi field mới được thêm, log có thể vô tình lộ thêm thông tin mà không thay logging call.

### 3.3. Dữ liệu mang tính tổng hợp vẫn có thể tiết lộ

Nếu metric label là `userId=123` và value `courseCompletion=99`, đây không còn là dữ liệu vận hành tổng hợp. Ngay cả số lượng học viên của một nhóm cực nhỏ cũng có thể làm lộ thông tin khi kết hợp với dữ liệu bên ngoài. Cần xét re-identification ở cả log, metrics và export.

## 4. Nguyên tắc ưu tiên: không thu thập trước, che sau

~~~text
Tốt nhất:
  Không lấy/không ghi field không cần thiết.

Tiếp theo:
  Chỉ tạo allowlisted operational metadata.

Khi cần correlation:
  Dùng opaque internal reference/HMAC trong scope đã giới hạn.

Khi buộc phải trả personal data cho một tác vụ:
  Xác minh mục đích, quyền, bảo vệ đường truyền và audit.

Không an toàn:
  Log toàn object rồi hy vọng regex redactor bắt hết.
~~~

### 4.1. Data minimization

Khi debug cache miss, ta thường chỉ cần:

~~~json
{
  "event": "cache_lookup",
  "family": "studentProgressV4",
  "tier": "redis",
  "outcome": "MISS",
  "durationMs": 12,
  "payloadBytesBucket": "none",
  "correlationId": "req-opaque-1"
}
~~~

Không cần email, access token, full request URI, Redis value hoặc danh sách course học viên. Một event tối giản **vẫn giúp chẩn đoán** Redis chậm, miss rate cao và TTL bất thường.

### 4.2. Allowlist an toàn hơn denylist

Nếu logger serialize toàn bộ object rồi loại field `password` và `token`, ngày mai có field `apiCredential`, `billingAccount` hoặc nested `metadata.auth.bearer` sẽ lọt qua. **Allowlist** chỉ ghi những trường đã được phê duyệt; thêm field vào DTO sẽ không tự xuất hiện trong log.

### 4.3. Defense in depth

Kết hợp:

1. Không đưa raw data vào logging/tracing APIs.
2. Redaction ở logging encoder/collector cho sự cố ngoài ý muốn.
3. Hạn chế capture headers/body trong instrumentation.
4. RBAC, encryption, retention trên hệ quan sát.
5. Kiểm thử canary, kiểm tra dashboard/export và giám sát sự cố rò rỉ.

Không tin một filter regex duy nhất sẽ xử lý mọi encoding, nested JSON hoặc binary payload.

## 5. Chuỗi đường đi và điểm có thể rò rỉ

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Spring API
    participant L1 as Caffeine
    participant Redis as Redis
    participant Obs as Logs/Trace
    participant Admin as Admin UI
    U->>API: GET /api/me/progress (Cookie)
    API->>L1: lookup(identity scope)
    L1->>Redis: GET opaque key
    Redis-->>L1: versioned private DTO
    API->>Obs: event cache_lookup, tier, outcome, duration
    Admin->>API: Query cache metadata (RBAC)
    API-->>Admin: family, TTL bucket, size bucket, masked key alias
    API-->>U: Authenticated response, private/no-store
~~~

Đường hợp lệ ở sơ đồ cố tình **không chuyển** Cookie, raw identity, response body hoặc Redis value sang hệ quan sát/admin.

### 5.1. Rủi ro từ request trước khi vào cache

Một endpoint:

~~~http
GET /api/progress?studentEmail=learner@example.test HTTP/1.1
Authorization: Bearer [REDACTED]
~~~

có thể bị access log của web server/gateway ghi **full query string** trước khi application logger chạy. Việc sửa log trong Java không đủ nếu proxy, load balancer, CDN hoặc tracing agent đã thu URL raw. Cần chuẩn hóa đường truy cập, tránh đưa secret/PII vào URL và cấu hình redaction ở **tất cả** các lớp.

### 5.2. Rủi ro từ cache client

Redis commands, pipeline diagnostics, transaction logs và `toString()` của cache key/value có thể hiện ra khi bật debug level. Thường không nên mở debug toàn `org.springframework.data.redis` hoặc Redis client trong production chỉ để quan sát tỷ lệ hit; chọn metrics/structured events có scope.

### 5.3. Rủi ro từ collector

Collector có thể nhận full request header, span event hoặc exception stacktrace rồi forward tới nhiều backend (APM, error tracking, data lake). Redaction phải được áp dụng **trước khi dữ liệu rời trust boundary** khi có thể; filter tại dashboard chỉ che lúc xem, không xóa dữ liệu đã lưu.

## 6. Cache key không nên dùng PII hoặc credentials thô

Anti-pattern:

~~~java
String key = "student-progress:" + studentEmail + ":" + courseId;
log.debug("Redis GET {}", key);
~~~

Email trở thành dữ liệu có thể xuất hiện trong Redis, diagnostics và log. Cũng không dùng:

~~~text
session:Bearer eyJ...
user-token:refresh-secret...
cache:phone:+84...
invoice:person-name:...
~~~

Ngay cả khi Redis kết nối qua TLS, các key này vẫn có thể xuất hiện trong nội bộ và hệ quan sát.

### 6.1. Thiết kế key theo audience/scope

~~~text
student-progress:v4:tenantAlias=8f...:subjectAlias=5a...:course=735
~~~

Aliases nên là định danh opaque hoặc **HMAC có khóa bí mật** (khi cần tạo ổn định từ ID có thể đoán), với đúng domain separation/rotation. CourseId chỉ hiển thị nếu được đánh giá là không nhạy cảm trong namespace này; không mặc định mọi ID là public.

**Quan trọng:** key đã được HMAC vẫn cần **authorization, tenant isolation, TTL, invalidation và RBAC**. HMAC không làm cho value hay đường đọc trở nên public.

### 6.2. Hash thuần của email/số điện thoại có thể bị dò

~~~text
SHA256("learner@example.test")
~~~

không phải cách ẩn danh an toàn mặc định. Email, điện thoại và mã định danh có không gian đoán được; một người có thể hash danh sách ứng viên rồi so với giá trị trong log. **Plain hash là pseudonymization yếu đối với đầu vào dễ đoán.**

### 6.3. HMAC để tạo alias ổn định có khóa

Ví dụ Java:

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class KeyAlias {
    private final SecretKeySpec hmacKey;

    public KeyAlias(byte[] secretFromKmsOrSecretManager) {
        this.hmacKey = new SecretKeySpec(
            secretFromKmsOrSecretManager, "HmacSHA256");
    }

    public String forStudent(long tenantId, String studentId) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            String input = "student-progress:v4|tenant="
                + tenantId + "|subject=" + studentId;
            byte[] digest = mac.doFinal(
                input.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }
}
~~~

Đây là ví dụ kỹ thuật về **bí danh có khóa**; `secretFromKmsOrSecretManager` phải là key đủ entropy, được cấp quyền hẹp và quản lý rotation. Không đặt HMAC secret vào Java source, YAML public, log hoặc metric. Mỗi lần gọi tạo `Mac` mới để tránh dùng chung instance không thread-safe. Nếu dùng alias trong Redis keys, hãy tính cả **key version/rotation** và đảm bảo cache invalidation/lookup không bị mất liên kết sau khi đổi key.

### 6.4. Không tái sử dụng HMAC key trên mọi bề mặt

Nếu cùng alias ổn định được đưa vào Redis key, access logs, trace và support export, người có quyền xem nhiều hệ có thể **liên kết activity của cùng người**. Tách domain purpose, HMAC key/namespace và retention cho từng bề mặt:

~~~text
Redis internal subject alias:   HMAC(redis-key-domain, tenant|subject)
Support correlation alias:     HMAC(support-domain, tenant|subject)
Operational incident alias:    HMAC(incident-domain, tenant|subject|epoch)
~~~

Điều này giảm khả năng correlation chéo, nhưng không biến alias thành anonymous data theo mọi khung pháp lý. Nếu có đủ dữ liệu phụ trợ, re-identification vẫn là rủi ro.

### 6.5. Kiểm soát cardinality và tenant IDs

HMAC full digest trong **cache key** có thể chấp nhận theo nhu cầu, nhưng **không** đưa một alias per-user vào metric label — cardinality vẫn tăng như cũ dù đã che ID. Trong metrics, dùng cache family, operation, tier, status và kích thước buckets.

### 6.6. Key version migration

Khi rotate HMAC secret:

~~~text
v4 keys (old HMAC key) -> TTL hữu hạn, ngừng ghi
v5 keys (new HMAC key) -> read/write từ lúc cutover
~~~

Nếu cần dual-read để tránh cold-start, bảo đảm giới hạn thời gian, quyền và version compatibility; không dùng v4 mãi để “đỡ miss” nếu mục đích rotation là loại bỏ secret cũ. Đừng phát bản đồ alias cũ→mới ra log để debug.

## 7. Masking, redaction, tokenization và encryption khác nhau

| Biện pháp | Mục tiêu | Ví dụ hiển thị | Giới hạn |
| --- | --- | --- | --- |
| **Data minimization** | Không thu thập field thừa | Không log email | Cần thiết kế từ call-site |
| **Redaction** | Xóa hoàn toàn field trong output | `[REDACTED]` | Dữ liệu gốc có thể vẫn ở upstream/backup |
| **Masking** | Chỉ lộ một phần có chủ đích | `***@example.test` | Domain email có thể vẫn nhạy cảm |
| **Pseudonymization/HMAC** | Correlation bằng alias | `sub_opaque_...` | Alias vẫn có thể link theo scope |
| **Tokenization** | Thay value bằng token có mapping được kiểm soát | `tok_...` | Token vault/mapping là tài sản nhạy cảm |
| **Encryption** | Bảo vệ bytes at-rest/in-transit | Ciphertext | Decryption key/authorization phải đúng |
| **Access control** | Giới hạn ai được đọc | Role-based response | Không sửa log đã lộ |
| **Retention/deletion** | Giảm thời gian tồn tại | TTL log/traces | Backup và copies cần quản lý |

### 7.1. Masking không bảo đảm vô danh

`ng***@company.example` có thể vẫn cho phép suy ra danh tính trong một tổ chức nhỏ. Với trang support, việc hiển thị masked email chỉ hợp lý khi quyền và mục đích đã được xác định; nhiều màn hình **không cần hiển thị email nào cả**.

### 7.2. Mã hóa value không che tên key

~~~text
Redis key: student:alice@example.test:grades
Redis value: ENC[AES-GCM...]
~~~

Value được mã hóa nhưng key đã tiết lộ email và loại dữ liệu. Cần thiết kế key opaque, metadata tối thiểu và quyền Redis/admin đúng; encryption không thay data minimization.

### 7.3. Không log plaintext trước khi encrypt

Một serializer có thể log `objectMapper.writeValueAsString(value)` trước khi đưa vào AES-GCM, khiến dữ liệu vẫn lộ ở log. Kiểm tra thứ tự các bước ở instrumentation và exception handlers, không chỉ kiểm tra Redis bytes sau cùng.

### 7.4. Không tự triển khai “mã hóa” bằng Base64

`Base64.encode` và URL encoding chỉ chuyển biểu diễn, không bảo mật. Một người đọc log có thể decode ngay. Hash không có secret đối với input dễ đoán cũng không thay cho HMAC.

## 8. Structured logging với allowlist

Thay vì:

~~~java
log.info("Cache hit key={} value={}", cacheKey, cachedValue);
~~~

hãy ghi một sự kiện vận hành có cấu trúc:

~~~java
log.atInfo()
    .addKeyValue("event", "cache_lookup")
    .addKeyValue("cacheFamily", "studentProgressV4")
    .addKeyValue("tier", "redis")
    .addKeyValue("outcome", "HIT")
    .addKeyValue("durationMs", durationMillis)
    .addKeyValue("sizeBucket", "1-4KiB")
    .log("Cache lookup completed");
~~~

Ví dụ dùng **SLF4J fluent logging API** phù hợp với phiên bản có hỗ trợ. Encoder phải được cấu hình để xuất key-value pairs theo chuẩn tổ chức; một số cấu hình có thể không in chúng như bạn nghĩ. Đoạn code không log key, result body hoặc credential.

### 8.1. Log khi cache lỗi

~~~java
log.atWarn()
    .addKeyValue("event", "cache_error")
    .addKeyValue("cacheFamily", cacheFamily)
    .addKeyValue("operation", "GET")
    .addKeyValue("errorClass", classify(exception))
    .addKeyValue("fallback", "SOURCE_WITH_BULKHEAD")
    .log("Cache operation failed");
~~~

`classify(exception)` chỉ trả **một enum error class được cho phép**, chẳng hạn `TIMEOUT` hoặc `CONNECTION_REFUSED`, không trả raw exception message. Những message có thể chứa endpoint, key, URI có credentials hoặc payload đã serialize.

### 8.2. Không log stacktrace vào cùng event mặc định

~~~java
log.error("Failed cache key={} value={}", key, value, exception);
~~~

Stacktrace đôi khi cần để chẩn đoán, nhưng `exception.getMessage()` và cause chain có thể chứa raw SQL bind params, Redis command argument hoặc request URL. Dùng error fingerprint, sanitized exception class và trace ID ở log phổ thông; nếu cần stacktrace chi tiết, dùng **kênh được kiểm soát**, redaction, sampling và retention ngắn.

### 8.3. Không dùng DTO toString cho log

~~~java
log.debug("Cache result {}", studentProgress);
~~~

Với record hoặc Lombok `@Data`, `toString` có thể in toàn bộ fields. Có thể dùng `@ToString.Exclude` cho sensitive fields nhưng cách này là **phòng tuyến phụ**, không thay allowlist. Thêm field mới vẫn có thể thay hành vi serialization/logging.

### 8.4. Audit event khác debug event

Một admin đọc dữ liệu cache vì yêu cầu hỗ trợ có thể cần audit **ai, khi nào, hành động gì, ticket/purpose nào, scope nào**, nhưng audit **không cần giá trị cache nhạy cảm**. Không dùng audit log làm bản sao response body.

## 9. Bảo vệ log HTTP trước khi tới business service

Với caching, lỗi thường được chẩn đoán bằng request URLs, headers và response payload. Đây cũng là con đường rò rỉ:

~~~http
GET /api/cache/debug?key=student:learner@example.test HTTP/1.1
Authorization: Bearer [SECRET]
Cookie: SESSION=[SECRET]
X-Api-Key: [SECRET]
~~~

**Không log raw** `Authorization`, `Cookie`, `Set-Cookie`, `X-Api-Key`, credentials trong URL, request body chứa PII, hoặc response body cá nhân. Hạn chế tạo API nhận Redis key raw qua query string ngay từ đầu.

### 9.1. Dùng route template thay full URI

~~~text
Nên ghi:
  route=/api/tenants/{tenantId}/courses/{courseId}
  method=GET
  status=200
  durationMs=18

Không nên ghi:
  path=/api/tenants/17/courses/735?studentEmail=...&token=...
~~~

Route template là biểu diễn logic. Nếu framework không có template cho 404/unmatched routes, **đừng tự fallback sang raw URL có query**; dùng một nhãn `unmatched` hoặc normalized route class.

### 9.2. Request headers allowlist

Chỉ thu các headers đã chứng minh an toàn, như `Content-Type` ở dạng category giới hạn, user-agent family nếu thực sự cần và được phê duyệt, hoặc một correlation ID opaque đã validate. Thậm chí `User-Agent`/`Referer` có thể chứa nội dung độc hại/PII; không log toàn bộ tùy tiện. `Referer` có thể chứa query parameters nhạy cảm từ trang trước.

### 9.3. Response headers cũng có secrets

`Set-Cookie`, `Location` mang signed URL, CSP nonce, authentication challenges hoặc pre-signed download links có thể tiết lộ thông tin. Không dump toàn bộ response headers sau lỗi cache để “xem origin trả gì”.

### 9.4. Lớp gateway và edge

Application có thể log đúng nhưng API gateway/reverse proxy vẫn ghi raw URI. Cần inventory access log ở:

- Load balancer/CDN.
- API gateway, service mesh proxy.
- Spring server/access logs.
- Redis client instrumentation.
- APM/exception tracker.
- Job workers/queue consumers và batch refresh.

Một chính sách logging không thể coi là hoàn chỉnh nếu chỉ xem source code của một Java controller.

## 10. Correlation ID, MDC và context propagation

Muốn nối các log từ Caffeine L1, Redis L2 và database, ta cần correlation ID. **Correlation không đòi userId hoặc email**.

~~~text
traceId=6db...     requestId=req-opaque-...    cacheFamily=coursePublicV4
  -> l1 HIT / MISS
  -> redis HIT / TIMEOUT
  -> db fallback
~~~

### 10.1. Tạo và xác thực ID theo trust boundary

Nếu client gửi `X-Request-Id`, không dùng nguyên chuỗi tùy ý cho log mà không validate độ dài, ký tự và encoding. Một header có newline/control characters có thể gây log injection/giả mạo dòng log. Ưu tiên ID server-generated hoặc header được trusted gateway chuẩn hóa.

### 10.2. MDC có thể rò sang request khác

SLF4J MDC dựa vào context theo thread ở các implementation phổ biến. Với thread pool, nếu không xóa:

~~~java
MDC.put("requestId", safeRequestId);
try {
    handleRequest();
} finally {
    MDC.remove("requestId");
}
~~~

Một thread được tái sử dụng có thể để lẫn requestId/tenant metadata của request cũ nếu context không được dọn. Ví dụ chưa xử lý async/reactive propagation; với `CompletableFuture`, Reactor hoặc virtual threads, dùng integration được framework hỗ trợ và test context lifecycle, không tự giả định MDC tự truyền đúng.

### 10.3. Không lưu PII vào MDC

~~~java
// Anti-pattern:
MDC.put("email", principal.getEmail());
MDC.put("authorization", token);
~~~

MDC thường tự được chèn vào **mọi** log event của thread. Một field nhạy cảm ở đây có thể nhân lên hàng nghìn log entries, kể cả khi bản thân logger của cache dùng allowlist.

### 10.4. Thread context không thay quyền

Một `tenantAlias` trong MDC chỉ để correlate logs, không phải tenant ID được xác thực để kiểm tra quyền. Business code phải lấy security principal/request context đáng tin; không đọc lại giá trị từ MDC để cho phép truy cập cached DTO.

## 11. Spring Boot và Spring Security: log an toàn ngay từ boundary

Ở Spring Web MVC, có thể ghi **chỉ metadata cuối request** từ một filter/interceptor:

~~~java
@Component
public final class SafeRequestLogFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeRequestLogFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {
        long start = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
            log.atInfo()
                .addKeyValue("event", "http_completed")
                .addKeyValue("method", safeMethod(request.getMethod()))
                .addKeyValue("routeGroup", routeGroup(request))
                .addKeyValue("status", response.getStatus())
                .addKeyValue("durationMs", elapsedMs)
                .log("Request completed");
        }
    }
}
~~~

Code này là **khung minh họa**, cần imports, implementation `safeMethod` và `routeGroup` từ bảng route cho phép đã được định nghĩa; không dùng `request.getRequestURI()` trực tiếp làm fallback của `routeGroup`. Khi log trong filter, handler mapping có thể chưa sẵn có với mọi request; cách an toàn là dùng **mapping/allowlist cố định**, không tự lấy raw path.

### 11.1. Không bật body logging đại trà

`CommonsRequestLoggingFilter` hoặc wrapper đọc body, debug logging middleware và HTTP client wire logs có thể ghi JSON đầu vào gồm credentials/PII. Nếu dùng cho một endpoint có yêu cầu audit, phải giới hạn **route, environment, sample, schema allowlist và retention**; tắt capture trong production nếu không có quy trình phê duyệt riêng.

### 11.2. Error handler không in request body

~~~java
@RestControllerAdvice
final class ApiErrorHandler {
    @ExceptionHandler(SerializationException.class)
    ResponseEntity<ProblemDetail> handle(SerializationException ex) {
        ProblemDetail p = ProblemDetail.forStatus(502);
        p.setTitle("Cache data could not be decoded");
        p.setDetail("Temporary backend error");
        // Không đưa ex.getMessage(), raw key hoặc value ra response.
        return ResponseEntity.status(502).body(p);
    }
}
~~~

Ví dụ cần định nghĩa `SerializationException` và phù hợp Spring version. Không trả stacktrace/raw Redis command trong HTTP problem detail hoặc trang lỗi. Phía server nên ghi **error class/fingerprint + traceId** được kiểm soát để hỗ trợ điều tra.

### 11.3. Spring Cache abstraction không tự làm log an toàn

`@Cacheable`, `@CacheEvict` và `RedisCacheManager` chỉ xử lý caching behavior; chúng không cấm app log key SpEL/parameter DTO. Một method key expression kiểu `key="#email"` vẫn có thể đưa email ra Redis. Cần review key generator, logging ở cache interceptor/custom wrapper và serializer.

### 11.4. Exception message có thể chứa giá trị

Một lỗi Jackson có thể chứa tên field, path lồng nhau, một phần input hoặc nội dung ứng dụng bổ sung; một lỗi Redis client có thể nhắc tới key/command. **Không mặc định exception message luôn an toàn**. Logging exception full stacktrace có thể cần kênh được giới hạn, nhưng nên tránh trong luồng log chung và test xem thư viện/version đang đưa gì vào error.

### 11.5. Spring CacheErrorHandler cũng nhận đối số nhạy cảm

Spring `CacheErrorHandler` có callback xử lý lỗi khi cache GET, PUT, EVICT và CLEAR. Chữ ký các callback có thể cung cấp `key`, `value` và `RuntimeException`. Vì vậy, một handler toàn cục dạng:

~~~java
// Anti-pattern: raw key có thể chứa email, value là DTO cá nhân.
log.warn("Cache failed, key={}, value={}", key, value, exception);
~~~

có thể biến sự cố Redis thành sự cố rò rỉ log. Thay vào đó, ghi `cacheFamily` đã cho phép, `operation`, `errorClass`, `durationBucket` và `traceId` an toàn. **Chính sách nuốt lỗi GET/PUT hay nổi lỗi EVICT** phải được thiết kế riêng theo tính đúng đắn/khả năng chịu lỗi; việc không log raw key/value không có nghĩa được bỏ qua lỗi invalidation làm dữ liệu quyền bị cũ.

## 12. Redis diagnostics: biết lệnh nào có thể tiết lộ dữ liệu

Redis admin commands và công cụ debug mang quyền truy cập cao. Bảng định hướng:

| Công cụ/lệnh | Rủi ro | Cách an toàn hơn |
| --- | --- | --- |
| `GET key`/`MGET` | Hiển thị raw cache value | UI chỉ metadata, không value |
| `SCAN` | Liệt kê key names có thể chứa PII | Quét theo namespace/ACL, giới hạn, trả alias |
| `KEYS pattern` | Trả cả loạt key, có thể ảnh hưởng hiệu năng | Tránh trên production; dùng index/generation |
| `MONITOR` | Stream Redis commands có thể chứa keys/values/secrets | Không bật tùy tiện trên production |
| `SLOWLOG GET` | Có thể chứa command arguments và key names | Giới hạn quyền, retention, xem đã redact chưa |
| `CLIENT LIST` | Metadata client/IP/name có thể nhạy cảm | Chỉ ops role và mục đích rõ |
| `MEMORY USAGE key` | Cần biết key; lộ identity qua tên | Tính size theo family/bucket |
| `TTL`/`PTTL` | TTL của một key | Dùng opaque key handle, không echo raw |
| `INFO` | Metrics và metadata máy chủ | Hạn chế quyền, không chia sẻ tùy tiện |
| `DUMP`/backup/RDB/AOF | Có thể chứa bytes của nhiều dữ liệu | Bảo vệ như dữ liệu nguồn, encryption/retention |

Đây là mô tả rủi ro, không phải chỉ dẫn chạy các lệnh đó trên production. Cơ chế hiển thị nội dung lệnh trong slowlog/debug có thể thay đổi theo phiên bản Redis/client; luôn kiểm tra công cụ đang dùng.

### 12.1. SCAN không làm key names an toàn

`SCAN` có thể hữu ích hơn `KEYS` cho việc liệt kê có giới hạn, nhưng nó **vẫn trả raw key names**. Một trang admin lấy output của SCAN rồi ẩn phần giữa bằng CSS vẫn đã gửi raw keys qua network tới browser. **Che ở backend trước khi serialize response**, và tốt hơn là không query raw key names nếu chỉ cần thống kê.

### 12.2. MONITOR là công cụ đặc biệt nhạy cảm

`MONITOR` có thể thể hiện luồng command đang chạy, ảnh hưởng tài nguyên và tiết lộ key/value theo command. Không bật để điều tra các vấn đề hit ratio thông thường. Chỉ dùng theo quy trình break-glass có owner, thời hạn, environment cô lập và giới hạn truy cập khi thật sự bắt buộc; ưu tiên metrics và sampling đã loại dữ liệu nhạy cảm.

### 12.3. AOF/RDB/backups vẫn chứa dữ liệu đã bị xóa khỏi cache

`DEL` key hoặc TTL expiry không làm mọi backup/snapshot/log cũ lập tức biến mất. Nếu cache từng chứa raw PII, cần xét retention, backup lifecycle, data-deletion process và key rotation. Đừng hứa “xóa Redis là xóa mọi bản sao”.

### 12.4. Key prefix không là cơ chế xác thực

`tenant:17:profile:...` giúp tổ chức namespace, không có nghĩa tenant 17 được phép GET mọi key có prefix đó. Redis ACL, network access và application authorization phải bảo vệ đường đọc; Redis ACL thường có thể giới hạn command/key pattern nhưng không hiểu toàn bộ business entitlement.

## 13. Metrics: không dùng PII làm labels

Một anti-pattern:

~~~java
Counter.builder("cache_hit_total")
    .tag("email", studentEmail)
    .tag("key", redisKey)
    .register(meterRegistry)
    .increment();
~~~

Nó vừa phát tán PII sang metrics backend, vừa làm **cardinality tăng theo số user/keys**. HMAC email vẫn tạo cardinality per-user — không giải quyết chi phí.

### 13.1. Labels nên dùng

~~~java
Counter.builder("cache_lookup_total")
    .description("Cache lookup outcomes")
    .tag("cache_family", "studentProgressV4")
    .tag("tier", "redis")
    .tag("outcome", "HIT")
    .register(meterRegistry)
    .increment();
~~~

`cache_family` là tên được phê duyệt; không dựng trực tiếp từ tenant/customer input. Có thể thêm `operation`, `error_class`, `region_class` hoặc `size_bucket` với **tập giá trị có giới hạn**.

### 13.2. Đặt policy cardinality

~~~text
Allowed:
  cache_family ∈ {coursePublic, studentProgress, catalog, queryPage}
  tier         ∈ {l1, l2}
  operation    ∈ {get, put, evict}
  outcome      ∈ {hit, miss, error, rejected}

Not allowed:
  raw cache key, email, access token, userId, courseId (per-event)
  query text, full URL, exception message as label
~~~

Một `courseId` có thể public, nhưng đưa hàng triệu courseId làm label vẫn gây metric cardinality cao; tiêu chí **privacy và performance** đều cần.

### 13.3. Histograms và exemplars

Histogram label buckets có thể hữu ích cho Redis RTT, cache payload size hoặc fallback duration. Một số hệ hiển thị **exemplars** liên kết metric với trace IDs; trace phải được sanitize, vì người có quyền xem metric có thể click sang trace chứa dữ liệu. Không cho rằng metric label an toàn đồng nghĩa trace liên kết an toàn.

### 13.4. Cache hit ratio cần phân biệt outcome

~~~text
HIT   = dữ liệu cache hợp lệ được dùng
MISS  = lookup thành công nhưng không có entry phù hợp
ERROR = cache GET thất bại
BYPASS = request cố ý bỏ cache theo policy
~~~

Không log raw key để phân biệt hit/miss; dùng family/tier/outcome và traceId opaque. Nếu Redis lỗi mà handler chuyển thành miss, vẫn cần metric `error` riêng.

## 14. Trace spans: thấy latency mà không thấy dữ liệu riêng

Một trace hợp lệ:

~~~text
Span: http GET /api/me/progress
  attributes:
    http.request.method = GET
    http.route = /api/me/progress
    cache.family = studentProgressV4
    cache.tier = redis
    cache.operation = get
    cache.result = hit
    cache.duration_ms = 7
  child: redis GET (without raw key/value)
  child: source query (when fallback)
~~~

Các attribute `cache.family`, `cache.tier`, `cache.result` là **tên minh họa do ứng dụng định nghĩa**, không khẳng định một semantic convention OpenTelemetry tiêu chuẩn cho mọi ngôn ngữ/agent. Kiểm tra semantic convention version thực tế khi triển khai.

### 14.1. Java OpenTelemetry example

~~~java
Span span = Span.current();
span.setAttribute("cache.family", "studentProgressV4");
span.setAttribute("cache.tier", "redis");
span.setAttribute("cache.operation", "get");
span.setAttribute("cache.result", "miss");
span.setAttribute("cache.duration_ms", 7L);
~~~

Code giả định `io.opentelemetry.api.trace.Span` được import và active span hiện diện. Không đặt `redis.key`, `cache.value`, `student.email` hoặc `authorization.token` vào attributes. Nếu cần trace theo một key hot, dùng **operation-level metadata** trước; user-specific correlation chỉ khi có lý do được phê duyệt, scope giới hạn và HMAC domain riêng.

### 14.2. Auto-instrumentation có thể thu nhiều hơn bạn nghĩ

Java agent/APM libraries có thể tự thu:

- HTTP request URLs, selected headers.
- Database statement text hoặc bind parameters nếu cấu hình cho phép.
- Redis command name/statement/arguments tùy client và version.
- Exception messages và stacktraces.
- Messaging attributes/baggage.

Không suy từ vài dòng `span.setAttribute` an toàn rằng **mọi child span đều an toàn**. Kiểm tra agent/version/configuration, thử bằng canary secret và inspect **traces đã xuất** ở collector/backend.

### 14.3. Không ghi SQL bind params vào span

~~~text
Sai: db.statement = SELECT ... WHERE email='learner@example.test'
Đúng hơn: db.operation=SELECT, db.query.name=loadStudentProgress
~~~

Ngay cả SQL với placeholder có thể tiết lộ tên bảng/column nhạy cảm và cấu trúc nội bộ. Với APM, cân nhắc lưu **query fingerprint/tên truy vấn** thay full text. Không đặt nguyên câu SQL nhạy cảm vào trace cho người không cần biết.

### 14.4. Span events và lỗi

~~~java
Span.current().addEvent("cache_fallback_started");
Span.current().setAttribute("cache.failure_class", "TIMEOUT");
~~~

Không tạo event message chứa `exception.getMessage()` hoặc Redis key raw. Một lệnh `recordException(ex)` theo instrumentation có thể thu exception message/stacktrace; chỉ dùng ở scope đã đánh giá/redact, hoặc emit sanitized error classification.

### 14.5. Tỷ lệ sampling không là biện pháp bảo mật

Giảm sampling từ 100% xuống 1% vẫn làm dữ liệu cá nhân xuất hiện trong 1% trace. Nếu một secret xuất hiện, **một mẫu duy nhất đã là rò rỉ**. Sampling hữu ích giảm volume, không thay redaction.

## 15. Baggage, context propagation và trace-linked data

OpenTelemetry baggage có thể được truyền qua boundaries trong các HTTP/messaging headers tùy propagators. Nếu đưa email/token/role đặc biệt vào baggage, chúng có nguy cơ lan đến nhiều dịch vụ, proxy và log khác.

### 15.1. Không đặt danh tính raw vào baggage

~~~text
Sai baggage:
  student.email = learner@example.test
  authorization = Bearer ...

Tốt hơn:
  không có user fields, chỉ trace context cần thiết
~~~

Nếu thật sự cần tenant cohort cho routing/tracing, chỉ dùng **trusted, canonical, non-sensitive class** và xác định rõ nơi được propagation. Không dùng baggage làm nguồn kiểm tra quyền.

### 15.2. Trace ID là correlation, không phải secret

TraceId thường được dùng để nối logs/spans. Nó **không phải credential** và không cấp quyền đọc trace. Tuy vậy, traceId trích dẫn trong support ticket có thể giúp tìm tới dữ liệu khác; cần RBAC cho tracing backend, retention và tránh đính URL trace công khai.

### 15.3. Không truyền user-provided span attributes một cách mù quáng

Một HTTP header `X-Debug-Note` có thể do attacker gửi và chứa PII, secrets hoặc control characters. Không copy header tùy ý vào span event, metric label hay log. Nếu cần debug flags, dùng allowlisted enum với validation và authorization.

### 15.4. Span links không thay bản đồ quyền

Một message consumer xử lý `CacheInvalidated` có thể link tới trace producer. Link cho phép điều tra propagation latency, nhưng không có nghĩa người xem consumer trace có quyền xem tất cả dữ liệu producer. Giữ span attributes ở mức operation/version/outcome, không gửi payload event vào link.

## 16. Collector và observability backend cũng phải được bảo vệ

~~~mermaid
flowchart TD
    App["Spring / Redis client / APM agent"] --> Sanitize["Sanitize at source"]
    Sanitize --> Collector["Collector processors: filter/transform"]
    Collector --> Storage["Trace/log/metrics storage"]
    Storage --> RBAC["RBAC dashboards/search/API"]
    RBAC --> Users["Ops / security / support"]
    Collector -.-> Alert["Leak detection & policy monitoring"]
~~~

**Redaction tại source** là ưu tiên. Collector filtering là tuyến bổ sung, vì secrets có thể đã đi qua network, buffer hoặc pipeline trước khi filter chạy. Một backend “ẩn field trên dashboard” không xóa raw value khỏi storage/search index.

### 16.1. Thiết kế pipeline bảo vệ

- Chỉ export các attributes/fields có allowlist.
- Tránh request/response body capture mặc định.
- Giới hạn độ dài string và kiểm soát ký tự điều khiển.
- Áp regex/classifier cho những trường có khả năng chứa secrets như second line.
- Thiết lập transport TLS, encryption at rest và secret management cho exporter.
- Giới hạn quyền query/exports và chặn public sharing link.
- Retention/backup/delete policy theo loại dữ liệu và quy định áp dụng.

### 16.2. Redaction ở collector không “chữa” log đã xuất

Nếu phiên bản app cũ đã gửi email vào log trong 7 ngày trước, bật filter hôm nay chỉ tác động log tương lai. Cần kế hoạch xử lý **index, bản sao, export, backup, object storage và dashboard cache** đã chứa dữ liệu.

### 16.3. Không trích raw secret trong ticket để chứng minh lỗi

Một incident ticket viết “token bị lộ là eyJ...” làm secret phát tán sang ticketing/email/chat. Dùng fingerprint đã được phê duyệt, timestamp, route family, traceId và mô tả field bị lộ; credential phải được rotate/revoke theo runbook mà không sao chép raw value.

### 16.4. Giữ báo lỗi hữu ích

Sanitization không đồng nghĩa “xóa hết thông tin”. Những field vận hành vẫn cần:

~~~text
cache.family, tier, operation, outcome, duration bucket
connection pool status, Redis cluster error class
serializer schema version, payload-size bucket
event ID dạng opaque, source revision, invalidation lag
traceId, request route template, service version
~~~

Kết hợp allowlist và error taxonomy để điều tra mà không cần raw key/value.

## 17. Trang quản trị cache là một giao diện truy cập dữ liệu

Một trang `/admin/cache` thường có những chức năng hữu ích: thống kê hit/miss, Redis latency, số entry theo family, TTL, memory và một số thao tác invalidate. Nhưng khi hiển thị **raw keys hoặc values**, trang này trở thành một **data access surface** có thể nhìn thấy dữ liệu user mà người hỗ trợ không được ủy quyền xem trực tiếp.

### 17.1. Mức hiển thị ưu tiên

| Cấp | Được hiển thị | Không nên hiển thị |
| --- | --- | --- |
| Tổng quan (default) | Cache family, tier, hit/miss, p95, error rate, memory | Key/value cụ thể |
| Chẩn đoán theo nhóm | TTL buckets, payload size buckets, namespace revision, sample counts | PII/token/raw JSON |
| Truy vấn metadata có kiểm soát | Opaque handle, TTL, size, schema version, state | Raw key nếu chứa identifier |
| Break-glass đặc biệt | Chỉ những field đã duyệt theo mục đích và thời hạn | Mặc định không mở raw secrets/credentials |

Không nhất thiết cung cấp chức năng “Xem value” trong giao diện cache. Khi support cần xem một phần hồ sơ, nên dùng **ứng dụng nghiệp vụ có phân quyền theo đối tượng**, có audit và masking phù hợp, thay vì đọc thẳng Redis bytes.

### 17.2. Thiết kế màn hình metadata-only

~~~text
Cache diagnostics — tenant scope: [authorized tenant]

Family             Tier    Hit %   Errors   TTL buckets    Size buckets
studentProgressV4  Redis   92.3    0.1%     0-30s/30-60s   1-4KiB
coursePublicV4     Caff.   98.1    0.0%     0-10s/10-60s   <1KiB

Selected sample (opaque diagnostic handle):
  cacheFamily: studentProgressV4
  state: PRESENT
  ttlRemainingBucket: 30-60s
  payloadSizeBucket: 1-4KiB
  schemaVersion: 4
  sourceRevision: 43

No raw key or value displayed.
~~~

Số liệu trên là ví dụ. Một sample handle không nên cho phép client suy ngược raw cache key; tạo handle server-side theo phiên hỗ trợ, TTL ngắn và scope quyền. Không đưa toàn Redis key vào DOM rồi chỉ che bằng CSS.

### 17.3. Metadata cũng có thể nhạy cảm

TTL thấp của một key permission cụ thể, số lượng invoice cache trong một tenant nhỏ hoặc thời điểm revoke token có thể tiết lộ hoạt động. Trang metadata phải kiểm tra **tenant/region scope** và có thể chỉ trả **dữ liệu tổng hợp theo ngưỡng**, không cho liệt kê từng key nếu không có mục đích hợp lệ.

## 18. RBAC/ABAC cho chức năng quản trị

Một role `ADMIN` đơn lẻ thường quá rộng. Phân tách:

| Capability | Ví dụ vai trò | Quyền |
| --- | --- | --- |
| `CACHE_METRICS_READ` | SRE/support tier 1 | Xem aggregation không PII |
| `CACHE_METADATA_READ` | SRE được duyệt | Xem metadata trong scope |
| `CACHE_INVALIDATE_SCOPED` | On-call có ticket | Invalidate một family/scope |
| `CACHE_EXPORT_AGGREGATES` | Operations analytics | Export tổng hợp có giới hạn |
| `CACHE_DEBUG_BREAK_GLASS` | Security+on-call phê duyệt | Hành động chẩn đoán đặc biệt, thời hạn ngắn |
| `CACHE_ADMIN_POLICY_EDIT` | Infra owner | Đổi TTL/limit theo quy trình |

Quyền phải kiểm tra **ở backend API**, không chỉ ẩn nút bằng frontend. Một người có thể gọi HTTP endpoint trực tiếp dù UI không hiển thị nút.

### 18.1. Tenant, region, purpose và time window

Ngoài vai trò, có thể cần ABAC:

~~~text
allow(action, actor, target):
  actor authenticated
  AND actor has specific capability
  AND target.tenant belongs to actor.authorizedTenants
  AND target.region is permitted
  AND purpose/ticket is approved where required
  AND temporary access has not expired
~~~

Đây là **pseudocode chính sách**, không phải rule engine hoàn chỉnh. Không lấy `target.tenant` từ query string rồi tin rằng caller có quyền. Scope phải được xác minh dựa trên authenticated principal và entitlement authority.

### 18.2. Truy cập rộng trong sự cố phải là ngoại lệ

Break-glass:

- Cần ticket/incident, lý do rõ, approver và thời hạn.
- Có thể yêu cầu MFA/step-up authentication.
- Ghi audit hành động, **không ghi raw secret được xem**.
- Hết hiệu lực tự động và được review sau sự cố.
- Không mở mặc định khả năng `GET any key` chỉ vì nhân viên là SRE.

Không dùng quyền break-glass để lách yêu cầu consent/retention hay truy cập dữ liệu ngoài phạm vi công việc.

## 19. Spring Security cho API quản trị cache

Ví dụ endpoint chỉ trả **số liệu tổng hợp**:

~~~java
@RestController
@RequestMapping("/admin/cache")
public final class CacheAdminController {
    private final CacheOpsQueryService queryService;

    public CacheAdminController(CacheOpsQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/summary")
    @PreAuthorize("hasAuthority('CACHE_METRICS_READ')")
    public ResponseEntity<CacheSummaryDto> summary(
            Authentication authentication) {
        CacheSummaryDto dto =
            queryService.summaryForAuthorizedScope(authentication);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(dto);
    }
}
~~~

`CacheOpsQueryService` và `CacheSummaryDto` là types cần được định nghĩa, không được trả raw keys/value trong DTO. `@PreAuthorize` cần Spring Method Security được bật đúng; nếu security configuration không kích hoạt method interception, annotation không cung cấp bảo vệ. Test endpoint qua security filter chain và API gateway thật.

### 19.1. Phân quyền đối tượng theo từng request

Một `@PreAuthorize` cho capability không tự chứng minh có quyền xem **tenant 17**. Khi thêm endpoint `/admin/cache/tenants/{tenantId}`, service phải kiểm tra tenant-level authorization, region và purpose. Không tra Redis key rồi mới kiểm tra quyền; làm vậy có thể tiết lộ sự tồn tại của key qua timing/status.

### 19.2. Header bảo vệ HTTP cache của trang admin

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json
~~~

`private, no-store` giúp hạn chế lưu trong HTTP caches tuân thủ. Nó **không tự xóa** Service Worker Cache Storage, frontend state, screenshot hoặc lịch sử export; phải xử lý chúng riêng. Không đặt `public, max-age` trên response admin chỉ vì đó là GET.

### 19.3. Tính năng invalidate phải dùng POST/DELETE có bảo vệ

Không tạo GET `/admin/cache/clearAll` có side effect. Với cookie-authenticated admin UI, cần CSRF protection phù hợp, authentication/authorization, rate limits, confirmation và audit. Tránh cho phép query pattern tùy ý kiểu `*` để xóa toàn Redis.

### 19.4. Không trả stacktrace cho caller

Nếu Redis timeout hoặc key decode lỗi, trả problem response đã sanitize với request/incident reference, không trả tên key chứa PII, Redis host/port nội bộ hoặc serialized value. Error details cho SRE nằm ở kênh quan sát đã có quyền.

## 20. Mẫu API metadata an toàn và điều không nên làm

Một DTO hợp lý:

~~~java
public record CacheEntryMetadataDto(
    String diagnosticHandle,
    String cacheFamily,
    String tier,
    String state,
    String ttlBucket,
    String payloadSizeBucket,
    int schemaVersion
) {}
~~~

Không có `String rawKey`, `Object rawValue` hoặc `String serializedJson`. **DTO là allowlist.**

### 20.1. Diagnostic handle: không phải mật khẩu, cũng không phải ID công khai

~~~text
server:
  handle = unpredictable random token
  map handle -> authorized cache operation context
  TTL = short, bound to actor/session/ticket

client:
  receive handle and metadata only
  cannot convert handle to arbitrary Redis key
~~~

Nếu handle cho phép xóa hoặc đọc metadata, nó là **capability-like reference** cần bảo vệ khỏi leakage/replay. Không gửi trong URL/query string nếu access logs sẽ lưu, không dùng handle làm ủy quyền duy nhất; **mỗi lần sử dụng vẫn phải xác minh actor và scope**.

### 20.2. Không chấp nhận raw Redis key do client gửi

Anti-pattern:

~~~java
@GetMapping("/entry")
public String get(@RequestParam String redisKey) {
    return stringRedisTemplate.opsForValue().get(redisKey);
}
~~~

Endpoint này cho phép enumerate/cache dump và dễ làm lộ dữ liệu giữa tenants. Thêm `@PreAuthorize("hasRole('ADMIN')")` **chưa đủ** nếu ADMIN không được xem dữ liệu cá nhân. Không cung cấp endpoint tổng quát kiểu này cho support.

### 20.3. Server-side mapping tránh trả raw key

Thay:

~~~text
Client: chọn "studentProgressV4" và authorized tenant
Server: verify capability, enforce scope
Server: query aggregate Redis/client metrics có giới hạn
Server: create opaque handle nếu cần kiểm tra một sample
Server: return metadata DTO, never raw value
~~~

Nếu không có index an toàn, đừng tự thêm một `SCAN MATCH *` trên mọi lần tải trang. Cache admin UI cần thiết kế khả năng **phục vụ metadata** mà không tạo workload mới nguy hiểm.

### 20.4. Key prefix query không thay access control

Một actor được phép hỗ trợ tenant A không được nhập `tenant=B` rồi tìm keys. API phải chọn scope từ chính sách/entitlements, không tin prefix do client khai báo. Ngay cả khi chỉ trả “exists/not exists”, điều đó có thể tiết lộ sự tồn tại tài khoản.

## 21. XSS, browser state và export từ trang quản trị

Giao diện quản trị có thể biến dữ liệu Redis thành **nội dung HTML**, CSV hoặc JSON download. Điều này tạo các đường tấn công/rò rỉ khác ngoài permission.

### 21.1. Không render raw key/value bằng innerHTML

Một cache key hoặc value có thể chứa nội dung do người dùng điều khiển:

~~~text
<img src=x onerror=alert(1)>
~~~

Đây là một **chuỗi minh họa payload XSS** chứ không phải giá trị cần chạy. Nếu UI dùng DOM injection không escape, nó có thể thực thi script trong phiên admin. **Server-side allowlist/metadata-only + auto-escaping frontend + CSP** là defense in depth. Không dùng `dangerouslySetInnerHTML` cho dữ liệu chưa được tin cậy.

### 21.2. Content Security Policy không thay escaping

CSP có thể giảm tác động một số XSS nhưng không biến HTML injection thành an toàn. Dùng HTML/text escaping phù hợp theo context (text, attribute, URL, JS), tránh đưa Redis value vào DOM và không cho phép arbitrary HTML từ cache vào trang admin.

### 21.3. CSV formula injection

Nếu export raw key bắt đầu bằng `=`, `+`, `-` hoặc `@`, spreadsheet application có thể diễn giải như formula trong một số bối cảnh. Đối với exports được phép, cần **CSV injection mitigation**, field allowlist, output encoding và test trên viewer được hỗ trợ. An toàn hơn là **chỉ export số liệu tổng hợp**, không export raw key/value.

### 21.4. Ảnh chụp, clipboard và browser autofill

Một nút “Copy raw value” có thể đưa personal data vào clipboard, ticket, email hoặc chat. Tránh thêm tính năng này vì tiện; nếu có nhu cầu thực sự được duyệt, phải xem nó là **data export có audit, scope và retention**. Không giữ token/PII trong browser localStorage để tiện khi support chuyển tab.

### 21.5. Service Worker/offline cache

Một PWA admin sử dụng cache-first trên mọi GET có thể giữ response của người quản trị A trong Cache Storage và làm người B xem lại sau đổi tài khoản. Không áp offline caching chung cho admin APIs; logout/account switch phải xóa state/cache liên quan, đồng thời backend vẫn xác minh quyền trên mọi request.

## 22. Audit: ghi hành động, không ghi payload

Một audit event có thể có:

~~~json
{
  "event": "cache_admin_metadata_viewed",
  "actorRef": "staff-opaque-42",
  "capability": "CACHE_METADATA_READ",
  "cacheFamily": "studentProgressV4",
  "scopeClass": "approved-tenant",
  "purposeRef": "INC-2026-0007",
  "outcome": "ALLOW",
  "occurredAt": "2026-12-05T09:00:00Z"
}
~~~

`actorRef` nên là định danh staff nội bộ có quyền truy cập được kiểm soát hoặc alias theo audit domain; audit có thể cần truy vết cá nhân người thực hiện theo chính sách tổ chức. Không log raw Redis value, cache key chứa PII hay API token.

### 22.1. Log cả denial và thay đổi

~~~text
cache_admin_access_denied
cache_admin_metadata_viewed
cache_admin_scoped_invalidation_requested
cache_admin_scoped_invalidation_completed
cache_admin_export_approved
cache_admin_export_denied
cache_admin_break_glass_started
cache_admin_break_glass_expired
~~~

Tùy threat model, không log các tham số bị từ chối nếu chứa sensitive key raw. Dùng error class/normalized scope, không copy nguyên HTTP request vào audit.

### 22.2. Audit tamper resistance và retention

Audit logs cần có quyền ghi/xóa riêng, đồng bộ thời gian, phát hiện can thiệp, retention phù hợp và quy trình truy cập của security/compliance. Một người được phép xem metrics không nhất thiết được xóa lịch sử hành động admin.

### 22.3. Hạn chế mức chi tiết để tránh self-leak

Audit record “staff X xem bản ghi email=learner@example.test” có thể tiết lộ email cho mọi người đọc audit. Nên mô tả mục đích/opaque object reference, và chỉ cho người điều tra có quyền truy đến dữ liệu gốc khi cần.

## 23. Quản trị thao tác invalidation mà không lộ key

Một trang cache admin vẫn có thể cung cấp invalidate theo **mục đích nghiệp vụ**, thay vì yêu cầu raw Redis key:

~~~text
POST /admin/cache/invalidate-course-public
body: { "tenantScopeId": "authorized-scope-handle",
        "courseId": 735,
        "reasonCode": "PUBLISH_CORRECTION" }
~~~

Endpoint cần:

- Xác thực admin và authorization cho đúng tenant/course/action.
- Validation và scope giới hạn, tránh wildcard tùy ý.
- Idempotency khi request retry.
- Audit operation với reason code/ticket.
- After-commit/event protocol nếu invalidation liên quan thay đổi DB.
- Rate limit và load-shedding để tránh invalidation storm.

Không đưa Redis raw key hoặc value ra client chỉ để thực hiện `DEL`. Backend có thể xác định cache namespace/key bằng **key factory đã review**.

### 23.1. Preview trước khi invalidate

Nếu admin muốn xem “sẽ ảnh hưởng bao nhiêu entries”, trả **estimated count bucket hoặc scope description**, không dump mọi keys. Một wildcard invalidation có thể ảnh hưởng nhiều tenants hoặc session keys — phải được chặn bởi policy; không tạo “clear all Redis” chỉ vì lỗi cache nhỏ.

### 23.2. Chú ý race và stale fill

Ngay cả khi `DEL` thành công, loader đã đọc source cũ có thể `PUT` lại stale value; dùng version/generation fencing phù hợp. Bảo mật không dừng ở việc không in raw key — một cached permission stale có thể cho phép đọc dữ liệu trái quyền.

### 23.3. Hiển thị kết quả trung thực

Đừng trả UI message “Đã xóa khỏi toàn bộ hệ thống” nếu chỉ xóa key Redis L2 và Caffeine L1 ở các JVM khác chưa nhận event. Hiển thị trạng thái queued/applied/propagating dựa trên hệ đã đo, và có runbook khi invalidation failed.

## 24. Retention, truy cập bên thứ ba và vòng đời bản sao

Đường cache tăng tốc có TTL 120 giây **không có nghĩa** log/trace ghi value có TTL 120 giây. Logs có thể được giữ hàng tháng, snapshots/exports nằm trong object storage lâu hơn. Nếu token bị ghi vào một log event, log retention của hệ quan sát là một vấn đề bảo mật độc lập.

### 24.1. Tách retention theo loại

| Bề mặt | Cần xác định | Rủi ro |
| --- | --- | --- |
| Redis data cache | TTL/eviction, backups | PII vẫn tồn tại trong snapshot |
| Caffeine | Heap/GC, core dumps | Memory dump có private DTO |
| Application logs | Event retention, indexes, export | Raw token/PII nếu cấu hình sai |
| Tracing | Span retention/sampling, exception attrs | Trace liên kết tài khoản |
| Metrics | Label retention, exemplars | High-cardinality identifiers |
| Admin exports | File ownership, expiry, download ACL | CSV chứa dữ liệu ngoài scope |
| Support tickets | Attachment retention | Screenshots/logs bị copy |
| Backups/archive | Restore tests, deletion/rotation | Bản cũ còn dù live data đã xóa |

Chọn retention theo mục đích, yêu cầu pháp lý/tuân thủ và quyền chủ thể dữ liệu áp dụng; tránh đồng nhất TTL của cache với chính sách lưu trữ observability.

### 24.2. Dữ liệu đã ghi ra ngoài thì khó thu hồi

Xóa một log event ở index hiện tại không chắc xóa bản export trước đó, backup, bản chuyển tiếp sang vendor hay screenshot. Vì vậy **không ghi raw secret từ đầu** mang lại lợi ích lớn hơn cố “xóa sạch” sau sự cố.

### 24.3. Quyền của vendor

Khi gửi traces/logs tới APM/observability vendor, cần xác định nơi lưu trữ, quyền xử lý, transport encryption, access policies, retention, delete/export controls và data processing agreement khi áp dụng. Không giả định “đây chỉ là telemetry” nên không chứa dữ liệu cá nhân.

### 24.4. Core dumps và profiling

Heap dumps có thể chứa **Caffeine cached DTO**, tokens và runtime secrets. Chúng cần ACL, encryption, thời hạn, hạn chế chuyển cho bên ngoài. Một heap dump production không nên được đính vào ticket công khai. Profiling/diagnostics cũng cần review vì có thể chứa identifiers từ stack/allocations.

## 25. Kiểm thử “không lộ dữ liệu” phải thực hiện ở đầu ra thực

Một unit test gọi `redact(email)` rồi thấy `***` chưa đủ. Dữ liệu có thể thoát ra **trước khi redactor được gọi** hoặc qua logger/agent khác. Nên dùng test canary có giá trị **giả, độc nhất và an toàn**, kiểm tra đầu ra của toàn bộ những sink được hỗ trợ.

### 25.1. Canary identifiers

~~~text
FAKE_EMAIL = canary-learner-27@example.invalid
FAKE_ACCESS_TOKEN = FAKE_BEARER_TOKEN_NO_PRIVILEGE_27_XYZ
FAKE_PHONE = +999000000000
FAKE_CACHE_VALUE = PRIVATE_PROGRESS_CANARY_27
FAKE_TENANT = sample-tenant-27
~~~

Các chuỗi này **không phải credentials thật**; miền `example.invalid` được dùng để minh họa tên không hợp lệ công khai. Nếu kiểm thử trong một hệ thật, tạo synthetic users và dữ liệu giả được phép, không lấy một tài khoản production làm canary.

### 25.2. Những đường cần chụp kiểm thử

~~~mermaid
flowchart TD
    Test["Synthetic cache operation"] --> App["Spring app"]
    App --> Logs["Capture application logs"]
    App --> Traces["In-memory tracing exporter"]
    App --> Metrics["MeterRegistry test"]
    App --> Admin["MockMvc/API test"]
    App --> Redis["Test Redis/diagnostics"]
    Logs --> Scan["Assert: no forbidden canaries"]
    Traces --> Scan
    Metrics --> Scan
    Admin --> Scan
    Redis --> Scan
~~~

Không cần **tự động dump Redis value** trong test production; môi trường test biệt lập có thể kiểm tra key format/ciphertext schema. Mục đích là chắc chắn dữ liệu nhạy cảm không đi vào những output vốn không nên chứa nó.

### 25.3. Chỉ tìm chuỗi thô chưa đủ

Canary có thể xuất hiện dưới dạng URL-encoded, Base64, JSON-escaped, hex, uppercase/lowercase hoặc nested exception. Kết hợp:

- Kiểm tra **schema allowlist** của log/span/admin DTO.
- Tìm raw canary và các encoding phổ biến trong test output.
- Review các sink/agent mới khi nâng cấp dependencies.
- Kiểm tra collector pipeline đã export dữ liệu sau transform.
- Test cả success, miss, timeout, decode failure và exception.

Không tuyên bố một regex có thể chứng minh tuyệt đối không có rò rỉ. Cần kết hợp static review, schema enforcement và kiểm thử end-to-end.

## 26. Ví dụ kiểm thử bằng Java/Spring

### 26.1. Test projection allowlist

Một helper chỉ giữ các field được phép:

~~~java
public final class SafeCacheTelemetry {
    private static final Set<String> ALLOWED = Set.of(
        "event", "cacheFamily", "tier",
        "operation", "outcome", "durationMs", "sizeBucket");

    public static Map<String, Object> project(
            Map<String, Object> candidate) {
        Map<String, Object> out = new LinkedHashMap<>();
        ALLOWED.forEach(k -> {
            if (candidate.containsKey(k)) {
                out.put(k, candidate.get(k));
            }
        });
        return Map.copyOf(out);
    }
}
~~~

Đây là một **bộ lọc field-name**, chưa tự đủ: cần validate **kiểu dữ liệu và tập giá trị** của những field được giữ. Ví dụ một attacker có thể đặt email vào `cacheFamily` hoặc một exception string vào `outcome` nếu caller truyền raw input. Production implementation nên dùng typed enums/DTO và constraints, không cho ứng dụng gọi `project` với map tùy ý từ request.

### 26.2. Typed event an toàn hơn map bất kỳ

~~~java
public record CacheLookupEvent(
    CacheFamily family,
    CacheTier tier,
    CacheOutcome outcome,
    long durationMillis,
    PayloadSizeBucket sizeBucket
) {}

public enum CacheTier { L1, L2 }
public enum CacheOutcome { HIT, MISS, ERROR, BYPASS }
public enum PayloadSizeBucket { NONE, SMALL, MEDIUM, LARGE }
public enum CacheFamily {
    COURSE_PUBLIC_V4,
    STUDENT_PROGRESS_V4,
    CATEGORY_TREE_V4
}
~~~

Enums giới hạn cardinality và giảm khả năng truyền raw key/PII vào event. Nếu JSON encoder serialize record, hãy review **tên field** và đảm bảo không tự thêm request context/MDC nhạy cảm từ nơi khác.

### 26.3. JUnit test của projection

~~~java
@Test
void neverExportsUnknownFields() {
    Map<String, Object> candidate = Map.of(
        "event", "cache_lookup",
        "cacheFamily", "studentProgressV4",
        "tier", "redis",
        "outcome", "HIT",
        "email", "canary-learner-27@example.invalid",
        "redisKey", "student:canary-learner-27@example.invalid",
        "cacheValue", "PRIVATE_PROGRESS_CANARY_27");

    Map<String, Object> safe = SafeCacheTelemetry.project(candidate);

    assertEquals("HIT", safe.get("outcome"));
    assertFalse(safe.containsKey("email"));
    assertFalse(safe.containsKey("redisKey"));
    assertFalse(safe.containsKey("cacheValue"));
}
~~~

Ví dụ giả định JUnit 5 imports và helper phía trên. Test này chứng minh bộ lọc trường **trong phạm vi helper**, không chứng minh mọi HTTP/Redis log hoặc tracing agent đều không lấy dữ liệu.

### 26.4. Log appender integration test

Trong test Spring/Logback, có thể attach một `ListAppender` tạm vào logger mục tiêu rồi gọi use case với synthetic PII:

~~~text
1. Attach test appender vào logger của cache adapter.
2. Gọi cache GET với synthetic user và synthetic value.
3. Thu formatted message, structured key-value pairs, MDC
   và throwable info do encoder thực tế xuất.
4. Assert các canary strings không xuất hiện.
5. Detach appender trong finally để không ảnh hưởng test khác.
~~~

Chỉ đọc `ILoggingEvent.getFormattedMessage()` có thể bỏ sót `getKeyValuePairs()` hoặc exception proxy được JSON encoder thêm. Nên test **serialized event cuối cùng** với encoder cấu hình tương tự production.

### 26.5. OpenTelemetry in-memory exporter test

Một test tracing có thể cấu hình `InMemorySpanExporter`, gọi cache adapter, rồi inspect spans đã finish:

~~~text
Inspect:
  span name
  attributes
  events (event name + attributes)
  status/exception info
  links nếu có

Forbidden:
  raw user email
  raw Redis key/value
  Authorization/Cookie/Set-Cookie
  full query string có PII
~~~

Test manual spans **chưa đủ** nếu production có Java agent auto-instrumentation mà test không bật. Cần thêm e2e smoke test ở môi trường gần production với cùng agent/exporters/collector processors, sử dụng canary giả.

### 26.6. MockMvc test cho admin API

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CacheAdminSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void metadataSummaryRequiresCapability() throws Exception {
        mvc.perform(get("/admin/cache/summary")
                .with(user("operator")
                    .authorities(new SimpleGrantedAuthority(
                        "CACHE_METRICS_READ"))))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")))
            .andExpect(jsonPath("$.rawKey").doesNotExist())
            .andExpect(jsonPath("$.rawValue").doesNotExist());
    }
}
~~~

Đây là ví dụ cần Spring Security Test, JUnit 5, Hamcrest, JSONPath và bean fixture phù hợp. Trong test thực phải **assert nguyên response JSON schema có allowlist**, không chỉ hai tên field `rawKey/rawValue`, vì developer có thể vô tình đổi thành `key`, `serialized` hoặc `payload`. Thêm test user không có quyền được 403/redirect theo security contract, và test cross-tenant/region riêng.

### 26.7. Test HTML/CSV export

Một test frontend và API nên kiểm tra:

- Raw Redis key không xuất hiện trong HTML source, DOM attributes, network response hoặc hydration state.
- Masking không chỉ là CSS `display:none`.
- CSV chỉ gồm field allowlisted, không có raw token/user IDs, và chống formula injection.
- Admin APIs trả `Cache-Control: private, no-store`.
- Service Worker không cache response admin.
- Logout/account switch xóa frontend state và không cho xem dữ liệu admin cũ.

## 27. Ma trận kiểm thử rò rỉ cho toàn bộ pipeline

| Kịch bản | Dữ liệu kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Redis key generated from email | Synthetic email | Key chỉ chứa opaque alias/scope đúng |
| Plain hash dễ đoán | Email dictionary | Không coi SHA256 email là anonymous |
| HMAC rotation | Old/new HMAC keys | Không nhầm key cũ, không log mapping |
| Cache GET HIT | Private synthetic DTO | Log event không chứa DTO/toString |
| Cache MISS | Source query theo student ID | Log không lộ raw ID/SQL bind params |
| Redis timeout | Exception có key/host | Error class an toàn, không raw message |
| Jackson decode error | Payload giả có PII | Không dump input JSON vào log/trace |
| @Cacheable key SpEL | Email là tham số | Không tạo Redis raw-email key |
| Cache evict failure | Old/new tenant scope | Audit action, không log raw key |
| MDC cleanup | Hai requests cùng worker thread | Không lẫn tenant/email/context |
| Async propagation | CompletableFuture/Reactor | Không tự truyền sensitive MDC |
| HTTP access log | URL chứa fake email | Gateway/app không ghi full query |
| Auth headers | Fake Authorization/Cookie | Không xuất hiện trong sink nào |
| Response headers | Fake Set-Cookie/signed Location | Không ghi trong trace/error |
| Micrometer labels | Million distinct subjects simulated | Bounded family/tier/outcome labels |
| Trace Redis command | GET synthetic private key | Span không chứa key/value |
| OpenTelemetry baggage | Client gửi fake credential | Không propagated trong baggage |
| Auto-instrumentation | Java agent bật | Collector không giữ raw body/key |
| Exception recording | Runtime error message chứa canary | Không export raw exception data |
| Admin unauthorized | Support role thiếu capability | Backend từ chối |
| Admin cross tenant | Operator A hỏi tenant B | Không liệt kê/đếm nhạy cảm |
| Admin metadata response | Query summary/handle | Chỉ approved DTO fields |
| Admin HTML | Key có payload HTML | Không DOM XSS |
| Admin export | Key bắt đầu bằng formula | Không formula injection/raw key |
| Admin CSRF | POST invalidate từ site khác | Bị bảo vệ phù hợp |
| Cache clear operation | Large wildcard request | Validation/scope/rate-limit |
| Browser cache | Admin 200 response | private/no-store, không shared cache |
| Service Worker | Offline/admin GET | Không lưu admin data |
| Break-glass | Approved ticket và expiry | Có audit, tự hết quyền |
| Log vendor | Forwarding pipeline | TLS/RBAC, đúng region/retention |
| Retention change | Expired logs/trace exports | Xử lý copies/backup theo policy |
| Heap dump | Cached private DTO | Không phát tán sang support ticket |

### 27.1. Test theo contract, không chỉ string search

Nếu mọi test chỉ tìm email ở dạng thô, một base64-encoded token hoặc JSON escaped payload có thể lọt. Cần **schema tests**, canary variants và review instrumentation; đặc biệt test khi nâng cấp Spring Boot, Redis client, Logback encoder, Micrometer, OpenTelemetry Java agent/collector.

### 27.2. Test role không đủ nếu thiếu object scope

Một test `hasRole('ADMIN')` cho phép vào trang không chứng minh operator đúng tenant/region. Phải chạy:

~~~text
Operator A được scope tenant 17.
A xem tenant 17 -> chỉ metadata đã cho phép.
A xem tenant 18 -> DENIED, không lộ existence/size.
Unauthenticated -> DENIED.
Break-glass hết thời hạn -> DENIED.
~~~

### 27.3. Không dùng production secrets cho test

Canary tokens phải **giả và không có hiệu lực**; test production-like phải dùng test tenant/account được phép. Đừng copy access token thật vào ticket, script test, CI logs hoặc screenshot để chứng minh redactor có hoạt động.

## 28. Ứng phó khi đã phát hiện PII/token trong log hoặc trace

Giả sử synthetic monitor phát hiện các trường giống Bearer token trong trace của `/api/me/progress`. Có hai trách nhiệm: **ngăn phát tán tiếp** và **xử lý bản sao đã tồn tại**.

### 28.1. Phát hiện và khoanh vùng

~~~text
1. Báo sự cố cho security/privacy/incident owner.
2. Xác nhận loại field bị lộ bằng metadata an toàn;
   KHÔNG copy raw token vào ticket/chat.
3. Xác định nguồn:
   cache key, structured log, exception, APM agent, admin export?
4. Tìm các sink/forwarders/retention windows bị ảnh hưởng.
5. Áp temporary access restrictions lên log/trace nếu cần.
~~~

### 28.2. Dừng nguồn gây lộ

- Tắt payload/body/command capture sai bằng configuration phù hợp.
- Deploy allowlisted logging/tracing và kiểm thử canary.
- Tắt endpoint admin raw-value/debug nếu đang gây lộ.
- Nếu cần, cắt đường export/forwarding tới sink chưa được phê duyệt.
- Không làm mất toàn bộ audit evidence trước khi phối hợp với incident owner.

### 28.3. Credentials cần xử lý khác PII

Nếu có **credential còn hiệu lực** đã bị ghi vào nơi không kiểm soát, cần đánh giá và thực hiện **revoke/rotate** theo runbook; chỉ xóa log mà không xử lý credential có thể để lại rủi ro. Với PII, quy trình bao gồm privacy assessment, notification/deletion/retention nghĩa vụ áp dụng, không tự giả định mọi trường hợp có cùng thủ tục pháp lý.

### 28.4. Dọn bản sao có thể có

~~~text
Log index và object storage
Trace storage / APM / error tracker
Collector queues và retry buffers
Saved searches/dashboards/alerts
CSV export, emailed reports, support attachments
Backups theo lifecycle và legal hold policy
Browser/admin caches, screenshots nếu được quản lý
~~~

Việc xóa/phục hồi phải được làm theo quyền/quy trình phù hợp; không hứa mọi bản sao có thể bị xóa tức thì. Khi có legal hold hoặc yêu cầu lưu giữ bằng chứng, phối hợp với người chịu trách nhiệm thay vì tự xóa chứng cứ.

### 28.5. Đóng sự cố bằng test và prevention

Sau khi fix:

1. Reproduce bằng **synthetic canary**, không dùng dữ liệu thật.
2. Verify application logs và exported spans/metrics thực đã sạch.
3. Verify admin HTTP response, DOM, exports không có raw identifiers.
4. Review và cập nhật retention, RBAC, dashboards.
5. Thêm regression test vào CI/CD và kiểm tra future library upgrades.
6. Ghi postmortem/root cause và cải thiện data inventory.

Không kết luận sự cố đã đóng chỉ vì log ở một pod không còn chứa token; phải xác minh những sink khác và bản sao tồn tại.

## 29. Quy trình triển khai an toàn cho hệ cache có observability

### Pha A — inventory

Liệt kê các cache families:

~~~text
coursePublicV4
studentProgressV4
tenantConfigV3
permissionDecision
sessionState
queryPageV4
~~~

Với từng family, ghi **owner, dữ liệu/scope, key schema, serializer, TTL, authorization, log/trace instrumentation, admin exposure, retention**. Redis data cache public có thể được quan sát khác permission/session state.

### Pha B — thiết kế schema và policy

1. Chỉ cache đúng dữ liệu được phép, tránh đưa secret không cần thiết vào value.
2. Key có tenant/projection/schema, dùng opaque alias khi identifier nhạy cảm.
3. Log/trace event schemas dùng typed enums/allowlist; không truyền raw key/value.
4. Admin API chỉ trả metadata và tổng hợp, quyền theo capability+scope.
5. Retention/RBAC/transport protection cho collector, backend và exports.

### Pha C — test trước khi rollout

1. Chạy unit test sanitizer/typed telemetry event.
2. Integration test Redis GET, timeout, decode error, invalidation.
3. Chụp application logs với encoder thật và tracing với auto-agent config.
4. Test MockMvc/security và e2e admin UI cho từng role.
5. Kiểm tra logs/traces tại **backend cuối**, không chỉ stdout.
6. Simulate synthetic credentials/PII trong request, value và exception.

### Pha D — canary và rollback

Canary một tenant/route giả, bật sampling và giới hạn log level; so metrics latency, cardinality, parse error, RedactionFailed alerts và các ca rò rỉ. Có khả năng tắt debug capture/endpoint nhanh nếu phát hiện sai. Rollback code không được tự bật lại pipeline logging raw trước đó; giữ security configuration độc lập và có owner.

### Pha E — review định kỳ

Khi thêm cache family, DTO field, admin feature, Redis client version, Logback encoder hoặc OpenTelemetry agent, cần review **dữ liệu mới có thể xuất hiện ở đâu**, không chỉ test cache hit ratio. Bảo mật observability là yêu cầu phát triển liên tục, không phải checklist một lần.

## 30. Bài tập tình huống: Redis debug page gây lộ hồ sơ

Nền tảng học trực tuyến có:

- 12 Spring Boot instances, Caffeine L1 TTL 30 giây, Redis Cluster L2 TTL 120 giây.
- Cache `studentProgressV4` gồm các khóa theo user và course; cache `coursePublicV4` là dữ liệu công khai.
- `StudentProgress` có email, course ID, completion percent và thời điểm hoạt động.
- Trước đây key là `progress:{email}:{courseId}`, value là JSON.
- Redis client debug logger bật trong production khi điều tra timeout.
- `log.info("cache miss key={} value={}", key, progressDto)` ở một service.
- Auto-instrumentation bật capture URL có query và exception messages.
- Micrometer tag `userId` dùng để phân tích hit ratio của mỗi học viên.
- Trang `/admin/cache/entries?pattern=*` gọi Redis SCAN và trả key + value.
- Frontend ẩn email bằng CSS, nhưng JSON API vẫn trả email đầy đủ.
- Role `SUPPORT` có thể mở trang cache admin của **mọi tenant**.
- Một nhân viên export CSV danh sách keys và đính vào ticket hỗ trợ.
- Sau khi phát hiện, nhóm chỉ sửa CSS và đổi log message thành `"cache failed"` nhưng vẫn log exception object.

Security review phát hiện synthetic email và giả token xuất hiện ở Redis command trace, log, trace backend, metrics tags, admin HTTP response và CSV export.

### 30.1. Câu hỏi

1. Nêu ít nhất **tám đường rò rỉ** khác nhau trong kiến trúc này.
2. Vì sao chỉ thay text trong CSS không che dữ liệu khỏi người có access tới DevTools/API?
3. Vì sao `SHA256(email)` trong key vẫn chưa đủ che định danh dễ đoán?
4. Thiết kế key `studentProgressV5` thế nào để vẫn phân biệt tenant/user/course/schema nhưng không ghi raw email?
5. `HMAC(email)` có làm key thành public và cho phép bỏ authorization không?
6. Tạo một log event để đo Redis GET timeout mà không in key/value/exception message.
7. Những fields nào thích hợp cho Micrometer labels, fields nào phải loại bỏ?
8. Với OpenTelemetry, nên tắt/cấu hình lại những kiểu capture nào?
9. Vì sao trace sampling 1% không đủ giải quyết sự cố?
10. Giao diện cache admin nên trả DTO thế nào; quyền support có cần phân theo tenant/purpose không?
11. Khi support cần invalidate một cache entry, có cần truyền raw Redis key từ browser không?
12. Vì sao `Cache-Control: private, no-store` hữu ích nhưng không đủ bảo vệ frontend state/CSV?
13. Cần làm gì với logs/traces đã chứa dữ liệu và token có thể còn hiệu lực?
14. Đề xuất ít nhất **mười ca test**, **tám signal vận hành** và một kế hoạch rollback.

### 30.2. Gợi ý lời giải

**1.** Raw email trong Redis key; `toString()`/JSON result trong log; Redis command debug/SLOWLOG/diagnostics; full URI query trong access log/trace; exception message trong span/log; userId metric tags; admin JSON API trả raw key/value; CSV export và ticket; browser state/Service Worker; backups/tracing vendors là các đường bổ sung. Dữ liệu có thể lan rộng mà không cần một lỗi authorization ở database.

**2.** CSS chỉ thay cách **trình bày**, không thay bytes server gửi. Browser DevTools, network proxy, view-source, JS runtime và saved response vẫn có email. Phải loại field ở backend serializer/DTO và kiểm tra người gọi trước khi fetch metadata.

**3.** Email và điện thoại có thể bị đoán từ dictionary. Plain SHA256 không có secret nên attacker có thể hash ứng viên rồi so với các hashes trong logs. HMAC với key bí mật và domain separation giúp giảm nguy cơ đó, nhưng vẫn là alias có thể liên kết khi reuse và không tự ẩn danh hoàn toàn.

**4.** Ví dụ `student-progress:v5:tenantAlias=HMAC_T(tenant):subjectAlias=HMAC_S(tenant|student):courseAlias=opaqueId:rev=43`. Cần normalization, versioning, HMAC key rotation, sourceVersion/invalidation và business scope đúng; nếu courseId có thể tiết lộ riêng tư, encode thành opaque alias cùng purpose.

**5.** Không. HMAC chỉ hỗ trợ key alias. Giá trị vẫn là dữ liệu cá nhân; Redis client/admin có thể đọc value nếu có quyền; application phải xác minh tenant, user, course access, freshness và permission revocation trên mọi đường cache hit.

**6.** Event có `event=cache_error`, `cacheFamily=studentProgressV4`, `tier=redis`, `operation=GET`, `errorClass=TIMEOUT`, `durationBucket=10-20ms`, `fallback=BOUNDED_SOURCE` và traceId opaque. Không in raw key, payload, email, token hay arbitrary exception message.

**7.** Labels nên giới hạn theo cache family/tier/operation/outcome/error class/region class/size bucket. Không đưa userId/email/Redis key/trace-specific IDs vào metric labels; HMAC userId vẫn gây cardinality per-user. Trace exemplar chỉ an toàn nếu trace cũng đã redact.

**8.** Rà soát Java agent capture HTTP headers/URL query, Redis statements/arguments, SQL binds, exception messages, baggage và body. Chọn route templates, operation names, sanitized error classes và field allowlist; verify dữ liệu **sau collector**, không chỉ ở Java code.

**9.** 1% vẫn có thể chứa token trong những traces được chọn. Sampling giảm chi phí, không phải bảo mật. Cần không ghi token trước khi sampling và xử lý dữ liệu đã xuất.

**10.** Trang admin mặc định chỉ trả `cacheFamily`, tier, operation count, TTL/size buckets, schema version và opaque handle. Role support có scope tenant/region/ticket/purpose; thêm break-glass time-limited nếu trường hợp đặc biệt được duyệt. Quyền phải kiểm tra ở backend.

**11.** Không. Có thể nhận business intent như `invalidateCoursePublic(tenantScope, courseId, reason)`; backend key factory xác định scope và evict/generation. Nếu cần handle một entry, handle phải opaque, time-bound, actor-scoped và được kiểm tra quyền ở mọi lần sử dụng.

**12.** Header hướng dẫn HTTP cache tuân thủ không lưu response; nó không xóa frontend memory, Service Worker Cache Storage, localStorage, screenshot hoặc CSV đã export. Phải kiểm soát vòng đời từng bản sao và login/logout/account switch.

**13.** Thông báo security/privacy owner, giới hạn truy cập sinks, dừng capture gây lộ, đánh giá/revoke/rotate credentials có thể còn hiệu lực, xác định các index/export/backups/vendors bị ảnh hưởng, xử lý theo retention/deletion/legal requirements, không copy raw secret vào incident ticket; thêm canary regression test.

**14.** Tests: raw key alias, plain hash dictionary risk, HMAC rotation, log hit/miss/error, exception sanitization, URI/header capture, MDC cleanup, Micrometer bounded labels, tracing exporter/collector, admin unauthorized, tenant cross-access, DOM/network response, CSV injection, Service Worker/cache, break-glass expiry và retention. Signals: redaction violation, log event schema rejects, trace forbidden attrs, metric cardinality, admin access denied, export attempt rate, Redis debug logging enabled, collector queue/export anomalies, authz changes, key namespace migration and data access audit. Rollback: tắt debug/unsafe admin features ngay, giữ lại bản code allowlist, canary xác minh và rollback feature theo security-approved release path.

## 31. Checklist trước khi bật log, trace hoặc trang quản trị cache

~~~text
DATA CLASSIFICATION
Cache family có chứa PII, permission decision, session state hoặc secret không?
Đã xác định owner, mục đích quan sát và mức độ nhạy cảm của key/value chưa?
Đã rà soát cả Redis key, prefix, TTL metadata, payload và exception chưa?
Có dữ liệu tổng hợp nào tiết lộ nhóm quá nhỏ hoặc activity cá nhân không?

CACHE KEYS AND VALUES
Redis key có email, số điện thoại, token, địa chỉ, tên người ở dạng raw không?
Plain hash của input dễ đoán có bị nhầm với anonymization không?
Key alias nếu dùng HMAC có secret đủ mạnh, quản lý và domain separation không?
HMAC key rotation có namespace migration, expiry và không log old→new mapping không?
Key có tenant, locale, projection, schema/version đúng để không lộ chéo scope không?
Caffeine DTO có thể bị log qua record/Lombok toString ngoài ý muốn không?
Redis serializer lỗi có thể dump input JSON chứa PII không?
Cache encrypted value có bị lộ qua plaintext log trước khi encrypt không?
Đã cân nhắc backups, snapshots, heap dumps và Redis persistence chưa?

APPLICATION LOGGING
Log events có dùng allowlisted typed fields thay vì toàn object không?
Cache key/value có bị gửi cho Logger ở bất cứ cấp log nào không?
Exception message/stacktrace có thể chứa key, URL, SQL bind hoặc secrets không?
Error classification có thay được raw exception message trong log phổ thông không?
Access logs tại gateway/proxy/server có bỏ full query strings chứa PII không?
Authorization, Cookie, Set-Cookie, signed Location và X-Api-Key có bị capture không?
Log fields có giới hạn ký tự, độ dài và được chống log injection không?
MDC có chỉ chứa safe context và được clear khi thread tái sử dụng không?
Async/Reactor/CompletableFuture context có được test để không lẫn user không?
Audit logs có ghi hành động mà không copy raw payload không?

METRICS AND TRACES
Micrometer labels có bị gắn userId/email/Redis key/full URL không?
Label values có bounded enum/cache family thay vì arbitrary user input không?
HMAC aliases có còn gây per-user metric cardinality không?
Exemplars có dẫn đến traces chứa dữ liệu nhạy cảm không?
OpenTelemetry spans có tránh raw Redis command arguments/key/value không?
HTTP route template có thay raw URL query trong spans không?
SQL text/binds có được quản lý theo risk và version agent thực tế không?
Exceptions được record vào span có bao gồm message/stacktrace nhạy cảm không?
Baggage có chứa email/token/role hoặc dữ liệu do client tự khai không?
Sampling có bị dùng nhầm thay redaction không?
Collector có filter/transform nhưng source vẫn áp allowlist không?
Logs/traces/metrics đã được kiểm tra ở backend cuối chưa?

ADMIN UI AND API
Trang admin mặc định chỉ trả aggregate/metadata thay raw Redis keys/values không?
Admin DTO có schema allowlist, không có rawKey/rawValue/serializedJson không?
Backend có RBAC/ABAC theo capability, tenant, region và purpose không?
Break-glass có phê duyệt, MFA khi cần, time limit và audit không?
Opaque handle có bị dùng như authorization thay vì kiểm tra actor mỗi lần không?
Trang admin có tránh arbitrary GET key và wildcard SCAN không?
Không dùng CSS-only masking khi raw data vẫn nằm trong DOM/network không?
Content rendering có escape đúng, CSP và không dùng unsafe HTML injection không?
POST invalidate có bảo vệ CSRF, rate limit, scope và audit không?
Invalidation có xử lý generation/fencing khi loader stale refill không?
CSV export có allowlist fields, không raw PII và chống formula injection không?
Trang admin API có Cache-Control: private, no-store và không shared CDN cache không?
Service Worker và browser local state có không lưu admin response không?
Logout/account switch có dọn dữ liệu admin/sensitive state phù hợp không?

OPERATIONS AND RETENTION
Redis MONITOR/SLOWLOG/debug logs có được quản lý bởi runbook và quyền hẹp không?
Redis ACL/TLS có giảm bề mặt đọc dữ liệu nhưng không thay app auth không?
Log/trace vendors có quyền truy cập, encryption, retention, data-region phù hợp không?
Backups, object storage và exported tickets có chính sách xóa/giữ riêng không?
Heap dumps/profiling có được bảo vệ như bản sao dữ liệu nhạy cảm không?
Có quy trình revoke/rotate credential nếu lộ trong log/trace không?
Không copy raw token/email vào incident tickets hoặc chat để báo cáo sự cố chứ?
Có audit truy vấn admin, export và break-glass với thông tin vừa đủ không?
Có retention/deletion process cho các bản sao đã có từ trước khi sửa không?

TESTING AND RELEASE
Đã dùng synthetic canary email, fake token và fake private payload chưa?
Đã test log ở HIT, MISS, PUT/DEL error, timeout và deserialize fail chưa?
Đã test formatted message, structured attributes, MDC và throwable info chưa?
Đã test tracing với agent/collector tương đương production chưa?
Đã test metrics label cardinality và exemplars không dẫn tới unsafe trace chưa?
Đã test admin unauthenticated, wrong-role, wrong-tenant và expired break-glass chưa?
Đã test response JSON, HTML DOM/network, CSV và browser cache chưa?
Đã test upgrade Spring/Redis client/Logback/OpenTelemetry instrumentation chưa?
Rollout có canary, leak detection, kill switch và security review owner chưa?
Đã chứng minh incident runbook có thể dừng capture và tìm các sinks bị ảnh hưởng chưa?
~~~

## 32. Kết luận

Điểm quan trọng nhất là **log, trace và trang quản trị cache cũng là những hệ thống xử lý dữ liệu**, không chỉ là công cụ kỹ thuật vô hại. Một Redis key chứa email, một exception chứa token hoặc một span có raw payload có thể biến quyền xem diagnostics thành quyền xem hồ sơ mà ứng dụng nghiệp vụ không bao giờ cho phép.

Thiết kế cần bắt đầu bằng **phân loại dữ liệu và data minimization**, sau đó dùng **allowlisted log/trace/metric schemas**, key opaque/HMAC có quản lý, kiểm soát Redis diagnostics và API quản trị **metadata-only với RBAC/ABAC**, audit và retention. Masking, encryption và redaction giúp giảm rủi ro, nhưng không thay bảo vệ đầu ra từ nguồn, authorization hoặc quy trình xử lý bản sao đã được tạo.

Khi triển khai Caffeine, Redis và Spring Cache, hãy kiểm tra không chỉ **cache hit, TTL, invalidation, p95/p99**, mà còn **những byte nào đã đi vào log/trace/admin HTTP response và ai có thể xem chúng**. Sử dụng synthetic canaries, test ở collector/backend cuối và giám sát exports/incident flows để bảo đảm việc quan sát cache **không tạo một đường rò rỉ dữ liệu mới**.
