# Phân biệt xuất logs qua OTLP với đưa trace ID vào MDC

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt việc export LogRecord qua OTLP với việc đưa trace ID/span ID vào MDC của logging framework.
- Mô tả pipeline từ log event của ứng dụng đến OpenTelemetry Logs SDK, OTLP exporter, Collector và backend.
- Giải thích cách trace context được gắn vào LogRecord và cách MDC bổ sung trường tương quan cho log text/JSON.
- Cấu hình log pattern trong Java/Spring Boot để hiển thị `trace_id`, `span_id` và `trace_flags`.
- Chọn Java agent, MDC instrumentation và OTLP logging appender phù hợp mà không export trùng log.
- Xử lý MDC trong thread pool, asynchronous logging và reactive flow để tránh context leakage.
- Kiểm thử log correlation và OTLP log export độc lập, đồng thời kiểm soát dữ liệu nhạy cảm.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Khi một request gây ra log ở nhiều service, người vận hành cần tìm log theo trace và xem log cùng các span liên quan.

Có hai việc thường bị nhầm lẫn:

- **Xuất logs qua OTLP:** chuyển log event thành OpenTelemetry `LogRecord`, gửi qua OTLP đến Collector hoặc backend. Đây là một pipeline vận chuyển và lưu trữ logs.
- **Đưa trace ID vào MDC:** thêm trace ID/span ID vào Mapped Diagnostic Context của SLF4J/Logback/Log4j để log text hoặc JSON có trường tương quan. Đây là cách làm log dễ liên kết với trace trong hệ thống logging hiện tại.

Hai việc có thể cùng được triển khai, nhưng chúng giải quyết hai nhu cầu khác nhau. MDC không tự export logs qua OTLP. Ngược lại, export LogRecord qua OTLP không có nghĩa log pattern trên console đã hiển thị trace ID.

## 1. Hai mục tiêu khác nhau

| Tiêu chí | Export logs qua OTLP | Đưa trace ID vào MDC |
|---|---|---|
| Mục đích | Vận chuyển log event dưới dạng OpenTelemetry Logs. | Bổ sung trường tương quan vào log event của logging framework. |
| Thành phần chính | LogRecord, LoggerProvider, LogRecordProcessor, OTLP exporter, Collector. | MDC của SLF4J/Logback/Log4j và log pattern/JSON encoder. |
| Đầu ra | OTLP Logs signal đến Collector/backend. | Dòng log text hoặc JSON, thường qua stdout/file/appender. |
| Trace context | Có thể được lưu trong các trường TraceId, SpanId, TraceFlags của LogRecord. | Thường được biểu diễn bằng các key như `trace_id`, `span_id`, `trace_flags`. |
| Tác động | Tạo pipeline export và lưu trữ logs. | Giúp tìm log theo trace/span ID trong hệ thống logging. |
| Điều không tự làm | Không tự sửa pattern console/file của Logback. | Không tự tạo OTLP exporter hoặc LogRecord. |

Ví dụ: một dòng log trên console có `trace_id=4bf...` là kết quả của MDC được đưa vào pattern hoặc JSON encoder. Để log đó xuất hiện trong OTLP Logs pipeline, ứng dụng vẫn cần một logging appender/bridge cùng Logs SDK và exporter được cấu hình.

## 2. OTLP Logs là gì?

OpenTelemetry Logs biểu diễn log dưới dạng `LogRecord`. LogRecord là dữ liệu có cấu trúc, không chỉ là một chuỗi text. Các trường thường gặp gồm:

- **Timestamp:** thời điểm sự kiện log xảy ra theo nguồn ghi log.
- **ObservedTimestamp:** thời điểm OpenTelemetry Collector/SDK quan sát log, hữu ích khi timestamp gốc không có hoặc để phân biệt thời gian sự kiện với thời gian nhận.
- **SeverityText/SeverityNumber:** mức nghiêm trọng như INFO, WARN hoặc ERROR và giá trị severity chuẩn hóa.
- **Body:** nội dung chính của log, có thể là chuỗi hoặc cấu trúc AnyValue.
- **Attributes:** các trường có cấu trúc như mã loại sự kiện, endpoint template hoặc kết quả nghiệp vụ an toàn.
- **Resource:** service/process/host/deployment phát ra log, ví dụ `service.name` và `service.instance.id`.
- **Instrumentation Scope:** thư viện hoặc thành phần tạo LogRecord.
- **TraceId, SpanId, TraceFlags:** ngữ cảnh trace liên quan nếu có.

