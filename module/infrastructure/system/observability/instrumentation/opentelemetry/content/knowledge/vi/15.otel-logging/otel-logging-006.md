# LoggerProvider và SdkLoggerProvider trong luồng tích hợp

Trong OpenTelemetry Logs, `LoggerProvider` là điểm truy cập API để mã ứng dụng tạo logger theo instrumentation scope, còn `SdkLoggerProvider` là implementation của SDK quản lý cách log record được xử lý và xuất đi. Hai lớp có vai trò khác nhau nhưng nối tiếp nhau trong cùng một pipeline: ứng dụng lấy Logger từ provider, tạo LogRecord, SDK chuyển record qua processor và exporter đến OpenTelemetry Collector.

Trong ứng dụng Java/Spring Boot, cần phân biệt việc phát log trực tiếp qua OpenTelemetry Logs API với việc chuyển log từ SLF4J, Logback hoặc Log4j qua bridge/appender. Chỉ khởi tạo `SdkLoggerProvider` không tự động biến mọi lệnh `logger.info()` của framework thành OpenTelemetry LogRecord. Muốn log framework đi vào pipeline, phải có integration tương thích hoặc cấu hình appender/bridge phù hợp.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Nhật ký OpenTelemetry. Nội dung giải thích vai trò của `LoggerProvider` và `SdkLoggerProvider`, cấu hình Resource, LogRecordProcessor, OTLP exporter, liên kết log với trace context và quản lý vòng đời trong Spring Boot.

## 1. Vị trí của LoggerProvider trong pipeline

OpenTelemetry Logs tách API mà ứng dụng sử dụng khỏi thành phần SDK thực hiện xử lý. `LoggerProvider` cung cấp Logger theo tên instrumentation scope. Logger tạo LogRecordBuilder để ứng dụng mô tả một sự kiện log. Khi record được phát, `SdkLoggerProvider` đưa record vào các processor đã đăng ký.

~~~mermaid
flowchart TD
    A["Java / Spring Boot code"] --> B["LoggerProvider"]
    B --> C["Logger"]
    C --> D["LogRecordBuilder"]
    D --> E["SdkLoggerProvider"]
    E --> F["LogRecordProcessor"]
    F --> G["OTLP LogRecordExporter"]
    G --> H["OpenTelemetry Collector"]
    H --> I["Log backend"]
~~~

Các thành phần chính:

| Thành phần | Vai trò |
|---|---|
| `LoggerProvider` | API factory cung cấp Logger theo instrumentation scope |
| `Logger` | Tạo log record cho một thành phần instrumentation |
| `LogRecordBuilder` | Thiết lập body, severity, attributes và Context cho record |
| `SdkLoggerProvider` | Implementation SDK, giữ Resource và danh sách processor |
| `LogRecordProcessor` | Xử lý record khi record được phát hoặc khi batch được flush |
| `LogRecordExporter` | Chuyển record sang định dạng/export protocol, ví dụ OTLP |
| OpenTelemetry Collector | Nhận, xử lý, định tuyến và xuất log đến backend |

`LoggerProvider` không phải appender của Logback và cũng không phải logger của SLF4J. Nó là API của OpenTelemetry Logs. Integration với logging framework là một lớp kết nối khác.

## 2. LoggerProvider: API mà ứng dụng sử dụng

`LoggerProvider` là abstraction để lấy một Logger. Mã nghiệp vụ thường chỉ cần biết API này, không cần phụ thuộc trực tiếp vào implementation `SdkLoggerProvider`.

Ví dụ lấy Logger từ OpenTelemetry instance:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.LoggerProvider;

public class OrderAudit {
    private final Logger logger;

    public OrderAudit(OpenTelemetry openTelemetry) {
        LoggerProvider loggerProvider = openTelemetry.getLogsBridge();
        this.logger = loggerProvider.get("com.example.orders");
    }
}
~~~

