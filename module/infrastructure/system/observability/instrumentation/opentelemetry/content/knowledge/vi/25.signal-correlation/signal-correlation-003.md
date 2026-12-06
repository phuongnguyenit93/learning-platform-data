# Tương quan MDC và khác biệt với truyền ngữ cảnh giữa dịch vụ

Trong ứng dụng Java/Spring Boot, MDC giúp gắn metadata vào từng log event để người vận hành tìm các log liên quan đến cùng một request hoặc operation. OpenTelemetry Context và W3C Trace Context giải quyết vấn đề khác: giữ quan hệ trace/span khi request đi qua nhiều service. Hai cơ chế phối hợp với nhau, nhưng không thay thế nhau.

MDC thường là dữ liệu logging gắn với thread hoặc execution context cục bộ. Nó không phải giao thức truyền dữ liệu qua mạng. Khi service A gọi service B, trace context cần được inject vào carrier của request, thường là HTTP headers; service B extract context đó rồi tạo span server liên quan. Tại mỗi service, logging instrumentation có thể lấy span đang active để đưa trace ID và span ID vào MDC của log event.

## 1. MDC giải quyết vấn đề gì?

MDC (Mapped Diagnostic Context) là map key-value mà logging framework gắn vào log event. Với SLF4J, ứng dụng thao tác qua org.slf4j.MDC; Logback và một số logging backend hỗ trợ đọc các giá trị này trong pattern hoặc structured output.

Ví dụ một log event có thể chứa:

~~~text
timestamp=2026-12-05T16:30:12.230+07:00
level=INFO
service.name=orders-service
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
order.id=order-742
message=Order confirmation started
~~~

Các trường như trace_id, span_id và order.id giúp tìm các log event liên quan. Khi log backend hỗ trợ liên kết trace, người vận hành có thể mở trace tương ứng từ một log record.

MDC không tự tạo trace, không tạo parent-child relationship và không tự truyền metadata đến service khác. Nó chỉ giúp logging system đính kèm dữ liệu ngữ cảnh vào log event tại nơi event được tạo.

## 2. OpenTelemetry Context và W3C Trace Context làm gì?

OpenTelemetry Context là cơ chế mang dữ liệu execution context trong ứng dụng, thường chứa current span và baggage. Khi một span được kích hoạt, code chạy trong scope đó có thể lấy span hiện tại qua Span.current().

W3C Trace Context định nghĩa cách truyền trace identity qua ranh giới tiến trình bằng HTTP headers, chủ yếu là:

- traceparent: mang trace ID, parent span ID và trace flags.
- tracestate: mang thông tin vendor-specific theo định dạng chuẩn.

OpenTelemetry propagator đọc context từ carrier đầu vào và ghi context vào carrier đầu ra. Với HTTP, carrier thường là headers của request.

| Cơ chế | Phạm vi | Mục đích |
|---|---|---|
| MDC | Logging trong process/execution hiện tại | Gắn metadata vào log event |
| OpenTelemetry Context | Execution trong process | Theo dõi current span và baggage |
| W3C Trace Context | Qua ranh giới service/process | Truyền trace ID, parent span ID và flags |
| Baggage | Qua ranh giới service nếu propagator được cấu hình | Truyền key-value context bổ sung |
| Resource | Nhận diện service/process phát telemetry | Cung cấp service.name, version, environment |

MDC thường chứa bản sao các ID lấy từ current span. W3C Trace Context mới là cơ chế duy trì trace relationship giữa các service.

## 3. MDC, trace ID và span ID liên hệ thế nào?

Trace ID nhận diện một trace xuyên suốt nhiều service. Span ID nhận diện một operation cụ thể trong trace. Khi request đi từ service A sang service B:

- Trace ID được giữ nguyên xuyên suốt cùng trace.
- Span ID thay đổi theo span hiện tại của từng operation.
- Service B tạo span server với parent context được extract từ request.
- Log trong scope của span ở service B có thể mang trace ID giống service A và span ID của span tại service B.

