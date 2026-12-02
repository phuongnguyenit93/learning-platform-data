# Che thông tin nhạy cảm trong log, dấu vết và dữ liệu lỗi

Một ứng dụng Java truy cập MongoDB để đọc hồ sơ học viên, Redis để cache phiên đăng nhập, Cassandra để lưu lịch sử hoạt động và Neo4j để tìm lộ trình kỹ năng. Khi truy vấn gặp lỗi, lập trình viên thường muốn ghi càng nhiều thông tin càng tốt: `request body`, câu truy vấn, tham số, URL kết nối, message của exception, và toàn bộ stack trace. Nhưng log/traces thường được chuyển tới hệ thống thu thập tập trung, tìm kiếm được bởi nhiều nhóm, lưu lâu và có thể được xuất tới nhà cung cấp bên ngoài. Một dòng log vô tình chứa **access token**, **mật khẩu**, **email**, **Redis session key** hoặc **payload cá nhân** có thể trở thành một kênh rò rỉ nghiêm trọng hơn lỗi database ban đầu.

Chủ đề **“Che thông tin nhạy cảm trong log, dấu vết và dữ liệu lỗi”** đặt ra một nguyên tắc quan trọng: **không phải mọi dữ liệu hữu ích để debug đều được phép rời khỏi biên giới xử lý của ứng dụng**. Ghi nhận đủ bằng chứng để điều tra nhưng phải giảm tối đa dữ liệu gốc, tách mức truy cập, có cơ chế liên kết sự kiện bằng mã tham chiếu an toàn và tránh vô tình xuất nội dung bí mật qua các điểm chèn logging tự động.

Bài thuộc chương **Bảo mật truy cập** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách Java kết nối và đọc/ghi các mô hình NoSQL (document, key–value, wide-column, graph), đặc biệt MongoDB, Redis, Cassandra và Neo4j, cùng các vấn đề nhất quán, giao dịch, mở rộng và xử lý lỗi. Phạm vi bài là **observability security** khi thao tác với những kho này, không thay thế các biện pháp bảo vệ khác như phân quyền database, mã hóa, kiểm soát mạng hay secret management.

> **Nguyên tắc nền tảng:** Dữ liệu không được phép vào log thì đừng tạo log có dữ liệu đó. Ưu tiên **allowlist các trường quan sát an toàn** ở nguồn, thay vì ghi toàn bộ object rồi hy vọng một bộ lọc downstream sẽ che được mọi trường nhạy cảm.

## 1. Mục tiêu học tập và tình huống xuyên suốt

Sau bài học, người đọc có thể:

1. Nhận diện các kênh rò rỉ từ **application logs**, **driver logs**, **distributed traces**, **metrics**, **error responses**, crash dumps và hệ thu thập.
2. Phân biệt `redaction`, `masking`, `pseudonymization`, `tokenization` và `encryption`; hiểu giới hạn của từng kỹ thuật.
3. Thiết kế chính sách **log field allowlist**, phân loại dữ liệu và kiểm soát theo môi trường.
4. Sử dụng Java/SLF4J/MDC để phát hành sự kiện có cấu trúc mà không log request body, query parameters hay exception message tùy ý.
5. Trả lỗi API có mã tham chiếu và status phù hợp nhưng **không rò câu truy vấn, khóa kết nối, stack trace hoặc document**.
6. Kiểm soát logging/command monitoring của MongoDB, Redis Lettuce, Cassandra Java Driver và Neo4j Java Driver.
7. Cấu hình/đánh giá OpenTelemetry tracing, baggage và metrics để không phát tán dữ liệu nhạy cảm qua tags.
8. Xây các kiểm thử rò rỉ, chính sách retention và quy trình ứng phó khi secret/PII đã lọt vào log.

**Tình huống:** Endpoint `GET /tenants/{tenantId}/learners/{learnerId}/progress` đọc tài liệu tiến độ từ MongoDB, tra Redis và gọi Neo4j. Khi có lỗi `duplicate key`, `timeout` hoặc `unauthorized`, ứng dụng cần phục vụ hai nhóm:

- **Người gọi API:** biết yêu cầu không thành công, tình huống nào có thể retry và mã tham chiếu hỗ trợ.
- **Đội vận hành:** biết store nào, operation loại gì, thời gian, retry count, trace ID, exception category, sức khỏe pool và sự kiện liên quan.

Không nhóm nào mặc nhiên cần xem password, bearer token, toàn bộ query document, thông tin học viên hoặc secret trong connection URI.

## 2. Vì sao log và trace cũng là bề mặt tấn công?

```mermaid
flowchart TD
    U["HTTP request / SDK call"] --> A["Java application"]
    A --> DB["MongoDB / Redis / Cassandra / Neo4j"]
    A --> L["Application structured logs"]
    DB -. "driver command/errors" .-> L
    A --> T["OpenTelemetry spans"]
    A --> M["Metrics / labels"]
    A --> E["HTTP error response"]
    L --> C["Collector / logging backend"]
    T --> C
    M --> C
    C --> X["Search, dashboard, alert, export"]
    E --> U
    X --> O["Operators, vendors, retained archives"]
```

Thông tin nhạy cảm có thể di chuyển xa hơn phạm vi database ban đầu:

- Một `connectionString` in ra khi startup có thể chứa username/password và host nội bộ.
- Một `MongoCommandStartedEvent` có thể chứa bộ lọc chứa email, token, hoặc nội dung document.
- Một câu `CQL` ghép tham số trực tiếp có thể mang `phoneNumber`; `Cypher` có thể nhúng người dùng vào literal.
- Redis key `session:eyJ...` hoặc value JSON có thể chứa credential; câu lệnh `AUTH` tuyệt đối không được ghi args.
- Một lỗi duplicate key có thể kèm tên field và **giá trị trùng**; `exception.getMessage()` không tự an toàn.
- Span attribute `db.query.text` hoặc `db.statement` có thể mang raw query hoặc literals, tùy instrumentation/version.
- `http.url`/`url.full` có thể bao gồm query string chứa token; `http.route` dạng template thường an toàn hơn raw path.
- Error response gồm `cause`, `stackTrace` hoặc request body có thể phơi bày dữ liệu cho chính client hoặc cho người khác qua proxy/cache.
- Những thứ bị ghi một lần có thể xuất hiện tiếp trong alerts, tickets, screenshots, exports và backups.

**Bảo mật quan sát phải kiểm soát từ nguồn đến nơi lưu**, không chỉ che dữ liệu trong màn hình dashboard. Dashboard đã che không có nghĩa dữ liệu nhạy cảm chưa từng được lưu trong index bên dưới.

## 3. Phân loại dữ liệu trước khi quyết định ghi

Chính sách nên dựa trên **ý nghĩa và mức độ nhạy cảm** chứ không chỉ tên field. Ví dụ:

| Nhóm dữ liệu | Ví dụ | Quy tắc mặc định |
| --- | --- | --- |
| **Secrets/credentials** | Password, API key, MongoDB URI password, Redis AUTH token, SSH private key, encryption key | **Không ghi**; nếu đã rò, xử lý như sự cố bảo mật |
| **Authentication artifacts** | Bearer token, session cookie, refresh token, OAuth code, signed URL | **Không ghi**, kể cả token đã hết hạn nếu còn rủi ro |
| **PII trực tiếp** | Email, số điện thoại, địa chỉ, họ tên, CCCD, IP theo ngữ cảnh | Không ghi vào log vận hành phổ thông; nếu bắt buộc có policy/quyền riêng |
| **Định danh có thể liên kết** | User ID, tenant ID, device ID, document ID, session ID | Giới hạn hoặc dùng mã giả định danh; có thể vẫn là dữ liệu cá nhân |
| **Dữ liệu nghiệp vụ riêng tư** | Điểm số, tiến độ học, lịch sử hoạt động, bài nộp, nội dung hồ sơ | Không ghi nguyên payload; chỉ các trạng thái tổng hợp được phép |
| **Query/filter/value** | MongoDB filter, Redis key/value, CQL binds, Cypher params | Không log mặc định; có thể chứa tất cả nhóm trên |
| **Thông tin hạ tầng nhạy cảm** | Nội bộ cluster host, DB name, collection/schema, topology | Hạn chế theo vai trò; không trả cho client |
| **Metadata chẩn đoán có kiểm soát** | Operation type từ allowlist, duration, attempt count, HTTP status, error category | Có thể log nếu không làm lộ ID/ngữ cảnh cụ thể |
| **Trace/correlation ID** | ID random do hệ đáng tin phát | Được dùng để liên kết, nhưng không coi là quyền truy cập hay bằng chứng danh tính |

### 3.1. Không mặc nhiên coi ID nội bộ là an toàn

Một `learnerId` nhìn như số vô nghĩa có thể liên kết với bảng hồ sơ. `tenantId` có thể tiết lộ khách hàng doanh nghiệp. `traceId` có thể trở thành khóa tra cứu nhiều giao dịch và cần chính sách retention. Những mã này ít nhạy cảm hơn password, nhưng vẫn cần **data minimization**, phân quyền và cân nhắc khả năng liên kết.

### 3.2. Dữ liệu nằm trong error cũng là dữ liệu

Một MongoDB duplicate key exception có thể kể tên index và duplicate value. Một Cassandra validation error có thể chứa tên bảng/cột, query snippet; Neo4j syntax error có thể chứa đoạn Cypher; HTTP 500 từ internal gateway có thể mang request target. **Exception message không trở thành dữ liệu được phép ghi chỉ vì nó do thư viện tạo.**

### 3.3. Dữ liệu đặc biệt: embeddings, ảnh, tài liệu, query người dùng

Vector embedding và nội dung chunk có thể làm lộ thông tin về dữ liệu nguồn; ảnh, file đính kèm, query tìm kiếm cá nhân hoặc prompt gửi tới LLM có thể chứa bí mật. **Không log raw embeddings**, base64, file contents hoặc prompt để debug theo mặc định. Nếu cần lấy mẫu để nghiên cứu chất lượng, dùng luồng dữ liệu riêng có đồng ý/quyền/retention được xác định, không lấy từ application logs công khai.

## 4. Che, loại bỏ, băm và mã hóa: phương án nào đúng?

| Kỹ thuật | Ví dụ | Mục đích | Giới hạn |
| --- | --- | --- | --- |
| **Data minimization/omission** | Không đưa email/token vào log ngay từ đầu | Giảm dữ liệu có thể rò | Cần phân tích mọi điểm phát sinh |
| **Redaction** | `Authorization: [REDACTED]` | Loại toàn bộ giá trị nhạy cảm | Không thể khôi phục giá trị, là điều mong muốn ở log phổ thông |
| **Masking** | `phone=******1234` | Hỗ trợ nhận diện hạn chế | Phần còn lại vẫn có thể nhận diện/nguy cơ liên kết |
| **Pseudonymization** | `userRef=HMAC(secret, canonicalUserKey)` | Theo dấu một đối tượng mà không chứa ID trực tiếp | Vẫn liên kết được; **không đồng nghĩa ẩn danh** |
| **Tokenization** | `userRef=opaqueToken` do dịch vụ ánh xạ cấp | Tách giá trị gốc khỏi log | Vault ánh xạ phải được bảo vệ/retained phù hợp |
| **Encryption** | Mã hóa archive bằng KMS, hạn chế quyền giải mã | Bảo vệ dữ liệu cần lưu | Người có quyền giải mã vẫn thấy dữ liệu; không thay minimization |
| **Truncation** | Cắt message 200 ký tự đầu | Giảm bytes | **Không phải redaction**: secret có thể nằm ngay đầu |
| **Hash thường** | `SHA-256(email)` | Có vẻ như ẩn email | Email có entropy thấp; dễ dictionary/brute-force |
| **HMAC có secret** | `HMAC-SHA256(email)` | Giảm nguy cơ tra ngược bằng dictionary không có key | Phụ thuộc bảo vệ secret, rotation và scope |

**Không gọi “băm SHA-256” là phương án tự động bảo vệ số điện thoại/email**. Người tấn công có thể hash toàn bộ tập số điện thoại khả dĩ hoặc email phổ biến để đối chiếu. HMAC có secret tách khỏi hệ logs giúp tăng bảo vệ, nhưng mã giả danh vẫn có khả năng liên kết và vẫn có thể thuộc phạm vi dữ liệu cá nhân.

### 4.1. Vì sao regex không đủ?

Một filter regex tìm `password=...` có thể bỏ sót:

```text
{"pwd":"hunter2"}
{"Authorization":["Bearer", "eyJ..."]}
redis://:secret@host:6379
{"nested":{"credentials":{"token":"..."}}}
db.find({"email":"user@example.com"})
query=...&access_token=...
Exception: duplicate key { learnerEmail: "user@example.com" }
```

Những giá trị có thể được encode, escape, phân mảnh, hoặc nằm trong JSON nested/stack trace. Regex cũng có thể **làm hỏng cấu trúc** hoặc che nhầm bằng chứng. Chọn allowlist/typed event ở nguồn; collector redaction chỉ là **defense in depth**, không phải lá chắn duy nhất.

### 4.2. Thứ tự ưu tiên đúng

```text
1. Đừng thu thập dữ liệu không cần.
2. Log typed event với trường được duyệt.
3. Với ID cần liên kết: pseudonymize/tokenize theo policy.
4. Hạn chế driver/HTTP/OTel auto-capture.
5. Redact tại collector/exporter nếu còn sót.
6. Phân quyền, mã hóa, retention và giám sát truy cập log.
7. Test liên tục chống rò và có runbook ứng phó.
```

## 5. Thiết kế hợp đồng structured logging an toàn

Không log những object tùy ý:

```java
// KHÔNG NÊN: object chứa email, token hoặc toàn payload.
logger.info("save progress request={}", request);

// KHÔNG NÊN: driver exception có thể chứa query/values.
logger.error("MongoDB write failed: {}", exception.getMessage());

// KHÔNG NÊN: nhiều Throwable.toString()/stack trace có dữ liệu nhạy cảm.
logger.error("MongoDB write failed", exception);
```

Thay bằng một **event schema ít trường**:

```json
{
  "event": "db_operation_failure",
  "store": "mongodb",
  "operation": "PROGRESS_UPSERT",
  "outcome": "UNKNOWN",
  "errorCategory": "WRITE_TIMEOUT",
  "attempt": 2,
  "durationMs": 215,
  "correlationId": "d1792fce-...random...",
  "traceId": "27d8f...valid-span-id...",
  "schemaVersion": 1
}
```

`event`, `store`, `operation`, `outcome`, `errorCategory` phải từ các enum/allowlists do server quản lý. Không nhận tự do từ request body hay SQL text. `durationMs` có giới hạn số và được đo; `correlationId` phải là giá trị được tạo hoặc đã được xác minh, không sử dụng raw input làm chuỗi tùy ý.

### 5.1. Tại sao enum/allowlist tốt hơn metadata “tùy ý”?

Nếu adapter trả một map `Map<String,Object> diagnostic` từ driver, hôm nay nó có `latencyMs` nhưng phiên bản tới có thêm `command`, `bindValues` hoặc `connectionString`. Logging toàn bộ map khiến chính sách bị phá vỡ mà không cần thay callsite.

Một mô hình event typed:

```java
enum StoreKind {
    MONGODB, REDIS, CASSANDRA, NEO4J
}

enum DbOperationKind {
    PROGRESS_LOOKUP,
    PROGRESS_UPSERT,
    ACTIVITY_APPEND,
    CACHE_GET,
    CACHE_INVALIDATE,
    GRAPH_SKILL_QUERY
}

enum FailureCategory {
    AUTHORIZATION_DENIED,
    INVALID_REQUEST,
    DUPLICATE_KEY,
    OPTIMISTIC_CONFLICT,
    TIMEOUT,
    CONNECTION_UNAVAILABLE,
    UNKNOWN_OUTCOME,
    INTERNAL_ERROR
}

record SafeDbDiagnostic(
    StoreKind store,
    DbOperationKind operation,
    FailureCategory category,
    int attempt,
    long durationMillis,
    String correlationId
) {}
```

**Hợp đồng:** Không thêm field mới vào `SafeDbDiagnostic` chỉ vì “debug tạm”. Thay đổi schema phải được security/privacy review; các trường tự do như `errorDetail`, `sql`, `query`, `value` là những đường rò rất dễ xuất hiện.

## 6. Correlation ID và trace context không phải thông tin xác thực

Một request đi qua HTTP gateway, Java service, MongoDB, Redis và Neo4j cần **đường liên kết** trong log/traces. Nhưng correlation ID không chứng minh người yêu cầu là ai, cũng không phải permission token.

- Tạo ID có entropy cao, ví dụ UUID ngẫu nhiên do server tạo.
- Nếu chấp nhận `X-Request-ID` từ client, phải validate format/length; không tin nó là đã được gateway xác minh và không dùng để cấp quyền.
- Tránh nhét email, số điện thoại, user ID hoặc token vào correlation ID.
- Traceparent là chuẩn lan truyền ngữ cảnh tracing, **không phải access token**. Tổ chức cần quyết định có chấp nhận trace context từ biên ngoài hay tạo root trace mới.
- Không dùng `tracestate` hoặc `baggage` để truyền secrets; chúng có thể lan sang nhiều hop và hệ quan sát.

### 6.1. Java MDC với cleanup trong finally

`MDC` thường lưu thông tin theo context thread. Với synchronous request, có thể gắn correlation ID vào mọi log và xóa khi request kết thúc.

```java
import org.slf4j.MDC;
import java.util.UUID;

final class CorrelationScope implements AutoCloseable {
    private final String previous;

    private CorrelationScope(String correlationId) {
        this.previous = MDC.get("correlationId");
        MDC.put("correlationId", correlationId);
    }

    static CorrelationScope startNew() {
        return new CorrelationScope(
            UUID.randomUUID().toString());
    }

    @Override
    public void close() {
        if (previous == null) {
            MDC.remove("correlationId");
        } else {
            MDC.put("correlationId", previous);
        }
    }
}
```

Sử dụng:

```java
try (CorrelationScope scope = CorrelationScope.startNew()) {
    // Chỉ log những trường an toàn ở phần nghiệp vụ.
    performDatabaseWork();
}
// performDatabaseWork(): phương thức giả lập của ví dụ.
```

**Quan trọng với async/reactive Java:** `MDC` là cơ chế có lifecycle theo thread và **không tự lan theo `CompletableFuture`, reactive streams hay thread pools**. Với Spring WebFlux/Reactor hoặc OpenTelemetry Context, dùng cơ chế context propagation phù hợp, tạo scope và đóng scope có kỷ luật. Nếu trả thread về pool mà không clear MDC, request sau có thể thừa hưởng correlation/tenant metadata của request trước.

### 6.2. Đừng đưa tenant/user ID vào MDC nếu không cần

MDC tiện lợi nên dễ bị dùng để truyền `email` hoặc `authorizationHeader`. Điều đó có nghĩa **mọi log gọi sau** có thể tự ghi những giá trị đó. Giữ MDC ở mức `correlationId`, `traceId` đã validate và các enum thấp nhạy cảm; tuyệt đối không gắn session token/cookie vào context logging.

## 7. Java: phát hành sự kiện logging bằng allowlist và HMAC tham chiếu

Đôi khi vận hành cần biết nhiều sự kiện xảy ra với **cùng một aggregate** mà không log ID thật. Một reference giả danh tạo từ HMAC có thể hữu ích, **nếu được phê duyệt theo policy**.

### 7.1. Java HMAC-SHA256 tạo pseudonymous reference

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;

final class LogPseudonymizer {
    private final SecretKeySpec secretKey;

    LogPseudonymizer(byte[] secret) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                "HMAC key must be adequately random");
        }
        this.secretKey = new SecretKeySpec(
            secret.clone(), "HmacSHA256");
    }

    String reference(String tenant, String entityKey) {
        if (tenant == null || entityKey == null) {
            throw new IllegalArgumentException("Null identity");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secretKey);

            // Encode lengths để tránh nhập nhằng separator.
            byte[] tenantBytes = tenant.getBytes(StandardCharsets.UTF_8);
            byte[] entityBytes = entityKey.getBytes(StandardCharsets.UTF_8);

            mac.update((byte) (tenantBytes.length >>> 24));
            mac.update((byte) (tenantBytes.length >>> 16));
            mac.update((byte) (tenantBytes.length >>> 8));
            mac.update((byte) tenantBytes.length);
            mac.update(tenantBytes);

            mac.update((byte) (entityBytes.length >>> 24));
            mac.update((byte) (entityBytes.length >>> 16));
            mac.update((byte) (entityBytes.length >>> 8));
            mac.update((byte) entityBytes.length);
            mac.update(entityBytes);

            byte[] digest = mac.doFinal();
            // Truncate đến 16 bytes cho mã tham chiếu; chọn
            // độ dài theo collision budget và scale thực tế.
            byte[] shortTag = java.util.Arrays.copyOf(digest, 16);
            return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(shortTag);
        } catch (GeneralSecurityException error) {
            // Không log secret hay raw identity khi HMAC thất bại.
            throw new IllegalStateException(
                "Pseudonymization unavailable");
        }
    }
}
```

**Chú ý:** secret phải được tạo bằng nguồn ngẫu nhiên an toàn, lấy từ secret manager/KMS theo chính sách, **không hardcode trong mã** và không log byte array của key. HMAC reference vẫn có thể liên kết hành vi của một người trong nhiều ngày; nó **không phải dữ liệu vô danh**. Thiết kế key scope, rotation, retention và khoảng cần tương quan trước khi dùng.

### 7.2. Typed safe logger

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class SafeDatabaseLogger {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeDatabaseLogger.class);

    static void failed(SafeDbDiagnostic d) {
        LOG.warn(
            "db_operation_failed store={} operation={} " +
            "category={} attempt={} durationMs={} correlationId={}",
            d.store(),
            d.operation(),
            d.category(),
            d.attempt(),
            d.durationMillis(),
            d.correlationId()
        );
    }
}
```

Ví dụ `logger.warn` **không truyền exception object**, không in raw `message`/`cause` và không đưa query/URI/values vào log. Nếu cần stack trace cho một trường hợp phức tạp, hãy sử dụng **luồng hỗ trợ bảo mật riêng** có kiểm soát, kiểm tra/loại bỏ payload nhạy cảm trước khi thu thập và retention ngắn; đừng bật stack trace toàn bộ lỗi database trên production theo mặc định.
## 8. Error response là giao diện công khai: trả mã tham chiếu, không trả chi tiết nội bộ

Lỗi ở database thường có hai lớp:

1. **Lỗi nghiệp vụ có thể trình bày an toàn:** request sai định dạng, không có quyền, optimistic conflict, resource không tồn tại.
2. **Lỗi hạ tầng hoặc chưa xác định:** timeout, failover, replica unavailable, driver protocol error, internal configuration, commit outcome chưa rõ.

Nếu trực tiếp trả `exception.getMessage()` hoặc `stackTrace` cho client, ta có thể làm lộ schema, index, câu truy vấn, dữ liệu trùng, tên cluster và thông tin xác thực. Một tài liệu lỗi API nên dùng **mã tham chiếu** và message không chứa nội dung kỹ thuật tùy ý.

### 8.1. Ma trận lỗi API và log nội bộ

| Tình huống | HTTP thường dùng | Phản hồi cho caller | Log/trace an toàn |
| --- | --- | --- | --- |
| JSON không hợp lệ | `400` | “Dữ liệu yêu cầu không hợp lệ” và tên field **được phép công bố** | `INVALID_REQUEST`, route template, ref |
| Không xác thực | `401` | “Cần xác thực” | `AUTHENTICATION_FAILED`, không log token |
| Không có quyền xem tài liệu | `403` hoặc che tồn tại bằng `404` theo policy | Generic; không tiết lộ document thuộc tenant khác | `AUTHORIZATION_DENIED`, role category nếu được phép |
| Không tìm thấy | `404` | “Không tìm thấy tài nguyên” | `NOT_FOUND`, không in raw ID |
| Unique/optimistic conflict | `409` khi đúng semantics | “Tài nguyên đã được thay đổi hoặc xung đột” | `DUPLICATE_KEY` / `OPTIMISTIC_CONFLICT`, index *loại đã allowlist* |
| Quá tải/rate limit | `429` hoặc `503` theo nguồn lỗi | Retry guidance phù hợp | `THROTTLED`, duration/attempt |
| DB unavailable | `503` | “Dịch vụ tạm thời không sẵn sàng” | `CONNECTION_UNAVAILABLE`, store enum |
| DB timeout | `504` hoặc `503` tùy boundary | “Không thể hoàn tất yêu cầu” | `TIMEOUT`, elapsed, retry count |
| Ghi đã gửi nhưng mất ACK | Không nên mặc định là thao tác chưa xảy ra | Thông báo trạng thái **chưa xác định**, mã đối soát nếu API hỗ trợ | `UNKNOWN_OUTCOME` + operation ID được bảo vệ |
| Lỗi hệ thống không phân loại | `500` | “Đã xảy ra lỗi, vui lòng thử lại” | `INTERNAL_ERROR`, correlation ID |

