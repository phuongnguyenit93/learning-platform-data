# Truyền ngữ cảnh qua lời gọi dịch vụ và tác vụ bất đồng bộ

Một request đi qua nhiều service thường tạo ra nhiều span: server span ở service nhận request, client span ở service gọi đi, server span ở service downstream và các span nội bộ cho công việc bất đồng bộ. Để nhìn thấy chúng như một distributed trace thống nhất, các service phải truyền đúng Trace Context qua ranh giới HTTP/message; bên trong một JVM, Context phải được giữ khi công việc chuyển sang thread hoặc executor khác.

Bài thực hành này xây dựng luồng `orders-api` gọi `inventory-api`, sau đó chạy một tác vụ audit trên executor nền. Ta sẽ dùng OpenTelemetry Java Agent để instrument HTTP server/client, dùng W3C Trace Context để truyền `traceparent`, và dùng OpenTelemetry Context API để truyền Context vào tác vụ bất đồng bộ. Log trong mỗi operation sẽ được kiểm tra để xác nhận Trace ID/Span ID tương ứng.

Mục tiêu là có thể lần theo một request từ đầu đến cuối, nhận diện chính xác nơi Context bị mất và kiểm tra việc khôi phục Context sau khi task kết thúc. Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Thực hành tổng hợp; nội dung kết nối các kiến thức về spans, propagation, Java instrumentation, logging correlation và kiểm thử end-to-end trong ứng dụng Java/Spring Boot.

## 1. Kết quả mong đợi

Luồng thực hành:

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders-api
    participant Inventory as inventory-api
    participant Executor as Audit executor
    Client->>Orders: POST /orders
    Note over Orders: Server span A
    Orders->>Inventory: GET /inventory/{sku}<br/>traceparent
    Note over Inventory: Server span B
    Inventory-->>Orders: Availability
    Orders->>Executor: Submit audit task with Context
    Note over Executor: Child span C
    Executor-->>Orders: Audit result
    Orders-->>Client: Order response
~~~

Với một request được tracing, ta kỳ vọng:
- `orders-api` tạo server span.
- HTTP client span của `orders-api` là child của server span.
- `inventory-api` extract `traceparent` và tạo server span cùng Trace ID.
- Tác vụ audit chạy ở thread khác nhưng vẫn nhận Context của request.
- Span audit có cùng Trace ID và parent là span hiện hành đã capture.
- Logs được phát trong active span có Trace ID/Span ID khi logging integration hỗ trợ.
- Khi task hoàn tất, Context cũ không rò sang task/request kế tiếp.

Khi xem trace, các Span ID khác nhau là bình thường. Điều cần giữ là Trace ID chung và quan hệ parent-child đúng.

## 2. Kiến trúc lab

Ta dùng ba tiến trình:
- `orders-api`: Spring Boot MVC, nhận request, gọi inventory và submit audit task.
- `inventory-api`: Spring Boot MVC, cung cấp endpoint kiểm tra tồn kho.
- OpenTelemetry Collector: nhận OTLP từ hai service và hiển thị dữ liệu trong debug exporter.

~~~mermaid
flowchart LR
    U["HTTP client"] --> O["orders-api :8080"]
    O -->|"HTTP + traceparent"| I["inventory-api :8081"]
    O -->|"Context.wrap(executor)"| A["Audit worker thread"]
    O --> C["OTLP gRPC :4317"]
    I --> C
    C --> D["Collector debug exporter"]
~~~

Dùng Java Agent cho hai service để tự động instrument Spring MVC và HTTP client. Dùng Context API cho executor do ứng dụng quản lý nếu agent/framework chưa tự propagate Context qua boundary đó. Không thêm một cơ chế propagation thứ hai cho cùng boundary khi agent đã xử lý; hãy kiểm tra instrumentation thực tế trước khi quyết định.

### 2.1 Cấu trúc project minh họa

~~~text
otel-context-lab/
  collector/
    otelcol.yaml
  orders-api/
    src/main/java/.../OrdersController.java
    src/main/java/.../AuditService.java
    src/main/resources/application.yml
  inventory-api/
    src/main/java/.../InventoryController.java
    src/main/resources/application.yml
~~~

Hai ứng dụng dùng cùng JDK/Spring Boot line tương thích. Pin version của Spring Boot, OpenTelemetry Java Agent và Collector trong lab để kết quả có thể lặp lại. Các snippet bên dưới là phần cốt lõi; package name, DTO và dependency version cần điều chỉnh theo project thực tế.

