# Vai trò Log Bridge API và lý do ứng dụng tiếp tục dùng framework ghi log

Ứng dụng Java/Spring Boot thường đã có một hệ thống ghi log trước khi tích hợp OpenTelemetry. Code có thể dùng SLF4J, còn Logback hoặc Log4j2 đảm nhiệm việc lọc mức log, định dạng thông điệp, ghi console/file, xoay vòng file và xử lý bất đồng bộ. Khi bổ sung OpenTelemetry, không cần viết lại mọi lệnh ghi log sang một API mới.

**OpenTelemetry Logs Bridge API** cung cấp giao diện để logging library hoặc integration chuyển log event từ framework hiện có thành OpenTelemetry LogRecord. Một appender, handler hoặc adapter nhận log event, ánh xạ các trường cần thiết và gửi record qua Logs Bridge API đến OpenTelemetry SDK. Ứng dụng tiếp tục dùng framework ghi log; OpenTelemetry cung cấp mô hình dữ liệu chuẩn, liên kết với trace context và pipeline export thống nhất.

## 1. Các lớp trong hệ thống logging Java

Cần phân biệt ba vai trò thường cùng xuất hiện trong một ứng dụng:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Logging facade/API | API mà code ứng dụng gọi để ghi log | SLF4J |
| Logging implementation/framework | Thực thi logger, level, filter, formatter và appender | Logback, Log4j2, JUL |
| OpenTelemetry Logs Bridge | Chuyển log event của framework thành OpenTelemetry LogRecord | Appender, Handler hoặc adapter tích hợp với Logs Bridge API |

Trong Spring Boot, ứng dụng thường gọi logger qua SLF4J:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class OrderService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    public void confirmOrder(String orderId) {
        log.info("Order confirmation started: orderId={}", orderId);
        // Xử lý nghiệp vụ
    }
}
~~~

Lệnh ghi log đi qua SLF4J và logging implementation được cấu hình trong ứng dụng. Nếu Logback là implementation, Logback tạo event rồi chuyển event đến các appender đã đăng ký. Một appender tích hợp OpenTelemetry có thể nhận event đó và chuyển nó vào Logs Bridge API.

Như vậy, code nghiệp vụ vẫn dùng logger quen thuộc. Phần tích hợp OpenTelemetry nằm ở lớp kết nối giữa framework và pipeline telemetry.

## 2. Logs Bridge API làm nhiệm vụ gì?

Logs Bridge API là giao diện OpenTelemetry dành cho việc kết nối logging library với mô hình Logs của OpenTelemetry. Nó cho phép integration chuyển thông tin của log event thành log record chuẩn hóa mà không cần phụ thuộc trực tiếp vào một exporter cụ thể.

Một bridge integration thường thực hiện các bước:

1. Nhận log event từ framework như Logback, Log4j2 hoặc JUL.
2. Đọc timestamp, severity, message, logger name và metadata của event.
3. Ánh xạ các trường sang OpenTelemetry LogRecord.
4. Bổ sung trace context nếu có current span.
5. Bổ sung Resource và instrumentation scope do OpenTelemetry SDK quản lý.
6. Gửi record đến LoggerProvider của OpenTelemetry.
7. SDK chuyển record qua LogRecordProcessor và exporter.

~~~mermaid
flowchart TD
    A["Application code"] --> B["SLF4J / logging API"]
    B --> C["Logback / Log4j2 / JUL"]
    C --> D["Appender / Handler / Bridge"]
    D --> E["OpenTelemetry Logs Bridge API"]
    E --> F["LoggerProvider / Logs SDK"]
    F --> G["LogRecordProcessor"]
    G --> H["OTLP LogRecordExporter"]
    H --> I["OpenTelemetry Collector"]
    I --> J["Logs backend"]
~~~

Bridge là lớp chuyển đổi giữa hai mô hình logging. Nó giúp framework event đi vào pipeline OpenTelemetry mà không buộc code ứng dụng tự quản lý OTLP, network connection hoặc exporter lifecycle.

