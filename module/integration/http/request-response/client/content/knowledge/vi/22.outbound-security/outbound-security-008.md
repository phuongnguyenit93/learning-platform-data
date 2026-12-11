# Che token, mật khẩu và dữ liệu nhạy cảm trong log

## 1. Một dòng log có thể trở thành đường rò rỉ credential

Một HTTP client gọi Payment API và nhận lỗi 401. Developer bật debug để tìm nguyên nhân:

```text
DEBUG outbound request:
  POST https://payments.example.com/v1/charges?customerEmail=...
  Authorization: Bearer eyJ...
  X-Api-Key: ...
  Cookie: session=...
  body: {"cardToken":"...","customerEmail":"..."}

DEBUG response:
  status=401
  body={"error":"invalid_token","debug":"..."}
```

Log giúp tìm lỗi nhanh, nhưng giờ đây access token, API key, session cookie, thông tin khách hàng và dữ liệu thanh toán có thể nằm trong:

- File log trên pod/VM, stdout/stderr và container runtime.
- Log collector, SIEM, APM, distributed tracing backend.
- CI artifacts, crash dumps, support bundles và ticket đính kèm.
- Developer laptop, terminal scrollback, chat và ảnh chụp màn hình.
- Backup, archive, replica và hệ thống tìm kiếm có quyền truy cập rộng.

**Log là một bản sao dữ liệu có vòng đời và tập người đọc riêng.** Quyền truy cập log thường rộng hơn quyền truy cập database hoặc secret store; retention có thể dài hơn thời gian sống của token. Vì vậy, một HTTP client đáng tin cậy phải bảo vệ dữ liệu nhạy cảm **ngay tại điểm phát sinh telemetry**, trước khi thông tin rời khỏi process.

Bài thuộc chương **Bảo mật đầu ra** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. Module học thiết kế HTTP client tin cậy từ URI, headers, methods và response đến authentication, timeout, retry, connection management, observability và kiểm thử mạng bất thường; thực hành với JDK HttpClient, Spring RestClient/WebClient và các transport phù hợp.

Sau bài học, bạn có thể:

1. Xác định dữ liệu nào được phép, bị hạn chế hoặc tuyệt đối không được ghi vào log.
2. Che token, password, API key, cookie, chữ ký, query parameter và payload nhạy cảm.
3. Thiết kế **allowlist logging** và redaction tập trung thay vì cố phát hiện mọi bí mật bằng blacklist.
4. Bảo vệ logs từ JDK HttpClient, Spring RestClient/WebClient, Apache HttpClient, OkHttp và tracing instrumentation.
5. Ghi lỗi đủ để chẩn đoán mà không serialize request/response hoặc exception chứa secret.
6. Kiểm thử tự động bằng secret-canary, capture log events và kiểm tra các đường lỗi/callback.
7. Quản lý quyền truy cập, retention, incident response và quy trình rotation khi credential đã bị lộ.

> **Phạm vi:** Ví dụ dùng Java 17+, SLF4J/Logback, Spring Framework 6.x, Micrometer/Observation và các HTTP clients phổ biến. Tên API/behavior của interceptor, filter, logging level và tracing exporter có thể khác theo version. Ví dụ dùng giá trị giả và marker; không có credential thật. Bài tập trung vào **bảo vệ telemetry**; logging policy phải phù hợp phân loại dữ liệu, hợp đồng API và yêu cầu pháp lý của tổ chức.

## 2. Threat model: log đi qua những đâu?

Một request outbound không chỉ đi qua HTTP client. Nó có thể được quan sát bởi nhiều thành phần:

```mermaid
flowchart LR
    A["Application code"] --> B["HTTP client/interceptor"]
    B --> C["Proxy / gateway"]
    B --> D["Application logs"]
    B --> E["Metrics / tracing"]
    D --> F["Collector / agent"]
    E --> F
    F --> G["SIEM / APM / log storage"]
    G --> H["Search / dashboards / export"]
    G --> I["Backup / archive"]
    H --> J["Support / developer access"]
```

Các rủi ro:

- **Credential disclosure:** token/password/API key được ghi nguyên dạng.
- **Personal data exposure:** email, số điện thoại, địa chỉ, định danh người dùng, IP hoặc dữ liệu định danh khác xuất hiện trong URL/body.
- **Payment/health/regulated data:** payload có thông tin thanh toán, hồ sơ sức khỏe hoặc dữ liệu thuộc phạm vi quản lý đặc biệt.
- **Cross-tenant leakage:** log request A mang dữ liệu tenant B do context hoặc shared mutable fields.
- **Replay:** token/cookie/session còn hiệu lực có thể bị dùng lại nếu người đọc log có quyền truy cập.
- **Privilege escalation:** proxy credential, signing key hoặc service token bị lộ cho người có quyền đọc log nhưng không có quyền dùng secret store.
- **Retention expansion:** token đã hết hạn nhưng bản sao trong archive/backup vẫn tồn tại.
- **Secondary exposure:** log được copy sang ticket, chat, email, local file hoặc nhà cung cấp telemetry khác.

**Không chỉ log level DEBUG mới nguy hiểm.** Exception message, HTTP status handler, access log, trace attributes, metrics exemplar, audit event và log của proxy/sidecar đều có thể mang dữ liệu nhạy cảm.

## 3. Phân loại dữ liệu trước khi thiết kế log

Một policy hữu ích phải phân biệt dữ liệu theo mức độ và mục đích:

| Nhóm | Ví dụ | Mặc định khi log |
| --- | --- | --- |
| Public/technical metadata | HTTP method, route template, status class, duration | Có thể ghi sau khi chuẩn hóa |
| Operational identifiers | Service name, upstream alias, attempt number | Có thể ghi theo allowlist |
| Correlation identifiers | Trace ID, correlation ID đã validate | Thường được phép trong logs/traces có kiểm soát |
| Internal identifiers | Order ID, tenant ID, account ID | Chỉ ghi nếu policy cho phép; ưu tiên pseudonymized/limited |
| Personal data | Email, phone, address, IP, full name | Không ghi mặc định; cần mục đích và policy rõ |
| Authentication secrets | Bearer/access/refresh token, API key, password | **Không ghi** |
| Session secrets | Cookie, session ID, CSRF token | **Không ghi** |
| Cryptographic material | Private key, HMAC secret, client secret | **Tuyệt đối không ghi** |
| Payment credentials | PAN, CVV, payment token, bank credentials | Không ghi; tuân thủ chuẩn/contract |
| Request/response body | JSON, XML, multipart, binary | Không ghi nguyên dạng mặc định |
| Raw URL/query | Search terms, email, access token, signed URL | Không ghi nguyên dạng mặc định |
| Error diagnostics | Exception class, sanitized category, safe code | Có thể ghi đã chuẩn hóa |

Phân loại cần được **định nghĩa bởi data owner/security/privacy policy**, không tự suy ra từ tên field. Ví dụ `customerRef` có thể là ID giả danh trong một hệ thống, nhưng vẫn là dữ liệu cá nhân trong bối cảnh khác.

### 3.1. Ba quyết định cho mỗi field

Với từng field có thể đi vào log, trả lời:

1. **Có cần không?** Nếu bỏ field mà vẫn điều tra được, bỏ.
2. **Có thể chuẩn hóa không?** Dùng route template, enum outcome, status class thay cho raw value.
3. **Nếu cần nhận diện, có thể pseudonymize không?** Dùng keyed HMAC có quản lý key, không hash ngây thơ một giá trị có không gian đoán nhỏ.

Không ghi một field chỉ vì “nó hữu ích khi debug”. Phải có use case, người đọc, retention và kiểm soát truy cập tương ứng.

## 4. Allowlist logging: chỉ ghi những gì đã được phê duyệt

