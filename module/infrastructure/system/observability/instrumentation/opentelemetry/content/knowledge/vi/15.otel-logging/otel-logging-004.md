# Liên kết log với trace ID, span ID và trace flags

Trong ứng dụng Java/Spring Boot, một log như “Không thể xử lý thanh toán” chỉ mô tả sự kiện tại một thành phần. Khi request đi qua gateway, checkout, payment và database, nhóm vận hành cần biết log đó thuộc request nào và được ghi trong thao tác nào. OpenTelemetry cung cấp ngữ cảnh trace để liên kết log với **Trace ID**, **Span ID** và **Trace Flags**.

Ba trường này giúp chuyển từ log sang trace: Trace ID xác định toàn bộ hành trình, Span ID xác định thao tác cụ thể đang ghi log, còn Trace Flags mang trạng thái điều khiển trace như quyết định sampled. Khi logging framework hoặc OpenTelemetry Logs SDK gắn các trường này vào log record, backend có thể tìm tất cả log của một trace, mở span tương ứng và đối chiếu với các span ở dịch vụ khác.

## 1. Ý nghĩa của Trace ID, Span ID và Trace Flags

Một trace gồm nhiều span. Mỗi span đại diện cho một thao tác có thời điểm bắt đầu và kết thúc, ví dụ xử lý HTTP request, gọi payment service hoặc truy vấn database.

| Trường | Ý nghĩa | Định dạng thường gặp |
|---|---|---|
| `trace_id` | Định danh toàn bộ trace, dùng chung giữa các span trong cùng hành trình | 32 ký tự hexadecimal |
| `span_id` | Định danh span hiện tại, thay đổi theo từng thao tác | 16 ký tự hexadecimal |
| `trace_flags` | Các cờ điều khiển được truyền cùng trace context, bao gồm sampled bit | 2 ký tự hexadecimal |

Ví dụ một log được ghi trong span xử lý thanh toán:

~~~json
{
  "timestamp": "2026-12-05T08:30:12.345Z",
  "severity": "ERROR",
  "message": "Payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01"
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Một trace có thể có nhiều log và nhiều span; các log cùng trace thường chia sẻ `trace_id`, nhưng `span_id` phản ánh span đang active tại thời điểm ghi từng log.

### 1.1. Trace ID: liên kết toàn bộ hành trình

Trace ID nhận diện một trace xuyên qua các dịch vụ. Khi gateway gọi checkout, rồi checkout gọi payment và database, các span thuộc cùng trace giữ nguyên Trace ID nếu context được propagation đúng cách.

Khi tìm log theo Trace ID, nhóm vận hành có thể gom các sự kiện phát sinh ở nhiều thành phần trong cùng một request. Trace ID không phải request ID nghiệp vụ và không nên được tạo lại ở từng service nếu trace context đã được truyền từ upstream.

Trace ID hợp lệ có độ dài 16 byte, thường hiển thị thành 32 ký tự hexadecimal. Giá trị toàn số 0 không phải Trace ID hợp lệ.

### 1.2. Span ID: xác định thao tác đang ghi log

Span ID nhận diện một span cụ thể trong trace. Một log được ghi trong span HTTP server có thể mang Span ID của server span; log trong lúc gọi payment có thể mang Span ID của client span nếu instrumentation đã đặt client span làm current.

Nhờ Span ID, backend có thể hiển thị log ngay cạnh span tạo ra nó. Nếu chỉ có Trace ID, người vận hành vẫn tìm được trace nhưng có thể phải dò qua nhiều span để biết log thuộc bước nào.

Span ID hợp lệ có độ dài 8 byte, thường hiển thị thành 16 ký tự hexadecimal. Giá trị toàn số 0 không phải Span ID hợp lệ.

### 1.3. Trace Flags: trạng thái của trace context

Trace Flags là một byte cờ trong W3C Trace Context. Bit thấp nhất hiện được dùng làm **sampled flag**:

- `01`: sampled bit được bật.
- `00`: sampled bit tắt.

Giá trị trên là biểu diễn hexadecimal của byte flags. Không nên diễn giải toàn bộ trace flags chỉ như một boolean nếu cần tương thích về sau; hãy giữ nguyên byte flags khi truyền context và chỉ kiểm tra sampled bit cho mục đích lấy mẫu.

Sampled flag biểu thị quyết định sampling được truyền trong trace context. Nó không chứng minh exporter đã gửi thành công hoặc backend đã lưu trace. Một trace có sampled flag vẫn có thể thiếu dữ liệu do lỗi exporter, Collector hoặc backend.

## 2. Trace context trong W3C traceparent

Khi một service gọi service khác qua HTTP, W3C Trace Context thường truyền ngữ cảnh bằng header `traceparent`.

Cấu trúc phổ biến:

~~~text
traceparent: version-trace-id-parent-id-trace-flags
~~~

Ví dụ:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Trong đó:

- `00` đầu tiên là version.
- `4bf92f3577b34da6a3ce929d0e0e4736` là Trace ID.
- `00f067aa0ba902b7` là Parent ID của span thực hiện lời gọi.
- `01` là Trace Flags, trong đó sampled bit đang bật.

Khi service đích nhận header và tạo server span, Trace ID được giữ nguyên; Span ID mới được tạo cho span ở service đích. Header `traceparent` của lời gọi tiếp theo sẽ mang Span ID của span hiện tại làm Parent ID.

### 2.1. Vì sao Span ID trong log có thể khác Parent ID trong header?

Trong một request, server span nhận request có Span ID riêng. Khi ứng dụng gọi dịch vụ payment, client instrumentation tạo một client span con. Log ghi trong lúc client span active có thể mang Span ID của client span đó.

Header gửi sang payment dùng Span ID của client span làm Parent ID. Vì vậy, Span ID trong log của checkout và Parent ID trong header gửi đi thường trùng nhau khi log được ghi trong client span; còn server span ban đầu có Span ID khác.

Điều này giúp lần theo chính xác thao tác gây ra lời gọi downstream.

## 3. Liên kết log với Context hiện tại

OpenTelemetry Java dùng `Context` để giữ ngữ cảnh execution. Khi một span được gắn làm current, `Span.current()` có thể lấy span đó. Logging integration có thể đọc Context hiện tại và bổ sung Trace ID, Span ID, Trace Flags vào log.

Ví dụ đọc thông tin của span hiện tại:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public void inspectTraceContext() {
    Span span = Span.current();
    SpanContext spanContext = span.getSpanContext();

    if (spanContext.isValid()) {
        String traceId = spanContext.getTraceId();
        String spanId = spanContext.getSpanId();
        String traceFlags = spanContext.getTraceFlags().asHex();

        logger.info(
            "Processing request traceId={} spanId={} traceFlags={}",
            traceId,
            spanId,
            traceFlags
        );
    } else {
        logger.info("Processing work without an active trace span");
    }
}
~~~

Đoạn code minh họa việc đọc ngữ cảnh để chẩn đoán. Trong ứng dụng production, nên để logging integration tự gắn các trường correlation thay vì phải truyền ba giá trị vào mọi câu lệnh log.

### 3.1. Context phải đúng tại thời điểm ghi log

`Span.current()` chỉ trả về span được gắn trong Context của execution hiện tại. Nó không tìm span gần nhất trên toàn bộ JVM và không tự khôi phục context của request ban đầu sau khi công việc chuyển sang thread khác.

Nếu một tác vụ async chạy trên executor mà Context không được truyền, log trong worker có thể thiếu Trace ID/Span ID hoặc mang ngữ cảnh không liên quan. Cần dùng instrumentation hỗ trợ hoặc bọc tác vụ bằng Context đã chụp.

~~~java
import io.opentelemetry.context.Context;

public void scheduleAudit(Executor executor) {
    Context captured = Context.current();

    executor.execute(captured.wrap(() -> {
        logger.info("Writing audit record");
        auditService.write();
    }));
}
~~~

`Context.wrap()` gắn Context đã chụp trong thời gian Runnable chạy và khôi phục Context trước đó sau khi tác vụ kết thúc. Cách này giúp logging integration nhìn thấy đúng span context trong callback.

### 3.2. Không có span hiện tại

Log có thể được ghi ngoài một trace, ví dụ khi ứng dụng khởi động, chạy scheduled job độc lập hoặc xử lý một tác vụ nền không liên kết với request.

Khi `SpanContext.isValid()` trả về `false`, không tự tạo Trace ID hoặc Span ID giả để lấp đầy log. Có thể bỏ qua các trường correlation hoặc ghi chúng rỗng theo schema của hệ thống. Nếu tác vụ nền là một hoạt động cần quan sát, hãy tạo một root span có ý nghĩa cho tác vụ đó.

## 4. Gắn correlation fields vào LogRecord của OpenTelemetry

OpenTelemetry Logs Data Model hỗ trợ các trường trace context ở cấp LogRecord:

- `TraceId`
- `SpanId`
- `TraceFlags`

Đây là các trường chuyên biệt của log record, tách biệt với body và attributes nghiệp vụ. Khi LogRecord được tạo trong một Context có span hợp lệ, logging bridge hoặc API có thể gắn trace context để backend liên kết log với trace.

Ví dụ sử dụng Logs Bridge API trong các phiên bản OpenTelemetry Java có hỗ trợ:

~~~java
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

Logger otelLogger = openTelemetry
    .getLogsBridge()
    .get("com.example.checkout");

otelLogger.logRecordBuilder()
    .setContext(Context.current())
    .setSeverity(Severity.ERROR)
    .setBody("Payment authorization failed")
    .emit();
~~~

Trong ví dụ, `Context.current()` cung cấp ngữ cảnh tại thời điểm tạo log record. SDK Logs có thể chuyển Trace ID, Span ID và Trace Flags vào các trường tương ứng của LogRecord. API và mức hỗ trợ Logs Bridge phụ thuộc phiên bản OpenTelemetry Java; hãy dùng dependency đồng bộ và integration được phiên bản ứng dụng hỗ trợ.

### 4.1. Trường trace context khác với log attributes

Không nên chỉ đưa Trace ID và Span ID vào attributes tùy ý nếu pipeline hỗ trợ trường trace context chuẩn. Khi LogRecord có `TraceId`, `SpanId` và `TraceFlags` đúng vị trí, backend có thể hiểu chúng như metadata correlation thay vì các nhãn nghiệp vụ thông thường.

Với log dạng text hoặc JSON từ Logback/Log4j2, các giá trị này thường được ghi thành field như `trace_id`, `span_id`, `trace_flags`. Collector hoặc backend cần map đúng các field này vào trường correlation tương ứng khi ingest.

Không dùng các trường correlation làm metric dimensions. Trace ID và Span ID có cardinality rất cao; chúng phù hợp để tra cứu log/trace, không phù hợp làm nhãn metric.

## 5. Tích hợp với SLF4J, Logback và Log4j2

Nhiều ứng dụng Spring Boot ghi log qua SLF4J với Logback hoặc Log4j2. OpenTelemetry Java agent có thể instrument các logging framework được hỗ trợ để đưa trace context vào MDC (Mapped Diagnostic Context) khi có span hiện tại.

Các key thường dùng trong MDC là:

- `trace_id`
- `span_id`
- `trace_flags`

Khả năng và cách bật/tắt MDC injection phụ thuộc phiên bản Java agent và instrumentation của logging framework. Hãy kiểm tra cấu hình đúng phiên bản agent đang triển khai; không giả định mọi backend logging hoặc mọi logging framework đều tự hỗ trợ.

### 5.1. Thêm Trace ID, Span ID và Trace Flags vào Logback pattern

Với Logback, có thể thêm MDC keys vào pattern:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>
                %d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX}
                %-5level
                [%thread]
                [trace_id=%X{trace_id}]
                [span_id=%X{span_id}]
                [trace_flags=%X{trace_flags}]
                %logger{36} - %msg%n
            </pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

