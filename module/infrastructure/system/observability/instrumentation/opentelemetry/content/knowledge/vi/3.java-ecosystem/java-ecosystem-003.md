# Spring Boot starter và đo lường qua tích hợp thư viện

Spring Boot giúp ứng dụng Java kết nối nhiều thư viện như Spring MVC, WebFlux, HTTP client, JDBC, Kafka và Micrometer. Khi tích hợp OpenTelemetry, những thư viện này có thể tự tạo spans và measurements tại các ranh giới kỹ thuật; mã nghiệp vụ bổ sung ngữ cảnh ở những bước quan trọng. Spring Boot starter gom phần cấu hình SDK và instrumentation vào cơ chế khởi tạo của ứng dụng, giảm lượng cấu hình thủ công và giúp telemetry nhất quán giữa các thành phần.

Bài học này thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tập trung vào cách tích hợp OpenTelemetry với hệ sinh thái Java/Spring Boot để thu thập traces, metrics và logs. Trọng tâm là chọn starter phù hợp, hiểu instrumentation của thư viện, kết nối Micrometer Observation, bổ sung đo lường nghiệp vụ và kiểm tra context xuyên suốt request.

## 1. Vì sao nên tích hợp ở cấp thư viện?

Một request Spring Boot thường đi qua nhiều thành phần: HTTP server nhận request, controller gọi service, service truy vấn database, gọi HTTP service khác hoặc gửi message vào broker. Nếu chỉ tạo một span ở controller, trace sẽ thiếu phần lớn thời gian và quan hệ phụ thuộc. Nếu tự viết instrumentation cho từng thư viện, mã quan sát dễ phụ thuộc implementation và khó bảo trì khi nâng cấp.

Instrumentation ở cấp thư viện giải quyết phần lớn công việc lặp lại. Khi thư viện được hỗ trợ, instrumentation có thể tự động:

- Tạo span server cho request đến và ghi nhận route, method, status theo semantic conventions phù hợp.
- Tạo span client cho lời gọi HTTP đi ra, đồng thời inject trace context vào header.
- Tạo span cho truy vấn database hoặc thao tác messaging khi driver/client tương ứng được hỗ trợ.
- Gắn thông tin lỗi, thời lượng và các thuộc tính kỹ thuật mà thư viện biết rõ.
- Kết nối log hoặc measurement với context hiện tại khi integration tương ứng được cấu hình.

Mã nghiệp vụ vẫn cần bổ sung những thông tin mà thư viện không thể suy ra, ví dụ bước `order.validate`, `payment.authorize` hoặc `inventory.reserve`. Mục tiêu là để trace thể hiện cả hoạt động kỹ thuật lẫn hành trình nghiệp vụ, với tên và thuộc tính có ý nghĩa.

```mermaid
flowchart TD
    A[HTTP request] --> B[Spring MVC / WebFlux instrumentation]
    B --> C[Controller]
    C --> D[Business service span]
    D --> E[JDBC instrumentation]
    D --> F[HTTP client instrumentation]
    D --> G[Kafka instrumentation]
    E --> H[OpenTelemetry SDK]
    F --> H
    G --> H
    B --> H
    H --> I[OTLP Exporter]
    I --> J[OpenTelemetry Collector]
```

Instrumentation tự động tạo ra dữ liệu theo những điểm móc mà thư viện cung cấp. Nó không hiểu toàn bộ ý nghĩa nghiệp vụ và cũng không thể tự động nối context qua mọi executor, thread pool hoặc message broker tùy biến. Những ranh giới đặc thù cần được bổ sung instrumentation thủ công và kiểm chứng bằng trace thực tế.

## 2. Chọn cách tích hợp OpenTelemetry với Spring Boot

Trong ứng dụng Java có ba cách triển khai phổ biến:

| Cách tích hợp | Cách hoạt động | Khi phù hợp |
|---|---|---|
| OpenTelemetry Java agent | Gắn instrumentation lúc JVM khởi động; phần lớn cấu hình nằm ngoài mã ứng dụng | Muốn instrument nhanh nhiều thư viện, ít thay đổi source code |
| OpenTelemetry Spring Boot starter | Tích hợp auto-configuration và instrumentation vào vòng đời Spring Boot | Muốn quản lý dependency và cấu hình cùng ứng dụng Spring Boot |
| OpenTelemetry SDK/API thủ công | Ứng dụng tự tạo provider, exporter và instrumentation | Cần kiểm soát chi tiết hoặc tích hợp thư viện chưa được hỗ trợ |

Không nên để nhiều cơ chế cùng instrument một thư viện mà không có chủ đích. Ví dụ, Java agent và starter có thể cùng tạo span cho một request HTTP; kết quả là trace có span trùng lặp hoặc dữ liệu được xuất hai lần. Trước khi thêm dependency, hãy xác định thành phần nào chịu trách nhiệm khởi tạo SDK và thành phần nào tạo instrumentation.

### 2.1. Thêm Spring Boot starter

OpenTelemetry cung cấp starter cho Spring Boot qua artifact `opentelemetry-spring-boot-starter` thuộc nhóm `io.opentelemetry.instrumentation`. Quản lý phiên bản starter và các instrumentation liên quan bằng BOM tương ứng để tránh trộn các phiên bản không tương thích.

Ví dụ khai báo dependency Maven:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Chỉ cần khi dùng @Observed qua Spring AOP. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-aop</artifactId>
    </dependency>
</dependencies>
```

`otel.instrumentation.version` là phiên bản được chọn trong dependency management của dự án. Cần đối chiếu ma trận tương thích của starter với phiên bản Spring Boot, Java và các thư viện đang dùng. Không giả định mọi phiên bản starter hỗ trợ cùng một tập framework hoặc cùng một cấu hình.

Starter có thể tự cấu hình SDK, Resource, exporter và các instrumentation tương thích trong classpath. Vì thế, khi đã sử dụng starter, không cần tạo thêm `SdkTracerProvider`, `SdkMeterProvider` hoặc `SdkLoggerProvider` thủ công trừ khi có yêu cầu rõ ràng và hiểu được cách chúng được kết nối với SDK đang hoạt động.

### 2.2. Khai báo cấu hình exporter và Resource

Có thể đặt cấu hình OpenTelemetry qua biến môi trường hoặc system properties. Ví dụ dưới đây dùng OTLP/HTTP protobuf để gửi dữ liệu đến Collector tại cổng `4318`:

```properties
otel.service.name=order-api
otel.resource.attributes=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production

otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf

otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp
otel.propagators=tracecontext,baggage

otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
```

Các khóa trên là cấu hình OpenTelemetry phổ biến được SDK autoconfigure và starter hỗ trợ theo phiên bản. Nếu dùng OTLP/gRPC, cấu hình protocol là `grpc` và endpoint thường trỏ đến cổng `4317`. Endpoint, protocol và receiver phải khớp nhau; gửi gRPC vào receiver HTTP hoặc ngược lại sẽ làm export thất bại.

`service.name` nên xác định tên logic ổn định của dịch vụ. `service.version` và `deployment.environment.name` giúp phân biệt bản phát hành và môi trường. Không dùng pod ID hoặc hostname làm `service.name`, vì các replica của cùng một service sẽ bị phân tách thành nhiều thực thể trong backend.

Tỉ lệ `0.10` chỉ là ví dụ. Khi chọn sampler, cần tính đến lưu lượng, dung lượng lưu trữ và yêu cầu điều tra. Nếu Collector sử dụng tail sampling để giữ trace có lỗi hoặc thời gian dài, head sampler tại ứng dụng phải gửi đủ các trace cần đánh giá; Collector không thể khôi phục spans đã bị loại bỏ trước khi export.

## 3. Instrumentation tự động trong hệ sinh thái Spring

Starter chỉ instrument những thư viện có integration tương thích với phiên bản đang chạy và có mặt trong classpath. Việc thêm starter không có nghĩa mọi thư viện Java đều tự động sinh telemetry.

### 3.1. Spring MVC và WebFlux

Với ứng dụng Spring MVC, instrumentation có thể tạo server span khi request đi vào DispatcherServlet. Với ứng dụng WebFlux, instrumentation theo dõi request qua pipeline reactive. Những span này thường là điểm bắt đầu của trace tại service hiện tại.

Các thông tin kỹ thuật hữu ích gồm HTTP method, route đã chuẩn hóa, status code và loại lỗi. Nên dùng route template như `/orders/{orderId}` thay vì URL thực chứa ID. Route template giúp nhóm dữ liệu và tránh tạo thuộc tính có quá nhiều giá trị khác nhau.

Một controller đơn giản có thể giữ nguyên mã nghiệp vụ:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(@RequestBody CreateOrderRequest request) {
        OrderResponse response = orderService.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

Khi instrumentation Spring Web phù hợp đã được bật, request vào controller sẽ có server span mà không cần tạo một span thủ công trùng với span HTTP. Mã nghiệp vụ nên tạo span con cho bước xử lý có ý nghĩa, ví dụ xác thực đơn hàng hoặc giữ hàng.

### 3.2. HTTP client

Ứng dụng Spring có thể dùng `RestClient`, `RestTemplate` hoặc `WebClient`. Integration tương ứng có thể tạo client span và inject `traceparent` vào request đi ra. Phía service nhận request sẽ extract context để span server trở thành span con trong cùng trace.

Ví dụ luồng request:

```text
Browser
  -> order-api: POST /orders
       -> inventory-api: GET /stock/{sku}
       -> payment-api: POST /payments
