# Khởi tạo SDK thủ công cho một ứng dụng Java độc lập

OpenTelemetry Java SDK có thể được khởi tạo trực tiếp trong một ứng dụng Java mà không cần Java agent hoặc Spring Boot starter. Ứng dụng tự tạo Resource, TracerProvider, MeterProvider, LoggerProvider, exporters, processors, readers và propagators; sau đó inject đối tượng OpenTelemetry vào các lớp nghiệp vụ. Cách này phù hợp với ứng dụng command-line, batch worker, scheduler hoặc service nhỏ cần kiểm soát rõ vòng đời telemetry.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot thu thập traces, metrics và logs có ngữ cảnh thống nhất rồi export qua OTLP đến Collector. Bài thực hành này xây dựng một chương trình Java độc lập: khai báo dependencies bằng BOM, khởi tạo SDK thủ công, tạo span/counter/histogram/log record, truyền context, đóng SDK đúng cách và kiểm tra dữ liệu ở Collector.

## 1. Mục tiêu và kiến trúc lab

Sau bài thực hành, bạn có thể:

- Phân biệt OpenTelemetry API với SDK implementation.
- Tạo Resource mô tả service.
- Khởi tạo TracerProvider, MeterProvider và LoggerProvider.
- Cấu hình OTLP exporters cho traces, metrics và logs.
- Đăng ký BatchSpanProcessor, PeriodicMetricReader và BatchLogRecordProcessor.
- Cấu hình W3C Trace Context và Baggage propagators.
- Ghi span, counter, histogram và log record trong cùng context.
- Flush/shutdown các provider khi ứng dụng kết thúc.
- Kiểm tra telemetry đã đến Collector.

Luồng dữ liệu:

```mermaid
flowchart TD
    A[Standalone Java main] --> B[OpenTelemetrySdk]
    B --> C[TracerProvider]
    B --> D[MeterProvider]
    B --> E[LoggerProvider]
    C --> F[BatchSpanProcessor]
    D --> G[PeriodicMetricReader]
    E --> H[BatchLogRecordProcessor]
    F --> I[OTLP gRPC exporters]
    G --> I
    H --> I
    I --> J[OpenTelemetry Collector]
    J --> K[Trace backend]
    J --> L[Metrics backend]
    J --> M[Logs backend]
    K --> N[Query / dashboard]
    L --> N
    M --> N
```

Trong lab, Java process tự khởi tạo SDK và gửi cả ba signals qua OTLP/gRPC đến Collector ở localhost. Không cần Java agent. Nếu sau này triển khai trên Spring Boot, cùng phần bootstrap có thể được quản lý bởi một Spring bean và inject vào các service.

## 2. Điều kiện chuẩn bị

Chuẩn bị:

- JDK 17 trở lên cho ví dụ này; nếu dự án dùng baseline khác, đối chiếu compatibility của OpenTelemetry Java SDK và exporter.
- Maven 3.8+ hoặc một công cụ build tương đương.
- OpenTelemetry Collector có OTLP receiver và exporter dùng trong lab.
- Port gRPC OTLP, mặc định minh họa là `4317`, có thể truy cập từ Java process.
- IDE hoặc terminal để chạy chương trình.

Xác nhận runtime thực tế:

```bash
java -version
mvn -version
```

Không dùng version JDK của IDE làm bằng chứng nếu ứng dụng được chạy bằng một JDK khác trong terminal/container.

## 3. Tạo project Maven và quản lý version bằng BOM

Tạo project với cấu trúc:

```text
otel-standalone/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── otel/
                        └── StandaloneApp.java
```

Khai báo OpenTelemetry BOM để giữ API, SDK và exporter cùng release line:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>otel-standalone</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <otel.version>1.x.y</otel.version>
    </properties>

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
            <artifactId>opentelemetry-sdk-logs</artifactId>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-exporter-otlp</artifactId>
        </dependency>
    </dependencies>
