# Từ hành động nghiệp vụ đến dữ liệu có thể điều tra

Một yêu cầu tạo đơn hàng có thể đi qua nhiều thành phần: API nhận yêu cầu, dịch vụ đơn hàng kiểm tra dữ liệu, dịch vụ kho giữ hàng, cổng thanh toán xử lý giao dịch và cơ sở dữ liệu lưu kết quả. Khi người dùng báo rằng thao tác chậm hoặc thất bại, một dòng log riêng lẻ thường không cho biết thành phần nào gây ra vấn đề. Một biểu đồ tổng hợp cũng không giải thích được điều gì đã xảy ra với một yêu cầu cụ thể.

OpenTelemetry giúp nối các góc nhìn đó thành một dòng dữ liệu thống nhất. **Trace** mô tả đường đi và thời gian của một lần thực thi; **metric** cho biết xu hướng về lưu lượng, độ trễ và lỗi; **log** ghi lại sự kiện chi tiết. Khi các tín hiệu mang cùng ngữ cảnh, người vận hành có thể đi từ một dấu hiệu bất thường trên biểu đồ đến trace liên quan, rồi đọc log của đúng bước đã phát sinh lỗi.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ta áp dụng cách tiếp cận này cho ứng dụng Java/Spring Boot: thiết kế span có ý nghĩa, truyền context xuyên dịch vụ, chọn sampling phù hợp và chuyển telemetry qua OpenTelemetry Collector. Mục tiêu là biến một hành động nghiệp vụ thành dữ liệu đủ rõ để điều tra mà không làm lộ thông tin nhạy cảm hoặc tạo ra lượng dữ liệu khó kiểm soát.

## 1. Bắt đầu từ câu hỏi cần trả lời

Trước khi thêm instrumentation, hãy xác định nhóm câu hỏi mà hệ thống cần trả lời:

| Câu hỏi khi vận hành | Tín hiệu chính | Thông tin cần quan sát |
|---|---|---|
| Có bao nhiêu đơn hàng được tiếp nhận? | Metric | Số lượng theo khoảng thời gian, kênh hoặc kết quả |
| Tỷ lệ yêu cầu lỗi có tăng không? | Metric | Số lỗi và tổng số yêu cầu; tỷ lệ lỗi theo dịch vụ |
| Vì sao một yêu cầu cụ thể bị chậm? | Trace | Các span con, thời lượng và quan hệ giữa các lời gọi |
| Bước xử lý đã gặp lỗi gì? | Log và span event | Loại lỗi, thông điệp đã làm sạch và trace context |
| Sự cố chỉ xảy ra ở một phiên bản hay môi trường? | Resource attributes và metric | `service.version`, môi trường triển khai và tên dịch vụ |

Ba tín hiệu bổ sung cho nhau. Metric thường là nơi phát hiện bất thường vì có thể tổng hợp trên lượng yêu cầu lớn. Trace cho biết thời gian bị tiêu tốn ở đâu trong một lần thực thi. Log cung cấp chi tiết về sự kiện trong ngữ cảnh đó. Không nên cố biến một tín hiệu thành nguồn dữ liệu duy nhất cho mọi câu hỏi.

## 2. Mô hình hóa hành động nghiệp vụ bằng trace và span

Một **trace** đại diện cho một luồng công việc có liên quan, thường bắt đầu từ một yêu cầu bên ngoài. Trace gồm nhiều **span**. Mỗi span mô tả một đơn vị công việc có thời điểm bắt đầu, thời điểm kết thúc, tên, loại, thuộc tính và có thể có sự kiện hoặc trạng thái lỗi. Quan hệ cha-con thể hiện thứ tự và cấu trúc của các bước.

Ví dụ, yêu cầu `POST /orders` có thể tạo ra luồng sau:

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[Internal span: order.create]
    B --> C[Client span: inventory.reserve]
    C --> D[HTTP server span: inventory API]
    B --> E[Client span: payment.authorize]
    E --> F[HTTP server span: payment API]
    B --> G[Database client span: INSERT order]
