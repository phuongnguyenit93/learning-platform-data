# SdkTracerProvider, SdkMeterProvider và SdkLoggerProvider

Trong OpenTelemetry Java, ba SDK provider quản lý ba loại telemetry chính: traces, metrics và logs. `SdkTracerProvider` tạo và xử lý spans; `SdkMeterProvider` quản lý instrument, phép tổng hợp và việc đọc metrics; `SdkLoggerProvider` tiếp nhận log records và chuyển chúng qua processor đến exporter. Cấu hình đúng ba provider giúp ứng dụng Java/Spring Boot phát ra telemetry có cùng danh tính dịch vụ và có vòng đời rõ ràng.

Bài học này thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tập trung vào trách nhiệm, cách khởi tạo và quản lý vòng đời của từng provider. Nội dung đi từ quan hệ giữa API và SDK đến Resource, sampler, processors, metric readers, OTLP exporters, tích hợp Spring và shutdown an toàn.

## 1. Provider là điểm quản lý của từng tín hiệu

OpenTelemetry API định nghĩa các giao diện mà mã ứng dụng sử dụng. SDK cung cấp phần triển khai thực tế cho những giao diện đó. Trong Java, `OpenTelemetrySdk` kết hợp các provider và cung cấp một đối tượng `OpenTelemetry` thống nhất để thư viện lấy tracer, meter và logger.

```mermaid
flowchart TD
    A[Application and instrumentation] --> B[OpenTelemetry API]
    B --> C[OpenTelemetrySdk]
    C --> D[SdkTracerProvider]
    C --> E[SdkMeterProvider]
    C --> F[SdkLoggerProvider]
    D --> G[Sampler and SpanProcessors]
    G --> H[Span Exporter]
    E --> I[Views and MetricReaders]
    I --> J[Metric Exporter]
    F --> K[LogRecordProcessors]
    K --> L[Log Exporter]
    H --> M[OpenTelemetry Collector]
    J --> M
    L --> M
```

Ba provider thường dùng chung một `Resource`, nhưng mỗi provider có cấu hình xử lý riêng. Tracer provider cần sampler và span processors; meter provider cần metric readers và views; logger provider cần log record processors. Cấu hình exporter cho một tín hiệu không tự động cấu hình hai tín hiệu còn lại.

| Provider | Đầu vào | Thành phần quản lý | Đầu ra |
|---|---|---|---|
| `SdkTracerProvider` | Span được tạo qua `Tracer` | Sampler, span limits, `SpanProcessor`, Resource | Span exporter |
| `SdkMeterProvider` | Measurements từ metric instruments | `View`, aggregation, cardinality limits, `MetricReader`, Resource | Metric exporter thông qua reader |
| `SdkLoggerProvider` | Log records từ OpenTelemetry Logs API | Log limits, `LogRecordProcessor`, Resource | Log record exporter |

Nếu ứng dụng chỉ có OpenTelemetry API mà chưa cài hoặc chưa khởi tạo SDK provider, các API có thể hoạt động ở chế độ no-op: mã ứng dụng vẫn gọi được tracer hoặc meter nhưng không có dữ liệu được xử lý và xuất như mong đợi. Vì vậy, cần xác định rõ ai khởi tạo SDK trước khi bật instrumentation.

## 2. Resource dùng chung cho ba provider

`Resource` mô tả service và instance phát ra telemetry. Resource nên được xác định một lần khi khởi tạo và truyền vào cả ba provider để traces, metrics và logs có thể được nhóm theo cùng `service.name`, `service.version` và môi trường triển khai.