**HTTP code chỉ là hợp đồng API**, không phải phép chứng minh database chưa commit. Ví dụ timeout sau `MongoDB updateOne` không chứng minh ghi thất bại, và không được hướng client “gửi lại với ID mới” nếu có nguy cơ tạo side effects trùng.

### 8.2. Ví dụ Spring Boot 3 / Spring Framework 6: ProblemDetail được kiểm soát

```java
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.UUID;

@RestControllerAdvice
final class SafeErrorHandler {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeErrorHandler.class);

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> unexpected(
            Exception failure,
            HttpServletRequest request) {

        // Ưu tiên correlation ID do server tin cậy tạo.
        String ref = MDC.get("correlationId");
        if (ref == null ||
            !ref.matches("[a-f0-9-]{36}")) {
            ref = UUID.randomUUID().toString();
        }

        // Chỉ ghi loại lỗi, tuyệt đối không serialize Throwable.
        LOG.error(
            "http_request_failed category={} route={} ref={}",
            "INTERNAL_ERROR",
            "LEARNING_PROGRESS_API",
            ref
        );

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        problem.setTitle("Không thể xử lý yêu cầu");
        problem.setDetail(
            "Dịch vụ gặp sự cố. Hãy cung cấp mã tham chiếu khi cần hỗ trợ.");
        problem.setProperty("referenceId", ref);

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problem);
    }
}
```

**Đây là fallback handler minh họa**, không phải cấu hình global error/security hoàn chỉnh. Production nên có các `@ExceptionHandler` chuyên biệt cho domain validation, auth, optimistic conflict và timeout, map trạng thái đúng thay vì biến mọi lỗi thành 500. Trong ví dụ, tham số `failure` và `request` cố ý **không** được log; `route` là nhãn server-side cố định, không phải raw URL. Chuỗi kiểm `ref` chỉ minh họa; hệ thống có thể cấp correlation ID chuẩn UUID v4 hoặc W3C trace ID với validation/lifecycle rõ.

**Cảnh báo mặc định framework:** Một số cấu hình debug/error endpoint có tùy chọn `include-message`, `include-binding-errors`, `include-stacktrace`, `server.error.include-*` hoặc error details tùy phiên bản. Kiểm tra thực tế môi trường triển khai; không chỉ bảo vệ một `@ControllerAdvice` mà quên lỗi do servlet container, gateway, security filter, GraphQL, gRPC hoặc framework khác tự trả về.

### 8.3. Không trả `fieldValue` trong validation errors

Một lỗi như “Email không hợp lệ: `alice@company.com`” đã đưa PII vào response và log nếu hệ thống capture responses. Trả **field name có allowlist** và error code (ví dụ `email: INVALID_FORMAT`), không trả chính giá trị đã gửi. Với secret fields, không phản hồi “password đầu vào quá yếu vì là `hunter2`”; chỉ ghi tiêu chí an toàn mà không lặp password.

### 8.4. ID tham chiếu không phải quyền tra cứu vô điều kiện

Một khách hàng có `referenceId` không mặc nhiên được xem toàn bộ trace/log tương ứng. Công cụ hỗ trợ phải xác thực và phân quyền người xem, scope tenant và lượng thông tin trả về; tránh IDOR qua endpoint `/debug/{referenceId}`. Có thể dùng ID công khai để support tra cứu nội bộ, nhưng nội dung nội bộ vẫn cần RBAC và retention.

## 9. HTTP request/response logging: không serialize body rồi lọc sau

Các thư viện middleware có thể tạo log ở những vị trí application không trực tiếp kiểm soát: servlet filter, WebFlux filter, API gateway, reverse proxy, WAF, APM agent, load balancer. Khi bật `log request body` hoặc `trace HTTP`, nó có thể lưu:

- `Authorization` header (Bearer/API Key) và `Cookie`/`Set-Cookie`.
- JSON chứa email, điện thoại, mật khẩu, refresh token hoặc bài nộp.
- Form-urlencoded password, multipart files, base64 attachment.
- URL query string như `?token=...`, `?email=...`.
- Path segments chứa ID thật, ví dụ `/users/alice@example.com`.
- `X-Forwarded-*` hoặc custom headers chưa được xác thực, có khả năng log injection.
- Error response chứa chi tiết nội bộ nếu một handler khác vô tình trả `message`.

### 9.1. Nên ghi metadata gì?

Một HTTP event an toàn:

```json
{
  "event": "http_request_completed",
  "method": "GET",
  "routeTemplate": "/tenants/{tenant}/learners/{learner}/progress",
  "statusCode": 503,
  "durationMs": 240,
  "responseSizeBucket": "0-1KB",
  "correlationId": "73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7"
}
```

Không ghi raw `request.getRequestURI()` nếu route chứa ID; route template phải đến từ router/framework đã match, hoặc enum operation. Không ghi `getQueryString()`. Nếu muốn biết request body size, ghi **kích thước/bucket**, không lưu byte contents. Với IP, user-agent hoặc referrer, đánh giá dữ liệu cá nhân và khả năng chứa chuỗi tùy ý trước khi log.

### 9.2. Ví dụ filter chỉ tạo correlation ID, không đọc body

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.UUID;

final class SafeCorrelationFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String ref = UUID.randomUUID().toString();

        try (var ignored = MDC.putCloseable(
                "correlationId", ref)) {

            // Chỉ echo mã do server tạo, không echo raw inbound ID.
            response.setHeader("X-Correlation-ID", ref);
            chain.doFilter(request, response);
        }
    }
}
```

Đây là ví dụ **servlet sync request**. Trong ứng dụng dùng async dispatch, lifecycle filter/context propagation phải phù hợp; `MDC.putCloseable` giúp tránh rò context ở thread hiện tại nhưng không tự truyền an toàn qua mọi async callback. Middleware **không** log exception/raw body hay header. Để ghi event hoàn tất, dùng route template đã được framework xác định và `status`, `duration` sau `chain.doFilter`, trong một khối `finally` có kiểm soát.

### 9.3. URL và signed URL là secret ở thời điểm còn hiệu lực

Nếu token nằm trong query string, việc log raw URL có thể làm lộ token qua reverse proxy và browser history ngay cả khi Java filter không log. Tốt hơn là thiết kế API đưa credential vào header bảo vệ phù hợp, dùng short-lived token và hạn chế exposure. Với pre-signed URLs, **toàn bộ URL có thể là khả năng truy cập dữ liệu**, không được log nguyên văn hoặc đưa vào error message.

## 10. MongoDB Java Driver: command monitoring và exception leakage

MongoDB driver hỗ trợ `CommandListener` để quan sát lệnh, timing và lỗi. Đây là công cụ rất hữu ích nhưng **đối tượng command event có thể chứa filter, document và update payload**:

```java
// Không ghi trực tiếp command document.
logger.debug("MongoDB command={}",
    event.getCommand().toJson());

// Không ghi nguyên MongoDB URI/credentials.
logger.info("MongoDB settings={}",
    mongoClientSettings);
```

Trong production, tránh bật mức log driver quá chi tiết mà chưa xác minh nó thực sự ghi gì. Một số commands/authentication contexts có thể được driver/agent xử lý theo chính sách riêng, nhưng **không được dựa vào giả định driver tự redact mọi loại câu lệnh và tham số tùy biến**.

### 10.1. Safe CommandListener: chỉ log tên thao tác và thời gian

```java
import com.mongodb.event.CommandListener;
import com.mongodb.event.CommandStartedEvent;
import com.mongodb.event.CommandSucceededEvent;
import com.mongodb.event.CommandFailedEvent;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Set;
import java.util.concurrent.TimeUnit;

final class SafeMongoCommandListener implements CommandListener {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeMongoCommandListener.class);

    private static final Set<String> ALLOWED = Set.of(
        "find", "aggregate", "insert", "update", "delete",
        "getMore", "commitTransaction", "abortTransaction"
    );

    @Override
    public void commandStarted(CommandStartedEvent event) {
        // Không log getCommand(), namespace, filter, document,
        // connection URI, raw server address hoặc cả event object.
        String name = event.getCommandName();
        if (ALLOWED.contains(name)) {
            LOG.debug(
                "mongo_command_started command={}",
                name
            );
        }
    }

    @Override
    public void commandSucceeded(CommandSucceededEvent event) {
        String name = event.getCommandName();
        if (ALLOWED.contains(name)) {
            LOG.debug(
                "mongo_command_completed command={} durationMs={}",
                name,
                event.getElapsedTime(TimeUnit.MILLISECONDS)
            );
        }
    }

    @Override
    public void commandFailed(CommandFailedEvent event) {
        String name = event.getCommandName();
        if (ALLOWED.contains(name)) {
            LOG.warn(
                "mongo_command_failed command={} category={}",
                name,
                "DRIVER_COMMAND_FAILED"
            );
            // KHÔNG log event.getThrowable(), Throwable.getMessage(),
            // event.toString() hoặc command/filter BSON.
        }
    }
}
```

Tích hợp:

```java
import com.mongodb.MongoClientSettings;

MongoClientSettings settings = MongoClientSettings.builder()
    .addCommandListener(new SafeMongoCommandListener())
    // Thêm connection/credentials từ cấu hình bí mật riêng.
    .build();
```

Đoạn mã cần ghép với cấu hình MongoDB client thực tế, có driver phù hợp và quyền kết nối. Nó minh họa **giảm dữ liệu ở nguồn**. Nếu muốn gắn lệnh với `traceId`, cần context propagation có kiểm soát; driver callback có thể không diễn ra trên request thread mang MDC. Không đưa raw `requestId` của driver thành global correlation ID vì ID có scope và vòng đời riêng.

### 10.2. Duplicate key error có thể tiết lộ giá trị

Một lỗi ví dụ:

```text
E11000 duplicate key error collection: app.users
index: email_1 dup key: { email: "learner@company.com" }
```

**Không nên** ghi cả message vào log phổ thông hoặc trả nguyên cho client. Chỉ log:

```text
db_operation_failed store=MONGODB
operation=USER_CREATE
category=DUPLICATE_KEY
indexCategory=USER_UNIQUE_ID  # từ bảng ánh xạ index allowlist
correlationId=...
```

`indexCategory` không lấy raw `index name` từ exception nếu index name có thể thay đổi hoặc tiết lộ schema. Nếu caller có quyền và hợp đồng cần nói “email đã được sử dụng”, trả thông báo nghiệp vụ phù hợp **không lặp email đã gửi**; một số luồng đăng ký cần tránh cả việc lộ sự tồn tại tài khoản do account enumeration.

### 10.3. MongoDB bulkWrite và Change Streams

- `MongoBulkWriteException` có write errors với index/code và result counters. Log **errorCode category**, số lỗi và số thao tác, nhưng không log `WriteModel`, exception message hoặc `BsonDocument` từ lỗi.
- `BulkWriteError.getIndex()` chỉ có ý nghĩa trong **batch đã gửi**. Nếu cần đối soát một record, map index tới `OperationRef` trong ledger riêng; không log raw source payload.
- `ChangeStreamDocument` có `fullDocument`, `updateDescription` và documentKey. Log nguyên `event.toString()` có thể lộ PII sau khi event đi qua change stream, kể cả khi ứng dụng HTTP không log.
- Resume token/checkpoint có thể không phải secret theo nghĩa password nhưng cho phép liên kết stream state; chỉ log trạng thái capture/lag và mã checkpoint tham chiếu đã duyệt, không log full BSON token.
- `connectionString` và `MongoClientSettings` có thể chứa credentials, options và topology; chỉ log phiên bản ứng dụng, môi trường/category hoặc trạng thái kết nối.

### 10.4. Khi có incident cần xem document thực tế

Sử dụng công cụ có **break-glass** hoặc quy trình truy cập dữ liệu có kiểm soát (ticket, lý do, phê duyệt, role, audit, retention). Không bật `log raw document for 5 minutes` một cách tùy tiện trên production vì “chỉ 5 phút”: chỉ một giây cũng có thể phát tán secrets tới hệ log không thể xóa nhanh.

## 11. Redis Lettuce: key, command arguments và URI đều có thể nhạy cảm

Redis chứa data đa dạng: access token, session state, rate limits, cache PII, địa chỉ email, lock tokens, queues. Ngay cả **tên key** cũng có thể chứa user ID hoặc bearer token. Một log như:

```text
Redis command: GET session:eyJhbGciOi...
Redis URI: redis://:password@redis.private:6379
Redis SET progress:t1:u42:l03 {...private JSON...}
```

có thể làm lộ secret hoặc PII. Khuyến nghị dùng **key namespace category** và operation enum từ server, thay vì log `key` hay `value`.

### 11.1. Java Lettuce: wrapper ghi operation category

```java
import io.lettuce.core.api.sync.RedisCommands;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Optional;

