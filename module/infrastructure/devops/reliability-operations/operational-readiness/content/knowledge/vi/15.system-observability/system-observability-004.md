# Liên kết log, chỉ số và dấu vết phân tán (distributed tracing)

Khi một request đi qua nhiều service, database, queue và nhà cung cấp bên ngoài, một lỗi thường không nằm ở nơi đầu tiên người vận hành nhìn thấy. Dashboard có thể cho biết tỷ lệ lỗi đang tăng, log của API có thể chỉ ghi timeout, còn trace cho thấy request đã chờ lâu ở một dependency trước khi thất bại. Nếu ba tín hiệu này không thể liên kết, người trực phải tìm kiếm thủ công qua nhiều hệ thống và khó xác định nguyên nhân trong thời gian cần thiết.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Liên kết log, metric và distributed tracing giúp đội ngũ quan sát dịch vụ theo cùng một ngữ cảnh: metric phát hiện xu hướng và phạm vi ảnh hưởng, trace cho thấy đường đi và thời gian của một request, còn log ghi lại sự kiện và chi tiết cần điều tra.

Bài học này hướng dẫn cách thiết kế correlation context, chuẩn hóa log có cấu trúc, tạo metric có nhãn an toàn, truyền trace context qua HTTP và message, sử dụng OpenTelemetry, cấu hình sampling, bảo vệ dữ liệu telemetry và xây dựng quy trình điều tra. Mục tiêu là để người trực có thể đi từ một cảnh báo hoặc SLI suy giảm tới trace và log liên quan, sau đó xác định thành phần gây ảnh hưởng và hành động phù hợp.

## 1. Ba tín hiệu observability bổ sung cho nhau

Observability là khả năng hiểu trạng thái bên trong của hệ thống thông qua dữ liệu mà hệ thống phát ra. Log, metric và trace thường được gọi là ba tín hiệu chính (three pillars), nhưng giá trị của chúng đến từ việc kết hợp theo câu hỏi cần trả lời.

### Log: sự kiện và ngữ cảnh chi tiết

Log ghi lại sự kiện xảy ra tại một thời điểm: request được nhận, quyền truy cập bị từ chối, transaction thất bại, retry được thực hiện hoặc một worker hoàn thành message.

Log hữu ích khi cần biết:

- Thành phần nào đã ghi nhận sự kiện?
- Sự kiện xảy ra lúc nào và trong ngữ cảnh nào?
- Request, tenant hoặc operation nào bị ảnh hưởng?
- Lỗi cụ thể, exception và mã phản hồi là gì?
- Ứng dụng đã thử hành động nào trước khi thất bại?

Log cần có cấu trúc nhất quán, timestamp, severity, service identity và các correlation field cần thiết. Log không nên là nơi duy nhất dùng để tính tỷ lệ lỗi hoặc tổng request vì truy vấn log khối lượng lớn có thể tốn kém và thiếu ổn định hơn metric.

### Metric: xu hướng, tỷ lệ và mức độ ảnh hưởng

Metric là phép đo được tổng hợp theo thời gian, thường là counter, gauge hoặc histogram. Metric phù hợp để theo dõi sức khỏe và phát hiện thay đổi:

- Request rate, error rate và latency.
- CPU, memory, disk I/O, network và connection pool.
- Queue depth, consumer lag và số worker đang hoạt động.
- Tỷ lệ dependency failure và số lần retry.
- SLI/SLO, error budget và burn rate.

Metric trả lời câu hỏi “điều gì đang thay đổi và mức độ lớn đến đâu?”. Metric thường không chứa toàn bộ chi tiết của từng request. Khi phát hiện một khoảng thời gian bất thường, người trực cần drill down tới trace và log tương ứng.

### Distributed trace: đường đi của một request

Distributed trace ghi lại hành trình của một operation qua nhiều thành phần. Trace gồm các span có quan hệ cha-con hoặc liên kết, mỗi span mô tả một công việc như nhận HTTP request, gọi database, gửi message hoặc gọi provider.

Trace hữu ích để trả lời:

- Request đã đi qua những service nào?
- Thành phần nào chiếm phần lớn thời gian?
- Độ trễ nằm ở ứng dụng, database, queue hay dependency?
- Có retry, timeout hoặc lỗi ở span nào?
- Một request bất thường có cùng nguyên nhân với các request khác không?

Trace cho thấy đường đi của một operation cụ thể, nhưng thường có sampling nên không nhất thiết chứa mọi request. Metric vẫn cần thiết để phát hiện xu hướng trên toàn bộ traffic.

### Khi nào dùng tín hiệu nào?

| Câu hỏi | Tín hiệu khởi đầu | Tín hiệu bổ sung |
|---|---|---|
| Tỷ lệ lỗi có tăng không? | Metric | Trace để tìm span lỗi, log để xem exception |
| Request cụ thể thất bại vì sao? | Trace hoặc correlation ID | Log của các service liên quan |
| Latency tăng ở tầng nào? | Metric histogram và trace | Log/metric của dependency |
| Có bao nhiêu request bị ảnh hưởng? | Metric | Trace sample và log có correlation |
| Worker có bị kẹt message không? | Queue metric | Trace/message context và log consumer |
| Một thay đổi release có làm lỗi tăng? | Metric theo release | Trace/log theo service version |

