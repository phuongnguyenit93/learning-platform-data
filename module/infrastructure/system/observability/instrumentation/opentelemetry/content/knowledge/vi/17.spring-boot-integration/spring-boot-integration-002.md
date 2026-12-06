# Chọn một cơ chế khởi tạo SDK phù hợp cho ứng dụng

Ứng dụng Java/Spring Boot có thể tích hợp OpenTelemetry theo nhiều cách: nạp Java agent khi JVM khởi động, dùng Spring Boot starter/autoconfiguration hoặc tự cấu hình OpenTelemetry SDK trong ứng dụng. Cả ba cách đều có thể tạo và xuất telemetry, nhưng khác nhau ở nơi sở hữu SDK, phạm vi instrumentation, mức độ kiểm soát và cách quản lý vòng đời.

Quyết định quan trọng nhất là xác định **thành phần nào chịu trách nhiệm khởi tạo và quản lý SDK**. Một ứng dụng nên có một cơ chế chính sở hữu các provider, sampler, readers/processors và exporters. Nếu agent, starter và mã cấu hình thủ công cùng khởi tạo các pipeline chồng lấp, ứng dụng có thể tạo span hoặc metric trùng, dùng cấu hình không nhất quán và khó đóng SDK đúng lúc.

## 1. Ba cơ chế khởi tạo phổ biến

| Cơ chế | SDK được khởi tạo ở đâu? | Phù hợp khi | Đánh đổi chính |
|---|---|---|---|
| OpenTelemetry Java agent | Bên ngoài ứng dụng, lúc JVM khởi động | Muốn instrument nhiều thư viện/framework mà ít sửa mã nguồn | Phụ thuộc JVM startup options và danh sách instrumentation được agent hỗ trợ |
| Spring Boot starter/autoconfiguration | Trong Spring application context | Muốn cấu hình theo dependency và lifecycle của Spring, inject bean rõ ràng | Phụ thuộc khả năng starter và phiên bản tương thích |
| Cấu hình SDK thủ công | Trong mã bootstrap/configuration do ứng dụng sở hữu | Cần kiểm soát sâu provider, sampler, exporter, reader và lifecycle | Nhiều trách nhiệm cấu hình, nâng cấp và vận hành hơn |

```mermaid
flowchart TD
    A[Ứng dụng Java / Spring Boot] --> B{Cơ chế khởi tạo SDK}
    B --> C[Java agent]
    B --> D[Spring Boot starter]
    B --> E[SDK thủ công]
    C --> F[OpenTelemetry API và instrumentation]
    D --> F
    E --> F
    F --> G[Traces / Metrics / Logs]
    G --> H[Exporters]
    H --> I[OpenTelemetry Collector]
```

Sơ đồ thể hiện các lựa chọn kiến trúc. Trong một ứng dụng, hãy chọn một cơ chế chính sở hữu SDK và tránh đăng ký các provider cạnh tranh.

## 2. Trước hết, phân biệt API, SDK và instrumentation

OpenTelemetry có ba lớp thường gặp:

- **API** định nghĩa giao diện mà mã ứng dụng hoặc thư viện gọi, chẳng hạn `Tracer`, `Meter`, `Logger` và `Context`.
- **SDK** cung cấp implementation có khả năng ghi nhận, tổng hợp, lấy mẫu và xử lý telemetry.
- **Instrumentation** kết nối các điểm thực thi của framework/thư viện với API, ví dụ tự tạo span khi có HTTP request hoặc JDBC query.

Thư viện Java dùng chung thường chỉ nên phụ thuộc OpenTelemetry API. Thư viện có thể tạo span hoặc ghi metric nhưng không tự đăng ký global SDK, không tự chọn Collector và không tự khởi tạo exporter. Ứng dụng chủ quản quyết định dùng agent, starter hay SDK thủ công.

Java agent vừa cung cấp SDK vừa nạp nhiều instrumentation modules. Spring Boot starter thường tự cấu hình SDK và các integration được hỗ trợ trong phạm vi starter. Với cấu hình thủ công, ứng dụng tự tạo SDK và chủ động thêm instrumentation cần thiết. Vì thế, việc chỉ thêm `opentelemetry-api` vào dependency không tự làm telemetry được xuất đi; runtime vẫn cần một SDK hoặc implementation tương ứng.

## 3. Chọn Java agent khi muốn instrumentation rộng với ít thay đổi mã

Java agent được nạp bằng `-javaagent` trước khi ứng dụng Spring Boot bắt đầu. Agent biến đổi bytecode của những thư viện được hỗ trợ, tạo các span kỹ thuật cho HTTP server/client, JDBC, messaging và các điểm tích hợp khác tùy phiên bản.

