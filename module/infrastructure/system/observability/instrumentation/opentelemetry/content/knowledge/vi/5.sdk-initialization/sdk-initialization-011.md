# Quản lý SDK trong ứng dụng độc lập và ứng dụng do framework quản lý

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích trách nhiệm khởi tạo, cấu hình và đóng OpenTelemetry SDK trong vòng đời ứng dụng.
- Phân biệt ứng dụng độc lập tự quản lý SDK với ứng dụng giao việc quản lý cho Spring container hoặc cơ chế auto-configuration.
- Thiết kế một SDK dùng chung cho traces, metrics và logs, với resource, sampler, exporter và processor phù hợp.
- Tổ chức dependency injection để mã nghiệp vụ sử dụng OpenTelemetry API mà không tự tạo SDK.
- Quản lý shutdown, flush và xử lý lỗi export khi ứng dụng dừng.
- Nhận biết xung đột do khởi tạo nhiều SDK, đăng ký global nhiều lần hoặc kết hợp các cơ chế instrumentation chồng lặp.

## 1. Vì sao cần quản lý vòng đời SDK?

OpenTelemetry SDK là thành phần thực thi việc tạo và xuất telemetry. SDK tiếp nhận các thao tác từ API, quản lý provider cho traces, metrics và logs, áp dụng cấu hình resource và sampling, xử lý dữ liệu qua processor rồi gửi đến backend bằng exporter.

SDK thường tạo ra các thành phần có trạng thái và tài nguyên cần được quản lý:

- Batch processor giữ các span hoặc log record trong bộ đệm trước khi gửi.
- Metric reader thu thập và xuất các phép đo theo chu kỳ.
- Exporter quản lý kết nối, timeout và việc truyền dữ liệu.
- Provider giữ cấu hình và tài nguyên cho từng loại tín hiệu.
- SDK có thể đăng ký một đối tượng OpenTelemetry toàn cục để các thư viện trong tiến trình cùng sử dụng.

Nếu ứng dụng tạo SDK nhiều lần, telemetry có thể bị chia thành nhiều pipeline, xuất trùng, dùng resource khác nhau hoặc tiêu tốn tài nguyên không cần thiết. Nếu SDK bị đóng quá sớm, dữ liệu đang nằm trong bộ đệm có thể không được gửi. Nếu ứng dụng dừng mà không đóng SDK đúng cách, các luồng export và tài nguyên nền có thể không được giải phóng như mong đợi.

Vì vậy, việc quản lý SDK phải gắn với vòng đời của tiến trình hoặc application context. SDK được khởi tạo một lần ở điểm bootstrap, được chia sẻ cho các thành phần cần instrument và được đóng sau khi ứng dụng đã ngừng nhận công việc cần quan sát.

## 2. Các thành phần trong một SDK

Một cấu hình SDK đầy đủ thường có các lớp sau:

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Resource | Mô tả dịch vụ và môi trường phát telemetry | service.name, service.version |
| Tracer provider | Tạo và quản lý tracer, sampler và span processor | SdkTracerProvider |
| Meter provider | Tạo meter, metric reader và bộ tổng hợp | SdkMeterProvider |
| Logger provider | Tạo logger và log record processor | SdkLoggerProvider |
| Processor / reader | Gom, xử lý và điều phối dữ liệu trước khi export | BatchSpanProcessor, PeriodicMetricReader |
| Exporter | Gửi telemetry đến Collector hoặc backend | OTLP gRPC exporter |
| Propagators | Truyền trace context qua ranh giới dịch vụ | W3C Trace Context |
| OpenTelemetry SDK | Kết hợp các provider và propagator thành một đối tượng sử dụng chung | OpenTelemetrySdk |

Ba loại tín hiệu có provider riêng, nhưng thường cần dùng chung resource để backend nhận diện cùng một dịch vụ. Các processor và exporter cũng được cấu hình theo từng loại tín hiệu. Một ứng dụng chỉ cần những tín hiệu mà nó thực sự sử dụng; không bắt buộc phải tạo cả ba provider trong mọi trường hợp.

OpenTelemetry API và SDK có vai trò khác nhau. Mã nghiệp vụ và thư viện nên phụ thuộc API để lấy tracer, meter hoặc logger. Thành phần khởi động ứng dụng mới quyết định SDK, exporter, sampler và cách quản lý vòng đời. Cách tách này giúp thư viện không áp đặt backend hoặc cấu hình telemetry lên ứng dụng sử dụng nó.

## 3. Hai mô hình sở hữu SDK

