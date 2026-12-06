# Phân biệt trách nhiệm thư viện và ứng dụng sở hữu SDK

Trong OpenTelemetry Java, thư viện và ứng dụng có hai trách nhiệm khác nhau. **Thư viện tạo instrumentation bằng OpenTelemetry API** để mô tả thao tác mà nó thực hiện. **Ứng dụng sở hữu và cấu hình OpenTelemetry SDK** để quyết định telemetry được ghi nhận, lấy mẫu, xử lý và xuất đi đâu.

Ranh giới này cho phép cùng một thư viện hoạt động trong nhiều ứng dụng với cấu hình quan sát khác nhau. Thư viện không tự mở kết nối đến Collector, không tự chọn sampling policy và không tự quyết định Resource đại diện cho service. Ứng dụng tích hợp thư viện sẽ cung cấp OpenTelemetry instance đã được cấu hình và quản lý vòng đời của SDK.

## 1. Hai vai trò khác nhau

Một thư viện có thể là client thanh toán, thư viện truy cập dữ liệu hoặc thành phần nghiệp vụ dùng lại ở nhiều ứng dụng. Nó hiểu các thao tác bên trong của chính nó, nhưng thường không biết ứng dụng đang chạy ở môi trường nào, gửi telemetry đến backend nào hoặc cần sampling bao nhiêu.

Ứng dụng là nơi lắp ghép các thư viện và vận hành tiến trình. Nó biết service name, môi trường triển khai, endpoint Collector, chính sách bảo mật, sampling và giới hạn tài nguyên.

| Trách nhiệm | Thư viện | Ứng dụng |
| --- | --- | --- |
| Tạo span cho thao tác riêng | Có, qua API | Có thể tạo span nghiệp vụ bao quanh nhiều thư viện |
| Đặt tên span và attributes | Có, cho thao tác của thư viện | Có, cho thao tác của ứng dụng |
| Tạo Tracer/Meter từ OpenTelemetry instance | Có | Có |
| Khởi tạo SDK và provider | Không | Có |
| Chọn exporter và Collector endpoint | Không | Có |
| Cấu hình sampler và processor | Không | Có |
| Xác định Resource của service/process | Không | Có |
| Quản lý MetricReader và log pipeline | Không | Có |
| Đăng ký hoặc thay thế global OpenTelemetry | Không | Có, nếu chọn mô hình global |
| Shutdown SDK và flush telemetry | Không | Có |

Nguyên tắc cốt lõi: thư viện mô tả hoạt động của nó; ứng dụng quyết định telemetry được vận hành như thế nào.

## 2. Thư viện nên phụ thuộc OpenTelemetry API

Một thư viện Java có instrumentation nên phụ thuộc vào `opentelemetry-api`. API cung cấp các abstraction như:

- `OpenTelemetry`
- `Tracer` và `Span`
- `Meter` và metric instruments
- `Context` và `Baggage`
- `TextMapPropagator`
- Logs API khi phiên bản đang dùng hỗ trợ nhu cầu đó

Ví dụ Maven dependency:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Phiên bản dependency nên được quản lý nhất quán bằng OpenTelemetry BOM hoặc cơ chế dependency management của dự án. Thư viện không nên ép ứng dụng sử dụng một phiên bản SDK/exporter cụ thể nếu không có lý do tương thích rõ ràng.

Thông thường, thư viện không cần khai báo các dependency production sau:

- `opentelemetry-sdk`
- `opentelemetry-exporter-otlp`
- Exporter cho một backend cụ thể
- SDK autoconfigure chỉ để tự khởi tạo telemetry

Những dependency đó thuộc composition/runtime layer của ứng dụng. Một thư viện instrumentation chuyên biệt có thể có các dependency riêng theo mục tiêu triển khai, nhưng vẫn cần giữ rõ ranh giới giữa API instrumentation và cấu hình SDK của ứng dụng.

## 3. Vì sao thư viện không nên tự khởi tạo SDK?