Khi backend hỗ trợ OpenTelemetry Logs, log có thể được truy vấn theo Resource, severity, attributes và trace context thay vì chỉ tìm chuỗi trong message.

## 3. Pipeline export logs qua OTLP

Một pipeline phổ biến:

```mermaid
flowchart LR
    A[SLF4J / Logback event]
    B[Appender or bridge]
    C[OpenTelemetry LogRecord]
    D[LoggerProvider and processor]
    E[OTLP Logs exporter]
    F[OpenTelemetry Collector]
    G[Logs backend]
    A --> B --> C --> D --> E --> F --> G
```

Logging framework appender/bridge chuyển log event thành LogRecord bằng OpenTelemetry Logs API. SDK áp dụng LogRecordProcessor, sau đó OTLP exporter gửi Logs signal đến Collector. Collector có thể enrich Resource, lọc attributes, batch, route và export đến backend. Logs API là bridge contract dành cho logging library/appender authors; ứng dụng Java thông thường tiếp tục dùng SLF4J/Logback/Log4j để ghi log.

### 3.1. Exporter không phải là MDC

OTLP exporter quan tâm đến LogRecord và cấu hình vận chuyển. Nó không cần MDC để gửi một log record. Nếu trace context được gắn vào LogRecord, backend có thể liên kết log với trace mà không cần parse `trace_id` từ message text.

MDC có thể được một appender/bridge đọc và ánh xạ thành LogRecord attributes. Tuy nhiên, việc mapping phụ thuộc appender và cấu hình cụ thể. Không giả định mọi OTLP exporter tự động lấy toàn bộ MDC hoặc biến một key MDC thành trường `TraceId` chuẩn của LogRecord.

### 3.2. Chọn một đường export rõ ràng

Trong Java/Spring Boot, log có thể được thu thập bằng nhiều cách:

- Logging framework appender/bridge chuyển log event thành LogRecord và gửi đến OpenTelemetry Logs SDK.
- Log được ghi ra stdout/file, sau đó Collector hoặc agent thu thập từ nguồn đó bằng receiver phù hợp.

Các đường này có thể cùng tồn tại khi có mục đích rõ ràng, nhưng cần tránh gửi cùng một log event qua nhiều đường đến cùng backend. Nếu một log vừa được appender export trực tiếp vừa được Collector đọc từ stdout, backend có thể thấy bản ghi trùng.

## 4. Trace context trong LogRecord

Một LogRecord có thể mang TraceId, SpanId và TraceFlags. Đây là trường trace context có cấu trúc của OpenTelemetry Logs, khác với một chuỗi `trace_id=...` nằm trong Body.

Khi log phát sinh trong một span đang current, integration phù hợp có thể gắn context đó vào LogRecord. Logs API là **Log Bridge API** dành cho tác giả logging appender/bridge để chuyển log event từ SLF4J, Logback, Log4j hoặc JUL thành LogRecord. Ứng dụng Java/Spring Boot thông thường nên tiếp tục ghi log bằng logging framework quen thuộc; appender/bridge sẽ gọi Logs API.

Khi appender tạo LogRecord, nó có thể gắn Context hiện hành để record mang TraceId, SpanId và TraceFlags. Với Java API, `LogRecordBuilder` hỗ trợ `setContext(Context.current())`, `setSeverity(...)`, `setBody(...)` và `setAttribute(AttributeKey<T>, value)`. Chi tiết mapping phụ thuộc appender. Không dùng Logs API như API thay thế SLF4J/Logback trong mã nghiệp vụ.