```

Nếu cả ba service có instrumentation và propagation hoạt động, backend có thể hiển thị một trace gồm server span của `order-api`, client span gọi `inventory-api`, server span tại `inventory-api`, rồi các span tương ứng cho `payment-api`. Nếu mỗi service tự tạo trace mới, trace sẽ bị tách và khó xác định tổng thời gian của request.

Không phải mọi HTTP client tùy biến đều được instrument. Với client wrapper nội bộ hoặc transport riêng, hãy kiểm tra integration hiện có; nếu chưa có, bổ sung inject/extract bằng propagator và tạo span ở ranh giới lời gọi.

### 3.3. JDBC và truy cập dữ liệu

Instrumentation JDBC có thể tạo span cho thao tác database, ghi nhận loại thao tác và thông tin kết nối ở mức phù hợp. Điều này giúp xác định request chậm do logic ứng dụng hay do truy vấn cơ sở dữ liệu.

Các điểm cần lưu ý:

- Không gắn toàn bộ câu SQL có chứa literal nhạy cảm vào span.
- Không đưa giá trị tham số truy vấn hoặc thông tin xác thực database vào thuộc tính telemetry.
- Dùng tên operation hoặc thuộc tính chuẩn mà instrumentation cung cấp; tránh tự thêm nhiều thuộc tính trùng ý nghĩa.
- Với R2DBC hoặc thư viện truy cập dữ liệu khác JDBC, cần kiểm tra integration riêng; instrumentation JDBC không tự động bao phủ mọi driver.

### 3.4. Messaging và tác vụ nền

Với Kafka, JMS hoặc messaging client được hỗ trợ, instrumentation có thể tạo span khi producer gửi message và consumer xử lý message. Context cần được inject vào message headers/metadata và extract ở consumer.

Khác với HTTP request-response, messaging có thể có thời gian chờ dài và xử lý bất đồng bộ. Cần xác định quan hệ trace phù hợp: consumer span có thể tiếp tục context của producer hoặc dùng quan hệ link khi một message thuộc nhiều trace/được gom xử lý. Không nên giữ một thread-local context qua thời gian chờ message; context phải được truyền cùng message.

Với scheduled job, executor hoặc `CompletableFuture`, cần bảo đảm context được truyền qua ranh giới thực thi. Các thư viện instrumentation có thể hỗ trợ một số executor phổ biến, nhưng thread pool hoặc scheduler tùy biến cần được kiểm tra riêng.

## 4. Tích hợp Micrometer Observation và đo lường trong Spring Boot

Spring Boot dùng Micrometer để cung cấp một lớp quan sát thống nhất cho metrics và tracing. `Observation` mô tả một hoạt động; các handler có thể chuyển observation thành metric, span hoặc cả hai tùy cấu hình. Cách này hữu ích khi ứng dụng muốn dùng API của hệ sinh thái Spring mà vẫn đưa dữ liệu vào nền tảng OpenTelemetry.

Phân biệt ba thành phần:

- **Micrometer Observation** mô tả hoạt động và vòng đời quan sát trong ứng dụng.
- **Micrometer Metrics** cung cấp `MeterRegistry`, `Counter`, `Timer`, `Gauge` và các phép đo tổng hợp.
- **Micrometer Tracing** cung cấp abstraction cho span và trace; bridge tương ứng kết nối abstraction này với tracing implementation như OpenTelemetry.

Chỉ thêm Spring Boot Actuator không tự động có nghĩa metrics Micrometer sẽ đi qua OTLP exporter của OpenTelemetry SDK. Cần chọn rõ đường xuất: registry Micrometer phù hợp, bridge metrics tương thích, hoặc API metrics của OpenTelemetry. Bridge `micrometer-tracing-bridge-otel` kết nối tracing của Micrometer với OpenTelemetry; riêng nó không tự động chuyển mọi `MeterRegistry` sang OTLP exporter của SDK. Tránh export cùng một phép đo qua hai pipeline nếu không có mục đích cụ thể.

### 4.1. Ghi nhận thời gian bằng Timer

Với `MeterRegistry`, `Timer` đo số lần gọi và phân bố thời gian thực hiện. Đây là lựa chọn phù hợp cho một operation có thời lượng như xử lý đơn hàng hoặc gọi dịch vụ thanh toán.

```java
@Service
class OrderService {
    private final Timer processTimer;

