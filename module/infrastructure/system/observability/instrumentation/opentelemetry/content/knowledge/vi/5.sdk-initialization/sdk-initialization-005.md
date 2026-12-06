# Tạo Tracer hoặc Meter theo phạm vi bộ đo lường

Một ứng dụng Java/Spring Boot có thể tạo telemetry từ nhiều thành phần: Java Agent instrument HTTP và JDBC, mã nghiệp vụ tạo span cho `order.create`, còn một thư viện nội bộ ghi counter cho số đơn hàng được tạo. Để phân biệt dữ liệu do từng thành phần phát ra, OpenTelemetry gắn **instrumentation scope** vào Tracer, Meter và Logger.

Khi khởi tạo SDK, ứng dụng cần cấu hình Resource và các provider để xác định dịch vụ, xuất telemetry và quản lý vòng đời. Sau đó, mỗi thư viện instrumentation lấy `Tracer` hoặc `Meter` theo scope name, version và schema URL phù hợp. Scope cho biết thư viện nào tạo telemetry; Resource cho biết tiến trình hoặc dịch vụ nào đang chạy.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, cách tổ chức này giúp traces, metrics và logs có nguồn gốc rõ ràng trong ứng dụng Java/Spring Boot, đồng thời tránh tạo provider hoặc scope mới cho từng request.

## 1. Phân biệt SDK, Provider, Tracer/Meter và Scope

Các đối tượng trong OpenTelemetry có trách nhiệm khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `OpenTelemetry` | Điểm truy cập API dùng trong mã ứng dụng | Lấy tracer, meter và propagator |
| SDK | Cung cấp triển khai để tạo, xử lý và xuất telemetry | `OpenTelemetrySdk` |
| Provider | Quản lý việc tạo telemetry và các cấu hình liên quan | `SdkTracerProvider`, `SdkMeterProvider` |
| Tracer | Tạo các span | Span `order.create` |
| Meter | Tạo các instrument đo lường | Counter `app.orders.created` |
| Instrumentation scope | Định danh thư viện hoặc thành phần tạo telemetry | `com.example.orders.instrumentation`, phiên bản `2.4.0` |
| Resource | Định danh thực thể phát telemetry | `service.name=orders-api` |

Một `Tracer` không phải một trace. Tracer là đối tượng instrumentation dùng để tạo nhiều span. Tương tự, `Meter` là đối tượng dùng để tạo các instrument như counter hoặc histogram, không phải một giá trị metric cụ thể. Scope gắn với nguồn instrumentation đã yêu cầu Tracer hoặc Meter.

Một thư viện có thể tạo nhiều span và metric dưới cùng một scope. Ví dụ, thư viện `com.example.orders.instrumentation` tạo span `order.create`, span `order.validate` và counter `app.orders.created`. Các span và metric đó có thể dùng chung scope identity.

## 2. Chọn scope name, version và schema URL

Khi lấy Tracer hoặc Meter, cần xác định thông tin của thư viện instrumentation:

| Trường | Cách chọn | Ví dụ |
|---|---|---|
| Scope name | Tên package, module hoặc thư viện sở hữu instrumentation | `com.example.orders.instrumentation` |
| Scope version | Phiên bản phát hành của thư viện instrumentation | `2.4.0` |
| Schema URL | URL của schema ngữ nghĩa mà telemetry tuân theo, nếu có | `schemaUrl` được cung cấp từ cấu hình/schema của thư viện |

Scope name phải ổn định và không chứa dữ liệu theo request, user, tenant, thread hoặc instance. Không dùng `service.name` làm scope name vì hai trường mô tả hai đối tượng khác nhau. Không dùng tên span như `order.create` làm scope name vì tên span mô tả một thao tác riêng lẻ.

Scope version là phiên bản thư viện instrumentation. Nó không mặc nhiên bằng `service.version`, phiên bản Java, Spring Boot hoặc OpenTelemetry SDK. Một tiến trình `orders-api` phiên bản `1.4.0` có thể dùng Java Agent ở một phiên bản riêng và thư viện instrumentation nội bộ phiên bản `2.4.0`.

