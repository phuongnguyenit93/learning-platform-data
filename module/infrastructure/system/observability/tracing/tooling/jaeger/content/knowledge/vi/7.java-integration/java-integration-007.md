# Phân biệt cấu hình Spring Boot, cấu hình SDK và cấu hình Jaeger

## Mục tiêu và bối cảnh

Một ứng dụng Java có thể tạo trace bằng instrumentation tự động, API của OpenTelemetry hoặc cơ chế observability tích hợp trong Spring Boot. Sau khi tạo span, ứng dụng cần một SDK để áp dụng resource, sampler, batch processor và exporter. Jaeger v2 tiếp nhận trace qua OTLP, chạy pipeline xử lý, ghi dữ liệu vào storage và cung cấp API truy vấn cùng Jaeger UI.

Ba lớp cấu hình này liên quan với nhau nhưng có phạm vi khác nhau:

1. **Spring Boot configuration** điều khiển cách Spring Boot bật tracing, tích hợp Micrometer Observation/Tracing, cấu hình sampler và exporter qua `application.yml`.
2. **OpenTelemetry SDK configuration** điều khiển cách SDK trong tiến trình Java tạo resource, sampling, xử lý span, truyền context và export OTLP. SDK có thể được cấu hình bởi Java agent, Spring Boot starter, OpenTelemetry Spring Boot starter, biến môi trường, system property hoặc code.
3. **Jaeger configuration** điều khiển backend: receiver OTLP, pipeline Collector, storage, query/UI và các extension của Jaeger.

Hiểu đúng ranh giới giúp tránh tình trạng ứng dụng tạo hai trace cho cùng request, exporter gửi đến sai endpoint, service name không nhất quán hoặc Jaeger nhận được dữ liệu nhưng không lưu/query theo cấu hình mong muốn. Bài học thuộc module `OBSERVABILITY_TRACING_TOOLING_JAEGER`, tập trung vào Jaeger v2 như backend truy vết phân tán cho các ứng dụng Java và Spring Boot.

## Bản đồ trách nhiệm của ba lớp

| Lớp | Cấu hình những gì? | Ví dụ | Nơi cấu hình thường gặp |
|---|---|---|---|
| Spring Boot | Observation, Micrometer Tracing, sampling, OTLP exporter được auto-configure, log correlation | `management.tracing.sampling.probability`, `management.opentelemetry.tracing.export.otlp.endpoint` | `application.yml`, profile, ConfigMap hoặc environment theo property binding |
| OpenTelemetry SDK | Resource, sampler, propagator, span processor, exporter, span limits | `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_BSP_MAX_QUEUE_SIZE` | Environment, JVM `-D` system properties, Java agent, starter, SDK code |
| Jaeger v2 | Receiver, processor pipeline, storage exporter/backend, query service, UI và extension | `receivers.otlp`, `jaeger_storage`, `jaeger_query`, `service.pipelines` | File cấu hình Jaeger YAML hoặc built-in config/override được hỗ trợ |

Luồng dữ liệu tổng quát:

```mermaid
flowchart LR
    APP[Spring Boot / Java application] --> INST[Instrumentation / Micrometer Observation]
    INST --> API[OpenTelemetry API]
    API --> SDK[OpenTelemetry SDK]
    SDK -->|OTLP gRPC hoặc HTTP| R[Jaeger v2 OTLP receiver]
    R --> P[Jaeger Collector pipeline]
    P --> E[Jaeger storage exporter]
    E --> DB[(Trace storage)]
    DB --> Q[Jaeger query]
    Q --> UI[Jaeger UI]
```

Spring Boot và OpenTelemetry SDK nằm trong tiến trình ứng dụng. Jaeger chạy ở tiến trình backend riêng. SDK quyết định span nào được tạo và gửi; Jaeger quyết định dữ liệu được tiếp nhận, xử lý, lưu và truy vấn như thế nào.

## Lớp Spring Boot: cấu hình framework và Micrometer

Spring Boot cung cấp observability qua Micrometer Observation và Micrometer Tracing. Observation là abstraction mà Spring và các thư viện tích hợp sử dụng để ghi nhận thao tác. Khi tracing được bật, Observation có thể được chuyển thành span và xuất qua tracer implementation đã cấu hình.

