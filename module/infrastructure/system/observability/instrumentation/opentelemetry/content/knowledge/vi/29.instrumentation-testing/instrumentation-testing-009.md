# Kiểm tra log bridge, mức độ và thông tin liên kết

Trong ứng dụng Java/Spring Boot, log thường được tạo qua SLF4J và một logging backend như Logback hoặc Log4j2. OpenTelemetry Logs dùng một data model riêng để chuyển log records qua SDK và exporter đến Collector/backend. Log bridge hoặc appender kết nối hai thế giới này. Nếu bridge không được cài đúng, log có thể không xuất hiện; nếu hai bridge cùng thu một record hoặc cùng một log được gửi qua OTLP và scrape từ stdout, backend có thể nhận bản trùng.

Kiểm thử log integration cần xác nhận bốn điều: log đi qua đúng bridge; severity được ánh xạ đúng; record có body, Resource và attributes mong đợi; Trace ID/Span ID được gắn khi log phát ra trong context của span. Đồng thời phải kiểm tra filter, async context, duplicate paths và nguy cơ log chứa dữ liệu nhạy cảm.

## 1. Hiểu đường đi từ logging framework đến OpenTelemetry Logs

SLF4J là logging facade: ứng dụng gọi `logger.info(...)`, còn Logback hoặc Log4j2 thường là backend thực thi. OpenTelemetry Logs SDK nhận log records thông qua Logs API hoặc bridge/appender dành cho logging backend.

```mermaid
flowchart LR
    A[Application code: SLF4J] --> B[Logback / Log4j2 backend]
    B --> C[OpenTelemetry appender / bridge]
    C --> D[OpenTelemetry LoggerProvider]
    D --> E[OTLP Logs exporter]
    E --> F[Collector OTLP receiver]
    F --> G[Logs pipeline]
    G --> H[Log backend]
```

Một ứng dụng có thể chọn bridge phù hợp với backend đang chạy. Ví dụ, Logback appender chuyển events từ Logback sang OpenTelemetry Logs; Log4j2 có appender/module riêng; Java Util Logging (JUL) có bridge tương ứng. Tên artifact, package, class và cách kết nối `OpenTelemetry` instance phụ thuộc phiên bản instrumentation. Chỉ cài bridge cho logging backend thực tế, không cài đồng thời nhiều bridge cho cùng một event stream.

Không nhầm SLF4J với backend: thêm SLF4J API không tự tạo OTLP log exporter. Cũng không nhầm bridge sang OpenTelemetry với bridge giữa các logging framework, ví dụ Log4j-to-SLF4J hoặc JUL-to-SLF4J. Bridge giữa logging framework giải quyết việc chuyển log đến backend; OTel appender/bridge mới đưa record vào OpenTelemetry Logs pipeline.

## 2. Chọn một đường xuất log rõ ràng

Có hai mẫu thường gặp:

| Mẫu | Đường đi | Khi phù hợp |
|---|---|---|
| Direct OTel Logs | Logback/Log4j2 → OTel appender → OTLP → Collector | Cần log records có trace context, severity và attributes có cấu trúc |
| stdout/file collection | Logback/Log4j2 → console JSON → node/Collector filelog receiver | Nền tảng đã thu stdout/container logs và có parser/schema chuẩn |

Hai đường có thể cùng tồn tại nếu có chủ đích, nhưng nếu cùng một log event được gửi qua OTel appender và đồng thời ghi ra stdout rồi Collector đọc lại bằng `filelog`, backend có thể nhận hai bản. Hãy chọn nguồn chuẩn cho mỗi log stream hoặc gắn source metadata và route đến hai destination khác nhau.

Ví dụ đường Direct OTel Logs trong Collector:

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

exporters:
  otlp/log-backend:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/log-backend]