Logs Bridge API cũng không phải một logging framework hoàn chỉnh. Nó không thay thế hệ thống logger đang cung cấp level, filter, logger hierarchy, appender và chính sách ghi file cho ứng dụng.

## 3. Phân biệt Logs API, Logs Bridge API và Logs SDK

Ba thành phần này có liên quan nhưng có mục đích khác nhau:

| Thành phần | Đối tượng sử dụng chính | Nhiệm vụ |
|---|---|---|
| OpenTelemetry Logs API / Bridge API | Instrumentation và đặc biệt là tác giả logging library hoặc integration | Cung cấp LoggerProvider, Logger và LogRecordBuilder để tạo log record; bridge dùng các giao diện này để chuyển event của framework |
| OpenTelemetry Logs SDK | Thành phần triển khai trong ứng dụng | Quản lý processor, Resource, cấu hình và việc export log record |

Logs Bridge API là cách dùng Logs API dành cho logging library và integration. Đây không phải một SDK độc lập hay một pipeline export thứ hai. Trong Java, bridge integration truy cập LoggerProvider qua phương thức OpenTelemetry.getLogsBridge(), lấy Logger và tạo LogRecordBuilder để phát record.

Ví dụ minh họa phần chuyển đổi bên trong một bridge:

~~~java
io.opentelemetry.api.logs.Logger otelLogger =
    openTelemetry.getLogsBridge().get("logback-bridge");

otelLogger.logRecordBuilder()
    .setBody("Order confirmation started")
    .setSeverity(Severity.INFO)
    .setSeverityText("INFO")
    .setAttribute(
        AttributeKey.stringKey("logger.name"),
        "com.example.orders.OrderService"
    )
    .emit();
~~~

Đây là cách một integration có thể gửi record vào Logs API. Code nghiệp vụ thông thường vẫn có thể gọi SLF4J như ví dụ trước. Appender hoặc adapter chịu trách nhiệm chuyển event sang Logs API.

Tên instrumentation scope như logback-bridge giúp nhận diện thành phần tạo record. Trong implementation thực tế, scope name và metadata nên được đặt theo integration và phiên bản của nó.

## 4. Vì sao ứng dụng tiếp tục dùng framework ghi log?

Framework ghi log đã giải quyết nhiều vấn đề vận hành mà một API telemetry không có mục tiêu thay thế.

### 4.1. Giữ API quen thuộc trong code

Các thư viện và service đã dùng SLF4J, Log4j2 hoặc JUL có thể tiếp tục ghi log theo cách hiện tại. Không cần sửa hàng loạt lệnh ghi log hoặc buộc từng module phụ thuộc vào OpenTelemetry SDK.

Ví dụ:

~~~java
log.debug("Loading order {}", orderId);
log.info("Order accepted: {}", orderId);
log.warn("Retrying inventory request: attempt={}", attempt);
log.error("Order processing failed", exception);
~~~

Code vẫn dùng parameterized logging, logger theo class và exception overload như framework hỗ trợ.

### 4.2. Giữ cấu hình logging hiện có

Logging framework quản lý các thiết lập như:

- Logger hierarchy và level theo package.
- Filter theo level, marker hoặc điều kiện.
- Pattern layout và structured layout.
- Console appender, file appender và rolling policy.
- Async appender và queue.
- MDC và metadata theo thread.
- Cấu hình riêng theo môi trường.

Nếu chuyển toàn bộ code sang một API telemetry mới, ứng dụng có thể phải tự xây dựng lại những cơ chế này. Dùng bridge cho phép tận dụng hệ thống logging đang hoạt động.

### 4.3. Tách nghiệp vụ khỏi hạ tầng telemetry

Code nghiệp vụ chỉ cần ghi lại điều đã xảy ra. Integration quyết định log event được chuyển thành LogRecord như thế nào và gửi đi đâu.

Điều này giúp:

- Thay đổi exporter mà không sửa code nghiệp vụ.
- Chuyển backend thông qua Collector.
- Chuẩn hóa log giữa nhiều service dùng framework khác nhau.
- Quản lý pipeline tập trung theo môi trường triển khai.
- Giữ logging cục bộ khi cần console hoặc file output.

### 4.4. Hỗ trợ thư viện bên thứ ba

Một ứng dụng có thể dùng nhiều thư viện Java. Mỗi thư viện có thể ghi log qua SLF4J, JUL hoặc logging API khác. Khi có bridge phù hợp, log từ các thư viện này cũng có thể đi vào pipeline OpenTelemetry mà không cần sửa source code của thư viện.

Khả năng thu nhận phụ thuộc framework, bridge và phiên bản integration đang sử dụng. Cần kiểm tra rõ những logger nào đã được kết nối và logger nào vẫn chỉ ghi ra appender cục bộ.

## 5. Log event được ánh xạ thành OpenTelemetry LogRecord

OpenTelemetry LogRecord có mô hình dữ liệu chuẩn để biểu diễn log. Bridge chuyển những trường tương ứng từ framework event sang các trường của record.

| Trường OpenTelemetry | Nguồn dữ liệu thường gặp | Ý nghĩa |
|---|---|---|
| Timestamp | Event timestamp | Thời điểm sự kiện xảy ra |
| ObservedTimestamp | Thời điểm bridge hoặc SDK quan sát record | Thời điểm hệ thống tiếp nhận log |
| SeverityText | Level gốc của framework | Tên level như INFO, WARN, ERROR |
| SeverityNumber | Level đã chuẩn hóa | Mức độ nghiêm trọng theo OpenTelemetry |
| Body | Message hoặc structured message | Nội dung chính của log |
| Attributes | Logger name, marker, MDC và metadata được chọn | Thông tin có cấu trúc để lọc và truy vấn |
| TraceId / SpanId | Current OpenTelemetry Context | Liên kết log với trace và span |
| Resource | Cấu hình nhận diện service/process | Nguồn tạo telemetry |
| InstrumentationScope | Metadata của bridge/integration | Thành phần phát log record |

Bridge không nhất thiết phải chuyển toàn bộ metadata của framework. Việc ánh xạ cần có quy tắc rõ ràng để tránh record quá lớn, cardinality cao hoặc rò rỉ thông tin nhạy cảm.

## 6. Ánh xạ severity từ framework

Logging framework thường có các level như TRACE, DEBUG, INFO, WARN và ERROR. OpenTelemetry chuẩn hóa severity bằng SeverityNumber và có thể giữ tên level gốc trong SeverityText.

Ví dụ ánh xạ khái niệm:

| Framework level | OpenTelemetry SeverityText | SeverityNumber |
|---|---|---:|
| TRACE | TRACE | 1–4 |
| DEBUG | DEBUG | 5–8 |
| INFO | INFO | 9–12 |
| WARN | WARN | 13–16 |
| ERROR | ERROR | 17–20 |
| FATAL | FATAL | 21–24 |

Mỗi nhóm severity có một khoảng số để thể hiện các mức chi tiết khác nhau. Bridge cần ánh xạ phù hợp với level thực tế của framework. Không nên chỉ chuyển tên level thành chuỗi rồi bỏ qua SeverityNumber nếu muốn backend xử lý và lọc severity nhất quán.

Các framework có thể có level riêng hoặc cách biểu diễn khác nhau. Với level tùy chỉnh, cần định nghĩa mapping rõ ràng thay vì tự gán một giá trị số không có quy ước.

## 7. Trace context giúp liên kết log với trace

Một ưu điểm quan trọng khi chuyển log vào OpenTelemetry là khả năng bổ sung trace ID và span ID.

