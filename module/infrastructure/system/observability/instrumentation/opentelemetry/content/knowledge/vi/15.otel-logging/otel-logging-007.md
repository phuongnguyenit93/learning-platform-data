# Logback hoặc Log4j appender chuyển bản ghi sang OpenTelemetry

Ứng dụng Java/Spring Boot thường ghi log qua SLF4J với Logback hoặc dùng Log4j 2 làm logging backend. Trong khi đó, OpenTelemetry có Logs API và SDK riêng để chuẩn hóa LogRecord, gắn Resource, trace context, attributes rồi xuất log qua OTLP đến Collector hoặc backend. Appender của OpenTelemetry tạo cầu nối giữa hai hệ thống: nó nhận logging event từ Logback hoặc Log4j, chuyển nội dung thành LogRecord và gửi vào OpenTelemetry Logs pipeline.

Appender giúp nhóm phát triển tiếp tục dùng logger, level, layout và cấu hình logging quen thuộc trong ứng dụng, đồng thời đưa log vào cùng hệ thống quan sát với traces và metrics. Để triển khai đúng, cần cấu hình appender tương thích với phiên bản logging framework, kết nối nó với OpenTelemetry instance đang chạy, bảo đảm LogRecordProcessor/exporter đã sẵn sàng và tránh gửi trùng một sự kiện qua nhiều pipeline.

Bài này trình bày kiến trúc appender, cách cấu hình Logback và Log4j 2, liên kết log với trace/span hiện tại, ánh xạ severity và exception, xử lý MDC/attributes, tích hợp trong Spring Boot, kiểm soát duplicate và kiểm thử việc xuất log.

## Từ logging framework đến OpenTelemetry Logs

Logback và Log4j là logging backend. Chúng nhận lời gọi từ logger, áp dụng level/filter/format và chuyển logging event đến một hoặc nhiều appender. OpenTelemetry Logs API mô hình hóa bản ghi thành LogRecord có timestamp, severity, body, attributes, Resource, instrumentation scope và thông tin liên kết trace.

Appender OpenTelemetry nằm giữa hai hệ thống:

~~~mermaid
flowchart LR
    A["Ứng dụng Java / SLF4J"] --> B["Logback hoặc Log4j 2"]
    B --> C["OpenTelemetry Appender"]
    C --> D["OpenTelemetry Logs API"]
    D --> E["LoggerProvider / LogRecordProcessor"]
    E --> F["OTLP LogRecord Exporter"]
    F --> G["OpenTelemetry Collector"]
    G --> H["Log backend"]
~~~

Luồng xử lý thường có các thành phần:

- **Logger:** mã ứng dụng gọi logger.info(), logger.warn() hoặc logger.error().
- **Logging event:** Logback/Log4j tạo sự kiện chứa level, message, marker, throwable và các trường của framework.
- **Appender:** nhận event và chuyển những trường được hỗ trợ thành LogRecord.
- **LoggerProvider:** cung cấp OpenTelemetry Logger và quản lý cấu hình Logs SDK.
- **LogRecordProcessor:** xử lý log record, ví dụ batch hoặc simple processing.
- **Exporter:** gửi LogRecord đến Collector hoặc hệ thống tiếp nhận.

Appender không thay thế Logback/Log4j và cũng không tự động bảo đảm có một exporter hoạt động. Nếu LoggerProvider chưa được cấu hình hoặc appender chưa được kết nối với OpenTelemetry instance đúng, log có thể vẫn xuất hiện ở console nhưng không đến backend OpenTelemetry.

## LogRecord chứa những thông tin nào?

