# Truyền traceparent, correlation ID và ngữ cảnh xuyên lời gọi

Một request `POST /api/orders` đi vào Orders Service, gọi Inventory để giữ hàng, Payment để thanh toán rồi nhận `503` từ Inventory ở lần gọi đầu. Nếu chỉ có log “HTTP 503” ở từng service, rất khó trả lời: lời gọi nào thuộc cùng yêu cầu của người dùng, nhánh nào chậm, attempt nào thất bại và ngữ cảnh có bị mất khi chuyển sang asynchronous worker không? **Distributed tracing** và **correlation ID** giúp ghép các sự kiện thành một luồng có thể kiểm chứng.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — thiết kế HTTP client tin cậy cho ứng dụng tích hợp, từ URI/header/method/response đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử mạng bất thường — bài thuộc chương **Quan sát lời gọi** và tập trung vào **truyền `traceparent`, correlation ID và ngữ cảnh xuyên lời gọi**. Trọng tâm là hành vi **outbound HTTP client**: liên kết span hiện tại với span ở downstream, bảo toàn correlation ID theo contract và chẩn đoán đúng khi async/retry xảy ra.

> **Nguyên tắc:** `traceparent` dùng cho quan hệ tracing; correlation ID là định danh theo hợp đồng riêng; `tracestate` và `baggage` có semantics riêng. Không tự nối chuỗi để tạo traceparent, không coi metadata do client gửi là quyền truy cập, không để ngữ cảnh rơi mất qua thread/reactive boundary và không ghi secrets hay PII vào trace/log.

Các hostname `orders.example`, `inventory.example`, IDs, payloads đều minh họa. Ví dụ chủ yếu áp dụng Java 17+/21, Spring Framework 6.1+/WebFlux và OpenTelemetry Java API; cấu hình cụ thể phụ thuộc phiên bản thực tế.

## 1. Một luồng Orders → Inventory → Payment cần quan sát những gì?

~~~mermaid
sequenceDiagram
    participant U as API caller
    participant O as Orders
    participant I as Inventory
    participant P as Payment
    U->>O: POST /api/orders
    Note over O: SERVER span, trace T
    O->>I: GET /stocks, client span A, trace T
    Note over I: SERVER span, parent A
    I-->>O: 503
    O->>I: Retry GET, client span B, trace T
    Note over I: SERVER span, parent B
    I-->>O: 200
    O->>P: POST /payments, client span C, trace T
    Note over P: SERVER span, parent C
    P-->>O: 201
    O-->>U: 201
~~~

### 1.1. Ba câu hỏi khác nhau

| Câu hỏi | Cơ chế | Kết quả mong đợi |
| --- | --- | --- |
| Các spans thuộc cùng distributed trace? | `trace-id` | Orders/Inventory/Payment chia sẻ trace ID |
| Span downstream là con của span nào? | `parent-id` trong `traceparent` | Inventory SERVER span nhận parent là Orders CLIENT span |
| Đây có phải cùng một logical business operation? | `X-Correlation-ID` theo contract | Logs qua các hệ thống có cùng correlation ID |

Trace ID có thể phục vụ tra cứu logs/traces. Correlation ID có thể tồn tại độc lập, đặc biệt khi có middleware không hỗ trợ trace, đối tác third-party hay yêu cầu hỗ trợ khách hàng. Hai giá trị có thể được thiết kế trùng nhau ở một hệ thống, nhưng **không tự động đồng nghĩa**.

### 1.2. Dấu hiệu context đã đứt

~~~text
Orders SERVER span: trace A
  + Inventory HTTP CLIENT span: trace A

Inventory SERVER span: trace B (root mới)
  + Inventory DB span: trace B
~~~

Backend nhìn thấy hai traces riêng, khó tự suy ra quan hệ cha–con chỉ từ hostname và thời gian. Cùng correlation ID trong logs giúp khoanh vùng, nhưng không thay thế việc extract/inject distributed trace context.

## 2. Trace, span, traceparent và correlation ID

- **Trace**: đồ thị các operations liên quan trong workflow.
- **Span**: một operation có start/end, status, attributes, events, parent hoặc links.
- **Trace ID**: định danh toàn trace; theo W3C v00 là 16 bytes, 32 ký tự hex.
- **Span ID**: định danh một span; 8 bytes, 16 ký tự hex.
- **Parent span**: operation gây ra current operation. Span downstream được nối vào graph thông qua parent ID.
- **Span links**: liên kết những operations không có quan hệ parent đơn nhất, ví dụ batch/fan-in hoặc messaging.
- **Correlation ID**: ID ổn định theo phạm vi application/business đã quy ước, không phải W3C bắt buộc.

~~~text
Trace T
Orders SERVER span S1
  + Inventory CLIENT attempt 1 span S2
       + Inventory SERVER span S3
  + Inventory CLIENT attempt 2 span S4
       + Inventory SERVER span S5
  + Payment CLIENT span S6
       + Payment SERVER span S7
~~~

Mọi span trên có **cùng trace ID**, nhưng **span IDs khác nhau**. Không dùng một span ID duy nhất cho tất cả hops.

### 2.1. Bảng các ID thường gặp

| ID/header | Phạm vi | Có thay đổi giữa hops? |
| --- | --- | --- |
| Trace ID | Distributed trace | Thường giữ nguyên khi propagation đúng |
| Span ID | Một span | Có, mỗi span một ID |
| Parent ID trong outgoing traceparent | Span ID của current outbound operation | Có, theo client span |
| `X-Correlation-ID` | Logical operation | Thường giữ nguyên theo contract |
| `X-Request-ID` nếu định nghĩa per-hop | Một HTTP request/hop | Có thể đổi ở mỗi hop |
| Order ID/payment ID | Resource nghiệp vụ | Không phải tracing credential/ID |

Định nghĩa rõ phạm vi và chủ sở hữu từng header. Đừng để một nhóm coi `X-Request-ID` là ID xuyên toàn workflow, nhóm khác tạo lại nó ở mỗi hop mà không có contract chung.

## 3. W3C Trace Context: định dạng traceparent

