# Logs thiếu trace ID hoặc bị thu thập lặp

Logs giúp giải thích sự kiện cụ thể, còn traces mô tả đường đi và thời gian xử lý của request. Khi một log được ghi trong lúc span đang active, OpenTelemetry có thể gắn Trace ID và Span ID vào log record để người vận hành mở đúng trace hoặc span liên quan. Nếu log không có các trường này, việc điều tra phải dựa vào timestamp, service và nội dung, thường khó hơn và dễ nhầm request. Ngược lại, nếu cùng một log được gửi qua nhiều đường thu thập, backend có thể hiển thị bản ghi trùng, làm sai số lượng sự kiện, tăng chi phí và gây nhiễu cảnh báo.

Hai triệu chứng cần được chẩn đoán riêng. Log thiếu Trace ID có thể do không có active span, Context không được truyền qua async boundary, logging integration không đưa Context vào log record hoặc Collector/backend không ánh xạ đúng trường. Log bị thu thập lặp thường do ứng dụng vừa export OTLP vừa ghi stdout được Filelog thu thập, appender được gắn nhiều lần, nhiều pipeline cùng export một nguồn hoặc retry/replay. Cần lần theo từng record từ nơi phát đến backend để xác định điểm đầu tiên mất correlation hoặc tạo bản sao.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Giám sát và chẩn đoán. Nội dung hướng dẫn kiểm tra Trace ID/Span ID trong OpenTelemetry Logs, cấu hình Java/Spring Boot logging correlation, xử lý Context trong async execution, phân biệt lỗi propagation với lỗi log mapping, nhận diện các đường thu thập trùng và xác minh bằng canary.

## 1. Logs và traces được liên kết như thế nào?

OpenTelemetry LogRecord có các trường dành riêng cho correlation:
- **Trace ID:** định danh distributed trace.
- **Span ID:** định danh span đang gắn với sự kiện log.
- **Trace flags:** cờ liên quan đến trace context.

Đây là metadata của log record trong OpenTelemetry data model. Chúng không chỉ là những chuỗi tùy ý trong message. Khi log được tạo trong Context có một span hợp lệ, logging integration có thể gắn Trace ID và Span ID vào record.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Active server span"]
    B --> C["Java logger"]
    C --> D["LogRecord"]
    B --> D
    D --> E["Trace ID + Span ID"]
    E --> F["OTLP Logs"]
    F --> G["Collector"]
    G --> H["Log backend"]
    H --> I["Open trace / span"]
~~~

Một log có Trace ID nhưng không có Span ID vẫn có thể liên kết đến trace ở mức tổng thể, nhưng khó xác định chính xác operation đã phát log. Khi có cả hai trường, backend có thể liên kết đến span cụ thể nếu hỗ trợ.

### 1.1 Không phải log nào cũng phải có Trace ID

Log ghi ngoài request context có thể hợp lệ khi không có Trace ID:
- Startup/shutdown log.
- Scheduled job chưa tạo span.
- System health event độc lập.
- Background task chưa được nối với trace nguồn.
- Log của thư viện chạy ngoài Context của request.

Mục tiêu là log thuộc một operation có trace context thì phải giữ được correlation đó. Không tạo span giả cho mọi log chỉ để làm trường Trace ID luôn có giá trị. Hãy quyết định operation nào cần tracing và log nào là sự kiện độc lập.

### 1.2 Phân biệt trường correlation và attributes

Trong OTLP Logs, Trace ID và Span ID là trường cấp LogRecord. Một JSON log có thể chứa các key `trace_id` và `span_id` trong body hoặc attributes, nhưng điều đó không tự động có nghĩa backend đã nhận được top-level trace context.

Nếu dùng stdout/Filelog:
1. Ứng dụng ghi JSON có trace/span fields.
2. Filelog receiver parse JSON.
3. Các key có thể được giữ dưới dạng attributes hoặc body.
4. Nếu backend cần OTLP trace correlation, cần mapping chúng vào trường Trace ID/Span ID của LogRecord.
5. Kiểm tra output sau Collector để xác nhận mapping đã thành công.

Tên trường và cách hiển thị ở backend có thể khác nhau. Kiểm tra dữ liệu OTLP thực tế, không chỉ nhìn JSON trước khi gửi.

## 2. Kiểm tra log có được ghi trong active span không

Bước đầu tiên là xác minh lúc logger được gọi có Context chứa span hợp lệ hay không.

Ví dụ Java/Spring Boot:

~~~java
Span span = tracer.spanBuilder("orders.submit").startSpan();