Chuỗi `com.example.orders` là tên instrumentation scope. Nó mô tả thư viện hoặc thành phần tạo telemetry, giúp backend phân biệt log đến từ các phần khác nhau của ứng dụng. Nên dùng tên ổn định theo package hoặc component, không đưa request ID, user ID hay giá trị động vào tên scope.

### 2.1 Logger và instrumentation scope

Một Logger được lấy từ provider gắn với instrumentation scope. Scope có thể chứa tên, phiên bản và metadata của instrumentation tùy API/SDK. Nó khác với Resource:

- Resource mô tả service/process phát telemetry, ví dụ `service.name=orders-api`.
- Instrumentation scope mô tả thành phần tạo log record, ví dụ `com.example.orders`.
- Log attributes mô tả sự kiện cụ thể, ví dụ `order.status=accepted`.

Không đưa tên pod hoặc request vào instrumentation scope. Những thông tin thay đổi theo deployment hoặc request thuộc Resource hoặc log attributes tùy ngữ nghĩa.

### 2.2 Tái sử dụng Logger

Có thể lấy Logger một lần khi khởi tạo service và tái sử dụng cho nhiều lần phát log. Không cần tạo LoggerProvider hoặc SdkLoggerProvider mới cho từng request.

~~~java
public class PaymentService {
    private final Logger logger;

    public PaymentService(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
            .get("com.example.payment");
    }

    public void authorize(String paymentMethod) {
        // Phần phát LogRecord được trình bày ở phần sau.
    }
}
~~~

Giữ tên scope ổn định giúp nhóm log theo component và tránh tạo nhiều scope không cần thiết.

## 3. SdkLoggerProvider: implementation của SDK

`SdkLoggerProvider` triển khai API LoggerProvider và chịu trách nhiệm quản lý pipeline log trong SDK. Nó thường được cấu hình một lần cho toàn ứng dụng, trước khi ứng dụng bắt đầu phát log.

Các cấu hình quan trọng:

- Resource mô tả service/process phát log.
- LogRecordProcessor xác định cách record được xử lý.
- Exporter được processor sử dụng để gửi record ra ngoài.
- Shutdown/close đảm bảo processor flush dữ liệu còn chờ và giải phóng tài nguyên theo khả năng implementation.

Ví dụ khởi tạo provider với Resource và batch processor:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);

OtlpGrpcLogRecordExporter exporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchLogRecordProcessor processor =
    BatchLogRecordProcessor.builder(exporter)
        .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .setResource(serviceResource)
        .addLogRecordProcessor(processor)
        .build();
~~~

Ví dụ sử dụng OTLP gRPC. Endpoint phải trỏ đến địa chỉ và cổng OTLP gRPC mà Collector đang mở trong môi trường triển khai. Nếu dùng OTLP/HTTP, chọn exporter và endpoint tương ứng.

### 3.1 Resource gắn vào log records

Resource được cấu hình trên provider sẽ mô tả nguồn phát cho log records. Các thuộc tính thường dùng gồm:

| Resource attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `service.name` | `orders-api` | Tên logic của service |
| `service.version` | `1.4.0` | Phiên bản ứng dụng |
| `deployment.environment.name` | `production` | Môi trường triển khai |
| `service.namespace` | `commerce` | Nhóm/miền dịch vụ |
| `service.instance.id` | Pod UID hoặc UUID | Phân biệt instance |

Cùng một service nên dùng service identity nhất quán giữa traces, metrics và logs. Nếu mỗi provider dùng Resource khác nhau, backend có thể hiển thị ba tín hiệu như thể chúng đến từ các service khác nhau.

### 3.2 Gắn provider vào OpenTelemetrySdk

Ứng dụng thường sử dụng một OpenTelemetry SDK instance chung cho traces, metrics và logs. LoggerProvider được cài vào SDK qua builder:

~~~java
OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .build();
~~~

Trong ví dụ, `tracerProvider` và `meterProvider` đại diện cho các provider được cấu hình ở phần tracing và metrics. Việc cài `loggerProvider` làm cho Logs API có thể truy cập cùng OpenTelemetry instance mà ứng dụng đang dùng.

