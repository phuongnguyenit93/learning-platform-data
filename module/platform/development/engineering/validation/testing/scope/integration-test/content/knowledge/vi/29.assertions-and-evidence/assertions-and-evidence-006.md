# Đính kèm request, response hoặc message đã che dữ liệu nhạy cảm

Một integration test tạo đơn hàng qua HTTP, ghi PostgreSQL và phát sự kiện `OrderCreated` tới Kafka. Trên CI, test thất bại vì response trả `409` thay vì `201`. Để tìm nguyên nhân, nhóm phát triển bật log toàn bộ request, response và Kafka message. Artifact giúp nhìn thấy transaction bị từ chối, nhưng đồng thời chứa `Authorization: Bearer ...`, email người mua, địa chỉ giao hàng, cookie phiên và ghi chú thanh toán. Một lỗi nghiệp vụ nhỏ đã biến thành sự cố lộ dữ liệu qua hệ thống CI có nhiều người truy cập.

Bài **“Đính kèm request, response hoặc message đã che dữ liệu nhạy cảm”** thuộc chương **Assertion và bằng chứng** của mô-đun `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Trong phạm vi kiểm thử tích hợp, mục tiêu là xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu trong CI. Khi test thất bại, bằng chứng cần **giải thích vì sao assertion sai** nhưng không được tự trở thành đường phát tán secrets hoặc thông tin cá nhân.

**Mục tiêu học tập:**

- Phân biệt **assertion**, **observation**, **evidence**, **test artifact**, **diagnostic log** và **source of truth**.
- Thu thập request/response/message có ngữ cảnh nghiệp vụ, correlation ID, HTTP status, message key, topic, partition và thời điểm quan sát.
- Phân loại secrets, token, cookie, PII, payment/card data, identifiers và payload binary; chọn **data minimization** và **allowlist projection** trước khi lưu.
- Xây pipeline `capture → sanitize → validate → attach`, bảo đảm không có giai đoạn lưu raw payload ra kênh kém bảo vệ.
- Viết JUnit/Spring MVC/WebTestClient tests mà assertions kiểm **dữ liệu thật trong bộ nhớ** còn diagnostics chỉ giữ bản **đã che**.
- Tổ chức bằng chứng cho Kafka/RabbitMQ, database, external HTTP stubs, Redis/object storage và Testcontainers logs.
- Tránh rò rỉ qua nested JSON, query string, stack traces, binary multipart, Base64/JWT, file names, screenshots hoặc exception messages.
- Thiết kế masking tests có canary secrets, kiểm không lộ dữ liệu mà vẫn giữ đủ dấu vết để debug.
- Quản trị artifact CI: quyền truy cập, dung lượng, thời hạn lưu, xóa/thu hồi và cảnh báo khi hệ thống thu thập bị lỗi.
- Phân biệt test đã nhận response/ack với test đã chứng minh side effect **được commit**.

## 1. Tình huống xuyên suốt: một lỗi `OrderCreated` khó điều tra

Giả sử service `ordering-api` có luồng:

```mermaid
sequenceDiagram
    participant T as JUnit integration test
    participant API as Ordering API
    participant DB as PostgreSQL
    participant RELAY as Outbox relay
    participant K as Kafka
    T->>API: POST /orders (JSON + bearer token)
    API->>DB: INSERT order + outbox in transaction
    DB-->>API: Commit / rollback
    API-->>T: HTTP response
    RELAY->>DB: Poll committed outbox
    RELAY->>K: Publish OrderCreated
    K-->>T: Test consumer receives message
    T->>DB: Assert committed order/outbox
    Note over T,K: Evidence must be sanitized before persisted
```

Khi test lỗi, cần trả lời:

- Request **có** vào đúng endpoint, tenant và business operation không?
- Server trả HTTP status, content type và error code nào?
- Order và outbox có được **commit** không?
- Event đã được publish hay chỉ mới có durable outbox intent?
- Kafka consumer nhận message nào, qua topic/partition/offset nào?
- Correlation ID nào nối các ranh giới?
- Có retry, timeout, duplicate delivery hay conflict thật không?

Một raw body có thể trả lời vài câu hỏi nhưng làm lộ toàn bộ dữ liệu. Ngược lại, dòng log “test failed” quá nghèo nàn để chẩn đoán. Bài toán là thiết kế **bằng chứng tối thiểu, được bảo vệ, đúng ngữ nghĩa**.

### 1.1. Một failure report tốt

```text
scenarioId  = it-2d7c (test-owned alias)
testId      = CreateOrderIT.publishesEventAfterCommit
method      = POST
path        = /api/v1/orders
requestId   = req-7f20 (validated correlation alias)
status      = 409
errorCode   = ORDER_VERSION_CONFLICT
contentType = application/problem+json
itemCount   = 3
amountBand  = 10k..100k minor units
dbOrderRows = 0
outboxRows  = 0
kafkaEvents = 0
attempt     = 1
evidence    = sanitized
```

Những giá trị trên là **minh họa**, không phải bằng chứng thực tế của một lần test. Không có token, email, địa chỉ giao hàng hoặc note nội dung người dùng. Report giữ invariant bị vi phạm và các tín hiệu cần thiết để điều tra.

## 2. Assertion và bằng chứng không phải cùng một thứ

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Assertion** | Quyết định pass/fail dựa trên contract | `assertThat(status).isEqualTo(201)` |
| **Observation** | Kết quả test quan sát tại một ranh giới | HTTP response `409` |
| **Evidence** | Dữ liệu giải thích assertion đã thấy gì | Sanitized error code, response time |
| **Artifact** | Tệp/đối tượng giữ evidence sau test | `evidence.json`, log sanitized |
| **Source of truth** | Hệ thống xác định kết quả nghiệp vụ thật | Committed PostgreSQL row |
| **Correlation** | Liên kết observations trong một scenario | Run/test request ID |
| **Redaction** | Bỏ/che thông tin không nên công bố | `Authorization: [REDACTED]` |
| **Pseudonymization** | Thay ID có thể liên kết bằng alias/keyed digest | `user#A` |
| **Minimization** | Không thu thập dữ liệu không cần cho mục tiêu | Chỉ số lượng items |
| **Retention** | Quy tắc lưu/xóa artifact | Hết hạn theo CI policy |

**Một bằng chứng không thay thế assertion.** File JSON có request body không chứng minh order được commit; response `201` cũng không chứng minh event đến downstream consumer. Test phải có assertions ở đúng transaction/broker boundary, sau đó quyết định **phần nào của observations được phép đính kèm**.

### 2.1. Đừng biến evidence thành oracle không đáng tin

Nếu log ghi `outboxRows=1` từ một query chạy **trước commit**, nó không đủ để kết luận outbox bền vững. Khi báo evidence, ghi rõ thời điểm và loại observation:

```text
outboxIntentPersisted = true (committed DB read)
eventPublished        = unknown (producer future timed out)
consumerApplied       = false (processed-event ledger)
```

Đừng gộp ba giai đoạn trên thành `eventSent=true`.

## 3. Những nơi raw dữ liệu có thể rò rỉ trong integration test

| Kênh | Rủi ro | Cần bảo vệ |
|---|---|---|
| HTTP request | Bearer token, cookies, email, JSON fields | Headers, query, body |
| HTTP response | Profile, account, payment details | Error payload và success payload |
| Kafka/RabbitMQ message | PII, business IDs, credentials trong headers | Key, value, headers, metadata |
| Testcontainers logs | Driver URL, connection credentials, payload logs | Container log consumers |
| PostgreSQL SQL logs | SQL bind parameters, raw query literals | SQL text, parameter logging |
| WireMock/mock server | Recorded raw requests, headers/body | Request journal, diff output |
| Assertion failure | `expected`/`actual` dump toàn DTO | Custom assertions/messages |
| Stack trace | Exception message chứa secret/body | Sanitized diagnostics |
| CI console/stdout | Mọi output của tests và build | Redacting log pipeline |
| Attachments | JSON, XML, screenshot, HAR, PCAP | Artifact creation/upload |
| Report dashboards | Failure summary, labels, test names | Metadata classification |
| Multipart/file upload | Filename, document contents, image EXIF | Binary/file metadata |
| Metrics/traces | High-cardinality labels, exception attributes | Attribute allowlist |
| Dead-letter queue | Raw event chứa payload lỗi | DLQ ACL/retention/redaction |
| Test snapshot/golden file | Thông tin cá nhân bị commit vào repository | Synthetic data và review |

**Lỗi phổ biến:** sanitizer chỉ xử lý tệp đính kèm, nhưng test framework đã in raw DTO trong assertion message, HTTP client debug log hoặc stack trace trước khi sanitizer chạy. Cần nhìn toàn **đường đi của dữ liệu**, không chỉ thao tác thay chuỗi cuối cùng.

## 4. Phân loại dữ liệu và mức công bố phù hợp

| Dữ liệu | Ví dụ | Mẫu evidence phù hợp |
|---|---|---|
| **Secret/token** | Bearer JWT, API key, password, session cookie | Bỏ giá trị; ghi `present=true` |
| **Credentials kết nối** | JDBC URL có user/pass, SASL config | Mask hoặc chỉ service alias |
| **PII trực tiếp** | Email, phone, address, citizen ID | Field presence, type, length band |
| **Financial/regulated** | Card number, CVV, bank account | Không ghi; chỉ schema/status |
| **Free text** | Notes, description, stacktrace từ người dùng | Không ghi raw; tối đa content length |
| **Business identifiers** | Tenant ID, customer ID, order ID | Alias theo scenario hoặc HMAC có kiểm soát |
| **Operational metadata** | HTTP status, sanitized method/path | Có thể giữ nếu không user-controlled |
| **Schema metadata** | Content type, field set, message type | Allowlist và validate/truncate |
| **Timing** | Duration, retry number, commit timestamp | Có thể giữ khi không nhạy cảm |
| **Source text/binary** | PDF, image, multipart attachment | Size, media family, digest nếu được phép |
| **Sensitive derived info** | Account balance, health status, fraud flag | Phân loại theo domain, không mặc nhiên an toàn |

Đừng nghĩ “test data” mặc định vô hại. Một integration test có thể trỏ nhầm staging có dữ liệu thật, nhận provider sandbox response chứa email, hoặc upload file người dùng được dùng làm fixture. **Mặc định không thu thập raw payload**; chỉ cho phép raw synthetic data trong môi trường được kiểm soát khi đã có policy rõ.

### 4.1. Hash không đồng nghĩa đã ẩn danh

`SHA-256(email)` không phải biện pháp ẩn danh đáng tin cho dữ liệu có không gian đoán nhỏ: người có thể thử các email phổ biến và so digest. Khi cần liên kết một subject qua nhiều events, có thể dùng **HMAC với secret key được quản trị**, scope/rotation phù hợp, nhưng output vẫn là pseudonymous data cần bảo vệ. Nếu chỉ cần trong một test, alias ngắn `customer-A` thường ít rủi ro hơn.

## 5. Kiến trúc bằng chứng an toàn: capture → project → attach

```mermaid
flowchart TD
    SRC["HTTP / message / DB observation"] --> MEM["Ephemeral in-memory observation"]
    MEM --> CL{"Field classification known?"}
    CL -- No --> DROP["Drop / mark omitted"]
    CL -- Yes --> SAFE["Allowlisted typed projection"]
    SAFE --> LIMIT["Bound lengths, sanitize text, normalize IDs"]
    LIMIT --> VERIFY["Validate no forbidden markers, schema and size"]
    VERIFY -- Pass --> STORE["Write failure artifact with restricted access"]
    VERIFY -- Fail --> CLOSED["Fail closed: no raw upload"]
    STORE --> TTL["Retention + deletion"]
    MEM -. Forbidden .-> RAW["Raw console / global logger / CI artifact"]
```

**Nguyên tắc:** bằng chứng nên được xây như một **typed, safe projection** từ observation trong bộ nhớ, chứ không tuần tự hóa raw request rồi cố thay một số chuỗi nhạy cảm. Nếu không chắc một field có an toàn không, bỏ field đó.

### 5.1. Một bản ghi evidence có schema

