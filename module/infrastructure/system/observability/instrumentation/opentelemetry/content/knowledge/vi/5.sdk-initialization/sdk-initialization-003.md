# OpenTelemetry và OpenTelemetrySdk trong mã ứng dụng

Khi tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot, hai kiểu thường xuất hiện trong mã nguồn là `OpenTelemetry` và `OpenTelemetrySdk`. Chúng có quan hệ chặt chẽ nhưng giữ vai trò khác nhau. `OpenTelemetry` là interface API mà mã nghiệp vụ sử dụng để lấy Tracer, Meter, Logger và propagator. `OpenTelemetrySdk` là implementation thuộc SDK, kết nối các API đó với sampler, processor, reader và exporter để tạo thành một hệ thống telemetry có thể vận hành.

Hiểu rõ sự phân chia này giúp ứng dụng tránh khởi tạo SDK trùng lặp, kiểm soát vòng đời tài nguyên và giữ mã nghiệp vụ độc lập với backend. Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, đây là nền tảng để ứng dụng Java/Spring Boot thu thập traces, metrics và logs với resource thống nhất, truyền context qua dịch vụ và xuất telemetry qua OpenTelemetry Collector.

## 1. Hai kiểu có hai trách nhiệm khác nhau

### 1.1 OpenTelemetry là API mà mã ứng dụng phụ thuộc

`io.opentelemetry.api.OpenTelemetry` là interface trung tâm của OpenTelemetry Java API. Từ một instance `OpenTelemetry`, mã ứng dụng có thể lấy các API theo instrumentation scope:

- `getTracer(...)` trả về Tracer để tạo span.
- `getMeter(...)` trả về Meter để tạo counter, histogram và các metric instrument khác.
- `getLogsBridge(...)` hoặc logging integration tương ứng cung cấp đường phát log record, tùy phiên bản API.
- `getPropagators()` cung cấp propagator để inject và extract context qua ranh giới giao tiếp.

Mã nghiệp vụ nên phụ thuộc vào interface này hoặc trực tiếp vào các API con như `Tracer` và `Meter`. Nó không cần biết span được gửi đến Jaeger, Tempo hay backend nào, cũng không cần biết exporter đang dùng OTLP/gRPC hay OTLP/HTTP.

### 1.2 OpenTelemetrySdk là implementation có thể cấu hình

`io.opentelemetry.sdk.OpenTelemetrySdk` là implementation của interface `OpenTelemetry`. Nó kết nối các API với các thành phần SDK cụ thể:

| Thành phần | Trách nhiệm |
|---|---|
| `SdkTracerProvider` | Tạo và quản lý tracing pipeline, sampler, span processor |
| `SdkMeterProvider` | Quản lý metric instrument, aggregation và metric reader |
| `SdkLoggerProvider` | Quản lý log record processor và log exporter |
| `Resource` | Gắn danh tính dịch vụ, phiên bản, môi trường vào telemetry |
| `ContextPropagators` | Chọn cách truyền trace context và baggage |
| Exporter | Gửi dữ liệu đến Collector hoặc backend |

`OpenTelemetrySdk` là điểm ghép các provider và propagator thành một đối tượng có thể được inject vào ứng dụng. Các provider thực hiện công việc riêng của từng tín hiệu; `OpenTelemetrySdk` cung cấp chúng qua cùng một API.

### 1.3 Quan hệ giữa API, SDK và đường xuất dữ liệu

```mermaid
flowchart TD
    A["Mã nghiệp vụ Spring Boot"] --> B["OpenTelemetry<br/>API interface"]
    B --> C["OpenTelemetrySdk"]
    C --> D["SdkTracerProvider"]
    C --> E["SdkMeterProvider"]
    C --> F["SdkLoggerProvider"]
    C --> G["ContextPropagators"]
    D --> H["Sampler / SpanProcessor"]
    E --> I["MetricReader / Aggregation"]
    F --> J["LogRecordProcessor"]
    H --> K["OTLP Exporters"]
    I --> K
    J --> K
    K --> L["OpenTelemetry Collector"]
    L --> M["Backend lưu trữ"]
```