Khi một request có active span và MDC instrumentation hoạt động, log có thể xuất hiện như:

~~~text
2026-12-05T08:30:12.345Z ERROR [http-nio-8080-exec-4]
[trace_id=4bf92f3577b34da6a3ce929d0e0e4736]
[span_id=00f067aa0ba902b7]
[trace_flags=01]
c.e.checkout.PaymentService - Payment authorization failed
~~~

Khi không có active span, các trường MDC có thể rỗng hoặc không xuất hiện. Điều đó bình thường đối với log ngoài trace.

### 5.2. Logback với JSON encoder

Nếu backend nhận log JSON, nên xuất các trường correlation thành thuộc tính cấp cao nhất thay vì gộp tất cả vào một chuỗi message.

Ví dụ cấu trúc JSON mong muốn:

~~~json
{
  "timestamp": "2026-12-05T08:30:12.345Z",
  "level": "ERROR",
  "logger": "com.example.checkout.PaymentService",
  "message": "Payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01"
}
~~~

Có thể cấu hình encoder JSON của logging framework để lấy các MDC keys và xuất chúng thành field. Tên cấu hình cụ thể phụ thuộc encoder được chọn. Hãy xác nhận JSON thực tế sau khi chạy thử, vì một số encoder đặt MDC bên trong object `mdc` thay vì đưa field lên cấp cao nhất.