final class SafeRedisCache {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeRedisCache.class);

    private final RedisCommands<String, String> commands;

    SafeRedisCache(RedisCommands<String, String> commands) {
        this.commands = commands;
    }

    Optional<String> getProgress(String cacheKey) {
        long started = System.nanoTime();
        try {
            String value = commands.get(cacheKey);

            LOG.debug(
                "redis_cache_read type={} hit={} durationMs={}",
                "PROGRESS",
                value != null,
                (System.nanoTime() - started) / 1_000_000L
            );
            return Optional.ofNullable(value);
        } catch (RuntimeException failure) {
            LOG.warn(
                "redis_cache_read_failed type={} category={}",
                "PROGRESS",
                "CACHE_BACKEND_ERROR"
            );
            // Không log failure, cacheKey, Redis value.
            throw failure;
        }
    }
}
```

**Cảnh báo:** Method rethrow `failure` để tầng trên quyết định retry/fallback, nên các tầng trên **cũng không được tự log nguyên exception**. `cacheKey` được truyền xuống Redis nhưng không bao giờ xuất qua log. Nếu cần biết tác động theo user, tạo mã giả danh có chính sách riêng; không log toàn bộ key, nhất là những key chứa token.

### 11.2. `MONITOR` và debug wire/protocol logs

Redis `MONITOR` có thể hiển thị các commands mà server nhận, kèm arguments tùy trường hợp. Đây là công cụ chẩn đoán mạnh nhưng rủi ro lộ dữ liệu; không dùng làm log collector thường xuyên trên production. Tương tự, bật verbose protocol tracing ở Lettuce/Netty có thể phát tán nhiều thông tin hơn application logger. Bật theo quy trình giới hạn quyền, xác minh kiểu dữ liệu được capture và tắt sau phiên điều tra được phê duyệt.

### 11.3. Cache TTL/eviction events và keyspace notifications

Redis `expired`/`evicted` keyspace notifications có thể **phát tên key**. Nếu key chứa session token hoặc user email, subscriber logs, Pub/Sub proxy và alerts có thể vô tình đưa key ra ngoài. Nên thiết kế keys chứa **opaque identifiers** thay vì tokens/PII, và không log key events nguyên văn. Notifications là best-effort Pub/Sub, không phù hợp làm audit trail bắt buộc hay bằng chứng delete nghiệp vụ.

### 11.4. Redis Cluster và topology

Host/node names, slot maps và auth details trong lỗi connection có thể tiết lộ cấu trúc mạng. Log store enum, lỗi theo category và thời gian, không đưa raw URI/IP/topology cho API caller. Chỉ nhóm SRE có quyền phù hợp mới xem telemetry hạ tầng ở mức chi tiết và thời gian giữ phù hợp.

## 12. Cassandra Java Driver: CQL, bound values và tracing coordinator

Cassandra thường chứa dữ liệu sự kiện quy mô lớn. Câu truy vấn parameterized có dạng:

```cql
SELECT event_id, lesson_id, status
FROM learning_activity
WHERE tenant_id = ? AND user_id = ?
LIMIT ?;
```

Đây là **truy vấn đúng hướng** về binding/tham số, nhưng không có nghĩa bất kỳ log `statement.toString()` nào cũng an toàn: câu query có thể nhúng literal ở chỗ khác, metadata của statement có thể mang keyspace/table, và driver/tracing layer có thể chứa thông tin cluster cùng lỗi thực thi.

### 12.1. Không xây CQL bằng nối chuỗi

```java
// KHÔNG NÊN: vừa có nguy cơ injection vừa đưa PII vào query text.
String cql = "SELECT * FROM activity WHERE email = '"
    + learnerEmail + "'";

// NÊN: query định nghĩa cố định và bind tham số.
var prepared = session.prepare(
    "SELECT event_id, status FROM learning_activity " +
    "WHERE tenant_id = ? AND user_id = ? LIMIT ?"
);
var bound = prepared.bind(tenantId, userId, 50);
```

`session` là Cassandra Java Driver `CqlSession`. Mã lược phần schema, import và các thủ tục cần thiết; `LIMIT` với bound parameter hỗ trợ theo CQL/driver version thích hợp, hãy xác minh tương thích. Ưu điểm là tách query structure khỏi values, **không** đồng nghĩa driver sẽ tự chặn mọi khả năng log bind values nếu bạn bật các tính năng debug.

### 12.2. RequestTracker và request/driver logs

Ở các phiên bản Java Driver 4.x, có các API theo dõi request/tracing và logging cấu hình. Khi tự viết `RequestTracker` hoặc driver interceptor:

- Chỉ phát `operationType` từ allowlist, duration, attempts, consistency level dạng enum và error category đã chuẩn hóa.
- Tránh `statement.getQuery()`, `bound.getValues()`, `executionInfo.toString()`, node address và exception message nếu chưa được duyệt.
- Cẩn trọng với cảnh báo query và coordinator details trong traces; nếu được lưu riêng, hạn chế nhóm có quyền.
- Không log `pagingState` thô nếu nó có thể đóng vai trò token truy cập/replay tùy ứng dụng; không dùng như người dùng đã được xác thực.
- Không đổ toàn bộ `Row` object hoặc `UDT` vào log khi schema chứa profile, session, audit event.

**Driver-level tracing** ở Cassandra có thể cung cấp thông tin sâu về thực thi, nhưng phải giới hạn ở điều tra cần thiết và hiểu dữ liệu mà server lưu; không bật tracing cho toàn bộ production queries rồi coi đó là free diagnostic.

### 12.3. Không log LWT conflict value

Một `IF version = ?` (lightweight transaction/conditional update) có thể trả trạng thái `wasApplied=false` và đôi khi giá trị hiện tại theo query/API. Đây có thể là dữ liệu thuộc người dùng khác hoặc bản ghi đã thay đổi. Log **OPTIMISTIC_CONFLICT** và operation category, không log toàn bộ current row. Chỉ trả dữ liệu hiện tại cho caller khi có quyền và contract cần, không để diagnostic path vượt authentication.

### 12.4. Timeout/Unavailable khác invalid query

Phân loại Cassandra lỗi theo nhóm:

```text
READ_TIMEOUT
WRITE_TIMEOUT
UNAVAILABLE
OVERLOADED
INVALID_QUERY
UNAUTHORIZED
OPTIMISTIC_CONFLICT
UNKNOWN_OUTCOME
```

Một timeout write có thể nghĩa request **đã được một số replica xử lý** nhưng coordinator/client không đáp ứng CL đúng hạn. Không log raw statement để điều tra bằng cách hy sinh dữ liệu; dùng `eventId` hoặc mã giả danh có policy riêng, consistency level, retry count và trace/correlation ID. Không retry counter increment mù nếu có nguy cơ nhân đôi side effect.

## 13. Neo4j Java Driver: Cypher và parameters có thể rò dữ liệu

Một truy vấn graph thường chứa nhiều ID nhạy cảm:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
      -[r:COMPLETED]->(l:Lesson)
RETURN l.lessonId, r.completedAt
```

`$tenantId` và `$userId` là tham số. Đây là cách đúng để tránh ghép string và giảm nguy cơ query injection, **nhưng không được log map parameters**:

```java
// Không nên:
logger.debug("Cypher={} params={}", cypher, params);
```

Ngay cả khi Cypher text được viết cố định, `params` có thể chứa user ID, nội dung mô tả, token, thuộc tính PII hoặc một map lớn có keys chưa được phân loại.

### 13.1. Neo4j Driver: bao transaction bằng nhãn nghiệp vụ

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class SafeGraphReader {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeGraphReader.class);

    private final Driver driver;

    SafeGraphReader(Driver driver) {
        this.driver = driver;
    }

    long countCompletedLessons(String tenantId, String userId) {
        long started = System.nanoTime();

        try (Session session = driver.session()) {
            long count = session.executeRead(tx -> tx.run("""
                MATCH (u:User {
                  tenantId: $tenantId,
                  userId: $userId
                })-[r:COMPLETED]->(l:Lesson)
                RETURN count(r) AS total
                """, Values.parameters(
                    "tenantId", tenantId,
                    "userId", userId
                )
            ).single().get("total").asLong());

            LOG.debug(
                "neo4j_read_completed operation={} durationMs={}",
                "COMPLETED_LESSON_COUNT",
                (System.nanoTime() - started) / 1_000_000L
            );
            return count;
        } catch (RuntimeException failure) {
            LOG.warn(
                "neo4j_read_failed operation={} category={}",
                "COMPLETED_LESSON_COUNT",
                "GRAPH_BACKEND_ERROR"
            );
            throw failure;
        }
    }
}
```

`single()` yêu cầu query trả đúng một record, phù hợp `RETURN count(r)`. Không log `tenantId`/`userId`/`Values.parameters` hoặc raw `failure`. Session nên được quản lý theo scope và driver tái sử dụng ở application lifecycle.

### 13.2. Neo4j debug logging và server query logs

Ngoài application logger, Neo4j có cấu hình **server query logging**, transaction/query diagnostics và driver-level logging với mức chi tiết thay đổi theo phiên bản. Cần xem xét:

- Log query text có literal user values không?
- Parameter logging có được bật không?
- Slow-query logger có capture parameters hoặc explain plans chứa identifiers không?
- Driver log có in URI `neo4j+s://...`, token hoặc topology không?
- Query errors có đính kèm Cypher text hay parameter details không?

Không chỉ tìm `password` trong Java logs rồi tuyên bố an toàn nếu Neo4j server logs vẫn ghi parameter map. Chỉ bật diagnostics sâu trên môi trường giả lập/đã làm sạch dữ liệu hoặc qua cơ chế có phê duyệt, retention và quyền truy cập riêng.

### 13.3. Tránh đưa dữ liệu học viên vào `Query` metadata hoặc bookmark logs

Transaction metadata/bookmarks phục vụ điều phối và chẩn đoán, không phải nơi chứa hồ sơ người học. Nếu cần trace, dùng correlation ID random hoặc mã reference có policy; bookmark có semantics riêng và không nên được phát ra public error response. Neo4j graph có thể chứa ID/nhãn liên kết nhạy cảm ngay cả khi chỉ log pattern query.

## 14. Các đường phụ: DynamoDB, HTTP SDK, search index và queue

Dù nội dung tập trung MongoDB/Redis/Cassandra/Neo4j, module NoSQL thường tích hợp thêm DynamoDB, search engine và event streaming. Chúng tạo các bề mặt mới:

| Hệ | Điểm dữ liệu dễ lọt log | Gợi ý |
| --- | --- | --- |
| DynamoDB | `Item`, `ExpressionAttributeValues`, partition/sort keys, `LastEvaluatedKey` | Không log raw request/response object hoặc SDK wire/debug logs; dùng operation category |
| Elasticsearch/OpenSearch | Query DSL có term filters/PII, index document, script params | Không log query JSON và hits source; lưu query type/latency |
| Kafka | Message key/value, headers, DLQ payload, connector error details | Log topic/partition/offset theo policy, không full message |
| HTTP clients | Header `Authorization`, body, signed URLs, redirect targets | Restrict request/response logging; audit interceptors |
| Cloud SDKs | Credentials/proxy URLs, service exception messages, raw payload | Phân loại status/error code server-side; không log SDK object |
| Vector DB/LLM retrieval | Prompt, query text, embeddings, chunks, source content | Không ghi raw prompt/embeddings; hạn chế traces của AI instrumentation |
| Message broker | Retries, DLQ, dead-letter reason có original payload | Chỉ log eventId giả danh/category; DLQ cần phân quyền như nguồn dữ liệu |

Ví dụ DynamoDB lỗi `ConditionalCheckFailedException` có thể được biểu diễn bằng error code cho log, nhưng response/exception hoặc SDK debug có thể mang request context. Với Kafka `ProducerRecord.toString()` hoặc logs có `ConsumerRecord.value()`, không ghi raw serialized event chứa profile. **Một DLQ không tự an toàn chỉ vì nó phục vụ debugging** — đây là kho dữ liệu thực tế với permission/retention riêng.
## 15. Distributed tracing OpenTelemetry: span không phải nơi lưu toàn bộ request