Một LogRecord có thể mang các trường:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| Timestamp | Thời điểm sự kiện xảy ra theo nguồn log | 2026-12-05T10:15:30Z |
| ObservedTimestamp | Thời điểm OpenTelemetry quan sát bản ghi | Thời điểm appender nhận event |
| SeverityText | Level nguyên gốc hoặc dạng chữ | INFO, WARN, ERROR |
| SeverityNumber | Mức độ nghiêm trọng chuẩn hóa | INFO, WARN, ERROR |
| Body | Nội dung chính của log | Order created |
| Attributes | Các trường có cấu trúc đi kèm | order.type=express |
| Resource | Nguồn phát log | service.name=orders-service |
| Instrumentation Scope | Thành phần phát LogRecord | Logback appender |
| TraceId / SpanId | Liên kết với trace/span hiện tại nếu có | Trace của HTTP request |
| TraceFlags | Cờ của trace context | sampled |

Appender có thể ánh xạ message thành Body, level thành SeverityText/SeverityNumber, MDC hoặc marker thành attributes và throwable thành thông tin exception. Chi tiết trường nào được capture phụ thuộc phiên bản appender và cấu hình.

Không nên giả định mọi trường của Logback/Log4j đều được tự động chuyển thành attributes. Hãy kiểm tra LogRecord thực tế ở Collector hoặc backend, đặc biệt khi dựa vào MDC, marker, key-value pair hoặc stack trace trong dashboard.

## Chuẩn bị Logs SDK và exporter

Appender cần một OpenTelemetry instance có LoggerProvider được cấu hình. Khi tự quản lý SDK, ứng dụng có thể tạo OTLP exporter, LogRecordProcessor và SdkLoggerProvider:

~~~java
OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build()
    )
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setLoggerProvider(loggerProvider)
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .build();
~~~

Ví dụ giả định Resource, TracerProvider và MeterProvider đã được tạo theo cấu hình ứng dụng. Trong triển khai thực tế, có thể dùng OTLP/HTTP thay cho gRPC nếu phù hợp endpoint và Collector. Cần quản lý shutdown để SDK flush log còn trong batch trước khi tiến trình kết thúc.

Nếu Java Agent hoặc Spring Boot starter đã khởi tạo OpenTelemetry SDK, hãy dùng instance/provider do integration đó quản lý. Không tạo LoggerProvider thứ hai rồi kỳ vọng appender tự động gửi qua pipeline của Agent. Một ứng dụng có nhiều provider có thể dẫn đến log không được gửi, resource khác nhau hoặc dữ liệu bị tách thành các pipeline độc lập.

## Cấu hình Logback appender

Với Logback, OpenTelemetry Java instrumentation cung cấp appender tương ứng với dòng phiên bản Logback. Dependency thường dùng là artifact opentelemetry-logback-appender-1.0 thuộc nhóm io.opentelemetry.instrumentation. Nên quản lý version bằng OpenTelemetry Instrumentation BOM và xác minh compatibility với phiên bản Logback của ứng dụng.

Ví dụ dependency Maven khi dự án đã import BOM:

~~~xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-logback-appender-1.0</artifactId>
</dependency>
~~~

Trong logback-spring.xml hoặc logback.xml, khai báo appender và gắn nó vào root logger:

~~~xml
<configuration>
    <appender name="OTEL"
              class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

    <root level="INFO">
        <appender-ref ref="OTEL"/>
    </root>
</configuration>
~~~

Appender cần được cài đặt với OpenTelemetry instance đã cấu hình. Với API của appender tương ứng, có thể thực hiện trong bước khởi tạo sau khi SDK sẵn sàng:

~~~java
import io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender;

OpenTelemetryAppender.install(openTelemetry);
~~~

Tên artifact, package và API install phụ thuộc dòng phiên bản instrumentation được chọn. Hãy dùng tài liệu đi kèm đúng version BOM thay vì copy package từ một phiên bản khác. Appender có thể cache một số log phát trước khi install và phát lại sau khi nhận OpenTelemetry instance; cache có giới hạn và có thể cấu hình. Vì vậy, vẫn nên khởi tạo SDK và install sớm, đồng thời không giả định mọi log bootstrap đều được giữ nếu số lượng vượt quá cache hoặc appender không được install.