[W3C Trace Context](https://www.w3.org/TR/trace-context/) chuẩn hóa `traceparent` và `tracestate`:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorname=opaque
~~~

### 3.1. Bốn thành phần của phiên bản 00

~~~text
traceparent = version - trace-id - parent-id - trace-flags
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                │
│  │                                │                + flags
│  │                                + parent-id (16 hex)
│  + trace-id (32 hex)
+ version (2 hex)
~~~

| Field | Kích thước | Giá trị minh họa |
| --- | --- | --- |
| `version` | 2 hex | `00` |
| `trace-id` | 32 hex / 16 bytes, không toàn zero | `4bf92f3577b34da6a3ce929d0e0e4736` |
| `parent-id` | 16 hex / 8 bytes, không toàn zero | `00f067aa0ba902b7` |
| `trace-flags` | 2 hex | `01` (sampled bit bật) |

Với **version `00`**, header có đúng **55 ký tự ASCII**, gồm ba dấu gạch nối. `ff` là version không hợp lệ. Định dạng tương lai có quy tắc forward compatibility; không tự thay parser W3C bằng regex cứng duy nhất nếu SDK có thể cập nhật.

### 3.2. Giữ trace-id, đổi parent-id qua mỗi client span

Orders tạo span CLIENT để gọi Inventory; propagator gửi:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-7e64123af8a12345-01
~~~

Inventory extract và tạo một SERVER span **mới**, mang cùng trace ID và có remote parent span ID `7e64123af8a12345`. Khi Orders gọi Payment, outgoing parent-id thường là span ID của **Payment CLIENT span mới**, không phải giữ nguyên parent-id ở Inventory.

### 3.3. Sampling flag không phải bảo đảm export

`01` trong ví dụ thể hiện sampled bit; `00` thể hiện bit này tắt. Đây là tín hiệu cho sampling decision, không cam kết mọi span sẽ được xuất hiện ở backend. SDK sampler, collector, exporter, storage policy và trust boundary còn quyết định kết quả. Không để một client Internet ép hệ thống ghi dữ liệu không giới hạn chỉ bằng cách đặt flag.

### 3.4. Invalid traceparent

~~~http
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01
traceparent: not-a-traceparent
~~~

W3C yêu cầu bỏ qua `traceparent` không hợp lệ. Inbound instrumentation có thể khởi tạo root trace mới; **không biến lỗi tracing header thành lỗi authentication**, không crash business request và không ghép bừa vào ID giả. Giới hạn header length/count tại gateway và để propagator chuẩn parse.

### 3.5. Header names không phân biệt hoa/thường

`traceparent` lowercase là cách gửi được khuyến nghị; HTTP receiver phải xử lý header name case-insensitive. Không dùng casing để phân loại trusted hay untrusted caller.

## 4. Tracestate: dữ liệu của tracing vendors

`tracestate` mang metadata theo grammar W3C để hỗ trợ vendors, sampling và interoperability:

~~~http
tracestate: vendor1=stateA,vendor2=stateB
~~~

Nó **không phải** chỗ nhét bearer token, user email, raw request JSON hay arbitrary business data. Propagator cần cập nhật đúng phần vendor sở hữu, truyền những entries phù hợp theo quy tắc thứ tự và kích thước của đặc tả. Không tự `split(",")` rồi ghi đè/sắp xếp tùy ý.

Khi `traceparent` invalid, xử lý `tracestate` nhất quán với W3C thay vì giữ metadata mồ côi để nối vào trace mới. Nếu migrate B3/Jaeger/W3C, cấu hình một tập propagators tương thích và kiểm thử rằng một inbound request không tạo hai trace roots do các instrumentation dùng headers khác nhau.

## 5. Baggage: ngữ cảnh ứng dụng được truyền riêng

[W3C Baggage](https://www.w3.org/TR/baggage/) cho phép truyền các cặp metadata trong header khác:

~~~http
baggage: feature-variant=control,region=apac
~~~

`baggage` **độc lập** với `traceparent` và `tracestate`. Có thể dùng cho một số metadata không nhạy cảm, nhưng **không** dùng nó để cấp quyền, xác định tenant được phép truy cập hoặc truyền credentials. Tại trust boundary, caller có thể tự đặt mọi giá trị.

| Dữ liệu | Có nên truyền trong baggage? | Lý do |
| --- | --- | --- |
| Feature cohort không nhạy cảm | Có thể nếu policy cho phép | Giúp phân tích workflow |
| Region chung `apac` | Có thể | Không trực tiếp định danh người dùng |
| Email, phone, customer name | **Không** | PII dễ bị lan rộng |
| Bearer token, API key, cookie | **Không** | Rò rỉ credentials |
| Payment card hoặc nguyên body | **Không** | Dữ liệu nhạy cảm, quá kích thước |
| Tenant ID nhận trực tiếp từ user | **Không** dùng làm principal | Có thể bị giả mạo |
| Arbitrary HTTP headers | **Không** mặc định | Injection, size/metadata leak |

Giới hạn số baggage entries, tổng bytes và tập keys được phép. Một SDK có thể propagate nhiều key/value qua tất cả outbound calls; khi request sang đối tác ngoài trust domain, nên có chính sách **strip/filter baggage**, không chỉ sửa `Authorization`. W3C Baggage đề cập các mức bảo đảm tương thích, nhưng service vẫn có thể đặt policy bảo mật hẹp hơn cho dữ liệu mình tạo và phát đi.

## 6. Correlation ID: định danh của logical operation theo contract

Không có một định dạng W3C bắt buộc cho `X-Correlation-ID`. Một tổ chức có thể dùng `X-Request-ID`, `X-Correlation-ID` hoặc convention riêng. Ví dụ trong bài:

~~~http
X-Correlation-ID: req-3f27a91e58
~~~

### 6.1. Vòng đời correlation ID

1. **Inbound:** nhận ID từ caller được phép theo policy, kiểm format/length; nếu thiếu hoặc sai thì tạo mới.
2. **In-process:** lưu ID trong request/workflow context cùng với thông tin logging.
3. **Outbound:** chuyển ID tới những dependencies có hợp đồng chấp nhận.
4. **Retry:** giữ một ID cho logical operation, không tự tạo ID mới ở từng attempt trừ contract chỉ định per-hop.
5. **Response:** có thể trả ID để bộ phận hỗ trợ truy vấn log; không coi nó là xác nhận user đã được authorize.
6. **Async/background:** truyền ID sang worker hoặc message metadata theo policy, tránh rơi mất sau khi HTTP request kết thúc.

### 6.2. Kiểm tra chuỗi inbound và sinh ID nội bộ

Giả sử API chấp nhận ASCII `A–Z a–z 0–9 _ -` với chiều dài 1–64:

~~~java
import java.util.UUID;
import java.util.regex.Pattern;

public final class CorrelationIds {
    private static final Pattern SAFE =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private CorrelationIds() {}

    public static String select(String incoming) {
        if (incoming != null && SAFE.matcher(incoming).matches()) {
            return incoming;
        }
        return "req-" + UUID.randomUUID();
    }
}
~~~

Đây là **contract của application**, không phải parser traceparent. Nếu inbound public dễ bị spoof (attacker dùng ID giống request của người khác để gây nhầm log), policy mạnh hơn là **luôn tự sinh trusted correlation ID**, và lưu giá trị incoming đã validate như metadata `externalRequestId` riêng. Nếu giá trị do trusted ingress gateway cấp, có thể chấp nhận theo một trust policy đã xác định. Không chấp nhận CR/LF/tab/control characters để tránh log forging.

### 6.3. Không tự biến correlation ID thành trace ID

~~~text
X-Correlation-ID: req-3f27a91e58
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Hai giá trị có syntax và mục đích khác nhau. Khi muốn logs tìm bằng trace ID, hãy lấy `Span.current().getSpanContext().getTraceId()` hoặc trace field do tracing/SLF4J instrumentation cung cấp; không cần đổi định dạng correlation ID. Có thể lưu **cả hai** trong log để hỗ trợ tìm nhanh.

### 6.4. Stable ID khi retry

~~~text
Logical operation create-order
  correlationId = req-3f27a91e58
    + Inventory attempt 1: correlationId giữ nguyên, CLIENT span A
    + Inventory attempt 2: correlationId giữ nguyên, CLIENT span B
    + Payment attempt 1: correlationId giữ nguyên, CLIENT span C
~~~

Nếu cần biết attempt, thêm attribute/event có cardinality thấp như `attempt=1/2` trên span tương ứng. Không dùng một correlation ID mới cho mỗi attempt rồi khiến support không biết các attempts thuộc cùng operation.

## 7. Mô hình propagation: extract, scope, inject

~~~mermaid
flowchart LR
    A["HTTP inbound headers"] --> B["W3C extract"]
    B --> C["SERVER span + active context"]
    C --> D["HTTP CLIENT span"]
    D --> E["Propagator inject"]
    E --> F["HTTP outbound headers"]
    F --> G["Downstream extract"]
    G --> H["Downstream SERVER span"]
~~~

| Ranh giới | Việc cần làm | Nếu sai |
| --- | --- | --- |
| Inbound HTTP → server | Extract W3C, xác thực caller và chọn correlation ID | Mỗi service tạo root mới |
| Server span → business method | Duy trì active span/context | Log trong method thiếu trace ID |
| Business → outbound HTTP | Tạo CLIENT span và inject headers | Downstream tách trace |
| Thread/Executor boundary | Capture và restore context với `Scope` | Parent mất khi đổi thread |
| Reactor/WebFlux boundary | Context propagation theo subscriber | Đọc ThreadLocal của thread khác |
| Retry/redirect | Phân biệt logical operation và per-attempt spans | Chỉ thấy một attempt hoặc sai parent |
| Downstream ingress | Extract context và tạo SERVER span | Parent/trace ID không khớp |
| Export/log backend | Correlate trace IDs và spans | Header đúng nhưng trace vẫn không xuất hiện |

**Extract** lấy một distributed context từ inbound carrier; **inject** serialize current context vào outbound carrier. Các API như OpenTelemetry `TextMapPropagator` xử lý header grammar, format và compatibility. Đừng tự copy nguyên inbound `traceparent` rồi gửi cho mọi downstream: nó không cập nhật parent-id của **CLIENT span đang gọi**.

### 7.1. Propagation không tự đồng nghĩa với “đã export”

Một traceparent hợp lệ có thể đi qua hệ thống dù sampling/exporter không ghi bất kỳ span nào. Ngược lại, instrumentation có thể record spans nội bộ nhưng không inject propagation nếu propagator/HTTP client chưa được cấu hình. Khi debug, kiểm tra **ba bằng chứng riêng**:

- Request headers thực sự chứa traceparent đúng.
- Downstream SERVER span có trace ID/parent span ID đúng.
- SDK/collector/exporter có đường đưa spans tới backend, theo sampling và retention policy.

## 8. Trust boundary khi nhận trace headers

Inbound `traceparent`, `tracestate`, `baggage` và `X-Correlation-ID` là **input từ network**, không phải trust signal. Một request đến qua HTTPS/mTLS chứng minh danh tính theo các kiểm soát tương ứng, không chứng minh metadata tracing có thể được dùng để cấp quyền.

### 8.1. Chính sách ingress minh họa

~~~text
trusted service mesh ingress:
  Accept valid W3C propagation under size/grammar rules
  Honor or re-evaluate sampling based on local policy
  Accept approved correlation ID format
  Strip/allowlist baggage by trust domain

public internet ingress:
  Validate or regenerate correlation ID
  Parse W3C; reject malformed tracing context as tracing metadata
  May restart trace at trust boundary under security policy
  Do not use baggage as authenticated user identity
  Never copy arbitrary headers into logs
~~~

Nếu policy chủ động restart trace tại boundary, có thể ghi **link** hoặc internal mapping từ external trace ID theo audit constraints; đừng lặng lẽ tuyên bố quan hệ parent đã được giữ. Khi restart, downstream trace ID khác có chủ đích và phải có tài liệu giải thích.

### 8.2. Các kiểu tấn công và cách phòng vệ

| Dữ liệu | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| Trace ID do caller chọn | Log correlation spoofing, theo dõi chéo requests | Trust policy, validation, rotate/restart khi cần |
| Sampled flag | Sampling/storage cost abuse | Local/parent-based sampler policy và rate limits |
| Tracestate quá lớn | Header bloat/parser CPU | Header limits + standards-compliant parser |
| Baggage chứa tokens/PII | Rò rỉ sang downstream vendor | Allowlist/strip tại egress |
| Correlation ID với CR/LF | Log forging/header injection | Regex/length/canonical form |
| Raw URL/query trong spans | Lộ secrets hoặc cardinality lớn | Sanitization, route templates |
| Arbitrary remote span tags | High-cardinality metrics và log injection | SDK attribute limits, value filters |

Truyền trace context **không phải** truyền `Authorization`, CSRF token, tenant ACL hoặc user principal. Bất kỳ authorization/ownership nào vẫn phải do auth layer/server quyết định.

## 9. Chọn instrumentation trước khi tự viết headers

Có ba cách thường gặp:

| Cách | Khi nào phù hợp | Điều cần chú ý |
| --- | --- | --- |
| Spring Boot/Micrometer Tracing auto-config | Ứng dụng Spring Boot đã có Actuator/tracing bridge | Dùng auto-configured `RestClient.Builder`/`WebClient.Builder` |
| OpenTelemetry Java agent hoặc library instrumentation | Nhiều HTTP frameworks/clients, muốn giảm boilerplate | Kiểm phiên bản agent, semconv, duplicate spans |
| Manual OpenTelemetry API | Custom client, custom carrier, cần kiểm soát cụ thể | Tự tạo CLIENT span, inject đúng thời điểm, end span đúng |

**Ưu tiên instrumentation được hỗ trợ**. Nếu vừa dùng Java agent instrument `HttpClient`, vừa tự tạo `SpanKind.CLIENT` và inject một lần nữa, có thể xuất hiện hai client spans, tag bị ghi đè hoặc parent relationship khó hiểu. Nếu đã có auto instrumentation, chỉ bổ sung correlation ID theo contract và custom business spans khi thật sự có ý nghĩa.

### 9.1. Dấu hiệu auto instrumentation hoạt động

- Có SERVER span khi request vào Orders.
- Có CLIENT span khi Orders gọi Inventory.
- Request outbound chứa W3C `traceparent`.
- Inventory có SERVER span cùng trace ID và remote parent khớp CLIENT span.
- Các spans mang `service.name` khác nhau.
- Log correlation đúng và không lộ dữ liệu nhạy cảm.

Nếu chỉ thấy `X-Correlation-ID` trên request nhưng không có client span, chưa thể kết luận trace propagation đã hoạt động.

## 10. JDK HttpClient: inject OpenTelemetry context thủ công

JDK `java.net.http.HttpClient` không tự bảo đảm trace propagation chỉ vì request có header `Accept` và client hỗ trợ HTTP/2. Khi không dùng Java agent hoặc library instrumentation, ứng dụng có thể tạo CLIENT span và inject context với `OpenTelemetry.getPropagators().getTextMapPropagator()`.

### 10.1. Ví dụ lấy hàng từ Inventory

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.regex.Pattern;

public final class TracedInventoryClient {
    private static final Pattern SKU =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final HttpClient client;
    private final OpenTelemetry telemetry;
    private final Tracer tracer;

    public TracedInventoryClient(
            HttpClient client, OpenTelemetry telemetry) {
        this.client = client;
        this.telemetry = telemetry;
        this.tracer = telemetry.getTracer("orders.inventory-client");
    }

    public HttpResponse<String> getStock(
            String sku, String correlationId)
            throws IOException, InterruptedException {

        if (sku == null || !SKU.matcher(sku).matches()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (correlationId == null
                || !correlationId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid correlation ID");
        }

        URI uri = URI.create(
                "https://inventory.example/api/stocks/" + sku);

        Span span = tracer.spanBuilder("GET inventory stock")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();

        span.setAttribute("http.request.method", "GET");
        span.setAttribute("server.address", "inventory.example");

        try (Scope scope = span.makeCurrent()) {
            HttpRequest.Builder builder =
                    HttpRequest.newBuilder(uri)
                            .timeout(Duration.ofSeconds(3))
                            .GET();

            telemetry.getPropagators()
                    .getTextMapPropagator()
                    .inject(
                            Context.current(),
                            builder,
                            (carrier, key, value) ->
                                    carrier.setHeader(key, value));

            builder.setHeader(
                    "X-Correlation-ID", correlationId);

            HttpResponse<String> response = client.send(
                    builder.build(),
                    HttpResponse.BodyHandlers.ofString());

            span.setAttribute(
                    "http.response.status_code",
                    response.statusCode());
            if (response.statusCode() >= 400) {
                span.setStatus(StatusCode.ERROR);
            }
            return response;
        } catch (IOException | InterruptedException failure) {
            span.recordException(failure);
            span.setStatus(StatusCode.ERROR);
            if (failure instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            throw failure;
        } finally {
            span.end();
        }
    }
}
~~~

**Điều kiện chạy ví dụ:** `OpenTelemetry` phải được cấu hình SDK/tracer provider và một `TextMapPropagator` hỗ trợ W3C Trace Context; nếu dùng no-op API/propagator thì có thể không tạo được spans/headers mong đợi. Mã minh họa chỉ tạo **một span cho một lần gọi `send`** và dùng `BodyHandlers.ofString` để response body được đọc trước khi method trả về. Client dùng trong production cần cấu hình TLS, redirect, timeout, response size và URI allowlist riêng.

### 10.2. Tại sao inject sau khi tạo span?

~~~text
Inbound SERVER span được makeCurrent
  ↓
start CLIENT span cho GET Inventory
  ↓
makeCurrent(CLIENT span)
  ↓
propagator.inject(Context.current(), request builder)
  ↓
send HTTP request
  ↓
record status/error, end CLIENT span
~~~

Nếu inject **trước** khi tạo CLIENT span, outgoing `parent-id` có thể là span ID của Orders SERVER span thay vì Inventory CLIENT span; downstream bị mất một lớp trong hierarchy. Nếu copy inbound `traceparent` thay vì inject current context, có cùng vấn đề.

### 10.3. Không ghi đè headers tự động

Nếu OpenTelemetry Java agent đã instrument JDK HttpClient, mã manual trên có thể tạo **duplicate spans** hoặc `traceparent` bị ghi đè không nhất quán. Chọn một chủ sở hữu của HTTP client instrumentation; khi đã có auto instrumentation, dùng client bình thường và chỉ thêm `X-Correlation-ID` theo business contract. Không viết filter thứ hai chỉ để “chắc chắn có traceparent”.

### 10.4. Với streaming body, thời điểm end span phải có contract

`BodyHandlers.ofInputStream()` trả về headers trước khi body được consume hết. HTTP client instrumentation có thể end span sau headers hoặc sau một phần/toàn bộ body processing tùy implementation; [OpenTelemetry HTTP semconv](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) cho phép khác biệt này theo contract. Nếu tạo **manual business span** bao toàn download, chỉ kết thúc khi đã đọc/đóng body hoặc fail; nhưng không tự áp dụng quy tắc “HTTP CLIENT span phải chờ EOF” cho mọi instrumented HTTP engine.

Luôn bảo đảm đóng response body trên cả nhánh thành công và lỗi. Một HTTP connection rò rỉ sẽ gây pool starvation, và việc end span không tự đóng socket/body.

## 11. Spring Boot: dùng auto-configured RestClient và WebClient

Với Spring Boot có tracing dependencies và `ObservationRegistry`/Micrometer Tracing đã nối đúng propagators, cách ít lỗi nhất là inject `RestClient.Builder` hoặc `WebClient.Builder` do Spring Boot cấu hình sẵn. Theo [Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html), tự tạo `RestClient`/`WebClient` ngoài các builder đã cấu hình có thể làm automatic trace propagation không hoạt động.

### 11.1. RestClient từ injected builder

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class InventoryGateway {
    private final RestClient client;

    public InventoryGateway(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("https://inventory.example")
                .build();
    }

    public StockDto readStock(
            String sku, String correlationId) {
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .header("X-Correlation-ID", correlationId)
                .retrieve()
                .body(StockDto.class);
    }
}
~~~

`StockDto` là DTO của ứng dụng. `sku`/`correlationId` cần validate trước call. `RestClient.Builder` trên đây phải thực sự được Spring Boot tracing auto-configuration xử lý; chỉ có Spring Framework dependency mà không có ObservationRegistry/tracing bridge thì không có bảo đảm W3C propagation.

### 11.2. WebClient từ injected builder

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
public final class InventoryReactiveGateway {
    private final WebClient client;

    public InventoryReactiveGateway(WebClient.Builder builder) {
        this.client = builder
                .baseUrl("https://inventory.example")
                .build();
    }

    public Mono<StockDto> readStock(
            String sku, String correlationId) {
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .header("X-Correlation-ID", correlationId)
                .retrieve()
                .bodyToMono(StockDto.class);
    }
}
~~~

Đây là pattern client API; để gọi `readStock` từ reactive pipeline, truyền `correlationId` gắn với request một cách nhất quán hoặc lấy nó từ Reactor Context như phần sau. **Không** dựa vào một biến singleton mutable `currentCorrelationId`.

### 11.3. ObservationRegistry khác exporter

Spring Framework yêu cầu cấu hình `ObservationRegistry` để RestClient/WebClient tạo observations. Nhưng có observations **không đồng nghĩa** đã xuất trace: muốn end-to-end tracing phải có tracing handler/bridge, tracer SDK, propagator, exporter/collector và sampling cấu hình thích hợp. Spring Boot hỗ trợ auto-configured builders; khi tự dựng client manual có thể làm rõ:

~~~java
RestClient restClient = RestClient.builder()
        .observationRegistry(observationRegistry)
        .baseUrl("https://inventory.example")
        .build();

WebClient webClient = WebClient.builder()
        .observationRegistry(observationRegistry)
        .baseUrl("https://inventory.example")
        .build();
~~~

`observationRegistry` là bean do hệ thống cấu hình, không phải một registry mới tạo cho mỗi request. Nếu sử dụng auto-configured builder của Boot, không cần thiết tự thay thế nó bằng builder chưa được cấu hình chỉ để đặt `baseUrl`.

### 11.4. Những gì Spring không tự tạo cho bạn

- Không tự cấp một `X-Correlation-ID` thống nhất theo business contract nếu ứng dụng chưa xác định.
- Không tự biến `baggage` từ user thành dữ liệu được authorize.
- Không tự bảo đảm context sẽ theo custom `Executor`, thread pool, Reactor bridge bị tắt hay custom callbacks không instrumented.
- Không tự kiểm outbound SSRF/redirect/TLS policies chỉ vì đã inject tracing headers.
- Không tự bảo đảm backend nhận spans khi sampler/exporter cấu hình sai.

## 12. Truyền correlation ID trong blocking RestClient

Cách dễ audit nhất: truyền `correlationId` vào method như **tham số explicit** đã được validate tại ingress:

~~~java
StockDto readStock(String sku, String correlationId) {
    return client.get()
            .uri("/api/stocks/{sku}", sku)
            .header("X-Correlation-ID", correlationId)
            .retrieve()
            .body(StockDto.class);
}
~~~

Khi kiến trúc yêu cầu interceptor gắn ID tự động, hãy bảo đảm interceptor lấy dữ liệu từ **request scope hiện hành** chứ không từ một field global. Ví dụ cấu trúc minh họa:

~~~java
ClientHttpRequestInterceptor correlationInterceptor =
        (request, body, execution) -> {
            String id = CorrelationContext.requireCurrent();
            request.getHeaders().set("X-Correlation-ID", id);
            return execution.execute(request, body);
        };
~~~

`CorrelationContext.requireCurrent()` là abstraction do ứng dụng cài đặt cho blocking request scope, **không phải Spring API có sẵn**. Nếu dùng ThreadLocal/MDC, cần restore/clear trong `finally` và kiểm mọi path chuyển threads. Không tin `CorrelationContext` chứa request A khi đang xử lý request B trên một worker thread tái sử dụng.

### 12.1. Khi nào không nên dùng interceptor?

Nếu service gọi nhiều dependency và chỉ một trong số đó được phép nhận `X-Correlation-ID`, một interceptor global trên mọi RestClient có thể làm lộ metadata cho host khác. Tạo per-dependency clients với outbound policies riêng hoặc truyền explicit header tại operation tương ứng.

## 13. Spring WebFlux: Reactor Context không phải ThreadLocal

Trong Spring MVC blocking, một request thường sử dụng một thread trong một khoảng xử lý; MDC hoặc OTel current context có thể được giữ bằng ThreadLocal scope đúng cách. Nhưng `WebClient`/Reactor có thể chuyển threads qua `publishOn`, `subscribeOn`, callbacks và async scheduler. **Reactor Context gắn với subscription**, không đồng nhất với bất kỳ thread cụ thể nào.

### 13.1. Truyền correlation ID qua Reactor Context

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveStockService {
    public static final String CORRELATION_KEY = "correlation.id";

    private final WebClient inventory;

    public ReactiveStockService(WebClient inventory) {
        this.inventory = inventory;
    }

    public Mono<StockDto> getStock(String sku) {
        return Mono.deferContextual(view -> {
            String correlationId = view.get(CORRELATION_KEY);
            return inventory.get()
                    .uri("/api/stocks/{sku}", sku)
                    .header("X-Correlation-ID", correlationId)
                    .retrieve()
                    .bodyToMono(StockDto.class);
        });
    }
}
~~~

Caller cấp ID vào subscription:

~~~java
String id = CorrelationIds.select(inboundCorrelationId);
Mono<StockDto> operation = stockService.getStock("SKU-42")
        .contextWrite(ctx -> ctx.put(
                ReactiveStockService.CORRELATION_KEY, id));
~~~

Khi `operation` được subscribe, `deferContextual` đọc ID từ Reactor Context của chính subscription đó. ID không được cất vào một field trên singleton `ReactiveStockService`. `view.get` sẽ phát lỗi nếu key không có: đây là **fail-closed policy** của ví dụ; production có thể thiết kế một ingress filter tạo ID và gắn context ở boundary.

### 13.2. Một anti-pattern phổ biến trên event loop

~~~java
// Dễ sai nếu MDC ở đây không thuộc subscription đang chạy.
String id = org.slf4j.MDC.get("correlationId");
return webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .header("X-Correlation-ID", id)
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

Nếu Reactor Context ↔ ThreadLocal bridging chưa được cấu hình và kiểm thử, `MDC.get` có thể trả null/ID của request khác. Đừng dựa vào kết quả local test chạy một thread duy nhất. Dùng context propagation do framework hỗ trợ hoặc explicit Reactor Context.

### 13.3. Không copy mọi Context value sang HTTP header

Reactor Context có thể chứa principal, security context, transaction metadata, logging values và tracing context. Không serialize toàn bộ Reactor Context thành `baggage` hoặc custom headers. Chỉ inject **các headers đã được policy cho phép**, còn W3C tracing context dùng propagator riêng.

## 14. WebClient tự inject OpenTelemetry khi không có instrumentation tự động

Một số ứng dụng custom hoàn toàn HTTP instrumentation và dùng OpenTelemetry API trực tiếp. Khi ấy cần biết **current OpenTelemetry context của subscription**, không chỉ gọi `Context.current()` tùy tiện trên Reactor event loop.

### 14.1. Filter minh họa dùng context được gắn tường minh

~~~java
import io.opentelemetry.context.propagation.TextMapPropagator;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

public final class OTelWebClientFilters {
    public static final String OTEL_CONTEXT_KEY =
            "otel.context";

    private OTelWebClientFilters() {}

    public static ExchangeFilterFunction inject(
            TextMapPropagator propagator) {

        return (request, next) -> Mono.deferContextual(view -> {
            if (!view.hasKey(OTEL_CONTEXT_KEY)) {
                // Policy minh họa: không tự đoán parent context.
                return next.exchange(request);
            }

            io.opentelemetry.context.Context otelContext =
                    view.get(OTEL_CONTEXT_KEY);
            ClientRequest.Builder builder =
                    ClientRequest.from(request);

            builder.headers(headers ->
                    propagator.inject(
                            otelContext,
                            headers,
                            (carrier, key, value) ->
                                    carrier.set(key, value)));

            return next.exchange(builder.build());
        });
    }
}
~~~

Caller gắn context tương ứng với operation:

~~~java
io.opentelemetry.context.Context captured =
        io.opentelemetry.context.Context.current();

Mono<StockDto> call = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .contextWrite(ctx -> ctx.put(
                OTelWebClientFilters.OTEL_CONTEXT_KEY,
                captured));
~~~

**Giới hạn rất quan trọng:** filter chỉ **inject context đã được cung cấp**, **không tự tạo HTTP CLIENT span**. Nếu `captured` chỉ chứa inbound SERVER span, outgoing header sẽ có SERVER span làm parent trực tiếp, thiếu client span. Muốn một trace đầy đủ, instrumentation sở hữu request phải tạo CLIENT span đúng subscription/attempt, inject context của **CLIENT span** rồi end span theo lifecycle của request. Trong Spring Boot dùng Micrometer/OTel instrumentation sẵn, **không cài filter này nữa** để tránh double injection; ví dụ chỉ dành cho custom instrumentation đã thiết kế rõ owner và scope.

### 14.2. Anti-pattern: tạo Span rồi kết thúc trước khi subscribe

~~~java
// SAI với reactive pipeline lazy:
Span span = tracer.spanBuilder("call inventory")
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();
try (Scope scope = span.makeCurrent()) {
    return webClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class);
} finally {
    span.end(); // Có thể end trước khi HTTP request bắt đầu!
}
~~~

Reactor publishers thường **lazy**. Đoạn code mới tạo `Mono`, còn HTTP I/O xảy ra khi subscribe về sau, có thể trên thread khác. Nếu cần custom spans, dùng instrumentation tích hợp Reactor subscription lifecycle, context propagation hooks hoặc operators như `usingWhen`/`doFinally` với review kỹ để end đúng lúc và release resources. Đừng chỉ lấy một Java `try/finally` từ blocking code rồi dán vào reactive code.

### 14.3. Khi nào phải bỏ filter manual?

- Spring Boot builder đã có Micrometer tracing và client observations.
- OpenTelemetry Java agent đã instrument HTTP engine.
- Một thư viện khác đang inject W3C/B3 và quản lý client spans.
- Team chưa có tests về span parent/cancellation/retry.

Khi đó giải pháp đúng là sửa cấu hình instrumentation hiện tại, không thêm propagator thứ hai để che lỗi.

## 15. ThreadPool, CompletableFuture và context mất do đổi thread

OpenTelemetry Java `Context.current()` thường gắn với scope của **thread đang chạy**. Một `CompletableFuture.supplyAsync(...)` chuyển sang worker thread không tự mang theo mọi ThreadLocal từ caller. Ngay cả khi logs có correlation ID do truyền biến, tracing parent có thể bị mất nếu không capture/restore context.

### 15.1. Anti-pattern

~~~java
// Parent trace có thể bị mất ở thread pool:
CompletableFuture<StockDto> future =
        CompletableFuture.supplyAsync(() ->
                inventoryGateway.readStock(
                        sku, correlationId), executor);
~~~

Nếu HTTP instrumentation tạo CLIENT span dựa trên `Context.current()` ở worker, nó có thể thấy root/invalid context và bắt đầu một trace mới.

### 15.2. Capture trước khi submit, restore trong worker

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<StockDto> fetchAsync(
        String sku,
        String correlationId,
        Executor executor) {

    Context captured = Context.current();
    return CompletableFuture.supplyAsync(() -> {
        try (Scope scope = captured.makeCurrent()) {
            return inventoryGateway.readStock(
                    sku, correlationId);
        }
    }, executor);
}
~~~

Context được capture **khi submit task**, và `Scope` được đóng trong worker sau khi business code hoàn thành. Tái sử dụng Executor không được khiến context của task A rò sang task B. `correlationId` truyền explicit là độc lập với OTel context; cả hai cần được giữ đúng.

### 15.3. Executor wrapper mang context cho mọi tasks

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.Executor;

public final class ContextAwareExecutor implements Executor {
    private final Executor delegate;

    public ContextAwareExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    @Override
    public void execute(Runnable task) {
        Context captured = Context.current();
        delegate.execute(() -> {
            try (Scope scope = captured.makeCurrent()) {
                task.run();
            }
        });
    }
}
~~~

Wrapper trên chỉ truyền **OpenTelemetry Context**, không truyền MDC custom, Spring SecurityContext, request-scoped Spring bean hay transaction context. Với các framework có `ContextSnapshot`, `TaskDecorator` hoặc managed executors, ưu tiên giải pháp lifecycle của framework khi cần nhiều context types. Không vô tình capture security principal để thực thi background task sau khi quyền/request đã kết thúc mà không có authorization model.

### 15.4. Java virtual threads không làm propagation tự động qua mọi boundary

Virtual thread là cơ chế scheduling, không phải một giao thức phân phối trace qua threads/processes. Nếu tự tạo task/virtual thread từ context khác, vẫn phải hiểu cơ chế capture/restore của thư viện và framework. Virtual threads có ThreadLocal behavior riêng nhưng **không biến ThreadLocal của caller thành một HTTP header**. Kiểm thử context cả ở platform threads và virtual threads nếu module hỗ trợ cả hai.

### 15.5. Scheduled/background jobs

Một job chạy sau khi HTTP response hoàn thành có thể không nên tiếp tục giữ parent span của HTTP request suốt nhiều giờ. Có thể:

- Tạo một trace mới cho background execution, kèm **span link** đến trace đã khởi tạo job.
- Dùng workflow/correlation ID ổn định cho log và job metadata.
- Truyền message propagation headers qua queue carrier có cấu hình, không copy toàn bộ HTTP request headers.
- Thiết lập TTL, access control và privacy cho lưu trữ job context.

Không giữ mãi một `Scope` hoặc SERVER span mở để chờ scheduled job hoàn thành.

## 16. MDC, structured logs và trace correlation

Traces cho quan hệ/timing; logs cho các sự kiện cụ thể. Nếu muốn tra log theo trace ID và correlation ID, cần **đưa cả hai vào cấu trúc log**:

~~~json
{
  "timestamp": "2026-12-11T10:12:30Z",
  "level": "WARN",
  "service": "orders",
  "dependency": "inventory",
  "operation": "getStock",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "7e64123af8a12345",
  "correlation_id": "req-3f27a91e58",
  "attempt": 1,
  "http_status": 503,
  "message": "Inventory request failed temporarily"
}
~~~

Timestamp/service/IDs chỉ là fixture minh họa. Không chứa `Authorization`, API keys, raw request bodies, full URLs chứa query token hoặc dữ liệu định danh người dùng.

### 16.1. MDC với blocking request scope

~~~java
import org.slf4j.MDC;

void executeWithCorrelation(
        String correlationId, Runnable operation) {

    String previous = MDC.get("correlation_id");
    try {
        MDC.put("correlation_id", correlationId);
        operation.run();
    } finally {
        if (previous == null) {
            MDC.remove("correlation_id");
        } else {
            MDC.put("correlation_id", previous);
        }
    }
}
~~~

Vì thread pool tái sử dụng threads, phải **restore/remove trong finally**. MDC không tự chạy qua `CompletableFuture` hoặc mọi Reactor signals. Tracing frameworks có thể tự gắn `traceId`/`spanId` vào MDC qua bridge; trước khi viết custom MDC filter, kiểm tra bridge đã làm điều đó chưa để tránh duplicate fields/sai scope.

### 16.2. Log ở downstream có gì?

Nếu correlation ID được truyền hợp lệ, Inventory log:

~~~json
{
  "service": "inventory",
  "correlation_id": "req-3f27a91e58",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "936c2a1e23c23452",
  "message": "Stock cache lookup completed"
}
~~~

`span_id` của Inventory **khác** `span_id` của Orders, nhưng trace ID và correlation ID có thể giống. Downstream SERVER span có `parentSpanId` trỏ về Orders CLIENT span khi tracing chuẩn.

### 16.3. Trace ID là khóa tra cứu, không phải metric dimension

Không thêm `trace_id`, `correlation_id`, `order_id` hay raw path vào Prometheus/Micrometer metric labels vì gây **cardinality explosion**. Đưa IDs vào structured logs/traces với access controls, còn metrics dùng dependency/operation/status group/route template có cardinality hữu hạn.

## 17. Retry, redirects và asynchronous callbacks

Khi một HTTP client thử lại do timeout, kết quả 503 hoặc redirect, một logical API call có thể tạo **nhiều network attempts**.

### 17.1. Một correlation ID, nhiều client spans

~~~text
Orders SERVER span S1, trace T
  + Inventory HTTP attempt 1 CLIENT span S2: 503
  + Inventory HTTP attempt 2 CLIENT span S3: 200
  + Payment HTTP attempt 1 CLIENT span S4: 201

correlation ID = req-3f27a91e58 cho mọi attempts hợp lệ
~~~

Theo OpenTelemetry HTTP semantic conventions, instrumentation có khả năng quan sát từng resend nên tạo **một CLIENT span cho mỗi network attempt**; có thể gắn `http.request.resend_count` cho attempts được gửi lại. Nếu library không lộ hook per-attempt, có thể tạo span cho top-level operation theo contract đã công bố; đừng tạo cả một top-level HTTP client span lẫn các per-attempt HTTP spans trùng lặp chỉ vì tự instrument thêm.

### 17.2. Retry từ background scheduler

Nếu retry được schedule sau khi HTTP request handler kết thúc:

- Capture context trước khi chuyển sang scheduler nếu retry vẫn thuộc cùng logical request.
- Không dùng ThreadLocal được tạo tại thời điểm scheduler chạy để đoán parent.
- Nếu retry xảy ra nhiều giờ sau như job mới, cân nhắc new root + span link thay vì giữ parent scope sống mãi.
- Cập nhật attempt count và deadline; không tự động nối retry vào trace mới khi không có lý do.

### 17.3. Redirect và context propagation

Redirect có thể đổi origin/path/port. Trace headers và correlation ID cũng là **metadata có thể bị lộ** nếu tự động gửi tới host lạ. Chỉ follow redirects được phép bởi outbound security policy; đánh giá lại credential scope, baggage và trace/correlation headers cho **mỗi hop**. Nếu destination là third party, quyết định rõ có truyền traceparent hay bắt đầu trace mới, có giữ correlation ID hay thay bằng partner request ID.

### 17.4. Timeout không đồng nghĩa downstream không xử lý request

Nếu Orders timeout sau khi Inventory đã commit, trace client có thể ghi network error nhưng Inventory SERVER span lại ghi xử lý thành công. Điều này giúp điều tra **ambiguous outcome**; không dùng trace status như bằng chứng transaction đã commit hoặc rollback. Retry non-idempotent operations phải có idempotency key/đối soát riêng.

## 18. HTTP response body, streaming và kết thúc spans

HTTP client span thường bắt đầu trước khi request bytes được gửi và kết thúc sau khi response headers được nhận hoặc lỗi, theo semantics của instrumentation. Thời điểm kết thúc có thể bao gồm hoặc không bao gồm body deserialization/streaming; **không giả định mọi client spans đo cùng một phần của request lifecycle**.

| Client API | Thời điểm business method thường hoàn tất | Điểm chú ý |
| --- | --- | --- |
| JDK `BodyHandlers.ofString` | Sau khi toàn body được đọc thành String | Phù hợp ví dụ manual span bao `send` |
| JDK `BodyHandlers.ofInputStream` | Có headers và InputStream, body còn đọc sau | Client span library có contract riêng; business download span có thể bao body |
| Spring RestClient `retrieve().body(Dto.class)` | Sau deserialization | Observation có thể đo toàn exchange tới decoder |
| Spring WebClient `Mono<T>` | Khi publisher được subscribe và complete/error/cancel | Scope gắn với reactive lifecycle, không chỉ lúc tạo Mono |
| Streaming `Flux<DataBuffer>` | Nhiều chunks, cancellation có thể sớm | Không end custom business span trước thời điểm mong muốn; release buffers |

Một outbound log `HTTP 200` được ghi khi có headers **không có nghĩa download stream hoàn tất**. Nếu nghiệp vụ cần đo time-to-first-byte và time-to-last-byte, dùng hai metrics/spans/events có định nghĩa rõ ràng; đừng làm sai HTTP semantic conventions chỉ để đo mọi thứ bằng một span.

### 18.1. Đóng response trên mọi nhánh

Quên đóng stream có thể làm connection pool cạn; telemetry cũng có thể mất thông tin end/error. Với blocking, dùng try-with-resources; với reactive, xử lý completion/error/cancellation và `DataBuffer` release theo client contract. Tracing không tự động dọn tài nguyên.

## 19. Instrumentation conventions: attributes, status và sampling

[OpenTelemetry Semantic Conventions for HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) định nghĩa attributes và hành vi cơ bản cho HTTP CLIENT và SERVER spans. Những tên attributes cũ và mới có thể cùng xuất hiện tùy phiên bản agent/SDK; một số clients chỉ chuyển sang conventions ổn định khi opt-in. **Chọn một convention phù hợp deployment**, đừng dùng một dashboard truy vấn nhầm cả phiên bản cũ lẫn mới mà không ghi rõ.

### 19.1. Attributes hữu ích

| Attribute mới thường gặp | Ví dụ | Lưu ý |
| --- | --- | --- |
| `http.request.method` | `GET` | HTTP method, cardinality thấp |
| `server.address` | `inventory.example` | Destination host alias đã kiểm |
| `server.port` | `443` | Port của server đích |
| `url.scheme` | `https` | Scheme đã dùng |
| `http.response.status_code` | `503` | HTTP response status nếu có |
| `http.request.resend_count` | `1` | Attempt gửi lại theo semantics HTTP resend |
| `error.type` | `timeout` / exception type | Phân loại lỗi; không nhét raw message |
| `network.protocol.version` | `2` | HTTP protocol version khi biết |

**Cẩn thận:** `url.full`/`url.query` hoặc raw path có thể chứa access tokens, email, order IDs và PII. Nhiều semantic conventions xếp giá trị URL đầy đủ vào high cardinality. Không tự bật capture raw URL, request/response body, Cookie, Authorization hoặc query trong tracing mặc định. Dùng route template, dependency alias và operation name để tạo tags/metrics có cardinality thấp.

### 19.2. Span status không thay thế business status

HTTP 503, connect timeout và TLS handshake failure cần được phân biệt. Nếu client nhận status `503`, record HTTP response code và client error classification. Nếu transport thất bại trước khi có response, có thể không có `http.response.status_code`; record exception/error type phù hợp. Đừng gắn `http.response.status_code=0` như thể đó là HTTP status hợp lệ.

Mỗi tracing SDK/HTTP instrumentation có quy tắc status riêng; nên theo HTTP semconv và client error contract thực tế, không tự đánh dấu mọi response 3xx là `ERROR`. Quan trọng nhất, **trace span status không khẳng định business transaction đã commit hay rollback**.

### 19.3. Sampling và “không nhìn thấy trace”

~~~text
Inbound traceparent sampled=01
  -> SDK sampler may record
  -> Exporter may fail or batch
  -> Collector may sample/filter
  -> Backend applies retention
~~~

Ngay cả khi request headers chính xác, một span có thể không xuất hiện trong backend do sampler, endpoint OTLP, TLS, queue, exporter backlog hoặc retention. Khi kiểm propagation, dùng local in-memory span exporter/test collector với sampling policy có kiểm soát; đừng yêu cầu production phải sample 100% traffic để xác minh.

### 19.4. Service/resource identity

Mỗi service cần `service.name` hữu ích và ổn định trong OpenTelemetry Resource:

~~~text
service.name = orders
service.name = inventory
service.name = payment
~~~

Nếu mọi process mặc định là `unknown_service:java`, traces có thể truyền đúng nhưng giao diện khó phân biệt services. Không dùng pod name/user ID/random request ID làm `service.name`; chọn logical service name và các Resource attributes khác (environment/namespace/instance) theo observability policy.

## 20. Header propagation qua gateway, proxies và các trust domains

Trace headers đi qua nhiều trung gian:

~~~text
Browser
  -> CDN / API gateway
  -> Orders (SERVER span)
  -> forward proxy / service mesh
  -> Inventory (SERVER span)
  -> message broker / background worker (optional)
~~~

Một gateway/proxy có thể:

- Forward W3C headers theo policy.
- Khởi tạo trace mới có chủ đích tại security boundary.
- Tạo span riêng rồi inject `traceparent` mới có parent-id là span đó.
- Drop unsupported propagation format hoặc header quá lớn.
- Xóa baggage/tracestate theo privacy policy.
- Tạo `X-Request-ID` riêng hoặc giữ correlation ID theo contract.

**Không thể chỉ nhìn browser request** để kết luận Inventory nhận gì; cần kiểm từng hop. Header names case-insensitive, proxies có thể canonicalize, thêm hoặc gộp values; tracing SDK phải xử lý grammar đúng.

### 20.1. B3, W3C và migration

Một hệ thống cũ có thể dùng `X-B3-TraceId`/`X-B3-SpanId`, còn hệ thống mới dùng `traceparent`. Có thể cấu hình composite propagators để nhận nhiều formats trong giai đoạn migration, nhưng phải xác định:

1. Format nào ưu tiên nếu inbound có cả hai và giá trị xung đột.
2. Outbound sẽ emit formats nào tới dependencies nào.
3. Tracing/agent layers nào tạo client spans; tránh double instrumentation.
4. Quy tắc security/privacy cho baggage/tracestate cũ.
5. Tests chứng minh không tách trace thành hai roots.

Không dựa vào một regex tự chuyển B3 → W3C; hãy dùng propagators đã được triển khai theo specs.

### 20.2. Outbound policy có thể chặn tracing headers

Nếu request đi từ Orders sang Inventory nội bộ, có thể truyền W3C trace context và approved correlation ID. Nhưng request sang Payment provider bên ngoài có thể có chính sách chỉ gửi provider request ID, không gửi internal baggage/correlation. Khi deploy filters:

- Định nghĩa **header policy per dependency**.
- Không forward raw `Authorization`, cookies, PII hoặc business IDs chỉ để debug.
- Với redirect cross-origin, re-evaluate destination và headers; không tự follow khi không được allowlist.
- Có negative tests để xác minh host ngoài policy **không nhận** internal tracing metadata.

Đừng dùng một interceptor global copy `request.getHeaders()` từ inbound sang mọi outbound calls.

### 20.3. Trace IDs đi qua tổ chức khác có rủi ro?

Trace IDs thường không được coi là secrets, nhưng vẫn là identifiers có thể giúp liên kết hoạt động xuyên tổ chức. Nếu cả hai phía dùng chung ID, cần chính sách retention/logging phù hợp. Chỉ cho bên thứ ba nhận những headers có lý do vận hành và hợp đồng rõ ràng, không coi propagated context là một kênh truyền dữ liệu nhạy cảm.

## 21. Diagnostic playbook khi trace đứt

Triệu chứng: Orders log có trace ID `T` nhưng Inventory log có trace ID `U`, dù request thực sự đến từ Orders.

### 21.1. Kiểm ở bốn lớp

- **Lớp 1 — Outbound headers:** Capture ở fake receiver hoặc proxy test: có đúng một `traceparent` hợp lệ, kích thước/header grammar chính xác? Có `X-Correlation-ID` theo contract?
- **Lớp 2 — Downstream extraction:** HTTP SERVER instrumentation có được bật? Có nhận W3C không? Client nào đó đã emit B3 trong khi server chỉ consume W3C?
- **Lớp 3 — In-process context:** Span mới có parent từ upstream không? Mất `Scope` khi chuyển Executor, Reactor context, callback hoặc queue?
- **Lớp 4 — Export:** Có SDK/tracer provider, sampler và collector/exporter hoạt động không? Spans có xuất nhưng bị backend lọc/retention không?

Nếu lớp 1 đã sai, không cần đổ lỗi cho UI tracing backend. Nếu lớp 1, 2, 3 đúng nhưng không tìm được spans, tập trung vào sampling/exporter/collector.

### 21.2. Ma trận triệu chứng

| Triệu chứng | Giả thuyết thường gặp | Bằng chứng cần tìm |
| --- | --- | --- |
| Outbound không có traceparent | Không instrumented, no-op propagator, không có valid active span | HTTP capture + SDK configuration |
| Downstream tạo root mới | Không extract, mismatch W3C/B3, invalid header | Raw headers + SERVER parent |
| Trace ID đúng, parent span ID sai | Inject context trước khi tạo CLIENT span, copy inbound headers | Span relationships và parent-id |
| Logs không có trace_id nhưng backend có spans | Logging bridge/MDC chưa cấu hình | Structured log config + active span |
| Trace đứt sau CompletableFuture | Không capture/restore Context khi đổi thread | Worker thread trace span context |
| Trace đứt sau `publishOn` | Reactor/ThreadLocal bridge thiếu | Subscription Reactor Context |
| Trace đứt ở retry | Retry executor/context khác, wrapper tạo root | Per-attempt traces |
| Có duplicate HTTP client spans | Manual + agent/framework instrumentation cùng bật | Span count per attempt |
| Có header, không có spans | Sampling/exporter/collector/retention | In-memory exporter/test collector |
| Correlation ID thay ở hop 2 | Ingress filter downstream tự tạo thay vì giữ hợp lệ | Header capture + policy |
| Correlation ID của user A xuất hiện ở user B | ThreadLocal/MDC không restore/clear | Multi-request concurrency tests |
| Có PII trong baggage | Global propagator không filter egress | Negative privacy test |

### 21.3. Mục tiêu debug

Một trace đầy đủ không nhất thiết có mọi internal micro-operation; sampling và instrumentation scope quyết định chi tiết. Nhưng với **một test có control**, cần chứng minh:

- Orders CLIENT và Inventory SERVER có **cùng trace ID**.
- Inventory SERVER có **parent span ID = Orders CLIENT span ID**.
- Correlation ID đúng theo contract ở cả hai services.
- Invalid incoming headers không làm server crash hoặc bypass auth.
- Sampling/exporter behavior được kiểm độc lập với propagation.

## 22. Giới hạn dữ liệu và vận hành an toàn

Tracing cũng tiêu thụ CPU, memory, network và storage. Nếu để mỗi request ghi full headers/body hoặc tạo hàng nghìn spans cho mỗi retry, observability có thể tự gây sự cố.

### 22.1. Hạn mức và chính sách gợi ý

| Tài nguyên | Ví dụ policy | Vì sao |
| --- | --- | --- |
| Inbound header length | HTTP gateway cap + W3C parser | Chặn oversized trace/tracestate |
| Correlation ID length | 1–64 ký tự ASCII ở ví dụ | Tránh header/log injection |
| Baggage key/value | Allowlist và max bytes/entries | Privacy + header bloat |
| Span attributes count/size | SDK limits rõ | Tránh memory/cardinality bùng nổ |
| Sampling | Parent-based/traces có chủ đích | Bảo vệ exporter/backend |
| HTTP client per-attempt spans | Một mỗi attempt khi supported | Không duplicate spans |
| Trace/log retention | Theo sensitivity và compliance | Bảo vệ dữ liệu lâu dài |
| Retry attempts/deadline | Bounded, có backoff | Không tạo retry/trace storm |
| Exporter queue/batch | Giới hạn, drop policy và metrics | Không chặn request do telemetry backlog |
| Correlation ID log labels | **Không làm metric label** | Cardinality hữu hạn |

Đây là principles, không phải một bộ con số bắt buộc mọi tổ chức. Cần chọn theo SLO/capacity/privacy và giám sát dropped spans.

### 22.2. Không làm business request fail vì exporter lỗi

Thông thường, lỗi exporter/collector không nên khiến một request checkout thất bại chỉ vì không thể gửi telemetry. Nhưng application có thể yêu cầu audit logging riêng cho một số giao dịch theo compliance; **audit trail không đồng nghĩa distributed tracing**. Thiết kế fail behavior của business/audit/telemetry theo yêu cầu riêng, không trộn chúng vào một exporter.

### 22.3. Không chụp headers/body mặc định

Điểm nguy hiểm nhất khi debug “sao trace thiếu dữ liệu” là bật ghi toàn bộ `Authorization`, `Cookie`, `Set-Cookie`, request/response payload, query tokens hoặc pre-signed URLs. Trước khi bật capture:

- Chỉ allowlist headers thật sự cần.
- Redact secrets/PII trước khi tạo attributes.
- Giới hạn kích thước và loại dữ liệu.
- Kiểm data residency, retention, RBAC của tracing backend.
- Cấu hình riêng cho dev/test/prod; không bật verbose capture toàn production.

Distributed tracing là công cụ quan sát, **không phải nơi lưu nguyên bản dữ liệu người dùng**.

## 23. Unit test W3C propagation: inject và extract chính xác

Khi test, nên tách:

- **Propagator unit test:** một context đã biết được serialize/parse ra đúng `traceparent`.
- **HTTP client integration test:** request thực sự mang headers đến fake server.
- **Distributed trace test:** client/server spans có quan hệ parent thực, không duplicate.

Một unit test parse chuỗi theo regex không thể chứng minh network propagation.

### 23.1. JUnit 5: inject một SpanContext cố định

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.TraceFlags;
import io.opentelemetry.api.trace.TraceState;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TraceparentInjectTest {
    @Test
    void serializesValidW3cContext() {
        SpanContext spanContext = SpanContext.create(
                "4bf92f3577b34da6a3ce929d0e0e4736",
                "00f067aa0ba902b7",
                TraceFlags.getSampled(),
                TraceState.getDefault());

        Context context = Span.wrap(spanContext)
                .storeInContext(Context.root());

        Map<String, String> headers = new HashMap<>();
        W3CTraceContextPropagator.getInstance().inject(
                context,
                headers,
                (carrier, key, value) ->
                        carrier.put(key, value));

        assertEquals(
                "00-4bf92f3577b34da6a3ce929d0e0e4736-"
                        + "00f067aa0ba902b7-01",
                headers.get("traceparent"));
    }
}
~~~

Test dùng OpenTelemetry API thuần và `W3CTraceContextPropagator`, không cần exporter để kiểm **định dạng header**. Với production, client context có thêm tracing SDK/CLIENT span; test này không chứng minh span CLIENT được tạo tự động.

### 23.2. JUnit 5: extract và kiểm remote parent

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class TraceparentExtractTest {
    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(
                        Map<String, String> carrier) {
                    return carrier.keySet();
                }

                @Override
                public String get(
                        Map<String, String> carrier,
                        String key) {
                    return carrier.get(key);
                }
            };

    @Test
    void extractsIncomingRemoteContext() {
        Map<String, String> headers = Map.of(
                "traceparent",
                "00-4bf92f3577b34da6a3ce929d0e0e4736-"
                        + "00f067aa0ba902b7-01");

        Context extracted =
                W3CTraceContextPropagator.getInstance()
                        .extract(Context.root(), headers, GETTER);

        SpanContext remote =
                Span.fromContext(extracted).getSpanContext();
        assertTrue(remote.isValid());
        assertTrue(remote.isRemote());
        assertEquals(
                "4bf92f3577b34da6a3ce929d0e0e4736",
                remote.getTraceId());
        assertEquals("00f067aa0ba902b7",
                remote.getSpanId());
    }

    @Test
    void invalidTraceIdDoesNotCreateValidParent() {
        Map<String, String> headers = Map.of(
                "traceparent",
                "00-00000000000000000000000000000000-"
                        + "00f067aa0ba902b7-01");

        Context extracted =
                W3CTraceContextPropagator.getInstance()
                        .extract(Context.root(), headers, GETTER);

        assertFalse(Span.fromContext(extracted)
                .getSpanContext().isValid());
    }
}
~~~

Ví dụ test carrier là `Map` lowercase; HTTP engine thật xử lý field names case-insensitive. Nếu muốn test uppercase/mixed-case headers, dùng carrier/test getter phản ánh đúng semantics HTTP chứ không kết luận W3C SDK sai chỉ vì `Map.get` của Java phân biệt chữ hoa/thường.

### 23.3. JUnit: correlation ID validation

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CorrelationIdsTest {
    @Test
    void acceptsApprovedIncomingValue() {
        assertEquals(
                "req-abcd_123",
                CorrelationIds.select("req-abcd_123"));
    }

    @Test
    void rejectsNewlineAndGeneratesSafeId() {
        String safe = CorrelationIds.select(
                "evil-id\r\nAuthorization: Bearer secret");

        assertNotEquals(
                "evil-id\r\nAuthorization: Bearer secret",
                safe);
        assertTrue(safe.matches("[A-Za-z0-9_-]{1,64}"));
    }

    @Test
    void generatesNewValueWhenHeaderMissing() {
        String a = CorrelationIds.select(null);
        String b = CorrelationIds.select(null);
        assertNotEquals(a, b);
    }
}
~~~

Trong Java source, escape sequence `\r\n` tạo hai ký tự CR và LF thực lúc chạy; test phải dùng đúng các control characters đó, không phải hai ký tự backslash cùng chữ `r`/`n`. Header injection phải được chặn trước khi đưa vào HTTP request, logs hoặc MDC.

## 24. HTTP integration test: header thực sự đi tới downstream

Với OkHttp MockWebServer 4.x hoặc WireMock/Jetty, có thể dựng fake Inventory server trong môi trường test. Không cần gọi Internet hoặc production downstream để chứng minh propagation.

### 24.1. JDK HttpClient gửi traceparent tới MockWebServer

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.TraceFlags;
import io.opentelemetry.api.trace.TraceState;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkHttpPropagationIT {
    @Test
    void sendsTraceAndCorrelationHeaders() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("{\"available\":true}"));
            server.start();

            SpanContext sc = SpanContext.create(
                    "4bf92f3577b34da6a3ce929d0e0e4736",
                    "00f067aa0ba902b7",
                    TraceFlags.getSampled(),
                    TraceState.getDefault());

            Context parent = Span.wrap(sc)
                    .storeInContext(Context.root());

            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    server.url("/stocks/SKU-42").uri())
                    .GET();

            W3CTraceContextPropagator.getInstance().inject(
                    parent, builder,
                    (carrier, key, value) ->
                            carrier.setHeader(key, value));
            builder.setHeader(
                    "X-Correlation-ID", "req-test-42");

            HttpResponse<String> response =
                    HttpClient.newHttpClient().send(
                            builder.build(),
                            HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            RecordedRequest observed =
                    server.takeRequest(3, TimeUnit.SECONDS);
            assertNotNull(observed);
            assertEquals(
                    "req-test-42",
                    observed.getHeader("X-Correlation-ID"));
            assertEquals(
                    "00-4bf92f3577b34da6a3ce929d0e0e4736-"
                            + "00f067aa0ba902b7-01",
                    observed.getHeader("traceparent"));
        }
    }
}
~~~