try (Scope scope = span.makeCurrent()) {
    logger.info("Order accepted");
    orderService.submit(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Trong ví dụ, span được đặt làm current trong phạm vi try-with-resources. Log phát trong phạm vi này có thể nhận Trace ID/Span ID thông qua logging integration đã cấu hình. Scope được đóng khi rời block, sau đó span kết thúc.

Kiểm tra Context tại vị trí ghi log:

~~~java
SpanContext spanContext = Span.current().getSpanContext();

if (spanContext.isValid()) {
    logger.debug(
        "Active span exists; traceId={}, spanId={}",
        spanContext.getTraceId(),
        spanContext.getSpanId()
    );
} else {
    logger.debug("No active span at this log point");
}
~~~

Đoạn kiểm tra chỉ dùng để chẩn đoán trong môi trường test hoặc log kỹ thuật đã được kiểm soát. Không cần ghi Trace ID vào mọi message thủ công nếu appender/bridge có thể đưa Context vào LogRecord. Tránh tạo thêm bản sao của cùng giá trị trong body và attributes.

### 2.1 Kiểm tra thứ tự lifecycle

Các lỗi thường gặp:
- Log được ghi trước khi span được tạo.
- Span chưa được makeCurrent.
- Scope đã đóng trước khi logger được gọi.
- Span đã kết thúc trước khi background callback ghi log.
- Logger được gọi trong một thread không có Context của request.

Đặt log thử tại ba vị trí:
1. Ngay sau khi server span được tạo.
2. Trong business operation.
3. Trong callback/async task.

Nếu hai vị trí đầu có IDs nhưng vị trí thứ ba không có, nghi ngờ Context propagation qua async boundary.

## 3. Cấu hình Java/Spring Boot để thêm trace context vào logs

Có hai hướng phổ biến:

- Dùng OpenTelemetry Logs API/SDK để tạo LogRecord có Context.
- Dùng logging framework như SLF4J + Logback hoặc Log4j và integration/appender có hỗ trợ correlation.

Nếu dùng Java agent, auto-instrumentation có thể hỗ trợ đưa trace context vào MDC hoặc logging integration tùy framework, phiên bản agent và logging backend. Cần xác minh đúng phiên bản được hỗ trợ và kiểm tra key thực tế trong log output.

### 3.1 Logback pattern và MDC

Nếu integration đưa trace/span IDs vào MDC, Logback pattern có thể in các key đó. Ví dụ minh họa:

~~~xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>
        %d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX}
        %-5level
        [%thread]
        trace_id=%X{trace_id}
        span_id=%X{span_id}
        %logger{36} - %msg%n
      </pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
~~~

Tên MDC key trong ví dụ là `trace_id` và `span_id`; integration khác có thể dùng tên khác hoặc chỉ đưa chúng vào OTLP LogRecord. Kiểm tra tài liệu Java agent/appender đang triển khai và xem một log thật. Pattern chỉ in giá trị đang có trong MDC; nó không tự tạo hoặc propagate Context.

### 3.2 Structured JSON logs

Với JSON encoder, các trường correlation nên được đưa thành field riêng thay vì nối vào message:

~~~json
{
  "timestamp": "2026-12-05T10:30:00Z",
  "severity": "INFO",
  "message": "Order accepted",
  "service.name": "orders-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "app.log_event_id": "evt-test-001"
}
~~~

Đây là ví dụ payload minh họa. Tên field và cách encoder đọc MDC phụ thuộc thư viện. Nếu Collector Filelog parse JSON, kiểm tra trace/span keys có nằm trong attributes hay body. Muốn backend correlation hoạt động, cần ánh xạ đúng sang LogRecord Trace ID/Span ID, không chỉ giữ chúng như text.

### 3.3 OpenTelemetry Logs API

Khi dùng Logs API, có thể đặt Context hiện hành trực tiếp trên LogRecord:

~~~java
Logger otelLogger = openTelemetry.getLogsBridge()
    .get("com.example.orders", "2.3.0");

otelLogger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setBody("Order accepted")
    .setContext(Context.current())
    .setAttribute(
        AttributeKey.stringKey("app.operation"),
        "orders.submit"
    )
    .emit();
~~~

`setContext(Context.current())` giúp Logs SDK lấy SpanContext hiện hành nếu có. API/package và cách cấu hình LoggerProvider cần khớp với OpenTelemetry Java version. Nếu ứng dụng đã dùng SLF4J/Logback appender, không nhất thiết phải chuyển mọi log sang Logs API; hãy chọn một đường phát log rõ ràng và tránh phát cùng một event qua cả hai mà không chủ đích.

## 4. Kiểm tra Java agent và logging integration

Nếu dùng Java agent, xác minh:
- Agent JAR đúng version được gắn vào JVM.
- Logging framework/version được agent hỗ trợ.
- Logging instrumentation không bị disable.
- Appender/bridge thực sự hoạt động.
- MDC key được populate trong request có active span.
- Pattern/JSON encoder thực sự xuất các key.
- Agent và SDK không cấu hình hai đường export logs cùng lúc ngoài ý muốn.

Không kết luận agent đã thêm correlation chỉ vì startup log báo instrumentation được bật. Hãy phát một request test và kiểm tra log output thực tế.

### 4.1 Tách ba bước: Context, MDC và export

| Bước | Câu hỏi | Bằng chứng |
|---|---|---|
| Context | Có active span khi log được gọi không? | `Span.current().getSpanContext().isValid()` |
| MDC/LogRecord | Trace ID/Span ID có được gắn vào record không? | MDC dump trong test hoặc OTLP LogRecord |
| Export | Record có đến Collector/backend cùng các trường đó không? | Collector output và backend query |

Nếu Context hợp lệ nhưng MDC rỗng, kiểm tra logging instrumentation/appender. Nếu MDC có giá trị nhưng backend không correlate, kiểm tra JSON parser, OTLP mapping và backend field mapping.

## 5. Context bị mất trong async execution

Trong ứng dụng Spring Boot, Context có thể không tự đi qua mọi ranh giới:
- `@Async` và thread pool tự cấu hình.
- `CompletableFuture` chạy trên executor khác.
- Callback của thư viện.
- Scheduled task.
- Reactive pipeline nếu không có integration hỗ trợ.
- Message consumer chạy trong thread do framework quản lý.

Thread-local Context của thread request không tự động trở thành Context của mọi thread khác. Nếu log được ghi trong worker thread mà Context không được propagate, Trace ID/Span ID có thể trống.

### 5.1 Bọc task bằng Context hiện hành

Với executor tự quản lý, có thể capture Context trước khi submit task và wrap Runnable:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    logger.info("Background task started");
    backgroundService.process();
}));
~~~