**Allowlist** là lựa chọn an toàn cho HTTP telemetry:

```text
ĐƯỢC PHÉP (ví dụ):
  service = "order-api"
  upstream = "inventory"
  method = "GET"
  route = "/v1/stocks/{sku}"
  status = 200
  duration_ms = 84
  outcome = "SUCCESS"
  retry_count = 0
  trace_id = validated trace identifier

KHÔNG ĐƯỢC PHÉP MẶC ĐỊNH:
  Authorization / Proxy-Authorization
  Cookie / Set-Cookie
  X-Api-Key / client secret / password
  raw URL/query string
  raw request/response body
  exception message chứa URI/header/body
```

### 4.1. Vì sao blacklist không đủ?

Blacklist có thể che `Authorization`, nhưng bỏ sót:

- `X-Auth-Token`, `X-Api-Key`, `X-Amz-Security-Token`, custom vendor headers.
- `access_token`, `refresh_token`, `client_secret`, `password` trong query/form/body.
- `Cookie`, `Set-Cookie`, `Proxy-Authorization`.
- JWT được đặt trong header lạ hoặc nested JSON.
- Signed URL, SAS token, presigned query parameters.
- Exception message có toàn URL, redirect `Location` hoặc body.
- Field mới xuất hiện khi API thay schema.

**Allowlist quyết định dữ liệu được ghi; redaction là lớp phòng thủ bổ sung.** Không dùng redaction như giấy phép bật wire logging toàn bộ request.

### 4.2. Log route template thay cho raw URI

```text
Không nên:
  GET https://inventory.example.com/v1/stocks/SKU-42?tenant=shop-a

Nên:
  method=GET
  upstream=inventory
  route=/v1/stocks/{sku}
  status=200
```

Route template vẫn cung cấp ngữ cảnh điều tra nhưng không tiết lộ identifier/query. Nếu cần tìm một operation cụ thể, dùng correlation/trace ID đã validate hoặc ID nội bộ đã pseudonymize theo policy.

## 5. Những vị trí thường chứa secret trong HTTP

### 5.1. Request headers

Các header thường cần **redact hoặc loại khỏi log**:

| Header | Dữ liệu | Xử lý mặc định |
| --- | --- | --- |
| `Authorization` | Bearer, Basic, custom auth | Redact toàn bộ |
| `Proxy-Authorization` | Proxy username/password/token | Redact toàn bộ |
| `Cookie` | Session/authentication cookies | Redact toàn bộ |
| `Set-Cookie` | Session cookie, flags và secret | Redact toàn bộ |
| `X-Api-Key`, `Api-Key` | API credential | Redact toàn bộ |
| `X-Auth-Token`, `X-Access-Token` | Access token | Redact toàn bộ |
| `X-CSRF-Token` | CSRF/session-bound secret | Redact |
| `X-Amz-Security-Token` | Temporary cloud credential | Redact |
| `Signature`, `X-Signature` | HMAC/request signature | Redact |
| `X-Client-Secret` | Client secret | Redact |
| `Traceparent`, `Tracestate` | Trace context | Chỉ ghi theo tracing policy; không phải auth token |
| `X-Correlation-Id` | Correlation identifier | Validate/giới hạn độ dài; không dùng làm metric label |

**Không dựa vào capitalization.** HTTP header names không phân biệt hoa/thường; `authorization`, `AUTHORIZATION` và `Authorization` đều cần được xử lý như nhau.

### 5.2. URL và query parameters

Secret có thể xuất hiện trong:

```text
https://api.example.com/callback
  ?access_token=...
  &api_key=...
  &sig=...
  &X-Amz-Credential=...
  &customerEmail=...
```

Không log raw URI hoặc `URI.toString()` trong exception nếu query có thể chứa dữ liệu nhạy cảm. Cần chuẩn hóa:

- scheme/host/port theo policy (có thể ghi alias upstream thay host thật).
- route template đã được resolve từ router/endpoint definition.
- query **không ghi** hoặc chỉ giữ tên parameter đã allowlist, không giữ value.
- userinfo trong URI luôn bị loại; không cho credentials trong URL.
- path segment có thể là email, phone, account ID hoặc reset token — không mặc định an toàn chỉ vì nó không nằm trong query.

### 5.3. Request và response body

JSON body có thể chứa token, PII hoặc secret nested:

```json
{
  "customer": {
    "email": "person@example.invalid",
    "phone": "+000000000",
    "address": "redacted"
  },
  "payment": {
    "cardToken": "CANARY_SECRET",
    "authorizationCode": "CANARY_SECRET"
  }
}
```

Multipart upload, XML, GraphQL variables, protobuf, binary và streaming bodies còn khó kiểm tra hơn. **Không log body mặc định**, kể cả response từ upstream đáng tin. Nếu có use case chẩn đoán bắt buộc, tạo một **diagnostic projection** chỉ gồm field đã duyệt, có giới hạn bytes, retention ngắn, access kiểm soát và test chống lộ dữ liệu.

### 5.4. Exception và stack trace

Exception message có thể chứa:

- URL/query đầy đủ.
- Header dump hoặc HTTP request object.
- Response body do server trả.
- Proxy URI với userinfo.
- SQL/connection string hoặc filesystem path có credential.
- Token endpoint response/authorization error description.

Stack trace hữu ích cho loại lỗi và vị trí code, nhưng message của exception **không mặc định an toàn**. Ghi class name, error category, cause type và stack trace theo policy; sanitize message hoặc bỏ message khi không chắc.

## 6. Masking, redaction, hashing và pseudonymization

Các kỹ thuật này không tương đương:

| Kỹ thuật | Ví dụ | Mục tiêu | Giới hạn |
| --- | --- | --- | --- |
| Redaction | `Authorization=[REDACTED]` | Không xuất secret | Mất khả năng phân biệt giá trị |
| Masking | `email=a***@example.invalid` | Giảm lộ một phần | Vẫn có thể nhận diện/đoán |
| Truncation | `token=[OMITTED]` | Bỏ phần lớn dữ liệu | Prefix/suffix token có thể đủ để lạm dụng hoặc correlate |
| Hash | SHA-256(value) | Tạo fingerprint ổn định | Dữ liệu entropy thấp có thể dò ngược bằng dictionary |
| Keyed HMAC | HMAC(secretKey, normalizedId) | Pseudonymize có key | Vẫn là dữ liệu có thể liên kết; phải quản lý key |
| Aggregation | `status_class=4xx` | Giữ tín hiệu tổng hợp | Không thay audit record cần thiết |

**Không log 4 hoặc 8 ký tự đầu token để “debug”.** Prefix có thể nhận diện provider/key, suffix có thể hỗ trợ correlate/replay trong một số hệ thống. Mặc định redaction toàn bộ.

### 6.1. Khi nào cần pseudonymization?

Ví dụ cần đếm số request của cùng một tenant trong logs nhưng không muốn ghi tenant ID nguyên bản. Có thể dùng HMAC-SHA-256 với key quản lý ngoài ứng dụng:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public final class LogPseudonymizer {
    private final byte[] key;

    public LogPseudonymizer(byte[] key) {
        this.key = key.clone();
    }

    public String pseudonymizeTenant(String tenantId)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] digest = mac.doFinal(
                tenantId.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest, 0, 12);
    }
}
```

Đây là ví dụ minh họa; production cần quản lý key version/rotation, tránh giữ key trong source/log, và đánh giá liệu output có còn là dữ liệu cá nhân theo policy hay không. **Không dùng SHA-256 không khóa** cho email/phone/tenant IDs entropy thấp: attacker có thể thử dictionary.

### 6.2. Masking không thay authorization

`a***@example.invalid` vẫn có thể nhận diện người dùng; `tenant-hmac=...` vẫn có thể liên kết nhiều sự kiện. Pseudonymized logs vẫn cần quyền truy cập, retention và kiểm soát export như dữ liệu nhạy cảm phù hợp.

## 7. Thiết kế safe event thay vì serialize HTTP request

Một cách làm tốt là xây DTO riêng cho telemetry, không chứa request object hoặc headers:

```java
public record OutboundHttpEvent(
        String upstream,
        String method,
        String route,
        Integer status,
        long durationMs,
        int attempt,
        String outcome,
        String errorCategory,
        String correlationId) {}
