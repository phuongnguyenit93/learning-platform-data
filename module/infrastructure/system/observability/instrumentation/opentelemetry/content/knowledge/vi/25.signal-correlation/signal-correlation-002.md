# Liên kết log record với span đang hoạt động

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cách LogRecord liên kết với trace và span qua Trace ID, Span ID và Trace Flags.
- Phân biệt context của LogRecord với các trường MDC được in ra log text hoặc JSON.
- Xác định active span bằng OpenTelemetry Context và hiểu khi nào context không hợp lệ.
- Cấu hình Java Agent hoặc Spring Boot để đưa trace context vào Logback/Log4j logging event.
- Phân biệt MDC correlation appender với appender chuyển log event sang OpenTelemetry Logs SDK.
- Giữ context khi xử lý bất đồng bộ, CompletableFuture, thread pool và Reactor.
- Cấu hình log pattern hoặc JSON để tìm log từ trace và ngược lại.
- Kiểm thử liên kết log-span xuyên HTTP request và OTLP Logs pipeline, đồng thời bảo vệ dữ liệu nhạy cảm.

## Bối cảnh

Bài thuộc chương **Liên kết các tín hiệu** trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Trace cho biết một request đã đi qua những bước nào và mất bao lâu. Log ghi lại chi tiết nghiệp vụ hoặc lỗi tại từng bước. Khi log liên kết với span đang hoạt động, người vận hành có thể mở trace từ một dòng log lỗi, hoặc lọc log theo Trace ID khi điều tra một trace chậm.

OpenTelemetry biểu diễn mối liên hệ này trong LogRecord bằng Trace ID, Span ID và Trace Flags. Trong Java dùng SLF4J/Logback/Log4j, các trường tương ứng cũng có thể được đưa vào MDC của logging event để hiển thị trong console hoặc JSON. Hai cơ chế có liên quan nhưng không đồng nhất: có Trace ID trong log text chưa chứng minh LogRecord có trace context, và MDC correlation không tự export log qua OTLP.

## 1. LogRecord liên kết với span như thế nào?

Một LogRecord có thể mang:

- **Trace ID:** định danh trace chứa operation phát log.
- **Span ID:** định danh span đang hoạt động tại thời điểm log được tạo.
- **Trace Flags:** cờ của trace context, bao gồm sampled flag theo W3C Trace Context.
- **Timestamp và Observed Timestamp:** thời điểm sự kiện xảy ra và thời điểm hệ thống quan sát log.
- **Severity:** mức độ nghiêm trọng.
- **Body:** nội dung log.
- **Attributes:** trường có cấu trúc như mã đơn hàng, kết quả thao tác hoặc error type.
- **Resource và Instrumentation Scope:** service/process phát log và thành phần tạo record.

Ví dụ:

```text
Timestamp: 2026-12-05T09:30:15.125Z
SeverityText: ERROR
Body: Payment authorization failed
TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
SpanId: 00f067aa0ba902b7
TraceFlags: 01
Attributes:
  app.payment.provider: acquirer-a
  app.payment.result: declined
```

Trace ID tìm toàn bộ trace; Span ID xác định operation cụ thể nơi log được phát. Trace Flags giữ trạng thái cờ của trace context; `01` biểu thị sampled bit được bật trong ví dụ.

### 1.1. Vì sao cần cả Trace ID và Span ID?

Một trace có thể gồm nhiều span:

```mermaid
flowchart TD
    A[HTTP server span] --> B[Order service span]
    B --> C[Payment client span]
    C --> D[Payment service span]
    B --> E[Database client span]
```

Nhiều log có thể cùng Trace ID nhưng thuộc các span khác nhau. Trace ID gom log của cùng request; Span ID xác định chính xác operation phát log.

### 1.2. Context của LogRecord khác attribute thông thường

Trace ID và Span ID là các trường riêng trong OpenTelemetry LogRecord data model. Nếu chỉ thêm attribute tên `trace_id` hoặc nối Trace ID vào Body, backend có thể hiển thị chuỗi đó như text mà không hiểu đó là liên kết trace chính thức.

Khi bridge logging framework sang OpenTelemetry, kiểm tra appender ánh xạ active Context vào LogRecord trace fields. Khi đọc JSON/stdout ở Collector, cần parse và map trường log sang Trace ID/Span ID theo pipeline hỗ trợ, không chỉ giữ chúng như attribute tùy ý.

## 2. Active span và OpenTelemetry Context

