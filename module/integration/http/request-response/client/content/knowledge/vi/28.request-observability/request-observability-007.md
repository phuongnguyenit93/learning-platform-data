# Log method, host, status, thời lượng và lỗi đã được che dữ liệu

## 1. Vì sao HTTP client cần log đủ để chẩn đoán nhưng không làm lộ dữ liệu?

Bài thuộc chương **Quan sát lời gọi** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung vào thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: URI, header, method, response, xác thực, timeout, retry, connection pooling, xử lý lỗi và kiểm thử mạng bất thường.

Giả sử Order Service gọi Inventory API để giữ hàng trước khi tạo đơn. Khi đối tác chậm, kỹ sư cần biết:

- Request sử dụng **method** gì: GET, POST, PUT, PATCH hay DELETE?
- Đã gọi **host hoặc upstream service** nào?
- Có nhận được **HTTP status** nào: 200, 404, 429, 503... hay chưa hề nhận được response?
- **Thời lượng** đã tiêu tốn ở tầng nào, bao nhiêu mili giây?
- Nếu thất bại, lỗi thuộc **nhóm** DNS, TLS, connect timeout, read timeout, reset, pool timeout, decoding hay business validation?
- Request thuộc operation/trace nào, có bị **retry** không, đang ở attempt thứ mấy?

Nhưng log thô một HTTP request/response có thể chứa:

```http
POST /v1/customers/cus-817/orders?access_token=secret&email=an@example.com HTTP/1.1
Host: partner.example.net
Authorization: Bearer eyJ...
Cookie: session=...
X-Api-Key: secret
Content-Type: application/json

{"customerId":"cus-817","phone":"+8490...","cardNumber":"..."}
```

**Nếu ghi nguyên văn request/response, hệ thống quan sát có thể trở thành nơi rò token, cookie, PII, dữ liệu thanh toán hoặc ID nhạy cảm.** Một log đủ để chẩn đoán không cần chứa các giá trị đó.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế log **có cấu trúc** gồm `method`, `host/service`, `status`, `duration_ms`, `error_category` và correlation identifiers an toàn.
2. Phân biệt **HTTP status lỗi** với **transport error chưa nhận status**, không ghi status giả `0` hoặc `500` cho network timeout.
3. Xác định phạm vi đo thời gian: chờ pool, kết nối, nhận headers, đọc body, decode, toàn bộ operation và các retry attempts.
4. Ghi method/host một cách có kiểm soát, không vô tình log URL/query, userinfo hoặc dữ liệu tenant.
5. Dùng **allowlist dữ liệu được ghi** và **redaction ở nguồn**, không dựa duy nhất vào regex che chuỗi sau khi log.
6. Tích hợp logging/observation an toàn cho JDK `HttpClient`, Spring `RestClient` và `WebClient`.
7. Phân biệt log theo từng attempt với log của toàn operation, kết hợp tracing/metrics mà không nhân đôi hoặc tạo high-cardinality labels.
8. Kiểm thử bằng payload/token giả để chứng minh không lộ secret trên cả success, 4xx/5xx, exception, retry và cancellation.

**Phạm vi:** Java 17+, SLF4J 2.x và Spring Framework 6.x/Spring Boot 3.x làm ví dụ. Cần kiểm tra version, request factory/connector, interceptor và observability instrumentation thực tế. Đây là bài về **outbound HTTP client**; inbound access log ở reverse proxy hoặc API gateway có thêm chính sách riêng.

## 2. Log một outbound call: những trường nào là cần thiết?

Ví dụ sự kiện mong muốn ở dạng JSON đã chuẩn hóa:

```json
{
  "event": "outbound_http_attempt",
  "service": "order-service",
  "peer_service": "inventory-api",
  "peer_host": "inventory.partner.example",
  "method": "POST",
  "route": "/v1/reservations",
  "http_status": 503,
  "duration_ms": 783,
  "outcome": "http_error",
  "error_category": "http_5xx",
  "attempt": 2,
  "trace_id": "4b8f1c0e8c7a46efb1d23316a39a58cb",
  "span_id": "5eb1a47d3b825c61"
}
```

Đây là dữ liệu minh họa, không phải log thu được từ môi trường thật. Một sự kiện tốt là **máy có thể truy vấn được, ít cardinality ở metrics và không chứa thông tin nhạy cảm**.

| Trường | Ý nghĩa | Quy tắc an toàn |
|---|---|---|
| `event` | Loại sự kiện, ví dụ `outbound_http_attempt` | Giá trị cố định từ danh sách |
| `service` | Dịch vụ phát request | Tên cấu hình nội bộ, không lấy từ user input |
| `peer_service` | Tên integration/đối tác logic | Dùng alias có kiểm soát, chẳng hạn `inventory-api` |
| `peer_host` | Host đích | Chỉ lấy từ host allowlist/registry tin cậy hoặc thay bằng alias |
| `method` | HTTP method | Giới hạn vào tên method hợp lệ, không lấy chuỗi tùy ý từ payload |
| `route` | Route template ổn định | Dùng `/orders/{id}`, không ghi raw path chứa ID |
| `http_status` | Mã HTTP thật nếu đã nhận | Dùng null/`not_received` khi không có response |
| `duration_ms` | Thời lượng của phạm vi đo | Phải nói rõ headers-only hay full operation |
| `outcome` | `success`, `http_error`, `transport_error`, `cancelled`... | Một taxonomy thống nhất |
| `error_category` | Nhóm lỗi chuẩn hóa | Không ghi exception message/body thô |
| `attempt` | Lần thử thứ mấy | Nguyên từ retry policy, không suy từ số log |
| `trace_id`, `span_id` | Liên kết traces | Tạo theo tracing specification, không chứa business IDs |
| `operation` | Tên nghiệp vụ: `reserve_inventory` | Danh sách cố định, không lấy tên tùy ý |
| `retryable` | Policy có xem là có thể retry? | Phân biệt với “đã retry thật” |
| `timeout_phase` | `pool_acquire`, `connect`, `response`, `body` | Chỉ ghi khi có bằng chứng từ transport |
| `bytes_in`, `bytes_out` | Kích thước dữ liệu | Đếm bytes, không ghi nội dung |

### 2.1. Method và host phải tách khỏi URL thô

Log sau **không tốt**:

```text
Calling https://api.partner.example/customers/cus-817?email=an@example.com&token=secret
```

Log sau hữu ích mà ít rò rỉ hơn:

```text
method=GET peer_service=customer-api peer_host=api.partner.example
route=/customers/{id} outcome=success http_status=200 duration_ms=92
```

Nguy cơ không chỉ nằm ở query string. URL còn có thể chứa **user info**, password trong authority, opaque identifiers ở path, signed URL và access token ở fragment hoặc path segment. Nếu URI được tạo từ input của caller, host có thể mang dữ liệu không tin cậy hoặc là hostname nội bộ không nên phát ra telemetry.

**Cách ưu tiên:** tên `peer_service` và `route` đến từ cấu hình/URI template mà ứng dụng kiểm soát. Nếu cần `peer_host` thực tế, chỉ ghi host đã canonicalize và kiểm tra allowlist, không ghi nguyên `URI.toString()`.

### 2.2. Host nào đang được log?

Trong ứng dụng có DNS, proxy, service discovery và load balancing, “host” có thể có nhiều nghĩa:

- **Logical service ID:** `inventory-service` trong service discovery.
- **URI authority host:** `inventory.partner.example` trong request URL.
- **Resolved IP/endpoint:** địa chỉ IP cụ thể sau DNS/LB.
- **Proxy host:** egress proxy, service mesh gateway.
- **TLS SNI/certificate name:** danh tính peer dùng cho HTTPS.

Đừng đặt nhãn `peer_host` cho một `proxy_address` hay `resolved_ip` mà không ghi rõ. Khi log host, hiểu giá trị được lấy **trước hay sau** redirect/load balancing. Trong nhiều hệ thống, service alias + host allowlist đủ để tìm lỗi; IP cụ thể nên nằm trong network/trace telemetry có kiểm soát, không cần nằm trong mọi application log.

### 2.3. Sử dụng null có ý nghĩa thay vì mã giả

Hai tình huống:

```json
{"event":"outbound_http_attempt","http_status":503,"outcome":"http_error"}
```

```json
{"event":"outbound_http_attempt","http_status":null,"outcome":"transport_error","error_category":"connect_timeout"}
```