```

Các span thuộc cùng trace nên có chung `trace_id`; mỗi span có `span_id` riêng. Span con lưu quan hệ với span cha. Nhờ vậy, giao diện tracing có thể hiển thị toàn bộ hành trình và thời gian của từng bước.

Khi thiết kế span, hãy chọn ranh giới phản ánh một công việc có ý nghĩa với người vận hành:

- Span HTTP ở biên dịch vụ cho biết yêu cầu nào được nhận và kết thúc ra sao.
- Span client cho lời gọi HTTP, RPC hoặc cơ sở dữ liệu cho biết thời gian chờ một phụ thuộc bên ngoài.
- Span nghiệp vụ như `order.create` hoặc `payment.authorize` giúp đặt các thao tác kỹ thuật vào đúng ngữ cảnh.
- Event ghi một mốc quan trọng bên trong span, chẳng hạn `inventory.reservation_confirmed`, mà không cần tạo thêm span cho mọi dòng lệnh.

Tên span cần ổn định và có số lượng giá trị hữu hạn. Dùng `GET /orders/{orderId}` thay vì đưa mã đơn hàng thực tế vào tên span. Giá trị động thuộc về attribute khi có ích và được phép thu thập; chúng không nên làm tên span tăng vô hạn.

### Thêm span nghiệp vụ trong Java

Instrumentation tự động của OpenTelemetry Java Agent có thể tạo span cho nhiều thành phần phổ biến như máy chủ HTTP, HTTP client và JDBC. Span thủ công bổ sung ngữ nghĩa mà thư viện không thể tự suy ra, ví dụ ranh giới của hành động `order.create`.

Đoạn mã sau minh họa một span nghiệp vụ kết hợp metric. Ví dụ giả định ứng dụng đã có một đối tượng `OpenTelemetry` được cấu hình và cung cấp cho Spring; cấu hình đó có thể đến từ Java Agent, Spring Boot integration hoặc SDK được khởi tạo ở cấp ứng dụng.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("app.order.channel");

    private final Tracer tracer;
    private final LongCounter createdOrders;
    private final LongCounter failedOrders;
    private final DoubleHistogram processingDuration;
    private final OrderRepository repository;

    public OrderService(OpenTelemetry openTelemetry, OrderRepository repository) {
        this.tracer = openTelemetry.getTracer("com.example.orders", "1.0.0");

        Meter meter = openTelemetry.getMeter("com.example.orders", "1.0.0");
        this.createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Số đơn hàng được tạo thành công")
                .setUnit("{order}")
                .build();
        this.failedOrders = meter.counterBuilder("app.orders.failed")
                .setDescription("Số lần tạo đơn hàng thất bại")
                .setUnit("{order}")
                .build();
        this.processingDuration = meter.histogramBuilder("app.order.processing.duration")
                .setDescription("Thời gian xử lý thao tác tạo đơn hàng")
                .setUnit("s")
                .build();

        this.repository = repository;
    }

    public Order createOrder(CreateOrderCommand command) {
        String channel = command.channel();
        Attributes attributes = Attributes.of(CHANNEL, channel);
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        long startedAt = System.nanoTime();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute(CHANNEL, channel);

            Order order = repository.save(Order.from(command));
            span.addEvent("order.persisted");
            createdOrders.add(1, attributes);
            return order;
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            failedOrders.add(1, attributes);
            throw exception;
        } finally {
            double elapsedSeconds = (System.nanoTime() - startedAt) / 1_000_000_000.0;
            processingDuration.record(elapsedSeconds, attributes);
            span.end();
        }
    }
}
```

Trong ứng dụng thực tế, `OrderRepository` có thể được instrumentation JDBC tạo span con tự động. Khi lời gọi repository chạy trong scope của span `order.create`, context hiện tại cho phép span JDBC trở thành hậu duệ của span nghiệp vụ. Nếu repository dùng một executor hoặc callback bất đồng bộ, cần bảo đảm context được truyền qua ranh giới thực thi đó.

`System.nanoTime()` phù hợp để đo khoảng thời gian trong tiến trình vì nó là đồng hồ đơn điệu. Trong ứng dụng lớn, có thể dùng một helper đo thời lượng chung hoặc instrumentation tự động nếu nó đã bao phủ đúng thao tác. Tránh tạo hai lớp span trùng nhau cho cùng một lời gọi chỉ vì cả agent và mã thủ công cùng instrument một thư viện.

## 3. Đặt thuộc tính đúng nơi và giữ dữ liệu an toàn

OpenTelemetry phân biệt **resource attributes** với **span attributes**:

- Resource mô tả thực thể phát ra telemetry, chẳng hạn `service.name`, `service.version`, `deployment.environment.name` và `service.instance.id`. Các thuộc tính này thường được gắn nhất quán cho những tín hiệu do cùng một tiến trình phát ra.
- Span attributes mô tả một lần thực thi, chẳng hạn `http.request.method`, `server.address`, `db.system` hoặc thuộc tính nghiệp vụ như `app.order.channel`.
- Event attributes bổ sung chi tiết cho một mốc cụ thể bên trong span.