### 4.1. Log ngoài một span

Log có thể được ghi khi không có span current, ví dụ startup log hoặc scheduled task độc lập. Khi đó LogRecord vẫn có Timestamp, Severity, Body, Attributes và Resource nhưng không nhất thiết có TraceId/SpanId. Không tạo trace giả chỉ để mọi log đều có trace ID.

### 4.2. TraceId và SpanId có ý nghĩa khác nhau

- TraceId gom các span thuộc cùng một request hoặc workflow phân tán.
- SpanId xác định một span cụ thể trong trace.
- TraceFlags chứa các cờ trace, trong đó sampled flag cho biết quyết định sampling được truyền.

Log trong một span con có thể có cùng TraceId nhưng SpanId khác log ở span cha. Nhờ đó, người vận hành có thể xem log ở cấp toàn trace hoặc tập trung vào đúng thao tác.

## 5. MDC là gì?

MDC (Mapped Diagnostic Context) là một map các key-value mà logging framework gắn với luồng xử lý hiện tại. Với SLF4J, API `MDC` cho phép thêm, đọc và xóa các giá trị. Logback hoặc Log4j2 có thể đưa các giá trị đó vào dòng log thông qua pattern hoặc JSON encoder.

Ví dụ các key tương quan thường dùng:

- `trace_id`: trace ID hiện tại.
- `span_id`: span ID hiện tại.
- `trace_flags`: trace flags hiện tại.

MDC không phải OpenTelemetry Context. OTel Context mang span và các giá trị context theo cơ chế propagation của OpenTelemetry; MDC là context map của logging framework. Hai cơ chế có thể được bridge nhưng không tự động đồng nhất trong mọi cấu hình.

## 6. Hiển thị trace ID trong Logback/Spring Boot

Với Spring Boot mặc định dùng Logback, log pattern có thể đọc key MDC bằng `%X{key}`.

Ví dụ `application.properties`:

```properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
```

Hoặc trong `logback-spring.xml`:

```xml
<configuration>
  <property name="CONSOLE_LOG_PATTERN"
            value="%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] %logger{36} - %msg%n" />

  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>${CONSOLE_LOG_PATTERN}</pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE" />
  </root>
</configuration>
```

Pattern chỉ đọc các giá trị được cung cấp cho logging event. Nếu chưa có instrumentation hoặc code bridge đưa `trace_id` và `span_id` vào event context, các trường có thể rỗng. Pattern không tự tạo trace context và cũng không export log qua OTLP.

### 6.1. JSON logging

Nếu dùng JSON encoder, map các MDC keys thành các field riêng thay vì nối chúng vào message text. Ví dụ log JSON có thể có cấu trúc:

```json
{
  "timestamp": "2026-12-05T10:00:00.123Z",
  "level": "INFO",
  "message": "Order accepted",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01"
}
```

Đây là ví dụ log JSON được định dạng từ logging framework. Các field trace ở đây là dữ liệu trong log event; chúng không tự biến thành trường TraceId/SpanId của OTLP LogRecord trừ khi receiver/appender ánh xạ chúng đúng cách.

## 7. Đưa trace context vào MDC

### 7.1. Tự động bằng Java agent/instrumentation

OpenTelemetry Java agent có instrumentation cho một số logging framework để đưa trace context vào bản MDC map gắn với logging event. Khi bật và tương thích với phiên bản Logback/Log4j được dùng, các key như `trace_id`, `span_id` và `trace_flags` có thể được thêm khi log event được tạo trong lúc span là current.

Với một số instrumentation, các key được thêm vào bản MDC map mà Logback chuyển cho appender/encoder; chúng không nhất thiết được ghi vào SLF4J `MDC` ThreadLocal. Vì vậy, log pattern có thể đọc được `trace_id` trong khi lời gọi `MDC.get("trace_id")` từ mã ứng dụng vẫn trả về `null`. Khả năng và cấu hình cụ thể phụ thuộc phiên bản agent, framework và instrumentation được bật. Hãy kiểm tra tài liệu của đúng phiên bản đang triển khai và xác nhận giá trị thực tế trong log test. Không suy luận rằng chỉ thêm OpenTelemetry API/SDK dependency là MDC tự được điền.