Cách này truyền Context tại thời điểm submit vào task. Kiểm tra API và behavior theo phiên bản OpenTelemetry Context đang dùng. Nếu Java agent/framework đã instrument executor, tránh bọc propagation nhiều lần một cách không cần thiết.

### 5.2 Không tự giữ Trace ID trong biến global

Không lưu Trace ID vào static field hoặc singleton rồi đọc lại trong request khác. Nhiều request chạy đồng thời sẽ ghi đè nhau và có thể làm log gắn nhầm trace.

Không tự đặt MDC mà quên xóa sau request. Thread pool tái sử dụng thread; MDC cũ có thể rò sang request kế tiếp. Ưu tiên Context propagation được hỗ trợ và kiểm tra cleanup khi task hoàn tất.

### 5.3 Reactive và coroutine boundary

Trong Reactor/WebFlux, execution có thể chuyển thread qua operator. Context propagation cần integration tương thích giữa OpenTelemetry và Reactor. Với coroutine hoặc framework async khác, kiểm tra bridge tương ứng. Nếu chỉ dựa vào ThreadLocal, log ở downstream operator có thể mất hoặc dùng sai trace context.

Test cùng một request qua:
- Controller.
- Service method.
- `publishOn/subscribeOn` hoặc async boundary.
- Callback hoàn tất.
- Error handler.

Mỗi log thuộc cùng operation cần Trace ID nhất quán; Span ID có thể khác nếu log được ghi trong child span khác.

## 6. Trace ID không được propagate giữa các service

Một log downstream có thể thiếu Trace ID vì service downstream tạo trace mới thay vì tiếp tục trace nguồn. Kiểm tra distributed propagation:

1. Inbound request có header `traceparent` hợp lệ không?
2. HTTP server instrumentation có extract Context không?
3. Outbound HTTP client có inject Context không?
4. Gateway/proxy có xóa hoặc sửa header không?
5. Messaging producer/consumer có propagate trace context qua metadata không?
6. Baggage có bị nhầm với Trace Context không?

W3C Trace Context dùng `traceparent` và tùy chọn `tracestate`. Baggage là cơ chế khác, không thay thế Trace ID/Span ID. Không tự tạo header trace ID theo định dạng riêng nếu hệ thống đã dùng W3C propagation.

### 6.1 Kiểm tra qua hai service

Dùng request test có Trace ID đã biết. Kiểm tra:
- Server span của service A có Trace ID T.
- Client span của A có Trace ID T.
- Server span của service B có Trace ID T.
- Log tại service B có Trace ID T và Span ID của span đang active.
- Parent Span ID của B trỏ đến client span tương ứng.

Nếu service B có Trace ID khác, kiểm tra extraction/propagation. Nếu trace spans cùng Trace ID nhưng log không có ID, lỗi nằm ở logging Context hoặc mapping chứ không phải HTTP propagation.