Với thuộc tính kỹ thuật, ưu tiên semantic conventions của OpenTelemetry. Các tên chuẩn giúp backend, dashboard và công cụ phân tích hiểu cùng một ý nghĩa giữa nhiều ngôn ngữ và dịch vụ. Với ngữ nghĩa riêng của ứng dụng, dùng namespace rõ ràng như `app.order.*` để tránh nhầm với thuộc tính chuẩn.

Hãy kiểm tra dữ liệu trước khi đưa vào telemetry:

1. Không ghi mật khẩu, access token, session cookie, khóa bí mật hoặc nội dung thanh toán.
2. Không đưa dữ liệu cá nhân hoặc nội dung tự do của người dùng vào span, log hay baggage nếu chưa có cơ sở và biện pháp bảo vệ phù hợp.
3. Tránh dùng mã đơn hàng, email, user ID hoặc giá trị tùy ý làm nhãn metric. Các giá trị này làm tăng cardinality và có thể khiến hệ thống lưu trữ tốn kém.
4. Chỉ giữ những thuộc tính giúp trả lời câu hỏi vận hành. Với metric, ưu tiên tập giá trị nhỏ như `channel=web|mobile` hoặc `result=success|failure`.
5. Nếu cần tra cứu một đối tượng nghiệp vụ cụ thể, cân nhắc dùng mã tham chiếu đã được kiểm soát trong log có quyền truy cập phù hợp thay vì gắn nó vào mọi metric.

Một quy tắc thực hành hữu ích là: **tên span ổn định, thuộc tính metric có cardinality thấp, log có chi tiết được kiểm soát**. Cả ba vẫn cần chính sách lọc và lưu trữ phù hợp với dữ liệu của tổ chức.

## 4. Dùng metric để nhìn xu hướng của cùng hành động

Metric là phép đo được tổng hợp theo thời gian. Với một hành động nghiệp vụ, thường cần ít nhất ba góc nhìn:

- **Throughput**: số thao tác được tiếp nhận hoặc hoàn tất trong một khoảng thời gian.
- **Errors**: số thao tác thất bại và tỷ lệ thất bại.
- **Duration**: phân bố thời gian xử lý, thường quan sát p50, p95 và p99 thay vì chỉ nhìn giá trị trung bình.

Trong ví dụ trên, `app.orders.created` và `app.orders.failed` là counter; `app.order.processing.duration` là histogram. Counter tăng theo số sự kiện. Histogram ghi nhận phân bố các giá trị đo được để backend tính các phân vị hoặc bucket phù hợp.

Metric nên trả lời câu hỏi tổng hợp. Ví dụ `app.orders.failed` có thể phân nhóm theo `app.order.channel` và một tập kết quả hữu hạn. Không nên thêm `order.id` làm attribute cho metric vì mỗi đơn hàng tạo một chuỗi thời gian riêng. Cùng một mã định danh có thể hữu ích trong log, nhưng thường không phù hợp làm chiều phân tích metric.

Đối với HTTP server, có thể dùng metric theo semantic conventions hoặc metric do instrumentation tự động phát ra để theo dõi request count, duration và response status. Tránh tạo thêm metric nghiệp vụ trùng nghĩa với metric HTTP nếu chúng không trả lời một câu hỏi khác. Metric nghiệp vụ vẫn cần thiết khi một request HTTP chứa nhiều hành động hoặc khi hành động có thể chạy qua hàng đợi mà không gắn với một request đang mở.

Khi backend hỗ trợ **exemplars**, một điểm dữ liệu metric có thể liên kết tới trace mẫu. Đây là cầu nối hữu ích: phát hiện p95 tăng trên biểu đồ, mở exemplar, rồi kiểm tra trace để xem span nào đang chiếm phần lớn thời gian.

## 5. Liên kết log với trace context

Log ghi lại sự kiện có ý nghĩa ở mức chi tiết hơn metric. Để tìm log của một lần thực thi, bản ghi nên có `trace_id` và `span_id` tương ứng. `trace_id` giúp tìm toàn bộ trace; `span_id` giúp xác định bước phát ra log.

Trong lúc một span đang hoạt động, có thể lấy context hiện tại và thêm hai định danh vào log. Ví dụ sau minh họa cách dùng MDC của SLF4J 2.x; ứng dụng cần cấu hình pattern hoặc JSON encoder để các trường MDC được xuất ra log:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.Logger;
import org.slf4j.MDC;

