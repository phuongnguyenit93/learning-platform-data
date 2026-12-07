# Lần theo lỗi qua các ranh giới bất đồng bộ

## Mục tiêu bài học

Trong **Dataflow Programming**, một event có thể đi qua nhiều operator, thread, executor, queue, process và dịch vụ bên ngoài. Khi lỗi xuất hiện ở sink, stack trace tại thời điểm đó thường không cho thấy đầy đủ nơi event được tạo ra, nhánh nào đã chạy, lần retry nào đang xử lý hoặc context nào đã bị mất khi chuyển thread.

Để gỡ lỗi pipeline bất đồng bộ, cần theo dõi một logical operation xuyên suốt các ranh giới thực thi. Distributed tracing biểu diễn operation bằng trace và span; context propagation truyền trace identity qua callback, executor và message header; structured logging cung cấp chi tiết sự kiện; metrics cho biết xu hướng và mức độ ảnh hưởng.

Sau bài học, người học có thể:

- Phân biệt trace, span, parent-child relationship và correlation ID.
- Lần theo một event qua nhiều operator và dịch vụ.
- Giữ trace context khi chuyển qua CompletableFuture, executor và Reactive Streams.
- Truyền context qua message broker bằng W3C Trace Context.
- Xử lý fan-out/fan-in, retry, batch và asynchronous callback khi dựng trace.
- Kết hợp trace, structured logs và metrics để xác định failure boundary.
- Nhận biết trace bị đứt, span thiếu, context sai hoặc timestamp không hợp lý.
- Dùng OpenTelemetry để instrument pipeline.
- Debug timeout, duplicate, backpressure và lỗi chỉ xuất hiện sau reconnect.
- Tránh tạo cardinality cao hoặc đưa dữ liệu nhạy cảm vào telemetry.

## 1. Vì sao stack trace không đủ cho dataflow bất đồng bộ?

Trong xử lý tuần tự, call stack thường cho biết chuỗi lời gọi dẫn tới lỗi. Với asynchronous graph, callback có thể chạy sau khi method tạo task đã return; công việc có thể tiếp tục trên thread khác hoặc process khác.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Validate"]
    B --> C["CompletableFuture"]
    C --> D["Executor worker"]
    D --> E["Message broker"]
    E --> F["Consumer"]
    F --> G["External API"]
    G --> H["Database sink"]
~~~

Khi database sink báo lỗi, stack trace có thể chỉ chứa worker hoặc callback cuối cùng. Nó không nhất thiết thể hiện đầy đủ:

- Request ban đầu đã kích hoạt graph nào?
- Event được tạo ở partition hoặc offset nào?
- Có nhánh nào chạy song song và hoàn tất trước không?
- Consumer đang xử lý attempt đầu hay retry?
- Context có được truyền qua executor và broker không?
- Sink lỗi trước hay sau khi remote system commit?
- Queue đã chậm từ trước hay chỉ sink mới chậm?

### Bốn nguồn thông tin bổ sung cho nhau

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Distributed trace | Một operation đi qua những bước nào? | Source → transform → broker → sink |
| Structured log | Tại một bước, điều gì đã xảy ra? | Timeout, event ID, retry attempt |
| Metrics | Vấn đề phổ biến đến mức nào? | Error rate, p95 latency, queue age |
| Profile/thread dump | Tài nguyên đang được dùng ở đâu? | CPU hotspot, blocked thread, lock contention |

Không dùng một trace đơn lẻ để kết luận cả hệ thống khỏe. Trace cho thấy một execution cụ thể; metrics cho biết xu hướng trên tập workload; logs và profile cung cấp chi tiết cần thiết để giải thích.

## 2. Trace, span và context

### Trace

Trace đại diện cho một logical operation xuyên qua một hoặc nhiều thành phần. Trace ID nhận diện toàn bộ hành trình.

### Span

Span đại diện cho một operation hoặc khoảng công việc có thời gian bắt đầu/kết thúc. Span thường có:

- Trace ID và Span ID.
- Parent Span ID hoặc quan hệ link.
- Operation name.
- Start time và end time.
- Attributes có cấu trúc.
- Events tại các thời điểm quan trọng.
- Status và exception information.

~~~mermaid
flowchart TD
    T["Trace: order-42"]
    T --> A["Span: receive order"]
    A --> B["Span: validate"]
    A --> C["Span: fetch inventory"]
    A --> D["Span: fetch price"]
    B --> E["Span: persist order"]
    C --> E
    D --> E