Giả sử một request HTTP được xử lý trong SERVER span. Khi ứng dụng ghi log bên trong scope của span đó, bridge có thể đọc current context và gắn thông tin liên kết vào LogRecord.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["SERVER span"]
    B --> C["OrderService"]
    C --> D["log.info(...)"]
    D --> E["LogRecord"]
    B --> F["TraceId + SpanId"]
    F --> E
    E --> G["Collector / Logs backend"]
    B --> H["Trace backend"]
    G --> I["Open log by trace ID"]
    H --> I
~~~

Khi backend hỗ trợ correlation, người vận hành có thể:

- Tìm các log được phát trong một trace.
- Mở span tương ứng từ log record.
- Xem log theo service, route hoặc severity.
- Đối chiếu exception trong log với trạng thái span.
- Theo dõi cùng một request qua nhiều service.

Trace context phải được active đúng thời điểm log được ghi. Nếu tác vụ chạy trên thread khác mà context không được truyền, log có thể thiếu trace ID/span ID hoặc liên kết với context không đúng.

Không tự tạo trace ID bằng cách lấy request ID rồi gán vào trường TraceId. Trace ID phải đến từ OpenTelemetry SpanContext hợp lệ.

## 8. MDC và structured logging

Trong Java, SLF4J MDC hoặc cơ chế tương tự thường được dùng để gắn metadata theo luồng xử lý, ví dụ tenant, order ID hoặc request correlation ID.

Bridge có thể ánh xạ một số MDC entries thành LogRecord attributes nếu integration hỗ trợ và được cấu hình. Tuy nhiên, không nên mặc định mọi MDC key đều an toàn hoặc cần export.

Ví dụ logging:

~~~java
try {
    MDC.put("order.id", orderId);
    MDC.put("app.operation", "confirm");

    log.info("Confirming order");
} finally {
    MDC.remove("order.id");
    MDC.remove("app.operation");
}
~~~

Nếu bridge chuyển MDC thành attributes, LogRecord có thể mang các key như order.id và app.operation. Hãy xác định allowlist các key cần thiết.

Một số lưu ý:

- MDC có thể gắn với thread; khi chuyển task sang executor, cần propagation và cleanup phù hợp.
- OpenTelemetry Context và MDC là hai cơ chế khác nhau.
- Không đưa access token, session cookie, password hoặc dữ liệu cá nhân nhạy cảm vào MDC.
- Tránh các MDC key có giá trị gần như duy nhất nếu chúng gây cardinality hoặc tăng kích thước log.
- Dùng structured logging để giữ trường dữ liệu có kiểu và ý nghĩa rõ ràng thay vì chỉ nối chuỗi.

Nếu bridge tự động bổ sung trace ID/span ID, không cần ghi lại chúng bằng MDC thủ công trừ khi có yêu cầu tương thích cụ thể. Hai cơ chế cùng bổ sung một trường có thể tạo dữ liệu trùng hoặc mapping không nhất quán.

## 9. Pipeline Logs SDK và OTLP exporter

Sau khi bridge gửi LogRecord vào OpenTelemetry Logs API, Logs SDK quản lý việc xử lý và export.

Một pipeline điển hình:

1. Logging framework phát event.
2. Bridge chuyển event thành LogRecord.
3. LoggerProvider tiếp nhận record.
4. LogRecordProcessor xử lý record.
5. LogRecordExporter gửi record qua OTLP.
6. OpenTelemetry Collector tiếp nhận và chuyển đến backend.

Ví dụ cấu hình SDK ở mức khái niệm:

~~~java
LogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .addLogRecordProcessor(
            BatchLogRecordProcessor.builder(logExporter).build()
        )
        .setResource(resource)
        .build();

OpenTelemetrySdk openTelemetry =
    OpenTelemetrySdk.builder()
        .setLoggerProvider(loggerProvider)
        .build();
~~~

Đây là ví dụ về phần Logs SDK. Bridge integration cần được cấu hình để sử dụng Logs Bridge API của cùng OpenTelemetry instance. Trong ứng dụng hoàn chỉnh, exporter, provider, Resource và lifecycle cần được quản lý tập trung.