Schema URL chỉ nên được cung cấp khi thư viện thực sự tuân theo một schema xác định. URL này không phải liên kết tùy ý tới trang tài liệu; nó cho biết schema mô tả cấu trúc hoặc ý nghĩa của thuộc tính trong telemetry. Nếu không có schema cụ thể, dùng API không khai báo schema URL.

## 3. Khởi tạo SDK và các provider

Với mô hình tự quản lý SDK, một tiến trình thường khởi tạo một bộ provider dùng chung. Trình tự cơ bản là:

1. Tạo Resource để mô tả dịch vụ.
2. Tạo exporter cho traces và metrics.
3. Gắn exporter vào span processor và metric reader.
4. Tạo `SdkTracerProvider` và `SdkMeterProvider` dùng cùng Resource.
5. Tạo `OpenTelemetrySdk` từ các provider và cấu hình propagator.
6. Cung cấp đối tượng `OpenTelemetry` cho các thư viện instrumentation thông qua dependency injection.

Ví dụ dưới đây dùng OTLP/gRPC để gửi dữ liệu tới Collector. Các dependency API, SDK và exporter cần được căn chỉnh bằng BOM hoặc dependency management phù hợp với phiên bản đã chọn.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class TelemetryRuntime {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final OpenTelemetrySdk openTelemetry;

    public TelemetryRuntime(String collectorEndpoint) {
        AttributeKey<String> serviceName =
                AttributeKey.stringKey("service.name");
        AttributeKey<String> serviceVersion =
                AttributeKey.stringKey("service.version");
        AttributeKey<String> environment =
                AttributeKey.stringKey("deployment.environment.name");

        Attributes resourceAttributes = Attributes.builder()
                .put(serviceName, "orders-api")
                .put(serviceVersion, "1.4.0")
                .put(environment, "production")
                .build();

        Resource resource = Resource.getDefault()
                .merge(Resource.create(resourceAttributes));

        OtlpGrpcSpanExporter spanExporter =
                OtlpGrpcSpanExporter.builder()
                        .setEndpoint(collectorEndpoint)
                        .build();
        OtlpGrpcMetricExporter metricExporter =
                OtlpGrpcMetricExporter.builder()
                        .setEndpoint(collectorEndpoint)
                        .build();

        this.tracerProvider = SdkTracerProvider.builder()
                .setResource(resource)
                .addSpanProcessor(
                        BatchSpanProcessor.builder(spanExporter).build())
                .build();

        PeriodicMetricReader metricReader =
                PeriodicMetricReader.builder(metricExporter)
                        .setInterval(Duration.ofSeconds(30))
                        .build();

        this.meterProvider = SdkMeterProvider.builder()
                .setResource(resource)
                .registerMetricReader(metricReader)
                .build();

        this.openTelemetry = OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .setMeterProvider(meterProvider)
                .setPropagators(ContextPropagators.create(
                        W3CTraceContextPropagator.getInstance()))
                .build();
    }

    public OpenTelemetry openTelemetry() {
        return openTelemetry;
    }

    public void shutdown() {
        tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
        meterProvider.shutdown().join(10, TimeUnit.SECONDS);
    }
}
```

Đây là ví dụ cấu hình tối thiểu cho traces và metrics. Nếu ứng dụng cần baggage propagation, có thể kết hợp thêm propagator tương ứng. Nếu cần logs qua OpenTelemetry Logs API, phải cấu hình log provider/exporter và logging bridge phù hợp; việc tạo `SdkTracerProvider` và `SdkMeterProvider` không tự động chuyển mọi log của SLF4J sang OTLP.

Resource dùng chung giúp telemetry từ các provider nhận diện cùng dịch vụ. `service.name`, `service.version` và `deployment.environment.name` là thuộc tính của Resource, không phải scope attributes. Mỗi thư viện instrumentation vẫn có scope riêng khi lấy Tracer hoặc Meter.

## 4. Tạo Tracer theo instrumentation scope

Sau khi có đối tượng `OpenTelemetry`, thư viện lấy Tracer theo tên và phiên bản của chính nó:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class OrderTracing {
    private static final String SCOPE_NAME =
            "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.0";

    private final Tracer tracer;

    public OrderTracing(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
                SCOPE_NAME,
                SCOPE_VERSION);
    }

    public Tracer tracer() {
        return tracer;
    }
}
```