OpenTelemetry lưu thông tin span hiện hành trong Context. Khi instrumentation kích hoạt một span, span đó trở thành current trong phạm vi xử lý tương ứng. Logging integration có thể đọc Context hiện hành khi log event được tạo.

Trong Java, có thể kiểm tra active span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span currentSpan = Span.current();
SpanContext spanContext = currentSpan.getSpanContext();

if (spanContext.isValid()) {
    String traceId = spanContext.getTraceId();
    String spanId = spanContext.getSpanId();
    String traceFlags = spanContext.getTraceFlags().asHex();
}
```

`Span.current()` trả về span gắn với Context hiện tại của execution flow. Nếu không có span hợp lệ, không có Trace ID/Span ID để liên kết. Không tự tạo Trace ID ngẫu nhiên trong mã logging để lấp trường trống; định danh đó không tồn tại trong trace backend.

### 2.1. Kích hoạt span bằng Scope

Khi tự tạo span, kích hoạt nó làm current trong đúng phạm vi và đóng Scope bằng try-with-resources:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    logger.info("Starting payment authorization");
    paymentClient.authorize();
    logger.info("Payment authorization completed");
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    logger.error("Payment authorization failed", exception);
    throw exception;
} finally {
    span.end();
}
```

Các log bên trong Scope có thể liên kết với span `payment.authorize` nếu logging integration đọc OpenTelemetry Context. Log phát sau khi Scope đóng sẽ không còn current span đó. Trong ứng dụng đã dùng Java Agent hoặc Spring Boot tracing auto-configuration, server/client instrumentation thường đã tạo và kích hoạt span; chỉ tạo span thủ công ở ranh giới nghiệp vụ chưa được instrument.

### 2.2. Span hợp lệ không đồng nghĩa span được lưu ở backend

Một SpanContext hợp lệ có thể có sampled flag tắt. Log vẫn có thể chứa Trace ID/Span ID, nhưng trace tương ứng có thể không được export theo sampling policy. Ngược lại, log có Trace ID nhưng Logs exporter chưa chạy thì backend log không nhận được record.

Phân biệt:

- **SpanContext hợp lệ:** có định danh trace/span.
- **Span đang recording:** SDK đang ghi nhận sự kiện/attributes theo sampler và lifecycle.
- **Trace được export:** trace đã vượt qua sampling và pipeline export.
- **Log được export:** Logs SDK/appender và pipeline Logs hoạt động độc lập.

## 3. Ba cách liên kết log với span

| Cách | Kết quả | Dùng khi |
|---|---|---|
| Java Agent MDC auto-instrumentation | Thêm trace context vào MDC map của logging event để in ra log text/JSON | Ứng dụng đã dùng Logback/Log4j và muốn correlation ID trong log hiện có |
| Standalone MDC/context appender | Bọc logging appender hoặc tích hợp context vào event để bổ sung Trace ID/Span ID | Không dùng Java Agent nhưng muốn log file/console có trace context |
| OpenTelemetry Logs appender/bridge | Chuyển logging event thành LogRecord và gửi qua Logs SDK/exporter | Muốn log xuất theo OTLP Logs với TraceId/SpanId/TraceFlags dạng field |

Có thể dùng MDC correlation và OTLP Logs export cùng lúc nếu mỗi pipeline được cấu hình đúng. Tuy nhiên, cần tránh cài nhiều appender/agent cùng export một log event gây duplicate.

## 4. Java Agent đưa trace context vào MDC

OpenTelemetry Java Agent hỗ trợ logging instrumentation cho một số phiên bản Logback và Log4j. Khi có span hợp lệ, agent đưa các giá trị của span hiện hành vào MDC map của logging event:

| Key mặc định | Giá trị |
|---|---|
| `trace_id` | Trace ID hiện hành |
| `span_id` | Span ID hiện hành |
| `trace_flags` | Trace flags dạng hexadecimal |

Các key có thể được đưa vào pattern hoặc JSON encoder. Nếu current span không hợp lệ, agent không inject trace context. Danh sách framework/version được hỗ trợ phụ thuộc bản Java Agent; kiểm tra supported libraries của đúng release trước khi bật production.

### 4.1. Cấu hình Spring Boot với Logback

Với Spring Boot dùng Logback, có thể thêm correlation fields bằng `logging.pattern.level`:

```properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
```