## 3. Khởi chạy Collector cho lab

Tạo `collector/otelcol.yaml`:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Cấu hình này nhận traces qua OTLP gRPC hoặc HTTP và ghi chi tiết span ra log của Collector. Dùng Collector distribution có receiver OTLP và debug exporter; xác minh component có trong đúng image/version đang chạy. Chỉ mở các receiver trên interface cần thiết trong môi trường lab cô lập.

Chạy Collector bằng file config này theo cách triển khai của môi trường. Xác nhận Collector khởi động và receiver lắng nghe port 4317 trước khi chạy hai ứng dụng.

### 3.1 Đọc output

Trong output debug exporter, tìm:
- Resource có `service.name`.
- Span name và SpanKind.
- Trace ID, Span ID, Parent Span ID.
- Attributes HTTP.
- Status và events nếu có.

Debug exporter là đích kiểm thử cục bộ, không phải backend lưu trữ production. Không bật dump payload nhạy cảm trong môi trường thật.

## 4. Cấu hình hai Spring Boot service

Cả hai service cần:
- Spring Web MVC.
- OpenTelemetry Java Agent được gắn vào JVM.
- OTLP exporter trỏ đến Collector.
- W3C Trace Context propagator.
- Service identity riêng biệt.

Ví dụ environment cho `orders-api`:

~~~bash
JAVA_TOOL_OPTIONS=-javaagent:/otel/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=local,service.version=1.0.0
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=always_on
~~~

Cho `inventory-api`, giữ endpoint giống nhau nhưng đổi service name:

~~~bash
JAVA_TOOL_OPTIONS=-javaagent:/otel/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=inventory-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=local,service.version=1.0.0
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=always_on
~~~

`always_on` chỉ phù hợp cho lab để dễ quan sát mọi trace. Production cần sampling policy được thiết kế theo traffic, lỗi, latency và ngân sách. Nếu ứng dụng chạy trong container, `localhost` trỏ đến chính container; hãy thay endpoint bằng hostname/service name có thể truy cập từ container đó.

### 4.1 Vai trò của Java Agent

Trong lab, agent tự động instrument các boundary được hỗ trợ:
- Spring MVC server request.
- HTTP client request.
- Các thư viện/framework khác tùy agent version.

Khi request đến `orders-api`, server instrumentation tạo server span và đặt Context hiện hành. Khi controller gọi HTTP client đã được instrument, client instrumentation tạo client span và inject W3C Trace Context vào outbound request. `inventory-api` extract context và tạo server span downstream.

Danh sách instrumentation được hỗ trợ thay đổi theo Java Agent version và thư viện HTTP client thực tế. Nếu không thấy client/server span, kiểm tra compatibility matrix của agent, client implementation, dependency và agent startup log.

### 4.2 Không tạo span thủ công trùng với auto instrumentation

Không tạo thêm một server span thủ công quanh toàn bộ controller nếu Java Agent đã tạo server span. Span thủ công nên mô tả operation nội bộ có ý nghĩa như `orders.audit` hoặc `inventory.reserve`.

Nếu cùng một HTTP call có hai client spans giống nhau, kiểm tra xem vừa có auto instrumentation vừa có custom instrumentation cho cùng call hay không.

## 5. Tạo endpoint ở inventory-api

Ví dụ controller:

~~~java
@RestController
@RequestMapping("/inventory")
public class InventoryController {
    private static final Logger log =
        LoggerFactory.getLogger(InventoryController.class);

    @GetMapping("/{sku}")
    public InventoryResponse check(@PathVariable String sku) {
        SpanContext context = Span.current().getSpanContext();

        log.info(
            "Inventory check; traceValid={}, sku={}",
            context.isValid(),
            sku
        );

        return new InventoryResponse(sku, true, 12);
    }
}
~~~

DTO minh họa:

~~~java
public record InventoryResponse(
    String sku,
    boolean available,
    int quantity
) {}
~~~

Server span được Java Agent tạo khi request đi qua Spring MVC. `Span.current()` dùng để kiểm tra span hiện hành tại vị trí controller. Log không cần tự nối Trace ID vào message nếu logging integration đã đưa correlation vào MDC/LogRecord.

Trong production, xem xét phân loại dữ liệu trước khi log `sku`; ví dụ này dùng mã hàng tổng hợp trong lab.