```

DTO này không có `HttpRequest`, `ClientRequest`, `HttpHeaders`, body, token, raw URI hay exception message. Logging layer vì vậy không thể vô tình serialize toàn bộ request.

```java
import java.util.regex.Pattern;

public final class SafeLogValues {
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,80}");

    private SafeLogValues() {}

    public static String correlationId(String value) {
        if (value == null || !SAFE_ID.matcher(value).matches()) {
            return "unavailable";
        }
        return value;
    }
}
```

Pattern là ví dụ cho format nội bộ; cập nhật nếu correlation ID hợp lệ có định dạng khác. Không đưa raw input có newline/control characters vào log vì có thể tạo **log injection/forged entries**. Tốt hơn tạo correlation ID ở trust boundary và validate/giới hạn độ dài trước khi dùng.

### 7.1. Ghi event với structured fields

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OutboundLogger {
    private static final Logger log =
            LoggerFactory.getLogger(OutboundLogger.class);

    public void completed(OutboundHttpEvent event) {
        log.info(
                "outbound_http upstream={} method={} route={} "
                + "status={} duration_ms={} attempt={} outcome={} "
                + "error_category={} correlation_id={}",
                event.upstream(), event.method(), event.route(),
                event.status(), event.durationMs(), event.attempt(),
                event.outcome(), event.errorCategory(),
                SafeLogValues.correlationId(event.correlationId()));
    }
}
```

SLF4J placeholders tránh nối chuỗi không cần thiết khi log level tắt; để có JSON thật, cần encoder/layout structured logging phù hợp. **Không log request object bằng `toString()`**: implementation có thể bao gồm URL, headers hoặc body.

## 8. Header redaction: canonicalize và allowlist

Nếu diagnostics cần ghi một vài request headers, chỉ chọn header an toàn đã duyệt:

```java
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class SafeHeaderProjection {
    private static final Set<String> ALLOWED =
            Set.of("accept", "content-type");

    private SafeHeaderProjection() {}

    public static Map<String, String> project(
            Map<String, ? extends Iterable<String>> headers) {
        Map<String, String> safe = new TreeMap<>();
        headers.forEach((name, values) -> {
            String normalized = name.toLowerCase(Locale.ROOT);
            if (!ALLOWED.contains(normalized)) {
                return;
            }
            var iterator = values.iterator();
            String value = iterator.hasNext() ? iterator.next() : "";
            safe.put(normalized, sanitize(value));
        });
        return Map.copyOf(safe);
    }

    private static String sanitize(String value) {
        if (value == null) return "";
        String singleLine = value.replaceAll("[\\r\\n\\p{Cntrl}]", " ");
        return singleLine.length() > 160
                ? singleLine.substring(0, 160) : singleLine;
    }
}
```

Allowlist cố ý nhỏ. Ngay cả `Content-Type` cũng có thể chứa metadata nhạy cảm trong một số hệ thống; đánh giá theo contract. Code chỉ lấy giá trị đầu tiên và giới hạn độ dài, không phải parser đầy đủ cho mọi header.

### 8.1. Denylist là defense in depth, không phải giấy phép log mọi header

```java
import java.util.Locale;
import java.util.Set;

public final class HeaderRedactor {
    private static final Set<String> ALWAYS_REDACT = Set.of(
            "authorization", "proxy-authorization",
            "cookie", "set-cookie", "x-api-key", "api-key",
            "x-auth-token", "x-access-token", "x-csrf-token",
            "x-amz-security-token", "x-client-secret",
            "signature", "x-signature");

    private HeaderRedactor() {}

    public static String safeValue(String name, String value) {
        String key = name.toLowerCase(Locale.ROOT);
        return ALWAYS_REDACT.contains(key) ? "[REDACTED]" : value;
    }
}
```

Denylist không thể bao phủ mọi custom secret header. HTTP header names không phân biệt hoa/thường; normalize trước khi so sánh. **Allowlist vẫn là lớp chính**, redaction chỉ bổ sung.

### 8.2. Không join nhiều header values một cách mù quáng

Một số headers có thể xuất hiện nhiều lần và có cú pháp riêng. Nối mọi giá trị có thể làm parser sai, đồng thời làm lộ cookie/challenge. Nếu không có use case đã duyệt, bỏ header khỏi log.

## 9. URI logging: bỏ query và userinfo

Không nên:

```java
log.info("Calling {}", request.uri());
```

URI có thể chứa userinfo, path segment nhạy cảm và query secrets. Ưu tiên ghi upstream alias, method và route template:

```java
public record SafeTarget(
        String upstream, String method, String routeTemplate) {}

SafeTarget target = new SafeTarget(
        "inventory", "GET", "/v1/stocks/{sku}");
```

Nếu cần ghi scheme/host, normalize bằng cấu hình đã duyệt. Không ghi query value dù hiện tại query chưa có token; API có thể bổ sung tham số nhạy cảm về sau. Path segment cũng có thể là email, phone, account ID hoặc reset token.

### 9.1. Nếu cần giữ tên query parameter

Chỉ ghi tên parameter đã allowlist và không ghi value:

```text
query_keys = ["page", "sort"]
query_values = [OMITTED]
```

Ngay cả tên parameter cũng có thể tiết lộ hoạt động; signed URLs/presigned object storage URLs có thể chứa chữ ký trong cả path và query. Một exception như `ResourceAccessException` có thể bọc request URI; không ghi `exception.getMessage()` nếu chưa sanitize.

## 10. Body logging: không đọc stream chỉ để debug

HTTP body có thể:

- Chỉ đọc được một lần (InputStream/Flux<DataBuffer>).
- Lớn hoặc không có giới hạn rõ.
- Chứa secret/PII nested, encoded hoặc nén.
- Được ký, mã hóa hoặc chứa binary.
- Có dữ liệu do attacker kiểm soát, bao gồm log injection.

Một interceptor cố đọc body có thể **tiêu thụ stream**, làm client không còn body để gửi hoặc response không được giải phóng. Với WebFlux, join mọi `DataBuffer` để log có thể tạo memory spike và phá backpressure/cancellation.

**Không log raw body mặc định.** Nếu có use case chẩn đoán bắt buộc:

1. Định nghĩa schema và field projection cho đúng endpoint.
2. Chỉ serialize các field đã duyệt; không lấy toàn bộ DTO rồi regex thay thế.
3. Giới hạn bytes và thời gian xử lý.
4. Redact trên cấu trúc đã parse; nếu parse lỗi thì **không dump raw payload**.
5. Không ghi multipart/binary/streaming body.
6. Có sampling, retention ngắn, access approval và audit.
7. Test secret canary trong nested arrays, escaped strings và body malformed.

### 10.1. Diagnostic projection theo kiểu dữ liệu

```java
public record SafePaymentDiagnostic(
        String operationType,
        String currency,
        String paymentProvider,
        String outcomeCategory) {}

SafePaymentDiagnostic projection =
        new SafePaymentDiagnostic(
                "AUTHORIZE", "VND", "provider-a", "DECLINED");
```

Không có card number, CVV, payment token, authorization code, customer email hoặc raw response body. Không dùng DTO đầy đủ làm log event vì schema thêm field mới có thể âm thầm làm lộ dữ liệu.

### 10.2. Response body có lỗi vẫn là dữ liệu không tin cậy