Không cần ép mọi chi tiết vào cả ba tín hiệu. Hãy giữ metric có chi phí thấp và cardinality ổn định, trace có ngữ cảnh xuyên service, log có chi tiết đủ để điều tra.

## 2. Thiết kế correlation context thống nhất

Liên kết telemetry bắt đầu từ một ngữ cảnh có thể truyền xuyên qua các thành phần. Mỗi tín hiệu cần giữ các định danh tương thích để người vận hành có thể chuyển từ metric sang trace và từ trace sang log.

### Các định danh thường gặp

- **Trace ID:** định danh một distributed trace, thường được giữ nguyên xuyên suốt hành trình.
- **Span ID:** định danh một span cụ thể bên trong trace.
- **Request ID:** định danh request ở một ranh giới ứng dụng hoặc gateway.
- **Correlation ID:** định danh dùng để liên kết các sự kiện cùng một operation hoặc workflow.
- **Message/Event ID:** định danh message hoặc event được xử lý bất đồng bộ.
- **Operation ID:** định danh một ý định nghiệp vụ kéo dài qua nhiều request hoặc job.

Trace ID và request ID không nhất thiết là một. Một request đồng bộ có thể tạo một trace, nhưng workflow nghiệp vụ có thể gồm nhiều trace qua các lần gọi hoặc retry. Correlation ID/operation ID có thể giúp liên kết các trace đó.

### Chọn định danh theo ranh giới

Trước khi triển khai, xác định:

- Ai tạo định danh ban đầu: edge gateway, API gateway hay service đầu tiên.
- Định danh nào được chấp nhận từ client và định danh nào do hệ thống tạo.
- Cách xử lý header thiếu, sai định dạng hoặc không đáng tin cậy.
- Cách truyền định danh qua HTTP, gRPC, message broker và scheduled job.
- Cách liên kết retry, fan-out và workflow bất đồng bộ.
- Thời gian lưu và quyền truy cập các định danh.

Không dùng user ID, email, số điện thoại hoặc dữ liệu cá nhân làm trace ID/correlation ID. Định danh cần ngẫu nhiên hoặc không chứa thông tin có thể nhận diện người dùng.

### Trust boundary

Trace context từ request bên ngoài có thể do caller tự đặt. Hệ thống không được xem trace ID, baggage hoặc correlation header là bằng chứng xác thực hay quyền truy cập. Ở ranh giới tin cậy, cần kiểm tra định dạng, giới hạn kích thước và quyết định có tiếp tục context do bên ngoài cung cấp hay tạo context mới.

Không cho phép caller đưa giá trị tùy ý vào log field hoặc metric label mà không kiểm soát. Việc này có thể gây log injection, cardinality explosion hoặc làm lộ dữ liệu.

## 3. Chuẩn hóa structured logging

Structured logging lưu log dưới dạng trường dữ liệu có kiểu thay vì chỉ là một chuỗi văn bản tự do. JSON là định dạng phổ biến vì dễ truy vấn, lọc và chuyển tiếp qua pipeline.

### Trường log cơ bản

Một log record nên có các trường nhất quán:

| Trường | Mục đích |
|---|---|
| timestamp | Thời điểm sự kiện, kèm timezone hoặc chuẩn UTC |
| severity | Mức độ như DEBUG, INFO, WARN, ERROR |
| service.name | Tên service ổn định |
| service.version | Phiên bản release hoặc build |
| deployment.environment | Môi trường triển khai |
| event.name | Tên sự kiện có ý nghĩa |
| message | Mô tả ngắn gọn cho con người |
| trace_id | Liên kết với distributed trace nếu có |
| span_id | Liên kết với span tạo log |
| request_id | Định danh request nếu hệ thống sử dụng |
| operation_id | Định danh nghiệp vụ/workflow nếu phù hợp |
| error.type | Loại lỗi có thể nhóm và phân tích |
| error.message | Thông tin lỗi đã được làm sạch |

Tên trường cần nhất quán giữa các service. Nếu service A ghi traceId còn service B ghi trace_id, việc truy vấn và liên kết sẽ khó hơn.

### Ví dụ log có cấu trúc

~~~json
{
  "timestamp": "2026-12-01T10:15:30.421Z",
  "severity": "ERROR",
  "service.name": "order-api",
  "service.version": "2.8.1",
  "deployment.environment": "production",
  "event.name": "dependency.request.failed",
  "message": "Payment provider request timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-7d8c",
  "operation_id": "order-op-4821",
  "error.type": "TimeoutException",
  "dependency.name": "payment-provider"
}
~~~

Ví dụ trên chỉ minh họa schema. Giá trị định danh cần được tạo theo chuẩn hệ thống; không sao chép ID mẫu vào production.

### Severity và event name

Severity nên phản ánh ý nghĩa vận hành:

- DEBUG: chi tiết phục vụ phát triển hoặc điều tra có kiểm soát.
- INFO: sự kiện bình thường có ý nghĩa.
- WARN: tình huống bất thường nhưng chưa làm operation thất bại.
- ERROR: operation hoặc hành động quan trọng thất bại.
- FATAL/CRITICAL: process hoặc thành phần không thể tiếp tục, nếu quy ước nền tảng sử dụng mức này.