Ví dụ:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar checkout-service.jar
```

Hoặc cấu hình qua biến môi trường:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
```

Agent là lựa chọn phù hợp khi:

- Nhóm vận hành có thể sửa JVM startup command hoặc container image.
- Muốn quan sát các thư viện/framework phổ biến mà không sửa từng call site.
- Cần áp dụng cấu hình tương đối đồng nhất cho nhiều ứng dụng.
- Muốn thử nghiệm hoặc triển khai telemetry trước khi thay đổi mã nghiệp vụ.

Agent có thể không phù hợp khi nền tảng không cho phép thêm JVM argument, ứng dụng cần kiểm soát toàn bộ bootstrap trong Spring context hoặc thư viện được dùng chưa có instrumentation tương thích. Hãy kiểm tra danh sách hỗ trợ của đúng phiên bản agent thay vì giả định mọi HTTP client, JDBC driver hoặc broker đều được tự động đo.

### Agent vẫn có thể dùng với instrumentation thủ công

Ứng dụng có thể dùng OpenTelemetry API để thêm span nghiệp vụ trong khi agent tạo span kỹ thuật. Ví dụ, agent đo HTTP/JDBC còn mã ứng dụng tạo span `orders.validate_credit_limit`. Các span thủ công sẽ dùng SDK do agent cung cấp nếu lấy API từ global instance hoặc được nối đúng với runtime đó.

Không thêm một Spring Boot starter hoặc một SDK thủ công khác chỉ để lấy tracer nếu agent đã sở hữu SDK. Chỉ phối hợp các cơ chế này khi tài liệu của phiên bản đang dùng mô tả rõ cách tích hợp và các instrumentation chồng lấp đã được kiểm soát.

## 4. Chọn Spring Boot starter/autoconfiguration khi muốn tích hợp theo Spring

Spring Boot starter phù hợp khi nhóm muốn khai báo OpenTelemetry như dependency của ứng dụng, dùng cấu hình ngoài và tích hợp với Spring application lifecycle. Starter/autoconfiguration có thể tạo các provider, exporter và integration được hỗ trợ, sau đó cung cấp đối tượng cần thiết cho các bean trong Spring context.

Dependency thường được khai báo theo artifact của OpenTelemetry Spring Boot starter và quản lý phiên bản bằng BOM tương ứng:

```xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-spring-boot-starter</artifactId>
    <version>${otel.instrumentation.version}</version>
</dependency>
```

Tên artifact, phiên bản và phạm vi Spring Boot được hỗ trợ cần được xác minh theo release đang sử dụng. Nên dùng BOM hoặc dependency management được dự án OpenTelemetry khuyến nghị để tránh ghép các module có phiên bản không tương thích.

Với cách này, cấu hình có thể được đưa vào môi trường triển khai mà không cần tự viết toàn bộ bootstrap:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Ứng dụng có thể inject `OpenTelemetry`, `Tracer` hoặc các thành phần được starter cung cấp qua constructor. Ví dụ:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

