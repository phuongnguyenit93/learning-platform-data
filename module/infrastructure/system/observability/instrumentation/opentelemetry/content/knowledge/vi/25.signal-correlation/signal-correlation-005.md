# Định danh thao tác và quy ước giúp chuyển giữa các tín hiệu

Liên kết traces, metrics và logs hiệu quả đòi hỏi các tín hiệu phải mô tả cùng một service và thao tác bằng những định danh, thuộc tính có ngữ nghĩa nhất quán. **Trace ID** nối các span trong cùng một luồng xử lý; **Span ID** xác định một thao tác cụ thể; **semantic conventions** chuẩn hóa tên thuộc tính và cách mô tả thao tác; **log trace context** và **metric exemplars** giúp chuyển từ một log hoặc metric sang trace liên quan.

Trong ứng dụng Java/Spring Boot, Java Agent hoặc OpenTelemetry SDK tạo trace context khi xử lý request. Logging integration có thể gắn Trace ID/Span ID vào LogRecord; Metrics SDK có thể lưu exemplar mang trace context cho một số phép đo. Khi Resource và thuộc tính tuân theo cùng quy ước, người vận hành có thể bắt đầu từ biểu đồ tổng quan, mở trace đại diện, rồi tìm đúng log của thao tác cần điều tra.

## 1. Vì sao cần định danh và quy ước chung?

Ba tín hiệu trả lời các câu hỏi khác nhau:

- **Metrics:** điều gì đang bất thường trên diện rộng, chẳng hạn latency tăng hoặc error rate cao?
- **Traces:** một request cụ thể đã đi qua service, dependency và thao tác nào?
- **Logs:** tại một thời điểm trong thao tác, ứng dụng đã ghi nhận sự kiện hoặc lỗi gì?

Nếu mỗi tín hiệu dùng tên service, route, operation hoặc error category khác nhau, việc chuyển từ tín hiệu này sang tín hiệu khác sẽ khó khăn. Một biểu đồ có thể ghi `orders-api`, trace lại ghi `order-service`, còn log dùng `orders`; người vận hành không chắc chúng có cùng nguồn hay không.

Một bộ quy ước chung giúp giữ các khái niệm sau nhất quán:

| Khái niệm | Định danh hoặc quy ước | Dùng để |
| --- | --- | --- |
| Service phát telemetry | Resource `service.name` | Tìm cùng service trong traces, metrics, logs |
| Phiên bản service | Resource `service.version` | Phân biệt hành vi giữa các bản triển khai |
| Môi trường | Resource `deployment.environment.name` | Phân biệt production, staging, development |
| Luồng request | `trace_id` / TraceId | Liên kết các span và log record trong cùng trace |
| Thao tác cụ thể | `span_id` / SpanId | Liên kết log với span gần nhất |
| Tên thao tác | Span name và semantic attributes | Nhận diện operation ổn định |
| Đo lường liên quan trace | Metric exemplar | Mở trace đại diện từ một metric data point |

Các định danh này bổ sung cho nhau. Service name không thay thế Trace ID; Trace ID không mô tả tên thao tác; Span ID không phải mã đơn hàng hoặc mã người dùng.

## 2. Phân biệt service identity, operation identity và request identity

Ba cấp định danh thường xuất hiện cùng nhau:

- **Service identity:** service nào phát telemetry? Thường được biểu diễn bằng Resource attributes.
- **Operation identity:** thao tác nào đang được thực hiện? Được biểu diễn bằng span name và semantic attributes như HTTP method, route hoặc RPC method.
- **Request/trace identity:** lần thực thi cụ thể nào đang được quan sát? Được biểu diễn bằng Trace ID và Span ID.

Ví dụ một request gửi đơn hàng:

| Cấp | Giá trị minh họa |
| --- | --- |
| Service | `order-service` |
| Operation | `POST /orders/{orderId}` hoặc `order.submit` |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Span ID | `00f067aa0ba902b7` |

Tên operation nên ổn định và không chứa ID động. Trace ID và Span ID là định danh kỹ thuật do tracing system tạo ra, không phải khóa nghiệp vụ. Nếu cần tìm một order cụ thể, có thể ghi `order.id` trong trace/log theo chính sách dữ liệu, nhưng không dùng nó thay Trace ID.

