# Ngữ cảnh chung giúp liên kết các tín hiệu như thế nào

Một yêu cầu trong ứng dụng Java/Spring Boot có thể tạo ra nhiều dấu vết quan sát: một trace ghi lại đường đi qua các dịch vụ, các metric đo thời gian và số lượng, còn log mô tả sự kiện xảy ra tại từng bước. Nếu mỗi tín hiệu được thu thập riêng lẻ, người vận hành sẽ khó trả lời những câu hỏi như: request chậm này đi qua dịch vụ nào, log lỗi thuộc span nào, hay mức tăng độ trễ có liên quan đến một nhóm request cụ thể hay không.

OpenTelemetry giải quyết phần liên kết bằng **context** và cơ chế **propagation**. Context mang thông tin gắn với luồng thực thi hiện tại; propagation truyền phần thông tin cần thiết qua ranh giới tiến trình hoặc dịch vụ. Khi instrumentation sử dụng cùng context, traces, logs và một số dữ liệu metrics có thể tham chiếu đến cùng hoạt động. Các semantic conventions bổ sung cách đặt tên thống nhất để truy vấn những tín hiệu đó trên nhiều dịch vụ.

Ngữ cảnh chung không biến traces, metrics và logs thành một loại dữ liệu duy nhất. Mỗi tín hiệu vẫn có mục đích, cấu trúc và cách lưu trữ riêng. Context cung cấp mối liên hệ để ta chuyển từ một tín hiệu sang tín hiệu khác khi điều tra.

## 1. Vấn đề khi các tín hiệu đứng riêng lẻ

Giả sử một request `POST /orders` đi vào API Gateway, được chuyển đến Order Service, rồi Order Service gọi Payment Service và Inventory Service. Trong quá trình xử lý:

- Trace ghi nhận các span cho request HTTP, thao tác tạo đơn, gọi thanh toán và kiểm tra tồn kho.
- Metrics ghi nhận thời gian xử lý HTTP, độ trễ truy vấn cơ sở dữ liệu, số request lỗi và số lượng request đang hoạt động.
- Logs ghi nhận việc nhận đơn, kết quả thanh toán, lỗi kết nối hoặc quyết định nghiệp vụ.

Nếu không có thông tin tương quan, log của Payment Service có thể chỉ cho biết một giao dịch thất bại. Metric có thể cho thấy độ trễ thanh toán tăng, nhưng không chỉ ra request nào chịu ảnh hưởng. Trace có thể ghi nhận một request chậm, song người vận hành phải tự tìm log tương ứng trong lượng log rất lớn.

Khi các tín hiệu được liên kết, người vận hành có thể mở một trace cụ thể, xem các span con, rồi lọc logs theo `trace_id` hoặc `span_id`. Từ một metric có exemplar, họ có thể mở trace đại diện cho một phép đo bất thường. Từ log lỗi, họ có thể đi ngược về span và các lời gọi trước đó trong cùng trace.

## 2. Context trong OpenTelemetry là gì?

Trong OpenTelemetry, `Context` là một cấu trúc mang các giá trị gắn với một điểm thực thi. Context thường chứa span hiện tại và có thể chứa những giá trị khác được các thành phần instrumentation sử dụng. Các thao tác tạo context mới thường kế thừa context hiện tại rồi bổ sung hoặc thay đổi một giá trị; context được thiết kế theo hướng bất biến để tránh việc một thành phần vô tình thay đổi dữ liệu của thành phần khác.

Trong Java, `Context.current()` trả về context đang có hiệu lực tại thời điểm gọi. Khi một span trở thành span hiện tại, các instrumentation chạy bên trong phạm vi đó có thể lấy span để tạo span con hoặc thêm thông tin tương quan. Phạm vi hiệu lực thường được quản lý bằng `Scope` và khối `try-with-resources`, nhờ đó context trước đó được khôi phục khi rời khỏi khối.