Có hai câu hỏi cần trả lời khi thiết kế:

1. Thành phần nào tạo và cấu hình SDK?
2. Thành phần nào chịu trách nhiệm đóng SDK khi ứng dụng dừng?

Với ứng dụng độc lập, mã bootstrap của ứng dụng thường sở hữu cả hai trách nhiệm. Với ứng dụng do framework quản lý, Spring container hoặc starter có thể tạo SDK, đưa nó vào dependency injection và đóng nó theo vòng đời application context.

| Khía cạnh | Ứng dụng độc lập | Ứng dụng do framework quản lý |
|---|---|---|
| Điểm khởi tạo | main hoặc bootstrap của ứng dụng | Auto-configuration hoặc cấu hình bean |
| Nơi lưu SDK | Đối tượng được bootstrap tạo và truyền cho thành phần khác | Container quản lý bean dùng chung |
| Dependency injection | Ứng dụng tự truyền qua constructor hoặc factory | Spring inject bean theo kiểu |
| Shutdown | Bootstrap đóng SDK sau khi ứng dụng dừng công việc | Container gọi destroy method khi context đóng |
| Cấu hình | Mã khởi tạo và cấu hình môi trường | Properties, biến môi trường hoặc bean tùy integration |
| Trách nhiệm chính | Nhóm phát triển ứng dụng | Starter/framework và nhóm cấu hình ứng dụng, tùy mô hình |

Điều quan trọng là chỉ có một nơi chịu trách nhiệm chính cho SDK trong một tiến trình. Nếu Java agent hoặc starter đã tạo và quản lý SDK, ứng dụng không nên tự tạo thêm một SDK khác cho cùng luồng telemetry nếu không có thiết kế riêng rõ ràng.

## 4. Quản lý SDK trong ứng dụng Java độc lập

Ứng dụng độc lập là chương trình tự điều khiển điểm bắt đầu và kết thúc, chẳng hạn một tiến trình Java chạy batch job, worker hoặc ứng dụng có bootstrap riêng. Mã khởi động có thể tạo SDK, truyền đối tượng OpenTelemetry cho các thành phần cần dùng và đóng SDK trong khối finally.

### 4.1. Tạo SDK tại điểm bootstrap

Ví dụ sau minh họa cấu hình ba provider và xuất qua OTLP gRPC. Cần dùng các artifact OpenTelemetry SDK và OTLP exporter có phiên bản tương thích; có thể quản lý phiên bản bằng OpenTelemetry BOM.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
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

public final class TelemetryBootstrap {
    private TelemetryBootstrap() {}

    public static OpenTelemetrySdk create() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(
                Attributes.of(
                    AttributeKey.stringKey("service.name"), "order-worker",
                    AttributeKey.stringKey("service.version"), "1.4.0",
                    AttributeKey.stringKey("deployment.environment.name"), "production"
                )
            )
        );

        var spanExporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        var metricExporter = OtlpGrpcMetricExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        var logExporter = OtlpGrpcLogRecordExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
            .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
            .build();

        SdkMeterProvider meterProvider = SdkMeterProvider.builder()
            .setResource(resource)
            .registerMetricReader(
                PeriodicMetricReader.builder(metricExporter).build()
            )
            .build();

        SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
            .setResource(resource)
            .addLogRecordProcessor(
                BatchLogRecordProcessor.builder(logExporter).build()
            )
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setLoggerProvider(loggerProvider)
            .setPropagators(
                ContextPropagators.create(W3CTraceContextPropagator.getInstance())
            )
            .build();
    }
}
~~~

Ví dụ tập trung vào cấu trúc quản lý. Endpoint, TLS, xác thực, sampling, chu kỳ metric và chính sách batch cần được điều chỉnh theo môi trường. Nếu ứng dụng chỉ dùng traces, có thể bỏ meter provider và logger provider cùng exporter tương ứng. Nếu cần truyền baggage, hãy cấu hình thêm propagator tương ứng thay vì giả định W3C Trace Context tự động mang mọi loại context.

Resource được tạo một lần và dùng chung cho các provider. Sampler được đặt tại tracer provider; metric reader điều phối việc export metric; batch processor gom span và log record. Không nên tạo exporter hoặc provider mới mỗi khi xử lý một yêu cầu.

### 4.2. Truyền SDK cho các thành phần sử dụng

