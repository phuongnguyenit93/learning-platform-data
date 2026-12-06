# Xuất nhật ký qua log bridge và liên kết với trace

Trong một request Spring Boot, trace cho biết request đi qua service và dependency nào, còn log ghi lại chi tiết sự kiện mà code ứng dụng quan sát được. Khi mỗi log record mang Trace ID và Span ID của operation đang chạy, người vận hành có thể đi từ trace tới các log liên quan và từ một log lỗi quay lại đúng span đã phát sinh nó.

OpenTelemetry Java hỗ trợ đưa log events từ logging framework vào OpenTelemetry Logs SDK thông qua log appender. Với Logback, appender có thể chuyển log event thành LogRecord rồi export qua OTLP tới Collector. Một cơ chế khác là đưa Trace ID/Span ID vào MDC để ghi chúng ra stdout hoặc file; cách này chỉ bổ sung ngữ cảnh vào dòng log, còn việc đọc và export log do logging pipeline khác đảm nhiệm.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, ứng dụng Java/Spring Boot thu thập traces, metrics và logs có context thống nhất rồi chuyển telemetry qua Collector. Bài thực hành này dựng luồng Logback → OpenTelemetry Logs SDK → OTLP → Collector, liên kết log records với active span, kiểm chứng kết quả và phân biệt cách export trực tiếp với cách enrich stdout/file logs.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

1. Cấu hình Logback appender để chuyển log events vào OpenTelemetry Logs SDK.
2. Export log records qua OTLP tới OpenTelemetry Collector.
3. Dùng cùng OpenTelemetry context cho tracing và logging.
4. Xác nhận log record có Trace ID, Span ID và Resource identity đúng.
5. Phân biệt log appender bridge với MDC correlation.
6. Kiểm tra context propagation khi request chạy qua thread hoặc async boundary.
7. Tránh export log trùng lặp và tránh đưa dữ liệu nhạy cảm vào log attributes.

## 2. Kiến trúc thực hành

Luồng chính sử dụng embedded OpenTelemetry SDK để minh họa rõ provider và exporter ownership:

~~~mermaid
flowchart LR
    REQ[HTTP request] --> SPAN[Active OTel span]
    SPAN --> APP[Spring Boot code]
    APP --> SLF[SLF4J / Logback event]
    SLF --> BRIDGE[OpenTelemetry Logback appender]
    BRIDGE --> LOGSDK[OpenTelemetry Logs SDK]
    LOGSDK --> OTLP[OTLP HTTP exporter]
    OTLP --> COL[OpenTelemetry Collector]
    COL --> BACKEND[Logs backend]
    SPAN --> TRACE[OTLP trace exporter]
    TRACE --> COL
~~~

Logback appender chuyển event của logging framework thành OpenTelemetry log record. Logs SDK chịu trách nhiệm xử lý và export records; appender không tự thay thế LoggerProvider hoặc exporter. Trace và log phải dùng cùng OpenTelemetry context để log event được gắn với span đang active.

Một hệ thống có thể đồng thời ghi log ra console/file và export log qua OTLP. Hai output phục vụ hai mục đích khác nhau: console/file hỗ trợ vận hành runtime và thu thập bằng agent/file receiver; OTLP log pipeline gửi record có cấu trúc tới backend. Nếu bật cả hai, cần kiểm soát để không ingest cùng một bản log hai lần.

## 3. Phân biệt ba cơ chế thường bị nhầm

| Cơ chế | Làm gì? | Có tự gửi log qua OTLP? |
|---|---|---|
| Java Agent Logback MDC instrumentation | Thêm trace_id, span_id và trace_flags vào logging event MDC | Không |
| Logback MDC context appender/library | Bổ sung trace context từ OpenTelemetry Context vào MDC của log event | Không |
| Logback OpenTelemetry appender | Chuyển Logback events thành OpenTelemetry LogRecords | Có, khi được nối với Logs SDK và exporter |

MDC là ngữ cảnh gắn với một logging event để encoder hoặc appender đọc được. Nó thường được dùng để in Trace ID/Span ID vào log text hoặc JSON. MDC enrichment không đồng nghĩa với việc log đã được gửi tới OpenTelemetry Collector.

Logback OpenTelemetry appender là log bridge thực sự: nó chuyển event từ Logback sang Logs API/SDK. Để export qua OTLP, ứng dụng còn phải cấu hình LoggerProvider, LogRecordProcessor và OTLP log exporter.