Tracing giúp xem hành trình:

```text
HTTP GET /learners/{learner}/progress
  -> MongoDB find progress
  -> Redis GET progress cache
  -> Neo4j read prerequisites
  -> HTTP 503
```

Một trace có thể cho biết thời gian của mỗi span, outcome và hệ thống liên quan mà **không cần** lưu learner ID, body, query values, connection password hoặc response data.

### 15.1. Chọn span attributes theo allowlist

| Thuộc tính | Có thể dùng? | Lưu ý |
| --- | --- | --- |
| `db.system.name= mongodb` | Thường có thể | Là loại kho, ít cardinality |
| `app.operation=PROGRESS_LOOKUP` | Có, nếu operation là enum | Không dùng raw query text làm tên |
| `app.error_category=TIMEOUT` | Có | Từ bộ mã server-side |
| `http.request.method=GET` | Có | Không log toàn request headers |
| `http.route=/learners/{id}/progress` | Có | Template không chứa ID thực |
| `http.response.status_code=503` | Có | Không chứa body |
| `db.query.text` / `db.statement` | **Rủi ro** | Có thể chứa raw queries/literals; kiểm tra instrumentation/version và loại bỏ khi cần |
| `db.query.parameter.*` | **Không** trong telemetry phổ thông | Có thể chứa PII/secrets |
| `url.full` / raw path | Cần tránh hoặc sanitize | Có thể chứa tokens/query string/user IDs |
| `http.request.header.authorization` | **Không** | Bearer/API key |
| `enduser.id` / `user.id` | Chỉ khi policy cho phép và có pseudonymization | Có thể là PII/high cardinality |
| `exception.message` / `exception.stacktrace` | **Rủi ro cao** | Có thể chứa query, URL, credentials hoặc PII |
| `server.address`/peer address | Tùy phân loại hạ tầng | Có thể tiết lộ topology nội bộ |

**Lưu ý về phiên bản:** Tên thuộc tính của OpenTelemetry Semantic Conventions và cấu hình auto-instrumentation có thể thay đổi giữa các phiên bản. Một số agent mặc định đã redact một số giá trị nhưng **không thể giả mọi instrumentation và mọi phiên bản đều an toàn**. Kiểm tra các span thực được xuất ra, đặc biệt trong lỗi, khi đổi driver/agent hoặc bật capture body/statement.

### 15.2. Java OpenTelemetry API: chỉ set attributes an toàn

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;

final class SafeSpanEvents {
    static void mongoTimeout() {
        Span span = Span.current();

        span.setAttribute("db.system.name", "mongodb");
        span.setAttribute(
            "app.db.operation", "PROGRESS_LOOKUP");

        span.setAttribute(
            "app.db.error_category", "TIMEOUT");
        span.setStatus(StatusCode.ERROR);

        span.addEvent(
            "database_operation_failed",
            Attributes.of(
                AttributeKey.stringKey("app.error_category"),
                "TIMEOUT"
            )
        );
    }
}
```

Đoạn mã cố ý **không gọi `span.recordException(throwable)`**, vì việc record exception có thể thêm message/stack trace chứa dữ liệu nhạy cảm vào span event. Nếu framework/APM agent tự ghi exception, phải rà soát và cấu hình chính sách capture tương ứng. `Span.current()` dùng context hiện hành; với async callbacks cần propagation đúng, nếu không span có thể sai hoặc không ghi nhận được.

**Không đưa** `Throwable.getMessage()` làm `StatusCode.ERROR` description hoặc span attribute. Đặt status code và failure category là đủ cho phần lớn dashboard; thông tin chẩn đoán sâu dùng quy trình tách biệt.

### 15.3. `tracestate` và `baggage` là đường lan truyền rộng

Trace context thường đi qua HTTP/gRPC/message headers giữa nhiều dịch vụ. Baggage được thiết kế để mang key-value trong distributed context, vì vậy có thể lan tới nhiều service và APM exporter. Không đưa email, `tenantSecret`, Authorization, refresh token hoặc nội dung document vào baggage. Ở trust boundary bên ngoài, áp allowlist hoặc bỏ những baggage keys không được tin cậy; không coi dữ liệu baggage từ client là thông tin phân quyền.

### 15.4. Sampling không phải redaction

“Chỉ sample 1% traces” không bảo đảm không rò secret. Mỗi trace được chọn vẫn có thể chứa toàn bộ token. Sampling giảm **số lượng dữ liệu**, không làm từng record an toàn hơn. Redact/minimize trước khi capture; sampling để tối ưu chi phí/hiệu năng sau đó.

### 15.5. HTTP route, database operation và span name

Span name nên là nhãn tổng quát như `GET /learners/{id}/progress` hoặc `MongoDB PROGRESS_LOOKUP`, không phải `GET /learners/alice@example.com` hoặc `find({email:"..."})`. Một span name chứa ID thực tạo rò rỉ ngay cả khi mọi attributes đã được làm sạch.

## 16. Metrics: high-cardinality labels vừa tốn chi phí vừa làm lộ dữ liệu

Một số người tránh log raw user ID nhưng lại đưa nó thành metric label:

```text
db_query_failures_total{
  store="mongodb",
  tenant_id="t1",
  user_id="u42",
  email="learner@company.com",
  error="duplicate key {email: ...}"
}
```

Cấu trúc này có ba vấn đề: rò PII, **cardinality bùng nổ** theo users/requests, và giá trị `error` từ thư viện có thể thay đổi tùy dữ liệu. Một metric nên chỉ có các dimensions hữu hạn:

```text
db_query_failures_total{
  store="mongodb",
  operation="PROGRESS_UPSERT",
  error_category="DUPLICATE_KEY"
}
```

### 16.1. OpenTelemetry Java Metrics: nhãn từ enum

```java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

final class SafeDbMetrics {
    private final LongCounter failures;

    SafeDbMetrics(Meter meter) {
        this.failures = meter
            .counterBuilder("app.db.operation.failures")
            .setUnit("{failure}")
            .build();
    }

    void recordFailure(
            StoreKind store,
            DbOperationKind operation,
            FailureCategory category) {

        failures.add(1, Attributes.builder()
            .put("db.system", store.name())
            .put("app.operation", operation.name())
            .put("app.error_category", category.name())
            .build());
    }
}
```

Số giá trị của ba enum bị giới hạn bởi ứng dụng. **Không** thêm `learnerId` hoặc raw query string để “debug từng user” trên metrics. Nếu cần liên kết một exemplar tới trace, exporter/backend phải thực hiện theo cơ chế được cấu hình và chính sách truy cập trace, không coi exemplar là quyền đọc dữ liệu riêng tư.

### 16.2. HMAC ID cũng không nên mặc định làm metric label

Một HMAC reference không lộ ID thô nhưng vẫn có **một giá trị khác cho mỗi user**. Đưa nó vào metric label vẫn gây high cardinality và liên kết hành vi. HMAC phù hợp hơn cho **restricted audit/correlation log** với mục đích rõ ràng, không phải cho time-series metric tags.

### 16.3. Khi nào cần phân tích theo tenant?

Một dashboard SRE có thể cần biết tenant nào bị ảnh hưởng. Ưu tiên:

- Metric tổng theo store/operation/error class.
- Báo cáo tenant-specific trong hệ analytics có **RBAC và retention riêng** nếu cần.
- Tenant cohorts hữu hạn như `SMALL/MEDIUM/LARGE`, do server xác định từ nguồn tin cậy, nếu không tiết lộ danh tính.
- On-call drill-down qua trace/log có quyền, không gắn trực tiếp mọi tenant ID vào Prometheus labels.

## 17. Collector, exporter và log storage: dữ liệu sai có thể bị sao chép nhiều lần

Ngay cả khi application không ghi PII ở log, driver agents, proxy hay collectors vẫn có thể tạo/copy dữ liệu khác. Xem xét toàn tuyến:

```mermaid
flowchart LR
    A["Java app / driver / proxy"] --> C["OTel / log collector"]
    C --> F["Filter / redaction processor"]
    F --> X["Telemetry exporter"]
    X --> S["Log/Trace backend"]
    S --> D["Dashboards/alerts"]
    S --> E["Exports, archives, backups"]
    E --> R["Retention / deletion workflow"]
```

**Điểm quyết định:** Nếu nguồn đã phát raw secret tới collector qua mạng, một filter ở backend đến sau **không thu hồi được việc dữ liệu đã truyền**. Nếu collector ghi debug buffer hoặc error logs trước processor, secret có thể lọt ngay trong collector. **Sanitize tại nguồn** là hàng rào đầu tiên; collector là lớp phòng thủ bổ sung.

### 17.1. Ví dụ cấu hình OTel Collector transform để loại một số attribute

Ví dụ minh họa cú pháp OTTL/transform processor, cần xác minh với **phiên bản OpenTelemetry Collector thực tế** và thứ tự processors trong pipeline:

```yaml
processors:
  transform/sanitize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - delete_key(attributes, "db.query.text")
          - delete_key(attributes, "db.statement")
          - delete_key(attributes, "url.full")
          - delete_key(attributes, "http.request.header.authorization")
          - delete_key(attributes, "exception.message")
          - delete_key(attributes, "exception.stacktrace")