## 6. Tạo HTTP client ở orders-api

Dùng `RestTemplate` được Spring quản lý:

~~~java
@Configuration
public class HttpClientConfig {
    @Bean
    RestTemplate restTemplate(RestTemplateBuilder builder) {
        return builder
            .rootUri("http://localhost:8081")
            .build();
    }
}
~~~

Client gọi inventory:

~~~java
@Service
public class InventoryClient {
    private final RestTemplate restTemplate;

    public InventoryClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public InventoryResponse check(String sku) {
        return restTemplate.getForObject(
            "/inventory/{sku}",
            InventoryResponse.class,
            sku
        );
    }
}
~~~

Khi agent có instrumentation tương thích cho HTTP client path này, outbound call tạo client span và inject `traceparent`. Downstream server instrumentation extract header để tiếp tục trace.

Không tự thêm một `traceparent` giả bằng cách copy Trace ID vào header tùy chỉnh. Nếu phải tự quản lý một HTTP transport chưa được instrument, dùng OpenTelemetry TextMapPropagator inject/extract đúng W3C format; không tự viết parser/formatter riêng.

### 6.1 Quan sát traceparent tại downstream

Trong lab, có thể tạm kiểm tra header inbound:

~~~java
@GetMapping("/{sku}")
public InventoryResponse check(
    @PathVariable String sku,
    HttpServletRequest request
) {
    String traceparent = request.getHeader("traceparent");
    log.info("Received W3C trace context; present={}", traceparent != null);
    return new InventoryResponse(sku, true, 12);
}
~~~

Đây là biến thể chẩn đoán thay cho method `check` ở ví dụ trước, không khai báo thêm một handler trùng route. Chỉ log việc header có mặt trong bài test, không cần ghi raw header vào production log. Traceparent chứa định danh kỹ thuật; downstream cần dùng propagator để extract thay vì chỉ kiểm tra chuỗi.

## 7. Truyền Context qua Executor bất đồng bộ

Thread-local Context của request thread không tự động có mặt trên mọi worker thread. Khi submit task, capture Context hiện hành và wrap executor.

Cấu hình executor:

~~~java
@Configuration
public class AsyncConfig {
    @Bean(destroyMethod = "shutdown")
    ExecutorService auditExecutor() {
        return Executors.newFixedThreadPool(4);
    }
}
~~~

Service thực hiện audit:

~~~java
@Service
public class AuditService {
    private static final Logger log =
        LoggerFactory.getLogger(AuditService.class);

    private final ExecutorService auditExecutor;
    private final Tracer tracer;

    public AuditService(
        ExecutorService auditExecutor,
        OpenTelemetry openTelemetry
    ) {
        this.auditExecutor = auditExecutor;
        this.tracer = openTelemetry.getTracer("orders.audit");
    }

    public CompletableFuture<String> recordAsync(String orderId) {
        Context requestContext = Context.current();
        Executor contextAwareExecutor =
            requestContext.wrap(auditExecutor);

        return CompletableFuture.supplyAsync(() -> {
            Span span = tracer.spanBuilder("orders.audit")
                .setParent(requestContext)
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

            try (Scope scope = span.makeCurrent()) {
                log.info("Audit task started; orderId={}", orderId);
                return "recorded";
            } catch (RuntimeException error) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
                throw error;
            } finally {
                span.end();
            }
        }, contextAwareExecutor);
    }
}
~~~

Có hai thao tác quan trọng:
1. `Context.current()` capture Context ở request thread khi submit task.
2. `requestContext.wrap(auditExecutor)` đặt Context đó làm current trong lúc executor chạy task và khôi phục Context trước đó sau khi task kết thúc.

Span `orders.audit` đặt parent là Context đã capture. Scope được đóng tự động, span được kết thúc trong `finally`. Nếu Java Agent hoặc framework đã tự propagate Context qua executor này, không cần thêm wrapper thứ hai; kiểm tra trace để xác nhận chỉ có một quan hệ parent-child như mong đợi.

### 7.1 Vì sao cần capture trước khi submit?

Không gọi `Context.current()` bên trong worker rồi kỳ vọng nhận Context của request ban đầu. Worker thread có thể đang có Context root hoặc Context của một task trước đó. Phải capture ở thread submit khi request span còn active.