BatchLogRecordProcessor gom nhiều record trước khi export, giúp giảm số lần gửi request. Khi ứng dụng dừng, cần đóng provider theo lifecycle để flush dữ liệu còn trong buffer và giải phóng tài nguyên.

## 10. Tích hợp trong Spring Boot

Spring Boot thường dùng SLF4J làm logging facade và Logback làm implementation mặc định nếu ứng dụng không thay thế logging provider.

Một cách tích hợp phổ biến là:

- Ứng dụng tiếp tục gọi SLF4J.
- Logback hoặc Log4j2 tạo logging event.
- OpenTelemetry appender/bridge nhận event.
- Logs Bridge API chuyển event thành LogRecord.
- Logs SDK export record qua OTLP đến Collector.

Cấu hình thực tế phụ thuộc việc ứng dụng dùng Java Agent, OpenTelemetry starter hay tự quản lý SDK. Các phương án này có thể cung cấp cách đăng ký appender hoặc handler khác nhau.

Ví dụ logger trong service không cần phụ thuộc vào OpenTelemetry:

~~~java
@Service
public class PaymentService {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentService.class);

    public void authorize(String paymentId) {
        log.info("Payment authorization started");
        // Gọi payment provider
    }
}
~~~

Khi tích hợp bridge, event được chuyển qua pipeline OpenTelemetry theo cấu hình logging. Code nghiệp vụ vẫn dùng SLF4J.

Không tạo thêm một LoggerProvider độc lập nếu Java Agent hoặc starter đã sở hữu Logs SDK. Nhiều provider có thể dẫn đến nhiều pipeline, Resource khác nhau hoặc log bị export theo nhiều đường.

## 11. Chọn bridge và cấu hình theo logging implementation

Mỗi logging implementation có cơ chế mở rộng riêng:

| Framework | Điểm tích hợp thường dùng | Cần kiểm tra |
|---|---|---|
| Logback | Appender | Level, layout, MDC mapping và async behavior |
| Log4j2 | Appender | Logger configuration, filters, context data và plugin version |
| JUL | Handler | Logger hierarchy, parent handlers và level mapping |
| SLF4J | Facade | Binding/provider thực tế và implementation phía dưới |

SLF4J là facade, không phải nơi lưu trữ hoặc export log. Muốn chuyển log qua bridge, cần biết implementation thực tế phía sau SLF4J và điểm gắn appender phù hợp.

Không cấu hình đồng thời nhiều bridge cho cùng một event nếu chúng cùng export vào một pipeline. Nếu ứng dụng có cả Logback và JUL, hãy xác định bridge nào nhận từng nguồn log và kiểm tra việc chuyển tiếp giữa các framework để tránh lặp.

## 12. Tránh log bị gửi hai lần

Một ứng dụng có thể xuất log qua nhiều đường:

- Framework appender gửi log đến console hoặc file.
- OpenTelemetry appender gửi log qua OTLP.
- Collector đọc file log bằng file receiver.
- Java Agent hoặc integration khác cũng bridge cùng log event.

Nếu cùng một log event vừa được bridge qua OTLP vừa được Collector đọc lại từ file, backend có thể nhận hai bản ghi giống nhau.

~~~mermaid
flowchart TD
    A["SLF4J / Logback event"] --> B["Console appender"]
    A --> C["OpenTelemetry appender"]
    C --> D["OTLP exporter"]
    D --> E["Collector"]
    B --> F["stdout / container log"]
    F --> G["File or container log receiver"]
    G --> E
~~~

Trong sơ đồ, cùng một event đi qua hai nhánh và có thể đến Collector hai lần nếu cả hai nhánh đều được bật. Cần chọn một đường export chính hoặc có cơ chế nhận diện và loại bản ghi trùng phù hợp.

Các điểm kiểm tra:

- Appender nào đang export trực tiếp qua OTLP?
- Collector có đồng thời tail file hoặc stdout chứa cùng log không?
- Java Agent có tự động bridge logging framework không?
- Có appender custom nào gửi lại event cho logger cha không?
- Có cấu hình additivity khiến event đi qua appender nhiều lần không?

