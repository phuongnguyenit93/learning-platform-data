# Hoàn thiện metrics, tracing, kiểm thử và quy trình chẩn đoán cho một client

Một HTTP client có thể trả về dữ liệu đúng trong happy path nhưng vẫn rất khó vận hành: khi provider chậm, đội trực không biết thời gian mất ở pool, DNS, TCP/TLS hay đọc body; dashboard chỉ hiện HTTP 5xx trong khi nhiều request timeout trước khi có response; trace bị đứt ở outbound call; log chứa URL có query nhạy cảm; test chỉ kiểm tra status 200 nên không phát hiện body bị cắt hoặc retry bị đếm hai lần.

Bài thực hành này xây dựng một integration client có đủ bốn khả năng:

1. **Metrics:** đo attempts và logical operations riêng, latency, outcome và tài nguyên; dùng labels có cardinality giới hạn.
2. **Tracing:** nối inbound trace với outbound HTTP span bằng W3C Trace Context, nhận diện logical operation và các attempts.
3. **Testing:** mô phỏng HTTP 200, 429, 503, response chậm, connection reset, JSON sai và body vượt giới hạn; xác minh metrics/traces được ghi đúng.
4. **Diagnosis:** từ tín hiệu quan sát, khoanh vùng lỗi, chọn mitigation an toàn và xác nhận phục hồi.

Bài thuộc chương **Bài tập tổng hợp**, module INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT. Module học thiết kế HTTP client tin cậy từ URI, headers, methods và responses đến authentication, timeout, retry, pooling, observability và kiểm thử các tình huống mạng bất thường. Bài dùng **Spring Boot 3.x, Java 21, RestClient, Micrometer và MockWebServer** làm đường thực hành chính; cuối bài mở rộng sang WebClient và JDK HttpClient.

> **Đầu ra cần có:** một adapter gọi Inventory API, metrics low-cardinality, trace outbound có propagation, log đã redact, bộ integration tests cho lỗi mạng/HTTP và một runbook giúp người trực phân biệt provider outage với client-side saturation.

Các URL .example, credentials, quotas, thresholds và kết quả minh họa trong bài là giả định. Dùng test provider/MockWebServer hoặc staging được phê duyệt; không stress-test API thật hay tạo side effect thanh toán trong bài này.

## 1. Kịch bản và kiến trúc bài thực hành

Một Order API cần tra cứu tồn kho trước khi tạo quotation. Nó gọi Inventory Provider qua outbound HTTP:

- Inbound: GET /api/orders/{orderId}/quote.
- Outbound: GET /v1/stock/{sku} tới Inventory Provider.
- Thành công: HTTP 200, JSON có đúng SKU và trường available không âm.
- Provider có thể trả 404 (SKU không tồn tại), 429 (quota), 503 (tạm ngừng), hoặc không phản hồi.
- Client có connect/read/operation deadlines, không retry 4xx tùy tiện, và không log SKU/customer data hay credentials.
- Mỗi logical lookup có một operation observation; mỗi HTTP request có HTTP client observation riêng.

### Sơ đồ luồng

```mermaid
flowchart LR
    U["Caller / API request"] --> I["Order API"]
    I --> O["Logical inventory.lookup observation"]
    O --> A["Inventory RestClient adapter"]
    A --> H["HTTP client observation + trace span"]
    H --> P["Inventory Provider"]
    A --> M["Counters / timers"]
    H --> T["Trace exporter"]
    O --> L["Sanitized structured log"]
    P --> H
    H --> A
    A --> O
    O --> I
    M --> PR["Prometheus"]
    T --> OT["OTel collector / trace backend"]
    PR --> D["Dashboard + alerts"]
    OT --> D
```

### Ranh giới đo

| Tín hiệu | Bắt đầu | Kết thúc | Trả lời câu hỏi |
| --- | --- | --- | --- |
| Inbound server request | API nhận request | Response được ghi | Người gọi thấy gì? |
| Logical operation | Adapter bắt đầu lookup | Domain result/error hoàn tất | Một lần nghiệp vụ tốn bao lâu? |
| HTTP attempt | Transport bắt đầu attempt | Response/body handler hoàn tất hoặc lỗi | Một lần gửi HTTP ra sao? |
| Pool acquire | Chờ slot | Được cấp connection/stream | Client có tự nghẽn không? |
| Trace span | Instrumented operation | Span end | Call liên kết với các spans nào? |
| Structured event | Sự kiện bắt đầu/kết thúc | Log event emit | Trạng thái nào cần điều tra? |

Không cộng latency của logical operation với latency của HTTP attempt: operation có thể chứa nhiều attempts, backoff, decode và validation. Cũng không dùng số HTTP attempts làm số business operations.

## 2. Hợp đồng của Inventory client

Bắt đầu bằng contract nhỏ, xác định rõ trước khi viết code:

| Thành phần | Hợp đồng trong lab |
| --- | --- |
| Base URL | Cấu hình từ environment, chỉ trỏ test provider |
| Method/path | GET /v1/stock/{sku} |
| Path variable | SKU đã validate; dùng URI template |
| Accept | application/json |
| Success | 200 + JSON hợp lệ + SKU khớp |
| 404 | SKU không tồn tại, outcome http_4xx hoặc domain not_found theo API |
| 429 | Provider quota, outcome http_429 |
| 5xx | Provider/intermediary failure, outcome http_5xx |
| Connect/read timeout | transport_error hoặc outcome phân loại chi tiết hơn |
| Malformed JSON | contract_error |
| Deadline | Có giới hạn tổng operation; không retry mặc định trong baseline |
| Logging | Không log raw URL, SKU, body, Authorization hoặc Cookie |
| Metrics labels | Chỉ dependency, operation template và outcome cố định |

DTO:

```java
public record StockResponse(
        String sku,
        Integer available
) {}
```

Validation nghiệp vụ:
- SKU trong response phải khớp SKU yêu cầu;
- available phải có giá trị và không âm;
- body rỗng, JSON malformed hoặc schema sai không được tính logical success;
- không coi 200 đơn thuần là business success.

Trong baseline, chỉ thực hiện **một HTTP attempt**. Retry policy sẽ được mở rộng ở phần bài tập nâng cao; nếu bắt đầu bằng retry, rất khó kiểm tra một lần lỗi tạo đúng một metric/trace outcome.

## 3. Chuẩn bị project và dependencies

Tạo Spring Boot application dùng Java 21. Dùng Spring Boot dependency management/BOM để chọn các phiên bản tương thích; không tự ghép phiên bản Spring, Micrometer, OpenTelemetry và Reactor khác major.