```json
{
  "schemaVersion": "http-evidence-v1",
  "scenarioAlias": "scenario-7",
  "boundary": "ordering-api",
  "direction": "response",
  "http": {
    "method": "POST",
    "routeTemplate": "/api/v1/orders",
    "status": 409,
    "contentType": "application/problem+json",
    "durationMs": 87
  },
  "payload": {
    "fieldNames": ["type", "code", "message"],
    "errorCode": "ORDER_VERSION_CONFLICT",
    "messagePresent": true,
    "rawBodyOmitted": true
  },
  "sanitized": true
}
```

`messagePresent=true` hữu ích hơn việc ghi `message` raw, vì server error message có thể vô tình chứa email/token/request body. `routeTemplate` an toàn hơn full URL, nơi path/query thường có user-controlled IDs hoặc secrets. Mọi field được đưa vào evidence cần có nguồn, type và privacy classification.

### 5.2. Khi nào tạo evidence?

- **Trước assertion:** có thể lưu observation trong bộ nhớ nếu test cần nó để assert; chỉ chuyển thành safe projection khi cần.
- **Khi assertion fail:** attach phần safe projection của những ranh giới liên quan.
- **Khi test pass:** thường chỉ giữ metrics/summary; tránh ghi lại mọi payload thành artifact.
- **Khi infrastructure fail trước assertion:** ít nhất lưu stage/error category và connection alias; không cố đổ raw exception stack đầy đủ nếu nó có thể chứa credentials.

Nếu failure hooks chạy sau teardown và HTTP mock/test container đã đóng, cần tạo **sanitized snapshot trong lúc observation còn sẵn** rồi giữ trong per-test store. Snapshot này phải đủ nhỏ, không chứa raw bytes bị giữ lại vô thời hạn.

## 6. Ưu tiên allowlist projection thay vì blacklist thay chuỗi

Một sanitizer denylist kiểu:

```java
String safe = raw
    .replaceAll("password\":\"[^\"]+\"", "password\":\"***\"")
    .replaceAll("token\":\"[^\"]+\"", "token\":\"***\"");
```

có vấn đề: JSON escape, arrays, nested objects, field case khác nhau, URL-encoding, renamed fields, Base64, cookie và thông tin nhạy cảm trong `notes` có thể lọt. Regex không phải parser JSON đầy đủ; thay chuỗi sau khi raw đã được ghi vào console cũng quá muộn.

### 6.1. Allowlist theo business use-case

| Loại observation | Có thể giữ | Không giữ |
|---|---|---|
| Create order request | Method, route template, itemCount, currency, amount band | Auth header, email, address, note, full items |
| Error response | Status, stable error code, field names | Raw message/detail/stack trace |
| Kafka `OrderCreated` | Event type, schema version, partition, offset, itemCount | Customer contacts, payload raw, credentials in headers |
| SQL verification | Entity count, version, outcome, commit state | Full row values, bind params |
| File upload | Media family, size, SHA if policy allows | Filename/path, bytes, EXIF |
| External HTTP stub | Operation alias, HTTP status, latency, attempt | Request body, bearer key, response payload |

### 6.2. Chọn mức độ che theo field

- **Omit:** không đưa giá trị vào artifact; thường tốt nhất cho secrets.
- **Presence:** `authorizationPresent=true`, `emailPresent=true`.
- **Type/shape:** `bodyType=object`, `lineItemCount=4`.
- **Category/enum:** `currency=VND`, `errorCode=ORDER_CONFLICT` khi đã validate.
- **Band:** `bodySizeBand=1..8KiB`; tránh số liệu quá chi tiết nếu có nhạy cảm.
- **Alias:** `tenant-A`, `order-17` do test sở hữu.
- **Controlled digest/HMAC:** chỉ khi cần correlating và đã xem xét privacy.
- **[REDACTED]:** giữ field name nhưng bỏ toàn bộ content, không giữ 4 ký tự cuối nếu không cần.

**Không có một quy tắc “che 4 ký tự cuối” áp dụng cho mọi token/ID.** Bốn ký tự cuối vẫn có thể giúp liên kết dữ liệu hoặc lộ thông tin khi tập giá trị nhỏ.

## 7. HTTP request: không chỉ body mới chứa dữ liệu nhạy cảm

Một HTTP request có thể chứa secrets ở:

```text
POST /api/v1/orders?coupon=REDACT&userEmail=REDACT
Authorization: Bearer REDACT
Cookie: SESSION=REDACT
X-Api-Key: REDACT
X-Correlation-ID: req-07
Content-Type: application/json

{
  "customerEmail": "REDACT",
  "deliveryAddress": "REDACT",
  "items": [{"sku":"SKU-1","quantity":2}],
  "notes": "REDACT"
}
```

**Lưu ý:** kể cả `X-Correlation-ID` và `User-Agent` có thể do client kiểm soát. Validate length/characters và tạo test-owned alias trước khi ghi; không coi bất kỳ header nào an toàn chỉ vì tên giống operational metadata.

### 7.1. Dùng route template thay full URL

`POST /api/v1/orders/{id}` là route template; `POST /api/v1/orders/user-123?token=...` là raw URL. Artifact nên ghi route template hoặc operation ID `create-order`, không ghi raw `URI.toString()`. Đặc biệt tránh query params như `access_token`, `api_key`, `email`, `session`, `redirect_uri` và các keys không biết trước.

### 7.2. Query parameters có thể xuất hiện nhiều lần

`?tag=a&tag=b`, empty values, URL-encoded keys và duplicate keys làm sanitizer theo map scalar dễ bỏ sót. Nếu chỉ cần biết có bao nhiêu parameters, giữ `queryParameterCount`. Nếu cần field names, allowlist **tên đã parse/canonicalize** và giới hạn list length; không lưu values raw. Không đưa entire `HttpServletRequest.getQueryString()` vào assertion message.

## 8. HTTP response: error body đặc biệt rủi ro

Một server error response có thể chứa:

- `detail` do exception của JDBC/provider sinh, kèm database URL hoặc SQL parameters.
- `message` chứa input gốc (email, address).
- `debugTrace`/`stackTrace` nếu bật profile debug.
- JWT/token trong diagnostic echo header.
- HTML error page với user input.
- Response cookies và `Set-Cookie`.
- Rate-limit metadata/correlation values có thể do upstream không đáng tin cung cấp.

Trong evidence, ưu tiên **HTTP status**, **content type**, **stable machine-readable error code**, **field path** và **elapsed time**. Không lưu `ProblemDetail.detail` hoặc `ResponseEntity.toString()` raw nếu chưa có classification. Nếu response không parse được JSON, ghi `bodyParseStatus=INVALID_JSON` và size/type, không dump raw bytes.

## 9. Java: tạo safe projection có kiểu, không serialize toàn DTO

Thay vì lưu nguyên `HttpServletRequest` hoặc `MvcResult.getResponse().getContentAsString()`, tạo một DTO chỉ chứa field an toàn. Ví dụ response của `CreateOrder`:

```java
record SafeHttpEvidence(
    String operation,
    int status,
    String errorCode,
    String mediaFamily,
    int responseBytes,
    boolean bodyOmitted
) {}

final class HttpEvidenceProjector {

    private static final Pattern SAFE_CODE =
        Pattern.compile("[A-Z][A-Z0-9_]{0,47}");

    private final ObjectMapper mapper;

    HttpEvidenceProjector(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    SafeHttpEvidence fromResponse(
            int status,
            String contentType,
            byte[] rawBody) {

        String code = "UNAVAILABLE";
        String media = safeMediaFamily(contentType);

        if ("json".equals(media) && rawBody.length <= 65536) {
            try {
                JsonNode tree = mapper.readTree(rawBody);
                JsonNode candidate = tree.path("code");

                if (candidate.isTextual()) {
                    String value = candidate.textValue();
                    code = SAFE_CODE.matcher(value).matches()
                        ? value : "UNCLASSIFIED";
                }
            } catch (JsonProcessingException ignored) {
                code = "INVALID_JSON";
            }
        }

        return new SafeHttpEvidence(
            "create-order",
            status,
            code,
            media,
            rawBody.length,
            true
        );
    }

    private static String safeMediaFamily(String raw) {
        if (raw == null) return "absent";

        String value = raw.toLowerCase(Locale.ROOT);

        if (value.startsWith("application/json")
                || value.startsWith("application/problem+json")) {
            return "json";
        }
        if (value.startsWith("text/")) {
            return "text";
        }
        if (value.startsWith("application/octet-stream")) {
            return "binary";
        }
        return "other";
    }
}
```

**Điểm quan trọng:** method đọc raw bytes **trong bộ nhớ** rồi chỉ trả về DTO có 6 fields cố định. Nó không đưa raw body vào DTO và không log exception message nếu parse thất bại. `errorCode` bị giới hạn bằng ký tự và độ dài, ngăn server nhét email/JWT hoặc chuỗi điều khiển vào code. `responseBytes` là dữ liệu định lượng, nhưng vẫn cần xem xét privacy nếu response size tự nó tiết lộ thông tin nhạy cảm trong domain.

Đây là ví dụ giáo dục, cần imports và logic thực tế cho các media types như `application/vnd.acme+json`; không coi `startsWith("text/")` là chuẩn xác cho mọi Content-Type đã parse. Có thể dùng `MediaType.parseMediaType` trong Spring, bắt errors, rồi map vào **các nhóm predefined**, tránh lưu user-controlled raw values.

### 9.1. Không cắt raw secret để đưa vào log

```java
// Anti-pattern: prefix của token vẫn là thông tin nhạy cảm.
String tokenHint = token.substring(0, 8);

// Ưu tiên:
boolean authorizationPresent = headers.containsKey(
    HttpHeaders.AUTHORIZATION
);
```

Ngay cả metadata `authorizationPresent` cũng chỉ ghi khi cần điều tra authentication failure. Đừng giữ `Authorization` value dưới bất kỳ dạng substring, partial JWT, Base64 hoặc request dump nào trong public CI artifact.

### 9.2. Body parsing lỗi không nên kích hoạt raw dump

```java
try {
    mapper.readTree(responseBytes);
} catch (JsonProcessingException e) {
    // Không log e.getOriginalMessage() theo mặc định:
    // parser error đôi khi chứa fragment của raw input.
    evidence.record("bodyParseStatus", "INVALID_JSON");
}
```

Nếu cần biết offset lỗi, có thể lưu byte/line position **đã được kiểm tra** và giới hạn số chữ số; không lưu `sourceRef` hay đoạn JSON quanh lỗi vào artifact.

## 10. JSON nested, arrays và unknown fields: không cố scrub bằng key names

Một JSON request có thể chứa secret dưới nhiều hình thức:

```json
{
  "customer": {
    "email": "private@example.invalid",
    "profile": {
      "contacts": [
        {"kind": "phone", "value": "+00-000-000"}
      ]
    }
  },
  "items": [
    {"sku": "SKU-1", "quantity": 2},
    {"sku": "SKU-2", "quantity": 1}
  ],
  "metadata": {
    "notes": "Authorization: Bearer secret-value",
    "customUnknownField": "sensitive"
  }
}
```

Một hàm `replace("email", "***")` không xử lý được `contacts[*].value`, `metadata.notes` hay unknown fields. Nếu log toàn bộ tên khóa JSON, attacker có thể đặt PII vào **field name** của dynamic map.

### 10.1. Chỉ project những gì cần cho assertion

```java
record SafeOrderRequest(
    String operation,
    int itemCount,
    boolean hasCustomerContact,
    boolean hasFreeText,
    boolean rawPayloadOmitted
) {}

static SafeOrderRequest project(OrderRequest request) {
    return new SafeOrderRequest(
        "create-order",
        request.items().size(),
        request.customer() != null
            && request.customer().email() != null,
        request.notes() != null
            && !request.notes().isBlank(),
        true
    );
}
```

`OrderRequest` là domain DTO giả định. Bản projection không chứa raw `customer.email`, `items[*].sku` hoặc `notes`; nếu SKU là product code không nhạy cảm trong một business domain, có thể thêm safe enum/category sau khi review classification, không tự cho tất cả SKU đều vô hại.

### 10.2. Không có generic sanitizer nào chắc chắn cho mọi schema

Với schemas chưa biết trước, có thể ghi:

```json
{
  "bodyKind": "json-object",
  "bodyByteCount": 1048,
  "arrayCountBand": "2-8",
  "schemaValid": false,
  "rawPayloadOmitted": true
}
```