Body lỗi từ upstream có thể phản chiếu request, chứa stack trace, SQL fragments, account details hoặc input attacker. Không log nguyên body chỉ vì status là 400/500. Chỉ xuất error code/category đã validate và giới hạn.

## 11. Exception handling: giữ cause, bỏ secret khỏi message

Mẫu không an toàn:

```java
catch (Exception error) {
    log.error("Outbound call failed: {}", error.getMessage());
    throw new IllegalStateException(
            "Call failed: " + error.getMessage(), error);
}
```

Nếu message có raw URL/query/header/body, nó sẽ được ghi vào log và có thể được trả về qua error handler. Tạo lỗi có category và safe code:

```java
public enum OutboundErrorCategory {
    PROXY_AUTH,
    ORIGIN_AUTH,
    FORBIDDEN,
    RATE_LIMITED,
    CONNECT_TIMEOUT,
    TLS_VALIDATION,
    UPSTREAM_5XX,
    RESPONSE_DECODE,
    UNKNOWN
}

public record SafeOutboundFailure(
        String upstream,
        String route,
        OutboundErrorCategory category,
        Integer httpStatus,
        String correlationId) {}
```

Ở boundary, log các field đã duyệt:

```java
catch (Exception error) {
    log.warn(
            "outbound_failed upstream={} route={} "
            + "category={} exception_type={} correlation_id={}",
            "inventory", "/v1/stocks/{sku}", classify(error),
            error.getClass().getSimpleName(),
            SafeLogValues.correlationId(correlationId));
    throw new InventoryUnavailableException(
            "Inventory temporarily unavailable", error);
}
```

`classify(error)` là logic phân loại đã chuẩn hóa; exception được giữ làm cause cho code có quyền xử lý nhưng **không tự động serialize cause vào public response**. Nếu framework tự log stack trace/cause ở layer khác, policy redaction phải áp ở layer đó nữa.

### 11.1. Stack trace có thể được phép, message thì không mặc định

Stack trace hữu ích để tìm vị trí code và loại exception, nhưng message có thể chứa URL/headers/body. Có thể ghi stack trace theo policy, song cần kiểm thử log event thực tế; logger có thể in cause chain dù câu lệnh chỉ ghi exception.

### 11.2. Không trả upstream error body cho caller một cách mù quáng

Nếu Order API trả nguyên body lỗi từ Payment/Inventory, có thể tiết lộ thông tin nội bộ và dữ liệu nhạy cảm. Map sang problem code/description được phê duyệt; giữ correlation ID để người vận hành tra cứu trong hệ thống logs có kiểm soát.

## 12. Spring RestClient: interceptor chỉ ghi metadata an toàn

Một `ClientHttpRequestInterceptor` có thể đo thời gian và ghi method/status mà không đọc headers/body/URI:

```java
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class SafeRestClientLogging
        implements ClientHttpRequestInterceptor {
    private static final Logger log =
            LoggerFactory.getLogger(SafeRestClientLogging.class);

    @Override
    public ClientHttpResponse intercept(
            org.springframework.http.HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {
        long started = System.nanoTime();
        try {
            ClientHttpResponse response =
                    execution.execute(request, body);
            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000;
            log.info(
                    "outbound_http method={} status={} duration_ms={}",
                    request.getMethod(),
                    response.getStatusCode().value(),
                    elapsedMs);
            return response;
        } catch (IOException error) {
            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000;
            log.warn(
                    "outbound_http_failed method={} duration_ms={} "
                    + "exception_type={}",
                    request.getMethod(), elapsedMs,
                    error.getClass().getSimpleName());
            throw error;
        }
    }
}
```

Đăng ký trên client:

```java
RestClient client = RestClient.builder()
        .requestInterceptor(new SafeRestClientLogging())
        .build();
```

Mẫu chỉ ghi method/status/duration. Trong production nên bổ sung **upstream alias và route template từ cấu hình/adapter**, không lấy raw `request.getURI()`. Không gọi `request.getHeaders().toSingleValueMap()` để log toàn bộ, và không serialize `body`. Nếu exception không phải `IOException` (ví dụ runtime decoding error ở layer khác), cần policy logging ở boundary tương ứng.

## 13. Spring WebClient: filter không đọc body

`ExchangeFilterFunction` có thể quan sát request/response metadata. Đặt route template trong request attribute do adapter kiểm soát:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.reactive.function.client.*;
import reactor.core.publisher.Mono;

public final class SafeWebClientLogging {
    private static final Logger log =
            LoggerFactory.getLogger(SafeWebClientLogging.class);

    public static ExchangeFilterFunction filter() {
        return (request, next) -> {
            String route = request.attribute("safe.route")
                    .map(Object::toString)
                    .filter(value -> value.matches(
                            "[A-Za-z0-9_./{}:-]{1,160}"))
                    .orElse("unknown");
            long started = System.nanoTime();

            return next.exchange(request)
                    .doOnNext(response -> {
                        long elapsedMs =
                                (System.nanoTime() - started) / 1_000_000;
                        log.info(
                                "outbound_http method={} route={} "
                                + "status={} duration_ms={}",
                                request.method(), route,
                                response.statusCode().value(), elapsedMs);
                    })
                    .doOnError(error -> log.warn(
                            "outbound_http_failed method={} route={} "
                            + "exception_type={}",
                            request.method(), route,
                            error.getClass().getSimpleName()));
        };
    }
}
```

Adapter có thể thêm attribute:

```java
Mono<Stock> result = webClient.get()
        .uri("/v1/stocks/{sku}", sku)
        .attribute("safe.route", "/v1/stocks/{sku}")
        .retrieve()
        .bodyToMono(Stock.class);
```

Filter **không đọc response body**, không log URL đầy đủ và không giữ request object trong event. Kiểm tra `safe.route` phải do code đáng tin cậy đặt, không nhận nguyên giá trị từ header caller. `doOnError` ở filter ghi loại exception; nếu adapter hoặc global handler cũng log lỗi, tránh duplicate log chứa message nhạy cảm.

### 13.1. Không dùng ExchangeFilterFunction để consume body nhiều lần

Một filter gọi `response.bodyToMono(String.class)` để log có thể tiêu thụ body trước khi downstream decoder đọc. Việc cache body hoặc tạo buffer mới cũng có giới hạn memory/lifecycle và dễ giữ payload nhạy cảm. **Không làm body logging trong filter chung**; nếu có diagnostic projection, đặt ở adapter biết schema và policy.

## 14. JDK HttpClient: log do JDK phát ra cũng phải được kiểm soát

JDK HttpClient không yêu cầu ứng dụng tự log toàn bộ wire traffic. Một số bản JDK có logger nội bộ điều khiển bằng system property `jdk.httpclient.HttpClient.log`; các category có thể bao gồm request/headers/frames/SSL hoặc thông tin protocol tùy version.

Ví dụ bật logging sâu có thể làm lộ headers/metadata:

```text
-Djdk.httpclient.HttpClient.log=errors,requests,headers,frames,ssl,trace
```

**Không bật cấu hình trace/wire chi tiết này ở production theo mặc định.** Category và nội dung thực tế thay đổi theo JDK version; cần đọc tài liệu đúng runtime và test output bằng secret canary trước khi bật ở môi trường cô lập. Nếu phải bật để chẩn đoán, giới hạn thời gian/phạm vi, bảo vệ log destination, và xác nhận các secrets không xuất hiện.

Ở application layer, ghi method, route, status, duration và outcome như safe event; không log `HttpRequest`, `HttpHeaders` hay `HttpResponse.body()` nguyên dạng.

## 15. Apache HttpClient và wire logging

Apache HttpClient có thể được cấu hình logging cho client internals/wire. Wire logging rất hữu ích khi điều tra framing, proxy, TLS-adjacent behavior và headers, nhưng **có thể hiển thị nội dung HTTP thực tế**.

Các nguyên tắc:

- Tách logger operational (route/status/duration/pool) khỏi logger wire.
- Không bật wire logs mặc định trong production.
- Nếu cần wire diagnostics, dùng môi trường test với dữ liệu giả và secret canary.
- Không chuyển log wire chứa Authorization/Cookie/Proxy-Authorization vào SIEM dùng chung.
- Đảm bảo redaction xảy ra **trước** khi event được serialize/export; đừng dựa vào dashboard che text sau khi dữ liệu đã được lưu.
- Kiểm tra cả HTTP/1.1, HTTP/2, CONNECT và lỗi body streaming.

`PoolingHttpClientConnectionManager` metrics (leased, available, pending, max) thường cung cấp thông tin vận hành mà không cần dump wire payload. Ưu tiên metrics đó khi câu hỏi là pool có cạn hay không.

## 16. OkHttp: HttpLoggingInterceptor không phải safe logger mặc định

`HttpLoggingInterceptor` có các mức `NONE`, `BASIC`, `HEADERS` và `BODY`. Mức BODY có thể ghi payload; HEADERS có thể ghi credential nếu không redaction; BASIC có thể ghi URL/request line chứa query.

Ví dụ một cấu hình **phòng vệ bổ sung**, không phải giấy phép log mọi nội dung:

```java
import okhttp3.logging.HttpLoggingInterceptor;