```

Đây là pipeline minh họa. `tls.insecure: true` chỉ dùng cho môi trường thử nghiệm hoặc mạng được kiểm soát; production cần TLS và xác thực phù hợp. Collector binary phải có OTLP receiver và OTLP exporter hỗ trợ logs trong version đang chạy.

## 3. Các trường quan trọng của OpenTelemetry LogRecord

Một LogRecord có nhiều trường ngoài message text. Khi kiểm thử bridge, nên xác nhận:

| Trường | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| Timestamp | Thời điểm sự kiện xảy ra theo nguồn log | Có được giữ đúng và không bị đổi sang thời điểm ingest không? |
| ObservedTimestamp | Thời điểm OpenTelemetry quan sát record | Có hợp lý so với timestamp nguồn không? |
| SeverityText | Mức log dạng text từ backend, ví dụ `WARN` hoặc `ERROR` | Có giữ đúng tên level gốc không? |
| SeverityNumber | Mức độ chuẩn hóa theo OpenTelemetry | Có nằm đúng severity range không? |
| Body | Nội dung log | Có giữ message và kiểu dữ liệu phù hợp không? |
| Attributes | Trường bổ sung của event, logger, thread hoặc exception | Có đủ field cần thiết và không chứa secret không? |
| TraceId / SpanId / TraceFlags | Context tracing liên quan đến log | Có hiện diện khi span đang active không? |
| Resource | Service/process/container tạo log | Có `service.name`, environment và instance identity đúng không? |
| Instrumentation Scope | Thư viện/bridge tạo LogRecord | Có thể nhận diện bridge và version không? |

Một log record có thể tồn tại mà không có Trace ID/Span ID, ví dụ log lúc ứng dụng khởi động trước khi có request hoặc log từ một background task không gắn trace. Không nên coi mọi log thiếu trace context là lỗi; cần phân biệt log trong request context với log độc lập.

## 4. Kiểm tra ánh xạ severity

OpenTelemetry chuẩn hóa severity thành các dải số. Bridge thường giữ `SeverityText` theo tên level của backend và ánh xạ sang `SeverityNumber` tương ứng.

| Logging level thường gặp | OpenTelemetry SeverityNumber | Nhóm |
|---|---:|---|
| TRACE | 1–4 | TRACE |
| DEBUG | 5–8 | DEBUG |
| INFO | 9–12 | INFO |
| WARN / WARNING | 13–16 | WARN |
| ERROR | 17–20 | ERROR |
| FATAL | 21–24 | FATAL |

Các giá trị cụ thể trong mỗi dải có thể phụ thuộc mapping của bridge; không giả định mọi framework dùng cùng một số cho cùng level. Kiểm thử cả `SeverityText` lẫn `SeverityNumber`, không chỉ nhìn màu hoặc nhãn hiển thị trong UI backend.

Lưu ý: logging level `TRACE` là mức log rất chi tiết, không phải Trace signal của OpenTelemetry. Hai khái niệm có tên giống nhau nhưng hoàn toàn khác mục đích.

## 5. Kiểm tra threshold và filter của logging backend

Một log record có thể bị loại trước khi tới OTel appender vì logger level hoặc appender filter. Ví dụ root logger đặt `INFO` thì các event `DEBUG` và `TRACE` có thể không được tạo/forward, dù OTel Collector đang hoạt động bình thường.

Kiểm tra các lớp:

- Level trên logger cụ thể và root logger.
- Additivity/inheritance của logger trong Logback hoặc Log4j2.
- Filter trên appender và filter theo marker/package.
- Async appender queue và discard policy.
- Mức severity tối thiểu ở bridge/appender nếu có cấu hình riêng.
- Collector filter processor hoặc backend ingestion policy.

Để chẩn đoán log bị thiếu, tạm thời dùng một logger test riêng và phát một event ở từng mức TRACE, DEBUG, INFO, WARN, ERROR. Kiểm tra record ở điểm capture gần backend nhất có thể, rồi lần ngược qua appender và Collector. Không bật TRACE/DEBUG toàn production chỉ để thử bridge vì có thể tạo lượng log lớn và lộ dữ liệu.

## 6. Cấu hình Logback appender cho OpenTelemetry

Với Logback, có thể dùng OpenTelemetry Logback appender tương thích với phiên bản Logback đang dùng. Artifact và class name được phát hành theo dòng phiên bản instrumentation; ví dụ class thường gặp trong module Logback appender là:

```xml
<appender name="OTEL"
          class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender">
</appender>

<root level="INFO">
    <appender-ref ref="CONSOLE" />
    <appender-ref ref="OTEL" />