API mô tả cách ứng dụng phát telemetry. SDK quyết định dữ liệu được ghi nhận, xử lý và xuất ra sao. Collector tiếp nhận, xử lý và chuyển tiếp dữ liệu đến backend. Ba vai trò này không thay thế cho nhau.

## 2. Khi nào dùng OpenTelemetry và khi nào tạo OpenTelemetrySdk?

Mã nghiệp vụ thường chỉ cần interface `OpenTelemetry`. Việc tạo `OpenTelemetrySdk` thuộc lớp composition/configuration, thường chạy một lần khi ứng dụng khởi động.

| Tình huống | Cách dùng phù hợp |
|---|---|
| Service cần tạo span hoặc metric | Inject `OpenTelemetry`, `Tracer` hoặc `Meter` |
| Ứng dụng tự quản lý SDK | Tạo một `OpenTelemetrySdk` ở lớp cấu hình |
| Ứng dụng chạy với Java agent | Dùng instance global do agent khởi tạo; không tự tạo SDK thứ hai |
| Unit test cần kiểm soát exporter | Tạo SDK riêng cho test và inject vào đối tượng được kiểm tra |
| Thư viện dùng trong nhiều ứng dụng | Nhận API từ ứng dụng chủ, tránh tự tạo SDK hoặc exporter |

Một điểm dễ nhầm là SDK không đồng nghĩa với automatic instrumentation. Tự khởi tạo `OpenTelemetrySdk` cung cấp pipeline cho API, nhưng không tự động instrument mọi lời gọi HTTP, JDBC hoặc framework. Automatic instrumentation thường do Java agent hoặc instrumentation library đảm nhiệm.

## 3. Chuẩn bị dependencies và phiên bản

Ứng dụng tự khởi tạo SDK thường cần OpenTelemetry API, SDK và OTLP exporter. Nên dùng OpenTelemetry BOM để giữ các artifact Java cùng một dòng phiên bản tương thích. Ví dụ Maven sau dùng biến phiên bản minh họa; hãy thay bằng phiên bản đã được dự án lựa chọn.

```xml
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
```

Nếu cần kiểm thử với exporter in-memory, thêm artifact `opentelemetry-sdk-testing` ở test scope. Với logs, cần dùng các API/SDK logs và logging bridge/appender tương thích với phiên bản Java đang dùng. Không nên tự chọn phiên bản riêng cho từng exporter nếu BOM đã quản lý chúng.

Java agent là cách triển khai runtime riêng. Khi dùng agent, cần quản lý phiên bản agent tương thích với thư viện instrumentation và cấu hình môi trường; không cần thêm một SDK độc lập chỉ để có Tracer hoặc Meter.

## 4. Khởi tạo OpenTelemetrySdk bằng mã Java

Một cấu hình SDK đầy đủ cần xác định resource, provider cho các tín hiệu được sử dụng, exporter, sampling/processing và propagator. Ví dụ dưới đây minh họa một tiến trình tự quản lý SDK và gửi telemetry bằng OTLP/gRPC đến Collector.

### 4.1 Tạo Resource dùng chung

Resource mô tả thực thể phát ra telemetry. Các tín hiệu của cùng một dịch vụ nên có cùng service identity, ví dụ `service.name`, `service.namespace`, `service.version` và `deployment.environment.name`.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "staging"
    ))
);
```

`Resource.getDefault()` giữ lại các thuộc tính mặc định mà SDK có thể phát hiện từ môi trường. Phần `merge(...)` bổ sung danh tính của dịch vụ. Hãy chọn tên ổn định cho service; không dùng tên Collector hoặc tên module học tập thay cho tên ứng dụng.

### 4.2 Tạo TracerProvider và cấu hình span pipeline

Tracing pipeline gồm sampler và span processor. Sampler quyết định span nào được ghi nhận; processor nhận span khi bắt đầu/kết thúc và điều phối việc xuất. Với ứng dụng gửi dữ liệu qua Collector, batch processor thường phù hợp hơn việc gửi từng span ngay lập tức.

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;

OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(serviceResource)
    .setSampler(
        Sampler.parentBased(Sampler.traceIdRatioBased(0.10))
    )
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build()
    )
    .build();
```