Hoặc trong `logback-spring.xml`:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level %logger{36} - trace_id=%X{trace_id:-} span_id=%X{span_id:-} trace_flags=%X{trace_flags:-} %msg%n</pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
```

`%X{key:-}` là cú pháp Logback đọc MDC và dùng giá trị thay thế khi key không tồn tại. Pattern chỉ hiển thị các giá trị được cung cấp cho logging event; nó không tự tạo span, inject context vào request hoặc export OTLP Logs.

### 4.2. MDC event map và SLF4J ThreadLocal không giống nhau

Một chi tiết quan trọng của Java Agent Logback MDC instrumentation: agent bổ sung trace fields vào bản MDC property map mà Logback chuyển cho appender/encoder. Những giá trị này không nhất thiết được ghi vào SLF4J MDC ThreadLocal.

Vì vậy:

- `%X{trace_id}` hoặc `%mdc{trace_id}` có thể in đúng Trace ID.
- `MDC.get("trace_id")` từ mã ứng dụng có thể vẫn trả về `null`.
- Không nên dựa vào `MDC.get()` để điều khiển business logic hoặc authorization.
- Kiểm tra output của logging event/encoder khi xác minh agent instrumentation.

Đây là lý do cần phân biệt “giá trị được thêm vào log event” với “giá trị trong ThreadLocal của ứng dụng”.

### 4.3. Tùy chỉnh key name

Java Agent có thể tùy chỉnh tên MDC keys bằng các properties:

```text
otel.instrumentation.common.logging.trace-id-key
otel.instrumentation.common.logging.span-id-key
otel.instrumentation.common.logging.trace-flags-key
```

Tên property cũ không có hậu tố `-key` đã deprecated trong các phiên bản mới. Kiểm tra configuration reference của đúng Java Agent release; không sao chép property từ ví dụ cũ mà chưa xác minh.

## 5. Spring Boot Micrometer Tracing và tên MDC

Spring Boot khi dùng Micrometer Tracing thường tự thêm correlation ID vào log. Mặc định, MDC keys là `traceId` và `spanId` theo camelCase, còn Java Agent MDC instrumentation dùng `trace_id`, `span_id` và `trace_flags` theo snake_case.

Ví dụ Spring Boot correlation pattern:

```properties
logging.pattern.correlation=[%X{traceId:-},%X{spanId:-}]
```

Tên key có thể tùy chỉnh qua:

```properties
management.tracing.mdc.trace-id-key=traceId
management.tracing.mdc.span-id-key=spanId
```

Không nhầm hai hệ thống key. Nếu pattern chờ `trace_id` nhưng Spring Boot/Micrometer chỉ ghi `traceId`, trường sẽ rỗng. Nếu pattern dùng `traceId` trong khi Java Agent chỉ inject `trace_id`, kết quả cũng tương tự.

Nếu dùng Spring Boot OpenTelemetry starter và Java Agent cùng lúc, xác định rõ tracer/instrumentation owner. Không để hai cơ chế cùng tạo span hoặc correlation field trùng nếu chưa có thiết kế tích hợp được kiểm thử. Chọn một cách đặt tên key thống nhất cho log pipeline.

## 6. Không dùng MDC để tự truyền trace qua service

MDC phục vụ context của logging event trong process. Trace propagation qua HTTP/RPC/message broker dùng OpenTelemetry Context propagators, thường là W3C Trace Context với `traceparent` và `tracestate`.

Luồng điển hình:

1. Server instrumentation nhận `traceparent` từ request.
2. Extractor khôi phục Trace ID và parent context.
3. Server span được tạo và kích hoạt làm current.
4. Logging integration đọc current span để gắn Trace ID/Span ID vào log.
5. HTTP client instrumentation inject context vào request downstream.
6. Service downstream tiếp tục trace và log theo cùng Trace ID.

MDC không thay thế extract/inject. Thêm chuỗi `trace_id` vào log hoặc request header tùy chỉnh không tự tạo quan hệ parent-child giữa các span.

### 6.1. Kiểm tra HTTP propagation

Gửi request với W3C header trong môi trường test:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Nếu ingress tin cậy remote context theo policy, server span và các log bên trong request cần có Trace ID:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

Khi service gọi downstream, client span và server span tiếp theo giữ Trace ID nhưng mỗi span có Span ID riêng. Nếu trust policy bắt đầu trace mới tại ingress, kết quả mong đợi sẽ khác; test phải phản ánh policy đó.
## 7. Giữ context qua asynchronous execution

ThreadLocal MDC và current Context thường gắn với execution thread. Khi công việc chuyển sang thread pool, context có thể bị mất nếu không được capture và restore. Log ở worker thread khi đó không có Trace ID hoặc có context của request khác nếu cleanup sai.

### 7.1. Dùng Context.wrap cho Runnable

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    logger.info("Processing asynchronous payment task");
    paymentProcessor.process();
}));
```

