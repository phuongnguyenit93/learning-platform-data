# Thu thập application log, container log và mã tương quan

## Mục tiêu học tập

Một kiểm thử tích hợp gửi `POST /api/orders` và mong nhận `201 Created`. Trên CI, test đôi lúc trả `503`, nhưng chỉ hiện một dòng: “expected 201 but was 503”. Log của Spring Boot ghi “Upstream timeout”; PostgreSQL Testcontainers có một transaction bị rollback; Kafka broker vẫn nhận thông điệp của lần thử trước. Không có cách ghép những dòng này lại, cả nhóm mất nhiều giờ suy đoán liệu lỗi nằm ở API, database, broker hay fixture của test khác.

Bài **Thu thập application log, container log và mã tương quan** thuộc chương **Assertion và bằng chứng** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi module là thiết kế **kiểm thử tích hợp** xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Trọng tâm ở đây không phải viết thêm một câu lệnh `logger.info(...)` cho đủ, mà là **thiết kế luồng bằng chứng**: phát sinh dấu vết có cấu trúc, đặt mã tương quan xuyên suốt ranh giới, thu log đúng nguồn, kiểm assertions trên state/contract, đính kèm diagnostics khi thất bại, bảo vệ dữ liệu nhạy cảm và dọn tài nguyên thu thập sau test.

Sau bài học, bạn có thể:

1. Phân biệt **application log**, **container log**, **request journal**, **trace**, **metrics**, **database state** và **assertion evidence**; biết nguồn nào chứng minh được điều gì.
2. Thiết kế mã `correlationId`/`requestId`, `traceId`/`spanId`, `jobId`/`eventId` với scope/format rõ, không trộn identity của các hệ thống.
3. Sinh hoặc chuẩn hóa mã tương quan ở API boundary, đưa vào response và MDC một cách an toàn.
4. Truyền context qua HTTP outbound, `@Async`/executor và Kafka listener; xóa/khôi phục MDC trong `finally` để không rò giữa các requests.
5. Thu log từ Spring Boot bằng `OutputCaptureExtension` hoặc Logback test appender; thu log PostgreSQL/Kafka/MinIO từ Testcontainers đúng lifecycle.
6. Dùng WireMock request journal và SQL/job state làm bằng chứng đối chiếu, tránh dựa vào raw log text dễ đổi.
7. Xây dựng failure timeline từ nhiều nguồn theo correlation IDs dù đồng hồ mỗi process có thể chênh lệch.
8. Thiết kế test thành công và thất bại, giới hạn kích thước, redact secrets/PII, và lưu CI artifact chỉ khi cần.
9. Tránh flaky tests do global appender, async log, container startup, background messages, test parallelism hoặc thread reuse.
10. Lập checklist để đảm bảo một regression trong CI cung cấp đủ thông tin chẩn đoán mà không “log thành công” thay cho tính đúng đắn nghiệp vụ.

## 1. Assertion và bằng chứng không đồng nghĩa

Một **assertion** trả lời: hành vi quan sát được có phù hợp hợp đồng không? Một **bằng chứng** giúp giải thích nguyên nhân khi assertion không đạt.

| Nguồn | Có thể xác minh | Không tự chứng minh |
| --- | --- | --- |
| HTTP response | Status, headers, response body, API error code | Database đã commit, consumer xử lý xong |
| PostgreSQL row/query | Trạng thái dữ liệu đã đọc được theo transaction | Kafka đã nhận event hoặc HTTP client đã đóng stream |
| Application log | Code path, exception, attempt, correlation context | Transaction cuối cùng có commit hay không |
| Testcontainers log | PostgreSQL/Kafka/MinIO startup, lỗi server, warnings | Log từ JVM ứng dụng (trừ khi được gửi riêng) |
| WireMock request journal | HTTP request thực đã tới mock server, headers/body | Business transaction trong ứng dụng đã commit |
| Kafka consumer observation | Event được broker/consumer quan sát theo offset/group | Side effect của consumer đã commit đúng một lần |
| Distributed trace | Span/dependency/timeline theo instrumentation | Một assertion nghiệp vụ đúng nếu thiếu kiểm database/output |
| Metrics | Số lỗi, duration, queue/connection saturation | Nguyên nhân chính xác của từng business event |
| JUnit failure + attachments | Test case, fixture, observed/expected, log snippet | Mọi log trong hệ thống đều thuộc đúng test |

**Nguyên tắc:** Test vẫn phải assert **trạng thái có thẩm quyền** như HTTP contract, DB committed row, output bytes hoặc event logical ID. Log là **bằng chứng chẩn đoán** và đôi khi là contract riêng (audit/security logging), nhưng không được lấy “có dòng success” để thay thế kiểm DB commit.

### Một ví dụ thiếu và đủ

~~~java
// Thiếu bằng chứng: request trả lỗi nhưng không biết
// lỗi ở đâu hoặc event nào đã được gửi.
assertThat(response.statusCode()).isEqualTo(201);

// Tốt hơn: khi fail, report có test-run ID, correlationId,
// HTTP status + sanitized body, jobId, DB state,
// downstream request journal và container log excerpt.
assertThat(response.statusCode())
    .as("run=%s correlation=%s operation=%s",
        runId, correlationId, operationId)
    .isEqualTo(201);
~~~

Đừng đưa raw credentials, JWT, full customer payload hoặc full URL có secret token vào `as(...)`; nếu failure report được lưu trong CI, nó có thể được đọc rộng hơn runtime production logs.

## 2. Các lớp bằng chứng của một kiểm thử tích hợp

Bài dùng ví dụ **Order Placement Service**:

1. Client gửi `POST /api/orders` với `X-Correlation-ID` và `Idempotency-Key`.
2. Spring MVC xác thực, tạo transaction PostgreSQL, lưu order và outbox.
3. Service gọi HTTP Inventory Provider để xác minh tồn kho, hoặc nhận callback bên ngoài.
4. Outbox relay publish Kafka `OrderPlaced` sau commit.
5. Consumer cập nhật projection/index gửi thông báo; một worker có thể chạy bất đồng bộ.
6. Test xác minh HTTP, row DB, Kafka/projection và cleanup.

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant A as Spring Boot API
    participant D as PostgreSQL Testcontainer
    participant H as Inventory HTTP Mock
    participant K as Kafka Testcontainer
    participant C as Order Projection Consumer
    T->>A: POST /orders X-Correlation-ID=cid-...
    A->>D: INSERT order + outbox transaction
    A->>H: GET /inventory X-Correlation-ID=cid-...
    H-->>A: 200 / 503
    A->>D: COMMIT or ROLLBACK
    A-->>T: HTTP result + correlation header
    A->>K: Publish event with correlation header
    K-->>C: Deliver event
    C->>D: Update projection
    T->>D: Await committed projection by operationId
    Note over T,K: On failure: snapshot app/container logs and request journal
~~~

**Quan trọng:** Sơ đồ mô tả một use case có cả HTTP, database và messaging. Thứ tự gọi Inventory/transaction và thời điểm outbox relay phụ thuộc kiến trúc thật; không nên giữ một DB transaction dài trong lúc HTTP đối tác bị chậm nếu không cần thiết. Các assertions phải căn cứ vào giao dịch/luồng của dự án, không suy ra từ sơ đồ minh họa.

### Hai loại định danh

- **Định danh nghiệp vụ**: `orderId`, `operationId`, `eventId`/`jobId` — gắn với dữ liệu bền vững, phục vụ idempotency và query state.
- **Định danh quan sát**: `correlationId`, `traceId`, `spanId`, `testRunId` — gắn với chuỗi xử lý/diagnostics; có thể không bền qua retries nếu hệ thống thiết kế khác.

Nên có **cả hai**, không dùng correlation ID thay unique key nghiệp vụ hoặc sử dụng raw user ID/PII làm correlation ID.

## 3. Mục tiêu của một gói bằng chứng khi test thất bại

Một failure package tối thiểu nên trả lời:

| Câu hỏi | Trường/bằng chứng |
| --- | --- |
| Test nào, chạy khi nào? | Test class/method, run ID, commit revision |
| Request nào? | `correlationId`, operation ID, HTTP method/path sanitized |
| Expected khác actual ở đâu? | HTTP status, DB state, event/output invariant |
| App đi qua bước nào? | Application log entries theo correlation/operation ID |
| Dependency nào có vấn đề? | Container logs, WireMock journal, broker/database error |
| Lỗi xảy ra trước hay sau commit? | DB row/outbox state, transaction trace/event stage |
| Có retry/redelivery? | Attempt count, event ID, retry reason, consumer state |
| Mọi công việc đã hoàn tất? | Worker future/probe, Kafka projection, active transaction |
| Có nhiễm từ test khác? | Per-test namespaces, distinct IDs, timestamps |
| Có dữ liệu nhạy cảm bị thu không? | Redaction/allowlist fields và retention policy |

Một file log lớn không được gắn correlation ID có thể cung cấp ít thông tin hơn mười dòng được chọn đúng scope. Việc **thu càng nhiều càng tốt** còn gây nhiễu và rò dữ liệu; thiết kế evidence phải ưu tiên **đúng nguồn, đúng ID, đúng cửa sổ thời gian và đúng ranh giới truy cập**.

## 4. Mô hình định danh: correlationId, traceId, spanId, requestId

| Định danh | Phạm vi | Sinh ở đâu | Truyền thế nào |
| --- | --- | --- | --- |
| `correlationId` | Một logical request/chuỗi nghiệp vụ liên quan | API gateway hoặc service đầu vào | HTTP header, MDC, event header |
| `requestId` | Một HTTP hop/attempt | Server/gateway hiện tại | Header phản hồi/log; có thể khác từng retry |
| `traceId` | Một distributed trace theo tracing instrumentation | Tracing SDK/instrumentation | W3C `traceparent` hoặc context headers |
| `spanId` | Một operation/span trong trace | Tracing instrumentation | Span context của hop |
| `operationId` | Một command nghiệp vụ, thường bền qua retry | Business/application layer | DB unique key, event payload/headers |
| `eventId` | Một message logical/event | Producer/outbox | Kafka record headers/payload |
| `jobId` | Một background task bền vững | Job store | DB, scheduler, retry logs |
| `testRunId` | Một lượt CI/test suite | Test harness | Prefix fixture, report metadata |