Không giữ Trace ID trong static variable. Nhiều request chạy đồng thời có thể ghi đè giá trị và làm log/span gắn nhầm trace.

### 7.2 Không để Context rò giữa các task

Context wrapper đặt Context trong phạm vi thực thi và khôi phục Context trước đó khi callback kết thúc. Điều này quan trọng vì thread pool tái sử dụng thread.

Test hai task liên tiếp:
- Task A chạy trong request trace A.
- Task B chạy trong request trace B.
- Log trong A phải có Trace ID A.
- Log trong B phải có Trace ID B.
- Không task nào nhận nhầm Trace ID của task trước.

## 8. Ghép luồng trong orders-api

Controller kết hợp HTTP call và async task:

~~~java
@RestController
@RequestMapping("/orders")
public class OrdersController {
    private final InventoryClient inventoryClient;
    private final AuditService auditService;

    public OrdersController(
        InventoryClient inventoryClient,
        AuditService auditService
    ) {
        this.inventoryClient = inventoryClient;
        this.auditService = auditService;
    }

    @PostMapping
    public OrderResponse create(@RequestBody CreateOrderRequest request) {
        InventoryResponse inventory =
            inventoryClient.check(request.sku());

        if (!inventory.available()) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT,
                "Inventory unavailable"
            );
        }

        String auditResult = auditService
            .recordAsync(request.orderId())
            .join();

        return new OrderResponse(
            request.orderId(),
            inventory.sku(),
            auditResult
        );
    }
}
~~~

DTO:

~~~java
public record CreateOrderRequest(
    String orderId,
    String sku
) {}

public record OrderResponse(
    String orderId,
    String sku,
    String auditStatus
) {}
~~~

Trong ví dụ này, request chờ audit task hoàn tất để minh họa một trace có thể quan sát đầy đủ trước khi trả response. Trong hệ thống thật, nếu audit là công việc nền không cần chặn response, hãy thiết kế lifecycle và error handling riêng; không giữ request thread chỉ để chờ tác vụ không đồng bộ.

Nếu `join()` ném `CompletionException`, xử lý exception theo policy ứng dụng và giữ span lỗi trong task. Không nuốt exception chỉ để request thành công trong khi operation nền đã thất bại.

## 9. Kiểm tra log correlation

Với Logback, pattern có thể in trace context từ MDC nếu Java Agent/logging integration đang sử dụng populate các key tương ứng:

~~~xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>
        %d{HH:mm:ss.SSS} %-5level
        trace_id=%X{trace_id}
        span_id=%X{span_id}
        [%thread] %logger{36} - %msg%n
      </pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
~~~

Tên MDC key và behavior phụ thuộc logging instrumentation/version. Xác nhận output thực tế; pattern chỉ hiển thị giá trị có sẵn trong MDC, không tự tạo Context. Nếu ứng dụng dùng OTLP Logs API, LogRecord cần nhận Context hiện hành để có Trace ID/Span ID ở trường tương ứng.

Khi kiểm tra:
- Log trong `orders-api` controller có Trace ID của request.
- Log trong `inventory-api` có cùng Trace ID.
- Log trong audit worker có cùng Trace ID.
- Span ID có thể khác theo span đang active.
- Log startup ngoài request có thể không có Trace ID; đây là bình thường.

## 10. Chạy thử end-to-end

Khởi động theo thứ tự:
1. Collector.
2. `inventory-api` tại port 8081.
3. `orders-api` tại port 8080.
4. Gửi một request test.

Ví dụ:

~~~bash
curl -X POST http://localhost:8080/orders   -H "Content-Type: application/json"   -d '{"orderId":"order-test-001","sku":"SKU-001"}'
~~~

Kỳ vọng response chứa order ID, SKU và trạng thái audit. Kiểm tra log hai service và output debug exporter của Collector.

### 10.1 Trace tree mong đợi

Một trace đơn giản có thể có cấu trúc:

~~~text
orders-api POST /orders                 SERVER
  ├── HTTP GET inventory-api            CLIENT
  │     └── inventory-api GET /inventory/{sku} SERVER
  └── orders.audit                      INTERNAL
~~~

Span audit có thể là child của server span nếu Context được capture trực tiếp từ request. Client/server span relation được tạo bởi HTTP instrumentation và W3C propagation.

Tên span cụ thể phụ thuộc Java Agent version và HTTP instrumentation. Hãy xác nhận Trace ID và parent IDs thay vì yêu cầu tên span phải khớp chính xác chuỗi minh họa.