Nếu Collector parse log từ stdout, cấu hình parser phải giữ lại ba field và ánh xạ chúng đúng với trace context. Không chỉ parse message text nếu dữ liệu correlation đã có trong MDC hoặc JSON.

### 5.3. Log4j2 và Thread Context

Log4j2 dùng Thread Context Map để lưu các giá trị tương tự MDC. Pattern layout có thể tham chiếu các key:

~~~xml
<PatternLayout
    pattern="%d %-5p [trace_id=%X{trace_id}] [span_id=%X{span_id}] [trace_flags=%X{trace_flags}] %c - %m%n"/>
~~~

Khi Java agent hỗ trợ và đã instrument Log4j2, các giá trị context có thể được đưa vào Thread Context Map trong lúc span active. Kiểm tra key names và trạng thái instrumentation theo phiên bản agent.

Không nên vừa bật MDC injection tự động vừa tự ghi đè các key đó trong mọi request. Hai cơ chế có thể xung đột hoặc để lại giá trị cũ nếu cleanup không đúng.

## 6. Phân biệt log correlation với trace propagation

Log correlation và trace propagation liên quan đến cùng một Context nhưng giải quyết hai việc khác nhau:

| Cơ chế | Mục đích | Nơi sử dụng |
|---|---|---|
| Trace propagation | Truyền Trace ID, parent span và flags qua ranh giới dịch vụ | HTTP headers, message metadata |
| Log correlation | Gắn log với trace/span đang hoạt động | LogRecord fields, MDC hoặc JSON fields |

Khi service A gọi service B, propagator inject trace context vào request. Khi service B nhận request, propagator extract context và instrumentation tạo server span. Log trong service B sau đó có thể dùng Context mới này để ghi đúng Trace ID và Span ID.

Chỉ thêm Trace ID vào log không làm cho trace context được truyền sang service khác. Ngược lại, propagation hoạt động không có nghĩa log framework tự xuất các trường correlation. Cần cấu hình cả hai đường.

### 6.1. Không tự tạo Trace ID mới trong từng service

Nếu mỗi service tự tạo Trace ID riêng để ghi log, một request xuyên dịch vụ sẽ bị chia thành nhiều nhóm log không liên kết. Hãy để W3C Trace Context hoặc propagator đã chọn truyền context, và dùng context đã extract khi ghi log.

Nếu request đến từ bên ngoài không có traceparent, service có thể bắt đầu một trace mới. Sau đó, các service downstream phải kế thừa Trace ID đó thông qua propagation.

## 7. Liên kết log với span trong các tình huống khác nhau