```java
Span span = tracer.spanBuilder("order.validate").startSpan();
try (Scope scope = span.makeCurrent()) {
    // Các instrumentation được gọi trong phạm vi này nhìn thấy span hiện tại.
    validateOrder(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Đoạn mã minh họa vòng đời của một span thủ công. Trong ứng dụng đã bật OpenTelemetry Java Agent hoặc Spring Boot instrumentation phù hợp, nhiều span cho HTTP server, HTTP client, JDBC và framework có thể được tạo tự động. Span thủ công nên bổ sung thông tin nghiệp vụ mà instrumentation tự động không thể suy ra, chẳng hạn bước xác thực đơn hàng hoặc tính phí vận chuyển.

`SpanContext` là phần thông tin nhận dạng của một span trong trace. Nó bao gồm `trace_id`, `span_id`, cờ sampled và có thể có `trace_state`. Các span thuộc cùng một trace chia sẻ `trace_id`, còn mỗi span có `span_id` riêng. Quan hệ cha-con giữa các span mô tả cấu trúc xử lý. `SpanContext` có thể được truyền qua mạng mà không cần truyền toàn bộ đối tượng `Span` hoặc dữ liệu nội bộ của tiến trình.

Context cũng cần được phân biệt với **Resource**. Resource mô tả thực thể phát telemetry, ví dụ tên dịch vụ, phiên bản và môi trường triển khai. Những thuộc tính như `service.name` thường giữ nguyên trong suốt vòng đời của tiến trình. Context lại thay đổi theo luồng xử lý và thường mang span hiện tại của từng request. Resource trả lời “thành phần nào phát dữ liệu?”, còn context giúp trả lời “dữ liệu này thuộc hoạt động nào?”.

## 3. Propagation truyền mối liên hệ qua các dịch vụ

Context trong bộ nhớ của một tiến trình không tự xuất hiện trong tiến trình khác. Khi một request rời Order Service để gọi Payment Service, instrumentation phải mã hóa thông tin trace vào metadata của lời gọi đi và giải mã metadata ở phía nhận. Quá trình này được gọi là propagation.

Với HTTP, OpenTelemetry thường sử dụng chuẩn W3C Trace Context. Header `traceparent` mang phiên bản, trace ID, parent ID và trace flags. Header `tracestate` có thể mang thông tin bổ sung theo hệ sinh thái vendor. W3C Baggage là chuẩn riêng để truyền các cặp key-value do ứng dụng lựa chọn.

Ví dụ minh họa một header `traceparent`:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong ví dụ, `4bf92f3577b34da6a3ce929d0e0e4736` là trace ID; `00f067aa0ba902b7` là ID của span cha được gửi trong lời gọi; cờ cuối `01` biểu thị trạng thái sampled. Đây là ví dụ định dạng, không phải ID cần cố định trong ứng dụng.

Khi Payment Service nhận request, propagator trích xuất metadata và tạo context từ xa. Instrumentation HTTP server dùng context đó làm quan hệ cha cho span xử lý ở Payment Service. Span mới có `trace_id` giống trace ban đầu, nhưng có `span_id` mới. Khi Payment Service gọi một dịch vụ tiếp theo, nó lại truyền context hiện tại trong header của request đi.

```mermaid
sequenceDiagram
    participant Client
    participant Gateway as API Gateway
    participant Order as Order Service
    participant Payment as Payment Service
    Client->>Gateway: POST /orders
    Gateway->>Order: HTTP request + trace context
    Order->>Payment: HTTP request + trace context
    Payment-->>Order: Kết quả thanh toán
    Order-->>Gateway: Kết quả tạo đơn
    Gateway-->>Client: HTTP response
```

Các span được tạo ở từng dịch vụ có thể nằm trong cùng trace nếu context được truyền và trích xuất đúng cách. Nếu một dịch vụ không hỗ trợ propagation, trace có thể bị tách thành nhiều phần độc lập. Khi đó, logs và metrics ở dịch vụ bị đứt mạch cũng khó liên kết với trace ban đầu.

Trong ứng dụng Spring Boot, ưu tiên dùng instrumentation đã hỗ trợ cho server, HTTP client, messaging và thư viện truy cập dữ liệu. Instrumentation tự động thường xử lý việc inject và extract context cho các thư viện được hỗ trợ. Với transport hoặc thư viện nội bộ chưa được hỗ trợ, có thể dùng `TextMapPropagator` của OpenTelemetry để truyền context qua carrier tương ứng:

```java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

// Phía gửi: inject context hiện tại vào header của request.
propagator.inject(Context.current(), headers,
    (carrier, key, value) -> carrier.put(key, value));

