# Tích hợp framework ghi log và tương quan ngữ cảnh

Ứng dụng Spring Boot thường ghi log qua SLF4J và một logging implementation như Logback hoặc Log4j2. Những framework này quản lý logger, level, filter, layout, appender, MDC và việc ghi console hoặc file. Khi tích hợp OpenTelemetry, ứng dụng có thể tiếp tục dùng cơ chế ghi log quen thuộc, đồng thời bổ sung trace ID, span ID và thông tin service để người vận hành liên kết log với trace của cùng một request.

Cần phân biệt hai việc: **tương quan log với trace** và **export log record qua OpenTelemetry**. Tương quan thường được thể hiện bằng cách đưa trace context vào MDC hoặc structured log fields. Export log là đưa event vào OpenTelemetry Logs pipeline, thường qua bridge/appender và OTLP. Hai việc có thể cùng được triển khai nhưng không phải một cơ chế; thêm trace ID vào pattern console không tự động gửi log đến Collector.

## 1. Các lớp logging trong Spring Boot

Spring Boot thường dùng SLF4J làm facade và Logback làm implementation mặc định. Code ứng dụng gọi logger qua SLF4J; implementation nhận event rồi chuyển event đến các appender.

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Logging facade | API mà code gọi để ghi log | SLF4J |
| Logging implementation | Quản lý logger, level, filter và event | Logback, Log4j2 |
| Appender | Gửi event đến một đích | Console, file, OpenTelemetry appender |
| MDC / ThreadContext | Giữ metadata theo ngữ cảnh thực thi | SLF4J MDC, Log4j2 ThreadContext |
| OpenTelemetry | Cung cấp trace context và pipeline Logs | Context, Logs API/SDK, OTLP |

Ví dụ một service vẫn dùng SLF4J:

~~~java
@Service
public class OrderService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    public void confirm(String orderId) {
        log.info("Order confirmation started: orderId={}", orderId);
        // Thực hiện nghiệp vụ
    }
}
~~~

Lệnh ghi log đi qua facade và implementation đã cấu hình. Việc tích hợp OpenTelemetry thường diễn ra ở appender, instrumentation của Java Agent hoặc bridge tương ứng. Code nghiệp vụ không cần biết log sẽ được ghi ra console, file hay chuyển đến Collector.

## 2. OpenTelemetry Context và MDC khác nhau như thế nào?

OpenTelemetry Context là cơ chế mang dữ liệu ngữ cảnh trong quá trình thực thi, thường bao gồm current span và baggage. `Context.current()` đọc context đang active trên luồng thực thi hiện tại. Khi một span được kích hoạt bằng `makeCurrent()`, các thao tác bên trong scope có thể lấy đúng SpanContext.

MDC (Mapped Diagnostic Context) là cơ chế của logging framework để gắn các cặp key-value vào log event. SLF4J cung cấp `MDC`; Log4j2 có `ThreadContext`. Các giá trị này thường được lưu theo thread và được logging framework đưa vào layout hoặc structured event.

| Khía cạnh | OpenTelemetry Context | MDC / ThreadContext |
|---|---|---|
| Mục đích | Truyền span, baggage và dữ liệu context | Gắn metadata vào log event |
| API truy cập | `Context.current()` | `MDC.get()` hoặc `ThreadContext.get()` |
| Dữ liệu điển hình | SpanContext, baggage | trace_id, span_id, order.id, tenant |
| Phạm vi | Context scope của OpenTelemetry | Thường gắn với thread hoặc logging event |
| Khi đổi thread | Cần context propagation phù hợp | Cần sao chép/khôi phục nếu framework không tự làm |
| Đích sử dụng | Tracing, propagation và instrumentation | Pattern, structured logs và log filtering |

Hai cơ chế có thể phối hợp. Ví dụ, OpenTelemetry Context giữ current span; logging instrumentation đọc SpanContext và đưa trace ID/span ID vào MDC khi phát log event. MDC sau đó giúp Logback in các giá trị này vào dòng log.

Không nên xem MDC là nguồn chân lý của trace context. Nếu code tự ghi một trace ID vào MDC, giá trị đó không tự tạo parent-child relationship và không thay thế W3C Trace Context propagation.