## 7. Filelog giữ JSON fields nhưng backend vẫn thiếu correlation

Một tình huống phổ biến là ứng dụng ghi JSON ra stdout có `trace_id` và `span_id`, Collector Filelog đọc được dòng log, nhưng backend không có liên kết trace.

Nguyên nhân:
- JSON parser đặt các key thành log attributes.
- LogRecord top-level Trace ID/Span ID chưa được gán.
- Transform processor chưa mapping hoặc mapping sai kiểu/hex format.
- Backend chỉ nhận correlation từ OTLP fields, không tự parse attributes.
- Key trong JSON không khớp với key mà transform rule dùng.

Quy trình kiểm tra:
1. Đọc một JSON line ở stdout trong môi trường test.
2. Kiểm tra Filelog receiver đã parse đúng JSON chưa.
3. Quan sát LogRecord sau receiver.
4. Xác định trace/span đang nằm ở attributes hay top-level fields.
5. Nếu cần, dùng transform processor hỗ trợ để map đúng trường.
6. Quan sát output sau processor và trước exporter.
7. Kiểm tra backend mở được trace từ log.

Không chỉ đổi tên attribute thành `trace_id` rồi giả định correlation đã hoạt động. Kiểm tra data model sau biến đổi.

## 8. Phân biệt log thiếu trace ID với trace không tồn tại

Có bốn trường hợp:

| Quan sát | Khả năng | Hướng kiểm tra |
|---|---|---|
| Log có Trace ID và trace tồn tại | Correlation hoạt động | Kiểm tra Span ID nếu cần |
| Log có Trace ID nhưng không tìm thấy trace | Trace bị sampling/drop, tenant khác hoặc retention hết | Kiểm tra sampler, Collector và backend |
| Log không có Trace ID nhưng request có trace | Context/log mapping bị mất | Kiểm tra active span, MDC và appender |
| Log không có Trace ID và không có trace | Request chưa instrument, không có Context hoặc log ngoài request | Kiểm tra instrumentation và operation boundary |

Sampling có thể loại trace nhưng log vẫn được giữ. Khi đó log có thể chứa Trace ID không tìm thấy ở backend. Đây không phải lỗi thiếu ID; đó là khác biệt giữa log retention và trace sampling policy. Cần quyết định có giữ trace cho error log hay dùng log correlation cùng sampling policy phù hợp.

## 9. Vì sao cùng một log bị thu thập lặp?

Duplicate thường phát sinh khi cùng một sự kiện đi qua hơn một đường thu thập hoặc được gửi lại sau retry.

Các nguyên nhân phổ biến:

1. Ứng dụng export log qua OTLP và đồng thời ghi stdout; Collector vừa nhận OTLP vừa đọc stdout bằng Filelog.
2. Một log event được gửi qua hai appender OTLP.
3. Cùng appender được gắn vào logger con và root logger trong khi additivity vẫn bật.
4. Java agent logging integration và custom appender cùng export một event.
5. Sidecar và DaemonSet cùng đọc một file/container log.
6. Một receiver được nối vào nhiều pipeline và các nhánh đều export về cùng backend/tenant.
7. Hai Collector deployment cùng ingest một nguồn.
8. Filelog đọc lại file sau restart do checkpoint/offset không được giữ đúng.
9. Exporter retry sau timeout hoặc mất acknowledgement khiến backend có thể nhận bản gửi lại.
10. Query backend tìm đồng thời hai dataset/index có chứa cùng sự kiện.

~~~mermaid
flowchart TD
    A["Một log event trong ứng dụng"] --> B["OTLP appender"]
    A --> C["Console / stdout"]
    B --> D["OTLP receiver"]
    C --> E["Filelog receiver"]
    D --> F["Backend"]
    E --> F
    F --> G["Cùng event xuất hiện hai lần"]
~~~

Trong sơ đồ, hai nhánh đều hợp lệ về mặt kỹ thuật nhưng cùng gửi một event đến cùng backend. Cần chọn một nguồn authoritative cho mỗi loại log hoặc tách rõ tập sự kiện giữa các nguồn.

## 10. Chọn một chiến lược thu thập logs rõ ràng

Có hai mô hình phổ biến:

### 10.1 Ứng dụng gửi OTLP Logs

- Logging bridge/appender tạo OpenTelemetry LogRecord.
- Log record có Resource và trace context.
- OTLP exporter gửi đến Collector OTLP receiver.
- Collector xử lý và export đến backend.

Ưu điểm là trace context có thể nằm trực tiếp trong LogRecord. Cần kiểm tra appender, exporter và lifecycle SDK.

### 10.2 Ứng dụng ghi stdout/file, Collector dùng Filelog

