# Ngoại lệ, nội dung có cấu trúc và ánh xạ mức độ

Khi một thao tác thanh toán thất bại trong ứng dụng Java/Spring Boot, nhóm vận hành cần biết điều gì đã xảy ra, lỗi thuộc loại nào, request nào bị ảnh hưởng và mức độ nghiêm trọng ra sao. Một dòng log chỉ chứa chuỗi `Payment failed` không đủ để lọc theo loại lỗi hoặc liên kết với trace. Ngược lại, ghi toàn bộ exception, request và dữ liệu người dùng vào log có thể làm lộ thông tin nhạy cảm và tăng mạnh chi phí lưu trữ.

OpenTelemetry Logs cung cấp mô hình log record có cấu trúc. Mỗi record có thể mang timestamp, severity, body, attributes, Resource, instrumentation scope và trace context. Khi tích hợp với SLF4J, Logback hoặc Log4j, ứng dụng có thể tiếp tục dùng API logging quen thuộc trong khi bridge/appender chuyển record sang OpenTelemetry. Điều quan trọng là thống nhất cách ghi exception, cách biểu diễn nội dung và cách ánh xạ level thành severity.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, logs bổ sung góc nhìn sự kiện cho traces, metrics và logs có ngữ cảnh thống nhất. Span mô tả thời gian và quan hệ thực thi; log record mô tả sự kiện cụ thể; metrics tổng hợp số lượng và phân bố. Ba tín hiệu hỗ trợ nhau nhưng không nên ghi lặp cùng một thông tin một cách không cần thiết.

## 1. Log record trong OpenTelemetry gồm những gì?

Một OpenTelemetry LogRecord có các nhóm thông tin chính:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| Timestamp | Thời điểm sự kiện xảy ra trong ứng dụng | Thời điểm nhận lỗi từ payment gateway |
| Observed timestamp | Thời điểm SDK hoặc Collector quan sát record | Thời điểm log bridge nhận record |
| Severity text | Level gốc từ logging framework | `WARN`, `ERROR`, `FATAL` |
| Severity number | Mức độ chuẩn hóa để so sánh giữa framework | Dải `17–20` cho ERROR |
| Body | Nội dung chính của log | `Payment authorization failed` |
| Attributes | Các trường có cấu trúc để lọc và truy vấn | `error.type`, `payment.provider`, `app.operation.outcome` |
| Trace context | Trace ID, span ID và trace flags nếu có | Liên kết log với span hiện tại |
| Resource | Dịch vụ hoặc tiến trình phát log | `service.name=orders-api` |
| Instrumentation scope | Thư viện tạo log record | `com.example.orders.logging` |

Body thường chứa thông điệp ngắn, dễ đọc. Attributes chứa các trường có tên và kiểu dữ liệu ổn định để backend truy vấn. Resource và scope mô tả nguồn phát record, không phải nội dung của sự kiện.

## 2. Phân biệt log record với exception event trên span

Khi exception xảy ra trong một thao tác có tracing, có thể cần ghi thông tin ở hai nơi:

- **Exception event trên span:** ghi exception như một sự kiện trong thời gian thực thi của span. Nó giúp người đọc trace thấy exception xảy ra ở bước nào.
- **Log record:** ghi một sự kiện có severity, body và attributes để tìm kiếm trong hệ thống logs, kể cả khi người vận hành bắt đầu điều tra từ log thay vì trace.

Ví dụ, khi gọi payment gateway bị timeout, client span có thể gọi `recordException()` và đặt status `ERROR`; đồng thời ứng dụng phát một log record `ERROR` có `error.type`, tên provider và trace context. Hai tín hiệu phục vụ hai cách điều tra khác nhau.

Không nhất thiết phải ghi cùng một stack trace dài ở mọi lớp. Chọn nơi sở hữu exception, tránh log lại khi chỉ chuyển tiếp exception. Nếu một attempt thất bại nhưng fallback thành công, span attempt có thể mang `ERROR`, log có thể là `WARN` hoặc `ERROR` theo chính sách vận hành, còn span nghiệp vụ tổng thể vẫn có thể thành công. Severity của log và status của span trả lời hai câu hỏi khác nhau.

## 3. Ghi log có cấu trúc thay vì ghép chuỗi

