# Lựa chọn OpenTelemetry Java agent, SDK hoặc tích hợp framework để gửi đến Jaeger

Ứng dụng Java có thể gửi distributed trace đến Jaeger v2 theo nhiều cách. Lựa chọn phổ biến nhất là gắn **OpenTelemetry Java agent** vào JVM để tự động instrument thư viện và framework; dùng **OpenTelemetry SDK** khi cần kiểm soát vòng đời telemetry và tạo span thủ công; hoặc dùng **tích hợp framework** như OpenTelemetry Spring Boot starter hay Micrometer Tracing bridge khi ứng dụng đã theo một hệ sinh thái framework cụ thể.

Cả ba cách đều có thể xuất trace bằng OTLP đến Jaeger. Khác biệt chính nằm ở mức độ thay đổi mã nguồn, khả năng tự động instrument, quyền kiểm soát cấu hình và cách ứng dụng quản lý SDK. Trước khi chọn, hãy xác định ứng dụng cần quan sát những lời gọi nào, có cần custom span hay không, và hiện tại ứng dụng đã dùng thư viện tracing nào.

Jaeger v2 là backend nhận, lưu và truy vấn trace. Ứng dụng Java tạo span bằng OpenTelemetry rồi gửi qua OTLP gRPC hoặc OTLP HTTP đến receiver của Jaeger hoặc OpenTelemetry Collector. Jaeger không tự instrument mã Java; chất lượng trace phụ thuộc vào agent, SDK, framework instrumentation và context propagation trong ứng dụng.

## So sánh ba phương án tích hợp

| Phương án | Cách hoạt động | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **OpenTelemetry Java agent** | Gắn agent vào JVM bằng **-javaagent**; agent tự instrument nhiều thư viện và framework phổ biến | Muốn có trace nhanh, ít sửa mã nguồn, ứng dụng dùng thư viện được hỗ trợ | Cần kiểm tra thư viện được instrument, cấu hình agent và tránh instrument trùng với starter/agent khác |
| **OpenTelemetry SDK** | Ứng dụng khởi tạo SDK, exporter và span processor; có thể tạo span thủ công hoặc tích hợp instrumentation libraries | Cần kiểm soát chính xác lifecycle, resource, sampling, exporter hoặc tích hợp sâu với mã nghiệp vụ | Cần tự quản lý khởi tạo, shutdown, context và instrumentation cho các thư viện |
| **Framework integration** | Starter hoặc bridge tích hợp OpenTelemetry vào lifecycle và abstraction của framework | Ứng dụng Spring Boot hoặc đã dùng Micrometer Tracing | Cần chọn đúng starter/bridge và tránh cấu hình nhiều SDK hoặc nhiều lớp instrumentation cùng lúc |

Không có một phương án bắt buộc cho mọi ứng dụng. Java agent thường là điểm bắt đầu nhanh cho ứng dụng hiện hữu; SDK thích hợp khi cần chủ động tạo span và kiểm soát; framework integration hữu ích khi muốn cấu hình theo chuẩn của framework và tận dụng dependency injection hoặc observability abstraction sẵn có.

~~~mermaid
flowchart TD
    A["Ứng dụng Java"] --> B{"Mức tích hợp cần thiết?"}
    B -->|"Tự động instrument, ít sửa code"| C["OpenTelemetry Java agent"]
    B -->|"Kiểm soát SDK và custom span"| D["OpenTelemetry SDK"]
    B -->|"Tích hợp theo framework"| E["Spring Boot starter / Micrometer bridge"]
    C --> F["OpenTelemetry OTLP exporter"]
    D --> F
    E --> F
    F -->|"OTLP gRPC :4317 hoặc HTTP :4318"| G["Jaeger v2 / OTel Collector"]
    G --> H[("Trace storage")]
    H --> I["Jaeger UI"]
~~~

## Chuẩn bị Jaeger v2 nhận OTLP

Trước khi cấu hình Java, cần bảo đảm Jaeger v2 hoặc Collector trung gian đã bật OTLP receiver và ứng dụng có thể truy cập endpoint đó. Với Jaeger local dùng cấu hình mặc định, các cổng OTLP thường là:

| Endpoint | Giao thức | Dùng cho |
| --- | --- | --- |
| **localhost:4317** | OTLP gRPC | Java exporter dùng gRPC |
| **localhost:4318** | OTLP HTTP/protobuf | Java exporter dùng HTTP |
| **localhost:16686** | HTTP | Jaeger UI và Query API |