## 3. Resource attributes giữ service identity nhất quán

Resource mô tả thực thể phát telemetry. Các signal từ cùng một service nên dùng cùng Resource identity khi chúng đến từ cùng tiến trình hoặc cùng nguồn phát.

Các thuộc tính thường dùng:

- `service.name`: tên service ổn định, ví dụ `order-service`.
- `service.namespace`: nhóm hoặc namespace service, ví dụ `commerce`.
- `service.version`: phiên bản ứng dụng.
- `service.instance.id`: định danh instance nếu cần phân biệt replica.
- `deployment.environment.name`: môi trường triển khai.

Ví dụ cấu hình Java Agent:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Cấu hình Resource ở SDK/Agent hoặc application deployment. Nếu traces, metrics và logs được tạo từ cùng ứng dụng nhưng đi qua các pipeline khác nhau, giữ cùng service identity để backend có thể nhóm chúng đúng cách.

Không dùng một `service.name` cố định ở Collector gateway chung cho nhiều ứng dụng. Điều đó làm telemetry của các service khác nhau trông như cùng một nguồn.

## 4. Span name và semantic conventions định danh thao tác

Span name mô tả thao tác ở mức dễ đọc. Semantic conventions bổ sung các thuộc tính có cấu trúc để backend có thể truy vấn thống nhất.

Ví dụ với HTTP server:

- Span name có thể theo mẫu `POST /orders/{orderId}`.
- `http.request.method=POST`.
- `http.route=/orders/{orderId}`.
- `http.response.status_code=201`.

Với thao tác nghiệp vụ nội bộ, tên như `order.submit` hoặc `inventory.reserve` có thể giúp nhận diện ranh giới nghiệp vụ. Với database hoặc RPC, dùng semantic conventions tương ứng thay vì tự đặt tên và key tùy tiện.

Một span nên có tên ổn định giữa các request. Không đưa URL đầy đủ có ID động vào span name, ví dụ `POST /orders/12345`, vì điều đó làm trace khó nhóm và có thể tạo cardinality lớn ở hệ thống phân tích.

## 5. Semantic conventions giúp chuyển giữa các tín hiệu

Semantic conventions là bộ quy ước tên và ý nghĩa của attributes, span, metric và log event. Khi các thư viện và ứng dụng dùng cùng quy ước, một khái niệm có thể được tìm thấy ở nhiều signal.

Ví dụ:

| Khái niệm | Traces | Metrics | Logs |
| --- | --- | --- | --- |
| HTTP method | `http.request.method` trên span | Dimension nếu phù hợp | Attribute nếu cần |
| HTTP route | `http.route` trên server span | Dimension route template | Attribute của request log |
| HTTP status | `http.response.status_code` | Có thể phân nhóm status | Attribute của access/error log |
| Service identity | Resource `service.name` | Resource `service.name` | Resource `service.name` |
| Error type | `error.type` hoặc exception attributes | Nhóm lỗi có cardinality thấp | `error.type` / exception fields |

Tên và yêu cầu cụ thể của semantic conventions có thể thay đổi theo phiên bản và signal. Hãy dùng tài liệu semantic conventions hiện hành cho HTTP, database, RPC, messaging và exception; tránh tự tạo key trùng nghĩa với key chuẩn.

Một quy ước chung không có nghĩa phải sao chép mọi attribute sang mọi signal. Chỉ đưa dimension cần thiết vào metrics; logs có thể giữ thêm chi tiết; traces có thể ghi ngữ cảnh của từng span.

## 6. Trace ID và Span ID là khóa liên kết logs với traces

Một LogRecord của OpenTelemetry có các trường dành riêng cho trace context:

- `TraceId`: Trace ID liên quan đến log.
- `SpanId`: Span hiện hành liên quan đến log.
- `TraceFlags`: cờ của trace context, bao gồm sampled flag.

Khi log được phát trong Context có span hiện hành, logging integration tương thích có thể gắn các trường này vào LogRecord. Backend sau đó có thể mở trace hoặc span từ log.

Ví dụ biểu diễn một log record theo dạng JSON khái niệm:

~~~json
{
  "timestamp": "2026-12-05T10:15:30.123Z",
  "severity_text": "ERROR",
  "body": "Payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "attributes": {
    "payment.provider": "bank-a",
    "error.type": "PaymentTimeoutException"
  }
}
~~~