Với Spring Boot hiện hành, một lựa chọn là dùng OpenTelemetry với OTLP thông qua dependency `org.springframework.boot:spring-boot-starter-opentelemetry`. Spring Boot auto-configure Micrometer Tracing và OpenTelemetry SDK, sau đó gửi trace qua OTLP. Các thuộc tính `management.opentelemetry.tracing.export.otlp.*` điều khiển exporter; `management.tracing.sampling.probability` điều khiển tỷ lệ sampling. Tên starter và thuộc tính có thể khác giữa các dòng Spring Boot, vì vậy cần dùng BOM và tài liệu đúng phiên bản của ứng dụng.

Ví dụ `application.yml` cho ứng dụng Spring Boot gửi trace đến Jaeger đang chạy trên cùng máy:

```yaml
spring:
  application:
    name: checkout-service

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
```

Trong ví dụ này:

- `spring.application.name` đặt tên logic của ứng dụng; hãy xác nhận resource phát ra có `service.name=checkout-service` khi xem trace.
- `management.tracing.sampling.probability: 1.0` giữ mọi trace trong môi trường thử nghiệm. Spring Boot mặc định sampling 10% để hạn chế tải backend.
- `management.opentelemetry.tracing.export.otlp.endpoint` trỏ exporter đến OTLP/HTTP receiver của Jaeger. Nếu dùng gRPC, chọn cấu hình transport và endpoint tương ứng theo tài liệu Spring Boot phiên bản đang chạy.
- Các thuộc tính `management.*` được Spring Boot bind và dùng trong quá trình auto-configuration; chúng không phải YAML cấu hình của Jaeger server.

Trong production, không nhất thiết sampling 100%. Hãy chọn tỷ lệ theo lưu lượng, chi phí storage, SLO và khả năng giữ trace lỗi. Khi dùng OpenTelemetry, Spring Boot còn hỗ trợ chọn sampler bằng `management.opentelemetry.tracing.sampler`, ví dụ `parent-based-trace-id-ratio` hoặc `always-on` theo nhu cầu.

### Instrumentation và context propagation trong Spring Boot

Spring Boot có thể tự tạo Observation cho HTTP server, client và các tích hợp framework. Để trace context được truyền qua lời gọi HTTP, nên dùng các builder đã auto-configure như `RestClient.Builder` hoặc `WebClient.Builder`. Nếu tự tạo client mà bỏ qua builder tích hợp, instrumentation và propagation tự động có thể không hoạt động.

Ví dụ tạo `RestClient` từ builder được Spring inject:

```java
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class InventoryClient {

    private final RestClient restClient;

    InventoryClient(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("http://inventory-service")
                .build();
    }

    InventoryResponse getInventory(String sku) {
        return restClient.get()
                .uri("/inventory/{sku}", sku)
                .retrieve()
                .body(InventoryResponse.class);
    }
}
```

Builder được Spring auto-configure có thể thêm observation và propagation cho lời gọi ra. Cần kiểm tra các thư viện HTTP, messaging và database mà ứng dụng dùng đã được instrument hay chưa; không phải mọi client tự tạo đều tự động truyền context.

### Tạo span nghiệp vụ qua Observation

Trong ứng dụng theo hướng Spring Boot/Micrometer, nên dùng Observation API để bổ sung thao tác nghiệp vụ. Ví dụ:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
class CheckoutService {

    private final ObservationRegistry registry;

    CheckoutService(ObservationRegistry registry) {
        this.registry = registry;
    }