Tình huống đầu: server/proxy trả HTTP 503 và client **đã nhận status**. Tình huống sau: client **chưa nhận được HTTP response hợp lệ**. Không tự gán 500, 408 hoặc 504 cho lỗi socket. Gateway có thể biến network failure thành status 502/503/504 ở một hop khác, nhưng đó là HTTP status của **hop trả response**, không phải status trực tiếp từ Partner.

## 3. Mục đích của log khác metrics và traces

Ba loại telemetry bổ trợ nhau:

| Tín hiệu | Nên dùng để | Ví dụ |
|---|---|---|
| **Logs** | Điều tra một sự kiện/request cụ thể, lý do và ngữ cảnh | `trace_id`, `error_category`, `attempt` |
| **Metrics** | Đo xu hướng, SLO, cảnh báo trên tổng số requests | p95 duration, error rate, retries, pool pending |
| **Traces** | Theo luồng xử lý qua nhiều services/operations | Incoming checkout span → outbound inventory span |

Nếu mọi request tạo log `INFO` với full stacktrace và raw body, log volume có thể tăng lớn khi đối tác gặp sự cố. Nếu chỉ có metric tổng hợp, kỹ sư lại khó tìm request bị ảnh hưởng. Dùng **low-cardinality metrics + structured logs + distributed traces** với thiết kế sampling và retention phù hợp.

Ví dụ thiết kế:

- Metrics đếm `http_client_requests_total` theo service alias, method, route template, status class, outcome.
- Histogram đo `http_client_duration_seconds`; cấu hình bucket theo SLO.
- Trace span gắn status/error tags không nhạy cảm và có correlation.
- Logs ghi event cần thiết, sampling success, nhưng ưu tiên giữ lỗi/slow request theo policy.

**Không đưa raw URL, customer ID, email, order ID, trace ID hoặc exception message vào metric labels.** Mỗi giá trị riêng biệt tạo time series mới, gây high cardinality và tăng chi phí vận hành.

## 4. Chọn phạm vi đo duration: headers không phải luôn là body complete

Một “HTTP call duration” có thể kết thúc tại nhiều mốc:

```mermaid
flowchart LR
    A[Start operation] --> B[Pool acquire]
    B --> C[DNS / connect / TLS]
    C --> D[Send request]
    D --> E[Receive headers]
    E --> F[Read response body]
    F --> G[Decode + validate]
    G --> H[Business handling]
    H --> I[Operation complete]
```

Định nghĩa rõ các đồng hồ:

| Metric/log field | Bắt đầu | Kết thúc |
|---|---|---|
| `pool_acquire_ms` | Bắt đầu chờ connection | Được cấp connection hoặc timeout |
| `connect_ms` | Bắt đầu thiết lập connection | Kết nối/TLS hoàn tất theo instrumentation |
| `time_to_headers_ms` | Bắt đầu HTTP attempt | Nhận response headers/status |
| `body_read_ms` | Bắt đầu tiêu thụ response body | Body complete/error/cancel |
| `http_exchange_ms` | HTTP attempt bắt đầu | Theo contract instrumentation: headers hoặc full body |
| `decode_ms` | Parse/decode bắt đầu | DTO/object hợp lệ hoặc lỗi |
| `operation_duration_ms` | Bắt đầu nghiệp vụ tích hợp | Kết quả cuối hoặc thất bại |
| `retry_delay_ms` | Bắt đầu backoff | Attempt tiếp theo bắt đầu |

### 4.1. Dùng đồng hồ đơn điệu cho elapsed time

Không tính elapsed bằng việc lấy hai `Instant.now()` rồi trừ nếu cần tính chính xác thời gian thực thi. Đồng hồ wall clock có thể được chỉnh bởi NTP hoặc người vận hành. Dùng `System.nanoTime()`:

```java
long started = System.nanoTime();
try {
    // Gửi HTTP request, xử lý response.
} finally {
    long elapsedNanos = System.nanoTime() - started;
    long elapsedMs =
            java.util.concurrent.TimeUnit.NANOSECONDS
                    .toMillis(elapsedNanos);
}
```

`nanoTime()` phù hợp tính **duration trong cùng process**, không phải timestamp để lưu và trừ giữa hai hosts. Nếu cần thời điểm xảy ra, log framework thường tự gắn wall-clock timestamp riêng; không nhầm timestamp với elapsed duration.

Mili giây dưới 1 ms có thể bị làm tròn thành 0. Nếu cần đo tail latency ngắn, giữ số đo `duration_ns` hoặc `duration_seconds` dạng phù hợp rồi format khi hiển thị; không tự tạo độ chính xác giả.

### 4.2. Streaming thay đổi thời điểm “hoàn tất”

Với JDK `BodyHandlers.ofInputStream()`, `send()` có thể trả về sau khi nhận headers/body stream, trước khi caller đọc hết. Nếu log duration quanh `send()`, bạn thường mới đo tới thời điểm lấy response/stream, **không phải thời gian tải 2 GB**.

Với Spring `RestClient` interceptor, thời gian quanh `execution.execute(...)` thường phản ánh thời điểm transport trả `ClientHttpResponse` và có thể chưa bao gồm việc tiêu thụ body ở lớp trên.

Với `WebClient`, filter quanh `next.exchange(request)` có thể chỉ bao gồm thời gian tới `ClientResponse`, **không tự bao gồm decode/streaming body**. Muốn đo full-body duration phải đặt timer ở đúng tầng tiêu thụ body và xử lý complete/error/cancel.

### 4.3. Khi retry phải có ít nhất hai góc nhìn

Một operation gọi Partner ba attempts:

```text
attempt=1: connect_timeout 350 ms
backoff:  120 ms
attempt=2: HTTP 503       480 ms
backoff:  250 ms
attempt=3: HTTP 200       420 ms
decode:    40 ms

operation_duration ≈ 1660 ms (chưa tính overhead khác)
```

Nếu chỉ log attempt thứ ba 420 ms, bạn sẽ đánh giá sai latency người dùng. Nếu chỉ log tổng 1660 ms, khó biết Partner bị timeout và retry bao nhiêu lần.

Nên phân biệt:

- **Attempt event:** method, host, status/error category và duration từng lần.
- **Logical operation event:** business operation, total elapsed, số attempts, cuối cùng success/failure, deadline/cancellation.
- **Trace spans:** parent operation span và các child client attempts khi tracing design cho phép.

Không ghi 4–5 log trùng ý nghĩa với cùng event name rồi vô tình đếm lỗi nhiều lần. Định nghĩa rõ đơn vị đo và đơn vị đếm.

## 5. Chính sách redaction: ghi allowlist thay vì cố che mọi thứ bằng regex

**Redaction** là loại bỏ/thay thế các thông tin không được đưa vào telemetry. Chính sách mạnh nhất cho HTTP client log thường là **không thu thập những giá trị nhạy cảm ngay từ đầu**.

### 5.1. Những dữ liệu mặc định không log

| Vị trí HTTP | Ví dụ nhạy cảm | Chính sách |
|---|---|---|
| Request headers | `Authorization`, `Proxy-Authorization`, `Cookie`, `X-Api-Key` | Không ghi giá trị |
| Response headers | `Set-Cookie`, auth challenge chi tiết, signed URLs | Không ghi giá trị thô |
| Query params | `access_token`, `code`, `sig`, `email`, `password` | Không ghi raw query string |
| Path | `/customers/{customerId}`, reset token, session ID | Log template, không log raw ID/path |
| Request body | Username, address, password, card number, business secrets | Không log raw body |
| Response body | Access/refresh tokens, PII, health records, error details | Không log raw body |
| Exception | URL, endpoint, header, body trong `getMessage()` | Chỉ log error category/sanitized metadata |
| Stack trace | Raw URI và payload trong wrapped exception | Cân nhắc giới hạn quyền, không ghi mặc định toàn bộ |
| Redirect | `Location` có token/signed URL | Không log raw redirect target |
| TLS/network | Certificate subjects/hosts nhạy cảm | Chỉ log thông tin cần thiết, theo quyền |

Ngay cả `X-Request-Id` và `traceparent` cũng phải kiểm tra format/độ dài và nguồn tin cậy nếu đến từ upstream. Không được cho caller nhét chuỗi chứa xuống dòng hay JSON độc hại vào log như một “correlation ID”.

### 5.2. Dữ liệu nên đưa vào log