Sau khi tạo SDK, bootstrap có thể truyền giao diện OpenTelemetry vào các thành phần cần instrument:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class OrderWorker {
    private final Tracer tracer;

    public OrderWorker(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.order-worker");
    }

    public void processOrder() {
        var span = tracer.spanBuilder("order.process").startSpan();
        try {
            // Xử lý công việc của worker.
        } catch (RuntimeException exception) {
            span.recordException(exception);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

Đoạn mã minh họa việc lấy Tracer từ đối tượng OpenTelemetry được truyền vào. Trong xử lý thực tế, cần đặt span vào context hiện hành bằng Scope khi các thao tác lồng nhau phải tiếp tục trace; ví dụ rút gọn trên chỉ minh họa cách lấy tracer và kết thúc span.

Truyền qua constructor giúp quan hệ phụ thuộc rõ ràng và thuận tiện kiểm thử. Thành phần nghiệp vụ không cần biết exporter đang gửi đến đâu, Collector chạy ở đâu hoặc SDK sử dụng sampler nào.

### 4.3. Đóng SDK khi ứng dụng dừng

Bootstrap chịu trách nhiệm đóng SDK sau khi ứng dụng đã ngừng nhận công việc và các tác vụ đang chạy đã được xử lý hoặc hủy theo chính sách:

~~~java
public final class Main {
    public static void main(String[] args) {
        var openTelemetry = TelemetryBootstrap.create();

        try {
            var worker = new OrderWorker(openTelemetry);
            worker.runUntilStopped();
        } finally {
            openTelemetry.close();
        }
    }
}
~~~

Tên phương thức runUntilStopped() là minh họa cho vòng lặp hoặc cơ chế chờ của ứng dụng. Trong hệ thống thực tế, trình tự shutdown nên gồm ngừng nhận công việc mới, chờ hoặc kết thúc công việc đang chạy, sau đó đóng SDK. Đóng SDK khi worker vẫn đang tạo span có thể làm các thao tác cuối cùng không được export đầy đủ.

Việc đóng SDK yêu cầu provider dừng và hoàn tất quá trình shutdown theo khả năng của từng thành phần. Cần cấu hình timeout và queue phù hợp; không thể bảo đảm gửi hết dữ liệu nếu backend mất kết nối hoặc thời gian dừng của tiến trình bị giới hạn.

## 5. Quản lý SDK trong Spring Boot

Spring Boot quản lý application context, dependency injection và vòng đời bean. Vì vậy, SDK có thể được quản lý theo một trong hai cách: dùng integration tự động cấu hình hoặc tự tạo một bean SDK để Spring quản lý.

### 5.1. Dùng Spring Boot starter hoặc auto-configuration

Khi sử dụng OpenTelemetry Spring Boot starter hoặc một integration auto-configuration tương thích, integration chịu trách nhiệm tạo và cấu hình SDK theo phiên bản của nó. Ứng dụng cung cấp các giá trị cấu hình như service name, endpoint OTLP, resource attributes, sampler và protocol qua biến môi trường hoặc cấu hình được integration hỗ trợ.

Ví dụ cấu hình bằng biến môi trường:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Các biến OTEL_* là cách cấu hình chuẩn thường được hỗ trợ bởi OpenTelemetry Java SDK và Java agent. Khả năng ánh xạ trực tiếp từ application.yaml, tên property cụ thể và phạm vi cấu hình phụ thuộc starter hoặc auto-configuration đang dùng. Cần kiểm tra tài liệu đúng phiên bản thay vì giả định mọi integration hỗ trợ cùng một tập property.

Trong mô hình này:

- Integration khởi tạo SDK và các provider theo cấu hình.
- Spring container quản lý các bean mà integration cung cấp.
- Mã ứng dụng lấy OpenTelemetry hoặc API tương ứng qua dependency injection nếu integration cung cấp bean.
- Ứng dụng không tự tạo thêm một bộ provider và exporter song song.

Khi cần span nghiệp vụ, hãy dùng API được integration cung cấp. Không tạo SDK thứ hai chỉ để thêm một tracer tùy chỉnh.

### 5.2. Tự tạo SDK thành bean do Spring quản lý

Một số ứng dụng cần cấu hình riêng hoặc không dùng starter. Khi đó, có thể tạo một bean trả về OpenTelemetrySdk. Spring sẽ quản lý bean và gọi destroy method khi application context đóng.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {

    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(
                Attributes.of(
                    AttributeKey.stringKey("service.name"), "order-service",
                    AttributeKey.stringKey("service.version"), "2.3.1"
                )
            )
        );

        var exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();
    }
}
~~~

Spring tạo bean một lần trong application context và gọi close khi bean bị hủy trong quá trình đóng context. Các service có thể inject kiểu OpenTelemetry vì OpenTelemetrySdk triển khai giao diện đó:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
    }

    public void validate() {
        var span = tracer.spanBuilder("order.validate").startSpan();
        try {
            // Kiểm tra quy tắc đơn hàng.
        } finally {
            span.end();
        }
    }
}
~~~

