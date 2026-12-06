# Chi phí CPU, bộ nhớ và cấp phát khi gắn đo lường

Instrumentation OpenTelemetry tạo ra chi phí khi ứng dụng chạy. Mỗi lần tạo span, truyền context, ghi metric hoặc log, serialize dữ liệu và gửi batch đều sử dụng CPU, bộ nhớ và có thể tạo thêm object trên heap. Collector và backend tiếp tục tiêu thụ tài nguyên để nhận, xử lý, lưu trữ và truy vấn telemetry.

Mục tiêu khi tích hợp OpenTelemetry vào Java/Spring Boot là thu thập đủ dữ liệu để chẩn đoán hệ thống trong khi giữ overhead trong ngân sách vận hành. Không có một con số overhead đúng cho mọi ứng dụng: chi phí phụ thuộc số request, số span mỗi request, số attributes/events, tỷ lệ sampling, cardinality của metrics, cấu hình batching, tốc độ export và phần cứng.

Bài này phân tích các nguồn chi phí CPU, bộ nhớ và allocation; cách sampling và batch export thay đổi chi phí; các lựa chọn instrumentation trong Java; cùng phương pháp benchmark để đo overhead trên workload đại diện.

## 1. Những nơi phát sinh chi phí telemetry

Telemetry đi qua nhiều lớp. Mỗi lớp có loại chi phí riêng:

~~~text
Spring Boot request
      |
      v
Java Agent / Manual instrumentation
      |  CPU: hooks, span start/end, context
      |  Heap: spans, attributes, events
      v
OpenTelemetry SDK
      |  CPU: sampling, aggregation, serialization
      |  Heap: active spans, metric state, queues
      v
OTLP exporter
      |  CPU: batch, encode, compression
      |  Heap: export batches, retry queue
      v
OpenTelemetry Collector
      |  CPU: receive, processors, transform, batch
      |  Memory: buffers, queues, tail sampling
      v
Telemetry backend
         CPU, storage, index, query and retention
~~~

Có thể nhóm chi phí thành bốn phần:

| Nhóm | Hoạt động tạo chi phí | Chỉ số cần quan sát |
|---|---|---|
| CPU | Hook instrumentation, context propagation, sampling, aggregation, serialize, compression | CPU time, throughput, request latency |
| Heap và memory | Active spans, attributes, events, metric aggregations, queues, buffers | Heap used, live set, RSS, queue occupancy |
| Allocation và GC | Tạo span data, attribute maps, log records, batch objects, temporary buffers | Allocation rate, GC frequency, pause time |
| Network và storage | Gửi OTLP, retry, lưu traces/metrics/logs, index và query | Egress bytes, ingest rate, storage growth, backend latency |

Không nên chỉ đo thời gian của lời gọi API tạo span. Overhead thực tế còn nằm ở phần dữ liệu được giữ lại, batch được gửi đi và pipeline xử lý ở phía sau.

## 2. Chi phí CPU khi instrument ứng dụng Java

Java Agent thường instrument framework và thư viện bằng bytecode transformation. Khi ứng dụng gọi các method đã instrument, agent thực hiện các hook để tạo span, cập nhật context, ghi attributes hoặc kết thúc span.

Các hoạt động thường tiêu thụ CPU:

- Tạo và kết thúc span.
- Lấy current context, inject hoặc extract trace context.
- Kiểm tra sampler và recording state.
- Ghi attributes, events, status và exception.
- Ghi metric vào instrument và aggregation.
- Tạo log record hoặc bổ sung correlation fields.
- Serialize telemetry, nén và gửi qua OTLP.

### 2.1. Chi phí khởi động và chi phí trong request

Java Agent có thể làm tăng thời gian khởi động do đọc cấu hình, transform class và khởi tạo instrumentation. Đây là startup overhead, cần đo riêng với chi phí trong steady state.

Trong lúc phục vụ request, instrumentation chạy tại các điểm vào/ra của framework, HTTP client, JDBC, messaging và các thư viện được hỗ trợ. Một request đi qua nhiều lớp được instrument có thể tạo nhiều spans, do đó chi phí tăng theo số operation được ghi nhận.

Không suy ra runtime overhead chỉ từ thời gian startup. Một service có thể khởi động chậm hơn nhưng có overhead mỗi request thấp; service khác khởi động nhanh nhưng tạo quá nhiều spans trên đường xử lý nóng.

### 2.2. Span càng nhiều, công việc càng nhiều

Một request đơn giản có thể tạo:

~~~text
HTTP server span
  |
  +-- checkout.validate
  |
  +-- HTTP client span: inventory
  |
  +-- JDBC client span: orders
  |
  +-- HTTP client span: payment
~~~