- Method trong tập được biết.
- Upstream service alias và host trong allowlist.
- Route template hoặc operation name cố định.
- HTTP status code thực tế, hoặc null khi chưa có response.
- Duration, attempt index, outcome và nhóm lỗi.
- Trace/span ID do tracing instrumentation quản lý.
- Số bytes in/out, nếu được đo an toàn.
- Thông tin rate-limit **mang tính định lượng** như retry delay, không ghi nguyên header có thể chứa dữ liệu bất thường.

Cần một **log data contract** như API contract: field nào được ghi, nguồn field là gì, ai có quyền đọc, retention bao lâu và trường nào bị cấm.

### 5.3. Khi thật sự phải debug một payload

Ưu tiên:

1. Tái hiện bằng test fixtures chứa dữ liệu giả.
2. Dùng correlation ID để xem trace/metrics.
3. Tăng log level **cho event metadata** trước, không bật raw body.
4. Với sự cố nghiêm trọng cần nội dung, dùng luồng debug được phê duyệt: dữ liệu tối thiểu, được kiểm soát truy cập, có thời hạn, redaction được test và audit.
5. Không để một feature flag `logEverything=true` được bật tự do trong production.

Một quy tắc che chuỗi bằng regex như tìm `Bearer ...` không thể bảo đảm bắt hết mọi biến thể token, XML/JSON escaping, secrets trong path, Base64 hoặc custom headers. **Tránh đưa body/headers vào logger** tốt hơn cố gắng xóa sạch sau khi đã đưa vào.

## 6. Một taxonomy lỗi an toàn và hữu ích

Không log `exception.getMessage()` như một field mặc định: thông điệp ngoại lệ của HTTP client có thể chứa URL đầy đủ, hostname nhạy cảm hoặc response body.

Thiết kế một tập giá trị lỗi ổn định:

| Nhóm lỗi | Tình huống | `http_status` |
|---|---|---|
| `dns_failure` | Không phân giải được tên | null |
| `connect_timeout` | Không kết nối kịp | null |
| `connect_failure` | Connection refused/unreachable | null |
| `tls_failure` | TLS handshake/certificate validation lỗi | null |
| `pool_acquire_timeout` | Hết thời gian đợi connection | null |
| `response_timeout` | Không nhận response đúng hạn | null, trừ khi đã nhận status |
| `body_read_error` | Đọc stream lỗi sau khi nhận headers | Status đã nhận nếu có |
| `connection_reset` | Peer đóng/reset bất ngờ | Có hoặc không có status |
| `http_4xx` | Server trả 4xx | 400–499 |
| `http_5xx` | Server trả 5xx | 500–599 |
| `decode_error` | Body JSON/mapping lỗi | Status có thể là 2xx |
| `contract_violation` | Field thiếu/null/type/business mismatch | Status có thể là 2xx |
| `cancelled` | Caller/operation hủy | Status có thể có hoặc không |
| `deadline_exceeded` | Operation vượt thời gian nghiệp vụ | Status có thể có hoặc không |
| `unknown_client_error` | Lỗi chưa phân loại | Theo response đã nhận |

**Không phải mọi exception đều thuộc một phase chắc chắn.** Ví dụ `SocketTimeoutException` có thể xảy ra ở connect hoặc read tùy client/transport; chỉ gắn `connect_timeout` nếu có bằng chứng từ class/phases của transport. Nếu không chắc, dùng `io_timeout`/`network_io` thay vì khẳng định phase sai.

### 6.1. HTTP 4xx/5xx có phải “lỗi” trong log?

HTTP 404 có thể là kết quả nghiệp vụ bình thường cho lookup; 409 có thể là kết quả idempotent conflict cần xử lý; 429 và 503 thể hiện tình trạng phía server. Từ góc nhìn HTTP transport, client đã nhận response, nên log vẫn có `http_status` thực.

Không nhất thiết log mọi 4xx ở `ERROR`. Có thể phân loại:

- 2xx/3xx: thông thường `DEBUG` hoặc sampling INFO.
- 404 theo contract lookup: `INFO`/`DEBUG` với outcome `not_found`.
- 429/503: `WARN` có kiểm soát, vì có thể xảy ra nhiều.
- 5xx liên tục/bất thường: alert thông qua metrics/traces, log events có sampling/aggregation.
- Lỗi bảo mật/contract: `WARN` hoặc `ERROR` tùy mức ảnh hưởng, không kèm dữ liệu nhạy cảm.

Log level phụ thuộc SLO, business semantics và threat model, không chỉ phụ thuộc status class.

### 6.2. Không nhân bản mọi exception stack trace

Đừng ghi cùng stack trace ở HTTP interceptor, retry layer, service và global exception handler. Điều này nhân log volume và dễ kéo raw URI/PII nhiều lần.

Một chiến lược rõ ràng:

- Ở **transport attempt**: log metadata an toàn, error category, attempt và duration.
- Ở **business boundary**: log outcome cuối cùng với job/operation correlation, không repeat raw error body.
- Khi cần stack trace: ghi ở một tầng có quyền và redaction phù hợp, không log response/request payload theo mặc định.


## 7. JDK HttpClient: wrapper chỉ ghi metadata đã được chọn

JDK §HttpClient§ không tự bắt buộc sử dụng SLF4J. Ứng dụng có thể đặt một lớp wrapper quanh §send()§ để chuẩn hóa logging.

Mẫu sau:

- Không ghi URI đầy đủ, body, headers hay exception message.
- Ghi method và host sau khi host được đối chiếu với **allowlist**.
- Ghi status code thật hoặc null khi lỗi xảy ra trước response.
- Dùng §System.nanoTime()§ cho elapsed.
- Giữ nguyên exception và interruption để caller xử lý, **không nuốt lỗi**.
- Chỉ đo đến lúc §send()§ trả về; diễn giải duration phụ thuộc body handler.

§§§java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class LoggedJdkHttpClient {

    private static final Logger LOG =
            LoggerFactory.getLogger(LoggedJdkHttpClient.class);

    // Trong production, lấy từ cấu hình integration đã kiểm soát.
    private static final Set<String> APPROVED_HOSTS =
            Set.of("inventory.partner.example", "orders.partner.example");

    private final HttpClient client;
    private final String peerService;

    public LoggedJdkHttpClient(
            HttpClient client, String peerService) {
        this.client = client;
        this.peerService = peerService;
    }

    public <T> HttpResponse<T> send(
            HttpRequest request,
            HttpResponse.BodyHandler<T> bodyHandler)
            throws IOException, InterruptedException {

        long started = System.nanoTime();
        Integer httpStatus = null;
        String outcome = "unknown";
        String errorCategory = "none";

        try {
            HttpResponse<T> response =
                    client.send(request, bodyHandler);

            httpStatus = response.statusCode();
            outcome = httpStatus >= 400
                    ? "http_error" : "response_received";
            errorCategory = httpStatus >= 500
                    ? "http_5xx"
                    : httpStatus >= 400 ? "http_4xx" : "none";

            return response;
        } catch (HttpTimeoutException error) {
            outcome = "transport_error";
            errorCategory = "io_timeout";
            throw error;
        } catch (IOException error) {
            outcome = "transport_error";
            errorCategory = classifyIo(error);
            throw error;
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            outcome = "cancelled";
            errorCategory = "interrupted";
            throw error;
        } catch (RuntimeException error) {
            outcome = "client_failure";
            errorCategory = "client_runtime";
            throw error;
        } finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);

            LOG.info(
                "event=outbound_http_attempt peer_service={} "
              + "peer_host={} method={} http_status={} "
              + "duration_ms={} timing_scope={} outcome={} "
              + "error_category={}",
                peerService,
                safeHost(request.uri()),
                request.method(),
                httpStatus,
                durationMs,
                "send_return",
                outcome,
                errorCategory
            );
        }
    }

    private static String safeHost(URI uri) {
        String host = uri.getHost();
        if (host == null) {
            return "unknown";
        }
        String normalized = host.toLowerCase(Locale.ROOT);
        return APPROVED_HOSTS.contains(normalized)
                ? normalized : "unapproved";
    }

    private static String classifyIo(IOException error) {
        if (error instanceof UnknownHostException) {
            return "dns_failure";
        }
        if (error instanceof ConnectException) {
            return "connect_failure";
        }
        if (error instanceof SSLException) {
            return "tls_failure";
        }
        return "network_io";
    }
}
§§§