Không ghi mọi lỗi ở ERROR nếu đó là lỗi nghiệp vụ dự kiến như validation failure do người dùng. Ngược lại, không ghi dependency timeout ảnh hưởng giao dịch critical ở INFO khiến alert không phát hiện được.

Event name nên ổn định và có thể nhóm, ví dụ payment.authorization.failed hoặc database.connection.timeout. Tránh đưa ID động hoặc nội dung request vào tên event.

### Log exception và stack trace

Ghi exception type, error code và stack trace khi cần điều tra. Tránh lặp toàn bộ stack trace ở mọi tầng nếu cùng một lỗi đã được log đầy đủ ở nơi xử lý. Log lặp có thể làm tăng chi phí và che khuất sự kiện quan trọng.

Khi log exception, cần loại bỏ token, password, query parameter nhạy cảm và payload chứa dữ liệu cá nhân. Error message từ dependency cũng cần được làm sạch trước khi ghi.

## 4. Liên kết log với trace

Một trace có thể gồm nhiều span và mỗi span có thể phát sinh một hoặc nhiều log. Nếu log chứa trace ID và span ID tương ứng, người trực có thể mở trace từ log hoặc tìm các log được tạo trong một span.

### Trace ID và Span ID trong log

Khi instrumentation tạo span hiện hành, logging integration nên tự động gắn:

- Trace ID của trace hiện tại.
- Span ID của span hiện tại.
- Trace flags hoặc sampled state nếu hệ thống cần cho mục đích chẩn đoán.

Không tự sinh một trace ID mới cho mỗi log record. Làm vậy sẽ phá liên kết giữa các sự kiện cùng request.

### Log ngoài request context

Không phải mọi log đều có trace ID. Ví dụ scheduler chạy độc lập, process startup, background maintenance hoặc lỗi trước khi context được tạo. Với những trường hợp này, dùng job ID, operation ID, instance ID hoặc event ID phù hợp. Không tạo trace giả chỉ để mọi log có một trường trace ID.

### Truy vấn chéo

Quy trình điều tra thường là:

1. Mở metric hoặc alert tại khoảng thời gian xảy ra bất thường.
2. Chọn trace có latency/error phù hợp với service và operation.
3. Mở span gây lỗi hoặc có thời gian dài.
4. Từ trace ID/span ID, truy vấn log của service liên quan.
5. Đọc event trước và sau lỗi để hiểu quyết định, retry và fallback.
6. Mở trace liên quan bằng operation ID hoặc message ID nếu workflow có nhiều trace.

Khả năng mở log từ trace phụ thuộc nền tảng telemetry và cách index field. Cần kiểm thử truy vấn thực tế, không chỉ xác nhận log có trường trace ID.

## 5. Thiết kế metric để liên kết với trace

Metric nên biểu diễn hành vi tổng thể của service bằng các nhãn có tập giá trị giới hạn. Trace giúp điều tra các mẫu cụ thể mà metric phát hiện.

### Metric cơ bản cho service

Đối với HTTP/gRPC service, cân nhắc:

- Request count theo route template, method và status class.
- Request duration histogram.
- Active request hoặc concurrent operation.
- Error count theo loại lỗi ổn định.
- Dependency request count, duration và error.
- Connection pool active/idle/pending.
- Queue publish/consume count, lag và processing duration.
- Runtime metrics như CPU, memory, garbage collection và thread.

Đối với worker, dùng số message xử lý, thời gian xử lý, retry, failure, backlog và tuổi message cũ nhất. Đối với database, theo dõi query duration, connection, lock wait, transaction và replication lag.

### Cardinality

Cardinality là số lượng chuỗi giá trị label kết hợp của metric. Nếu thêm user ID, request ID, email hoặc trace ID làm label, số time series có thể tăng rất lớn và làm backend metrics quá tải.

Tránh đưa các giá trị không giới hạn vào metric label:

- Trace ID, span ID, request ID.
- User ID, email, order ID hoặc session ID.
- URL đầy đủ có path parameter động.
- Exception message hoặc SQL statement nguyên văn.

Ưu tiên route template, operation name, error type, dependency name, environment và release version với tập giá trị được quản lý. Trace ID nên nằm trong trace/log context hoặc exemplar, không phải label thông thường.

### Histogram và percentile

Latency cần được ghi bằng histogram hoặc cơ chế tương đương để tính phân vị trên tập request. Không lấy trung bình latency làm đại diện cho trải nghiệm của mọi người dùng; một nhóm request rất chậm có thể bị che bởi mean thấp.

Khi so sánh histogram giữa service hoặc phiên bản, cần bảo đảm bucket/aggregation tương thích. Percentile tính từ các nguồn hoặc bucket không tương thích có thể gây kết luận sai.

### Exemplars

Exemplar là tham chiếu tới một trace hoặc observation cụ thể được gắn với một mẫu metric, thường dùng để mở trace từ một điểm trên histogram hoặc dashboard. Nó giúp chuyển từ “latency p99 tăng” tới một trace đại diện mà không đưa trace ID thành metric label.

Exemplar chỉ hoạt động khi instrumentation, exporter và metrics backend hỗ trợ; sampling và retention cũng ảnh hưởng khả năng tìm trace. Cần kiểm thử toàn bộ đường đi từ dashboard tới trace.

## 6. Distributed tracing và cấu trúc span