Nếu ứng dụng sử dụng global instance, chỉ đăng ký một lần trong quá trình khởi động. Trong Spring Boot, ưu tiên dependency injection để quản lý lifecycle và tránh nhiều thành phần tranh nhau đăng ký global SDK.

## 4. Tạo LogRecord bằng Logs API

Sau khi có Logger, ứng dụng tạo LogRecordBuilder, thiết lập các trường và gọi `emit()`.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

Logger logger = openTelemetry.getLogsBridge()
    .get("com.example.orders");

logger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setSeverityText("INFO")
    .setBody("Order accepted")
    .setContext(Context.current())
    .setAttribute(
        AttributeKey.stringKey("order.status"),
        "accepted"
    )
    .setAttribute(
        AttributeKey.stringKey("order.channel"),
        "web"
    )
    .emit();
~~~

Các trường quan trọng:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm sự kiện xảy ra |
| Observed timestamp | Thời điểm hệ thống quan sát/nhận record |
| Severity | Mức độ nghiêm trọng theo thang severity của OpenTelemetry |
| Severity text | Nhãn mức log gốc như INFO, WARN, ERROR |
| Body | Nội dung chính của log |
| Attributes | Các thuộc tính có cấu trúc của sự kiện |
| Resource | Service/process phát log |
| Instrumentation scope | Component tạo record |
| Trace context | Trace ID, Span ID và trace flags khi có Context hợp lệ |

Không nên ghép toàn bộ metadata vào một chuỗi body. Hãy dùng attributes có kiểu dữ liệu để backend có thể lọc và truy vấn. Chỉ đưa thông tin cần thiết vào record; tránh token, mật khẩu, dữ liệu cá nhân hoặc payload nhạy cảm.

### 4.1 Severity và body

Severity giúp backend phân loại log theo mức độ. Dùng severity phù hợp với ý nghĩa sự kiện:

- TRACE/DEBUG: thông tin chẩn đoán chi tiết, thường cần kiểm soát ở môi trường production.
- INFO: sự kiện vận hành bình thường có giá trị.
- WARN: tình huống bất thường nhưng hệ thống vẫn có thể tiếp tục.
- ERROR: thao tác thất bại hoặc cần xử lý.
- FATAL: lỗi nghiêm trọng khiến thành phần không thể tiếp tục, nếu quy ước ứng dụng có mức này.

Không nâng mọi lỗi nghiệp vụ dự kiến thành ERROR. Ví dụ người dùng nhập dữ liệu không hợp lệ có thể là kết quả nghiệp vụ bình thường tùy hệ thống. Severity nên phản ánh tác động vận hành.

### 4.2 Attributes có cấu trúc

Ví dụ ghi mã kết quả và loại thao tác:

~~~java
logger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setBody("Payment authorization completed")
    .setContext(Context.current())
    .setAttribute(
        AttributeKey.stringKey("payment.operation"),
        "authorize"
    )
    .setAttribute(
        AttributeKey.stringKey("payment.result"),
        "approved"
    )
    .emit();
~~~

Dùng key ổn định và giá trị có ngữ nghĩa. Không tạo key động theo order ID hoặc request ID. Các giá trị có độ biến thiên cao có thể làm backend khó lập chỉ mục và tăng chi phí lưu trữ.

## 5. Liên kết log record với trace context

Một ưu điểm quan trọng của OpenTelemetry Logs là khả năng liên kết log record với trace hiện tại. Khi record được tạo với Context có span hợp lệ, SDK có thể đưa Trace ID, Span ID và trace flags vào log record.

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP Server
    participant S as OrderService
    participant L as LoggerProvider
    participant SDK as SdkLoggerProvider
    participant C as Collector
    HTTP->>S: Request với server span active
    S->>L: Tạo LogRecordBuilder
    L->>L: Gắn Context.current()
    L->>SDK: emit()
    SDK->>C: OTLP LogRecord
    Note over SDK,C: Log có Trace ID và Span ID
~~~

Ví dụ trong service:

~~~java
Span span = tracer.spanBuilder("orders.create").startSpan();