- Ứng dụng ghi structured JSON.
- Container runtime lưu stdout/stderr.
- Filelog receiver đọc file/container log.
- Collector parse JSON và mapping correlation fields nếu cần.
- Collector export LogRecord đến backend.

Ưu điểm là ứng dụng không cần tự gửi log OTLP. Tuy nhiên, JSON fields cần được parse đúng và trace/span keys có thể cần mapping vào LogRecord context.

### 10.3 Không thu cùng một event qua cả hai đường nếu không chủ đích

Ví dụ pipeline có hai receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  filelog/app:
    include:
      - /var/log/containers/orders-api*.log

processors:
  batch: {}

exporters:
  otlp/backend:
    endpoint: logs-backend:4317

service:
  pipelines:
    logs/otlp:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
    logs/files:
      receivers: [filelog/app]
      processors: [batch]
      exporters: [otlp/backend]
~~~

Ví dụ minh họa hai pipeline riêng. Nếu cùng một ứng dụng gửi một log qua OTLP và ghi cùng log đó ra stdout, backend có thể nhận hai bản. Nếu chọn cả hai nguồn, phải phân chia loại sự kiện hoặc áp dụng deduplication có chủ đích.

Tên component Filelog và schema cần có trong Collector distribution đang chạy; xác minh version/component support trước khi triển khai.

## 11. Kiểm tra logging framework additivity và appender

Logback và Log4j hỗ trợ gắn appender vào logger cụ thể và logger root. Nếu một logger con gửi record đến appender riêng rồi tiếp tục propagate lên root, cùng event có thể được ghi hai lần tùy cấu hình.

Ví dụ cấu hình có nguy cơ duplicate:

~~~xml
<logger name="com.example.orders" level="INFO">
  <appender-ref ref="OTLP"/>
</logger>

<root level="INFO">
  <appender-ref ref="OTLP"/>
</root>
~~~

Nếu additivity vẫn bật, event từ `com.example.orders` có thể đến appender ở logger con và root. Cách xử lý là gắn appender ở một cấp phù hợp hoặc tắt additivity cho logger con khi có lý do rõ ràng.

Ví dụ minh họa:

~~~xml
<logger name="com.example.orders"
        level="INFO"
        additivity="false">
  <appender-ref ref="OTLP"/>
</logger>
~~~

Không áp dụng `additivity="false"` hàng loạt. Điều đó có thể làm mất log cần đi đến console/file appender. Kiểm tra toàn bộ logger hierarchy và danh sách appender đang hoạt động.

### 11.1 Kiểm tra số appender thực tế

Trong môi trường test:
- Liệt kê appender được gắn vào root logger.
- Kiểm tra logger package có appender riêng không.
- Kiểm tra additivity.
- Kiểm tra appender được khởi tạo một lần hay nhiều lần.
- Kiểm tra cùng event có được ghi ra console và OTLP không.
- Kiểm tra agent có thêm appender/bridge riêng không.

Một log xuất hiện hai lần trong console chưa chắc là Collector duplicate; có thể logging framework đã phát hai lần trước khi dữ liệu rời process.

## 12. Duplicate do Collector pipeline hoặc exporter

Sau khi vào Collector, một log có thể bị phân nhánh:
- Receiver được tham chiếu trong nhiều logs pipelines.
- Một pipeline có nhiều exporters cùng trỏ đến cùng backend.
- Hai pipeline khác nhau cùng gửi đến cùng tenant/index.
- Connector hoặc routing tạo thêm nhánh trùng.
- Hai Collector instance cùng nhận một nguồn.

Vẽ topology từ receiver đến exporter và ghi backend/tenant/index cuối cùng. Fan-out đến hai backend khác nhau có thể là chủ đích; hai đường đến cùng dataset thường cần review.

### 12.1 Phân biệt fan-out với duplicate

| Tình huống | Đánh giá |
|---|---|
| Một event gửi đến backend logs và archive riêng biệt | Fan-out có chủ đích |
| Một event gửi đến hai tenant khác nhau theo policy | Có thể hợp lệ |
| Một event đến cùng tenant/index qua OTLP và Filelog | Duplicate cần xử lý |
| Hai pipeline cùng export về một endpoint/tenant | Nguy cơ duplicate |
| Một message retry sau timeout | Có thể tạo duplicate tùy backend |

Không xóa một exporter chỉ vì có nhiều exporter. Trước tiên xác định mục tiêu từng đích và liệu chúng có cùng dữ liệu trong cùng phạm vi truy vấn hay không.

## 13. Duplicate do retry, restart và checkpoint

Exporter có thể retry khi gặp lỗi tạm thời. Nếu backend đã ghi event nhưng response bị mất, sender không biết lần gửi trước đã thành công và có thể gửi lại. OTLP/Collector không tạo bảo đảm exactly-once xuyên suốt mọi backend.