Ví dụ dùng head sampling theo tỷ lệ 10% ở trace gốc và tôn trọng sampling decision của parent. Tỷ lệ này chỉ để minh họa; chính sách thực tế phải dựa trên lưu lượng, chi phí, yêu cầu điều tra và cách các dịch vụ phối hợp sampling. Nếu dùng tail sampling ở Collector, cần bảo đảm các span của cùng trace được định tuyến đến cùng nhóm xử lý.

### 4.3 Tạo MeterProvider và metric reader

Metrics SDK dùng metric reader để thu thập và xuất các phép đo theo chu kỳ hoặc theo cơ chế được cấu hình. Ví dụ dùng periodic reader và OTLP/gRPC exporter:

```java
import java.time.Duration;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;

OtlpGrpcMetricExporter metricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader metricReader =
    PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(serviceResource)
    .registerMetricReader(metricReader)
    .build();
```

Chu kỳ 30 giây là giá trị minh họa. Chu kỳ ngắn làm dữ liệu mới xuất hiện nhanh hơn nhưng tăng tần suất export; chu kỳ dài giảm số lần gửi nhưng tăng độ trễ quan sát. Cần chọn theo mục tiêu vận hành và khả năng của backend.

### 4.4 Tạo LoggerProvider nếu ứng dụng xuất logs qua OpenTelemetry

Logs có vòng đời và pipeline riêng. Nếu ứng dụng dùng OpenTelemetry Logs SDK trực tiếp, có thể cấu hình log record processor và OTLP log exporter:

```java
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;

OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(serviceResource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build()
    )
    .build();
```

Việc cấu hình LoggerProvider không tự chuyển mọi dòng SLF4J/Logback thành OpenTelemetry log record. Ứng dụng cần logging bridge, appender hoặc instrumentation tương thích để đưa log vào pipeline. Nếu hệ thống chỉ dùng traces và metrics ở giai đoạn đầu, có thể chưa cấu hình LoggerProvider; không tạo provider rỗng chỉ để làm cho cấu hình trông đầy đủ.

### 4.5 Ghép các provider thành OpenTelemetrySdk

Sau khi tạo các provider, ghép chúng vào một đối tượng SDK. Ví dụ sau dùng W3C Trace Context để truyền trace context giữa các dịch vụ:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(
        ContextPropagators.create(
            W3CTraceContextPropagator.getInstance()
        )
    )
    .build();

OpenTelemetry openTelemetry = openTelemetrySdk;
```

Biến `openTelemetry` có kiểu interface để truyền vào các service. Đối tượng thực tế vẫn là `OpenTelemetrySdk`, nhưng mã nghiệp vụ chỉ nhìn thấy hợp đồng API. Nếu không dùng Logs SDK, có thể bỏ `setLoggerProvider(loggerProvider)`; SDK sẽ sử dụng provider mặc định phù hợp với cấu hình.

Đối với một ứng dụng production, các provider và exporter phải được tạo từ cùng cấu hình resource và endpoint. Nếu mỗi provider dùng resource hoặc endpoint khác nhau ngoài chủ đích, traces, metrics và logs có thể xuất hiện như đến từ các service khác nhau hoặc đi vào các pipeline khác nhau.

## 5. Dùng OpenTelemetrySdk trong ứng dụng Spring Boot

Spring Boot có thể quản lý SDK như một bean singleton. Các service nhận interface `OpenTelemetry` qua constructor injection và tạo Tracer/Meter dùng lâu dài. Bean SDK phải có vòng đời gắn với vòng đời ứng dụng để các exporter được flush và shutdown đúng cách.

### 5.1 Khai báo bean SDK

Ví dụ cấu hình dưới đây giả định các phương thức tạo resource và provider ở phần trước được đóng gói trong một factory. Factory trả về một SDK đã được cấu hình đầy đủ.

```java
import io.opentelemetry.sdk.OpenTelemetrySdk;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryConfiguration {
    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        return OpenTelemetryFactory.create();
    }
}
```

Spring gọi `close()` khi context ứng dụng dừng, giúp SDK shutdown các provider và exporter. Cần bảo đảm factory tạo đúng một SDK cho mỗi application context, không tạo SDK mới trong mỗi request hoặc mỗi service.

Service có thể nhận interface trực tiếp:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
    }
}
```

