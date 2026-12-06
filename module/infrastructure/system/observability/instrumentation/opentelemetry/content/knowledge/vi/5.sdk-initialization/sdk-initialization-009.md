# Khởi tạo một lần và tránh nhiều SDK cạnh tranh trong cùng ứng dụng

OpenTelemetry SDK quản lý cách ứng dụng tạo, xử lý và xuất traces, metrics và logs. Trong một ứng dụng Java/Spring Boot, SDK thường sở hữu các provider, sampler, processor, reader, exporter và Resource dùng chung cho các thành phần instrumentation. Nếu nhiều thành phần cùng tự khởi tạo SDK hoặc đăng ký global instance, ứng dụng có thể gặp xung đột cấu hình, dữ liệu bị nhân đôi, context không nhất quán hoặc lỗi khi khởi động.

Một ứng dụng nên có một nơi chịu trách nhiệm khởi tạo và quản lý vòng đời OpenTelemetry SDK. Các thư viện nghiệp vụ và thư viện instrumentation sử dụng OpenTelemetry API để lấy tracer, meter hoặc logger từ instance được cung cấp. Chúng không tự tạo SDK, exporter hay global provider riêng.

## 1. Vì sao cần một chủ sở hữu SDK?

Một tiến trình JVM có thể chứa nhiều module, framework và thư viện. Ví dụ, ứng dụng Spring Boot có thể dùng HTTP client, JDBC, Kafka, thư viện logging và các module nghiệp vụ. Tất cả đều có thể phát telemetry.

Nếu mỗi module tự khởi tạo SDK, hệ thống có thể xuất hiện nhiều provider và pipeline độc lập:

- Mỗi SDK có thể dùng Resource khác nhau, khiến cùng một service bị chia thành nhiều định danh.
- Các SDK có thể dùng sampler khác nhau, làm tỷ lệ giữ trace không nhất quán.
- Mỗi SDK có thể tạo exporter và batch processor riêng, tăng số kết nối và lượng dữ liệu gửi đi.
- Các thành phần có thể lấy tracer từ global instance khác với SDK mà module khác đang dùng.
- Nhiều SDK cùng instrument một thư viện có thể tạo span trùng lặp.
- Nhiều nơi cùng đăng ký global instance có thể gây lỗi khởi tạo hoặc phụ thuộc thứ tự tải class.

Vấn đề cốt lõi là **quyền sở hữu và vòng đời**. Một thành phần cấp ứng dụng phải quyết định SDK nào được dùng, cấu hình ra sao, khi nào bắt đầu và khi nào shutdown. Các thư viện bên dưới chỉ nên phụ thuộc vào API.

## 2. Phân biệt API, SDK và global instance

| Thành phần | Trách nhiệm | Nơi nên sở hữu |
|---|---|---|
| OpenTelemetry API | Cung cấp giao diện để lấy tracer, meter, logger và context | Các module ứng dụng và thư viện |
| OpenTelemetry SDK | Thực thi provider, sampler, processor, reader và exporter | Một thành phần khởi tạo ở cấp ứng dụng |
| Global OpenTelemetry | Cung cấp instance dùng chung cho mã truy cập qua API global | Một chủ sở hữu trong tiến trình |
| Instrumentation agent hoặc starter | Tự động instrument và có thể tự cấu hình SDK | Chọn làm một cơ chế khởi tạo chính |
| OpenTelemetry Collector | Nhận, xử lý và chuyển tiếp telemetry sau khi export | Hạ tầng quan sát, độc lập với vòng đời SDK trong JVM |

OpenTelemetry API có thể được dùng mà không cần thư viện gọi trực tiếp SDK. Đây là ranh giới quan trọng: thư viện HTTP hoặc JDBC chỉ cần API để tạo span; ứng dụng quyết định SDK thực tế và nơi export dữ liệu.

Global instance là điểm truy cập dùng chung trong một JVM. Khi ứng dụng đăng ký global instance, những thành phần gọi `GlobalOpenTelemetry.get()` có thể lấy cùng một đối tượng OpenTelemetry. Việc đăng ký global cần được thực hiện một lần và trước khi instrumentation bắt đầu sử dụng telemetry.

Một ứng dụng vẫn có thể tạo tracer với nhiều instrumentation scope khác nhau. Điều đó không có nghĩa là có nhiều SDK. Ví dụ, tracer của module `orders` và tracer của module `payments` có thể được lấy từ cùng một OpenTelemetry instance nhưng mang tên scope riêng.