try (Scope scope = span.makeCurrent()) {
    try {
        logger.logRecordBuilder()
            .setSeverity(Severity.INFO)
            .setBody("Creating order")
            .setContext(Context.current())
            .setAttribute(
                AttributeKey.stringKey("order.operation"),
                "create"
            )
            .emit();

        orderRepository.save(order);
    } catch (RuntimeException error) {
        logger.logRecordBuilder()
            .setSeverity(Severity.ERROR)
            .setBody("Order creation failed")
            .setContext(Context.current())
            .setAttribute(
                AttributeKey.stringKey("error.type"),
                error.getClass().getSimpleName()
            )
            .emit();

        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    }
} finally {
    span.end();
}
~~~

Trong ứng dụng có HTTP server instrumentation, thường đã có server span active. Khi đó dùng Context hiện tại sẽ liên kết log với span đó; không cần tạo span thủ công chỉ để log có Trace ID.

Nếu không có span hợp lệ, log vẫn có thể được phát bình thường nhưng không có trace correlation. Không tự tạo Trace ID hoặc Span ID để lấp chỗ trống.

### 5.1 Trace correlation khác với MDC

MDC của SLF4J/Logback là cơ chế lưu các giá trị chẩn đoán trong execution context của logging framework. OpenTelemetry LogRecord có trường trace context theo data model riêng.

Một integration có thể đưa Trace ID và Span ID vào MDC để hiển thị trong pattern log dạng text. Việc thêm ID vào MDC không tự động chứng minh log đã được xuất thành OTLP LogRecord. Cần kiểm tra cả hai đường:

- Text log có trường Trace ID/Span ID trong pattern.
- Log backend nhận được record có trace context và có thể điều hướng sang trace tương ứng.

## 6. LogRecordProcessor: xử lý record sau khi emit

`SdkLoggerProvider` dùng LogRecordProcessor để xử lý record. Processor nhận record từ SDK và quyết định cách chuyển tiếp, gom batch hoặc flush đến exporter.

Hai lựa chọn thường gặp:

| Processor | Cách hoạt động | Phù hợp |
|---|---|---|
| SimpleLogRecordProcessor | Chuyển record đến exporter ngay theo đường xử lý đồng bộ của processor | Kiểm thử hoặc chẩn đoán đơn giản |
| BatchLogRecordProcessor | Gom record và xuất theo batch/chu kỳ hoặc khi đạt ngưỡng | Ứng dụng production cần giảm chi phí export từng record |

Batch processor giảm số lần gọi exporter nhưng có thêm độ trễ trước khi record xuất hiện ở backend. Cần cấu hình batch size, queue size, export timeout và schedule delay theo tải thực tế nếu các tham số đó được hỗ trợ trong phiên bản SDK đang dùng.

### 6.1 Luồng xử lý của BatchLogRecordProcessor

~~~mermaid
flowchart TD
    A["LogRecordBuilder.emit()"] --> B["SdkLoggerProvider"]
    B --> C["BatchLogRecordProcessor"]
    C --> D["Queue"]
    D --> E["Batch / flush"]
    E --> F["OTLP exporter"]
    F --> G["Collector"]
~~~

Queue có giới hạn. Khi ứng dụng phát log nhanh hơn tốc độ export, queue có thể đầy và một số record bị drop. Vì vậy, cần theo dõi export errors, queue utilization và dropped records theo khả năng telemetry nội bộ của SDK/Collector.

### 6.2 Simple và Batch trong môi trường khác nhau

Simple processor hữu ích trong unit test hoặc một chương trình nhỏ vì dễ quan sát record ngay. Nhưng export đồng bộ cho từng log record có thể làm tăng latency của luồng nghiệp vụ và tạo nhiều request nhỏ.

Batch processor thường phù hợp production. Khi shutdown, provider cần được đóng để flush batch còn chờ. Không dừng JVM ngay sau khi gửi log cuối cùng nếu chưa cho SDK cơ hội shutdown đúng cách.

## 7. LogRecordExporter và OTLP