Một trace mô tả một operation xuyên qua nhiều thành phần. Span là đơn vị công việc có thời gian bắt đầu, thời gian kết thúc, thuộc tính, sự kiện và trạng thái lỗi.

### Thành phần của span

- Trace ID: định danh trace.
- Span ID: định danh span.
- Parent span ID hoặc quan hệ link.
- Operation/name: tên công việc ổn định.
- Start/end timestamp và duration.
- Attributes: service, route, dependency, protocol hoặc loại operation.
- Events: sự kiện xảy ra trong span.
- Status: thành công hoặc lỗi theo semantics của instrumentation.

Tên span nên mô tả operation, không đưa giá trị động vào tên. Ví dụ GET /orders/{orderId} tốt hơn GET /orders/4821, vì route template ổn định và tránh cardinality cao.

### Ví dụ trace qua nhiều service

~~~mermaid
flowchart TD
    A[API Gateway span] --> B[Order API span]
    B --> C[Database query span]
    B --> D[Inventory service span]
    B --> E[Payment provider span]
    E --> F[HTTP client span]
~~~

Trace cho thấy các span có thể tuần tự hoặc song song. Tổng thời gian request không phải lúc nào cũng bằng tổng duration của tất cả span con nếu chúng chạy đồng thời. Khi phân tích latency, cần xem timeline và critical path.

### Instrumentation tự động và thủ công

Instrumentation tự động có thể tạo span cho HTTP server/client, database driver và framework. Instrumentation thủ công bổ sung span cho logic nghiệp vụ hoặc operation không được thư viện hỗ trợ.

Không tạo span cho mọi dòng code. Tập trung vào ranh giới có ý nghĩa: gọi dependency, transaction, batch, message handling và bước nghiệp vụ cần đo. Span quá nhỏ làm tăng chi phí và khó đọc; span quá lớn che giấu nơi phát sinh độ trễ.

### Status và exception

Đặt span status ERROR khi operation thất bại theo semantics phù hợp. Không đánh dấu mọi HTTP 4xx là lỗi hệ thống nếu đó là validation hoặc từ chối nghiệp vụ bình thường. Cần có quy ước chung giữa service để metric và trace có thể so sánh.

## 7. Truyền trace context qua HTTP và RPC

Trace chỉ liên kết xuyên service khi context được truyền qua ranh giới giao tiếp.

### W3C Trace Context

W3C Trace Context định nghĩa các header phổ biến:

- traceparent: mang trace ID, parent span ID và trace flags.
- tracestate: mang thông tin vendor-specific theo quy ước.

Một ví dụ hình thức của traceparent:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Các thành phần phải tuân theo định dạng và validation của chuẩn. Không tự cắt, đổi chữ hoa/thường hoặc tái sử dụng giá trị ví dụ.

### Propagation qua service

Khi service A gọi service B:

1. A có active span cho operation hiện tại.
2. HTTP/RPC instrumentation inject trace context vào request.
3. B extract context từ header hợp lệ.
4. B tạo server span có quan hệ với context nhận được.
5. Các lời gọi tiếp theo tiếp tục inject context mới.

Nếu một gateway hoặc proxy loại bỏ header, trace có thể bị tách thành nhiều trace. Nếu service tự tạo trace mới mà không giữ quan hệ với context nhận được, việc điều tra end-to-end sẽ khó khăn.

### Kiểm tra propagation

Kiểm tra trên đường đi thực tế:

- Header có được gửi qua gateway, ingress và service mesh không?
- Middleware extract/inject có hoạt động đúng thứ tự không?
- Client library có instrumentation hoặc propagator phù hợp không?
- Context có được giữ khi retry hoặc redirect không?
- Ranh giới tin cậy có xử lý context bên ngoài theo chính sách không?
- Header có bị ghi vào access log theo cách làm lộ dữ liệu không?

Không dùng trace context để truyền token, user profile hoặc dữ liệu nghiệp vụ. Trường baggage có thể được truyền rộng qua nhiều dependency; chỉ đưa các giá trị ít nhạy cảm và có giới hạn vào baggage.

## 8. Truyền context qua queue và xử lý bất đồng bộ

Trong hệ thống event-driven, producer và consumer không nhất thiết chạy đồng thời. Context cần được gắn vào metadata message để consumer có thể tiếp tục trace hoặc tạo trace liên kết.

### Propagation qua message

Khi publish message:

- Inject trace context vào message headers/metadata.
- Giữ event ID và operation ID riêng cho nghiệp vụ.
- Không đưa secret hoặc payload nhạy cảm vào tracing baggage.
- Xác định cách xử lý khi message được retry hoặc dead-letter.

Khi consume:

- Extract context từ message metadata.
- Tạo consumer span cho quá trình xử lý.
- Ghi event ID, consumer name và partition/offset dưới dạng attributes phù hợp.
- Kết thúc span khi xử lý hoàn tất hoặc thất bại.

### Parent-child hay span link?

Với message xử lý ngay và có quan hệ nhân quả đơn giản, consumer span có thể tiếp tục context của producer. Với message được xử lý muộn, batch nhiều message hoặc fan-in từ nhiều trace, span link thường phản ánh quan hệ tốt hơn so với ép mọi message thành một cây cha-con duy nhất.