Ví dụ Resource cho một dịch vụ Spring Boot:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.8.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);
```

`service.name` nên ổn định giữa các replica. Metadata thay đổi theo từng request như `request.id` hoặc `order.id` thuộc span/log attributes khi cần điều tra; không đưa chúng vào Resource. Nếu detector môi trường bổ sung host, container hoặc Kubernetes metadata, hãy kiểm soát thứ tự merge và dùng cùng Resource cuối cùng cho các provider.

## 3. Khởi tạo SdkTracerProvider

`SdkTracerProvider` là nơi quản lý việc tạo và xử lý spans trong một tiến trình. Khi mã ứng dụng gọi `tracer.spanBuilder(...).startSpan()`, provider áp dụng sampler và các giới hạn cấu hình; khi span kết thúc, các `SpanProcessor` nhận span để xử lý hoặc chuyển đến exporter.

### 3.1. Thành phần chính

- **Resource:** xác định service và instance phát ra spans.
- **Sampler:** quyết định span mới có được ghi lại và xuất hay không. Sampler parent-based thường giúp service con tôn trọng quyết định sampling từ context cha.
- **SpanProcessor:** nhận thông báo span bắt đầu/kết thúc và xử lý span. `BatchSpanProcessor` gom spans vào hàng đợi và export theo batch; `SimpleSpanProcessor` gửi ngay khi span kết thúc, thường phù hợp với thử nghiệm.
- **Span limits:** giới hạn số lượng attributes, events, links hoặc độ dài giá trị để tránh một span chiếm quá nhiều tài nguyên.
- **Span exporter:** chuyển spans đến Collector hoặc backend theo giao thức đã chọn, thường là OTLP.

### 3.2. Cấu hình tracer provider

Ví dụ cấu hình OTLP/gRPC exporter với batch processor:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
    .setScheduleDelay(Duration.ofSeconds(5))
    .setMaxQueueSize(2048)
    .setMaxExportBatchSize(512)
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
    .addSpanProcessor(spanProcessor)
    .build();
```

Tỉ lệ `0.10` chỉ là ví dụ head sampling cho trace gốc. Chọn tỷ lệ dựa trên lưu lượng và mục tiêu điều tra; trong hệ thống nhiều service, parent-based sampling giúp spans con tuân theo quyết định từ trace context. Nếu Collector dùng tail sampling, SDK phải gửi đủ trace để Collector có dữ liệu quyết định.

Batch processor giúp giảm tác động mạng lên request, nhưng hàng đợi có giới hạn. Nếu tốc độ tạo spans cao hơn tốc độ export trong thời gian dài, queue có thể đầy và spans bị loại bỏ. Tăng queue chỉ trì hoãn tình trạng quá tải nếu Collector hoặc backend không xử lý kịp. Cần theo dõi lỗi export, dữ liệu bị drop và tải của Collector.

### 3.3. Sử dụng tracer

Sau khi provider được gắn vào `OpenTelemetrySdk`, mã ứng dụng lấy tracer từ facade:

```java
Tracer tracer = openTelemetry.getTracer("com.example.checkout");

Span span = tracer.spanBuilder("checkout.validate").startSpan();
try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Order validation failed");
    throw error;
} finally {
    span.end();
}
```

`makeCurrent()` đặt span vào context trong phạm vi `Scope`; instrumentation chạy bên trong có thể tạo span con. `Scope` được đóng tự động bởi try-with-resources và span phải được kết thúc trong `finally`. Nên tạo spans ở ranh giới nghiệp vụ có ý nghĩa, tránh instrument mọi hàm nhỏ.

## 4. Khởi tạo SdkMeterProvider

`SdkMeterProvider` quản lý metric instruments và cách measurements được tổng hợp, đọc và export. Khác với span thường được xử lý khi kết thúc, metrics thường được tổng hợp theo chu kỳ hoặc theo cơ chế reader tương ứng.

### 4.1. Thành phần chính

- **Resource:** định danh service/instance phát ra metrics.
- **Meter và instruments:** counter, up-down counter, histogram và observable instruments ghi nhận measurements.
- **View:** điều chỉnh aggregation hoặc tập thuộc tính được giữ lại cho một instrument.
- **Aggregation:** chuyển measurements thành dữ liệu tổng hợp như sum, count, histogram buckets hoặc last value.
- **MetricReader:** thu thập dữ liệu đã tổng hợp để export. `PeriodicMetricReader` đọc theo chu kỳ; reader khác có thể dùng cơ chế pull hoặc tích hợp đặc thù.
- **Cardinality limit:** giới hạn số lượng chuỗi thời gian được tạo ra bởi các tổ hợp thuộc tính.