**Chú ý phiên bản:** snippet dùng kiểu API MockWebServer 4.x, JUnit 5, JDK HttpClient. Nếu version MockWebServer không thực hiện `AutoCloseable`, thay try-with-resources bằng `server.shutdown()` trong `finally`. Test dùng localhost HTTP chỉ trong mạng test; **không** đưa HTTP localhost/port bất kỳ vào allowlist production chỉ để chạy test.

### 24.2. Test trên chưa chứng minh parent relationship của live spans

Snippet trên inject một `SpanContext` tĩnh và chứng minh **HTTP header serialization**. Nó không kiểm một CLIENT span đã được SDK tạo hoặc một SERVER span downstream đang chạy; để chứng minh end-to-end cần:

1. Khởi tạo SDK test với sampler rõ ràng và in-memory exporter (hoặc local collector).
2. Instrument Orders inbound SERVER span, outbound Inventory CLIENT span.
3. Dựng Inventory server có inbound W3C extraction và SERVER span.
4. Đo spans đã export sau khi toàn bộ publisher/exchange hoàn thành.
5. Assert CLIENT span ID **bằng** parent span ID của Inventory SERVER span.
6. Assert trace ID của Orders, Inventory CLIENT và Inventory SERVER **giống nhau**.
7. Assert CLIENT span ID và SERVER span ID **khác nhau**.
8. Assert correlation ID được truyền cùng logical operation nhưng không bị nhầm thành trace-id.