Một batch consumer có thể nhận nhiều message từ nhiều trace. Chọn một parent duy nhất có thể làm mất quan hệ với các message còn lại; links cho phép thể hiện nhiều nguồn liên quan.

### Retry và redelivery

Mỗi lần thử xử lý có thể tạo span mới hoặc span attempt liên quan tới operation gốc. Cần giữ event ID và operation ID để phân biệt:

- Một message được giao lại.
- Một lần retry nội bộ.
- Một operation nghiệp vụ mới.
- Một replay có chủ đích trong phục hồi.

Trace context hỗ trợ điều tra nhưng không thay thế idempotency, deduplication hoặc checkpoint. Consumer vẫn cần xử lý message lặp an toàn.

## 9. Sử dụng OpenTelemetry để chuẩn hóa telemetry

OpenTelemetry (OTel) là bộ tiêu chuẩn và công cụ mã nguồn mở cho instrumentation, collection và export telemetry. Nó cung cấp API/SDK cho trace, metric và log, semantic conventions, context propagation và Collector.

### Các thành phần chính

- **API:** giao diện để ứng dụng phát telemetry.
- **SDK:** triển khai sampling, processor, exporter và resource configuration.
- **Instrumentation libraries:** tự động tạo telemetry cho framework/client phổ biến.
- **Propagators:** inject/extract context qua protocol.
- **Exporter:** gửi telemetry tới Collector hoặc backend.
- **Collector:** nhận, xử lý, lọc, batch, enrich và chuyển tiếp telemetry.
- **Backend:** lưu trữ, truy vấn, hiển thị và cảnh báo.

Ứng dụng nên dùng instrumentation và semantic conventions nhất quán để có thể thay backend mà không phải viết lại mọi nơi. Tránh gắn chặt logic nghiệp vụ vào tên field riêng của một nhà cung cấp nếu có thể dùng quy ước chung.

### Pipeline tham khảo

~~~mermaid
flowchart LR
    A[Application SDK] --> B[OTel Collector]
    C[Node/Infrastructure Agent] --> B
    D[Gateway/Proxy] --> B
    B --> E[Processors]
    E --> F[Trace backend]
    E --> G[Metrics backend]
    E --> H[Log backend]
    F --> I[Dashboard/Trace UI]
    G --> I
    H --> I
~~~

Collector có thể chạy dạng agent gần workload hoặc gateway tập trung. Lựa chọn phụ thuộc topology, network, volume, độ tin cậy và yêu cầu kiểm soát dữ liệu.

### Resource attributes

Gắn resource attributes ổn định để phân biệt telemetry:

- service.name
- service.namespace
- service.version
- deployment.environment.name
- cloud.region
- k8s.namespace.name
- k8s.pod.name hoặc instance identity khi cần

Không đưa giá trị nhạy cảm hoặc không giới hạn vào resource attributes. Các trường này có thể được gắn vào mọi span/metric/log và ảnh hưởng chi phí lưu trữ.

### Collector processor

Processor thường dùng để:

- Batch telemetry để giảm overhead.
- Enrich resource attributes.
- Filter hoặc drop dữ liệu không cần thiết.
- Redact/mask thuộc tính nhạy cảm.
- Tail sampling theo lỗi hoặc latency.
- Transform dữ liệu theo schema được phê duyệt.

Pipeline Collector cần được quản lý như hạ tầng production: version, cấu hình, quyền, capacity, health check, alert và phương án khi Collector không khả dụng.

## 10. Sampling và cân bằng chi phí với khả năng điều tra

Tracing toàn bộ request có thể tốn tài nguyên và chi phí lưu trữ. Sampling quyết định trace nào được giữ lại.

### Head sampling

Head sampling quyết định giữ hay bỏ trace ngay khi trace bắt đầu, thường dựa trên tỷ lệ hoặc rule ban đầu. Ưu điểm là quyết định sớm, giảm tải instrumentation và pipeline. Hạn chế là chưa biết request có lỗi hoặc latency cao hay không khi quyết định.

### Tail sampling

Tail sampling quyết định sau khi đã thu thập các span cần thiết, nên có thể ưu tiên trace lỗi, latency cao hoặc một số loại operation. Cách này cần Collector giữ trace trong bộ nhớ hoặc buffer đủ lâu để nhận các span liên quan, vì vậy cần capacity và cấu hình timeout phù hợp.

### Chiến lược kết hợp

- Giữ tỷ lệ baseline cho traffic bình thường.
- Ưu tiên trace có error hoặc latency vượt ngưỡng.
- Giữ tỷ lệ cao hơn cho operation critical trong giai đoạn release hoặc điều tra.
- Giới hạn trace debug để tránh chi phí không kiểm soát.
- Theo dõi số trace bị drop và nguyên nhân.

Sampling không nên làm sai lệch metric. Metric phải được tính từ luồng đo phù hợp, không chỉ từ các trace được sample. Nếu tính error rate từ trace đã sample theo tỷ lệ không đồng đều, kết quả có thể không đại diện.

### Sampling nhất quán

Với distributed trace, quyết định sampling cần được truyền qua trace flags hoặc cơ chế tương ứng để các service không tự ý giữ/bỏ các phần khác nhau làm trace bị đứt. Tail sampling ở gateway cần nhận đủ span liên quan và xử lý trace theo trace ID.