Exporter là thành phần chuyển log record từ SDK sang giao thức đích. Với OTLP, ứng dụng có thể gửi log đến OpenTelemetry Collector qua gRPC hoặc HTTP.

Ví dụ gRPC exporter:

~~~java
OtlpGrpcLogRecordExporter exporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchLogRecordProcessor processor =
    BatchLogRecordProcessor.builder(exporter)
        .build();
~~~

Endpoint phải khớp listener của Collector. Cổng gRPC và HTTP thường khác nhau; không dùng cổng HTTP với exporter gRPC hoặc ngược lại. Trong production, cấu hình TLS, authentication và network policy phù hợp.

### 7.1 Tách endpoint theo tín hiệu

OpenTelemetry hỗ trợ cấu hình endpoint chung và endpoint riêng theo signal. Nếu cấu hình bằng environment variables, kiểm tra đúng tên biến và precedence của phiên bản exporter. Với cấu hình trực tiếp bằng builder, dùng endpoint cụ thể cho exporter logs.

Không giả định cấu hình endpoint của traces tự động áp dụng cho logs nếu ứng dụng tạo exporter riêng. Kiểm tra cấu hình của từng signal.

### 7.2 Collector tiếp nhận logs

Một pipeline Collector tối thiểu có receiver OTLP, processor batch và exporter phù hợp:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Ví dụ dùng debug exporter để xác minh trong môi trường phát triển. Production cần exporter đến log backend, bảo vệ endpoint và kiểm soát retention. Collector có thể áp dụng processor lọc, transform, resource detection hoặc định tuyến trước khi export.

## 8. Tích hợp log từ SLF4J, Logback và Log4j

Nhiều ứng dụng Java không gọi OpenTelemetry Logs API trực tiếp. Mã ứng dụng dùng facade như SLF4J, còn backend thực tế có thể là Logback hoặc Log4j2.

Để log framework đi vào OpenTelemetry Logs pipeline, cần integration tương ứng, ví dụ appender hoặc bridge tương thích với backend và phiên bản OpenTelemetry đang dùng.

~~~mermaid
flowchart TD
    A["SLF4J API"] --> B["Logback / Log4j2"]
    B --> C["OpenTelemetry appender / bridge"]
    C --> D["LoggerProvider"]
    D --> E["SdkLoggerProvider"]
    E --> F["Processor + OTLP exporter"]
    F --> G["Collector"]
~~~

Cần phân biệt ba việc:

1. Logging framework tạo log event.
2. Appender/bridge chuyển event thành OpenTelemetry LogRecord.
3. SdkLoggerProvider xử lý và xuất record.

Nếu thiếu bước 2, việc tạo SdkLoggerProvider không tự động thu nhận log từ framework.

### 8.1 Tránh xuất trùng log

Một log event có thể bị gửi hai lần nếu cùng lúc đi qua appender OTLP trực tiếp, OpenTelemetry appender và một pipeline khác. Khi cấu hình, xác định rõ đường xuất duy nhất cho mỗi loại log hoặc lọc/đánh dấu các appender để tránh duplicate.

Nếu Java agent đã cài đặt logging instrumentation hoặc appender, hãy kiểm tra cấu hình agent trước khi thêm integration thủ công. Hai cơ chế cùng bắt một log event có thể tạo record trùng.

### 8.2 Text logs và OTLP logs

Có thể tiếp tục ghi text log ra console hoặc file cho nhu cầu vận hành tại máy, đồng thời gửi OpenTelemetry LogRecord đến Collector. Tuy nhiên, hai đầu ra cần có chính sách nhất quán về severity, timestamp, trace correlation và dữ liệu nhạy cảm.

Không nên giả định mọi dòng trong file log đã có bản sao trong OTLP backend. Cần kiểm tra cấu hình appender và kết quả nhận tại Collector.

## 9. Quản lý SdkLoggerProvider trong Spring Boot

Provider nên được tạo một lần khi ứng dụng khởi động và đóng khi Spring context dừng. Không tạo provider hoặc processor mới cho mỗi request.