## 3. Chọn một cơ chế khởi tạo chính

Trong Java/Spring Boot, thường có ba cách triển khai. Chọn một cơ chế làm chủ sở hữu SDK cho mỗi tiến trình:

| Cách triển khai | Ai khởi tạo SDK? | Ứng dụng cần làm gì? |
|---|---|---|
| OpenTelemetry Java Agent | Java agent khởi tạo SDK và cấu hình instrumentation tự động | Cấu hình bằng biến môi trường hoặc system properties; không tự đăng ký SDK global lần nữa |
| Spring Boot OpenTelemetry starter hoặc auto-configuration | Cơ chế tự động cấu hình của starter | Dùng cấu hình và bean mà starter cung cấp; tránh tạo thêm SDK thủ công |
| Khởi tạo SDK thủ công | Một cấu hình cấp ứng dụng | Tạo provider, exporter, processor và đăng ký một global instance |

Java Agent và starter đều có thể tự động instrument thư viện và quản lý SDK. Nếu đồng thời bật cả hai, một thư viện có thể bị instrument hai lần hoặc nhiều cơ chế cùng cố gắng cấu hình provider. Cần chọn rõ agent hay starter là cơ chế chính, rồi chỉ bật các phần tích hợp bổ sung khi đã xác minh chúng không trùng chức năng.

Nếu ứng dụng dùng Java Agent, không tạo `OpenTelemetrySdk` mới rồi gọi `buildAndRegisterGlobal()` trong code ứng dụng. Nếu starter đã cung cấp SDK, không thêm một cấu hình thủ công khác để đăng ký global. Nếu chọn khởi tạo thủ công, cần tránh bật một cơ chế auto-configuration khác đang sở hữu SDK.

## 4. Thứ tự khởi tạo trong ứng dụng

SDK cần sẵn sàng trước khi các thành phần bắt đầu phát telemetry. Một thứ tự khởi tạo dễ kiểm soát gồm:

~~~mermaid
flowchart TD
    A["Đọc cấu hình triển khai"] --> B["Tạo Resource"]
    B --> C["Tạo exporter"]
    C --> D["Tạo sampler, processor và reader"]
    D --> E["Tạo TracerProvider, MeterProvider, LoggerProvider"]
    E --> F["Tạo OpenTelemetrySdk"]
    F --> G["Đăng ký global một lần"]
    G --> H["Khởi tạo instrumentation và service"]
    H --> I["Ứng dụng xử lý request"]
    I --> J["Shutdown khi ứng dụng dừng"]
~~~

Các bước có quan hệ với nhau:

1. **Đọc cấu hình:** xác định service name, version, environment, endpoint, protocol, sampling và thông tin bảo mật.
2. **Tạo Resource:** gắn thông tin nhận diện service, process và môi trường.
3. **Tạo exporter:** cấu hình nơi gửi telemetry, ví dụ OTLP Collector.
4. **Tạo chính sách xử lý:** cấu hình sampler cho traces, span processor, metric reader và log record processor.
5. **Tạo các provider:** mỗi signal có provider riêng, nhưng chúng thuộc cùng một SDK instance.
6. **Tạo SDK:** tập hợp các provider và propagator vào một đối tượng OpenTelemetrySdk.
7. **Đăng ký global:** nếu ứng dụng cần global access, đăng ký một lần trước khi instrumentation chạy.
8. **Khởi tạo service:** các module lấy tracer, meter và logger từ instance dùng chung.
9. **Shutdown:** flush và đóng tài nguyên khi Spring context dừng.

Không nên khởi tạo SDK trong constructor của service nghiệp vụ, trong mỗi request, trong listener xử lý message hoặc trong phương thức được gọi nhiều lần. Những vị trí đó có thể chạy nhiều lần và tạo provider/exporter mới ngoài dự kiến.

## 5. Khởi tạo SDK thủ công trong Java

Khi ứng dụng chọn tự quản lý SDK, có thể tạo một tracer provider và đăng ký nó vào OpenTelemetrySdk. Ví dụ sau minh họa cấu hình traces với OTLP/gRPC:

~~~java
Resource resource = Resource.getDefault().merge(
    Resource.create(
        Attributes.of(
            AttributeKey.stringKey("service.name"), "orders-service",
            AttributeKey.stringKey("service.version"), "2.4.1",
            AttributeKey.stringKey("deployment.environment.name"), "production"
        )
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

OpenTelemetrySdk openTelemetry =
    OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .buildAndRegisterGlobal();
~~~

Đây là ví dụ tối giản tập trung vào traces. Để export metrics và logs, ứng dụng cần tạo thêm MeterProvider với MetricReader phù hợp và LoggerProvider với LogRecordProcessor cùng exporter tương ứng, sau đó gắn chúng vào **cùng một** `OpenTelemetrySdkBuilder` qua các phương thức `setMeterProvider(...)` và `setLoggerProvider(...)`.

Một số điểm cần lưu ý:

- `Resource.getDefault()` cung cấp các thuộc tính mặc định mà SDK phát hiện được; ứng dụng có thể merge thêm service identity và deployment metadata.
- `Sampler.parentBased(...)` giúp span con tuân theo quyết định sampling của span cha; tỷ lệ `0.10` trong ví dụ là giá trị minh họa, cần điều chỉnh theo lưu lượng và yêu cầu vận hành.
- `BatchSpanProcessor` gom span trước khi export để giảm overhead. Không tạo processor mới cho từng tracer.
- Exporter cần được quản lý cùng provider. Không tạo exporter riêng trong mỗi service hoặc mỗi request.
- Endpoint, TLS, chứng thư và xác thực cần lấy từ cấu hình triển khai phù hợp. Không ghi token hoặc private key vào mã nguồn.

Sau khi khởi tạo, các module có thể dùng cùng instance:

~~~java
Tracer tracer = openTelemetry.getTracer(
    "com.example.orders",
    "2.4.1"
);

Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "2.4.1"
);
~~~

Mỗi instrumentation scope có thể có tên và phiên bản riêng. Các tracer hoặc meter này vẫn lấy từ một SDK và chia sẻ Resource cùng cấu hình provider tương ứng.

## 6. Quản lý SDK bằng Spring Boot lifecycle

Trong Spring Boot, cấu hình SDK thủ công nên được đặt ở một cấu hình cấp ứng dụng và quản lý bằng bean singleton. Mặc định, Spring tạo một bean singleton cho mỗi ApplicationContext. Các component có thể inject OpenTelemetry hoặc các API cần dùng thay vì tự khởi tạo provider.

Ví dụ về cấu trúc bean khi ứng dụng là chủ sở hữu SDK:

~~~java
@Configuration
public class OpenTelemetryConfiguration {

    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        // Tạo Resource, exporter và các provider đúng một lần.
        // Gắn các provider vào một OpenTelemetrySdkBuilder.
        // Đăng ký global tại đây nếu ứng dụng cần global access.
        return createAndRegisterOpenTelemetrySdk();
    }
}
~~~

`createAndRegisterOpenTelemetrySdk()` đại diện cho phần khởi tạo đã được cấu hình ở cấp ứng dụng. Khi dùng code thực tế, thay phần minh họa bằng builder tạo SDK; không để nhiều `@Configuration` khác nhau cùng đăng ký global.

Các component có thể lấy tracer từ bean dùng chung:

~~~java
@Component
public class OrderService {

    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.orders"
        );
    }

    public void reserveOrder() {
        Span span = tracer.spanBuilder("order.reserve").startSpan();
        try (Scope scope = span.makeCurrent()) {
            // Thực hiện nghiệp vụ.
        } finally {
            span.end();
        }
    }
}
~~~

Ví dụ trên minh họa dependency injection của API. Trong ứng dụng thực tế, có thể inject `OpenTelemetry` trực tiếp hoặc tạo bean tracer dùng chung từ SDK. Không nên gọi builder SDK trong `OrderService`.

Khi Spring context dừng, bean lifecycle gọi phương thức đóng SDK. SDK và các provider cần có cơ hội flush dữ liệu đang chờ và giải phóng exporter. Không shutdown SDK sau mỗi request hoặc khi một component con kết thúc.

Nếu Java Agent hoặc starter đang sở hữu SDK, hãy dùng instance do cơ chế đó cung cấp. Không tạo bean SDK thủ công chỉ để inject vào service.

## 7. Cấu hình bằng Java Agent

Khi Java Agent làm chủ sở hữu, phần lớn cấu hình có thể được truyền qua biến môi trường. Ví dụ:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Trong cách triển khai này:

- Agent khởi tạo SDK và cài instrumentation tương thích.
- `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES` cấu hình Resource.
- Endpoint và protocol quyết định nơi gửi telemetry.
- Sampler quyết định tỷ lệ trace được ghi nhận theo chính sách đã chọn.
- Ứng dụng có thể dùng OpenTelemetry API để tạo span nghiệp vụ bổ sung, lấy instance qua global API do agent cung cấp.