Một hệ thống có thể sử dụng trace ID làm mã tương quan nếu tracing là nguồn chuẩn, nhưng **không tự động coi hai giá trị luôn giống nhau**. `traceparent` có cấu trúc/version/validation riêng; không tự nhận một UUID tùy ý làm valid W3C trace ID.

### Ví dụ log có liên kết

~~~json
{
  "timestamp": "2026-12-12T08:15:21.320Z",
  "level": "WARN",
  "service": "order-api",
  "event": "inventory.lookup.failed",
  "correlationId": "9f2d1e6a-0c98-4545-a204-73b51caba9d4",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "operationId": "sample-op-001",
  "dependency": "inventory-service",
  "errorCode": "UPSTREAM_TIMEOUT",
  "attempt": 2
}
~~~

Đây là **ví dụ JSON log**, không phải một payload được Testcontainers tạo sẵn. Log không nên chứa JWT, credit card, access key hay response body chứa dữ liệu khách hàng. Khi log `operationId`/`orderId`, cần đánh giá có phải định danh nhạy cảm hoặc có thể tra ngược ra người dùng hay không.

## 5. Quy tắc thiết kế correlation ID tại API boundary

Một HTTP client có thể gửi:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
X-Correlation-ID: 9f2d1e6a-0c98-4545-a204-73b51caba9d4
Content-Type: application/json
Idempotency-Key: order-cmd-abc123

{"sku":"SKU-42","quantity":1}
~~~

Ứng dụng nên:

1. Chấp nhận ID từ **nguồn đáng tin theo policy**; với public clients, validate format/length trước khi echo hoặc đưa vào log.
2. Nếu thiếu/không hợp lệ, tạo một ID mới đủ ngẫu nhiên, ví dụ UUID; không tin giá trị input vô hạn.
3. Gắn ID vào request scope (MDC và/hoặc tracing context).
4. Echo một correlation header có giá trị đã chuẩn hóa cho response, kể cả error path.
5. Truyền ID khi gọi downstream HTTP/messaging nếu policy cho phép.
6. Dọn/khôi phục MDC khi request scope kết thúc.
7. Tránh log trực tiếp raw header không qua validation, vì có thể có ký tự điều khiển làm **log injection**.
8. Không lấy correlation ID làm bằng chứng authentication/authorization; nó có thể do caller tự chọn.

**Thiết kế format:** Dùng UUID làm ví dụ dễ parse và có bounded length. Một tổ chức có thể chọn ULID hoặc token ASCII cụ thể; test phải theo contract được khai báo, không ép mọi partner dùng UUID nếu hệ thống thật hỗ trợ format khác.

## 6. Spring OncePerRequestFilter: gắn correlation và cleanup MDC

Trong Spring Boot 3.x/Java 17+, ví dụ filter:

~~~java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class CorrelationIdFilter
        extends OncePerRequestFilter {

    public static final String HEADER = "X-Correlation-ID";
    public static final String MDC_KEY = "correlationId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String id = normalize(
            request.getHeader(HEADER));

        String previous = MDC.get(MDC_KEY);
        MDC.put(MDC_KEY, id);
        response.setHeader(HEADER, id);

        try {
            chain.doFilter(request, response);
        } finally {
            // Servlet container tái sử dụng thread:
            // không để context request A rò sang request B.
            if (previous == null) {
                MDC.remove(MDC_KEY);
            } else {
                MDC.put(MDC_KEY, previous);
            }
        }
    }

    private static String normalize(String input) {
        if (input == null || input.length() > 36) {
            return UUID.randomUUID().toString();
        }
        try {
            return UUID.fromString(input).toString();
        } catch (IllegalArgumentException invalid) {
            return UUID.randomUUID().toString();
        }
    }
}
~~~

**Các điểm đáng kiểm:**

- Header bị thiếu hoặc chứa chuỗi phá log → service tạo ID mới.
- ID hợp lệ được chuẩn hóa rồi echo.
- Response lỗi được sinh ra bên trong filter chain vẫn nhận header, trừ khi lỗi xảy ra **trước filter** hoặc response đã bị commit bởi thành phần ngoài.
- MDC được khôi phục sau thành công **và** khi exception throw.
- Hai requests dùng lại cùng worker thread không thể mang correlation ID cũ.
- `OncePerRequestFilter` mặc định có xử lý riêng đối với async/error dispatch; không suy rằng MDC ở async worker sẽ tự động được truyền chỉ vì filter chạy trong servlet thread.

Trong một ứng dụng có tracing hoặc gateway riêng, filter phải phối hợp với chuẩn sẵn có; không tạo nhiều header mâu thuẫn hoặc ghi đè trace context của OpenTelemetry.

### Vì sao không dùng raw header làm MDC?

`MDC.put("correlationId", request.getHeader(...))` không validation có thể đưa dấu xuống dòng, escape sequence, chuỗi dài hoặc PII do user kiểm soát vào log. Trong structured JSON logs, encoder có thể escape nhưng **không thay thế** bounded validation và logging policy.

## 7. Structured application logs theo event và stage

Chỉ log:

~~~java
log.info("Order processed");
~~~

không đủ để tìm một request trong một suite gồm 500 parallel tests. Một event log nên có ít nhất:

- Stable **event name**, ví dụ `order.create.started`, `inventory.lookup.failed`, `outbox.publish.succeeded`.
- Correlation ID/tracing context, operationId hoặc jobId.
- Stage/attempt/status/errorCode của workflow.
- Source service/component, severity, timestamp.
- Resource ID đã sanitization/authorization cần thiết.
- Message ngắn và exception **có phân loại**, không log raw sensitive payload.

Ví dụ với SLF4J:

~~~java
log.info(
    "event=order.create.started operationId={} skuHash={}",
    operationId,
    safeSkuHash);

try {
    inventoryClient.reserve(operationId, sku);
    log.info(
        "event=inventory.reserve.succeeded operationId={}",
        operationId);
} catch (UpstreamTimeoutException timeout) {
    log.warn(
        "event=inventory.reserve.failed "
        + "operationId={} errorCode={} attempt={}",
        operationId,
        "UPSTREAM_TIMEOUT",
        attempt);
    throw timeout;
}
~~~

Nếu JSON encoder hỗ trợ structured fields/key-value pairs hoặc OpenTelemetry logging, ưu tiên dùng format có schema thay vì parse message text. `MDC` chỉ mang thông tin context như correlationId; **nó không tự cấu hình log layout/JSON encoder**.

### Log event cần phản ánh sự thật

Không log “Order committed” **trước khi transaction commit**. Log “attempted” hoặc “prepared” trong transaction và log/emit success sau commit/outbox confirmation nếu chính xác nghiệp vụ. Một dòng `INFO success` không chứng minh external side effect đã được downstream xác nhận.

## 8. Logging exceptions: error code ổn định hơn message

Log stack trace có thể cần thiết khi lỗi bất thường, nhưng một test chặt chẽ không nên assert toàn bộ stack trace hoặc tên thread:

~~~java
// Dễ vỡ khi refactor framework/SDK.
assertThat(logText)
    .contains("java.net.SocketTimeoutException: Read timed out");
~~~

Có thể kiểm phân loại và event:

~~~java
assertThat(events)
    .anySatisfy(event -> {
        assertThat(event.name())
            .isEqualTo("inventory.lookup.failed");
        assertThat(event.errorCode())
            .isEqualTo("UPSTREAM_TIMEOUT");
        assertThat(event.correlationId())
            .isEqualTo(correlationId);
    });
~~~

`events` trong đoạn này nên là **test event probe/structured log capture** của ứng dụng, có type tương ứng; không phải API có sẵn. Dạng assertion này chỉ nên dùng để kiểm **logging contract/diagnostics**; để chứng minh error semantics, còn phải assert HTTP response, retry count, DB state và resource cleanup.

### Chọn level đúng

| Tình huống | Level tham khảo | Nội dung |
| --- | --- | --- |
| Business transition đáng theo dõi | INFO | event, ID, stage |
| Transient dependency failure có recovery | WARN | errorCode, attempt, target |
| Unhandled exception/systemic failure | ERROR | sanitized context, exception object |
| Chi tiết lặp nhiều lần | DEBUG/TRACE | Bật có kiểm soát; không log bí mật |
| Security/audit event | Audit channel/structured event | Actor/tenant đã kiểm quyền, policy và retention riêng |

Không log một exception ở mọi tầng rồi tạo 10 stack traces cho một lỗi; có thể log chính tại boundary sở hữu quyết định retry/failure và giữ correlation context để truy tìm.

## 9. Truyền correlation ID qua HTTP outbound

Nếu một service gọi Inventory API, outbound request cần mang mã tương quan **theo hợp đồng giữa các bên**. Với Spring `RestClient`, interceptor minh họa:

~~~java
import java.io.IOException;

import org.slf4j.MDC;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor correlationInterceptor =
    new ClientHttpRequestInterceptor() {
        @Override
        public ClientHttpResponse intercept(
                HttpRequest request,
                byte[] body,
                ClientHttpRequestExecution execution)
                throws IOException {

            String id = MDC.get("correlationId");
            if (id != null) {
                request.getHeaders().set(
                    "X-Correlation-ID", id);
            }

            return execution.execute(request, body);
        }
    };

RestClient client = RestClient.builder()
    .baseUrl("http://inventory-test")
    .requestInterceptor(correlationInterceptor)
    .build();
~~~

**Điểm phải phân biệt:** MDC context chỉ tồn tại trong thread hiện tại; nếu outbound call được thực hiện trong `@Async` worker mà không propagate context, interceptor sẽ không thấy ID. Cũng không gửi untrusted user-supplied correlation ID ra bên ngoài trước khi validation.

### Test với WireMock request journal

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

partner.stubFor(get(urlEqualTo("/inventory/SKU-42"))
    .willReturn(okJson(
        "{\"available\":true}")));

callOrderApiWithCorrelation(correlationId);

partner.verify(
    getRequestedFor(urlEqualTo("/inventory/SKU-42"))
        .withHeader("X-Correlation-ID",
            equalTo(correlationId)));
~~~

Đây là **bằng chứng outbound HTTP đã đi tới mock partner** với header đúng. Không phải bằng chứng database đã commit, và không chứng minh upstream thực sẽ đưa ID vào log. Muốn end-to-end, test thêm một service test downstream nhận/log header (contract integration) hoặc dùng trace instrumentation ở staging.

## 10. MDC là ThreadLocal-like context: tránh rò qua thread reuse