HttpLoggingInterceptor wireLogger =
        new HttpLoggingInterceptor(
                message -> applicationLogger.debug("okhttp {}", message));

wireLogger.redactHeader("Authorization");
wireLogger.redactHeader("Proxy-Authorization");
wireLogger.redactHeader("Cookie");
wireLogger.redactHeader("Set-Cookie");
wireLogger.redactHeader("X-Api-Key");
wireLogger.redactQueryParams(
        "access_token", "api_key", "sig", "token");

// Chỉ dùng ở môi trường kiểm thử với dữ liệu giả.
wireLogger.setLevel(HttpLoggingInterceptor.Level.HEADERS);
```

Ngay cả với redaction, HEADERS vẫn có thể làm lộ custom secret headers chưa được khai báo và BASIC có thể in URL/path/query chưa được mask. Production nên dùng `NONE` hoặc một interceptor metadata-only do ứng dụng kiểm soát. Kiểm tra API/version của logging-interceptor đang dùng.

### 16.1. Redact header không xử lý body JSON

`redactHeader` và `redactQueryParams` không tự phát hiện token trong JSON body, XML, multipart, GraphQL variables hay text response. Không dùng BODY logging trên dữ liệu production nhạy cảm chỉ vì đã gọi hai hàm redaction.

## 17. Tracing và metrics cũng là đầu ra cần bảo vệ

Một lỗi phổ biến là đã redact application logs nhưng OpenTelemetry/Micrometer vẫn export:

- `url.full` có query chứa token hoặc email.
- HTTP request/response headers được capture theo cấu hình instrumentation.
- Baggage chứa tenant/user/email/token.
- Exception event chứa raw error message/stack data.
- Span attributes chứa raw path, body-derived values hoặc custom tags.
- Metrics labels có user ID, tenant ID, raw URI hoặc token fingerprint.

### 17.1. Chỉ capture HTTP headers đã allowlist

Khi dùng automatic instrumentation, kiểm tra cấu hình **captured request/response headers** của agent/SDK. Không bật wildcard capture. Tối thiểu:

```text
NÊN GIỮ (nếu đã duyệt):
  content-type
  accept
  x-correlation-id (đã validate, nếu cần)

KHÔNG CAPTURE:
  authorization
  proxy-authorization
  cookie
  set-cookie
  x-api-key
  x-auth-token
  mọi custom secret headers
```

Tên property cụ thể phụ thuộc OpenTelemetry agent, Spring/Micrometer instrumentation và version. Kiểm tra tài liệu của exporter/agent đang chạy; **không giả mọi instrumentation mặc định đều an toàn hoặc đều capture headers**.

### 17.2. URL semantic attributes cần được xem xét

Một số tracing conventions có thuộc tính URL đầy đủ. Nếu query có signed token/PII, phải dùng instrumentation/configuration cho phép **sanitize trước export**, hoặc chỉ ghi scheme/host/route template đã duyệt. Không cố xóa dữ liệu sau khi span đã được exporter gửi tới backend.

### 17.3. Baggage không phải kho bí mật

W3C baggage có thể đi qua nhiều downstream services và vendors. Không đưa access token, refresh token, password, email hoặc dữ liệu cá nhân vào baggage. Dùng baggage nhỏ, allowlist, có giới hạn kích thước và policy truyền qua trust boundaries.

### 17.4. Metrics không phải nơi để giữ correlation IDs

Metric labels cần tập giá trị hữu hạn: upstream alias, route template, method, status class, error category. Không dùng request ID, user ID, email, raw URL hoặc token hash làm label. Nếu cần điều tra một operation, tìm bằng log/trace ID có quyền truy cập thay vì tạo một time series mỗi request.

## 18. MDC chỉ mang correlation metadata đã validate

MDC hữu ích để gắn correlation ID vào log events, nhưng không phải nơi lưu secrets:

```java
import org.slf4j.MDC;

public void handle(String trustedCorrelationId) {
    try {
        MDC.put("correlation_id",
                SafeLogValues.correlationId(trustedCorrelationId));
        callInventory();
    } finally {
        MDC.remove("correlation_id");
    }
}
```

Không đưa vào MDC:

- Access token, refresh token, password, API key hoặc proxy credential.
- Cookie/session ID/CSRF token.
- Full request body, raw URL/query hoặc signed URL.
- Private key, client secret, HMAC key hoặc credential provider response.
- SecurityContext nguyên khối hoặc object chứa quyền truy cập.

**MDC thường gắn với thread.** Với executor/callback/Reactor, phải dùng context propagation đúng lifecycle; việc đưa secret vào MDC sẽ khiến rủi ro rò rỉ lan qua thread pool, callback, async appender và tracing bridge.

### 18.1. Correlation ID từ caller vẫn là untrusted input

Một caller có thể gửi `X-Correlation-Id` chứa newline, chuỗi cực dài hoặc dữ liệu cá nhân. Có thể:

- Sinh ID nội bộ nếu header thiếu hoặc không hợp lệ.
- Giới hạn charset và độ dài theo contract.
- Không cho ID điều khiển cấu trúc JSON/log line.
- Không dùng correlation ID làm authorization decision hoặc metric label.
- Nếu giữ inbound ID để trace xuyên hệ thống, giữ riêng **validated value** và có policy trust boundary.

## 19. Log levels và cấu hình môi trường

Log level không phải security boundary. Một request có thể bị log bởi interceptor ở DEBUG, framework ở TRACE, proxy ở access log hoặc APM auto instrumentation độc lập.

| Môi trường | Cấu hình gợi ý |
| --- | --- |
| Unit tests | Capture logs; dùng secret canaries và assert không rò |
| Local development | Metadata-only; wire logs chỉ với dữ liệu giả |
| CI | Tắt body/header wire logs; giữ artifacts theo retention ngắn |
| Staging | Gần production; bật diagnostics tạm thời có approval và redaction |
| Production | Safe structured events; không wire/body/header dumps mặc định |
| Incident response | Bật diagnostics giới hạn theo service/route/time, audit người thao tác, có expiry tự động |

### 19.1. Spring Boot logging properties

Ví dụ:

```yaml
logging:
  level:
    root: INFO
    org.springframework.web.client: WARN
    org.springframework.web.reactive.function.client: WARN
    reactor.netty.http.client: WARN