API cũng cung cấp overload nhận schema URL:

```java
Tracer tracer = openTelemetry.getTracer(
        "com.example.orders.instrumentation",
        "2.4.0",
        schemaUrl);
```

Meter cũng có overload tương ứng để gắn schema URL cho scope:

```java
Meter meter = openTelemetry.getMeter(
        "com.example.orders.instrumentation",
        "2.4.0",
        schemaUrl);
```

Chỉ truyền `schemaUrl` khi đã xác định schema thực sự áp dụng cho dữ liệu của scope. Nếu không có schema URL, dùng overload hai tham số. Không tự tạo URL chỉ để điền metadata.

Sau khi lấy Tracer, tạo span cho từng thao tác có ý nghĩa. Ví dụ:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.context.Scope;

public Order create(CreateOrderCommand command) {
    Span span = tracer.spanBuilder("order.create")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("app.order.channel", command.channel());
        return repository.save(Order.from(command));
    } finally {
        span.end();
    }
}
```

Span được tạo từ Tracer đã lấy theo scope nên metadata nguồn instrumentation được giữ cùng span. Tên span là `order.create`; tên scope vẫn là `com.example.orders.instrumentation`. `Scope` đặt span hiện tại trong thời gian thực thi để các span con được tạo bởi instrumentation khác có thể kế thừa context.

## 5. Tạo Meter theo instrumentation scope

Meter được lấy theo cùng nguyên tắc. Một thư viện có thể tạo counter, histogram hoặc gauge và tái sử dụng các instrument trong suốt vòng đời của ứng dụng.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final String SCOPE_NAME =
            "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.0";

    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("app.order.channel");

    private final LongCounter createdOrders;
    private final DoubleHistogram processingDuration;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
                SCOPE_NAME,
                SCOPE_VERSION);

        this.createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Số đơn hàng được tạo thành công")
                .setUnit("{order}")
                .build();

        this.processingDuration = meter
                .histogramBuilder("app.order.processing.duration")
                .setDescription("Thời gian xử lý thao tác tạo đơn hàng")
                .setUnit("s")
                .build();
    }

    public void recordCreated(String channel) {
        createdOrders.add(1, Attributes.of(CHANNEL, channel));
    }

    public void recordDuration(double seconds, String channel) {
        processingDuration.record(
                seconds,
                Attributes.of(CHANNEL, channel));
    }
}
```

Trong ví dụ, Meter và Tracer thuộc cùng scope vì cùng do thư viện instrumentation của đơn hàng sở hữu. Tên instrument như `app.orders.created` và `app.order.processing.duration` là tên metric, độc lập với tên scope.

Không đưa `order.id`, email, user ID hoặc giá trị tự do vào metric attributes vì cardinality có thể tăng rất nhanh. Chọn các chiều có tập giá trị nhỏ như `channel=web|mobile` hoặc `result=success|failure`. Nếu cần định danh một yêu cầu cụ thể, trace và log có kiểm soát thường phù hợp hơn metric.

## 6. Vì sao phải tái sử dụng Tracer và Meter?

Tracer và Meter là đối tượng đại diện cho một instrumentation scope. Hãy tạo chúng một lần khi khởi tạo thư viện hoặc bean Spring singleton, sau đó dùng lại trong các lời gọi nghiệp vụ.

Không gọi `getTracer()` hoặc `getMeter()` ở mỗi request chỉ để tạo đối tượng mới. Việc đó không tạo ra một trace hay một metric riêng theo cách cần thiết; nó làm mã khó quản lý và có thể tạo nhiều scope identity không cần thiết nếu tên hoặc phiên bản thay đổi theo request.

Instrument cũng nên được tạo một lần:

- Counter được tái sử dụng và tăng giá trị bằng `add()`.
- Histogram được tái sử dụng và ghi phép đo bằng `record()`.
- Observable instrument đăng ký callback khi khởi tạo, thay vì đăng ký lại cho từng request.

Giá trị đo và attributes được cung cấp tại thời điểm ghi. Scope identity không thay đổi theo từng phép đo.