    void validateCart() {
        Observation.createNotStarted("checkout.validate-cart", registry)
                .lowCardinalityKeyValue("checkout.stage", "validation")
                .observe(() -> {
                    // Thực hiện kiểm tra giỏ hàng
                });
    }
}
```

Observation có thể tạo cả metric và span thông qua handler đã đăng ký. Dùng tag có cardinality thấp, ổn định; không đưa order ID, email hoặc giá trị động vào tên span hay metric tag. Nếu cần tạo span mức thấp mà không tạo metric observation, có thể dùng Micrometer Tracer API theo hướng dẫn của Spring Boot.

## Lớp OpenTelemetry SDK: resource, sampler, processor và exporter

OpenTelemetry SDK là implementation thực thi OpenTelemetry API. Nó quản lý vòng đời tracer/span, resource, sampler, propagator, span processor và exporter. SDK có thể được tạo bởi framework hoặc starter, được tự động cấu hình bởi Java agent, hoặc được khởi tạo bằng code.

Các nhóm cấu hình chính:

| Thành phần SDK | Ý nghĩa | Ví dụ cấu hình |
|---|---|---|
| Resource | Mô tả tiến trình phát trace | `service.name`, `service.version`, `deployment.environment.name` |
| Sampler | Quyết định trace nào được ghi nhận | `parentbased_traceidratio`, tỷ lệ `0.1` hoặc `1.0` |
| Propagator | Định dạng context truyền qua dịch vụ | W3C `tracecontext`, `baggage`, B3 nếu hệ thống yêu cầu |
| Span processor | Xử lý span khi kết thúc | `BatchSpanProcessor` |
| Exporter | Gửi span đến backend | OTLP/HTTP hoặc OTLP/gRPC exporter |
| Span limits | Giới hạn thuộc tính, event và link | Số attributes tối đa, độ dài giá trị, event/link count |

### Cấu hình SDK qua biến môi trường

Khi dùng OpenTelemetry Java agent hoặc một SDK autoconfigure hỗ trợ chuẩn OpenTelemetry, có thể dùng các biến sau:

```bash
export OTEL_SERVICE_NAME=checkout-service
export OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=dev
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=1.0
export OTEL_BSP_MAX_QUEUE_SIZE=2048
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
```

Các biến này thuộc lớp SDK:

- `OTEL_SERVICE_NAME` đặt `service.name` của resource.
- `OTEL_RESOURCE_ATTRIBUTES` bổ sung metadata resource.
- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` chỉ định endpoint traces. Với endpoint riêng cho traces qua HTTP, cần cung cấp URL đầy đủ có `/v1/traces`.
- `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL` chọn transport. `http/protobuf` dùng OTLP/HTTP Protobuf; `grpc` dùng OTLP/gRPC nếu exporter hỗ trợ.
- `OTEL_TRACES_SAMPLER` và `OTEL_TRACES_SAMPLER_ARG` cấu hình sampler của SDK.
- `OTEL_BSP_*` điều khiển queue và batching của `BatchSpanProcessor` theo khả năng hỗ trợ của SDK.

Nếu dùng endpoint chung `OTEL_EXPORTER_OTLP_ENDPOINT`, SDK thường tự thêm đường dẫn theo signal khi sử dụng OTLP/HTTP. Biến endpoint riêng cho traces được dùng nguyên giá trị, vì vậy cần kiểm tra path. Cách xử lý environment/system properties có thể khác giữa Java agent, Spring Boot starter và các bản SDK; không giả định một biến được mọi integration đọc giống hệt nhau.

### Gắn OpenTelemetry Java agent

OpenTelemetry Java agent là lựa chọn zero-code phổ biến cho ứng dụng Java, bao gồm Spring Boot. Agent dùng bytecode instrumentation để tự động instrument các framework và thư viện được hỗ trợ. Nó tự cấu hình SDK và OTLP exporter, nên thường không cần thêm exporter hoặc SDK bean vào code ứng dụng.

Ví dụ khởi chạy JAR:

```bash
java \
  -javaagent:./opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-service \
  -Dotel.exporter.otlp.endpoint=http://localhost:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar checkout-service.jar
```

Hoặc truyền biến môi trường:

```bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME=checkout-service
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf

java -jar checkout-service.jar
```

Agent thường cung cấp instrumentation rộng hơn so với starter Spring Boot. Nó phù hợp khi cần instrument nhanh ứng dụng hiện hữu hoặc nhiều thư viện mà không sửa code. Cần kiểm tra danh sách phiên bản thư viện được hỗ trợ, overhead, agent tương thích khác và cấu hình classloader. Với native image hoặc môi trường không thể dùng Java agent, cân nhắc starter hoặc instrument bằng SDK.

### OpenTelemetry Spring Boot starter

OpenTelemetry community cũng cung cấp Spring Boot starter riêng. Starter này dùng Spring autoconfiguration và có thể cấu hình qua `application.yml`, đồng thời hỗ trợ mở rộng bằng OpenTelemetry API. Nó hữu ích khi cần cấu hình khai báo trong file Spring, chạy native image hoặc không muốn dùng Java agent.