Nếu mỗi thư viện tự tạo SDK hoặc provider, một ứng dụng dùng nhiều thư viện có thể vô tình có nhiều pipeline telemetry độc lập.

Hậu quả thường gặp:

- Mỗi SDK có Resource hoặc service identity khác nhau.
- Các thư viện dùng sampler và processor không nhất quán.
- Mỗi exporter mở queue, thread và kết nối riêng.
- Cùng một thao tác có thể được export nhiều lần.
- Ứng dụng khó kiểm soát endpoint, credentials và shutdown.
- Unit test và tích hợp trở nên khó dự đoán.

Ví dụ thiết kế không nên dùng trong thư viện:

```java
// Không nên làm trong một thư viện dùng lại.
SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(exporter).build()
    )
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .buildAndRegisterGlobal();
```

Đoạn mã trên khiến thư viện tự sở hữu provider, processor, exporter và global registration. Một thư viện không nên tự quyết định các cấu hình vận hành đó thay cho ứng dụng.

Thay vào đó, thư viện nhận một `OpenTelemetry` instance đã được cấu hình, hoặc lấy global instance theo quy ước của hệ sinh thái mà nó tham gia.

## 4. Ứng dụng sở hữu SDK và pipeline

Ứng dụng chịu trách nhiệm tạo và cấu hình các provider cần thiết:

- `SdkTracerProvider` cho traces.
- `SdkMeterProvider` cho metrics.
- `SdkLoggerProvider` cho logs nếu ứng dụng dùng OpenTelemetry Logs SDK.
- SpanProcessor, MetricReader và LogRecordProcessor.
- Exporter cho OTLP hoặc backend được chọn.
- Resource mô tả service, version, instance và môi trường.
- Sampler và propagators.
- Shutdown, flush và xử lý lỗi khi tiến trình kết thúc.

Ứng dụng có thể dùng Java Agent, Spring Boot integration hoặc SDK tự cấu hình. Dù dùng cách nào, cần có một mô hình sở hữu rõ ràng để các thư viện nhận cùng cấu hình OpenTelemetry.

## 5. Truyền OpenTelemetry instance vào thư viện

Cách rõ ràng và dễ kiểm thử là inject `OpenTelemetry` vào constructor hoặc factory của thư viện. Thư viện tạo Tracer/Meter một lần và giữ lại các API object đó.