SpanContext context = Span.current().getSpanContext();
String traceId = context.isValid() ? context.getTraceId() : "none";
String spanId = context.isValid() ? context.getSpanId() : "none";

try (MDC.MDCCloseable trace = MDC.putCloseable("trace_id", traceId);
     MDC.MDCCloseable span = MDC.putCloseable("span_id", spanId)) {
    logger.info("Order accepted; channel={}", channel);
}
```

Nếu Java Agent hoặc logging appender đã tự động đưa trace context vào MDC/log record, hãy dùng một cơ chế nhất quán và xác minh các trường thực sự xuất hiện trong log. Không cần chèn định danh thủ công ở mọi câu lệnh nếu integration đã làm việc đó. Đồng thời, bảo đảm MDC được khôi phục sau khi xử lý để context của request này không rò sang request khác trong thread pool.

Log nên có thời điểm, mức độ, tên logger, thông điệp và các trường có cấu trúc cần thiết. Hạn chế ghi stack trace hoặc thông điệp lỗi chứa dữ liệu đầu vào nhạy cảm. Với lỗi, span có thể ghi exception và trạng thái `ERROR`; log có thể lưu chi tiết đã được làm sạch để người trực vận hành hiểu nguyên nhân.

## 6. Truyền context qua ranh giới dịch vụ

Trace chỉ hữu ích xuyên dịch vụ khi các thành phần tiếp tục cùng một context. OpenTelemetry dùng propagator để inject context vào metadata của giao thức khi gửi đi và extract context khi nhận vào. Với HTTP, định dạng phổ biến là W3C Trace Context:

- `traceparent` mang trace ID, parent span ID và trace flags.
- `tracestate` mang thông tin trạng thái bổ sung theo quy ước của các hệ thống tracing.

Khi một dịch vụ Spring Boot gọi dịch vụ khác bằng HTTP client đã được hỗ trợ instrumentation, Java Agent thường có thể tạo client span và truyền context tự động. Dịch vụ nhận yêu cầu đọc header, tạo server span con trong cùng trace rồi tiếp tục truyền context cho lời gọi tiếp theo.

Với hàng đợi hoặc message broker, context cần được truyền trong message headers. Producer inject context vào message; consumer extract context trước khi xử lý. Cách tạo quan hệ có thể phụ thuộc vào mô hình xử lý: một message xử lý độc lập thường có thể dùng quan hệ parent-child; một message gom nhiều nguồn hoặc xử lý theo batch có thể phù hợp với span links hơn. Với tác vụ bất đồng bộ, không nên giả định context của thread gửi sẽ tự động xuất hiện trong thread xử lý.

**Baggage** là metadata tùy chọn được truyền cùng context qua các dịch vụ. Chỉ đưa vào baggage các giá trị nhỏ, không nhạy cảm và thực sự cần ở downstream. Baggage có thể được chuyển tiếp qua nhiều dịch vụ, vì vậy không dùng nó để mang token, dữ liệu cá nhân hoặc payload lớn. Baggage cũng không thay thế span attributes: attribute mô tả span đang quan sát, còn baggage là dữ liệu ngữ cảnh được truyền đi.

Nếu trace bị đứt tại một dịch vụ, hãy kiểm tra lần lượt: instrumentation của server và client, header propagation, cấu hình propagator, gateway có xóa header hay không, và việc chuyển context qua executor/message consumer. Đừng tự tạo trace ID mới ở mỗi dịch vụ khi mục tiêu là quan sát cùng một hành trình.

## 7. Chọn sampling theo mục tiêu quan sát

Sampling quyết định trace nào được giữ lại. Thu thập mọi trace có thể tạo chi phí lớn về mạng, lưu trữ và xử lý, đặc biệt khi lưu lượng tăng. Ngược lại, sampling quá thấp có thể khiến một lỗi hiếm khó tìm.

Hai cách tiếp cận thường gặp:

- **Head sampling** quyết định ở đầu trace, thường dựa trên tỷ lệ hoặc quy tắc đơn giản. Cách này giảm lượng dữ liệu sớm và dễ mở rộng, nhưng quyết định được đưa ra trước khi biết trace kết thúc thành công hay thất bại.
- **Tail sampling** quyết định sau khi Collector đã nhận đủ các span của trace hoặc sau một khoảng chờ. Nó có thể ưu tiên trace lỗi, trace chậm hoặc trace có thuộc tính nhất định, nhưng cần bộ nhớ, thời gian giữ trace và khả năng định tuyến các span cùng trace về đúng Collector xử lý.

Một cấu hình khởi đầu có thể dùng parent-based sampling kết hợp tỷ lệ cho root span. Khi đã hiểu lưu lượng và yêu cầu điều tra, có thể đánh giá tail sampling để giữ trace lỗi hoặc trace vượt ngưỡng thời gian. Sampling áp dụng cho trace; metric vẫn cần được thu thập để phản ánh tổng quan lưu lượng và lỗi. Vì vậy, đừng dùng số trace được giữ lại làm mẫu số thay cho tổng số request.

Hãy kiểm tra tác động của sampling bằng cách so sánh lưu lượng trước và sau, kiểm tra trace của các lỗi đã biết và xác nhận các dịch vụ downstream tuân theo quyết định sampling của parent. Trong môi trường thử nghiệm, có thể dùng tỷ lệ cao hơn để kiểm chứng instrumentation; môi trường sản xuất cần cân bằng giữa khả năng điều tra và chi phí.

## 8. Xuất telemetry qua OpenTelemetry Collector

Ứng dụng thường gửi telemetry bằng OTLP tới OpenTelemetry Collector. Collector tiếp nhận dữ liệu, xử lý theo pipeline rồi xuất tới một hoặc nhiều backend. Cách này tách cấu hình backend khỏi từng dịch vụ và tạo một điểm chung để áp dụng batching, giới hạn bộ nhớ, lọc hoặc sampling.

Với ứng dụng Java dùng OTLP/gRPC, các biến môi trường minh họa có thể là:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
```