Tên field khi xuất sang JSON hoặc backend có thể là `trace_id`, `span_id` hoặc cách đặt tên riêng. Trong OpenTelemetry Log Data Model, chúng tương ứng với trường TraceId và SpanId. Không giả định mọi logging framework tự động thêm chúng nếu chưa cấu hình bridge/appender hoặc instrumentation phù hợp.

## 7. Giữ Context hiện hành trong Java/Spring Boot

Khi một span được tạo và đặt thành current, các thao tác bên trong có thể dùng Context đó. Logging integration có thể đọc Context hiện hành để liên kết LogRecord với span.

Ví dụ minh họa:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class PaymentService {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentService.class);

    private final Tracer tracer;

    public PaymentService(Tracer tracer) {
        this.tracer = tracer;
    }

    public PaymentResult authorize(PaymentCommand command) {
        var span = tracer.spanBuilder("payment.authorize")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            log.info("Authorizing payment with provider={}",
                command.provider());
            return callProvider(command);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(
                io.opentelemetry.api.trace.StatusCode.ERROR
            );
            log.error("Payment authorization failed", error);
            throw error;
        } finally {
            span.end();
        }
    }

    private PaymentResult callProvider(PaymentCommand command) {
        // Gọi payment provider.
        return PaymentResult.approved();
    }
}
~~~

Đoạn mã đặt span thành current trong suốt thao tác. Để log thực sự có TraceId/SpanId, ứng dụng cần logging integration tương thích với OpenTelemetry hoặc cấu hình structured logging đọc Context. SLF4J tự nó không bảo đảm các trường trace context sẽ được export.

Nếu dùng Java Agent, kiểm tra logging instrumentation và bridge/appender của phiên bản agent. Nếu tự cấu hình SDK, kiểm tra cách logging framework chuyển log thành OpenTelemetry LogRecord.

## 8. Context propagation nối traces xuyên service

Trace ID chỉ có ích khi được truyền qua ranh giới xử lý. Với HTTP, W3C Trace Context thường dùng header `traceparent` để truyền Trace ID, Parent Span ID và Trace Flags.

Luồng điển hình:

1. Service A nhận request và tạo server span.
2. Khi gọi service B, HTTP client instrumentation tạo client span.
3. Instrumentation inject trace context vào outbound header.
4. Service B extract context và tạo server span con.
5. Log trong service B được gắn cùng Trace ID và Span ID của span hiện hành.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as order-service
    participant B as payment-service
    participant O as OTLP backend

    C->>A: POST /orders
    A->>A: Server span (Trace T)
    A->>B: HTTP request + traceparent
    B->>B: Extract Trace T, create child server span
    B->>B: Emit log with TraceId/SpanId
    B-->>A: Payment response
    A->>O: Export spans and logs
    B->>O: Export spans and logs
~~~

Nếu propagation bị mất, service B có thể tạo trace mới hoặc span không có parent mong muốn. Khi đó log ở service B không mở được cùng trace với service A. Với messaging hoặc async workflow, dùng propagation qua message headers và span links theo semantics phù hợp.

## 9. Metric exemplar nối một phép đo với trace đại diện

Metrics thường tổng hợp nhiều lần đo thành data point. Gắn Trace ID vào mọi metric attribute sẽ tạo cardinality rất cao. Thay vào đó, OpenTelemetry Metrics hỗ trợ **exemplars**: mẫu phép đo được lưu kèm một phần trace context và filtered attributes.

Một exemplar có thể chứa:

- Thời điểm phép đo.
- Giá trị phép đo.
- Trace ID và Span ID nếu có context phù hợp.
- Một số filtered attributes được chọn.

Ví dụ, một histogram ghi nhận thời lượng HTTP request. Trong số nhiều phép đo, SDK có thể giữ exemplar cho một request cụ thể. Backend metrics hỗ trợ exemplars có thể hiển thị điểm đó và mở trace tương ứng.

~~~mermaid
flowchart LR
    A[HTTP request measurement] --> B[Histogram aggregation]
    B --> C[Metric data point]
    A --> D[Exemplar reservoir]
    D --> E[Exemplar with TraceId / SpanId]
    C --> F[Metrics backend]
    E --> F
    F --> G[Open related trace]