Context.wrap tạo callback kích hoạt Context đã capture trong lúc chạy và khôi phục Context trước đó sau khi callback hoàn tất. Đây là cách rõ ràng cho executor do ứng dụng quản lý khi instrumentation không tự propagate.

### 7.2. Dùng CompletableFuture

```java
Context parentContext = Context.current();

CompletableFuture.supplyAsync(
    parentContext.wrapSupplier(() -> {
        logger.info("Loading payment details asynchronously");
        return paymentRepository.load();
    }),
    executor
).thenAccept(parentContext.wrapConsumer(payment -> {
    logger.info("Payment details loaded");
    paymentProcessor.process(payment);
}));
```

Mỗi callback chạy ở executor khác nhau cần được kiểm tra context propagation. Không giả định callback tiếp theo luôn chạy trên cùng thread hoặc tự giữ MDC. Nếu dùng Java Agent instrumentation cho CompletableFuture/executor, tránh bọc chồng nhiều lần mà chưa hiểu integration hoạt động thế nào.

### 7.3. Cleanup MDC thủ công

Nếu ứng dụng tự ghi MDC bằng tay, phải lưu trạng thái cũ và khôi phục trong finally:

```java
Map<String, String> previous = MDC.getCopyOfContextMap();
try {
    MDC.put("trace_id", traceId);
    MDC.put("span_id", spanId);
    logger.info("Processing request");
} finally {
    if (previous == null) {
        MDC.clear();
    } else {
        MDC.setContextMap(previous);
    }
}
```

Đoạn mã này chỉ minh họa quản lý MDC ThreadLocal. Trong ứng dụng OpenTelemetry, ưu tiên Context propagation tích hợp thay vì tự lấy trace ID rồi ghi MDC tại mọi method. Cleanup là bắt buộc nếu tự thao tác ThreadLocal để tránh request sau nhận nhầm giá trị.

## 8. Context propagation trong Reactor/WebFlux

Reactor có thể chuyển execution giữa các scheduler. ThreadLocal không phải nguồn context đáng tin cậy cho toàn bộ reactive chain. Khi dùng Spring WebFlux, cần instrumentation tương thích để liên kết Reactor Context với OpenTelemetry Context.

Với Java Agent, kiểm tra Reactor instrumentation được bật và phiên bản Reactor/Spring tương thích. Với Spring Boot/Micrometer, xác minh context-propagation integration và cấu hình phù hợp của phiên bản đang chạy.

Một test cần:

1. Tạo span cho HTTP request.
2. Chạy reactive chain có publishOn hoặc subscribeOn.
3. Ghi log trước và sau scheduler switch.
4. Xác minh LogRecord/MDC của các log thuộc cùng trace.
5. Xác minh Span ID thay đổi đúng khi chuyển sang child span.
6. Gửi song song hai subscription và kiểm tra context không bị trộn.

Không dùng MDC.put một lần ở đầu controller rồi kỳ vọng MDC tự đi qua mọi operator. Nếu log correlation bị mất sau scheduler switch, điều tra Reactor Context bridge trước khi thêm ThreadLocal thủ công.

## 9. Standalone Logback MDC appender

Nếu không chạy Java Agent, thư viện opentelemetry-logback-mdc-1.0 có thể bọc một appender hiện có để bổ sung Trace ID, Span ID và Trace Flags vào logging event.

Dependency Maven minh họa:

```xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-logback-mdc-1.0</artifactId>
  <version>OPENTELEMETRY_INSTRUMENTATION_VERSION</version>
</dependency>
```

Thay placeholder bằng phiên bản đã xác minh và tương thích với Logback/OpenTelemetry API của project.

Ví dụ logback-spring.xml:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} trace_id=%X{trace_id:-} span_id=%X{span_id:-} trace_flags=%X{trace_flags:-} %msg%n</pattern>
    </encoder>
  </appender>

  <appender name="WITH_TRACE"
            class="io.opentelemetry.instrumentation.logback.mdc.v1_0.OpenTelemetryAppender">
    <appender-ref ref="CONSOLE"/>
  </appender>

  <root level="INFO">
    <appender-ref ref="WITH_TRACE"/>
  </root>
