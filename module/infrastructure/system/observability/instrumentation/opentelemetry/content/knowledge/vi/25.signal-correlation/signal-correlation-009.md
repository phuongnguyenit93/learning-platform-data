# Từ cảnh báo hoặc số đo bất thường tới dữ liệu điều tra

Metrics, traces và logs trả lời ba câu hỏi khác nhau khi một dịch vụ gặp sự cố. Metrics cho biết điều gì đang thay đổi và mức độ ảnh hưởng rộng đến đâu. Traces cho thấy một request đi qua những thành phần nào và bị chậm hoặc lỗi ở bước nào. Logs cung cấp sự kiện chi tiết được ghi trong lúc các thành phần xử lý request.

Giá trị của observability tăng lên khi có thể đi từ một cảnh báo hoặc metric bất thường đến đúng trace, rồi từ trace đến các log record liên quan. OpenTelemetry hỗ trợ mối liên kết này thông qua Resource attributes nhất quán, trace context trong logs và exemplars trong metrics. Việc liên kết cần được thiết kế từ ứng dụng Java/Spring Boot, SDK, Collector đến backend; chỉ bật cả ba signal chưa đủ để chúng tự động tìm thấy nhau.

Bài này trình bày quy trình điều tra từ alert đến metric, từ metric đến trace và từ trace đến logs; cách cấu hình correlation trong Java/Spring Boot; vai trò của exemplars, Trace ID và Span ID; cùng những giới hạn do sampling, cardinality, đồng hồ và retention.

## 1. Vai trò của từng signal trong điều tra

Mỗi signal thể hiện một góc nhìn khác nhau của cùng hệ thống:

| Signal | Câu hỏi chính | Dữ liệu thường dùng |
|---|---|---|
| Metrics | Điều gì bất thường và ảnh hưởng rộng đến đâu? | Request rate, error rate, latency, saturation |
| Traces | Một request cụ thể đi qua đâu và chậm ở bước nào? | Span, parent-child relationship, duration, status |
| Logs | Thành phần đã ghi nhận sự kiện gì khi request chạy? | Error, exception, business event, diagnostic context |

Ví dụ, dashboard cho thấy p95 latency của dịch vụ checkout tăng. Metric giúp xác định bất thường bắt đầu ở thời điểm nào, ảnh hưởng đến route nào và có đi kèm error rate hay không. Trace cho thấy request chậm ở HTTP client call đến payment service. Logs liên kết với span đó có thể cho biết timeout, mã lỗi hoặc thông tin retry.

~~~text
Alert: checkout p95 latency tăng
              |
              v
Metrics: route, service, environment, time window
              |
              v
Exemplar / trace context
              |
              v
Trace: request -> checkout -> payment client
              |
              v
Logs: cùng trace_id / span_id
              |
              v
Nguyên nhân và phạm vi ảnh hưởng
~~~

Không phải mọi metric point đều có trace tương ứng, và không phải mọi log record đều thuộc một trace. Correlation giúp tìm dữ liệu liên quan khi có đủ context; nó không biến ba signal thành một loại dữ liệu duy nhất.

## 2. Bắt đầu từ alert và metric bất thường

Một alert hữu ích phải cung cấp đủ ngữ cảnh để người trực có thể tìm đúng chuỗi telemetry. Alert chỉ ghi “latency cao” thường không đủ để xác định service, route, môi trường và khoảng thời gian cần điều tra.

Thông tin nên có trong alert:

- Service hoặc workload bị ảnh hưởng.
- Môi trường và vùng triển khai.
- Metric và điều kiện kích hoạt.
- Route, operation hoặc nhóm dimension liên quan nếu có.
- Thời điểm bắt đầu, thời gian đánh giá và dashboard liên quan.
- Mức độ nghiêm trọng và link đến runbook nếu có.

Resource attributes như service.name, service.namespace, service.version và deployment.environment.name giúp xác định workload nhất quán giữa metrics, traces và logs. Các dimension như HTTP method, route hoặc status code có thể giúp khoanh vùng nguyên nhân.

### 2.1. Chọn metric dimension có ích cho điều tra