MDC thông thường gắn với execution context của thread, trong khi servlet container, executor và Kafka listeners **tái sử dụng threads**. Nếu không `remove/restore` trong `finally`, request A có thể làm request B có cùng `correlationId` trong log.

~~~java
String previous = MDC.get("correlationId");
MDC.put("correlationId", currentId);
try {
    handleBusinessOperation();
} finally {
    if (previous == null) {
        MDC.remove("correlationId");
    } else {
        MDC.put("correlationId", previous);
    }
}
~~~

Nếu thực sự muốn thay **toàn bộ** MDC context, snapshot `MDC.getCopyOfContextMap()` rồi khôi phục toàn map với `MDC.setContextMap(...)`/`MDC.clear()`. Không dùng `MDC.clear()` bừa bãi trong một method lồng nhau khi outer scope có trace/job/tenant fields mà bạn không sở hữu.

### Dùng MDCCloseable cho phạm vi hẹp

~~~java
try (MDC.MDCCloseable ignored =
        MDC.putCloseable("correlationId", id)) {
    log.info("event=job.started");
}
~~~

`MDCCloseable.close()` loại key được gắn theo API, nhưng trong scope lồng nhau có một previous value, cần **khôi phục previous** theo thiết kế. Mẫu `try-with-resources` ngắn không mặc định thay thế việc restore value cũ nếu outer context đã có key đó.

## 11. Correlation ID và tracing OpenTelemetry phải phối hợp

Một hệ thống có Micrometer Tracing/OpenTelemetry có thể có `traceId`/`spanId` trong log và tự truyền W3C `traceparent` qua các HTTP spans. Header `X-Correlation-ID` do ứng dụng dùng là một **kênh khác** để nối nghiệp vụ/test.

- Không tự tạo trace ID bằng `UUID.randomUUID()` rồi coi hợp lệ theo W3C Trace Context.
- Không ghi đè `traceparent` khi tracing SDK đã quản lý.
- Không suy rằng một correlation ID tương đương một trace: retry hoặc async event có thể mở trace mới nhưng giữ operationId.
- Với messaging, có thể propagate tracing context theo instrumentation; `eventId`/`operationId` bền qua redelivery còn trace spans có thể mới.
- Nếu trace sampling bỏ một số spans, application log có correlation ID và business IDs vẫn hữu ích.
- Không dùng trace ID/correlation ID để authorize truy vấn dữ liệu nhạy cảm.
- Cân nhắc trace links thay vì parent-child khi xử lý Kafka event bất đồng bộ ở thời điểm xa request ban đầu.

Test nên assert **các ID được giữ/đổi theo contract**, không assert một hardcoded `traceId` cho toàn hệ thống. Nếu tracing SDK không được bật ở test profile, không tuyên bố trace propagation đã được kiểm chỉ vì correlation header vẫn có.

## 12. Những assertion log nào có giá trị?

Có ba nhóm:

1. **Tính chính xác của observability contract:** request có correlation header hợp lệ, outbound propagation, job log có ID, security log không chứa credentials.
2. **Chẩn đoán khi failure:** thu logs/diagnostics tự động, nhưng **không** nhất thiết assert mọi dòng có mặt trong happy path.
3. **Business contract thực:** HTTP response, committed database rows, Kafka/event ID, file/output bytes — phải assert trực tiếp trên các nguồn có thẩm quyền.

| Test case | Assertion đúng | Tránh |
| --- | --- | --- |
| Header hợp lệ | Response echo ID chuẩn, log event cùng ID | Assert mọi dòng đều chứa ID |
| Header độc hại | ID được thay, không log raw injected value | Echo raw header |
| HTTP outbound | WireMock verify correlation header | Chỉ grep application log “sending request” |
| Async job | Job ID/correlation ID được liên kết với completion | Assume MDC tự propagate |
| Kafka event | Event header + consumer state đúng | Dựa vào log “received event” |
| PostgreSQL rollback | DB row/outbox không commit | Log “rollback” là bằng chứng duy nhất |
| Resource cleanup | Pool/broker/task settled | Log “cleanup done” khi worker vẫn chạy |
| Security | Không có token/password ở evidence package | Ghi full body để debug |
| Failure report | Có bounded snippets liên quan đúng test | Dump toàn bộ logs của mọi tests |

**Điều cần giữ:** Log message text có thể thay đổi sau một refactor vô hại; nếu log event được công bố như contract cho vận hành/SIEM, hãy dùng schema/field names ổn định và test fields cụ thể. Còn những dòng log chỉ phục vụ debug thì đừng biến chúng thành interface công khai vô tình.
## 13. OutputCaptureExtension: thu application log trong Spring Boot test

Spring Boot Test có `OutputCaptureExtension` để thu output qua `System.out`/`System.err` và những logging systems ghi ra console trong phạm vi mà extension nắm bắt. Phù hợp cho test ngắn kiểm một log event trong **cùng JVM**:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

@ExtendWith(OutputCaptureExtension.class)
class CorrelationLoggingTest {

    @Test
    void loggedErrorContainsStableCorrelationFields(
            CapturedOutput output) {

        serviceCallThatLogsFailure();

        assertThat(output.getOut())
            .contains("event=inventory.lookup.failed")
            .contains("UPSTREAM_TIMEOUT");
    }
}
~~~

`serviceCallThatLogsFailure()` là method ứng dụng/test fixture cần triển khai, không phải API Spring. Nếu log event diễn ra ở background thread, test phải **đợi worker hoàn tất và log được phát ra** trước khi đọc output.

### Phạm vi của OutputCaptureExtension

- Nó thu output của **process/JVM ứng dụng chạy test**, không tự thu PostgreSQL/Kafka container logs.
- Log phải được thực sự xuất ra target mà extension intercept (ví dụ console appender); nếu appender đưa log đi file/remote sink riêng, có thể không được capture.
- Log phát sinh trước lúc extension bắt đầu capture hoặc sau khi callback kết thúc có thể nằm ngoài cửa sổ.
- Capture output toàn process có thể chứa log của tests khác chạy song song; **lọc theo correlationId/test case**, nhưng vẫn nên tránh tests đụng global output capture song song.
- Khi logging async appender, writer có thể flush trễ; phải có synchronization/flush theo contract, không `Thread.sleep` mù.
- Không assert toàn bộ output theo exact string/line order khi timestamp, thread name hoặc stack trace thay đổi.

### Kỹ thuật giảm brittle

~~~java
String all = output.getAll();

assertThat(all)
    .contains("event=inventory.lookup.failed")
    .contains("correlationId=" + correlationId);
~~~

Nếu ứng dụng có **JSON logging**, nên parse những log records tương ứng và kiểm field, không chỉ tìm raw substring. `CapturedOutput.getOut()`/`getErr()`/`getAll()` cho biết nguồn output, nhưng không làm structured parser hay redaction hộ test.

## 14. Logback ListAppender: kiểm event của logger cụ thể

Khi ứng dụng dùng Logback, `ListAppender<ILoggingEvent>` có thể gắn tạm vào logger cụ thể để quan sát event **trước khi encode thành text**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.slf4j.LoggerFactory;

@Test
void serviceLogsFailureWithCorrelationContext() {
    Logger logger = (Logger) LoggerFactory
        .getLogger(InventoryClient.class);

    ListAppender<ILoggingEvent> appender =
        new ListAppender<>();
    appender.start();
    logger.addAppender(appender);

    try {
        callInventoryUnderFailure(correlationId);

        assertThat(appender.list)
            .anySatisfy(event -> {
                assertThat(
                    event.getFormattedMessage())
                    .contains("inventory.lookup.failed");
                assertThat(
                    event.getMDCPropertyMap())
                    .containsEntry(
                        "correlationId", correlationId);
            });

    } finally {
        logger.detachAppender(appender);
        appender.stop();
    }
}
~~~

`InventoryClient`/`callInventoryUnderFailure` là code của module thực. **Bảo vệ cleanup appender trong finally**, nếu không listener của test trước sẽ thu cả log test sau, tạo memory leak và assertions nhiễm nhau.

### Cảnh báo với parallel/async

`ListAppender.list` thường là một `ArrayList` không được thiết kế cho nhiều writers không đồng bộ; nếu nhiều threads ghi đồng thời, đọc nó trực tiếp có thể gặp race hoặc mất/nhầm event. Gắn appender vào logger shared là **thay đổi global state** của JVM.

Các lựa chọn an toàn hơn:

- Tắt parallel cho logging-contract tests có global appender, hoặc dùng context/logger name riêng trong fixture.
- Tạo test appender thread-safe lưu **bản sao immutable** của event fields trong bounded queue theo correlation ID, không giữ mọi mutable `ILoggingEvent` mãi.
- Đợi service/worker completion, rồi mới snapshot appender events.
- Không để test appender lọt vào production configuration.
- Nếu cần kiểm đồng thời một cách nghiêm ngặt, dùng structured event collector/test sink độc lập thay vì đọc raw ListAppender từ nhiều threads.

**Nên chọn công cụ nào?** `OutputCaptureExtension` tiện cho log text; `ListAppender` cho Logback-specific MDC/level/throwable; event probe hoặc OpenTelemetry test exporter phù hợp khi kiểm context propagation phức tạp. Không chọn chỉ vì dễ viết một assert `contains`.

## 15. Bằng chứng về MDC không thể chỉ đọc ở test thread

Ví dụ test thread thiết lập MDC:

~~~java
MDC.put("correlationId", "test-abc");
try {
    asyncWorker.process(jobId);
} finally {
    MDC.remove("correlationId");
}
~~~

Điều này **không bảo đảm** logger chạy trong executor worker thread nhìn thấy `test-abc`. Phải kiểm ID được truyền qua task decorator/instrumentation hoặc lưu cùng job/event data.

### Propagate MDC bằng TaskDecorator

~~~java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