### 4.2. Cấu hình meter provider

Ví dụ dùng OTLP metric exporter và `PeriodicMetricReader`:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();
```

Chu kỳ 30 giây là giá trị minh họa. Chu kỳ ngắn giúp dashboard cập nhật nhanh nhưng tăng số lần export và tải; chu kỳ dài giảm tải nhưng làm dữ liệu chậm cập nhật. Có thể đăng ký nhiều reader nếu cần nhiều pipeline export, nhưng phải cân nhắc chi phí và tránh gửi trùng dữ liệu ngoài ý muốn.

### 4.3. Dùng View để kiểm soát aggregation và cardinality

Một instrument có thể ghi nhiều thuộc tính, nhưng không phải thuộc tính nào cũng cần trở thành dimension của metric. View giúp xác định aggregation và tập thuộc tính cần giữ. Ví dụ, metric số request có thể giữ method và outcome, trong khi loại bỏ request ID hoặc user ID.

```java
SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerView(
        InstrumentSelector.builder()
            .setName("http.server.request.duration")
            .build(),
        View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram(
                List.of(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5)
            ))
            .build()
    )
    .registerMetricReader(metricReader)
    .build();
```

Đây là ví dụ minh họa cách gắn View vào instrument theo tên; histogram boundaries phải được chọn theo phân bố và mục tiêu phân tích thực tế. Khi cần loại bỏ hoặc giữ lại các attribute keys, cấu hình attribute filter tương ứng của phiên bản SDK đang dùng. Không dùng ID có giá trị gần như duy nhất cho mỗi request làm metric attribute vì cardinality cao làm tăng bộ nhớ, lưu trữ và chi phí truy vấn.

### 4.4. Ghi measurements

```java
Meter meter = openTelemetry.getMeter("com.example.checkout");

LongCounter completedOrders = meter.counterBuilder("business.orders.completed")
    .setDescription("Số đơn hàng hoàn tất")
    .setUnit("{order}")
    .build();

completedOrders.add(1, Attributes.of(
    AttributeKey.stringKey("channel"), "web",
    AttributeKey.stringKey("outcome"), "success"
));
```

Metric attributes nên có tập giá trị hữu hạn và ổn định. Những thông tin cần truy vấn ở mức một request hoặc đơn hàng phù hợp hơn với traces/logs có chính sách bảo vệ dữ liệu.

## 5. Khởi tạo SdkLoggerProvider

`SdkLoggerProvider` quản lý OpenTelemetry Logs API và pipeline xử lý log records. Ứng dụng có thể tạo log record qua logger của OpenTelemetry hoặc kết nối logging framework như SLF4J/Logback bằng bridge/appender tương thích. Log record có thể mang severity, body, attributes, timestamp và trace context để liên kết với spans.

### 5.1. Thành phần chính

- **Resource:** xác định service và instance phát ra logs.
- **Logger:** đại diện cho instrumentation scope tạo log records.
- **LogRecordProcessor:** nhận log record và chuyển đến exporter. `BatchLogRecordProcessor` gom records để export theo lô.
- **Log limits:** giới hạn số lượng attributes hoặc kích thước dữ liệu của log record.
- **Log exporter:** gửi logs đến Collector/backend, thường qua OTLP.

Không phải mọi logging framework tự động gửi logs qua `SdkLoggerProvider`. Cần cấu hình đúng bridge hoặc appender; nếu Collector đã thu stdout trong khi ứng dụng cũng export cùng log qua OTLP, backend có thể nhận bản ghi trùng lặp.

### 5.2. Cấu hình logger provider

```java
OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

BatchLogRecordProcessor logProcessor = BatchLogRecordProcessor.builder(logExporter)
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(logProcessor)
    .build();