Ví dụ Spring bean trên chỉ cấu hình tracing để làm rõ ownership và shutdown. Nếu ứng dụng cần metrics hoặc logs, bổ sung các provider và exporter tương ứng vào cùng một OpenTelemetrySdk. Không khai báo thêm một bean SDK khác cho cùng mục đích.

Không kết hợp bean SDK tự tạo với starter đã quản lý SDK nếu chưa có thiết kế tích hợp rõ ràng. Hai cơ chế cùng tạo provider có thể gây trùng instrumentation, exporter và resource.

### 5.3. Java agent trong ứng dụng Spring Boot

Java agent là một lựa chọn khác: agent được nạp vào JVM trước khi ứng dụng khởi động, tự động instrument các framework và thư viện được hỗ trợ, đồng thời quản lý SDK theo cấu hình của agent.

Ví dụ cách khởi chạy:

~~~bash
java -javaagent:/otel/opentelemetry-javaagent.jar -jar order-service.jar
~~~

Khi dùng agent, cấu hình thường được truyền qua OTEL_* environment variables hoặc system properties. Mã ứng dụng có thể bổ sung instrumentation thủ công qua OpenTelemetry API; nếu cần lấy global instance, chỉ truy cập sau khi agent đã khởi tạo theo hướng dẫn của agent.

Không nên vừa bật Java agent vừa bật một integration khác tự instrument cùng thư viện mà không kiểm tra khả năng phối hợp. Hai cơ chế có thể tạo span trùng hoặc hai đường thu thập. Nếu cần dùng đồng thời, phải xác định rõ thành phần nào sở hữu SDK và instrumentation nào được bật hoặc tắt.

## 6. Global OpenTelemetry và dependency injection

OpenTelemetry Java có cơ chế GlobalOpenTelemetry để cung cấp một đối tượng OpenTelemetry dùng chung trong JVM. Cơ chế này hữu ích với thư viện hoặc instrumentation cần truy cập instance do ứng dụng hoặc agent đăng ký.

Global là trạng thái tĩnh trong tiến trình. Việc đăng ký chỉ nên diễn ra một lần ở giai đoạn khởi động. Đăng ký global từ constructor của service, từ nhiều module hoặc từ mỗi lần tạo context có thể gây xung đột và khiến kết quả phụ thuộc thứ tự khởi tạo.

Một số nguyên tắc:

- Ưu tiên constructor injection trong ứng dụng Spring để thấy rõ phụ thuộc và dễ thay thế khi kiểm thử.
- Với ứng dụng độc lập, truyền OpenTelemetry qua constructor hoặc factory thay vì để mọi lớp tự gọi global.
- Chỉ đăng ký global nếu thư viện hoặc agent cần cơ chế này; không đăng ký nhiều lần.
- Không gọi global quá sớm trước khi SDK dự kiến được đăng ký, đặc biệt trong static initializer.
- Không để thư viện dùng chung tự tạo, đăng ký hoặc đóng SDK của ứng dụng chủ.

Nếu dùng Java agent hoặc starter đã quản lý global, hãy tuân theo cơ chế lấy instance do integration quy định. Nếu Spring bean tự tạo SDK nhưng không đăng ký global, hãy inject bean đó; gọi GlobalOpenTelemetry không tự động trỏ đến mọi bean OpenTelemetry do Spring quản lý.

## 7. Quản lý cấu hình theo môi trường

SDK nên nhận cấu hình theo môi trường triển khai thay vì gắn cứng endpoint hoặc thông tin xác thực trong mã nguồn.

Các nhóm cấu hình thường cần:

| Nhóm | Ví dụ | Lý do |
|---|---|---|
| Service identity | service.name, service.version | Nhóm telemetry theo dịch vụ và phiên bản |
| Resource | environment, instance, host hoặc container | Cung cấp ngữ cảnh nguồn phát |
| Export | OTLP endpoint, protocol, TLS | Chọn nơi nhận và cách truyền dữ liệu |
| Sampling | parent-based, trace ID ratio | Kiểm soát lượng trace được giữ |
| Batch và timeout | batch size, schedule delay, export timeout | Cân bằng độ trễ và hiệu quả export |
| Metric | export interval, aggregation | Kiểm soát chu kỳ và cách tổng hợp |
| Bảo mật | credential, certificate, headers | Bảo vệ đường truyền và quyền gửi |