~~~mermaid
flowchart LR
    A["Service A"] --> B["HTTP request + traceparent"]
    B --> C["Service B"]
    A --> D["Log A: trace_id=T, span_id=S1"]
    C --> E["Log B: trace_id=T, span_id=S2"]
    D --> F["Logs backend"]
    E --> F
    A --> G["Trace backend"]
    C --> G
~~~

Trong ví dụ, cùng trace ID T kết nối log của hai service; span ID S1 và S2 giúp xác định operation tương ứng. MDC chỉ chứa các giá trị để log backend truy vấn. Quan hệ giữa span A và span B đến từ trace context được truyền qua request.

Không dùng một giá trị request ID tùy ý rồi đặt vào trace_id. Request ID có thể hữu ích như business/correlation attribute, nhưng nó không thay thế Trace ID hoặc Span ID của OpenTelemetry.

## 4. Luồng truyền context giữa hai service

Một luồng HTTP điển hình có các bước:

1. Service A nhận request và instrumentation tạo SERVER span.
2. Code chạy trong span đó; current OpenTelemetry Context chứa span hiện tại.
3. Service A gọi service B; HTTP client instrumentation tạo CLIENT span.
4. Propagator inject trace context của CLIENT span vào HTTP headers.
5. Service B nhận request; HTTP server instrumentation extract traceparent và tạo SERVER span có parent phù hợp.
6. Logging instrumentation tại từng service đưa trace ID/span ID của span đang active vào MDC hoặc structured log fields.
7. Log backend và trace backend có thể liên kết dữ liệu qua trace ID/span ID.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    participant L as Logs backend
    participant T as Trace backend
    A->>A: Start SERVER span
    A->>A: Start CLIENT span
    A->>B: HTTP + traceparent
    B->>B: Extract context
    B->>B: Start SERVER span
    A->>L: Log with trace_id and span_id
    B->>L: Log with same trace_id and local span_id
    A->>T: Export spans
    B->>T: Export spans
~~~

Trong ứng dụng đã bật OpenTelemetry Java Agent với instrumentation tương thích, việc tạo span và inject/extract HTTP context thường được tự động thực hiện cho các thư viện được hỗ trợ. Với SDK tự cấu hình hoặc thư viện chưa được agent hỗ trợ, cần cấu hình instrumentation/propagator tương ứng.

## 5. traceparent không phải MDC header

Một HTTP request có thể mang header:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

Cấu trúc traceparent gồm version, trace ID, parent ID và trace flags. Ví dụ trên minh họa một trace đã được đánh dấu sampled.

MDC keys như trace_id và span_id không phải HTTP headers chuẩn. Không cần gửi các key MDC riêng để tạo trace relationship. Propagator inject traceparent và tùy chọn tracestate theo chuẩn; service nhận sẽ tạo span context từ các headers này.

Nếu hệ thống có correlation ID nghiệp vụ riêng, có thể truyền qua header riêng theo hợp đồng API. Cần đặt tên rõ như x-request-id, không đặt tên gây nhầm với traceparent.

## 6. Cấu hình Logback đọc MDC

Với Spring Boot dùng Logback, pattern có thể đọc MDC bằng %X{key}:

~~~yaml
logging:
  pattern:
    console: "%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] [%thread] %logger{36} - %msg%n"
~~~

Hoặc cấu hình trong logback-spring.xml:

~~~xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

Nếu MDC không có key tương ứng, pattern thường in giá trị rỗng. Điều này có thể xảy ra ở log khởi động, scheduled task độc lập hoặc code chạy ngoài span scope.

Pattern chỉ định dạng log. Nó không inject traceparent, không tạo span và không export log qua OTLP.

## 7. Java Agent có thể tự đưa trace fields vào MDC

OpenTelemetry Java Agent có instrumentation cho một số logging framework để đưa thông tin từ current span vào MDC. Tên key, framework được hỗ trợ và cấu hình bật/tắt phụ thuộc phiên bản agent và logging implementation.