Đây là cấu hình minh họa cho traces và metrics. Chỉ bật `OTEL_LOGS_EXPORTER=otlp` khi ứng dụng đã cấu hình đường xuất log records tương ứng; việc bật biến môi trường không tự động bảo đảm mọi sự kiện SLF4J đều được chuyển thành OpenTelemetry log record. Nếu dùng OTLP/HTTP, endpoint và cổng cần khớp với receiver HTTP của Collector.

Collector có thể được cấu hình với một receiver OTLP, các processor dùng chung và pipeline riêng cho từng tín hiệu:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

Pipeline `logs` chỉ nhận được log records nếu ứng dụng hoặc logging integration thực sự gửi tín hiệu logs qua OTLP. `debug` exporter phù hợp để kiểm tra dữ liệu trong môi trường phát triển. Khi triển khai thực tế, thay bằng exporter phù hợp với backend, đồng thời cấu hình xác thực, TLS, giới hạn truy cập mạng và chính sách lưu trữ. Không nên mở receiver trên mạng công cộng mà không có lớp bảo vệ.

Các processor trong ví dụ có vai trò khác nhau: `memory_limiter` giúp Collector kiểm soát áp lực bộ nhớ; `batch` gom dữ liệu trước khi xuất để giảm overhead. Nếu dùng tail sampling, thêm processor tương ứng vào pipeline traces và cấu hình chiến lược, giới hạn bộ nhớ, thời gian chờ cùng cách định tuyến trace. Cần kiểm tra cấu hình theo phiên bản distribution của Collector đang triển khai vì component có thể khác nhau giữa các bản phân phối.

Collector cũng là một dịch vụ cần được quan sát. Theo dõi trạng thái receiver/exporter, lỗi gửi dữ liệu, số lượng telemetry bị từ chối hoặc bị loại bỏ, hàng đợi và mức sử dụng bộ nhớ. Nếu Collector quá tải, chính hệ thống quan sát có thể mất dữ liệu đúng lúc cần điều tra.

## 9. Điều tra một sự cố từ metric đến trace và log

Giả sử dashboard cho thấy p95 của thao tác tạo đơn hàng tăng đột ngột và tỷ lệ lỗi cũng tăng. Một quy trình điều tra có thể đi theo các bước sau:

1. **Xác định phạm vi trên metric.** Kiểm tra thời điểm bắt đầu, phiên bản dịch vụ, môi trường và kênh bị ảnh hưởng. So sánh throughput, tỷ lệ lỗi và histogram thời lượng để biết đây là tăng tải hay chậm bất thường.
2. **Mở trace đại diện.** Dùng exemplar nếu có, hoặc lọc trace theo dịch vụ, thời gian và trạng thái. Chọn trace có thời lượng cao hoặc span lỗi.
3. **Tìm span chiếm thời gian.** So sánh thời lượng `order.create` với các span con. Nếu `inventory.reserve` chiếm phần lớn thời gian, tập trung vào dịch vụ kho và lời gọi giữa hai dịch vụ.
4. **Đọc log theo trace ID.** Tìm các log có cùng `trace_id`, rồi dùng `span_id` để thu hẹp vào bước cụ thể. Kiểm tra thông tin lỗi đã được làm sạch, thời điểm và phiên bản triển khai.
5. **Đối chiếu và xác nhận giả thuyết.** Kiểm tra metric của dịch vụ phụ thuộc, trace liên quan và thay đổi triển khai. Một span chậm cho thấy nơi thời gian bị tiêu tốn; cần thêm bằng chứng từ log, metric hoặc hệ thống phụ thuộc để xác định nguyên nhân gốc.
6. **Xác nhận sau khắc phục.** Quan sát lại throughput, lỗi, phân vị độ trễ và trace mẫu. Đảm bảo dữ liệu tiếp tục được truyền qua Collector và không có tín hiệu bị rơi.

Ví dụ, nếu span `inventory.reserve` chiếm 1,8 giây trong khi các bước khác chỉ chiếm vài chục mili giây, có thể kho đang chậm hoặc kết nối đến kho gặp vấn đề. Trace xác định lời gọi cần điều tra; metric của dịch vụ kho cho biết vấn đề có lan rộng hay không; log theo trace ID cung cấp mã lỗi hoặc thông tin timeout đã được kiểm soát. Ba nguồn dữ liệu cùng chỉ về một hướng sẽ giúp quyết định xử lý đáng tin cậy hơn.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đặt span name chứa ID hoặc giá trị động | Khó nhóm trace và làm tăng số tên span | Dùng tên ổn định theo thao tác hoặc route template |
| Gắn user ID hoặc order ID vào metric | Cardinality tăng nhanh, tốn tài nguyên backend | Chỉ dùng chiều phân tích có tập giá trị nhỏ |
| Tạo span cho mọi hàm nhỏ | Trace nhiễu, khó thấy ranh giới nghiệp vụ | Instrument các bước có ý nghĩa vận hành |
| Không truyền context qua async hoặc message | Trace bị đứt thành nhiều phần | Dùng propagation và khôi phục context tại nơi xử lý |
| Chỉ có trace, không có metric | Khó biết bất thường có phổ biến hay không | Thu thập metric tổng hợp cho lưu lượng, lỗi và thời lượng |
| Chỉ có log không gắn trace context | Khó nối log với đúng lần thực thi | Xuất `trace_id` và `span_id` nhất quán |
| Gửi mọi trace với sampling 100% ở tải lớn | Tăng chi phí mạng, lưu trữ và xử lý | Chọn head hoặc tail sampling theo yêu cầu |
| Bật logs exporter nhưng không có log bridge/appender | Không có log record được xuất như mong đợi | Kiểm tra logging integration và dữ liệu tại Collector |
| Không theo dõi Collector | Có thể mất telemetry mà không nhận ra | Theo dõi queue, lỗi exporter, memory và dropped data |

## 11. Kiểm tra trước khi đưa vào vận hành

Với một hành động nghiệp vụ quan trọng, hãy xác nhận các điểm sau:

- Có trace bao phủ điểm vào dịch vụ và các lời gọi phụ thuộc chính.
- Span nghiệp vụ có tên ổn định, quan hệ cha-con hợp lý và trạng thái lỗi được ghi nhận.
- Context được truyền qua HTTP, message broker và các ranh giới bất đồng bộ có liên quan.
- Resource attributes nhận diện đúng dịch vụ, phiên bản và môi trường.
- Metric thể hiện được throughput, lỗi và phân bố thời lượng với cardinality được kiểm soát.
- Log có thể tìm theo trace ID và span ID; dữ liệu nhạy cảm đã được loại bỏ hoặc bảo vệ.
- Sampling phù hợp với tải và yêu cầu điều tra; các trace downstream tuân theo context của parent.
- Collector nhận đủ các tín hiệu đã bật, xuất thành công tới backend và được giám sát chính nó.

Khi những điều kiện này được đáp ứng, một hành động nghiệp vụ không còn là một dòng log rời rạc. Nó trở thành một trace có thể lần theo, những metric có thể đo xu hướng và các log có thể tìm đúng ngữ cảnh. Đó là nền tảng để chẩn đoán vấn đề xuyên dịch vụ trong ứng dụng Java/Spring Boot bằng OpenTelemetry.