Ví dụ chạy Jaeger v2 all-in-one bằng container:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:<jaeger-version>
~~~

Thay **<jaeger-version>** bằng tag Jaeger v2 đã chọn và cố định trong môi trường. Nếu Jaeger chạy trong container hoặc Kubernetes, **localhost** từ ứng dụng có thể trỏ đến chính container/Pod của ứng dụng. Khi hai workload ở hai container khác nhau, dùng DNS/service name có thể phân giải từ mạng của ứng dụng, ví dụ **http://jaeger:4317** hoặc **http://jaeger-collector.observability.svc.cluster.local:4317**.

Với môi trường production, có thể đặt OpenTelemetry Collector giữa ứng dụng và Jaeger để tập trung TLS, authentication, batching, sampling và retry. Khi đó Java agent/SDK gửi đến endpoint của Collector; Collector mới chuyển trace đến Jaeger storage pipeline.

## Phương án 1: OpenTelemetry Java agent

Java agent là cách nhanh để instrument ứng dụng Java hiện hữu. Agent được nạp khi JVM khởi động, quan sát các thư viện được hỗ trợ và tự tạo span cho các thao tác như HTTP server/client, servlet, JDBC, một số framework, messaging client và các thành phần phổ biến khác.

Agent không yêu cầu thay đổi logic nghiệp vụ chỉ để tạo span cơ bản. Tuy nhiên, phạm vi instrument phụ thuộc vào phiên bản agent, framework và thư viện đang dùng. Với thư viện nội bộ hoặc thao tác nghiệp vụ riêng, vẫn có thể cần custom instrumentation hoặc API OpenTelemetry.

### Tải và cố định Java agent

Tải file **opentelemetry-javaagent.jar** từ trang phát hành chính thức của OpenTelemetry Java Instrumentation. Ghi rõ phiên bản agent trong cấu hình triển khai và kiểm tra checksum/chữ ký theo quy trình của tổ chức. Cố định agent version độc lập với Jaeger version: Jaeger là backend, còn agent là thư viện instrumentation chạy bên trong JVM.

Không dùng một URL tải không cố định trong script khởi động production. Lưu agent artifact cùng phiên bản và checksum để có thể tái tạo đúng môi trường.

### Cấu hình exporter bằng biến môi trường

Ví dụ ứng dụng gửi trace trực tiếp đến Jaeger qua OTLP gRPC:

~~~bash
export OTEL_SERVICE_NAME=checkout-api
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=dev,service.version=1.0.0
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=none
export OTEL_LOGS_EXPORTER=none

java -javaagent:/opt/opentelemetry-javaagent.jar -jar checkout-api.jar
~~~

Các biến có ý nghĩa:

- **OTEL_SERVICE_NAME** đặt tên service xuất hiện trong Jaeger UI. Dùng tên ổn định, ví dụ **checkout-api**, và không đưa ID người dùng vào tên service.
- **OTEL_RESOURCE_ATTRIBUTES** bổ sung thông tin resource như môi trường và phiên bản ứng dụng. Các thuộc tính này mô tả workload, không phải dữ liệu riêng của từng request.
- **OTEL_EXPORTER_OTLP_ENDPOINT** đặt endpoint OTLP. Với gRPC, dùng cổng 4317; với HTTP/protobuf, dùng cổng 4318.
- **OTEL_EXPORTER_OTLP_PROTOCOL** chọn **grpc** hoặc **http/protobuf**.
- **OTEL_TRACES_EXPORTER=otlp** bật exporter trace OTLP.
- **OTEL_METRICS_EXPORTER** và **OTEL_LOGS_EXPORTER** được đặt **none** trong ví dụ để minh họa chỉ gửi trace đến Jaeger. Metrics và logs nếu có cần được định tuyến đến backend phù hợp.

Nếu chọn OTLP HTTP/protobuf, cấu hình như sau:

~~~bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

Với OTLP HTTP, exporter sử dụng các đường dẫn signal như **/v1/traces**. Khi dùng endpoint chung, SDK/agent xử lý đường dẫn theo đặc tả OTLP. Nếu đặt endpoint riêng cho traces bằng **OTEL_EXPORTER_OTLP_TRACES_ENDPOINT**, hãy kiểm tra quy tắc endpoint của exporter và phiên bản agent; với HTTP, endpoint riêng thường phải chứa đường dẫn **/v1/traces**.