</configuration>
```

Appender bọc ConsoleAppender để thêm context vào logging event; log vẫn được ghi ra console. Đây là MDC correlation integration, không phải appender export OTLP Logs. Nếu dùng encoder JSON, cấu hình encoder để ghi các MDC keys thành field JSON có cấu trúc.

## 10. Export log event thành OpenTelemetry LogRecord

Nếu cần log xuất qua OTLP Logs, phải có logging appender/bridge gửi event từ Logback/Log4j vào OpenTelemetry Logs SDK. MDC correlation và OTLP export là hai việc riêng.

### 10.1. Logback OTLP/OpenTelemetry appender

Thư viện opentelemetry-logback-appender-1.0 chuyển Logback events vào OpenTelemetry Log SDK. Dependency Maven:

```xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-logback-appender-1.0</artifactId>
  <version>OPENTELEMETRY_INSTRUMENTATION_VERSION</version>
</dependency>
```

Ví dụ cấu hình:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d %-5level %logger - %msg%n</pattern>
    </encoder>
  </appender>

  <appender name="OpenTelemetry"
            class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
    <appender-ref ref="OpenTelemetry"/>
  </root>
</configuration>
```

Appender cần được cài đặt với OpenTelemetry instance đã cấu hình Logs SDK và processor/exporter trong quá trình khởi động:

```java
OpenTelemetryAppender.install(openTelemetrySdk);
```

Trong Spring Boot dùng OpenTelemetry starter, làm theo hướng dẫn tích hợp của starter và đặt cấu hình ở logback-spring.xml nếu cần truy cập Spring configuration. Không tự tạo thêm một SDK độc lập nếu starter/agent đã sở hữu SDK; phải dùng đúng instance được quản lý để tránh provider/exporter trùng.

### 10.2. AsyncAppender và context correlation

Với standalone Logback OTLP appender, đặt appender OpenTelemetry trực tiếp dưới logger/root. Nếu đặt nó phía sau Logback AsyncAppender, worker thread có thể không còn OpenTelemetry Context của logging thread và trace correlation bị mất.

Để export bất đồng bộ, dùng BatchLogRecordProcessor của Logs SDK. Appender có thể chạy trên logging thread để tạo LogRecord, còn processor batch xử lý export. Console/file appender vẫn có thể dùng async theo cấu hình riêng.

Java Agent logging capture có cách tích hợp riêng; không suy rộng giới hạn của standalone appender sang mọi chế độ agent. Kiểm tra tài liệu của đúng đường instrumentation đang dùng.

### 10.3. Logs API là Log Bridge API

Trong Java, LoggerProvider/Logger của OpenTelemetry Logs API hiện được dùng như Log Bridge API cho logging appender authors. Ứng dụng nghiệp vụ nên tiếp tục dùng SLF4J/Logback/Log4j; appender gọi Logs API để chuyển event thành LogRecord. Không thay toàn bộ logger.info trong business code bằng Logs API chỉ để có trace correlation.

## 11. Tạo LogRecord trực tiếp với Context

Instrumentation library hoặc logging bridge có thể tạo LogRecord trực tiếp và gắn Context hiện hành:

```java
Logger otelLogger = openTelemetry.getLogsBridge()
    .get("com.example.orders");

otelLogger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setSeverityText("INFO")
    .setBody("Order accepted")
    .setAttribute(
        AttributeKey.stringKey("app.order.outcome"),
        "accepted")
    .setContext(Context.current())
    .emit();
```

setContext(Context.current()) gắn context chứa span đang active vào record. Khi context có SpanContext hợp lệ, Logs SDK có thể điền Trace ID, Span ID và Trace Flags vào các trường tương ứng của LogRecord. Ví dụ giả định openTelemetry đã được cấu hình với LoggerProvider và Logs pipeline.

Đây là ví dụ cho instrumentation/bridge cần kiểm soát LogRecord. Với ứng dụng Spring Boot thông thường, tiếp tục dùng logging framework và appender phù hợp sẽ dễ tích hợp với logging configuration hiện có hơn.

## 12. Liên kết stdout/file logs với Collector

Một kiến trúc khác là ứng dụng ghi log JSON ra stdout hoặc file, sau đó agent/Collector đọc, parse và export. Trong trường hợp này:

1. Logging framework phải ghi Trace ID/Span ID vào JSON fields.
2. Receiver/parser phải nhận diện đúng field names và data types.
3. Pipeline cần ánh xạ trace context vào LogRecord fields theo khả năng receiver/processor.
4. Exporter OTLP Logs phải giữ các trường trace context đến backend.