Nếu không dùng Java agent, thư viện `opentelemetry-logback-mdc-1.0` cung cấp appender bọc appender hiện có và bổ sung trace context vào logging event. Ví dụ cấu hình:

```xml
<appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
  <encoder>
    <pattern>%d{HH:mm:ss.SSS} trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags} %msg%n</pattern>
  </encoder>
</appender>

<appender name="WITH_TRACE" class="io.opentelemetry.instrumentation.logback.mdc.v1_0.OpenTelemetryAppender">
  <appender-ref ref="CONSOLE" />
</appender>

<root level="INFO">
  <appender-ref ref="WITH_TRACE" />
</root>
```

Đây là MDC appender, không phải OTLP Logs exporter. Nó bọc ConsoleAppender để thêm trace context vào log event; log vẫn đi ra console theo encoder bên trong. Java agent MDC instrumentation cũng chỉ bổ sung trace context vào logging event, không tự phát telemetry Logs.

### 7.2. Thủ công qua SLF4J MDC

Nếu không có integration tự động, ứng dụng có thể bridge từ current span sang MDC tại ranh giới xử lý. Ví dụ minh họa:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.MDC;

Map<String, String> previous = MDC.getCopyOfContextMap();
try {
    MDC.remove("trace_id");
    MDC.remove("span_id");
    MDC.remove("trace_flags");
    SpanContext spanContext = Span.current().getSpanContext();
    if (spanContext.isValid()) {
        MDC.put("trace_id", spanContext.getTraceId());
        MDC.put("span_id", spanContext.getSpanId());
        MDC.put("trace_flags", spanContext.getTraceFlags().asHex());
    }

    orderService.submit(request);
} finally {
    if (previous == null) {
        MDC.clear();
    } else {
        MDC.setContextMap(previous);
    }
}
```

Ví dụ cần được đặt bên trong phạm vi mà span đã được kích hoạt làm current. `MDC.getCopyOfContextMap()` lưu trạng thái cũ để khôi phục; `finally` ngăn giá trị của request hiện tại rò sang công việc tiếp theo trên cùng thread. Ví dụ này ghi trực tiếp vào SLF4J MDC ThreadLocal. Nó khác với Java agent Logback MDC instrumentation, vốn có thể bổ sung các key vào bản MDC map của logging event mà không sửa ThreadLocal. Trong production, nên đóng gói bridge vào filter/interceptor hoặc wrapper có lifecycle rõ ràng thay vì lặp lại ở từng method.

### 7.3. Chỉ thêm MDC không thay thế Context propagation

Đưa trace ID vào MDC chỉ giúp logging framework hiển thị trường tương quan. Khi request gọi service khác, cần OpenTelemetry Context propagation để inject/extract trace context qua HTTP/RPC/messaging. Không dùng MDC như nguồn chuẩn để tạo parent span cho downstream.

## 8. Thread pool, async logging và reactive flow

MDC thường dựa trên ThreadLocal. Thread pool tái sử dụng thread nên giá trị MDC phải được khôi phục sau mỗi task. Nếu không, log của request sau có thể mang trace ID của request trước.

### 8.1. Executor và CompletableFuture

Khi chuyển công việc sang executor:

- Capture OpenTelemetry `Context` ở nơi submit.
- Dùng agent/framework instrumentation hoặc `Context.wrap(...)` để kích hoạt context trong callback.
- Bridge context sang MDC trong phạm vi callback nếu log pattern cần MDC.
- Khôi phục MDC và Scope trên đúng thread khi callback kết thúc.

Không chỉ copy MDC map mà bỏ qua OTel Context. Nếu code cần tạo span con, current OTel Context phải được propagation đúng.

### 8.2. Async appender

Với asynchronous logging, log event thường được tạo trên thread nghiệp vụ rồi chuyển sang thread appender. Kiểm tra encoder/appender có snapshot MDC tại thời điểm tạo event hay không. Nếu appender đọc MDC trên thread xử lý log sau đó, giá trị có thể đã mất hoặc thuộc task khác.

Ưu tiên cơ chế logging framework lưu context vào event trước khi enqueue. Kiểm thử với AsyncAppender thực tế thay vì chỉ kiểm tra log đồng bộ.

### 8.3. Spring WebFlux/Reactor

Reactive pipeline có thể đổi thread khi dùng `publishOn`, `subscribeOn` hoặc scheduler. MDC ThreadLocal không tự theo Reactor signal. Dùng integration propagation tương thích với phiên bản Reactor/OpenTelemetry; nếu bridge thủ công, chỉ kích hoạt MDC trong callback đang thực thi và khôi phục sau callback.

Không giữ MDC hoặc Scope mở từ lúc khai báo pipeline đến lúc pipeline hoàn tất trên một thread khác.

## 9. Kết hợp OTLP Logs và MDC

Một hệ thống có thể dùng đồng thời hai cơ chế:

1. Java agent hoặc Logback MDC appender đưa trace context vào MDC map của logging event để console/file/JSON log có `trace_id` và `span_id`.
2. Một Logback OTLP/OpenTelemetry appender riêng chuyển log event thành LogRecord và đưa vào Logs SDK pipeline.
3. LogRecord mang TraceId/SpanId/TraceFlags ở các field có cấu trúc nếu integration ánh xạ context đúng.
4. Collector nhận OTLP Logs, enrich Resource và chuyển tiếp đến backend.

Khi đó, log text vẫn hữu ích cho developer đọc trực tiếp; OTLP Logs cung cấp pipeline tập trung và liên kết có cấu trúc. Cần xác minh MDC fields có được mapping sang LogRecord attributes hay trace context fields không, tránh nghĩ rằng sự hiện diện trong text đảm bảo backend nhận đúng trường chuẩn.

### 9.1. Hai kiểu correlation

| Kiểu | Backend cần làm gì? | Ưu điểm |
|---|---|---|
| TraceId/SpanId fields của LogRecord | Đọc trường trace context chuẩn trong OTLP Logs. | Correlation có cấu trúc, không cần parse Body. |
| `trace_id`/`span_id` trong Body hoặc Attributes từ MDC | Parse/index field log theo cấu hình. | Hữu ích cho log text/JSON và hệ thống logging hiện có. |

Nếu backend hỗ trợ cả hai, ưu tiên trường trace context chuẩn cho liên kết log-to-trace; giữ MDC fields nếu cần tương thích với console, file hoặc pipeline log hiện tại.

## 10. Chọn cách tích hợp trong Java/Spring Boot

| Nhu cầu | Cách triển khai phù hợp | Điểm cần kiểm tra |
|---|---|---|
| Chỉ muốn trace ID xuất hiện trên console | Java agent MDC instrumentation hoặc bridge thủ công + Logback pattern. | Framework/version, key names và cleanup. |
| Muốn log text/JSON được thu thập bởi hệ thống log hiện có | MDC + structured logging encoder + collector/agent đọc stdout/file. | Parser, field mapping và duplicate ingestion. |
| Muốn log event đi qua OpenTelemetry Logs pipeline | Logging appender/bridge tương thích + LoggerProvider/OTLP exporter. | Resource, severity, timestamps, attributes và trace context. |
| Muốn cả log text và OTLP Logs | Kết hợp MDC instrumentation với OTLP logging appender. | Tránh export trùng và xác minh context mapping. |
| Muốn thay đổi ít mã ứng dụng | Java agent và instrumentation được hỗ trợ. | Phiên bản agent, logging framework và cấu hình tự động. |

### 10.1. Dùng OpenTelemetry Logs API qua appender

Logs API là bridge contract mà appender sử dụng để chuyển log event thành LogRecord. Với Spring Boot/Logback, có thể dùng appender tương thích để đưa các event SLF4J/Logback vào OpenTelemetry Logs SDK; ứng dụng vẫn ghi log bằng `logger.info(...)`, `logger.warn(...)` hoặc `logger.error(...)`.

Ví dụ cấu hình appender export:

```xml
<appender name="OpenTelemetry"
          class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender" />