Ví dụ thư viện client:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class PaymentClient {
    private final Tracer tracer;
    private final PaymentTransport transport;

    public PaymentClient(
            OpenTelemetry openTelemetry,
            PaymentTransport transport) {
        this.tracer = openTelemetry.getTracer(
            "com.example.payment-client",
            "2.1.0"
        );
        this.transport = transport;
    }

    public PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("payment.provider", command.provider());
            return transport.authorize(command);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(
                io.opentelemetry.api.trace.StatusCode.ERROR
            );
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Ví dụ này minh họa thư viện tạo span cho thao tác riêng của nó. Trong thực tế, nếu `PaymentTransport` dùng HTTP client đã được Java Agent instrument, client instrumentation có thể tạo span kỹ thuật cho HTTP request. Span `payment.authorize` khi đó bao quanh thao tác nghiệp vụ rộng hơn.

Nếu thư viện chỉ là wrapper mỏng cho một HTTP call đã được auto-instrument, hãy cân nhắc liệu span bổ sung có tạo thêm ngữ nghĩa hay chỉ lặp lại cùng một thao tác.

## 6. Dùng GlobalOpenTelemetry khi phù hợp

OpenTelemetry API cung cấp `GlobalOpenTelemetry.get()` để thành phần có thể lấy instance global đã được ứng dụng đăng ký.

Ví dụ:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();

Tracer tracer = openTelemetry.getTracer(
    "com.example.legacy-library",
    "1.0.0"
);
```

Cách này hữu ích với thư viện tích hợp theo quy ước global hoặc instrumentation do agent quản lý. Tuy nhiên, nó tạo liên kết ngầm với global state và khiến việc kiểm thử hoặc chạy nhiều cấu hình trong cùng tiến trình khó hơn.

Với thư viện do nhóm phát triển và có thể thiết kế API, constructor injection thường rõ ràng hơn. Thư viện không được tự gọi `GlobalOpenTelemetry.set(...)`, `buildAndRegisterGlobal()` hoặc thay thế instance global do ứng dụng sở hữu.

Nếu dùng global access, ứng dụng phải đảm bảo SDK được cấu hình theo đúng lifecycle trước khi các thành phần cần telemetry hoạt động. Không cache một no-op instance riêng rồi mong nó tự biến thành SDK có exporter.

## 7. Ví dụ ứng dụng Spring Boot cấu hình SDK

Ứng dụng Spring Boot có thể khởi tạo SDK tập trung rồi inject cùng một `OpenTelemetry` instance vào các thư viện. Ví dụ dưới đây minh họa trách nhiệm của application composition layer với trace pipeline:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {

    @Bean
    public OpenTelemetry openTelemetry() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(
                Attributes.builder()
                    .put("service.name", "order-service")
                    .put("service.version", "1.4.0")
                    .build()
            )
        );

        OtlpGrpcSpanExporter exporter =
            OtlpGrpcSpanExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        SdkTracerProvider tracerProvider =
            SdkTracerProvider.builder()
                .setResource(resource)
                .setSampler(
                    Sampler.parentBased(
                        Sampler.traceIdRatioBased(0.10)
                    )
                )
                .addSpanProcessor(
                    BatchSpanProcessor.builder(exporter).build()
                )
                .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setPropagators(
                ContextPropagators.create(
                    W3CTraceContextPropagator.getInstance()
                )
            )
            .build();
    }
}
```

Đây là ví dụ cấu hình trace pipeline tối giản; production cần bổ sung lifecycle/shutdown, cấu hình endpoint và TLS từ deployment settings, cũng như meter/log providers nếu ứng dụng xuất metrics/logs bằng SDK. Nếu Java Agent hoặc Spring Boot OpenTelemetry starter đã tạo và quản lý SDK, không tạo thêm SDK thứ hai theo mẫu này.

Trong ứng dụng Spring Boot, có thể cung cấp bean `OpenTelemetry` cho các thành phần dùng constructor injection. Cấu hình exporter và sampler nên nằm ở application configuration, environment hoặc secret/config management chứ không nằm trong thư viện dùng lại.

## 8. Resource thuộc ứng dụng

Resource mô tả thực thể phát telemetry. Các thuộc tính thường gặp:

- `service.name`
- `service.version`
- `service.instance.id`
- `deployment.environment.name`
- Các thuộc tính runtime hoặc container phù hợp

Thư viện không nên tự đặt `service.name` hoặc environment vì nó không sở hữu danh tính service. Nếu một thư viện tạo Resource riêng và gắn vào provider của nó, dữ liệu có thể xuất hiện như một service độc lập không đúng với ứng dụng chủ.

Thư viện có thể dùng instrumentation scope để nhận diện chính nó. Resource trả lời “tiến trình/service nào phát telemetry?”, còn instrumentation scope trả lời “thành phần/thư viện nào phát instrumentation?”.

## 9. Instrumentation Scope nhận diện thư viện

Khi tạo Tracer hoặc Meter, thư viện nên dùng tên scope ổn định, thường dựa trên package hoặc tên module, và có thể cung cấp version:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.payment-client",
    "2.1.0"
);

