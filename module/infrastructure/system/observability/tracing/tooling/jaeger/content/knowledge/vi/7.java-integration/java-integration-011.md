# Ghi trace ID, span ID vào log rồi tra cứu trong Jaeger

Khi một request Java gây lỗi hoặc có độ trễ bất thường, log ứng dụng thường cho biết thông báo và stack trace, còn Jaeger cho biết đường đi của request qua các dịch vụ. Nếu log có `trace_id` và `span_id`, người vận hành có thể chuyển từ một dòng log sang trace tương ứng, xem các span liên quan và xác định dịch vụ hoặc thao tác cần điều tra.

Với Jaeger v2, ứng dụng Java thường dùng OpenTelemetry SDK hoặc OpenTelemetry Java agent để tạo span và export qua OTLP. Jaeger tiếp nhận, xử lý và lưu trace; Query Service cung cấp dữ liệu cho UI và API. Việc ghi trace ID vào log diễn ra ở phía ứng dụng và logging framework. Jaeger không tự sửa log của ứng dụng để thêm các trường này.

## 1. Trace ID và Span ID trong log có ý nghĩa gì?

Trace ID định danh toàn bộ một trace. Các span thuộc cùng trace chia sẻ một trace ID. Span ID định danh một thao tác cụ thể trong trace; mỗi span có span ID riêng. Khi dịch vụ gọi dịch vụ khác, span con có cùng trace ID nhưng span ID mới và parent span ID trỏ về span cha.

| Trường | Ý nghĩa | Độ dài thường hiển thị |
|---|---|---|
| `trace_id` | Định danh toàn bộ trace | 32 ký tự hexadecimal (16 byte) |
| `span_id` | Định danh span cụ thể | 16 ký tự hexadecimal (8 byte) |
| `trace_flags` | Cờ trạng thái trong trace context, gồm sampled flag | 2 ký tự hexadecimal trong biểu diễn W3C |

Ví dụ một dòng log có correlation fields:

```text
2026-12-08 10:15:20.450 INFO  trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7 trace_flags=01 OrderController - Đã nhận yêu cầu lấy đơn hàng
```

Từ dòng log này, `trace_id` giúp tìm toàn bộ trace. `span_id` giúp xác định span tương ứng với log trong trace, ví dụ span xử lý HTTP ở `OrderController`. Nếu log chỉ có span ID mà thiếu trace ID, việc tìm trace sẽ khó hơn vì trace ID mới là khóa định danh toàn bộ trace.

Trace ID và span ID không phải mã xác thực hay dữ liệu bí mật. Tuy vậy, log có thể chứa thông tin nghiệp vụ nhạy cảm ở message và các trường khác; cần áp dụng chính sách bảo vệ log tương ứng.

## 2. Luồng tương quan giữa Java, log và Jaeger

```text
HTTP request / message
        |
        v
Java application
  OpenTelemetry Java agent hoặc SDK
        |
        +--> Tạo span và trace context
        |        |
        |        +--> Logback / Log4j2 MDC
        |                 |
        |                 +--> Log có trace_id, span_id
        |                          |
        |                          v
        |                    Log backend / search
        |
        +--> OTLP exporter
                  |
                  v
             Jaeger v2
       receiver -> pipeline -> storage
                  |
                  v
            Query Service / UI
                  ^
                  |
        Tra cứu theo trace_id
```

Hai luồng log và trace được tạo từ cùng một context trong ứng dụng nhưng thường đi đến hai backend khác nhau. Log backend lưu dòng log; Jaeger lưu span. Việc hai hệ thống có cùng `trace_id` tạo liên kết để người vận hành chuyển qua lại giữa chúng.

## 3. Cấu hình OpenTelemetry Java agent

OpenTelemetry Java agent tự động instrument nhiều framework Java phổ biến, tạo span và truyền context qua các thư viện được hỗ trợ. Với logging framework được hỗ trợ, agent có thể đưa các trường trace context vào MDC để pattern của Logback hoặc Log4j2 đọc được.

Ví dụ khởi chạy ứng dụng bằng Java agent:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://jaeger-collector:4317 \
  -jar order-service.jar
```

Có thể truyền các giá trị tương ứng bằng biến môi trường:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317
```