</project>
```

`1.x.y` là placeholder. Thay cả hai chỗ bằng một release OpenTelemetry Java đã được dự án chọn và kiểm thử; không dùng version giả định trong build thực tế. Dùng cùng BOM để tránh API, SDK, logs SDK và exporter bị resolve về các version không tương thích.

Nếu ứng dụng chỉ cần traces và metrics, có thể bỏ logs SDK và phần logs exporter tương ứng. Bài thực hành này cấu hình đủ ba signals để thể hiện cách chúng chia sẻ Resource và trace context.

Kiểm tra dependency resolution sau khi chọn version:

```bash
mvn dependency:tree
```

Đảm bảo không có nhiều release line OpenTelemetry bị kéo vào bởi một dependency khác. Java agent, nếu được dùng ở môi trường khác, là artifact riêng và không được BOM này tự động quản lý.

## 4. Khởi tạo Resource dùng chung

Resource mô tả thực thể phát telemetry. Resource attributes được gắn vào telemetry của provider tương ứng, ví dụ service name, service version và environment.

Tạo Resource trước khi tạo các providers:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "standalone-worker",
        AttributeKey.stringKey("service.version"), "1.0.0",
        AttributeKey.stringKey("deployment.environment.name"), "local"
    ))
);
```

Trong ví dụ, `service.name` định danh service trong backend. Dùng tên ổn định giữa các lần chạy cùng một service; không đưa process ID, request ID hoặc tên người dùng vào service name. Có thể đọc service name/version/environment từ environment variables hoặc application configuration thay vì hard-code.

Resource không phải span attribute. Resource mô tả process/service phát telemetry; span attributes mô tả một operation cụ thể. Không gắn dữ liệu request thay đổi theo từng lần gọi vào Resource.

## 5. Cấu hình OTLP exporters

Mỗi signal có exporter riêng. Với lab local, dùng OTLP/gRPC endpoint:

```text
http://localhost:4317
```

Các exporter Java tương ứng:

- `OtlpGrpcSpanExporter` cho traces.
- `OtlpGrpcMetricExporter` cho metrics.
- `OtlpGrpcLogRecordExporter` cho logs.

Ví dụ:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;

String endpoint = System.getenv().getOrDefault(
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "http://localhost:4317"
);

OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint(endpoint)
    .build();

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint(endpoint)
    .build();

OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint(endpoint)
    .build();
```

Đây là endpoint gRPC, không thêm HTTP paths như `/v1/traces`. Nếu dùng OTLP/HTTP, chọn HTTP exporter phù hợp và endpoint/port HTTP receiver; không đổi mỗi port mà giữ nguyên gRPC exporter.

Trong production, cấu hình TLS, authentication headers, timeout và proxy theo môi trường. Không tắt certificate verification để khắc phục lỗi kết nối. Nếu traces, metrics và logs cần endpoint riêng, cấu hình từng exporter riêng thay vì dùng một biến endpoint chung.

## 6. Tạo TracerProvider và BatchSpanProcessor

TracerProvider quản lý tracer, sampler và span processors. BatchSpanProcessor gom spans đã kết thúc thành batch rồi gửi qua exporter, giúp tránh network I/O trực tiếp trong request path.

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(
        Sampler.parentBased(Sampler.traceIdRatioBased(1.0))
    )
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build()
    )
    .build();
```

Sampler trong lab dùng tỷ lệ 1.0 để dễ quan sát mọi trace trong workload nhỏ. Không mặc định giữ 100% traces ở production. Chọn sampling policy theo lưu lượng, ngân sách lưu trữ, yêu cầu điều tra và quyết định parent trace.

Parent-based sampler giữ quyết định sampling của parent context cho spans con. Điều này giúp các service downstream có hành vi nhất quán khi trace context được propagate đúng.

## 7. Tạo MeterProvider và PeriodicMetricReader

MeterProvider quản lý instruments và aggregation. PeriodicMetricReader thu thập metrics theo chu kỳ rồi gọi metric exporter.

```java
import java.time.Duration;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(15))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();
```

Reader interval 15 giây có nghĩa SDK collection/export được lên lịch theo chu kỳ đó; nó không bảo đảm dashboard cập nhật đúng mỗi 15 giây vì còn batch/export/network/backend indexing. Đối với Prometheus pull, scrape interval do scraper điều khiển và là mô hình khác.

Nếu quên gọi `registerMetricReader(metricReader)`, instruments vẫn có thể được tạo và ghi trong process nhưng không được reader này thu thập/export.

## 8. Tạo LoggerProvider và BatchLogRecordProcessor