```

Đây **không phải cấu hình collector hoàn chỉnh**: chưa có receivers/exporters/service pipelines, chưa chứng minh attributes/log records/baggage đều đã được xử lý. `error_mode: ignore` có thể khiến một lỗi transform bị bỏ qua, nên **cần kiểm thử đầu ra** và alert khi sanitizer không hoạt động. Tránh tưởng đây là bằng chứng không có secrets: raw user data cũng có thể nằm trong `span.name`, custom attributes, events, logs, resource attributes, headers hoặc metric labels khác.

### 17.2. Thứ tự processors rất quan trọng

Nếu exporter gửi bản sao thô **trước** processor sanitize, cấu hình tồn tại nhưng không bảo vệ đường rò đó. Mỗi pipeline logs/traces/metrics cần được kiểm tra:

1. Receiver nhận từ nguồn nào?
2. Sanitizer/allowlist chạy trước exporter chưa?
3. Có route hoặc exporter nào bỏ qua sanitizer không?
4. Connector retry queue/file storage có lưu dữ liệu thô không?
5. Collector self-logs có ghi payload khi parse/export lỗi không?
6. Các backup/archives có cùng policy không?

Một dashboard ẩn trường `token` không loại secret khỏi tracing index, log archive hoặc DLQ nếu chúng lưu bản thô.

### 17.3. TLS, RBAC, encryption at rest và retention

- Bảo vệ traffic agent → collector → backend bằng TLS/mTLS khi phù hợp; hạn chế endpoint collector được truy cập.
- Phân quyền theo chức năng, môi trường và tenant; production logs chỉ cho nhóm có nhu cầu.
- Mã hóa lưu trữ theo policy, quản lý khóa và quyền giải mã tách bạch.
- Thời hạn giữ log/trace/metrics theo mục đích, không giữ vô hạn vì “có thể cần debug”.
- Có audit ai tra cứu/xuất/đổi cấu hình retention; giới hạn bulk export, download và forward sang tickets.
- Nếu policy yêu cầu xóa một dữ liệu, đánh giá index, object storage, archive, snapshots và bên xử lý dữ liệu thứ ba.
- Hạn chế dashboard links đã share công khai và alert webhook tới chat rooms không có đủ quyền.

### 17.4. Multi-tenant log isolation

Một ứng dụng có thể xử lý nhiều tenant trên cùng cluster. Log search backend cần tránh kịch bản nhân viên hỗ trợ tenant A truy cập log chứa metadata tenant B. Có thể tách index/namespace/role ở mức thích hợp hoặc cung cấp portal đã lọc server-side. **Không để người dùng tự truyền `tenantId` vào query log search rồi coi đó là authorization.**

## 18. Audit logs khác operational logs: ai đã làm gì không đồng nghĩa log toàn bộ data

Operational logs trả lời “hệ thống lỗi ở đâu?”. **Audit logs** trả lời “ai đã thực hiện hành động nhạy cảm, lúc nào, tác động gì, có được phép không?”. Audit có thể cần giữ actor/target identity vì mục đích điều tra và trách nhiệm, nhưng phải có **phân loại và bảo vệ cao hơn** chứ không ghép chung vào log debug.

| Operational logging | Audit logging |
| --- | --- |
| Store/operation/status/latency | Actor reference, hành động, đối tượng, quyết định quyền |
| Lấy mẫu hoặc tổng hợp thường được phép | Cần đầy đủ theo policy kiểm toán |
| Retention ngắn hơn tùy mục đích | Retention theo nghĩa vụ/quy trình riêng |
| SRE xem để xử lý vận hành | Security/compliance/owner có quyền được xác định |
| Không chứa payload/secret | Hạn chế dữ liệu tối thiểu cần chứng minh hành vi |
| Có thể xóa theo vòng đời telemetry | Có yêu cầu bảo toàn tính toàn vẹn/audit chain tùy chính sách |

### 18.1. Sự kiện audit có thể kiểm toán nhưng vẫn tối thiểu

```json
{
  "eventType": "ACCESS_DENIED",
  "actorRef": "pseudonymous-ref",
  "targetRef": "pseudonymous-target",
  "resourceType": "LEARNING_PROGRESS",
  "action": "READ",
  "decision": "DENY",
  "policyVersion": "access-policy-4",
  "occurredAt": "2026-11-29T08:13:00Z",
  "correlationId": "server-generated-random-id"
}
```

Không thêm raw `Authorization` token, password hoặc nội dung progress vào audit chỉ vì nó được giữ trong hệ bảo mật. Sự kiện `ACCESS_DENIED` cần có đủ ngữ cảnh kiểm toán nhưng tránh làm lộ chính thông tin mà truy cập đã bị từ chối.

### 18.2. Integrity và tamper resistance

Audit có thể cần cơ chế lưu append-only/WORM, quyền ghi tách quyền xóa, timestamp nhất quán, checksum/chain hash có quản lý khóa và chống sửa trái phép. Mức bảo đảm phụ thuộc hạ tầng và yêu cầu, **không** đạt được chỉ bằng việc ghi một file JSON. Logs riêng tư không chứng minh được tính chính xác nguồn dữ liệu nếu actor có thể tự tạo event giả.

### 18.3. “Bật debug tạm” cũng là thay đổi quyền thu thập

Quyết định bật verbose query logging nên có người phê duyệt, scope tenant/request nhỏ nhất, thời hạn tự hết hiệu lực, chính sách dữ liệu giả lập/redaction, audit thay đổi cấu hình và phương án dọn dữ liệu đã capture. Không để một feature flag do caller tự bật mà làm lộ request body/driver parameters của mọi user.

## 19. Log injection, format string và dữ liệu chưa tin cậy

Ngoài rò bí mật, log có thể bị **giả mạo nội dung**. Một field người dùng gửi:

```text
lessonTitle = "Java\n2026-11-29 ERROR user=admin action=deleted"
```

Nếu app log `"lessonTitle=" + lessonTitle` ra text file, newline có thể tạo dòng giả khiến người điều tra đọc sai. Tương tự raw tab/control chars, escape sequences và JSON fragments có thể phá bộ parser hoặc chèn field giả tùy collector.

### 19.1. Biện pháp ưu tiên

1. Không log input tùy ý nếu không cần.
2. Khi bắt buộc log một giá trị đã được phép, dùng **structured JSON serialization** và escape control characters đúng chuẩn.
3. Validate độ dài, encoding và loại ký tự ở entry point phù hợp.
4. Không xây log message từ format string do user cung cấp.
5. Không để user tự chọn `eventName`, `severity`, `traceId` hoặc `sourceService` trong sự kiện đã tin.
6. Test log parser với CR/LF, tabs, Unicode, JSON injection và chuỗi có dấu ngoặc.
7. Không ghép raw `exception.toString()` vào structured metadata vì exception có thể chứa input.

### 19.2. Ví dụ sai và đúng

```java
// Sai: title là input chưa tin cậy, có thể chứa newline/PII.
logger.info("Learner searched for " + queryText);

// Chưa đủ: SLF4J placeholder không tự làm PII an toàn.
logger.info("Learner searched for {}", queryText);

// Tốt hơn: chỉ ghi metadata đã cho phép.
logger.info(
    "search_completed operation={} queryLengthBucket={} results={}",
    "KNOWLEDGE_SEARCH",
    "100-499",
    12
);
```

SLF4J parameterization hữu ích cho định dạng và hiệu năng, nhưng **không phải một kỹ thuật redaction**. Nếu value nhạy cảm vẫn được truyền vào logger, nó vẫn có thể bị xuất ra.

## 20. Crash reports, heap dumps, profiling và APM snapshot

Ngay cả khi application logs sạch, **heap dumps**, `jstack`/thread diagnostics, core dumps, error-reporting snapshots hoặc profiler có thể chứa:

- Token và password dưới dạng chuỗi trong memory.
- MongoDB/Redis/Cassandra connection credentials.
- Request body, cookies, query parameters, session values.
- Neo4j/CQL/MongoDB bound data hoặc cursor results.
- Encryption keys, cached document contents và PII.

**Không coi crash dumps là telemetry công khai.** Chúng cần quyền truy cập rất hạn chế, mã hóa, retention ngắn, phân biệt production/test và quy trình xóa theo chính sách. Một APM vendor có tính năng “capture local variables” hoặc “request body capture” phải được xem là thu thập dữ liệu có rủi ro và cần đánh giá riêng.

### 20.1. Exception capture tự động

Các công cụ Sentry, OpenTelemetry, APM SDK hoặc framework web có thể tự ghi exception message, stack trace, request URL, headers và “user context”. Cần cấu hình:

- Disable hoặc filter request body và auth headers tại SDK.
- Kiểm tra `beforeSend`/scrubber/hooks tương đương theo phiên bản.
- Không gửi raw user ID/email nếu policy không cho phép.
- Redact exception message/stacktrace theo khả năng trước exporter; với lỗi DB nhạy cảm ưu tiên category-only.
- Xác nhận error events trong backend sau khi đổi cấu hình, không chỉ nhìn file config.

### 20.2. Không lưu secret trong tên thread hay exception wrapper

Đôi khi dev đặt `Thread.currentThread().setName("user-"+email)` hoặc tạo exception `new IllegalStateException("Failed for " + token)`. Ngay cả khi logger không gọi `exception.getMessage()`, thread dumps và monitoring agents vẫn có thể thu thập những chuỗi đó. Tên thread và exception message cũng là đường truyền dữ liệu, không phải vùng “chỉ nội bộ”.
## 21. Cấu hình production: mặc định ít thông tin, mở rộng có kiểm soát

Để bảo vệ môi trường production, cần chính sách **cấu hình không bật verbose logging ngoài ý định**. Một đoạn Spring Boot YAML định hướng:

```yaml
# Ví dụ cấu hình Spring Boot, phải rà lại tên logger theo driver version.
logging:
  level:
    root: INFO
    org.mongodb.driver.protocol.command: WARN
    io.lettuce.core.protocol: WARN
    com.datastax.oss.driver: WARN
    org.neo4j.driver: WARN

server:
  error:
    include-exception: false
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
```

**Không xem cấu hình này là bằng chứng đã hết rò rỉ.** Logger category và tùy chọn driver phụ thuộc phiên bản; log từ gateway, JDBC clients, OpenTelemetry agent, APM SDK, Spring Security, ORM/SQL logging, proxy và Cloud SDK có thể đi đường khác. Spring Boot `server.error.*` chủ yếu chi phối error handling mặc định, không sửa một `@RestControllerAdvice` tự viết nếu handler đó trả raw exception. Cần test **response thực tế** và các destinations thật.

### 21.1. Các thay đổi nguy hiểm cần review

| Thay đổi | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Root/driver log level chuyển sang TRACE | Query, parameters, protocol và errors có thể xuất hiện | Review + test với canary secrets |
| Bật `http-body capture` của APM | Ghi credential và PII từ request/response | Disable theo mặc định, chỉ bật trong môi trường dữ liệu giả |
| Log `exception.getMessage()` để “dễ debug” | Exception có thể chứa query/value/URI | Error category allowlist |
| Log toàn bộ `MDC`/`Baggage` | Có thể chứa user/tenant/auth context | Chỉ cho keys được duyệt |
| Bật Mongo `CommandListener` ghi `getCommand()` | Lộ filters/documents | Chỉ ghi commandName/timing |
| Redis `MONITOR` | Lộ keys và arguments | Không chạy thường trực trên production |
| Neo4j server query parameter logs | Lộ params của Cypher | Tắt/hạn chế theo version |
| Cassandra request tracing mọi lệnh | Lộ query metadata, tăng chi phí | Sampling có mục đích và data review |
| Gửi telemetry sang vendor mới | Thay phạm vi dữ liệu/retention | Đánh giá quyền truy cập, processor và hợp đồng |
| Thêm metric label `userId` | High cardinality + PII | Lint/tag allowlist trong instrumentation |

### 21.2. Debugging khi log thiếu dữ liệu không phải lý do phá chính sách

Khi gặp vấn đề khó, tăng **độ chính xác của telemetry an toàn** trước khi thu thập nội dung nhạy cảm:

- Ghi `operation enum` và outcome category ở từng bước.
- Ghi `db timeout budget`, pool wait, retries, batch size, write concern/consistency level dạng enum.
- Ghi `request schemaVersion`, loại command và số field/bytes thay vì field values.
- Dùng trace/correlation ID liên kết nhiều thành phần.
- Có event counters cho validation failure, duplicate key, stale version, rejected-by-policy.
- Tạo environment với dữ liệu giả **giữ cùng phân bố** để tái hiện query plan/latency.
- Khi cần dữ liệu thật, thực hiện điều tra có phạm vi hẹp, phê duyệt, bảo vệ truy cập, kiểm toán và retention.

## 22. Quy trình phát hiện và xử lý khi secret/PII đã rò vào log

Không được xử lý bằng cách **chỉ sửa logger rồi bỏ qua dữ liệu đã gửi**. Một secret vô tình xuất vào log có thể đã được sao chép sang alert, archive, support ticket và hệ ngoài.

### 22.1. Các bước phản ứng được phân biệt

1. **Khoanh vùng:** Xác định chính xác loại dữ liệu (secret, token, email, hồ sơ), time window, service, sinks, tenant phạm vi và quyền truy cập.
2. **Ngăn nguồn rò:** Deploy cấu hình/code dừng capture, không để worker tiếp tục tạo records mới chứa secret.
3. **Giảm quyền khai thác:** Với credential/token bị lộ, phối hợp chủ sở hữu để **revoke/rotate** hoặc vô hiệu hóa trong hệ có thẩm quyền; không chờ xóa log xong mới làm.
4. **Tìm các bản sao:** Kiểm tra collector buffers, log indexes, traces, metrics/exemplars, exports, alert webhooks, tickets, backups, DLQ và vendor retention.
5. **Containment:** Hạn chế quyền đọc/export, tạm chặn chia sẻ và liên kết công khai; làm theo quy trình incident của tổ chức.
6. **Purge/retention:** Xóa hoặc áp policy dọn dữ liệu ở những nơi hỗ trợ, tôn trọng legal hold và quy định hiện hành; ghi nhận giới hạn của backups.
7. **Assess impact:** Ai đã truy cập dữ liệu, trong bao lâu, có dấu hiệu sử dụng sai, nghĩa vụ thông báo/điều tra nào áp dụng?
8. **Prevent recurrence:** Test canary + denylist/allowlist, review instrumentation, cấu hình CI và quy trình approval.
9. **Audit:** Ghi lại evidence và remediation trong kênh an toàn, **không** sao chép secret vào incident ticket hoặc email.
10. **Verify:** Tạo lại tình huống với dữ liệu tổng hợp và xác nhận các sinks không còn nhận canary.

### 22.2. Không trả lời “đã xóa hết” nếu còn bản sao

Xóa một entry khỏi giao diện log search không chứng minh nó đã bị xóa khỏi object storage, replicas, immutable archive hoặc hệ alert. Khi báo cáo sự cố cần nêu **phạm vi đã kiểm tra, điểm có thể đã được phát tán và giới hạn kỹ thuật**. Với dữ liệu cá nhân/secret, chuyển quyết định cần thông báo tới nhóm security/privacy theo quy trình; không suy đoán yêu cầu pháp luật từ mã kỹ thuật.

### 22.3. Canary secrets để phát hiện capture trước sự cố thật

Trong test/staging, dùng các chuỗi **giả lập cố ý độc nhất** như:

```text
TEST-DO-NOT-LOG-SECRET-7af8c3
TEST-EMAIL-DO-NOT-LOG@example.invalid
TEST-REDIS-KEY-WITH-PII-5f8d
```

Đưa chúng vào HTTP header, body, MongoDB filter, Redis key, Cassandra binds, Neo4j params và exception message giả. Sau đó tìm **toàn bộ sinks** của test: application logs, trace exports, collector logs, error responses, metrics labels. Canary không phải secret thật, nhưng kết quả chứa nó là bằng chứng rõ logger/capture chưa đạt chính sách.

## 23. Kiểm thử tự động: xác minh dữ liệu không lọt vào log/error/trace

Một security test không nên chỉ assert “HTTP trả 500”. Phải assert **không có giá trị nhạy cảm xuất hiện ở các đầu ra quan sát**.

### 23.1. JUnit 5 + Logback ListAppender: test safe logger

Giả sử môi trường test dùng Logback Classic làm backend của SLF4J:

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class SafeDatabaseLoggerTest {
    @Test
    void safeDiagnosticDoesNotContainSyntheticSecret() {
        Logger target = (Logger) LoggerFactory.getLogger(
            SafeDatabaseLogger.class);

        ListAppender<ILoggingEvent> sink = new ListAppender<>();
        sink.start();
        target.addAppender(sink);

        try {
            // Secret có thể nằm trong exception của driver,
            // nhưng logger không hề nhận exception đó.
            String secret = "TEST-DO-NOT-LOG-SECRET-7af8c3";
            IllegalStateException driverFailure =
                new IllegalStateException(
                    "duplicate key token=" + secret);

            SafeDbDiagnostic d = new SafeDbDiagnostic(
                StoreKind.MONGODB,
                DbOperationKind.PROGRESS_UPSERT,
                FailureCategory.DUPLICATE_KEY,
                1,
                23,
                "73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7"
            );

            // Chỉ call API safe logging có cấu trúc.
            SafeDatabaseLogger.failed(d);

            String output = sink.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .collect(Collectors.joining("\\n"));

            assertFalse(output.contains(secret));
            assertFalse(output.contains("duplicate key token="));
            assertFalse(output.contains("learner@company.com"));
            assertTrue(output.contains("DUPLICATE_KEY"));
        } finally {
            target.detachAppender(sink);
            sink.stop();
        }
    }
}
```