Không đưa token, mật khẩu hoặc chứng thư riêng tư trực tiếp vào source code hoặc file cấu hình được commit. Dùng secret store hoặc cơ chế cấp credential của nền tảng triển khai.

Đồng thời, phải thống nhất một nguồn cấu hình có thẩm quyền cho service.name, service.version và environment. Nếu giá trị được đặt đồng thời trong biến môi trường, system properties và code, hãy kiểm tra quy tắc ưu tiên của integration đang dùng.

## 8. Shutdown, flush và xử lý lỗi export

Shutdown là một phần của quản lý SDK, không phải thao tác phụ. Trước khi đóng SDK, ứng dụng cần hoàn tất hoặc dừng các công việc còn tạo telemetry.

Một trình tự phù hợp:

1. Ngừng nhận request, message hoặc job mới.
2. Chờ các request và tác vụ đang chạy kết thúc trong thời hạn cho phép.
3. Nếu cần, yêu cầu flush dữ liệu đang chờ theo API của provider.
4. Đóng SDK để các provider và processor thực hiện shutdown.
5. Kết thúc tiến trình.

Batch processor và metric reader có thể có chu kỳ export riêng. Dữ liệu vừa được tạo ngay trước shutdown có thể chưa đến kỳ export; cơ chế shutdown/flush giúp hoàn tất phần đang chờ trong giới hạn timeout.

Tuy nhiên, flush không phải cam kết giao nhận tuyệt đối. Nếu Collector hoặc backend mất kết nối, queue đầy, timeout hết hạn hoặc tiến trình bị kill cưỡng bức, một phần telemetry vẫn có thể mất. Cần cấu hình retry, timeout và queue phù hợp ở SDK/Collector, đồng thời theo dõi lỗi export.

Trong Spring Boot, destroy method của bean giúp gắn shutdown SDK với vòng đời application context. Cần bảo đảm graceful shutdown của ứng dụng có đủ thời gian để xử lý công việc đang chạy trước khi SDK bị đóng. Với worker bất đồng bộ, cần dừng executor hoặc consumer theo đúng thứ tự phụ thuộc.

## 9. Phiên bản dependency và tương thích

Các thành phần OpenTelemetry Java được phát hành thành nhiều artifact: API, SDK, exporter và instrumentation. Chúng cần có phiên bản tương thích với nhau. Nên quản lý phiên bản bằng OpenTelemetry BOM để tránh vô tình ghép API, SDK và exporter từ những release không tương thích.

Một số nguyên tắc:

- Không trộn các phiên bản API, SDK và OTLP exporter tùy ý.
- Kiểm tra phiên bản Java tối thiểu của SDK, agent và starter.
- Kiểm tra ma trận tương thích giữa Spring Boot, starter và Java agent.
- Khi nâng cấp, xem các thay đổi về API, semantic conventions, exporter và cấu hình.
- Không để nhiều bản sao thư viện OpenTelemetry khác phiên bản cùng xuất hiện trong classpath nếu không có lý do được kiểm soát.

Java agent, Spring Boot starter và SDK trực tiếp có nhịp phát hành khác nhau. Hãy chọn bộ phiên bản đã được integration hỗ trợ và kiểm tra dependency tree của ứng dụng khi có lỗi khởi tạo hoặc lỗi class loading.

## 10. Kiểm thử việc khởi tạo và quản lý SDK

Kiểm thử nên xác nhận cả dữ liệu được tạo và vòng đời SDK. Có thể dùng InMemorySpanExporter trong unit test để kiểm tra span mà không cần Collector hoặc backend thật.

Ví dụ minh họa:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;

class TelemetryTest {
    @Test
    void exportsFinishedSpanToInMemoryExporter() {
        InMemorySpanExporter exporter = InMemorySpanExporter.create();
        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        try {
            Tracer tracer = openTelemetry.getTracer("test");
            tracer.spanBuilder("test.operation").startSpan().end();

            assertEquals(1, exporter.getFinishedSpanItems().size());
        } finally {
            openTelemetry.close();
        }
    }
}
~~~

Đoạn test cần dependency kiểm thử OpenTelemetry SDK testing tương thích với phiên bản SDK. SimpleSpanProcessor phù hợp với ví dụ test nhỏ vì export ngay khi span kết thúc; production thường dùng batch processor để tránh gửi đồng bộ trên đường xử lý nghiệp vụ.