Meter meter = openTelemetry.getMeter(
    "com.example.payment-client",
    "2.1.0"
);
```

Tên scope không phải service name. Hai ứng dụng khác nhau có thể cùng sử dụng `com.example.payment-client`, nhưng Resource của chúng vẫn khác nhau.

Version scope nên đại diện cho phiên bản thư viện hoặc instrumentation phát telemetry. Nó không nhất thiết bằng phiên bản ứng dụng đang chạy.

## 10. Library API không cần SDK vẫn hoạt động

Nếu ứng dụng chưa cấu hình SDK, OpenTelemetry API có thể hoạt động ở chế độ no-op. Các lời gọi tạo span hoặc metric không làm hỏng logic nghiệp vụ chỉ vì không có exporter.

Đây là đặc điểm quan trọng của API-only dependency: thư viện không ép mọi ứng dụng phải bật telemetry. Một ứng dụng có thể dùng thư viện trong môi trường unit test, CLI hoặc tiến trình không cần xuất telemetry; khi tích hợp SDK, cùng instrumentation đó bắt đầu phát dữ liệu theo cấu hình ứng dụng.

Không dùng sự hiện diện của span để điều khiển logic nghiệp vụ. Sampling hoặc no-op implementation có thể làm span không recording; kết quả nghiệp vụ không được phụ thuộc vào việc telemetry có được ghi hay không.

## 11. Propagation cũng cần tuân theo ranh giới ownership

Thư viện có thể tạo span và sử dụng Context hiện hành. Nếu nó triển khai một transport hoặc protocol tùy chỉnh, có thể dùng propagator mà ứng dụng cung cấp qua OpenTelemetry instance để inject/extract trace context.

```java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

Context current = Context.current();

propagator.inject(
    current,
    requestHeaders,
    (carrier, key, value) -> carrier.put(key, value)
);
```

Ví dụ này minh họa inject vào carrier dạng map. Với HTTP client/server đã được Java Agent instrument, agent thường đã xử lý inject/extract. Thư viện không nên tự thêm header lần nữa nếu transport đã có instrumentation, vì có thể gây trùng hoặc ghi đè context.

Baggage và trace context cũng phải tuân thủ chính sách bảo mật. Không truyền token, session secret hoặc dữ liệu nhạy cảm qua baggage hay header telemetry.

## 12. Thư viện không quản lý shutdown của SDK

Một thư viện dùng lại có thể được đóng hoặc khởi tạo nhiều lần trong vòng đời ứng dụng. SDK thường dùng chung cho toàn tiến trình và có thể phục vụ nhiều thư viện.

Vì vậy, thư viện không nên:

- Gọi `shutdown()` trên provider dùng chung.
- Gọi `close()` trên OpenTelemetry SDK do ứng dụng tạo.
- Flush exporter của ứng dụng khi một object thư viện bị đóng.
- Tạo thread hoặc queue exporter riêng mà không có cơ chế lifecycle được ứng dụng kiểm soát.

Ứng dụng chịu trách nhiệm flush và shutdown khi tiến trình dừng. Nếu thư viện có tài nguyên riêng, nó chỉ quản lý tài nguyên của chính nó; không được đóng SDK dùng chung.

## 13. Tích hợp với Java Agent và Spring Boot starter

Có hai cách phổ biến để ứng dụng sở hữu SDK:

1. Java Agent cấu hình SDK và auto-instrumentation trước khi ứng dụng chạy.
2. Spring Boot starter hoặc cấu hình SDK trong ứng dụng tạo các provider và exporter.

Thư viện API-only có thể dùng instance được inject hoặc global instance do agent/starter đăng ký. Cần tránh khởi tạo thêm SDK độc lập trong thư viện hoặc trong một cấu hình phụ.

Khi dùng cả Java Agent và starter, hãy xác định rõ thành phần nào sở hữu SDK và instrumentation nào đang hoạt động. Cấu hình chồng lấn có thể tạo span trùng, nhiều provider hoặc nhiều exporter cùng gửi dữ liệu.

Nếu một thư viện cung cấp Spring Boot auto-configuration, nó có thể đăng ký bean instrumentation hoặc kết nối vào bean `OpenTelemetry` do ứng dụng sở hữu. Auto-configuration của thư viện không nên âm thầm tạo exporter, đặt global SDK hoặc thay đổi sampler của ứng dụng nếu đó không phải trách nhiệm được công bố rõ.

## 14. Kiểm thử thư viện instrumentation

Thư viện nên kiểm tra logic instrumentation độc lập với backend production. Một số cách:

- Unit test với OpenTelemetry API no-op để xác nhận nghiệp vụ không phụ thuộc SDK.
- Test với SDK test dependency và InMemorySpanExporter để kiểm tra span name, kind, attributes, events và parent.
- Kiểm tra span được kết thúc khi thành công và khi có exception.
- Kiểm tra Context được khôi phục sau khi Scope đóng.
- Kiểm tra instrumentation không tạo span trùng với auto-instrumentation trong integration test.
- Kiểm tra version API/SDK tương thích với BOM đã chọn.

Ví dụ ý tưởng test:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .build();

PaymentClient client = new PaymentClient(openTelemetry, transport);
client.authorize(command);

List<SpanData> spans = exporter.getFinishedSpanItems();
// Assert span name, attributes, kind và parent context.
```