Trong bài này, luồng chính dùng OpenTelemetry Logback appender. Phần sau trình bày thêm MDC enrichment cho trường hợp tổ chức muốn giữ stdout/file log và thu thập bằng file receiver.

## 4. Chuẩn bị dependency

Ví dụ Gradle cho embedded SDK:

~~~kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:OTEL_VERSION"))
    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")
    implementation("io.opentelemetry:opentelemetry-exporter-otlp")

    implementation(
        "io.opentelemetry.instrumentation:opentelemetry-logback-appender-1.0:OTEL_INSTRUMENTATION_VERSION"
    )
}
~~~

Thay OTEL_VERSION bằng phiên bản OpenTelemetry SDK/API đã được dự án chuẩn hóa. Thay OTEL_INSTRUMENTATION_VERSION bằng phiên bản của OpenTelemetry Java Instrumentation tương thích với SDK và Logback đang dùng. Instrumentation artifacts có release line riêng; không giả định OpenTelemetry BOM tự quản lý version của appender.

Nếu ứng dụng dùng Spring Boot dependency management, để Spring Boot quản lý các dependency Spring/Micrometer và dùng OpenTelemetry BOM cho các artifact OpenTelemetry mà BOM bao phủ. Kiểm tra dependency graph để bảo đảm chỉ có một phiên bản Logback runtime và không có hai bộ SDK ngoài ý muốn.

Nếu dùng Java Agent làm nguồn cung cấp OpenTelemetry runtime, hãy chọn cách tích hợp dành cho Agent và tránh khởi tạo thêm embedded SDK độc lập. Không kết hợp đồng thời Agent log appender instrumentation và một Logback appender thủ công cùng export một log event nếu chưa có cơ chế chống duplicate.

## 5. Cấu hình Logback để giữ cả console và OpenTelemetry output

Spring Boot mặc định thường dùng Logback. Tạo hoặc cập nhật logback-spring.xml trong resources:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>
                %d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [%thread] %logger{36} - %msg%n
            </pattern>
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

CONSOLE tiếp tục ghi log ra stdout để container runtime hoặc log agent có thể thu thập. OTEL appender chuyển log events tới OpenTelemetry Logs SDK sau khi được cài đặt OpenTelemetry instance. Cấu hình XML tạo appender; bước cài đặt SDK trong phần tiếp theo cung cấp runtime cần thiết cho appender.

Nếu chỉ muốn export logs mức WARN trở lên, có thể đặt level filter cho OTEL appender hoặc logger theo cấu hình Logback. Hãy thống nhất policy với console/file output để tránh một log chỉ có ở một nơi mà không rõ lý do.

## 6. Khởi tạo TracerProvider và LoggerProvider dùng chung Resource

Trace và log cần cùng Resource identity, ví dụ service.name và service.version. Dùng một Resource chung để hai signal được backend nhận diện là cùng service.

Ví dụ Java khởi tạo SDK và cài đặt Logback appender:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.http.logs.OtlpHttpLogRecordExporter;
import io.opentelemetry.exporter.otlp.http.trace.OtlpHttpSpanExporter;
import io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import java.util.concurrent.TimeUnit;

public final class TelemetryBootstrap {

    private TelemetryBootstrap() {}

    public static TelemetryRuntime install() {
        Resource resource = Resource.getDefault().merge(
                Resource.create(Attributes.of(
                        AttributeKey.stringKey("service.name"), "checkout-api",
                        AttributeKey.stringKey("service.version"), "1.0.0"
                )));

        OtlpHttpSpanExporter spanExporter =
                OtlpHttpSpanExporter.builder()
                        .setEndpoint("http://localhost:4318/v1/traces")
                        .build();

        OtlpHttpLogRecordExporter logExporter =
                OtlpHttpLogRecordExporter.builder()
                        .setEndpoint("http://localhost:4318/v1/logs")
                        .build();

        SdkTracerProvider tracerProvider =
                SdkTracerProvider.builder()
                        .setResource(resource)
                        .addSpanProcessor(
                                BatchSpanProcessor.builder(spanExporter).build())
                        .build();

        SdkLoggerProvider loggerProvider =
                SdkLoggerProvider.builder()
                        .setResource(resource)
                        .addLogRecordProcessor(
                                BatchLogRecordProcessor.builder(logExporter).build())
                        .build();

        OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .setLoggerProvider(loggerProvider)
                .build();

        OpenTelemetryAppender.install(sdk);
        return new TelemetryRuntime(sdk, tracerProvider, loggerProvider);
    }