Ngoài unit test, cần có kiểm tra tích hợp:

- Ứng dụng chỉ khởi tạo một bộ SDK/provider theo thiết kế.
- Resource có service.name, version và environment đúng.
- Span được tạo và trace context truyền qua lời gọi dịch vụ.
- Metric và log xuất được nếu ứng dụng bật các provider tương ứng.
- Collector nhận đúng tín hiệu và chuyển đến backend.
- Khi ứng dụng dừng bình thường, dữ liệu cuối cùng được flush trong thời hạn cho phép.
- Khi backend tạm thời không khả dụng, ứng dụng vẫn xử lý nghiệp vụ theo chính sách đã định và có chỉ số lỗi export để điều tra.

## 11. Những lỗi quản lý SDK thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo SDK trong mỗi service hoặc request | Nhiều provider, exporter và luồng nền | Tạo một SDK ở bootstrap hoặc một bean dùng chung |
| Thư viện tự đăng ký global | Xung đột với SDK do ứng dụng hoặc agent quản lý | Thư viện chỉ phụ thuộc OpenTelemetry API |
| Starter và Java agent cùng instrument một thư viện | Span trùng hoặc dữ liệu bị ghi hai lần | Chọn một cơ chế chính hoặc cấu hình loại trừ rõ ràng |
| Không đóng SDK | Dữ liệu còn trong batch và tài nguyên chưa được giải phóng | Đóng SDK trong finally hoặc destroy method |
| Đóng SDK trước khi worker dừng | Span cuối cùng có thể không được export | Dừng nhận việc, drain worker rồi đóng SDK |
| Tạo SDK bean nhưng service dùng GlobalOpenTelemetry | Service có thể nhận no-op hoặc instance khác | Inject OpenTelemetry bean đang được Spring quản lý |
| Gọi đăng ký global nhiều lần | Khởi tạo thất bại hoặc phụ thuộc thứ tự | Đăng ký một lần tại bootstrap |
| Trộn phiên bản artifact | Lỗi runtime hoặc lỗi class loading | Dùng BOM và kiểm tra dependency tree |
| Chỉ kiểm tra SDK khởi tạo thành công | Không phát hiện Collector/backend không nhận dữ liệu | Kiểm tra telemetry từ nguồn đến backend |

## 12. Chọn mô hình quản lý phù hợp

Với một Java worker hoặc chương trình độc lập, hãy tạo SDK trong bootstrap, truyền OpenTelemetry vào các thành phần và đóng SDK sau khi worker dừng. Mô hình này làm rõ quyền sở hữu và giúp ứng dụng tự kiểm soát trình tự shutdown.

Với Spring Boot, ưu tiên một integration auto-configuration phù hợp nếu nó đáp ứng nhu cầu instrumentation và cấu hình. Nếu cần tự kiểm soát SDK, tạo một bean duy nhất và để Spring quản lý destroy lifecycle. Các service chỉ inject API để tạo span, meter hoặc log record.

Với Java agent, để agent sở hữu việc khởi tạo SDK và instrumentation tự động. Mã ứng dụng có thể bổ sung instrumentation thủ công thông qua instance mà agent cung cấp. Tránh tạo thêm provider song song hoặc bật nhiều instrumentation chồng lặp.

Dù chọn mô hình nào, cần xác định rõ ai tạo SDK, ai cấu hình resource và exporter, ai đóng SDK, và cách kiểm tra dữ liệu đã đến Collector/backend. Một ranh giới ownership rõ ràng giúp ứng dụng Java/Spring Boot duy trì telemetry nhất quán trong suốt vòng đời từ startup đến shutdown.

## Kết luận

Quản lý OpenTelemetry SDK là quản lý vòng đời của các provider, processor, reader và exporter tạo nên pipeline telemetry. Ứng dụng độc lập thường khởi tạo SDK tại bootstrap, truyền OpenTelemetry qua dependency injection và đóng SDK sau khi công việc kết thúc. Ứng dụng Spring Boot có thể giao việc này cho starter/auto-configuration hoặc tạo một bean SDK duy nhất để Spring quản lý. Khi dùng Java agent, agent thường sở hữu SDK và instrumentation tự động. Cần tránh tạo nhiều SDK hoặc đăng ký global nhiều lần, đồng thời bảo đảm shutdown có thời gian flush dữ liệu và các phiên bản dependency tương thích.