Nếu một request tạo 4 spans và hệ thống xử lý 2.000 requests/second, ứng dụng có thể tạo khoảng 8.000 spans/second trước khi tính đến các background operation. Đây là phép nhân minh họa để ước lượng volume, không phải benchmark về CPU.

Số span trên mỗi request phụ thuộc instrumentation và kiến trúc. Cần xem trace thực tế để tìm spans trùng lặp, span quá nhỏ hoặc span không giúp trả lời câu hỏi vận hành.

### 2.3. Context propagation cũng có chi phí

Lấy current context, mở Scope và inject/extract headers đều có chi phí. Với HTTP client/server, context propagation thường là phần cần thiết để giữ trace xuyên dịch vụ.

Không nên bỏ propagation chỉ để tiết kiệm một ít CPU nếu hệ thống cần phân tích request xuyên dịch vụ. Thay vào đó, kiểm tra instrumentation có bị lặp, có tạo span không cần thiết hoặc có truyền context qua những ranh giới không mang ý nghĩa quan sát hay không.

## 3. Bộ nhớ: dữ liệu được giữ trong lúc xử lý và chờ export

Bộ nhớ được sử dụng ở nhiều nơi:

- Span đang mở cần giữ trạng thái cho đến khi kết thúc.
- Span đã kết thúc có thể được giữ trong SDK batch queue.
- Attributes, events, links và exception details làm tăng kích thước span.
- Metrics SDK giữ aggregation state cho từng metric stream và attribute set.
- Logs có thể được buffer bởi logging framework, SDK hoặc exporter.
- Collector giữ batch, sending queue và dữ liệu chờ xử lý.
- Tail sampling cần giữ spans trong một khoảng thời gian để ra quyết định.

### 3.1. Active spans và span dài

Một span được giữ trong thời gian operation đang chạy. Nếu ứng dụng có nhiều request đồng thời hoặc span bị mở quá lâu, số active spans tăng và giữ thêm state.

Ví dụ, một span bao quanh một tác vụ nền kéo dài hàng phút có thể tồn tại lâu hơn request thông thường. Nếu code quên kết thúc span hoặc giữ Scope sai lifecycle, dữ liệu có thể bị giữ lâu và trace không hoàn chỉnh.

Hãy đảm bảo span kết thúc trong finally hoặc lifecycle tương ứng. Với async work, kết thúc span khi operation thực sự hoàn tất, không phải ngay sau khi submit task.

### 3.2. Attributes và events làm tăng kích thước span

Một span chỉ có tên, timestamps và IDs thường nhỏ hơn span chứa nhiều attributes, events, links và exception stack trace.

Các trường dễ làm telemetry phình to:

- Request/response body lớn.
- SQL statement dài hoặc chứa literal values.
- URL đầy đủ có query string.
- Exception message và stack trace rất dài.
- Danh sách item hoặc object nghiệp vụ.
- Nhiều event lặp trong một span.
- Các attributes chứa payload thay đổi theo từng request.

Chỉ ghi thông tin có giá trị chẩn đoán. Dùng route template thay cho URL có ID thực; ghi loại lỗi, status và operation cần thiết thay vì copy toàn bộ object nghiệp vụ.

### 3.3. Queue và buffer cần ngân sách bộ nhớ

Queue của SDK và queue của Collector là hai vùng buffer khác nhau. SDK có thể giữ span đã kết thúc trước khi export. Collector có thể giữ batch chờ gửi backend hoặc retry sau lỗi.

Một ước lượng khái niệm cho bộ nhớ queue:

\[
M_{queue} \approx N_{queued} \times S_{average}
\]

Trong đó:

- \(N_{queued}\) là số telemetry items đang chờ.
- \(S_{average}\) là kích thước trung bình trong bộ nhớ của một item.

Đây chỉ là mô hình ước lượng. Object graph trên heap có thể lớn hơn payload OTLP đã serialize; kích thước phụ thuộc attributes, events, strings, collections và implementation. Khi sizing thực tế, đo heap và queue occupancy dưới tải thay vì chỉ nhân số byte của JSON.

## 4. Allocation và garbage collection

Instrumentation có thể tạo object mới trên mỗi operation. Ví dụ gồm Span, Scope, AttributeKey/Attributes, event data, log record, context wrapper và batch payload. Một phần object sống ngắn và được thu gom ở young generation; một phần được giữ trong queue hoặc aggregation state lâu hơn.

Allocation rate tăng có thể dẫn đến:

- Young GC xảy ra thường xuyên hơn.
- CPU dành cho GC tăng.
- Heap cần lớn hơn để hấp thụ allocation bursts.
- Pause time hoặc concurrent GC work tăng.
- Throughput giảm khi GC cạnh tranh CPU với request processing.