</root>
```

Đây là ví dụ cấu trúc, không phải cấu hình đầy đủ cho mọi version. Cần thêm dependency đúng phiên bản và kết nối appender với `OpenTelemetry` instance theo hướng dẫn của module đang dùng. Không giả định XML tự tạo SDK, LoggerProvider hoặc OTLP exporter. Nếu Java agent đã tự cài bridge/appender cho logging backend, tránh thêm appender thứ hai cho cùng events.

Với Log4j2, dùng appender/module dành riêng cho đúng dòng Log4j2; không copy class name của Logback. Xác nhận backend thực sự được nạp trong runtime vì Spring Boot có thể dùng Logback mặc định, còn dependency khác có thể thay backend.

## 7. Kiểm thử SDK Logs API bằng InMemoryLogRecordExporter

Unit test có thể tạo một LoggerProvider độc lập và dùng exporter trong bộ nhớ để kiểm tra record mà không cần Collector hoặc backend thật. OpenTelemetry Java SDK testing cung cấp `InMemoryLogRecordExporter` ở các phiên bản có hỗ trợ Logs testing API.

Ví dụ:

```java
// Test scope: io.opentelemetry:opentelemetry-sdk-testing
// Align this dependency with the OpenTelemetry SDK version used by the application.
import static org.assertj.core.api.Assertions.assertThat;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.SimpleLogRecordProcessor;
import io.opentelemetry.sdk.logs.data.LogRecordData;
import io.opentelemetry.sdk.testing.exporter.InMemoryLogRecordExporter;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;