    public static final class TelemetryRuntime implements AutoCloseable {
        private final OpenTelemetrySdk sdk;
        private final SdkTracerProvider tracerProvider;
        private final SdkLoggerProvider loggerProvider;

        private TelemetryRuntime(
                OpenTelemetrySdk sdk,
                SdkTracerProvider tracerProvider,
                SdkLoggerProvider loggerProvider) {
            this.sdk = sdk;
            this.tracerProvider = tracerProvider;
            this.loggerProvider = loggerProvider;
        }

        public OpenTelemetrySdk sdk() {
            return sdk;
        }

        @Override
        public void close() {
            loggerProvider.forceFlush().join(10, TimeUnit.SECONDS);
            tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
            loggerProvider.close();
            tracerProvider.close();
        }
    }
}
~~~

Đây là ví dụ khung để minh họa các thành phần. TelemetryRuntime giữ SDK và hai provider để ứng dụng có thể lấy SDK cho dependency injection và flush/close đúng instance khi dừng. Endpoint localhost:4318 giả định Collector nhận OTLP/HTTP trên cùng máy/container network. Trong Kubernetes hoặc Docker Compose, dùng service DNS phù hợp thay localhost.

Nếu ứng dụng đã có TracerProvider và exporter, không tạo thêm một TracerProvider thứ hai chỉ để export logs. Hãy thêm LoggerProvider vào cùng OpenTelemetrySdk và dùng chung Resource. Mỗi process nên có một cấu hình SDK rõ ràng và một chủ sở hữu lifecycle.

## 7. Đưa SDK vào lifecycle của Spring Boot

Trong ứng dụng thực tế, khởi tạo SDK một lần khi application bootstrap, trước khi phát sinh những log cần export. Có thể quản lý TelemetryRuntime như một Spring bean có destroy method để flush và close provider khi application context dừng.

Ví dụ cung cấp Tracer cho các service:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TracingConfiguration {

    @Bean(destroyMethod = "close")
    TelemetryBootstrap.TelemetryRuntime telemetryRuntime() {
        return TelemetryBootstrap.install();
    }

    @Bean
    OpenTelemetry openTelemetry(TelemetryBootstrap.TelemetryRuntime telemetry) {
        return telemetry.sdk();
    }

    @Bean
    Tracer applicationTracer(OpenTelemetry openTelemetry) {
        return openTelemetry.getTracer("com.example.checkout");
    }
}
~~~

Bean telemetryRuntime() cài đặt SDK và Logback appender trong lúc Spring khởi tạo context; một số log bootstrap xảy ra trước thời điểm đó có thể chỉ đi ra console. Đăng ký OpenTelemetrySdk instance đã được bootstrap như một bean OpenTelemetry. Không tạo SDK mới trong từng bean hoặc từng request. Spring gọi close() khi context dừng để batch processor có cơ hội flush log records và spans còn trong queue.

Nếu ứng dụng dùng Java Agent, để Agent quản lý SDK lifecycle. Khi cần custom appender hoặc bridge, dùng đúng integration mode được tài liệu Agent hỗ trợ và không tạo thêm provider độc lập. Kiểm tra agent startup logs và instrumentation settings để biết logback appender instrumentation đã được bật hay chưa.

## 8. Phát log trong active span

Log record chỉ được liên kết với trace khi tại thời điểm phát log có một OpenTelemetry span context hợp lệ. HTTP server instrumentation có thể tạo server span tự động; custom business span có thể tạo thêm boundary nghiệp vụ.

Ví dụ service phát log trong business span:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class PaymentService {

    private static final Logger log =
            LoggerFactory.getLogger(PaymentService.class);
    private final Tracer tracer;

    PaymentService(Tracer tracer) {
        this.tracer = tracer;
    }

    void authorize() {
        Span span = tracer.spanBuilder("payment.authorize")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            try {
                log.info("Starting payment authorization");
                // Call the payment provider here.
                log.info("Payment authorization completed");
            } catch (RuntimeException error) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
                log.error("Payment authorization failed", error);
                throw error;
            }
        } finally {
            span.end();
        }
    }
}
~~~