Log có cấu trúc giúp backend lọc theo trường mà không phải phân tích lại một câu văn. Thay vì:

```java
logger.info("Order " + orderId + " created for " + channel);
```

hãy dùng placeholder và các trường có cấu trúc khi logging integration hỗ trợ:

```java
logger.atInfo()
        .addKeyValue("app.order.channel", channel)
        .addKeyValue("app.operation.outcome", "success")
        .log("Order created");
```

Hoặc dùng API logging có tham số để tránh tạo chuỗi không cần thiết:

```java
logger.info("Order created; channel={}", channel);
```

Ví dụ đầu tiên minh họa structured logging kiểu SLF4J fluent API. Khả năng giữ key-value pairs thành attributes phụ thuộc phiên bản SLF4J và appender đang dùng. Nếu appender chỉ nhận formatted message, các giá trị có thể bị chuyển vào body dưới dạng chuỗi; hãy kiểm tra log record sau khi export để xác nhận chúng vẫn là attributes có kiểu.

Quy tắc đặt trường:

- Dùng tên ổn định, có namespace như `app.order.channel` hoặc `payment.provider`.
- Giữ kiểu dữ liệu phù hợp: boolean cho cờ, số cho duration/count, string cho enum hoặc mã phân loại.
- Dùng tập giá trị nhỏ cho các trường thường dùng để lọc.
- Không đưa ID duy nhất vào trường được lập chỉ mục nếu không có nhu cầu rõ ràng.
- Không đặt token, cookie, mật khẩu, email hoặc nội dung thanh toán vào body/attributes.

## 4. Body và attributes có vai trò khác nhau

Body là nội dung chính mà người đọc nhìn thấy. Attributes cung cấp dữ liệu có cấu trúc. Ví dụ một log record thanh toán:

```json
{
  "body": "Payment authorization failed",
  "severity_text": "ERROR",
  "attributes": {
    "error.type": "PaymentTimeoutException",
    "payment.provider": "primary-gateway",
    "app.operation.outcome": "retrying",
    "retry.attempt": 2
  }
}
```

Body không nên là bản sao của toàn bộ attributes. Các trường dùng để truy vấn thường xuyên nên nằm trong attributes. Body có thể chứa thông điệp ngắn giải thích sự kiện; tránh đưa object lớn hoặc payload request vào body.

Khi log một object, hãy chọn các trường cần thiết và chuyển thành attributes rõ ràng. Không gọi `toString()` trên entity lớn hoặc object có thể chứa dữ liệu nhạy cảm.

## 5. Ánh xạ severity number và severity text

OpenTelemetry định nghĩa các dải SeverityNumber để chuẩn hóa level từ nhiều logging framework. `SeverityText` giữ lại level gốc mà framework cung cấp.

| Logging level thường gặp | Dải SeverityNumber | Ý nghĩa |
|---|---:|---|
| TRACE | 1–4 | Chi tiết rất nhỏ, thường dùng khi debug sâu |
| DEBUG | 5–8 | Thông tin phục vụ gỡ lỗi |
| INFO | 9–12 | Sự kiện thông thường của ứng dụng |
| WARN | 13–16 | Tình huống bất thường nhưng có thể tiếp tục |
| ERROR | 17–20 | Một thao tác hoặc sự kiện thất bại |
| FATAL | 21–24 | Lỗi nghiêm trọng có thể khiến tiến trình không thể tiếp tục |

Các mức cụ thể trong từng dải được dùng để giữ thứ tự tương đối hoặc phân biệt chi tiết hơn. Khi tích hợp logging framework, bridge thường ánh xạ level gốc sang dải tương ứng và giữ chuỗi level trong SeverityText. Ví dụ `WARN` được ánh xạ vào dải WARN, còn `ERROR` vào dải ERROR.

Không tự chuyển mọi exception thành `FATAL`. Một request lỗi hoặc một dependency timeout thường là `ERROR`; một lần retry có thể là `WARN`; lỗi không thể phục hồi khiến tiến trình không thể hoạt động mới có thể phù hợp với `FATAL` theo quy ước của ứng dụng.

## 6. Ánh xạ level từ SLF4J, Logback và Log4j

Các framework có tên level hơi khác nhau:

| Framework | Level gốc | Dải OpenTelemetry thường tương ứng |
|---|---|---|
| SLF4J | TRACE | TRACE `1–4` |
| SLF4J | DEBUG | DEBUG `5–8` |
| SLF4J | INFO | INFO `9–12` |
| SLF4J | WARN | WARN `13–16` |
| SLF4J | ERROR | ERROR `17–20` |
| Logback | TRACE/DEBUG/INFO/WARN/ERROR | Các dải tương ứng như trên |
| Log4j 2 | TRACE/DEBUG/INFO/WARN/ERROR | Các dải tương ứng như trên |
| Log4j 2 | FATAL | FATAL `21–24` |

Logback và Log4j 2 không nhất thiết có level FATAL giống nhau. Nếu ứng dụng dùng level tùy chỉnh hoặc level kế thừa, hãy kiểm tra mapping của bridge/appender. `OFF` thường có nghĩa tắt log, không phải một severity event; `ALL` là ngưỡng cho phép mọi level chứ không phải một record severity riêng.

Giữ `SeverityText` gốc để người vận hành có thể thấy level của framework, đồng thời dùng `SeverityNumber` để so sánh nhất quán giữa dịch vụ Java và các ngôn ngữ khác.

## 7. Ghi LogRecord bằng OpenTelemetry Logs API

Nếu ứng dụng muốn phát log trực tiếp qua OpenTelemetry Logs API, có thể lấy Logger từ Logs Bridge và tạo LogRecordBuilder. API cụ thể phụ thuộc phiên bản OpenTelemetry Java; ví dụ dưới đây thể hiện cách gắn context, severity, body và attributes:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

public final class PaymentTelemetry {
    private final Logger logger;

    public PaymentTelemetry(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
                .get("com.example.payments.logging", "1.0.0");
    }

    public void authorizationFailed(
            RuntimeException exception,
            String provider,
            int attempt) {
        logger.logRecordBuilder()
                .setContext(Context.current())
                .setSeverity(Severity.ERROR)
                .setSeverityText("ERROR")
                .setBody("Payment authorization failed")
                .setAttribute(
                        AttributeKey.stringKey("exception.type"),
                        exception.getClass().getName())
                .setAttribute(
                        AttributeKey.stringKey("payment.provider"),
                        provider)
                .setAttribute(
                        AttributeKey.longKey("retry.attempt"),
                        (long) attempt)
                .emit();
    }
}
```

Ví dụ đặt `Context.current()` vào log record để record mang trace/span context của thao tác hiện tại. `exception.type` mô tả loại exception; nếu cần `exception.message` hoặc `exception.stacktrace`, chỉ thêm sau khi đã lọc dữ liệu nhạy cảm và giới hạn kích thước. Tên phương thức hoặc overload có thể thay đổi theo phiên bản API; hãy căn chỉnh `opentelemetry-api`, SDK và Logs SDK bằng BOM tương thích.

Nếu ứng dụng đã dùng SLF4J/Logback với OpenTelemetry appender, thường không cần tạo cùng một log record lần nữa qua Logs API. Chọn một đường phát cho mỗi sự kiện để tránh duplicate logs.

## 8. Ghi exception đúng cách

Một exception có thể được biểu diễn trong log bằng các thuộc tính chuẩn như:

| Attribute | Ý nghĩa |
|---|---|
| `exception.type` | Tên loại exception |
| `exception.message` | Thông điệp exception đã được kiểm tra và làm sạch |
| `exception.stacktrace` | Stack trace đã lọc, nếu thực sự cần |

Ví dụ với SLF4J:

```java
try {
    paymentGateway.authorize(command);
} catch (PaymentTimeoutException exception) {
    logger.atWarn()
            .addKeyValue("payment.provider", providerName)
            .setCause(exception)
            .log("Payment provider timed out");
    throw exception;
}
```

Khi logging backend/appender nhận Throwable cuối cùng, nó có thể chuyển exception thành các trường có cấu trúc hoặc thêm stack trace vào log body/attributes tùy implementation. Kiểm tra record thực tế để biết mapping đang dùng; đừng giả định mọi appender đều tự tạo đúng `exception.*` fields.

Nếu ghi trực tiếp bằng Logs API, có thể trích loại lỗi và một thông điệp an toàn:

```java
logRecordBuilder
        .setAttribute(
                AttributeKey.stringKey("exception.type"),
                exception.getClass().getName())
        .setAttribute(
                AttributeKey.stringKey("exception.message"),
                sanitizeMessage(exception.getMessage()));