class OTelLogRecordTest {
    @Test
    void logInsideSpanCarriesTraceAndSpanContext() {
        InMemoryLogRecordExporter logExporter = InMemoryLogRecordExporter.create();
        InMemorySpanExporter spanExporter = InMemorySpanExporter.create();

        Resource resource = Resource.create(io.opentelemetry.api.common.Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-test"));
        SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
                .setResource(resource)
                .addLogRecordProcessor(SimpleLogRecordProcessor.create(logExporter))
                .build();
        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
                .setResource(resource)
                .addSpanProcessor(SimpleSpanProcessor.create(spanExporter))
                .build();

        OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
                .setLoggerProvider(loggerProvider)
                .setTracerProvider(tracerProvider)
                .build();

        Logger logger = openTelemetry.getLogsBridge().get("checkout-test");
        Tracer tracer = openTelemetry.getTracer("checkout-test");
        Span span = tracer.spanBuilder("POST /orders").startSpan();

        try (Scope scope = span.makeCurrent()) {
            logger.logRecordBuilder()
                    .setContext(Context.current())
                    .setSeverity(Severity.INFO)
                    .setSeverityText("INFO")
                    .setBody("Order accepted")
                    .setAttribute(AttributeKey.stringKey("order.id"), "ORD-1001")
                    .emit();
        } finally {
            span.end();
        }

        assertThat(logExporter.getFinishedLogRecordItems()).hasSize(1);
        assertThat(spanExporter.getFinishedSpanItems()).hasSize(1);

        LogRecordData record = logExporter.getFinishedLogRecordItems().get(0);
        assertThat(record.getSeverity()).isEqualTo(Severity.INFO);
        assertThat(record.getSeverityText()).isEqualTo("INFO");
        assertThat(record.getAttributes().get(AttributeKey.stringKey("order.id")))
                .isEqualTo("ORD-1001");
        assertThat(record.getSpanContext().getTraceId())
                .isEqualTo(span.getSpanContext().getTraceId());
        assertThat(record.getSpanContext().getSpanId())
                .isEqualTo(span.getSpanContext().getSpanId());
        assertThat(record.getResource().getAttributes()
                .get(AttributeKey.stringKey("service.name")))
                .isEqualTo("checkout-test");

        openTelemetry.close();
    }
}
```

Ví dụ minh họa cách dựng pipeline kiểm thử. API Logs SDK, testing exporter và getter của record có thể thay đổi theo phiên bản OpenTelemetry Java; đồng bộ các module SDK/testing cùng release line và xác nhận tên method trong version dự án. Trong test thực tế, lấy record đã export rồi assert `SeverityText`, `SeverityNumber`, `Body`, attributes, Resource và SpanContext. Luôn đóng provider/exporter sau test để tránh thread hoặc state rò rỉ giữa các test.

## 8. Kiểm thử Trace ID và Span ID trên log

Một trong những giá trị quan trọng nhất của OTel log bridge là liên kết log với trace đang active. Kiểm tra hai trường hợp đối lập:

1. Log phát trong scope của một span: LogRecord cần mang Trace ID, Span ID và TraceFlags tương ứng nếu bridge hỗ trợ context correlation.
2. Log phát ngoài span: record không được gán nhầm Trace ID/Span ID từ request trước đó.

Ví dụ kiểm tra thủ công:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

Logger slf4jLogger = LoggerFactory.getLogger(OrderService.class);
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    slf4jLogger.info("Payment authorized");
}
finally {
    span.end();
}
```

Với logging facade/backend, cách bridge lấy current context tùy integration. Một số appender đọc OpenTelemetry Context trực tiếp; một số cấu hình logging còn bổ sung `trace_id` và `span_id` vào MDC để format JSON/console. Không coi MDC là nguồn duy nhất của OTel LogRecord context: MDC fields và `LogRecord.TraceId/SpanId` là hai cơ chế riêng, cần test riêng nếu hệ thống dùng cả hai.

Kiểm tra:

- Trace ID đúng 32 ký tự hex và Span ID đúng 16 ký tự hex khi được xuất dưới dạng text.
- Trace ID/Span ID trên log khớp với span đã active trong test.
- TraceFlags phản ánh sampled state của context.
- Log ngoài context không kế thừa ID cũ sau khi request kết thúc.
- Context được giữ qua executor/reactive callback nếu integration hỗ trợ propagation.

## 9. Kiểm thử severity mapping và threshold

Tạo test matrix cho từng level mà ứng dụng sử dụng:

| Log call | Backend level mong đợi | OTel SeverityText mong đợi | OTel SeverityNumber range |
|---|---|---|---:|
| `logger.trace(...)` | TRACE | TRACE | 1–4 |
| `logger.debug(...)` | DEBUG | DEBUG | 5–8 |
| `logger.info(...)` | INFO | INFO | 9–12 |
| `logger.warn(...)` | WARN | WARN | 13–16 |
| `logger.error(...)` | ERROR | ERROR | 17–20 |

Nếu dùng Log4j2 FATAL hoặc JUL SEVERE, thêm test cho mapping riêng của backend. Assert cả log được xuất và log bị loại theo threshold. Ví dụ root level INFO phải không xuất TRACE/DEBUG, nhưng vẫn xuất INFO/WARN/ERROR nếu appender và Collector không filter thêm.

Đừng chỉ assert chuỗi `INFO` trong body. SeverityText và SeverityNumber nằm ở field riêng của LogRecord; backend có thể hiển thị label khác tùy mapping.

## 10. Kiểm thử Resource và attributes

Log bridge nên giữ Resource của service phát log, ví dụ:

- `service.name`
- `service.version`
- `deployment.environment.name`
- `service.instance.id` nếu có cấu hình

Các trường này giúp phân biệt log từ nhiều instance và môi trường. Không đưa request-specific values vào Resource vì Resource mô tả nguồn phát, không phải một event cụ thể.

Kiểm tra attributes theo schema logging của ứng dụng:

- Logger name và thread name nếu bridge cung cấp.
- Exception type/message/stack trace theo chính sách.
- Event attributes có kiểu dữ liệu đúng.
- MDC fields chỉ chứa key đã được duyệt.
- Không có `Authorization`, cookie, password, API key hoặc payload nhạy cảm.

Body có thể là chuỗi hoặc một giá trị có cấu trúc tùy Logs API và bridge. Tránh serialize toàn bộ object request vào body; ưu tiên thông tin có ích cho chẩn đoán và đã được làm sạch.

## 11. Kiểm thử MDC và structured logging

Nhiều ứng dụng Spring Boot dùng MDC để gắn thông tin vào log pattern, ví dụ request ID, trace ID hoặc tenant label. MDC thường gắn với thread; khi chuyển sang executor hoặc reactive scheduler, giá trị có thể không được truyền hoặc bị rò sang tác vụ tiếp theo nếu integration không quản lý đúng.

Kiểm thử:

- MDC được set trong request A và không xuất hiện trong request B.
- Context được propagate qua `@Async`, `CompletableFuture`, executor hoặc Reactor theo cơ chế đang dùng.
- MDC được clear/restore khi scope kết thúc.
- Log bridge không tự copy tất cả MDC keys vào attributes nếu chưa có allowlist.
- JSON encoder giữ kiểu dữ liệu và field names thống nhất.

Trace correlation của OpenTelemetry nên dựa trên Context propagation. MDC là lớp hỗ trợ format log cho con người hoặc hệ thống JSON; không thay thế W3C Trace Context.

## 12. Kiểm thử async và reactive context

Một log trong HTTP request có thể phát ra từ thread khác sau khi request chuyển qua executor hoặc Reactor. Nếu context propagation bị mất, log vẫn xuất hiện nhưng không có Trace ID/Span ID, hoặc gắn nhầm context.

Tạo test có các bước:

1. Bắt đầu một server span hoặc span trong test.
2. Chuyển công việc sang executor/reactive pipeline thật mà ứng dụng sử dụng.
3. Phát một log trong callback.
4. Chờ tác vụ hoàn thành và thu record từ exporter test.
5. Assert Trace ID/Span ID đúng với span cha hoặc span hiện hành theo thiết kế.
6. Phát log tiếp theo ngoài context và xác nhận không có ID cũ.

Không dùng `ThreadLocal` tự quản lý để vá propagation nếu OpenTelemetry Context/ContextStorage hoặc framework instrumentation đã cung cấp cơ chế phù hợp. Kiểm thử trên đúng loại executor/reactive integration trong production; test một `Runnable` đồng bộ không chứng minh async context hoạt động.

## 13. Kiểm tra duplicate log và vòng lặp bridge

Log có thể bị nhân đôi khi:

- Cùng event được gắn vào hai OTel appenders.
- Java agent tự cấu hình bridge và ứng dụng lại thêm appender thủ công.
- Logback/Log4j2 additivity làm event đi qua appender ở logger con và root ngoài dự kiến.
- Cùng log được export trực tiếp qua OTLP và thu lại từ stdout/filelog.
- Collector nhận cùng record từ hai receiver/pipeline rồi export đến cùng backend.
- Retry/replay tạo bản nhận lại ở tầng downstream.

Vòng lặp có thể xảy ra nếu log nội bộ của exporter/bridge lại bị chính appender thu và gửi qua exporter đó. Khi export lỗi, bridge log lỗi qua backend logging, appender lại export log lỗi, rồi tiếp tục lặp.

Để phát hiện:

1. Phát đúng một log test có marker duy nhất như `bridge-test-<uuid>`.
2. Kiểm tra số record ở appender capture, Collector receiver và backend.
3. So sánh timestamp, body, Trace ID, Resource và instrumentation scope.
4. Tạm tắt từng đường ingest (OTLP appender, stdout/filelog, Collector pipeline) trong staging để tìm đường tạo bản thứ hai.
5. Kiểm tra logger của OTel SDK/exporter và cấu hình filter để ngăn recursion.

Không dùng một marker động làm metric label. Marker chỉ phục vụ test log và cần được loại khỏi production telemetry.

## 14. Kiểm thử end-to-end với Spring Boot

`@SpringBootTest` có thể khởi động application context và gửi một request thật đến controller. Test nên kiểm tra log phát ra trong request context, không chỉ gọi logger trực tiếp.

Ví dụ cấu trúc test:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderLoggingIntegrationTest {
    @Autowired TestRestTemplate http;

    @Test
    void requestLogIsCorrelated() {
        ResponseEntity<String> response = http.getForEntity("/test/log-order", String.class);
        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();

        // Đọc LogRecords từ test exporter/capture appender.
        // Assert body, severity, service.name và trace/span context.
    }
}
```

Để test bridge thật, cấu hình test application dùng đúng logging backend và OTel appender/agent integration như production. Có thể dùng profile test với in-memory exporter hoặc capture appender; tránh gửi test logs vào backend production. Nếu dùng Java agent, chạy test forked JVM với đúng `-javaagent` và property cần kiểm tra, vì agent instrumentation không thể được mô phỏng đầy đủ chỉ bằng unit test trong cùng JVM đã khởi động.

## 15. Kiểm tra log ở Collector

Sau khi test bridge thành công ở SDK/appender, kiểm tra Collector nhận và chuyển record:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    logs:
      receivers: [otlp]
      exporters: [debug]
```

Debug exporter hữu ích trong môi trường kiểm thử để quan sát severity, body, attributes, Resource và trace context. Không để verbosity cao lâu dài trong production vì log output có thể chứa dữ liệu nhạy cảm và tạo thêm volume lớn. Nếu pipeline dùng processor filter/transform, kiểm tra cả trước và sau processor để biết record bị thay đổi hoặc drop ở đâu.

## 16. Ma trận test nên có

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Bridge wiring | Một event qua Logback/Log4j2 appender | Một OTel LogRecord được tạo |
| Severity | TRACE/DEBUG/INFO/WARN/ERROR | SeverityText và SeverityNumber đúng mapping; threshold hoạt động |
| Body | Message thường và structured event | Body/attributes giữ đúng schema |
| Trace correlation | Log trong active span | TraceId/SpanId/TraceFlags khớp context |
| No context | Log ngoài span | Không có ID cũ hoặc context giả |
| Resource | Nhiều service/instance | `service.name` và instance identity đúng |
| MDC | Request A và request B | Không rò MDC giữa request; chỉ key allowlist được xuất |
| Async | Executor/Reactor callback | Context được giữ hoặc mất theo policy có chủ đích, không gắn nhầm |
| Exception | Error log có throwable | Exception fields có ích và không lộ secret |
| Filtering | Root/appender/Collector threshold | Record được giữ/loại đúng policy |
| Duplicate | OTel appender và stdout/filelog cùng bật | Phát hiện và loại đường ingest không chủ ý |
| Recursion | Exporter/bridge phát log lỗi | Không tạo vòng lặp vô hạn |
| Shutdown | Ứng dụng dừng có flush | Record đã enqueue được flush trong timeout thiết kế |

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có log trong backend | Chưa cài bridge/appender, sai backend hoặc exporter chưa cấu hình | Kiểm tra runtime backend, appender status và OTLP exporter |
| Log có ở console nhưng không có trong OTel | Chỉ có console appender hoặc threshold/filter chặn OTel appender | Kiểm tra appender refs, logger level và bridge wiring |
| Log bị gửi hai lần | Hai appender, agent + manual bridge, stdout/filelog + OTLP hoặc Collector fan-out | Dùng marker test và lần theo từng ingest path |
| Severity luôn INFO | Mapping bridge sai hoặc backend chỉ hiển thị nhãn đơn giản | Kiểm tra SeverityText/SeverityNumber trong LogRecord |
| Log không có Trace ID/Span ID | Log phát ngoài active context hoặc bridge không đọc Context | Test trong span scope, kiểm tra context propagation và bridge support |
| Trace ID có trong MDC nhưng không có trong LogRecord | MDC integration và OTel LogContext là hai đường riêng | Kiểm tra bridge context correlation; assert LogRecord SpanContext |
| Async logs mất correlation | Context không propagate qua executor/reactive scheduler | Kiểm tra instrumentation/context wrapping của framework |
| MDC của request trước xuất hiện ở request sau | MDC không được clear/restore | Kiểm tra finally/scope cleanup và async appender behavior |
| Log biến mất khi shutdown | Async appender/SDK queue chưa flush | Kiểm tra shutdown hook, forceFlush và grace period |
| Exporter lỗi tạo log vô hạn | Bridge bắt log nội bộ của chính exporter | Exclude/filter logger nội bộ và tránh recursive error reporting |
| Resource sai hoặc trống | SDK provider/agent dùng Resource khác với ứng dụng mong đợi | Kiểm tra `service.name`, environment và provider configuration |

## Checklist triển khai

- [ ] Xác định SLF4J facade và logging backend thực tế của Spring Boot runtime.
- [ ] Chọn đúng một OTel bridge/appender cho backend và version tương ứng.
- [ ] Kiểm tra Java agent/starter không tự cài bridge trùng với appender thủ công.
- [ ] Chọn một đường xuất log chuẩn: direct OTLP hoặc stdout/filelog, hoặc phân biệt rõ hai destination.
- [ ] Kiểm thử TRACE/DEBUG/INFO/WARN/ERROR và SeverityText/SeverityNumber.
- [ ] Kiểm tra logger threshold, additivity và appender filters.
- [ ] Assert body, Resource, attributes, exception và instrumentation scope.
- [ ] Assert Trace ID/Span ID/TraceFlags trong active span và absence khi không có context.
- [ ] Kiểm thử MDC và async/reactive context riêng với OTel LogRecord context.
- [ ] Phát marker duy nhất để phát hiện duplicate và bridge recursion.
- [ ] Kiểm tra Collector logs pipeline trước/sau processors và backend ingest.
- [ ] Redact token, cookie, password, PII và payload nhạy cảm.
- [ ] Flush/close provider và async appender trong shutdown timeout.

Log bridge chỉ đáng tin cậy khi record đi đúng một đường, severity được ánh xạ đúng và context được giữ đúng thời điểm. Hãy kiểm tra LogRecord ở mức SDK trước, sau đó kiểm tra Collector và backend; so sánh SeverityText/SeverityNumber, Resource, attributes và TraceId/SpanId thay vì chỉ nhìn dòng message. Với Java/Spring Boot, cần kiểm kê logging backend, agent/starter/appender và stdout collection để loại bridge trùng, giữ log correlation qua async boundary và tránh vòng lặp khi exporter gặp lỗi.