### 7.1. Điều gì được đảm bảo và điều gì không?

- §http_status§ là §null§ nếu không có response mà method §send()§ trả lỗi; không ghi status giả.
- §safeHost()§ không serialize query/path/credentials. Với host không nằm trong allowlist, logger ghi §unapproved§ thay vì phát tán hostname tùy ý.
- §peerService§ cũng phải là **giá trị cố định đã validate từ cấu hình**, không phải string do user gửi; ví dụ constructor cố ý không tự đặt kiểm tra để giữ trọng tâm.
- §HttpTimeoutException§ không đủ để xác định chắc chắn connect hay body phase trong mọi cấu hình; dùng §io_timeout§ trừ khi có instrumentation phase-specific.
- IOException có thể bọc nguyên nhân khác ở chuỗi causes. Ví dụ kiểm tra class trực tiếp là tối thiểu; production có thể phân loại cause chain đã lọc **theo type**, không đưa §message§ vào log.
- §InterruptedException§ phải được chuyển lại caller; khôi phục interrupt flag ở boundary khi cần, không retry vô hạn.
- §RuntimeException§ chỉ được phân loại an toàn thành §client_runtime§; muốn biết lỗi decoder/contract, đo thêm tại tầng decode.
- Đây không phải logging HTTP/2 stream frame hay phép đo network tuyệt đối; timer bao quanh API §send§ và cách body handler hoàn thành.

### 7.2. Khác biệt quan trọng giữa BodyHandler

§§§java
// Body đã được xử lý thành String khi send() trả về;
// duration trong wrapper gồm quá trình nhận body.
var stringResponse = logged.send(
        request, HttpResponse.BodyHandlers.ofString());

// send() có thể trả InputStream trước khi body được đọc hết;
// duration trong wrapper chưa phải full download duration.
var streamingResponse = logged.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (var input = streamingResponse.body()) {
    // Đọc stream có byte limit/deadline và cleanup phù hợp.
    input.transferTo(output);
}
§§§

Biến §output§ trong ví dụ phải là OutputStream thuộc quyền sở hữu caller, đóng bằng try-with-resources. §transferTo§ không áp giới hạn kích thước hay deadline tổng; trong production cần vòng copy giới hạn bytes và chính sách cancellation.

Nếu muốn đo full download, khởi tạo timer **trước** khi gọi §send§, rồi chỉ kết thúc sau khi stream copy/validation xong hoặc lỗi/hủy. Không đổi nhãn §timing_scope=send_return§ thành §full_body§ nếu code chưa thực sự đọc body trong cùng scope.

### 7.3. sendAsync và log bất đồng bộ

Với §sendAsync§, một bẫy thường gặp là chỉ đo thời gian gọi method tạo §CompletableFuture§, chứ không đo thời gian future hoàn tất:

§§§java
long started = System.nanoTime();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

return future.whenComplete((response, failure) -> {
    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started);

    Integer status = response == null
            ? null : response.statusCode();

    String errorCategory = failure == null
            ? "none" : "async_failure";

    LOG.info(
            "event=outbound_http_attempt method={} peer_service={} "
          + "http_status={} duration_ms={} error_category={}",
            request.method(),
            "inventory-api",
            status,
            elapsedMs,
            errorCategory);
});
§§§

Đây là skeleton: §CompletableFuture§, §client§ và §LOG§ là dependencies đã khai báo trong class chứa method. §failure§ có thể là §CompletionException§ bọc cause; khi cần phân loại, inspect loại exception an toàn. **Không log §failure.getMessage()§ hoặc §failure§ trực tiếp** khi chưa có chính sách redaction. Cancellation của future/HTTP exchange phải được kiểm thử theo implementation; không tự cam kết rằng gọi §cancel()§ luôn hủy ngay socket hoặc side effect phía server.

## 8. Spring RestClient: ClientHttpRequestInterceptor không phải full response-body logger

Spring §RestClient§ có thể nhận §ClientHttpRequestInterceptor§ để thêm headers và đo metadata. Interceptor phù hợp với:

- Outbound method/target.
- Status headers từ §ClientHttpResponse§.
- Thời gian đến lúc §execute(...)§ trả response (tùy transport).
- IOException/RuntimeException trước response.

**Không nên đọc request/response body để log.** Nếu interceptor đọc stream mà không bọc/replay đúng, tầng decoder có thể không còn body; nếu bật buffering, memory tăng và secrets dễ bị lộ.

### 8.1. Ví dụ interceptor an toàn

§§§java
import java.io.IOException;
import java.net.URI;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class SafeOutboundLogInterceptor
        implements ClientHttpRequestInterceptor {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeOutboundLogInterceptor.class);

    private final String peerService;
    private final Set<String> allowedHosts;

    public SafeOutboundLogInterceptor(
            String peerService, Set<String> allowedHosts) {
        this.peerService = peerService;
        this.allowedHosts = allowedHosts;
    }

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request, byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {

        long started = System.nanoTime();
        Integer status = null;
        String outcome = "unknown";
        String errorCategory = "none";

        try {
            ClientHttpResponse response =
                    execution.execute(request, body);
            status = response.getStatusCode().value();
            outcome = status >= 400
                    ? "http_error" : "response_headers";
            errorCategory = status >= 500
                    ? "http_5xx"
                    : status >= 400 ? "http_4xx" : "none";
            return response;

        } catch (IOException error) {
            outcome = "transport_error";
            errorCategory = "network_io";
            throw error;

        } catch (RuntimeException error) {
            outcome = "client_failure";
            errorCategory = "client_runtime";
            throw error;

        } finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            LOG.info(
                "event=outbound_http_attempt peer_service={} "
              + "peer_host={} method={} http_status={} "
              + "duration_ms={} timing_scope={} "
              + "outcome={} error_category={}",
                peerService,
                safeHost(request.getURI()),
                request.getMethod().name(),
                status,
                durationMs,
                "exchange_return",
                outcome,
                errorCategory
            );
        }
    }

    private String safeHost(URI uri) {
        String host = uri.getHost();
        if (host == null) {
            return "unknown";
        }
        String normalized = host.toLowerCase(Locale.ROOT);
        return allowedHosts.contains(normalized)
                ? normalized : "unapproved";
    }
}
§§§

Gắn vào §RestClient§ trong Spring Boot khi dependency đã khai báo:

§§§java
@Bean
RestClient inventoryRestClient(RestClient.Builder builder) {
    return builder
            .baseUrl("https://inventory.partner.example")
            .requestInterceptor(new SafeOutboundLogInterceptor(
                    "inventory-api",
                    Set.of("inventory.partner.example")))
            .build();
}
§§§

§@Bean§ và §Set§ cần import tương ứng. Builder phải được cấu hình transport, TLS, timeout, auth và observation theo ứng dụng; interceptor này không cung cấp những bảo vệ đó.

### 8.2. Giới hạn và ownership của response

- Interceptor **không nên đóng §ClientHttpResponse§ trước khi trả về**, vì tầng RestClient phía trên còn phải đọc body. Tầng framework/consumer theo đúng API chịu trách nhiệm giải phóng body/connection.
- Khi §execution.execute§ trả response, interceptor đã biết status nhưng **chưa chắc biết body có được đọc hết không**.
- Một HTTP 200 với JSON malformed sẽ có log attempt status 200 tại interceptor; lỗi §decode_error§ phát sinh **sau đó** tại decoder/service. Cần log thêm một event operation kết thúc sai hợp đồng, hoặc dùng Observation instrumentation bao phủ deserialize đúng scope.
- Khi dùng buffering request/response để log body, có thể làm tăng memory/latency, phá streaming và lộ dữ liệu. Không bật buffering chỉ để in request/response cho dễ debug.
- Exception wrapper §ResourceAccessException§ có thể được tạo ở tầng RestClient **sau interceptor**; log interceptor chỉ nên phân loại những gì nó thật sự nhìn thấy.
- Nếu proxy trả 502, log status 502 của hop này, không tự ghi rằng Partner đã trả 502 nếu không có bằng chứng.
- Nếu retry nằm ngoài interceptor, event attempt có thể được ghi một lần mỗi attempt; nếu retry nằm bên trong tầng transport, log interceptor có thể chỉ phản ánh operation của lớp đó. Kiểm tra vị trí interceptor so với retry layer.

### 8.3. Ngăn URL leak từ auto-logging