### 10.2 Đối chiếu ID

Trong Collector debug output:
- Tìm root server span của `orders-api`.
- Ghi Trace ID và Span ID.
- Tìm client span đến `inventory-api`; Trace ID phải giống root.
- Tìm server span của `inventory-api`; Trace ID phải giống root.
- Tìm span `orders.audit`; Trace ID phải giống root.
- Parent Span ID của audit phải là span hiện hành đã capture.

Nếu downstream có Trace ID khác, kiểm tra `traceparent`, propagator và HTTP instrumentation. Nếu async span có Trace ID mới, kiểm tra Context capture và executor wrapping.

## 11. Kiểm thử Context propagation bằng unit test

Có thể test Context API độc lập với Spring Boot bằng `InMemorySpanExporter`. Ví dụ JUnit minh họa:

~~~java
@Test
void asyncTaskKeepsParentTrace() throws Exception {
    InMemorySpanExporter exporter = InMemorySpanExporter.create();

    SdkTracerProvider provider = SdkTracerProvider.builder()
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();

    Tracer tracer = provider.get("context-test");
    ExecutorService pool = Executors.newSingleThreadExecutor();

    Span parent = tracer.spanBuilder("request").startSpan();
    String parentTraceId = parent.getSpanContext().getTraceId();
    String parentSpanId = parent.getSpanContext().getSpanId();
    List<SpanData> spans;
    boolean parentEnded = false;

    try {
        try (Scope scope = parent.makeCurrent()) {
            Context captured = Context.current();
            Executor wrapped = captured.wrap(pool);

            CompletableFuture<Void> task = CompletableFuture.runAsync(() -> {
                Span child = tracer.spanBuilder("async.work")
                    .setParent(captured)
                    .startSpan();
                try (Scope childScope = child.makeCurrent()) {
                    assertEquals(
                        parentTraceId,
                        Span.current().getSpanContext().getTraceId()
                    );
                } finally {
                    child.end();
                }
            }, wrapped);

            task.get(5, TimeUnit.SECONDS);
        }
        parent.end();
        parentEnded = true;
        spans = exporter.getFinishedSpanItems();
    } finally {
        if (!parentEnded) {
            parent.end();
        }
        pool.shutdown();
        provider.close();
    }

    assertEquals(2, spans.size());

    SpanData childData = spans.stream()
        .filter(span -> span.getName().equals("async.work"))
        .findFirst()
        .orElseThrow();

    assertEquals(parentTraceId, childData.getTraceId());
    assertEquals(parentSpanId, childData.getParentSpanId());
}
~~~

Đoạn test minh họa cần import các lớp JUnit, SDK, trace và concurrency tương ứng. Trong test đầy đủ, đọc danh sách span đã export trước khi đóng exporter/provider nếu exporter test của phiên bản SDK đang dùng không giữ kết quả sau shutdown; luôn shutdown provider và executor trong cleanup kể cả khi assertion thất bại.

### 11.1 Test đối chứng không wrap executor

Tạo một test riêng submit task trực tiếp vào executor không có Context wrapper. Khi thread không có Context khác, child span có thể trở thành root span. Test đối chứng chứng minh việc capture/wrap tạo ra khác biệt.

Không dựa vào việc test đối chứng luôn có Trace ID khác trong mọi môi trường nếu agent/framework tự instrument executor. Chạy test trong cấu hình SDK cô lập hoặc tắt auto instrumentation của boundary đang kiểm tra để kết quả deterministic.

## 12. Kiểm tra lỗi và exception

Tạo một nhánh downstream trả lỗi hoặc ném exception:
- Inventory service trả 503.
- Client span được đánh dấu error theo instrumentation/version.
- Server span ở inventory có status phù hợp.
- Controller xử lý exception theo HTTP mapping.
- Async span ghi exception/status nếu audit task thất bại.

Ví dụ trong manual span:
- Gọi `span.recordException(error)`.
- Đặt `span.setStatus(StatusCode.ERROR)`.
- Không bỏ qua exception rồi trả success giả.

Không phải mọi lỗi nghiệp vụ đều cần đánh dấu span ERROR. Ví dụ inventory unavailable do kết quả nghiệp vụ có thể được biểu diễn bằng status/attribute theo convention phù hợp. Xác định policy trước khi viết assertion.