Bean có kiểu `OpenTelemetrySdk` có thể được inject ở nơi cần interface `OpenTelemetry` vì SDK implement interface đó. Nếu muốn cấu hình API rõ ràng hơn, có thể khai báo một bean interface trả về cùng instance SDK; tránh tạo thêm instance khác.

### 5.2 Dùng Java agent thay cho tự khởi tạo SDK

Khi Java agent đã khởi tạo SDK và đăng ký global instance, ứng dụng nên dùng instance đó. Có thể tạo bean adapter để inject:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AgentTelemetryConfiguration {
    @Bean
    public OpenTelemetry openTelemetry() {
        return GlobalOpenTelemetry.get();
    }
}
```

Trong mô hình này, không gọi `OpenTelemetrySdk.builder()` để tạo thêm SDK độc lập. Agent sở hữu cấu hình instrumentation và vòng đời SDK. Nếu tự khởi tạo một SDK khác trong khi agent đã chạy, một số thư viện có thể phát telemetry vào global SDK còn code được inject lại phát vào SDK riêng, làm dữ liệu bị chia đôi.

### 5.3 Khi nào đăng ký global instance?

Có hai cách cấp OpenTelemetry cho mã ứng dụng:

- **Dependency injection:** truyền interface qua constructor hoặc Spring bean. Cách này làm rõ phụ thuộc và dễ kiểm thử.
- **Global access:** dùng `GlobalOpenTelemetry.get()` để lấy instance đã đăng ký. Cách này tiện cho thư viện hoặc mã không thể inject, nhưng tạo phụ thuộc vào trạng thái toàn cục của tiến trình.

Nếu tự quản lý SDK và thật sự cần global access, có thể dùng `buildAndRegisterGlobal()` thay cho `build()`. Việc đăng ký global chỉ nên xảy ra một lần trong vòng đời tiến trình. Đăng ký lại có thể gây lỗi vì global instance đã được thiết lập. Trong ứng dụng Spring có thể inject SDK trực tiếp mà không cần global registration.

## 6. Vòng đời: khởi tạo, flush và shutdown

SDK quản lý exporter, processor, reader và tài nguyên nền. Nếu ứng dụng dừng mà không shutdown đúng cách, dữ liệu còn trong batch hoặc chu kỳ export cuối có thể không được gửi hết.

Một quy trình vòng đời thường gồm:

1. Tạo Resource và các provider khi ứng dụng khởi động.
2. Tạo exporter, processor và reader theo cấu hình.
3. Ghép provider thành một OpenTelemetrySdk.
4. Cấp API cho service qua dependency injection.
5. Khi ứng dụng dừng, gọi shutdown/close để các provider flush dữ liệu còn chờ và giải phóng tài nguyên.

Trong ứng dụng Spring Boot, có thể để Spring gọi `close()` qua `@Bean(destroyMethod = "close")`. Trong ứng dụng Java độc lập, cần gọi `openTelemetrySdk.close()` trong shutdown hook hoặc khối `finally` phù hợp. Không gọi close sau mỗi request vì SDK được chia sẻ trong toàn tiến trình.

```java
OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setPropagators(propagators)
    .build();