## 7. Tích hợp vào Spring Boot bằng dependency injection

Trong Spring Boot, có thể đăng ký `OpenTelemetry` hoặc một lớp cấu hình telemetry làm bean singleton. Các service nghiệp vụ nhận Tracer hoặc Meter thông qua constructor injection.

Ví dụ khung cấu hình:

```java
import io.opentelemetry.api.OpenTelemetry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservabilityConfiguration {
    @Bean(destroyMethod = "shutdown")
    public TelemetryRuntime telemetryRuntime() {
        return new TelemetryRuntime(
                "http://otel-collector:4317");
    }

    @Bean
    public OpenTelemetry openTelemetry(TelemetryRuntime runtime) {
        return runtime.openTelemetry();
    }
}
```

Trong ứng dụng hoàn chỉnh, cần quản lý việc gọi `shutdown()` của `TelemetryRuntime` khi Spring context dừng. Có thể dùng lifecycle callback như `@PreDestroy` hoặc `destroyMethod` của bean để gọi shutdown và chờ các provider hoàn tất flush theo yêu cầu vận hành. Không khởi tạo một SDK mới cho từng service bean.

Một lớp nghiệp vụ có thể nhận `OrderTracing` hoặc `OrderMetrics` qua constructor. Cách này giữ việc khởi tạo scope tập trung trong instrumentation library và giúp mã nghiệp vụ không phải tự tạo provider hoặc exporter.

## 8. Khi ứng dụng đã dùng OpenTelemetry Java Agent

Nếu JVM đã khởi chạy với OpenTelemetry Java Agent, agent thường đã tạo và đăng ký OpenTelemetry SDK toàn cục, cấu hình provider, exporter và instrumentation tự động. Trong trường hợp đó, mã ứng dụng thường chỉ cần dùng API và lấy instance đã được agent cung cấp:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;

OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
```

Sau đó lấy Tracer hoặc Meter theo scope của thư viện như các ví dụ trước. Không tự tạo một SDK thứ hai rồi đăng ký đè global instance do agent quản lý. Hai bộ SDK độc lập có thể làm telemetry bị chia thành các pipeline khác nhau, mất liên kết context hoặc xuất dữ liệu hai lần.

Có thể phối hợp Java Agent với instrumentation thủ công: agent tạo span HTTP, JDBC hoặc messaging; mã ứng dụng tạo span nghiệp vụ. Điều quan trọng là dùng cùng context hiện tại và không tạo span trùng cho đúng một ranh giới đã được agent instrument.

Nếu ứng dụng không dùng agent và tự quản lý SDK, hãy chọn một điểm khởi tạo duy nhất, cung cấp `OpenTelemetry` qua dependency injection và cấu hình global access chỉ khi thật sự cần. Tránh trộn nhiều cơ chế đăng ký global mà không có quy ước rõ ràng.

## 9. Resource và scope cùng xuất hiện trong telemetry

Giả sử một tiến trình chạy dịch vụ `orders-api` phiên bản `1.4.0`. Resource mô tả dịch vụ đó. Trong tiến trình có hai thư viện instrumentation:

| Dữ liệu | Resource | Instrumentation scope |
|---|---|---|
| HTTP server span | `service.name=orders-api` | Scope của Java Agent |
| JDBC client span | `service.name=orders-api` | Scope của instrumentation JDBC |
| Span `order.create` | `service.name=orders-api` | `com.example.orders.instrumentation` / `2.4.0` |
| Counter `app.orders.created` | `service.name=orders-api` | `com.example.orders.instrumentation` / `2.4.0` |

Resource có thể giống nhau giữa các span và metric vì chúng cùng phát từ một dịch vụ. Scope khác nhau để phân biệt thành phần tạo telemetry. Nếu một thư viện instrumentation được dùng bởi nhiều dịch vụ, scope name/version có thể giống nhau giữa các Resource khác nhau.

## 10. Quản lý vòng đời và xuất telemetry an toàn

SDK cần được đóng đúng cách khi ứng dụng dừng để các span đang chờ và metric định kỳ có cơ hội được flush. Khi tự quản lý SDK:

1. Dùng `BatchSpanProcessor` để gửi span theo lô thay vì đồng bộ từng span trong request.
2. Dùng `PeriodicMetricReader` để xuất metric theo chu kỳ phù hợp.
3. Khi shutdown, gọi `shutdown()` trên các provider và xử lý kết quả theo thời gian chờ được phép.
4. Tránh shutdown provider ngay sau mỗi request hoặc tạo lại provider khi có request mới.
5. Theo dõi lỗi exporter và đảm bảo Collector endpoint, TLS và xác thực phù hợp.

Không ghi token, mật khẩu, session cookie hoặc nội dung nhạy cảm vào span attributes, metric attributes hay baggage. Resource và scope là metadata dùng chung nên càng cần giữ ổn định, nhỏ gọn và không chứa dữ liệu theo người dùng.

Nếu SDK tự khởi tạo exporter, hãy bảo đảm cấu hình endpoint và protocol khớp với receiver của Collector. OTLP/gRPC thường dùng cổng `4317`; OTLP/HTTP thường dùng cổng `4318`, nhưng giá trị thực tế phụ thuộc cấu hình triển khai.

## 11. Lỗi thường gặp khi tạo Tracer hoặc Meter

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng `service.name` làm scope name | Không phân biệt được thư viện tạo telemetry | Dùng tên package/module instrumentation |
| Dùng service version làm scope version | Nhầm vòng đời ứng dụng và instrumentation | Quản lý `service.version` trên Resource, scope version theo thư viện |
| Tạo Tracer/Meter cho mỗi request | Scope và instrument khó kiểm soát | Tạo một lần ở cấp singleton và tái sử dụng |
| Mỗi module dùng một tên scope tùy tiện | Khó nhóm và xác định nguồn dữ liệu | Chuẩn hóa quy ước scope name/version |
| Khởi tạo SDK thứ hai khi đã bật Java Agent | Telemetry hoặc context bị phân tách | Dùng instance agent cung cấp và chỉ thêm instrumentation thủ công |
| Quên `span.end()` | Span không hoàn tất và dữ liệu có thể thiếu | Dùng `try/finally` hoặc `try-with-resources` cho Scope và kết thúc span |
| Không shutdown provider | Dữ liệu cuối cùng có thể chưa được flush | Gọi shutdown trong lifecycle hook của ứng dụng |
| Metric attribute có cardinality cao | Backend tăng số time series và chi phí | Chọn tập giá trị nhỏ, tránh ID duy nhất |
| Khai báo schema URL không đúng | Metadata gây hiểu sai về semantic schema | Chỉ khai báo URL schema thực sự áp dụng |

## 12. Checklist trước khi đưa vào vận hành

- SDK hoặc Java Agent được chọn theo một mô hình khởi tạo rõ ràng.
- Mỗi tiến trình có provider được quản lý tập trung và vòng đời shutdown xác định.
- Resource mô tả đúng `service.name`, phiên bản và môi trường.
- Tracer/Meter được tạo theo scope name và scope version ổn định của thư viện instrumentation.
- Schema URL chỉ được dùng khi có schema cụ thể áp dụng.
- Tracer và Meter thuộc cùng thư viện dùng scope identity nhất quán.
- Instrument được tạo một lần và tái sử dụng trong các request.
- Span thủ công có context, trạng thái lỗi và kết thúc đúng lúc.
- Metric attributes có cardinality được kiểm soát.
- OTLP exporter gửi được dữ liệu tới Collector và Collector chuyển tiếp tới backend.
- Khi dùng Java Agent, mã thủ công sử dụng instance OpenTelemetry do agent cung cấp và tránh khởi tạo SDK thứ hai.

Khi `OpenTelemetry` và các provider được khởi tạo một lần, mỗi thư viện có thể lấy Tracer hoặc Meter theo scope identity của mình. Resource cho biết dịch vụ nào phát dữ liệu; scope cho biết thành phần instrumentation nào tạo dữ liệu; span và metric attributes mô tả thao tác hoặc phép đo cụ thể. Tách đúng các lớp này giúp telemetry trong ứng dụng Java/Spring Boot nhất quán, dễ nhóm và dễ điều tra.