Filelog receiver cũng có thể đọc lại dữ liệu khi offset/checkpoint không được lưu bền vững hoặc file rotation/restart được xử lý không đúng. Kiểm tra storage extension và checkpoint behavior theo version receiver đang dùng.

Cần phân biệt:
- **Source duplicate:** ứng dụng phát cùng event nhiều lần.
- **Collection duplicate:** cùng file/log được hai receiver đọc.
- **Pipeline duplicate:** cùng input được đưa qua nhiều nhánh.
- **Delivery duplicate:** retry/replay tạo lần ingest lặp.
- **Query duplicate:** dashboard/query gộp nhiều index có cùng bản sao.

Mỗi loại có điểm sửa khác nhau. Dedup ở backend không thay thế việc loại bỏ đường thu thập trùng.

## 14. Xác định một log có phải bản sao hay là hai sự kiện hợp lệ

Hai log có cùng message không nhất thiết là duplicate. Ví dụ hai request khác nhau có thể cùng ghi "Order accepted". Cần so sánh nhiều trường:

| Trường | Cách dùng |
|---|---|
| Event ID do ứng dụng tạo | Khóa mạnh nếu mỗi lần phát có ID riêng và ổn định qua retry |
| Source identifier | Xác định OTLP appender, stdout/Filelog, audit stream |
| Timestamp | So sánh thời điểm sự kiện gốc |
| Observed timestamp | Xem thời điểm Collector quan sát record |
| Trace ID/Span ID | Xác định cùng operation hay khác operation |
| Resource | Service, instance, environment |
| Body/severity | So sánh nội dung và mức độ |
| Attributes | So sánh metadata nghiệp vụ/kỹ thuật đã được phép ghi |

Không có một universal log ID được mọi framework và backend tự tạo. Có thể thêm một event ID ổn định cho các event quan trọng, nhưng không dùng ID này làm metric label. Nếu không có event ID, fingerprint từ source, timestamp, trace/span, body và attributes chỉ là heuristic; tránh xóa nhầm hai sự kiện hợp lệ giống nhau.

### 14.1 Phân biệt Timestamp và ObservedTimestamp

Timestamp biểu diễn thời điểm sự kiện xảy ra theo nguồn. ObservedTimestamp biểu diễn thời điểm hệ thống telemetry quan sát record. Khi một record được gửi lại, hai giá trị có thể giúp nhận diện replay, nhưng backend/receiver có thể xử lý chúng khác nhau. Kiểm tra giá trị thực tế trong LogRecord thay vì giả định timestamp luôn được giữ nguyên qua mọi pipeline.

## 15. Quy trình chẩn đoán log thiếu Trace ID

Thực hiện theo thứ tự để khoanh vùng:

1. Tạo một request test có trace context hợp lệ.
2. Xác nhận server span được tạo và Trace ID có giá trị.
3. Ghi một log ngay trong active span.
4. Kiểm tra `Span.current()` tại vị trí logger.
5. Kiểm tra MDC hoặc LogRecord có Trace ID/Span ID chưa.
6. Nếu log đi qua Filelog, kiểm tra JSON parse và mapping.
7. Quan sát LogRecord sau Collector receiver.
8. Quan sát record sau processor.
9. Kiểm tra OTLP export payload hoặc backend fields.
10. Với request qua service khác, kiểm tra `traceparent` ở inbound/outbound boundary.
11. Với async task, kiểm tra Context propagation và cleanup.
12. Kiểm tra backend tenant, retention và sampling trước khi kết luận trace không tồn tại.

~~~mermaid
flowchart TD
    A["Log thiếu Trace ID"] --> B{"Có active span tại log point?"}
    B -->|Không| C["Kiểm tra lifecycle / instrumentation"]
    B -->|Có| D{"MDC hoặc LogRecord có IDs?"}
    D -->|Không| E["Kiểm tra appender / bridge / Context"]
    D -->|Có| F{"Collector LogRecord có top-level IDs?"}
    F -->|Không| G["Kiểm tra Filelog parse và mapping"]
    F -->|Có| H{"Backend correlate được?"}
    H -->|Không| I["Kiểm tra export, tenant, backend mapping"]
    H -->|Có| J["Correlation hoạt động"]
~~~

Không sửa Collector trước khi biết Trace ID đã tồn tại trong process hay chưa. Nếu Context không có ở nguồn, transform processor không thể suy ra span chính xác từ một message bất kỳ.

## 16. Quy trình chẩn đoán logs bị thu thập lặp