Logs SDK cung cấp LoggerProvider và log record processors để ứng dụng phát log records qua OpenTelemetry Logs API.

```java
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build()
    )
    .build();
```

Nếu ứng dụng đã dùng Logback/Log4j2, có thể chọn một logging bridge/appender tương thích để gửi log records. Tránh gửi cùng một event qua cả appender OTLP và một đường stdout/filelog mà không có chủ đích, vì backend có thể nhận duplicate.

Không ghi password, access token, cookie, raw request body hoặc thông tin cá nhân vào log record. Log record và trace có thể được lưu ở nhiều backend/retention khác nhau; cần áp dụng data minimization từ nguồn.

## 9. Ghép providers thành OpenTelemetrySdk

Sau khi tạo các providers, ghép chúng vào một SDK instance và cấu hình propagators:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator propagator = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance()
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(ContextPropagators.create(propagator))
    .build();
```

Trong lab, giữ SDK instance và inject `OpenTelemetry` vào lớp cần instrument. Cách này làm dependency rõ ràng và thuận tiện cho test. Chỉ đăng ký global instance khi thư viện bên thứ ba cần `GlobalOpenTelemetry`; global registration chỉ nên thực hiện một lần trong process và không nên trộn nhiều SDK instances không có ownership rõ.

## 10. Tạo Tracer, Meter và Logger

Sau khi SDK được khởi tạo, lấy API objects với instrumentation scope có tên ổn định:

```java
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.logs.Logger;

Tracer tracer = openTelemetry.getTracer(
    "com.example.otel.standalone",
    "1.0.0"
);

Meter meter = openTelemetry.getMeter(
    "com.example.otel.standalone",
    "1.0.0"
);

Logger logger = openTelemetry.getLogsBridge().get(
    "com.example.otel.standalone",
    "1.0.0"
);
```

Instrumentation scope name thường là tên package hoặc thư viện tạo telemetry. Version scope mô tả version instrumentation; nó khác với `service.version` của Resource.

## 11. Khai báo instruments trước khi chạy workload

Tạo counter và histogram một lần, sau đó tái sử dụng:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.DoubleHistogram;

AttributeKey<String> jobTypeKey = AttributeKey.stringKey("job.type");
AttributeKey<String> resultKey = AttributeKey.stringKey("job.result");

Attributes successAttributes = Attributes.of(
    jobTypeKey, "reconcile",
    resultKey, "success"
);

LongCounter jobsProcessed = meter.counterBuilder("jobs.processed")
    .setDescription("Số job đã xử lý")
    .build();

DoubleHistogram jobDuration = meter.histogramBuilder("job.duration")
    .setDescription("Thời lượng xử lý job")
    .setUnit("s")
    .build();
```

Attribute values nên có cardinality thấp và ổn định. Không dùng job ID, user ID, request ID hoặc trace ID làm metric dimensions. Nếu cần liên kết metric measurement với trace, ghi measurement khi span đang current và dùng exemplar nếu SDK/backend hỗ trợ.

## 12. Thực hiện một operation có traces, metrics và logs

Ví dụ dưới đây tạo span, ghi counter/histogram và phát log record trong cùng Scope. Khi log record được tạo trong current context, SDK có thể gắn trace/span context để backend liên kết log với trace.

```java
import java.util.concurrent.ThreadLocalRandom;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.api.logs.Severity;

void processJob() {
    long startedAt = System.nanoTime();
    Span span = tracer.spanBuilder("job.reconcile")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("job.type", "reconcile");
        try {
            // Thay bằng thao tác nghiệp vụ thực tế của ứng dụng.
            performWork();

            jobsProcessed.add(1, successAttributes);
            logger.logRecordBuilder()
                .setSeverity(Severity.INFO)
                .setBody("Job reconciliation completed")
                .emit();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Job processing failed");
            logger.logRecordBuilder()
                .setSeverity(Severity.ERROR)
                .setBody("Job reconciliation failed")
                .emit();
            throw error;
        } finally {
            double seconds = (System.nanoTime() - startedAt) / 1_000_000_000.0;
            jobDuration.record(
                seconds,
                Attributes.of(jobTypeKey, "reconcile")
            );
        }
    } finally {
        span.end();
    }
}

void performWork() {
    // Giả lập một công việc ngắn trong lab.
    try {
        Thread.sleep(ThreadLocalRandom.current().nextInt(20, 80));
    } catch (InterruptedException error) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Job interrupted", error);
    }
}
```