~~~

Trong fan-out, nhiều span con có thể chạy đồng thời dưới một parent span. Parent span nên tồn tại đủ lâu để biểu diễn operation tổng; nếu công việc sống lâu hơn parent, cần thiết kế lifecycle và quan hệ span phù hợp.

### Trace context

Trace context là metadata cần truyền để thành phần downstream biết operation hiện tại thuộc trace nào. Context thường chứa trace ID, span ID, trace flags và trạng thái baggage nếu được sử dụng.

Context có thể được truyền:

- Trong process qua API context của instrumentation.
- Qua thread/executor bằng context capture và restore.
- Qua message header khi publish/consume.
- Qua HTTP headers khi gọi service khác.

### Correlation ID và Trace ID

Correlation ID là identifier nghiệp vụ hoặc identifier do ứng dụng tạo để nhóm log/sự kiện liên quan. Trace ID là định danh của distributed trace theo tracing protocol.

Hai giá trị có thể được liên kết nhưng không nên mặc định chúng là một:

- Một correlation ID có thể xuất hiện trong nhiều trace do retry hoặc nhiều lần thực thi.
- Một trace có thể bao gồm nhiều event hoặc service operation.
- Trace có thể được lấy mẫu nên không phải mọi correlation ID đều có trace được lưu.

Hãy giữ event ID, business operation ID và trace ID thành các trường riêng với semantics rõ ràng.

## 3. Parent-child, span links và fan-out/fan-in

Span con mô tả công việc phát sinh trực tiếp từ một span cha. Ví dụ HTTP server span tạo validation span, rồi tạo database client span.

### Fan-out

~~~mermaid
flowchart TD
    P["Parent: evaluate order"] --> I["Child: inventory"]
    P --> R["Child: pricing"]
    P --> C["Child: customer"]
    I --> J["Fan-in"]
    R --> J
    C --> J
~~~

Mỗi nhánh nên có span riêng để thấy latency và lỗi độc lập. Nếu chỉ tạo một span lớn, khó nhận ra nhánh nào chậm. Khi nhiều nhánh hoàn tất, tạo span cho bước join/combine và ghi số nhánh thành công, số nhánh lỗi cùng policy tổng hợp.

### Span links

Không phải mọi quan hệ dữ liệu đều là quan hệ parent-child đơn giản. Span link hữu ích khi một operation được kích hoạt từ nhiều context, khi xử lý batch gồm nhiều trace nguồn, hoặc khi một công việc được tách khỏi lifecycle của request ban đầu.

Ví dụ:

- Một batch consumer xử lý 100 message từ nhiều trace khác nhau.
- Một scheduled job tổng hợp dữ liệu từ nhiều event độc lập.
- Một workflow tiếp tục sau nhiều giờ hoặc sau khi user quay lại.

Không tạo một parent tùy tiện cho mọi message. Hãy chọn parent hoặc link theo semantics của operation và giới hạn của tracing backend.

### Batch và nhiều trace nguồn

Khi batch gộp nhiều event, batch span có thể đại diện cho lần flush. Mỗi message vẫn giữ event ID và trace context gốc. Có thể link batch span tới các context nguồn nếu instrumentation hỗ trợ. Không nên gán trace context của message đầu tiên cho toàn batch như thể nó là cha của mọi event.

## 4. Context propagation qua thread và executor

Một lỗi phổ biến là trace context tồn tại trên thread tạo task nhưng bị mất khi callback chạy trên worker khác.

### ThreadLocal không tự truyền qua executor

Nhiều logging/tracing framework lưu context hiện tại bằng thread-local. Khi task chuyển sang thread khác, thread-local ở worker có thể rỗng hoặc chứa context của task trước đó.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant Q as Executor queue
    participant W as Worker thread
    R->>R: Set trace context
    R->>Q: submit(task)
    R->>R: return
    Q->>W: execute(task)
    Note over W: ThreadLocal có thể không chứa request context
    W->>W: Log without trace ID
~~~

Kết quả thường thấy là log đầu request có trace ID, nhưng log trong callback hoặc sink lại thiếu trace ID hoặc gắn nhầm trace của một task khác.

### Capture và restore context

Nguyên tắc:

1. Capture context tại thời điểm tạo asynchronous task.
2. Khi worker bắt đầu, make context đó current.
3. Chạy callback.
4. Close scope trong finally/try-with-resources để restore context trước đó.

Ví dụ với OpenTelemetry Java API:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;

Context captured = Context.current();

CompletableFuture<Result> future = CompletableFuture.supplyAsync(() -> {
    try (Scope scope = captured.makeCurrent()) {
        return performWork();
    }
}, executor);
~~~

Task capture context trước khi submit và make context đó current trong worker. Scope được đóng ngay cả khi performWork ném exception.

### Tránh giữ scope qua thời gian dài

Không mở Scope trên một thread rồi để nó tồn tại trong lúc chờ future khác hoặc callback chạy ở thread khác. Scope thuộc execution context của thread hiện tại; cần đóng đúng thread và đúng lifecycle.

### CompletableFuture chain

Một chain có nhiều callback có thể dùng nhiều executor:

~~~java
CompletableFuture<Result> result =
    startAsync()
        .thenApplyAsync(this::transform, executor)
        .thenComposeAsync(this::callRemote, ioExecutor);
~~~

Instrumentation phải bảo đảm context được truyền qua từng stage. Nếu thư viện hoặc agent không tự instrument executor/CompletableFuture, cần capture context rõ ràng tại boundary. Kiểm tra trace thực tế để xác nhận, không giả định mọi callback giữ parent context tự động.

Trace context dùng cho observability. Event ID, tenant ID, order ID hoặc source offset vẫn cần được truyền như dữ liệu nghiệp vụ riêng. Không nhét mọi business field vào baggage hoặc trace attributes.

## 5. Context propagation qua message broker

Khi message rời process, ThreadLocal không thể đi theo message. Producer phải inject trace context vào header; consumer extract context từ header trước khi tạo processing span.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>P: Create producer span
    P->>B: Publish payload + trace headers
    B->>C: Deliver payload + headers
    C->>C: Extract trace context
    C->>C: Create consumer/process span
~~~

### W3C Trace Context

W3C Trace Context định nghĩa các header phổ biến:

- traceparent: mang trace ID, parent span ID và trace flags.
- tracestate: mang vendor-specific tracing state.

Với message broker, các giá trị này thường được đặt trong message headers theo quy ước của instrumentation hoặc messaging system. Tên header thực tế có thể phụ thuộc adapter; không tự đổi format nếu muốn tương thích OpenTelemetry.

### Inject và extract bằng OpenTelemetry API

Đoạn mã sau dùng Map làm carrier minh họa. Adapter của broker sẽ chuyển các cặp key/value này thành message headers thực tế.

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

final class TraceHeaders {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

    static Map<String, String> inject(OpenTelemetry telemetry) {
        Map<String, String> headers = new HashMap<>();
        telemetry.getPropagators()
            .getTextMapPropagator()
            .inject(Context.current(), headers, SETTER);
        return headers;
    }

    static Context extract(
            OpenTelemetry telemetry,
            Map<String, String> headers) {
        return telemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), headers, GETTER);
    }
}
~~~

Producer gọi inject khi đang ở producer span; consumer gọi extract từ header nhận được rồi make extracted context current trước khi tạo processing span. Trong production, cấu hình propagator phải bao gồm W3C Trace Context nếu muốn dùng traceparent/tracestate.

### Producer và consumer span

Producer span bao quanh thao tác publish. Consumer span bao quanh việc nhận/dispatch hoặc xử lý message theo convention của instrumentation.

Một số messaging instrumentation dùng span links thay vì parent-child trực tiếp, đặc biệt khi batch hoặc message có nhiều context. Hãy đọc convention của semantic conventions và instrumentation đang dùng.

### Không log toàn bộ headers

Trace header không phải bí mật nhưng log toàn bộ message headers có thể làm lộ token, PII hoặc metadata nội bộ khác. Chỉ ghi những field đã allowlist và mask dữ liệu nhạy cảm.

### Retry và redelivery

Khi retry cùng message:

- Giữ event ID ổn định.
- Ghi attempt number riêng.
- Quyết định retry là child operation của lần xử lý trước, span mới có link, hay một lần consumer processing độc lập.
- Không tạo trace mới tùy tiện rồi làm mất liên kết tới operation gốc.
- Tránh giữ parent span đang mở trong thời gian dài nếu retry có thể cách nhau nhiều phút/giờ.