```

Chỉ ghi stack trace khi nó giúp điều tra và được phép theo chính sách dữ liệu. Stack trace có thể chứa tên lớp, đường dẫn nội bộ, câu SQL hoặc thông tin đầu vào. Không ghi nguyên văn exception message nếu nó chứa token, URL có query nhạy cảm, dữ liệu cá nhân hoặc payload.

## 9. Liên kết log với trace và span

Log record có thể mang TraceId, SpanId và TraceFlags lấy từ OpenTelemetry Context. Khi log được phát trong lúc span hiện tại đã được kích hoạt, Logs Bridge hoặc logging instrumentation có thể tự động gắn context tương ứng.

Ví dụ trong một service method:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    logger.info("Payment authorization started");
    paymentGateway.authorize(command);
    logger.info("Payment authorization completed");
} catch (RuntimeException exception) {
    logger.error("Payment authorization failed", exception);
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Khi logging integration hỗ trợ context correlation, các log record được phát trong Scope có thể chứa cùng trace ID và span ID. Backend có thể mở trace từ log hoặc lọc log theo trace. Nếu log được ghi trên thread khác, cần bảo đảm OpenTelemetry Context được propagate trước khi phát log; MDC có trace ID cũ không thay thế context thật.

Không tự tạo `trace_id` từ order ID hoặc request ID. Trace ID và span ID phải đến từ OpenTelemetry Context; request ID nghiệp vụ có thể là attribute riêng nếu cần và được phép.

## 10. Tích hợp SLF4J/Logback/Log4j với OpenTelemetry

Có hai hướng phổ biến:

1. **Logs API trực tiếp:** mã ứng dụng lấy OpenTelemetry Logger và tạo LogRecord. Cách này cho phép kiểm soát body, severity và attributes trực tiếp, nhưng yêu cầu ứng dụng chủ động gọi API.
2. **Bridge/appender từ logging framework:** ứng dụng tiếp tục gọi SLF4J/Logback/Log4j; appender hoặc bridge chuyển event sang OpenTelemetry Logs SDK/exporter. Cách này phù hợp khi đã có nhiều log statement trong codebase.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Application code] --> B[SLF4J / Logback / Log4j]
    B --> C[OTel appender or bridge]
    C --> D[OpenTelemetry Logs SDK]
    D --> E[OTLP log exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Logs backend]
```

Khi cấu hình bridge/appender:

- Chỉ chọn một appender chịu trách nhiệm export một log event sang OpenTelemetry.
- Tránh vòng lặp: appender gửi sang SLF4J logger khác rồi event quay lại appender ban đầu.
- Đặt level filter phù hợp để tránh gửi DEBUG/TRACE trong production nếu không cần.
- Kiểm tra throwable mapping, structured arguments và MDC mapping.
- Kiểm tra context correlation khi request chuyển thread hoặc chạy async.
- Xác nhận appender không đồng thời gửi cùng event qua một pipeline OTLP khác.

Không phải Java Agent nào cũng tự động chuyển toàn bộ logs framework thành OTLP log records. Một số instrumentation chỉ thêm trace context vào MDC hoặc hỗ trợ correlation; muốn export logs cần Logs SDK, appender/bridge hoặc logging integration tương ứng.

## 11. MDC và các trường correlation

MDC của SLF4J thường được dùng để thêm trace ID, span ID, request ID hoặc tenant vào log pattern. OpenTelemetry logging integration có thể đồng bộ trace context với MDC, nhưng MDC và OpenTelemetry Context là hai cơ chế khác nhau.

Nếu ứng dụng tự quản lý MDC:

- Chỉ thêm key thuộc quyền sở hữu của component.
- Khôi phục hoặc xóa key trong `finally` sau request/task.
- Không xóa toàn bộ MDC nếu component khác còn dùng key như request ID.
- Khi dùng thread pool, bảo đảm MDC được truyền và dọn ở từng task.
- Không dùng MDC làm nguồn duy nhất để tạo trace/span context.

Với Spring MVC hoặc WebFlux, ưu tiên integration tương thích với runtime. Với WebFlux/Reactor, ThreadLocal MDC có thể không tự theo subscription khi scheduler đổi thread; cần context propagation bridge và kiểm thử thực tế.