~~~

Exemplar không phải một span mới và cũng không phải bản ghi đầy đủ cho mọi phép đo. Nó là liên kết mẫu giữa metric measurement và trace context.

## 10. Vì sao không đưa Trace ID thành metric label?

Trace ID gần như duy nhất cho mỗi request. Nếu đưa nó thành metric attribute, mỗi request có thể tạo một time series riêng. Điều này làm cardinality tăng rất nhanh, tăng chi phí lưu trữ/index và có thể làm backend metrics quá tải.

Không nên làm:

~~~java
counter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("trace_id"),
        Span.current().getSpanContext().getTraceId()
    )
);
~~~

Thay vào đó:

- Dùng Resource attributes cho service identity.
- Dùng metric attributes có tập giá trị hữu hạn như method, route template, status class.
- Dùng exemplars để liên kết một số phép đo với trace context.
- Dùng Trace ID trong LogRecord hoặc span context khi cần điều tra từng request.

Đây là ranh giới quan trọng: metrics mô tả xu hướng tổng hợp; traces và logs giữ định danh chi tiết của từng lần thực thi.

## 11. Ví dụ ghi metric trong span để exemplar có thể được tạo

Khi đo lường diễn ra trong Context có span hiện hành, Metrics SDK có thể dùng trace context cho exemplar nếu exemplar filter/reservoir và exporter/backend hỗ trợ.

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.trace.Span;

LongCounter processedOrders = meter
    .counterBuilder("orders.processed")
    .setDescription("Number of orders processed")
    .setUnit("{order}")
    .build();

try (Scope scope = span.makeCurrent()) {
    processedOrders.add(
        1,
        Attributes.of(
            AttributeKey.stringKey("order.channel"),
            "web"
        )
    );
    processOrder();
}
~~~

Ví dụ minh họa measurement được ghi trong Context của span. Không phải mọi lần đo đều trở thành exemplar: SDK chọn mẫu theo cấu hình và khả năng của exemplar reservoir. Backend cũng phải lưu và hiển thị exemplars, đồng thời biết cách liên kết Trace ID với trace datasource.

Nếu span bị sampling hoặc trace bị loại ở một tầng khác, exemplar có thể không mở được trace tương ứng. Metrics tổng hợp vẫn có thể tồn tại ngay cả khi trace chi tiết không có trong backend.

## 12. Chọn attributes nhất quán giữa các tín hiệu

Một số thuộc tính có thể xuất hiện ở nhiều signal nếu chúng mô tả cùng một khái niệm:

| Thuộc tính | Kiểu dữ liệu gợi ý | Dùng ở đâu |
| --- | --- | --- |
| `service.name` | string | Resource của traces, metrics, logs |
| `http.request.method` | string | Span, log; metric dimension nếu hữu hạn |
| `http.route` | string route template | Span, log; metric dimension nếu chuẩn hóa |
| `http.response.status_code` | integer | Span, log; metric dimension nếu cần |
| `error.type` | string | Span/log; metric chỉ khi nhóm lỗi có cardinality thấp |
| `payment.provider` | string | Span/log; metric nếu danh sách provider hữu hạn |
| `order.id` | string | Log/span khi có nhu cầu và được phép; tránh metric label |

Dùng cùng key không có nghĩa phải dùng cùng kiểu dữ liệu hoặc cùng phạm vi ở mọi nơi mà không kiểm tra. Tuân theo semantic convention của signal tương ứng và giữ ý nghĩa nhất quán.

## 13. Instrumentation Scope giúp nhận diện nguồn instrumentation

Instrumentation Scope mô tả thư viện hoặc thành phần tạo telemetry. Ví dụ:

- `com.example.orders` phiên bản `1.4.0`.
- `io.opentelemetry.instrumentation.spring-webmvc` phiên bản cụ thể.
- Một instrumentation module của Java Agent.

Resource trả lời “service hoặc instance nào phát dữ liệu?”. Instrumentation Scope trả lời “thư viện nào tạo telemetry?”. Hai ứng dụng có thể dùng cùng thư viện nên có cùng scope nhưng Resource khác nhau.