Không đưa paymentMethod, card number, token hoặc thông tin cá nhân vào log message hay attributes nếu không có policy cho phép. Ví dụ chỉ ghi mốc nghiệp vụ; các ID có thể được xử lý qua trace attributes theo policy riêng nếu thực sự cần và được phép.

Khi log được phát bên trong Scope, Logback OpenTelemetry appender có thể lấy context hiện tại và gắn Trace ID/Span ID vào LogRecord. Khi Scope đã đóng hoặc không có span hợp lệ, log vẫn được export nhưng không có trace correlation fields. Đây là hành vi bình thường đối với log ngoài request context.

## 9. Cấu hình OTLP receiver và logs pipeline trong Collector

Collector cần bật OTLP receiver cho HTTP và khai báo logs pipeline. Ví dụ cấu hình tối thiểu:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Đây là fragment minh họa cho Collector distribution có OTLP receiver và debug exporter. Trong môi trường production, thay debug exporter bằng logs backend exporter phù hợp, cấu hình TLS/authentication và đặt memory limit theo resource limits thực tế. Collector cần có logs pipeline; chỉ bật receiver mà không nối receiver vào pipeline thì logs sẽ không được xử lý.

Nếu traces cũng được gửi tới cùng Collector, khai báo traces pipeline riêng với cùng receiver:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Mỗi pipeline xử lý một signal. Có thể dùng cùng receiver và processor component trong nhiều pipeline nếu cấu hình của Collector version hỗ trợ; exporter debug ở ví dụ chỉ để quan sát khi lab.

## 10. Kiểm tra endpoint và đường đi OTLP

Với OTLP/HTTP, log exporter gửi log records tới path /v1/logs và span exporter gửi traces tới /v1/traces. Trong ví dụ embedded SDK, endpoint được khai báo đầy đủ cho từng exporter.

Nếu dùng OTEL_EXPORTER_OTLP_ENDPOINT làm endpoint gốc, SDK có thể tự thêm path signal theo exporter configuration. Nếu dùng OTEL_EXPORTER_OTLP_LOGS_ENDPOINT, kiểm tra semantics endpoint của SDK version để tránh lặp path /v1/logs. Không trộn endpoint gốc và endpoint signal-specific một cách tùy tiện.

Kiểm tra:

1. Collector đang lắng nghe OTLP/HTTP trên địa chỉ và port đúng.
2. Ứng dụng có thể truy cập Collector từ network namespace của nó.
3. Protocol exporter và receiver tương thích, ví dụ HTTP/protobuf.
4. Logs pipeline có exporter được cấu hình.
5. Không có lỗi TLS, authentication, timeout hoặc refused telemetry.
6. Collector có thể export logs tới backend đích.

Trong Docker Compose, localhost bên trong application container trỏ về chính container đó. Dùng tên service của Collector, ví dụ http://otel-collector:4318, nếu hai container cùng network.

## 11. Xác nhận log record có Trace ID và Span ID

Khi Logback appender nhận một event trong active span, Logs SDK ghi trace context vào các trường riêng của OpenTelemetry log data model. Trace ID và Span ID không chỉ là hai attributes dạng chuỗi; chúng là correlation fields của LogRecord.

Trong backend, tìm log record theo:

- service.name = checkout-api.
- Severity = INFO hoặc ERROR.
- Body chứa thông điệp của bài lab.
- Trace ID bằng Trace ID của request.
- Span ID bằng span đang active lúc log được phát.

Mở trace theo Trace ID và xác nhận span payment.authorize có thời gian bao phủ các log events. Nếu log có Trace ID nhưng không thấy trace, kiểm tra trace exporter, sampling, retention và backend routing. Nếu trace có nhưng log không có Trace ID, kiểm tra appender, active context và cách SDK nhận event.

Không assert một Trace ID cố định trong test vì mỗi request tạo ID mới. Lấy Trace ID từ SpanContext trong test hoặc từ response/trace fixture, rồi dùng giá trị đó để đối chiếu log.

## 12. Phương án MDC: enrich stdout hoặc file logs

Nếu tổ chức muốn tiếp tục dùng stdout/file và một log agent để thu thập, có thể thêm trace context vào MDC thay vì export trực tiếp LogRecord qua OTLP.