Bên cạnh interceptor của ứng dụng, những nguồn khác có thể tự ghi request:

- Logging của HTTP transport (Apache HttpClient, Jetty, JDK HttpClient, Reactor Netty).
- HTTP wire logging / Netty wiretap.
- Spring DEBUG/TRACE filter hoặc framework exception handler.
- Proxy/service mesh/gateway access logs.
- OpenTelemetry span attributes/resource instrumentation.
- APM agent và exception capture.

Một interceptor đã redacted **không đủ** nếu logger của transport đang ghi Authorization, full request URI hoặc response body. Cần rà soát logging settings trên tất cả đường dữ liệu telemetry, không chỉ application code.

## 9. Spring WebClient: thời điểm subscribe, headers và cancellation

§WebClient§ hoạt động theo reactive streams. Tạo một §Mono§ chưa chắc đã gửi request; request thường được kích hoạt khi subscribe. Vì vậy **đồng hồ cho attempt nên bắt đầu khi subscription thực sự chạy** thay vì lúc method tạo pipeline.

Có thể dùng §ExchangeFilterFunction§ để đo khoảng thời gian tới §ClientResponse§ và ghi status/transport error đã chuẩn hóa.

### 9.1. Filter minh họa, không đọc body

§§§java
import java.net.URI;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.ExchangeFunction;

import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class SafeWebClientLogFilter
        implements ExchangeFilterFunction {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeWebClientLogFilter.class);

    private final String peerService;
    private final Set<String> allowedHosts;

    public SafeWebClientLogFilter(
            String peerService, Set<String> allowedHosts) {
        this.peerService = peerService;
        this.allowedHosts = allowedHosts;
    }

    @Override
    public Mono<ClientResponse> filter(
            ClientRequest request, ExchangeFunction next) {

        return Mono.defer(() -> {
            long started = System.nanoTime();
            AtomicReference<Integer> httpStatus =
                    new AtomicReference<>();
            AtomicReference<String> errorCategory =
                    new AtomicReference<>("none");

            return next.exchange(request)
                    .doOnNext(response ->
                            httpStatus.set(
                                    response.statusCode().value()))
                    .doOnError(error ->
                            errorCategory.set("transport_or_exchange"))
                    .doFinally(signal -> {
                        Integer status = httpStatus.get();
                        String outcome;
                        if (signal == SignalType.CANCEL) {
                            outcome = "cancelled";
                        } else if (!"none".equals(errorCategory.get())) {
                            outcome = "exchange_failure";
                        } else if (status != null && status >= 400) {
                            outcome = "http_error";
                            errorCategory.set(status >= 500
                                    ? "http_5xx" : "http_4xx");
                        } else {
                            outcome = "response_headers";
                        }

                        long durationMs =
                                TimeUnit.NANOSECONDS.toMillis(
                                        System.nanoTime() - started);

                        LOG.info(
                            "event=outbound_http_attempt peer_service={} "
                          + "peer_host={} method={} http_status={} "
                          + "duration_ms={} timing_scope={} "
                          + "outcome={} error_category={}",
                            peerService,
                            safeHost(request.url()),
                            request.method().name(),
                            status,
                            durationMs,
                            "client_response_emitted",
                            outcome,
                            errorCategory.get()
                        );
                    });
        });
    }

    private String safeHost(URI uri) {
        String host = uri.getHost();
        if (host == null) {
            return "unknown";
        }
        String normalized = host.toLowerCase(Locale.ROOT);
        return allowedHosts.contains(normalized)
                ? normalized : "unapproved";
    }
}
§§§

Cấu hình ví dụ:

§§§java
@Bean
WebClient inventoryWebClient(WebClient.Builder builder) {
    return builder
            .baseUrl("https://inventory.partner.example")
            .filter(new SafeWebClientLogFilter(
                    "inventory-api",
                    Set.of("inventory.partner.example")))
            .build();
}
§§§

### 9.2. Đọc đúng giới hạn của filter

- §Mono.defer§ tạo timer và holder mới **cho mỗi subscription**, tránh nhiều người dùng chung mutable state.
- §next.exchange(request)§ phát §ClientResponse§ khi HTTP response sẵn sàng; filter **không biết decoder ở downstream đã đọc hết body chưa**.
- §retrieve().bodyToMono(...)§ có thể phát §WebClientResponseException§ sau khi filter đã log status, vì status handling xảy ra ở tầng phía trên. Filter không tự bắt toàn bộ decode/business errors.
- §doFinally(CANCEL)§ trong filter trên chỉ phản ánh việc cancel **trước khi exchange Mono hoàn tất**. Nếu caller cancel trong lúc đang streaming body, filter có thể đã hoàn tất và không nhìn thấy cancellation đó.
- Không log raw §request.url()§, §ClientResponse.headers()§ hoặc §error.getMessage()§.
- §transport_or_exchange§ là phân loại thận trọng vì filter chưa có bằng chứng phase; có thể mở rộng an toàn theo exception class/connector metrics.
- Khi một reactive publisher được subscribe lại vì §retryWhen§, §Mono.defer§ đo một attempt mới; cần kiểm tra filter nằm trong retry operator đúng vị trí kỳ vọng.
- Không tạo các subscriptions riêng chỉ để log; logging là side-effect quan sát trong pipeline hiện có, không được kích hoạt thêm HTTP request.
- Nếu WebClient được Spring Boot tự cấu hình observation, cân nhắc để framework instrument spans/metrics trước rồi chỉ thêm custom event nếu thực sự thiếu thông tin. Đừng gắn hai filters tạo hai log attempts hoặc spans trùng nhau.

### 9.3. Muốn đo full-body duration phải đo ở consumer boundary

Ví dụ response body là JSON object:

§§§java
public Mono<InventoryDto> fetchInventory(
        WebClient client, String sku) {

    return Mono.defer(() -> {
        long started = System.nanoTime();

        return client.get()
                .uri("/api/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(InventoryDto.class)
                .doFinally(signal -> {
                    long durationMs =
                            TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - started);
                    // Ghi metadata cố định (operation, signal, duration),
                    // không ghi sku, body hoặc exception message.
                    safeOperationLogger.record(
                            "fetch_inventory",
                            signal.name(),
                            durationMs);
                });
    });
}
§§§

§InventoryDto§ và §safeOperationLogger§ ở đây là types/components ứng dụng định nghĩa; §sku§ được dùng để xây URI bằng template nhưng **không ghi vào log**. Timer ở đây bao gồm HTTP exchange, body decode và downstream terminal signal trong đoạn publisher này; nếu business validation/DB work nằm ngoài publisher thì không bao gồm phần đó.

Trong streaming download:

- Bọc timer quanh **toàn bộ pipeline download → write → close → checksum → publish** nếu operation SLO tính tới khi file dùng được.
- Theo dõi §ON_COMPLETE§, §ON_ERROR§, §CANCEL§ ở điểm có thể thấy toàn body, không phải chỉ filter response headers.
- Không giữ hoặc log §DataBuffer§; pooled buffers phải được release đúng ownership.
- Khi caller cancel, status có thể đã nhận 200 nhưng operation cuối là §cancelled§, không phải success.

### 9.4. Reactor Context khác ThreadLocal MDC

Trong WebFlux, execution có thể đổi thread vì §publishOn§/§subscribeOn§. Nếu gắn trace ID hoặc request ID bằng §ThreadLocal§ thủ công, giá trị có thể mất hoặc rò sang task khác nếu không có context propagation đúng.

Dùng Micrometer Context Propagation/OpenTelemetry/Reactor Context phù hợp với framework version để chuyển correlation giữa request, HTTP client, scheduler và logs. Không tự nhét raw user ID/token vào MDC; MDC fields cũng phải tuân redaction và tenant isolation. Với asynchronous jobs, lưu operation reference an toàn rồi tái dựng context đã xác thực ở worker, không copy tùy tiện security context từ request cũ.

## 10. Vị trí log trong lifecycle để không đếm sai kết quả

Xét chuỗi:

§§§mermaid
flowchart TD
    A[Business operation bắt đầu] --> B[Attempt 1]
    B --> C{HTTP response?}
    C -->|Không| D[Transport error + safe log]
    C -->|Có| E[HTTP status + safe log]
    D --> F{Retry budget còn?}
    E --> G{Response usable?}
    G -->|Không, retryable| F
    F -->|Có| H[Backoff + Attempt tiếp]
    F -->|Không| I[Final operation failure]
    G -->|Có| J[Decode + validate body]
    J --> K{Contract/domain hợp lệ?}
    K -->|Không| I
    K -->|Có| L[Final operation success]
    H --> C
    I --> M[Operation event + metrics]
    L --> M