Ví dụ cấu hình SDK trong `application.yml` theo schema của OpenTelemetry Spring Boot starter:

```yaml
otel:
  service:
    name: checkout-service
  resource:
    attributes:
      deployment.environment: dev
      service.version: "1.4.0"
  propagators:
    - tracecontext
    - baggage
```

Đối với exporter, sampler và processor, starter hỗ trợ các tùy chọn của OpenTelemetry SDK autoconfigure. Cần tham chiếu đúng tài liệu và phiên bản starter vì schema của starter OpenTelemetry khác namespace `management.*` của Spring Boot native support.

Không nên thêm đồng thời OpenTelemetry Java agent, OpenTelemetry Spring Boot starter và Spring Boot native OpenTelemetry auto-configuration mà không có thiết kế rõ ràng. Nhiều cơ chế cùng khởi tạo SDK hoặc instrument cùng thư viện có thể tạo span trùng, xung đột global provider, exporter chạy nhiều lần hoặc context propagation không nhất quán.

### Khởi tạo SDK bằng code

Khi cần kiểm soát chính xác sampler, resource, exporter hoặc processor mà autoconfigure không đáp ứng, ứng dụng có thể tự tạo SDK bằng Java API. Khi đó, ứng dụng chịu trách nhiệm quản lý một `SdkTracerProvider`, exporter, span processor, propagator và shutdown lifecycle.

Ví dụ khái quát tạo span tùy chỉnh từ OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

class PaymentProcessor {

    private final Tracer tracer;

    PaymentProcessor(Tracer tracer) {
        this.tracer = tracer;
    }