## 13. Thử nghiệm các lỗi propagation thường gặp

| Thay đổi trong lab | Triệu chứng | Nơi kiểm tra |
|---|---|---|
| Bỏ Java Agent khỏi inventory-api | Thiếu server span downstream | Agent startup và server instrumentation |
| Tắt W3C propagator | Downstream không tiếp tục Trace ID | `OTEL_PROPAGATORS`, inbound/outbound context |
| Dùng HTTP client không được instrument | Thiếu client span hoặc header | Client library support |
| Submit task bằng executor trần | Async span thành root hoặc log thiếu IDs | Context capture/wrapper |
| Capture Context sau khi rời request scope | Context không còn parent mong muốn | Thời điểm submit |
| Không đóng Scope | Context có thể rò trong thread | try-with-resources |
| Kết thúc span trước khi task chạy | Parent lifecycle không như dự kiến | Task ownership và completion |
| Bọc executor hai lần | Trace topology khó hiểu hoặc instrumentation trùng | Agent/framework và custom wrapper |
| Sampler loại trace | Không thấy trace dù log có IDs | Sampling policy và exporter |

Thay từng yếu tố một để xác định nguyên nhân. Sau mỗi thay đổi, khôi phục cấu hình chuẩn và chạy lại happy path.

## 14. Baggage: truyền metadata có kiểm soát

Baggage có thể truyền key/value qua service boundary cùng Context, nhưng không thay thế Trace Context. Chỉ dùng cho metadata nhỏ, cần thiết và được phép truyền, ví dụ routing hint không nhạy cảm.

Không đưa access token, password, email, session ID hoặc dữ liệu nghiệp vụ nhạy cảm vào baggage. Baggage có thể đi qua nhiều service và header boundary; cần allowlist, giới hạn kích thước và validate dữ liệu inbound.

Nếu bài lab không cần baggage, không thêm nó chỉ để làm trace context phức tạp hơn. Trace Context với `traceparent` là đủ để chứng minh quan hệ distributed trace.

## 15. Kiểm tra tính nhất quán khi có nhiều request đồng thời

Context propagation phải giữ đúng request ngay cả khi nhiều request chạy song song. Thực hiện:
- Gửi nhiều request với order ID tổng hợp khác nhau.
- Tạo async task cho mỗi request.
- Ghi Trace ID/Span ID trong controller và worker.
- Đối chiếu order ID với Trace ID.
- Xác nhận không có task nào nhận Context của request khác.

Không dùng order ID hoặc user ID làm metric label. Trong lab có thể ghi order ID tổng hợp vào log/attribute có kiểm soát để đối chiếu, nhưng production cần data classification và minimization.

### 15.1 Kiểm tra cleanup

Sau khi task hoàn tất, chạy một task không có parent Context và xác nhận nó không kế thừa trace của task trước. Dùng một thread pool đơn luồng trong test để buộc hai task tái sử dụng cùng worker thread; đây là cách dễ phát hiện Context/MDC không được restore.

## 16. Kiểm thử tích hợp trong CI

Một bộ test phù hợp có thể gồm:

| Loại test | Phạm vi | Assertion |
|---|---|---|
| Unit | Context + executor wrapper | Child giữ Trace ID/Parent ID |
| MVC integration | orders-api controller | Server span được tạo |
| HTTP integration | orders-api gọi inventory-api | Client/server spans cùng Trace ID |
| Async integration | CompletableFuture/executor | Async span có parent đúng |
| Logging integration | Logback/OTel bridge | Log có Trace ID/Span ID khi expected |
| Negative test | Không wrap Context | Mất parent theo test fixture |
| Concurrency test | Nhiều request đồng thời | Không cross-contamination |
| Failure test | Downstream/worker lỗi | Error/status và exception đúng |

Trong CI, có thể dùng in-memory exporter hoặc test Collector riêng. Không phụ thuộc backend production. Pin agent/SDK/Collector versions để tránh kết quả thay đổi khi dependency được cập nhật.

## 17. Troubleshooting theo điểm mất Context

