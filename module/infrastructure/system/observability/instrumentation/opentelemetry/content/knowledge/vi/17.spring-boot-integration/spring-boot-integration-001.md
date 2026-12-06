# Java agent và OpenTelemetry Spring Boot starter: cách hoạt động khác nhau

OpenTelemetry Java Agent và OpenTelemetry Spring Boot starter đều giúp ứng dụng Java/Spring Boot thu thập traces, metrics và logs mà không phải tự viết toàn bộ exporter hay instrumentation. Tuy nhiên, chúng tham gia vào ứng dụng ở hai thời điểm và theo hai cơ chế khác nhau. Java Agent được JVM nạp trước khi ứng dụng chạy và instrument bytecode của các thư viện được hỗ trợ. Spring Boot starter tham gia vào quá trình khởi tạo ApplicationContext, cấu hình OpenTelemetry SDK và cung cấp các bean để ứng dụng sử dụng.

Điểm khác biệt này ảnh hưởng đến cách triển khai, phạm vi instrumentation, dependency, cấu hình, dependency injection và quyền sở hữu SDK. Với module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, mục tiêu là chọn đúng cách tích hợp để các dịch vụ Java/Spring Boot có trace context thống nhất, xuất telemetry qua Collector và tránh tạo hai pipeline hoặc span trùng lặp.

## 1. Hai cơ chế tham gia vào ứng dụng

Java Agent hoạt động ở cấp JVM. Khi lệnh khởi chạy có `-javaagent`, JVM nạp agent và gọi `premain()` trước `main()` của Spring Boot. Agent có thể biến đổi bytecode hoặc gắn advice vào các thư viện được hỗ trợ để tự động tạo span, truyền context và thu thập một số metrics/log correlation.

Spring Boot starter hoạt động ở cấp ứng dụng. Dependency starter được đưa vào classpath; Spring Boot auto-configuration phát hiện starter và đăng ký các bean cần thiết trong quá trình tạo ApplicationContext. Starter cấu hình OpenTelemetry SDK và tích hợp các instrumentation mà phiên bản starter cung cấp.

```mermaid
flowchart TD
    A[Khởi chạy Spring Boot] --> B{Cách tích hợp}
    B -->|Java Agent| C[JVM đọc -javaagent]
    C --> D[premain và bytecode instrumentation]
    D --> E[Ứng dụng Spring Boot main]
    B -->|Spring Boot starter| F[Classpath có starter]
    F --> G[Spring Boot auto-configuration]
    G --> H[OpenTelemetry SDK và các bean]
    H --> I[ApplicationContext sẵn sàng]
    E --> J[Ứng dụng xử lý request]
    I --> J
    J --> K[Instrumentation tạo telemetry]
    K --> L[OTLP exporter]
    L --> M[OpenTelemetry Collector]
```

Agent được nạp trước Spring; starter được khởi tạo trong lifecycle của Spring. Vì vậy, Java Agent không cần Spring bean để bắt đầu instrument thư viện, còn starter có thể cung cấp bean `OpenTelemetry` để ứng dụng inject qua constructor. Từ instance này, code lấy `Tracer` hoặc `Meter` theo instrumentation scope.

## 2. Java Agent: instrumentation ở cấp JVM

Java Agent thường được triển khai như một file JAR riêng và gắn vào lệnh chạy JVM:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -jar /app/order-service.jar
```

Agent không yêu cầu thêm dependency instrumentation vào từng module ứng dụng chỉ để tạo span cho các thư viện đã được hỗ trợ. Nó phù hợp khi muốn instrument ứng dụng hiện có, nhiều framework hoặc thư viện bên thứ ba, và muốn quản lý instrumentation từ cấu hình runtime.

### Cách agent hoạt động

1. JVM nhận `-javaagent:<path>` trong nhóm tùy chọn JVM, trước `-jar`.
2. JVM nạp agent JAR và gọi entry point `premain()`.
3. Agent khởi tạo cấu hình, SDK và các module instrumentation đã bật.
4. Khi ứng dụng dùng thư viện được hỗ trợ, instrumentation quan sát các lời gọi và tạo telemetry.
5. SDK processor/reader và exporter xử lý dữ liệu, sau đó gửi tới Collector.

Agent có thể instrument servlet container, Spring MVC/WebFlux, HTTP client, JDBC, messaging client và logging framework ở những phiên bản được hỗ trợ. Danh sách cụ thể phụ thuộc release của agent, JDK, framework và thư viện. Không nên suy ra một thư viện chắc chắn được instrument chỉ vì ứng dụng dùng Spring Boot.

### Truy cập API trong ứng dụng

Nếu cần tạo span nghiệp vụ, ứng dụng có thể dùng OpenTelemetry API và lấy instance toàn cục do agent đăng ký:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
} finally {
    span.end();
}
```