## 3. Trace ID và Span ID trong log

Một request thường đi qua nhiều span. Trace ID nhận diện toàn bộ trace; Span ID nhận diện một span cụ thể. Khi log được ghi trong scope của span, log có thể mang cả hai ID để liên kết với trace backend.

Các trường thường được dùng:

- `trace_id`: ID của trace hiện tại.
- `span_id`: ID của span đang active tại thời điểm ghi log.
- `trace_flags`: cờ trạng thái trace, thường giúp nhận biết sampled flag.
- `service.name`: tên service phát log.
- `service.version`: phiên bản ứng dụng nếu được cấu hình.
- `deployment.environment.name`: môi trường triển khai nếu hệ thống sử dụng thuộc tính này.

Một dòng log minh họa:

~~~text
2026-12-05T10:15:30.412+07:00 INFO
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
OrderService - Order confirmation started
~~~

Khi backend hỗ trợ liên kết, người vận hành có thể mở trace từ log hoặc tìm các log cùng trace ID. Span ID giúp xác định log được phát trong bước nào của trace.

Trace ID và Span ID phải đến từ OpenTelemetry SpanContext hợp lệ. Không lấy request ID, session ID hoặc UUID nghiệp vụ rồi gán vào trường trace ID; những giá trị đó có mục đích khác.

## 4. Java Agent và việc đưa trace context vào MDC

OpenTelemetry Java Agent có instrumentation cho một số logging framework để đưa trace context hiện tại vào MDC hoặc context map tương ứng. Với cấu hình và phiên bản được hỗ trợ, các key thường gặp là `trace_id`, `span_id` và `trace_flags`.

Điều này cho phép logging pattern sử dụng các key mà không cần sửa từng câu lệnh `log.info(...)`. Khi span được active, log event phát ra trong scope đó có thể nhận các giá trị trace tương ứng.

Cần xác minh các điểm sau trong phiên bản agent đang triển khai:

- Logging framework và phiên bản có được instrumentation hỗ trợ không.
- Instrumentation tương ứng có được bật không.
- Tên MDC key được sử dụng là gì.
- Baggage có được đưa vào MDC hay không và có cần bật cấu hình riêng không.
- Log được ghi trên thread khác có nhận đúng context không.

Không nên giả định mọi phiên bản agent hoặc mọi logging framework đều dùng cùng tên key hay cùng hành vi. Hãy kiểm tra startup log và một log event thực tế trước khi thay đổi layout production.

## 5. Thêm trace context vào Logback pattern

Nếu Spring Boot dùng Logback, có thể thêm MDC fields vào console pattern. Ví dụ cấu hình trong `application.yml`:

~~~yaml
logging:
  pattern:
    console: "%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags}] [%thread] %logger{36} - %msg%n"
~~~

Hoặc cấu hình trực tiếp trong `logback-spring.xml`:

~~~xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

`%X{key}` đọc giá trị từ MDC. Nếu không có span active hoặc instrumentation không thêm key, trường tương ứng có thể để trống. Điều đó bình thường với log khởi động, scheduled task độc lập hoặc log ngoài request.

Pattern chỉ định dạng log ở appender đó. Nó không tự cấu hình OTLP exporter và không tự tạo OpenTelemetry LogRecord.

## 6. Log4j2 và ThreadContext

Nếu ứng dụng dùng Log4j2, có thể thêm các giá trị trong ThreadContext vào PatternLayout. Ví dụ:

~~~xml
<Configuration>
    <Appenders>
        <Console name="Console" target="SYSTEM_OUT">
            <PatternLayout
                pattern="%d{ISO8601} %-5p [trace_id=%X{trace_id} span_id=%X{span_id}] [%t] %c - %m%n"/>
        </Console>
    </Appenders>

    <Loggers>
        <Root level="info">
            <AppenderRef ref="Console"/>
        </Root>
    </Loggers>
</Configuration>
~~~

Log4j2 dùng ThreadContext map để cung cấp key-value cho pattern. Nếu OpenTelemetry instrumentation hỗ trợ phiên bản Log4j2 đang dùng, trace context có thể được đưa vào map khi log event được tạo.