### 7.1. Request đồng bộ

Trong luồng đồng bộ, server instrumentation thường tạo span và gắn nó làm current trong lúc controller/service xử lý. Log được ghi trong phạm vi đó có thể nhận Trace ID và Span ID tự động.

~~~text
HTTP request
   |
   v
Server span (trace_id=T, span_id=S1)
   |
   +-- Controller log      -> T / S1
   |
   +-- Service span (S2)
          |
          +-- Service log  -> T / S2
          |
          +-- DB client span (S3)
                 |
                 +-- DB log -> T / S3
~~~

Span ID thay đổi khi instrumentation mở span con và đặt span đó làm current. Trace ID vẫn giữ nguyên trong cùng trace.

### 7.2. Request bất đồng bộ

Khi công việc được gửi sang executor, callback có thể chạy trên thread khác. Nếu Context không được truyền, log trong callback không có correlation hoặc có correlation sai.

Hãy kiểm tra instrumentation của executor, CompletableFuture hoặc framework async đang dùng. Nếu integration không tự truyền Context, chụp Context ở nơi gửi tác vụ và dùng `Context.wrap()` hoặc cơ chế tương đương khi chạy callback.

Không giữ Scope mở trên thread gửi trong suốt thời gian chờ callback. Scope chỉ nên bao phủ đoạn thực thi đồng bộ trên thread hiện tại; callback mở Scope riêng từ Context đã chụp.

### 7.3. Scheduled job và consumer

Scheduled job có thể chạy ngoài request trace. Có thể tạo root span cho một lần chạy job nếu cần theo dõi thời gian và kết quả. Với message consumer, instrumentation có thể extract trace context từ message headers và tạo consumer span.

Log trong các công việc này nên liên kết với span đại diện cho lần chạy hoặc lần xử lý message. Nếu message không có context hợp lệ, log không có trace fields là hợp lý; không nên dùng Trace ID tĩnh cho mọi lần chạy.

## 8. Truy vấn log và mở trace từ backend

Khi các log được ingest cùng trường correlation, nhóm vận hành có thể:

1. Tìm theo Trace ID để gom log của toàn bộ hành trình.
2. Lọc theo Span ID để xem log của một thao tác cụ thể.
3. Kiểm tra Trace Flags để hiểu sampled state được truyền cùng log.
4. Mở trace tương ứng trong tracing backend.
5. So sánh timestamp log với span events và thời lượng.
6. Đi từ span chậm hoặc lỗi đến các log trong cùng span.

Tên field có thể khác nhau giữa các hệ thống. Ví dụ backend có thể chuẩn hóa thành `trace_id`, `span_id`, `trace_flags`, hoặc lưu dưới dạng trường nội bộ `TraceId`, `SpanId`, `TraceFlags`. Cần thống nhất mapping trong pipeline ingest và dashboard.

Nếu backend có chức năng “Logs in context” hoặc “View trace”, hãy cấu hình nó dùng đúng Trace ID và Span ID. Chỉ lưu các giá trị trong message text thường không đủ để backend tạo liên kết tự động.

## 9. Bảo mật và chất lượng dữ liệu correlation

Trace ID và Span ID là định danh kỹ thuật, không nên được xem là nơi chứa thông tin nghiệp vụ hoặc bí mật. Không mã hóa user ID, email, token hoặc dữ liệu cá nhân vào các trường này.

Các nguyên tắc cần giữ:

- Không tự tạo ID giả khi không có span hợp lệ.
- Không ghi access token, cookie hoặc authorization header cùng log correlation.
- Không đưa Trace ID/Span ID vào metric attributes.
- Giữ định dạng hexadecimal chuẩn, không cắt ngắn ID trong field dùng để liên kết.
- Không tự thay đổi trace flags khi chỉ định dạng log.
- Giới hạn quyền truy cập log vì log có thể chứa thông tin nhạy cảm khác.
- Dùng sampling và retention policy phù hợp; sampled flag không phải chính sách bảo mật.