## 12. Ánh xạ severity nhất quán trong toàn hệ thống

Các dịch vụ có thể dùng nhiều framework và ngôn ngữ. Hãy thống nhất mapping để dashboard không hiểu `WARN` của một service thành `ERROR` của service khác.

Một quy ước vận hành mẫu:

| Tình huống | Severity gợi ý | Ví dụ |
|---|---|---|
| Bắt đầu/kết thúc thao tác bình thường | INFO hoặc DEBUG | Order created |
| Retry đang diễn ra sau lỗi tạm thời | WARN | Primary provider timeout, retrying |
| Một thao tác phụ thuộc thất bại và cần can thiệp | ERROR | Payment authorization failed |
| Tiến trình không thể tiếp tục hoạt động | FATAL | Startup failed due to invalid critical configuration |
| Dữ liệu chẩn đoán rất chi tiết | TRACE/DEBUG | Header đã lọc hoặc trạng thái nội bộ không nhạy cảm |

Severity phản ánh mức độ của sự kiện log, không nhất thiết là status của span hoặc response HTTP. Ví dụ retry thành công có thể được ghi WARN để cảnh báo phụ thuộc suy giảm, trong khi span nghiệp vụ tổng thể vẫn hoàn tất bình thường.

## 13. Export logs qua OTLP và Collector

Khi SDK/appender phát log record qua OTLP, Collector tiếp nhận trong pipeline `logs`. Pipeline logs độc lập với pipeline traces và metrics:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Đây là ví dụ pipeline tối thiểu. Môi trường thật cần TLS/xác thực, giới hạn tài nguyên và exporter phù hợp backend. Không dùng `tail_sampling` cho logs; processor đó dành cho traces. Có thể lọc hoặc transform log attributes bằng processor tương ứng nếu cần loại bỏ dữ liệu nhạy cảm hoặc chuẩn hóa trường.

Ở phía Java, exporter endpoint và protocol phải khớp receiver của Collector. Nếu dùng Java Agent hoặc SDK Autoconfigure, cấu hình logs exporter theo phiên bản đang dùng; nếu dùng SDK builder thủ công, cần cấu hình Logs SDK/provider và exporter tương ứng. Chỉ đặt `OTEL_LOGS_EXPORTER=otlp` không bảo đảm logback/slf4j đã được nối vào Logs SDK.

## 14. Tránh log trùng giữa framework và Logs API

Một lỗi phổ biến là cùng một exception được ghi qua SLF4J và tạo thêm một LogRecord thủ công. Nếu cả hai đường cùng export, backend nhận hai log record gần như giống nhau.

Hãy xác định nguồn phát cho mỗi sự kiện:

- Nếu codebase đã dùng SLF4J và appender OpenTelemetry, log bằng SLF4J; không phát thêm cùng record bằng Logs API.
- Nếu component phát log trực tiếp bằng Logs API, không cấu hình appender thứ hai để chuyển cùng event đó.
- Nếu muốn có log record nghiệp vụ riêng ngoài log framework, đặt body/attributes khác nhau và giải thích rõ mục đích.
- Tránh cấu hình appender đồng thời gửi tới console, file collector agent và OTLP nếu các tuyến sau đó hội tụ vào cùng backend mà không có deduplication policy.

Không dựa vào backend để khử trùng tự động. Nhiều hệ thống logs lưu hai bản ghi giống nhau như hai sự kiện độc lập vì chúng không có khóa idempotency chung.

## 15. Lọc và bảo vệ dữ liệu trong logs

Logs thường chứa nhiều nội dung tự do hơn metrics và traces, nên nguy cơ lộ dữ liệu cao. Trước khi export, xác định trường nào được phép ghi và trường nào phải loại bỏ hoặc che.

Không ghi:

- Password, access token, refresh token, API key, cookie hoặc session secret.
- Thông tin thẻ thanh toán hoặc dữ liệu định danh cá nhân không cần thiết.
- Toàn bộ request/response body nếu chưa phân loại và lọc.
- URL đầy đủ có query parameters nhạy cảm.
- SQL statement đã nội suy giá trị người dùng nếu có thể lộ dữ liệu.
- Baggage hoặc MDC chứa dữ liệu không được kiểm soát.