Không phải mọi allocation đều gây vấn đề. JVM được tối ưu cho object sống ngắn; điều cần quan sát là allocation rate, object lifetime, GC CPU và pause time trong workload thực tế.

### 4.1. Phân biệt allocation rate và retained heap

Allocation rate cho biết ứng dụng tạo object nhanh đến mức nào. Retained heap cho biết object còn được giữ lại và không thể thu gom.

Một cấu hình instrumentation có thể tăng allocation rate nhưng không làm retained heap tăng đáng kể nếu object được giải phóng nhanh. Ngược lại, queue lớn hoặc span bị giữ lâu có thể làm retained heap tăng dù allocation rate không quá cao.

Dùng Java Flight Recorder hoặc profiler để xác định loại object được tạo nhiều và đường gọi tạo ra chúng. Dùng heap dump khi cần tìm object bị giữ lâu, nhưng chỉ lấy trong môi trường và thời điểm phù hợp vì thao tác này có thể ảnh hưởng tiến trình.

### 4.2. Dữ liệu lớn làm tăng cả allocation lẫn GC

Một attribute chứa chuỗi dài có thể tạo nhiều object và giữ dữ liệu đó cho đến khi span được export. Khi một request tạo nhiều spans và mỗi span sao chép cùng payload, bộ nhớ và lượng dữ liệu gửi đi có thể tăng theo bội số.

Tránh lưu cùng một payload vào nhiều spans. Chọn một span có ý nghĩa để ghi metadata cần thiết, hoặc chỉ ghi kích thước, loại payload và kết quả xử lý.

## 5. Sampling giảm chi phí ghi và truyền traces

Sampling quyết định trace nào được ghi lại hoặc giữ lại. Với head sampling ở SDK, sampler đưa ra quyết định khi span gốc được tạo. Những trace không được chọn có thể tránh phần lớn chi phí ghi và export span data, nhưng instrumentation vẫn có một phần overhead như hook, context propagation và quyết định sampler.

Ví dụ cấu hình Java Agent dùng parent-based trace ID ratio sampler:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Tỷ lệ 0.10 minh họa việc chọn khoảng 10% trace gốc theo sampler. Tỷ lệ thực tế và cách sampler phối hợp với parent context cần được kiểm tra theo cấu hình SDK đang chạy.

### 5.1. Head sampling

Head sampling quyết định sớm tại SDK:

- Giảm số spans được ghi và export.
- Giảm traffic OTLP và dung lượng traces ở backend.
- Giảm một phần allocation và CPU liên quan đến recording.
- Có thể bỏ qua trace quan trọng nếu quyết định được đưa ra trước khi biết kết quả request.

Parent-based sampler giúp các spans con tuân theo sampling decision của parent, giữ tính nhất quán trong một trace khi context được truyền đúng.

Head sampling không làm mất toàn bộ overhead. Agent vẫn phải intercept operation và tạo context cần thiết để ứng dụng hoạt động.

### 5.2. Tail sampling

Tail sampling quyết định sau khi Collector đã nhận đủ spans hoặc đủ dữ liệu theo policy. Nó có thể giữ trace lỗi, trace chậm hoặc trace thỏa điều kiện đặc biệt dù tỷ lệ tổng thể thấp.

Đổi lại, Collector phải nhận và giữ dữ liệu ứng viên trước khi quyết định. Tail sampling làm tăng CPU và memory tại Collector, đồng thời cần routing phù hợp để spans của cùng trace đến đúng decision point.

Tail sampling giảm lượng traces được lưu ở backend, nhưng không giảm tương ứng lượng span mà ứng dụng đã tạo và gửi đến Collector.

### 5.3. Sampling traces không đồng nghĩa sampling metrics và logs

Trace sampler không tự động giảm mọi metric datapoint hoặc log record. Metrics thường dùng aggregation và cardinality control; logs dùng log level, filtering hoặc sampling policy riêng.

Không giảm metric sampling theo tỷ lệ trace một cách máy móc. Metrics cung cấp xu hướng tổng hợp; traces cung cấp mẫu request; logs cung cấp sự kiện chi tiết. Mỗi signal cần chính sách riêng.

### 5.4. Sampling phải phù hợp mục tiêu vận hành

Tỷ lệ thấp hơn giảm chi phí traces nhưng có thể làm giảm khả năng tìm request hiếm. Cần cân nhắc:

- Lưu tỷ lệ cao hơn cho môi trường phát triển và kiểm thử.
- Giữ parent-based behavior để trace không bị chia rời.
- Dùng tail sampling nếu cần ưu tiên lỗi hoặc latency cao.
- Theo dõi tỷ lệ sampled, dropped và export failure.
- Giữ một số trace mẫu cho các operation quan trọng.
- Đánh giá tác động lên metric exemplars và trace-to-log navigation.