Nếu SDK sampler không record, không dùng “không có spans trong exporter” để kết luận header propagation fail; tách test header với test export.

### 24.3. End-to-end assertions có tính quyết định

~~~text
Orders SERVER:
  trace_id = T
  span_id  = O

Orders Inventory CLIENT:
  trace_id = T
  span_id  = C
  parent   = O

Inventory SERVER:
  trace_id = T
  span_id  = S
  parent   = C

Assertions:
  O != C
  C != S
  trace_id always T
  Inventory.SERVER.parentSpanId == Orders.CLIENT.spanId
~~~

Không chỉ assert trace IDs trùng. Nếu downstream SERVER có parent ID là `O` thay vì `C`, có khả năng request đã copy server parent context trực tiếp và bỏ qua CLIENT span.

### 24.4. Reactive context test phải có async boundary

Để tìm lỗi `ThreadLocal` ẩn, test WebClient flow có:

~~~java
Mono<StockDto> operation = service.getStock("SKU-42")
        .publishOn(Schedulers.parallel())
        .contextWrite(ctx -> ctx.put(
                ReactiveStockService.CORRELATION_KEY,
                "req-reactive-42"));
~~~

Assert fake server nhận `X-Correlation-ID: req-reactive-42`; cho nhiều requests mang IDs khác nhau chạy đồng thời, đảm bảo không giao nhau. Nếu dùng Spring Boot auto instrumentation, kiểm traceparent và span parent relationships nữa. Test chỉ chạy mọi thứ trên một event loop dễ che lỗi rơi context.