<root level="INFO">
  <appender-ref ref="CONSOLE" />
  <appender-ref ref="OpenTelemetry" />
</root>
```

Appender cần được cài đặt với instance `OpenTelemetry` đã cấu hình Logs SDK và OTLP exporter trong quá trình khởi động ứng dụng. Tên class, cách cài đặt và phiên bản artifact phải khớp với bản `opentelemetry-logback-appender-1.0` đang dùng. Cấu hình này minh họa đường export Logs; nó khác appender MDC chỉ bổ sung trace fields vào log event.

Ví dụ cài đặt appender bằng instance SDK đã khởi tạo:

```java
import io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender;

OpenTelemetryAppender.install(openTelemetrySdk);
```

`openTelemetrySdk` phải có LoggerProvider/LogRecordProcessor và OTLP LogRecord exporter đã cấu hình trước khi appender phát log. Appender export và MDC appender có cùng tên class đơn giản `OpenTelemetryAppender` nhưng thuộc hai package/artifact khác nhau; cần dùng đúng fully qualified class name.

### 10.2. Dùng logging appender/bridge

Với ứng dụng đã dùng SLF4J/Logback, `opentelemetry-logback-appender-1.0` giúp chuyển log event hiện có thành LogRecord. Cần cấu hình appender với `OpenTelemetry` instance đã cài đặt và chọn implementation tương thích với logging framework/phiên bản. Xác minh cách appender ánh xạ MDC, marker, exception, timestamp, severity và trace context.

Không cài nhiều appender có chức năng export cùng một event nếu không có filter/routing rõ ràng.

### 10.3. Java agent

Java agent có thể tự instrument framework, propagate context và hỗ trợ MDC correlation cho thư viện được nhận diện. Một số tính năng export log phụ thuộc instrumentation, extension hoặc appender riêng. Kiểm tra capabilities theo phiên bản; không đồng nhất “MDC correlation được bật” với “OTLP Logs exporter đã được cấu hình”.

## 11. Resource và log attributes

Resource mô tả nơi log được phát ra. Các thuộc tính thường hữu ích:

- `service.name`: tên service, ví dụ `orders-api`.
- `service.version`: phiên bản ứng dụng.
- `service.instance.id`: định danh instance.
- `deployment.environment.name`: môi trường như `production` hoặc `staging`.

Log attributes mô tả sự kiện cụ thể, ví dụ:

- `app.order.outcome=accepted`.
- `app.payment.provider=card-gateway` nếu giá trị không nhạy cảm.
- `http.route=/orders/{orderId}` thay vì URL có ID thực.
- `error.type` theo semantic conventions khi log mô tả lỗi.

Không đưa password, access token, cookie, session secret, dữ liệu thanh toán hoặc thông tin cá nhân vào Body, Attributes hay MDC. Trace ID và Span ID không phải bí mật xác thực, nhưng cũng không nên biến chúng thành metric label có cardinality cao.

## 12. Tránh log trùng và lệch severity

Khi kết hợp nhiều đường log, cần xác định một đường export chính cho mỗi log event. Ví dụ, nếu Logback appender gửi OTLP trực tiếp và Collector đồng thời đọc stdout có cùng event, backend có thể nhận hai bản ghi.

Severity cũng cần mapping nhất quán:

- DEBUG/TRACE thường ánh xạ severity thấp.
- INFO ánh xạ thông tin bình thường.
- WARN ánh xạ cảnh báo.
- ERROR ánh xạ lỗi.

Mapping cụ thể phụ thuộc appender/bridge và OpenTelemetry severity model. Không suy ra severity từ chuỗi Body nếu logging framework đã cung cấp level riêng. Exception nên được ánh xạ thành thuộc tính hoặc exception event phù hợp; tránh chỉ nối stack trace vào một chuỗi không cấu trúc nếu backend cần truy vấn exception fields.

## 13. Kiểm thử OTLP export và MDC riêng biệt

Hai mục tiêu cần test riêng vì một mục tiêu có thể hoạt động trong khi mục tiêu còn lại lỗi.

### 13.1. Kiểm thử MDC correlation

1. Tạo một span và kích hoạt nó làm current.
2. Ghi log qua SLF4J.
3. Kiểm tra output console/JSON có `trace_id` và `span_id` mong đợi.
4. Kết thúc Scope và kiểm tra log ngoài span không giữ giá trị cũ.
5. Chạy hai task liên tiếp trên cùng worker thread để phát hiện context leakage.

### 13.2. Kiểm thử OTLP Logs export

1. Cấu hình Logs SDK hoặc logging appender/bridge cùng OTLP exporter.
2. Ghi một log event có severity, body, attributes và current span context.
3. Thu nhận OTLP bằng Collector test receiver hoặc exporter in-memory phù hợp.
4. Xác nhận Resource, Instrumentation Scope, Timestamp/ObservedTimestamp, Severity, Body và Attributes.
5. Xác nhận TraceId/SpanId/TraceFlags có cấu trúc nếu integration được kỳ vọng phải truyền chúng.

### 13.3. Kiểm thử end-to-end

Gửi một request qua hai service. Xác nhận log ở mỗi service mang cùng TraceId, SpanId tương ứng với span đang active; trace được export; logs được export đúng một lần; backend có thể mở trace từ log hoặc mở logs từ trace.

### 13.4. Kiểm thử async và reactive

Chạy tác vụ qua executor, CompletableFuture và Reactor scheduler. Xác nhận OTel Context được propagation, MDC được đặt trong callback, MDC được khôi phục sau callback và không có trace ID từ task trước xuất hiện trong log task sau.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Console không có trace ID | MDC chưa được populate hoặc pattern dùng sai key. | Kiểm tra Java agent/integration, current span và `%X{trace_id}`. |
| Console có trace ID nhưng backend OTLP không liên kết trace | ID chỉ nằm trong Body/MDC, chưa được ánh xạ vào LogRecord trace fields. | Kiểm tra appender/bridge và `LogRecord` context mapping. |
| Logs xuất qua OTLP nhưng console không có trace ID | OTLP pipeline hoạt động, MDC correlation chưa bật. | Cấu hình MDC instrumentation hoặc log pattern riêng. |
| Logs xuất hiện hai lần | Cùng event đi qua appender OTLP và stdout/file collector. | Chọn một đường export hoặc filter một nhánh. |
| Trace ID của request trước xuất hiện trong log request sau | MDC không được clear/restore khi thread được tái sử dụng. | Dùng `finally`, wrapper hoặc instrumentation hỗ trợ. |
| Log trong async task thiếu trace ID | OTel Context hoặc MDC không được propagation sang worker. | Capture/wrap Context và bridge MDC trong callback. |
| WebFlux log lúc có lúc không có MDC | ThreadLocal không theo reactive signal khi đổi scheduler. | Dùng Reactor context propagation tương thích. |
| Log có trace ID nhưng trace không tồn tại | Trace bị sampling, export lỗi hoặc ID chỉ do ứng dụng tự ghi. | Kiểm tra sampled flag, trace pipeline và nguồn MDC. |
| OTLP log thiếu severity/resource | Appender mapping hoặc SDK Resource chưa cấu hình đúng. | Kiểm tra LogRecord mapping và LoggerProvider. |

## 15. Quy trình triển khai

1. **Xác định mục tiêu.** Cần log text có trace ID, OTLP Logs tập trung hay cả hai?
2. **Kiểm kê logging framework.** Xác định SLF4J binding, Logback/Log4j2, appender và collector hiện tại.
3. **Chọn cơ chế MDC.** Dùng agent instrumentation nếu hỗ trợ; nếu tự bridge, quản lý Scope và cleanup theo thread.
4. **Chọn đường OTLP Logs.** Dùng logging appender/bridge tương thích; cấu hình LoggerProvider và OTLP exporter cho SDK.
5. **Xác minh trace mapping.** LogRecord cần có TraceId/SpanId/TraceFlags khi có span current; MDC field riêng không thay thế mapping này.
6. **Cấu hình Resource và schema log.** Chuẩn hóa `service.name`, version, environment, severity và attributes.
7. **Kiểm tra duplicate.** Đảm bảo một log event không bị export qua nhiều đường ngoài ý muốn.
8. **Kiểm thử async/reactive.** Xác nhận Context và MDC không mất hoặc rò giữa các task.
9. **Kiểm soát dữ liệu.** Loại bỏ secrets/PII, giới hạn attributes và đặt retention phù hợp.
10. **Theo dõi pipeline.** Giám sát export failures, queue, dropped logs và khả năng mở trace từ log.

## 16. Những nhầm lẫn thường gặp

- **Đưa trace ID vào MDC là đã export OTLP Logs.** MDC chỉ cung cấp key-value cho logging framework; cần exporter/appender/bridge riêng.
- **Bật OTLP Logs thì console tự hiển thị trace ID.** Log pattern cần đọc MDC hoặc encoder có mapping tương ứng.
- **Trace ID trong Body giống trường TraceId của LogRecord.** Backend có thể cần parse Body; trường trace context chuẩn có ngữ nghĩa riêng.
- **MDC và OpenTelemetry Context là một object.** Chúng là hai cơ chế khác nhau và cần bridge/propagation.
- **MDC tự theo thread pool.** ThreadLocal có thể rò dữ liệu nếu không khôi phục sau task.
- **Có thể dùng MDC làm parent context cho span downstream.** Dùng OpenTelemetry Context propagation, không dùng chuỗi MDC làm nguồn chuẩn.
- **Java agent luôn tự export logs qua OTLP khi đã thêm trace ID vào MDC.** MDC instrumentation và Logback/Log4j OTLP appender là các capability riêng.
- **Cùng một log có thể gửi qua mọi appender mà không ảnh hưởng.** Nhiều đường thu thập có thể tạo duplicate.

## 17. Checklist tự đánh giá

- [ ] Tôi phân biệt được OTLP Logs export với MDC trace correlation.
- [ ] Tôi giải thích được LogRecord, LoggerProvider, processor và OTLP exporter.
- [ ] Tôi biết TraceId/SpanId/TraceFlags là trường context của LogRecord.
- [ ] Tôi cấu hình được Logback pattern để đọc MDC keys.
- [ ] Tôi biết Java agent MDC instrumentation phụ thuộc framework/version.
- [ ] Tôi khôi phục MDC sau request/task để tránh thread leakage.
- [ ] Tôi propagation OTel Context qua executor/reactive boundary.
- [ ] Tôi kiểm tra MDC có được mapping sang LogRecord đúng cách hay không.
- [ ] Tôi tránh export trùng qua appender và Collector.
- [ ] Tôi kiểm thử riêng MDC, OTLP export và end-to-end correlation.

## Kết luận

Export logs qua OTLP và đưa trace ID vào MDC là hai cơ chế bổ sung cho nhau. OTLP logging appender chuyển log event thành LogRecord có cấu trúc, gửi qua exporter và Collector đến backend; MDC instrumentation đưa trace ID/span ID vào log text hoặc JSON để người đọc và hệ thống logging hiện tại có thể tìm log theo trace. Muốn correlation có cấu trúc trong OpenTelemetry Logs, LogRecord cần mang TraceId/SpanId/TraceFlags thực sự; một chuỗi trong MDC hoặc Body không tự bảo đảm việc đó. Trong Java/Spring Boot, hãy chọn rõ OTLP logging appender cho export và Java agent hoặc MDC appender cho log correlation, propagation OTel Context qua async/reactive boundary và kiểm tra duplicate export. Khi hai pipeline được cấu hình và kiểm thử riêng, log có thể vừa dễ đọc trong ứng dụng vừa liên kết chính xác với trace trong backend.