Không chọn tỷ lệ chỉ dựa trên chi phí lưu trữ. Hãy kiểm tra liệu dữ liệu còn đủ để trả lời các câu hỏi điều tra thực tế hay không.

## 6. Cardinality của metrics là chi phí bộ nhớ và backend

Metric SDK duy trì aggregation theo metric stream và attribute set. Mỗi tổ hợp attribute có thể tạo một series riêng. Cardinality tăng làm tăng memory trong SDK/backend, số datapoints export, index size và chi phí query.

Ví dụ một metric có các dimensions:

- 10 route templates.
- 5 HTTP methods.
- 5 nhóm status code.
- 3 regions.
- 2 environments.

Số tổ hợp lý thuyết là:

\[
10 \times 5 \times 5 \times 3 \times 2 = 1500
\]

Đó là 1.500 series cho một metric trong ví dụ, chưa tính các dimensions khác hoặc nhiều service instances. Với histogram được chuyển thành nhiều bucket series ở backend, số chuỗi lưu trữ có thể tăng thêm theo số bucket.

### 6.1. Tránh dimensions có giá trị gần như duy nhất

Không đưa các giá trị sau vào metric attributes nếu chúng thay đổi theo từng request:

- Trace ID hoặc Span ID.
- Request ID hoặc session ID.
- User ID, email hoặc order ID.
- URL path chứa ID thực.
- Exception message tùy biến.
- SQL statement có literal values.

Dùng route template, method, status code theo nhóm và các dimension có tập giá trị được kiểm soát.

### 6.2. Histogram boundaries cũng ảnh hưởng chi phí

Histogram có thể cung cấp phân bố latency và percentile khi backend hỗ trợ aggregation phù hợp. Tuy nhiên, nhiều bucket boundaries làm tăng số lượng datapoints hoặc series khi chuyển đổi sang định dạng backend.

Chọn boundaries dựa trên SLO và phân bố latency thực tế. Không thêm hàng chục bucket nếu các ngưỡng đó không giúp phân biệt trạng thái vận hành.

### 6.3. Theo dõi cardinality trước khi triển khai rộng

Kiểm tra số lượng attribute combinations trên metric quan trọng. Tạo cảnh báo khi số active series hoặc số metric streams tăng bất thường. Nếu backend hỗ trợ cardinality limit, hiểu rõ hành vi khi vượt giới hạn và cách dữ liệu bị loại.

## 7. Logs có thể là nguồn chi phí lớn

Logs thường chứa body và attributes có kích thước lớn. Một ứng dụng có thể ghi nhiều log hơn số spans, đặc biệt khi log debug được bật hoặc exception được ghi ở nhiều lớp.

Chi phí logs gồm:

- Tạo message và format string.
- Tạo structured fields và correlation metadata.
- MDC/context lookup.
- Async appender queue.
- Serialize JSON hoặc OTLP LogRecord.
- Gửi batch, retry và lưu index.
- Storage và query trên backend.

### 7.1. Dùng parameterized logging

Với SLF4J, parameterized logging tránh format message khi log level bị tắt:

~~~java
logger.debug("Loaded order {}", orderId);
~~~

Tuy nhiên, biểu thức được truyền làm argument vẫn được tính trước khi gọi method. Nếu tạo argument tốn kém, kiểm tra level trước:

~~~java
if (logger.isDebugEnabled()) {
    logger.debug("Order diagnostic {}", buildExpensiveDiagnostic(order));
}
~~~

Tránh serialize toàn bộ object hoặc request body cho một log debug trên đường xử lý nóng.

### 7.2. Log có cấu trúc nhưng giữ field cần thiết

Structured logging giúp backend truy vấn theo severity, logger, error type và Trace ID. Nhưng không nên thêm mọi field có sẵn vào mỗi record.

Chỉ giữ:

- Event hoặc message có ý nghĩa.
- Severity.
- Service/resource identity.
- Trace ID và Span ID khi có context.
- Error type và mã lỗi ổn định.
- Một số business attributes đã được kiểm soát.

Không ghi token, password, payload lớn hoặc thông tin cá nhân chỉ để thuận tiện debug.

### 7.3. Log sampling và mức độ quan trọng

Có thể giảm log lặp lại ở mức DEBUG/INFO bằng log level, rate limit hoặc sampling phù hợp. Nhưng cần giữ log lỗi, bảo mật và audit theo yêu cầu hệ thống.

Không áp dụng một tỷ lệ sampling chung cho mọi log. Một log hiếm có thể là bằng chứng duy nhất về một failure mode; cần cân nhắc giá trị điều tra và chính sách lưu trữ trước khi loại bỏ.

## 8. Batching và export ảnh hưởng đến CPU, memory và latency