### 24.5. Test Executor propagation

1. Tạo parent span hợp lệ trong caller thread.
2. Submit hai tasks qua `ContextAwareExecutor`, mỗi task có context/correlation riêng.
3. Trong task, lấy `Span.current().getSpanContext().getTraceId()` để so với expected.
4. Chạy tiếp task không có parent context để chứng minh scope cũ đã được restore/clear.
5. Assert không có trace/correlation của task A xuất hiện ở task B.
6. Lặp với faults, cancellation hoặc exception để kiểm `try/finally`/`Scope.close()`.

`ContextAwareExecutor` ở phần 15 chỉ propagate OTel Context, nên nếu test MDC correlation ID thì cần thêm wrapper/Micrometer ContextSnapshot phù hợp hoặc truyền correlation ID explicit.

## 25. Ma trận fault injection và negative tests

Để tin tracing trong production, cần kiểm tra không chỉ các request thành công mà cả timeout, retry, invalid headers, cancellation và trust boundaries. Từng test phải đo **đúng ranh giới**; một mock filter không chứng minh proxy/SDK/exporter ngoài process hoạt động.

| # | Kịch bản | Kỳ vọng | Bằng chứng |
| ---: | --- | --- | --- |
| 1 | Incoming W3C `traceparent` hợp lệ | SERVER span nối remote parent | Trace/span IDs trong SDK test |
| 2 | Incoming không có traceparent | Server có thể tạo root trace mới | Root span hợp lệ, không crash |
| 3 | Trace ID toàn zeros | Invalid context bị bỏ qua | SDK extract invalid/new root |
| 4 | Parent ID toàn zeros | Invalid context bị bỏ qua | Không tạo remote parent giả |
| 5 | Traceparent malformed/too short | Không parse bừa; business vẫn theo policy | Parser/result |
| 6 | Header traceparent có `ff` version | Invalid theo W3C | Invalid/new trace |
| 7 | Header names khác casing | HTTP receiver xử lý case-insensitive | Integration capture |
| 8 | `sampled=00` | Header vẫn có thể propagate dù không export spans | Raw header + sampling test |
| 9 | `tracestate` invalid/oversized | Sanitization/drop theo propagator/gateway | Không rò rỉ/không crash |
| 10 | Baggage chứa email/token | Không đi ra ngoài trust boundary | Fake destination nhận 0 sensitive baggage |
| 11 | Correlation ID thiếu | Ứng dụng tạo ID mới theo contract | Header + logs |
| 12 | Correlation ID chứa CR/LF | Reject/regenerate; không header/log injection | Negative validator |
| 13 | Correlation ID dài > 64 ký tự | Không dùng raw value | Validator/fake downstream |
| 14 | Hai requests khác nhau chạy đồng thời | Không lẫn MDC/correlation | Captured IDs per request |
| 15 | RestClient được tạo bằng builder chưa instrumented | Có thể thiếu traceparent | So với Boot-injected builder |
| 16 | WebClient `publishOn` đổi thread | Reactor Context vẫn giữ ID | Mock server headers |
| 17 | CompletableFuture qua pool | OTel Context được capture/restore | Child span parent |
| 18 | Pool worker xử lý task B sau A | Không còn context A | Inspect trace + MDC |
| 19 | Một logical call retry 503 | Per-attempt spans đúng theo instrumentation | Span graph và retry count |
| 20 | Retry dùng new scheduler | Không tự mở root vì thiếu context | Span graph |
| 21 | Callback bị cancel trước response | Cleanup, không leak scope/resources | Exporter + pool metrics |
| 22 | HTTP 200 headers, streaming body reset | Business download span fail, không coi file success | Body lifecycle logs |
| 23 | Redirect sang hostname lạ | Không tự gửi IDs/baggage/credentials trái policy | Target B nhận 0 requests hoặc headers bị strip |
| 24 | Inventory HTTP 429/503 | HTTP status record đúng | CLIENT span status attributes |
| 25 | Connect timeout chưa có HTTP response | Ghi transport error không giả tạo status 0 | Error type/exception |
| 26 | TLS certificate mismatch | Fail closed, có span error khi instrumented | TLS handshake test |
| 27 | Duplicate manual + Java agent | Phát hiện hai CLIENT spans | Span count per physical attempt |
| 28 | B3 inbound nhưng W3C-only receiver | Nhận diện propagation mismatch | Capture format/trace roots |
| 29 | Exporter bị chặn mạng | Business flow không tự fail do telemetry | SDK error metrics, HTTP result |
| 30 | Sampler ghi 0% | Test propagation vẫn pass nếu headers đúng | Header tests độc lập |
| 31 | Resource `service.name` không đúng | Trace UI khó phân biệt service | Resource attributes |
| 32 | URL/query chứa API key | Span/log không lộ secrets | Sanitization assertions |
| 33 | 1.000 unique IDs trong metrics | Không làm label có cardinality vô hạn | Series count |
| 34 | Service mesh khởi tạo trace mới theo policy | Có trace break có chủ đích/link | Gateway contract/test |
| 35 | Background job sau nhiều giờ | Không giữ SERVER span mở vô hạn | Span links và job correlation |