Hostname và port trong ví dụ phải khớp với OTLP receiver Jaeger v2 có thể truy cập từ container ứng dụng. Nếu dùng Kubernetes, thay bằng DNS Service và namespace thực tế. `4317` thường dùng OTLP/gRPC; nếu dùng OTLP/HTTP, cấu hình exporter và receiver theo HTTP endpoint tương ứng.

### MDC được bổ sung như thế nào?

Với phiên bản Java agent và logging instrumentation hỗ trợ, trace context của span hiện hành được đưa vào MDC trong lúc log được ghi. Các key phổ biến là:

- `trace_id`
- `span_id`
- `trace_flags`

MDC (Mapped Diagnostic Context) là vùng dữ liệu theo ngữ cảnh mà logging framework dùng để gắn các trường bổ sung vào log event. Pattern của logger có thể đọc các key này mà không cần truyền trace ID qua từng lời gọi logger.

Hành vi cụ thể phụ thuộc phiên bản agent, logging framework và instrumentation được bật. Nếu key rỗng, kiểm tra log startup của agent, phiên bản Logback/Log4j2 và instrumentation MDC tương ứng. Đừng giả định mọi logger hoặc mọi cấu hình logging đều tự động nhận các trường này.

## 4. Hiển thị trace context trong Logback

Với ứng dụng dùng Logback, thêm các key MDC vào pattern. Ví dụ trong `logback-spring.xml`:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{ISO8601} %-5level trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags} [%thread] %logger{36} - %msg%n</pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE" />
  </root>
</configuration>
```

`%X{trace_id}` đọc giá trị `trace_id` trong MDC; `%X{span_id}` và `%X{trace_flags}` đọc hai trường còn lại. Khi không có span hiện hành, các trường có thể rỗng. Điều đó bình thường đối với log ngoài request hoặc ngoài context truy vết.

Nếu ứng dụng xuất log JSON, hãy cấu hình encoder để đưa MDC vào các thuộc tính JSON riêng thay vì chỉ nối chuỗi vào message. Ví dụ một log event có cấu trúc:

```json
{
  "timestamp": "2026-12-08T10:15:20.450Z",
  "level": "INFO",
  "service": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "message": "Đã nhận yêu cầu lấy đơn hàng"
}
```

Định dạng JSON ở trên chỉ minh họa cấu trúc mong muốn. Encoder cụ thể cần được cấu hình để serialize các MDC key thành top-level field theo đúng schema log backend. Không nên chỉ nhúng toàn bộ MDC thành một chuỗi nếu hệ thống tìm kiếm cần lọc trực tiếp theo `trace_id`.

## 5. Hiển thị trace context trong Log4j2

Với Log4j2, có thể đọc MDC/Thread Context bằng pattern `%X{key}`. Ví dụ trong `log4j2.xml`:

```xml
<Configuration status="WARN">
  <Appenders>
    <Console name="Console" target="SYSTEM_OUT">
      <PatternLayout
        pattern="%d{ISO8601} %-5p trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags} [%t] %c - %m%n" />
    </Console>
  </Appenders>
  <Loggers>
    <Root level="info">
      <AppenderRef ref="Console" />
    </Root>
  </Loggers>
</Configuration>
```

Tên key phải thống nhất với instrumentation đang đưa context vào Thread Context. Một số phiên bản agent dùng instrumentation riêng cho Log4j2 hoặc context data; hãy kiểm tra tài liệu của đúng phiên bản agent và framework. Nếu ứng dụng dùng nhiều logging framework hoặc bridge, tránh cấu hình chồng lấn khiến log bị ghi hai lần hoặc mất MDC.

## 6. Khi chỉ dùng OpenTelemetry SDK và không dùng Java agent

Nếu ứng dụng tự khởi tạo OpenTelemetry SDK, việc tạo span và export OTLP không tự động bảo đảm logging framework có các MDC key. Cần chọn một trong hai cách:

- Dùng logging instrumentation hoặc bridge tương thích để đưa trace context vào MDC.
- Ghi trực tiếp trace ID và span ID từ `Span.current()` vào log tại vị trí cần correlation.

Ví dụ ghi trực tiếp bằng SLF4J và OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class OrderService {
    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    public void loadOrder(String orderId) {
        SpanContext context = Span.current().getSpanContext();
        if (context.isValid()) {
            log.info("Đang tải đơn hàng orderId={} trace_id={} span_id={}",
                orderId, context.getTraceId(), context.getSpanId());
        } else {
            log.info("Đang tải đơn hàng orderId={}", orderId);
        }
    }
}
```