Không tắt console/file logging một cách máy móc. Các đích cục bộ vẫn có thể cần cho vận hành; hãy tránh việc cùng một event được ingest hai lần ngoài chủ đích.

## 13. Lọc dữ liệu, bảo mật và kích thước log

Log thường chứa dữ liệu tự do, exception message và metadata do ứng dụng hoặc thư viện tạo ra. Việc đưa log vào OpenTelemetry không làm dữ liệu tự động an toàn hơn.

Trước khi export, cần:

- Không ghi password, token, private key hoặc session cookie.
- Che dữ liệu cá nhân và dữ liệu thanh toán theo chính sách.
- Allowlist MDC keys và structured attributes được export.
- Hạn chế stack trace hoặc message quá lớn khi không cần thiết.
- Kiểm soát log level ở production.
- Tránh đưa toàn bộ request/response body vào log.
- Kiểm tra filter ở framework và Collector để biết dữ liệu bị loại tại đâu.

Nếu một bridge chuyển nguyên message và MDC sang LogRecord, các dữ liệu nhạy cảm trong event có thể được gửi đến Collector và backend. Cấu hình filter tại appender hoặc logging layer giúp ngăn dữ liệu đi vào pipeline ngay từ đầu.

Giới hạn số lượng hoặc độ dài attributes của LogRecord không thay thế việc redaction. Một token bị cắt ngắn vẫn có thể là secret.

## 14. Async logging và context propagation

Logging framework có thể dùng async appender để chuyển log event sang thread xử lý riêng. Khi đó, cần xác minh bridge có giữ được timestamp, MDC và trace context từ thời điểm log event được tạo hay không.

Các vấn đề thường gặp:

- MDC không được sao chép sang worker thread.
- Bridge đọc current context quá muộn, sau khi request scope đã kết thúc.
- Queue async đầy làm log bị drop.
- Appender đóng trước khi queue được flush.
- Exception trong appender không được báo về ứng dụng.

Bridge nên lấy thông tin context tại ranh giới event thích hợp và không dựa vào một thread-local đã thay đổi sau khi event được tạo. Hành vi cụ thể phụ thuộc integration và phiên bản logging framework.

Nếu ứng dụng dùng OpenTelemetry Java Agent, kiểm tra khả năng hỗ trợ context capture cho logging integration đang bật. Nếu tự xây dựng appender, cần capture metadata cần thiết lúc nhận event và quản lý queue/shutdown rõ ràng.

## 15. Khi nào dùng OpenTelemetry Logs API trực tiếp?

Một integration hoặc instrumentation chuyên biệt có thể dùng Logs API để tạo record telemetry có cấu trúc mà không đi qua logging framework. Với log nghiệp vụ thông thường, nên tiếp tục dùng facade/framework của ứng dụng.

Ví dụ:

~~~java
io.opentelemetry.api.logs.Logger otelLogger =
    openTelemetry.getLogsBridge().get("com.example.payment.instrumentation");

otelLogger.logRecordBuilder()
    .setSeverity(Severity.WARN)
    .setSeverityText("WARN")
    .setBody("Payment provider returned a retryable response")
    .setAttribute(
        AttributeKey.stringKey("payment.provider"),
        "gateway-a"
    )
    .setAttribute(
        AttributeKey.stringKey("error.type"),
        "RATE_LIMITED"
    )
    .emit();
~~~

Cách này hữu ích khi viết bridge hoặc instrumentation cần phát record với attributes có cấu trúc và semantics rõ ràng. Tuy nhiên, nó không tự cung cấp toàn bộ hệ thống logger như logger hierarchy, file rolling, pattern layout hoặc async appender.

Không nên thay mọi lệnh SLF4J bằng Logs API chỉ để đưa log vào OpenTelemetry. Hãy dùng logging framework cho logging thông thường và Logs API khi có nhu cầu phát log record telemetry-native hoặc xây dựng bridge.