### 25.1. Điểm đặc biệt của retry và timeout

Ở attempt thứ nhất, Orders CLIENT span có thể kết thúc với `timeout`, trong khi Inventory SERVER span tiếp tục xử lý và kết thúc `200`. Đây **không nhất thiết là lỗi propagation**; thời điểm cancellation/commit ở hai phía có thể khác nhau. Kiểm semantics của app theo idempotency/side-effect policy, không kết luận dựa trên trace topology riêng lẻ.

### 25.2. Khi exporter không sẵn sàng

Simulate collector unreachable hoặc SDK exporter queue full. Kỳ vọng một HTTP client vẫn xử lý response theo business SLA; lỗi telemetry được phản ánh qua logs/metrics nội bộ. Không biến collector thành dependency bắt buộc của mỗi HTTP request trừ khi kiến trúc có một yêu cầu kiểm toán riêng được thiết kế rõ.

### 25.3. Test bảo mật phải assert không có dữ liệu gửi ra

Với third-party B không được phép nhận baggage:

1. Seed context có baggage ví dụ `feature-variant=control` cùng một giá trị kiểm thử **giả** được phân loại nhạy cảm.
2. Gọi dependency B qua fake server.
3. Assert `baggage` bị strip hoặc chỉ các keys approved còn lại.
4. Assert `Authorization` của Orders không bị forward nhờ trace/correlation interceptor.
5. Assert logs/span attributes không chứa giá trị test secret.