Export từng span ngay khi kết thúc có thể tạo nhiều network calls và tăng overhead. Batch processor gom nhiều spans rồi gửi theo batch, giảm số lần gọi exporter nhưng giữ dữ liệu trong queue lâu hơn.

Trong Java SDK, BatchSpanProcessor thường phù hợp cho production hơn SimpleSpanProcessor, vốn gọi exporter cho từng span khi span kết thúc. Cách này tăng số lần gọi exporter và có thể thêm công việc vào thread kết thúc span; mức độ ảnh hưởng đến request path phụ thuộc exporter cụ thể và cách exporter thực hiện I/O.

Các tham số batch span processor thường được điều khiển bằng:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
~~~

Đây là ví dụ giá trị cấu hình; default và hỗ trợ có thể thay đổi theo phiên bản OpenTelemetry Java. Queue lớn hơn có thể hấp thụ burst lâu hơn nhưng dùng thêm bộ nhớ. Batch lớn giảm số lần export nhưng tăng kích thước từng request và có thể tăng latency chờ đủ batch.

### 8.1. Queue đầy và dropped telemetry

Nếu exporter chậm hơn tốc độ tạo spans, queue có thể đầy. Khi đó SDK có thể drop spans mới hoặc báo lỗi theo implementation. Việc tăng queue size chỉ trì hoãn thời điểm đầy nếu tốc độ gửi lâu dài vẫn thấp hơn tốc độ tạo dữ liệu.

Theo dõi queue occupancy, export duration, failed exports và dropped spans. Điều chỉnh batch size, schedule delay, exporter timeout và backend throughput dựa trên số liệu.

### 8.2. Batch ở SDK và batch ở Collector

SDK batch processor và Collector batch processor nằm ở hai chặng khác nhau:

~~~text
Application
  |
  v
SDK BatchSpanProcessor queue
  |
  | OTLP batch
  v
Collector receiver
  |
  v
Collector batch processor
  |
  | backend export batch
  v
Backend
~~~

Hai lớp batching có thể cùng tồn tại. Mỗi lớp có queue, batch size và timeout riêng; tổng bộ nhớ cần tính cho cả hai. Không tăng tất cả queue và batch size cùng lúc mà không đo memory và export latency.

### 8.3. Compression đổi CPU lấy network bandwidth

Nén OTLP payload có thể giảm bytes truyền qua mạng và chi phí egress. Đổi lại, serialize/compress và decompress tiêu thụ CPU ở exporter và receiver.

Nếu hệ thống bị giới hạn băng thông hoặc chi phí egress cao, compression có thể hữu ích. Nếu CPU đã bão hòa và network còn dư, compression có thể làm tình hình tệ hơn. Đo cả CPU và bytes trước khi bật hoặc thay đổi compression.

## 9. Cấu hình Collector để kiểm soát tài nguyên

Collector cần giới hạn bộ nhớ và gom batch trước khi export. Ví dụ pipeline traces:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  otlp:
    endpoint: traces-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Ví dụ minh họa cần điều chỉnh theo phiên bản Collector và giới hạn container. Memory limiter nên đứng sớm trong processor chain để giảm nguy cơ Collector vượt memory budget. Batch processor gom dữ liệu trước exporter.

### 9.1. Sending queue và persistent storage

Sending queue hấp thụ chênh lệch tạm thời giữa tốc độ nhận và tốc độ backend ingest. Queue memory tiêu thụ RAM; persistent queue dùng disk và thêm chi phí I/O.

Persistent queue có thể giúp dữ liệu sống qua restart, nhưng cần theo dõi disk usage, IOPS, queue age và tốc độ drain. Không dùng volume không giới hạn hoặc để queue tăng mãi khi backend không phục hồi.

### 9.2. Tail sampling có memory budget riêng

Tail sampling giữ spans theo trace trong thời gian chờ đủ dữ liệu để quyết định. Số trace đồng thời, số spans mỗi trace và decision wait window đều ảnh hưởng memory.

Nếu traffic tăng đột biến, số trace đang được giữ có thể tăng mạnh. Cần cấu hình giới hạn trace count, decision wait và policy phù hợp với RAM của Collector. Theo dõi dropped traces và eviction để hiểu khi nào dữ liệu không được giữ đủ lâu.

### 9.3. Tài nguyên Collector không thay thế tài nguyên ứng dụng

Collector có thể chịu trách nhiệm batching, filtering, tail sampling và export. Nhưng ứng dụng vẫn phải thực hiện instrumentation hooks, tạo context và ghi dữ liệu vào SDK. Tăng CPU/RAM của Collector không trực tiếp giảm CPU allocation của Java process.

Đo từng thành phần riêng để biết bottleneck nằm ở application, Collector hay backend.

## 10. Tối ưu instrumentation trong Java/Spring Boot