Với Java Agent, Logback MDC instrumentation có thể thêm các keys trace_id, span_id và trace_flags vào logging event. Spring Boot có thể in các keys đó bằng:

~~~properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
~~~

Khi request chạy trong active span, log line có thể xuất hiện như:

~~~text
2026-12-05T10:15:30.125 INFO trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7 trace_flags=01 PaymentService - Payment authorization completed
~~~

Giá trị trong ví dụ chỉ minh họa định dạng. Khi không có span hợp lệ, các MDC keys có thể không tồn tại hoặc rỗng. Không tự tạo Trace ID giả để lấp các trường này.

Với embedded SDK không dùng Java Agent, có thể dùng thư viện opentelemetry-logback-mdc-1.0 cùng release line instrumentation tương thích:

~~~kotlin
implementation(
    "io.opentelemetry.instrumentation:opentelemetry-logback-mdc-1.0:OTEL_INSTRUMENTATION_VERSION"
)
~~~

Thư viện này cung cấp một appender wrapper để bổ sung trace context cho logging event:

~~~xml
<appender name="CONSOLE"
          class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
        <pattern>%d %-5level trace_id=%X{trace_id} span_id=%X{span_id} %msg%n</pattern>
    </encoder>
</appender>

<appender name="OTEL_CONTEXT"
          class="io.opentelemetry.instrumentation.logback.mdc.v1_0.OpenTelemetryAppender">
    <appender-ref ref="CONSOLE"/>
</appender>

<root level="INFO">
    <appender-ref ref="OTEL_CONTEXT"/>
</root>
~~~

Wrapper này bổ sung trace context cho logging event để encoder đọc được; nó không gửi log sang OpenTelemetry Logs SDK. Trong cấu hình này root tham chiếu wrapper, wrapper tham chiếu console appender. Không tham chiếu đồng thời cả wrapper và console từ root nếu không muốn ghi cùng một event hai lần.

Với Java Agent, MDC instrumentation thêm các giá trị vào MDC copy của logging event; điều đó không nhất thiết làm cho MDC.get("trace_id") trong code ứng dụng trả về giá trị. Hãy đọc các keys qua Logback pattern/encoder như ví dụ, thay vì dựa vào việc đọc MDC thread-local từ business code.

Không nhầm class MDC appender trong package logback.mdc với class Logback OpenTelemetry log appender trong package logback.appender vì hai thành phần có nhiệm vụ khác nhau.

Nếu dùng JSON encoder, đưa trace_id, span_id và trace_flags thành các JSON fields riêng thay vì nối vào message text. Collector filelog receiver có thể parse JSON rồi chuyển trace_id và span_id vào các trường Trace ID/Span ID chuyên biệt của OpenTelemetry LogRecord. Nếu chỉ giữ chúng dưới dạng attributes, backend có thể không nhận diện được liên kết trace tự động.

## 13. Thu thập stdout/file logs bằng Collector

Khi chọn stdout/file workflow, một log agent hoặc Collector filelog receiver đọc file/stream, parse JSON và chuyển dữ liệu thành OpenTelemetry log records. Pipeline cần:

1. Đọc đúng file hoặc container log stream.
2. Parse JSON hoặc pattern text.
3. Map timestamp và severity.
4. Map service identity vào Resource attributes.
5. Chuyển trace_id và span_id thành log record trace context fields.
6. Loại bỏ fields trùng lặp hoặc không cần thiết.
7. Export log records tới backend.

Luồng này khác với Logback OTLP appender: trong stdout/file workflow, logging framework ghi log ra stream và Collector/agent đọc lại. Trong direct appender workflow, Logback chuyển event thẳng vào Logs SDK trong JVM rồi exporter gửi OTLP.

Không cấu hình đồng thời file receiver và direct OTLP appender cho cùng một output nếu backend không có quy tắc deduplication. Nếu cả hai đường đều được giữ trong giai đoạn chuyển đổi, đánh dấu source/pipeline riêng để so sánh và ngừng một đường sau khi migration hoàn tất.

## 14. Liên kết trace context không thay thế context propagation

Log appender chỉ đọc context đang có tại thời điểm log event được phát. Nó không tự truyền context qua HTTP request, executor, CompletableFuture, Reactor hay message broker.

Ví dụ một task chạy trên thread pool mà không mang context:

~~~java
executor.submit(() -> {
    log.info("Background task started");
});
~~~