§§§

Sơ đồ khái quát: mỗi retry là một HTTP attempt mới, dù HTTP method và URL giống nhau. Nếu API có side effect, retry chỉ được phép khi idempotency/deadline và outcome policy cho phép; **không retry POST mù quáng khi response mất**.

### 10.1. Mẫu event cho attempt và operation

Attempt thất bại:

§§§json
{
  "event": "outbound_http_attempt",
  "peer_service": "fulfillment-api",
  "method": "POST",
  "route": "/v1/batches",
  "http_status": null,
  "duration_ms": 1500,
  "timing_scope": "attempt",
  "outcome": "transport_error",
  "error_category": "io_timeout",
  "attempt": 1
}
§§§

Attempt tiếp theo thành công nếu được phép retry theo contract:

§§§json
{
  "event": "outbound_http_attempt",
  "peer_service": "fulfillment-api",
  "method": "POST",
  "route": "/v1/batches",
  "http_status": 201,
  "duration_ms": 310,
  "timing_scope": "attempt",
  "outcome": "success",
  "error_category": "none",
  "attempt": 2
}
§§§

Operation cuối:

§§§json
{
  "event": "outbound_operation_complete",
  "operation": "create_fulfillment_batch",
  "peer_service": "fulfillment-api",
  "attempt_count": 2,
  "duration_ms": 2050,
  "outcome": "success",
  "result_status": "created"
}
§§§

Các số chỉ để minh họa; event operation có thể có backoff time và validation, nên không nhất thiết bằng tổng thời lượng attempts. Với tác vụ có side effect mà attempt đầu timeout sau khi Partner đã xử lý, attempt tiếp theo chỉ an toàn nếu có **idempotency key/remote status lookup/reconciliation**. Không lấy ví dụ trên làm cớ retry mọi POST.

### 10.2. Tránh nhân log do retry ở nhiều tầng

HTTP client wrapper, Resilience4j decorator, Spring filter, service code và gateway có thể cùng log một failure. Nếu mỗi tầng ghi §ERROR§ kèm stacktrace, một lần lỗi tạo hàng chục dòng và khó xác định event nào là cuối cùng.

Quy ước:

- Attempt logger chịu trách nhiệm một event/attempt.
- Operation boundary chịu trách nhiệm một final event.
- Global error handler chỉ log lỗi inbound đã sanitize nếu cần; tránh copy toàn bộ outbound metadata.
- Metrics/tracing tự instrument sẽ có tên/span model nhất quán; nếu muốn đếm request, đếm attempt hoặc operation **một lần theo metric đã chọn**.


## 11. Ghi lỗi HTTP và lỗi không có HTTP response theo hai cách khác nhau

### 11.1. Server thực sự trả 503

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/problem+json

{"title":"Unavailable","detail":"contact=an@example.com"}
```

Log **metadata**, không chép error body:

```json
{
  "event": "outbound_http_attempt",
  "method": "GET",
  "peer_service": "inventory-api",
  "peer_host": "inventory.partner.example",
  "route": "/items/{sku}",
  "http_status": 503,
  "duration_ms": 617,
  "outcome": "http_error",
  "error_category": "http_5xx",
  "retry_after_seconds": 2
}
```

Nếu cần `Retry-After`, parse/validate từ header thành **thời gian chờ có giới hạn** theo policy, không ghi raw header có thể chứa chuỗi không mong muốn.

### 11.2. DNS hoặc connect timeout

```json
{
  "event": "outbound_http_attempt",
  "method": "GET",
  "peer_service": "inventory-api",
  "peer_host": "inventory.partner.example",
  "http_status": null,
  "duration_ms": 143,
  "outcome": "transport_error",
  "error_category": "dns_failure"
}
```

Không gán `404` cho DNS failure, `500` cho mọi exception hay `504` cho connect timeout nếu không có gateway thực sự trả mã HTTP đó. Nếu upstream có proxy trả 502 thì log status 502 **của hop được gọi**, không tự suy rằng Partner trả 502.

### 11.3. HTTP 200 nhưng JSON sai

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"itemId":null,"available":"not-a-boolean"}
```

Transport attempt vẫn là HTTP 200. Decoder/domain boundary ghi một sự kiện riêng:

```json
{
  "event": "outbound_operation_complete",
  "operation": "lookup_inventory",
  "peer_service": "inventory-api",
  "last_http_status": 200,
  "duration_ms": 218,
  "outcome": "contract_violation",
  "error_category": "invalid_response_schema"
}
```

Không sửa status upstream thành 500 chỉ vì application không parse được response. Nếu ứng dụng sau đó trả 502 cho inbound client, đó là HTTP status ở **hop khác**.

### 11.4. HTTP 200 nhưng download bị hủy

```json
{
  "event": "outbound_stream_complete",
  "peer_service": "report-api",
  "method": "GET",
  "http_status": 200,
  "duration_ms": 2300,
  "bytes_received": 314572800,
  "outcome": "cancelled",
  "error_category": "client_cancel"
}
```

Khi mới nhận headers 200 không có nghĩa toàn bộ file đã sẵn sàng. Nếu body bị cắt, byte limit vượt, checksum sai hoặc caller cancel, **operation** chưa thành công. Cần đóng stream/connection, cleanup temp, và đo outcome ở full-body boundary.

### 11.5. POST timeout nhưng remote outcome không xác định

```json
{
  "event": "outbound_operation_complete",
  "operation": "create_shipment",
  "peer_service": "fulfillment-api",
  "method": "POST",
  "last_http_status": null,
  "duration_ms": 3000,
  "outcome": "unknown_remote_outcome",
  "error_category": "response_timeout",
  "reconciliation_required": true
}
```

**Đừng ghi `failed_without_side_effect` chỉ vì không nhận được response.** Partner có thể đã commit shipment. Cần operation ID/idempotency key/status lookup/reconciliation. Đừng log raw idempotency key nếu key có thể là capability hoặc làm lộ business intent.

## 12. Kiểm soát exception message, stack trace và log injection

### 12.1. Anti-pattern: log cả URI và Throwable

```java
try {
    return restClient.get()
            .uri(userProvidedUri)
            .retrieve()
            .body(String.class);
} catch (Exception error) {
    // Không dùng khi URI/message có thể chứa token hoặc PII.
    log.error("Request failed for " + userProvidedUri, error);
    throw error;
}
```

Ba đường rò thường gặp:

1. `userProvidedUri` chứa token trong query/path, userinfo và IDs.
2. `error.getMessage()` chứa raw URL, reason phrase hoặc response body do HTTP framework tạo.
3. Stack trace/cause chain chứa message tương tự; appender/collector có thể đẩy toàn bộ lên log tập trung.

Thay bằng fixed metadata:

```java
log.warn(
    "event=outbound_operation_complete operation={} "
  + "peer_service={} outcome={} error_category={}",
    "lookup_customer",
    "customer-api",
    "failed",
    safeErrorCategory(error)
);
```

`safeErrorCategory` là helper **chỉ trả giá trị trong một tập enum/string cố định**, không dựng nhãn từ exception message. Khi cần stack trace phục vụ điều tra, phải có quy trình hạn chế dữ liệu/quyền truy cập và redaction riêng; không log raw throwable ở mọi tầng mặc định.

### 12.2. Phân loại từ type, không từ message

```java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLException;

static String safeErrorCategory(Throwable error) {
    Throwable current = error;
    for (int depth = 0; current != null && depth < 8; depth++) {
        if (current instanceof UnknownHostException) {
            return "dns_failure";
        }
        if (current instanceof ConnectException) {
            return "connect_failure";
        }
        if (current instanceof SSLException) {
            return "tls_failure";
        }
        if (current instanceof HttpTimeoutException
                || current instanceof SocketTimeoutException) {
            return "io_timeout";
        }
        current = current.getCause();
    }
    return "other_client_error";
}
```

Snippet phải được đặt trong một class Java; các helper có thể được chia sẻ giữa integrations. Phân loại exception chain cần tránh vòng lặp và giới hạn chiều sâu. Không suy phase connect/read chỉ từ một generic timeout khi transport không cung cấp bằng chứng.