Tối ưu nên bắt đầu bằng việc loại bỏ dữ liệu thừa, giảm cardinality và giữ instrumentation ở ranh giới có ý nghĩa.

### 10.1. Tránh tính toán attributes đắt tiền khi span không recording

Nếu tạo attribute đòi hỏi truy vấn, serialize hoặc dựng chuỗi lớn, chỉ thực hiện khi span đang recording và dữ liệu thực sự cần thiết.

~~~java
Span span = tracer.spanBuilder("checkout.calculate-price").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("cart.item_count", itemCount);
        span.setAttribute("checkout.channel", channel);

        // Chỉ tạo diagnostic payload khi có trace được ghi.
        span.setAttribute("cart.summary", buildSmallSummary(cart));
    }

    calculatePrice(cart);
} catch (RuntimeException error) {
    if (span.isRecording()) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
    }
    throw error;
} finally {
    span.end();
}
~~~

Không dùng isRecording như cơ chế bảo vệ dữ liệu nhạy cảm. Nếu span recording, attribute vẫn có thể được export; luôn áp dụng chính sách data minimization.

### 10.2. Dùng attributes có kích thước nhỏ và schema ổn định

Ưu tiên boolean, số, enum hoặc string ngắn có ý nghĩa. Tránh serialize object nghiệp vụ hoặc lưu collection lớn. Dùng tên attribute nhất quán theo semantic conventions khi có thuộc tính chuẩn.

Không thêm cùng một metadata vào mọi span nếu nó đã có ở Resource. Ngược lại, không đưa giá trị thay đổi theo request vào Resource.

### 10.3. Chọn đúng ranh giới span

Span nên đại diện cho operation có ý nghĩa như HTTP request, database call, messaging operation hoặc business step. Không tạo span cho từng dòng code hoặc getter/setter.

Một span quá nhỏ tạo overhead và làm trace khó đọc. Một span quá lớn che mất vị trí gây chậm. Chọn mức chi tiết đủ để tìm bottleneck.

### 10.4. Tránh auto instrumentation và manual instrumentation trùng nhau

Java Agent có thể tự instrument HTTP, JDBC và messaging. Manual span nên bổ sung ngữ cảnh nghiệp vụ, không lặp lại cùng một client call.

Trước khi thêm instrumentation thủ công, kiểm tra trace hiện có. Nếu cùng operation đã có span tự động, tạo một business span ở ranh giới khác hoặc bổ sung attributes vào span hiện tại khi API/integration hỗ trợ.

### 10.5. Đừng dùng synchronous export trên request path

Với workload production, dùng batch exporter phù hợp. Tránh cấu hình khiến request thread phải chờ network export khi kết thúc span. Nếu backend chậm, synchronous export có thể trực tiếp làm tăng request latency.

## 11. Ước lượng ngân sách telemetry

Một mô hình đơn giản giúp ước lượng volume trước khi triển khai:

\[
V_{spans} = R \times S \times P
\]

Trong đó:

- \(R\) là request rate mỗi giây.
- \(S\) là số spans trung bình trên mỗi request.
- \(P\) là tỷ lệ trace được sample và export.

Ví dụ với 2.000 requests/second, 6 spans/request và sampling ratio 10%:

\[
V_{spans} = 2000 \times 6 \times 0.10 = 1200
\]

Ước lượng khoảng 1.200 spans/second được export nếu sampling và traffic ổn định. Con số này chưa gồm spans ngoài request, retry, log records, metrics, serialization overhead và batch behavior.

### 11.1. Ước lượng bytes

Nếu kích thước span trung bình sau serialization là \(B\), lượng dữ liệu traces thô gần đúng:

\[
D_{day} \approx V_{spans} \times B \times 86400
\]

Cần dùng kích thước đo từ payload thực tế. Attributes, events, links, resource metadata và compression làm thay đổi bytes trên mạng và storage. Backend index có thể cần dung lượng lớn hơn payload ingest.

### 11.2. Ước lượng metric streams

Số metric streams tăng theo tổ hợp attribute values. Một phép tính sơ bộ:

\[
N_{series} \approx \prod_{i=1}^{n} C_i
\]

Trong đó \(C_i\) là số giá trị dự kiến của dimension thứ i. Đây là upper-bound đơn giản; không phải mọi tổ hợp đều xuất hiện. Dù vậy, chỉ một dimension không giới hạn như user ID có thể làm số series tăng rất nhanh.

### 11.3. Không tối ưu dựa trên ước lượng duy nhất

Ước lượng giúp chuẩn bị capacity, nhưng benchmark phải dùng traffic thực tế. Peak traffic, burst, retry, backend outage và cardinality mới thường làm chi phí khác xa trung bình.

## 12. Đo overhead bằng benchmark có kiểm soát