Ví dụ JSON:

```json
{
  "timestamp": "2026-12-05T09:30:15.125Z",
  "level": "ERROR",
  "message": "Payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "service.name": "orders-api"
}
```

JSON có các field này mới là bước đầu. Nếu receiver chỉ parse toàn bộ JSON thành attributes mà không map trace_id/span_id vào LogRecord trace context, backend có thể không hiển thị liên kết trace chính thức. Kiểm tra data model sau khi qua Collector bằng debug/test exporter hoặc truy vấn backend.
## 13. Collector Logs pipeline

Khi appender gửi LogRecord qua OTLP, Collector nhận qua OTLP receiver và chuyển tiếp theo Logs pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 400
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Cấu hình trên minh họa pipeline Logs. Ứng dụng phải thực sự export Logs qua appender/bridge và Logs SDK. Chỉ bật traces exporter hoặc thêm Trace ID vào MDC không làm log tự xuất hiện trong Logs pipeline. Nếu dùng stdout/file route, cần filelog receiver/parser riêng và mapping trace context.

## 14. Log correlation trong JSON và backend

Trong môi trường production, structured JSON thường dễ truy vấn hơn log text. Các trường nên có khi correlation được bật:

| Field | Ý nghĩa | Lưu ý |
|---|---|---|
| trace_id | Trace ID | 32 ký tự hex theo W3C format |
| span_id | Span ID | 16 ký tự hex |
| trace_flags | Trace flags | Thường 2 ký tự hex |
| service.name | Service phát log | Nên thống nhất với Resource của trace |
| severity | Mức độ log | Dùng enum/level nhất quán |
| timestamp | Thời điểm sự kiện | Chuẩn hóa timezone/format |
| message hoặc body | Nội dung log | Không nhúng secret hoặc payload nhạy cảm |

Trong backend, Trace ID là trường phù hợp để tìm log theo trace. Tránh dùng Trace ID làm label có cardinality cao trong hệ thống metrics hoặc log indexing đắt đỏ. Dùng field có thể filter/search, còn label dimensions nên có tập giá trị giới hạn như service, environment, severity.

Nếu backend có trace-to-logs integration, cấu hình datasource và field mapping đúng với tên trường log. Việc UI có nút “Logs for this trace” phụ thuộc backend và datasource; OpenTelemetry cung cấp context fields nhưng không tự cấu hình giao diện của mọi sản phẩm.

## 15. Baggage và dữ liệu nghiệp vụ trong log

OpenTelemetry Baggage có thể được propagate giữa service theo propagator đã cấu hình. Một số logging integrations có tùy chọn đưa baggage vào MDC với prefix, ví dụ baggage. Đây là lựa chọn cần kiểm soát:

- Chỉ truyền các key có giá trị cho chẩn đoán.
- Không đưa token, mật khẩu, session secret, email hoặc PII vào baggage nếu không có lý do và chính sách rõ ràng.
- Giới hạn kích thước và số lượng baggage entries.
- Không xem baggage là nơi lưu dữ liệu xác thực hoặc phân quyền.
- Kiểm tra log encoder/appender không vô tình in toàn bộ baggage.

Trace ID/Span ID cũng không phải credential. Không dùng chúng để cấp quyền truy cập tài nguyên.

## 16. Sampling và log correlation

Trace sampling và log export là hai pipeline có thể khác nhau:

- Trace bị sampler loại có thể không xuất hiện ở backend dù log vẫn có Trace ID.
- Logs có thể được export đầy đủ trong khi trace chỉ giữ một tỷ lệ.
- LogRecord có TraceId/SpanId không bảo đảm trace backend có span tương ứng.
- Trace được giữ không bảo đảm log exporter đã gửi record.

Khi thiết kế điều tra sự cố, quyết định log retention và trace sampling cùng nhau. Nếu cần log có thể tìm thấy ngay cả khi trace bị sampling, giữ Trace ID trong log field và chấp nhận rằng truy vấn trace có thể không trả kết quả. Không tăng sampling lên 100% chỉ để sửa một vấn đề MDC.

## 17. Kiểm thử liên kết LogRecord với active span

### 17.1. Kiểm tra log trong active span

Tạo một span test, kích hoạt Scope, ghi log rồi kiểm tra:

- Trace ID của log bằng Trace ID của span.
- Span ID của log bằng Span ID của span đang active.
- Trace Flags khớp với SpanContext.
- Log ngoài Scope không mang Span ID cũ.