Java Agent không mặc nhiên biến mọi API thành Spring bean. Nếu code muốn dùng constructor injection, ứng dụng có thể tạo một bean adapter chỉ trả về `GlobalOpenTelemetry.get()` sau khi agent đã khởi tạo. Bean adapter này không được tự tạo một `SdkTracerProvider` hoặc một SDK thứ hai.

## 3. OpenTelemetry Spring Boot starter: SDK và instrumentation trong Spring lifecycle

Spring Boot starter được khai báo như dependency của ứng dụng. Artifact thường dùng là `io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter`. Hãy chọn phiên bản tương thích với Spring Boot/JDK của dự án và quản lý phiên bản theo BOM hoặc dependency management của OpenTelemetry instrumentation.

Ví dụ Maven với version được quản lý bằng property của dự án:

```xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-spring-boot-starter</artifactId>
    <version>${otel.instrumentation.version}</version>
</dependency>
```

Không dùng placeholder chưa được định nghĩa trong dự án thật; cần khai báo property hoặc dùng BOM tương ứng. Không chọn một version starter độc lập với các module OpenTelemetry instrumentation khác nếu chúng phải phối hợp trong cùng ứng dụng.

### Cách starter hoạt động

1. Dependency starter được đóng gói cùng ứng dụng.
2. Spring Boot phát hiện auto-configuration của starter.
3. Starter cấu hình OpenTelemetry SDK, Resource, exporter, sampler và các thành phần cần thiết theo cấu hình.
4. Các bean OpenTelemetry và instrumentation tích hợp được đăng ký trong ApplicationContext.
5. Service có thể inject API qua constructor và tạo span/metric nghiệp vụ.

Ví dụ inject `OpenTelemetry`:

```java
@Service
public class OrderTracingService {
    private final Tracer tracer;

    public OrderTracingService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
    }

    public void validate(Order order) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            validateBusinessRules(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Ở đây Spring quản lý việc inject bean `OpenTelemetry`; ứng dụng không phải gọi `GlobalOpenTelemetry.get()` ở mỗi service. Việc tạo span vẫn cần quản lý scope và kết thúc span đúng cách.

### Spring auto-configuration không có nghĩa mọi thư viện đều được instrument

Starter có thể tích hợp các instrumentation tương thích với Spring Boot và các dependency đi kèm. Phạm vi chính xác phụ thuộc version và những module instrumentation mà starter đưa vào. Một thư viện ngoài phạm vi đó có thể cần dependency instrumentation riêng, agent hoặc instrumentation thủ công.

Không nên xem starter là một bản Java Agent được đóng gói thành dependency. Starter hoạt động trong hệ thống bean và auto-configuration của Spring; agent hoạt động ở cấp JVM và có thể quan sát thư viện ngoài Spring. Cả hai có thể tạo telemetry nhưng cách phát hiện và gắn instrumentation khác nhau.

## 4. So sánh trực tiếp

| Tiêu chí | OpenTelemetry Java Agent | OpenTelemetry Spring Boot starter |
|---|---|---|
| Cách cài đặt | JAR riêng, truyền `-javaagent` | Dependency trong Maven/Gradle |
| Thời điểm khởi tạo | JVM startup, trước `main()` | Spring Boot auto-configuration trong ApplicationContext lifecycle |
| Cơ chế chính | Runtime/bytecode instrumentation | Spring beans, auto-configuration và instrumentation tích hợp |
| Thay đổi mã nguồn | Thường không cần cho instrumentation thư viện được hỗ trợ | Cần thêm dependency và có thể cần điều chỉnh cấu hình/bean |
| Truy cập OpenTelemetry trong code | Thường qua `GlobalOpenTelemetry` hoặc adapter bean | Có thể inject `OpenTelemetry` qua constructor |
| Phạm vi thư viện | Rộng theo danh sách instrumentation của agent | Theo starter và các module instrumentation được tích hợp |
| Quản lý SDK | Agent thường sở hữu SDK runtime | Starter auto-configures SDK và bean trong Spring |
| Cấu hình | JVM properties, environment variables và cấu hình agent | Environment/system properties và cấu hình được starter hỗ trợ |
| Tùy chỉnh Spring beans | Không phải cơ chế cấu hình chính | Tự nhiên hơn vì nằm trong ApplicationContext |
| Tắt/bật instrumentation | Có thuộc tính theo module agent | Phụ thuộc starter/module và cấu hình auto-configuration |
| Triển khai | Cần phân phối agent JAR và gắn vào lệnh JVM | Dependency được đóng gói cùng ứng dụng |
| Nâng cấp | Có thể cập nhật agent riêng, cần kiểm thử tương thích | Thường đi cùng dependency/application release |

Không có lựa chọn tốt nhất cho mọi hệ thống. Agent thuận tiện khi muốn bao phủ nhiều thư viện mà không sửa ứng dụng. Starter phù hợp khi muốn tích hợp theo mô hình Spring, quản lý SDK và API qua bean, hoặc muốn cấu hình instrumentation trong vòng đời ứng dụng.

## 5. Cấu hình OTLP và Resource

Cả Java Agent và Spring Boot starter đều có thể dùng các thuộc tính cấu hình OpenTelemetry chuẩn cho Resource và OTLP exporter, nhưng phạm vi thuộc tính riêng của agent không nhất thiết được starter hỗ trợ. Cấu hình chung thường dùng environment variables:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.2,deployment.environment.name=production
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Hoặc system properties:

```bash
-Dotel.service.name=order-service
-Dotel.resource.attributes=service.namespace=commerce,service.version=1.4.2
-Dotel.exporter.otlp.protocol=http/protobuf
-Dotel.exporter.otlp.endpoint=http://otel-collector:4318
```

Với HTTP Protobuf, endpoint chung là base URL và exporter thêm path theo tín hiệu như `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`. Với gRPC, endpoint thường trỏ tới receiver trên cổng `4317` và không thêm các HTTP path. Collector phải bật đúng receiver/pipeline. Trong container/Kubernetes, dùng hostname của service Collector có thể truy cập từ ứng dụng thay vì mặc định dùng `localhost`.

Resource mô tả dịch vụ phát telemetry. Giữ `service.name` nhất quán giữa các replica; dùng `service.version`, `service.namespace`, `deployment.environment.name` và `service.instance.id` để bổ sung ngữ cảnh cần thiết. Tránh đưa ID request hoặc dữ liệu cá nhân vào Resource hay metric attributes.

## 6. Cấu hình trong application environment và Spring configuration

Starter chạy trong Spring Boot nên thường được cấu hình cùng môi trường ứng dụng, chẳng hạn environment variables của container hoặc system properties của JVM. Một số cấu hình Spring-specific có thể được cung cấp bằng property của starter theo version; cần kiểm tra tài liệu của đúng release trước khi giả định mọi `otel.*` đều là Spring `@ConfigurationProperties`.

Ví dụ `application.yml` có thể dùng để giữ các cấu hình Spring của ứng dụng, trong khi các thuộc tính OpenTelemetry chuẩn được truyền qua environment:

```yaml
spring:
  application:
    name: order-service