**Giới hạn test:** nó chứng minh **một callsite** không đưa secret qua `SafeDatabaseLogger`; biến `driverFailure` được cố tình tạo nhưng không truyền vào logger. Nó **không** chứng minh auto-instrumentation/driver logger/server logger cũng an toàn. Kết hợp với integration tests kích hoạt lỗi thật và capture telemetry exporters ở tầng test; tránh kết luận toàn hệ “không rò” từ một unit test.

Trong project có nhiều tests chạy song song, cần tránh test appender chung không được cô lập; có thể dùng logger riêng/test fixture hoặc đồng bộ test. Không chạy test trên production logs có dữ liệu thật.

### 23.2. Property-based/parameterized test cho JSON lồng nhau

Tạo payload giả có secrets ở nhiều vị trí:

```json
{
  "password": "TEST-SECRET-1",
  "authorization": "Bearer TEST-SECRET-2",
  "profile": {
    "contact": {
      "email": "test-user@example.invalid",
      "phone": "000-000-0000"
    }
  },
  "filter": {
    "email": "test-user@example.invalid"
  },
  "query": "MATCH (n {token: 'TEST-SECRET-3'})",
  "uri": "redis://:TEST-SECRET-4@localhost:6379"
}
```

Gửi qua những paths mà hệ có thể log: validation failure, database write error, retry exception, 4xx/5xx responses, change streams. Kiểm tra tất cả chuỗi canary đều **không có trong log, trace, metric labels và HTTP error body**. Với chương trình compliance, có thể dùng thêm scanner cho mẫu token/PII, nhưng scanners không thay thế allowlist và kiểm chứng thực tế.

### 23.3. Test lỗi driver với dữ liệu nhạy cảm giả

| Kho/đường | Cách tạo lỗi trong test | Điều phải kiểm chứng |
| --- | --- | --- |
| MongoDB duplicate key | Hai docs cùng unique email giả | `E11000` được map thành category; không có duplicate value trong log/API |
| MongoDB command monitoring | `find` có filter `email` giả | `CommandListener` không ghi BSON filter |
| Redis timeout | Key chứa token giả, backend không trả | Log không chứa key/URI/command value |
| Redis keyspace notifications | Event `expired` với key giả | Subscriber không log key |
| Cassandra invalid CQL | Value chứa canary giả | Lỗi chỉ ghi `INVALID_QUERY`, không raw CQL/params |
| Cassandra LWT conflict | Current row chứa secret giả | Log không có current row |
| Neo4j syntax/constraint error | Cypher params chứa email giả | Log không có params và exception message |
| DynamoDB condition failure | `ExpressionAttributeValues` có dữ liệu giả | Không log SDK request object |
| HTTP validation | Body có password giả, dữ liệu sai | Problem response không echo value |
| HTTP auth failure | Authorization Bearer canary | Proxy/Java/APM không log token |
| OTel trace capture | Instrumentation với query chứa canary | Spans/events không giữ raw `db.query.text`/exception |
| Error reporting SDK | Throw exception với canary trong message | Error event đã loại bỏ hoặc chặn capture nhạy cảm |
| Kafka DLQ | Event chứa profile giả | Đường logging/alert không in DLQ payload |
| Crash dump exercise | Memory có secret giả | Dump không bị upload công khai, có quyền/retention hạn chế |

### 23.4. Test log injection

```text
Input:
  "learning\n2026-11-29 ERROR user=admin secret=TEST-SECRET"

Expected:
  No raw input value in operational logs.
  If an approved field must be logged, JSON escaping preserves
  one structured event instead of fabricating a second log line.
```

Nếu test chỉ tìm `secret` nhưng không xác minh parser/serialization, một newline injection có thể không được phát hiện. Kiểm tra structured layout, delimiters và các downstream transformations.

### 23.5. Test trace propagation và context leak

Tạo hai requests A/B đồng thời, dùng thread pool hoặc WebFlux. Đảm bảo `correlationId` của A không xuất hiện trong logs của B, MDC được clear, và `baggage` từ request A không bị gắn vào B. Cần test các boundary có async callbacks, retries và thread reuse, không chỉ synchronous happy path.

## 24. Một ca điển hình: lỗi ghi tiến độ đa kho

Giả sử client gọi:

```http
POST /api/progress
Authorization: Bearer TEST-DO-NOT-LOG-SECRET-7af8c3
Content-Type: application/json

{
  "tenantId": "t1",
  "learnerEmail": "test-user@example.invalid",
  "lessonId": "l03",
  "comment": "Thông tin riêng tư",
  "completed": true
}
```

Java xử lý:

1. Xác thực, lấy tenant từ security context, **không tin body `tenantId` để cấp quyền**.
2. Thực hiện `UpdateOne` MongoDB có unique key/optimistic version.
3. Invalidate Redis cache key đã có định dạng riêng; không log raw key/value.
4. Đồng bộ Neo4j quan hệ hoàn thành qua outbox/consumer.
5. Một MongoDB error chứa message có `learnerEmail` và index; nếu truyền nguyên exception vào logger, PII có thể lọt.
6. Một retry gặp timeout chưa rõ kết quả; API phải dùng request/operation ID để đối soát, **không** tự in raw payload.

### 24.1. Ví dụ phản hồi không an toàn

```json
{
  "status": 500,
  "message": "E11000 duplicate key { email: 'test-user@example.invalid' }",
  "query": "{learnerEmail: 'test-user@example.invalid'}",
  "connection": "mongodb://user:password@db.internal:27017",
  "stackTrace": "com.mongodb... full exception ..."
}
```

Đây là **phản ví dụ không được triển khai**: response làm lộ email, password, query, topology và stack trace. Tương tự, log `"Mongo failure: " + exception` có thể đưa thông tin đó tới hệ thống tìm kiếm logs.

### 24.2. Ví dụ phản hồi theo contract an toàn

```json
{
  "type": "about:blank",
  "title": "Không thể hoàn tất yêu cầu",
  "status": 503,
  "detail": "Dịch vụ tạm thời không sẵn sàng.",
  "referenceId": "73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7"
}
```

`503` chỉ là **minh họa khi backend tạm không sẵn sàng**. Nếu có bằng chứng duplicate/optimistic conflict phù hợp, API có thể trả `409` với message an toàn; nếu ghi đã xảy ra nhưng mất ACK, cần phản hồi theo hợp đồng xử lý unknown outcome, tránh nói “chưa lưu” khi không chắc.

### 24.3. Log và trace an toàn tương ứng

```text
INFO http_request_completed
  route=POST /api/progress
  status=503
  durationMs=251
  correlationId=73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7

WARN db_operation_failed
  store=MONGODB
  operation=PROGRESS_UPSERT
  errorCategory=UNKNOWN_OUTCOME
  attempt=2
  durationMs=210
  correlationId=73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7

DEBUG redis_cache_invalidated
  type=PROGRESS
  outcome=NOT_ATTEMPTED

TRACE:
  http.route=POST /api/progress
  app.db.operation=PROGRESS_UPSERT
  app.db.error_category=TIMEOUT
  status=ERROR
```

Trong sản phẩm thực, mã trạng thái Redis phải phản ánh đúng các bước đã chạy; `NOT_ATTEMPTED` chỉ dùng nếu cache invalidation chưa được thực hiện, không gán mặc định. Không ghi `tenantId`/`learnerEmail`/comment/raw Redis key vào telemetry phổ thông. Đội vận hành dùng correlation ID và error category để triage; muốn đọc dữ liệu nguồn phải đi đường đã được phân quyền.

### 24.4. Đánh đổi khi giảm log

Không có raw query/payload khiến root-cause analysis khó hơn trong một số tình huống. Phương án không phải bỏ chính sách, mà là tăng khả năng tái hiện bằng:

- Trace duration, span outcomes, query plan trong môi trường dữ liệu giả.
- Schema version, model/driver version, query template ID cố định.
- Thống kê pool saturation, retries, network/reset, write concern.
- Idempotency/operation ledger với quyền hạn cao và PII tối thiểu.
- Test với canary và dữ liệu tổng hợp có cùng phân bố/index.
- Quy trình break-glass khi thực sự cần xem bản ghi có quyền.
## 25. Bài tập thực hành: lập chính sách telemetry cho dịch vụ Java–NoSQL

Một nhóm phát triển ứng dụng học tập vận hành:

- MongoDB lưu hồ sơ học viên, progress, outbox events.
- Redis lưu cache, session và rate limit counters.
- Cassandra lưu lịch sử hoạt động theo tenant/user.
- Neo4j lưu quan hệ người học, bài học và kỹ năng.
- OpenTelemetry Java instrumentation phát logs/traces/metrics tới collector.
- Một API gateway và APM vendor ghi nhận lỗi/độ trễ.
- Một team hỗ trợ có quyền tra cứu một phần thông tin để xử lý tickets.

Các tình huống xảy ra:

**A.** Một dev thêm `logger.error("Error", exception)` ở handler MongoDB `E11000`; message của exception chứa `learnerEmail`.

**B.** Để điều tra Redis timeout, một operator bật `MONITOR` và dùng terminal capture, vô tình lưu session keys.

**C.** Cassandra query được xây bằng nối chuỗi `"WHERE email='"+email+"'"`; agent lưu `db.query.text` khi lỗi.

**D.** Neo4j debug logging ghi Cypher parameters chứa user ID, kỹ năng và dữ liệu học tập.

**E.** Bằng cách bật OpenTelemetry instrumentation cho HTTP, logs có `http.url` chứa `?token=...` và `exception.stacktrace`.

**F.** Security team thấy một log archive chứa credential production từ ba tuần trước, trong khi credential vẫn còn hiệu lực.

### 25.1. Câu hỏi