### 17.2. Kiểm tra MDC pattern

Với Java Agent/Logback, gửi request HTTP thật qua server đã instrument và xác minh output có:

```text
trace_id=<32-hex-character-id> span_id=<16-hex-character-id> trace_flags=<2-hex-character-flags>
```

Kiểm tra cả log trước/sau downstream call để xác nhận child span thay đổi Span ID nhưng giữ Trace ID. Không chỉ assert MDC.get vì Java Agent có thể bổ sung giá trị ở logging event MDC copy.

### 17.3. Kiểm tra OTLP Logs

Dùng test receiver hoặc backend test để xác nhận:

- LogRecord được nhận.
- TraceId, SpanId, TraceFlags là các trường context riêng.
- Body, severity, Resource và attributes được ánh xạ đúng.
- Không có duplicate do vừa agent log capture vừa standalone appender export.
- Log event được tạo ngoài active span không bị gán context cũ.

### 17.4. Kiểm tra async và reactive

Chạy test qua executor, CompletableFuture và Reactor scheduler switch. Ghi log ở mỗi boundary, xác minh context được giữ đúng và không rò sang task/subscription kế tiếp. Thêm negative test khi task chạy không có parent Context.

### 17.5. Kiểm tra lỗi và cancellation

Tạo exception, timeout, retry và cancellation. Log lỗi cần nằm trong span phù hợp; nếu retry tạo child span mới, log của từng lần thử nên có Span ID tương ứng. Không giữ một Span đã end làm current trong callback chạy sau đó.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| trace_id rỗng trong log | Không có active span, agent MDC instrumentation tắt/không hỗ trợ framework hoặc key pattern sai | Kiểm tra Span.current, agent startup logs, framework/version và key names |
| Log có trace_id nhưng backend không tìm thấy trace | Trace bị head/tail sampled out hoặc export traces lỗi | Kiểm tra sampler và trace pipeline |
| Backend có trace nhưng không thấy log | Chỉ cấu hình MDC, chưa cấu hình Logs appender/exporter | Kiểm tra Logs SDK, appender và Collector Logs pipeline |
| MDC.get("trace_id") trả null nhưng log pattern có giá trị | Agent bổ sung vào MDC map của event, không ghi ThreadLocal | Kiểm tra event/encoder; không dùng MDC.get làm logic nghiệp vụ |
| Log có Trace ID nhưng Span ID sai | Context bị mất hoặc span khác đang current lúc event tạo | Kiểm tra Scope lifecycle và async propagation |
| Logback appender export thiếu trace context khi async | OTLP appender nằm sau AsyncAppender và worker không có Context | Đặt OTel appender trực tiếp dưới logger/root; dùng BatchLogRecordProcessor |
| Log có traceId nhưng pattern dùng trace_id | Spring Boot/Micrometer và Java Agent dùng key conventions khác nhau | Đồng bộ MDC key và pattern |
| Logs xuất hai lần | Agent và standalone OTLP appender cùng capture | Chọn một đường export chính |
| Log từ Reactor không có context | Reactor Context không được bridge sang OTel Context | Kiểm tra Reactor instrumentation/context propagation |
| Request sau nhận Trace ID cũ | MDC ThreadLocal không được khôi phục trong custom code | Dùng Context propagation và cleanup trong finally |
| JSON có field nhưng UI không link trace | Parser chỉ map thành attribute, chưa điền LogRecord trace fields hoặc datasource mapping sai | Kiểm tra LogRecord sau Collector và cấu hình backend |
| Trace ID bị biến dạng | Encoder đổi chữ hoa/thường, cắt chuỗi hoặc parse sai type | Giữ đúng 32/16 hex characters và kiểm tra JSON schema |

## 19. Quy trình áp dụng trong Spring Boot