Với một cấu hình tương thích, log pattern có thể đọc các key như:

- trace_id
- span_id
- trace_flags

Cần xác minh:

- Phiên bản Java Agent có hỗ trợ logging framework và phiên bản đang dùng không.
- MDC injection instrumentation có được bật theo cấu hình hiện tại không.
- Tên key chính xác mà instrumentation tạo.
- Hành vi khi log phát ra ngoài span scope.
- Hành vi trong thread pool, callback và reactive pipeline.

Không tự thêm MDC bridge thủ công nếu Java Agent đã tự đưa trace fields vào MDC. Hai cơ chế cùng ghi một key có thể gây ghi đè hoặc khó xác định nguồn dữ liệu.

## 8. Khi nào cần tự đưa current span vào MDC?

Nếu logging instrumentation không được hỗ trợ hoặc ứng dụng có cơ chế logging riêng, có thể tự đưa trace ID/span ID từ current span vào MDC trong một phạm vi đồng bộ ngắn.

Ví dụ minh họa:

~~~java
static void runWithTraceMdc(Runnable action) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    SpanContext spanContext = Span.current().getSpanContext();

    try {
        if (spanContext.isValid()) {
            MDC.put("trace_id", spanContext.getTraceId());
            MDC.put("span_id", spanContext.getSpanId());
            MDC.put("trace_flags", spanContext.getTraceFlags().asHex());
        } else {
            MDC.remove("trace_id");
            MDC.remove("span_id");
            MDC.remove("trace_flags");
        }

        action.run();
    } finally {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
~~~

Đoạn code giữ lại MDC map trước khi chạy và khôi phục trong finally, tránh để trace fields của request trước rò sang task tiếp theo trên cùng thread. Nó chỉ phù hợp cho đoạn xử lý đồng bộ trên cùng thread.

Trong ứng dụng production, ưu tiên logging instrumentation đã được hỗ trợ. Nếu tự bridge, cần xác định rõ nơi gọi wrapper, tránh bọc mọi logger call và kiểm thử với thread pool tái sử dụng.

## 9. MDC là thread-local; OpenTelemetry Context có cơ chế propagation riêng

MDC thường được triển khai dựa trên thread-local hoặc cơ chế context của logging backend. Khi code chuyển sang thread khác, giá trị MDC không nhất thiết được mang theo.

OpenTelemetry Context cũng cần được kích hoạt đúng scope khi đổi thread, nhưng API của OpenTelemetry cung cấp cơ chế capture/wrap để truyền context qua task boundary.

Ví dụ với Executor:

~~~java
Context captured = Context.current();

executor.execute(
    captured.wrap(() -> {
        log.info("Background work started");
        performWork();
    })
);
~~~

Wrapper khôi phục OpenTelemetry Context trong lúc task chạy. Nếu logging instrumentation lấy trace fields từ current span, log trong task có thể được liên kết với trace ban đầu.

Việc này không tự động truyền mọi custom MDC key như order.id hoặc tenant.id. Nếu custom fields cần theo task, hãy capture và restore MDC riêng, đồng thời luôn khôi phục trạng thái cũ trong finally.

## 10. Spring @Async và TaskDecorator

Spring @Async có thể chạy method trên thread pool. Nếu context không được propagation, log trong async method có thể thiếu trace ID hoặc mang context sai.

Một cách cấu hình executor là dùng TaskDecorator để capture OpenTelemetry Context tại thời điểm task được submit:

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

Nếu Java Agent hoặc Spring instrumentation đã propagation context cho executor đó, hãy kiểm tra trước khi thêm decorator khác. Nhiều lớp propagation cùng tác động một task có thể tạo cấu hình dư thừa và khó debug.

TaskDecorator trên truyền OpenTelemetry Context. Custom MDC values vẫn cần chính sách capture/restore riêng nếu logging framework hoặc agent không tự xử lý.

## 11. CompletableFuture và callback

CompletableFuture có thể chạy callback trên thread khác. Khi callback ghi log, current span chỉ có sẵn nếu context đã được capture và kích hoạt đúng cách.

Ví dụ:

~~~java
Context captured = Context.current();

return future.thenApplyAsync(
    captured.wrapFunction(result -> {
        log.info("Async result received");
        return transform(result);
    }),
    executor
);
~~~

Đoạn code wrap callback bằng Context được capture tại thời điểm đăng ký. Nếu dùng executor riêng, cần xác nhận executor và callback chain không làm mất context ở bước tiếp theo.

Không gọi Context.current() lần đầu bên trong callback rồi kỳ vọng lấy được context của request ban đầu. Callback có thể chạy trên một thread không liên quan.

## 12. Reactor và Spring WebFlux

Reactor có Context riêng cho reactive subscriber. Một pipeline có thể chuyển scheduler nhiều lần, nên ThreadLocal MDC không phải nguồn context đáng tin cậy duy nhất.

Với WebFlux:

- Dùng Java Agent hoặc instrumentation tương thích với phiên bản Reactor/Spring.
- Xác nhận trace context qua publishOn, subscribeOn, flatMap và nhánh lỗi.
- Dùng cơ chế context propagation tương thích khi cần MDC trong log.
- Không giữ ThreadLocal MDC mở xuyên suốt reactive pipeline.
- Không sao chép MDC thủ công mà không cleanup khi signal kết thúc.
- Kiểm tra log ở nhiều scheduler và subscriber đồng thời.

OpenTelemetry Context và Reactor Context có thể được bridge bằng instrumentation hoặc context-propagation support. Cấu hình cụ thể phụ thuộc phiên bản Reactor, Micrometer Context Propagation và OpenTelemetry instrumentation. Không bật nhiều hook propagation cùng lúc nếu chưa hiểu thứ tự và phạm vi của chúng.

## 13. Baggage khác với MDC và Trace Context

Baggage là tập key-value có thể được propagator truyền giữa service nếu được cấu hình. Nó có thể mang thông tin phục vụ xử lý xuyên dịch vụ, ví dụ một phân loại tenant hoặc business flow đã được cho phép.

Phân biệt:

- Trace Context giữ trace ID, parent span ID và trace flags.
- Baggage giữ các key-value context bổ sung.
- MDC giữ metadata phục vụ log event cục bộ.
- Resource mô tả service/process phát telemetry.

Baggage không tự động trở thành span attribute, metric label hoặc MDC key trừ khi instrumentation hoặc ứng dụng thực hiện mapping. Tránh copy toàn bộ baggage vào MDC hoặc attributes một cách mặc định.

Không đưa password, access token, email, dữ liệu cá nhân hoặc thông tin bí mật vào baggage. Baggage có thể được truyền qua nhiều service và ranh giới tổ chức; giới hạn key/value, kiểm soát trust boundary và chỉ truyền dữ liệu thực sự cần thiết.

## 14. Resource và service identity không phải MDC

Resource mô tả nguồn phát telemetry, ví dụ:

- service.name: tên service ổn định.
- service.version: phiên bản release.
- service.instance.id: định danh instance khi cần phân biệt.
- deployment.environment.name: môi trường triển khai.

Resource được gắn với telemetry ở cấp SDK/provider. MDC thường chứa dữ liệu theo log event. Có thể đưa service.name vào structured log để backend tìm kiếm, nhưng nên lấy từ cấu hình service identity thống nhất thay vì gán thủ công ở từng method.

Không dùng Pod ID làm service.name. Tên service nên ổn định giữa các replica để log và trace có thể tổng hợp đúng.

## 15. Tương quan log và trace khi qua nhiều service

Để log ở nhiều service liên kết với cùng trace:

1. Mỗi service cần tạo span phù hợp với operation.
2. Outbound instrumentation phải inject W3C Trace Context vào request.
3. Inbound instrumentation phải extract context và tạo span server liên quan.
4. Logging instrumentation cần đọc current span và đưa trace ID/span ID vào log event.
5. Log exporter hoặc log collector phải giữ các fields correlation.
6. Backend logs và traces cần dùng cùng trace ID representation.

Nếu service A có log trace ID nhưng service B có trace ID khác, kiểm tra propagation trước khi kiểm tra MDC. MDC chỉ phản ánh span đang active tại mỗi service; nó không thể sửa một trace context đã bị mất ở HTTP boundary.

Nếu trace ID giống nhau nhưng span ID giống nhau ở mọi log, có thể logging instrumentation đang lấy sai scope hoặc code đang sao chép một span ID cố định. Span ID cần phản ánh span hiện tại tại thời điểm ghi log.

## 16. Correlation ID nghiệp vụ và Trace ID

Một hệ thống có thể có nhiều loại identifier:

| Identifier | Mục đích | Phạm vi |
|---|---|---|
| Trace ID | Nhận diện một distributed trace | Nhiều service trong một trace |
| Span ID | Nhận diện một operation | Một span |
| Request ID | Nhận diện request theo hợp đồng ứng dụng/gateway | Phụ thuộc hệ thống |
| Order ID | Nhận diện thực thể nghiệp vụ | Vòng đời order |
| Session ID | Nhận diện session | Vòng đời session |

Request ID có thể được ghi trong MDC và truyền qua custom header nếu cần. Trace ID được quản lý bởi OpenTelemetry propagator. Không thay thế một loại identifier bằng loại khác chỉ vì chúng đều là chuỗi.

Nếu gateway tạo request ID, service phía sau có thể ghi nó cùng trace ID. Điều này hữu ích khi điều tra log ở tầng gateway hoặc hệ thống không hỗ trợ tracing.

## 17. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Log service A có trace ID, service B không có | traceparent không được inject/extract hoặc instrumentation thiếu | Kiểm tra HTTP client/server instrumentation và propagator |
| MDC có trace ID nhưng trace backend không có trace | Giá trị MDC được gán thủ công hoặc span không được export | Kiểm tra current SpanContext và exporter |
| Log async thiếu trace ID | OpenTelemetry Context không được truyền sang worker | Wrap task hoặc cấu hình TaskDecorator |
| Log async mang ID của request trước | MDC không được cleanup trên pooled thread | Capture/restore MDC trong finally |
| Trace ID thay đổi giữa service | Context propagation bị mất hoặc trace mới được tạo ngoài ý muốn | Kiểm tra traceparent tại từng hop |
| Span ID không khớp operation | MDC bridge dùng giá trị cũ hoặc scope sai | Lấy SpanContext tại thời điểm ghi log |
| Baggage không xuất hiện ở service đích | Propagator/configuration không truyền baggage hoặc key bị lọc | Kiểm tra baggage propagator và allowlist |
| Log backend không mở được trace | Field name/format không khớp schema backend | Chuẩn hóa trace_id/span_id mapping |
| Metrics có cardinality tăng bất thường | Đưa trace ID hoặc request ID vào metric labels | Dùng exemplars hoặc correlation phù hợp, không tạo label duy nhất cho từng request |

## 18. Bảo mật và trust boundary

MDC và baggage có thể chứa dữ liệu do request hoặc service khác cung cấp. Cần coi dữ liệu nhận từ bên ngoài là input chưa đáng tin cậy.

- Không ghi token, password, cookie hoặc secret vào MDC.
- Không truyền dữ liệu cá nhân nhạy cảm trong baggage.
- Chỉ nhận custom correlation header theo allowlist.
- Giới hạn độ dài và ký tự của request ID.
- Không dùng giá trị header tùy ý làm metric label.
- Tránh log toàn bộ request headers.
- Cân nhắc trust boundary khi nhận traceparent từ client bên ngoài.
- Cấu hình sampling và propagation theo chính sách của hệ thống.

Trace ID và Span ID là định danh quan sát, không phải thông tin xác thực. Không dùng chúng để cấp quyền hoặc xác định danh tính người dùng.

## 19. Kiểm thử MDC và distributed context propagation

Nên kiểm thử hai cơ chế riêng rồi kiểm thử luồng end-to-end.

### Kiểm thử MDC cục bộ

1. Tạo span và kích hoạt scope.
2. Ghi log trong scope.
3. Kiểm tra log có trace ID/span ID tương ứng.
4. Kết thúc scope và ghi log ngoài span.
5. Xác nhận log ngoài span không giữ ID cũ.
6. Chạy hai task đồng thời trên thread pool và kiểm tra MDC không bị trộn.

### Kiểm thử propagation giữa service

1. Gửi request vào service A.
2. Xác nhận service A tạo SERVER span.
3. Gọi service B qua HTTP client đã instrument.
4. Kiểm tra outbound request có traceparent.
5. Xác nhận service B tạo SERVER span thuộc cùng trace.
6. Kiểm tra log A và log B có cùng trace ID nhưng span ID phù hợp từng operation.
7. Thử request không có traceparent và xác nhận service B tạo trace mới theo policy.
8. Thử header không hợp lệ và xác nhận ứng dụng xử lý an toàn.
9. Kiểm tra baggage chỉ chứa các key được phép.
10. Kiểm tra backend có thể mở trace từ log record.

Dùng in-memory exporter hoặc test backend để so sánh SpanContext thực tế. Đừng chỉ kiểm tra rằng log có một chuỗi 32 ký tự; cần đối chiếu trace ID với trace đã export.

## 20. Checklist triển khai

- [ ] Phân biệt MDC, OpenTelemetry Context, W3C Trace Context, baggage và Resource.
- [ ] MDC chỉ được dùng để gắn metadata vào log event cục bộ.
- [ ] trace_id và span_id được lấy từ current SpanContext.
- [ ] Logback/Log4j2 pattern hoặc JSON layout có field correlation đúng.
- [ ] Java Agent logging instrumentation được xác minh theo version.
- [ ] Không bật đồng thời nhiều MDC bridge gây ghi đè.
- [ ] HTTP client inject và HTTP server extract W3C Trace Context.
- [ ] Không truyền MDC map qua HTTP để thay cho traceparent.
- [ ] Executor, @Async, CompletableFuture và Reactor propagation được kiểm thử.
- [ ] Custom MDC values được capture/restore và cleanup.
- [ ] Baggage được allowlist, giới hạn và không chứa dữ liệu nhạy cảm.
- [ ] Resource service identity nhất quán giữa các service.
- [ ] Request ID và Trace ID được giữ thành hai identifier riêng.
- [ ] Metrics không dùng trace ID/request ID làm label có cardinality cao.
- [ ] Có kiểm thử end-to-end từ log đến trace backend.

## 21. Kết luận

MDC và distributed context propagation phục vụ hai tầng khác nhau. MDC gắn trace ID, span ID và business metadata vào log event để tìm kiếm trong một service. OpenTelemetry Context giữ span đang active trong execution; W3C Trace Context propagator inject/extract trace relationship qua HTTP headers để các service tiếp tục cùng một trace.

Khi tích hợp Spring Boot, hãy để Java Agent hoặc instrumentation tương thích quản lý span và HTTP propagation; logging instrumentation có thể đưa ID từ current span vào MDC. Với async executor và Reactor, phải truyền OpenTelemetry Context đúng execution boundary và khôi phục custom MDC để tránh rò dữ liệu giữa các request. Không dùng MDC như giao thức mạng, không dùng request ID thay Trace ID và không đưa dữ liệu nhạy cảm vào baggage. Làm rõ ranh giới này giúp log ở từng service liên kết chính xác với distributed trace mà vẫn giữ được metadata nghiệp vụ cần cho chẩn đoán.