@Service
public class OrderService {
    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.acme.orders", "1.0.0");
    }

    public void validate(Order order) {
        Span span = tracer.spanBuilder("orders.validate").startSpan();
        try (Scope scope = span.makeCurrent()) {
            validateOrder(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateOrder(Order order) {
        // Business validation.
    }
}
```

Đoạn mã minh họa việc inject OpenTelemetry do ứng dụng cung cấp. Các import `OpenTelemetry`, `Tracer`, `Span`, `Scope` và `StatusCode` cần được khai báo từ OpenTelemetry API. Cách inject cụ thể phụ thuộc bean mà starter đăng ký và phiên bản đang dùng.

Starter phù hợp khi:

- Ứng dụng đã dùng Spring Boot và muốn quản lý cấu hình theo môi trường.
- Muốn inject OpenTelemetry components qua dependency injection.
- Muốn SDK được tạo và đóng theo Spring application lifecycle.
- Muốn giữ instrumentation và dependency hiển thị trong build file.

Kiểm tra tài liệu starter để biết integration nào tự bật, provider nào được tạo và cách override cấu hình. Không suy ra rằng mọi tính năng của Java agent đều có trong starter; phạm vi instrument có thể khác nhau.

## 5. Chọn SDK thủ công khi cần quyền kiểm soát chi tiết

Tự cấu hình SDK phù hợp khi ứng dụng có yêu cầu đặc biệt về sampler, Resource, propagator, processor, reader, exporter hoặc lifecycle. Ví dụ, một nền tảng nội bộ có thể cần exporter riêng, nhiều reader có mục đích rõ ràng hoặc policy sampling theo quy tắc nghiệp vụ.

Với cách này, ứng dụng thường tạo các thành phần như:

- `Resource` để mô tả service name, version, environment và runtime.
- `SdkTracerProvider` cùng sampler và `SpanProcessor`.
- `SdkMeterProvider` cùng `MetricReader` và aggregation.
- `SdkLoggerProvider` cùng log processors nếu ứng dụng dùng Logs SDK.
- `ContextPropagators` để cấu hình W3C Trace Context/Baggage hoặc định dạng khác được hỗ trợ.
- `OpenTelemetrySdk` để kết nối các provider và cung cấp API.

Ví dụ rút gọn cho trace pipeline:

```java
Resource resource = Resource.getDefault().merge(
        Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api")));

SpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setResource(resource)
        .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .setPropagators(ContextPropagators.create(
                W3CTraceContextPropagator.getInstance()))
        .build();
```

Đây là ví dụ cho traces, không phải cấu hình hoàn chỉnh cho cả ba tín hiệu. Nếu cần metrics và logs, ứng dụng phải cấu hình `SdkMeterProvider` và `SdkLoggerProvider` cùng reader/processor/exporter tương ứng. Cần đóng các provider theo vòng đời ứng dụng để flush dữ liệu đang chờ và giải phóng tài nguyên.

SDK thủ công phù hợp khi:

- Cần policy hoặc thành phần SDK không được starter hỗ trợ.
- Muốn kiểm soát chính xác provider, reader, processor và exporter.
- Có yêu cầu lifecycle đặc thù hoặc runtime không dùng Spring Boot autoconfiguration.
- Đội phát triển đủ khả năng duy trì cấu hình, nâng cấp và kiểm thử pipeline.

Đổi lại, ứng dụng phải chịu trách nhiệm tránh đăng ký global nhiều lần, khởi tạo trước khi instrumentation sử dụng API, đóng provider khi shutdown và kiểm tra exporter/Collector. Không nên chọn cấu hình thủ công chỉ vì muốn thay đổi một vài thuộc tính đã có thể đặt qua biến môi trường.

## 6. Nếu ứng dụng đang dùng Actuator và Micrometer

Spring Boot Actuator và Micrometer thường đã cung cấp health endpoints, metrics abstraction và tracing integration. Đây là một phần quan trọng khi chọn cách tích hợp OpenTelemetry, vì ứng dụng có thể đang phát telemetry qua Micrometer thay vì gọi OpenTelemetry API trực tiếp.

Phân biệt các thành phần:

| Thành phần | Vai trò |
|---|---|
| Spring Boot Actuator | Expose health, info và các endpoint quản trị/quan sát |
| Micrometer Metrics | API facade để ghi và tổng hợp metrics trong hệ sinh thái Spring |
| Micrometer OTLP registry | Xuất metrics do Micrometer quản lý qua OTLP |
| Micrometer Tracing bridge cho OpenTelemetry | Kết nối abstraction tracing của Micrometer với OpenTelemetry |
| OpenTelemetry SDK | API/SDK và pipeline telemetry gốc của OpenTelemetry |

Nếu ứng dụng đã dùng Micrometer rộng rãi, có thể tiếp tục dùng các abstraction đó và chọn registry/bridge phù hợp. Nếu ứng dụng muốn dùng OpenTelemetry Metrics API trực tiếp, hãy xác định cách metrics từ Micrometer và OpenTelemetry được xuất để không tạo hai chuỗi metric giống nhau.

Đối với tracing, không bật đồng thời nhiều integration cùng instrument một request hoặc client call mà không có thiết kế rõ. Ví dụ, Java agent và Micrometer Tracing bridge có thể tạo các span cho cùng một ranh giới nếu cả hai được cấu hình chồng lấp. Hãy xác định thành phần nào tạo server/client spans và kiểm tra trace thực tế.

Actuator không tự nó là OpenTelemetry SDK. Việc có `/actuator/health` hoặc `/actuator/metrics` không có nghĩa traces, metrics và logs đã được export qua OTLP. Cần cấu hình registry, bridge, SDK hoặc agent tương ứng.

## 7. Ma trận chọn cơ chế theo tình huống

| Tình huống | Lựa chọn nên xem xét trước | Lý do |
|---|---|---|
| Ứng dụng legacy, khó sửa mã nguồn, có thể thay JVM args | Java agent | Instrument nhiều thư viện mà không cần sửa call site |
| Ứng dụng Spring Boot mới, muốn dependency và bean rõ ràng | Spring Boot starter | Tích hợp autoconfiguration và lifecycle của Spring |
| Cần sampler/exporter/reader hoặc lifecycle tùy biến sâu | SDK thủ công | Kiểm soát trực tiếp các provider và pipeline |
| Thư viện Java dùng chung | OpenTelemetry API | Thư viện instrument nhưng không áp đặt SDK lên ứng dụng chủ quản |
| Ứng dụng đã dùng Micrometer/Actuator rộng | Micrometer bridge/registry hoặc một integration được chọn rõ | Tận dụng abstraction hiện có và tránh xuất trùng |
| Nền tảng không cho phép thêm `-javaagent` | Starter hoặc SDK thủ công | SDK được tạo trong ứng dụng |

Không có cơ chế tốt nhất cho mọi ứng dụng. Hãy đánh giá quyền kiểm soát JVM, phạm vi thư viện cần instrument, yêu cầu Spring lifecycle, mức độ tùy biến pipeline và năng lực vận hành của nhóm.

## 8. Dùng một SDK owner và tránh instrumentation trùng

Đây là nguyên tắc quan trọng nhất khi kết hợp các thành phần:

1. Chọn agent, starter hoặc mã bootstrap thủ công làm cơ chế chính sở hữu SDK.
2. Để các thư viện nghiệp vụ chỉ phụ thuộc OpenTelemetry API.
3. Xác định instrumentation tự động nào được bật bởi cơ chế đã chọn.
4. Chỉ thêm instrumentation thủ công cho ranh giới nghiệp vụ chưa được đo.
5. Kiểm tra xem Micrometer bridge, Java agent hoặc Spring integration có cùng tạo span/metric cho một thao tác không.
6. Đảm bảo chỉ một nơi chịu trách nhiệm đóng các provider mà nó sở hữu.

Một số cấu hình lai có thể hợp lệ nếu có mục đích rõ ràng, ví dụ agent cung cấp instrumentation nhưng một integration khác chỉ dùng API hoặc bridge được tài liệu hỗ trợ. Tuy nhiên, không nên tạo hai `SdkTracerProvider` hoặc hai global SDK độc lập rồi kỳ vọng chúng tự chia sẻ context và sampling.

## 9. Cấu hình chung cần có dù chọn cơ chế nào

Ba cách khởi tạo vẫn cần thống nhất các thông tin cốt lõi:

| Nhóm cấu hình | Ví dụ | Mục đích |
|---|---|---|
| Resource | `service.name`, `service.version`, `deployment.environment.name` | Nhận diện nguồn phát telemetry |
| OTLP exporter | Endpoint, protocol, TLS, authentication | Gửi dữ liệu đến Collector |
| Sampling | `parentbased_traceidratio`, tỷ lệ `0.10` | Kiểm soát lượng trace được ghi nhận |
| Propagation | `tracecontext,baggage` | Nối trace và metadata qua dịch vụ |
| Metrics collection | Interval, temporality, aggregation | Kiểm soát chu kỳ và cách xuất metrics |
| Logs | Severity, body, attributes, timestamp | Giữ log có cấu trúc và ngữ cảnh |

Ví dụ cấu hình bằng biến môi trường theo quy ước OpenTelemetry:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.2,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
```

Tên cấu hình được hỗ trợ có thể khác giữa Java agent, SDK autoconfigure, starter và các integration Micrometer. Kiểm tra tài liệu của đúng phiên bản; không giả định mọi thuộc tính của agent đều được starter đọc hoặc mọi property của Spring đều được SDK hiểu.

## 10. Quản lý lifecycle và shutdown

SDK cần được khởi tạo trước khi instrumentation lấy tracer, meter hoặc logger. Với Java agent, quá trình này diễn ra trong lúc JVM khởi động. Với starter, Spring application context quản lý bean và lifecycle theo integration. Với SDK thủ công, ứng dụng phải quản lý thứ tự tạo provider và đóng chúng khi dừng.

Khi shutdown:

- Dừng nhận công việc mới theo lifecycle ứng dụng.
- Cho các request hoặc task đang chạy hoàn tất theo shutdown grace period.
- Gọi flush/shutdown hoặc `close()` trên các provider do ứng dụng sở hữu.
- Cho exporter đủ thời gian gửi dữ liệu đang chờ.
- Tránh đóng SDK từ mỗi request hoặc đóng cùng provider nhiều lần ở nhiều bean không phối hợp.

Nếu agent hoặc starter đã quản lý SDK, không tự đóng global provider từ một bean tùy ý. Hãy dùng lifecycle được integration đó hỗ trợ. Nếu tự cấu hình, tạo một bean hoặc lifecycle owner duy nhất để đóng provider.

## 11. Kiểm thử cơ chế đã chọn

Sau khi tích hợp, kiểm tra theo từng ranh giới:

1. **Bootstrap**: xác nhận đúng agent/starter/manual configuration được kích hoạt và chỉ có một SDK owner chính.
2. **Resource**: kiểm tra `service.name`, version và environment.
3. **Traces**: gửi request HTTP, gọi downstream và truy vấn JDBC; xác nhận span kind, parent, attributes và propagation.
4. **Metrics**: ghi Counter/Histogram và xác nhận reader thu thập, exporter gửi đúng temporality.
5. **Logs**: phát log có severity, body và trace/span correlation nếu được cấu hình.
6. **Collector**: xác nhận receiver nhận OTLP và pipeline chuyển dữ liệu đến backend.
7. **Shutdown**: dừng ứng dụng có kiểm soát và kiểm tra dữ liệu cuối được flush theo khả năng pipeline.
8. **Duplicate check**: xem trace và metrics để phát hiện span hoặc chuỗi metric bị tạo trùng.

Unit test có thể dùng SDK test hoặc in-memory exporter; không cần backend production cho mọi test. Kiểm thử tích hợp riêng xác minh agent/starter, OTLP endpoint và Collector trong môi trường gần production.

## 12. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ thêm `opentelemetry-api` và mong dữ liệu tự xuất | Không có SDK/export pipeline để gửi telemetry | Chọn agent, starter hoặc SDK thủ công |
| Nạp agent đồng thời với starter tạo SDK riêng | Provider hoặc instrumentation chồng lấp | Chọn một SDK owner; chỉ phối hợp khi có cấu hình được hỗ trợ |
| Thư viện tự đăng ký global SDK | Xung đột với ứng dụng chủ quản | Thư viện chỉ phụ thuộc API và để ứng dụng sở hữu SDK |
| Tạo SDK quá muộn sau khi tracer đã được cache | Instrumentation có thể tiếp tục dùng implementation no-op | Khởi tạo trước khi bean hoặc static initializer lấy API |
| Dùng nhiều phiên bản OTel module không đồng bộ | Lỗi classpath hoặc hành vi không tương thích | Dùng BOM/dependency management phù hợp |
| Cho rằng Actuator đồng nghĩa OTLP đã hoạt động | Health/metrics endpoints có nhưng backend không nhận telemetry | Kiểm tra registry, bridge, SDK và exporter |
| Micrometer và agent cùng instrument một request | Span hoặc metric trùng | Xác định ownership theo signal và ranh giới |
| Không đóng SDK thủ công | Dữ liệu cuối có thể chưa flush, tài nguyên còn mở | Quản lý provider lifecycle và shutdown grace period |
| Dùng cấu hình agent cho starter mà không kiểm tra | Một số property không được áp dụng | Đối chiếu tài liệu phiên bản integration thực tế |

## Checklist lựa chọn

- [ ] Xác định ứng dụng có thể thêm JVM agent hay cần SDK trong Spring context.
- [ ] So sánh phạm vi instrumentation của agent và starter theo thư viện thực tế.
- [ ] Chỉ định một thành phần chính sở hữu SDK và lifecycle.
- [ ] Giữ các thư viện dùng chung ở dependency API, không tự khởi tạo SDK.
- [ ] Nếu dùng Micrometer, xác định bridge/registry và tránh xuất trùng.
- [ ] Quản lý phiên bản OTel bằng BOM hoặc dependency management tương thích.
- [ ] Cấu hình Resource, OTLP endpoint, protocol, sampler và propagators.
- [ ] Kiểm tra dữ liệu traces, metrics và logs thực tế trước khi triển khai rộng.
- [ ] Xác minh không có span hoặc metric trùng do nhiều instrumentation.
- [ ] Kiểm tra flush/shutdown và quyền sở hữu provider.

Java agent phù hợp khi cần instrumentation rộng và có thể điều khiển JVM startup; Spring Boot starter phù hợp khi muốn SDK và integration gắn với dependency cùng lifecycle của Spring; cấu hình thủ công phù hợp khi cần kiểm soát pipeline sâu. Dù chọn cách nào, hãy xác định rõ một SDK owner, giữ thư viện dùng chung ở mức API và kiểm tra sự phối hợp với Micrometer. Cách lựa chọn này giúp ứng dụng Java/Spring Boot thu thập traces, metrics và logs nhất quán mà không tạo pipeline chồng lấp hoặc khó vận hành.