final class MdcCopyingTaskDecorator
        implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable delegate) {
        // Snapshot tại thời điểm submit,
        // khi request MDC còn hiệu lực.
        Map<String, String> captured =
            MDC.getCopyOfContextMap();

        return () -> {
            // Thread executor có thể đã có context riêng.
            Map<String, String> previous =
                MDC.getCopyOfContextMap();

            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                delegate.run();

            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
~~~

Wiring:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncObservabilityConfig {

    @Bean("orderExecutor")
    ThreadPoolTaskExecutor orderExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("order-worker-");
        executor.setTaskDecorator(
            new MdcCopyingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

Với `@Async("orderExecutor")`, task decorator giúp copy MDC context sang task khi được executor nhận. **Giới hạn:** Copy MDC **không đồng nghĩa** copy Spring SecurityContext, Reactor Context hoặc OpenTelemetry tracing context; nếu sử dụng các hệ đó, phải dùng propagator phù hợp (ví dụ Micrometer Context Propagation trong cấu hình Spring được hỗ trợ). Không dùng `InheritableThreadLocal` để “sửa” thread pool vì worker threads được tái sử dụng.

### Test cross-request contamination

1. Request A truyền correlation ID A và kích hoạt async job A.
2. Request B truyền correlation ID B và kích hoạt async job B trên **cùng executor**.
3. Thu log/event từ worker theo jobId/operationId.
4. Assert job A có A, job B có B.
5. Một submission không có MDC không được kế thừa A/B còn sót từ worker trước.
6. Chờ tất cả futures hoàn tất, không shutdown Spring shared executor trong `@AfterEach`.

Một test chỉ nhìn logger ở HTTP controller **không** phát hiện MDC bị rò qua worker thread.

## 16. Spring @Async, CompletableFuture và lỗi không xuất hiện ở request log

Khi HTTP API trả `202 Accepted`, worker có thể ném exception sau khi response đã kết thúc. Controller `@RestControllerAdvice` không thể bắt một exception phát sinh trong một `@Async` thread sau đó.

~~~java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class ExportAsyncWorker {
    private final ExportProcessor processor;

    ExportAsyncWorker(ExportProcessor processor) {
        this.processor = processor;
    }

    @Async("orderExecutor")
    public CompletableFuture<Void> run(UUID jobId) {
        processor.process(jobId);
        return CompletableFuture.completedFuture(null);
    }
}
~~~

Đối với test:

~~~java
CompletableFuture<Void> future =
    exportAsyncWorker.run(jobId);

future.get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobRepository.status(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

Nếu worker thất bại, Future có thể hoàn tất exceptionally và test phải báo lỗi kèm **jobId, correlationId, attempt, DB status**; không chỉ đợi có dòng `ERROR`. Nếu dùng `@Async void`, exception có thể được đưa vào `AsyncUncaughtExceptionHandler` — nên có policy lưu terminal job state và log event rõ, vì log không thay kết quả nghiệp vụ.

### Đừng dựa vào log line để quyết định Future đã hoàn tất

Một worker có thể log “started” trước khi transaction commit; log “completed” ngay trước khi error ở phase cleanup; hoặc async appender phát log trễ. Bằng chứng tốt nhất là **Future terminal + committed DB status/outbox state**. Log giúp chẩn đoán tại bước nào lỗi, không trở thành completion signal thay thế transaction.

## 17. Thu Testcontainers log: application log khác container log

`PostgreSQLContainer<?> postgres` chạy PostgreSQL server trong một Docker container. `postgres.getLogs()` trả log mà **Docker container** đã gửi ra stdout/stderr; nó **không** tự bao gồm log của Spring Boot Java process chạy bên ngoài container.

~~~java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PostgresEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void canCollectContainerDiagnostics() {
        // Chỉ gọi sau khi container đã start.
        String serverLogs = postgres.getLogs();

        assertThat(serverLogs).isNotNull();

        // Không assert toàn bộ log có một
        // startup message cố định theo image version.
    }
}
~~~

**Giá trị:** Docker log có thể cho thấy startup/recovery, authentication failure, connection reset, database error, Kafka broker startup/rebalance hoặc MinIO request error tùy cấu hình server. Nhưng một PostgreSQL query không nhất thiết có log entry: nhiều server mặc định **không log từng câu SQL thành công**. Đừng giả định một transaction rollback luôn tạo dòng chứa orderId.

### Streaming container log để quan sát khi test chạy

Testcontainers có thể kết nối log consumer:

~~~java
import org.slf4j.LoggerFactory;
import org.testcontainers.containers.output.Slf4jLogConsumer;

var logger = LoggerFactory.getLogger(
    "testcontainers.postgres");

postgres.followOutput(
    new Slf4jLogConsumer(logger)
        .withPrefix("postgres-it"));
~~~

**Lưu ý vòng đời:** Gắn consumer sau start có thể không thu toàn bộ startup logs nếu bắt đầu theo dõi muộn; để lấy startup failure, gọi `getLogs()` hoặc gắn consumer ở lifecycle phù hợp. Không cài consumer mới cho **mỗi** test method trên container dùng chung: có thể tạo listeners dư thừa/log spam. Consumer được quản lý cùng lifecycle container/test harness, và không nên forward raw server log bí mật vào CI stdout.

### Đừng dùng “log output không rỗng” làm bằng chứng DB hoạt động

Một PostgreSQL container có thể có log startup dù không nhận được connection. **Readiness** cần qua Testcontainers strategy/JDBC connection, và integration behavior cần query thật. Log chỉ bổ trợ giải thích failure.

## 18. Chọn thời điểm và lượng container log cần lấy

Có hai chiến lược:

- **On-failure snapshot:** sau test thất bại, gọi `container.getLogs()` một lần để lấy bounded tail, kèm container identity/image và failure window.
- **Continuous collection:** thu qua `followOutput` vào một **bounded ring buffer** theo container/test run, chỉ xuất đoạn gần lỗi.

| Khía cạnh | Snapshot khi fail | Continuous ring buffer |
| --- | --- | --- |
| Startup logs | Có thể lấy nếu Docker còn giữ | Phụ thuộc thời điểm attach |
| Chi phí runtime | Thấp hơn ở happy path | Có overhead sürekli |
| Log interleaving | Theo container | Có thể chọn frames/metadata |
| Bộ nhớ | Cần cắt/gioi hạn trước khi report | Ring buffer giới hạn |
| Container stop sớm | Có thể mất quyền lấy logs | Buffer còn nếu đã thu |
| Parallel tests | Log nhiều test cùng container | Cần run ID/correlation filtering |

### Bounded excerpt utility

~~~java
static String tailChars(String raw, int maxChars) {
    if (raw == null || raw.isEmpty()) {
        return "";
    }
    int from = Math.max(0, raw.length() - maxChars);
    return raw.substring(from);
}
~~~

`tailChars` chỉ hạn chế kích thước **sau khi** `getLogs()` đã trả chuỗi; nếu container output rất lớn, bản thân `getLogs()` vẫn có thể tốn bộ nhớ/IO. Ở môi trường lâu chạy nên dùng streaming bounded buffer hoặc nguồn log retention có limits; với test suite ngắn, snapshot một lần khi fail thường đủ.

### Vì sao log PostgreSQL có thể thiếu correlationId?

JDBC gửi SQL qua network; PostgreSQL server **không tự biết header `X-Correlation-ID` của HTTP**. Cần một liên kết bổ sung:

- Ở app: log event gồm correlationId, operationId và query context.
- Với DB: PostgreSQL backend PID, `application_name`, transaction state và SQLSTATE nếu server log config có.
- Với giao dịch cụ thể: có thể đặt transaction-local setting hoặc log event DB operation trong app, không giả rằng server log chứa MDC.

Thông tin này giúp tránh truy tìm một `correlationId` không bao giờ được truyền xuống database.

## 19. PostgreSQL diagnostic logs: PID, SQLSTATE và application_name

PostgreSQL có thể xuất những error/wait statements theo server configuration. Ví dụ một log record (minh họa):

~~~text
2026-12-12 08:15:21 UTC [184] app=order-api ERROR:
  deadlock detected
DETAIL: Process 184 waits for ShareLock on transaction 921;
  blocked by process 197.
~~~

Không có bảo đảm log format đúng như thế trên mọi image/version. PostgreSQL `log_line_prefix`, `log_min_error_statement`, `deadlock_timeout` và quyền logging ảnh hưởng dữ liệu bạn thấy. Test nên **kiểm SQLSTATE qua JDBC exception và database state**, còn server log giúp giải thích blocker.

### Query đối chiếu khi test bị treo/chờ lock

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids,
    xact_start,
    query_start
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY pid;
~~~

Chạy query diagnostic bằng observer connection riêng và có **query timeout**; bản thân query này tạo một PostgreSQL session. Khi log/SQL snapshot chứa query text hoặc bind values, phải áp dụng redaction. Không chụp toàn bộ `pg_stat_activity.query` của môi trường production vào artifact CI nếu nó có dữ liệu nhạy cảm.

### Transaction-scoped correlation (chỉ khi có nhu cầu)

Trong PostgreSQL, một ứng dụng có thể gắn một custom setting trong **cùng transaction** để truy vấn/audit sử dụng:

~~~sql
BEGIN;
SELECT set_config(
    'app.correlation_id',
    '9f2d1e6a-0c98-4545-a204-73b51caba9d4',
    true
);
-- SQL trong transaction này...
COMMIT;
~~~

Tham số thứ ba `true` yêu cầu setting transaction-local. Trong Java, hãy **parameterize** giá trị bằng JDBC (không nối raw user header vào SQL) và chắc chắn lệnh chạy trên đúng transaction/connection. Điều này **không làm PostgreSQL server log tự in custom setting**: muốn quan sát phải query/tag hoặc cấu hình log phù hợp. Tránh đổi session-level `SET` rồi quên reset khi Hikari tái sử dụng connection giữa tenants.

## 20. Thu Kafka container log và bằng chứng message

Trong hệ thống có Kafka Testcontainers, hai lớp dữ liệu cần tách:

1. **Kafka broker/container logs:** server startup, controller/partition/replication issues, network/authorization errors.
2. **Application producer/consumer events:** event ID, correlation header, partition/offset, handler outcome, retry count, database projection.

~~~mermaid
sequenceDiagram
    participant P as Outbox Relay
    participant K as Kafka Broker
    participant C as Spring Kafka Listener
    participant D as PostgreSQL
    P->>K: ProducerRecord eventId + correlation header
    K-->>P: ACK topic/partition/offset
    K->>C: ConsumerRecord headers + payload
    C->>D: Persist projection/inbox
    D-->>C: COMMIT
    Note over P,C: App logs hold business IDs; broker logs hold server events
~~~

Một Kafka broker log **không** tự chứa nội dung mọi message đã publish. Với integration test, hãy dùng producer send result, test consumer nhóm riêng (nếu cần), hoặc query inbox/projection đã commit — rồi dùng broker log khi có lỗi broker.

### Gắn correlation header lên producer record

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.producer.ProducerRecord;

ProducerRecord<String, String> record =
    new ProducerRecord<>(
        "order-events", orderId.toString(), eventJson);

record.headers().add(
    "X-Correlation-ID",
    correlationId.getBytes(StandardCharsets.UTF_8));

record.headers().add(
    "X-Event-ID",
    eventId.toString().getBytes(StandardCharsets.UTF_8));

kafkaTemplate.send(record);
~~~

`kafkaTemplate`/`orderId`/`eventId`/`eventJson` đến từ application/test harness. Event ID phải bền vững qua retry/redelivery theo idempotency contract; correlationId có thể được chuyển tiếp theo policy, không phải security principal.

### Bằng chứng publish phải phân biệt send và commit

- `kafkaTemplate.send(...)` được gọi: producer đã yêu cầu gửi, **chưa** chứng minh broker ack.
- Send future completed successfully: record đã được broker xác nhận theo `acks`/producer configuration, **chưa** chứng minh consumer đã commit projection.
- Consumer log “received”: listener đã bắt đầu, **chưa** chứng minh transaction xử lý thành công.
- DB inbox/projection đã commit với `eventId`: bằng chứng application state sau consume.
- Broker log: bổ sung khi server gặp lỗi.

## 21. Consumer listener: đặt MDC đúng mỗi record

Một listener thread có thể xử lý nhiều Kafka records nối tiếp. Nếu bỏ `MDC.remove`, correlation ID của event A có thể xuất hiện trong log event B.

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;
import org.slf4j.MDC;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventListener {
    private final OrderProjectionService projection;

    OrderEventListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "order-projection")
    void onRecord(ConsumerRecord<String, String> record) {
        String correlationId =
            trustedCorrelationId(record);

        String previous = MDC.get("correlationId");
        if (correlationId != null) {
            MDC.put("correlationId", correlationId);
        } else {
            MDC.remove("correlationId");
        }

        try {
            projection.apply(record.value());
        } finally {
            if (previous == null) {
                MDC.remove("correlationId");
            } else {
                MDC.put("correlationId", previous);
            }
        }
    }

    private String trustedCorrelationId(
            ConsumerRecord<String, String> record) {
        Header raw = record.headers()
            .lastHeader("X-Correlation-ID");
        if (raw == null || raw.value() == null) {
            return null;
        }

        String value = new String(
            raw.value(), StandardCharsets.UTF_8);
        try {
            return java.util.UUID.fromString(value)
                .toString();
        } catch (IllegalArgumentException ignored) {
            return null;
        }
    }
}
~~~

`OrderProjectionService` là service phải triển khai. Test phải kiểm **hai records khác nhau trên cùng consumer group/thread**, một có ID A và một không header hoặc ID B: log/event context không được mang A sang record sau. Ở hệ thống bật tracing, consumer instrumentation có thể tự mở span/propagate `traceparent`; MDC custom logic cần phối hợp với context đó.

### Kafka error/retry handlers cũng cần ID

Nếu listener throw, Spring Kafka retry/recoverer có thể chạy logic ở callback khác. Đừng chỉ log ID bên trong listener happy path; khi đưa message vào DLT hoặc quyết định skip, cần giữ `eventId`/operation ID trong headers/diagnostics theo policy. Hãy kiểm **idempotency/projection** bằng DB và DLT record, không kết luận hoàn tất từ một `log.info("handled")`.

## 22. Bằng chứng async không đến cùng một thời điểm

Test gọi HTTP `POST` và nhận `202` trước khi outbox relay/Kafka consumer bắt đầu. Nếu test chụp toàn bộ logs ngay sau response, có thể chưa có event “outbox.published” dù hệ thống đúng.

~~~java
UUID operationId = submitOrderAndCommit();

await().atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(
            projectionRepository.existsFor(operationId))
            .isTrue();
    });

// Sau committed projection, snapshot log/event probe
// của đúng operationId để phân tích nếu cần.
~~~

**Đừng dùng `Thread.sleep(1000)` để chờ log.** Nó vừa ngủ thừa khi worker nhanh vừa flaky khi CI chậm. Chờ event có thẩm quyền: committed projection, consumer ack/offset nếu đo liveness của broker, hoặc test probe báo worker completion sau commit.

### Log pipeline cũng có eventual consistency

Nếu structured logs được gửi qua asynchronous appender/sidecar/remote aggregator, dòng log có thể đến sau DB commit. Test không nên phụ thuộc vào việc hệ thống log aggregation chắc chắn index xong trong vài trăm ms. Nếu logging pipeline chính là feature cần kiểm, dùng exporter/test sink riêng và deadline có hiểu queue/flush, không lấy runtime log streaming làm đồng bộ nghiệp vụ.

## 23. Ghép timeline nhiều nguồn: causal order quan trọng hơn millisecond

Câu trả lời “lỗi nào xảy ra trước?” khó khi JVM, PostgreSQL, Kafka và Docker containers dùng đồng hồ, timezone/precision khác nhau hoặc timestamps có độ trễ transport.

Ví dụ chuỗi bằng chứng:

~~~text
run=ci-184 case=create-order operationId=op-7 correlationId=cid-3
T+000ms  JUnit HTTP request sent
T+012ms  Application order.create.started
T+025ms  Application db.transaction.started
T+071ms  PostgreSQL connection reset reported (server clock UTC)
T+079ms  Application db.transaction.failed SQLSTATE=08006
T+087ms  Application order.create.rejected HTTP=503
T+108ms  JUnit DB query confirms no committed order
T+142ms  JUnit next healthy request returns HTTP=201
~~~

Các offset chỉ minh họa. Nếu số liệu đến từ cùng test harness đo bằng `System.nanoTime()`, bạn có thể so **relative durations** của cùng process. Nếu timestamp lấy từ các processes khác nhau, không suy ra thứ tự tuyệt đối chỉ vì `08:15:21.320Z` nhỏ hơn `08:15:21.330Z` khi clocks có thể skew.

### Nguồn chứng minh thứ tự nhân quả

- HTTP request-response order của cùng connection theo contract.
- Producer send ACK/consumer group offset, khi xác minh semantics tương ứng.
- PostgreSQL transaction commit và một query ở transaction khác sau commit.
- Outbox row + event ID và committed projection.
- Explicit event stage/attempt counter/job state machine.
- W3C trace parent/links khi instrumentation đúng.

**Thực hành:** Sắp evidence theo correlation/operation ID và stage, thêm timestamps để hỗ trợ, nhưng giữ **transaction/ACK semantics** là nguồn sự thật cho thứ tự cần assert.
## 24. JUnit 5: thu bằng chứng khi test thất bại

Một cơ chế thu chứng cứ hữu ích phải hoạt động **khi assertion fail**, không chỉ khi tác giả nhớ thêm `System.out.println` vào một test. JUnit 5 cung cấp extension points như `TestWatcher`, `AfterTestExecutionCallback`, `AfterEachCallback` và `TestExecutionExceptionHandler`.

### Chọn điểm lifecycle để không mất log

| Hook | Thời điểm | Lưu ý |
| --- | --- | --- |
| `AfterTestExecutionCallback` | Sau test method, trước user `@AfterEach` | Có thể chụp DB/worker state trước cleanup; test method có thể vừa fail |
| `AfterEachCallback` | Giai đoạn sau user `@AfterEach` | Có thể quan sát cleanup; ordering với các extensions khác cần kiểm |
| `TestWatcher.testFailed` | Thông báo trạng thái thất bại | Hữu ích để kết xuất report; không nên giả định mọi lỗi setup/teardown đều có cùng context |
| `TestExecutionExceptionHandler` | Khi test method ném exception | Bắt lỗi để thêm evidence nhưng **phải rethrow** nếu không muốn đổi failure thành pass |
| `BeforeAll/AfterAllCallback` | Lifecycle test class | Hợp lý để thu container startup/shutdown diagnostics |

**Một snapshot có thể không đủ:** Nếu chờ đến sau `@AfterEach`, fixture rows/WireMock stubs đã bị reset và thông tin cần thiết có thể biến mất. Nếu snapshot quá sớm, Kafka/worker còn chưa hoàn tất. Thiết kế hai pha: **failure-time snapshot trước cleanup** và **post-quiescence confirmation sau cleanup**, đính kèm cả hai với ID liên quan.

### TestWatcher đơn giản

~~~java
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.TestWatcher;

final class FailureEvidenceWatcher implements TestWatcher {
    private final TestEvidenceCollector evidence;

    FailureEvidenceWatcher(TestEvidenceCollector evidence) {
        this.evidence = evidence;
    }

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause) {

        String caseName = context.getDisplayName();
        String safeReason =
            cause.getClass().getSimpleName();

        evidence.captureFailure(
            caseName, safeReason);
    }
}
~~~