// Phía nhận: extract header để tạo context cho xử lý tiếp theo.
Context extracted = propagator.extract(Context.current(), headers,
    new TextMapGetter<Map<String, String>>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    });
```

Đây là ví dụ rút gọn về API; `headers` là carrier của transport thực tế và cần được thay bằng kiểu dữ liệu phù hợp. Ở phía nhận, phần xử lý phải chạy trong context đã extract, ví dụ tạo scope từ `extracted.makeCurrent()` trong một khối `try-with-resources`. Không nên tự tạo trace ID mới cho từng lời gọi nếu mục tiêu là giữ quan hệ của cùng một request.

Propagation cũng áp dụng cho messaging. Với Kafka hoặc hàng đợi tương tự, metadata trace được ghi vào message headers khi publish và được extract khi consumer xử lý message. Consumer có thể tiếp tục trace của producer hoặc tạo quan hệ liên kết phù hợp với mô hình xử lý. Với tác vụ chạy nền, cần xác định rõ context nào được truyền từ request khởi tạo sang tác vụ và context nào thuộc lần xử lý độc lập.

## 4. Context liên kết traces, logs và metrics ra sao?

Mỗi tín hiệu có một cách liên kết phù hợp với đặc điểm dữ liệu của nó.

| Tín hiệu | Thông tin liên kết | Cách sử dụng |
|---|---|---|
| Traces | `trace_id`, `span_id`, quan hệ cha-con | Ghép các thao tác thành đường đi của một request và xác định span gây chậm hoặc lỗi |
| Logs | `trace_id`, `span_id` trong các trường có cấu trúc | Tìm log thuộc một trace hoặc một span cụ thể |
| Metrics | Resource, metric attributes và exemplar có trace context | Phân tích xu hướng tổng thể rồi mở một trace đại diện từ phép đo |

### Traces: cấu trúc của một lần xử lý

Trace mô tả một hoạt động xuyên qua một hoặc nhiều thành phần. Mỗi span biểu diễn một thao tác có thời điểm bắt đầu, thời điểm kết thúc, thuộc tính, sự kiện, trạng thái và quan hệ với span khác. `trace_id` là khóa tương quan ở cấp trace; `span_id` xác định thao tác cụ thể. Vì vậy, nhiều span trong một request có thể được nhóm lại dù chúng được tạo ở các tiến trình khác nhau.

### Logs: gắn sự kiện với span hiện tại

Khi ứng dụng ghi log trong lúc một span đang có hiệu lực, logging instrumentation có thể bổ sung `trace_id` và `span_id` vào bản ghi log. Với Java, cách triển khai cụ thể phụ thuộc logging framework và cấu hình instrumentation; một số cấu hình đưa các giá trị này vào MDC để pattern hoặc JSON encoder ghi chúng thành trường riêng.

Ví dụ một log có cấu trúc:

```json
{
  "timestamp": "2026-12-05T07:20:15Z",
  "severity": "ERROR",
  "message": "Payment authorization failed",
  "service.name": "payment-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "payment.provider": "example-provider"
}
```

Khi tìm thấy log lỗi, người vận hành có thể dùng `trace_id` để mở trace tương ứng và dùng `span_id` để xác định span phát sinh log. Log vẫn hữu ích khi không có trace, nhưng trường tương quan có thể rỗng nếu không có span hiện tại, trace bị loại bởi sampling hoặc pipeline logging không ghi các trường đó.

### Metrics: tổng hợp dữ liệu và dùng exemplar

Metrics thường được tổng hợp theo thời gian và theo các thuộc tính có số lượng giá trị hữu hạn, chẳng hạn HTTP method, route hoặc status code. Một metric như histogram thời gian xử lý có thể cho biết p95 tăng, nhưng mỗi phép đo riêng lẻ không nhất thiết được lưu cùng toàn bộ trace context.

OpenTelemetry hỗ trợ **exemplar**: một mẫu tham chiếu được gắn với một phép đo và có thể mang trace ID cùng span ID. Backend hỗ trợ exemplar có thể hiển thị liên kết từ điểm dữ liệu metric đến trace tương ứng. Exemplar giúp chuyển từ dấu hiệu tổng thể trên biểu đồ sang một ví dụ xử lý cụ thể. Khả năng hiển thị và truy vấn exemplar phụ thuộc SDK, exporter, định dạng lưu trữ và backend.

Không nên thêm `trace_id` hoặc `span_id` làm label/attribute thông thường của metric. Mỗi request có thể tạo ra giá trị mới, khiến số chuỗi thời gian tăng rất nhanh, tiêu tốn bộ nhớ và làm truy vấn kém hiệu quả. Hãy dùng exemplar cho liên kết đến trace; giữ metric attributes ở mức chiều phân tích có cardinality phù hợp như route đã chuẩn hóa, method, status class hoặc tên thao tác.

## 5. Baggage mang thông tin xuyên dịch vụ

Ngoài trace context, OpenTelemetry có khái niệm **Baggage** để truyền các cặp key-value do ứng dụng định nghĩa qua ranh giới dịch vụ. Ví dụ, một ứng dụng có thể truyền `tenant.tier=gold` hoặc `workflow.name=checkout` để thành phần downstream biết thêm ngữ cảnh nghiệp vụ.

Baggage không đồng nghĩa với span attributes. Trace context xác định trace và quan hệ span; baggage mang dữ liệu bổ sung; span attributes mô tả một span cụ thể; Resource mô tả dịch vụ phát telemetry. Baggage cũng không tự động trở thành thuộc tính của traces, logs hay metrics. Nếu muốn ghi một giá trị baggage vào span hoặc log, ứng dụng cần chủ động đọc và thêm nó vào tín hiệu tương ứng.

Chỉ truyền các giá trị thực sự cần thiết. Không đưa token xác thực, mật khẩu, dữ liệu cá nhân, thông tin thanh toán hoặc dữ liệu bí mật vào baggage. Header baggage có thể đi qua nhiều dịch vụ và hệ thống trung gian, vì vậy cần xem nó như dữ liệu có thể bị quan sát ở nhiều nơi. Nên giới hạn kích thước, số lượng phần tử và phạm vi truyền; kiểm tra hoặc loại bỏ các giá trị không đáng tin cậy ở ranh giới hệ thống. Baggage không phải cơ chế phân quyền hay kênh truyền bí mật.

## 6. Áp dụng trong ứng dụng Java/Spring Boot

Để các tín hiệu liên kết nhất quán, cấu hình cần thống nhất từ lúc tạo telemetry đến lúc xuất dữ liệu.

### Bật instrumentation tự động trước

OpenTelemetry Java Agent hoặc Spring Boot instrumentation có thể tự động tạo span và truyền context cho các thư viện được hỗ trợ. Khi lựa chọn cách triển khai, cần kiểm tra phiên bản agent/starter, phiên bản Spring Boot và các thư viện HTTP, database, messaging thực tế của ứng dụng. Tránh bật đồng thời nhiều cơ chế instrumentation cho cùng một thư viện nếu chúng tạo span trùng lặp.

Đặt Resource attributes ổn định cho từng dịch vụ, tối thiểu gồm `service.name` và thường gồm `service.version`, `service.namespace` hoặc `deployment.environment.name` khi phù hợp. Nhờ đó, backend có thể phân biệt telemetry từ `order-service` và `payment-service`, kể cả khi cả hai cùng xuất hiện trong một trace.

### Tạo span cho bước nghiệp vụ

Instrumentation tự động thường biết request đi vào endpoint nào và gọi thư viện nào. Nó không nhất thiết biết ý nghĩa của các bước nghiệp vụ. Có thể tạo span thủ công quanh một thao tác có ý nghĩa, đặt tên ổn định như `order.validate` hoặc `payment.authorize`, rồi thêm các thuộc tính cần thiết.

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("payment.method", paymentMethod);
    return paymentGateway.authorize(paymentRequest);
} catch (PaymentException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Tên span nên mô tả loại thao tác và có tính ổn định. Không đưa mã đơn hàng hoặc ID người dùng vào tên span vì điều đó làm tên span biến thành giá trị có cardinality cao. Nếu cần điều tra một thực thể cụ thể, có thể cân nhắc attribute trên trace hoặc log theo chính sách dữ liệu của hệ thống; không sao chép các ID có cardinality cao thành metric labels.

### Giữ context qua xử lý bất đồng bộ

Một lỗi phổ biến là context bị mất khi công việc chuyển sang thread khác. Context hiện tại trong Java thường được quản lý theo phạm vi thực thi; việc gọi một `Executor` tùy chỉnh, callback hoặc API bất đồng bộ không tự đảm bảo context được truyền đúng.

Với tác vụ `Runnable`, có thể chụp context tại nơi gửi tác vụ và bọc tác vụ bằng context đó:

```java
Context parentContext = Context.current();
executor.execute(parentContext.wrap(() -> {
    // Span hiện tại trong tác vụ kế thừa context đã chụp.
    processInBackground();
}));
```

Với `CompletableFuture`, có thể dùng executor đã được bọc context hoặc bọc callback một cách tường minh. Với Spring WebFlux/Reactor, cần dùng instrumentation tương thích với Reactor Context và phiên bản thư viện đang chạy; không giả định rằng ThreadLocal luôn đại diện cho request hiện tại khi luồng xử lý đổi thread. Cần kiểm thử cả đường thành công, lỗi và retry để xác nhận trace không bị đứt hoặc gắn nhầm.

### Đưa trace context vào logs

Chọn logging instrumentation hoặc cấu hình tích hợp phù hợp với Logback/Log4j2 và định dạng log đang dùng. Bản ghi nên có trường `trace_id` và `span_id` tách biệt, cùng các trường Resource như `service.name`. Với log JSON, trường riêng thường dễ lọc và lập chỉ mục hơn một chuỗi văn bản ghép trong message.

Không tự tạo một trace ID ngẫu nhiên trong logger để lấp trường bị thiếu. Nếu không có context, cần tìm nguyên nhân ở instrumentation, propagation hoặc ranh giới bất đồng bộ. Tự tạo ID tại thời điểm ghi log sẽ tạo một khóa trông có vẻ hợp lệ nhưng không liên kết đến trace thực.

### Định nghĩa metric có thể phân tích

Chọn tên metric và thuộc tính theo semantic conventions phù hợp với loại tín hiệu. Ví dụ, HTTP server duration có thể được phân tích theo method, route đã chuẩn hóa và response status code. Dùng route template như `/orders/{orderId}` thay cho URL chứa ID thực tế để tránh tạo quá nhiều chuỗi thời gian.

Nếu muốn chuyển từ biểu đồ latency sang trace, hãy xác nhận pipeline hỗ trợ exemplar từ SDK đến backend. Việc bật exemplar không thay thế cho việc thiết kế metric attributes có cardinality hợp lý.

## 7. Semantic conventions tạo ngôn ngữ chung

Context giúp xác định tín hiệu thuộc cùng hoạt động; semantic conventions giúp các dịch vụ diễn đạt thông tin theo cùng một cách. Nếu mỗi dịch vụ đặt tên khác nhau cho cùng một khái niệm, truy vấn liên dịch vụ sẽ khó duy trì dù trace ID đã được truyền chính xác.

Một số nhóm thuộc tính thường gặp:

| Phạm vi | Ví dụ thuộc tính | Ý nghĩa |
|---|---|---|
| Resource | `service.name`, `service.version`, `deployment.environment.name` | Dịch vụ, phiên bản và môi trường phát telemetry |
| HTTP | `http.request.method`, `http.route`, `http.response.status_code` | Phương thức, route và mã trạng thái của thao tác HTTP |
| Span nghiệp vụ | `payment.method`, `order.type` | Ngữ cảnh của thao tác nghiệp vụ cụ thể |
| Log correlation | `trace_id`, `span_id` | Liên kết bản ghi log với trace và span |

Hãy dùng tên thuộc tính theo phiên bản OpenTelemetry Semantic Conventions mà dự án đang áp dụng; các quy ước có thể được cập nhật giữa các phiên bản. Tránh tự đặt tên khác cho một thuộc tính đã có quy ước tương ứng nếu không có lý do rõ ràng. Khi nâng cấp convention, cần nâng cấp instrumentation và dashboard/truy vấn liên quan một cách có kiểm soát.

## 8. Sampling và những giới hạn của liên kết

Sampling quyết định trace nào được ghi nhận hoặc xuất đi. Với head sampling, quyết định thường được đưa ra ở đầu trace và có thể được truyền qua trace flags để các dịch vụ downstream tuân theo. Cấu hình không nhất quán có thể khiến một số dịch vụ ghi trace trong khi dịch vụ khác bỏ qua. Tail sampling có thể ra quyết định sau khi Collector nhận các span, nhưng cần cấu hình pipeline và lưu ý rằng các span của cùng trace phải đến được nơi ra quyết định trong thời gian phù hợp.

Log có `trace_id` vẫn có thể tồn tại khi trace tương ứng không được lưu do sampling hoặc do pipeline trace bị lỗi. Tương tự, một metric exemplar có thể tham chiếu đến trace mà backend không còn giữ. Vì vậy, liên kết là khả năng hỗ trợ điều tra, không phải cam kết rằng mọi log hoặc mọi phép đo đều luôn có trace đầy đủ.

Một số tình huống làm mất liên kết cần được kiểm tra:

- HTTP client hoặc messaging producer không inject context, hoặc consumer không extract metadata.
- Tác vụ chuyển thread hoặc chạy nền mà không truyền context phù hợp.
- Logging pipeline không ghi `trace_id` và `span_id`, hoặc MDC bị xóa quá sớm.
- Metric pipeline loại bỏ exemplar hoặc backend không hỗ trợ hiển thị exemplar.
- Collector processor, exporter hoặc bộ lọc làm mất thuộc tính cần thiết.
- Sampling khiến trace không được giữ, dù log và metric vẫn được xuất.
- Context đến từ một ranh giới không đáng tin cậy và chứa baggage không được kiểm soát.

## 9. Vai trò của OpenTelemetry Collector

Collector nhận telemetry từ các ứng dụng, xử lý theo pipeline rồi xuất đến một hoặc nhiều backend. Nó có thể batch, lọc, bổ sung hoặc chuẩn hóa một số thuộc tính, chuyển đổi định dạng và định tuyến dữ liệu. Collector giúp quản lý đường xuất telemetry tập trung, nhưng không thể tự khôi phục quan hệ trace đã bị mất trước khi dữ liệu đến Collector.

Để giữ liên kết, cần bảo đảm pipeline nhận và xuất đủ các trường `trace_id`, `span_id`, Resource attributes và exemplar mà backend cần. Khi thêm processor hoặc filter, hãy kiểm tra chúng có vô tình xóa các trường tương quan hay không. Traces, logs và metrics có thể đi qua các pipeline hoặc exporter khác nhau; cấu hình backend phải dùng chung quy ước Resource và trường tương quan để việc chuyển từ tín hiệu này sang tín hiệu khác hoạt động.

## 10. Cách kiểm tra một hệ thống có liên kết đúng

Có thể kiểm tra theo một request thử nghiệm xuyên qua ít nhất hai dịch vụ:

1. Gửi request có thể nhận diện được, rồi xác nhận dịch vụ đầu tiên tạo server span.
2. Kiểm tra lời gọi downstream có mang `traceparent` và dịch vụ nhận tạo span con trong cùng `trace_id`.
3. Tìm một log được ghi bên trong span và xác nhận `trace_id`, `span_id` khớp với trace/span tương ứng.
4. Xem metric tổng hợp có Resource và attributes mong muốn; nếu pipeline hỗ trợ exemplar, xác nhận exemplar có thể mở trace.
5. Lặp lại với lỗi, retry và tác vụ bất đồng bộ để tìm những ranh giới dễ làm mất context.
6. Kiểm tra dashboard hoặc truy vấn có thể lọc theo `service.name`, `trace_id` và các semantic attributes thống nhất.

Khi điều tra sự cố, hãy bắt đầu từ tín hiệu phát hiện vấn đề. Từ metric, xác định khoảng thời gian, dịch vụ và route bị ảnh hưởng; nếu có exemplar, mở trace đại diện. Từ trace, tìm span có thời lượng lớn hoặc trạng thái lỗi. Sau đó lọc logs bằng `trace_id` và `span_id` để xem chi tiết sự kiện tại đúng bước xử lý. Nếu bắt đầu từ log, dùng các trường tương quan để mở trace và xem toàn bộ lời gọi liên quan.

Ngữ cảnh chung phát huy tác dụng khi ứng dụng truyền context xuyên suốt request, giữ context qua các ranh giới bất đồng bộ, ghi trường tương quan vào logs và duy trì exemplar cùng Resource attributes trong pipeline metrics. Kết hợp với semantic conventions nhất quán, OpenTelemetry cho phép quan sát cùng một hoạt động từ nhiều góc độ mà vẫn giữ được đặc điểm riêng của traces, metrics và logs.