### Chạy trên Windows PowerShell

Ví dụ đặt biến môi trường cho một phiên PowerShell:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout-api"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=dev,service.version=1.0.0"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_TRACES_EXPORTER = "otlp"
$env:OTEL_METRICS_EXPORTER = "none"
$env:OTEL_LOGS_EXPORTER = "none"

java -javaagent:"C:\tools\opentelemetry-javaagent.jar" -jar .\checkout-api.jar
~~~

Các biến chỉ tồn tại trong phiên PowerShell hiện tại và các tiến trình được khởi chạy từ phiên đó. Khi chạy bằng Windows Service, container hoặc orchestrator, hãy đặt biến trong cấu hình của service tương ứng thay vì phụ thuộc vào shell tương tác.

### Sampling với Java agent

Agent hỗ trợ cấu hình sampler bằng biến môi trường. Ví dụ giữ toàn bộ trace trong môi trường local:

~~~bash
OTEL_TRACES_SAMPLER=always_on
~~~

Trong môi trường production, có thể dùng parent-based trace ID ratio sampler:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Ví dụ trên giữ xấp xỉ 10% trace mới theo xác suất, đồng thời tôn trọng quyết định sampling từ parent theo quy tắc parent-based. Tỷ lệ phù hợp phụ thuộc lưu lượng, chi phí storage và mục tiêu quan sát. Nếu muốn giữ trace lỗi hoặc trace chậm dựa trên toàn bộ span, cần cân nhắc tail sampling ở Collector; SDK head sampling có thể đã loại trace trước khi collector nhìn thấy nó.

## Phương án 2: Tích hợp OpenTelemetry SDK trực tiếp

Dùng SDK khi ứng dụng cần tự quyết định thời điểm tạo span, bổ sung thuộc tính nghiệp vụ, điều khiển exporter hoặc tích hợp vào lifecycle riêng. SDK cung cấp API tạo span và context; exporter OTLP chuyển span đến Jaeger hoặc Collector.

SDK trực tiếp không tự động instrument mọi thư viện. Nếu cần span cho HTTP server/client, JDBC hoặc messaging, hãy thêm instrumentation library tương ứng hoặc dùng framework integration. Chỉ thêm **opentelemetry-api** vào dependency không tự động tạo span cho mọi lời gọi.

### Dependency Maven

Dùng OpenTelemetry BOM để giữ các artifact API, SDK và exporter ở cùng một phiên bản tương thích:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>OTEL_VERSION</version>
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
~~~

Thay **OTEL_VERSION** bằng phiên bản OpenTelemetry SDK đã chọn và cố định trong dependency management. Nếu dùng Gradle, có thể khai báo các dependency tương ứng với cùng version hoặc dùng BOM qua **platform(...)**.

### Khởi tạo SDK và OTLP exporter

Ví dụ Java sau tạo SDK với batch span processor và OTLP gRPC exporter:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

public final class Telemetry {
    private final SdkTracerProvider tracerProvider;
    private final Tracer tracer;