Không cấu hình Logback và Log4j2 cùng làm implementation cho cùng một ứng dụng nếu không có chủ đích. Spring Boot thường chọn một logging system; cần kiểm tra dependency và cấu hình thực tế trước khi thêm appender.

## 7. Structured logging cho trace correlation

Pattern text phù hợp với console và môi trường phát triển. Trong production, structured logging như JSON thường thuận tiện hơn cho việc tìm kiếm và lọc.

Một log record JSON có thể có dạng:

~~~json
{
  "timestamp": "2026-12-05T10:15:30.412+07:00",
  "severity": "INFO",
  "message": "Order confirmation started",
  "service.name": "orders-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "order.id": "order-742"
}
~~~

Đây là cấu trúc minh họa; tên trường và kiểu dữ liệu cần nhất quán với JSON encoder và backend. Không cần đưa toàn bộ request object vào log. Chỉ giữ những thuộc tính có giá trị chẩn đoán và đã được phép export.

Với JSON logging, hãy kiểm tra output thực tế để bảo đảm trace fields là field riêng, không bị lồng thành một chuỗi khó truy vấn. Nếu Collector parse stdout/file, cấu hình parser phải ánh xạ đúng timestamp, severity, body và attributes.

## 8. Trace correlation không đồng nghĩa với log export qua OTLP

Có hai cách triển khai log phổ biến:

1. **Structured stdout/file:** framework ghi log JSON ra stdout hoặc file; Collector nhận qua receiver phù hợp, parse và chuyển đến backend.
2. **OpenTelemetry Logs pipeline:** appender hoặc bridge chuyển framework event thành OpenTelemetry LogRecord; Logs SDK export record qua OTLP đến Collector.

~~~mermaid
flowchart TD
    A["SLF4J logger"] --> B["Logback / Log4j2"]
    B --> C["Logging event"]
    C --> D["MDC / ThreadContext"]
    D --> E["Console hoặc JSON file"]
    E --> F["Collector log receiver"]
    C --> G["OpenTelemetry appender / bridge"]
    G --> H["Logs API / SDK"]
    H --> I["OTLP exporter"]
    I --> J["Collector OTLP receiver"]
    F --> K["Logs backend"]
    J --> K
~~~

Hai nhánh có thể cùng hoạt động, nhưng nếu cả hai gửi cùng một event đến backend thì log sẽ bị nhân đôi. Hãy xác định đường export chính cho từng môi trường và kiểm tra receiver/appender đang bật.

Trace ID trong dòng console không tự có nghĩa log đã được export qua OTLP. Ngược lại, LogRecord gửi qua OTLP có thể mang trace context ngay cả khi pattern console không in các trường đó.

## 9. Cấu hình Resource và service identity

Trace correlation chỉ hữu ích khi log cũng xác định được service phát ra nó. OpenTelemetry Resource cung cấp metadata nhận diện process/service, thường gồm:

- `service.name`: tên service ổn định.
- `service.version`: phiên bản build hoặc release.
- `service.instance.id`: định danh instance nếu kiến trúc cần phân biệt từng instance.
- `deployment.environment.name`: môi trường như dev, staging hoặc production.

Khi dùng Java Agent, có thể cấu hình service name và endpoint bằng biến môi trường:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Nếu log đi qua OpenTelemetry Logs SDK, Resource được gắn vào pipeline theo cấu hình provider. Nếu log được thu từ stdout/file, Collector cần bổ sung hoặc ánh xạ metadata service phù hợp. Không coi `service.name` trong JSON body và Resource attribute là tự động giống nhau; cần thống nhất schema của backend.

Tránh dùng pod ID hoặc request ID làm `service.name`. Service name nên ổn định qua các instance để dashboard và truy vấn có thể tổng hợp đúng.

## 10. Giữ trace context khi dùng @Async và Executor

Spring `@Async` và các executor có thể chạy công việc trên thread khác. OpenTelemetry Context và MDC đều cần được xem xét tại ranh giới này.

Nếu dùng OpenTelemetry Java Agent hoặc instrumentation framework tương thích, context có thể đã được propagation tự động. Nếu tự quản lý executor, có thể dùng `TaskDecorator` để capture Context khi task được submit và kích hoạt nó lúc chạy.