Đoạn code đọc context hiện hành tại thời điểm ghi log. Nếu code chạy ngoài span, `Span.current()` có thể trả về span không hợp lệ và không có ID để ghi. Không tạo trace ID giả để lấp trường rỗng; cần giữ đúng ý nghĩa của dữ liệu.

### Đặt span vào current context

Với instrumentation thủ công, cần đưa span vào context trong lúc thực thi để `Span.current()` và logging bridge đọc được span đó:

```java
Span span = tracer.spanBuilder("load-order").startSpan();
try (Scope scope = span.makeCurrent()) {
    log.info("Bắt đầu tải đơn hàng");
    // Thực hiện thao tác nghiệp vụ trong span.
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    span.end();
}
```

Ví dụ cần import `Scope` và `StatusCode` từ OpenTelemetry API. `makeCurrent()` gắn span vào context hiện hành trong phạm vi `try`; khi thoát scope, context trước đó được khôi phục. `span.end()` đóng span sau khi thao tác hoàn tất. Nếu tạo span nhưng không đưa nó vào current context, log bên trong khối có thể không nhận span đó qua `Span.current()`.

## 7. MDC, thread pool và xử lý bất đồng bộ

MDC thường gắn với thread thực thi. Trong ứng dụng Java, request có thể chuyển qua executor, `CompletableFuture`, scheduler hoặc reactive pipeline. Nếu trace context không được truyền qua ranh giới bất đồng bộ, log trong thread khác có thể thiếu trace ID hoặc mang context không đúng.

OpenTelemetry Java agent instrument một số thư viện concurrency và framework phổ biến để truyền context tự động. Phạm vi hỗ trợ tùy phiên bản và thư viện. Với executor hoặc callback tự tạo, có thể cần bọc tác vụ bằng context hiện hành:

```java
Context context = Context.current();
executor.execute(context.wrap(() -> {
    log.info("Đang xử lý tác vụ nền");
    processMessage();
}));
```

Đoạn ví dụ dùng `io.opentelemetry.context.Context`. Context được capture tại nơi tạo task và được activate trong lúc task chạy. Nếu task được lên lịch từ một nơi không có span hiện hành, context capture cũng không có span cần thiết.

Không tự giữ MDC trên thread pool sau khi request kết thúc. Nếu tự đặt MDC thủ công, luôn khôi phục hoặc xóa giá trị trong `finally` để thread tái sử dụng không mang trace ID của request trước sang request sau. Với agent và bridge tự động, không thêm thao tác MDC thủ công trừ khi có lý do rõ ràng và đã kiểm tra tránh ghi đè.

### Ví dụ lỗi context bị mất

```java
executor.execute(() -> {
    log.info("Xử lý nền"); // Có thể không còn trace context của request gọi task.
});
```

Nếu task chạy trên thread khác và context không được truyền, các trường MDC có thể rỗng. Khi đó, trace gốc vẫn có thể được lưu trong Jaeger nhưng dòng log nền không liên kết được với nó. Hãy kiểm tra context propagation thay vì tự gán một trace ID mới cho log.

## 8. Tìm trace trong Jaeger từ một dòng log

Khi log backend trả về một dòng có `trace_id`, sao chép toàn bộ giá trị 32 ký tự hexadecimal. Sau đó:

1. Mở Jaeger UI của đúng môi trường, cluster và storage backend.
2. Dùng trường tìm kiếm theo Trace ID nếu giao diện phiên bản triển khai hỗ trợ; nếu không, dùng Query API hoặc bộ lọc service/time range để tìm trace.
3. Mở trace và xác nhận trace ID khớp với giá trị trong log.
4. Tìm span có `span_id` tương ứng để xác định log được ghi trong thao tác nào.
5. Xem các span cha/con, service, operation, timestamp, status và attributes để hiểu bối cảnh request.

Jaeger Query API thường có endpoint lấy trace theo ID:

```bash
curl -sS \
  http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
```