    OrderService(MeterRegistry meterRegistry) {
        this.processTimer = Timer.builder("business.order.process.duration")
            .description("Thời gian xử lý đơn hàng")
            .tag("channel", "web")
            .register(meterRegistry);
    }

    OrderResponse create(CreateOrderRequest request) {
        return processTimer.record(() -> doCreate(request));
    }

    private OrderResponse doCreate(CreateOrderRequest request) {
        // Thực hiện xác thực và lưu đơn hàng.
        return new OrderResponse("created");
    }
}
```

Tag `channel` có tập giá trị nhỏ và được kiểm soát. Không dùng `orderId`, `customerId`, email hoặc URL đầy đủ làm tag. Mỗi tổ hợp tag tạo một chuỗi thời gian riêng; cardinality tăng nhanh sẽ làm tăng bộ nhớ, tải backend và chi phí truy vấn.

Để xuất metrics Micrometer, có thể dùng registry tương ứng với backend hoặc một registry OTLP được cấu hình riêng. Nếu mục tiêu là hợp nhất metrics với OpenTelemetry SDK, cần xác nhận bridge/registry đang dùng thực sự chuyển các phép đo Micrometer sang đúng SDK và exporter, thay vì chỉ tạo một đường gửi OTLP độc lập.

### 4.2. Dùng Observation cho hoạt động nghiệp vụ

Observation phù hợp khi một hoạt động cần tạo cả span và metric theo convention của Spring/Micrometer. Có thể tạo observation trực tiếp bằng `ObservationRegistry`:

```java
@Service
class InventoryService {
    private final ObservationRegistry observationRegistry;

    InventoryService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    Reservation reserve(String sku, int quantity) {
        return Observation.createNotStarted("inventory.reserve", observationRegistry)
            .lowCardinalityKeyValue("operation", "reserve")
            .observe(() -> doReserve(sku, quantity));
    }