1. **Chọn tracer owner.** Java Agent hoặc Spring Boot/Micrometer/OpenTelemetry starter theo kiến trúc.
2. **Xác nhận logging framework.** Logback, Log4j 2 hay framework khác và phiên bản được hỗ trợ.
3. **Chọn correlation mechanism.** Agent MDC, standalone MDC appender hoặc bridge tương thích.
4. **Chuẩn hóa key names.** Phân biệt trace_id/span_id với traceId/spanId.
5. **Cấu hình pattern/JSON.** Đưa trace fields vào log output có cấu trúc.
6. **Nếu cần OTLP Logs, cài logging appender.** Cấu hình đúng OpenTelemetry SDK instance và Logs processor/exporter.
7. **Giữ Context qua async/reactive boundaries.** Kiểm tra executor, CompletableFuture và Reactor.
8. **Cấu hình Collector Logs pipeline.** Xác minh TraceId/SpanId/TraceFlags còn là context fields.
9. **Kiểm thử request xuyên service.** So sánh Trace ID, Span ID, log fields và trace backend.
10. **Bảo vệ dữ liệu.** Lọc baggage/MDC fields, tránh PII và secret.
11. **Theo dõi duplicate và sampling.** Phân biệt log export với trace export.

## 20. Những nhầm lẫn thường gặp

- **Trace ID trong log text đồng nghĩa LogRecord đã có TraceId.** Có thể chỉ là chuỗi trong Body hoặc attribute.
- **MDC correlation tự export OTLP Logs.** MDC chỉ bổ sung context cho logging event; cần appender/bridge và Logs SDK để export.
- **OTLP Logs appender tự thêm MDC vào mọi logger.** Appender export và MDC context appender có mục tiêu khác nhau.
- **Span.current() luôn có span hợp lệ.** Ngoài request/operation được instrument, current span có thể invalid.
- **Trace ID và Span ID giống nhau.** Trace ID chung cho trace; Span ID riêng cho từng operation.
- **Sampled flag tắt nghĩa là Trace ID không hợp lệ.** Context có thể hợp lệ nhưng trace không được export.
- **MDC ThreadLocal tự đi qua mọi thread.** Async executor và Reactor scheduler cần context propagation.
- **Java Agent và Spring Boot dùng cùng tên MDC key.** Agent mặc định snake_case; Spring Boot/Micrometer thường camelCase.
- **Dùng AsyncAppender ở mọi vị trí đều an toàn cho correlation.** Standalone OTel Logback appender có giới hạn khi đặt sau AsyncAppender.
- **Baggage là nơi an toàn để lưu dữ liệu người dùng.** Baggage được propagate và có thể xuất hiện trong log; cần giới hạn và lọc.

## 21. Checklist tự đánh giá

- [ ] Tôi giải thích được TraceId, SpanId và TraceFlags trong LogRecord.
- [ ] Tôi phân biệt LogRecord context với MDC text/JSON fields.
- [ ] Tôi xác định được active span và biết khi nào SpanContext invalid.
- [ ] Tôi cấu hình Java Agent MDC hoặc standalone MDC appender đúng logging framework.
- [ ] Tôi phân biệt key trace_id/span_id với traceId/spanId.
- [ ] Tôi giữ Context qua executor, CompletableFuture và Reactor.
- [ ] Tôi không dùng MDC thay thế W3C trace propagation.
- [ ] Tôi cấu hình OTLP Logs appender riêng khi cần export log event.
- [ ] Tôi kiểm tra appender không mất context khi chạy async.
- [ ] Tôi xác nhận TraceId/SpanId là field riêng sau khi Collector parse/export.
- [ ] Tôi kiểm thử trace sampling và log export độc lập.
- [ ] Tôi lọc PII, secrets và baggage trước khi log/export.

## Kết luận

Liên kết LogRecord với span đang hoạt động dựa trên OpenTelemetry Context tại thời điểm log được tạo. Trace ID xác định trace, Span ID xác định operation và Trace Flags mang trạng thái cờ của context. Trong Java/Spring Boot, Java Agent hoặc MDC appender có thể đưa các giá trị này vào logging event để console/JSON dễ tra cứu; logging appender khác chuyển event thành LogRecord để export qua OTLP Logs. Cần giữ Context qua thread pool và Reactor, thống nhất key names giữa agent và Spring Boot, đồng thời kiểm tra trace fields thực sự có trong LogRecord sau Collector. MDC correlation, trace propagation và OTLP Logs export là các cơ chế phối hợp với nhau nhưng cần được cấu hình và kiểm thử riêng.

## Tài liệu tham khảo

- [OpenTelemetry Logs API](https://opentelemetry.io/docs/specs/otel/logs/api/)
- [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [OpenTelemetry Java — Logger MDC auto-instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/logger-mdc-instrumentation.md)
- [OpenTelemetry Java — Logback MDC appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-mdc-1.0/library)
- [OpenTelemetry Java — Logback OTLP appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-appender-1.0/library)
- [Spring Boot — Tracing and logging correlation IDs](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [OpenTelemetry Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)