Có thể giữ console appender cùng lúc để log vẫn hiển thị trong terminal:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <appender name="OTEL"
              class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
        <appender-ref ref="OTEL"/>
    </root>
</configuration>
~~~

Console appender và OpenTelemetry appender là hai đích nhận cùng logging event. Đây không nhất thiết là duplicate trong backend: một bản hiển thị console, một bản được gửi qua OTLP. Duplicate xảy ra khi cùng một sự kiện được đưa vào nhiều OpenTelemetry appender hoặc đồng thời đi qua appender và một bridge/export pipeline khác đến cùng backend.

### Logback và asynchronous logging

Không đặt OpenTelemetryAppender phía sau Logback AsyncAppender nếu cần giữ trace/span correlation. AsyncAppender chuyển logging event sang worker thread; Context của thread ghi log không tự động được truyền sang worker đó. Hãy gắn OpenTelemetryAppender trực tiếp vào logger và dùng BatchLogRecordProcessor để thực hiện export bất đồng bộ. Console hoặc file appender vẫn có thể được đặt sau AsyncAppender:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
        </encoder>
    </appender>
    <appender name="ASYNC-CONSOLE" class="ch.qos.logback.classic.AsyncAppender">
        <appender-ref ref="CONSOLE"/>
    </appender>
    <appender name="OTEL"
              class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>
    <root level="INFO">
        <appender-ref ref="OTEL"/>
        <appender-ref ref="ASYNC-CONSOLE"/>
    </root>
</configuration>
~~~

Ở đây Logback gửi event đến OpenTelemetry appender ngay trên thread ghi log, còn BatchLogRecordProcessor đảm nhiệm việc gom và export log ở background. Không nhầm lẫn hai loại bất đồng bộ này.

## Cấu hình Log4j 2 appender

Với Log4j 2, dùng appender module tương ứng với phiên bản Log4j 2 mà ứng dụng đang chạy. Một số artifact của OpenTelemetry instrumentation được đặt theo dòng Log4j 2, ví dụ opentelemetry-log4j-appender-2.17. Kiểm tra compatibility matrix và version BOM trước khi thêm dependency.

Ví dụ dependency Maven khi dự án đã import OpenTelemetry Instrumentation BOM:

~~~xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-log4j-appender-2.17</artifactId>
</dependency>
~~~

Ví dụ cấu hình Log4j 2 theo plugin appender:

~~~xml
<Configuration status="WARN"
               packages="io.opentelemetry.instrumentation.log4j.appender.v2_17">
    <Appenders>
        <Console name="Console" target="SYSTEM_OUT">
            <PatternLayout pattern="%d %-5p [%t] %c - %m%n"/>
        </Console>
        <OpenTelemetry name="OpenTelemetry"/>
    </Appenders>

    <Loggers>
        <Root level="info">
            <AppenderRef ref="Console"/>
            <AppenderRef ref="OpenTelemetry"/>
        </Root>
    </Loggers>
</Configuration>
~~~

Appender Log4j 2 cũng cần được cài với OpenTelemetry instance:

~~~java
import io.opentelemetry.instrumentation.log4j.appender.v2_17.OpenTelemetryAppender;

OpenTelemetryAppender.install(openTelemetry);
~~~

Khi dùng Log4j 2, plugin appender và API cài đặt OpenTelemetry phải đến từ đúng artifact/version. Thuộc tính packages trong ví dụ hỗ trợ Log4j tìm plugin appender theo module tương ứng; làm theo hướng dẫn plugin discovery của phiên bản đang dùng. Không đặt cấu hình plugin của Log4j 2 vào logback-spring.xml, cũng không dùng class của Logback appender trong Log4j configuration.

### Log4j 2 và asynchronous logging

Với AsyncRoot, AsyncLogger hoặc AsyncAppender, Log4j tạo LogEvent trên application thread rồi mới gọi appender trên background thread. Để OpenTelemetryAppender nhận được Context đầy đủ từ application thread, cấu hình OpenTelemetry context data injector trước khi Log4j khởi tạo:

~~~properties
log4j2.ContextDataInjector=io.opentelemetry.instrumentation.log4j.appender.v2_17.OpenTelemetryAppenderContextDataInjector
~~~

Có thể đặt thuộc tính này trong JVM arguments hoặc file log4j2.component.properties trên classpath. Không cấu hình nó trong log4j2.xml vì thời điểm đó Log4j có thể đã khởi tạo component. Nếu ứng dụng đang dùng ContextDataInjector tùy chỉnh, cần cấu hình injector tùy chỉnh làm delegate theo hướng dẫn của appender.

Nếu ứng dụng dùng SLF4J làm facade nhưng Log4j 2 làm backend, appender phải gắn vào Log4j 2. Xác minh dependency tree để chắc chắn chỉ có một logging backend hoạt động. Việc đưa cả Logback và Log4j 2 vào runtime mà không có chủ đích có thể khiến cấu hình appender được nạp ở backend không thực sự nhận log.

## Chọn đúng appender theo logging backend

| Ứng dụng | Logging backend | Appender cần chọn |
|---|---|---|
| Spring Boot mặc định | Logback | OpenTelemetry Logback appender |
| Spring Boot dùng Log4j 2 starter | Log4j 2 | OpenTelemetry Log4j 2 appender |
| Ứng dụng gọi SLF4J | Backend được binding thực tế chọn | Appender của backend đó |
| Ứng dụng dùng trực tiếp Log4j API | Log4j 2 | OpenTelemetry Log4j 2 appender |

SLF4J là facade, không phải backend. Cấu hình appender dựa trên backend đang nhận logging event, không chỉ dựa trên API logger được import trong source code. Kiểm tra startup log và dependency resolution để xác nhận backend thực tế.

## Liên kết log với trace và span hiện tại

Một lợi ích quan trọng của OpenTelemetry Logs là có thể gắn Trace ID và Span ID vào LogRecord khi appender nhận được OpenTelemetry Context có span hiện tại. Điều này giúp người vận hành từ một span mở được các log liên quan, hoặc từ log chuyển đến trace tương ứng. Với appender chạy đồng bộ trên thread phát log, Context hiện tại có thể được đọc trực tiếp. Với logging bất đồng bộ, cần dùng cơ chế truyền Context riêng của backend; nếu không, log có thể được export nhưng mất trace/span correlation.

Ví dụ trong service:

~~~java
private static final Logger logger =
    LoggerFactory.getLogger(OrderService.class);

public void createOrder(Order order) {
    Span span = tracer.spanBuilder("create-order").startSpan();
    try (Scope scope = span.makeCurrent()) {
        logger.info("Creating order");
        orderRepository.save(order);
        logger.info("Order created successfully");
    } catch (RuntimeException error) {
        logger.error("Order creation failed", error);
        throw error;
    } finally {
        span.end();
    }
}
~~~

Khi appender đọc Context hiện tại, các log phát trong Scope của span có thể được gắn Trace ID và Span ID tương ứng. Log phát ngoài một span có thể không có liên kết trace. Đây là điều bình thường đối với log khởi động, scheduled job độc lập hoặc tác vụ không nằm trong trace.

Nếu Java Agent hoặc Spring instrumentation đã tạo server span và kích hoạt Context cho request, log trong controller/service có thể tự động liên kết với span đó. Không tạo span thủ công chỉ để thêm trace ID vào log nếu span request đã tồn tại.

Appender xuất LogRecord và context bridge đưa trace context vào MDC/ThreadContext là hai chức năng liên quan nhưng khác nhau. Nếu mục tiêu là để console/file pattern hiển thị trace_id, span_id và trace_flags, có thể cần module context bridge riêng:

| Logging backend | Module context bridge | Mục đích |
|---|---|---|
| Logback | opentelemetry-logback-mdc-1.0 | Đưa trace context vào MDC để pattern/layout có thể hiển thị |
| Log4j 2 | opentelemetry-log4j-context-data-2.17-autoconfigure | Đưa trace context vào Log4j ThreadContext/context data |

Ví dụ pattern Logback trong Spring Boot có thể đọc các key MDC:

~~~properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
~~~

Với Log4j 2, layout có thể đọc context data bằng các trường %X{trace_id}, %X{span_id} và %X{trace_flags}. Module appender chuyển log sang OpenTelemetry; module context bridge hỗ trợ log text ở console/file hoặc layout khác. Không mặc định rằng chỉ thêm appender sẽ làm pattern console tự có các key này.

## Severity, body và exception

Appender chuyển level của logging framework thành severity của OpenTelemetry. Bảng ánh xạ khái quát:

| Logback / Log4j level | SeverityText thường gặp | SeverityNumber theo nhóm |
|---|---|---|
| TRACE | TRACE | TRACE |
| DEBUG | DEBUG | DEBUG |
| INFO | INFO | INFO |
| WARN | WARN | WARN |
| ERROR / FATAL | ERROR / FATAL | ERROR |

SeverityNumber có các bậc chuẩn chi tiết hơn; bảng trên chỉ mô tả nhóm để dễ đối chiếu. Appender cụ thể quyết định ánh xạ chi tiết theo phiên bản. Không nên dựa vào chuỗi SeverityText để thay thế hoàn toàn SeverityNumber khi truy vấn hoặc lọc log chuẩn hóa.

Body thường chứa message đã được logging framework định dạng. Nếu log có tham số:

~~~java
logger.info("Order {} created for channel {}", orderId, channel);
~~~

Appender có thể nhận message đã được format thành chuỗi. Với log có cấu trúc, nên giữ các giá trị quan trọng dưới dạng attributes thay vì chỉ nhúng mọi thứ vào một câu văn. Cách capture key-value phụ thuộc API và cấu hình appender; cần xác nhận dữ liệu thực tế.

Khi truyền throwable:

~~~java
try {
    paymentService.authorize(order);
} catch (PaymentException error) {
    logger.error("Payment authorization failed", error);
}
~~~

Appender có thể chuyển exception type, message và stack trace thành exception attributes hoặc trường tương ứng theo quy ước Logs. Không ghi exception message một cách máy móc nếu message có thể chứa token, thông tin thanh toán, dữ liệu cá nhân hoặc nội dung request. Stack trace cũng có thể làm lộ package nội bộ, đường dẫn hoặc giá trị nhạy cảm.

## MDC, Marker và attributes có cấu trúc

MDC (Mapped Diagnostic Context) của SLF4J/Logback hoặc ThreadContext của Log4j 2 thường dùng để gắn các giá trị như request key, tenant code hoặc job name vào log. Appender có thể hỗ trợ chuyển một phần các giá trị này thành LogRecord attributes.

Ví dụ với SLF4J MDC:

~~~java
MDC.put("request.kind", "checkout");
try {
    logger.info("Starting checkout");
} finally {
    MDC.remove("request.kind");
}
~~~

MDC thường gắn với thread và có thể cần propagation riêng khi tác vụ chuyển sang executor. Không giả định MDC tự động đi theo CompletableFuture hoặc thread pool. Nếu MDC chứa dữ liệu request, cần xóa hoặc khôi phục sau tác vụ để tránh rò dữ liệu sang request kế tiếp.

Chỉ chuyển các MDC fields có ý nghĩa vận hành và có cardinality được kiểm soát. Không đưa toàn bộ MDC hoặc ThreadContext vào mọi LogRecord nếu có thể chứa user ID, email, token hoặc giá trị tự do. Dùng allowlist attributes khi appender hỗ trợ hoặc lọc tại pipeline Collector theo chính sách dữ liệu.

Ví dụ Logback appender cho phép chọn MDC keys và loại bỏ key nhạy cảm:

~~~xml
<appender name="OTEL"
          class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender">
    <mdcAttributesIncluded>request-*,tenant-*</mdcAttributesIncluded>
    <mdcAttributesExcluded>*-secret</mdcAttributesExcluded>
    <structuredAttributesExcluded>*-secret</structuredAttributesExcluded>
</appender>
~~~

Với Log4j 2 appender, có thể cấu hình contextDataAttributesIncluded/contextDataAttributesExcluded và structuredAttributesIncluded/structuredAttributesExcluded. Bộ lọc included/excluded thường hỗ trợ glob theo phiên bản; excluded nên được ưu tiên để loại bỏ trường nhạy cảm. Kiểm tra đúng tên option của artifact đang dùng.

Việc capture MDC attributes trong LogRecord không giống việc chèn trace_id vào MDC. Trace context được quản lý bởi OpenTelemetry context bridge; các MDC fields do ứng dụng sở hữu là dữ liệu riêng và cần allowlist độc lập.

Marker có thể biểu diễn loại sự kiện hoặc nhóm log. Nếu appender hỗ trợ capture Marker, hãy dùng tên marker ổn định, không tạo marker mới theo từng request. Marker không thay thế severity và cũng không phải trace context.

## Tránh gửi log trùng lặp

Một ứng dụng có thể có nhiều đường đưa log đến backend:

- Logback/Log4j OpenTelemetry appender.
- Java Agent hoặc logging bridge khác.
- File/console collector agent đọc log từ stdout hoặc file.
- Một appender OTLP riêng của backend logging.

Nếu cùng một event đi qua hai đường đều xuất vào cùng kho log, backend có thể hiển thị bản ghi trùng. Trước khi bật appender, lập sơ đồ nguồn log và đích nhận.

Các bước kiểm soát:

1. Xác định backend logging thực tế.
2. Kiểm tra appender hiện có trong logback-spring.xml hoặc log4j2.xml.
3. Xác định Java Agent đang cấu hình Logs exporter hoặc logging instrumentation nào.
4. Kiểm tra Collector có receiver đọc stdout/file song song với OTLP logs hay không.
5. Chọn một đường xuất chính cho mỗi nguồn event.
6. Phát một log có message duy nhất và kiểm tra số bản ghi ở Collector/backend.

Không xóa console/file logging nếu đó là yêu cầu vận hành của nền tảng. Có thể giữ nhiều appender cho các đích khác nhau, miễn là không đưa cùng event đến cùng backend qua nhiều đường ngoài chủ đích.

## Lọc log và kiểm soát dữ liệu

Appender thường nhận log theo level/filter của logging framework. Có thể đặt ngưỡng INFO cho root logger và DEBUG cho package cần điều tra. Tuy nhiên, DEBUG/TRACE có thể tạo lượng dữ liệu lớn, nhất là khi mỗi request phát nhiều log.

Nên cân nhắc:

- Đặt level production phù hợp và chỉ bật DEBUG theo package/thời gian có giới hạn.
- Không log secret, authorization header, cookie, token, mật khẩu hoặc payload chứa dữ liệu cá nhân.
- Chuẩn hóa message để truy vấn ổn định.
- Dùng attributes có tên và kiểu rõ ràng thay vì nhồi dữ liệu vào message.
- Tránh tạo attribute key hoặc value có cardinality quá cao nếu backend lập chỉ mục.
- Dùng Collector processor để lọc, redact hoặc transform theo chính sách tập trung.
- Kiểm tra retry, queue và exporter error để tránh log bị mất khi Collector tạm thời không khả dụng.

Không xem log là nơi lưu trữ duy nhất cho sự kiện nghiệp vụ quan trọng. Logging pipeline có thể sampling, filtering, batching hoặc mất dữ liệu khi quá tải; dữ liệu cần tính toàn vẹn giao dịch phải được lưu bằng cơ chế nghiệp vụ phù hợp.

## Cấu hình Spring Boot và thứ tự khởi tạo