Một test chỉ chứng minh `baggage` hiện diện trên Inventory nội bộ **không chứng minh** chính sách egress sang B đã an toàn.

## 26. Bài thực hành: nối distributed trace qua ba dịch vụ

**Đề bài:** Orders Service nhận một yêu cầu tạo đơn hàng, gọi Inventory bằng HTTP client và gọi Payment. Inventory có thể trả 503 ở attempt đầu; Orders được retry theo policy. Cần giúp người vận hành tìm cả **trace graph** lẫn **logs theo correlation ID**, đồng thời không làm lộ baggage/credentials cho bên ngoài.

### 26.1. Mục tiêu nghiệm thu

~~~text
Client -> Orders -> Inventory attempt 1 (503)
                 -> Inventory attempt 2 (200)
                 -> Payment attempt 1 (201)

Orders/Inventory/Payment spans share trace ID T.
Each CLIENT network attempt has its own span ID where instrumentation supports it.
Downstream SERVER span parent IDs match corresponding CLIENT span IDs.
X-Correlation-ID stays stable for this logical operation.
No raw credentials/PII leave through tracing headers.
~~~

### 26.2. Cấu hình minh họa

Một ví dụ policy do bài thực hành tự định nghĩa:

~~~yaml
observability:
  serviceName: orders
  tracePropagation:
    formats:
      - w3c-tracecontext
    sampledRequestPolicy: parent-based
  correlation:
    inboundHeader: X-Correlation-ID
    maxLength: 64
    invalidInput: generate-new
    echoToCaller: true
  outbound:
    inventory:
      emitTraceContext: true
      emitCorrelationId: true
      baggageAllowlist:
        - feature-variant
    payment:
      emitTraceContext: false
      emitCorrelationId: false
      baggageAllowlist: []
  logs:
    fields:
      - trace_id
      - span_id
      - correlation_id
      - dependency
      - operation
      - attempt
~~~

Đây **không phải** các Spring Boot/OpenTelemetry property chuẩn. Người học cần tự map thành dependency-specific filter/policy và cấu hình SDK/propagators tương ứng. Payment là **ví dụ một đối tác không được phép nhận trace metadata**; trong hệ thống khác, có thể có hợp đồng cho phép W3C tracing nhưng luôn phải xác minh trước.

### 26.3. Chặng A — Bootstrap tracing

1. Chọn một phương án instrumentation: Spring Boot/Micrometer auto-config **hoặc** OpenTelemetry Java agent **hoặc** manual SDK, không bật các phương án chồng lấn trên cùng HTTP client.
2. Thiết lập `service.name` cho Orders/Inventory/Payment.
3. Cấu hình propagator W3C và SDK exporter/test collector.
4. Xác nhận inbound Orders SERVER span được tạo.
5. Xác nhận outbound Inventory CLIENT span được tạo; downstream Inventory SERVER span nhận đúng remote parent.
6. Dùng test sampling deterministic; tránh phụ thuộc sampler production.

**Bằng chứng:** graph chứa các spans cha–con đúng, không duplicate client span.

### 26.4. Chặng B — Correlation ID hợp lệ

1. Request inbound có `X-Correlation-ID: req-demo-42` được validate.
2. Orders gắn ID vào request context và structured logs.
3. Orders chuyển ID sang Inventory.
4. Inventory giữ ID và ghi log theo cùng field.
5. Request inbound không có ID → sinh ID mới.
6. Request chứa CR/LF/giá trị quá dài → không dùng raw input.
7. Bảo đảm hai requests song song không lẫn correlation ID.

**Bằng chứng:** truy vấn log theo ID trả đúng operation và tất cả hops tương ứng; không có chuỗi điều khiển hoặc token.

### 26.5. Chặng C — Thread pool và Reactor

- Gọi Inventory từ `CompletableFuture` và ghi lại span parent trước/sau khi dùng `ContextAwareExecutor`.
- Gọi Inventory từ WebFlux pipeline có `publishOn`/`subscribeOn`; dùng Reactor Context/bridging thay vì đọc MDC tùy tiện.
- Dừng một request giữa chừng; xác nhận scopes/ThreadLocals được restore và không rò ID sang task tiếp theo.
- Nếu dùng virtual threads, lập test riêng cho task spawn và context capture.

**Bằng chứng:** span graph không bị chia root mới do scheduler; logs không lẫn request IDs giữa các threads.

### 26.6. Chặng D — Retry và failure

1. Inventory mock trả `503` ở attempt 1, `200` ở attempt 2.
2. Với instrumentation hỗ trợ per-attempt, assert có hai CLIENT spans và hai SERVER spans riêng, cùng trace ID.
3. Correlation ID giữ nguyên trên cả hai HTTP exchanges.
4. Inject connect timeout ở attempt khác; assert client span ghi lỗi transport, không đặt HTTP status code giả.
5. Mô phỏng server commit nhưng client timeout; phân biệt telemetry với business outcome.
6. Dùng bounded retry/deadline, không chạy infinite retry chỉ để tạo traces.

**Bằng chứng:** graph thể hiện mỗi attempt rõ; metrics đo attempts và failures đúng.

### 26.7. Chặng E — Bảo mật trust boundary

1. Gắn baggage test như `feature-variant=control`.
2. Inventory nội bộ được nhận key này khi policy cho phép.
3. Payment mock không nhận baggage/correlation/tracing headers nếu contract ví dụ cấm.
4. Thêm một giá trị test secret vào baggage đầu vào; đảm bảo không propagate ra Payment.
5. Kiểm log sanitizer không ghi raw Authorization/Cookie/query values.
6. Thử redirect host lạ: outbound policy phải từ chối hoặc strip headers theo contract, tuyệt đối không leak credentials.

**Bằng chứng:** fake receiver records và logs cho thấy **zero leaks**.

### 26.8. Mẫu báo cáo nghiệm thu

| Hạng mục | Expected | Kết quả |
| --- | --- | --- |
| W3C traceparent inbound valid | Extract và tạo SERVER span | PASS/FAIL |
| W3C traceparent invalid | Ignore/start new trace per policy | PASS/FAIL |
| Orders CLIENT -> Inventory SERVER parent link | Đúng span IDs | PASS/FAIL |
| Trace ID xuyên Orders/Inventory | Không đổi | PASS/FAIL |
| Per-attempt spans khi retry | Đúng network attempts | PASS/FAIL |
| Correlation ID hợp lệ | Stable logical operation | PASS/FAIL |
| Correlation ID CR/LF/quá dài | Reject/regenerate | PASS/FAIL |
| CompletableFuture/Executor | Không mất parent | PASS/FAIL |
| WebFlux thread switches | Context gắn với subscription | PASS/FAIL |
| MDC cleanup | Không lẫn request IDs | PASS/FAIL |
| Payment baggage egress policy | Không có dữ liệu cấm | PASS/FAIL |
| Header capture vs exporter | Phân biệt hai lớp | PASS/FAIL |
| Sampling 0% | Không giả kết luận propagation fail | PASS/FAIL |
| No duplicate HTTP spans | Một owner instrumentation | PASS/FAIL |
| HTTP 503/timeout error typing | Đúng attributes | PASS/FAIL |
| Metadata redaction | Không secrets/PII | PASS/FAIL |
| Logs có trace_id/correlation_id | Search liên kết được | PASS/FAIL |
| Collector unreachable | Business request theo policy | PASS/FAIL |

**Tiêu chí đạt:** có bằng chứng đúng cả hai yếu tố: **HTTP headers thật sự được inject** và **downstream spans có parent quan hệ chính xác**; correlation ID giữ ổn định trong logical operation; ngữ cảnh không rơi mất qua async/reactive; chính sách privacy/egress không bị tracing phá vỡ. Một ảnh chụp trace UI đẹp nhưng không có negative tests và policy không đủ chứng minh production-safe.

## 27. Anti-patterns và checklist code review

| Anti-pattern | Hậu quả | Sửa |
| --- | --- | --- |
| Tự copy inbound `traceparent` sang outbound | Parent-id không phải CLIENT span hiện tại | Inject bằng W3C propagator sau khi tạo CLIENT span |
| Tự ghép chuỗi trace ID bằng random UUID không theo W3C | Invalid traceparent, đứt trace | SDK tạo span IDs và header format |
| Chỉ tạo `X-Correlation-ID` rồi gọi là tracing | Không có distributed span topology | Thêm instrumentation + W3C propagation |
| Tự suy luận correlation ID phải bằng trace ID | Mất contract/logical ID ở các hệ thống cũ | Định nghĩa rõ hai phạm vi |
| Dùng span ID duy nhất cho mọi downstream | Parent relationships sai | Mỗi span có span ID riêng |
| Lấy `Context.current()` trên arbitrary Reactor event loop | Có thể thấy root/wrong context | Reactor Context/bridging có kiểm thử |
| Tạo Mono bên trong Scope rồi end span ngay | Span end trước khi subscribe/network I/O | Instrument reactive lifecycle |
| `CompletableFuture.supplyAsync` không capture scope | Worker tạo trace root mới | Capture/restore OTel Context |
| Giữ MDC trong thread pool mà không clear | Request A rò ID sang B | Finally restore/remove |
| Dùng global mutable `currentCorrelationId` | Data race, cross-tenant leak | Request-scoped/explicit Context |
| Dùng `RestClient.create` trong Boot đã bật tracing | Có thể thiếu observation/propagation | Auto-configured builder |
| Dùng `WebClient.create` không có registry/bridge | Span propagation không tự có | Dùng configured builder |
| Bật Java agent và manual HTTP client spans cùng lúc | Duplicate spans, overhead, parent sai | Một instrumentation owner |
| Chỉ truyền `tracestate` mà không có valid traceparent | Metadata mồ côi, khó parse | W3C compliant propagator |
| Bỏ qua tất cả unknown trace versions bằng parser tự viết | Mất forward compatibility | W3C-aware propagator |
| Đọc `sampled=01` như “chắc chắn export” | Chẩn đoán sai sampler/collector | Kiểm riêng header/SDK/export |
| Tin `baggage.tenant` để authorize | Caller giả mạo quyền | Authenticated principal độc lập |
| Đẩy user email hoặc token vào baggage | PII/secret leak qua services | Baggage allowlist/strip |
| Forward mọi inbound headers qua RestClient interceptor | Credentials/PII/trace leak | Per-dependency egress policy |
| Cho redirect cross-origin tự mang baggage/correlation | Lộ metadata sang host lạ | Revalidate từng hop và scope |
| Không validate correlation ID nhận từ Internet | CRLF/log injection/spoofing | Validate/regenerate ở ingress |
| Gắn raw correlation/trace ID làm metrics label | Cardinality explosion | IDs trong logs/traces, metric labels hữu hạn |
| Capture toàn request/response bodies trên mọi spans | Memory/storage/PII risk | Default-off + redaction + limits |
| Dùng `http.response.status_code=0` cho connect timeout | Sai semantics HTTP | Error type/exception, status chỉ khi có response |
| Coi CLIENT span kết thúc lúc headers nghĩa file tải xong | Sai business stream completeness | Business span/metric body riêng |
| Không đóng streaming response | Pool leak dù trace end | Resource lifecycle/try-finally |
| Retry mà luôn giữ một span ID | Không phân biệt attempts, sai semconv | Per-attempt instrumentation nếu supported |
| Tạo trace root mới mỗi retry vô cớ | Fragmentation | Context propagation trên retry scheduler |
| Giữ một SERVER span mở qua job nhiều giờ | Span quá dài, stale context | New trace/span link + workflow ID |
| Gửi context tới third party không có contract | Privacy/correlation leak | Per-dependency allowlist |
| Dùng trace span Error làm bằng chứng DB rollback | Sai kết luận business outcome | Idempotency/transaction readback |
| Test chỉ assert có `traceparent` | Không kiểm đúng quan hệ parent | CLIENT span ID ↔ SERVER parent ID |
| Test exporter rỗng ⇒ kết luận header không gửi | Sampling/collector có thể drop | Test carrier độc lập |
| Test chỉ một request trên một thread | Không phát hiện context leak | Concurrency/thread-switch tests |
| Gắn `service.name` thành random pod/request ID | Phân mảnh service graph | Logical stable service name |