Runtime.getRuntime().addShutdownHook(
    new Thread(sdk::close, "otel-shutdown")
);
```

Nếu dùng `buildAndRegisterGlobal()`, shutdown SDK không đồng nghĩa có thể thay global instance bằng một SDK khác để tiếp tục chạy. Hãy xem việc đăng ký global là thao tác một lần trong vòng đời ứng dụng.

## 7. Cấu hình endpoint, protocol và bảo mật

Các OTLP exporter trong ví dụ dùng gRPC và endpoint Collector `http://otel-collector:4317`. Ứng dụng và Collector phải thống nhất giao thức, địa chỉ và bảo mật:

- OTLP/gRPC thường dùng cổng 4317.
- OTLP/HTTP thường dùng cổng 4318 và exporter HTTP tương ứng.
- Trong production, cần TLS, xác thực và giới hạn truy cập mạng theo môi trường.
- Cấu hình retry, timeout, queue và batch phải phù hợp với lưu lượng và giới hạn tài nguyên.

Có thể dùng biến môi trường của Java agent hoặc cấu hình exporter trong mã khi tự quản lý SDK. Không nên vừa cấu hình endpoint trong code vừa cấu hình biến môi trường mà không xác định rõ nguồn cấu hình có ưu tiên. Hãy giữ endpoint, protocol, resource và sampling ở một nơi có thể kiểm soát và review.

Collector là điểm tiếp nhận và xử lý trung gian. Exporter gửi telemetry đến Collector không chứng minh backend đã lưu dữ liệu. Cần xác minh receiver, pipeline, exporter của Collector, backend và truy vấn UI theo từng bước.

## 8. Kiểm thử và xác minh SDK

Việc khởi tạo thành công một đối tượng SDK không đảm bảo dữ liệu đã đi đến Collector. Nên kiểm thử riêng ba lớp: mã nghiệp vụ tạo telemetry, SDK xử lý và xuất dữ liệu, và đường truyền OTLP hoạt động trong môi trường tích hợp.

### 8.1 Kiểm thử API bằng SDK in-memory

Trong unit test, tạo SDK riêng với `InMemorySpanExporter` để kiểm tra span đã kết thúc. Cách này tránh phụ thuộc Collector hoặc backend thật:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = sdk.getTracer("com.example.orders");
Span span = tracer.spanBuilder("order.validate").startSpan();
span.end();

List<SpanData> spans = exporter.getFinishedSpanItems();
assertThat(spans).hasSize(1);
assertThat(spans.get(0).getName()).isEqualTo("order.validate");