## 16. Các lỗi thường gặp khi tích hợp Log Bridge

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Log vẫn có ở console nhưng không đến Collector | Chưa đăng ký bridge/appender hoặc exporter không hoạt động | Kiểm tra implementation, appender và OTLP pipeline |
| Log đến backend nhưng thiếu trace ID | Log được ghi ngoài span scope hoặc context không được truyền | Kiểm tra current span và async context propagation |
| Một log xuất hiện hai lần | Bridge OTLP và file/stdout receiver cùng ingest event | Kiểm tra tất cả đường đi log và appender additivity |
| MDC attributes không xuất hiện | Bridge không hỗ trợ hoặc chưa cấu hình mapping | Kiểm tra integration và allowlist MDC |
| Severity không đúng | Mapping level framework sang SeverityNumber sai | Kiểm tra mapping và custom level |
| Log record quá lớn | Message, exception hoặc MDC có dữ liệu lớn | Lọc và giới hạn tại logging layer |
| Log mất khi shutdown | Async queue hoặc processor chưa flush | Đóng appender/provider theo đúng thứ tự lifecycle |
| Log từ thư viện không được thu thập | Thư viện dùng framework khác chưa có bridge | Xác định logger implementation và bổ sung integration phù hợp |
| Resource không nhất quán | Nhiều LoggerProvider hoặc SDK instance | Dùng một provider được quản lý tập trung |

Khi chẩn đoán, kiểm tra theo đường đi từ logger đến backend: framework event, bridge/appender, LoggerProvider, processor, exporter, Collector và backend. Cách này giúp xác định log bị thiếu ở bước nào.

## 17. Checklist triển khai Logs Bridge API

- [ ] Đã xác định logging facade và implementation thực tế của ứng dụng.
- [ ] Ứng dụng tiếp tục dùng framework logging phù hợp như SLF4J, Logback hoặc Log4j2.
- [ ] Đã chọn bridge/appender/handler tương thích với framework và phiên bản.
- [ ] Bridge chuyển log event thành OpenTelemetry LogRecord.
- [ ] SeverityText và SeverityNumber được ánh xạ đúng.
- [ ] Body, timestamp, attributes và instrumentation scope được xác định rõ.
- [ ] TraceId và SpanId được bổ sung khi current context hợp lệ.
- [ ] MDC mapping dùng allowlist và không chứa secret.
- [ ] Logs SDK, processor và OTLP exporter được quản lý theo lifecycle ứng dụng.
- [ ] Không tạo LoggerProvider thứ hai khi Agent/starter đã sở hữu SDK.
- [ ] Không export cùng một event qua nhiều đường ngoài chủ đích.
- [ ] Async logging giữ context và flush queue khi shutdown.
- [ ] Đã kiểm thử log từ application code và thư viện bên thứ ba.
- [ ] Collector nhận log và backend truy vấn được theo service, severity và trace ID.

## 18. Kết luận

Logs Bridge API giúp kết nối logging framework hiện có với mô hình Logs của OpenTelemetry. Appender, handler hoặc adapter chuyển log event thành LogRecord, bổ sung metadata phù hợp và đưa record vào Logs SDK để xử lý, export qua OTLP và Collector.

Ứng dụng Java/Spring Boot vẫn có lý do rõ ràng để dùng SLF4J, Logback, Log4j2 hoặc JUL: chúng cung cấp API ghi log, level, filter, formatter, appender, MDC và các cơ chế vận hành đã được tích hợp vào hệ sinh thái Java. OpenTelemetry bổ sung mô hình dữ liệu chuẩn, Resource, trace correlation và pipeline export xuyên dịch vụ. Khi chọn đúng bridge, quản lý một đường export rõ ràng và kiểm soát context cùng dữ liệu nhạy cảm, hai hệ thống có thể phối hợp mà không buộc code nghiệp vụ thay đổi cách ghi log.