Không log unknown fields mặc định. Khi schema evolve, allowlist vẫn an toàn vì field mới không tự động đi vào artifact; đổi lại có thể thiếu thông tin debug cho field mới. Giải pháp là bổ sung **typed safe projection** và test policy, không bật raw dump trong CI.

### 10.3. Vùng nhạy cảm không chỉ theo JSON path

`message`, `description`, `reason` và `metadata` là free text; giá trị có thể chứa email, credential hay card number ngay cả khi key không bị denylist. Request path vars, dynamic query keys, event headers và exception messages cũng cần classification giống payload body.

## 11. Header và cookie: allowlist phải kiểm cả tên và giá trị

Một snapshot header an toàn có thể có:

```json
{
  "contentTypeFamily": "json",
  "hasAuthorizationHeader": true,
  "hasCookieHeader": true,
  "hasCorrelationId": true,
  "correlationAlias": "req-7f20",
  "rawHeaderValuesOmitted": true
}
```

**Không đính kèm:** `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, `X-Api-Key`, signed URL headers, `Forwarded` và mọi header custom chưa phân loại. `X-Request-ID`/`traceparent` có thể giữ sau khi validate format/length, hoặc tốt hơn chuyển thành test-owned alias.

### 11.1. Một helper phân loại bằng presence

```java
record SafeRequestHeaders(
    boolean authPresent,
    boolean cookiePresent,
    String contentTypeFamily
) {}

static SafeRequestHeaders projectHeaders(
        HttpHeaders headers) {

    String contentType = headers
        .getFirst(HttpHeaders.CONTENT_TYPE);

    return new SafeRequestHeaders(
        headers.containsKey(HttpHeaders.AUTHORIZATION),
        headers.containsKey(HttpHeaders.COOKIE),
        safeMediaFamily(contentType)
    );
}
```

`safeMediaFamily` ở mục 9 có thể tách thành utility được dùng lại. Helper không serialize entire `HttpHeaders`: `headers.toString()` có thể chứa secrets dù chỉ định in để debug. Headers dạng multi-valued phải được parse theo đúng framework; không giả một header chỉ có một value.

### 11.2. Signed URLs và redirect headers

`Location`, `Referer`, `X-Original-URI` hoặc presigned object URL có thể mang query signature. Không lưu toàn bộ `Location` chỉ vì HTTP status 302; ghi `redirect=true` và `targetHostAlias` hoặc route template đã cho phép. Nếu hostname cũng tiết lộ tenant/internal infrastructure, bỏ hostname.

## 12. Redaction và pseudonymization: ổn định khi cần liên kết events

Có trường hợp cần chứng minh một subject trong request, DB row và Kafka message là cùng người dùng, nhưng không được ghi user ID hoặc email gốc:

```text
HTTP request:  customerAlias = customer-A
DB observation: customerAlias = customer-A
Kafka event:   customerAlias = customer-A
```

### 12.1. Trong một scenario, dùng alias map cục bộ

Một test-owned map `userId → customer-A` trong **bộ nhớ** đủ để liên kết các ranh giới, sau đó discard. Không lưu map chứa raw IDs lên artifact. Với nhiều concurrent tests, map phải có scope theo scenario và thread-safety phù hợp. Đừng dùng `identityHashCode`, process hash hay thứ tự random thread để đặt alias nếu việc replay cần alias ổn định.

### 12.2. Khi thật sự cần HMAC

```java
static String shortPseudonym(
        SecretKey hmacKey,
        String scope,
        String originalId) {

    try {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);

        byte[] msg = (scope + "\u0000" + originalId)
            .getBytes(StandardCharsets.UTF_8);

        byte[] digest = mac.doFinal(msg);

        return "subject-" + HexFormat.of()
            .formatHex(digest, 0, 8);
    } catch (GeneralSecurityException e) {
        throw new IllegalStateException(
            "Pseudonymization unavailable"
        );
    }
}
```

Với Java 17+ `HexFormat`, ví dụ trên dùng một HMAC key **được quản lý riêng**, không lưu trong test artifact. `scope + separator + originalId` phải có encoding rõ; nếu scope có ký tự separator, nên dùng length-prefix fields. 8-byte truncated HMAC có collision probability; không dùng alias này làm unique database primary key hoặc authorization ID. Nếu threat model yêu cầu strong unlinkability/rotation, thiết kế key scope và alias lifetime theo chính sách.

**Cần nhấn mạnh:** HMAC alias vẫn có thể là personal data theo ngữ cảnh liên kết; không coi pseudonymization là phép màu biến mọi log thành public.

## 13. Bằng chứng từ binary, multipart và object storage

Trong file upload/download, những nguồn rò rỉ dễ bị bỏ qua là:

- `filename` chứa tên người thật, mã bệnh án hoặc full local path.
- Multipart form fields chứa token/email.
- File bytes là hợp đồng, tài liệu, ảnh, OCR data hoặc malware sample.
- EXIF trong ảnh có thể chứa GPS/location/thiết bị.
- PDF metadata có thể chứa author/title/email.
- Object key hoặc presigned URL có thể tiết lộ tenant và signature.
- Response `Content-Disposition` có thể echo filename nhạy cảm.
- Text dump dạng Base64 của file vẫn **là nội dung gốc có thể giải mã**.

### 13.1. Evidence cho file nên bắt đầu từ metadata tối thiểu

```json
{
  "operation": "upload-document",
  "requestMediaFamily": "multipart",
  "partCount": 2,
  "fileSizeBand": "1-8MiB",
  "declaredMediaFamily": "pdf",
  "detectedMediaFamily": "pdf",
  "contentIntegrityChecked": true,
  "rawBytesOmitted": true,
  "fileNameOmitted": true,
  "presignedUrlOmitted": true
}
```

Nếu cần checksum để chứng minh file tải lên/tải xuống giống nhau, lưu digest **chỉ khi chính sách cho phép**. SHA-256 của một tài liệu phổ biến có thể bị tra cứu qua dictionary; không tự coi hash của binary file là vô hại. Với tệp chứa secrets, nên kiểm digest trong assertion memory rồi chỉ attach `digestMatch=true`.

### 13.2. Preview và screenshot không mặc định an toàn

Không đính kèm thumbnail ảnh, PDF page preview, screenshot màn hình hoặc HAR “đã cắt phần nhìn thấy” mà chưa rà cả metadata, headers, URL, cookies và hidden content. Screenshot có thể chứa avatar, email, số dư và notifications ngoài vùng test. Nếu thật sự cần, render một **test-only synthetic view** hoặc crop/blur bằng pipeline được kiểm chứng và bảo vệ artifact tương ứng. Dùng screenshot không thể thay assertion metadata/DB state.

## 14. Messaging: message envelope cũng cần sanitize

Kafka message có nhiều lớp:

```text
topic = ordering.events.v1
partition = 2
offset = 811
timestamp = 2026-12-12T02:00:00Z
key = customer-PRIVATE
headers = {traceparent, tenantId, Authorization?, custom...}
value = {
  eventId, eventType, schemaVersion,
  customerEmail, shippingAddress, paymentReference, ...
}
```

Ngay cả message **key** có thể chứa email, phone hoặc tenant ID, nên không lưu raw key. Topic name cũng có thể chứa tenant/company ID trong multi-tenant topology.

### 14.1. Safe Kafka evidence model

```java
record SafeMessageEvidence(
    String topicAlias,
    int partition,
    long offset,
    String eventType,
    int schemaVersion,
    boolean keyPresent,
    boolean payloadOmitted
) {}

static SafeMessageEvidence project(
        ConsumerRecord<String, OrderEvent> record) {

    OrderEvent event = record.value();

    return new SafeMessageEvidence(
        "orders-events",
        record.partition(),
        record.offset(),
        safeEventType(event.type()),
        event.schemaVersion(),
        record.key() != null,
        true
    );
}
```

`OrderEvent` và `safeEventType` là domain-specific code; chỉ allowlist enum như `ORDER_CREATED`, `ORDER_CANCELLED` và `UNKNOWN`. `schemaVersion` từ payload phải validate range trước khi serialize. Kafka offset/partition giúp debug thứ tự của **một cụ thể broker log** nhưng có thể thay giữa môi trường/replay; không biến chúng thành business IDs. Nếu message value null/tombstone, ghi `tombstone=true`, không dereference `event.type()`.

### 14.2. RabbitMQ và DLQ

RabbitMQ evidence có thể cần exchange alias, routing key alias, delivery tag, redelivered flag, headers allowlist, ack/nack outcome. Dead-letter messages thường chứa **payload gốc gây lỗi**, không nên tự bật logging toàn message để debug. Hãy ghi error category, event alias và retry/dead-letter state đã sanitize; raw DLQ payload cần ACL/retention của đúng mức nhạy cảm.

## 15. Database evidence: query đúng state, chỉ trình bày dữ liệu tối thiểu

Một test muốn chứng minh HTTP `201` dẫn tới một committed order, outbox intent và no duplicate row. Query DB có thể dùng:

```sql
SELECT
    COUNT(*) AS row_count,
    COALESCE(SUM(total_minor), 0) AS total_minor
FROM orders
WHERE tenant_id = :test_tenant
  AND external_order_id = :test_order;
```

Các giá trị `tenant_id`/`external_order_id` là **test-owned parameters**, không đưa chúng raw vào failure message. Nếu `total_minor` nhạy cảm, chỉ log `matchesExpected=true/false` hoặc band. Query khác có thể kiểm outbox `event_type` theo allowlisted enum và số lần publish/consumed.

### 15.1. Không dump SQL bind values hoặc JPA entities

`repository.findAll().toString()` có thể gọi entity `toString()` và ghi mọi field, kể cả lazy relationships hoặc token fields. Hibernate SQL parameter tracing có thể in email/cookie/payload trong CI logs. Tắt log bind values theo mặc định; khi cần debug SQL, giữ query shape/operation alias, timing, row counts, SQLState category, không values.

### 15.2. Commit evidence cần đúng transaction boundary

```text
Response status          = 201
Order exists in DB       = true (new committed transaction)
Outbox intent count      = 1 (committed read)
Kafka published events   = 0 or unknown
Consumer applied events  = 0 or unknown
```

Không viết `messageDelivered=true` chỉ vì outbox row có mặt. Với test có `@Transactional` trên method, dữ liệu seed chưa commit có thể không visible trong worker; query trong cùng test transaction có thể thấy uncommitted state. Muốn chứng minh durable effect, đọc từ transaction/connection độc lập sau khi business operation commit.

## 16. Stack traces, assertion diffs và test framework logs

Một assertion kiểu:

```java
assertThat(actualResponse)
    .isEqualTo(expectedResponse);
```

có thể in toàn bộ DTO khi lỗi. Nếu DTO có customer email, account token hoặc nested payments, secrets được đưa vào console **trước** khi attachment sanitizer xử lý.

### 16.1. Thay raw-object diff bằng targeted assertion

```java
assertThat(actual.status())
    .as("HTTP status for scenario=%s", safeAlias)
    .isEqualTo(201);

assertThat(actual.errorCode())
    .as("Sanitized error code for scenario=%s", safeAlias)
    .isEqualTo("NONE");

assertThat(actual.customerEmail())
    .as("Customer email must not appear in public response")
    .isNull();
```

Tầng assertion có thể kiểm raw value trong memory nhưng **message không chứa raw**. Ví dụ `assertThat(secret).isEqualTo(expectedSecret)` có thể in cả hai secrets khi fail; với secrets, dùng `assertThat(MessageDigest.isEqual(actualBytes, expectedBytes)).isTrue()` hoặc boolean/property assertion với message an toàn, không in values. `MessageDigest.isEqual` không thay tất cả yêu cầu cryptographic validation, chỉ tránh dump bytes trong assertion.

### 16.2. Exceptions có thể mang raw payload

Một `HttpClientErrorException` hoặc `WebClientResponseException` có API trả body bytes; `e.getMessage()` cũng có thể chứa status/body/URL. Chỉ log `exceptionClass` hoặc safe category đã allowlist, không tự lưu `exception.toString()`, `getResponseBodyAsString()`, `getCause().getMessage()` vào artifact. Stack traces có thể chứa URL/SQL params qua messages; nếu cần stack sâu, phải có kênh restricted/redacted riêng.

### 16.3. Đừng coi masking ở CI console là tầng bảo vệ cuối

Các nền tảng CI có secret masking theo exact secret string, nhưng có thể **không phát hiện** giá trị đã bị URL encode, Base64, split thành hai phần, hashed hay thay byte case. Cũng không phải mọi secret đều đã được đăng ký trong CI secret store. Thiết kế “không bao giờ log raw” là lớp chính; platform secret masking chỉ là defense in depth.

## 17. JUnit 5: chỉ đính kèm safe evidence khi test thất bại

Một pattern thực dụng là test ghi các **safe snapshots** vào một collector có scope của chính test, rồi một JUnit 5 `TestWatcher` tạo artifact khi test fail. Collector **không được nhận raw request/response DTO**, vì chỉ cần một caller truyền raw DTO vào sẽ phá policy.

### 17.1. Safe observation là một cấu trúc có ràng buộc

```java
enum EvidenceBoundary {
    HTTP_REQUEST, HTTP_RESPONSE,
    DATABASE, OUTBOX, BROKER_CONSUMER
}