sdk.close();
```

Các lớp in-memory nằm trong artifact kiểm thử `opentelemetry-sdk-testing`. Test nên tạo SDK riêng và inject vào thành phần cần kiểm tra, tránh thay global instance dùng chung giữa các test.

### 8.2 Kiểm thử resource và provider

Ngoài span, cần xác minh resource chứa đúng `service.name`, `service.version` và môi trường. Với metrics, dùng metric reader in-memory hoặc test exporter để kiểm tra metric instrument, unit, attributes và phép đo. Với logs, kiểm tra log record processor/bridge thực sự nhận được log record nếu ứng dụng bật logs pipeline.

### 8.3 Kiểm tra đường đi tích hợp

Trong môi trường test có Collector, xác minh theo trình tự:

1. Ứng dụng khởi tạo đúng SDK hoặc Java agent.
2. Một request thử tạo span và metric dự kiến.
3. Exporter gửi đến đúng receiver và protocol.
4. Collector xác nhận đã nhận và export dữ liệu.
5. Backend lưu dữ liệu và truy vấn được.
6. UI hiển thị đúng service, environment và khoảng thời gian.

Nếu unit test pass nhưng Collector không nhận dữ liệu, vấn đề có thể nằm ở endpoint, protocol, TLS, DNS hoặc network policy. Nếu Collector nhận dữ liệu nhưng UI trống, kiểm tra exporter phía Collector, backend và datasource.

## 9. Các lỗi thường gặp khi dùng OpenTelemetry và OpenTelemetrySdk

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mã lấy được Tracer nhưng không có dữ liệu | API đang dùng no-op provider hoặc SDK chưa được cấu hình | Kiểm tra SDK provider và exporter |
| Global instance bị đăng ký nhiều lần | Nhiều thành phần cùng gọi đăng ký global | Chỉ có một điểm sở hữu SDK và global registration |
| Trace xuất hiện ở hai backend hoặc bị chia dữ liệu | Agent và SDK tự tạo cùng tồn tại với exporter riêng | Chọn một nơi quản lý SDK và đường xuất |
| Có span nhưng thiếu resource | Provider chưa gắn resource hoặc các provider dùng resource khác nhau | Dùng resource thống nhất cho các provider |
| Metrics không xuất hiện | Chưa đăng ký MetricReader hoặc exporter không hoạt động | Kiểm tra reader, chu kỳ export và endpoint |
| Logs không xuất hiện | Chỉ có LoggerProvider nhưng chưa có bridge/appender | Cấu hình logging integration phù hợp |
| Dữ liệu cuối cùng bị mất khi dừng | SDK chưa shutdown hoặc exporter không kịp flush | Gọi close/shutdown theo vòng đời ứng dụng |
| Trace bị đứt khi qua dịch vụ khác | Propagator hoặc instrumentation ở ranh giới không thống nhất | Dùng W3C Trace Context và kiểm tra inject/extract |

Một số nguyên tắc thiết kế cần giữ nhất quán:

- Mỗi tiến trình chỉ nên có một SDK owner rõ ràng.
- Mã nghiệp vụ phụ thuộc vào API interface, không phụ thuộc exporter cụ thể.
- Resource phải thống nhất giữa traces, metrics và logs.
- Provider phải được tạo một lần và đóng khi ứng dụng dừng.
- Không dùng đồng thời agent và SDK tự khởi tạo nếu chưa có thiết kế phối hợp rõ ràng.
- Sampling, batch và chu kỳ metric reader cần được chọn theo lưu lượng và yêu cầu vận hành.
- Không đưa dữ liệu nhạy cảm vào attributes, logs hoặc baggage.

## 10. Quy trình lựa chọn mô hình khởi tạo trong Java/Spring Boot

Khi bắt đầu tích hợp, hãy xác định ai chịu trách nhiệm tạo SDK và cấp API cho ứng dụng.

| Mô hình | Khi phù hợp | Cách sử dụng |
|---|---|---|
| Java agent quản lý SDK | Muốn automatic instrumentation và cấu hình runtime tập trung | Lấy global OpenTelemetry, inject vào service |
| Ứng dụng tự quản lý SDK | Cần kiểm soát provider, exporter, sampling và lifecycle trong mã | Tạo OpenTelemetrySdk một lần ở cấu hình |
| Thư viện chỉ dùng API | Thư viện được dùng bởi nhiều ứng dụng có cách vận hành khác nhau | Nhận OpenTelemetry/Tracer/Meter từ ứng dụng chủ |

Một lựa chọn hợp lý cho Spring Boot là đặt SDK hoặc adapter global trong một cấu hình duy nhất, inject `OpenTelemetry` vào các thành phần nghiệp vụ, và để Spring quản lý shutdown. Khi có Java agent, agent là nơi khởi tạo SDK; khi tự quản lý, ứng dụng tạo một `OpenTelemetrySdk` và bảo đảm provider/exporter được đóng đúng cách.

Phân biệt interface `OpenTelemetry` và implementation `OpenTelemetrySdk` giúp mã ứng dụng giữ phụ thuộc ổn định, còn cấu hình quan sát có thể thay đổi theo môi trường. Đây là cơ sở để traces, metrics và logs của Java/Spring Boot chia sẻ cùng service identity, truyền context xuyên dịch vụ và được xuất qua Collector theo một vòng đời có kiểm soát.