### Dependencies Gradle minh họa

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    runtimeOnly("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

mockwebserver là dependency test; dùng version được dependency policy của project chấp thuận. Nếu dùng Spring Boot BOM, hãy kiểm tra version alignment thay vì copy một số version tùy tiện. Nếu project không xuất OTLP traces, có thể cấu hình exporter/collector ở môi trường test theo stack đang dùng.

### Cấu hình application

```yaml
server:
  port: 8080

integration:
  inventory:
    base-url: http://localhost:8091

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 0.1
  metrics:
    distribution:
      percentiles-histogram:
        "http.client.requests": true
        "integration.client.operation.duration": true
```

- Base URL lấy từ environment để test có thể thay bằng MockWebServer.
- Có thể override property base-url bằng environment variable INTEGRATION_INVENTORY_BASE_URL theo relaxed binding của Spring Boot; trong test, inject URL MockWebServer qua test properties.
- Expose Prometheus endpoint trong network được kiểm soát; không public Actuator không cần thiết.
- Sampling 10% chỉ là ví dụ. Production cần sampling policy phù hợp incident/debug requirements, retention và chi phí.
- Sampling traces không thay thế metrics counters/histograms cho SLO.
- Tên meter thực tế của HTTP client phụ thuộc Spring/Micrometer version; xác minh bằng /actuator/metrics và /actuator/prometheus.

## 4. Tạo RestClient có HTTP observations

Trong Spring Boot, inject RestClient.Builder đã được auto-configure để giữ các customizers/observation registry mà Boot cung cấp. Không tạo RestClient.create() độc lập ở từng request.

```java
@ConfigurationProperties(prefix = "integration.inventory")
public record InventoryProperties(URI baseUrl) {}

@Configuration
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryHttpConfiguration {

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            InventoryProperties properties) {
        return builder
                .baseUrl(properties.baseUrl().toString())
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

Nếu project tạo builder thủ công ngoài Spring Boot auto-configuration, phải gắn ObservationRegistry và transport/request factory thích hợp theo phiên bản Spring. Kiểm tra rằng outbound HTTP observation thực sự được phát; đừng suy từ việc application có Actuator dependency.

### Tại sao dùng URI template?

Gọi .uri("/v1/stock/{sku}", sku) giúp instrumentation có thể dùng route template ổn định. Không gắn raw URI như /v1/stock/ABC-123?token=... thành tag/metric label. Raw paths, query strings và IDs có thể làm cardinality bùng nổ hoặc lộ dữ liệu.

### Thêm timeout ở transport

Đặt connect/read/request timeouts theo request factory được chọn và business deadline. Với SimpleClientHttpRequestFactory ở Spring 6.x, có thể cấu hình connect/read timeout:

```java
@Bean
RestClient inventoryRestClient(
        RestClient.Builder builder,
        InventoryProperties properties) {

    var factory = new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(Duration.ofSeconds(1));
    factory.setReadTimeout(Duration.ofSeconds(2));

    return builder
            .baseUrl(properties.baseUrl().toString())
            .requestFactory(factory)
            .build();
}
```

Đây là cấu hình cho một request factory cụ thể; SimpleClientHttpRequestFactory không phải lựa chọn connection pool tối ưu cho mọi workload. Nếu dùng Apache HttpClient 5/JDK client, cấu hình và phân loại phase timeouts theo transport đó. Read timeout không phải absolute business deadline; tổng deadline cần được quản lý ở operation layer.

Đây là phiên bản thay thế của bean ở ví dụ trước: giữ đúng một bean tên inventoryRestClient trong ứng dụng, không đăng ký đồng thời cả hai method cùng mục đích.

## 5. Instrument logical operation bằng Observation và Timer

Spring HTTP observation đo transport-level request. Bài lab bổ sung một **logical observation** có tên cố định để nhìn thấy validation/domain completion và phân biệt một operation với HTTP attempts.

### Adapter implementation

```java
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Component
class InventoryClient {
    private static final Set<String> OUTCOMES = Set.of(
            "success", "http_429", "http_5xx", "http_4xx",
            "http_unexpected", "transport_error", "contract_error",
            "internal_error");

    private final RestClient http;
    private final ObservationRegistry observations;
    private final MeterRegistry meters;
    private final Map<String, Timer> operationTimers;
    private final Map<String, Counter> operationCounters;

    InventoryClient(
            RestClient inventoryRestClient,
            ObservationRegistry observations,
            MeterRegistry meters) {
        this.http = inventoryRestClient;
        this.observations = observations;
        this.meters = meters;
        this.operationTimers = OUTCOMES.stream().collect(
                Collectors.toUnmodifiableMap(
                        outcome -> outcome,
                        outcome -> Timer.builder(
                                        "integration.client.operation.duration")
                                .tag("dependency", "inventory")
                                .tag("operation", "stock_lookup")
                                .tag("outcome", outcome)
                                .register(meters)));
        this.operationCounters = OUTCOMES.stream().collect(
                Collectors.toUnmodifiableMap(
                        outcome -> outcome,
                        outcome -> Counter.builder(
                                        "integration.client.operations")
                                .tag("dependency", "inventory")
                                .tag("operation", "stock_lookup")
                                .tag("outcome", outcome)
                                .register(meters)));
    }

    StockResponse lookup(String sku) {
        validateSku(sku);

        Observation operation = Observation
                .createNotStarted(
                        "integration.inventory.lookup", observations)
                .lowCardinalityKeyValue("dependency", "inventory")
                .lowCardinalityKeyValue("operation", "stock_lookup");

        Timer.Sample timer = Timer.start(meters);
        String outcome = "internal_error";
        operation.start();

        try (Observation.Scope ignored = operation.openScope()) {
            StockResponse body = http.get()
                    .uri("/v1/stock/{sku}", sku)
                    .retrieve()
                    .body(StockResponse.class);

            if (body == null
                    || body.sku() == null
                    || !sku.equals(body.sku())
                    || body.available() == null
                    || body.available() < 0) {
                throw new IllegalStateException(
                        "Inventory response violates contract");
            }

            outcome = "success";
            return body;

        } catch (RestClientResponseException ex) {
            outcome = classifyStatus(ex.getStatusCode().value());
            operation.error(new IllegalStateException(
                    "HTTP status " + ex.getStatusCode().value()));
            throw ex;

        } catch (ResourceAccessException ex) {
            outcome = "transport_error";
            operation.error(new IllegalStateException(
                    "Outbound transport failure"));
            throw ex;

        } catch (RestClientException ex) {
            outcome = "contract_error";
            operation.error(new IllegalStateException(
                    "Outbound response decoding or contract failure"));
            throw ex;

        } catch (IllegalStateException ex) {
            outcome = "contract_error";
            operation.error(new IllegalStateException(
                    "Inventory response violates contract"));
            throw ex;

        } catch (RuntimeException ex) {
            outcome = "internal_error";
            operation.error(new IllegalStateException(
                    "Internal integration client failure"));
            throw ex;

        } finally {
            operation.lowCardinalityKeyValue("outcome", outcome);
            operation.stop();

            timer.stop(operationTimers.get(outcome));
            operationCounters.get(outcome).increment();
        }
    }

    private static String classifyStatus(int status) {
        if (status == 429) return "http_429";
        if (status >= 500) return "http_5xx";
        if (status >= 400) return "http_4xx";
        return "http_unexpected";
    }

    private static void validateSku(String sku) {
        if (sku == null || !sku.matches("[A-Z0-9-]{1,40}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
    }
}
```

Đoạn code minh họa cho lab; map Timer/Counter được khởi tạo một lần ở constructor và chỉ có các outcome trong allowlist. Lưu ý:
- RestClientResponseException cần được bắt trước RestClientException; ResourceAccessException cũng là một dạng RestClientException, nên thứ tự catch có ý nghĩa.
- outcome là danh mục cố định. Không dùng exception message, SKU, raw path, host tùy ý hoặc request ID làm metric tag.
- Không truyền raw provider/client exception vào Observation.error nếu tracing exporter có thể ghi exception message/stack event; ví dụ dùng một lỗi đã sanitize để đánh dấu span, rồi vẫn propagate exception gốc cho caller. Kiểm tra cả HTTP instrumentation do framework/agent tạo và cấu hình redaction ở exporter/collector.
- Observation logical operation được tạo một lần; HTTP observation của RestClient được phát ở transport. Hai spans/measurements có ranh giới khác nhau, không phải duplicate.
- Timer.Sample trong snippet bắt đầu sau validateSku, nên đo phần adapter operation sau input validation đến domain result. Nếu muốn tính cả validation, hãy tạo Observation/Timer trước khi gọi validateSku. HTTP timer do framework instrument sẽ đo HTTP request theo semantics framework.
- Nếu muốn validation lỗi được tính vào operation metric, chuyển validateSku vào sau khi tạo observation; nếu muốn loại invalid caller input khỏi dependency metrics, giữ validation ở ngoài và đo riêng ở ingress.
- Nếu validateSku chạy trước khi Observation được tạo, lỗi input không tạo provider attempt; có thể ghi riêng business validation metric ở tầng API nếu cần.
- Không log exception nguyên bản ở production nếu message có thể chứa URL/query/body; ghi exception class/error code đã phân loại và trace reference an toàn.

### Bài tập 1 — Hoàn thiện adapter

1. Tạo InventoryClient và cấu hình RestClient như trên.
2. Refactor Timer/Counter thành instruments được đăng ký một lần.
3. Thêm configuration properties hoặc constructor config cho base URL/timeouts nếu project yêu cầu.
4. Thêm absolute operation deadline nếu caller cần tổng thời gian giới hạn.
5. Xác minh response body được deserialize và validate trước khi logical outcome là success.

**Điều kiện đạt:** một lần lookup thành công tạo một logical operation success và một HTTP request observation; 503/timeout tạo một terminal logical failure, không tạo nhãn có SKU/raw URI.

## 6. Metrics: attempt, operation, latency và cardinality

Đặt tên metrics theo ranh giới, có đơn vị và outcome cố định.

| Metric | Loại | Labels | Ý nghĩa |
| --- | --- | --- | --- |
| http.client.requests | Timer/summary của framework | method, URI template, status, client name | HTTP attempt ở transport |
| integration.client.operations | Counter | dependency, operation, outcome | Logical operation kết thúc |
| integration.client.operation.duration | Timer | dependency, operation, outcome | Logical duration |
| integration.client.retries | Counter | dependency, operation, reason | Retry attempts nếu bật retry |
| integration.client.inflight | Gauge | dependency, operation | Logical/HTTP calls đang chạy |
| http.client.pool.pending | Gauge nếu transport hỗ trợ | dependency/pool | Chờ pool acquire |
| http.client.pool.active | Gauge nếu transport hỗ trợ | dependency/pool | Connections/streams đang dùng |

http.client.requests là meter phổ biến của Spring/Micrometer nhưng exact tags, name và availability phụ thuộc framework/transport/version. Hãy inspect scrape output. Không tự tạo cùng tên rồi ghi đè semantics framework.

### Cardinality: cái gì được phép làm tag?

**Tốt (bounded):**
- dependency=inventory|payments|catalog;
- operation=stock_lookup|authorize|catalog_search;
- outcome=success|http_429|http_5xx|transport_error|contract_error;
- method=GET|POST;
- status=200|404|429|503 khi framework dùng status tag bounded theo policy.

**Không dùng làm metric tags:**
- SKU, orderId, customerId, tenant ID tùy ý;
- raw URL/query string;
- idempotency key, trace ID, span ID;
- exception message, stack trace, access token;
- request/response body hoặc arbitrary provider error text.

Trace ID có thể xuất hiện trong trace/log context có kiểm soát, nhưng metric label có trace ID tạo gần như một time series cho mỗi request. Không làm vậy.

### Bài tập 2 — Kiểm tra cardinality

Tạo 10.000 SKU khác nhau và chạy lookup trong mock test. Xác nhận số lượng meter time series không tăng theo SKU. Nếu metric uri có raw path, thay URI call thành template và kiểm tra exporter. Nếu cần tra một SKU cụ thể, dùng log/trace đã redact và access-controlled, không thêm SKU vào metrics.

### Tách lỗi provider và lỗi client

- http_5xx, http_429: có HTTP response từ server/gateway.
- transport_error: DNS/TCP/TLS/reset/timeout trước hoặc trong response.
- contract_error: response có thể là 2xx nhưng không hợp lệ theo schema/domain.
- local_rejected: limiter/bulkhead/circuit từ chối trước HTTP.
- cancelled: caller hủy operation.
- fallback: trả kết quả fallback được contract cho phép.

Một HTTP 503 và một DNS timeout không có cùng bằng chứng. Không gán status 503 cho exception chỉ vì provider “có vẻ đang down”.

## 7. Distributed tracing và W3C Trace Context

Tracing trả lời “request này đi qua những thành phần nào và phần nào chậm?”. Với inbound request có trace context, outbound RestClient observation có thể tạo HTTP client span và propagate context tới provider.

### Cấu hình tracing

Với Spring Boot + Micrometer Tracing bridge OTel, inject RestClient.Builder do Boot cấu hình để outbound observation được liên kết với current trace. Export traces qua OTLP collector hoặc exporter phù hợp môi trường.

```text
Incoming request:
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

Outbound HTTP:
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-<new-span-id>-01
```

Trace ID được giữ trong cùng trace; span ID của outbound call mới. Không tự copy inbound traceparent nguyên văn thành outbound header: instrumentation phải tạo child span context đúng chuẩn.

### Tracing không thay thế metrics

- Metrics có counters/histograms cho **toàn bộ traffic** và SLO.
- Traces thường được sampling; trace mẫu giải thích một execution path.
- Không tính error ratio từ traces nếu sampling không bảo đảm đầy đủ.
- Không biến trace ID thành metric label.
- Nếu propagation bị tắt hoặc inbound request không có context, trace có thể bắt đầu mới; xác minh instrumentation và sampling.

### Bài tập 3 — Xác minh trace propagation

1. Gửi một inbound request có W3C traceparent hợp lệ tới Order API.
2. MockWebServer ghi lại outbound request headers.
3. Xác minh outbound request có traceparent cùng trace ID và span ID khác inbound parent span.
4. Xác minh trace backend hiển thị server span → logical integration.inventory.lookup span → HTTP client span (nếu logical observation và transport instrumentation đều được cấu hình).
5. Tắt sampling trong test chỉ khi cần deterministic span assertions; không dùng cấu hình sampling test để suy ra production trace volume.

Không đưa baggage tùy ý từ caller vào provider. Baggage có thể truyền PII/secrets và tạo overhead; chỉ allowlist keys, kiểm soát kích thước và scope propagation.

## 8. Structured logs: đủ điều tra nhưng không rò rỉ

Một event kết thúc operation có thể chứa:

```json
{
  "event": "outbound_operation_completed",
  "dependency": "inventory",
  "operation": "stock_lookup",
  "outcome": "http_503",
  "duration_ms": 742,
  "attempt_count": 1,
  "http_status": 503,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "error_code": "INVENTORY_UNAVAILABLE"
}
```

Fields an toàn trong ví dụ là tên dependency/operation cố định, outcome/error code allowlist, duration và status. Trace ID chỉ được ghi nếu logging policy cho phép và log store có ACL/retention phù hợp. Không ghi:
- Authorization, Cookie, bearer/access/refresh token, client secret;
- raw URI có signed query, SKU/order/customer PII;
- request/response body, payment data, raw exception message;
- toàn bộ headers do provider trả về nếu chưa redact.

### SLF4J structured event mẫu

Với SLF4J 2.x, fluent key-value logging có thể tạo event mà không cần nối raw URL hoặc body:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

final class InventoryOperationLog {
    private static final Logger log =
            LoggerFactory.getLogger(InventoryOperationLog.class);

    void completed(String outcome, long durationMs, int attemptCount) {
        String traceId = MDC.get("traceId");
        log.atInfo()
                .addKeyValue("event", "outbound_operation_completed")
                .addKeyValue("dependency", "inventory")
                .addKeyValue("operation", "stock_lookup")
                .addKeyValue("outcome", outcome)
                .addKeyValue("duration_ms", durationMs)
                .addKeyValue("attempt_count", attemptCount)
                .addKeyValue("trace_id",
                        traceId == null ? "unavailable" : traceId)
                .log("Outbound operation completed");
    }
}
```

Đây là ví dụ SLF4J 2.x; backend logging phải được cấu hình để serialize key-value pairs thành structured JSON. MDC key names tùy tracing bridge/logging configuration, vì vậy xác minh trace ID thực sự được gắn trước khi dựa vào nó. Không log exception message/raw headers ở event này; dùng error code cố định.

### Bài tập 4 — Kiểm tra redaction

Tạo test request có marker nhạy cảm giả lập như Bearer TEST_SECRET_DO_NOT_LOG, cookie giả và query ?signature=TEST_SIGNATURE. Gửi request qua test harness, thu log output và assert các marker **không xuất hiện**. Đồng thời assert có event với dependency, operation, outcome, duration và trace reference phù hợp. Không dùng secret thật.


## 9. MockWebServer test harness

MockWebServer cho phép xếp sẵn response, trì hoãn response, ngắt socket và kiểm tra request mà client thực sự gửi. Dùng nó để kiểm tra adapter mà không gọi provider bên ngoài.

### Khởi tạo fixture

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

class InventoryClientIntegrationTest {
    static final MockWebServer server = new MockWebServer();

    SimpleMeterRegistry meters;
    InventoryClient client;

    @BeforeAll
    static void startServer() throws Exception {
        server.start();
    }

    @AfterAll
    static void stopServer() throws Exception {
        server.shutdown();
    }

    @BeforeEach
    void createClient() {
        meters = new SimpleMeterRegistry();

        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(1));
        factory.setReadTimeout(Duration.ofMillis(300));

        RestClient rest = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .requestFactory(factory)
                .build();

        client = new InventoryClient(
                rest,
                ObservationRegistry.create(),
                meters);
    }

    private double count(String outcome) {
        var counter = meters.find("integration.client.operations")
                .tags("dependency", "inventory",
                      "operation", "stock_lookup",
                      "outcome", outcome)
                .counter();
        return counter == null ? 0.0 : counter.count();
    }
}
```

Đây là harness unit/integration cấp adapter; builder tự tạo trong test không tự chứng minh Micrometer Tracing propagation của Spring Boot. Phần trace propagation cần một Spring application context được auto-configure như mục 12.

### Mỗi test phải tự xếp response

MockWebServer giữ response trong queue. Mỗi test xếp đúng response trước khi gọi adapter; tránh tests chạy song song dùng chung queue nếu không cô lập server instance. Khi test concurrency, dùng server riêng hoặc xác định rõ request sequence.

## 10. Kiểm thử happy path, contract và HTTP errors

### Test 200 + body + request shape

```java
@Test
void returnsValidatedStockAndRecordsSuccess() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"SKU-42","available":12}
                """));

    StockResponse stock = client.lookup("SKU-42");

    assertEquals("SKU-42", stock.sku());
    assertEquals(12, stock.available());
    assertEquals(1.0, count("success"));

    RecordedRequest request =
            server.takeRequest(1, TimeUnit.SECONDS);
    assertNotNull(request);
    assertEquals("GET", request.getMethod());
    assertEquals("/v1/stock/SKU-42", request.getPath());
    assertEquals("application/json",
            request.getHeader("Accept"));
}
```

Test này chứng minh method/path/header và domain response. Thêm assertion cho logical Timer count bằng 1. Đừng chỉ assert status; nếu response có SKU khác hoặc available âm, adapter phải reject.

### Test provider 503

```java
@Test
void recordsProvider5xxSeparatelyFromTransportFailure() {
    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Content-Type", "application/problem+json")
            .setBody("{\"title\":\"Unavailable\"}"));

    assertThrows(RestClientResponseException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("http_5xx"));
    assertEquals(0.0, count("transport_error"));
}
```

503 có HTTP response nên không được ghi như DNS/TCP timeout. Test 429 tương tự và assert outcome http_429; kiểm tra response header Retry-After có thể được đọc ở lớp policy, nhưng baseline chưa retry.

### Test contract mismatch và malformed JSON

```java
@Test
void rejectsMismatchedSku() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"sku\":\"SKU-OTHER\",\"available\":12}"));

    assertThrows(IllegalStateException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("contract_error"));
}

@Test
void malformedJsonIsNotAValidBusinessSuccess() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{"));

    assertThrows(RestClientException.class,
            () -> client.lookup("SKU-42"));

    // Chọn outcome theo exception taxonomy của adapter:
    // converter/JSON parse failure phải được phân loại là contract_error.
}
```

Bài tập: điều chỉnh exception mapping để malformed JSON được phân loại là contract_error, trong khi lỗi cấu hình/client-side khác vẫn có outcome riêng. Không gộp tất cả exception thành provider outage.

### Bài tập 5 — Test cardinality và one-terminal-outcome

- Gửi 100 SKU khác nhau; meter IDs chỉ thay đổi theo dependency/operation/outcome cố định.
- Một lần lookup 503 tạo đúng một terminal logical counter.
- Không có HTTP request nào khi SKU fail validation trước khi adapter gọi RestClient.
- Nếu thêm retry ở bài nâng cao, logical counter chỉ tăng một lần cho cả operation; attempt counter/HTTP observation tăng theo số attempts.

## 11. Kiểm thử timeout, reset, body lifecycle và response size

### Timeout do provider không trả response

```java
@Test
void noResponseBecomesTransportTimeout() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(SocketPolicy.NO_RESPONSE));

    assertThrows(ResourceAccessException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("transport_error"));
}
```

Timeout duration 300 ms trong fixture là ngưỡng test minh họa. Trên CI, scheduler/OS có thể dao động; đặt timeout đủ phân biệt với delay nhưng không quá ngắn. Không assert chính xác elapsed milliseconds bằng một con số tuyệt đối; assert loại lỗi, counter outcome và request đã/không đã được server nhận theo tình huống.

### Connection reset

```java
@Test
void connectionResetIsNotHttp503() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START));

    assertThrows(ResourceAccessException.class,
            () -> client.lookup("SKU-42"));

    assertEquals(1.0, count("transport_error"));
    assertEquals(0.0, count("http_5xx"));
}
```

Socket reset không tạo HTTP response status. Tùy thời điểm reset, server có thể đã nhận request; với POST side effect, không được kết luận remote chưa xử lý chỉ vì client nhận transport exception.

### Response body chậm

Dùng MockWebServer throttle body hoặc delayed response để kiểm tra timeout và body completion. Cần phân biệt:
- delayed headers;
- headers nhanh nhưng body truyền nhỏ giọt;
- body bị disconnect giữa chừng;
- client cancel trước khi body đọc xong.

Với RestClient synchronous, read timeout behavior phụ thuộc request factory. Với WebClient/Reactor Netty, response timeout và publisher timeout có semantics khác; test theo transport thực tế.

### Response size limit

Một DTO nhỏ trong lab có thể đọc trực tiếp bằng message converter, nhưng production cần giới hạn:
- maximum Content-Length nếu header có;
- bytes thực tế đã đọc nếu response chunked/streaming;
- decoded bytes sau giải nén;
- JSON nesting/collection sizes;
- memory buffering/converter limits.

Nếu provider trả body quá lớn, adapter phải fail bằng bounded outcome như response_too_large, close body/connection resources đúng cách và không để heap OOM quyết định policy. Bài tập: thêm response-size cap ở request factory/interceptor hoặc dùng streaming parser có byte counter; test một body vượt cap và xác nhận body được close.

### Test matrix cho transport

| Tình huống | Kết quả mong đợi | Metric outcome |
| --- | --- | --- |
| 200 + schema đúng | Domain success | success |
| 200 + SKU mismatch | Reject response | contract_error |
| 200 + malformed JSON | Converter/contract failure | contract_error |
| 404 | HTTP response, policy-specific | http_4xx |
| 429 + Retry-After | HTTP response, quota signal | http_429 |
| 503 | HTTP response | http_5xx |
| DNS/TCP/TLS failure | Không có HTTP status | transport_error hoặc phase-specific |
| NO_RESPONSE/read timeout | Timeout | transport_error/response_timeout |
| Disconnect during body | Incomplete body | transport_error/response_incomplete |
| Body vượt cap | Reject bounded response | response_too_large |
| Caller cancellation | Local cancellation | cancelled |
| Limiter/bulkhead rejection | Không gửi HTTP | local_rejected |

## 12. Kiểm thử Observation và trace propagation

Unit test dùng ObservationRegistry trống chỉ kiểm tra code path; nó không chứng minh span được export. Cần thêm một test dùng Spring Boot context và tracing bridge để xác minh:
- logical observation có tên cố định;
- RestClient outbound HTTP observation được tạo;
- outbound header có traceparent;
- child span thuộc cùng trace với inbound server span;
- error status/event được ghi cho HTTP failure;
- không có duplicate HTTP spans do custom interceptor trùng instrumentation.

### Kiểm tra bằng MockWebServer

MockWebServer giữ lại request nhận được:

```java
RecordedRequest recorded =
        server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(recorded);
String traceparent = recorded.getHeader("traceparent");
assertNotNull(traceparent);
assertTrue(traceparent.startsWith("00-"));
```

Đây là assertion tối thiểu về header propagation. Test hoàn chỉnh cần parse traceparent theo W3C format, xác minh trace ID/span ID và dùng test span exporter/handler để kiểm tra parent-child relation. Không chỉ kiểm tra header tồn tại: một giá trị malformed hoặc copy nguyên inbound header vẫn có thể pass một assertion quá yếu.

### Test deterministic và sampling

- Trong test, cấu hình sampler deterministic hoặc in-memory span exporter để không phụ thuộc collector.
- Production sampling có thể là probabilistic; không đòi hỏi mọi request đều có trace được lưu.
- Metrics vẫn phải ghi đầy đủ, kể cả trace bị sampling drop.
- Kiểm tra logs không chứa raw body/secret khi tracing lỗi.
- Nếu framework đã tự instrument RestClient, không thêm một tracing interceptor tạo HTTP span thứ hai.


## 13. Prometheus queries, dashboard và alert rules

Metrics phải giúp người trực trả lời ba câu hỏi: logical operations có thành công không, attempts bị lỗi ở đâu, và client/provider có cạn tài nguyên không?

Tên metric trong ví dụ là custom names của lab. Với HTTP client framework, hãy thay bằng tên/tags thực tế được export ở phiên bản đang chạy.

### Query 1 — Logical operation error ratio

```promql
sum by (dependency, operation) (
  rate(integration_client_operations_total{
    outcome!="success"
  }[5m])
)
/
sum by (dependency, operation) (
  rate(integration_client_operations_total[5m])
)
```

Query cần có volume gate và xử lý mẫu số bằng 0/no data. Nếu fallback, cancelled, local_rejected được tính là lỗi hay không phải được xác định theo SLI/business eligibility; không loại chúng chỉ để làm đẹp tỷ lệ.

### Query 2 — HTTP 5xx ratio ở transport

```promql
sum by (client_name, uri) (
  rate(http_client_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (client_name, uri) (
  rate(http_client_requests_seconds_count[5m])
)
```

Tên http_client_requests_seconds_count là ví dụ Prometheus naming convention cho Timer. Spring/Micrometer có thể export metric/tags khác nhau. Dùng /actuator/prometheus để kiểm tra trước khi copy query; không giả định uri tag là raw path hay route template nếu chưa xác minh.

### Query 3 — p95 latency

```promql
histogram_quantile(
  0.95,
  sum by (le, client_name, uri) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Phải cộng histogram buckets trước khi tính quantile. Không lấy trung bình p95 của các pods. So sánh với timeout/SLO phù hợp operation; p95 success latency cần được xem cùng timeout/error/drop fraction vì timed-out requests có thể không xuất hiện như completed latency samples.

### Query 4 — Retry amplification

```promql
sum by (dependency, operation) (
  rate(integration_client_retries_total[5m])
)
/
sum by (dependency, operation) (
  rate(integration_client_operations_total[5m])
)
```

Đây là retries trên logical operations theo metric contract của lab. Nếu cần attempts per operation, tử số phải là tất cả attempts, bao gồm initial + retry, còn mẫu số là logical operations cùng cohort. Không trộn retry count với HTTP attempts count mà không hiểu semantics.

### Dashboard panels

| Panel | Visualization | Điều cần nhìn |
| --- | --- | --- |
| Logical operation volume | Rate | success, http_429, http_5xx, transport, contract |
| Logical error ratio | Time series | Error ratio + request volume gate |
| HTTP status distribution | Stacked rate | 2xx/4xx/429/5xx |
| Latency | p50/p95/p99 | Logical duration và HTTP attempt duration riêng |
| Retry amplification | Ratio + count | Attempts/operation, retry budget denied |
| Connection pool | Active/pending/idle | Acquire wait, saturation |
| Circuit breaker | State timeline | CLOSED/OPEN/HALF_OPEN |
| Rate limiter | Granted/rejected | Quota pressure theo dependency |
| Tracing | Exemplars/trace links | Sampled slow/error paths |
| Business state | Gauge/age histogram | UNKNOWN backlog, reconciliation age |

### Alert rules minh họa

```yaml
groups:
  - name: inventory-client
    rules:
      - alert: InventoryClientHighLogicalErrorRate
        expr: |
          (
            sum(rate(integration_client_operations_total{
              dependency="inventory",
              outcome=~"http_5xx|transport_error|contract_error"
            }[5m]))
            /
            sum(rate(integration_client_operations_total{
              dependency="inventory"
            }[5m]))
          ) > 0.02
          and
          sum(rate(integration_client_operations_total{
            dependency="inventory"
          }[5m])) > 1
        for: 5m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: Inventory client logical errors are elevated
          runbook: https://runbooks.example/inventory-client

      - alert: InventoryClientRetryAmplification
        expr: |
          (
            sum(rate(integration_client_retries_total{
              dependency="inventory"
            }[5m]))
            /
            sum(rate(integration_client_operations_total{
              dependency="inventory"
            }[5m]))
          ) > 0.25
        for: 10m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: Inventory retry rate is elevated
```

Ngưỡng 2%, 1 op/s, retry 0,25 và for windows chỉ là ví dụ. Cần xác định SLO, traffic eligibility, low-traffic behavior, multi-window burn rate và owner thực. Alert trên không thay telemetry-health alert; nếu exporter/scrape biến mất, expression có thể no data chứ không phải zero errors.

### Bài tập 6 — Tạo dashboard và alert

1. Xuất Prometheus metrics từ test/staging app.
2. Kiểm tra tên metric và labels thật.
3. Tạo panels logical operations, HTTP attempts, p95/p99, status, retries, pool và circuit state.
4. Bơm một chuỗi response 200 → 503 → 429 trong test namespace.
5. Xác minh dashboard thể hiện status/operation outcome đúng và alert chỉ firing khi đủ volume/time gate.
6. Tắt scraper/exporter test và xác minh có cảnh báo telemetry riêng hoặc dashboard thể hiện No data.

## 14. Quy trình chẩn đoán: từ triệu chứng tới nguyên nhân

Khi Inventory lookup chậm hoặc lỗi, không tăng timeout/retry trước khi xác định phase. Dùng bảng sau để chuyển từ symptom sang evidence.

| Triệu chứng | Bằng chứng cần xem | Khả năng nguyên nhân | Hành động đầu tiên |
| --- | --- | --- | --- |
| HTTP 503 tăng | status, provider request IDs, provider health | Provider/origin/proxy unavailable | Giảm optional traffic, retry policy bounded, liên hệ provider |
| HTTP 429 tăng | Retry-After, quota scope, account | Vượt quota/rate | Giảm rate đúng account, honor Retry-After |
| Transport timeout, không status | DNS/connect/TLS/read phase, socket metrics | Network, provider không trả lời hoặc client timeout | Phân phase; không gán HTTP 5xx |
| Pool pending tăng | active/max/pending, response duration, stream close | Pool exhaustion/leak/slow downstream | Inspect body lifecycle, concurrency, admission |
| p95 tăng nhưng 5xx thấp | timeouts, slow-call rate, body size, pool | Slow provider hoặc client-side queue | Xem logical vs attempt latency |
| CPU/GC tăng | allocations, JSON size, logging, compression | Decode/buffering/serialization pressure | Profile payload/allocations; cap/stream |
| Trace bị đứt | traceparent inbound/outbound, instrumentation | Builder không được auto-configure, context lost | Inject Boot builder, test propagation |
| Metrics cardinality tăng | label values, URI tags | Raw path/ID/exception labels | Remove high-cardinality tags |
| HTTP 200 nhưng business fail | response schema, SKU/account match | Contract drift/wrong data | Count contract_error, quarantine invalid response |
| Metrics biến mất | scrape target, exporter health, rule evaluation | Telemetry pipeline outage | Alert riêng cho no data; không coi là zero failures |

### Decision tree nhanh

```mermaid
flowchart TD
    A["Alert: inventory lookup failures/latency"] --> B{"Có HTTP response?"}
    B -->|Có| C{"Status nào?"}
    C -->|429| R["Kiểm tra quota + Retry-After; giảm admission"]
    C -->|5xx| S["Kiểm tra provider/proxy; breaker + bounded retry"]
    C -->|2xx| V["Kiểm tra body/schema/business validation"]
    C -->|4xx| Q["Kiểm tra caller/credential/route contract"]
    B -->|Không| D{"Phase nào?"}
    D -->|DNS/TCP/TLS| N["Kiểm tra resolver, egress, certificate/trust"]
    D -->|Pool acquire| P["Kiểm tra active/pending, concurrency, leaks"]
    D -->|Response/read| T["Kiểm tra provider latency, body size, read timeout"]
    D -->|Unknown| O["Dùng traces + transport metrics; giữ error class unknown"]
    R --> Z["Xác nhận goodput, pool và quota phục hồi"]
    S --> Z
    V --> Z
    Q --> Z
    N --> Z
    P --> Z
    T --> Z
    O --> Z
```

### Runbook khi provider chậm

1. Xác định dependency, operation, environment và region.
2. So sánh logical operations với HTTP attempts; xác định retries/operation.
3. Tách 429/5xx khỏi transport errors; tìm phase timeout nếu có.
4. Kiểm tra pool active/pending, request/response bytes, CPU/GC và in-flight.
5. Mở trace mẫu slow/error; so sánh logical span với HTTP client span.
6. Kiểm tra release/cancel/body consumption, retry owner, deadline và provider quota.
7. Mitigate theo contract: giảm admission, shed optional calls, breaker, cache stale nếu cho phép.
8. Với write UNKNOWN, reconcile bằng operation/idempotency key; không tạo side effect mới.
9. Xác nhận phục hồi bằng goodput, latency, queue/pool, error ratio và business backlog.

## 15. Thử nghiệm fault injection theo từng lớp

Chạy các thử nghiệm trong test namespace với MockWebServer, không trên provider thật.

| Run | Fault | Tín hiệu phải thay đổi | Điều không được xảy ra |
| --- | --- | --- | --- |
| F0 | Happy path 200 | success + HTTP 2xx | Không có duplicate observation |
| F1 | 429 | http_429 + Retry-After visible | Retry ngay bất chấp header |
| F2 | 503 | http_5xx | Ghi thành transport timeout |
| F3 | NO_RESPONSE | transport timeout | Gán status giả |
| F4 | Disconnect during body | incomplete response | Parse body partial thành success |
| F5 | Malformed JSON | contract/client conversion error | Logical success |
| F6 | SKU mismatch | contract_error | Log body đầy đủ |
| F7 | Oversized body | response_too_large | OOM do unbounded buffering |
| F8 | Slow body | full-body/operation latency tăng | Đo headers rồi gọi response complete |
| F9 | Trace context | traceparent child span | Copy nguyên parent span id |
| F10 | 10k distinct SKU | Metric series ổn định | Series tăng theo SKU |
| F11 | Exporter down | telemetry alert/no data | No data được coi là zero failures |

### Chạy theo trình tự

- Bắt đầu F0 để xác nhận harness và baseline.
- Mỗi lần chỉ bật một fault, giữ nguyên request mix/timeout để so sánh.
- Thu cả metrics và traces; kiểm tra structured logs bằng secret marker giả.
- Sau mỗi fault, gửi một request hợp lệ qua cùng client để xác minh pool/buffers được giải phóng.
- Chạy lại test suite sau khi thêm retry/rate limiter/circuit breaker; kiểm tra attempt count và logical count riêng.
- Ghi lại môi trường, dependency versions, test fixture, timeout, sample count và giới hạn.

### Bài tập 7 — So sánh hai lần đo

Chạy 100 lookup liên tiếp:
- Run A: provider luôn trả 200 trong 20 ms.
- Run B: 90% trả 200 trong 20 ms, 10% trả 503; baseline không retry.

So sánh:
- logical operations = 100 trong cả hai run;
- HTTP attempts = 100 trong cả hai run;
- success/error counters;
- p50/p95/p99 latency;
- trace spans có status/error đúng;
- provider 5xx ratio và logical error ratio.

Sau đó bật retry tối đa một lần cho 503 trong test-only adapter. Run C có thể tạo nhiều hơn 100 HTTP attempts nhưng vẫn chỉ 100 logical operations. Đánh giá xem goodput tăng bao nhiêu, latency/deadline ra sao và attempts/operation có vượt retry budget không.

## 16. Bài chẩn đoán tổng hợp: p99 tăng, 5xx thấp, pool pending cao

Giả sử dashboard test/staging hiển thị:

| Tín hiệu | Baseline | Khi sự cố |
| --- | ---: | ---: |
| Logical operations/s | 80 | 80 |
| HTTP 5xx ratio | 0,2% | 0,3% |
| Client timeout ratio | 0,1% | 4,0% |
| Logical p95 | 180 ms | 1.400 ms |
| Pool active | 20/80 | 80/80 |
| Pool pending | 0 | 140 |
| Average attempts/operation | 1,00 | 1,00 |
| Response size p95 | 16 KiB | 1 MiB |
| Client CPU | 35% | 88% |
| GC pause p95 | 8 ms | 90 ms |

### Câu hỏi

1. Vì sao 5xx ratio gần như không đổi nhưng user-visible failure tăng?
2. Bằng chứng nào cho thấy client/pool hoặc response processing đang là bottleneck?
3. Trace cần xem span nào để tách pool wait, HTTP response và body processing?
4. Có nên tăng max connections từ 80 lên 500 ngay không?
5. Có nên retry timeout để tăng success ratio không?
6. Thử nghiệm tiếp theo nào giúp cô lập response size khỏi concurrency?
7. Metric nào cần thêm nếu framework không xuất pool acquire wait?
8. Làm sao xác nhận một lần response body lớn không giữ connection sau khi caller cancel?

### Hướng phân tích

- 5xx là response status; client timeout có thể xảy ra mà không có HTTP status, nên 5xx không phản ánh toàn bộ failure.
- Pool active chạm max và pending tăng cho thấy admission/connection resource bị bão hòa; response size/CPU/GC tăng gợi ý body processing đang kéo dài occupancy.
- Trace phải có logical operation và HTTP client span; nếu transport không instrument pool phase, bổ sung transport metrics/logical timers hoặc custom observation phase.
- Không tăng pool vô hạn: provider có thể không xử lý được thêm tải và client có thể đẩy nhiều requests vào upstream.
- Retry timeout có thể khuếch đại tải, đặc biệt khi operation giữ connection lâu hoặc POST side effect.
- Chạy size sweep giữ RPS/concurrency cố định; sau đó concurrency sweep giữ response size cố định.
- Thêm pool active/idle/pending/acquire timeout metrics nếu transport hỗ trợ; nếu không, đo admission semaphore và request lifecycle.
- Sau cancellation, kiểm tra stream close, pool pending giảm, active connection được reuse hoặc đóng theo policy, rồi gửi request hợp lệ qua cùng client.


## 17. Mở rộng cùng WebClient và JDK HttpClient

Bài lab chính dùng RestClient để đơn giản hóa synchronous flow. Khi dùng transport khác, giữ nguyên **contract, metric taxonomy, trace boundaries và test scenarios**; thay phần request execution và transport-specific metrics.

### WebClient

Inject WebClient.Builder từ Spring Boot để nhận observation customizers:

```java
@Configuration
class InventoryReactiveConfiguration {
    @Bean
    WebClient inventoryWebClient(
            WebClient.Builder builder,
            InventoryProperties properties) {
        return builder
                .baseUrl(properties.baseUrl().toString())
                .build();
    }
}
```

Một GET reactive có thể được viết:

```java
Mono<StockResponse> lookupReactive(
        WebClient client, String sku) {
    return client.get()
            .uri("/v1/stock/{sku}", sku)
            .retrieve()
            .bodyToMono(StockResponse.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Empty inventory body")))
            .timeout(Duration.ofSeconds(2))
            .filter(body -> sku.equals(body.sku())
                    && body.available() != null
                    && body.available() >= 0)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Invalid inventory contract")));
}
```

- Boot-configured WebClient có thể tạo HTTP observations/tracing khi observation registry và tracing bridge được bật.
- Timeout ở publisher không tự phân biệt pool acquire, connect, response headers và body read; kết hợp Reactor Netty transport metrics.
- Nếu dùng DataBuffer streaming, release buffers đúng cách và giữ resource permits tới khi body complete/cancel cleanup.
- Không gọi block() trên Netty event loop.
- Không thêm một filter tạo duplicate spans nếu framework/agent đã instrument.

### JDK HttpClient

JDK HttpClient cung cấp transport và async execution. Với raw JDK client, không mặc định có cùng Micrometer HTTP observations như Spring RestClient/WebClient; cần xác minh Java agent/instrumentation hoặc tự instrument boundary phù hợp.

```java
HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .version(HttpClient.Version.HTTP_2)
        .build();

URI uri = UriComponentsBuilder.fromUriString(baseUrl)
        .pathSegment("v1", "stock", sku)
        .build()
        .encode()
        .toUri();

HttpRequest request = HttpRequest.newBuilder()
        .uri(uri)
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = transport.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Đoạn code chỉ minh họa synchronous transport; thêm import org.springframework.web.util.UriComponentsBuilder để xây URI theo path segments và encode SKU an toàn. Production nên dùng body handler có giới hạn phù hợp response size; ofString materializes body. HttpRequest timeout không thay thế absolute logical deadline qua retries/backoff. Nếu dùng raw JDK client, bổ sung logical Observation/Timer, outcome classification, W3C propagation bằng instrumentation đã kiểm chứng, và tests tương tự MockWebServer.

### So sánh instrumentation boundaries

| Client | HTTP instrumentation | Transport metrics | Điều cần xác minh |
| --- | --- | --- | --- |
| Spring RestClient | Spring/Micrometer observation khi builder được cấu hình | Phụ thuộc request factory | URI template, status, duration, traceparent |
| Spring WebClient | Spring/Micrometer observation khi builder được cấu hình | Reactor Netty có metrics nếu bật | Pool acquire, active/pending, response/body semantics |
| Raw JDK HttpClient | Cần instrumentation/agent hoặc custom observation | Tự thu hoặc agent/transport telemetry | HTTP spans, propagation, full-body timing |

Không so sánh performance giữa ba client bằng một lần chạy nếu connection pool, HTTP version, TLS, response body handling, concurrency và timeout khác nhau. Đây là bài observability/testing; mọi benchmark cần workload manifest riêng.

## 18. Nhiệm vụ cuối, rubric và đáp án chẩn đoán

### Nhiệm vụ cuối — Hoàn thiện một client có thể vận hành

Hoàn thành các deliverables sau trong project lab:

| Deliverable | Nội dung | Bằng chứng |
| --- | --- | --- |
| D1 — Adapter | InventoryClient gọi đúng URI template, timeout và validate body | Unit/integration tests |
| D2 — Metrics | Attempt vs logical operation, fixed outcomes, latency histogram | Prometheus scrape output |
| D3 — Tracing | Inbound → logical operation → outbound HTTP child span | Trace screenshot/exported span test |
| D4 — Logs | Structured event có outcome/latency/trace ref; redacted secrets | Captured log + redaction test |
| D5 — Fault tests | 200/404/429/503/timeout/reset/malformed/oversized | JUnit test report |
| D6 — Dashboard | Volume, errors, p95/p99, retries, pool, circuit | Dashboard export/image |
| D7 — Runbook | Symptom → evidence → safe mitigation → recovery | Runbook markdown |
| D8 — Diagnosis | Phân tích case p99 tăng/pool pending cao | One-page incident note |

### Rubric chấm điểm

| Tiêu chí | Điểm | Mức đạt |
| --- | ---: | --- |
| Contract/adapter correctness | 15 | URI template, status, schema, timeout đúng |
| Metrics taxonomy/cardinality | 20 | Attempt/logical tách biệt; labels bounded; không đếm đôi |
| Trace propagation | 15 | W3C trace context và parent-child spans được xác minh |
| Log privacy | 10 | Không lộ token/body/PII; event đủ điều tra |
| Fault-injection tests | 20 | HTTP/transport/contract/cancellation tests có assertion |
| Dashboard/alerts | 10 | Query đúng metric thực, volume gate/no-data policy |
| Runbook/diagnosis | 10 | Có phase diagnosis, mitigation và recovery checks |
| **Tổng** | **100** | |

**Điều kiện không đạt bất kể điểm số:** metrics chứa credential/PII/raw IDs; một HTTP timeout bị gán status 503 giả; response malformed được tính success; hoặc retry write tạo idempotency key mới khi outcome cũ chưa rõ.

### Đáp án cho case chẩn đoán ở mục 16

1. HTTP 5xx chỉ đếm responses có status 5xx. Nhiều client timeouts không nhận response nên không tăng 5xx; user-visible failures vẫn tăng.
2. Pool active đạt 80/80, pending 140, timeout tăng, response size p95 tăng từ 16 KiB lên 1 MiB và CPU/GC tăng. Đây là dấu hiệu queue/pool occupancy kết hợp body processing.
3. Xem logical operation span và outbound HTTP client span; nếu pool phase không được instrument, thêm transport pool metrics hoặc custom acquire timing. So sánh time-to-headers với full-body completion.
4. Không tăng connections ngay. Trước tiên xác minh provider capacity, pool lifecycle, concurrency, response body size và client CPU/GC; tăng pool có thể đẩy thêm tải vào provider.
5. Không retry timeout theo mặc định. Nó có thể khuếch đại tải và không an toàn cho write operations. Retry chỉ khi transient, safe, còn deadline/budget và được limiter/circuit cho phép.
6. Giữ RPS/concurrency cố định rồi thay response sizes 16 KiB/256 KiB/1 MiB; sau đó giữ size cố định rồi thay concurrency. Mỗi run phải ghi planned/started/completed.
7. Pool active/idle/pending/acquire timeout, request in-flight, body bytes, response read duration, cancellation/release metrics. Nếu transport không xuất pool metrics, instrument semaphore/admission lifecycle.
8. Sau cancel, assert publisher/stream đã kết thúc, buffers released, pool pending giảm và một request hợp lệ kế tiếp hoàn thành qua cùng client. Kiểm tra không còn futures/subscriptions chạy nền.

### Bài tập mở rộng

**A. Retry có quan sát:** thêm tối đa một retry cho GET khi nhận 503; không retry 401/403/TLS trust/contract errors. Ghi attempt outcomes riêng, logical operation một terminal outcome, backoff và deadline.

**B. Retry-After:** test delay-seconds và HTTP-date; nếu wait lớn hơn remaining deadline thì không retry đồng bộ. Không retry sớm hơn minimum delay provider yêu cầu.

**C. Circuit breaker:** thêm CLOSED/OPEN/HALF_OPEN; test failure threshold, minimum calls, permitted probes và fail-fast khi OPEN. Local limiter rejection không được tính provider failure.

**D. Rate limit:** thêm token bucket theo dependency/account; test burst, refill và nhiều replicas. Chứng minh per-process quota không vượt global quota khi nhân replicas.

**E. Trace exemplar:** nếu registry/exporter hỗ trợ exemplars, liên kết một histogram bucket với trace mẫu mà không đưa trace ID vào metric label.

## 19. Checklist nghiệm thu và tài liệu tham khảo

### Checklist nghiệm thu

- [ ] Adapter dùng URI template và một RestClient/WebClient được reuse.
- [ ] HTTP transport observation và logical operation observation có boundaries riêng.
- [ ] HTTP attempt count không bị nhầm với logical operation count.
- [ ] Outcome taxonomy tách HTTP status, transport error, contract error, cancellation và local rejection.
- [ ] Metrics tags chỉ dùng dependency/operation/outcome allowlist; không có SKU, user ID, raw URI, trace ID hay exception message.
- [ ] Timer/histogram đo đúng boundary và được đọc cùng error/timeout fractions.
- [ ] W3C traceparent được propagate; outbound span là child span, không copy nguyên parent span ID.
- [ ] Trace sampling không được dùng làm mẫu số SLO.
- [ ] Structured logs có error code, duration, dependency/operation và trace reference được kiểm soát.
- [ ] Authorization, Cookie, tokens, signed query, request/response bodies và PII không xuất hiện trong logs.
- [ ] MockWebServer tests cover 200, 4xx/429, 503, timeout, reset, malformed JSON và body incomplete.
- [ ] Response size caps/decoded byte limits được enforce cho payload lớn.
- [ ] Cancellation/stream cleanup giải phóng body/buffers/pool permits.
- [ ] PromQL dùng metric names/tags đã xác minh từ scrape output.
- [ ] Histogram buckets được aggregate trước histogram_quantile.
- [ ] Alerts có volume gate, sustained window, owner/runbook và telemetry no-data alert.
- [ ] Runbook phân biệt provider status, DNS/TCP/TLS, pool acquire, response/body và contract validation.
- [ ] Sau fault injection, một request hợp lệ tiếp theo thành công và metrics/traces không duplicate.
- [ ] Nếu bật retries, có retry owner, attempt cap, deadline, budget, jitter và idempotency/reconciliation policy.

### Tài liệu tham khảo

- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer meters, metric export và histogram configuration.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Micrometer Tracing, sampling và context propagation.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html) — Observation API và instrumentation boundaries.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient builder, request factories và response handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client và body handling.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — Observation lifecycle, conventions và handlers.
- [Micrometer — Metrics](https://docs.micrometer.io/micrometer/reference/concepts.html) — counters, timers, tags và cardinality.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — trace context propagation giữa services.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — traceparent/tracestate wire format.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/) — HTTP client spans/metrics attributes.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — buckets, quantiles và aggregation.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, increase, histogram_quantile và absent functions.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — rule expressions, for, labels và annotations.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — HTTP fixtures, delayed responses và socket policies.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — WebClient transport, connection pool và metrics.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP transport, timeout và asynchronous requests.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — latency, traffic, errors và saturation.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — SLO-based alerting và error budget.