Scope hữu ích khi so sánh dữ liệu từ auto-instrumentation với custom instrumentation. Nếu span bị tạo trùng, scope có thể giúp xác định module hoặc thư viện nào phát span đó.

## 14. Logs, traces và metrics có thể dùng chung error semantics

Khi một thao tác thất bại, cần giữ cách mô tả lỗi đủ nhất quán:

- Span có thể đặt status ERROR và ghi exception event/attributes.
- Log record có severity ERROR, error type và thông điệp lỗi.
- Metrics có thể tăng counter lỗi hoặc ghi status dimension có cardinality thấp.

Ví dụ cùng một lỗi thanh toán:

| Signal | Biểu diễn |
| --- | --- |
| Trace | Span `payment.authorize`, status ERROR, `error.type=PaymentTimeoutException` |
| Log | Severity ERROR, body mô tả timeout, TraceId/SpanId |
| Metric | `payment.authorization.failures` tăng 1, dimension `provider=bank-a` |

Không nên biến exception message đầy đủ thành metric label vì nội dung có thể thay đổi theo từng request. Dùng error type hoặc nhóm lỗi ổn định cho metrics; giữ chi tiết cần điều tra trong trace/log.

## 15. Liên kết khi xử lý bất đồng bộ và fan-in

Không phải mọi quan hệ đều là parent-child đơn giản. Một message có thể được xử lý sau thời gian dài, một batch có thể gom nhiều message hoặc một tác vụ có thể phụ thuộc nhiều trace.

Trong các trường hợp đó:

- Propagate trace context qua message headers nếu semantics phù hợp.
- Dùng span links khi một span liên quan đến nhiều span/trace nguồn hoặc quan hệ không phù hợp với parent-child.
- Giữ message ID hoặc job ID như business correlation attribute nếu cần, nhưng không thay Trace ID.
- Dùng event name và operation name ổn định để tìm loại công việc.
- Không giữ một span mở quá lâu chỉ để bao toàn bộ thời gian chờ message nếu mô hình trace không phù hợp.

Span links giúp biểu diễn quan hệ giữa các span mà không ép chúng vào một cây parent-child giả tạo. Backend phải hỗ trợ hiển thị links để người điều tra dùng được liên kết này.

## 16. Sampling và giới hạn của correlation

Correlation không bảo đảm mọi tín hiệu đều có đầy đủ dữ liệu cho mọi request.

- Head sampling có thể loại trace ngay từ SDK.
- Logs vẫn có thể được ghi nếu logging pipeline hoạt động độc lập, nhưng trace tương ứng có thể không tồn tại ở backend.
- Metrics thường vẫn được tổng hợp dù không có trace cho mọi request.
- Exemplars có thể chỉ giữ một số phép đo và chỉ liên kết được khi trace context phù hợp.
- Tail sampling ở Collector có thể giữ hoặc loại trace sau khi đã nhận spans; cần kiểm tra exemplar/log links nếu trace bị loại ở tầng sau.

Vì vậy, không xem số lượng trace là tổng request chính xác khi sampling đang bật. Dùng metrics để quan sát tổng thể, exemplars để mở một số trace đại diện và logs để tìm chi tiết sự kiện. Nếu cần điều tra một lớp request cụ thể, hãy thiết kế sampling policy phù hợp và hiểu giới hạn dữ liệu được giữ.

## 17. Quy trình điều tra từ metrics sang traces rồi logs

Một quy trình thực tế có thể bắt đầu từ biểu đồ latency:

1. Chọn service và operation có p95 latency tăng.
2. Lọc theo Resource `service.name` và route template.
3. Mở exemplar trên histogram nếu backend hỗ trợ.
4. Mở trace tương ứng bằng Trace ID.
5. Tìm span chậm nhất hoặc span có status ERROR.
6. Mở logs liên kết bằng Trace ID/Span ID.
7. Đối chiếu error type, provider, status và timestamp.
8. So sánh với các trace khác cùng operation để xác định phạm vi lỗi.

~~~mermaid
flowchart TD
    A[Metrics: latency or error spike] --> B[Select service and operation]
    B --> C[Open exemplar]
    C --> D[Trace: inspect spans and dependencies]
    D --> E[Log: filter by TraceId / SpanId]
    E --> F[Identify error and affected operation]
~~~