Đoạn test minh họa dùng SDK/exporter trong test scope. Không đưa `InMemorySpanExporter` hoặc SDK test dependency vào dependency production của thư viện.

## 15. Các lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Mỗi thư viện xuất đến endpoint khác nhau | Thư viện tự tạo exporter/SDK | Để ứng dụng cấu hình exporter dùng chung |
| Backend hiển thị nhiều service giả | Thư viện tự đặt Resource/service.name | Dùng Resource do ứng dụng sở hữu |
| Trace không có parent | Thư viện không dùng Context hiện hành hoặc propagation mất | Dùng API Context và kiểm tra transport instrumentation |
| Span trùng | Thư viện tự instrument thao tác đã có agent span | Chọn ranh giới instrumentation riêng |
| SDK bị shutdown khi đóng client | Thư viện đóng provider dùng chung | Chỉ ứng dụng quản lý SDK lifecycle |
| Test phụ thuộc Collector thật | Thư viện không có test exporter | Dùng in-memory exporter trong test |
| Không có telemetry trong môi trường test | API đang chạy no-op | Cấu hình SDK test khi cần assert telemetry |
| Nhiều bản OpenTelemetry API/SDK | Dependency version không được quản lý tập trung | Dùng BOM và kiểm tra dependency tree |

## 16. Checklist phân định ownership

- [ ] Thư viện phụ thuộc OpenTelemetry API để instrument.
- [ ] Thư viện không tự khởi tạo SDK hoặc provider dùng chung.
- [ ] Thư viện không chọn exporter, endpoint hoặc credentials.
- [ ] Thư viện không tự đặt Resource/service identity.
- [ ] Thư viện dùng instrumentation scope name/version ổn định.
- [ ] Tracer và Meter được tạo một lần và tái sử dụng.
- [ ] Span do thư viện tạo có lifecycle và Scope rõ ràng.
- [ ] Context hiện hành được giữ đúng; không tạo global state riêng.
- [ ] Không duplicate instrumentation đã có từ Java Agent/framework.
- [ ] Ứng dụng cấu hình sampler, processor, reader, exporter và propagators.
- [ ] Ứng dụng sở hữu SDK shutdown và flush.
- [ ] Test dùng SDK/in-memory exporter trong test scope.
- [ ] Dependency versions được quản lý nhất quán.
- [ ] Spring Boot auto-configuration của thư viện không chiếm quyền SDK của ứng dụng.

Thư viện và ứng dụng có thể cùng tạo telemetry, nhưng phải có ranh giới ownership rõ ràng. Thư viện dùng OpenTelemetry API để mô tả span, metric và context của thao tác riêng; ứng dụng cấu hình SDK, Resource, sampler, processors, readers, exporters và lifecycle. Thiết kế này giúp nhiều thư viện chia sẻ một pipeline thống nhất trong Java/Spring Boot, đồng thời cho phép từng ứng dụng quyết định cách thu thập và vận hành telemetry.