Trace ID và Span ID có thể xuất hiện trong log ở nhiều dịch vụ. Cần áp dụng chính sách retention và access control tương ứng với dữ liệu log của toàn hệ thống.

## 10. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Log không có `trace_id` | Không có active span hoặc MDC injection chưa hoạt động | Kiểm tra `Span.current()` và logging instrumentation |
| Có `trace_id` nhưng thiếu `span_id` | Log được tạo ngoài scope của span hoặc parser làm mất field | Kiểm tra Context tại thời điểm log và JSON mapping |
| Các service ghi Trace ID khác nhau | Propagation bị thiếu hoặc bị thay thế | Kiểm tra traceparent inject/extract |
| Log có Span ID không khớp thao tác | Context không được truyền qua async hoặc Scope bị rò rỉ | Kiểm tra executor và đóng Scope |
| `trace_flags` luôn là `00` | Trace chưa được sampled hoặc field bị map sai | Kiểm tra sampler và traceparent flags |
| Trace flags là `01` nhưng không tìm thấy trace | Exporter, Collector hoặc backend không lưu được trace | Kiểm tra pipeline trace; sampled flag không bảo đảm export |
| JSON log có field trong object `mdc` | Encoder giữ MDC thành object lồng | Cấu hình mapping field hoặc parser tương ứng |
| Backend không tạo liên kết log-trace | Field không được map vào trường correlation chuẩn | Kiểm tra schema ingest và tên field |
| Log async mang Trace ID của tác vụ khác | Context/ThreadLocal bị dùng sai hoặc cleanup thiếu | Truyền Context đúng cách và kiểm tra thread reuse |
| Có hai bản log giống nhau | Log được gửi qua stdout collector và OTel appender cùng lúc | Chọn một đường ingest hoặc cấu hình deduplication |

Khi điều tra, hãy kiểm tra theo thứ tự: active span trong ứng dụng, Context ở thread ghi log, MDC/LogRecord, dữ liệu JSON sau encoder, Collector parsing và cuối cùng là backend mapping. Cách này giúp tìm đúng ranh giới làm mất correlation.

## 11. Checklist triển khai log correlation

- [ ] Xác định logging framework đang dùng: Logback, Log4j2 hoặc JUL.
- [ ] Bật và xác minh instrumentation MDC tương ứng nếu dùng Java agent.
- [ ] Log chứa Trace ID 32 ký tự hexadecimal khi có span hợp lệ.
- [ ] Log chứa Span ID 16 ký tự hexadecimal của span hiện tại.
- [ ] Trace Flags được giữ nguyên dưới dạng byte hexadecimal.
- [ ] LogRecord dùng các trường TraceId, SpanId và TraceFlags chuẩn khi xuất qua OTel Logs.
- [ ] Logback/Log4j2 pattern hoặc JSON encoder xuất đủ ba field.
- [ ] Context được truyền qua executor và callback bất đồng bộ.
- [ ] Scheduled job hoặc consumer có span riêng khi cần correlation.
- [ ] Log ngoài trace không được gắn ID giả.
- [ ] Collector parser và backend mapping giữ đúng các field correlation.
- [ ] Không đưa Trace ID/Span ID vào metric attributes.
- [ ] Không gửi trùng log qua nhiều pipeline ngoài chủ đích.
- [ ] Đã kiểm thử tìm log theo Trace ID và mở đúng trace/span trên backend.

## Kết luận

Trace ID liên kết log với toàn bộ trace; Span ID xác định thao tác cụ thể đang ghi log; Trace Flags giữ trạng thái điều khiển như sampled bit. Trong Java/Spring Boot, logging integration có thể lấy các giá trị này từ Context hiện tại và đưa vào LogRecord hoặc MDC của Logback/Log4j2. Để correlation chính xác, cần giữ Context qua các ranh giới async, truyền trace context giữa các dịch vụ và ánh xạ đúng ba trường qua Collector đến backend. Khi không có span hợp lệ, log nên thể hiện trạng thái không có correlation thay vì tự tạo ID giả.