Một metric về request duration có thể được phân tích theo service, route, method và môi trường. Những dimension này thường giúp tìm vùng bất thường mà không tạo quá nhiều time series.

Ví dụ query PromQL minh họa cho histogram p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, http_route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Tên metric và label trong ví dụ phụ thuộc cách backend chuyển đổi OTLP metrics sang Prometheus naming. Cần đối chiếu tên thực tế trong backend. Tránh giả định mọi hệ thống đều giữ nguyên dấu chấm trong semantic convention hoặc chuyển đổi label giống nhau.

Khi metric cho thấy route nào có latency cao, dùng cùng route và service để lọc traces. Nếu alert chỉ có service name và không có route, vẫn có thể bắt đầu từ service rồi thu hẹp bằng trace duration, span name và attributes.

### 2.2. Không đưa Trace ID vào metric labels

Trace ID, Span ID và request ID có cardinality rất cao. Nếu thêm chúng vào metric attributes, mỗi request có thể tạo một time series mới, làm tăng mạnh dung lượng và chi phí truy vấn.

Metrics nên chứa dimension có tập giá trị được kiểm soát, ví dụ:

- service.name
- deployment.environment.name
- http.request.method
- http.route
- http.response.status_code

Trace ID và Span ID nên được lưu trong traces hoặc log records, và được liên kết với metric thông qua exemplar khi backend hỗ trợ.

## 3. Từ metric đến trace bằng exemplar

Exemplar là một mẫu dữ liệu gắn với một metric datapoint hoặc aggregation, thường mang trace context để người dùng có thể chuyển từ metric sang một trace đại diện.

Ví dụ, histogram ghi nhận latency của hàng nghìn request. Thay vì lưu Trace ID cho từng request thành metric label, metric backend có thể lưu exemplar cho một số quan sát, kèm Trace ID và Span ID tương ứng. Khi xem điểm metric bất thường, người vận hành có thể chọn exemplar để mở trace liên quan.

~~~text
Metric histogram
  service.name = checkout
  http.route = /orders
  p95 latency = 1.8 s
       |
       +-- Exemplar A: trace_id = 4bf9...
       |
       +-- Exemplar B: trace_id = 8a21...
                         |
                         v
                  Trace backend
                         |
                         v
                 Trace detail view
~~~

Exemplar không phải bản sao đầy đủ của metric observation và cũng không phải danh sách tất cả requests. Nó là một mẫu có giới hạn giúp liên kết metric với trace.

### 3.1. Điều kiện để exemplar hữu ích

Để điều hướng từ metric sang trace hoạt động, cần có:

1. SDK hoặc instrumentation tạo exemplar có trace context khi phù hợp.
2. Metric pipeline giữ exemplar trong quá trình export.
3. Collector processors không loại bỏ hoặc làm mất exemplar.
4. Metric backend hỗ trợ ingest và lưu exemplar.
5. Trace backend có trace tương ứng và người dùng có quyền truy cập.
6. UI hoặc dashboard được cấu hình để mở trace bằng Trace ID.

Không phải mọi SDK, exporter, Collector processor hay backend đều hỗ trợ đầy đủ exemplar. Kiểm tra capability thực tế của phiên bản và cấu hình đang triển khai.

### 3.2. Exemplar không thay thế metric attributes

Metric attributes dùng để nhóm và tổng hợp time series. Exemplar lưu một mẫu liên kết đến trace. Hai mục đích khác nhau:

| Thành phần | Dùng để |
|---|---|
| Metric attributes | Nhóm số đo theo service, route, method, region |
| Metric value | Biểu diễn count, sum, bucket hoặc giá trị đo |
| Exemplar | Đưa người dùng từ một quan sát metric đến trace đại diện |

Không thêm Trace ID vào attributes chỉ vì backend chưa hiển thị exemplar. Hãy kiểm tra SDK, OTLP path và khả năng backend trước khi chọn một giải pháp thay thế.

### 3.3. Sampling ảnh hưởng đến exemplar

Exemplar thường cần một trace context có thể truy xuất. Nếu trace bị loại bởi sampling hoặc không được lưu ở trace backend, liên kết có thể dẫn đến trace không tồn tại.

Cần phân biệt:

- SDK head sampling có thể không ghi lại trace ngay từ đầu.
- Tail sampling ở Collector có thể loại trace sau khi SDK đã tạo spans.
- Metric datapoint có thể vẫn được giữ dù trace tương ứng không được lưu.
- Backend có thể hết retention của trace trước khi metric exemplar hết retention.

Vì vậy, exemplar là đường dẫn điều tra hữu ích nhưng không bảo đảm luôn mở được trace. Thiết kế sampling và retention cần cân nhắc nhu cầu điều tra.

## 4. Trace context là cầu nối giữa spans và logs

Trace context chuẩn của OpenTelemetry chứa Trace ID, Span ID và trace flags. Khi log được phát trong lúc một span đang active, logging instrumentation có thể gắn Trace ID và Span ID vào log record.

Hai trường này cho phép backend liên kết log với trace:

- Trace ID xác định trace chứa request.
- Span ID xác định span hiện tại tại thời điểm log được ghi.
- Trace flags mang thông tin điều khiển như sampled flag theo W3C Trace Context.

Ví dụ log record có correlation fields:

~~~json
{
  "timestamp": "2026-12-05T09:15:21.410Z",
  "severity_text": "ERROR",
  "body": "Payment authorization timed out",
  "resource": {
    "service.name": "checkout"
  },
  "attributes": {
    "logger.name": "com.example.checkout.PaymentClient",
    "error.type": "TimeoutException"
  },
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Đây là ví dụ cấu trúc minh họa. Trong OpenTelemetry Logs data model, Trace ID và Span ID là trường correlation của log record; backend có thể hiển thị chúng thành link đến trace.

### 4.1. Vì sao phải gắn Span ID, không chỉ Trace ID?

Trace ID đưa người điều tra đến toàn bộ trace. Span ID giúp xác định chính xác span đang active khi log được ghi.

Một request có thể có nhiều span: HTTP server, business operation, HTTP client, JDBC và messaging. Nếu chỉ có Trace ID, người điều tra phải tự tìm span phù hợp. Có cả Span ID sẽ giúp mở đúng span và đặt log vào đúng đoạn xử lý.

### 4.2. Log ngoài span context

Một số log được ghi ngoài request context, ví dụ startup log, scheduler log hoặc background maintenance. Những log này có thể không có Trace ID và Span ID.

Không tự gán một Trace ID giả để làm cho log trông như đã được liên kết. Nếu công việc nền có một operation context riêng, hãy tạo span phù hợp hoặc dùng correlation ID nghiệp vụ có ý nghĩa rõ ràng. Nếu không có context, giữ log như một record độc lập.

## 5. Truyền context qua các dịch vụ

Trace context chỉ liên kết được các spans khi được truyền qua ranh giới dịch vụ. Với HTTP, W3C Trace Context thường sử dụng các headers như traceparent và tracestate.

~~~text
Client service
  |
  | traceparent: 00-<trace-id>-<span-id>-01
  v
HTTP request
  |
  v
Server service
  |
  +-- Extract remote parent context
  |
  +-- Create server span in same trace
  |
  +-- Log record contains trace_id / span_id
~~~

Java Agent thường tự instrument các framework HTTP phổ biến và thực hiện inject/extract context khi integration hỗ trợ. Với thư viện hoặc protocol tùy chỉnh, developer có thể cần instrument thủ công và dùng propagator phù hợp.

### 5.1. Context propagation trong Java

Khi dùng OpenTelemetry API, lấy context hiện tại để tạo span con và đảm bảo scope được đóng sau khi thao tác hoàn tất.

~~~java
Span span = tracer.spanBuilder("checkout.validate-order").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
    logger.info("Order validation completed");
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Ví dụ này minh họa span được đặt làm current trong lúc xử lý. Logging instrumentation có thể đọc current context để gắn Trace ID và Span ID vào log record nếu được cấu hình hỗ trợ.

Không ghi Trace ID vào message bằng cách tự nối chuỗi nếu logging integration đã cung cấp structured correlation fields. Dữ liệu có cấu trúc giúp backend lọc và liên kết đáng tin cậy hơn.

### 5.2. Context trong xử lý bất đồng bộ

Trong Java, context có thể bị mất khi công việc chuyển sang executor, callback hoặc thread khác nếu thư viện không tự truyền context. Khi đó, span của tác vụ nền có thể không còn quan hệ cha-con và log record không có trace correlation.

Dùng instrumentation hoặc context propagation mechanism phù hợp với executor/framework. Không chỉ dựa vào ThreadLocal thủ công mà bỏ qua lifecycle của task, vì context có thể bị rò rỉ giữa các request nếu không được restore đúng cách.

### 5.3. Baggage không thay thế Trace ID

Baggage truyền các key-value context qua dịch vụ, thường dùng cho metadata cần được chia sẻ. Baggage không phải định danh trace và không thay thế traceparent.

Không đưa token, password, email, thông tin cá nhân hoặc dữ liệu bí mật vào baggage. Baggage có thể được propagate đến nhiều dịch vụ và có thể bị ghi log nếu instrumentation được cấu hình như vậy.

## 6. Resource attributes giúp tìm cùng một service trên ba signal

Resource mô tả thực thể tạo telemetry. Để điều tra xuyên metrics, traces và logs, các Resource attributes quan trọng cần thống nhất.

Ví dụ:

~~~text
service.name = checkout
service.namespace = commerce
service.version = 2.4.1
deployment.environment.name = production
cloud.region = ap-southeast-1
~~~

Cùng một service có thể tạo:

- Metric datapoints với Resource attributes trên.
- Spans mang cùng Resource.
- Log records mang cùng Resource nếu log pipeline gắn Resource tương ứng.

Khi backend chuyển đổi Resource attributes thành labels hoặc fields, quy tắc tên có thể thay đổi. Hãy xác nhận cách backend biểu diễn Resource và dùng cùng quy ước trong dashboard, alert và truy vấn.

### 6.1. service.name phải ổn định và có ý nghĩa

service.name là khóa quan trọng để nhóm telemetry theo service. Không dùng hostname, Pod UID hoặc instance ID làm service name nếu muốn gom các replica thành một service logic.

Dùng service.instance.id hoặc các thuộc tính process/container phù hợp để phân biệt instance. Cách đặt Resource nên tuân theo OpenTelemetry semantic conventions và thống nhất giữa Java Agent, SDK và Collector.

### 6.2. Tránh Resource attributes thay đổi theo request

Không đặt Trace ID, request ID, user ID hoặc route cụ thể vào Resource. Những giá trị này thay đổi theo request và làm Resource identity phân mảnh.

Route và method thường thuộc span attributes hoặc datapoint attributes. Trace ID thuộc trace context; request correlation nghiệp vụ có thể thuộc log/span attributes theo chính sách dữ liệu.

## 7. Semantic conventions làm cho truy vấn nhất quán

Semantic conventions chuẩn hóa tên attribute và metric giữa các thư viện, framework và ngôn ngữ. Nếu một service dùng http.route, service khác dùng route và service thứ ba dùng url.path, việc tạo dashboard và truy vấn chung sẽ khó hơn.

Một số HTTP attributes thường dùng:

| Attribute | Ý nghĩa |
|---|---|
| http.request.method | HTTP method |
| http.route | Route template đã chuẩn hóa |
| http.response.status_code | HTTP status code |
| server.address | Địa chỉ server |
| service.name | Service tạo telemetry |

Dùng route template như /orders/{orderId} thay vì URL path có ID thực. Cách này giúp metric cardinality thấp và tạo truy vấn thống nhất.

### 7.1. Đừng nhầm route template với URL đầy đủ

URL đầy đủ có thể chứa query parameters hoặc dữ liệu nhạy cảm. Ghi toàn bộ URL vào metric dimensions vừa tăng cardinality vừa có nguy cơ rò rỉ thông tin.

Ưu tiên semantic attributes chuẩn hóa. Nếu backend dùng cách đặt tên khác sau khi ingest, ghi nhận mapping trong dashboard/query layer.

### 7.2. Đồng bộ Resource và attributes trong Collector

Collector có thể dùng processors để chuẩn hóa Resource hoặc record attributes trước khi export. Khi thay đổi tên key, cần bảo đảm cả metrics, traces và logs được xử lý tương thích.

Nếu chỉ đổi service.name trong traces mà metrics giữ tên khác, alert có thể không tìm được trace theo service. Kiểm tra từng pipeline signal thay vì giả định processor áp dụng cho tất cả.

## 8. Quy trình điều tra từ alert đến nguyên nhân

Một quy trình thực tế có thể chia thành các bước sau:

### Bước 1: Xác nhận alert và phạm vi ảnh hưởng

- Xác nhận alert đang active hay đã tự hồi phục.
- Kiểm tra service, environment, region và route.
- Xem metric baseline, mức hiện tại và thời điểm bắt đầu.
- So sánh latency, error rate và traffic volume.

Một p95 tăng khi traffic gần bằng không có thể có ý nghĩa khác với p95 tăng trong lúc request rate tăng mạnh. Cần xem các metric liên quan trước khi chọn trace mẫu.

### Bước 2: Chọn một khoảng thời gian và dimension

Dùng cùng time window cho metric, trace và log. Chọn service/route/status tương ứng. Nếu dashboard cho phép, lọc theo instance hoặc zone để xác định vấn đề chỉ xảy ra ở một replica hay lan rộng.

Đảm bảo đồng hồ hệ thống được đồng bộ. Lệch thời gian giữa service, Collector và backend có thể khiến log hoặc span xuất hiện ngoài khoảng thời gian đang điều tra.

### Bước 3: Mở trace từ exemplar hoặc truy vấn trace

Nếu metric backend hiển thị exemplar, chọn exemplar trong vùng metric bất thường để mở trace. Nếu không có exemplar, tìm traces theo:

- Service name.
- Span name hoặc route.
- Khoảng thời gian.
- Duration vượt ngưỡng.
- Status ERROR hoặc exception attributes.

Trace mẫu nên đại diện cho request bị ảnh hưởng. Không chọn một trace ngẫu nhiên ngoài route hoặc time window của alert.

### Bước 4: Xác định span gây chậm hoặc lỗi

Trong trace, so sánh duration của các span con với span cha. Tìm operation có thời gian chờ dài, status lỗi hoặc retry. Xem parent-child relationship để biết độ trễ phát sinh ở service hiện tại hay dịch vụ downstream.

Không cộng duration của tất cả span con để suy ra request duration; các span có thể chạy song song hoặc lồng nhau.

### Bước 5: Mở logs từ Trace ID và Span ID

Từ span có vấn đề, dùng Trace ID và Span ID để tìm log record tương ứng. Kiểm tra exception, timeout, retry, business state và thông điệp từ dependency.

Nếu log chỉ có Trace ID, lọc toàn trace rồi dùng timestamp/logger để tìm đoạn liên quan. Nếu log có cả Span ID, có thể thu hẹp vào đúng span.

### Bước 6: Kiểm tra dữ liệu ở service downstream

Nếu span chậm là HTTP client hoặc messaging producer, tìm server/consumer span cùng Trace ID ở dịch vụ đích. Nếu không thấy, kiểm tra propagation headers, sampling và thời gian lưu trace.

Không có downstream span không luôn đồng nghĩa request không đến đích. Có thể instrumentation chưa bật, context không được propagate, sampling đã loại trace hoặc backend chưa nhận dữ liệu.

### Bước 7: Xác minh nguyên nhân bằng metric và log bổ sung

Sau khi xác định nguyên nhân khả dĩ, quay lại metrics để xem có tăng lỗi hoặc latency theo dependency/route không. Dùng logs để xác minh sự kiện cụ thể và kiểm tra phạm vi ảnh hưởng.

Một trace duy nhất chỉ là một mẫu. Trước khi kết luận sự cố diện rộng, kiểm tra nhiều trace và metric tổng hợp trong cùng khoảng thời gian.

## 9. Cấu hình logs để có trace correlation trong Java/Spring Boot

Có nhiều cách tích hợp OpenTelemetry Logs với Java logging framework. Java Agent có thể instrument một số logging framework và inject correlation fields vào MDC hoặc log record tùy phiên bản và cấu hình. Spring Boot thường dùng SLF4J với Logback hoặc Log4j2; cách cấu hình phụ thuộc backend log và integration đang dùng.

### 9.1. Structured logging

Ưu tiên log dạng cấu trúc thay vì chỉ ghi một chuỗi tự do. Các trường như timestamp, severity, logger name, service name, Trace ID, Span ID và message giúp backend tìm kiếm chính xác.

Ví dụ JSON log minh họa:

~~~json
{
  "timestamp": "2026-12-05T09:15:21.410Z",
  "severity": "ERROR",
  "service": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Payment authorization timed out"
}
~~~

Đây là định dạng ví dụ cho log backend. Khi export qua OpenTelemetry Logs, các trường cần được ánh xạ vào LogRecord và Resource theo data model; không nhất thiết giữ nguyên JSON schema bên ngoài.

### 9.2. MDC correlation

Một số Java instrumentation integrations có thể đưa Trace ID và Span ID vào MDC để pattern của Logback/Log4j2 in chúng ra. Nếu dùng MDC, cần kiểm tra:

- Integration có hỗ trợ logging framework và version đang chạy không?
- Correlation fields có được cập nhật theo current span không?
- MDC có được restore/clear khi thread được tái sử dụng không?
- Async appender có giữ context khi chuyển thread không?
- Collector có parse các field thành structured log attributes hay không?

Không tự tạo MDC key từ một trace ID cũ hoặc lưu context vào static field. Context phải gắn với operation hiện tại và được khôi phục đúng sau khi request kết thúc.

### 9.3. Không log toàn bộ context tùy tiện

Không ghi toàn bộ baggage, request headers hoặc object context vào logs. Chỉ chọn các trường cần cho điều tra và đã được duyệt về quyền riêng tư. Trace ID/Span ID thường đủ để liên kết telemetry; dữ liệu định danh người dùng cần được xử lý theo chính sách riêng.

## 10. Collector giữ liên kết giữa các signal

Collector có thể nhận traces, metrics và logs qua các pipeline riêng. Khi xử lý, tránh xóa các trường correlation hoặc Resource attributes cần thiết cho backend.

Ví dụ cấu trúc pipeline:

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

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    tls:
      insecure: true

  otlphttp/metrics:
    endpoint: http://metrics-backend:4318

  otlphttp/logs:
    endpoint: http://logs-backend:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/metrics]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs]
~~~

Đây là cấu hình minh họa. Thay endpoint, TLS và component theo backend, distribution và phiên bản Collector. Các pipeline độc lập nhưng có thể giữ cùng Resource identity và trace correlation nếu dữ liệu đầu vào có những trường đó.

### 10.1. Tránh làm mất exemplars

Một số processor hoặc chuyển đổi định dạng có thể không giữ nguyên exemplar. Nếu metric-to-trace navigation quan trọng, kiểm tra exemplar sau mỗi bước xử lý và ở backend cuối cùng.

### 10.2. Tránh loại bỏ trace context khỏi logs

Nếu dùng transform/filter processor để giảm dữ liệu log, không xóa Trace ID và Span ID khi chúng là khóa điều tra quan trọng. Nếu có chính sách redaction, phân biệt trường correlation kỹ thuật với dữ liệu cá nhân hoặc bí mật.

### 10.3. Không giả định Collector tự tạo correlation

Collector có thể xử lý và chuyển tiếp các trường hiện có. Nó không thể suy ra chính xác Trace ID cho một log record không có context, hoặc tạo exemplar đại diện cho metric observation nếu pipeline không có thông tin cần thiết.

Correlation phải được tạo tại nguồn hoặc instrumentation phù hợp, sau đó được giữ nguyên qua các pipeline.

## 11. Sampling và retention: vì sao link có thể không mở được?

Có thể metric exemplar chứa Trace ID nhưng trace không tìm thấy ở backend. Một số nguyên nhân:

- Trace bị head sampling loại tại SDK.
- Tail sampling ở Collector loại trace theo policy.
- Trace exporter lỗi hoặc queue đầy.
- Trace backend chưa ingest xong.
- Trace đã hết retention.
- UI mở nhầm tenant, project hoặc data source.

Logs cũng có thể hết retention trước traces hoặc ngược lại. Cần đồng bộ retention theo nhu cầu điều tra và chi phí.

### 11.1. Sampling cần xét nhu cầu điều tra

Head sampling giảm lượng spans ngay tại SDK. Nếu trace không được chọn, các spans có thể không đến Collector. Tail sampling cho phép quyết định sau khi Collector nhận trace, nhưng cần giữ trace data trong bộ nhớ hoặc buffer trong thời gian policy đánh giá.

Khi dùng tail sampling, đảm bảo các spans của cùng trace được định tuyến đến cùng collector decision point theo topology hỗ trợ. Nếu spans của một trace bị phân tán đến nhiều tail-sampling instances không có cơ chế phù hợp, quyết định có thể thiếu dữ liệu.

### 11.2. Exemplar và sampled trace

Một exemplar có thể trỏ đến trace không còn tồn tại hoặc không được lưu do sampling. UI cần xử lý trường hợp này rõ ràng để người vận hành biết trace không có sẵn thay vì nhầm đó là lỗi liên kết.

### 11.3. Retention phải đủ dài cho quy trình điều tra

Nếu metrics được giữ 30 ngày nhưng traces chỉ giữ 2 ngày, một alert được điều tra muộn có thể không còn trace mẫu. Logs có thể có retention khác nữa.

Chọn retention dựa trên:

- Thời gian phát hiện và phản hồi sự cố.
- Thời gian chờ người trực hoặc nhóm chuyên trách xử lý.
- Yêu cầu audit và chính sách lưu trữ.
- Chi phí của từng signal.
- Tỷ lệ sampling và dung lượng thực tế.

## 12. Clock synchronization và time window

Metrics, traces và logs thường được truy vấn theo thời gian. Nếu đồng hồ các node không đồng bộ, sự kiện trong cùng request có thể xuất hiện sai thứ tự hoặc nằm ngoài time window của dashboard.

Các nguồn lệch thời gian:

- Host hoặc VM không đồng bộ NTP.
- Container kế thừa thời gian host có vấn đề.
- Service ở nhiều region có clock skew.
- Timestamp log được tạo ở ứng dụng nhưng observed time được ghi tại Collector.
- Backend ingest hoặc index dữ liệu trễ.

Log record có thể có cả event timestamp và observed timestamp. Khi điều tra, phân biệt thời điểm sự kiện xảy ra với thời điểm hệ thống quan sát nhận được log.

Dùng time window có thêm khoảng đệm trước và sau alert. Nếu dashboard cho phép, mở rộng cửa sổ thời gian rồi lọc lại theo Trace ID để tránh bỏ sót do clock skew hoặc ingest delay.

## 13. Các lỗi thường gặp khi liên kết signal

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Alert có service nhưng không tìm thấy trace | Resource attributes không thống nhất hoặc trace chưa được lưu | So sánh service.name, environment và trace retention |
| Metric không có link exemplar | SDK/backend chưa hỗ trợ hoặc exemplar bị loại trong pipeline | Kiểm tra exemplar tại SDK, OTLP, Collector và backend |
| Exemplar mở trace không tồn tại | Sampling loại trace, ingest trễ hoặc hết retention | Kiểm tra sampling policy và trace storage |
| Trace có nhưng không thấy logs | Logging integration không inject context hoặc log pipeline mất fields | Kiểm tra Trace ID/Span ID trong log record |
| Log có Trace ID nhưng mở sai span | Thiếu Span ID hoặc log được ghi ngoài span scope | Kiểm tra current context và correlation fields |
| Downstream service không cùng Trace ID | Propagation headers không được inject/extract | Kiểm tra traceparent, instrumentation và custom HTTP client |
| Async task không liên kết trace | Context không được propagate qua executor/callback | Kiểm tra async instrumentation và context scope |
| Metrics bị tăng cardinality | Đưa request ID hoặc Trace ID vào metric attributes | Chuyển correlation sang exemplar hoặc traces/logs |
| Truy vấn không khớp giữa backend | Semantic attributes bị đổi tên hoặc Resource mapping khác nhau | Kiểm tra mapping và quy ước label |
| Log và trace lệch thời gian | Clock skew hoặc ingest delay | Kiểm tra NTP và mở rộng time window |
| Chỉ thấy lỗi ở một replica | Filter theo service nhưng không theo instance/zone | Thêm dimension instance/zone để khoanh vùng |
| Trace link mở sai tenant | UI dùng datasource hoặc tenant context khác | Kiểm tra backend routing và quyền truy cập |

## 14. Checklist thiết kế signal correlation

- [ ] Alert có service, environment, metric, time window và dashboard link.
- [ ] Metrics dùng dimensions có cardinality được kiểm soát.
- [ ] Không dùng Trace ID hoặc request ID làm metric label.
- [ ] SDK và backend giữ exemplars nếu cần metric-to-trace navigation.
- [ ] Trace backend có thể truy vấn bằng Trace ID.
- [ ] Logs được phát trong span context có Trace ID và Span ID.
- [ ] Java logging integration giữ context qua MDC hoặc structured log record.
- [ ] HTTP propagation dùng W3C Trace Context hoặc propagator được thống nhất.
- [ ] Async executor/callback truyền context đúng lifecycle.
- [ ] Resource attributes nhất quán giữa traces, metrics và logs.
- [ ] Semantic conventions được dùng nhất quán cho HTTP và service attributes.
- [ ] Collector processors không vô tình xóa exemplar hoặc correlation fields.
- [ ] Sampling policy phù hợp nhu cầu điều tra.
- [ ] Retention của metrics, traces và logs đủ cho thời gian phản hồi sự cố.
- [ ] Đồng hồ host/node được đồng bộ.
- [ ] Dashboard hỗ trợ mở trace từ exemplar và mở logs từ Trace ID/Span ID.
- [ ] Kiểm thử end-to-end bằng một request có cả metric, trace và log.

## 15. Bài tập thực hành: điều tra checkout latency tăng

Giả sử alert báo p95 latency của checkout tăng trên route /orders/{orderId} trong môi trường production.

Thực hiện theo quy trình:

1. Mở metric dashboard và xác nhận latency tăng trong cùng khoảng thời gian với alert.
2. Lọc theo service.name=checkout, deployment.environment.name=production và http.route=/orders/{orderId}.
3. Kiểm tra request rate và error rate để biết bất thường chỉ là latency hay đi kèm lỗi.
4. Chọn một exemplar có Trace ID nếu backend hỗ trợ.
5. Mở trace và xác định span có duration cao nhất trên critical path.
6. Nếu span là HTTP client đến payment, kiểm tra server span ở payment service bằng cùng Trace ID.
7. Mở logs theo Trace ID và Span ID của client/server span.
8. Tìm timeout, retry hoặc exception trong log record.
9. Quay lại metrics để kiểm tra latency/error rate của payment service có tăng cùng thời điểm không.
10. So sánh một số trace khác để xác định đây là một request riêng lẻ hay một xu hướng.

Kết quả điều tra cần ghi lại:

- Alert và time window.
- Service, route, region hoặc instance bị ảnh hưởng.
- Metric bất thường và mức thay đổi.
- Trace ID và span gây chậm.
- Log record liên quan và exception.
- Dependency hoặc bước xử lý được xác định là nguyên nhân.
- Bằng chứng metric cho thấy phạm vi ảnh hưởng.
- Hành động khắc phục và cách xác nhận sau thay đổi.

Bài tập này hoàn tất khi có thể đi từ alert đến một trace đại diện, mở được log record gắn với span và quay lại metrics để xác nhận phạm vi ảnh hưởng.

## Kết luận

Điều tra hiệu quả bắt đầu từ alert có ngữ cảnh, dùng metrics để xác định phạm vi và khoảng thời gian, dùng exemplar hoặc truy vấn để mở trace, rồi dùng Trace ID và Span ID để tìm logs liên quan. Resource attributes và semantic conventions nhất quán giúp tìm cùng một service trên ba signal; propagation giữ trace xuyên dịch vụ; sampling, retention và clock synchronization quyết định dữ liệu có sẵn khi cần điều tra hay không. Khi thiết kế đúng các điểm nối này trong Java/Spring Boot, SDK, Collector và backend, người vận hành có thể chuyển từ dấu hiệu bất thường đến bằng chứng cụ thể mà không làm metrics tăng cardinality bằng các định danh duy nhất.