## 6. Instrumentation với OpenTelemetry

OpenTelemetry cung cấp API, SDK và instrumentation để tạo trace, metric và log telemetry theo chuẩn chung.

### Các thành phần

| Thành phần | Vai trò |
|---|---|
| API | Interface để ứng dụng hoặc thư viện tạo telemetry |
| SDK | Cấu hình sampler, processor, exporter và resource |
| Instrumentation library/agent | Tự động hoặc bán tự động tạo span cho framework/client |
| Collector | Nhận, xử lý và chuyển tiếp telemetry |
| Backend | Lưu trữ, tìm kiếm và hiển thị trace/metric/log |

### Manual instrumentation

Một operation nghiệp vụ có thể tạo span tường minh:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Result processOrder(Tracer tracer, Order order) {
    Span span = tracer.spanBuilder("order.process")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("order.type", order.type());
        return validateAndProcess(order);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

Span name nên mô tả operation ổn định, không gắn giá trị động như order ID vào tên. ID phù hợp làm attribute nếu được phép theo policy.

### Automatic instrumentation

Java agent có thể instrument một số framework, HTTP client/server, database driver và executor phổ biến. Tuy nhiên, mức hỗ trợ phụ thuộc phiên bản thư viện và cấu hình. Custom callback hoặc proprietary client có thể cần manual instrumentation.

### Collector pipeline

~~~mermaid
flowchart LR
    A["Application SDK / Agent"] --> C["OpenTelemetry Collector"]
    C --> P["Processors: batch / filter / enrich"]
    P --> E["Exporter"]
    E --> B["Observability backend"]
~~~

Collector có thể batch, filter, redact hoặc route telemetry. Cần theo dõi queue và export failure của chính Collector; nếu telemetry pipeline bị nghẽn, trace có thể bị drop dù application xử lý đúng.

## 7. Đặt tên span và chọn attributes

Tên span nên ổn định, mô tả operation:

- order.validate
- inventory.lookup
- payment.authorize
- message.publish
- order.persist

Tránh tên chứa ID động như order-48291 hoặc URL cụ thể có path ID. Tên chứa ID tạo quá nhiều loại span và làm truy vấn khó tổng hợp.

Attributes hữu ích có thể gồm messaging destination, operation type, server address, database system, error type, retry attempt, pipeline stage và partition. Tên semantic convention có thể thay đổi theo phiên bản; hãy dùng convention tương ứng với instrumentation đang cài.

### Cardinality

Attribute có giá trị gần như duy nhất cho mỗi record như event ID, order ID hoặc raw URL có thể tạo cardinality rất cao trong metrics hoặc backend index.

- Trace có thể giữ một số ID để tra cứu nếu policy cho phép.
- Metrics nên dùng dimension có tập giá trị hữu hạn, ví dụ stage, result hoặc dependency.
- Không dùng user ID, email, token hoặc payload làm metric label.

### PII và secrets

Không ghi access token, password, session cookie, payment data hoặc payload nhạy cảm vào span/log. Dùng allowlist attribute và redaction ở instrumentation/Collector. Kiểm tra cả exception message vì nó có thể chứa URL hoặc dữ liệu đầu vào.

## 8. Kết hợp trace, log và metric

### Structured logging

Log nên có schema ổn định:

~~~json
{
  "timestamp": "2026-12-06T10:15:30.125Z",
  "severity": "ERROR",
  "message": "payment authorization timed out",
  "service.name": "order-worker",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event.id": "evt-42",
  "retry.attempt": 2,
  "dependency": "payment-api",
  "error.type": "TimeoutException"
}
~~~

Đây là ví dụ schema; ID là dữ liệu giả. Log record cần được serialize theo JSON hoặc format có cấu trúc để hệ thống tìm kiếm parse field chính xác.

Khi trace context được current đúng lúc ghi log, logging instrumentation có thể thêm trace ID và span ID. Nếu log framework không tích hợp, có thể thêm qua MDC hoặc structured logger, nhưng phải clear/restore context khi thread được tái sử dụng.

Không chỉ ghi trace ID trong message text. Đưa nó thành field riêng để backend filter và join.

### Metrics cho dataflow

| Metric | Ý nghĩa |
|---|---|
| pipeline_records_in_total | Số record vào stage |
| pipeline_records_out_total | Số record ra stage |
| pipeline_processing_duration | Thời gian xử lý record/batch |
| pipeline_queue_depth | Số phần tử đang chờ |
| pipeline_oldest_record_age | Tuổi record lâu nhất trong queue |
| pipeline_backpressure_duration | Thời gian producer bị điều tiết |
| pipeline_retry_total | Tổng số lần retry |
| pipeline_duplicate_total | Số duplicate được nhận diện |
| pipeline_dlq_total | Số record được route sang DLQ |
| pipeline_inflight | Số operation đang chạy |

Chọn counter, gauge hoặc histogram đúng semantics. Histogram latency giúp xem phân phối; average đơn lẻ có thể che p95/p99.

### RED và USE

- RED cho service/request: Rate, Errors, Duration.
- USE cho resource: Utilization, Saturation, Errors.

Kết hợp hai cách nhìn: RED cho biết service đang chậm/lỗi; USE giúp tìm resource đang bão hòa như CPU, thread pool, connection pool hoặc disk.

## 9. Debug một trace bị đứt qua CompletableFuture

Triệu chứng: log ở HTTP handler có trace ID, nhưng log trong callback thenApplyAsync không có trace ID.

### Quy trình điều tra

1. Mở trace và tìm server span ban đầu.
2. Kiểm tra span client hoặc span nội bộ trước khi submit task.
3. Kiểm tra callback span có được tạo không.
4. Ghi thread name ở trước và trong callback.
5. Kiểm tra executor instrumentation và context propagation.
6. Capture context tại thời điểm tạo task nếu instrumentation không tự truyền.
7. Xác minh log trong callback có trace ID và span ID đúng.

Ví dụ:

~~~java
Context captured = Context.current();

CompletableFuture<Result> future = CompletableFuture.supplyAsync(() -> {
    try (Scope scope = captured.makeCurrent()) {
        return callDependency();
    }
}, executor);
~~~

Nếu tạo span cho callback, span đó nên được tạo khi captured context đang current và kết thúc trong finally. Đừng chỉ copy trace ID vào một biến log rồi bỏ qua span relationship.

Các lỗi dễ gặp:

- Capture context sau khi parent scope đã đóng.
- Dùng common pool không có instrumentation/context wrapper phù hợp.
- Dùng callback continuation chạy trên thread bất kỳ.
- Không đóng Scope, khiến context rò sang task khác trên worker.
- End parent span trước khi operation con kết thúc.

## 10. Debug trace qua Reactive Streams

Reactive Streams có demand và callback bất đồng bộ. Một Subscriber có thể nhận onNext trên executor của Publisher; context cần đi cùng tín hiệu hoặc operation được instrument.

Các điểm cần quan sát:

- Subscription được tạo từ trace context nào?
- request(n) xảy ra khi nào và từ thread nào?
- onNext chạy ở executor nào?
- onError/onComplete được phát ở đâu?
- Có operator boundary đổi scheduler không?
- Cancellation có tạo span/event hoặc log để phân biệt với completion không?

### Backpressure và latency

Một trace dài không nhất thiết có CPU processing chậm. Consumer có thể đang chờ demand, queue hoặc downstream capacity. Hãy so sánh thời gian chờ queue, thời gian callback thực thi, thời gian chờ external dependency và thời gian bị backpressure. Không gộp tất cả thành một processing duration nếu cần chẩn đoán bottleneck.

### Terminal signal

Ghi nhận onError và onComplete như các outcome khác nhau. Cancellation là hành động điều khiển, không phải terminal success. Nếu chỉ log “stream stopped”, sẽ khó phân biệt hoàn tất bình thường, lỗi và người dùng hủy.

## 11. Debug message broker và consumer retry

Triệu chứng: producer trace có đủ span nhưng consumer trace bắt đầu như một trace mới không liên quan.

### Kiểm tra header

- Producer có inject traceparent/tracestate không?
- Broker có giữ nguyên header qua routing/dead-letter không?
- Consumer có extract đúng carrier không?
- Header có bị đổi tên hoặc bị filter không?
- Retry topic/queue có giữ trace context và event ID không?

Mỗi lần delivery có thể tạo một processing span riêng. Ghi message ID, destination và attempt theo convention phù hợp. Nếu redelivery, trace cần cho thấy đây là attempt mới của cùng event.

Retry có thể xảy ra sau thời gian dài. Không nhất thiết giữ một span cha mở xuyên suốt delay. Có thể tạo span mới cho từng attempt và liên kết tới context ban đầu bằng span link hoặc event correlation, theo semantics của hệ thống.

Khi message vào DLQ, ghi event/message ID, source destination/partition/offset, retry attempt cuối, error type, failure stage, original trace context và thời điểm bàn giao. Không ghi payload nhạy cảm vào DLQ metadata hoặc trace attributes nếu không cần.

## 12. Debug fan-out/fan-in và batch

Nếu một request tạo ba nhánh inventory, pricing và customer, trace nên có ba span con. So sánh duration để xác định nhánh chậm.

Span combine bắt đầu khi đủ kết quả hoặc khi policy quyết định partial result. Attributes có thể ghi số nhánh expected, completed, failed và result policy. Không dùng ID của từng nhánh làm metric label.

Một nhánh thất bại nhưng hai nhánh khác thành công. Trace nên giữ error trên span lỗi; parent span phản ánh outcome tổng theo business policy. Nếu partial result được chấp nhận, không đánh dấu toàn trace là success mà thiếu metadata về nhánh lỗi.

Một batch có thể gồm event từ nhiều trace. Dùng batch span và links tới trace nguồn nếu phù hợp. Giữ event ID/offset theo từng record trong structured log hoặc batch metadata có kiểm soát; không tạo hàng trăm attribute không giới hạn trên một span.

## 13. Debug timeout, duplicate và side effect không rõ kết quả

Trace có thể cho biết client timeout, nhưng không tự chứng minh remote đã hay chưa commit.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant R as Remote API
    C->>R: authorize(idempotencyKey)
    R->>R: Commit authorization
    R--xC: Response lost
    C->>C: Timeout
    C->>R: Retry same key
    R-->>C: Return stored result
~~~

Để debug:

- Giữ idempotency key ổn định qua retry.
- Log attempt và remote operation ID nếu có.
- Phân biệt request attempt với side effect created.
- Tra cứu trạng thái remote khi kết quả ambiguous.
- Đối chiếu source ACK với durable sink outcome.

Metrics nên có duplicate counter; trace/log cần event ID để tra cứu một event cụ thể. Không đưa event ID làm metric label vì cardinality cao.

Nếu trace kết thúc ở client timeout, server span có thể không được export, bị sample hoặc nằm ở hệ thống khác. Cần kiểm tra remote logs/metrics, idempotency store và business record.

## 14. Sampling và khả năng giữ trace lỗi

Tracing mọi request có thể tốn chi phí CPU, network và storage. Sampling quyết định trace nào được lưu.

### Head sampling

Quyết định sample ở đầu trace. Cách này tiết kiệm tài nguyên nhưng có thể bỏ qua trace cuối cùng phát sinh lỗi hoặc latency cao nếu quyết định sample đã là no.

### Tail sampling

Quyết định sau khi collector/backend đã quan sát các span cần thiết. Có thể giữ trace có error hoặc latency cao, nhưng cần buffer và cấu hình collector đủ tài nguyên.

### Debugging implication

- Không tìm thấy trace không chứng minh request chưa chạy.
- Trace có thể bị sample out hoặc export thất bại.
- Giữ metrics/log đủ để phát hiện lỗi ngay cả khi trace không được lưu.
- Nếu cần debug incident, cân nhắc tail sampling theo error/latency và giới hạn lưu trữ.

Trace có thể chứa identifiers hoặc metadata nhạy cảm. Cần retention, access control, redaction và audit cho observability backend.

## 15. Quy trình điều tra một lỗi dataflow

~~~mermaid
flowchart TD
    A["Alert / symptom"] --> B["Find affected time and service"]
    B --> C["Check RED metrics"]
    C --> D["Find trace or correlation ID"]
    D --> E["Locate first failing / slow span"]
    E --> F["Compare logs and attributes"]
    F --> G["Check queue, thread and dependency metrics"]
    G --> H["Reproduce with event ID / fault injection"]
    H --> I["Fix and verify recovery invariant"]
~~~

### Bước 1: Xác định phạm vi

- Service, pipeline, operator và partition bị ảnh hưởng.
- Thời gian bắt đầu, tần suất và mức độ ảnh hưởng.
- Lỗi xảy ra với tất cả record hay chỉ một key/schema.

### Bước 2: Đọc metrics trước

Kiểm tra error rate, latency, queue depth, oldest age, retry, DLQ và saturation. Metrics giúp khoanh vùng stage hoặc dependency đang bất thường.

### Bước 3: Tìm trace đại diện

Chọn trace lỗi và trace thành công gần thời điểm đó. So sánh span duration, parent-child/link, attributes và event timeline.

### Bước 4: Đối chiếu log

Tra theo trace ID, span ID, event ID, partition/offset và operation ID. Kiểm tra context có bị mất tại thread, executor hoặc broker boundary không.

### Bước 5: Xác định failure boundary

Tìm nơi cuối cùng có bằng chứng thành công và nơi đầu tiên có bằng chứng lỗi/timeout. Với external side effect, kiểm tra durable state hoặc operation status trước khi retry thủ công.

### Bước 6: Tái hiện và xác minh

Dùng test event có ID cố định, controlled delay/fault và môi trường cô lập. Sau fix, kiểm tra không mất event, không lặp side effect và trace context tiếp tục qua các boundary.

## 16. Java 17: context propagation qua executor với OpenTelemetry

Ví dụ minh họa capture context trước khi submit task và tạo child span trong worker. Cần có OpenTelemetry API/SDK dependency và cấu hình tracer phù hợp.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Order(String id, String type) {}
record Result(String orderId, boolean accepted) {}

final class AsyncOrderProcessor {
    private final Tracer tracer;
    private final Executor executor;

    AsyncOrderProcessor(Tracer tracer, Executor executor) {
        this.tracer = tracer;
        this.executor = executor;
    }

    CompletableFuture<Result> process(Order order) {
        Context captured = Context.current();

        return CompletableFuture.supplyAsync(() -> {
            try (Scope parentScope = captured.makeCurrent()) {
                Span span = tracer.spanBuilder("order.validate")
                    .setSpanKind(SpanKind.INTERNAL)
                    .startSpan();

                try (Scope spanScope = span.makeCurrent()) {
                    span.setAttribute("order.type", order.type());
                    return new Result(order.id(), validate(order));
                } catch (RuntimeException error) {
                    span.recordException(error);
                    span.setStatus(StatusCode.ERROR);
                    throw error;
                } finally {
                    span.end();
                }
            }
        }, executor);
    }

    private boolean validate(Order order) {
        return order.id() != null && !order.id().isBlank();
    }
}
~~~

### Điều cần quan sát

- captured được lấy ở thread gọi process, trước khi task được submit.
- Worker make captured context current trước khi tạo child span.
- Child span được end trong finally.
- Scope được đóng theo thứ tự ngược lại: span scope trước, parent scope sau.
- Nếu executor reject task, cần log/metric rejection ở boundary submit.

Trong production, có thể dùng OpenTelemetry Java agent hoặc executor instrumentation để propagation tự động. Nếu đã tự instrument, tránh tạo duplicate span cho cùng operation.

## 17. Kiểm thử observability và context propagation

### Test context qua executor

- Tạo parent span.
- Capture context rồi submit task sang worker khác.
- Tạo child span trong worker.
- Export bằng in-memory exporter/test exporter.
- Xác minh trace ID giống parent và parent span ID đúng.
- Xác minh scope được restore sau callback.

### Test qua message broker

- Producer inject trace context vào header.
- Consumer extract header và tạo processing span.
- Xác minh trace liên kết đúng theo convention.
- Test header bị thiếu, malformed hoặc bị strip.
- Test retry/DLQ vẫn giữ event identity và correlation metadata.

### Test log correlation

- Ghi log trong request thread và worker thread.
- Xác minh trace_id/span_id có field riêng.
- Chạy nhiều task xen kẽ trên cùng worker pool để phát hiện context leakage.
- Xác minh MDC/context được clear sau task.

### Test sampling và export

- Tạo trace success, error và latency cao.
- Xác minh sampler giữ trace theo policy.
- Mô phỏng Collector/backend unavailable.
- Kiểm tra ứng dụng không bị block vô hạn khi exporter chậm.
- Theo dõi dropped spans và exporter queue.

## 18. Những lỗi thường gặp khi debug bất đồng bộ

| Lỗi | Triệu chứng | Cách khắc phục |
|---|---|---|
| Không propagate context qua executor | Worker log thiếu trace ID | Capture/restore context hoặc dùng instrumentation |
| Scope không được đóng | Task sau nhận nhầm context | try-with-resources/finally |
| Parent span end quá sớm | Child span rời hoặc trace khó đọc | Quản lý span lifecycle theo async operation |
| Gán correlation ID bằng trace ID | Retry/batch khó liên kết đúng | Giữ business ID và trace ID riêng |
| Không inject context vào broker header | Consumer trace bắt đầu độc lập | Inject/extract W3C context |
| Batch chỉ giữ context của record đầu | Mất quan hệ với các record khác | Batch span và links |
| Tạo span name chứa ID động | Backend cardinality cao | Tên operation ổn định |
| Dùng event ID làm metric label | Metrics backend quá tải | Dùng ID trong log/trace, metric label có cardinality thấp |
| Chỉ xem trace, bỏ qua metrics | Bỏ sót lỗi bị sampling | Kết hợp RED/USE, logs và traces |
| Ghi payload hoặc token vào span | Rò rỉ dữ liệu | Allowlist và redaction |
| Retry tạo trace mới không liên kết | Mất lịch sử operation | Parent/link và correlation metadata |
| Không phân biệt timeout với remote failure | Retry tạo duplicate side effect | Idempotency và reconciliation |
| Exporter/Collector bị nghẽn | Trace thiếu hoặc đến muộn | Theo dõi telemetry pipeline |

## 19. Bài tập vận dụng

### Bài 1 — Vẽ trace tree

Một order tạo ba nhánh inventory, pricing và customer rồi fan-in. Vẽ trace/span tree, ghi span nào là parent và span nào là child.

### Bài 2 — Mất context qua CompletableFuture

HTTP handler có trace ID nhưng callback thenApplyAsync không có. Liệt kê nguyên nhân có thể xảy ra và cách kiểm chứng bằng worker thread name cùng test exporter.

### Bài 3 — Context qua broker

Producer gửi message qua broker, consumer tạo trace mới. Xác định các bước inject/extract traceparent và header cần kiểm tra.

### Bài 4 — Retry sau timeout

External API đã commit nhưng response bị mất. Thiết kế trace cho hai attempt và giải thích cách liên kết chúng mà không giữ parent span mở quá lâu.

### Bài 5 — Batch nhiều trace

Một batch chứa 50 message từ 50 trace khác nhau. Thiết kế batch span, span links và log fields để không làm mất event identity.

### Bài 6 — Backpressure

Trace cho thấy operator chờ lâu nhưng CPU thấp. Đề xuất metrics cần xem để phân biệt queue wait, demand wait, connection pool wait và remote latency.

### Bài 7 — Sampling

Trace lỗi không xuất hiện trong backend nhưng error counter tăng. Phân tích head sampling, tail sampling, collector drop và exporter failure.

### Bài 8 — Incident drill

Thiết kế quy trình điều tra một pipeline có duplicate payment sau reconnect: tìm trace, đối chiếu event ID, attempt, idempotency key, remote operation ID và source ACK.

### Checklist debug qua ranh giới bất đồng bộ

- Trace ID và business event ID có được phân biệt rõ không?
- Parent-child hoặc span link có phản ánh đúng quan hệ công việc không?
- Context có được capture/restore qua executor và callback không?
- Scope có được đóng để tránh context leakage không?
- Trace context có được inject/extract qua broker và HTTP boundary không?
- Retry, batch, fan-out và fan-in có thể lần theo không?
- Span name ổn định và attributes có cardinality phù hợp không?
- Logs có trace_id, span_id, event_id, attempt và operation ID riêng không?
- Metrics có RED/USE, queue age, backpressure và retry/DLQ không?
- Sampling/export failure có được quan sát không?
- PII, secrets và payload nhạy cảm có được redact không?
- External side effect ambiguous có được đối chiếu với durable state không?
- Test có xác minh context propagation và không rò context giữa worker không?

Gỡ lỗi qua ranh giới bất đồng bộ đòi hỏi theo dõi cả identity của operation lẫn lifecycle của từng task. Trace cho thấy graph thực thi, context propagation giữ mối liên hệ qua thread và process, structured logs cung cấp sự kiện cụ thể, còn metrics chỉ ra mức độ và vị trí bất thường. Khi các tín hiệu này nhất quán, người vận hành có thể lần từ triệu chứng ở sink về đúng boundary gây lỗi mà không nhầm timeout, retry hoặc cancellation với kết quả nghiệp vụ đã commit.