Ví dụ cấu hình OpenTelemetrySdk bean có logger provider:

~~~java
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.sdk.resources.Resource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryLogsConfiguration {

    @Bean(destroyMethod = "close")
    OpenTelemetrySdk openTelemetrySdk(Resource serviceResource) {
        OtlpGrpcLogRecordExporter exporter =
            OtlpGrpcLogRecordExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        BatchLogRecordProcessor processor =
            BatchLogRecordProcessor.builder(exporter)
                .build();

        SdkLoggerProvider loggerProvider =
            SdkLoggerProvider.builder()
                .setResource(serviceResource)
                .addLogRecordProcessor(processor)
                .build();

        return OpenTelemetrySdk.builder()
            .setLoggerProvider(loggerProvider)
            .build();
    }

}
~~~

Ví dụ rút gọn tập trung vào logs. Bean `OpenTelemetrySdk` cũng triển khai abstraction `OpenTelemetry`, vì vậy service có thể inject trực tiếp bean này qua kiểu `OpenTelemetry` mà không cần khai báo thêm một bean alias. Trong ứng dụng hoàn chỉnh, cùng OpenTelemetrySdk instance cần được cấu hình thêm TracerProvider, MeterProvider và propagators tương ứng nếu ứng dụng tự quản lý các signal đó. Nếu Java agent đã sở hữu SDK toàn cục, không tạo thêm một SDK độc lập trong Spring context.

Spring gọi `close()` trên OpenTelemetrySdk khi context dừng. SDK sẽ shutdown các provider và processor được gắn vào nó. Không đăng ký cùng một SdkLoggerProvider trong nhiều bean có vòng đời close độc lập.

### 9.1 Inject LoggerProvider vào service

Service có thể nhận OpenTelemetry abstraction rồi lấy Logger theo scope:

~~~java
@Service
public class OrderLogService {
    private final Logger logger;

    public OrderLogService(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
            .get("com.example.orders");
    }

    public void accepted(String channel) {
        logger.logRecordBuilder()
            .setSeverity(Severity.INFO)
            .setBody("Order accepted")
            .setContext(Context.current())
            .setAttribute(
                AttributeKey.stringKey("order.channel"),
                channel
            )
            .emit();
    }
}
~~~

Việc inject abstraction giúp service không phụ thuộc trực tiếp vào SdkLoggerProvider. Khi thay exporter hoặc processor, mã nghiệp vụ không cần thay đổi.

## 10. Dependency và đồng bộ phiên bản

Để dùng Logs API, SDK và OTLP exporter, Maven project thường cần các artifact tương ứng. Quản lý phiên bản bằng OpenTelemetry BOM để API, SDK và exporter cùng một dòng phiên bản.

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

Nếu dùng Java agent hoặc appender cho logging framework, thêm integration tương ứng với backend và phiên bản đã chọn. Artifact, package và cách cấu hình appender có thể thay đổi theo dòng instrumentation; đối chiếu tài liệu của đúng phiên bản thay vì sao chép cấu hình từ phiên bản khác.

Không thêm nhiều phiên bản riêng lẻ cho Logs API, SDK và exporter khi BOM đã quản lý chúng. Xung đột phiên bản có thể gây lỗi liên kết class hoặc thiếu method khi khởi động.

## 11. Kiểm thử và xác minh pipeline logs

Có thể kiểm thử bằng exporter in-memory hoặc exporter kiểm thử trong OpenTelemetry SDK testing artifact. Mục tiêu là xác nhận record được phát với Resource, severity, body, attributes và trace context đúng.

Các tình huống nên kiểm tra:

- Logger được lấy từ đúng instrumentation scope.
- Record có body, severity và attributes mong muốn.
- Resource có service.name và service.version đúng.
- Khi có span active, record mang Trace ID/Span ID tương ứng.
- Khi không có span active, record vẫn được phát nhưng không giả mạo trace context.
- Batch processor flush khi shutdown.
- Exception trong ứng dụng không làm mất cleanup/lifecycle của provider.
- Framework appender không gửi duplicate records.
- Collector nhận logs qua đúng OTLP protocol và endpoint.