    private Reservation doReserve(String sku, int quantity) {
        // Kiểm tra tồn kho và tạo reservation.
        return new Reservation(sku, quantity);
    }
}
```

Observation được mở và đóng quanh lambda `observe`, kể cả khi thao tác phát sinh exception. Các handler đã đăng ký với `ObservationRegistry` quyết định observation được chuyển thành metric, span hoặc dữ liệu khác. Để có trace OpenTelemetry, cấu hình tracing bridge tương ứng trong stack Spring Boot đang dùng và kiểm tra span được tạo ở backend.

`lowCardinalityKeyValue` dành cho dimension có số lượng giá trị hữu hạn. Thông tin như SKU, user ID hoặc order ID thường có cardinality cao; nếu cần dùng để điều tra, hãy cân nhắc thuộc tính span/log với chính sách bảo vệ dữ liệu phù hợp thay vì thêm vào metric tags.

### 4.3. Dùng annotation `@Observed`

Micrometer cung cấp annotation `@Observed` để đánh dấu một method cần được quan sát. Trong cấu hình Spring phù hợp, cần đăng ký `ObservedAspect` để annotation được áp dụng qua Spring AOP:

```java
@Configuration
class ObservationConfiguration {
    @Bean
    ObservedAspect observedAspect(ObservationRegistry registry) {
        return new ObservedAspect(registry);
    }
}

@Service
class PaymentObservationService {
    @Observed(name = "business.payment.authorize", contextualName = "authorize-payment")
    public PaymentResult authorize(PaymentCommand command) {
        return paymentGateway.authorize(command);
    }
}
```

Annotation chỉ có tác dụng khi aspect/AOP và observation handlers đã được cấu hình. Với Spring AOP, lời gọi nội bộ trong cùng object (self-invocation) thường không đi qua proxy nên có thể không kích hoạt aspect. Hãy kiểm tra đúng điểm gọi method khi xác minh.

Không đánh dấu mọi method bằng `@Observed`. Nên chọn ranh giới nghiệp vụ có ý nghĩa, nếu không trace sẽ có quá nhiều span nhỏ, khó đọc và làm tăng chi phí.

## 5. Bổ sung span nghiệp vụ bằng OpenTelemetry API

Instrumentation tự động thường biết thông tin kỹ thuật nhưng không hiểu quyết định nghiệp vụ. Ví dụ, JDBC biết có truy vấn SQL, nhưng không biết truy vấn đó phục vụ bước giữ hàng hay kiểm tra hạn mức. Một span thủ công có thể biểu đạt phần còn thiếu.

Khi starter cung cấp `OpenTelemetry` bean cho Spring context, có thể inject và tạo `Tracer` dùng chung:

```java
@Service
class PaymentService {
    private final Tracer tracer;
    private final PaymentGateway paymentGateway;

    PaymentService(OpenTelemetry openTelemetry, PaymentGateway paymentGateway) {
        this.tracer = openTelemetry.getTracer("com.example.payment");
        this.paymentGateway = paymentGateway;
    }

    PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("payment.method", command.method());
            return paymentGateway.authorize(command);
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

Đoạn mã giả định starter của phiên bản đang dùng cung cấp bean `OpenTelemetry`; nếu ứng dụng sử dụng một cơ chế khởi tạo khác, hãy inject instance đang quản lý SDK thay vì tạo provider thứ hai. `makeCurrent()` đặt span vào context hiện tại để các instrumentation chạy bên trong có thể tạo span con. `Scope` phải được đóng và span phải được kết thúc trong `finally`.

Chỉ đưa thuộc tính cần thiết vào span. Không ghi số thẻ, mã bảo mật thanh toán, access token, mật khẩu hoặc payload chứa dữ liệu cá nhân. Nếu cần liên kết một thực thể nghiệp vụ, dùng mã tham chiếu đã được kiểm soát và tuân thủ chính sách lưu trữ của hệ thống.

## 6. Logs có liên kết với trace

Trong ứng dụng Spring Boot, logging thường đi qua SLF4J với Logback hoặc Log4j. Để log liên kết với trace, hệ thống cần tích hợp context OpenTelemetry với logging framework hoặc cấu hình log correlation tương ứng. Khi một log được tạo trong context có span hiện hành, bản ghi có thể mang `trace_id` và `span_id`.

Có hai mô hình thu thập phổ biến:

1. Ứng dụng xuất log qua logging framework ra stdout/stderr; Collector hoặc agent thu log từ môi trường chạy và chuyển tiếp đến backend.
2. Ứng dụng dùng bridge/appender tương thích để chuyển log record trực tiếp vào OpenTelemetry Logs SDK và xuất qua OTLP.

Chọn mô hình theo nền tảng triển khai. Nếu Collector đã thu stdout, đồng thời ứng dụng cũng export cùng log qua SDK, backend có thể nhận bản ghi trùng lặp. Kiểm tra pipeline log trước khi bật nhiều appender hoặc receiver.

Log nên có thời điểm, severity, logger, message và các thuộc tính cần thiết. Không coi `trace_id` là nội dung thay thế cho message; correlation giúp tìm trace, còn message phải giải thích sự kiện. Cần lọc secret và dữ liệu nhạy cảm trước khi dữ liệu rời khỏi tiến trình.

## 7. Context propagation qua các ranh giới thực thi

OpenTelemetry Context chứa span hiện hành và các giá trị gắn với quá trình xử lý. Với HTTP, W3C Trace Context thường truyền thông tin qua header `traceparent`; Baggage truyền thêm các cặp key-value được cho phép.

Trong Spring MVC, context thường theo request thread. Trong WebFlux và Reactor, việc chuyển thread là bình thường; context phải được truyền qua cơ chế context propagation tương ứng. Với `@Async`, executor, `CompletableFuture`, scheduler hoặc thread pool tự tạo, cần kiểm tra instrumentation hoặc context wrapper có truyền context hay không.

Với messaging, producer inject context vào message headers và consumer extract trước khi xử lý. Khi một consumer xử lý batch gồm nhiều message, mô hình parent-child đơn giản có thể không biểu đạt đầy đủ quan hệ; có thể cần span links để liên kết nhiều trace nguồn.

Không đưa dữ liệu bí mật hoặc thông tin nhận dạng cá nhân vào Baggage vì nó có thể được truyền qua nhiều service và hệ thống bên ngoài. Chỉ cho phép các key đã được xác định và kiểm soát.

## 8. Kiểm tra instrumentation trong ứng dụng

Sau khi cấu hình starter, không nên chỉ dựa vào việc ứng dụng khởi động thành công. Hãy gửi request thử nghiệm và kiểm tra kết quả ở Collector/backend.

| Kiểm tra | Kết quả mong đợi | Dấu hiệu cần điều tra |
|---|---|---|
| HTTP server span | Có span cho request vào, route được chuẩn hóa | Không có span: thiếu instrumentation hoặc exporter chưa hoạt động |
| HTTP client span | Có span con cho lời gọi đi ra và `traceparent` được inject | Trace bị tách: propagation hoặc client integration chưa hoạt động |
| Database span | Có span cho truy vấn qua driver được hỗ trợ | Không có span: driver hoặc cách truy cập chưa được instrument |
| Business span/Observation | Có span hoặc observation cho bước nghiệp vụ đã đánh dấu | Không xuất hiện: kiểm tra bean, aspect, proxy và handler |
| Metrics | Có counter/timer với dimension hữu hạn | Số chuỗi thời gian tăng nhanh: kiểm tra tag cardinality |
| Log correlation | Log có trace/span ID khi được tạo trong span | Thiếu ID: kiểm tra MDC/context bridge hoặc đường thu log |
| Shutdown | Dữ liệu trong batch được flush trong thời gian chờ | Mất dữ liệu cuối tiến trình: kiểm tra shutdown lifecycle |

Một kịch bản kiểm tra đơn giản:

1. Gửi một request tạo đơn hàng đến `order-api`.
2. Xác nhận trace có server span, span nghiệp vụ và các client/database span tương ứng.
3. Kiểm tra trace ID được giữ nguyên khi request gọi sang service khác.
4. Kiểm tra metric thời gian xử lý tăng và tag chỉ gồm các giá trị đã kiểm soát.
5. Gây ra một lỗi thử nghiệm để xác nhận span có trạng thái lỗi và log có thể liên kết với trace.
6. Dừng ứng dụng một cách graceful và xác nhận các batch còn lại được flush.

## 9. Lỗi tích hợp thường gặp

**Có hai server span cho cùng một request.** Nguyên nhân có thể là Java agent và starter cùng instrument Spring Web, hoặc một filter tự tạo span trùng với instrumentation tự động. Xác định nguồn tạo từng span và tắt integration trùng lặp.

**Không có span từ thư viện.** Có thể thư viện/driver không được hỗ trợ, phiên bản không tương thích, dependency bị loại khỏi classpath hoặc instrumentation bị tắt. Kiểm tra danh sách integration của đúng phiên bản starter và thử một request đơn giản.

**Trace bị đứt khi chạy bất đồng bộ.** Context chưa được truyền qua executor, Reactor hoặc message headers. Kiểm tra điểm chuyển thread và cấu hình context propagation của integration.

**Metrics bị nhân đôi.** Có thể cùng phép đo được xuất bởi Micrometer registry và OpenTelemetry SDK, hoặc nhiều registry/handler cùng đăng ký. Xác định mỗi instrument có bao nhiêu đường export.

**Backend nhận quá nhiều chuỗi thời gian.** Thường do tag có cardinality cao như ID người dùng, mã đơn hàng hoặc URL động. Thay bằng nhóm giá trị hữu hạn và chuyển thông tin cần điều tra sang span/log có kiểm soát.

**Log không có trace ID.** Logging framework chưa được nối với context hiện tại, log được tạo ở thread không mang context hoặc log được thu từ stdout mà chưa có correlation. Kiểm tra MDC/context integration và thời điểm log được tạo.

## 10. Quy trình đưa vào production

Khi triển khai OpenTelemetry vào một dịch vụ Java/Spring Boot, thực hiện theo thứ tự:

1. Chọn một cơ chế quản lý SDK: Spring Boot starter, Java agent hoặc cấu hình thủ công.
2. Chốt phiên bản tương thích giữa Java, Spring Boot, starter và các instrumentation dependency.
3. Khai báo Resource và endpoint OTLP theo môi trường triển khai.
4. Bật instrumentation cho các thư viện thực sự được sử dụng; tránh bật nhiều integration chồng lặp.
5. Kết nối Micrometer Observation/Tracing nếu ứng dụng đang dùng API quan sát của Spring.
6. Bổ sung span nghiệp vụ ở các ranh giới quan trọng, dùng tên và thuộc tính có ý nghĩa.
7. Kiểm soát metric cardinality, sampling, dữ liệu log và Baggage.
8. Kiểm tra traces, metrics, logs và propagation end-to-end qua Collector.
9. Kiểm tra lỗi exporter, tải CPU/bộ nhớ, shutdown và khả năng flush dữ liệu trước khi triển khai rộng.

Khi tích hợp đúng, instrumentation thư viện cung cấp bối cảnh kỹ thuật xuyên suốt request; Micrometer và OpenTelemetry API bổ sung phép đo và span nghiệp vụ. Resource thống nhất giúp nhận diện service, propagation nối các tiến trình, còn Collector tiếp nhận và định tuyến dữ liệu đến backend phục vụ chẩn đoán.

## 11. Những điểm cần ghi nhớ

- Spring Boot starter giúp cấu hình SDK và instrumentation theo vòng đời ứng dụng; khả năng instrument phụ thuộc phiên bản và thư viện có trong classpath.
- Java agent, starter và instrumentation thủ công cần được phối hợp để tránh span trùng lặp và nhiều SDK trong cùng tiến trình.
- Spring MVC/WebFlux, HTTP client, JDBC và messaging có thể tự tạo telemetry khi integration tương ứng được hỗ trợ.
- Micrometer Observation mô tả hoạt động; registry và tracing bridge quyết định metrics/traces được chuyển đến đâu.
- Dùng `Timer`, `Counter` hoặc `Observation` cho phép đo nghiệp vụ; giữ tag metric có cardinality thấp.
- Dùng OpenTelemetry API để thêm span ở ranh giới nghiệp vụ mà instrumentation thư viện không hiểu.
- Context phải được truyền qua Reactor, executor, HTTP và message headers để trace không bị đứt.
- Kiểm tra log correlation, exporter, sampling và shutdown bằng một request end-to-end trước khi phát hành.