Nếu context không được propagate sang task, log có thể không có Trace ID/Span ID dù task được khởi tạo từ một request có trace. Dùng instrumentation hoặc Context propagation API phù hợp với executor/reactive/message boundary; không dựa vào MDC thủ công để thay thế OpenTelemetry Context.

Với async logging, kiểm tra appender được gọi trên thread nào. Nếu Logback AsyncAppender chuyển event sang worker thread trước khi bridge đọc current context, context có thể không còn ở worker thread. Ưu tiên bảo đảm context được capture ở thời điểm tạo logging event hoặc kiểm thử đúng thứ tự appender trong cấu hình thực tế.

## 15. Sampling và log correlation

Trace sampling và log export là hai quyết định riêng:

- Logback appender có thể export log record ngay cả khi trace không được lưu bởi sampler.
- Log record có thể chứa Trace ID/Span ID nhưng trace backend không có trace tương ứng nếu trace bị head-sampled out.
- Nếu logs được giữ lâu hơn traces, một số log correlation links có thể trỏ tới trace đã hết retention.
- Nếu log sampling/filtering loại mất ERROR records, trace vẫn có thể tồn tại nhưng thiếu chi tiết chẩn đoán.

Xác định policy cho logs và traces cùng nhau. Thường giữ ERROR/WARN theo policy, áp dụng giới hạn volume cho INFO/DEBUG và chọn sampling trace theo yêu cầu điều tra. Đừng giả định trace sampling tự động giảm log volume hoặc log filter tự động thay đổi trace sampling.

## 16. Kiểm tra appender hoạt động bằng log test

Sau khi ứng dụng khởi động, tạo một request đi qua controller và PaymentService. Phát một log INFO bên trong active span, sau đó kiểm tra:

1. Console appender vẫn in log như trước.
2. OTEL appender nhận cùng event.
3. Collector debug exporter nhận log signal.
4. Log record có Resource service.name = checkout-api.
5. Log body/severity/logger name khớp event phát ra.
6. Trace ID và Span ID khớp span active tại thời điểm log.
7. Trace pipeline cũng nhận span tương ứng.

Có thể tạo thêm log ngoài request context. Log đó vẫn được export nhưng không bắt buộc có Trace ID/Span ID. Test cần phân biệt trường hợp này với lỗi appender.

## 17. Kiểm tra bằng in-memory log exporter

Trong unit/component test, có thể kiểm tra Logs SDK bằng InMemoryLogRecordExporter nếu OpenTelemetry Java SDK version đang dùng cung cấp testing exporter tương ứng. Tạo SdkLoggerProvider riêng, gắn SimpleLogRecordProcessor, phát log record và đọc lại LogRecordData để assert body, severity, Resource và trace context.

Nếu test chính Logback bridge, cần cấu hình Logback appender trong test và cài đặt OpenTelemetry instance vào appender. Test chỉ tạo LogRecordBuilder trực tiếp kiểm tra Logs SDK; nó không chứng minh Logback appender đã được nối đúng.

Với BatchLogRecordProcessor, gọi forceFlush và chờ hoàn tất trước khi assert. Không dùng sleep cố định vì thời điểm export phụ thuộc batch schedule và tải.

Một integration test với Collector test instance vẫn cần thiết để xác nhận OTLP HTTP payload, network, receiver pipeline và exporter/backend routing. In-memory exporter không kiểm tra các lớp này.

## 18. Tránh export log trùng lặp

Một log event có thể bị export nhiều lần nếu:

- Java Agent logback appender instrumentation và appender khai báo thủ công cùng gửi Logs SDK.
- Hai Logback appenders cùng forward tới hai LoggerProviders nhưng cùng endpoint.
- Ứng dụng export trực tiếp OTLP, đồng thời log agent đọc lại stdout/file có cùng event.
- Một logging bridge và một appender wrapper bị lồng hoặc gắn hai lần.

Kiểm tra log duplication bằng một message marker duy nhất trong môi trường test. Gửi đúng một event, sau đó đếm số LogRecords trong Collector/backend. Nếu có hai record, kiểm tra danh sách appenders, Agent instrumentation settings và file receiver pipeline.

Không tắt toàn bộ logging instrumentation để chữa duplicate nếu chưa xác định đường export nào đang tạo bản ghi thứ hai. Chọn một luồng chính cho mỗi source và signal.