    void authorize() {
        Span span = tracer.spanBuilder("payment.authorize").startSpan();
        try (Scope scope = span.makeCurrent()) {
            // Gọi payment provider và xử lý kết quả
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Trong ứng dụng Spring, nên inject `Tracer` hoặc abstraction phù hợp thay vì tạo provider mới trong từng service. Nếu tự cấu hình SDK, tạo provider một lần ở composition root, đặt làm global nếu integration yêu cầu, và đóng provider khi ứng dụng dừng để flush batch. Không tạo một `SdkTracerProvider` mới cho mỗi request.

## Lớp Jaeger v2: cấu hình backend nhận và lưu trace

Jaeger v2 chạy trên OpenTelemetry Collector framework. Nó có receiver, processor và exporter trong pipeline, đồng thời bổ sung storage và query extension của Jaeger. Cấu hình Jaeger quyết định backend nhận trace ở cổng nào, xử lý dữ liệu ra sao, ghi vào storage nào và query service đọc từ đâu.

Ví dụ cấu hình Jaeger v2 tối giản cho local:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_memory

extensions:
  jaeger_storage:
    backends:
      dev_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: dev_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đọc cấu hình theo vai trò:

- `receivers.otlp` mở OTLP/gRPC `4317` và OTLP/HTTP `4318` để ứng dụng Java gửi trace.
- `processors.batch` gom span trước khi chuyển tiếp.
- `jaeger_storage_exporter` ghi trace vào backend được khai báo trong `jaeger_storage`.
- `jaeger_storage` định nghĩa backend `dev_memory`.
- `jaeger_query` dùng cùng backend để phục vụ Query API và Jaeger UI.
- `service.extensions` và `service.pipelines` bật extension cùng pipeline.

Đây là cấu hình local dùng in-memory storage; dữ liệu mất khi tiến trình dừng và không phù hợp cho production. Production cần storage bền vững, retention, capacity, TLS/credential và chính sách backup/restore phù hợp. Cấu hình storage backend phải tuân theo component Jaeger v2 được đóng gói trong image đang chạy.

Jaeger server không cấu hình `spring.application.name`, không tạo span trong JVM và không thay thế SDK. Ngược lại, Spring Boot không cấu hình storage/query của Jaeger. Hai phía chỉ cần thống nhất endpoint OTLP, protocol, TLS và context propagation.

## Ghép ba lớp trong một môi trường local

Một cách thử nghiệm dễ hiểu là chạy Jaeger v2 all-in-one trên máy local, sau đó chọn đúng một cơ chế instrument cho ứng dụng Java.

1. Khởi động Jaeger v2 và publish OTLP receiver `4317`/`4318` cùng UI `16686`.
2. Chọn Spring Boot native Micrometer tracing, Java agent, OpenTelemetry Spring Boot starter hoặc SDK tự cấu hình.
3. Đặt service name ổn định, ví dụ `checkout-service`.
4. Cấu hình exporter dùng OTLP/HTTP `http://localhost:4318/v1/traces` hoặc OTLP/gRPC `localhost:4317`.
5. Chạy request kiểm thử và mở Jaeger UI tại `http://localhost:16686`.
6. Tìm service `checkout-service`, mở trace và xác nhận các span server/client xuất hiện theo đúng quan hệ.

Nếu ứng dụng chạy trong container cùng Docker network với Jaeger, dùng service hostname thay vì `localhost`, ví dụ `http://jaeger:4318/v1/traces`. `localhost` trong container ứng dụng trỏ về chính container đó.

### Ví dụ chạy Java agent với Jaeger local

```bash
docker run --rm --name jaeger \
  -p 127.0.0.1:16686:16686 \
  -p 127.0.0.1:4317:4317 \
  -p 127.0.0.1:4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Trong terminal khác, cấu hình agent và chạy ứng dụng:

```bash
export JAVA_TOOL_OPTIONS="-javaagent:./opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME=checkout-service
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf

java -jar checkout-service.jar
```

Mở `http://localhost:16686`, chọn service và tạo request qua endpoint của ứng dụng. Nếu không thấy trace, kiểm tra agent có được nạp, SDK có giữ span, exporter có gửi đến đúng host/port và Jaeger receiver có nhận dữ liệu hay không.

## Khi nào thay đổi cấu hình ở lớp nào?

| Nhu cầu | Lớp nên thay đổi | Ví dụ |
|---|---|---|
| Đổi tỷ lệ sampling trong ứng dụng Spring Boot dùng Micrometer | Spring Boot | `management.tracing.sampling.probability` |
| Đổi endpoint OTLP của Spring Boot auto-configured exporter | Spring Boot | `management.opentelemetry.tracing.export.otlp.endpoint` |
| Đổi `service.name` khi dùng Java agent | SDK/agent | `OTEL_SERVICE_NAME` hoặc `-Dotel.service.name` |
| Đổi propagator hoặc sampler của Java agent | SDK/agent | `OTEL_PROPAGATORS`, `OTEL_TRACES_SAMPLER` |
| Tăng queue span ở phía Java | SDK | `OTEL_BSP_MAX_QUEUE_SIZE` nếu SDK hỗ trợ |
| Thêm custom span cho nghiệp vụ Spring | Application instrumentation | Micrometer Observation hoặc OpenTelemetry API |
| Đổi receiver port OTLP của Jaeger | Jaeger | `receivers.otlp.protocols.*.endpoint` |
| Đổi backend lưu trace | Jaeger | `jaeger_storage.backends` và exporter/query reference |
| Đổi pipeline filter/batch/tail sampling ở backend | Jaeger | `service.pipelines.traces.processors` |
| Đổi giao diện hoặc Query API endpoint | Jaeger | `jaeger_query` extension và cấu hình server |

Nếu ứng dụng gửi đến một OpenTelemetry Collector trung gian, endpoint trong SDK phải trỏ đến Collector đó; Collector sau đó định tuyến đến Jaeger. Khi ứng dụng gửi trực tiếp, endpoint SDK trỏ đến receiver Jaeger. Không đổi storage backend bằng cách thay endpoint exporter trong Java: storage là trách nhiệm của Jaeger.

## Tránh cấu hình chồng lắp và span trùng

Một trong những lỗi tích hợp Java thường gặp là bật nhiều cơ chế instrumentation cùng lúc. Ví dụ, ứng dụng vừa chạy Java agent, vừa khai báo OpenTelemetry SDK bean, vừa thêm Spring Boot tracing auto-configuration. Cả ba có thể cố tạo tracer provider, instrument HTTP client/server hoặc export span.

Các dấu hiệu thường gặp:

- Một request tạo hai span server gần giống nhau.
- Trace có hai nhánh cùng đại diện cho một lời gọi HTTP.
- SDK báo global OpenTelemetry instance đã được đăng ký hoặc provider bị thay thế.
- Span từ thư viện tự instrument không cùng trace với span do Spring tạo.
- Ứng dụng gửi cùng trace đến Jaeger qua nhiều exporter.

Quy trình xử lý:

1. Xác định ai sở hữu instrumentation và SDK: Java agent, Spring Boot native, OpenTelemetry Spring Boot starter hay SDK thủ công.
2. Chỉ bật một cơ chế tự động instrument cho cùng thư viện/framework, trừ khi đã cấu hình rõ cách phối hợp.
3. Chỉ cấu hình một đường export OTLP chính cho trace, tránh gửi cùng span từ nhiều provider.
4. Dùng một `service.name` ổn định và kiểm tra resource attributes trong Jaeger.
5. Kiểm tra propagation qua HTTP/messaging bằng trace ID và span parent.
6. Tạo request đơn giản và xác nhận số span hợp lý trước khi instrument thêm nghiệp vụ.

Nếu cần custom span trong ứng dụng có Java agent, có thể dùng OpenTelemetry API tương thích với agent mà không tự khởi tạo thêm SDK provider. Nếu dùng Spring Boot native Micrometer, ưu tiên Observation API hoặc Micrometer Tracer cho instrumentation thủ công.

## Sampling: ứng dụng quyết định gì, Jaeger quyết định gì?

Sampling head-based thường được áp dụng trong SDK ở phía ứng dụng. SDK quyết định trace có được ghi và export hay không. Nếu SDK loại trace trước khi gửi, Jaeger không thể truy xuất lại các span đó.

Spring Boot native có `management.tracing.sampling.probability`; OpenTelemetry Java SDK/agent có `OTEL_TRACES_SAMPLER` và `OTEL_TRACES_SAMPLER_ARG`. Chỉ nên cấu hình một nguồn chính sách sampling cho mỗi SDK instance để tránh không rõ giá trị nào có hiệu lực.

Jaeger có thể phục vụ remote sampling policy nếu bật extension tương ứng và SDK được cấu hình dùng remote sampler. Đây là mô hình quản lý sampling tập trung; nó không có nghĩa mọi cấu hình sampler trong `application.yml` tự động bị Jaeger ghi đè. Cần kiểm tra sampler của SDK, endpoint remote sampling, service name và policy được trả về.

Tail sampling có thể được thực hiện ở OpenTelemetry Collector pipeline trước Jaeger storage. Khi dùng Collector riêng hoặc pipeline hỗ trợ tail sampling, cần định tuyến các span cùng trace ID về cùng sampler instance và bảo đảm đủ bộ nhớ/cửa sổ chờ. Đừng nhầm tail sampling ở Collector với head sampler của SDK.

## Chẩn đoán khi Java không xuất hiện trace trong Jaeger

| Triệu chứng | Lớp cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không có service trong Jaeger | SDK/agent/starter chưa khởi động hoặc exporter chưa gửi | Kiểm tra dependency, `-javaagent`, SDK initialization và endpoint OTLP. |
| Service xuất hiện nhưng thiếu request | Sampling hoặc instrumentation | Kiểm tra sampler, instrumentation library và span bị drop. |
| Có span gốc nhưng thiếu span downstream | Context propagation hoặc client instrumentation | Dùng `RestClient.Builder`/`WebClient.Builder` auto-configured, kiểm tra W3C `traceparent`. |
| Hai span giống nhau cho một request | Nhiều agent/starter/provider cùng instrument | Chọn một chủ sở hữu instrumentation và bỏ cấu hình trùng. |
| Export lỗi connection refused | Endpoint SDK hoặc receiver Jaeger | Xác nhận `localhost`/service DNS, cổng 4317/4318, protocol và port mapping. |
| HTTP 404 hoặc lỗi protocol | Sai endpoint/path | OTLP/HTTP traces cần `/v1/traces`; gRPC dùng endpoint gRPC. |
| UI có service nhưng trace không tìm thấy | Query time range, storage hoặc retention | Kiểm tra thời gian, storage backend và log Jaeger. |
| Trace chỉ có một phần dịch vụ | Sampling không đồng nhất hoặc mất context | Kiểm tra parent-based sampler, propagation headers và policy ở từng service. |
| Trace không có tên service đúng | Resource configuration | Đặt `spring.application.name` hoặc `OTEL_SERVICE_NAME`, kiểm tra `service.name`. |
| Trace biến mất sau restart Jaeger | Storage in-memory | Dùng backend bền vững cho môi trường cần giữ dữ liệu. |

### Trình tự kiểm tra thực tế

1. **Xác định cơ chế instrumentation:** kiểm tra JVM có `-javaagent`, Spring Boot starter nào được khai báo hoặc SDK nào được tạo bằng code.
2. **Kiểm tra SDK:** xác nhận resource `service.name`, sampler, exporter và propagator.
3. **Kiểm tra endpoint:** xác nhận ứng dụng chạy trên host hay container, dùng đúng OTLP/gRPC hoặc OTLP/HTTP và đúng path.
4. **Kiểm tra Jaeger receiver:** xem log khởi động, receiver metrics và cổng đang lắng nghe.
5. **Kiểm tra pipeline/storage:** xác nhận processor không filter span, storage exporter ghi thành công và query dùng cùng backend.
6. **Kiểm tra propagation:** so sánh trace ID ở service gọi và service nhận; xác nhận header hoặc messaging context được truyền.
7. **Kiểm tra UI:** tìm đúng service và khoảng thời gian, rồi mở một trace kiểm thử có trace ID đã biết.

Không nên sửa đồng thời Spring Boot properties, `OTEL_*` và Jaeger YAML khi chưa xác định tầng gây lỗi. Thay một cấu hình tại đúng lớp, khởi động lại thành phần liên quan và gửi lại request kiểm thử để kết quả có thể diễn giải.

## Checklist tích hợp Java với Jaeger v2

- [ ] Đã chọn một cơ chế instrumentation chính: Spring Boot native, Java agent, OpenTelemetry Spring Boot starter hoặc SDK thủ công.
- [ ] Không có nhiều SDK/provider/exporter cùng instrument một request ngoài chủ đích.
- [ ] `service.name` ổn định và có thể nhận diện trong Jaeger.
- [ ] SDK dùng đúng OTLP endpoint, protocol, TLS và authentication.
- [ ] Spring Boot dùng builder HTTP client được auto-configure khi cần context propagation.
- [ ] Sampler phù hợp môi trường; sampling 100% chỉ dùng khi lưu lượng và backend cho phép.
- [ ] Jaeger v2 có OTLP receiver và traces pipeline đang hoạt động.
- [ ] Storage exporter và query extension tham chiếu cùng backend.
- [ ] Đã kiểm tra trace qua nhiều service bằng trace ID và parent-child relationship.
- [ ] Ứng dụng flush/shutdown SDK phù hợp với lifecycle nếu tự quản lý provider.
- [ ] Storage production có độ bền, retention và capacity phù hợp.

## Ghi nhớ

Spring Boot configuration điều khiển framework, Micrometer Observation/Tracing và các thuộc tính auto-configuration như sampling hoặc OTLP exporter. OpenTelemetry SDK configuration điều khiển resource, sampler, propagator, span processor và exporter trong tiến trình Java; nó có thể được quản lý bởi Java agent, starter hoặc code. Jaeger configuration điều khiển receiver, pipeline, storage và query ở backend.

Hãy chọn một cơ chế instrumentation chính, thống nhất `service.name`, protocol và endpoint OTLP, rồi kiểm tra context propagation xuyên dịch vụ. Jaeger chỉ có thể lưu và truy vấn các span đã được SDK gửi đến; cấu hình backend không thể bù cho SDK chưa tạo span hoặc đã loại trace do sampling.

## Tài liệu tham khảo

- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, OpenTelemetry với OTLP, sampling, propagation và custom Observation.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): tích hợp OpenTelemetry, thuộc tính OTLP và ánh xạ biến môi trường.
- [OpenTelemetry – Java configuration](https://opentelemetry.io/docs/languages/java/configuration/): SDK autoconfigure, resource, sampler, exporter và BatchSpanProcessor.
- [OpenTelemetry – Java agent](https://opentelemetry.io/docs/zero-code/java/agent/): cài đặt và cấu hình auto-instrumentation cho JVM.
- [OpenTelemetry – Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/): lựa chọn starter, declarative configuration và mở rộng instrumentation.
- [OpenTelemetry – OTLP exporter configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): endpoint, protocol và cấu hình OTLP exporter.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): receiver, pipeline, storage và query extension.
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): kiến trúc backend và luồng dữ liệu Jaeger v2.