Trong thực tế, trace có thể vẫn bị thiếu span do timeout, collector outage, network drop hoặc sampling khác nhau ở ranh giới. Dashboard và runbook cần mô tả giới hạn này.

## 11. Bảo mật, quyền riêng tư và chất lượng telemetry

Telemetry có thể chứa dữ liệu nhạy cảm dù mục đích ban đầu chỉ là chẩn đoán. URL, SQL, exception message, baggage, header và log payload có thể vô tình chứa token hoặc dữ liệu cá nhân.

### Nguyên tắc bảo vệ

- Không ghi password, access token, API key, private key hoặc session cookie.
- Không đưa dữ liệu cá nhân vào trace attributes, baggage hoặc metric labels.
- Mask/redact query parameter và header nhạy cảm.
- Chỉ ghi payload đã được làm sạch và tối thiểu cần thiết.
- Giới hạn quyền truy cập theo vai trò và nhu cầu điều tra.
- Mã hóa khi truyền và khi lưu.
- Đặt retention theo mục đích, chi phí và chính sách dữ liệu.
- Audit truy cập và export telemetry.
- Kiểm soát dữ liệu được gửi tới backend hoặc vendor bên ngoài.

### Baggage

Baggage là các key/value được truyền xuyên qua service cùng trace context. Vì nó có thể đi qua nhiều dependency, chỉ sử dụng cho thông tin ít nhạy cảm, kích thước nhỏ và có allowlist. Không dùng baggage như nơi truyền dữ liệu hồ sơ người dùng hoặc authorization context.

### Log injection

Giá trị do caller kiểm soát có thể chứa newline hoặc ký tự đặc biệt để giả mạo log record. Cần dùng logger có cấu trúc, encode giá trị và không ghép chuỗi tùy tiện. Giới hạn độ dài trường và làm sạch exception/message từ nguồn bên ngoài.

### Retention và cardinality

Log, metric và trace có đặc tính lưu trữ khác nhau. Không áp dụng cùng retention cho mọi tín hiệu. Metric tổng hợp có thể cần lưu dài hơn trace chi tiết; log security/audit có thể có yêu cầu riêng. Theo dõi ingestion volume, dropped data, index size, high-cardinality series và chi phí theo service.

## 12. Đồng bộ thời gian và thứ tự sự kiện

Log và span timestamp phụ thuộc đồng hồ của các host/container. Nếu đồng hồ lệch, trace timeline có thể cho thấy span con bắt đầu trước span cha hoặc các sự kiện không đúng thứ tự.

### Những việc cần kiểm tra

- Node và runtime đồng bộ thời gian qua NTP hoặc cơ chế tương đương.
- Timestamp dùng UTC và định dạng chuẩn.
- Collector không ghi đè timestamp gốc một cách không chủ đích.
- Clock skew được đo và cảnh báo.
- Duration được đo bằng monotonic clock trong runtime khi phù hợp.
- Event time và ingestion time được phân biệt.

Không dùng timestamp đơn lẻ để suy ra quan hệ nhân quả giữa message bất đồng bộ. Dùng trace parent/link, event ID, sequence hoặc offset để hiểu thứ tự xử lý.

## 13. Quy trình điều tra từ alert tới nguyên nhân

Một quy trình thống nhất giúp người trực không phải bắt đầu từ việc tìm kiếm log ngẫu nhiên.

### Bước 1: Xác định ảnh hưởng

Mở alert/dashboard và xác định:

- Service, environment, region và phiên bản.
- SLI bị ảnh hưởng: availability, latency, throughput hoặc business success.
- Thời điểm bắt đầu, phạm vi tenant/route và mức độ nghiêm trọng.
- Dependency hoặc release thay đổi gần thời điểm đó.

### Bước 2: Chọn metric phù hợp

So sánh request rate, error rate, latency histogram, saturation và dependency metrics với baseline. Phân nhóm theo route template, status class, service version và region.

### Bước 3: Tìm trace đại diện

Chọn trace có lỗi hoặc latency cao trong khoảng thời gian liên quan. Kiểm tra timeline, span status, retry, dependency call và các span chạy song song.

### Bước 4: Mở log theo trace/span

Dùng trace ID/span ID để tìm log liên quan. Đọc cả sự kiện trước lỗi, tại lỗi và sau lỗi; xác định exception, timeout, fallback và quyết định retry.

### Bước 5: Mở rộng sang workflow liên quan

Nếu request phát message hoặc tạo operation bất đồng bộ, tìm event ID, operation ID hoặc correlation ID để nối producer, consumer và các trace tiếp theo.

### Bước 6: Đối chiếu thay đổi và xác định hành động

So sánh release, config, policy và dependency state. Xác định lỗi thuộc service nào, có workaround an toàn không và có cần dừng rollout, giảm tải hoặc rollback không.

### Bước 7: Ghi lại kết luận

Ghi thời điểm, trace/log reference, metric trước/sau, phạm vi ảnh hưởng, giả thuyết đã loại trừ, hành động và owner. Tránh đưa dữ liệu nhạy cảm vào incident note.

## 14. Dashboard và alert cần hỗ trợ drill-down

Dashboard không chỉ hiển thị ba loại tín hiệu cạnh nhau. Nó cần cung cấp đường đi để chuyển từ tổng quan tới chi tiết.