Đây là đoạn minh họa đặt trong một class có các fields `tracer`, `logger`, `jobsProcessed`, `jobDuration` và `successAttributes`. Histogram được ghi trong inner `finally` khi span vẫn là current; Scope chỉ được đóng sau đó nên SDK có thể lấy trace context cho exemplar nếu filter/aggregation hỗ trợ. Counter chỉ tăng khi job thành công, còn histogram ghi thời lượng cho cả success và failure.

Không gọi network exporter trực tiếp trong span hoặc request path. Batch processors và metric reader đảm nhiệm việc gửi dữ liệu bất đồng bộ theo cấu hình SDK.

## 13. Propagation: kiểm tra inject và extract context

Propagators được cấu hình trong SDK ở bước 9. Với HTTP client tùy chỉnh chưa được auto-instrument, inject context vào headers trước khi gửi:

```java
Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

TextMapSetter<Map<String, String>> setter =
    (carrier, key, value) -> carrier.put(key, value);

propagator.inject(Context.current(), headers, setter);
```

Ở phía nhận, extract headers rồi dùng context làm parent khi tạo span:

```java
TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

Context parent = propagator.extract(Context.root(), headers, getter);
Span serverSpan = tracer.spanBuilder("remote.operation")
    .setParent(parent)
    .setSpanKind(SpanKind.SERVER)
    .startSpan();
```

Đây là ví dụ carrier trong bộ nhớ để kiểm tra propagator. HTTP header names không phân biệt chữ hoa/thường; với transport thật, dùng carrier/interceptor phù hợp và kiểm tra proxy có forward headers không. Nếu HTTP client/server đã được auto-instrument, không thêm inject/extract thủ công trùng lặp.

## 14. Hoàn thiện lớp bootstrap và shutdown

Provider, reader và exporter có thread/background resources. Ứng dụng cần shutdown chúng khi process kết thúc để các batch đang chờ được flush theo khả năng của SDK.

Một cách tổ chức là giữ các providers trong một runtime object:

```java
public final class TelemetryRuntime implements AutoCloseable {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final SdkLoggerProvider loggerProvider;
    private final OpenTelemetrySdk openTelemetry;

    public TelemetryRuntime(
            SdkTracerProvider tracerProvider,
            SdkMeterProvider meterProvider,
            SdkLoggerProvider loggerProvider,
            OpenTelemetrySdk openTelemetry) {
        this.tracerProvider = tracerProvider;
        this.meterProvider = meterProvider;
        this.loggerProvider = loggerProvider;
        this.openTelemetry = openTelemetry;
    }

    public OpenTelemetry getOpenTelemetry() {
        return openTelemetry;
    }

    @Override
    public void close() {
        loggerProvider.close();
        meterProvider.close();
        tracerProvider.close();
    }
}
```

Trong ví dụ, đóng từng provider để lifecycle ownership được thể hiện rõ. Kiểm tra API của release đang dùng và gọi shutdown/close đúng theo contract của SDK. Không đóng provider sau mỗi operation; provider sống trong suốt application lifecycle.

Đăng ký shutdown hook:

```java
TelemetryRuntime telemetry = createTelemetryRuntime();
Runtime.getRuntime().addShutdownHook(
    new Thread(telemetry::close, "otel-shutdown")
);
```

Nếu ứng dụng có shutdown coordinator riêng, tích hợp vào lifecycle đó thay vì tạo nhiều shutdown hooks. Với Spring Boot, quản lý runtime object bằng singleton bean và đóng khi ApplicationContext dừng.

## 15. Collector cấu hình cho lab local

Java process cần một Collector có OTLP/gRPC receiver. Ví dụ config tối giản dùng debug exporter để quan sát dữ liệu trong terminal:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      exporters: [debug]
    logs:
      receivers: [otlp]
      exporters: [debug]