Đường dẫn, base path và yêu cầu xác thực phụ thuộc cách triển khai Jaeger v2. Nếu query service đặt sau gateway hoặc dùng TLS, thay URL và bổ sung cơ chế xác thực phù hợp. Không gửi token thật trong ví dụ hoặc lưu token vào shell history.

Trace ID là khóa tìm toàn bộ trace; span ID giúp đối chiếu log với một span cụ thể trong response. Nếu API trả trace nhưng không có span ID trong log, có thể log được ghi ngoài span hoặc span đã kết thúc trước thời điểm log được tạo. Hãy xem lại thời điểm ghi và context propagation.

## 9. Tìm dòng log theo trace ID trong hệ thống log

Khi log được chuyển đến Elasticsearch, Loki, OpenSearch hoặc nền tảng log khác, cần parse `trace_id` thành một field riêng để tìm kiếm chính xác. Tránh chỉ ghi ID vào một message tự do nếu hệ thống cần lọc theo field.

Ví dụ truy vấn khái niệm:

```text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
```

Với Elasticsearch/OpenSearch, field keyword phù hợp cho so khớp chính xác. Với Loki, có thể parse JSON hoặc logfmt thành field/label theo thiết kế; không nên biến mọi trace ID thành label có cardinality cao nếu điều đó làm tăng chi phí index. Thường giữ trace ID trong nội dung/structured field để lọc ở thời điểm query là phù hợp hơn, tùy kiến trúc log.

Một quy trình điều tra thường dùng:

- Tìm log lỗi theo service, khoảng thời gian và mức độ log.
- Lấy `trace_id` từ dòng log quan trọng.
- Tìm tất cả log có cùng `trace_id` để dựng chuỗi sự kiện.
- Mở trace đó trong Jaeger để xem span theo thời gian và quan hệ dịch vụ.
- Đối chiếu `span_id` để xác định log thuộc span nào.
- Quay lại log backend để đọc stack trace và chi tiết không nên đưa vào span attributes.

## 10. Sampling ảnh hưởng đến liên kết log và trace

Log và trace có vòng đời lưu trữ khác nhau. Ứng dụng có thể ghi log dù trace không được lấy mẫu. Khi đó, log vẫn chứa trace ID hợp lệ nhưng Jaeger không có trace tương ứng để mở.

Ví dụ:

- SDK tạo trace context và quyết định không sample trace theo head sampler.
- Logging framework vẫn ghi log với `trace_id` và `span_id` nếu context còn hiện hành.
- OTLP exporter không gửi các span bị loại.
- Jaeger không có dữ liệu trace để Query Service trả về.

Ngược lại, trace có thể được lưu nhưng log backend đã hết retention hoặc log pipeline bị lỗi. Vì vậy, không thể kết luận dữ liệu trace bị mất chỉ vì tìm không thấy log, và cũng không thể kết luận trace đã lưu chỉ vì log có trace ID.

Trường `trace_flags` trong log có thể giúp nhận biết sampled flag tại thời điểm ghi. Đây là tín hiệu hỗ trợ, không phải bằng chứng rằng toàn bộ trace đã được lưu thành công. Tail sampling ở collector có thể đưa ra quyết định sau khi nhận span; trạng thái trong context lúc ứng dụng ghi log không nhất thiết cho biết kết quả cuối cùng của tail sampler.

## 11. Các nguyên nhân khiến trace ID hoặc span ID bị rỗng/sai

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| `trace_id` và `span_id` đều rỗng | Log được ghi ngoài span, MDC instrumentation chưa bật/không hỗ trợ, SDK chưa được khởi tạo |
| Có trace ID nhưng không tìm thấy trong Jaeger | Trace không được sample, export thất bại, processor loại dữ liệu, storage lỗi hoặc retention đã xóa |
| Trace ID thay đổi giữa hai service | Header `traceparent` bị mất/ghi đè hoặc receiver không extract context |
| Log nền không có ID | Context không được truyền qua executor, callback hoặc message consumer |
| Log có ID của request trước | MDC thủ công không được dọn hoặc thread context bị rò rỉ |
| Trace có nhưng không tìm thấy span ID trong log | Log nằm ngoài span, span ID lấy từ context khác hoặc logger ghi sau khi context đã đổi |
| JSON log có ID trong message nhưng không có field | Encoder chưa serialize MDC thành field có cấu trúc |