```

Kích thước queue, batch và thời gian chờ cần phù hợp với lưu lượng log. Log thường có tốc độ cao; hãy tránh ghi toàn bộ request/response payload hoặc stack trace lặp lại khi không cần thiết. Lọc secret và dữ liệu cá nhân trước khi export.

### 5.3. Liên kết logs với traces

Khi log record được tạo trong context có span hiện hành và logging integration truyền context đúng cách, record có thể mang `trace_id` và `span_id`. Điều này cho phép đi từ log lỗi đến trace liên quan. Nếu log được ghi ở thread không có context hoặc bridge không tích hợp với OpenTelemetry Context, correlation có thể bị thiếu.

## 6. Kết hợp ba provider trong OpenTelemetrySdk

Ứng dụng thường tạo một `Resource`, cấu hình từng provider, sau đó gắn cả ba vào một `OpenTelemetrySdk`. Ví dụ sau minh họa cấu trúc tổng thể với OTLP/gRPC:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;

import java.time.Duration;

public final class TelemetryFactory {
    public static OpenTelemetrySdk create() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("service.version"), "2.8.0",
                AttributeKey.stringKey("deployment.environment.name"), "production"
            ))
        );

        var tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
            .addSpanProcessor(BatchSpanProcessor.builder(
                OtlpGrpcSpanExporter.builder()
                    .setEndpoint("http://otel-collector:4317")
                    .build()
            ).build())
            .build();

        var meterProvider = SdkMeterProvider.builder()
            .setResource(resource)
            .registerMetricReader(PeriodicMetricReader.builder(
                OtlpGrpcMetricExporter.builder()
                    .setEndpoint("http://otel-collector:4317")
                    .build()
            ).setInterval(Duration.ofSeconds(30)).build())
            .build();

        var loggerProvider = SdkLoggerProvider.builder()
            .setResource(resource)
            .addLogRecordProcessor(BatchLogRecordProcessor.builder(
                OtlpGrpcLogRecordExporter.builder()
                    .setEndpoint("http://otel-collector:4317")
                    .build()
            ).build())
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setLoggerProvider(loggerProvider)
            .setPropagators(ContextPropagators.create(
                TextMapPropagator.composite(
                    W3CTraceContextPropagator.getInstance(),
                    W3CBaggagePropagator.getInstance()
                )
            ))
            .build();
    }
}
```

Ví dụ thể hiện cách ba provider dùng chung Resource và gửi đến cùng Collector endpoint. Trong dự án thực tế, quản lý phiên bản API, SDK và exporter bằng BOM tương thích; chuyển endpoint, service version, environment và sampler sang cấu hình triển khai. Cấu hình OTLP/gRPC yêu cầu Collector mở receiver gRPC tương ứng, thường ở cổng `4317`.

`OpenTelemetrySdk` là facade thống nhất. Mã ứng dụng nên nhận đối tượng `OpenTelemetry`/`OpenTelemetrySdk` dùng chung thông qua dependency injection, sau đó lấy tracer, meter hoặc logger từ facade. Không tạo một provider mới trong mỗi service bean hoặc mỗi request.

## 7. Quản lý provider trong Spring Boot

Trong Spring Boot, provider nên được tạo một lần trong vòng đời ApplicationContext. Có thể đăng ký một bean chứa `OpenTelemetrySdk`, sau đó inject đối tượng này vào các service cần instrumentation. Nếu dùng OpenTelemetry Spring Boot starter hoặc Java agent, hãy để cơ chế đó quản lý SDK và vòng đời; không dựng thêm một bộ provider cạnh tranh.

Ví dụ về cách tổ chức bean ở mức khái niệm:

```java
@Configuration
class OpenTelemetryConfiguration {
    @Bean
    OpenTelemetrySdk openTelemetrySdk() {
        return TelemetryFactory.create();
    }
}
```

Trong ứng dụng production, bean sở hữu SDK cũng cần chịu trách nhiệm shutdown các provider khi Spring context đóng. Có thể dùng bean quản lý vòng đời riêng với `@PreDestroy` hoặc `destroyMethod` phù hợp. Tránh để nhiều bean cùng shutdown một provider.

### 7.1. Đăng ký global hay inject qua Spring?