```

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Không đồng nhất `spring.application.name` với `service.name` nếu starter không có cơ chế ánh xạ rõ ràng trong version đang dùng. Hãy kiểm tra Resource thực tế ở backend. Có thể đặt cùng một giá trị ở hai nơi để dễ quản lý, nhưng cần xác nhận `service.name` cuối cùng đúng như mong muốn.

## 7. SDK ownership và tránh khởi tạo hai SDK

Một ứng dụng nên có một nguồn sở hữu OpenTelemetry SDK chính cho các pipeline telemetry của nó. Nếu Java Agent đã khởi tạo SDK và đăng ký `GlobalOpenTelemetry`, việc thêm starter có thể dẫn tới nhiều thành phần cùng cố gắng cấu hình hoặc đăng ký instrumentation. Nếu starter đã tạo SDK bean, code ứng dụng không nên tự tạo thêm `OpenTelemetrySdk` chỉ để lấy một tracer khác.

Các nguyên tắc:

- Khi dùng Java Agent làm cơ chế chính, để agent quản lý SDK runtime; code nghiệp vụ dùng API toàn cục hoặc adapter bean nếu cần DI.
- Khi dùng Spring Boot starter làm cơ chế chính, dùng bean `OpenTelemetry` do starter cung cấp và cấu hình SDK qua cơ chế của starter.
- Nếu cần SDK tùy chỉnh, xác định rõ auto-configuration nào phải được thay thế hoặc tắt theo tài liệu version đang dùng.
- Không gọi `GlobalOpenTelemetry.set()` tùy tiện sau khi agent hoặc starter đã đăng ký global instance.
- Không tạo một `SdkTracerProvider`, `SdkMeterProvider` và exporter riêng bên cạnh SDK hiện tại chỉ để instrument một service.
- Đảm bảo shutdown/flush thuộc về thành phần sở hữu SDK; không để nhiều component cùng đóng một provider.

Việc có nhiều `Tracer` object từ cùng một `OpenTelemetry` instance là bình thường nếu chúng thuộc các instrumentation scope khác nhau. Điều cần tránh là nhiều SDK độc lập cùng xuất một tập telemetry không được thiết kế để tách biệt.

## 8. Có nên chạy Java Agent và Spring Boot starter cùng lúc?

Thông thường nên chọn một cơ chế làm chủ automatic instrumentation cho ứng dụng. Nếu cùng bật Java Agent và starter, cả hai có thể instrument các ranh giới giống nhau hoặc tạo hai pipeline SDK. Hệ quả có thể là span HTTP/JDBC trùng, metric bị ghi hai lần, Resource khác nhau hoặc lỗi global registration.

Có thể có trường hợp cần kết hợp có chủ đích, ví dụ agent chỉ phụ trách một thư viện ngoài Spring còn starter cung cấp một tích hợp Spring riêng. Khi đó phải xác định rõ module nào do mỗi bên quản lý, tắt instrumentation chồng lấn theo cách được hỗ trợ và kiểm tra trace/metrics thực tế. Không giả định rằng chỉ cần thêm starter vào ứng dụng đang có agent là hai bên tự phối hợp hoàn hảo.

Trước khi kết hợp, hãy trả lời:

1. Thành phần nào sở hữu SDK và exporter?
2. Những instrumentation module nào được agent bật?
3. Starter có tạo instrumentation cho cùng HTTP server/client, JDBC hoặc messaging không?
4. Có bean `OpenTelemetry` nào trong Spring context và nó trỏ tới instance nào?
5. Có bao nhiêu span cho một request hoặc một truy vấn database?
6. Có metric nào được xuất hai lần với cùng Resource và attributes không?

Nếu không thể chỉ ra rõ ownership và ranh giới của từng bên, hãy triển khai một cơ chế duy nhất trước. Sau khi có trace chuẩn, mới bổ sung thành phần còn thiếu với kiểm thử chứng minh không có overlap.

## 9. Quan hệ với Spring Boot Actuator, Micrometer và Observation API

Spring Boot Actuator/Micrometer là hệ sinh thái observability của Spring. OpenTelemetry Java Agent và Spring Boot starter là các cách tích hợp OpenTelemetry. Chúng có thể cùng xuất hiện trong một ứng dụng, nhưng cần phân biệt API, bridge và registry đang sở hữu từng phép đo.

Ví dụ, Spring Boot Actuator có thể tạo metrics Micrometer; một Micrometer registry có thể xuất metrics qua OTLP. Đồng thời Java Agent hoặc OpenTelemetry starter cũng có thể xuất metrics từ instrumentation khác. Nếu hai nguồn đo cùng một request hoặc cùng một JVM metric, backend có thể nhận dữ liệu trùng hoặc các metric cùng tên nhưng khác semantics.

Spring Observation API có thể được kết nối với tracing/metrics thông qua Micrometer Tracing và bridge phù hợp. Nếu ứng dụng đã dùng bridge để tạo span HTTP, cần kiểm tra Java Agent hoặc OTel starter có đang tạo thêm span cho cùng request hay không. Chọn một chủ sở hữu cho từng ranh giới instrumentation và tránh cấu hình hai bridge chồng lấn.

### Phân biệt ba lớp

| Thành phần | Vai trò |
|---|---|
| Spring Boot Actuator | Expose health, info và endpoint quản trị ứng dụng |
| Micrometer | API metrics và Observation trong hệ sinh thái Spring |
| OpenTelemetry SDK/instrumentation | API và pipeline traces, metrics, logs theo OpenTelemetry |

Có thể tích hợp chúng thông qua bridge/registry phù hợp, nhưng không nên xem chúng là một SDK duy nhất hoặc mặc định rằng một cấu hình exporter sẽ điều khiển mọi đường xuất metrics.

## 10. Tùy chỉnh instrumentation và tạo span nghiệp vụ

Dù dùng agent hay starter, các bước nghiệp vụ riêng thường cần instrumentation thủ công. Ví dụ, thư viện HTTP có thể được instrument tự động, nhưng quy tắc xác nhận hạn mức hoặc quyết định nghiệp vụ có thể cần span riêng.

```java
Span span = tracer.spanBuilder("payment.check_limit")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("payment.channel", channel)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    limitService.check(account, amount);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Đặt tên span ổn định, không chứa account ID hoặc transaction ID. Chỉ thêm attributes có cardinality phù hợp và được phép thu thập. Không tạo span `SERVER` hoặc `CLIENT` thủ công nếu agent/starter đã tạo span HTTP tương ứng.