Khi điều tra, kiểm tra theo thứ tự: Java agent/SDK, span hiện hành, logging instrumentation, context propagation, sampling, export OTLP và cuối cùng là Query Service/storage. Không dùng một trường log bị rỗng làm bằng chứng duy nhất rằng ứng dụng không tạo trace.

## 12. Thực hành end-to-end với một ứng dụng Java

Giả sử ứng dụng Spring Boot tên `order-service` dùng Logback và chạy cùng mạng với Jaeger v2. Mục tiêu là gửi một request, tìm log tương ứng và mở trace.

### Bước 1: cấu hình Java agent và OTLP

Khởi chạy ứng dụng với Java agent đã tải về và cấu hình endpoint OTLP phù hợp:

```bash
OTEL_SERVICE_NAME=order-service \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar order-service.jar
```

Đảm bảo Jaeger v2 có OTLP/gRPC receiver trên cổng `4317`, Service có DNS `jaeger-collector` từ ứng dụng và pipeline lưu trace hoạt động.

### Bước 2: cấu hình Logback

Thêm `%X{trace_id}` và `%X{span_id}` vào pattern như ví dụ ở phần Logback. Khởi động lại ứng dụng và gửi một request thử.

### Bước 3: xác nhận log có context

Đọc log ứng dụng và xác nhận các trường không rỗng trong lúc request đang được xử lý. Nếu rỗng, kiểm tra agent instrumentation, phiên bản Logback, cấu hình pattern và việc span có thực sự active tại vị trí log hay không.

### Bước 4: tra cứu trong Jaeger

Sao chép `trace_id` từ log, mở Jaeger UI và tìm trace theo ID. Nếu UI không có trường tìm trực tiếp, gọi Query API theo trace ID hoặc tìm theo service và time range. Mở trace và tìm span có `span_id` trùng với log.

### Bước 5: đối chiếu log và timeline

So sánh timestamp của log với thời điểm bắt đầu/kết thúc span. Log có thể được ghi ở giữa span; nó không nhất thiết trùng start time. Xem span cha, span con và status để hiểu request đã đi qua dịch vụ nào, lỗi xảy ra ở đâu và thời gian chờ nằm ở thao tác nào.

### Bước 6: kiểm tra trường hợp không tìm thấy trace

Xác minh sampled flag, SDK export, receiver OTLP, processor, storage exporter và retention. Nếu trace không được lưu do sampling, log correlation vẫn có thể tồn tại nhưng không thể mở trace tương ứng trong Jaeger.

## 13. Khuyến nghị khi đưa log correlation vào production

- Dùng OpenTelemetry Java agent hoặc bridge logging đã được kiểm thử với phiên bản Logback/Log4j2 đang chạy.
- Chuẩn hóa tên field `trace_id`, `span_id` và `trace_flags` giữa các ứng dụng để log backend tìm kiếm nhất quán.
- Ưu tiên structured logging để field có thể lọc chính xác; tránh chỉ nối ID vào chuỗi message.
- Bảo đảm context propagation qua executor, `CompletableFuture`, message consumer và reactive pipeline.
- Nếu tự thao tác MDC, luôn khôi phục giá trị trong `finally` để tránh rò context giữa các request trên thread pool.
- Giữ chính sách sampling, log retention và trace retention có chủ đích; log có ID không bảo đảm trace còn tồn tại.
- Giới hạn quyền truy cập log và trace; không ghi token, dữ liệu cá nhân hoặc payload nhạy cảm vào span/log ngoài nhu cầu.
- Theo dõi tỷ lệ log có correlation fields và tỷ lệ trace tìm thấy được để phát hiện cấu hình bị lệch.
- Kiểm tra tương thích phiên bản agent, SDK, logging framework và Jaeger Query API khi nâng cấp.

Ghi trace ID và span ID vào log tạo ra một đường liên kết trực tiếp giữa sự kiện trong ứng dụng Java và trace phân tán. Hãy để OpenTelemetry context cung cấp ID, dùng MDC hoặc structured logging để ghi chúng, rồi dùng trace ID truy vấn Jaeger và span ID để xác định thao tác cụ thể. Khi hiểu giới hạn của sampling, context propagation và retention, nhóm vận hành có thể chuyển từ log lỗi sang timeline trace một cách nhất quán và chẩn đoán sự cố nhanh hơn.