    public Telemetry() {
        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://localhost:4317")
            .build();

        Resource resource = Resource.getDefault().merge(
            Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("deployment.environment.name"), "dev"
            ))
        );

        tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        tracer = openTelemetry.getTracer("com.example.checkout");
    }

    public void close() {
        tracerProvider.close();
    }

    public void validateCheckout(String orderId) {
        Span span = tracer.spanBuilder("checkout.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.order_id", orderId);
            // Thực hiện kiểm tra đơn hàng tại đây.
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

Ví dụ minh họa lifecycle cơ bản:

- **OtlpGrpcSpanExporter** gửi span đến Jaeger OTLP gRPC receiver.
- **BatchSpanProcessor** gom span rồi xuất theo batch; phù hợp hơn SimpleSpanProcessor cho ứng dụng thông thường.
- **Resource** gắn **service.name** và môi trường cho mọi span do tracer provider tạo.
- **Tracer** tạo span cho thao tác nghiệp vụ **checkout.validate**.
- **Scope** đặt span hiện tại vào context trong thời gian xử lý để các instrumentation con có thể tạo span liên quan.
- **span.end()** phải được gọi để kết thúc span, kể cả khi thao tác phát sinh exception.
- **tracerProvider.close()** flush và đóng tài nguyên khi ứng dụng shutdown có kiểm soát.

Trong ứng dụng thực tế, khởi tạo một SDK dùng chung trong application lifecycle, không tạo exporter và tracer provider mới cho mỗi request. Đăng ký shutdown hook hoặc gọi **close()** từ lifecycle callback của framework để flush batch trước khi tiến trình thoát.

### Tạo custom span và truyền context

Khi một span đang active, lời gọi tạo span con sẽ kế thừa context hiện tại nếu API được gọi trong scope đó:

~~~java
Span parent = tracer.spanBuilder("checkout.process").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        // Gọi inventory service.
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
~~~

Không cần tự tạo trace ID hoặc span ID. OpenTelemetry SDK quản lý ID và parent relationship. Với code bất đồng bộ, thread pool hoặc reactive pipeline, cần dùng cơ chế context propagation phù hợp để context hiện tại được truyền qua ranh giới thực thi. Nếu tác vụ xử lý nhiều message độc lập, xem xét span links thay vì ép tất cả message thành quan hệ cha-con.

## Phương án 3: Tích hợp theo framework

Framework integration giúp ứng dụng dùng API và lifecycle của framework để cấu hình OpenTelemetry. Phương án này phù hợp khi nhóm phát triển muốn dependency rõ ràng, quản lý bằng Maven/Gradle và cấu hình bằng application properties hoặc biến môi trường.

### Spring Boot với OpenTelemetry starter

OpenTelemetry Spring Boot starter tự động cấu hình SDK và tích hợp instrumentation dành cho Spring Boot. Thêm dependency starter với phiên bản instrumentation đã được chọn:

~~~xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-spring-boot-starter</artifactId>
  <version>OTEL_INSTRUMENTATION_VERSION</version>
</dependency>
~~~

Đồng bộ phiên bản starter với dòng OpenTelemetry Instrumentation mà dự án chọn. Cấu hình exporter OTLP bằng biến môi trường:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
~~~

Starter quản lý việc khởi tạo OpenTelemetry theo lifecycle Spring Boot. Ứng dụng có thể inject **OpenTelemetry** hoặc **Tracer** theo cách mà phiên bản starter hỗ trợ để tạo custom span. Không khởi tạo một **OpenTelemetrySdk** thứ hai trong một bean khác nếu starter đã quản lý SDK toàn cục; hai SDK độc lập có thể khiến span được xuất qua hai pipeline khác nhau hoặc context không liên tục.

### Spring Boot với Micrometer Tracing

Nhiều ứng dụng Spring Boot đã sử dụng Micrometer Observation hoặc Micrometer Tracing. Trong trường hợp này, có thể chọn bridge OpenTelemetry của Micrometer và OTLP exporter thay vì bổ sung một bộ tracing độc lập khác.

Micrometer cung cấp abstraction cho tracing và observation; bridge OpenTelemetry chuyển dữ liệu tracing sang OpenTelemetry. Cần cấu hình đúng bridge, exporter và các thuộc tính OTLP theo phiên bản Spring Boot đang dùng. Tên property có thể thay đổi giữa các phiên bản Spring Boot, vì vậy hãy dùng tài liệu tương ứng với phiên bản framework thay vì sao chép cấu hình từ một release khác.

Nếu ứng dụng đã dùng Micrometer Tracing, hãy xác định bridge đang hoạt động trước khi thêm Java agent hoặc OpenTelemetry Spring Boot starter. Chạy nhiều lớp instrumentation cùng lúc có thể tạo span trùng, tên operation khác nhau hoặc trace không nhất quán.

### Framework khác

Với framework hoặc thư viện không có starter chuyên dụng, có thể dùng Java agent để instrument tự động hoặc dùng OpenTelemetry SDK và instrumentation libraries phù hợp. Hãy kiểm tra bảng hỗ trợ instrumentation của phiên bản agent/library đang dùng. Nếu framework đã có abstraction observability riêng, cân nhắc bridge chính thức để tránh tự xây dựng hai hệ thống tracing song song.

## Context propagation giữa các service Java

Trace chỉ liên tục qua nhiều service khi context được truyền cùng request. OpenTelemetry Java thường sử dụng W3C Trace Context với header **traceparent** và **tracestate**. Khi service A gọi service B qua HTTP, instrumentation client inject context vào request; instrumentation server của B extract context và tạo server span con.

~~~mermaid
sequenceDiagram
    participant A as checkout-api
    participant B as inventory-api
    participant J as Jaeger
    A->>A: Tạo span checkout.process
    A->>B: HTTP request + traceparent
    B->>B: Extract context, tạo span server
    B->>B: Tạo span inventory.reserve
    B-->>A: HTTP response
    A->>J: Export spans qua OTLP
    B->>J: Export spans qua OTLP
~~~

Các điểm cần kiểm tra:

- HTTP client/server instrumentation được bật ở cả hai service.
- Header **traceparent** không bị gateway, proxy hoặc middleware xóa.
- Các service dùng propagator tương thích, thường là **tracecontext,baggage**.
- Async executor, thread pool và reactive context được truyền đúng qua callback hoặc task.
- Với Kafka hoặc message broker, producer inject context vào message headers và consumer extract context trước khi tạo span.

Java agent thường tự instrument một số HTTP client/server và messaging framework được hỗ trợ. Nếu tự viết instrumentation bằng SDK, phải dùng API inject/extract hoặc instrumentation library thay vì tự ghép header.

## Sampling và kiểm soát chi phí trace

Java agent và SDK có thể cấu hình head-based sampling tại ứng dụng. Một số sampler thường gặp:

| Sampler | Hành vi |
| --- | --- |
| **always_on** | Giữ mọi trace mới; hữu ích cho local/dev với lưu lượng thấp. |
| **always_off** | Không ghi trace; hữu ích khi tạm tắt tracing hoặc kiểm tra pipeline. |
| **traceidratio** | Giữ trace theo xác suất cấu hình. |
| **parentbased_traceidratio** | Tôn trọng quyết định của parent; áp dụng tỷ lệ cho trace mới. |

Ví dụ giữ 10% trace:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Tỷ lệ sampling nên dựa trên request rate, độ dài trace, storage capacity và mục tiêu điều tra. Nếu cần giữ trace lỗi hoặc trace chậm, tail sampling tại Collector có thể ra quyết định dựa trên toàn bộ trace đã nhận. Tuy nhiên, SDK head sampler phải cho trace đi qua trước; tail sampling không thể khôi phục trace đã bị loại tại ứng dụng.

Nếu cần remote sampling, hãy xác minh phiên bản Java agent/SDK có sampler tương ứng và Jaeger đang cung cấp endpoint/chính sách tương thích. Không mặc định rằng mọi cấu hình remote sampling của Jaeger v1 đều áp dụng giống hệt cho mọi phiên bản agent v2.

## Kiểm tra trace từ ứng dụng Java trong Jaeger

Sau khi bật agent, SDK hoặc framework starter, hãy tạo một request có thể nhận biết, ví dụ:

~~~bash
curl http://localhost:8080/orders/123
~~~

Giả sử ứng dụng có route này và service name đã đặt là **checkout-api**. Mở Jaeger UI tại **http://localhost:16686/** rồi:

1. Chọn service **checkout-api**.
2. Chọn khoảng thời gian có chứa request vừa gửi.
3. Tìm trace và mở timeline.
4. Kiểm tra root span, HTTP server/client spans và custom span nếu có.
5. Xác nhận resource attributes như **service.name**, môi trường và phiên bản.
6. Nếu request gọi service khác, kiểm tra trace ID và parent-child relationship xuyên qua ranh giới.

Một trace tối thiểu cần có span cho request được instrument. Nếu chỉ thấy root span mà không thấy lời gọi database hoặc HTTP outbound, kiểm tra thư viện tương ứng có được agent instrument hay chưa hoặc thêm instrumentation phù hợp.

## Lỗi thường gặp khi tích hợp Java

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| JVM không khởi động với **-javaagent** | Sai đường dẫn JAR, agent không tương thích runtime hoặc tham số JVM đặt sai vị trí | Kiểm tra file JAR, Java runtime và đặt **-javaagent** trước **-jar**. |
| Không thấy service trong Jaeger | Sai **OTEL_SERVICE_NAME**, exporter không bật hoặc ứng dụng gửi sai endpoint | Kiểm tra resource, **OTEL_TRACES_EXPORTER**, host, port và log agent. |
| Lỗi connection refused | **localhost** trỏ sai container/Pod hoặc Jaeger chưa mở OTLP receiver | Dùng hostname service có thể phân giải từ ứng dụng và kiểm tra cổng 4317/4318. |
| Có span nhưng thiếu service downstream | HTTP/message propagation bị đứt hoặc downstream chưa instrument | Kiểm tra **traceparent**, message headers và instrumentation ở service nhận. |
| Span trùng lặp | Java agent và framework starter/bridge cùng instrument một thư viện | Chọn một lớp instrumentation chính hoặc loại trừ module trùng. |
| Chỉ thấy span thủ công | SDK không có instrumentation cho framework/client đang dùng | Thêm instrumentation library hoặc chọn Java agent/starter hỗ trợ. |
| Trace không xuất hiện khi ứng dụng thoát nhanh | Batch processor chưa flush trước khi process kết thúc | Gọi shutdown/close đúng lifecycle và chờ exporter hoàn tất. |
| Trace lỗi không được giữ | Head sampling loại trace hoặc tỷ lệ quá thấp | Kiểm tra sampler; cân nhắc tail sampling sau khi trace được gửi đến Collector. |
| Trace ID khác nhau giữa service | Context không được extract hoặc code tạo root span mới | Dùng W3C propagator và API inject/extract. |

Khi điều tra, kiểm tra theo thứ tự: ứng dụng có tạo span không; sampler có giữ trace không; exporter có gửi OTLP không; receiver có nhận không; Jaeger storage có ghi không; query có đọc đúng backend không. Cách này giúp phân biệt lỗi instrumentation, mạng, sampling và lưu trữ.

## Chọn phương án theo tình huống

| Tình huống | Lựa chọn thường phù hợp |
| --- | --- |
| Ứng dụng Java hiện hữu, muốn có trace nhanh và ít sửa code | OpenTelemetry Java agent |
| Ứng dụng cần custom span cho quy trình nghiệp vụ và quản lý SDK riêng | OpenTelemetry SDK |
| Spring Boot muốn cấu hình OpenTelemetry theo lifecycle framework | OpenTelemetry Spring Boot starter |
| Spring Boot đã dùng Micrometer Observation/Tracing | Micrometer Tracing với OpenTelemetry bridge |
| Muốn quản lý tập trung sampling, retry và bảo mật nhiều service | Agent/SDK gửi đến OpenTelemetry Collector gateway rồi chuyển trace đến Jaeger |

Không trộn nhiều SDK hoặc instrumentation agent chỉ để tăng số span. Bắt đầu từ một đường tích hợp rõ ràng, xác minh context và exporter hoạt động, sau đó bổ sung custom span ở các ranh giới nghiệp vụ thực sự cần quan sát.

## Thực hành tốt

- Cố định phiên bản Java agent, OpenTelemetry SDK/starter và Jaeger; ghi rõ từng phiên bản trong hồ sơ triển khai.
- Đặt **service.name** ổn định; thêm **service.version** và môi trường bằng resource attributes.
- Ưu tiên Java agent khi cần tự động instrument nhanh; dùng SDK hoặc framework integration khi cần custom instrumentation và kiểm soát lifecycle.
- Chỉ khởi tạo một SDK/tracer provider cho mỗi ứng dụng trừ khi có thiết kế tách biệt rõ ràng.
- Truyền context qua HTTP, RPC, message broker, executor và reactive pipeline.
- Dùng batch span processor và flush/shutdown theo lifecycle ứng dụng.
- Chọn sampling dựa trên lưu lượng và mục tiêu quan sát; cân nhắc tail sampling ở Collector nếu cần ưu tiên trace lỗi/chậm.
- Không ghi token, mật khẩu, payload nhạy cảm hoặc dữ liệu cá nhân vào span attributes.
- Không dùng user ID, request ID hoặc trace ID làm resource attribute có cardinality cao.
- Theo dõi lỗi exporter, retry, queue và collector memory để phát hiện trace bị mất trước khi tìm trên UI.
- Gửi trace đến Jaeger; định tuyến log và metric đến backend tương ứng, rồi liên kết bằng trace ID/span ID khi cần.

## Tài liệu tham khảo

- [OpenTelemetry Java – Documentation](https://opentelemetry.io/docs/languages/java/)
- [OpenTelemetry Java Agent – Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java – SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java Instrumentation – GitHub](https://github.com/open-telemetry/opentelemetry-java-instrumentation)
- [OpenTelemetry Java – Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