~~~java
@Bean
TaskDecorator openTelemetryTaskDecorator() {
    return task -> Context.current().wrap(task);
}

@Bean(name = "applicationTaskExecutor")
ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator) {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(200);
    executor.setTaskDecorator(openTelemetryTaskDecorator);
    executor.setThreadNamePrefix("app-async-");
    return executor;
}
~~~

TaskDecorator trên truyền OpenTelemetry Context. Khi task chạy, current span được khôi phục trong scope của wrapper; logging instrumentation có thể đọc context đó và đưa trace fields vào MDC tại thời điểm ghi log.

Không tự thêm TaskDecorator nếu agent/starter đã thực hiện propagation cho executor đó mà chưa kiểm tra. Nhiều lớp propagation chồng nhau làm khó xác định thời điểm capture và có thể gây cấu hình dư thừa.

## 11. Propagate custom MDC keys và tránh thread leakage

Các key nghiệp vụ như `order.id` hoặc `tenant.tier` có thể cần được truyền cùng task. MDC thường gắn với thread nên không thể giả định custom keys luôn xuất hiện trên worker thread.

Nếu executor không hỗ trợ MDC propagation, có thể capture và restore map tại ranh giới submit:

~~~java
@Bean
TaskDecorator mdcTaskDecorator() {
    return task -> {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    };
}
~~~

Đây là ví dụ cho custom MDC values. Nếu cần truyền OpenTelemetry span, hãy dùng Context propagation riêng; không dựa vào việc sao chép chuỗi `trace_id` và `span_id` trong MDC để thay thế Context.

Khi kết hợp hai decorator, capture cả OpenTelemetry Context và custom MDC ở thời điểm submit, kích hoạt cả hai trong worker và luôn khôi phục trạng thái cũ trong `finally`. Không để MDC của request trước tồn tại trên thread được tái sử dụng.

Không sao chép các key nhạy cảm hoặc không cần thiết. Dùng allowlist các key nghiệp vụ, và để instrumentation tạo trace fields từ OpenTelemetry Context khi có thể.

## 12. CompletableFuture và callback

`CompletableFuture` có thể chạy continuation trên thread khác, nhất là khi dùng các phương thức async hoặc common pool. Nếu callback ghi log mà không có context propagation, log có thể thiếu trace ID/span ID hoặc gắn sai context.

Có thể capture context khi đăng ký callback và wrap callback bằng API phù hợp:

~~~java
Context captured = Context.current();

return future.whenComplete(
    captured.wrapBiConsumer((result, error) -> {
        if (error != null) {
            log.error("Order processing failed", error);
        } else {
            log.info("Order processing completed");
        }
    })
);
~~~

Tên wrapper và overload cần khớp phiên bản OpenTelemetry API đang dùng. Nếu callback chạy trên executor riêng, hãy kiểm tra executor đó cũng truyền context tại thời điểm submit.

Không gọi `Context.current()` lần đầu bên trong callback để tìm context của request ban đầu; lúc đó callback có thể đã chạy trên thread khác.

## 13. Reactor và Spring WebFlux

Spring WebFlux dùng mô hình reactive. Một pipeline có thể chuyển scheduler hoặc thread nhiều lần; Reactor Context và OpenTelemetry Context không phải cùng một cơ chế.

Với WebFlux:

- Ưu tiên Java Agent hoặc instrumentation tương thích với phiên bản Spring/Reactor.
- Xác minh trace context qua `publishOn`, `subscribeOn`, callback và nhánh lỗi.
- Không dựa vào ThreadLocal MDC như nguồn context duy nhất cho reactive pipeline.
- Nếu cần MDC cho log pattern, dùng cơ chế context propagation tương thích với Reactor và logging framework đang dùng.
- Kiểm tra trace ID/span ID trong log phát ra ở nhiều scheduler khác nhau.

Nếu tự bridge Reactor Context sang MDC, cần khôi phục MDC sau mỗi lần callback và không để dữ liệu của subscriber này rò sang subscriber khác. Không bật nhiều hook context propagation cùng lúc khi chưa hiểu thứ tự và quyền sở hữu của từng hook.