~~~mermaid
flowchart TD
    A["Không thấy trace thống nhất"] --> B{"orders-api có server span?"}
    B -->|Không| C["Kiểm tra Java Agent / Spring MVC"]
    B -->|Có| D{"Có client span?"}
    D -->|Không| E["Kiểm tra HTTP client instrumentation"]
    D -->|Có| F{"inventory-api cùng Trace ID?"}
    F -->|Không| G["Kiểm tra traceparent / propagator"]
    F -->|Có| H{"Async span cùng Trace ID?"}
    H -->|Không| I["Kiểm tra Context capture / executor wrap"]
    H -->|Có| J["Kiểm tra log correlation và parent IDs"]
~~~

### 17.1 Thiếu server span

- Xác nhận agent JAR được nạp.
- Kiểm tra startup logs.
- Kiểm tra Spring MVC instrumentation có được hỗ trợ.
- Kiểm tra endpoint có thực sự đi qua framework đã instrument.
- Kiểm tra sampler có drop span hay không.

### 17.2 Thiếu client/server relationship

- Xác nhận client implementation được agent instrument.
- Kiểm tra outbound request có `traceparent`.
- Kiểm tra gateway/proxy có giữ header.
- Xác nhận downstream dùng W3C Trace Context.
- Kiểm tra không tạo root span thủ công ở downstream.

### 17.3 Thiếu async span correlation

- Capture Context ngay tại thời điểm submit.
- Dùng Context-wrapped executor.
- Đặt parent từ Context đã capture.
- Dùng try-with-resources để đóng Scope.
- Đảm bảo span kết thúc khi task hoàn tất.
- Kiểm tra agent/framework có auto-propagation để tránh cấu hình trùng.

### 17.4 Có span nhưng log thiếu IDs

- Xác nhận logger chạy khi span còn active.
- Kiểm tra MDC/logging integration.
- Kiểm tra appender/JSON encoder.
- Nếu dùng OTLP Logs, kiểm tra LogRecord top-level Trace ID/Span ID.
- Kiểm tra async Context và MDC cleanup.

## 18. Hoàn tất lab và dọn dẹp

Sau khi kiểm chứng:
- Dừng hai Spring Boot service.
- Đóng executor và đợi task hoàn tất.
- Đảm bảo provider/SDK shutdown theo lifecycle ứng dụng.
- Dừng Collector.
- Xóa fixture/test data nếu môi trường yêu cầu.
- Gỡ debug exporter/log dump khỏi cấu hình ngoài lab.
- Khôi phục sampling policy phù hợp cho môi trường triển khai.

Không để `always_on`, debug exporter chi tiết hoặc log raw headers ở production chỉ vì chúng hữu ích trong lab.

## 19. Checklist nghiệm thu

### HTTP propagation
- [ ] orders-api tạo server span.
- [ ] HTTP client tạo client span.
- [ ] `traceparent` được inject và extract.
- [ ] inventory-api server span cùng Trace ID.
- [ ] Parent Span ID đúng.

### Async Context
- [ ] Context được capture trước khi submit task.
- [ ] Executor được wrap hoặc framework propagation đã được xác minh.
- [ ] Async span có cùng Trace ID và parent đúng.
- [ ] Scope đóng bằng try-with-resources.
- [ ] Span kết thúc trong finally.
- [ ] Context được restore sau task.
- [ ] Nhiều request đồng thời không dùng nhầm Context.

### Logs và lỗi
- [ ] Log trong active span có Trace ID/Span ID khi expected.
- [ ] Log ngoài request được phép không có IDs.
- [ ] Async logs giữ đúng Context.
- [ ] Exception được ghi nhận và status theo policy.
- [ ] Không ghi raw secret hoặc baggage nhạy cảm.

### Vận hành
- [ ] Collector nhận traces từ cả hai service.
- [ ] Service Resource identity khác nhau và đúng.
- [ ] Sampling test dùng policy deterministic trong lab.
- [ ] Agent/SDK/Collector version được pin.
- [ ] Có test regression cho HTTP và async boundaries.
- [ ] Debug config được loại khỏi production.

Thực hành này chứng minh distributed tracing cần cả propagation giữa các process lẫn Context propagation bên trong mỗi process. Java Agent xử lý các HTTP boundary được hỗ trợ; W3C Trace Context mang Trace ID/Span ID qua `traceparent`; Context API giúp truyền request context qua executor và tác vụ bất đồng bộ do ứng dụng quản lý. Khi kiểm tra Trace ID, Parent Span ID, log correlation và cleanup trong test end-to-end, nhóm phát triển có thể xác định chính xác nơi trace bị đứt và giữ được mối liên hệ giữa request, downstream service và background work.