Ưu tiên mã lỗi, loại exception, tên provider, route template, outcome và các giá trị enum. Nếu cần lưu một định danh để điều tra, dùng ID giả danh hoặc correlation ID được phê duyệt, giới hạn quyền truy cập và thời gian lưu trữ.

Lọc tại nguồn trước khi ghi là lớp bảo vệ quan trọng. Collector có thể áp dụng thêm redaction/filter như lớp bảo vệ thứ hai, nhưng không nên gửi dữ liệu bí mật ra khỏi ứng dụng rồi mới trông chờ Collector loại bỏ.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy logs trong backend | Chưa có Logs SDK/appender hoặc logs exporter bị tắt | Kiểm tra logging integration và Collector logs pipeline |
| Log có message nhưng không có attributes | Appender chỉ chuyển formatted string | Kiểm tra structured arguments và LogRecord output |
| Mọi log đều có severity không đúng | Mapping level của bridge không phù hợp | So sánh SeverityText và SeverityNumber theo framework |
| Log không liên kết được với trace | Context không được kích hoạt hoặc không truyền qua thread | Kiểm tra trace/span context và async propagation |
| Một exception xuất hiện hai lần | SLF4J và Logs API cùng phát record | Kiểm tra appender và call site |
| Stack trace quá lớn | Ghi toàn bộ exception ở nhiều lớp | Chọn một nơi ghi và giới hạn nội dung |
| Logs có dữ liệu nhạy cảm | Body/attributes chứa request hoặc exception message nguyên bản | Lọc tại nguồn và bổ sung redaction ở Collector |
| Log từ request sau mang trace ID cũ | MDC/ThreadLocal không được cleanup | Kiểm tra Scope, MDC và thread-pool reuse |

## 17. Quy trình kiểm thử logging end-to-end

1. Tạo một request thành công và xác nhận log INFO có body, severity và Resource đúng.
2. Tạo một lỗi dependency có kiểm soát; xác nhận log record có severity phù hợp và exception attributes đã lọc.
3. Xác nhận span tương ứng có exception event/status theo kết quả của thao tác.
4. Kiểm tra trace ID/span ID trong log khớp với span đang active.
5. Thử một request retry/fallback thành công và xác nhận log WARN/ERROR không làm sai kết quả đầu cuối.
6. Kiểm tra mapping level từ TRACE, DEBUG, INFO, WARN, ERROR và FATAL nếu framework hỗ trợ.
7. Kiểm tra structured key-value vẫn là attributes có kiểu, không bị gộp toàn bộ vào body.
8. Xác nhận mỗi sự kiện chỉ được export một lần qua logging bridge/appender.
9. Gửi record qua Collector và xác nhận backend giữ Resource, scope, severity, body, attributes và trace context.
10. Kiểm tra log không chứa token, cookie, dữ liệu cá nhân hoặc payload nhạy cảm.

## 18. Checklist thiết kế logs cho Java/Spring Boot

- Chọn Logs API trực tiếp hoặc logging framework bridge/appender cho từng nguồn log.
- Dùng body ngắn, dễ đọc và attributes có cấu trúc để truy vấn.
- Giữ SeverityText gốc và ánh xạ SeverityNumber đúng dải.
- Phân biệt exception event trên span với log record.
- Ghi exception ở nơi chịu trách nhiệm, tránh lặp stack trace qua nhiều lớp.
- Gắn OpenTelemetry Context để log liên kết với trace/span hiện tại.
- Bảo đảm context và MDC được propagate/cleanup qua executor, `@Async` và Reactor.
- Không để SLF4J/appender và Logs API export cùng một sự kiện hai lần.
- Lọc dữ liệu nhạy cảm trước khi ghi và giới hạn kích thước body/stack trace.
- Kiểm tra OTLP logs pipeline và backend giữ đúng metadata.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, log record có cấu trúc giúp tìm kiếm sự kiện; exception event trên span đặt lỗi vào đúng vị trí của trace; severity thống nhất giúp so sánh mức độ giữa các framework. Khi logging bridge giữ được OpenTelemetry Context và pipeline chỉ export một bản ghi cho mỗi sự kiện, logs có thể mở ra đúng trace để điều tra mà vẫn kiểm soát được cardinality, chi phí và dữ liệu nhạy cảm.