1. Hãy định nghĩa **secret**, **PII**, **linkable identifier**, **business-private data** và **safe operational metadata** trong hệ trên.
2. Vì sao `exception.getMessage()` không nên được đưa trực tiếp vào API response hoặc log?
3. Phân biệt redaction, masking, HMAC pseudonymization và encryption bằng ví dụ cụ thể.
4. Vì sao `SHA-256(email)` không đủ chống tra ngược đối với email phổ biến?
5. HMAC reference có trở thành dữ liệu vô danh không? Vì sao?
6. Vì sao SQL/CQL/Cypher parameterized query không bảo đảm query **logs** an toàn nếu agent capture bind values?
7. Kể tên ít nhất ba điểm phát tán secrets ngoài application logger.
8. Đề xuất `SafeDbDiagnostic` cho một MongoDB timeout, chỉ chứa các trường từ allowlist.
9. Thiết kế một HTTP ProblemDetail khi Redis hoặc Neo4j unavailable mà không lộ host/key/query.
10. Vì sao client có correlation ID vẫn không được xem log raw tương ứng nếu không có quyền?
11. `MDC` cần cleanup ở đâu? Vì sao async execution làm test đơn giản chưa đủ?
12. Khi incoming `X-Request-ID` chứa newline, ứng dụng nên xử lý ra sao?
13. Phân biệt `http.route` dạng template với raw path/query URL chứa PII.
14. Vì sao `logger.info("request={}", request)` vẫn có thể rò secrets mặc dù dùng SLF4J parameterization?
15. `MongoCommandStartedEvent.getCommand()` có thể chứa những gì?
16. Trường nào của MongoDB `MongoBulkWriteException` được log dưới dạng category và trường nào không nên log?
17. Nếu driver error chứa `dup key { email: ... }`, nên map thành `DUPLICATE_KEY` và phản hồi gì?
18. Với Lettuce Redis, vì sao key string cũng có thể là secret?
19. Redis `MONITOR` và keyspace notifications khác log application an toàn ở điểm nào?
20. Khi Cassandra LWT trả current row sau conflict, có nên in toàn row để debug không?
21. Neo4j `session.executeRead` có thể log gì mà lập trình viên không chủ động thêm logger?
22. Vì sao không đưa raw `Cypher params` vào transaction metadata/log?
23. Nếu OTel span chứa `db.query.text` và `exception.stacktrace`, cần chặn ở nguồn hay chỉ ở collector?
24. `Span.recordException` có thể tạo thêm thuộc tính/event nào cần xem xét?
25. Vì sao trace sampling 1% không thay redaction?
26. Một metric `db_failures{userId=...}` có rủi ro gì ngoài PII?
27. Nếu bắt buộc cần drill-down theo tenant, nên làm bằng cơ chế nào có quyền thay vì raw metric labels?
28. Audit log khác operational log ở những yêu cầu nào về retention và tính toàn vẹn?
29. Nếu app đã sửa nhưng collector vẫn có raw secret trong retry buffer, có thể kết luận đã khắc phục chưa?
30. Cách kiểm thử rằng `server.error.include-stacktrace=never` thực sự có hiệu lực với mọi error path?
31. Tạo canary token giả và mô tả cách kiểm tra từng nơi: gateway, logs, traces, metrics, alerts, exports, APM.
32. Vì sao test một `SafeDatabaseLogger` không chứng minh Neo4j server query logs sạch?
33. Một canary `lessonTitle` có newline cần được xử lý thế nào để ngăn log forging?
34. Nếu phát hiện password thật trong log archive, những bước đầu tiên trong incident response là gì?
35. Tại sao cần rotate secret dù có thể xóa log khỏi dashboard?
36. Vì sao một heap dump hoặc APM snapshot phải được xem là tài sản nhạy cảm?
37. Nêu các kiểm soát khi support team dùng `referenceId` để tra cứu incident.
38. Thiết kế cấu hình logger/agent mặc định và quy trình bật verbose diagnostics có phê duyệt.
39. Làm sao xác nhận field allowlist không bị phá khi driver/OTel agent được nâng phiên bản?
40. Chứng minh mức log mong muốn vẫn đủ quan sát `p99 latency`, retry count, DB pool saturation và unknown-write outcome.

### 25.2. Gợi ý đáp án

- **Tình huống A:** Thay log Throwable bằng `operation=PROGRESS_UPSERT`, `errorCategory=DUPLICATE_KEY` và `correlationId`; API chỉ trả message nghiệp vụ có kiểm soát, không echo email.
- **Tình huống B:** Không sử dụng Redis `MONITOR` làm nguồn log thường trực. Giảm quyền và thời gian capture, xem xét key chứa PII; rotate/revoke nếu có token thực bị phát tán.
- **Tình huống C:** Sử dụng CQL prepared/bind parameters, đồng thời kiểm soát agent không capture `db.query.text` có literals hay bind values; kiểm tra exporter thật.
- **Tình huống D:** Ghi enum `GRAPH_SKILL_QUERY` và latency; hạn chế server query/parameter logging, quyền truy cập và retention.
- **Tình huống E:** Không capture raw URL/auth/exception stack; dùng route template, HTTP status, server-generated ref; lọc thêm tại collector.
- **Tình huống F:** Dừng nguồn rò, revoke/rotate credential, giới hạn quyền, kiểm tra các bản sao logs/traces/alerts/backups và làm quy trình incident. Chỉ xóa dashboard không đủ.
- **Nguyên tắc chung:** Logging có cấu trúc từ allowlist ở nguồn, HMAC nếu cần correlation có chính sách, permission/retention/transport/storage controls, và kiểm thử canary trên toàn tuyến.
- **Testing:** Giả lập lỗi driver từng kho, kiểm HTTP problem body, logback sink, trace events/attributes, APM exports, gateway, metrics, DLQ và context propagation qua async workers.

## 26. Checklist phát hành logging và error handling an toàn

Trước khi đưa dịch vụ `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` lên production, hãy đối chiếu:

1. **Classification:** các secret, token, PII, business payload, user IDs và topology đã được phân loại?
2. **Data minimization:** application không log body/document/headers nguyên vẹn?
3. **Allowlist:** schema log được định kiểu; không có `Map<String,Object>` diagnostic tùy ý từ driver?
4. **No raw exception:** không log `Throwable`, `message` hoặc stack trace tùy tiện ở production?
5. **Error API:** các đường 4xx/5xx chỉ trả codes/details an toàn và correlation ID?
6. **Validation:** lỗi dữ liệu không echo giá trị email/password/tokens?
7. **Authorization:** error details không tiết lộ ID/record của tenant khác hoặc account enumeration?
8. **HTTP capture:** gateway, proxy, servlet filters, WebFlux, gRPC, GraphQL không log auth headers/body/query?
9. **Raw URL:** route template thay path/query có ID/token?
10. **MDC:** correlation ID được tạo/validate, cleanup qua `finally`/scope và context propagation async đúng?
11. **No credentials in context:** MDC, Baggage và tracestate không mang secrets?
12. **MongoDB:** command listener không log BSON command/filter/document?
13. **MongoDB errors:** duplicate key, write concern, bulk errors đã phân loại mà không log values?
14. **MongoDB CDC:** Change Streams `fullDocument`/`updateDescription` không bị log raw?
15. **Redis:** không log URI, AUTH args, key/value/session hoặc MONITOR output?
16. **Redis notifications:** keyspace events không trở thành log chứa session keys?
17. **Cassandra:** prepared statements tách bind values, driver tracing/request tracker không log CQL user values?
18. **Cassandra LWT:** không log current row từ conflict nếu chưa có quyền?
19. **Neo4j:** Cypher parameters/transaction metadata, driver và server query logs được kiểm soát?
20. **Additional stores:** DynamoDB item/attribute values, search query DSL, Kafka DLQ và vector embeddings được bảo vệ?
21. **OTel spans:** attributes/query text/exception messages được kiểm tra theo instrumentation version?
22. **OTel baggage:** untrusted baggage từ ngoại biên không tự lan secrets?
23. **Metrics:** labels hữu hạn theo enum, không có user ID/email/traceId trực tiếp?
24. **Collector:** mọi logs/traces/metrics pipelines dùng sanitizer/allowlist thích hợp, không có exporter bypass?
25. **Alerts:** alerts, dashboards, links và tickets không sao chép raw sensitive values?
26. **Vendor:** APM/logging vendor có quyền, retention, xử lý dữ liệu và scope rõ?
27. **Storage:** TLS, encryption at rest, RBAC, least privilege và audit truy cập được áp?
28. **Retention:** log/traces/metrics/archives/backups có chính sách vòng đời và xóa phù hợp?
29. **Break-glass:** verbose debugging chỉ qua phê duyệt, giới hạn scope/time và audit?
30. **Crash data:** heap dumps, core dumps và profiling snapshots không lộ cho người không có quyền?
31. **Log injection:** dữ liệu untrusted không trở thành log event giả/field giả?
32. **HMAC references:** secret key được bảo vệ/rotate, pseudonym vẫn được quản lý như dữ liệu có thể liên kết?
33. **Canary tests:** dùng synthetic secrets trong HTTP, MongoDB, Redis, Cassandra, Neo4j và exception paths?
34. **End-to-end telemetry tests:** xác minh sink/exporter thực, không chỉ unit test logger?
35. **Dependency upgrades:** sau nâng Spring Boot/driver/OTel/APM, kiểm lại captured attributes và driver verbosity?
36. **Incident response:** có runbook containment, credential rotation, archival purge và đánh giá ảnh hưởng?
37. **Observability sufficiency:** còn đủ latency/error category/retry/index type/trace ref để vận hành mà không cần PII?
38. **Privacy review:** mọi field mới trong diagnostics được security/data owner phê duyệt trước production?

## 27. Kết luận

**Che thông tin nhạy cảm trong log, dấu vết và dữ liệu lỗi** là một bài toán thiết kế dữ liệu và ranh giới tin cậy, không phải chỉ tìm chuỗi `password` rồi thay bằng `***`. Các driver NoSQL có thể mang dữ liệu người dùng qua command events, query parameters, exceptions và diagnostics; distributed tracing, metrics, HTTP error handlers, collectors, alerts và APM có thể nhân bản những dữ liệu đó ra nhiều hệ khác nhau.

Một thực hành vững chắc bắt đầu từ **không ghi dữ liệu không cần thiết**: dùng typed structured events và allowlist, phân loại lỗi bằng enum, không truyền raw `Throwable` hoặc query params vào logger, trả mã tham chiếu cho client, dùng HMAC/tokenization chỉ khi cần và có chính sách. Sau đó kiểm soát **từng tầng quan sát**: MongoDB `CommandListener`, Redis Lettuce/`MONITOR`, Cassandra `RequestTracker`/CQL, Neo4j Cypher/server logs, OpenTelemetry spans/baggage/metrics, và collector/exporters. Cuối cùng, thực hiện kiểm thử canary và quy trình incident phù hợp, vì một secret đã xuất khỏi ứng dụng có thể tồn tại ở nhiều bản sao ngay cả sau khi code đã được sửa.

Trong module **Bảo mật truy cập**, mục tiêu không phải loại bỏ mọi bằng chứng vận hành. Mục tiêu là **giữ đủ bằng chứng để xác định lỗi, độ trễ, retry và tính nhất quán của các kho NoSQL, mà không biến chính hệ thống observability thành nguồn rò dữ liệu**.

### Tài liệu tham khảo định hướng

- OWASP — Logging Cheat Sheet (loại dữ liệu không nên log, chống injection, quyền truy cập): https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- OWASP — Error Handling Cheat Sheet (thông báo lỗi không tiết lộ thông tin): https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html
- OWASP — Secrets Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
- OpenTelemetry — Semantic Conventions (HTTP, Database, Exceptions) theo phiên bản: https://opentelemetry.io/docs/specs/semconv/
- OpenTelemetry — Java instrumentation và SDK: https://opentelemetry.io/docs/languages/java/
- OpenTelemetry Collector — processors và transform processor: https://opentelemetry.io/docs/collector/
- Spring Framework — ProblemDetail/Error Responses: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html
- Spring Boot — Logging và error handling configuration: https://docs.spring.io/spring-boot/reference/features/logging.html
- MongoDB Java Sync Driver — Command monitoring: https://www.mongodb.com/docs/drivers/java/sync/current/monitoring-and-logging/monitoring/
- MongoDB — Security guidance và authorization/TLS: https://www.mongodb.com/docs/manual/security/
- Redis — Security guide: https://redis.io/docs/latest/operate/oss_and_stack/management/security/
- Redis — MONITOR command: https://redis.io/docs/latest/commands/monitor/
- Lettuce — User Guide: https://redis.github.io/lettuce/
- Apache Cassandra — Security and authentication/authorization: https://cassandra.apache.org/doc/latest/
- Cassandra Java Driver 4.x — Driver logging/configuration: https://docs.datastax.com/en/developer/java-driver/4.17/
- Neo4j — Java Driver Manual: https://neo4j.com/docs/java-manual/current/
- Neo4j — Operations Manual logging/configuration: https://neo4j.com/docs/operations-manual/current/monitoring/logging/
- AWS DynamoDB — Security, SDK logging and monitoring: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/security.html
- NIST — Digital Identity Guidelines (secrets, authenticators, privacy considerations): https://pages.nist.gov/800-63-4/