Nếu backend không hỗ trợ exemplar, có thể tìm trace theo thời gian, service, route và các attribute phù hợp. Cách này kém chính xác hơn và không nên dựa vào timestamp một mình khi traffic cao.

## 18. Kiểm tra correlation trong hệ thống Java/Spring Boot

Khi triển khai, xác minh từng mắt xích:

- Resource `service.name` giống nhau giữa traces, metrics và logs.
- Span name và semantic attributes ổn định.
- HTTP client/server instrumentation truyền W3C Trace Context.
- Log integration giữ TraceId/SpanId từ Context hiện hành.
- Metrics SDK có exemplar support và filter phù hợp.
- Metrics exporter/backend giữ exemplars.
- Trace backend có dữ liệu tương ứng với Trace ID.
- Log backend có thể lọc theo Trace ID hoặc Span ID.
- Sampling policy không làm mất phần lớn trace cần điều tra.

Có thể tạo một request thử nghiệm đi qua ít nhất hai service, phát một log trong span và ghi một metric measurement trong cùng Context. Sau đó kiểm tra xem backend có thể đi từ metric exemplar sang trace và từ trace sang log hay không.

## 19. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Logs không có TraceId/SpanId | Log phát ngoài span hoặc logging integration không capture Context | Kiểm tra Scope và bridge/appender |
| Trace của service con tách thành trace mới | W3C context không được inject/extract | Kiểm tra traceparent và client/server instrumentation |
| Metric không mở được trace | Backend không hỗ trợ exemplar hoặc trace không được lưu | Kiểm tra exemplar export, datasource mapping và sampling |
| Metrics cardinality tăng mạnh | Đưa Trace ID hoặc ID động thành metric attribute | Chuyển sang exemplar và dimensions hữu hạn |
| Cùng service xuất hiện nhiều node | service.name không nhất quán | Chuẩn hóa Resource tại SDK/Agent |
| Không tìm thấy operation giữa các signal | Span name, route và log field dùng quy ước khác nhau | Chuẩn hóa semantic conventions |
| Log mở sai span | Logging context bị mất hoặc bất đồng bộ sai | Kiểm tra Context propagation qua executor/reactive chain |
| Trace thiếu một phần dependency | Sampling, export failure hoặc propagation mất | Kiểm tra từng tầng và sampling policy |
| Error metric không khớp logs | Error type hoặc status mapping không thống nhất | Chuẩn hóa error categories và status semantics |

## 20. Checklist liên kết các tín hiệu

- [ ] Dùng Resource `service.name`, version và environment nhất quán.
- [ ] Đặt span name ổn định, không chứa ID động.
- [ ] Dùng semantic conventions cho HTTP, RPC, database và messaging.
- [ ] Giữ TraceId/SpanId trong LogRecord khi có Context phù hợp.
- [ ] Xác minh logging bridge/appender thực sự capture Context.
- [ ] Dùng metric exemplars để liên kết phép đo với trace khi được hỗ trợ.
- [ ] Không dùng Trace ID làm metric label.
- [ ] Giữ metric dimensions có cardinality kiểm soát.
- [ ] Propagate W3C Trace Context qua HTTP và messaging.
- [ ] Dùng span links cho quan hệ async/fan-in phù hợp.
- [ ] Giữ error semantics nhất quán giữa span, log và metric.
- [ ] Hiểu tác động của head/tail sampling đến khả năng mở trace.
- [ ] Xác nhận backend hỗ trợ exemplar và link logs/traces.
- [ ] Kiểm thử luồng metrics → trace → logs bằng request thực tế.

Định danh service, operation và trace giải quyết các cấp liên kết khác nhau. Resource attributes nhận diện nguồn phát; semantic conventions mô tả thao tác bằng tên và key ổn định; TraceId/SpanId nối logs với spans; exemplars tạo liên kết có kiểm soát từ metrics đến trace. Khi Java/Spring Boot giữ Context xuyên request, logging integration và metrics backend hỗ trợ các trường liên kết, người vận hành có thể đi từ dấu hiệu bất thường tổng thể đến đúng request và sự kiện gây ra vấn đề mà không làm metrics cardinality tăng theo từng request.

## Tài liệu tham khảo

- [OpenTelemetry semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry Logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [OpenTelemetry Metrics data model and exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry Java instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)