```

Các logger names chỉ minh họa. Framework/transport versions có thể dùng category khác; cần kiểm tra đúng stack. **Không xem việc đặt WARN là bằng chứng không còn secret logs**: application logger, gateway, sidecar, agent và custom appenders vẫn có thể phát event.

### 19.2. Wire logging chỉ bật theo quy trình có thời hạn

Nếu phải bật:

1. Xác định chính xác logger/category nào sẽ ghi headers/body.
2. Ưu tiên môi trường tái hiện với dữ liệu giả.
3. Nếu production là bắt buộc, có incident owner, scope service/instance/route và thời gian kết thúc.
4. Xác minh output thực tế trước khi export tới hệ thống log dùng chung.
5. Hạn chế quyền đọc, không copy sang ticket/chat và xóa/expire theo incident policy.
6. Tắt lại và xác minh cấu hình sau khi hoàn tất.

Không chỉ thay log level trên một pod rồi quên một replica khác hoặc agent sidecar vẫn đang wire-log.

## 20. Log collector và storage: bảo vệ sau khi event rời ứng dụng

Redaction tại application là lớp quan trọng, nhưng cần bảo vệ toàn pipeline:

| Lớp | Kiểm soát cần có |
| --- | --- |
| stdout/stderr/container runtime | Không dump env/secrets; giới hạn quyền đọc node/container logs |
| Agent/collector | TLS tới backend; hạn chế local spool; không enrich thêm secret |
| Transport | Auth riêng cho collector; không log collector credential |
| Storage | Encryption at rest, RBAC, tenant isolation, audit search/export |
| Search/dashboard | Mask fields, least privilege, không hiển thị raw secret |
| Export/ticket | Approval, redaction, retention ngắn, audit nếu phù hợp |
| Backup/archive | Retention/expiry và access controls tương đương dữ liệu nhạy cảm |
| Deletion | Quy trình xóa có xét replica, index, archive và backup policy |

**Không thể “thu hồi” một token đã lộ bằng cách xóa duy nhất dòng log trong dashboard** nếu dữ liệu còn trong collector queue, replicas, snapshots hoặc exports. Khi secret đã vào log, phải xem xét như một incident credential.

### 20.1. Quyền truy cập logs nên theo least privilege

Developer cần xem status/duration có thể không cần xem raw request metadata. Support có thể cần correlation ID nhưng không cần email/tenant ID. Security team có thể cần audit trail. Thiết kế dashboards/roles theo **nhiệm vụ**, không cấp quyền tìm kiếm mọi field cho mọi người.

### 20.2. Retention phụ thuộc loại dữ liệu và mục đích

Không có một con số retention chung cho mọi log. Xác định theo legal/compliance policy, mục đích điều tra, SLO và loại dữ liệu; loại bỏ fields nhạy cảm **ngay từ lúc tạo** tốt hơn lưu chúng rồi trông chờ hết TTL.

## 21. Automated tests: secret-canary phải không xuất hiện ở mọi sink

Một test tốt tạo marker giả duy nhất:

```text
CANARY_BEARER_7F3A
CANARY_PROXY_PASSWORD_9C21
CANARY_API_KEY_2D44
CANARY_SESSION_COOKIE_5A18
CANARY_CUSTOM_SECRET_8B71
CANARY_PRIVATE_DATA_6E10
```

Marker phải xuất hiện trong **input giả** ở nhiều vị trí:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- Custom auth headers và API key headers.
- URL userinfo, query parameter và path segment.
- JSON nested object/array, XML, multipart metadata.
- Exception message/response body do fake server trả.
- Trace baggage/span attributes và MDC.

Sau khi thực hiện request và mọi nhánh lỗi, assert marker **không xuất hiện** trong application logs, wire logs, tracing export, test artifacts và error response. Test phải kiểm cả formatted message lẫn throwable/structured fields.

### 21.1. JUnit + Logback ListAppender

Ví dụ kiểm tra một logger nhận event an toàn:

```java
import static org.junit.jupiter.api.Assertions.*;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class SafeOutboundLoggingTest {
    @Test
    void eventDoesNotContainSecretCanary() {
        Logger logger = (Logger) LoggerFactory.getLogger(
                OutboundLogger.class);
        ListAppender<ILoggingEvent> appender =
                new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            OutboundLogger outboundLogger = new OutboundLogger();
            outboundLogger.completed(new OutboundHttpEvent(
                    "inventory", "GET", "/v1/stocks/{sku}",
                    401, 34, 1, "AUTH_REJECTED",
                    "INVALID_TOKEN", "req-test-42"));

            assertEquals(1, appender.list.size());
            String message =
                    appender.list.get(0).getFormattedMessage();
            assertFalse(message.contains("CANARY_BEARER_7F3A"));
            assertFalse(message.contains("Authorization"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

Test này chứng minh safe DTO/logger không đưa marker vào message; nó **chưa** chứng minh mọi HTTP client/framework logger đều an toàn. Production test suite phải chạy request thật qua client/filter/wire logger đang được cấu hình và capture mọi appender liên quan.

### 21.2. Kiểm tra formatted message chưa đủ

Một logging event có thể có:

- Argument array hoặc structured key/value pairs.
- Throwable proxy/stack trace.
- MDC properties.
- Markers, custom fields hoặc serialized JSON.

Assert toàn bộ fields và throwable representation. Với JSON encoder, kiểm output bytes thực tế; với async appenders, đợi flush theo API test harness, không dùng sleep tùy tiện.

### 21.3. Kiểm tra redaction headers không phụ thuộc hoa/thường

Test các biến thể:

```text
Authorization
authorization
AUTHORIZATION
Proxy-Authorization
proxy-authorization
X-Api-Key
x-api-key
X-Custom-Session
```

Những secret headers được định nghĩa trong policy phải bị loại/che bất kể capitalization. `X-Custom-Session` phải được thêm vào allowlist/secret registry theo contract; test này nhắc rằng blacklist không thể tự biết mọi custom field.

## 22. Integration test HTTP: kiểm tra cả request và response logging

Dùng MockWebServer/WireMock hoặc HTTP server test thật:

1. Gửi request với canary trong Authorization, Cookie, API key và query.
2. Server trả 200 với canary trong response header/body.
3. Server trả 401/403/429/500 với error body chứa canary.
4. Server reset connection để kích hoạt exception có URI.
5. Caller cancel/timeout khi response body đang streaming.
6. Kiểm tra các retry attempts và redirect.
7. Capture logs/trace export và xác nhận **không có marker**.

### 22.1. Body streaming phải được test riêng

Test body lớn và stream một lần:

- Request body vẫn được gửi nguyên vẹn sau khi bật safe logger.
- Response body downstream vẫn đọc đủ bytes.
- Cancellation/timeout release DataBuffers/response/connection.
- Logging memory không tăng theo toàn bộ payload.
- Secret canary trong chunk giữa/cuối không xuất hiện.

Không dùng body nhỏ trong mọi test rồi kết luận streaming production an toàn.

### 22.2. Kiểm tra cả những logger không do ứng dụng viết

Chạy integration test với các logger category đang bật trong deployment, agent instrumentation và HTTP transport. Secret có thể bị ghi bởi framework dù custom interceptor đã redact. Nếu không thể capture sink bên ngoài trong CI, kiểm cấu hình deployment/agent và chạy security smoke test trong môi trường staging cô lập.

## 23. CI và code review: ngăn logging nguy hiểm quay trở lại

Một redaction fix có thể bị phá vỡ ở lần sau khi developer thêm:

```java
log.debug("request={}", request);
log.debug("headers={}", headers);
log.debug("body={}", objectMapper.writeValueAsString(dto));
log.error("upstream failed: {}", exception.getMessage());
```

Hãy dùng nhiều lớp kiểm soát:

- **Static search/lint:** tìm các pattern log request/response/header/body, token/password/secret fields.
- **Secret scanning:** quét source, test fixtures, generated artifacts và accidental credential commits.
- **Code review checklist:** mọi logging mới phải nêu field nào được ghi, vì sao cần và policy owner.
- **Unit tests:** safe DTO/projection, redaction casing, log injection.
- **Integration tests:** capture appender, HTTP server, trace exporter và error response.
- **Configuration checks:** wire logging/body capture không bật ở production ngoài quy trình được duyệt.
- **Runtime detection:** secret-canary hoặc DLP scanning trong test/staging, không gửi raw secret ra dịch vụ scanner không được phép.

### 23.1. Static search không thay security test

Tìm chuỗi `Authorization` trong source có thể phát hiện log nguy hiểm, nhưng không phát hiện:

- DTO serializer tự động ghi nested secret.
- Framework/agent wire logging.
- Exception message từ thư viện bên thứ ba.
- Custom header tên lạ.
- URL/query được log qua tracing attributes.
- Log collector enrichment hoặc proxy access logs.

Kết hợp static analysis với **canary test chạy qua đường thực tế**.

### 23.2. Quy tắc review cho mỗi log statement

Reviewer có thể hỏi:

1. Event này phục vụ câu hỏi vận hành nào?
2. Có thể dùng route template/status/error category thay raw data không?
3. Field có thể chứa credential/PII ở một request khác không?
4. Dữ liệu do caller/upstream kiểm soát có được validate/giới hạn không?
5. Có log ở layer khác cùng event không?
6. Event có xuất sang vendor/backend nào và ai có thể đọc?
7. Test nào chứng minh marker không xuất hiện?

## 24. Secret đã lọt vào log: xử lý như credential incident

Nếu phát hiện access token, refresh token, API key, password hoặc session cookie trong logs, **xóa dòng log thôi chưa đủ**. Quy trình tùy loại credential và policy tổ chức, nhưng thường gồm:

1. **Containment:** tắt logger/feature gây lộ, hạn chế search/export và giữ incident evidence cần thiết theo policy.
2. **Identify scope:** xác định secret nào, thời điểm, service/replica, collector, index, archive và các exports đã nhận dữ liệu.
3. **Revoke/rotate:** vô hiệu hóa hoặc rotate credential theo loại; không chờ token tự hết hạn nếu nguy cơ còn cao.
4. **Invalidate sessions:** nếu cookie/session/refresh token bị lộ, thu hồi session hoặc refresh grant phù hợp.
5. **Assess access:** kiểm tra ai đã search/export/download, có dấu hiệu replay hoặc sử dụng bất thường không.
6. **Remediate storage:** xử lý log copies, replicas, backup/archive theo retention/deletion policy và quy trình legal hold.
7. **Fix source:** triển khai allowlist/redaction tại điểm phát sinh, cập nhật tests và config.
8. **Verify:** chạy canary test, kiểm sink sau rollout và xác nhận không còn phát sinh secret.
9. **Document:** ghi phạm vi, tác động, quyết định rotate/revoke và follow-up actions.

### 24.1. Không đưa secret đã lộ vào ticket để chứng minh

Trong incident report, ghi loại credential, owner, thời gian, secret reference/version hoặc fingerprint được phê duyệt — **không copy token/password nguyên dạng**. Nếu cần evidence, lưu trong hệ thống incident evidence có kiểm soát, không dán vào chat/email/ticket thường.

### 24.2. Xóa logs có thể bị ràng buộc retention/legal hold

Không tự ý xóa toàn bộ log hoặc backup nếu có nghĩa vụ lưu giữ điều tra/pháp lý. Phối hợp security/privacy/legal owner để vừa containment, rotation vừa xử lý bản sao theo policy. Điều quan trọng là **credential phải được revoke/rotate**, ngay cả khi bản log không thể xóa tức thì.

## 25. Token rotation và secret lifecycle

Credential trong outbound HTTP thường có lifecycle khác nhau:

| Secret | Biện pháp khi lộ | Lưu ý |
| --- | --- | --- |
| Short-lived access token | Revoke nếu hỗ trợ; lấy token mới | Không chỉ dựa vào expiry |
| Refresh token | Revoke grant/session và cấp lại | Có thể cho phép lấy access token dài hơn |
| API key | Rotate/revoke key tại provider | Rollout consumer có kiểm soát |
| Basic username/password | Rotate password/service credential | Kiểm tra proxy/origin scope |
| Session cookie | Invalidate session | Xác định user/device/session |
| Client secret | Rotate OAuth client secret | Kiểm tra tất cả replicas/consumers |
| Private key | Revoke/rotate certificate/key pair, kiểm tra trust | Có thể cần cập nhật JWKS/trust |
| HMAC signing key | Rotate theo key version và verify overlap policy | Đánh giá signed requests đã phát |

**Không ghi secret value mới/cũ vào log rotation event.** Có thể ghi secret reference, key version, principal alias, thời gian và kết quả rollout nếu những metadata đó đã được duyệt.

### 25.1. Secret manager và log redaction có trách nhiệm khác nhau

Secret manager giúp cấp phát/lưu trữ/rotate credentials; redaction giúp ngăn credentials lọt vào telemetry. Việc dùng Vault/KMS/secret volume **không bảo vệ** nếu code sau đó log giá trị vừa đọc. Tương tự, redaction tốt không bù cho việc hardcode secret trong source.

### 25.2. Không giữ token trong exception hoặc DTO debug

Tránh đặt raw token trong:

- Constructor message của exception.
- `toString()` của DTO/client configuration.
- Lombok-generated `@Data`/`@ToString` trên class chứa credential.
- Record/bean debug dump hoặc JSON serialization.
- MDC, Reactor Context, baggage hay metric labels.

Nếu cần lưu credential trong object runtime, loại field khỏi `toString`, serializer và debugger/logging projections; quản lý lifecycle/visibility rõ ràng.

## 26. Structured logging và log injection

Structured logging giảm lỗi parsing, nhưng không tự loại bỏ dữ liệu nhạy cảm. JSON event có field `authorization` vẫn là secret leak. Ngược lại, plain text có thể bị log injection nếu user-controlled strings chứa newline, tab hoặc escape sequences.

Nguyên tắc:

- Dùng logger placeholders/structured arguments, không nối chuỗi raw input.
- Normalize/validate values do caller/upstream điều khiển.
- Giới hạn độ dài và loại bỏ control characters cho fields được phép.
- Không serialize arbitrary objects.
- Không log raw exception message/body/URI.
- Giữ schema log có version và field allowlist.
- Kiểm tra encoder escaping và output thực tế, không chỉ object trước serialization.

### 26.1. Structured JSON mẫu

```json
{
  "event": "outbound_http",
  "service": "order-api",
  "upstream": "inventory",
  "method": "GET",
  "route": "/v1/stocks/{sku}",
  "status": 200,
  "duration_ms": 84,
  "attempt": 1,
  "outcome": "SUCCESS",
  "correlation_id": "req-test-42"
}
```

Không có raw URI, query, header, body, token hoặc customer identifiers. Nếu event cần tenant attribution, dùng pseudonym đã được duyệt và kiểm tra cardinality/privacy policy.

## 27. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Chỉ DEBUG mới có thể lộ secret.” | Exception, access logs, traces, metrics, audit events và proxy logs đều có thể lộ. |
| “Chỉ cần redact Authorization.” | Cookie, API key, proxy auth, custom headers, URL/body/errors cũng có secret. |
| “Blacklist bao phủ mọi token.” | Custom field mới có thể bị bỏ sót; ưu tiên allowlist logging. |
| “Mask vài ký tự đầu/cuối là an toàn.” | Prefix/suffix có thể vẫn nhạy cảm hoặc hỗ trợ correlate/replay. |
| “Hash SHA-256 email là ẩn danh.” | Không khóa có thể bị dictionary attack; keyed HMAC vẫn là pseudonymous data. |
| “MDC là nơi tiện để lưu token.” | MDC có thể lan qua logs/callback/thread; chỉ dùng metadata không nhạy cảm. |
| “Log raw URL không sao vì chỉ là GET.” | Query/path có thể chứa token, email, signed URL hoặc identifier. |
| “Request body nhỏ thì log được.” | Payload nhỏ vẫn có password/payment/PII; streaming có thêm lifecycle risks. |
| “Redact header thì body logging an toàn.” | Header redaction không parse nested JSON/XML/multipart. |
| “Exception message luôn an toàn.” | Message có thể chứa URL, headers, body và upstream diagnostics. |
| “Structured JSON tự động bảo mật.” | JSON vẫn có thể chứa raw secrets; schema phải allowlist. |
| “Logger filter che field trên dashboard là đủ.” | Secret có thể đã được lưu/export trước khi dashboard che. |
| “Wire logging có thể bật production mãi.” | Chỉ bật theo incident scope, approval, time limit và kiểm thử. |
| “OpenTelemetry không ghi headers.” | Capture phụ thuộc agent/SDK/config; URL/baggage/exception attributes vẫn nhạy cảm. |
| “Correlation ID là metric label tốt.” | Cardinality cao; giữ trong logs/traces, không làm label mỗi request. |
| “Secret manager nghĩa token không thể vào log.” | Code vẫn có thể log giá trị sau khi đọc từ secret manager. |
| “Xóa dòng log là xong khi token lộ.” | Phải revoke/rotate và xem xét collector, archive, exports, access history. |
| “Test logger class là đủ.” | Cần kiểm framework/transport logs, tracing exporter và mọi sink thực tế. |
| “Redaction regex xử lý mọi JSON.” | Encoding/nesting/schema thay đổi dễ bypass; dùng typed projection. |
| “Không thấy canary trong formatted message là không rò.” | Có thể còn trong throwable, MDC, structured fields hoặc serialized output. |

## 28. Checklist production

1. **Data classification:** Có policy phân loại token, PII, payment data, identifiers và diagnostics?
2. **Allowlist:** Log event chỉ chứa fields đã duyệt, không serialize request/response object?
3. **Headers:** Authorization, Proxy-Authorization, Cookie, Set-Cookie, API key và custom secret headers được loại/che?
4. **URI:** Không ghi raw query/userinfo/path segment nhạy cảm; route template được dùng?
5. **Body:** Không log raw request/response; diagnostic projection có schema, byte limit, sampling và approval?
6. **Exceptions:** Message/cause/body được sanitize; không trả upstream raw error cho caller?
7. **Structured fields:** User input được validate/escape; không có log injection?
8. **MDC/context:** Chỉ chứa correlation metadata; không chứa token/PII và được cleanup đúng lifecycle?
9. **HTTP stack:** JDK/RestClient/WebClient/Apache/OkHttp logging levels được kiểm soát theo môi trường?
10. **Tracing:** Header capture, URL attributes, baggage và exception events được allowlist/sanitize?
11. **Metrics:** Không có token, request ID, email, raw URI hoặc tenant ID động làm labels?
12. **Collector/storage:** TLS, RBAC, encryption, audit, retention, export và deletion policy đã rõ?
13. **Wire logging:** Tắt mặc định; nếu bật có owner, scope, expiry và evidence redaction?
14. **Secrets:** Không có credential trong URL, DTO toString, exception, logs hoặc config dumps?
15. **Tests:** Secret-canary chạy qua success/error/timeout/cancel/retry/redirect/streaming?
16. **Sinks:** Capture application logs, wire logs, trace exporter, JSON encoder và error response?
17. **Incident response:** Có quy trình revoke/rotate, containment, access review và xử lý copies?
18. **Review:** Mọi logging mới có mục đích, field list, owner và test?

## 29. Bài tập thực hành

**Bối cảnh:** Order API gọi Inventory bằng Bearer token, Payment bằng API key và một forward proxy có Basic credentials. Một request POST thanh toán gặp timeout; đội vận hành bật wire logging và phát hiện marker canary xuất hiện trong trace export, exception message và log collector. Hệ thống có 8 replicas, mỗi replica gửi logs qua async appender và OpenTelemetry exporter.

**Yêu cầu:**

1. Liệt kê các vị trí trong request/response có thể chứa secret.
2. Thiết kế một `OutboundHttpEvent` không chứa raw request/response.
3. Chọn fields nào được ghi cho POST Payment và fields nào phải loại.
4. Viết một header allowlist và denylist bổ sung, xử lý không phân biệt hoa/thường.
5. Chỉ ra vì sao query string và exception message có thể làm lộ credential dù headers đã redact.
6. Nêu cách kiểm soát OpenTelemetry URL attributes, header capture và baggage.
7. Thiết kế secret-canary integration test cho success, 401, 500, timeout, redirect và streaming body.
8. Giải thích vì sao test `ListAppender` đơn lẻ chưa đủ.
9. Khi token/API key đã lọt vào collector và archive, cần làm gì?
10. Đề xuất policy bật wire logging tạm thời mà không làm lộ credential vào SIEM chung.

**Gợi ý đáp án:**

- Dùng allowlist metadata: upstream alias, method, route template, status, duration, attempt, outcome, error category và correlation ID đã validate.
- Loại Authorization, Proxy-Authorization, Cookie, API key, Basic proxy credential, raw URI/query, body, raw exception message và token trong trace attributes/baggage.
- Không log body POST Payment; dùng outcome projection không chứa payment token/card/customer identifiers.
- Capture HTTP logs bằng fake servers và canary marker; kiểm formatted messages, throwable, MDC, structured JSON, tracing exporter và collector output.
- Nếu secret đã lộ, containment, revoke/rotate, access review, xử lý copies theo retention/legal policy, fix source và verify sau rollout.
- Wire logging chỉ bật trong scope/time giới hạn, dữ liệu giả nếu có thể, access giới hạn và redaction được kiểm chứng trước export.

## 30. Tổng kết

**Che token, mật khẩu và dữ liệu nhạy cảm trong log phải bắt đầu từ thiết kế event, không phải chờ đến lúc dashboard hiển thị dữ liệu.**

- **Allowlist logging** chỉ ghi metadata có mục đích: upstream, method, route template, status, duration, outcome và correlation ID đã validate.
- **Không log mặc định** Authorization, Proxy-Authorization, Cookie, API key, password, raw URL/query, request/response body hoặc exception message chưa sanitize.
- **Redaction là defense in depth**; blacklist không thể biết mọi custom header/field. Không dùng masking/hash đơn giản để tạo cảm giác an toàn.
- **Mỗi HTTP stack có nguồn logging riêng:** RestClient interceptor, WebClient filter, JDK diagnostics, Apache wire logs, OkHttp HttpLoggingInterceptor và tracing instrumentation đều phải được kiểm soát.
- **MDC/tracing/metrics cũng là output:** không đưa secrets vào context/baggage; tránh raw URL và cardinality cao.
- **Kiểm thử bằng secret-canary** trên success, error, retry, timeout, cancel, redirect và streaming; capture mọi sink chứ không chỉ một logger.
- **Log storage có quyền truy cập, retention và backup riêng.** Khi secret đã lộ, phải revoke/rotate và điều tra toàn bộ copies/exports, không chỉ xóa một dòng log.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, một HTTP client tin cậy phải vừa xử lý đúng request/response vừa bảo vệ dữ liệu trên toàn đường telemetry. Log đủ để chẩn đoán, nhưng chỉ ghi điều thực sự cần và đã được phê duyệt.