OpenTelemetry có global singleton để thư viện không nhận được dependency trực tiếp vẫn có thể truy cập provider. `buildAndRegisterGlobal()` đăng ký SDK vào global slot. Global registration chỉ nên được thực hiện một lần trong một JVM; đăng ký thêm provider khác có thể gây lỗi hoặc tạo hành vi khó đoán.

Với Spring Boot, dependency injection thường dễ kiểm soát hơn: SDK được tạo tại một điểm, các thành phần nhận cùng một instance và lifecycle do Spring quản lý. Khi Java agent hoặc starter đã đăng ký global SDK, không gọi `buildAndRegisterGlobal()` lần nữa.

### 7.2. Tránh tạo nhiều provider

Tạo nhiều provider không cần thiết có thể dẫn đến:

- Cùng một request sinh ra spans trùng lặp hoặc được export qua nhiều endpoint.
- Metrics cùng tên nhưng có Resource khác nhau, khiến backend hiển thị nhiều chuỗi dữ liệu ngoài dự kiến.
- Logs bị gửi hai lần qua appender và Collector stdout receiver.
- Nhiều batch queue và exporter cùng tiêu thụ CPU, bộ nhớ, kết nối mạng.
- Shutdown không đầy đủ vì một provider hoặc exporter bị bỏ quên.

Thông thường, một SDK instance cho một tiến trình là đủ. Nhiều exporter hoặc reader chỉ nên được cấu hình có chủ đích trong provider đó.

## 8. Flush và shutdown an toàn

Các processor và reader có thể giữ dữ liệu trong queue hoặc chờ chu kỳ export. Khi ứng dụng dừng, cần cho provider cơ hội flush dữ liệu đang chờ trước khi đóng exporter và kết thúc tiến trình.

Trình tự tổng quát:

1. Ngừng nhận công việc mới hoặc bắt đầu graceful shutdown của ứng dụng.
2. Gọi `forceFlush()` trên tracer, meter và logger provider để yêu cầu gửi dữ liệu còn chờ.
3. Chờ kết quả trong một khoảng thời gian giới hạn.
4. Gọi `shutdown()` trên từng provider để kết thúc processor, reader và exporter liên quan.
5. Ghi nhận lỗi hoặc timeout để có thể phát hiện dữ liệu telemetry chưa được gửi.

Ví dụ phần xử lý trong callback shutdown:

```java
private void flushAndShutdown(
    SdkTracerProvider tracerProvider,
    SdkMeterProvider meterProvider,
    SdkLoggerProvider loggerProvider
) {
    long timeout = 10;
    TimeUnit unit = TimeUnit.SECONDS;

    tracerProvider.forceFlush().join(timeout, unit);
    meterProvider.forceFlush().join(timeout, unit);
    loggerProvider.forceFlush().join(timeout, unit);

    tracerProvider.shutdown().join(timeout, unit);
    meterProvider.shutdown().join(timeout, unit);
    loggerProvider.shutdown().join(timeout, unit);
}
```

Đoạn mã minh họa cách chờ có timeout; lớp quản lý cần import `java.util.concurrent.TimeUnit` và gọi phương thức này đúng một lần trong quá trình dừng. Tùy phiên bản SDK, hãy kiểm tra chữ ký `join` và cách xử lý kết quả `CompletableResultCode`. Không chờ vô hạn trong hook shutdown vì có thể làm tiến trình không dừng được khi Collector mất kết nối.

Shutdown không bảo đảm mọi telemetry đều được giao khi mạng hoặc Collector gặp sự cố. SDK có giới hạn retry, queue và timeout; dữ liệu có thể bị mất khi vượt giới hạn hoặc khi thời gian dừng không đủ. Telemetry không nên làm request nghiệp vụ thất bại chỉ vì backend quan sát tạm thời không sẵn sàng.

## 9. Cấu hình và vận hành các provider

Một số điểm vận hành cần theo dõi riêng cho từng provider:

| Provider | Cấu hình cần quan tâm | Dấu hiệu quá tải hoặc lỗi |
|---|---|---|
| Tracer | Sampler, batch queue, batch size, exporter timeout | Span drop, export error, trace thiếu span |
| Meter | Reader interval, View, aggregation, cardinality limit | Metric chậm, số chuỗi thời gian tăng, export timeout |
| Logger | Batch queue, batch size, log limits, exporter timeout | Log drop, log trùng, log correlation bị thiếu |

Các endpoint, protocol và credentials cần được cấu hình theo môi trường. Không đặt token hoặc chứng chỉ riêng tư trong mã nguồn. Khi gửi telemetry qua mạng không tin cậy, dùng TLS và cơ chế xác thực phù hợp. Hạn chế dữ liệu nhạy cảm trong span attributes, metric attributes và log body.

## 10. Những lỗi thường gặp

**Có API nhưng không có dữ liệu.** Ứng dụng có thể chỉ đưa API dependency vào classpath mà chưa khởi tạo SDK hoặc exporter. Kiểm tra provider đang được gắn vào `OpenTelemetrySdk` và kiểm tra SDK instance mà instrumentation thực sự sử dụng.

**Chỉ traces xuất hiện.** Có thể chỉ `SdkTracerProvider` được cấu hình. Kiểm tra `SdkMeterProvider`, metric reader và `SdkLoggerProvider`, log processor tương ứng.

**Resource giữa ba tín hiệu không giống nhau.** Các provider có thể được tạo với Resource khác nhau hoặc một số provider được khởi tạo ở nơi khác. Tạo Resource một lần và truyền cùng instance vào cả ba provider.

**Dữ liệu cuối tiến trình bị mất.** Batch processor/reader chưa được flush hoặc provider không được shutdown. Kết nối shutdown với lifecycle Spring và chờ trong thời gian giới hạn.

**Global registration thất bại hoặc dùng nhầm SDK.** Có thể Java agent, starter hoặc thư viện khác đã đăng ký global provider. Chọn một cơ chế quản lý SDK và inject cùng instance vào ứng dụng.

**Metrics tăng cardinality.** Metric attributes có ID hoặc URL động. Dùng View và tập dimension hữu hạn để kiểm soát số chuỗi thời gian.

## 11. Quy trình triển khai

Khi khởi tạo SDK cho một ứng dụng Java/Spring Boot:

1. Chọn một cơ chế sở hữu SDK: Spring bean, Spring Boot starter hoặc Java agent.
2. Tạo Resource dùng chung với service name, version và environment chính xác.
3. Cấu hình `SdkTracerProvider` với sampler, span processor và span exporter.
4. Cấu hình `SdkMeterProvider` với views, metric reader, aggregation và exporter.
5. Cấu hình `SdkLoggerProvider` với log processor và exporter nếu ứng dụng dùng OpenTelemetry Logs API.
6. Gắn ba provider vào cùng `OpenTelemetrySdk` và cấu hình propagators.
7. Inject cùng SDK vào các thành phần cần tạo telemetry; tránh đăng ký global nhiều lần.
8. Kiểm tra ba pipeline riêng biệt tại Collector/backend.
9. Kết nối force flush và shutdown với lifecycle ứng dụng; kiểm tra timeout và lỗi export.

## 12. Những điểm cần ghi nhớ

- `SdkTracerProvider` quản lý sampler, spans, span processors và span exporter.
- `SdkMeterProvider` quản lý instruments, views, aggregation và metric readers.
- `SdkLoggerProvider` quản lý log records, log processors và log exporter.
- Ba provider nên dùng cùng Resource để traces, metrics và logs nhận diện cùng service/instance.
- `OpenTelemetrySdk` kết hợp các provider thành facade dùng chung cho ứng dụng và instrumentation.
- Batch processing giảm chi phí export nhưng cần giới hạn queue, timeout và theo dõi dữ liệu bị drop.
- Trong Spring Boot, tạo SDK một lần và quản lý lifecycle qua ApplicationContext hoặc để starter/agent sở hữu.
- Flush và shutdown có timeout giúp giảm mất dữ liệu khi ứng dụng dừng; cần kiểm tra riêng từng provider.