## 19. Giới hạn payload và bảo vệ dữ liệu

Log events thường chứa nhiều nội dung hơn spans. Nếu capture toàn bộ MDC, arguments, markers, stack trace hoặc message parameters, payload có thể lớn và mang theo dữ liệu nhạy cảm.

Nguyên tắc:

- Không log password, access token, session cookie hoặc authorization header.
- Không ghi raw request/response body nếu chưa có policy và redaction.
- Chỉ capture MDC keys cần thiết.
- Giới hạn độ dài message và số lượng attributes.
- Không thêm user ID/request ID có cardinality cao vào metric dimensions; log attributes cũng cần được kiểm soát theo retention và indexing policy.
- Dùng severity phù hợp để tránh log storm ở production.
- Bảo đảm log backend có access control và retention đúng policy.

Trace ID/Span ID là identifiers phục vụ correlation, không phải credential. Tuy vậy, chúng có thể liên kết nhiều sự kiện trong cùng một user workflow, nên cần áp dụng policy truy cập và retention phù hợp.

## 20. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Console có log nhưng Collector không nhận | OTEL appender chưa install SDK hoặc LoggerProvider/exporter chưa cấu hình | Kiểm tra install(), provider, processor và endpoint |
| Collector nhận trace nhưng không nhận logs | Thiếu logs pipeline hoặc log exporter chưa gửi OTLP | Kiểm tra LoggerProvider, OTLP logs exporter và Collector pipeline |
| Log có body nhưng thiếu Trace ID | Log phát ngoài active span hoặc context không được propagate | Kiểm tra Span.current(), Scope và async boundary |
| Trace ID có trong console nhưng không có trong OTLP log | Chỉ bật MDC enrichment, chưa bật log appender | Thêm log bridge/exporter hoặc dùng filelog pipeline có mapping |
| Log có Trace ID nhưng trace không tồn tại | Trace bị sampling out hoặc hết retention | Kiểm tra sampler và trace backend retention |
| Log xuất hiện hai lần | Agent và appender/file receiver cùng export | Kiểm tra appender refs và pipeline sources |
| Log mất khi shutdown | Batch queue chưa flush hoặc process dừng quá nhanh | Flush LoggerProvider và tăng graceful shutdown window |
| Log records không có service.name | Resource không được gắn vào LoggerProvider | Dùng Resource chung cho tracer và logger providers |
| Async log thiếu context | Context mất khi chuyển executor/appender thread | Kiểm tra context propagation và async appender ordering |
| Collector refused logs | Queue/memory/backend quá tải hoặc receiver không sẵn sàng | Theo dõi refused counts, queue và exporter errors |

## 21. Checklist triển khai

1. Chọn direct OTLP log appender hoặc stdout/file + MDC enrichment; xác định một luồng chính.
2. Pin Logback appender/MDC bridge version tương thích với SDK và Logback.
3. Cấu hình LoggerProvider, LogRecordProcessor và OTLP log exporter.
4. Dùng chung Resource identity với TracerProvider.
5. Cài đặt OpenTelemetry instance vào Logback appender trước các log cần export.
6. Bảo đảm Collector có OTLP receiver và logs pipeline.
7. Phát log trong active span và kiểm tra Trace ID/Span ID trên LogRecord.
8. Kiểm tra log ngoài span, async tasks và error path.
9. Flush/close provider trong graceful shutdown.
10. Kiểm tra duplicate export, payload size, redaction và retention.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, log bridge tạo đường đi từ Logback events tới OpenTelemetry Logs SDK và OTLP. Khi log event được phát trong active span, bridge có thể gắn Trace ID/Span ID vào log record để backend liên kết hai signal. MDC enrichment là phương án khác để giữ trace context trong stdout/file logs; nó chỉ tạo correlation fields trong log output và cần Collector hoặc log agent thu thập riêng. Chọn đúng cơ chế, dùng chung Resource, bảo toàn OpenTelemetry Context và kiểm tra logs pipeline giúp điều tra request xuyên dịch vụ bằng cả traces lẫn logs.

## Tài liệu tham khảo

- [OpenTelemetry Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Logback appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-appender-1.0/library)
- [OpenTelemetry Logback MDC instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-mdc-1.0/library)
- [OpenTelemetry Java Agent logger MDC instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/logger-mdc-instrumentation.md)