## 14. Scheduled task và background job

Scheduled task thường không có parent span của HTTP request. Log của tác vụ vẫn cần service identity và có thể có span riêng để correlation.

Ví dụ:

~~~java
@Scheduled(fixedDelayString = "PT1M")
public void refreshInventory() {
    log.info("Inventory refresh started");
    inventoryService.refresh();
    log.info("Inventory refresh completed");
}
~~~

Nếu instrumentation không tự tạo span cho scheduled execution, có thể tạo một INTERNAL span bao quanh công việc. Log bên trong span sẽ có trace context nếu OpenTelemetry Context được kích hoạt đúng cách.

Với background task được khởi phát từ request nhưng chạy độc lập sau khi response đã trả về, cần thiết kế span lifecycle riêng. Có thể tạo root span cho job và thêm link đến SpanContext nguồn. Không giữ một request span mở lâu chỉ để log background job.

## 15. Severity, logger level và filter

Logging framework thường lọc event trước khi appender nhận chúng. Nếu logger level là INFO, các lệnh DEBUG có thể không tạo event và bridge không thể export những log đã bị loại ở tầng framework.

Cần phân biệt:

- Logger level quyết định event nào được phát.
- Appender filter quyết định event nào được gửi đến đích cụ thể.
- OpenTelemetry SeverityNumber chuẩn hóa mức độ nghiêm trọng của LogRecord.
- Collector/backend có thể tiếp tục lọc hoặc định tuyến log.

Một cấu hình production nên giữ đủ thông tin để điều tra nhưng tránh export quá nhiều log debug. Không nâng toàn bộ root logger lên DEBUG chỉ để kiểm tra trace correlation; hãy bật mức chi tiết ở package hoặc appender cụ thể trong khoảng thời gian cần thiết.

## 16. Bảo vệ dữ liệu và kiểm soát kích thước log

MDC và structured log fields có thể chứa dữ liệu do request hoặc người dùng cung cấp. Khi thêm correlation, không nên vô tình đưa toàn bộ request context vào log.

Trước khi export:

- Không ghi password, token, session cookie hoặc private key.
- Không đưa thông tin thanh toán hoặc dữ liệu cá nhân nhạy cảm vào MDC.
- Chỉ giữ các business key đã được allowlist.
- Tránh ghi toàn bộ request/response body.
- Giới hạn kích thước message và stack trace theo nhu cầu.
- Chuẩn hóa route để tránh ID động trong các trường dùng để lọc.
- Kiểm tra cả console/file output lẫn OTLP LogRecord.

Trace ID và Span ID thường không phải bí mật xác thực, nhưng vẫn là định danh có thể liên kết các hoạt động. Chỉ chia sẻ log với người và hệ thống được phép truy cập telemetry.

## 17. Tránh log trùng khi tích hợp nhiều đường

Một log event có thể đi qua console appender, OpenTelemetry appender và file receiver của Collector. Nếu nhiều đường cùng export event đó, backend sẽ nhận bản ghi trùng.

Ví dụ, ứng dụng ghi JSON ra stdout và Collector nhận stdout; đồng thời appender khác gửi cùng event qua OTLP. Hai pipeline có thể đưa cùng một log vào backend.

Hãy lập sơ đồ đường đi log và xác định rõ:

- Framework appender nào đang bật.
- Collector đang nhận log qua stdout/file hay OTLP.
- Java Agent hoặc starter có bridge logging tự động không.
- Có appender additivity khiến event được gửi nhiều lần không.
- Có filter hoặc processor nào nhận diện nguồn log không.

Giữ console output có thể vẫn cần cho container runtime và local troubleshooting. Điều cần kiểm soát là ingest trùng vào cùng backend, không phải xóa mọi đích log cục bộ.

## 18. Kiểm thử log correlation

Nên kiểm thử correlation trên request thực tế thay vì chỉ xác nhận pattern có chứa `%X{trace_id}`.

Một quy trình kiểm thử:

1. Gửi request HTTP vào endpoint Spring Boot.
2. Xác nhận SERVER span được tạo và có TraceId hợp lệ.
3. Ghi một log trong service khi span đang active.
4. Kiểm tra output console/JSON có `trace_id` và `span_id` đúng.
5. Gọi downstream service và kiểm tra trace ID được giữ xuyên service.
6. Chạy tác vụ `@Async` và xác nhận log trong worker có đúng trace context nếu task thuộc request.
7. Chạy scheduled job độc lập và xác nhận log không mang trace ID cũ.
8. Gửi request đồng thời để phát hiện MDC leakage giữa các thread.
9. Nếu export OTLP, xác nhận backend nhận một bản ghi và LogRecord có trace context.
10. Kiểm tra log không có secret hoặc thuộc tính không được phép.

Trong test tự động, có thể dùng in-memory exporter cho traces/logs hoặc kiểm tra appender output. Dùng assertion thay vì chỉ tìm chuỗi bất kỳ; cần so sánh trace ID và span ID với SpanContext mong đợi.

## 19. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Log không có trace ID | Không có span active hoặc logging instrumentation chưa bật | Kiểm tra current span, agent và MDC keys |
| Trace ID có nhưng span ID rỗng | Log phát ngoài span scope hoặc mapping chưa đầy đủ | Kiểm tra thời điểm log và scope |
| Log async mang trace ID của request khác | MDC không được restore trên worker thread | Dùng context propagation và cleanup trong finally |
| Log WebFlux mất correlation | ThreadLocal không đi theo Reactor scheduler | Dùng instrumentation/context bridge tương thích |
| Console có trace ID nhưng backend không có log | Chỉ thêm MDC vào pattern, chưa cấu hình log export | Cấu hình OTLP bridge hoặc Collector receiver |
| Backend nhận log hai lần | OTLP appender và stdout/file receiver cùng ingest | Chọn đường export chính và kiểm tra appender |
| MDC custom key bị mất | Executor không truyền MDC | Capture/restore các key cần thiết |
| Service name không nhất quán | Resource và JSON fields cấu hình khác nhau | Chuẩn hóa service identity ở agent/SDK và Collector |
| Log thiếu khi shutdown | Async appender hoặc batch processor chưa flush | Đóng appender/provider theo đúng lifecycle |

## 20. Checklist tích hợp logging và context correlation

- [ ] Đã xác định SLF4J facade và logging implementation thực tế.
- [ ] Đã chọn một cơ chế OpenTelemetry instrumentation/bridge tương thích.
- [ ] Pattern hoặc JSON layout có các trường trace correlation cần thiết.
- [ ] `trace_id`, `span_id` và `trace_flags` được lấy từ OpenTelemetry Context.
- [ ] MDC/ThreadContext không được dùng thay cho trace propagation.
- [ ] Resource có `service.name`, version và environment nhất quán.
- [ ] Executor và `@Async` truyền Context đúng ranh giới task.
- [ ] Custom MDC keys được allowlist và cleanup.
- [ ] Reactor/WebFlux dùng cơ chế propagation tương thích.
- [ ] Scheduled/background task có lifecycle span phù hợp.
- [ ] Đã phân biệt log correlation với log export qua OTLP.
- [ ] Collector không ingest cùng event qua nhiều đường ngoài chủ đích.
- [ ] Log không chứa secret hoặc dữ liệu cá nhân nhạy cảm.
- [ ] Có kiểm thử đồng thời để phát hiện context/MDC leakage.

## 21. Kết luận

Tích hợp logging trong Spring Boot cần phối hợp logging framework hiện có với OpenTelemetry Context. SLF4J, Logback hoặc Log4j2 tiếp tục quản lý logger, level, layout và appender; OpenTelemetry cung cấp trace context và khả năng đưa trace ID/span ID vào log event thông qua MDC hoặc structured fields.

Hãy phân biệt việc in trace context với việc export LogRecord qua OTLP. Khi chạy `@Async`, CompletableFuture hoặc Reactor, phải kiểm tra propagation ở đúng ranh giới thực thi và khôi phục MDC để tránh log mang context cũ. Chuẩn hóa Resource, kiểm soát dữ liệu nhạy cảm, tránh duplicate ingestion và kiểm thử request đồng thời sẽ giúp log liên kết chính xác với trace trong toàn bộ ứng dụng Java/Spring Boot.