Spring Boot thường khởi tạo logging system rất sớm, trước khi ApplicationContext và các bean ứng dụng được tạo. Nếu appender cần một OpenTelemetry instance do Spring bean cung cấp, phải thiết kế rõ cách kết nối instance sau khi SDK sẵn sàng. Các appender chính thức có thể cache một số log đầu tiên trước khi install và phát lại sau khi nhận OpenTelemetry instance; dung lượng cache phụ thuộc appender/version và có cấu hình riêng. Không nên giả định mọi log bootstrap đều được giữ vô hạn.

Một số nguyên tắc:

- Khởi tạo OpenTelemetry SDK/LoggerProvider trước khi cài appender cần dùng nó.
- Nếu appender được khai báo trong logging XML lúc startup, bảo đảm bước install/bridge diễn ra trước các log cần xuất.
- Với Logback, gắn OpenTelemetryAppender trực tiếp vào logger; dùng BatchLogRecordProcessor cho export bất đồng bộ thay vì đặt appender sau AsyncAppender.
- Với Log4j 2 async logger, cấu hình OpenTelemetryAppenderContextDataInjector trước khi Log4j khởi tạo để giữ Context của application thread.
- Không tạo LoggerProvider riêng trong một bean nếu Java Agent đã cung cấp global instance.
- Nếu dùng logback-spring.xml, chỉ dùng các tính năng Spring extension khi file được Spring Boot quản lý; logback.xml thông thường không có cùng khả năng.
- Kiểm tra log phát trong giai đoạn bootstrap; log trước khi SDK/appender sẵn sàng có thể chỉ đến console.

OpenTelemetry Spring Boot starter có thể tự bật một số logging instrumentation, trong đó có Logback appender, tùy phiên bản và cấu hình. Trước khi thêm appender thủ công, kiểm tra instrumentation đã được starter/Agent bật chưa để tránh cùng log event được export hai lần.

Nếu dùng Java Agent, thường nên cấu hình exporter và SDK thông qua agent rồi kết nối appender với OpenTelemetry instance tương ứng. Nếu dùng starter hoặc SDK tự cấu hình, xác định một điểm sở hữu OpenTelemetry instance và truyền instance đó đến appender. Tránh gọi GlobalOpenTelemetry.set() nhiều lần hoặc thay global instance sau khi instrumentation đã lấy tham chiếu.

## Kiểm thử appender và LogRecord

Nên kiểm thử từ logger thực tế đến LogRecord được thu nhận:

1. Tạo OpenTelemetry SDK test với InMemoryLogRecordExporter hoặc exporter trong bộ kiểm thử tương ứng.
2. Cấu hình LoggerProvider và LogRecordProcessor.
3. Cài appender với OpenTelemetry instance kiểm thử.
4. Ghi một log INFO, WARN và ERROR.
5. Ghi một log bên trong span đang active.
6. Ghi một log có throwable và một log có MDC.
7. Thu LogRecord đã export và kiểm tra body, severity, attributes, exception và trace/span context.
8. Gỡ/reset appender sau test để tránh trạng thái static ảnh hưởng test tiếp theo.

Ví dụ nội dung cần xác nhận:

| Trường hợp | Kỳ vọng |
|---|---|
| logger.info("Order created") | Body đúng và severity INFO |
| logger.warn("Retrying") | Severity WARN |
| logger.error("Failed", exception) | Severity ERROR và thông tin exception phù hợp |
| Log trong span active | Trace ID/Span ID khớp span hiện tại |
| Log ngoài span | Không có trace context hợp lệ |
| MDC được allowlist | Chỉ attributes mong muốn được capture |
| Một event, một appender | Không có bản ghi duplicate ở backend |