Không thêm đoạn code đăng ký global SDK thủ công vào ứng dụng đang dùng Agent. Nếu cần thay đổi hành vi, ưu tiên cấu hình agent và kiểm tra các extension được hỗ trợ theo phiên bản.

## 8. Tạo nhiều provider có đồng nghĩa nhiều SDK?

Không. OpenTelemetry SDK có các provider riêng cho từng signal:

- `TracerProvider` tạo tracer và quản lý span processor.
- `MeterProvider` tạo meter và quản lý metric reader.
- `LoggerProvider` tạo logger và quản lý log record processor.

Một `OpenTelemetrySdk` có thể chứa cả ba provider. Đây là cấu trúc bình thường. Vấn đề xuất hiện khi nhiều nơi tạo các SDK độc lập, đăng ký global khác nhau hoặc gửi cùng dữ liệu qua nhiều pipeline không chủ đích.

Tương tự, tạo nhiều tracer theo instrumentation scope là bình thường:

~~~java
Tracer orderTracer =
    openTelemetry.getTracer("com.example.orders");

Tracer paymentTracer =
    openTelemetry.getTracer("com.example.payments");

Tracer inventoryTracer =
    openTelemetry.getTracer("com.example.inventory");
~~~

Các tracer trên vẫn dùng cùng `OpenTelemetry` instance. Scope giúp phân biệt nguồn instrumentation, không tạo thêm SDK hay exporter.

Một thư viện dùng OpenTelemetry API nên nhận API từ ứng dụng hoặc lấy tracer qua API theo hướng dẫn tích hợp. Thư viện không nên tự gọi `OpenTelemetrySdk.builder()`, tự cấu hình OTLP endpoint hoặc đăng ký global instance. Quyết định về exporter và backend thuộc cấp ứng dụng hoặc nền tảng.

## 9. Các tình huống cạnh tranh thường gặp

| Tình huống | Vấn đề có thể xảy ra | Cách xử lý |
|---|---|---|
| Java Agent và SDK thủ công cùng đăng ký global | Xung đột đăng ký hoặc instrumentation dùng instance khác với dự kiến | Chọn Agent hoặc SDK thủ công làm chủ sở hữu |
| Spring Boot starter và cấu hình SDK tự viết cùng hoạt động | Nhiều provider, exporter hoặc bean trùng chức năng | Dùng auto-configuration hoặc cấu hình thủ công, không cấu hình cả hai cùng sở hữu SDK |
| Agent và starter cùng instrument HTTP/JDBC | Span trùng hoặc dữ liệu bị nhân đôi | Kiểm kê instrumentation và tắt phần trùng theo cấu hình được hỗ trợ |
| Mỗi service nghiệp vụ tự tạo SDK | Resource, sampler và exporter không nhất quán | Inject một OpenTelemetry instance dùng chung |
| SDK được tạo trong mỗi request | Tăng bộ nhớ, kết nối và overhead; shutdown không đúng thời điểm | Khởi tạo ở cấp ứng dụng |
| Nhiều exporter cùng gửi một signal đến cùng backend | Dữ liệu trùng và chi phí ingest tăng | Chỉ định một pipeline export hoặc định tuyến có chủ đích |
| Một provider bị shutdown trong khi service khác vẫn dùng | Telemetry ngừng được ghi hoặc export | Chỉ chủ sở hữu cấp ứng dụng quản lý shutdown |
| Test tạo global SDK nhiều lần trong cùng JVM | Test phụ thuộc thứ tự chạy hoặc lỗi đăng ký global | Dùng SDK không đăng ký global khi có thể; quản lý lifecycle và isolation rõ ràng |

Nếu thấy số lượng span hoặc metric tăng bất thường sau khi thêm agent hoặc starter, cần kiểm tra instrumentation có bị bật hai lần không. Có thể đối chiếu số span cho một request thử nghiệm, các log khởi tạo SDK và exporter metrics tại Collector.

## 10. Shutdown và flush đúng thời điểm

Batch processor và exporter có thể còn dữ liệu trong queue khi ứng dụng dừng. Nếu tiến trình kết thúc ngay lập tức, một phần telemetry có thể chưa được gửi.

Chủ sở hữu SDK cần quản lý shutdown theo lifecycle của ứng dụng:

1. Ngừng nhận công việc mới hoặc bắt đầu giai đoạn graceful shutdown.
2. Cho các request và tác vụ đang chạy hoàn tất trong giới hạn thời gian của nền tảng.
3. Gọi shutdown/close của SDK để các processor và exporter flush dữ liệu đang chờ.
4. Chờ hoàn tất trong một khoảng timeout hữu hạn.
5. Để tiến trình kết thúc sau khi các tài nguyên telemetry đã được giải phóng hoặc hết thời gian chờ.

Không gọi force flush ở cuối từng request. Thao tác đó làm tăng latency và triệt tiêu lợi ích batching. Cũng không tạo shutdown hook riêng trong từng module; Spring bean lifecycle hoặc một chủ sở hữu duy nhất nên chịu trách nhiệm đóng SDK.

Nếu backend hoặc Collector không sẵn sàng khi shutdown, việc flush vẫn có thể thất bại sau timeout. Queue và retry giúp giảm mất dữ liệu trong một số tình huống nhưng không tạo bảo đảm lưu trữ tuyệt đối. Cần thiết kế thời gian graceful shutdown phù hợp với thời gian export và chính sách của nền tảng.

## 11. Kiểm thử khởi tạo một lần

Một quy trình kiểm thử nên xác nhận cả tính duy nhất của SDK lẫn việc telemetry thực sự được gửi:

1. Khởi động ứng dụng với đúng một cơ chế sở hữu SDK.
2. Kiểm tra log khởi động để xác nhận cấu hình agent, starter hoặc bean thủ công đã được nạp.
3. Gửi một request nghiệp vụ tạo span.
4. Xác minh span xuất hiện một lần với đúng Resource, instrumentation scope và trace context.
5. Kiểm tra metrics và logs nếu ứng dụng bật các provider tương ứng.
6. Kiểm tra Collector nhận đúng signal và không có dữ liệu trùng do instrumentation kép.
7. Dừng ứng dụng theo graceful shutdown và xác minh dữ liệu trong batch được flush.
8. Khởi động lại ứng dụng để xác nhận Resource instance và lifecycle mới được tạo đúng.

Trong test đơn vị, có thể inject một SDK được tạo riêng cho test mà không đăng ký global. Cách này giúp test kiểm soát sampler, exporter in-memory hoặc dữ liệu thu được mà không ảnh hưởng global state của các test khác. Với integration test cần global access, chỉ đăng ký một lần trong phạm vi JVM test và đảm bảo thứ tự khởi tạo/cleanup rõ ràng.

## 12. Checklist trước khi đưa SDK vào production

- [ ] Đã chọn một cơ chế chính: Java Agent, Spring Boot starter hoặc SDK thủ công.
- [ ] Có đúng một chủ sở hữu cấp ứng dụng cho global OpenTelemetry instance.
- [ ] SDK được khởi tạo trước khi instrumentation và service bắt đầu sử dụng.
- [ ] Resource và sampler được cấu hình tập trung.
- [ ] Các provider của traces, metrics và logs thuộc cùng SDK instance.
- [ ] Exporter và processor không bị tạo lặp ở từng module hoặc request.
- [ ] Các thư viện nghiệp vụ chỉ phụ thuộc OpenTelemetry API.
- [ ] Spring quản lý SDK bằng bean singleton và lifecycle phù hợp nếu ứng dụng tự khởi tạo.
- [ ] Không có instrumentation trùng giữa Agent, starter và cấu hình thủ công.
- [ ] Shutdown có flush và timeout hữu hạn.
- [ ] Có kiểm thử xác nhận span không bị nhân đôi và telemetry đến Collector đúng một lần theo cấu hình.

## 13. Kết luận

Khởi tạo một lần giúp ứng dụng Java/Spring Boot có một cấu hình telemetry nhất quán và một vòng đời dễ quản lý. Một OpenTelemetrySdk có thể chứa TracerProvider, MeterProvider và LoggerProvider; nhiều tracer hoặc meter theo instrumentation scope vẫn có thể dùng chung SDK.

Điều quan trọng là chọn một chủ sở hữu SDK cho tiến trình: Java Agent, Spring Boot auto-configuration hoặc cấu hình thủ công. Các module khác sử dụng OpenTelemetry API và nhận instance dùng chung. Khi khởi tạo trước instrumentation, quản lý Resource và exporter tập trung, rồi shutdown đúng lifecycle, ứng dụng giảm nguy cơ xung đột, telemetry trùng lặp và mất dữ liệu khi dừng.