record SafeObservation(
    EvidenceBoundary boundary,
    String operation,
    String outcome,
    int count
) {
    private static final Pattern SAFE_LABEL =
        Pattern.compile("[a-zA-Z][a-zA-Z0-9_-]{0,63}");

    SafeObservation {
        Objects.requireNonNull(boundary);

        if (!SAFE_LABEL.matcher(operation).matches()
                || !SAFE_LABEL.matcher(outcome).matches()) {
            throw new IllegalArgumentException(
                "Unsafe evidence label"
            );
        }
        if (count < 0) {
            throw new IllegalArgumentException(
                "Negative evidence count"
            );
        }
    }
}
```

Điểm bảo vệ: `operation`/`outcome` chỉ được lấy từ **predefined, low-cardinality names** như `create-order`/`conflict`, không phải email, raw URL hay token được cắt ngắn. Regex chỉ ngăn một số ký tự/độ dài; một secret cũng có thể trông đúng regex. Vì thế cần **typed enums/allowlisted constants** cho trường hợp nhạy cảm, không chỉ tin regex.

### 17.2. TestWatcher lưu sanitized DTO, không lưu raw payload

```java
final class EvidenceOnFailure implements TestWatcher {

    private final List<SafeObservation> safe =
        new CopyOnWriteArrayList<>();

    private final ObjectMapper mapper = new ObjectMapper();

    void record(SafeObservation observation) {
        safe.add(Objects.requireNonNull(observation));
    }

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause) {

        try {
            Path root = Path.of("build", "it-evidence");
            Files.createDirectories(root);

            // System-generated file name avoids path traversal from test IDs.
            Path artifact = Files.createTempFile(
                root, "evidence-", ".json"
            );

            Map<String, Object> payload = Map.of(
                "schemaVersion", "safe-evidence-v1",
                "testResult", "FAILED",
                "observations", List.copyOf(safe),
                "exceptionClass",
                    cause.getClass().getSimpleName()
            );

            mapper.writeValue(artifact.toFile(), payload);
        } catch (IOException evidenceFailure) {
            // Never fall back to raw body or exception message.
            System.err.println(
                "Safe evidence attachment was unavailable"
            );
        }
    }
}
```

`Map.of` values không nhận null; `cause` thường có với failure callback nhưng adapter production-quality vẫn nên phòng null. Không dùng `cause.getMessage()` hay serialize toàn Throwable: exception có thể chứa raw HTTP/SQL values. `Files.createTempFile` tạo tên do hệ thống chọn; **quyền truy cập file và uploader CI** vẫn phải được cấu hình theo chính sách của tổ chức. Một watcher bị lỗi khi viết artifact không chắc làm test fail vì callback semantics; vì thế chính **sanitizer và artifact pipeline** cần test riêng.

### 17.3. Cách dùng trong test

```java
class CreateOrderIT {

    @RegisterExtension
    final EvidenceOnFailure evidence =
        new EvidenceOnFailure();