API test exporter và cách truy cập LogRecordData có thể khác giữa các version SDK. Dùng artifact testing cùng version line với OpenTelemetry SDK và instrumentation appender. Khi test appender có static install state, luôn cleanup trong teardown để các test chạy song song không dùng nhầm OpenTelemetry instance.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Log vẫn hiện ở console nhưng backend không có | Appender chưa cài, LoggerProvider/exporter chưa cấu hình hoặc dùng nhầm OpenTelemetry instance | Kiểm tra appender attach, install và OTLP exporter |
| Không thấy log startup | Logging phát trước khi appender được kết nối với SDK | Kiểm tra thứ tự khởi tạo logging và OpenTelemetry |
| Trace ID không có trong LogRecord | Log phát ngoài active span hoặc appender không đọc Context hiện tại | Kiểm tra Scope/Span.current và integration version |
| Logback async mất trace correlation | OpenTelemetryAppender nằm sau Logback AsyncAppender | Gắn OTel appender trực tiếp và dùng BatchLogRecordProcessor |
| Log4j async mất trace correlation | Async logger chưa dùng OpenTelemetry context data injector | Cấu hình ContextDataInjector trước khi Log4j khởi tạo |
| Console/file không hiển thị trace_id | Chỉ cài log appender, chưa cài context-to-MDC/ThreadContext bridge | Cài module bridge phù hợp và cập nhật pattern/layout |
| Logback appender không được nạp | Dependency hoặc class không tương thích với Logback/version instrumentation | Kiểm tra artifact, package và logging backend thực tế |
| Log4j 2 báo không tìm thấy plugin | Thiếu appender module hoặc cấu hình plugin không đúng | Kiểm tra dependency và plugin name của đúng version |
| Log xuất hiện hai lần | Có nhiều appender/bridge/collector pipeline cùng gửi event | Theo dõi một message duy nhất qua từng đường xuất |
| MDC không xuất hiện | Appender không capture MDC hoặc giá trị bị mất khi chuyển thread | Kiểm tra capture config và MDC propagation |
| Log có thông tin nhạy cảm | Message, MDC hoặc stack trace chứa dữ liệu không được lọc | Redact ở nguồn hoặc Collector và giảm capture fields |
| Log bị mất khi Collector gián đoạn | Queue/batch/export retry không đủ hoặc shutdown không flush | Kiểm tra processor, exporter errors, queue và shutdown |

## Checklist triển khai production

- Xác định logging backend thực tế: Logback hay Log4j 2.
- Chọn appender artifact tương thích và quản lý version bằng BOM.
- Cấu hình appender đúng file logging và gắn vào logger cần thiết.
- Kết nối appender với OpenTelemetry instance có LoggerProvider và exporter hoạt động.
- Bảo đảm appender được install trước thời điểm cần thu log.
- Xác minh Resource có service.name, service.version và deployment environment đúng.
- Kiểm tra SeverityText, SeverityNumber, Body và exception attributes.
- Kiểm tra Trace ID/Span ID khi log được phát trong active span.
- Chọn MDC/Marker attributes theo allowlist và kiểm soát cardinality.
- Tránh duplicate giữa appender, Java Agent, stdout/file collector và OTLP bridge.
- Lọc DEBUG/TRACE phù hợp với tải production.
- Redact secret, token, dữ liệu cá nhân và payload nhạy cảm.
- Kiểm tra Collector pipeline, exporter error, retry và shutdown flush.
- Viết test cho INFO/WARN/ERROR, exception, trace correlation, MDC và duplicate.

Logback hoặc Log4j appender là cầu nối đưa logging event của ứng dụng vào OpenTelemetry Logs pipeline. Appender chuyển level, body, attributes và exception thành LogRecord; Logs SDK gắn Resource, xử lý qua processor rồi xuất bằng OTLP. Khi appender dùng đúng OpenTelemetry instance và log được phát trong Context có span, bản ghi có thể liên kết trực tiếp với trace đang xử lý. Quản lý version, thứ tự khởi tạo, MDC, dữ liệu nhạy cảm và các đường xuất trùng lặp giúp log được thu thập nhất quán trong hệ thống quan sát Java/Spring Boot.