1. Chọn một event canary có ID duy nhất.
2. Ghi lại số lần event được phát tại logging framework.
3. Xác định appender đang nhận event.
4. Kiểm tra event có đồng thời đi vào OTLP và stdout/file không.
5. Kiểm tra Collector receivers đang đọc nguồn nào.
6. Vẽ các logs pipelines và exporter destinations.
7. Kiểm tra sidecar/DaemonSet có cùng đọc file không.
8. Kiểm tra filelog checkpoint và restart behavior.
9. Kiểm tra retry/export failure và backend ingestion response.
10. Kiểm tra query có gộp nhiều index/tenant chứa cùng record không.
11. Loại một đường thu thập trong test và xác nhận count còn một.
12. Chạy lại sau restart để kiểm tra duplicate replay.

~~~mermaid
flowchart TD
    A["Một canary log xuất hiện nhiều lần"] --> B["Đếm tại ứng dụng"]
    B --> C{"Ứng dụng đã phát nhiều lần?"}
    C -->|Có| D["Kiểm tra logger hierarchy / appender"]
    C -->|Không| E["Kiểm tra các receiver / source"]
    E --> F{"Có nhiều đường thu thập?"}
    F -->|Có| G["Chọn một nguồn hoặc tách event sets"]
    F -->|Không| H["Kiểm tra pipeline / exporter"]
    H --> I{"Có retry hoặc replay?"}
    I -->|Có| J["Kiểm tra acknowledgement / checkpoint"]
    I -->|Không| K["Kiểm tra backend ingest và query"]
    D --> L["Chạy lại canary"]
    G --> L
    J --> L
    K --> L
~~~

Đếm record ở từng boundary giúp xác định điểm đầu tiên số lượng tăng. Nếu app phát một lần nhưng Collector nhận hai lần, tìm hai receiver/source. Nếu Collector nhận một lần nhưng backend có hai bản, xem exporter, retry, backend ingest và query.

## 17. Dùng canary để kiểm chứng correlation và duplicate

Tạo một log test có định danh riêng:

~~~java
logger.info(
    "OTel correlation canary app.log_event_id={}",
    "evt-test-001"
);
~~~

Phát log trong active span của một request test. Nếu cần test nhiều đường thu thập, dùng cùng event ID để xác định các bản sao của cùng một sự kiện.

Kỳ vọng:
- Một log event được phát tại ứng dụng.
- Log thuộc request có Trace ID và Span ID.
- Collector nhận số record theo thiết kế nguồn.
- Backend có đúng số bản ghi mong muốn trong cùng tenant/index.
- Trace ID mở được trace nếu trace được giữ.
- Không có bản sao từ stdout/OTLP ngoài chủ đích.

Có thể thêm attribute ổn định `app.log_source` như `otlp` hoặc `stdout` trong test để xác định đường đi. Không đưa source identifier động hoặc event ID vào metric dimensions.

### 17.1 Test request có và không có span

Dùng hai trường hợp:
1. Log bên trong active span: phải có Trace ID/Span ID.
2. Log startup hoặc ngoài request: có thể không có IDs và đây là expected.

Test này giúp tránh coi mọi log thiếu Trace ID là lỗi. Chỉ log thuộc operation cần correlation mới cần assertion bắt buộc.

### 17.2 Test async boundary

Tạo request có server span, submit một task qua executor, ghi log trong task. Chạy hai biến thể:
- Executor có Context propagation.
- Executor không propagate Context (test đối chứng).

Xác nhận log ở task được wrap có Trace ID đúng; test đối chứng cho thấy Context không tự xuất hiện khi thread boundary không được instrument/wrap.

## 18. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Mọi log đều thiếu Trace ID | Chưa có logging correlation integration | Cấu hình Java agent/appender/Logs API |
| Chỉ log trong async thiếu IDs | Context không propagate | Instrument/wrap executor hoặc framework |
| MDC có IDs nhưng OTLP log không có | Appender không chuyển MDC sang LogRecord | Kiểm tra logging bridge/mapping |
| JSON có trace_id nhưng backend không link | Field chỉ nằm trong attributes/body | Map sang top-level LogRecord Trace ID |
| Downstream service có trace khác | traceparent không được extract/inject | Kiểm tra HTTP/messaging propagation |
| Trace ID có nhưng trace không tìm thấy | Sampling, retention, tenant hoặc trace export failure | Kiểm tra sampling và backend |
| Mỗi log xuất hiện hai lần | OTLP + stdout/Filelog | Chọn một đường cho cùng event |
| Log chỉ duplicate ở package cụ thể | Appender ở child và root logger | Kiểm tra additivity |
| Duplicate sau restart | Filelog checkpoint/replay hoặc persistent queue | Kiểm tra storage/offset và restart |
| Duplicate sau timeout | Export retry sau acknowledgement không rõ | Kiểm tra retry/backend idempotency |
| Duplicate chỉ trong dashboard | Query gộp nhiều index | Kiểm tra datasource và index overlap |
| Count tăng ở Collector pipeline | Receiver reuse/fan-out đến cùng backend | Review pipeline graph và exporter targets |