### 11.1 Xác minh trace correlation

Một quy trình thực tế:

1. Gửi một request đến endpoint Spring Boot đã được tracing instrumentation quản lý.
2. Trong service, phát một LogRecord với Context.current().
3. Xem log record tại backend và kiểm tra Trace ID/Span ID.
4. Mở trace tương ứng và xác nhận log thuộc đúng span hoặc trace.
5. Thực hiện request không có span context để xác nhận log không mang ID giả.
6. Kiểm tra log framework qua appender riêng nếu ứng dụng có dùng SLF4J/Logback.

Nếu log có trong console nhưng không có ở OTLP backend, hãy kiểm tra bridge/appender, processor, exporter và Collector. Nếu log có trong backend nhưng không liên kết trace, kiểm tra Context được gắn khi emit và span có đang active hay không.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy log từ SLF4J trong OTLP | Chưa cấu hình bridge/appender | Kiểm tra integration của logging backend |
| Log API phát được nhưng Collector không nhận | Exporter endpoint hoặc protocol sai | Kiểm tra gRPC/HTTP port và Collector receiver |
| Log bị gửi hai lần | Nhiều appender/agent cùng xuất một event | Xác định một đường export cho mỗi event |
| Log thiếu Resource | Provider chưa set Resource hoặc dùng provider khác | Gắn cùng service Resource vào SdkLoggerProvider |
| Log thiếu Trace ID | Context không có span hoặc không được gắn vào record | Kiểm tra Span.current() và setContext(Context.current()) |
| Logger scope có nhiều giá trị lạ | Dùng tên động khi lấy Logger | Dùng tên instrumentation scope ổn định |
| Log xuất chậm | Batch processor chưa flush hoặc schedule delay dài | Kiểm tra batch config và shutdown |
| Mất log khi ứng dụng dừng | SDK chưa shutdown đúng cách | Đóng OpenTelemetrySdk/provider trong lifecycle |
| Backend nhận body nhưng không lọc được thuộc tính | Dữ liệu được ghép vào chuỗi body | Dùng log attributes có kiểu dữ liệu |
| Log chứa dữ liệu nhạy cảm | Ghi payload/token trực tiếp | Loại bỏ hoặc che dữ liệu trước khi emit |

## 13. Quy trình tích hợp LoggerProvider trong một ứng dụng

Khi đưa OpenTelemetry Logs vào Java/Spring Boot:

1. Chọn cách phát log: Logs API trực tiếp hay logging framework bridge/appender.
2. Chọn instrumentation scope name ổn định cho từng component.
3. Tạo Resource dùng chung với traces và metrics.
4. Cấu hình OTLP LogRecordExporter trỏ đến Collector.
5. Chọn BatchLogRecordProcessor cho production hoặc SimpleLogRecordProcessor cho test/chẩn đoán có kiểm soát.
6. Tạo SdkLoggerProvider và gắn processor.
7. Đăng ký LoggerProvider vào OpenTelemetrySdk.
8. Inject OpenTelemetry/LoggerProvider vào service và tái sử dụng Logger.
9. Gắn Context.current() khi cần trace correlation.
10. Cấu hình bridge/appender nếu cần thu nhận log từ SLF4J/Logback/Log4j.
11. Xác minh Resource, severity, attributes, trace context và không có record trùng.
12. Đóng SDK đúng lifecycle để flush dữ liệu còn chờ.

`LoggerProvider` cung cấp API ổn định cho mã phát log; `SdkLoggerProvider` kết nối API đó với Resource, processor và exporter để tạo pipeline thực tế. Khi được tích hợp vào cùng OpenTelemetrySdk với tracing và metrics, log records có thể mang service identity và trace context thống nhất. Trong Spring Boot, quản lý provider như tài nguyên cấp ứng dụng, cấu hình đúng bridge cho logging framework và shutdown có kiểm soát sẽ giúp logs đến Collector đầy đủ, có cấu trúc và liên kết được với traces.