`TestEvidenceCollector` là abstraction **test-only**, không phải thư viện có sẵn; phải triển khai cách chụp có giới hạn, redaction và nơi lưu artifact. Không stringify toàn bộ `Throwable.getMessage()` khi thông điệp có thể chứa request body, SQL bind parameter hoặc secret. Không rely watcher làm thay đổi kết quả test — assertions/failures do JUnit sở hữu.

### Đăng ký watcher theo test class

~~~java
import org.junit.jupiter.api.extension.RegisterExtension;

class OrderWorkflowIT {
    private final TestEvidenceCollector collector =
        new BoundedTestEvidenceCollector();

    @RegisterExtension
    final FailureEvidenceWatcher evidenceWatcher =
        new FailureEvidenceWatcher(collector);
}
~~~

Trong thực tế `BoundedTestEvidenceCollector` là implementation **test-only cần tự xây dựng** cho interface `TestEvidenceCollector`, nối với đúng beans/container và test context. Nếu `@SpringBootTest` cần field injection, hãy đảm bảo lifecycle khởi tạo dependency trước khi watcher dùng nó. Ví dụ này minh họa **đăng ký extension**, chưa phải hoàn chỉnh wiring của một Spring test class.

### Khi @AfterEach cũng thất bại

Một số failures ở setup/teardown hoặc container startup không đi qua đúng nhánh hook mà tác giả kỳ vọng. Với môi trường CI quan trọng, ngoài extension failure report còn cần **runner-level stdout/stderr logs**, Testcontainers logs ở class-level teardown nếu vẫn có thể lấy được, và test report của JUnit XML. Không tuyên bố cơ chế TestWatcher bắt mọi lỗi lifecycle nếu chưa kiểm chứng framework/version.