### 12.3. CRLF và log forging

Nếu một custom header do caller điều khiển chứa xuống dòng hoặc ký tự điều khiển, một log nối chuỗi thô có thể bị biến thành hai dòng, giả timestamp/level hoặc phá parser. Cần:

- Whitelist format và giới hạn độ dài của request/correlation IDs.
- Không cho user đặt trực tiếp các fields `timestamp`, `level`, `service`, `outcome`.
- Sử dụng structured encoder escape control characters đúng cách.
- Không nối raw user values vào log message, ngay cả khi dùng placeholder.
- Giới hạn kích thước mỗi log event.
- Không cho raw `X-Request-Id` hoặc `baggage` trở thành dynamic metric label.

## 13. Structured logging và trace correlation

Có thể dùng SLF4J 2.x fluent key-value logging:

```java
logger.atInfo()
        .addKeyValue("event", "outbound_http_attempt")
        .addKeyValue("peer_service", "inventory-api")
        .addKeyValue("method", "GET")
        .addKeyValue("peer_host", "inventory.partner.example")
        .addKeyValue("http_status", 200)
        .addKeyValue("duration_ms", 87)
        .addKeyValue("outcome", "success")
        .log("HTTP client request completed");
```

Chính JSON format phụ thuộc Logback/Log4j2/appender/collector; `addKeyValue` không tự tạo redaction. Không đưa cả `request`, `response` hoặc `exception` object vào logger để nó tự gọi `toString()`.

### 13.1. Null status là null, không phải 0

```json
{"http_status":null,"outcome":"transport_error","error_category":"connect_failure"}
```

Không dùng `http_status:0` vì HTTP không có status code 0. Nếu logger bỏ null fields, hãy có `response_received:false` và schema chuẩn cho dashboard; đừng đếm các lỗi chưa có status vào HTTP 5xx rate của upstream.

### 13.2. Route template thay raw path

```text
BAD:  route=/api/orders/ord-847191
GOOD: route=/api/orders/{orderId}
GOOD: operation=lookup_order
```

Không phải client library nào cũng giữ URI template sau khi tạo request. Nếu mất template, gắn **operation name** tại gateway method thay vì cố suy template bằng regex từ path có thể chứa secrets.

### 13.3. Metrics và OpenTelemetry

Khi Spring Boot dùng Actuator/Micrometer Observation/tracing bridge:

- `RestClient.Builder` và `WebClient.Builder` được Spring quản lý có thể đã gắn observation; tự `new` builder ngoài auto-configuration có thể mất instrumentation.
- Kiểm tra version/cấu hình thực tế trước khi thêm interceptor/spans nữa để không trùng.
- Metrics nên dùng labels **low cardinality**: peer service alias, method, route template, outcome/status class.
- Trace spans liên kết request inbound → outbound attempts qua trace/span IDs, không dùng trace ID như authorization hoặc idempotency key.
- Không đặt raw URL, user ID, email, order ID, token, query hay exception message vào metric labels, span attributes hoặc baggage.
- Reactor Context và MDC ThreadLocal cần context propagation theo instrumentation; không sao chép raw security context từ caller sang task nền không có owner rõ.
- Baggage có thể chứa dữ liệu nhạy cảm; kiểm soát trường được phép propagate ra Partner.

```mermaid
sequenceDiagram
    participant UI as Browser
    participant O as Order Service
    participant I as Inventory API
    participant P as Payment API
    UI->>O: POST /checkout (trace context)
    O->>I: POST /reservations (client span)
    I-->>O: 201
    O->>P: POST /authorizations (client span)
    P-->>O: 503
    O-->>UI: Response theo business policy
```

Trace giúp tìm chuỗi thao tác, nhưng trace storage cũng cần RBAC, retention, data minimization và sampling policy.

## 14. Vận hành logging an toàn

### 14.1. Redaction tại nguồn

Collector-side regex redaction **chỉ là lớp phòng vệ bổ sung**. Trước khi đến collector, log có thể đã đi qua container stdout, node log files, sidecar, APM agent và mạng. Secret phát ra từ application đã có nhiều nơi để rò. Vì vậy **đừng thu thập raw secret ngay từ đầu**.

Phải kiểm tra thêm:

- Wire logging / Netty wiretap, Apache/JDK transport DEBUG/TRACE.
- Spring filters và exception handlers.
- Proxy, service mesh, gateway, load balancer access logs.
- Distributed tracing attributes, request/response event capture.
- APM plugins và error reporting SDKs.
- Cấu hình test/staging bị mang nguyên sang production.

### 14.2. Sampling và log flood

Một sự cố 100.000 responses 503 có thể tạo hàng trăm nghìn logs và quá tải pipeline nếu log mỗi attempt kèm stack trace. Dùng success sampling, rate-limit logs, bounded cardinality và metrics counts để vẫn quan sát tỷ lệ lỗi. **Không dùng sampling để che secrets**: ngay cả 1% sự kiện có token thật vẫn là rò dữ liệu.

### 14.3. Data retention và phân quyền

- Phân quyền đọc log theo team/service/environment.
- Có thời hạn lưu trữ, chính sách xóa và audit truy vấn.
- Mã hóa in transit/at rest phù hợp.
- Không sao chép raw production logs vào issue tracker/chat hoặc máy cá nhân.
- Dùng synthetic/test tokens để tái hiện.
- Kiểm soát event fields và cách link trace IDs tới dữ liệu nghiệp vụ nhạy cảm.

## 15. Unit test cho redaction: kiểm tra chính đầu ra logger

Ví dụ dùng Spring `spring-test`, JUnit 5 và Logback `ListAppender`. Nó kiểm tra **application interceptor**; các loggers khác vẫn cần tests/cấu hình riêng.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.net.URI;
import java.util.Set;
import java.util.stream.Collectors;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;

import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.client.MockClientHttpRequest;
import org.springframework.mock.http.client.MockClientHttpResponse;

class SafeOutboundLogInterceptorTest {