```

Config này chỉ dành cho lab local và cần một Collector distribution có OTLP receiver cùng debug exporter. Validate bằng đúng binary/version đang chạy. Debug exporter có thể in attributes/log bodies nhạy cảm; không dùng detailed verbosity với production data.

Đảm bảo Collector đang lắng nghe port `4317` và Java process truy cập được `localhost:4317`. Nếu Java chạy trong container khác, `localhost` trỏ về chính container Java; hãy dùng hostname/service name của Collector.

## 16. Viết main class và chạy lab

Main class thực hiện theo thứ tự:

1. Tạo Resource.
2. Tạo ba OTLP exporters.
3. Tạo TracerProvider, MeterProvider, LoggerProvider.
4. Tạo OpenTelemetrySdk và propagators.
5. Lấy Tracer, Meter, Logger.
6. Tạo instruments.
7. Chạy một số operations.
8. Đóng providers trước khi process thoát.

Khung main:

```java
public final class StandaloneApp {
    public static void main(String[] args) throws Exception {
        TelemetryRuntime telemetry = createTelemetryRuntime();
        Runtime.getRuntime().addShutdownHook(
            new Thread(telemetry::close, "otel-shutdown")
        );

        OpenTelemetry openTelemetry = telemetry.getOpenTelemetry();
        // Khởi tạo lớp nghiệp vụ bằng openTelemetry rồi chạy workload.
        runJobs(openTelemetry);
    }
}
```

Tổ chức các đoạn bootstrap ở trên thành method/factory trong cùng project. Sau đó chạy Collector trước và khởi động ứng dụng:

```bash
mvn compile exec:java -Dexec.mainClass="com.example.otel.StandaloneApp"
```

Lệnh giả định project đã cấu hình Maven Exec Plugin hoặc môi trường IDE có main class tương ứng. Nếu chưa khai báo plugin, có thể chạy main class từ IDE hoặc thêm plugin version đã được dự án pin.

## 17. Xác minh ba signals tại Collector

Khi ứng dụng chạy, Collector debug output nên có dữ liệu cho từng signal:

| Signal | Dấu hiệu cần thấy | Điều cần kiểm tra |
|---|---|---|
| Traces | Span `job.reconcile`, trace ID, span ID, Resource | Span đã end và BatchSpanProcessor đã flush |
| Metrics | `jobs.processed`, `job.duration` có datapoints | MetricReader đã đăng ký và đến kỳ collection |
| Logs | Log body `Job reconciliation completed` và severity INFO | LoggerProvider và BatchLogRecordProcessor đã được tạo |

Kiểm tra Resource có `service.name=standalone-worker` và instrumentation scope như mong đợi. Với log correlation, xác nhận log record được tạo khi span còn current và backend/Collector giữ trace context fields.

Metric periodic reader có thể cần chờ qua một chu kỳ export. Khi test kết thúc quá nhanh, hãy cho workload chạy đủ lâu hoặc gọi flush/shutdown theo API SDK để dữ liệu đang chờ được xử lý.

## 18. Kiểm thử các tình huống lỗi

Sau khi happy path hoạt động, thử từng tình huống:

| Thử nghiệm | Kết quả mong đợi |
|---|---|
| Dừng Collector trước khi chạy app | Exporter báo lỗi/retry; ứng dụng nghiệp vụ vẫn xử lý theo policy |
| Đổi endpoint sang port không lắng nghe | Không có dữ liệu đến Collector; exporter logs chỉ ra transport failure |
| Bỏ đăng ký MetricReader | Counter/histogram không được reader này export |
| Không gọi `span.end()` | Span có thể chưa được processor export |
| Đặt sampler always-off | Trace không được export theo sampler; metrics/logs vẫn có thể hoạt động |
| Ném RuntimeException trong operation | Span có status ERROR và exception event; error log được phát |
| Kết thúc process ngay sau record | Có nguy cơ mất batch chưa flush nếu shutdown không được thực hiện đúng |
| Tạo hai provider độc lập | Telemetry có thể đi đến hai đường export hoặc một provider không có reader |

Chỉ thay một điều kiện mỗi lần để quan sát rõ boundary bị ảnh hưởng. Không dùng lỗi kết nối để kiểm thử trên production Collector.

## 19. Những lỗi khởi tạo thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có traces | Span chưa end, sampler loại trace hoặc span processor thiếu | Kiểm tra lifecycle, sampler và BatchSpanProcessor |
| Không có metrics | MetricReader chưa đăng ký hoặc provider khác được dùng | Kiểm tra MeterProvider ownership và reader |
| Không có logs | LoggerProvider/processor/exporter chưa cấu hình | Kiểm tra Logs SDK dependency và pipeline logs |
| Không kết nối Collector | Sai endpoint, port, protocol hoặc TLS | Xác minh gRPC 4317 và receiver thực tế |
| Lỗi class/method khi chạy | API, SDK và exporter version skew | Dùng BOM và kiểm tra dependency tree |
| Dữ liệu đến trễ | Batch processor/periodic reader/index delay | Kiểm tra interval, flush và backend ingestion |
| Duplicate spans | Manual instrumentation trùng auto-instrumentation | Chọn một owner cho từng boundary |
| Log không có trace context | Log phát ngoài Scope hoặc bridge không lấy current context | Phát log khi span current và kiểm tra bridge |
| Metric có series nhưng không tăng | Code không gọi add/record hoặc query sai temporality | Kiểm tra call site và query |
| Shutdown mất dữ liệu | Provider bị dừng quá sớm hoặc không đóng đúng | Đóng providers theo lifecycle và kiểm tra flush |

## 20. Đưa bootstrap vào ứng dụng Spring Boot

Mặc dù lab dùng Java main độc lập, cùng mô hình có thể áp dụng cho Spring Boot:

- Tạo một bean singleton quản lý OpenTelemetry SDK/runtime.
- Tạo providers/exporters một lần khi ApplicationContext khởi động.
- Inject `OpenTelemetry`, `Tracer`, `Meter` hoặc `Logger` vào service cần dùng.
- Quản lý shutdown bằng `@PreDestroy` hoặc lifecycle bean phù hợp.
- Để cấu hình endpoint, Resource và sampling đến từ application properties/environment.
- Nếu đã có Java agent hoặc starter tạo provider, xác định rõ ownership trước khi tự tạo provider khác.

Không tạo SDK trong controller, service request-scoped hoặc mỗi lần chạy job. SDK/provider là tài nguyên cấp process, không phải tài nguyên cấp request.

## 21. Checklist hoàn thành lab

- [ ] JDK runtime và Maven version đã được xác nhận.
- [ ] OpenTelemetry BOM được pin bằng version đã chọn.
- [ ] API, SDK, Logs SDK và OTLP exporter dependencies được resolve nhất quán.
- [ ] Resource có service name/version/environment.
- [ ] TracerProvider có sampler và BatchSpanProcessor.
- [ ] MeterProvider có PeriodicMetricReader và exporter.
- [ ] LoggerProvider có BatchLogRecordProcessor và exporter.
- [ ] OpenTelemetrySdk ghép đủ providers và W3C propagators.
- [ ] Tracer, Meter và Logger được tạo một lần và tái sử dụng.
- [ ] Operation ghi span, counter, histogram và log record.
- [ ] Collector nhận được traces, metrics và logs.
- [ ] Provider được đóng theo application lifecycle.
- [ ] Không có secrets/PII hoặc metric dimensions cardinality cao.
- [ ] Đã thử ít nhất một tình huống lỗi exporter và một tình huống sampling.

## 22. Những điểm cần ghi nhớ

- API định nghĩa cách ứng dụng tạo telemetry; SDK cung cấp providers, processors, readers và exporters.
- Khởi tạo Resource trước để gắn service identity thống nhất vào từng signal.
- TracerProvider cần sampler và span processor; MeterProvider cần metric reader; LoggerProvider cần log record processor.
- OTLP exporter riêng cho traces, metrics và logs phải được gắn vào đúng provider.
- PeriodicMetricReader export theo chu kỳ; không mong metrics xuất ngay tại lệnh record.
- Dùng W3C Trace Context/Baggage propagators để truyền context qua giao thức.
- Ghi logs khi span đang current để hỗ trợ trace/log correlation.
- Tạo instruments/providers một lần ở cấp process và inject vào code nghiệp vụ.
- Dùng BOM để đồng bộ API, SDK, Logs SDK và exporter.
- Đóng providers khi process shutdown để xử lý dữ liệu đang chờ theo lifecycle của SDK.
- Kiểm tra end-to-end ở Collector cho cả ba signals; một trace thành công không chứng minh metrics và logs cũng hoạt động.