## 19. Các chỉ số và log vận hành cần quan sát

Để phân biệt correlation failure với collection duplication, theo dõi:
- Số log records ứng dụng phát theo source.
- Số OTLP log records được receiver chấp nhận.
- Số Filelog records được đọc.
- Số records đi vào và ra khỏi processors.
- Exporter sent, send_failed và enqueue_failed.
- Queue size, retry count và storage errors.
- Tỷ lệ log records có Trace ID/Span ID khi expected.
- Số canary event ID duy nhất và số lần xuất hiện mỗi ID.
- Backend rejected records và ingest latency.

Tên internal metric thay đổi theo Collector/exporter version. Dùng internal telemetry của bản triển khai và so sánh accepted/sent/drop theo từng stage. Không suy luận duplicate chỉ từ tổng ingest bytes.

### 19.1 Phân đoạn theo source

Gắn nhãn nguồn ổn định khi có thể:
- `app.otlp`
- `container.stdout`
- `filelog.application`
- `audit.pipeline`

Các giá trị này giúp biết record đến từ đường nào. Tránh tạo source label chứa pod UID/request ID nếu dùng trong metrics, vì cardinality có thể tăng nhanh.

## 20. Quy trình sửa và triển khai an toàn

Khi đã xác định nguyên nhân:
1. Sửa đúng boundary: Context, logging integration, appender, receiver, pipeline hoặc backend.
2. Giữ một đường authoritative cho mỗi loại log event.
3. Nếu cần hai đường, tách loại sự kiện hoặc dataset rõ ràng.
4. Bảo đảm trace/span fields được map đúng data model.
5. Thêm test canary cho correlation và duplicate count.
6. Triển khai ở một service/replica trước.
7. Theo dõi log volume, missing-correlation ratio và duplicate ratio.
8. Mở rộng sau khi xác nhận.
9. Có rollback cho appender/receiver/pipeline config.
10. Ghi lại đường thu thập chuẩn trong runbook.

Không bật đồng thời nhiều logging exporter và Filelog receiver trên production chỉ để "thử xem đường nào chạy". Dùng fixture ở staging để so sánh rồi chọn kiến trúc rõ ràng.

## 21. Checklist nghiệm thu

### Trace correlation
- [ ] Request cần tracing tạo active span hợp lệ.
- [ ] Logger được gọi trong đúng Context.
- [ ] Logging integration đưa Trace ID/Span ID vào LogRecord hoặc MDC.
- [ ] Async task được propagate Context đúng.
- [ ] W3C traceparent được truyền qua service boundary.
- [ ] Filelog JSON fields được map vào LogRecord context nếu dùng file collection.
- [ ] Backend mở được trace/span từ log khi trace được giữ.

### Collection path
- [ ] Mỗi log event có nguồn thu thập authoritative.
- [ ] OTLP và stdout/Filelog không thu cùng event ngoài chủ đích.
- [ ] Logger hierarchy không gắn appender lặp.
- [ ] Sidecar/DaemonSet không đọc cùng file trùng.
- [ ] Collector pipeline không export cùng event hai lần đến cùng dataset.
- [ ] Filelog checkpoint/restart behavior được xác minh.
- [ ] Retry/replay và backend query overlap được kiểm tra.

### Verification
- [ ] Canary log có event ID duy nhất.
- [ ] Log trong active span có Trace ID/Span ID.
- [ ] Log ngoài span được phép không có IDs.
- [ ] Số record ở từng boundary được đối chiếu.
- [ ] Backend có đúng số bản ghi mong muốn.
- [ ] Missing-correlation và duplicate metrics được theo dõi.
- [ ] Có regression test sau thay đổi agent/appender/Collector.

Logs thiếu Trace ID thường bắt nguồn từ việc không có active span, Context bị mất ở async/service boundary hoặc logging integration không đưa trace context vào LogRecord. Logs bị thu thập lặp thường bắt nguồn từ nhiều appender, OTLP kết hợp stdout/Filelog, pipeline/exporter trùng, replay hoặc retry. Hãy kiểm tra theo từng boundary, xác minh Trace ID/Span ID ở đúng trường của LogRecord và dùng canary event ID để đếm số bản ghi. Khi ứng dụng có một chiến lược log collection rõ ràng, Context propagation được kiểm thử và mọi đường export được đối chiếu, backend sẽ có correlation đáng tin cậy mà không phát sinh duplicate ngoài ý muốn.