    @Test
    void redactsUriSecretsAndExceptionMessage()
            throws IOException {

        Logger logger = (Logger) LoggerFactory.getLogger(
                SafeOutboundLogInterceptor.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            var interceptor = new SafeOutboundLogInterceptor(
                    "inventory-api",
                    Set.of("inventory.partner.example"));

            var request = new MockClientHttpRequest(
                    HttpMethod.POST,
                    URI.create(
                       "https://user:password@inventory.partner.example"
                     + "/customers/cus-817/reservations"
                     + "?access_token=super-secret-value"));

            var response = interceptor.intercept(
                    request, new byte[0],
                    (httpRequest, requestBody) ->
                            new MockClientHttpResponse(
                                    new byte[0],
                                    HttpStatus.SERVICE_UNAVAILABLE));
            assertEquals(503, response.getStatusCode().value());
            response.close();

            assertThrows(IOException.class, () ->
                    interceptor.intercept(
                            request, new byte[0],
                            (httpRequest, requestBody) -> {
                                throw new IOException(
                                        "Bearer another-secret");
                            }));

            String logText = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .collect(Collectors.joining("\n"));

            assertTrue(logText.contains("method=POST"));
            assertTrue(logText.contains(
                    "peer_host=inventory.partner.example"));
            assertTrue(logText.contains("http_status=503"));
            assertTrue(logText.contains("outcome=transport_error"));

            assertFalse(logText.contains("super-secret-value"));
            assertFalse(logText.contains("another-secret"));
            assertFalse(logText.contains("cus-817"));
            assertFalse(logText.contains("user:password"));
            assertFalse(logText.contains("access_token"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

Test sử dụng **chuỗi giả**. Không kiểm thử bằng live API keys, token hoặc PII thật. Vì có thể có nhiều logger/appender, bài test này chưa chứng minh transport wiretap, gateway, collector và tracing exporter đã không ghi dữ liệu nhạy cảm.

### 15.1. Ma trận kiểm thử cần thiết

| Tình huống | Điều phải assert |
|---|---|
| GET 200 JSON hợp lệ | Method/host/status/duration có, không có body |
| 404 lookup bình thường | Status 404 thật, outcome theo contract |
| 429/503 + Retry-After | Status thật, normalized retry metadata |
| DNS/TLS/connect timeout | Không gán HTTP status giả; error category chính xác hoặc fallback an toàn |
| HTTP 200 nhưng JSON sai | Attempt status 200, operation báo decode/contract error |
| HTTP 200 nhưng stream bị cancel | Final body outcome cancelled, không báo success |
| URL có access token trong query | Không có raw query/token trong logs |
| URL có password trong userinfo | Không lộ username/password |
| Path chứa customer/order IDs | Không log raw ID |
| Authorization, Cookie, X-Api-Key | Không log giá trị header |
| Error body chứa email/phone | Không log PII |
| Exception message chứa URL/secret | Không log message/thrown exception thô |
| Redirect tới host ngoài allowlist | Host bị ẩn/đặt alias và kiểm soát redirect |
| WebClient retryWhen | Mỗi attempt có event theo subscription; final operation không bị đếm trùng |
| Mono chưa subscribe | Không log HTTP attempt giả |
| Cancel trước headers | status null và cancellation đúng |
| Cancel trong body stream | status có thể là 200 nhưng operation cancelled |
| Nhiều tenant/trace đồng thời | Không lẫn MDC/trace hoặc dữ liệu tenant |
| User-supplied ID có newline | Log không bị CRLF injection |
| Wiretap bật trong test | Phát hiện/cấm dữ liệu nhạy cảm trong raw transport logs |
| Host dynamic ngoài allowlist | Không ghi raw hostname |
| Lỗi bùng phát hàng loạt | Log volume trong budget, metrics vẫn phản ánh counts |

### 15.2. Fault injection với local server

Dùng WireMock/MockWebServer hoặc local HTTP test server để tạo:

1. Trả status 503 với error body chứa chuỗi “token giả”.
2. Đóng socket trước khi gửi HTTP status.
3. Trả 200, cắt JSON body sau vài bytes.
4. Delay headers hoặc body vượt deadline.
5. Trả 429 với Retry-After integer hợp lệ và header malformed.
6. Redirect tới URL có query signature.
7. Trả response quá lớn khiến decoder limit kích hoạt.
8. Chạy nhiều WebClient requests, cancel một số subscriptions khi body đang stream.
9. Thử POST với response mất sau side effect để kiểm tra unknown outcome.
10. Kiểm tra bật/tắt wiretap ở staging so với production.

Assert cả HTTP outcome, log event, response body cleanup/connection reuse, và **absence of secrets**. Một test chỉ kiểm tra có chuỗi `duration_ms` mà không xác minh semantics sẽ không đủ.

## 16. Bài thực hành: quan sát Order Service gọi Inventory API

**Bối cảnh:** Order Service sử dụng RestClient và WebClient để gọi `https://inventory.partner.example` bằng Bearer token. GET lookup có timeout và có thể retry 503 trong budget. Lúc cao điểm, checkout chậm, và dashboard cần xác định lỗi HTTP/transport. Log platform không được lưu token, SKU, customer IDs hoặc error body PII.

**Yêu cầu:**

1. Định nghĩa event schema với `method`, `peer_service`, `peer_host`, `route`, `http_status`, `duration_ms`, `timing_scope`, `outcome`, `error_category`, `attempt` và `trace_id`.
2. Gắn safe interceptor vào RestClient và safe filter vào WebClient, dùng host allowlist/alias.
3. Dùng JDK wrapper cho một API thuần Java, phân biệt `ofString` và `ofInputStream` khi đo duration.
4. Ghi status 503 thật và `http_status=null` cho lỗi chưa có response; không thay chúng bằng status của inbound API.
5. Ghi operation event khi decode JSON lỗi sau status 200; không đổi upstream status.
6. Retry GET theo budget, log attempt index và total operation duration; không nhân metric vì nhiều tầng retry.
7. Không log URI/query, token, body, exception message, raw user/tenant IDs, signed URL hoặc redirect Location.
8. Dùng tracing đã tích hợp Spring/Micrometer nếu có, không tạo instrumentation trùng.
9. Thiết kế dashboard p95/p99 duration, error rates, retry counts, pool pending và full-body cancellation.
10. Test logger bằng fake secrets và HTTP faults; kiểm tra event đúng lẫn dữ liệu bị cấm không xuất hiện.
11. Kiểm tra DEBUG/wiretap settings ở transport, proxy và collector.
12. Định nghĩa sampling, RBAC, retention và policy tạm tăng debug an toàn.

**Tiêu chí đạt:** Vận hành biết **method, host, status, thời lượng và nguyên nhân đã che dữ liệu** để tra lỗi; status không bị bịa khi chưa có response; retry và streaming được đo đúng boundary; không một đường log nào được quyền phát raw token/PII.

## 17. Những sai lầm thường gặp

- **“Log mọi header/body cho dễ debug.”** Rò token/PII, tăng memory/log costs.
- **“Chỉ che Authorization là đủ.”** Query, URL path, cookies, redirect và exception message cũng chứa secrets.
- **“Dùng placeholder logger tự redacted.”** Placeholder không sanitize.
- **“Log URI.toString() mới biết host.”** Chỉ cần host allowlisted và route template.
- **“Timeout thì status=504.”** Chỉ ghi 504 nếu thực sự có HTTP response 504.
- **“HTTP 200 nghĩa file/JSON đã hoàn tất.”** Body có thể truncated, decode fail hoặc cancel.
- **“Interceptor đo toàn bộ streaming download.”** Thường dừng khi response headers đã đến.
- **“WebClient tạo Mono là đã gửi request.”** Phải có subscription.
- **“Filter nhìn thấy status là bắt được mọi decode error.”** Decode có thể xảy ra sau filter.
- **“Log throwable ở mọi tầng không sao.”** Dễ lộ raw URI/body và nhân log volume.
- **“Chỉ log attempt cuối là đủ đo p99.”** Bỏ mất thời gian retries/backoff.
- **“Mỗi attempt đều là một business operation.”** Sai đơn vị đo.
- **“Metric labels có thể là full URL hoặc customer ID.”** High cardinality và privacy risk.
- **“Collector lọc secrets là đủ.”** Raw data đã có thể đi qua node/sidecar trước đó.
- **“Application interceptor redacted là mọi logs an toàn.”** Transport wiretap/APM có thể ghi độc lập.
- **“Cancel HTTP request ngăn server side effect.”** Server có thể đã xử lý.
- **“Chỉ test happy path là đủ.”** Mọi lỗi, retry và cancellation mới là nơi hay lộ dữ liệu.

## 18. Tổng kết và câu hỏi tự kiểm tra

**Ghi nhớ:** Outbound HTTP log nên trả lời được **method gì, peer host nào, HTTP status nào nếu có, elapsed bao lâu ở scope nào, kết quả/nhóm lỗi gì, trace/attempt nào**. Ghi log **ít nhưng chính xác và an toàn** bằng structured fields có allowlist; không đưa full URI, body, credentials, exception message hoặc PII vào telemetry.

HTTP 503 khác DNS failure; lỗi không có response không được bịa status. Thời gian đến headers khác thời gian đọc hết body, đặc biệt khi streaming. Attempt latency khác operation latency có retry. Redaction cần ở nguồn và kiểm tra mọi tầng, kể cả transport, tracing và collector.

**Câu hỏi tự kiểm tra:**

1. Vì sao `http_status` phải là null khi DNS thất bại, thay vì 500?
2. Muốn log host mà không lộ token, vì sao không dùng `URI.toString()`?
3. `peer_service`, URI host, resolved IP và proxy host khác nhau thế nào?
4. Vì sao dùng `System.nanoTime()` để đo duration thay vì trừ hai wall-clock timestamps?
5. Với `BodyHandlers.ofInputStream()`, `send()` trả về có đồng nghĩa tải xong không?
6. Vì sao RestClient interceptor có thể log 200 nhưng business vẫn lỗi decode?
7. `Mono.defer` giúp gì khi đo timing theo subscription của WebClient?
8. Khi response đã có status 200 nhưng body stream bị cancel, outcome cuối nên là gì?
9. Retry ba attempts: nên ghi attempt events và final operation event thế nào?
10. Vì sao exception message và stacktrace có thể chứa credentials?
11. Error category là từ tập cố định giúp ích gì cho metrics và privacy?
12. Collector-side redaction khác source-side allowlist thế nào?
13. Vì sao không dùng full URL và user ID làm metric labels?
14. Test log có status 503 đúng nhưng lộ error body chứa email có đạt không?
15. Interceptor đã redacted nhưng Netty wiretap đang bật: còn rủi ro nào phải kiểm tra?