## 25. Thiết kế TestEvidenceCollector theo nguyên tắc bounded và per-test

Collector nhận **tập nguồn bằng chứng được phép** và correlation context của một test. Không cần “đọc hết logs từ ngày đầu chạy suite”.

~~~java
record TestEvidenceKey(
    String runId,
    String testCase,
    String correlationId,
    String operationId
) {}

record EvidenceExcerpt(
    String source,
    String content,
    boolean truncated
) {}

record FailureEvidence(
    TestEvidenceKey key,
    String failureType,
    java.util.List<EvidenceExcerpt> excerpts
) {}
~~~

Đề xuất API:

~~~java
interface TestEvidenceCollector {
    void begin(TestEvidenceKey key);

    void captureFailure(
        String caseName, String failureType);

    void recordAppEvent(
        String eventName,
        String sanitizedMessage);

    void recordHttpObservation(
        String method, String path, int status);

    void recordDatabaseState(
        String entityType,
        String logicalId,
        String safeStatus);

    FailureEvidence snapshotForFailure(
        String exceptionType);

    void clearFor(TestEvidenceKey key);
}
~~~

**Implementation cần thread-safe** nếu worker/consumer ghi evidence từ nhiều threads; chỉ lưu **immutable records** trong bounded ring buffer hoặc bounded queue, phân vùng theo `TestEvidenceKey`. Không giữ strong references đến toàn bộ Spring context, exception graphs, HTTP response bodies hoặc Kafka ConsumerRecord payload mãi trong static maps.

### Lược đồ một gói evidence

~~~json
{
  "runId": "it-2026-12-12-001",
  "testCase": "OrderWorkflowIT.createOrder_whenPartner503",
  "correlationId": "9f2d1e6a-0c98-4545-a204-73b51caba9d4",
  "operationId": "op-7",
  "failureType": "AssertionFailedError",
  "observed": {
    "httpStatus": 503,
    "dbOrderState": "NOT_COMMITTED",
    "outboxCount": 0,
    "wiremockRequestCount": 1
  },
  "sources": [
    "spring-application-log",
    "postgres-container-log",
    "wiremock-request-journal"
  ],
  "truncated": false
}
~~~

Đây là ví dụ **metadata/report**, không phải lệnh gọi thư viện sẵn có. Nên ưu tiên fields hữu ích và an toàn thay vì lưu toàn bộ raw request/response. Nếu không có quan sát DB/outbox, report phải thể hiện `UNKNOWN` hoặc `NOT_OBSERVED`, không tự ghi `NOT_COMMITTED` dựa vào log “rollback”.

### Bounded ring buffer

Nếu mỗi test nhận tối đa 200 event records và mỗi message ≤ 2 KiB, collector có giới hạn dễ ước lượng. Khi đầy, giữ vài trăm events **cuối** và đánh dấu `truncated=true`, có thể giữ các checkpoint stage trọng yếu ở buffer riêng. Đừng im lặng bỏ events rồi báo report đầy đủ.

## 26. End-to-end test: correlation qua HTTP, PostgreSQL và WireMock

Giả định Order Service:

- `POST /api/orders` trả `201` cùng `X-Correlation-ID`.
- Controller gọi `OrderService`, lưu order vào PostgreSQL sau commit.
- Service gọi inventory partner qua `RestClient` và truyền correlation ID.
- `operationId` được lưu với order; có thể truy vấn bằng JDBC.
- Logging có event `order.create.started` và `order.create.completed` hoặc error event.

### Skeleton Spring Boot + PostgreSQL Testcontainers

~~~java
import java.util.UUID;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderEvidenceIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Partner test server khởi động trước lúc Spring
    // resolve app.inventory.base-url.
    static final WireMockServer partner =
        new WireMockServer(options().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void inventoryEndpoint(
            DynamicPropertyRegistry registry) {
        registry.add("app.inventory.base-url",
            partner::baseUrl);
    }

    @LocalServerPort int port;
    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @AfterAll
    static void stopPartner() {
        // Chỉ dừng khi mọi request/worker đã quiescent.
        partner.stop();
    }

    // @Test methods tiếp theo.
}
~~~

**Đây là skeleton để tích hợp vào ứng dụng thực:** database schema/fixture migrations, application beans và các test helpers phải hiện diện. Với PostgreSQL, `@ServiceConnection` yêu cầu Spring Boot version phù hợp. `@DirtiesContext(AFTER_CLASS)` giúp Spring không tái sử dụng cached context trỏ đến một WireMock server đã dừng. `@AfterAll` chỉ được stop partner sau khi mọi request/worker đã hoàn tất; không reset/stop server của test khác. Trong dự án có WireMock JUnit/Spring extension quản lý lifecycle, hãy ưu tiên extension đó thay cho server static tự quản lý.

### Test HTTP contract và outbound correlation

~~~java
@Test
void createOrderPropagatesCorrelation() {
    String correlationId = UUID.randomUUID().toString();
    UUID operationId = UUID.randomUUID();

    partner.stubFor(get(urlEqualTo(
        "/inventory/SKU-42"))
        .willReturn(okJson(
            "{\"available\":true}")));

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.set("X-Correlation-ID", correlationId);
    headers.set("Idempotency-Key", operationId.toString());

    HttpEntity<String> request = new HttpEntity<>(
        "{\"sku\":\"SKU-42\",\"quantity\":1}",
        headers);

    ResponseEntity<String> response = http.exchange(
        "http://localhost:" + port + "/api/orders",
        HttpMethod.POST, request, String.class);

    assertThat(response.getStatusCode().value())
        .isEqualTo(201);
    assertThat(response.getHeaders()
        .getFirst("X-Correlation-ID"))
        .isEqualTo(correlationId);

    partner.verify(
        getRequestedFor(urlEqualTo(
            "/inventory/SKU-42"))
            .withHeader("X-Correlation-ID",
                equalTo(correlationId)));

    assertThat(
        jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders "
            + "WHERE operation_id = ?",
            Integer.class,
            operationId))
        .isEqualTo(1);
}
~~~

**Các imports** cho `assertThat`, `get/urlEqualTo/okJson/getRequestedFor/equalTo` cần bổ sung vào class test (AssertJ/WireMock static imports). Các API/SQL fields là ví dụ để gắn vào application thật. Điểm cốt lõi: một test có ba lớp bằng chứng độc lập — **HTTP response**, **request tới downstream**, **database đã commit**.

### Điều cần kiểm thêm

- Header không hợp lệ được sinh lại, không echo raw attacker input.
- Nếu API lỗi, header tương quan vẫn hiện trong error response theo contract.
- Test gửi hai requests với IDs khác nhau; không rò MDC.
- DB row query theo `operationId` chính xác, không chỉ đếm `SELECT COUNT(*) FROM orders` của toàn suite.
- Outbound request không bị mock bằng một fake thuần method (nếu bài cần xác minh HTTP integration).
- Nếu processing async, đợi terminal projection/outbox bằng Awaitility với ID riêng trước assertion final.
- Cleanup theo IDs trong `finally`/`@AfterEach` sau khi không còn worker in-flight.

## 27. Kịch bản lỗi: tập hợp bằng chứng nhưng không log secret

Giả lập partner trả `503`:

~~~java
partner.stubFor(get(urlEqualTo(
    "/inventory/SKU-42"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader(
            "Content-Type", "application/json")
        .withBody(
            "{\"code\":\"TEMPORARY_FAILURE\"}")));
~~~

Sau HTTP call:

1. Assert API trả `503`/code lỗi ứng dụng được chuẩn hóa, không lộ nguyên văn upstream body.
2. Verify WireMock nhận request với correlation header.
3. Query PostgreSQL kiểm business row/outbox **không commit** theo contract của use case.
4. Thu app event `inventory.lookup.failed` với cùng correlationId/operationId và errorCode ứng dụng.
5. Nếu cần, lấy tail logs của PostgreSQL container; nếu log không có record liên quan, thể hiện **NO_RELEVANT_CONTAINER_LOG**, không bịa ra record.
6. Nếu có retry, xác minh count/attempts và outcome sau retry; correlation ID/operation ID semantics được giữ đúng.
7. Chờ worker/HTTP pool settle, cleanup fixture và tạo request healthy mới để chứng minh liveness.

### Assertion log không thay thế dữ liệu

~~~java
// Đủ để kiểm log contract:
assertThat(capturedEvents)
    .anyMatch(e ->
        e.correlationId().equals(correlationId)
        && e.name().equals(
            "inventory.lookup.failed"));

// Nhưng vẫn phải kiểm rollback theo DB:
assertThat(orderRowCount(operationId)).isZero();
assertThat(outboxRowCount(operationId)).isZero();
~~~

Một dòng log “rollback completed” có thể được ghi trước khi transaction thật sự rollback, hoặc ở attempt khác; chỉ committed DB read và transaction semantics mới trả lời trạng thái dữ liệu.

### Tái hiện lỗi timeout với chứng cứ stage

Khi WireMock cố tình delay vượt HTTP timeout, lưu:

- Inbound correlation ID + operation ID.
- WireMock request timestamp/hit count và delay config.
- App exception classification `UPSTREAM_TIMEOUT`.
- Retry attempt count/decision, circuit breaker state (nếu có).
- Connection pool leased/active sau worker terminal.
- Response status/code, DB/outbox state và follow-up request result.

Không chỉ ghi stack trace rồi kết luận “timeout đúng”, vì timeout có thể xảy ra trước khi gọi HTTP (DB pool) hoặc trong phần sau response.

## 28. Security và data privacy: evidence không được thành nguồn rò rỉ

**Log injection, lộ PII và thu thập quá mức** là rủi ro thực sự của hệ thống evidence trong CI. Tests thường chạy với credential giả, nhưng có thể kết nối staging sandbox hoặc load fixtures giống production; không được giả định mọi dữ liệu đều vô hại.

| Dữ liệu | Có nên log? | Cách thay thế |
| --- | --- | --- |
| Correlation ID random, bounded | Có, theo policy | UUID/ULID đã validate |
| Trace ID/span ID | Có, theo policy | Tracing instrumentation |
| Operation ID nội bộ | Có khi được phân loại không nhạy cảm | Token test-only/hàm băm có kiểm soát |
| Authorization/JWT/API key | **Không** | Boolean “auth-present”, error category |
| Cookie/session ID | **Không** | Request category/truncated safe ID |
| Customer email, số điện thoại, địa chỉ | Không raw | Redacted/aggregated field |
| Credit-card/bank/medical data | **Không** | Code trạng thái hoặc synthetic fixture |
| Request body thô | Chỉ rất hạn chế trong sandbox | Whitelist fields, payload hash/size |
| SQL bind parameters chứa PII | Tránh | SQLSTATE, query name, duration |
| Database URL kèm password | **Không** | Host role/pool name sanitized |
| Kafka message payload thô | Tránh | Event ID, schema version, count |
| Full presigned URL | **Không** | Host category, expiry class, status |
| Secret của Testcontainers | Không | Container ID/image đã kiểm soát |

### Redaction không được chỉ thực hiện lúc xuất artifact

Nếu log đã in secret lên CI stdout rồi mới redacted trong một attachment, secret vẫn có thể tồn tại ở console logs và lưu trữ khác. Hãy **ngăn log ở nguồn**, cấu hình structured allowlist/redacting encoder và kiểm contract bằng test. Collector nên có phòng tuyến thứ hai để loại các patterns/fields nguy hiểm trước khi lưu.

### Một test chống rò dữ liệu

~~~java
@Test
void errorLogDoesNotIncludeCredentials(
        CapturedOutput output) {
    String secretMarker =
        "test-only-secret-never-log-123";

    triggerInvalidAuthorization(secretMarker);

    assertThat(output.getAll())
        .doesNotContain(secretMarker);

    assertThat(output.getAll())
        .contains("errorCode=AUTH_FAILED");
}
~~~

`triggerInvalidAuthorization` phải chạy qua đường request thật và đảm bảo log đã flush/worker hoàn tất trước assertion. Đây là test không log một **fixture marker giả**; không dùng secret production làm test vector. Một test chỉ grep raw output có thể không thấy secret ở file appender/remote exporter khác; security logging contract cần kiểm toàn pipeline theo kiến trúc.

### Mã tương quan cũng phải bounded

Client có thể gửi header có 10 MB text, CRLF hoặc binary controls. Nếu hệ thống đưa vào MDC rồi log, có thể gây memory pressure, phá line structure hoặc tấn công log processing. Validate length/format trước khi echo, lưu hoặc forward. Correlation ID **không** phải trường dữ liệu để chứa user name/email.

## 29. Giới hạn dung lượng, retention và cấu trúc artifact

Một hệ thống evidence cần budget rõ:

- **Per-test:** tối đa X event records, Y KiB application log, Z KiB container log tail.
- **Per-run:** giới hạn tổng artifact, số thất bại được xuất full diagnostics.
- **Per-container:** dùng bounded buffer hoặc Docker log retention; không gọi `getLogs()` liên tục trong vòng polling.
- **Per-item:** cắt message/stack sau kích thước cho phép và đánh dấu truncated.
- **Retention:** cấu hình chính sách lưu artifacts theo nhu cầu vận hành và độ nhạy dữ liệu.
- **Access:** CI job/artifact access dựa quyền; không public artifacts chứa nội dung nội bộ.
- **Expiry:** xóa artifacts hết hạn theo policy; không giữ vô hạn toàn bộ stack/broker logs.
- **Naming:** run ID/test case slug, không ghép trực tiếp raw HTTP path/user input vào filename.

### Bản ghi truncated vẫn có ích

~~~json
{
  "source": "postgres-container",
  "correlationId": null,
  "window": "failure-nearby",
  "truncated": true,
  "maxBytes": 65536,
  "encoding": "UTF-8",
  "recordCountObserved": null
}
~~~

Dòng trên thể hiện rõ **giới hạn của nguồn**: PostgreSQL container log không có correlationId theo mặc định, phần tail bị cắt và không thể suy ra toàn bộ record count. Không tạo false confidence bằng cách viết `truncated=false` nếu collector đã bỏ bớt phần trước.

### Phân biệt bản gốc và báo cáo đã lọc

Nếu chính sách cho phép giữ raw diagnostic ở môi trường an toàn riêng, báo cáo CI thông thường vẫn nên là phiên bản **sanitized và bounded**. Không tạo một secret-bearing original file rồi chỉ xóa phiên bản báo cáo; artifact/console có thể còn bị lưu.

## 30. Tích hợp CI: log, report và artifact có thể truy hồi

Một run CI tối thiểu nên có:

1. **JUnit XML**: pass/fail, test class/method, exception class, elapsed.
2. **Application stdout/stderr**: các log app được kiểm soát level, correlation fields.
3. **Container diagnostic excerpt** khi test fail: PostgreSQL/Kafka/MinIO, chỉ các nguồn liên quan.
4. **Structured failure evidence**: `runId`, `testCase`, `correlationId`, `operationId`, DB/HTTP/Kafka observations, truncated flags.
5. **CI environment facts**: commit revision, test profile, Docker/Testcontainers image tags, Java/Spring version theo build metadata.
6. **Attachment policy**: redact, size cap, retention, quyền truy cập.

Không cần ép một format vendor-specific nếu build system chưa có. Một báo cáo có thể là sanitized JSON/YAML/Markdown được JUnit extension/test runner đính kèm qua CI artifact mechanism có sẵn — nhưng **bài này không tạo artifact file phụ**, vì worker chỉ được ghi đúng Markdown/YAML được giao.

### Ví dụ cấu trúc một failure report

~~~text
Test: OrderWorkflowIT.createOrder_whenInventory503
Run: ci-184   Revision: 47fa...
Correlation: 9f2d1e6a-0c98-4545-a204-73b51caba9d4
Operation: op-7

Expected:
  HTTP 201, DB order ACTIVE, outbox one event

Observed:
  HTTP 503, errorCode UPSTREAM_UNAVAILABLE
  DB order absent, outbox absent
  Inventory WireMock requests 1, status 503

Application evidence:
  order.create.started
  inventory.lookup.failed attempt=1 errorCode=UPSTREAM_503
  order.create.rejected

Container evidence:
  PostgreSQL server: no relevant error found in bounded tail
  Kafka broker: no publish expected because DB rolled back

Cleanup:
  HTTP client pool leased=0
  JDBC pool active=0
  Test-owned job attempts=0
  No leftover fixture IDs
~~~

Các giá trị chỉ là **ví dụ report**; để phát biểu “JDBC active=0” hoặc “no leftover fixture” trong report thực, harness phải đo và xác minh sau quiescence. Không tự gán successful cleanup dựa vào việc test method đã return.

### Failure diagnostics không được làm che lỗi gốc

Nếu collector ném exception trong lúc report, test vẫn phải giữ failure nguyên thủy. Có thể thêm suppressed exception/diagnostic warning về collector failure, nhưng đừng thay `AssertionFailedError` bằng “unable to get Docker logs” mà không còn thông tin assertion. Collector nên chạy có deadline/size cap để không biến một CI failure thành job treo vô hạn.

## 31. Isolation giữa tests: ngăn log và IDs của ca khác nhiễm vào bằng chứng

Một Spring ApplicationContext hoặc Kafka/Testcontainers instance có thể được **chia sẻ** giữa nhiều test methods/classes. Khi đó có thể xảy ra:

- ListAppender của test A vẫn attach khi test B chạy.
- Global `CapturedOutput` chứa log của test chạy parallel.
- `MDC` của request A còn trong executor thread lúc job B bắt đầu.
- Kafka event từ test A được consume khi test B đang assert log/event count.
- Container log không mang test ID nên tail chứa startup/requests của nhiều tests.
- Một WireMock reset xóa journal/stubs của test đang chạy.
- Singleton mutable `correlationId` test probe bị thay giá trị.
- ApplicationContext cache giữ bean tới khi class khác dùng cùng context.
- Database fixture của test A chưa cleanup, test B query count trên toàn bảng.

### Nguyên tắc cách ly

| Tầng | Cách làm |
| --- | --- |
| HTTP | Mỗi test có correlationId riêng; assert response theo ID |
| Business | Unique operationId/orderId/jobId; query đúng ID |
| Kafka | Event ID, topic/group namespace hoặc test observer group riêng |
| Database | Committed fixture với test-run IDs; cleanup theo đúng ID |
| WireMock | Server riêng hoặc reset khi không có tests song song/in-flight |
| Spring logs | Scope events theo logger + correlation ID, không giữ appender sau test |
| MDC | Snapshot/restore trong `finally` ở mọi boundary |
| Executor | TaskDecorator/context propagation, await submitted workers |
| Testcontainers logs | Gắn container instance, time window và source rõ |
| CI artifacts | Filename từ sanitized run/test ID; không ghi đè report |
| Spring context | Dùng `@DirtiesContext` khi thực sự làm bẩn context, không thay cleanup |

### Khi nào có thể chạy parallel?

Test thuần HTTP/API có per-request IDs, database test namespace, independent containers và không đổi global logger config có thể chạy song song nếu application supports. Các tests mutate static Logback appenders, global clock, global WireMock stubs, Kafka shared topics hoặc container lifecycle thường cần **isolation/serialization**. Đừng chỉ lọc log theo ID rồi cho rằng contention của resources đã được giải quyết.

## 32. False positives và false negatives khi assert log

| Anti-pattern | Vì sao sai | Cách tốt hơn |
| --- | --- | --- |
| Assert toàn bộ log string exact | Timestamp/thread/stack thay đổi | Assert structured event fields |
| Dùng contains("ERROR") | Lỗi từ test/container khác cũng match | Filter correlationId/source |
| Chỉ chờ logger output | Log có thể async | Await business state/worker terminal |
| Dùng `Thread.sleep(500)` để đợi log | CI scheduling jitter | Completion probe/flush |
| Coi app log = container log | Khác process/stream | Thu từng nguồn tách biệt |
| Lấy Docker logs để chứng minh DB commit | Server không log mọi commit | Query committed DB state |
| Coi Kafka broker log là payload journal | Broker log thường không chứa business message | Consumer/outbox projection |
| Coi MDC tự propagate qua @Async | Thread khác không có context mặc định | TaskDecorator/propagator |
| Quên MDC.remove trong listener | Record B thừa ID của A | Finally restore/clear |
| Đọc ListAppender từ nhiều threads | ArrayList/race | Thread-safe bounded event probe |
| Reset WireMock quá sớm | Xóa request evidence | Capture before reset, after quiescence |
| Đóng container trước lấy log | Mất khả năng snapshot | Gather before lifecycle teardown |
| Log raw response body để debug | Secret/PII leak | Allowlist fields/redaction |
| Grep một trace ID cố định | Trace SDK tạo ID động | Check format/propagation relation |
| Không có relevant log ⇒ service không chạy | Logging level/sampling/exporter có thể bỏ | Assert request journal/DB/event |
| Test log success ⇒ business success | Log có thể trước commit | Assert durable state |
| Thu logs liên tục không limit | Memory/artifact bloat | Bounded capture + truncated flag |

**Bài học:** Log evidence có thể sai theo hai hướng — *false positive* khi log không thuộc test vẫn làm assert pass, và *false negative* khi ứng dụng đúng nhưng log chưa flush hoặc format khác. Vì thế định danh tương quan và nguồn dữ liệu có thẩm quyền là nền tảng.

## 33. Ma trận kiểm thử cho application/container/correlation evidence

| Ca kiểm thử | Cách kích hoạt | Bằng chứng mong đợi |
| --- | --- | --- |
| Header hợp lệ | HTTP với UUID | Echo header, MDC/event có đúng ID |
| Header thiếu | HTTP không header | Sinh ID mới đúng format, echo |
| Header quá dài/CRLF | Input độc hại | Không echo raw, không log injection |
| API exception | Downstream 503 | Response error + correlation ID |
| HTTP outbound propagation | WireMock stub | Request header cùng ID |
| @Async worker | Trigger job qua API | Worker event có ID/jobId, không rò |
| Thread reuse | Hai jobs ID A/B | Không ghi nhầm ID A trong job B |
| Kafka producer | Outbox publish | Record header eventId/correlation |
| Kafka consumer | Deliver A rồi B | Listener context khôi phục sạch |
| Kafka duplicate/redelivery | Replay same eventId | One logical projection, logs có attempt |
| PostgreSQL failure | SQLSTATE/fault | App errorCode + DB rollback evidence |
| PostgreSQL server diagnostic | Lock timeout/deadlock | Container log nếu configured + DB query |
| Container startup fail | Invalid config/test image | Startup stderr/tail giúp chẩn đoán |
| WireMock 503 | External fault | Journal hit count/status và app event |
| HTTP parser failure | Invalid JSON | Error event, response pool recovered |
| DB commit vs log order | Simulated commit failure | Không log “committed” sai thời điểm |
| Background exception after 202 | Async fault | Job FAILED/state, log đúng job ID |
| Test failure snapshot | Assertion fail | Structured package theo test ID |
| Teardown error | Cleanup fault | Original failure giữ, cleanup diagnostics |
| Full log buffer | High-volume events | Truncated flag, bounded memory |
| Secret marker | Synthetic auth token | Không xuất hiện trong captured logs |
| Container logs có nhiều tests | Shared Docker instance | Source/run/window rõ, không suy giả |
| Appender attach/detach | Fail assertion giữa test | Không còn appender leaked |
| Rerun parallel | Repeated suite | Unique IDs, no stale MDC/log mix |
| CI artifact | Failing test | Retention/access/size cap hợp lệ |

Đây là **ma trận coverage**, không phải yêu cầu mọi case dùng một test class hoặc mọi test phải chạy hết Kafka/PostgreSQL/MinIO. Chọn đúng boundary theo use case; có thể chia logging-contract, HTTP integration, messaging integration và failure-evidence smoke tests.

## 34. Bài thực hành: tạo chuỗi bằng chứng cho một đơn hàng lỗi

**Bối cảnh:** Spring Boot Order API dùng PostgreSQL transaction, gọi Inventory Provider qua HTTP và phát Kafka `OrderPlaced` qua outbox. Test `OrderWorkflowIT` đôi lúc thất bại trên CI nhưng report hiện chỉ HTTP status mismatch.

Thực hiện:

1. Vẽ sơ đồ các process/resources: JUnit, Spring API, PostgreSQL Testcontainers, WireMock, Kafka Testcontainers, consumer.
2. Định nghĩa `correlationId`, `operationId`, `eventId` và `runId`: format, scope, ai sinh, truyền vào đâu.
3. Viết `OncePerRequestFilter` validate/normalize/echo `X-Correlation-ID` và restore MDC trong `finally`.
4. Thêm stable structured event names cho controller/service/transaction/error boundary, không log raw body/credentials.
5. Gắn `RestClient` interceptor truyền header đã chuẩn hóa sang Inventory WireMock.
6. Viết test HTTP valid/invalid/missing correlation header, kiểm response header và downstream request journal.
7. Viết `MdcCopyingTaskDecorator` hoặc dùng context propagation chính thức đang có để `@Async` worker giữ ID; test cross-request thread reuse.
8. Gắn correlation ID/event ID vào Kafka record headers từ outbox, listener đọc/validate và restore MDC sau từng record.
9. Dựng PostgreSQL Testcontainers với migration thật; kiểm committed DB row/outbox/projection theo `operationId`.
10. Thu Spring log bằng `OutputCaptureExtension` cho test đơn giản; dùng Logback ListAppender/test sink nếu cần kiểm structured MDC fields.
11. Tạo partner `503` và invalid JSON bằng WireMock; assert HTTP error/DB rollback đồng thời thu error events.
12. Thu PostgreSQL/Kafka container log qua `getLogs` khi có fault; ghi source/time window, không mặc định log có business ID.
13. Tạo collector bounded theo `TestEvidenceKey`: app events, HTTP observations, DB state, container tails, truncated flags.
14. Đăng ký JUnit failure extension; chụp trước cleanup khi test fail và xác minh post-cleanup state sau worker quiescence.
15. Viết test với synthetic secret marker, assert không có marker trong stdout/event package.
16. Chạy hai requests A/B trên shared executor/Kafka listener, xác minh không rò correlation/MDC.
17. Chạy suite hai lần, có cả case fail trong teardown; kiểm không có listener/appender/gate còn sót và không có artifact quá lớn.
18. Viết mẫu CI failure report gồm expected/actual, correlationId, operationId, app events, WireMock hit count, DB/outbox observations, container excerpt có giới hạn và cleanup state.

**Tiêu chí hoàn thành:** Với một test lỗi có chủ đích, người đọc report có thể chỉ ra **request nào**, **operation nào**, **service/dependency nào lỗi**, **DB đã commit hay rollback**, **Kafka có publish/consume không**, **worker còn chạy không**, và **log nào đến từ JVM/container nào**; mọi dữ liệu đều sanitized và có thể trace bằng IDs. Không có report “PASS” chỉ vì application log chứa success khi database không có committed state.

## 35. Checklist review và tổng kết

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đã phân biệt assertion với diagnostic evidence? | HTTP/DB/outbox assertions độc lập với logs |
| Có biết app log và container log khác nguồn? | JVM stdout vs Docker PostgreSQL/Kafka |
| Correlation ID có format/length policy? | Validate/normalize tests |
| Header bị thiếu hoặc độc hại có xử lý? | Generate, no raw echo |
| Có trả correlation ID trong response lỗi? | Error-path HTTP test |
| MDC có restore trong finally? | Thread reuse A/B |
| Log event names và error codes ổn định? | Structured logging contract |
| Có log đúng stage/attempt/commit semantics? | No false “committed” event |
| HTTP outbound có truyền correlation? | WireMock request journal |
| Có giữ traceparent theo instrumentation? | No fabricated trace IDs |
| Có phân biệt trace/span ID với operation/event ID? | Propagation model |
| @Async có propagation qua executor? | TaskDecorator/context tests |
| Kafka producer có eventId/correlation header? | Consumer observation |
| Kafka listener không rò MDC giữa records? | Two-record test |
| Có dùng OutputCaptureExtension đúng phạm vi? | App console logs only |
| Logback appender có detach/stop trong finally? | No leaked appender |
| Async capture có chờ worker trước snapshot? | Completion/quiescence |
| Container logs lấy đúng container và lifecycle? | Testcontainers getLogs/followOutput |
| Có tránh suy DB commit từ PostgreSQL log? | Query durable DB state |
| Có dùng pg_stat_activity/SQLSTATE khi cần? | Scoped diagnostic query |
| Kafka broker log không bị coi là message journal? | Actual event/offset/projection evidence |
| Có gom failure timeline theo IDs? | Per-test report |
| Có xử lý clock skew giữa processes? | Causal/commit ordering |
| Có bounded log buffer và truncated flag? | Size cap + metadata |
| Có chặn raw token/password/PII trong logs? | Synthetic secret regression |
| Report CI có retention/access controls? | Artifact policy |
| JUnit failure capture không che lỗi gốc? | Original assertion preserved |
| Có hai pha snapshot nếu teardown xóa evidence? | Before cleanup + after quiescence |
| Có không xóa fixture khi worker còn chạy? | Await terminal/complete |
| Không reset shared WireMock quá sớm? | Test isolation |
| Không giả định log output là ổn định khi chạy parallel? | Scoped capture, namespace |
| Có dùng correlation ID nhưng không làm security token? | Auth decisions independent |
| Có repeated-run chứng minh không còn state/log leak? | CI rerun |
| Bài test có mô tả giới hạn nguồn bằng chứng? | NOT_OBSERVED/UNKNOWN rõ ràng |

**Tổng kết:** Một assertion cho biết **hành vi có đúng hay không**; một hệ thống thu thập bằng chứng tốt giúp xác định **vì sao** nó sai mà không phải chạy lại CI nhiều lần. Với kiểm thử tích hợp, cần đặt mã tương quan ở đúng ranh giới HTTP/messaging/background work, phát application logs có cấu trúc và cleanup MDC đúng thread, thu container logs đúng process, rồi liên kết với PostgreSQL committed state, Kafka event và HTTP request journal.

**Ghi nhớ:** Đừng chỉ “in thêm log”. Hãy tạo một **dòng bằng chứng có định danh, giới hạn, được bảo vệ dữ liệu và có thứ tự nhân quả**, trong đó HTTP/DB/event assertions vẫn là nguồn xác minh nghiệp vụ. Khi test thất bại, báo cáo phải giúp tìm đúng request, đúng dependency, đúng transaction và đúng cleanup issue — mà không làm lộ secret hoặc tạo flaky test mới.