Không có benchmark chung thay thế được việc đo trên service thực. Một phép so sánh tốt cần cùng workload, dữ liệu, JVM flags, phần cứng và trạng thái warm-up.

### 12.1. Thiết lập baseline

Chạy ứng dụng không bật telemetry hoặc dùng cấu hình tối thiểu để đo:

- Throughput (requests/second).
- p50, p95 và p99 latency.
- CPU usage.
- Heap used và RSS.
- Allocation rate.
- GC count, GC CPU và pause time.
- Network bytes và backend calls nếu có.

Lưu lại cấu hình JVM, heap size, garbage collector, CPU quota, container memory limit và workload generator.

### 12.2. Bật telemetry theo từng bước

So sánh các cấu hình theo từng mức:

| Lần chạy | Cấu hình | Mục tiêu |
|---|---|---|
| A | Không instrumentation | Baseline |
| B | Java Agent, traces sampling thấp | Chi phí hook và trace cơ bản |
| C | Traces sampling 100% | Chi phí recording/export đầy đủ |
| D | Traces + metrics | Chi phí metric instruments và aggregation |
| E | Traces + metrics + logs | Chi phí correlation và log pipeline |
| F | Cấu hình production dự kiến | Overhead sau sampling, batching và Collector |

Giữ nguyên workload giữa các lần chạy. Chỉ thay một nhóm cấu hình mỗi lần để xác định nguồn tăng chi phí.

### 12.3. Warm-up và lặp lại

JVM cần thời gian warm-up để JIT compiler tối ưu code. Không lấy số liệu từ vài giây đầu làm kết luận steady-state.

Chạy nhiều lần, dùng cùng khoảng đo, bỏ warm-up interval và so sánh median hoặc phân bố kết quả. Ghi lại độ biến thiên giữa các lần chạy; một chênh lệch nhỏ hơn nhiễu đo có thể không có ý nghĩa.

### 12.4. Công cụ quan sát

Có thể dùng:

- Java Flight Recorder (JFR) để xem allocation, CPU samples, GC và thread activity.
- JDK Mission Control để phân tích recording JFR.
- Async-profiler để profile CPU và allocation.
- GC logs hoặc JFR GC events để đánh giá pause và allocation pressure.
- Load testing tool để tạo request mix ổn định.
- Collector internal telemetry để xem queue, export failure và process resources.
- Backend usage metrics để theo dõi ingest, storage và query cost.

JMH phù hợp để đo microbenchmark cho một thao tác nhỏ như tạo attributes hoặc ghi metric. Nó không thay thế load test end-to-end vì không mô phỏng đầy đủ framework, network, Collector và backend.

### 12.5. Tính overhead theo baseline

Có thể tính phần trăm thay đổi cho một chỉ số:

\[
Overhead(\%) = \frac{Value_{telemetry} - Value_{baseline}}{Value_{baseline}} \times 100
\]

Với throughput, chiều thay đổi ngược lại có thể được biểu diễn thành mức suy giảm:

\[
ThroughputLoss(\%) = \frac{R_{baseline} - R_{telemetry}}{R_{baseline}} \times 100
\]

Không gộp CPU, latency, memory và throughput thành một con số duy nhất nếu chúng có trade-off khác nhau. Báo cáo riêng từng chỉ số và điều kiện đo.

## 13. Đọc kết quả và chọn hướng tối ưu

| Quan sát | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| CPU tăng khi bật agent | Nhiều instrumentation hooks hoặc spans | Profile method nóng, kiểm tra span volume |
| Allocation tăng mạnh | Attributes, events, log payload hoặc object creation | JFR allocation profile |
| GC pause tăng | Queue/aggregation giữ object hoặc allocation burst | Kiểm tra live heap và GC logs |
| RSS Collector tăng | Queue lớn, tail sampling hoặc batch buffer | Queue occupancy, memory limiter, decision wait |
| Request latency tăng | Synchronous export hoặc instrumentation trên hot path | Kiểm tra exporter và profiler |
| Network egress tăng | Sampling cao, batch payload lớn hoặc log volume | Kiểm tra export rate, compression và payload size |
| Backend storage tăng | Trace volume, metric cardinality hoặc log retention | Kiểm tra sampled spans, series count và retention |
| Metric query chậm | Cardinality hoặc histogram dimensions cao | Giảm dimensions và bucket không cần thiết |
| Queue thường xuyên đầy | Backend ingest chậm hoặc retry kéo dài | So sánh input/export rate và backend capacity |
| Tail sampling drop tăng | Không đủ memory hoặc trace routing không phù hợp | Điều chỉnh capacity và policy |