### Dashboard service

Nên có:

- SLI/SLO và error budget/burn rate.
- Request rate, error rate và latency percentiles.
- Saturation và resource utilization.
- Dependency health và latency.
- Queue lag và background job health.
- Release version, deployment events và feature flag changes.
- Link tới trace/log explorer với filter theo service và time range.

### Dashboard dependency

Với mỗi dependency critical:

- Request count, success/error rate và latency.
- Timeout, retry, circuit breaker state.
- Connection pool hoặc concurrency.
- Quota/rate limit và response code.
- Trace exemplar hoặc link tới trace đại diện.
- Owner, runbook và escalation contact.

### Alert

Alert nên phát hiện tác động có ý nghĩa, gắn với SLI/SLO hoặc tín hiệu saturation. Tránh alert cho từng exception đơn lẻ nếu không có tác động. Mỗi alert cần:

- Tên và mô tả rõ.
- Severity và owner.
- Điều kiện kích hoạt, cửa sổ và threshold.
- Link dashboard/trace/log với filter đã chuẩn bị.
- Runbook và bước xác minh.
- Điều kiện recovery/resolve.

Không đặt trace ID động làm label của alert rule. Alert nên dựa trên metric tổng hợp; trace được mở từ dashboard hoặc exemplar khi điều tra.

## 15. Kiểm thử observability trước production

Telemetry cần được kiểm thử như một phần của readiness. Một service có thể trả request thành công nhưng không phát trace, log thiếu correlation ID hoặc metric bị cardinality tăng ngoài dự kiến.

### Kịch bản kiểm thử

- Gửi request qua gateway và nhiều service, xác minh trace có đủ span.
- Gọi database và dependency, kiểm tra span duration và error status.
- Ghi log trong active span, xác minh trace ID/span ID xuất hiện đúng.
- Tạo request lỗi có kiểm soát và tìm được log/trace liên quan.
- Publish/consume message và xác minh context được truyền hoặc liên kết.
- Thử retry, batch và fan-out để kiểm tra span links/operation ID.
- Kiểm tra trace sampling và hành vi khi Collector/backend chậm.
- Xác minh metric vẫn chính xác khi trace sampling được bật.
- Thử dashboard drill-down từ alert/metric sang trace và log.
- Kiểm tra redaction của token, header, query và payload.
- Tạo label có giá trị động trong môi trường test để phát hiện cardinality issue.
- Xác minh đồng bộ thời gian giữa các thành phần.

### Tiêu chí chấp nhận

- Trace ID được giữ xuyên qua các ranh giới đã xác định.
- Log có trường correlation nhất quán.
- Metric có tên, đơn vị và label được quản lý.
- Trace có span cho dependency và operation critical.
- Dashboard có link drill-down hoạt động.
- Sampling không làm mất metric/SLO measurement.
- Telemetry pipeline có health metric và alert.
- Dữ liệu nhạy cảm được mask hoặc loại bỏ.
- Retention và quyền truy cập được phê duyệt.
- Runbook hướng dẫn tìm trace/log và owner có thể truy cập công cụ.

## 16. Runbook khi telemetry bị thiếu hoặc không liên kết

Nếu dashboard có metric nhưng không tìm được trace hoặc log, cần xác định lớp nào đang làm đứt pipeline.

### Chẩn đoán theo đường đi

1. Kiểm tra ứng dụng có tạo telemetry không.
2. Kiểm tra SDK, instrumentation và propagator có được khởi tạo không.
3. Kiểm tra context có được inject/extract qua gateway, HTTP hoặc message không.
4. Kiểm tra exporter gửi được dữ liệu tới Collector không.
5. Kiểm tra Collector receiver, processor, queue và exporter.
6. Kiểm tra backend ingestion, indexing, retention và query permission.
7. Kiểm tra sampling/drop rule có loại bỏ trace cần tìm không.
8. Kiểm tra clock skew và time range của truy vấn.
9. Kiểm tra log field mapping, trace ID format và service resource attributes.
10. Ghi nhận khoảng thời gian telemetry bị thiếu và mức ảnh hưởng tới điều tra.

### Khi backend hoặc Collector không khả dụng

- Duy trì hành vi ứng dụng theo chính sách; không để telemetry outage làm hỏng request nghiệp vụ.
- Dùng batch/queue có giới hạn và backpressure để tránh tiêu thụ hết tài nguyên.
- Theo dõi dropped telemetry và exporter retry.
- Không retry vô hạn hoặc giữ dữ liệu không giới hạn trong memory.
- Dùng nguồn quan sát dự phòng đã được phê duyệt nếu có.
- Ghi lại khoảng trống telemetry và phục hồi pipeline theo runbook.

Observability pipeline là một hệ thống production và cũng có thể gặp sự cố. Nó cần capacity, monitoring, ownership và phương án phục hồi riêng.

## 17. Ví dụ: tìm nguyên nhân latency tăng qua ba service

Giả sử Order API có p95 latency tăng từ 250 ms lên 2,4 giây sau một release. Error rate vẫn thấp nên alert availability chưa kích hoạt.

Người trực điều tra:

1. Dashboard cho thấy latency tăng ở route tạo đơn, chủ yếu tại một region.
2. Trace exemplar mở ra một request có tổng duration 2,4 giây.
3. Timeline cho thấy Order API mất 80 ms, Inventory service mất 120 ms, còn Payment provider call mất gần 2 giây.
4. Span payment thể hiện retry một lần sau timeout; log có cùng trace ID cho thấy upstream response chậm.
5. Metric dependency cho thấy p95 payment latency tăng đồng thời, còn CPU và database của Order API bình thường.
6. Release timeline cho thấy phiên bản mới giảm timeout và tăng retry concurrency, làm thời gian chờ dài hơn.
7. Owner xác minh thay đổi, điều chỉnh timeout/retry theo chính sách và theo dõi lại SLI.
8. Dashboard xác nhận p95 trở về baseline; trace/log mới cho thấy không còn retry không cần thiết.

Nếu chỉ nhìn log của Order API, người trực có thể kết luận chung chung là request timeout. Nếu chỉ nhìn metric tổng, họ biết latency tăng nhưng không thấy dependency gây chậm. Trace và log được liên kết giúp tìm đúng tầng có vấn đề.

## 18. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận rằng telemetry hỗ trợ phát hiện, điều tra và xác minh phục hồi trong điều kiện thực tế.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Instrumentation inventory | Service, framework, client, runtime và dependency critical đã instrument |
| Correlation design | Trace/request/operation/message ID và cách truyền context |
| Log schema | Timestamp, severity, service/version, trace/span ID và redaction |
| Metric catalog | Tên, đơn vị, loại, label và cardinality policy |
| Trace coverage | Span cho HTTP/RPC, database, queue và dependency quan trọng |
| OTel pipeline | SDK, Collector, processor, exporter, backend và health monitoring |
| Sampling policy | Head/tail sampling, error/latency rule và giới hạn chi phí |
| Dashboard/alert | SLI/SLO, dependency, saturation và drill-down link |
| Security/retention | Masking, access control, encryption, audit và retention |
| Validation report | Kết quả propagation, log correlation, exemplar và failure test |
| Runbook/ownership | Cách điều tra, owner telemetry và escalation |

### Câu hỏi ORR

- Người trực có thể đi từ alert/SLI tới trace và log liên quan không?
- Trace context có được truyền qua HTTP/RPC và message không?
- Request ID, trace ID, span ID và operation ID có vai trò rõ ràng không?
- Log có structured schema và tránh ghi secret/dữ liệu cá nhân không?
- Metric label có cardinality được kiểm soát không?
- Sampling có giữ trace lỗi/latency cao theo chính sách và không làm sai SLI không?
- Dashboard có drill-down hoạt động tới trace/log explorer không?
- Collector/backend có health metric, capacity và alert không?
- Telemetry outage có ảnh hưởng tới request nghiệp vụ không?
- Runbook và quyền truy cập đã được kiểm tra bởi on-call chưa?

Nếu metric cho thấy lỗi nhưng không thể liên kết tới trace/log của service critical, ORR cần ghi nhận gap và kế hoạch khắc phục trước khi coi khả năng điều tra đã sẵn sàng.

## 19. Checklist trước khi bàn giao

Trước khi xác nhận observability liên kết đã sẵn sàng:

- [ ] Log, metric và trace có mục đích và owner rõ ràng.
- [ ] Correlation context được định nghĩa qua HTTP/RPC và message.
- [ ] Trace ID/span ID được gắn vào log đúng context.
- [ ] Request ID, operation ID và event ID không bị dùng thay thế tùy tiện.
- [ ] Log schema có timestamp, severity, service/version và error fields.
- [ ] Secret, token, PII và payload nhạy cảm được redaction.
- [ ] Metric có tên/đơn vị/label ổn định và cardinality được kiểm soát.
- [ ] Histogram/percentile phù hợp với SLI latency.
- [ ] Exemplars hoặc đường drill-down tới trace hoạt động nếu nền tảng hỗ trợ.
- [ ] Trace span bao phủ dependency và operation critical.
- [ ] Context propagation qua gateway, service và message được kiểm thử.
- [ ] Sampling policy được ghi rõ và có kiểm soát chi phí.
- [ ] Collector/backend có health check, capacity, alert và failure behavior.
- [ ] Dashboard và alert có link tới runbook, trace và log phù hợp.
- [ ] On-call đã thực hiện thử một tình huống điều tra end-to-end.
- [ ] Bằng chứng, owner và gap còn lại được ghi nhận trong ORR.

## Kết luận

Log ghi lại sự kiện, metric cho thấy xu hướng và mức độ ảnh hưởng, còn distributed trace mô tả đường đi và thời gian của một operation qua nhiều thành phần. Khi các tín hiệu dùng chung correlation context, service identity và quy ước dữ liệu nhất quán, người vận hành có thể chuyển từ phát hiện bất thường tới nguyên nhân mà không phải tìm kiếm rời rạc.

Để đạt readiness, cần kiểm chứng context propagation, structured logging, metric cardinality, span coverage, sampling, dashboard drill-down, bảo mật và độ tin cậy của telemetry pipeline. Bằng chứng quan trọng nhất là người trực có thể thực hiện một cuộc điều tra end-to-end trên môi trường gần production, tìm được trace/log liên quan và dùng metric để xác nhận dịch vụ đã phục hồi.