    @Test
    void createsOrderAndOutboxIntent() {
        // Application setup and action omitted.
        int status = performCreateOrder();

        evidence.record(
            new SafeObservation(
                EvidenceBoundary.HTTP_RESPONSE,
                "create-order",
                status == 201 ? "created" : "unexpected",
                1
            )
        );

        assertThat(status).isEqualTo(201);
    }
}
```

`performCreateOrder()` là test helper giả định. Khi JUnit tạo test instance mới cho mỗi method (mặc định `PER_METHOD`), collector instance không bị chia sẻ giữa test methods. Nếu dùng `@TestInstance(PER_CLASS)` hoặc static extension, cần scope observations bằng `ExtensionContext.getUniqueId()` và cleanup tương ứng, đặc biệt khi JUnit chạy parallel.

### 17.4. TestWatcher không tự bảo đảm artifact được CI upload

JUnit extension chỉ viết local file; workflow CI phải upload **đúng directory đã được kiểm soát** và chỉ khi cần. Không cấu hình uploader gom mọi `build/logs`, toàn bộ `target` hoặc workspace vào artifact chung: có thể vô tình kéo raw wire dumps/credentials từ plugin khác. Khi một test fail trước khi code kịp record observation, watcher nên ghi metadata an toàn như exception class, test ID đã canonicalize và failure stage, không fallback sang raw stack.

## 18. Spring MockMvc: giữ response thật cho assertion, evidence đã sanitize

Trong `@SpringBootTest` + `@AutoConfigureMockMvc`, test có thể nhận `MvcResult`:

```java
@Test
void createOrderResponseIsCreated() throws Exception {
    UUID tenant = UUID.randomUUID();
    String scenarioAlias = "scenario-a";

    byte[] requestBytes = mapper.writeValueAsBytes(
        syntheticOrderRequest()
    );

    MvcResult result = mvc.perform(
            post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBytes)
                .with(jwt().jwt(token -> token
                    .claim("tenant_id", tenant.toString())))
        ).andReturn();

    int status = result.getResponse().getStatus();
    byte[] body = result.getResponse()
        .getContentAsByteArray();

    SafeHttpEvidence safe =
        projector.fromResponse(
            status,
            result.getResponse().getContentType(),
            body
        );

    evidence.record(
        new SafeObservation(
            EvidenceBoundary.HTTP_RESPONSE,
            "create-order",
            status == 201 ? "created" : "unexpected",
            1
        )
    );

    assertThat(status)
        .as("HTTP status scenario=%s", scenarioAlias)
        .isEqualTo(201);

    // Check DB committed state via test-owned tenant/operation key.
}
```

`syntheticOrderRequest`, `projector`, `evidence`, `mapper`, `mvc` là components của application/test support cần implement. `jwt()` là Spring Security test request processor, **không** là bài kiểm chữ ký token thật. Test phải dùng fixtures synthetic/owned và assertions ở DB/outbox. Biến `safe` trong ví dụ được tạo để minh họa projection; khi tích hợp thật, đưa **safe projection phù hợp với collector** hoặc dùng một evidence schema chung cho HTTP metadata. Không tự đưa `body` vào error message khi `status != 201`.

### 18.1. Tránh `andDo(print())` trên test có payload nhạy cảm

`MockMvcResultHandlers.print()` có thể in request headers, parameters, body và response. Nếu bật cho cả test class hoặc chỉ khi failure mà chưa sanitize, dữ liệu đã rò sang console. Thay bằng safe `ResultHandler` tự tạo projection chỉ từ allowlisted metadata; tuyệt đối không gọi `result.getRequest().getContentAsString()` để log nguyên văn.

### 18.2. Đừng cho tên artifact lấy từ raw request

`artifactName = request.getParameter("email") + ".json"` vừa lộ PII, vừa có nguy cơ path traversal/ký tự không hợp lệ. Dùng generated test-owned `scenarioId` hoặc file name ngẫu nhiên do `Files.createTempFile` tạo; không lấy raw path/filename của multipart vào artifact name.

## 19. WebTestClient và reactive streams: evidence phải theo đúng completion signal

Với Spring WebFlux, `WebTestClient` có thể assert status/body JSON, nhưng cần tránh ghi `ExchangeResult` nguyên vẹn: nó có thể chứa headers, cookies, response bytes và token.

```java
webTestClient.post()
    .uri("/api/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(syntheticOrderRequest())
    .exchange()
    .expectStatus().isCreated()
    .expectBody()
    .jsonPath("$.status").isEqualTo("ACCEPTED");
```

Nếu một assertion fail, built-in diagnostics của thư viện có thể trình bày body/headers tùy API/version. Với dữ liệu nhạy cảm, cần review cách test client lập failure messages và dùng custom safe checks/projections khi cần; không giả rằng không bật debug log thì framework sẽ không in body.

### 19.1. Asynchronous processing khác HTTP exchange completion

HTTP `202 Accepted` có thể trả trước khi Kafka consumer/DB job hoàn tất. Evidence phải phân biệt:

```text
HTTP exchange = completed, status=202
Outbox commit = completed, rows=1
Kafka publish = pending/unknown
Consumer apply = pending
```

Dùng `StepVerifier` cho Reactor publisher hoặc Awaitility chờ committed business marker khi đúng phạm vi. Không chỉ `Thread.sleep` rồi in response body; không ngầm coi `Mono` emitted value là database commit nếu side effect còn async.

## 20. WireMock, MockWebServer và client instrumentation

External HTTP test thường dùng WireMock, MockWebServer hoặc một provider sandbox. Chúng hữu ích để kiểm request mapping, retries và error handling, nhưng request journal/recorded calls có thể giữ:

- URL chứa query token.
- `Authorization`/cookie/headers.
- Raw JSON or form bodies.
- Full response payload.
- Request diffs và “closest matching requests” trong assertion failure.
- Exception message chứa raw request nếu verify failed.

### 20.1. Dùng stub expectations nhưng không export raw journal

Có thể cấu hình stub để so expected method, path, header **presence** và body field types qua matcher. Tuy nhiên, error message của chính stub verification có thể in raw near-miss requests. Khi test dùng sensitive data, thay raw verification exception bằng safe assertion path hoặc dùng test-owned synthetic fields. Đừng gọi `wireMockServer.getAllServeEvents()` rồi serialize cả list vào artifact.

### 20.2. Mô tả safe request history

```json
{
  "dependency": "tax-service-stub",
  "operation": "calculate-tax",
  "attemptCount": 2,
  "httpStatusSequence": [503, 200],
  "authorizationPresent": true,
  "requestBodyBytesOmitted": true,
  "responseBodyBytesOmitted": true
}
```

Khi test thất bại, dùng sequence của HTTP status và attempts để debug retry/backoff; không cần customer address hoặc exact coupon code. Sau scenario phải reset journal/requests của **test-owned stub**; không reset shared provider mock ảnh hưởng worker khác.

## 21. Kafka consumer evidence và exactly-once assertions

Một integration test gửi `OrderCreated` rồi nhận message từ Kafka Testcontainers có thể assert event type, logical key, schema version, idempotency behavior. Evidence nên tách:

1. **Producer intent:** outbox entry đã commit trong PostgreSQL.
2. **Broker append:** producer send completion/ack ở mức broker.
3. **Consumer observed:** consumer đã poll record.
4. **Consumer applied:** một committed business effect/processed-event ledger.
5. **Consumer acknowledged:** offset/ack theo consumer group policy.

```text
eventAlias     = event-A
eventType      = ORDER_CREATED
schemaVersion  = 3
topicAlias     = orders-events
partition      = 1
offset         = 1032
outboxRows     = 1
consumerSeen   = true
consumerEffect = committed
rawMessage     = omitted
```

### 21.1. Đừng coi một record đã poll là effect thành công

Kafka consumer có thể nhận message rồi fail trước DB commit. Một test assert `consumer.poll()` trả record chưa chứng minh business state được áp dụng. Hãy kiểm `processed_events` inbox hoặc domain row từ **committed transaction**. Nếu test kiểm duplicate delivery, đợi cả hai delivery attempts đạt terminal point; không assert sau lần thứ nhất khi lần thứ hai chưa xảy ra.

### 21.2. Headers có thể chứa auth hoặc trace details

Kafka `Headers` có thể chứa tokens, tenant IDs, correlation values, user metadata hoặc binary credentials. `header.value()` là raw bytes; chuyển thành UTF-8 text để log không làm nó an toàn hơn. Chỉ dùng allowlisted header names và schema-specific safe projections; topic/key aliases cần scope theo test.

### 21.3. Dead-letter evidence

Với DLT/DLQ, lưu `errorCategory=INVALID_SCHEMA`, original event alias, attemptCount, DLQ state, consumer group alias. Không lưu nguyên payload malformed hoặc stack trace có source fragments. Nếu bắt buộc điều tra raw DLQ payload, dùng một hệ thống restricted khác với permission/retention cho dữ liệu nhạy cảm, không tự upload vào CI chung.

## 22. Failure evidence có thể vẫn hữu ích khi không chứa body

| Tình huống | Bằng chứng tối thiểu | Vì sao đủ |
|---|---|---|
| `201` kỳ vọng, thực tế `409` | Method, operation, status, error code | Thấy policy conflict |
| JSON deserialization `400` | Content type, schema field path (allowlisted), error kind | Thấy lỗi binding |
| SQL unique violation | Constraint alias, SQLState class, owner scenario | Xác định race/idempotency |
| DB transaction rollback | Attempt, tx outcome, row counts committed | Không cần raw rows |
| Kafka timeout | Topic alias, producer attempt, timeout category | Khoanh broker/network |
| Outbox not published | Outbox count, oldest pending age band | Khoanh relay lag |
| Two messages when expecting one | Event alias, count, partition/offset | Nhận ra duplicate |
| Wrong money total | Expected/actual match boolean, amount band | Không log tài khoản/số tiền thật |
| S3 upload mismatch | Size band, content digest match boolean | Không cần file bytes |
| HTTP wrong tenant | Auth present, tenant alias, authorization outcome | Không log JWT/tenant ID gốc |
| Invalid multipart | Part count, MIME family, parser error category | Không log filename/content |
| Connection pool starvation | Active/pending counts, wait duration | Không log SQL parameter |
| Flaky async test | Correlation alias, stage timestamps, attempts | Thấy test assert quá sớm |

Chọn evidence fields theo **câu hỏi cần trả lời**. Đừng thêm “raw sample 100 characters” như mặc định: nội dung đầu tiên của payload có thể chính là credential, email hoặc card number.

## 23. Canary test: kiểm sanitizer bằng dữ liệu cố ý độc hại

Một sanitizer có vẻ đúng trên mẫu happy path vẫn có thể lộ secret khi field lồng sâu, key lạ, body không phải JSON hoặc URL-encoded value.

### 23.1. Dùng canary strings trong unit tests

```java
@Test
void evidenceDoesNotContainSyntheticSecrets() {
    String secret = "CANARY_TEST_TOKEN_NEVER_LOG";
    String email = "canary@example.invalid";

    byte[] raw = ("""
        {
          "code": "ORDER_CONFLICT",
          "customerEmail": "%s",
          "nested": {
            "notes": "Bearer %s"
          }
        }
        """).formatted(email, secret)
        .getBytes(StandardCharsets.UTF_8);

    SafeHttpEvidence sanitized =
        projector.fromResponse(
            409, "application/problem+json", raw
        );

    String safeJson = mapper.writeValueAsString(sanitized);

    assertThat(safeJson)
        .doesNotContain(secret)
        .doesNotContain(email)
        .doesNotContain("Bearer");

    assertThat(sanitized.status()).isEqualTo(409);
    assertThat(sanitized.errorCode())
        .isEqualTo("ORDER_CONFLICT");
}
```

Chỉ dùng **synthetic canaries**, không cần gửi real token/email vào sanitizer test. Lưu ý rằng chính assertion `doesNotContain(secret)` khi thất bại có thể in canary trong console; canary được thiết kế là giả và không nhạy cảm. Với test bảo vệ real secrets, dùng boolean assertion/trình so an toàn, không in input.

### 23.2. Fuzz các đường encode thường bị bỏ sót

Ma trận canary cần kiểm:

- Raw `Bearer CANARY` và `Authorization: CANARY` trong headers.
- URL query `token=CANARY`, URL-encoded và double encoded forms.
- JSON nested object, arrays, arbitrary map keys và unusual casing.
- Base64 of canary, JWT-like segments, multiline values.
- CRLF/log injection, JSON escapes và Unicode normalization.
- Multipart filename, PDF metadata, object key.
- Unexpected content types, binary payload, invalid JSON.
- Exception messages, assertion diffs và HTTP client debug logs.
- Kafka key, value và header bytes.
- SQL bind parameter diagnostics trong ORM logs.

**Không chỉ kiểm output của một method sanitizer.** Cũng cần integration test thu **console log**, test-report XML, HTTP stub journal export và artifact uploader output (trong sandbox) để bảo đảm không có đường khác ghi canary ra ngoài.

## 24. Fail-closed khi gặp định dạng mới hoặc sanitizer lỗi

Các trường hợp phải được định nghĩa rõ:

```text
UNKNOWN_CONTENT_TYPE   -> omit body, keep safe metadata
JSON_TOO_LARGE         -> omit body, size bucket / rejected status
JSON_PARSE_ERROR       -> omit body, parsing category
NEW_UNCLASSIFIED_FIELD -> do not include in projection
SAFE_CODE_INVALID      -> replace with UNCLASSIFIED
SANITIZER_EXCEPTION    -> do not attach raw content
ARTIFACT_WRITE_FAILURE -> record sanitized write-failed state
```

Nếu sanitizer throw exception, **không** có fallback `Files.writeString(path, rawBody)`. Một số tổ chức chọn fail test/build khi không thể bảo đảm evidence policy; số khác chỉ bỏ artifact và ghi sanitized infrastructure alert. Quyết định này thuộc policy; yêu cầu bất biến là **không rò dữ liệu nhạy cảm**.

### 24.1. Kiểm kích thước trước khi đọc toàn body

Một test có thể tải file 500 MB hoặc nhận response stream không giới hạn. Nếu `getContentAsByteArray()` đã buffer toàn 500 MB, việc cắt artifact xuống 10 KB không ngăn OOM. Với dữ liệu không tin cậy, áp dụng request/response size limits ở client/stub/transport hoặc streaming projection, rồi lưu metadata giới hạn. Đừng Base64 encode toàn file để “lọc” sau.

## 25. Evidence registry, exception path và concurrency

Integration tests có worker threads, scheduler, Spring `@Async` listeners. Một `ThreadLocal<EvidenceCollector>` trong JUnit thread **không tự đi theo** worker thread, vì thế:

- Một worker có thể ghi vào wrong/null collector.
- Collector static singleton có thể trộn evidence của CI parallel tests.
- Async event đến sau test teardown có thể ghi vào artifact đã upload.
- Một logger toàn JVM có thể thu dữ liệu test A rồi gắn vào report test B.

### 25.1. Scope bằng scenario correlation

```text
JUnit test invocation:
    scenarioId = generated test-owned UUID
    evidenceSink = small typed safe store

HTTP request:
    correlation alias/reference to scenario

Background worker / Kafka:
    scenario alias (test context or event metadata)

Evidence append:
    only allowed if scenario is active
    no raw payload
    bounded record count and size

Test ends:
    await terminal worker outcomes
    snapshot safe evidence
    close collector
    upload only sanitized artifact on failure
```

Nếu scenario ID cần đi qua Kafka header, không đưa raw PII vào ID. Trên shared topic, header/test context propagation phải được kiểm soát để không tạo lỗ hổng spoofing ở production. Các test hooks phải được tắt/no-op ngoài test, không có public API cho người dùng tùy ý chặn request bằng scenario ID.

## 26. Kiểm bằng chứng âm tính: “không có message” cần điều kiện hoàn tất

Một lỗi integration điển hình: transaction rollback nhưng event vẫn được publish. Test chờ 200 ms, không thấy Kafka event, kết luận pass. Điều đó không chứng minh event không được gửi sau 201 ms.

Muốn assert **không phát**:

1. Đợi transaction rollback terminal/Job status FAILED theo contract.
2. Đảm bảo outbox relay/producer cho **đúng scenario** đã có cơ hội xử lý hoặc đã quiescent theo checkpoint/ack policy.
3. Quan sát broker/consumer/outbox history với bounds; không chỉ query sau arbitrary sleep.
4. Assert không có event alias hoặc durable intent ngoài contract.
5. Ghi safe evidence như `outboxRows=0`, `producerAttempts=0`, `consumerApplied=0` và relevant terminal markers.

Nếu chỉ có khả năng quan sát trong một finite window, phải nói rõ kết luận là **“không quan sát thấy trong cửa sổ X sau quiescence”**, không tự tuyên bố “không bao giờ xảy ra”.

## 27. CI artifact: bảo mật cả đường tạo, upload, xem và xóa

Một tệp `evidence.json` đã được sanitize vẫn có thể chứa thông tin vận hành nhạy cảm: endpoint alias, failure patterns, timestamps, topology, số lượng giao dịch hoặc correlation aliases. Cần quản trị artifact như một loại dữ liệu có vòng đời rõ:

```mermaid
flowchart LR
    T["JUnit test execution"] --> P["Safe evidence projection"]
    P --> F["Restricted local artifact"]
    F --> U["CI artifact uploader"]
    U --> A["Artifact store (ACL + encryption)"]
    A --> V["Authorized viewer"]
    A --> D["Expiry / deletion"]
    P -. "forbidden" .-> C["Raw console/debug dump"]
```

### 27.1. Ma trận kiểm soát artifact

| Khâu | Câu hỏi bắt buộc | Ví dụ biện pháp |
|---|---|---|
| **Tạo** | Chỉ safe fields được ghi chưa? | Typed allowlist, negative canary tests |
| **Local write** | Path có thuộc directory cho phép? | Generated name, path ownership |
| **Permissions** | Ai có thể đọc file trong runner? | File/runner ACL, isolated workspace |
| **Upload** | Workflow có gom raw logs không? | Explicit safe artifact paths |
| **Storage** | Artifact có được mã hóa và giới hạn truy cập? | Private project artifact settings |
| **Sharing** | Artifact có public link hoặc guest access? | Least privilege, no public exposure |
| **Retention** | Lưu bao lâu là cần thiết? | TTL theo policy, shorter cho nhạy cảm |
| **Deletion** | Có xóa được khi phát hiện rò rỉ? | Artifact purge + incident procedure |
| **Fork PRs** | Untrusted code có thể đọc/upload secrets? | Separate permissions, no privileged secrets |
| **Audit** | Ai đã xem/tải artifact? | Access logging theo platform |
| **Backups** | Deleted artifact còn tồn tại trong backups? | Retention/deletion contract |
| **Reproduction** | Có đủ thông tin debug mà không phải raw PII? | Seed + safe trace + synthetic fixture |

**Lưu ý:** một artifact “đã redacted” không được tự động public. Phân loại theo mức nhạy cảm còn lại, người xem được phép và rủi ro liên kết dữ liệu.

### 27.2. Đừng upload cả workspace khi test fail

Một script CI kiểu:

```text
on_failure:
    upload everything from build/
```

có thể đưa lên raw wire logs, test dumps, database backups, compiled test resources, credentials hoặc `.env` được tool tạo. Nên chỉ định **thư mục artifact an toàn** và file patterns giới hạn; trước upload, có thể chạy một bước kiểm tra canary/policy. Dù upload thất bại, tuyệt đối không fallback bằng cách nén toàn workspace gửi đi.

### 27.3. PR từ fork và quyền của runner

Untrusted pull request có thể cố thay tests để in secrets hoặc ghi artifact ngoài mong muốn. Không cấp production tokens cho build chạy code không đáng tin, không dùng high-privilege artifact credentials trên job untrusted, và không cho PR actor tải artifacts chứa dữ liệu nhạy cảm khi policy không cho phép. Sanitizer trong code test **không đủ** nếu người chạy có quyền thay sanitizer hoặc đọc CI secrets trực tiếp.

## 28. Retention, data minimization và giới hạn dung lượng

Evidence có ích cho debugging trong thời gian ngắn, không có nghĩa phải giữ mãi. Một policy có thể xác định:

- Artifacts của test pass: không lưu payload; chỉ summary/metrics.
- Artifacts của test fail: giữ safe projection có giới hạn số records và bytes.
- Replay fixtures: lưu input synthetic/minimized; raw data thật phải được xử lý theo classification riêng.
- Security incident: kích hoạt quy trình giữ/xóa theo nhu cầu điều tra và pháp lý; không tự động kéo dài public retention.
- Logs và traces: có retention riêng, cần cùng chính sách redaction.
- CI retries: mỗi attempt có ID/alias và failure outcome; không chồng artifact làm che lần fail đầu.

### 28.1. Giới hạn theo stage, không chỉ dung lượng tệp cuối

```text
HTTP capture limit:
    max bytes accepted into diagnostic buffer

JSON parser limit:
    max depth, max tokens, max text length

Projection limit:
    allowed fields, values, items

Collector limit:
    max observations per test

Artifact limit:
    max encoded size and safe file count

Uploader limit:
    explicit paths and retention
```

Nếu một service trả payload cực lớn, giữ `responseByteCountBand`/`bodyOmitted=true` thay vì cố buffer toàn content rồi bỏ đi. Stream-based test client cần tránh auto logging toàn stream.

### 28.2. Failure artifact không phải database backup

Một test failing trên row dữ liệu “lạ” có thể khiến người sửa muốn chụp toàn database/table. Điều đó làm tăng rủi ro đáng kể. Ưu tiên xuất **synthetic fixture seed + schema version + SQL row count + constrained business invariant**, rồi dựng lại locally bằng dataset giả. Nếu cần raw data thật cho incident, sử dụng kênh restricted riêng, không phải CI integration artifact mặc định.

## 29. OpenTelemetry, logs, metrics: một quy tắc classification xuyên suốt

Distributed tracing giúp nối HTTP span, SQL span, Kafka producer/consumer span. Nhưng một trace attribute có thể chứa:

- `http.request.header.authorization`.
- Full `url.full` với query token.
- `db.statement` với literals/bindings.
- `messaging.message.body` hoặc message key có email.
- Exception `message` chứa request payload.
- Tenant/customer IDs dùng làm resource attributes.
- Baggage do client cung cấp mang dữ liệu không tin cậy.

### 29.1. Chỉ giữ safe span attributes

```text
service.name             = ordering-api
test.scenario_alias      = scenario-A
http.route               = /api/v1/orders
http.request.method      = POST
http.response.status     = 409
db.operation.name        = INSERT
db.outcome               = ROLLBACK
messaging.operation      = publish
messaging.destination    = orders-events-alias
error.category           = OPTIMISTIC_CONFLICT
```

Tên attributes ở đây minh họa; phiên bản OpenTelemetry semantic conventions có thể thay đổi. Hãy kiểm **instrumentation mặc định** có capture headers, query string, SQL statement hoặc exception messages không. Không dựa vào manual sanitization của `evidence.json` nếu telemetry exporter đã phát raw values sang hệ thống khác.

### 29.2. Correlation ID không phải thẻ cho mọi thông tin

Một test scenario alias có thể dùng để nối spans với evidence. Khi ID do request client truyền, validate; tránh đặt email, JWT, phone hoặc customer ID vào span name/tag. Metrics labels phải low cardinality; không gắn unique order IDs lên metrics cho từng request nếu có thể dẫn tới tăng cardinality và thu thập thông tin nhạy cảm.

### 29.3. Khi telemetry đã có dữ liệu raw

Tắt/khoanh vùng instrumentation nguy hiểm, xóa/giới hạn quyền truy cập theo incident process và bổ sung regression canary; không chỉ sửa sanitized artifact rồi coi đã xử lý hết đường rò. Xem cả sampling/exporter/collector backend vì dữ liệu có thể đã ra khỏi test runner trước khi JUnit kết thúc.

## 30. Chứng minh redaction không làm yếu assertions

Một rủi ro tinh vi: vì không muốn log secret, người viết bỏ luôn việc so sánh trường nhạy cảm:

```java
// Yếu: chỉ kiểm status, không xác minh contract mapping.
assertThat(response.statusCode()).isEqualTo(201);
```

Có thể kiểm dữ liệu thật **trong memory** rồi chỉ đưa boolean/safe metadata vào message:

```java
boolean customerEmailMatches =
    Objects.equals(
        expectedEmail,
        actualEmailFromCommittedDatabase
    );

assertThat(customerEmailMatches)
    .as("Committed customer contact matches fixture")
    .isTrue();
```

Điều này ngăn AssertJ in raw expected/actual values. Với byte secrets có security-sensitive comparison, dùng công cụ so sánh phù hợp với threat model; một boolean equality cho test không tự biến code production thành constant-time.

### 30.1. Evidence-level assertions không thay domain assertions

```text
Domain assertion:
    DB row contains correct, authorized customer contact
    and proper tenant ownership

Safe evidence:
    customerContactMatch = false
    tenantOwnershipMatch = true
    requestAlias = req-A
    committedOrderRows = 1
```

Nếu failure là `customerContactMatch=false`, debug tiếp bằng synthetic fixture/reference IDs trong môi trường test-owned; không in raw customer email ra CI. Một bằng chứng boolean vẫn là thông tin và phải được phân loại theo domain, nhưng ít rủi ro hơn raw PII.

### 30.2. Exact set, ordering và race assertions vẫn cần thiết

Một test Kafka nhận hai events thay vì một cần assert exact IDs/unique business operation **trong memory**, không chỉ đếm sanitized event types. Evidence có thể giữ `duplicateLogicalEffects=1` và `eventAlias=event-A`. Nếu assertion chỉ dựa vào số count hoặc `contains("ORDER_CREATED")`, sanitizer không phải nguyên nhân của false positive — lỗi nằm ở oracle chưa đủ mạnh.

## 31. Response/message failure phải được gắn với transaction và attempt

Nhiều integration flows có retry. Nếu attach một response `503`, một Kafka event `OrderCreated` và query DB row `exists=true` nhưng không ghi attempt, người đọc có thể hiểu nhầm đó là cùng một lần thử.

### 31.1. Một evidence chain có attempt và stage

```json
{
  "scenarioAlias": "scenario-a",
  "operation": "create-order",
  "observations": [
    {
      "attempt": 1,
      "boundary": "http-response",
      "status": 503
    },
    {
      "attempt": 2,
      "boundary": "http-response",
      "status": 201
    },
    {
      "attempt": 2,
      "boundary": "database",
      "orderCountCommitted": 1,
      "outboxIntentCommitted": 1
    },
    {
      "boundary": "broker",
      "eventAlias": "event-a",
      "observedCount": 1
    }
  ],
  "rawPayloadsOmitted": true
}
```

Nếu HTTP response timeout ở attempt 1, không ghi `status=503` khi server chưa trả status. Ghi `transportOutcome=TIMEOUT`, `serverOutcome=UNKNOWN`. Một 201 của attempt 2 có thể chỉ thành công vì idempotency key của attempt 1 đã được commit; DB/outbox evidence cần giúp phân biệt.

### 31.2. Time fields có thể sai nếu dùng hai đồng hồ

Nếu app log timestamp theo UTC, database `now()` còn test dùng `Clock.fixed`, evidence phải ghi clock source; không suy độ trễ/causal order từ các timestamps không cùng nguồn. Dùng monotonic elapsed time cho duration cùng process và explicit operation IDs/commits cho thứ tự logical events.

## 32. Khi nào bắt buộc phải có raw evidence?

Một số bug parsing/serialization rất khó tái hiện nếu chỉ lưu field counts: UTF-8 malformed bytes, CSV escape, canonical JSON signature, content negotiation hoặc binary corruption. Tuy nhiên “cần byte-for-byte replay” **không có nghĩa upload raw bytes ra CI chung**.

Có thể chọn một trong các cách:

1. Sinh lại **synthetic input** từ deterministic fixture seed/generator revision.
2. Lưu minimized/sanitized counterexample có cấu trúc không chứa PII.
3. Ghi hash/length/encoding parameters để xác minh input giống nhau khi tái tạo.
4. Với payload thật cần bảo tồn, dùng restricted incident store theo policy riêng, có mã hóa, quyền truy cập, audit và thời hạn lưu.
5. Nếu raw payload không được phép lưu, ghi rõ giới hạn tái hiện và dùng synthetic equivalent cho regression.

### 32.1. Seed + request fingerprint không phải thay thế mọi bytes

Seed giúp tái tạo dữ liệu nếu generator version/call order giống; SHA-256 xác minh bytes tái tạo khớp, **không cho phép khôi phục bytes gốc**. Nếu parser bug phụ thuộc một byte đặc biệt, tối thiểu cần capture **synthetic failing input** hoặc một reduced corpus file được phân loại. Digest một mình không đủ để debug nguyên nhân.

### 32.2. Không biến checksum thành tracking ID người dùng

SHA-256 của email, phone hoặc file cá nhân có thể tiết lộ membership hoặc cho phép liên kết. Khi digest chỉ dùng để kiểm equality của dữ liệu nhạy cảm, tốt hơn attach `checksumMatched=false` và giữ digest raw trong restricted in-memory assertion. Với reproducibility cần hash thật, đánh giá phân loại/độ đoán trước của input và scope quyền xem.

## 33. Bài thực hành: HTTP → PostgreSQL → Kafka với bằng chứng được che

**Bối cảnh:** `POST /api/v1/orders` nhận đơn hàng, xác thực tenant, ghi `orders` và `order_outbox` trong cùng PostgreSQL transaction, sau đó relay phát `OrderCreated` tới Kafka. CI cần chẩn đoán lỗi `409`/`500` nhưng không được làm lộ email, địa chỉ, JWT, cookie hoặc raw message.

### 33.1. Fixture test-owned và phạm vi

```text
Test: CreateOrderEvidenceIT
Scenario alias: scenario-17
Tenant: UUID riêng của test, không xuất raw lên artifact
Operation key: generated synthetic test business key
Request:
  Authorization: synthetic JWT dành riêng test
  email: synthetic-person@example.invalid
  deliveryAddress: synthetic test-only address
  notes: synthetic redaction canary
  itemCount: 3
Dependencies:
  Spring Boot MockMvc/RANDOM_PORT
  PostgreSQL Testcontainers
  Kafka Testcontainers hoặc test-owned broker
  Test-owned outbox relay
```

Synthetic bearer token **vẫn là credential hợp lệ trong môi trường test**, không được log. Mỗi CI worker dùng namespace/tenant/operation ID riêng để không ghi đè fixture.

### 33.2. Given–When–Then

```text
Given:
  Tenant T, order K, 3 synthetic items.
  Migrations và unique constraints đã chạy.

When:
  POST /api/v1/orders (request bytes B) với auth của T.
  Service validate và commit order/outbox intent.
  Relay publish OrderCreated; consumer test quan sát.

Then:
  HTTP status = 201.
  Order committed rows for (T,K) = 1.
  Order line count = 3, values match test input.
  Outbox intent committed rows = 1.
  One logical OrderCreated event for (T,K).
  No duplicate terminal consumer effect.
  No cross-tenant state.
```

### 33.3. Một evidence schema có thể đính kèm

```json
{
  "schemaVersion": "integration-evidence-v1",
  "testAlias": "CreateOrderEvidenceIT",
  "scenarioAlias": "scenario-17",
  "observations": [
    {
      "boundary": "http-request",
      "method": "POST",
      "routeTemplate": "/api/v1/orders",
      "contentTypeFamily": "json",
      "itemCount": 3,
      "authorizationPresent": true,
      "rawBodyOmitted": true
    },
    {
      "boundary": "http-response",
      "status": 201,
      "errorCode": "NONE",
      "rawBodyOmitted": true
    },
    {
      "boundary": "postgresql",
      "orderRowsCommitted": 1,
      "outboxRowsCommitted": 1
    },
    {
      "boundary": "kafka-consumer",
      "topicAlias": "orders-events",
      "eventType": "ORDER_CREATED",
      "observedCount": 1,
      "rawMessageOmitted": true
    }
  ],
  "sanitized": true
}
```

Đây là **ví dụ schema**, không phải kết quả test đã chạy. Khi Kafka chưa nhận, phải ghi `NOT_REACHED` hoặc `UNKNOWN`, không bịa `observedCount=1` cho một report đẹp.

### 33.4. Skeleton kiểm assertion và evidence độc lập

```java
@Test
void orderCommitProducesOutboxIntent() throws Exception {
    UUID tenantId = UUID.randomUUID();
    OrderRequest request =
        fixtures.syntheticOrderForTenant(tenantId);

    MvcResult result = mvc.perform(
            post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(mapper.writeValueAsBytes(request))
                .with(jwt().jwt(token -> token
                    .claim("tenant_id", tenantId.toString())))
        ).andReturn();

    int status = result.getResponse().getStatus();

    evidence.record(new SafeObservation(
        EvidenceBoundary.HTTP_RESPONSE,
        "create-order",
        status == 201 ? "created" : "unexpected",
        1
    ));

    assertThat(status)
        .as("Create order status for scenario-17")
        .isEqualTo(201);

    long orders = readCommittedOrderCount(
        tenantId, request.externalId()
    );

    long outbox = readCommittedOutboxCount(
        tenantId, request.externalId()
    );

    evidence.record(new SafeObservation(
        EvidenceBoundary.DATABASE,
        "create-order",
        "committed-state-checked",
        Math.toIntExact(orders)
    ));

    assertThat(orders).isEqualTo(1L);
    assertThat(outbox).isEqualTo(1L);

    // Consumer stage is a separate bounded async assertion.
}
```

`OrderRequest`, fixtures, DB helpers và `evidence` là application/test support cần triển khai. Code không ghi raw request/response ra file; nó không tự kiểm Kafka publish, và `jwt()` từ Spring Security test support không thay kiểm signature thật. Nếu HTTP request fail trước DB assertion, vẫn chỉ attach safe observations đã ghi được.

### 33.5. Mô phỏng failure 409 và timeout

Khi expected `201` nhưng actual `409`, report tốt gồm:

```text
status=409
errorCode=ORDER_VERSION_CONFLICT
authPresent=true
requestShape=json/items=3
committedOrders=0
outboxIntent=0
consumerObservation=NOT_REACHED
requestBody=OMITTED
responseBody=OMITTED
```

Khi HTTP timeout và server outcome chưa biết, ghi `transportOutcome=TIMEOUT`, `serverOutcome=UNKNOWN`, không tự đặt HTTP status 500. Query committed DB/outbox và idempotency ledger để phân biệt server đã commit trước khi client timeout hay chưa. Nếu cần replay byte-exact, dùng synthetic fixture seed/minimal corpus được bảo vệ, không public raw data.

### 33.6. Kafka consumer đến sau HTTP response

`201`/`202` tùy contract không có nghĩa Kafka consumer đã commit effect. Test nên chờ event-specific processed ledger bằng bounded polling/Awaitility hoặc test probe, rồi so exact business event ID **trong memory**. Evidence ghi từng stage và outcome thật. Không dùng `Thread.sleep(1000)` rồi kết luận không có message.

## 34. Ma trận kiểm thử redaction và evidence correctness

| ID | Trường hợp | Assertion/evidence |
|---|---|---|
| E01 | Bearer Authorization | No token in artifact |
| E02 | Cookie, Set-Cookie | Presence only |
| E03 | API key custom header | Unknown header omitted |
| E04 | Query access_token | No raw full URL |
| E05 | URL-encoded canary | No decoded secret |
| E06 | Double-encoded canary | Avoid regex-based safety claims |
| E07 | Client-controlled correlation ID | Validate/alias |
| E08 | Presigned redirect Location | Omit signature |
| E09 | Nested JSON email | Omit raw value |
| E10 | Phone/address in arrays | Omit nested values |
| E11 | Unknown JSON fields | Default drop |
| E12 | Secret inside JSON field name | No raw keys |
| E13 | Free-text notes with token | No raw notes |
| E14 | Invalid JSON parse | Safe error category |
| E15 | Error detail echo email | Only stable code |
| E16 | Unexpected content type | Safe family/unknown |
| E17 | Oversized body | Size limit before capture |
| E18 | DTO assertion diff | No raw object dump |
| E19 | Exception embeds DB URL | Safe category only |
| E20 | HTTP client debug logging | No auth/body |
| E21 | MockMvc print handler | Safe handler replacement |
| E22 | WebTestClient assertion failure | No sensitive body diagnostics |
| E23 | WireMock near-miss diff | No raw journal export |
| E24 | MockWebServer recording | Sanitized metadata |
| E25 | Kafka key contains email | Alias/presence only |
| E26 | Kafka binary token header | No header bytes |
| E27 | Nested Kafka payload PII | Event type/count only |
| E28 | Kafka tombstone value null | Null-safe projection |
| E29 | RabbitMQ routing key tenant | Alias |
| E30 | DLQ contains malformed raw payload | Restricted policy |
| E31 | JDBC parameter logging | No sensitive values |
| E32 | JPA entity toString leaks | Do not dump entities |
| E33 | DB transaction not yet committed | Do not label committed |
| E34 | HTTP 202, outbox pending | Distinguish stages |
| E35 | Outbox retry | Stable event alias/attempt |
| E36 | Duplicate consumer delivery | Await both terminal |
| E37 | Negative no-message assertion | Quiescence/observation boundary |
| E38 | Multipart filename contains PII | Omit filename/path |
| E39 | PDF/EXIF metadata contains PII | No raw preview |
| E40 | Base64 encoded file bytes | Encoding is not redaction |
| E41 | Object presigned URL | No URL/signature |
| E42 | SHA-256 of email | Privacy review/omit |
| E43 | HMAC secret key in logs | Never expose key |
| E44 | HMAC pseudonym scope | Key/rotation policy |
| E45 | TestWatcher failure artifact | Safe observations only |
| E46 | TestWatcher artifact write fails | No raw fallback |
| E47 | JUnit PER_CLASS/parallel | Collector per invocation |
| E48 | Async worker after teardown | Close collector/quiesce |
| E49 | AssertJ full DTO equality | Targeted safe assertions |
| E50 | Boolean correctness assertion | No raw expected/actual |
| E51 | Canary in CI console | Pipeline canary scan |
| E52 | Canary in JUnit report XML | Check report content |
| E53 | Canary in trace exporter | Attribute allowlist |
| E54 | New unclassified schema field | Default omit |
| E55 | Sanitizer throws | Fail closed |
| E56 | CI uploader selects whole workspace | Restrict paths |
| E57 | Fork PR requests artifacts | Least privilege |
| E58 | Artifact retention expires | Deletion policy |
| E59 | Binary artifact too large | Metadata only |
| E60 | Two CI workers share collector | Scenario isolation |

### 34.1. Chọn tầng chạy phù hợp

- E01–E19: unit tests sanitizer, parser/error projection.
- E20–E24 và E31–E37: HTTP/DB integration với Spring TestContext và PostgreSQL Testcontainers.
- E25–E30 và E38–E44: messaging/storage integration.
- E45–E60: JUnit extension, console/XML/traces, artifact upload và CI parallelism.

Không cần biến tất cả cases thành E2E. Kết hợp nhiều unit canary checks với một số pipeline integration tests ở boundary thật để giữ suite vừa sâu vừa ổn định.

## 35. Chẩn đoán bằng chứng thiếu, sai hoặc rò

| Triệu chứng | Nguyên nhân có thể | Kiểm chứng |
|---|---|---|
| Artifact đã mask nhưng CI console có token | Logger chạy trước sanitizer | HTTP/client debug config |
| Token nằm trong JUnit XML | Assertion diff chứa raw DTO | Targeted safe assertions |
| Body leak từ WireMock verify failure | Journal/near-miss dump | Safe stub verification |
| Raw JWT ở trace span | Header instrumentation | Attribute filter/exporter |
| Email lọt qua nested metadata | Blacklist/regex yếu | Typed allowlist |
| Base64 canary xuất hiện | Chỉ encode, chưa omit | Binary evidence policy |
| Token prefix còn trong log | Partial masking | Omit value hoàn toàn |
| Event gắn nhầm test khác | Global collector | Scenario ownership |
| Evidence ghi COMMITTED nhưng không có row | Đọc trước commit | New committed transaction |
| HTTP 201 nhưng message pending | Async publish chưa xong | Outbox/consumer stage |
| No-message test pass nhưng sau đó có message | Chưa đợi quiescence | Completion marker |
| HMAC alias có collision/scope sai | Truncate/rotation | Pseudonym policy |
| SHA request có nhưng không replay được | Digest không reconstruct bytes | Synthetic fixture |
| Artifact trùng filename | Filename từ user/static path | Temp generated name |
| CI upload kéo *.har/*.dump | Glob quá rộng | Explicit safe paths |
| Sanitizer error dẫn tới raw fallback | Fail-open logic | Negative canary |
| Test setup fail, artifact trống | No observation before failure | Minimal safe failure stage |
| Failure không tái hiện lại | Seed/state/timing khác | Replay artifact + traces |
| File upload làm OOM | Buffer toàn raw trước giới hạn | Streaming caps |
| Container logs có credentials | Startup/driver logging | Container log policy |
| Fork PR nhìn thấy evidence restricted | ACL sai | Runner trust settings |

### 35.1. Quy trình điều tra có thứ tự

1. Xác định leak surface: console, JUnit XML, artifact, trace, DLQ, screenshot.
2. Tìm **điểm đầu tiên raw dữ liệu được ghi ra khỏi memory**.
3. Xác định dữ liệu thật hay synthetic, người xem và thời hạn lưu.
4. Ngăn phát tán/thu hồi quyền/xóa theo incident process khi cần.
5. Thay capture bằng typed allowlist projection, không chỉ regex cuối pipeline.
6. Thêm canary regression cho toàn các kênh output, không chỉ sanitizer unit.
7. Xác minh domain assertions vẫn bắt được lỗi HTTP status, DB commit và duplicate message.

## 36. Bài tập thực hành có tiêu chí chấp nhận

### 36.1. Lab A — Viết safe projection cho HTTP response

**Đề bài:** API trả `application/problem+json` có fields `code`, `message`, `details` và `requestId`. Viết một `HttpEvidenceProjector` chỉ cho phép:

```json
{
  "operation": "create-order",
  "status": 409,
  "errorCode": "ORDER_CONFLICT",
  "mediaFamily": "json",
  "messagePresent": true,
  "bodyOmitted": true
}
```

**Input adversarial:** `message` chứa email, JWT, line break, unknown nested map, `code` chứa chuỗi dài và control chars.

**Acceptance criteria:** output không chứa canary, mọi trường ngoài allowlist bị bỏ, `code` không hợp lệ thành `UNCLASSIFIED`, malformed/oversized JSON không dẫn đến raw dump, vẫn giữ status và operation alias cho debugging.

### 36.2. Lab B — JUnit TestWatcher chỉ xuất safe artifact

**Đề bài:** triển khai collector/test extension tương đương `EvidenceOnFailure`. Một test thất bại sau HTTP response `500`, evidence ghi request operation, status và DB committed outcome; một test pass không tạo raw artifact.

**Acceptance criteria:** filenames không dựa trên user input; không lưu Throwable raw; artifact có schema/version, output size limit, test invocation scope; I/O failure không kích hoạt fallback raw; CI uploader chỉ chọn thư mục sanitized; parallel tests không trộn observations.

### 36.3. Lab C — MockMvc + PostgreSQL Testcontainers

**Đề bài:** tạo request synthetic chứa email/địa chỉ, gọi `POST /orders` và kiểm committed order/outbox rows bằng PostgreSQL thật. Khi assertion sai, evidence chỉ giữ `operation/status/errorCode/rowCount` và test-owned alias.

**Acceptance criteria:** assertions kiểm đúng tenant, exact business rows, outbox đã commit, không dựa vào status đơn độc; raw request body không vào console, TestWatcher, SQL bind logs hay artifact; cleanup theo tenant và không xóa data của CI worker khác.

### 36.4. Lab D — Kafka duplicate delivery

**Đề bài:** đưa hai `OrderCreated` events cùng logical event ID qua broker/handler, consumer có inbox dedupe. Thu safe evidence topic alias, event type, partition/offset, delivery count và committed effect count.

**Acceptance criteria:** đợi hai invocations hoàn tất, inbox/DB business effect đúng một lần, headers/key/value raw bị bỏ; không suy “đã xử lý” từ một record được poll. Có test negative path của rollback và DLT theo policy.

### 36.5. Lab E — Multipart chứa sensitive metadata

**Đề bài:** upload một PDF synthetic có `filename` chứa canary email, `Content-Disposition`, form field note và binary metadata. Trả về checksum/metadata hợp đồng.

**Acceptance criteria:** evidence chỉ giữ media family, part count, size band, `integrityMatch` và error category. Không có filename, bytes, EXIF/PDF metadata hoặc presigned URL trong artifact. Size limit phải chặn buffer lớn ngay từ capture stage, không chỉ truncate file cuối.

### 36.6. Lab F — Bảo vệ CI artifact end-to-end

**Đề bài:** trong môi trường sandbox, chạy test có synthetic canary ở HTTP header/body, Kafka header/key, JPA entity/exception và một mock server journal. Thu console, JUnit XML, file evidence và logs được uploader chọn.

**Acceptance criteria:** canary không xuất hiện ở **mọi output channel**; leak test fail riêng dù business assertions pass. Nếu một channel bị phát hiện leak, tìm capture point trước sanitizer, sửa và thêm regression. Không dùng real tokens/PII để thử.

### 36.7. Lab G — Retry với unknown external outcome

**Đề bài:** provider stub nhận yêu cầu thành công nhưng client timeout; application retry cùng idempotency key, sau đó reconcile DB/outbox. Chỉ giữ attempt number, transport outcome, operation alias và committed state.

**Acceptance criteria:** không in provider request/token; không tự gán HTTP status cho timeout; one logical downstream effect; evidence phân biệt `UNKNOWN`, `CONFIRMED` và `RETRIED`. Không dùng arbitrary sleep để assert absence.

### 36.8. Lab H — Quy trình incident khi artifact lỡ chứa secret

**Đề bài:** diễn tập bằng synthetic canary một artifact public bị upload sai. Viết playbook: chặn upload mới, giới hạn access, xóa artifact, đánh giá backups, xác minh logs/traces, thay secret nếu đó là một incident thật, sửa pipeline và test lại.

**Acceptance criteria:** xử lý cả leak path ngoài `evidence.json`, không công bố raw incident payload khi viết báo cáo, có owner/quyền xử lý và bằng chứng kiểm thử sau sửa.

## 37. Câu hỏi tự đánh giá

1. Bằng chứng khác assertion và observation ở điểm nào?
2. Vì sao HTTP `201` không chứng minh Kafka consumer đã áp dụng event?
3. Vì sao một raw request dump không phải mặc định là artifact tốt?
4. Đâu là rủi ro khi `assertThat(actualDto).isEqualTo(expectedDto)` thất bại?
5. Vì sao không nên gọi `response.toString()` để debug mọi lỗi?
6. Những HTTP headers nào thường phải loại khỏi artifact?
7. Vì sao full URL có thể mang secret dù body đã được che?
8. Query parameter có duplicate/URL encoding gây khó khăn gì cho sanitizer?
9. Vì sao route template hữu ích hơn full URI trong evidence?
10. Tại sao `X-Request-ID` cũng phải validate hoặc alias?
11. Sự khác nhau giữa omit, presence, alias, mask và pseudonymization là gì?
12. Hash SHA-256 của email có tự trở thành dữ liệu vô danh không?
13. Khi nào HMAC pseudonym thích hợp hơn unsalted hash?
14. Vì sao unknown JSON field cần default omit?
15. Một trường `notes` có thể chứa token dù key không phải `password` thế nào?
16. Vì sao regex redaction không đủ cho nested JSON hoặc multipart?
17. Khi JSON parsing thất bại, vì sao không được log nguyên exception message?
18. Khi response quá lớn, vì sao truncate artifact **sau** buffer chưa đủ?
19. `Content-Type` lạ hoặc attacker-controlled được đưa vào evidence thế nào?
20. Binary Base64 có được coi là redacted content không?
21. Filename trong `Content-Disposition` có thể lộ những loại dữ liệu nào?
22. PDF thumbnail, screenshot và EXIF có thể chứa những gì nhạy cảm?
23. Kafka message envelope gồm những thành phần nào phải xét classification?
24. Kafka key/headers có luôn an toàn hơn value không?
25. Outbox row đã commit khác producer ack và consumer applied thế nào?
26. Vì sao một test duplicate message phải chờ cả hai invocations terminal?
27. “Không có message sau 200 ms” có chứng minh không bao giờ gửi event không?
28. SQL bind logging có thể gây leak dù JUnit không attach rows thế nào?
29. `@Transactional` trên JUnit test thread có thể làm DB evidence sai ra sao?
30. `TestWatcher` ghi failure artifact ở thời điểm nào, và vì sao collector phải scoped?
31. Một JUnit extension có nên đính kèm raw `Throwable` không?
32. Nếu artifact write thất bại, sanitizer nên fail-open hay fail-closed?
33. Vì sao CI secret masking không đủ khi value được encode hoặc tách nhỏ?
34. Vì sao phải kiểm JUnit XML và trace exporter ngoài `evidence.json`?
35. Test canary có thể phát hiện những lỗ hổng nào?
36. Tại sao nên dùng synthetic canary thay vì real credential?
37. Nếu sanitizer chỉ xử lý file cuối, những kênh nào có thể đã leak trước đó?
38. `@RegisterExtension` static và instance khác nhau về state isolation ra sao?
39. Khi HTTP response timeout, evidence nên ghi status bao nhiêu?
40. Vì sao attempt ID cần xuất hiện trong chuỗi evidence của một retry?
41. Khi nào chỉ ghi `checksumMatched=false` thay vì raw SHA-256?
42. Một artifact `sanitized=true` có chắc an toàn để public không?
43. CI runner từ fork PR phải được cấp quyền artifact/secrets như thế nào?
44. Vì sao retention/deletion phải xét cả backups và external log collectors?
45. Khi body nhạy cảm là đầu vào bắt buộc để tái hiện, có những cách thay thế nào?
46. Một fixture seed và request SHA có cho phép khôi phục raw bytes gốc không?
47. Làm sao giữ domain assertions mạnh trong khi không in expected/actual PII?
48. Nếu event chỉ poll mà chưa commit DB, evidence nên ghi trạng thái nào?
49. Vì sao test có `testId`/`scenarioAlias` chứ không dùng email người dùng làm correlation ID?
50. Làm sao chứng minh một sự cố rò không chỉ được sửa trong JUnit attachment mà ở toàn pipeline?

## 38. Checklist trước khi đưa bằng chứng integration tests vào CI

- [ ] Mục đích của mỗi evidence field được nêu rõ; không thu thập raw mặc định.
- [ ] Đã phân loại secret, token, cookie, PII, financial, free text và business identifiers.
- [ ] Request/response/message được project thành typed allowlisted DTO.
- [ ] Unknown fields/schema changes được omit theo mặc định.
- [ ] Redaction diễn ra **trước khi ghi** console/file/trace/artifact.
- [ ] Không dùng `toString()` của request/response/entity/Throwable để log tự động.
- [ ] Assertions raw trong memory có safe failure messages, không in DTO chứa secret.
- [ ] Raw expected/actual tokens không đi vào AssertJ/JUnit diffs.
- [ ] HTTP method, route template, status và stable error code được giữ khi hữu ích.
- [ ] Full URI/query, Authorization, Cookie, Set-Cookie và API keys không được ghi raw.
- [ ] Query parameters duplicate/encoded và path variables được xem xét.
- [ ] Correlation IDs/user-controlled headers được validate/alias và giới hạn độ dài.
- [ ] Response `detail/message` được bỏ nếu có thể echo input.
- [ ] Invalid/malformed/oversized JSON chỉ sinh safe error category.
- [ ] Nested arrays/maps và free text có canary redaction tests.
- [ ] JSON unknown keys/values không được vô tình log qua parser/debug.
- [ ] Multipart filenames, object keys và presigned URLs không bị attach.
- [ ] File bytes, Base64, thumbnails và EXIF/PDF metadata không mặc định an toàn.
- [ ] Binary/file capture có size/memory/streaming limits trước buffering.
- [ ] Hash/HMAC artifacts được review privacy; không dùng unsalted email hash vô tư.
- [ ] HMAC key, scope và rotation được quản lý ngoài artifact, không log key.
- [ ] Kafka topic/key/headers/value đều được classification.
- [ ] RabbitMQ routing keys/DLQ payload có chính sách tương ứng.
- [ ] Evidence phân biệt outbox intent, broker ack, consumer observed và applied.
- [ ] Negative assertions chờ quiescence hoặc nêu observation window rõ ràng.
- [ ] SQL/JPA logs không in bind parameters và sensitive entities.
- [ ] DB evidence phản ánh committed state đúng transaction boundary.
- [ ] Spring `@Transactional` test thread không được dùng nhầm để suy committed writes của workers.
- [ ] Spring MockMvc không bật `andDo(print())` cho request nhạy cảm.
- [ ] WebTestClient/RestAssured error diagnostics được kiểm và giới hạn.
- [ ] WireMock/MockWebServer recorded journals không được upload raw.
- [ ] Testcontainers startup/driver logs không làm lộ credentials.
- [ ] OpenTelemetry attributes, HTTP URLs, SQL statements và exception messages có filtering.
- [ ] JUnit `TestWatcher`/test reporter chỉ nhận safe observations.
- [ ] Test artifact file names được hệ thống sinh, không lấy từ request.
- [ ] Collector có scope theo test invocation/scenario ID.
- [ ] Worker/async callbacks không ghi vào collector đã đóng hoặc của test khác.
- [ ] Evidence rows/bytes/files có giới hạn.
- [ ] Artifact serialization/write failure không fallback raw body.
- [ ] Artifact có schema version, safe test alias và observed stage.
- [ ] Nếu test fail trước capture, chỉ attach safe minimal failure metadata.
- [ ] Synthetic canaries có trong headers, body, JSON nested, message headers, filename và exceptions.
- [ ] Canary tests kiểm cả artifact, CI console, JUnit XML và traces.
- [ ] Không dùng real secrets/PII làm canary.
- [ ] Artifact uploader chỉ chọn explicit sanitized directory/file patterns.
- [ ] CI runner/PR fork trust boundary có quyền tối thiểu.
- [ ] Artifacts có ACL phù hợp, không tự động public vì đã mask.
- [ ] Retention/deletion/backups và response khi phát hiện leak được định nghĩa.
- [ ] Screenshot/HAR/PCAP/full workspace upload bị hạn chế hoặc có policy riêng.
- [ ] Tests có synthetic fixtures và replay info đủ để chẩn đoán mà không cần raw PII.
- [ ] HTTP/database/message assertions kiểm exact domain invariants bên cạnh evidence.
- [ ] CI workers có tenant/scenario/topic/prefix riêng và cleanup theo owner.
- [ ] Background producers/consumers dừng trước cleanup và attachment finalization.
- [ ] Bài test chạy riêng, toàn suite và song song không trộn evidence.
- [ ] Bản báo cáo phân biệt điều đã quan sát, điều chưa quan sát và kết luận đúng ranh giới.

## Kết luận

**Bằng chứng tốt không phải dữ liệu nhiều nhất, mà là dữ liệu ít nhất đủ chứng minh assertion sai ở ranh giới nào.** Một integration test cần kiểm request, response, database commit và message delivery bằng các assertions mạnh, nhưng artifact chỉ nên chứa **safe projections** như HTTP status, error code đã allowlist, operation alias, item count, transaction outcome và event type. Không sử dụng raw body, token, cookie, email, filename hay exception message làm phương án debug mặc định.

Trong **JUnit, Spring TestContext và Testcontainers**, hãy tổ chức đường đi **capture trong bộ nhớ → allowlisted projection → canary validation → bounded artifact → CI upload được kiểm soát**, đồng thời kiểm toàn bộ console, JUnit XML, trace, mock server journal và broker logs. Bảo đảm watcher/collector có scope theo từng scenario, không trộn dữ liệu giữa workers hoặc đính kèm payload đến sau teardown; phân loại rõ một response đã trả, outbox đã commit, broker đã ack và consumer đã áp dụng.

Khi có một lỗi khó tái hiện, ưu tiên **synthetic fixture seed, minimized counterexample, safe event correlation và committed-state evidence**; nếu thật sự cần raw input, phải dùng kênh bảo vệ riêng theo policy. Cách làm này vừa giữ được sức mạnh chẩn đoán của integration tests trong CI, vừa tránh việc một lỗi nghiệp vụ bị biến thành **một lần phát tán dữ liệu nhạy cảm qua chính hệ thống kiểm thử**.