Ưu tiên xử lý nguyên nhân tạo ra nhiều dữ liệu hoặc chi phí trên hot path. Tăng heap hoặc CPU chỉ giúp khi bottleneck thực sự là capacity và workload có thể được hấp thụ bằng tài nguyên bổ sung.

## 14. Checklist kiểm soát hiệu năng và chi phí

- [ ] Đo baseline trước khi bật instrumentation.
- [ ] Tách startup overhead khỏi steady-state overhead.
- [ ] Đo CPU, throughput, p95/p99 latency, heap, RSS, allocation và GC.
- [ ] Profile Java Agent hooks và các method instrumentation nóng.
- [ ] Kiểm tra số spans trung bình trên mỗi request.
- [ ] Tránh spans quá nhỏ hoặc instrumentation trùng operation.
- [ ] Dùng head sampling hoặc tail sampling theo nhu cầu điều tra.
- [ ] Hiểu tail sampling vẫn yêu cầu Collector nhận và giữ spans ứng viên.
- [ ] Giữ attributes nhỏ, ổn định và có ý nghĩa.
- [ ] Không lưu payload lớn hoặc dữ liệu nhạy cảm trong span.
- [ ] Giữ metric cardinality ở mức có kiểm soát.
- [ ] Chọn histogram boundaries theo SLO và phân bố thực tế.
- [ ] Dùng parameterized logging và tránh format dữ liệu đắt tiền khi log level tắt.
- [ ] Dùng BatchSpanProcessor phù hợp cho production.
- [ ] Sizing SDK queue và Collector queue riêng biệt.
- [ ] Theo dõi export failures, dropped telemetry và queue occupancy.
- [ ] Đánh giá compression theo CPU và network bandwidth.
- [ ] Đo memory và disk của Collector, nhất là khi dùng persistent queue/tail sampling.
- [ ] Benchmark theo workload đại diện sau JVM warm-up.
- [ ] Lặp lại phép đo và ghi rõ JVM, CPU quota, memory limit cùng cấu hình telemetry.

## 15. Bài tập thực hành: đo overhead của checkout service

Một Spring Boot checkout service đang xử lý request ổn định. Hãy đo chi phí khi thêm OpenTelemetry theo các bước:

1. Chạy load test không bật telemetry và ghi baseline throughput, p95/p99 latency, CPU, heap, RSS, allocation và GC.
2. Bật Java Agent với traces sampling thấp, giữ nguyên workload và đo lại.
3. Tăng sampling lên 100% để thấy chi phí recording và export đầy đủ.
4. Bật metrics với route, method và status dimensions đã chuẩn hóa.
5. Bật structured logs có Trace ID/Span ID correlation.
6. Kiểm tra số spans/request, metric series và log records/second.
7. Dùng JFR hoặc async-profiler để tìm method và allocation sites tăng nhiều nhất.
8. Điều chỉnh một yếu tố: sampling, span attributes, batch size hoặc log level.
9. Chạy lại cùng workload và so sánh với baseline.
10. Ghi lại trade-off giữa độ chi tiết telemetry, overhead ứng dụng và chi phí Collector/backend.

Báo cáo thực hành nên có bảng:

| Chỉ số | Baseline | Telemetry config | Chênh lệch |
|---|---:|---:|---:|
| Throughput | Đo thực tế | Đo thực tế | Tính phần trăm |
| p95 latency | Đo thực tế | Đo thực tế | Tính phần trăm |
| CPU | Đo thực tế | Đo thực tế | Tính phần trăm |
| Heap/RSS | Đo thực tế | Đo thực tế | Tính phần trăm |
| Allocation rate | Đo thực tế | Đo thực tế | Tính phần trăm |
| GC pause | Đo thực tế | Đo thực tế | Tính phần trăm |
| Exported spans/second | 0 hoặc baseline | Đo thực tế | Ghi volume |
| Metric series | 0 hoặc baseline | Đo thực tế | Ghi cardinality |
| Log records/second | Baseline | Đo thực tế | Ghi volume |

Không điền số giả định vào báo cáo. Dùng số liệu thực nghiệm và ghi rõ cấu hình sampling, Java Agent/SDK version, Collector resources, backend và thời gian đo.

## Kết luận

Chi phí OpenTelemetry đến từ instrumentation hooks, span và context lifecycle, metric aggregation, log correlation, allocation, batching, export và xử lý ở Collector/backend. Sampling, giảm cardinality, giới hạn attributes, batch export và log discipline giúp kiểm soát chi phí, nhưng mỗi lựa chọn có trade-off về độ chi tiết, độ trễ và khả năng điều tra. Cách ra quyết định đáng tin cậy là đo baseline, bật telemetry theo từng signal, profile CPU/allocation/GC, theo dõi queue và backend ingest, rồi điều chỉnh dựa trên workload thực tế của Java/Spring Boot service.