Nếu cần tùy chỉnh instrumentation tự động, Java Agent có các thuộc tính riêng theo module và hỗ trợ extension theo cơ chế của agent. Với starter, hãy dùng extension point, bean hoặc dependency instrumentation mà phiên bản starter hỗ trợ. Không áp dụng thuộc tính `otel.instrumentation.*` của agent cho starter nếu tài liệu không xác nhận nó được hỗ trợ.

## 11. Context propagation và bất đồng bộ

Cả hai cách tích hợp đều cần giữ context qua ranh giới bất đồng bộ. Agent có thể tự truyền context qua một số executor/framework được hỗ trợ. Starter cũng có thể tích hợp các framework mà nó bao gồm, nhưng không nên giả định mọi executor tùy chỉnh đều được bọc tự động.

Khi một executor boundary chưa được hỗ trợ, ứng dụng có thể capture context lúc submit và dùng `Context.wrap()` hoặc Spring `TaskDecorator`:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> processOrder(orderId)));
```

Trước khi thêm wrapper thủ công, kiểm tra trace thực tế và phiên bản instrumentation. Nếu agent/starter đã truyền đúng context, wrapper thứ hai thường không cần thiết. Nếu task chạy sau khi HTTP request đã kết thúc và có vòng đời độc lập, cân nhắc tạo trace riêng với span link thay vì kéo dài trace request ngoài ý nghĩa nghiệp vụ.

## 12. Chọn Java Agent hay Spring Boot starter?

### Chọn Java Agent khi

- Muốn instrument ứng dụng hiện có với thay đổi mã nguồn tối thiểu.
- Có nhiều thư viện hoặc framework cần auto instrumentation, gồm cả dependency ngoài Spring.
- Có thể kiểm soát lệnh khởi chạy JVM, image hoặc `JAVA_TOOL_OPTIONS`.
- Muốn cập nhật instrumentation độc lập với release ứng dụng.
- Chấp nhận quản lý agent JAR, support matrix và cấu hình runtime.

### Chọn Spring Boot starter khi

- Ứng dụng được quản lý theo mô hình Spring Boot dependency và auto-configuration.
- Muốn inject `OpenTelemetry` qua constructor và tích hợp với Spring bean lifecycle.
- Muốn cấu hình SDK/instrumentation như một phần của dependency ứng dụng.
- Phạm vi instrumentation của starter và các module đi kèm đáp ứng thư viện đang dùng.
- Muốn tùy chỉnh SDK thông qua các bean/extension point được starter hỗ trợ.

### Khi nào cần đánh giá lại?

Nếu starter không instrument được một thư viện cần thiết, có thể bổ sung instrumentation module tương thích hoặc xem xét agent. Nếu agent gây xung đột với runtime hoặc cách đóng gói, starter có thể phù hợp hơn nếu đáp ứng yêu cầu. Việc lựa chọn nên dựa trên support matrix, yêu cầu vận hành, quyền sở hữu SDK và kết quả kiểm thử trên ứng dụng thật.

## 13. Quy trình triển khai cho dịch vụ Spring Boot

Một quy trình triển khai thực tế có thể thực hiện như sau:

1. **Kiểm kê ứng dụng:** ghi nhận JDK, Spring Boot, servlet/reactive stack, HTTP client, JDBC, messaging và logging framework.
2. **Chọn cơ chế:** chọn Java Agent hoặc starter làm cơ chế chính; xác định rõ SDK owner.
3. **Khóa phiên bản:** pin agent hoặc starter và các instrumentation dependency theo release tương thích.
4. **Cấu hình Resource:** đặt `service.name`, version, namespace và environment nhất quán.
5. **Cấu hình OTLP:** chọn gRPC hoặc HTTP Protobuf, endpoint và TLS/authentication phù hợp.
6. **Chạy một request đại diện:** kiểm tra server span, client span, database span và propagation.
7. **Thêm span nghiệp vụ:** chỉ instrument các bước chưa được tự động quan sát.
8. **Kiểm tra metrics/logs:** xác nhận nguồn metrics không bị trùng; log correlation hoạt động và log export được cấu hình riêng khi cần.
9. **Đo chi phí:** so sánh startup time, CPU, memory, throughput và lượng telemetry.
10. **Canary và rollback:** triển khai từng phần, theo dõi lỗi và giữ cấu hình quay lại phiên bản trước.

## 14. Kiểm tra và troubleshooting

| Hiện tượng | Kiểm tra với Java Agent | Kiểm tra với Spring Boot starter |
|---|---|---|
| Không có telemetry | Agent JAR path, `-javaagent`, premain log, exporter config | Dependency, auto-configuration report, bean và exporter config |
| Không có `OpenTelemetry` bean | Agent không mặc định cung cấp Spring bean; dùng Global API hoặc adapter | Kiểm tra starter auto-configuration và điều kiện tạo bean |
| Không có span HTTP | Kiểm tra agent instrumentation module và version thư viện | Kiểm tra starter/module instrumentation có hỗ trợ web stack hiện tại không |
| Span trùng | Kiểm tra agent và bridge/starter cùng instrument một boundary | Kiểm tra starter, agent, Micrometer Tracing hoặc custom instrumentation overlap |
| Metrics trùng | Kiểm tra agent instrumentation, Micrometer registry và custom meter | Kiểm tra OTel metrics và Micrometer OTLP registry cùng đo một đại lượng không |
| Resource sai | Kiểm tra agent config precedence và detector | Kiểm tra starter properties, bean Resource và detector |
| Downstream trace bị tách | Kiểm tra agent HTTP/messaging instrumentation và header | Kiểm tra starter instrumentation/propagator và middleware |
| Task async mất context | Kiểm tra executor có được agent hỗ trợ không | Kiểm tra executor bean, framework integration hoặc TaskDecorator |

Khi chẩn đoán, xác định telemetry mất ở bước nào: instrumentation không tạo dữ liệu, SDK không nhận measurement, exporter không gửi, Collector không nhận hay backend không ingest. Startup thành công không chứng minh instrumentation đã hoạt động; cần tạo request thật và xác nhận span trong backend.

## 15. Kiểm thử để phát hiện instrumentation chồng lấn

Nên có một integration test hoặc môi trường staging dùng một request đi qua các ranh giới chính. Với cùng một request, xác nhận:

- Chỉ có một server span đại diện cho request HTTP ở service nhận.
- Chỉ có một client span cho mỗi lời gọi HTTP client được instrument.
- Span JDBC/messaging không bị nhân đôi bởi hai module.
- Các span có trace ID và parent span ID đúng.
- Resource `service.name` và `service.version` nhất quán.
- Metrics có count và unit đúng, không bị xuất từ hai nguồn cùng semantics.
- Logs được liên kết với trace khi logging instrumentation/bridge được cấu hình.
- Context được khôi phục đúng sau async task và exception.
- SDK/exporter được shutdown theo một lifecycle owner.

Nếu chạy cả agent và starter trong test, so sánh kết quả với cấu hình chỉ bật một cơ chế. Nếu số span hoặc metric tăng gấp đôi, xác định instrumentation module cụ thể trước khi tắt/bật toàn bộ pipeline.

## 16. Nguyên tắc lựa chọn

Java Agent được JVM nạp qua `-javaagent`, instrument thư viện ở runtime và phù hợp với nhu cầu bao phủ rộng, thay đổi mã nguồn ít. OpenTelemetry Spring Boot starter được Spring Boot auto-configure, cung cấp SDK và bean trong ApplicationContext, phù hợp với ứng dụng muốn tích hợp OpenTelemetry theo mô hình dependency injection và lifecycle của Spring.

Hãy chọn một cơ chế làm chủ SDK và automatic instrumentation, kiểm tra support matrix của phiên bản thực tế, cấu hình Resource/OTLP rõ ràng và bổ sung instrumentation thủ công cho các bước nghiệp vụ còn thiếu. Chỉ kết hợp agent, starter, Micrometer hoặc bridge khi đã phân định ownership từng ranh giới và kiểm thử không có span/metric trùng. Cách lựa chọn có chủ đích giúp ứng dụng Java/Spring Boot giữ telemetry nhất quán xuyên dịch vụ và dễ vận hành qua OpenTelemetry Collector.