### 27.1. Checklist outbound client

- [ ] Một công cụ duy nhất sở hữu HTTP client instrumentation?
- [ ] Có CLIENT span khi gọi HTTP và span kind đúng?
- [ ] Propagator W3C inject khi context chứa current CLIENT span?
- [ ] `traceparent`/`tracestate` được xử lý bởi SDK, không ghép chuỗi thủ công?
- [ ] Correlation ID được validate và định nghĩa theo logical operation?
- [ ] Không dùng một field mutable global để giữ current ID/context?
- [ ] Spring Boot dùng auto-configured `RestClient.Builder`/`WebClient.Builder` khi muốn tracing tự động?
- [ ] Context được restore qua `Executor`/`CompletableFuture`/Reactor, không lẫn request?
- [ ] HTTP status/error attributes không chứa fake codes hoặc raw exception secrets?
- [ ] Retry tạo per-attempt spans khi client instrumentation hỗ trợ?
- [ ] Redirect/baggage/correlation headers được kiểm bởi egress trust policy?
- [ ] Không log raw URI query/body/auth/cookie?
- [ ] Streaming response được close/release, không nhầm headers với EOF?
- [ ] Tests có HTTP header capture, span relationships và fault cases?

### 27.2. Checklist downstream server/gateway

- [ ] Inbound W3C `traceparent` được extract khi hợp lệ?
- [ ] Malformed/oversized trace headers được xử lý không crash/bypass auth?
- [ ] SERVER span có remote parent đúng khi trust policy cho phép?
- [ ] `service.name` và tracer provider/exporter được cấu hình?
- [ ] Tracestate/baggage được lọc theo trust boundary?
- [ ] Authenticated principal được lấy từ auth layer, không từ baggage/trace IDs?
- [ ] Correlation ID không bị tự tạo lại khi inbound ID hợp lệ và contract muốn giữ?
- [ ] MDC/correlation được restore/clear sau HTTP request?
- [ ] CORS/HTTP gateway cho phép tracing/correlation headers theo API contract nếu browser cần?
- [ ] Log schema có trace_id/span_id/correlation_id nhưng không lộ secrets?
- [ ] Sampling/export pipeline được đo riêng so với propagation?
- [ ] Tests chứng minh không có duplicate spans, leaks hoặc context bleed?

## 28. Câu hỏi tự kiểm tra

1. Distributed trace trả lời câu hỏi gì mà một correlation ID trong logs chưa thể trả lời?
2. Trace ID, span ID và parent span ID khác nhau như thế nào?
3. Span links phù hợp trong những trường hợp nào khác với quan hệ parent–child?
4. Vì sao không dùng một span ID duy nhất cho cả Orders, Inventory và Payment?
5. W3C Trace Context chuẩn hóa những HTTP headers nào?
6. Cấu trúc bốn thành phần của `traceparent` version 00 là gì?
7. `trace-id` version 00 có bao nhiêu bytes và bao nhiêu hex characters?
8. `parent-id` version 00 có bao nhiêu bytes và bao nhiêu hex characters?
9. Vì sao trace ID hoặc parent ID toàn số 0 là invalid?
10. Version `ff` có hợp lệ cho traceparent không?
11. Traceparent version 00 có tổng cộng bao nhiêu ký tự ASCII?
12. Khi Orders tạo CLIENT span mới để gọi Inventory, trace ID và parent-id thay đổi ra sao?
13. Inventory SERVER span có nên tái sử dụng span ID của Orders CLIENT không?
14. Vì sao copy nguyên inbound traceparent sang outbound là sai khi instrument client span?
15. Sampled bit trong trace-flags có cam kết span sẽ có trong backend không?
16. Một traceparent hợp lệ nhưng sampler 0% có thể dẫn đến những hiện tượng gì?
17. Tracestate phục vụ metadata nào và vì sao không chứa Authorization?
18. Baggage khác Trace Context ở điểm nào?
19. Khi baggage chứa user email hoặc token, cần xử lý thế nào trước outbound?
20. Có chuẩn W3C bắt buộc `X-Correlation-ID` phải bằng trace ID không?
21. Correlation ID nên đổi như thế nào qua các retries của một logical operation?
22. Khi nào `X-Request-ID` có thể khác `X-Correlation-ID`?
23. Caller Internet gửi correlation ID có CR/LF thì có thể tạo rủi ro gì?
24. Vì sao việc biết traceparent/correlation ID không tạo quyền cập nhật resource?
25. Một API gateway có thể cố ý restart trace tại trust boundary khi nào?
26. Trong OpenTelemetry, `extract` và `inject` khác nhau ra sao?
27. Vì sao nên dùng `TextMapPropagator` thay vì tự ghép traceparent?
28. Với JDK HttpClient manual tracing, cần tạo CLIENT span trước hay sau khi inject?
29. `Scope.makeCurrent()` có vai trò gì và vì sao phải close?
30. Một OpenTelemetry API không có SDK/tracer provider thực có thể dẫn tới kết quả gì?
31. Tại sao thêm Java agent và manual CLIENT span cho cùng HTTP request có thể gây duplicate spans?
32. Trong Spring Boot, vì sao nên dùng injected `RestClient.Builder` thay cho tự dựng client mới?
33. Chỉ có `ObservationRegistry` mà không có tracing bridge/exporter có bảo đảm end-to-end tracing không?
34. Spring WebClient xử lý context ở thời điểm build Mono hay khi subscribe?
35. Vì sao `Context.current()` trên một arbitrary Reactor event loop có thể sai?
36. `Mono.deferContextual` và `contextWrite` dùng để giữ correlation ID như thế nào?
37. Chỉ gắn OTel Context trong Reactor Context có tự tạo HTTP CLIENT span không?
38. Vì sao manual WebClient filter inject headers không phải là một HTTP instrumentation hoàn chỉnh?
39. Tại sao một `try/finally` bao việc tạo Mono có thể end span quá sớm?
40. Khi chuyển sang `CompletableFuture.supplyAsync`, vì sao trace có thể bị tách?
41. `ContextAwareExecutor` trong bài chỉ propagate loại context nào?
42. Khi dùng ThreadLocal/MDC trên thread pool, vì sao cần restore/remove trong `finally`?
43. Virtual threads có tự biến caller context thành HTTP tracing header không?
44. Với background job chạy nhiều giờ sau, khi nào nên dùng span link thay vì giữ HTTP SERVER span?
45. Structured log nên có những trường nào để tương quan trace và correlation ID?
46. Vì sao không nên dùng `trace_id` và `correlation_id` làm metric labels?
47. Thuộc tính `http.request.method` khác `http.response.status_code` thế nào?
48. Vì sao không đặt `http.response.status_code=0` khi kết nối timeout?
49. Một retry HTTP 503 có thể tạo bao nhiêu CLIENT spans khi HTTP instrumentation hỗ trợ per-attempt?
50. `http.request.resend_count` có ích cho phân tích vấn đề gì?
51. Timeout ở client có chứng minh downstream chưa commit transaction không?
52. Khi redirect sang host khác, cần đánh giá lại những headers/boundaries nào?
53. HTTP CLIENT span có bắt buộc đợi tới EOF của streaming body mới end không?
54. Nếu CLIENT span đã end nhưng response InputStream chưa đóng, điều gì có thể xảy ra với connection pool?
55. Để debug trace đứt, tại sao nên kiểm raw outbound headers trước khi kiểm exporter?
56. Downstream SERVER parentSpanId cần bằng ID của span nào?
57. Vì sao cùng trace ID chưa chứng minh parent relationship chính xác?
58. Trace header inject unit test chứng minh được điều gì và chưa chứng minh được điều gì?
59. MockWebServer integration test chứng minh headers đến đúng đích nhưng chưa chứng minh điều gì về SDK spans?
60. Vì sao cần test nhiều concurrent requests để phát hiện context bleed?
61. Nếu upstream có B3 headers còn downstream chỉ W3C, có thể xảy ra hiện tượng gì?
62. Khi exporter/collector unreachable, business request nên xử lý như thế nào theo policy thông thường?
63. Vì sao test propagation phải độc lập với sampling/retention?
64. Những rủi ro privacy nào xuất hiện nếu bật capture mọi Authorization/Cookie/query/body vào span?
65. Làm thế nào chứng minh request sang Payment provider không làm rò baggage của Orders?
66. Khi correlation ID bị mất qua một hop nhưng traceparent vẫn đúng, điều gì xảy ra với log search?
67. Khi correlation ID vẫn đúng nhưng traceparent sai, trace graph sẽ thể hiện vấn đề gì?
68. Một triển khai end-to-end đạt cần có những bằng chứng nào về trace IDs, span IDs, correlation IDs và negative tests?

## 29. Tài liệu tham khảo chính thức

- [W3C Trace Context Recommendation](https://www.w3.org/TR/trace-context/): cú pháp và xử lý `traceparent`/`tracestate`, versioning, trace-id/parent-id và trace flags.
- [W3C Baggage](https://www.w3.org/TR/baggage/): format và giới hạn propagation, security/privacy considerations cho application metadata.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): context xuyên services, tracing/baggage và xử lý trust boundaries.
- [OpenTelemetry — Java SDK Configuration](https://opentelemetry.io/docs/languages/java/configuration/): propagators, sampler, resources, exporters và configuration.
- [OpenTelemetry — Java Manual Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/): spans, scopes, attributes, status và OpenTelemetry API.
- [OpenTelemetry — HTTP Span Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): CLIENT/SERVER spans, HTTP attributes, resend attempts, span duration và error semantics.
- [OpenTelemetry — Specification: Context](https://opentelemetry.io/docs/specs/otel/context/): context management, scope và propagation concepts.
- [OpenTelemetry — TextMapPropagator API (Java)](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/propagation/TextMapPropagator.html): `inject`/`extract` và carrier setter/getter.
- [OpenTelemetry Java API — Trace](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/package-summary.html): Span/SpanContext/SpanKind/TraceFlags APIs.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): RestClient/WebClient observations, ObservationRegistry và HTTP client instrumentation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Spring Boot tracing autoconfiguration và sử dụng RestClient/WebClient builders.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client request/response lifecycle.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): Reactor Context, `deferContextual`/`contextWrite` và subscription context.
- [Micrometer — Context Propagation](https://docs.micrometer.io/context-propagation/reference/): bridge Reactor Context/ThreadLocal, ContextSnapshot và ThreadLocalAccessor concepts.
- [JDK 21 — java.net.http.HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request header setters dùng khi inject W3C context.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP send/sendAsync, response body và connection behavior.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP header field handling, methods, status codes và semantics.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): HTTP API security, authentication/authorization và thông tin không đáng tin.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log sanitization, PII/credentials, injection và observability logging controls.

**Kết luận:** Một HTTP client đáng tin cậy phải **truyền đúng W3C tracing context**, không chỉ chép `traceparent` qua headers. Mỗi network attempt có CLIENT span phù hợp khi instrumentation hỗ trợ; downstream tạo SERVER span có cùng trace ID và remote parent trỏ đúng CLIENT span. Correlation ID là **quy ước theo logical operation** và cần được validate, giữ ổn định qua calls/retries, đồng thời giới hạn theo trust boundary. Khi dùng `CompletableFuture`, thread pools và WebFlux/Reactor, ngữ cảnh phải được capture/restore hoặc gắn đúng subscription, không được dựa vào ThreadLocal vô điều kiện. Cuối cùng, test cần chứng minh cả **headers đến đúng đích** và **parent relationships trong spans**, tách biệt với sampling/exporter; không bao giờ biến trace headers, baggage hay correlation ID thành authentication hoặc kênh rò rỉ dữ liệu.
