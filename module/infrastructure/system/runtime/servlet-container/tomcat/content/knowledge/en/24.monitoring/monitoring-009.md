# Truy vết phân tán và vị trí instrumentation

## 1. Mục tiêu bài học

Khi một ứng dụng web Java chạy trên Apache Tomcat chậm hoặc trả lỗi, thời gian người dùng chờ có thể được tiêu thụ ở nhiều nơi: reverse proxy, HTTP Connector, Servlet Filter, controller, service, JDBC pool, câu SQL, HTTP client gọi dịch vụ khác, message broker hoặc xử lý bất đồng bộ. Đo riêng thời gian xử lý request tại Tomcat hay đọc một dòng stack trace thường không đủ để trả lời chính xác phần nào làm chậm toàn bộ giao dịch.

**Truy vết phân tán (distributed tracing)** cung cấp một cách quan sát đường đi và mối quan hệ nhân quả của một thao tác xuyên nhiều tiến trình và dịch vụ. **Instrumentation** là thao tác thêm cơ chế thu thập telemetry vào thư viện, container, framework hoặc business code, bằng cách tự động (agent/library) hoặc thủ công (API). Trong Tomcat, điểm đặt instrumentation cần bám sát vòng đời Servlet, I/O Connector, thread context, async processing và các lời gọi outbound, tránh tạo span trùng hoặc làm thay đổi luồng xử lý.

Sau bài này, người đọc có thể:

- Phân biệt trace, span, parent/child, span link, event, attribute, resource và instrumentation scope.
- Hiểu cách trace context đi từ client/proxy qua Tomcat tới HTTP client, JDBC, message broker hoặc tác vụ async.
- Nhận diện vị trí đặt instrumentation ở Connector, Valve, Filter, Servlet, framework controller, service, repository và thư viện client.
- Chọn OpenTelemetry Java agent, thư viện instrumentation hoặc manual spans theo mục tiêu quan sát.
- Cấu hình Java agent và OTLP exporter trên Tomcat standalone không làm thay đổi WAR.
- Áp dụng W3C Trace Context (traceparent, tracestate) và hiểu giới hạn bảo mật của baggage.
- Viết manual spans cho logic nghiệp vụ và xử lý exception/context lifecycle đúng.
- Biết các bẫy khi dùng Executor, CompletableFuture, Servlet async, WebSocket và queue.
- Phân biệt span duration với queue wait, DB connection acquisition, DB server processing và HTTP wire latency.
- Kiểm soát sampling, high-cardinality attributes, data privacy, exporter failure và overhead.
- Xây dashboard/triage phối hợp traces, logs, metrics, JMX và access logs.
- Thiết kế kiểm thử trace end-to-end và troubleshooting khi span bị thiếu hoặc phân mảnh.

Ví dụ dùng **Apache Tomcat 10.1, Java 17/21, Jakarta Servlet 6.0** và OpenTelemetry (OTel). Tên service orders-service, pricing-service, database và collector chỉ là giả định. Mã instrumentation dùng package io.opentelemetry.*, không phải API có sẵn của Servlet; cần dependency OTel API hoặc Java agent và runtime đã được cấu hình đúng.

## 2. Vì sao metric hoặc access log chưa đủ?

Giả sử một request tới /orders/42 mất 1.850 ms:

~~~text
Tomcat access log:
  GET /orders/42 -> 200; duration=1850 ms

Metrics:
  http.server.request.duration: p95 tăng
  Catalina currentThreadsBusy: tăng
  JDBC pool active connections: tăng
~~~

Các tín hiệu cho biết một số hiện tượng cùng xuất hiện, nhưng chưa chứng minh request nào đã chờ ở bước nào. Một distributed trace có thể hiển thị:

~~~text
orders-service  SERVER  GET /orders/{orderId}       1850 ms
  order-service INTERNAL loadOrder                  1750 ms
    jdbc         CLIENT   acquire connection        510 ms
    postgres     CLIENT   SELECT orders ...          75 ms
    pricing      CLIENT   GET /pricing/{sku}        1020 ms
      pricing    SERVER   GET /pricing/{sku}         990 ms
        cache    CLIENT   GET product:...            22 ms
~~~

Trong ví dụ, thời gian lớn nhất nằm ở lời gọi pricing và đợi JDBC connection. Đây là dữ liệu **giả lập để minh họa**, không phải kết quả đo của một Tomcat thật. Thời gian các span con có thể chồng lấp nên **không cộng cơ học durations của mọi span** để ra thời gian tổng.

### 2.1. Ba loại tín hiệu quan sát

| Tín hiệu | Giải đáp tốt nhất | Ví dụ trong Tomcat |
|---|---|---|
| Metrics | Mức độ, tốc độ, phân bố theo thời gian | Request rate, p95, error ratio, busy threads, heap |
| Logs | Sự kiện chi tiết, lỗi cụ thể và ngữ cảnh | SQLException, deploy event, lỗi classloader |
| Traces | Chuỗi thao tác và tương quan độ trễ của một giao dịch | Servlet → service → JDBC → HTTP client |

Không nên coi tracing là bản thay thế cho mọi logs hoặc Prometheus metrics. Tracing thường được lấy mẫu, trong khi metrics có thể tổng hợp toàn bộ requests; logs cung cấp nội dung sự kiện mà span attributes không nên chứa.

### 2.2. Tracing không phải network packet tracing

Distributed tracing tạo các logical spans quanh những operation có ý nghĩa. Nó không tự thu toàn bộ TCP frames, TLS handshake messages, SQL server query plan hay thread stack ở mỗi thời điểm. Để điều tra lỗi trước HTTP Upgrade/Servlet, ví dụ TCP connect hoặc TLS handshake fail trong Connector, có thể cần access/error logs, packet capture có kiểm soát hoặc native JVM/Connector diagnostics.

## 3. Các thành phần cơ bản của một trace

Một **trace** gồm các span liên quan bằng trace ID và quan hệ parent/child hoặc link. Một **span** biểu diễn khoảng thực hiện của một operation; thường có tên, start/end timestamp, span kind, attributes, events, status và SpanContext.

~~~mermaid
flowchart TB
    B["Browser / ingress"]
    S["orders-service: SERVER span"]
    O["OrderService.loadOrder: INTERNAL"]
    J["DB query: CLIENT"]
    H["HTTP GET pricing: CLIENT"]
    P["pricing-service: SERVER"]
    B --> S
    S --> O
    O --> J
    O --> H
    H -->|"propagate traceparent"| P
~~~

### 3.1. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Trace ID | Định danh 128 bit cho một trace, thường được biểu diễn bằng 32 ký tự hex |
| Span ID | Định danh 64 bit của một span, thường có 16 ký tự hex |
| Parent span | Span upstream có quan hệ nhân quả trực tiếp với span hiện tại |
| Span link | Liên hệ đến SpanContext khác không nhất thiết là parent, phù hợp batch/fan-in/async |
| SpanKind.SERVER | Điểm nhận request, ví dụ HTTP server ở Tomcat |
| SpanKind.CLIENT | Lời gọi outbound, ví dụ HTTP client hoặc database client |
| SpanKind.INTERNAL | Operation nội bộ, ví dụ business method |
| SpanKind.PRODUCER/CONSUMER | Publish/consume messages hoặc xử lý message queue |
| Resource | Metadata mô tả entity tạo telemetry: service.name, deployment.environment.name ... |
| Instrumentation scope | Tên/version của thư viện hoặc component tạo spans |
| Attribute | Metadata dạng key/value; nên ít nhãn biến động và không chứa secret |
| Event | Một sự kiện tại một thời điểm thuộc span, ví dụ retry hoặc exception |
| Status | Trạng thái của span, phân biệt unset/OK/ERROR theo API và conventions |

Không nhầm span ID với Tomcat session ID/JSESSIONID hoặc request correlation ID. Chúng có vòng đời và ý nghĩa khác nhau.

### 3.2. Span duration không phản ánh mọi thời gian

Một CLIENT span HTTP có thể bao gồm DNS, connect, TLS, request write, server wait và response read tùy thư viện instrumentation. Một database CLIENT span có thể bắt đầu sau khi pool đã cấp Connection; khi đó nó **không bao gồm** thời gian đợi pool. Nếu cần điều tra pool exhaustion, phải instrument khoảng chờ getConnection riêng hoặc thu metrics của pool.

Không tự gán một span là “DB processing time” nếu nó đo end-to-end JDBC call. Span chỉ đo **thời gian giữa start và end của điểm đặt instrumentation**, bao gồm overhead và waiting có trong đoạn đó.

### 3.3. Span events và exceptions

Một span có thể có event:

~~~text
Span: OrderService.confirm
Attributes:
  order.operation = confirm
  order.state = pending
Events:
  pricing.retry (attempt=1)
  exception (type=TimeoutException)
Status: ERROR
~~~

Chỉ ghi thuộc tính nghiệp vụ đã được kiểm duyệt. Không đưa nguyên order ID, email, payload thẻ thanh toán hoặc access token vào span attributes để tìm kiếm thuận tiện. Có thể dùng nhóm giá trị thấp-cardinality như trạng thái/kênh xử lý.

## 4. W3C Trace Context: nối trace xuyên HTTP

Một request HTTP có thể mang các header chuẩn:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorname=opaque-value
~~~

Cấu trúc traceparent:

~~~text
version - trace-id (32 hex) - parent-id (16 hex) - trace-flags (2 hex)
   00  - 4bf92f3577b34da6a3ce929d0e0e4736 - 00f067aa0ba902b7 - 01
~~~

- trace-id giữ nguyên khi request được nối vào cùng trace.
- parent-id biểu diễn ID của operation ở phía gửi; khi instrumentation tạo span mới, parent-id trong header outgoing thường trở thành ID của span đại diện lời gọi đó.
- trace-flags có bit sampled, nhưng **01 không bảo đảm mọi span sẽ được lưu**. SDK/collector/backend có thể quyết định lấy mẫu hoặc loại bỏ dữ liệu ở bước sau.
- tracestate là thông tin vendor-specific; nó không phải một token xác thực.

Khi incoming traceparent không hợp lệ, implementation có thể bắt đầu một trace mới theo chuẩn W3C. Nếu client không gửi header, Tomcat instrumentation tạo root/server trace theo sampling policy đang được cấu hình.

### 4.1. Truyền qua nhiều dịch vụ

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant T as Tomcat /orders
    participant P as Pricing service
    C->>T: GET /orders/42 + traceparent(trace=t1, parent=s1)
    Note over T: Extract context, tạo SERVER span s2
    T->>P: GET /pricing/sku-7 + traceparent(trace=t1, parent=s3)
    Note over P: Extract context, tạo SERVER span s4
    P-->>T: 200
    T-->>C: 200
~~~

Nếu pricing service nhận đúng context, trace viewer có thể nối spans của cả orders-service và pricing-service thành cùng một trace. Nếu outbound HTTP client không inject context, pricing-service có thể tạo trace mới dù request và response đều thành công.

### 4.2. Baggage không phải traceparent

OpenTelemetry Baggage là mechanism truyền key/value qua process boundary để dùng trong instrumentation hoặc ngữ cảnh ứng dụng. Vì được propagate xuyên mạng, **không lưu password, token, email, số điện thoại, tenant secret hoặc dữ liệu cá nhân** trong baggage.

Baggage khác span attributes: thêm attribute vào một span không tự làm attribute đó được gửi tới service tiếp theo. Baggage có thể trở thành header được chuyển đi; cần allowlist, giới hạn kích thước, kiểm soát destination và ranh giới tin cậy.

### 4.3. Trace headers không chứng minh danh tính

Client bên ngoài có thể tự đặt traceparent/tracestate. Trace ID, sampled flag và baggage không phải signature, không chứng minh request được cấp quyền, và có thể bị kẻ tấn công cố ý chọn để gây nhiễu log hoặc tăng sampling overhead.

Tại ingress/edge, xác định chính sách accept, sanitize hoặc restart trace context cho nguồn không tin cậy; không sử dụng giá trị traceparent trong authentication, role decisions hoặc authorization. Kiểm soát forwarded headers từ proxy theo cùng nguyên tắc trust boundary.

## 5. Bản đồ vị trí instrumentation trong Tomcat

Một request đến Tomcat trải qua nhiều thành phần có thể quan sát:

~~~mermaid
flowchart TB
    U["Client / LB / ingress"]
    C["Tomcat Connector (NIO, HTTPS, HTTP/2)"]
    V["Catalina Pipeline / Valve"]
    F["Servlet Filter chain"]
    S["Servlet / framework controller"]
    B["Business service"]
    J["JDBC DataSource / pool"]
    D["Database"]
    O["Outbound HTTP client"]
    R["Remote service"]
    U --> C --> V --> F --> S --> B
    B --> J --> D
    B --> O --> R
~~~

| Vị trí | Có thể đo gì? | Instrumentation nên đặt đâu? | Bẫy thường gặp |
|---|---|---|---|
| Reverse proxy/ingress | Từ client tới upstream, upstream time, retry | Proxy instrumentation/logs | Không có span ở proxy nếu proxy chưa bật tracing |
| Tomcat Connector | Socket, HTTP decoding, TLS/HTTP upgrade | Container/JVM metrics, Connector logs; server span thường ở HTTP/Servlet instrumentation | Java agent Servlet không nhất thiết đo thời gian **trước** khi dispatch |
| Catalina Valve | Container request pipeline, routing/rewrite | Custom Valve nếu thật sự cần phạm vi container | Dễ tạo duplicate SERVER spans; có quyền can thiệp request mạnh |
| Servlet Filter | Request entry, authentication, pre/post processing | OTel Servlet auto instrumentation hoặc custom Filter | Async dispatch, re-entry, double span, Scope leaks |
| Servlet/framework controller | Route template, status, request handler | Framework/Servlet instrumentation | Dùng raw URI gây high cardinality |
| Service method | Business operation đặc thù | Manual INTERNAL span | Span quá chi tiết, tên chứa user/order IDs |
| DataSource.getConnection | Queue wait, connection acquisition | Pool metrics + instrumentation riêng nếu agent thiếu | Nhầm pool wait với SQL execution |
| JDBC statement | DB query operation | JDBC auto instrumentation | SQL statement có thể chứa literal/PII; không log bind parameters |
| Outbound HTTP client | DNS/connect/request/response/error | HTTP client instrumentation | Thiếu inject làm trace đứt ở service kế |
| Messaging producer/consumer | Publish, queue, processing | Library instrumentation + propagation | Async không phải luôn quan hệ parent trực tiếp |
| Executor/CompletableFuture | Task scheduling, execution | Context wrapping/manual scope | ThreadLocal không tự qua mọi thread |
| WebSocket | Upgrade và các message sau đó | Handshake HTTP + message-level spans phù hợp | Một span kéo dài suốt socket sẽ gây overhead |

**Không instrument tất cả lớp chỉ vì chúng xuất hiện trong sơ đồ.** Phải phân loại nhu cầu quan sát, xem auto instrumentation đã tạo gì và thêm manual spans ở những ranh giới có thông tin nghiệp vụ chưa thấy được.

### 5.1. Vị trí tạo HTTP SERVER span

Với Java agent có hỗ trợ Tomcat/Jakarta Servlet tương ứng, instrumentation nhận request thường tạo hoặc duy trì một SERVER span cho inbound HTTP. Trong một số stack có framework instrumentation bổ sung, agent còn tạo INTERNAL spans theo controller/handler.

Chỉ cần một SERVER span mang ý nghĩa request ở service; một Filter tùy chỉnh không nên tạo thêm SERVER span cạnh tranh chỉ để tính thời gian. Hãy kiểm tra trace viewer và tài liệu agent đúng phiên bản thay vì giả định mọi library tự động instrument được mọi framework.

### 5.2. Connector không chỉ là Servlet

NIO acceptor/poller, TLS handshake, request parsing, connection backlog và HTTP/2 stream handling có thể đóng góp thời gian trước khi Filter chạy. Các bước này không nhất thiết nằm trọn trong một Servlet SERVER span.

Để chẩn đoán thời gian ở trước Servlet, kết hợp access log duration, proxy upstream timings, thread pool/request processor JMX, Connector logs, JVM/JFR/CPU profiling và traces. Không suy ra “Tomcat Connector nhanh” chỉ vì Controller span ngắn.

## 6. Instrumentation tự động và thủ công

| Lựa chọn | Cách hoạt động | Phù hợp |
|---|---|---|
| OpenTelemetry Java agent | Java instrumentation agent được JVM nạp qua -javaagent, hook vào thư viện/framework được hỗ trợ | Bắt đầu nhanh với WAR trên Tomcat, hạn chế sửa mã |
| Library/framework instrumentation | Thêm module OTel/Spring/framework cụ thể vào ứng dụng | Khi stack có integration rõ ràng hoặc không dùng agent |
| Manual OTel API | Developer tạo span, attributes, events và context | Business operations, custom async/queue/client riêng |
| Collector/agent hạ tầng | Nhận OTLP, xử lý/định tuyến telemetry | Không tự tạo application spans thay cho instrumentation |

Với WAR cũ hoặc nhiều ứng dụng chạy cùng một instance Tomcat, Java agent có thể là điểm khởi đầu hiệu quả; nhưng nó hoạt động ở **cấp JVM**, nên ảnh hưởng tới nhiều Context trong cùng process. Khi cần chọn một WAR khác chính sách sampling hoặc privacy, phải đánh giá việc tách tiến trình hoặc cấu hình instrumentation phù hợp.

### 6.1. Không tạo SDK trùng nhau

Nếu đã dùng Java agent cung cấp SDK/auto instrumentation, mã ứng dụng chỉ cần dùng OTel API để tạo manual spans và để agent cấu hình phần SDK/exporter, trừ khi có yêu cầu đặc biệt. Không tự khởi tạo thêm một global OpenTelemetrySdk trong từng WAR một cách vô thức: có thể làm spans phân mảnh, exporter trùng hoặc provider conflict.

### 6.2. Một operation nên có tên span ổn định

Ví dụ:

~~~text
Tốt:  GET /orders/{id}
Tốt:  OrderService.calculateTotal
Tốt:  inventory.reserve

Kém:  GET /orders/182736
Kém:  OrderService.calculateTotal:user-alice
Kém:  SELECT * FROM orders WHERE customer_email='...'
~~~

Tên span chứa ID cụ thể và SQL có literal gây high-cardinality, làm tìm kiếm và metrics derived-from-traces tốn kém, đồng thời dễ lộ thông tin. Với HTTP, ưu tiên route template như http.route khi framework biết route; **không tự thay bằng raw url.path rồi coi là low-cardinality**.

## 7. Triển khai OpenTelemetry Java agent cho Tomcat standalone

OpenTelemetry Java agent được nạp khi JVM khởi động. Nó có thể tự instrument các điểm được hỗ trợ trong Servlet/HTTP client/JDBC/framework mà không yêu cầu chỉnh source của mỗi WAR. Phạm vi cụ thể phải kiểm tra theo phiên bản Java agent, Tomcat, Java runtime và thư viện mà ứng dụng sử dụng; không khẳng định mọi connector/framework đều được hỗ trợ như nhau.

### 7.1. Sơ đồ thu thập

~~~mermaid
flowchart LR
    A["Client"]
    I["Ingress / reverse proxy"]
    T["Tomcat JVM + OpenTelemetry Java agent"]
    D["Downstream API / DB"]
    C["OpenTelemetry Collector"]
    B["Trace backend / UI"]
    A --> I --> T --> D
    T -->|"OTLP over HTTP hoặc gRPC"| C
    C --> B
~~~

Agent chạy trong tiến trình Tomcat và xuất telemetry ra Collector. **Collector không cần đọc toàn bộ request payload hoặc trở thành reverse proxy HTTP** để nhận traces; nó tiếp nhận dữ liệu telemetry từ process đã instrument. Trace backend (ví dụ hệ thống lưu/tra cứu traces của tổ chức) tiếp nhận dữ liệu sau khi Collector xử lý.

### 7.2. Các điều kiện chuẩn bị

1. Lấy OpenTelemetry Java agent JAR từ nguồn phát hành chính thức, kiểm tra checksum/signature theo quy trình tổ chức.
2. Đặt agent JAR bên ngoài WAR tại đường dẫn mà tài khoản chạy Tomcat có quyền đọc.
3. Kiểm tra JDK và Java agent version tương thích với Tomcat 10.1/Jakarta Servlet 6.0 và các library đang dùng.
4. Cấu hình service.name và environment rõ ràng, không dùng các tên mặc định như unknown_service.
5. Có một OTLP Collector hoặc endpoint collector nội bộ hoạt động, định tuyến tới trace backend.
6. Quyết định chính sách data privacy và sampling trước khi đưa lên production.

### 7.3. Ví dụ setenv.sh cho Tomcat dùng script

~~~sh
#!/bin/sh
# File minh họa: $CATALINA_BASE/bin/setenv.sh

CATALINA_OPTS="$CATALINA_OPTS -javaagent:/opt/otel/opentelemetry-javaagent.jar"

export OTEL_SERVICE_NAME="orders-service"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,deployment.environment.name=staging"
export OTEL_TRACES_EXPORTER="otlp"
export OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://127.0.0.1:4318"

# Bài học chỉ kiểm thử traces, chưa bật exporter metrics/logs.
export OTEL_METRICS_EXPORTER="none"
export OTEL_LOGS_EXPORTER="none"

# Lấy mẫu 100% trong staging ít traffic để thấy đủ chuỗi thao tác.
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="1.0"
~~~

Chú ý:

- Đây là **cấu hình staging trên cùng host với OTLP receiver** ở 127.0.0.1:4318. Nếu Collector nằm trên host/container khác, phải dùng endpoint nội bộ có route và xác thực/TLS phù hợp.
- http/protobuf qua OTLP dùng cổng 4318 theo quy ước phổ biến; OTLP gRPC thường dùng 4317. **Không** cấu hình protocol gRPC nhưng gửi tới HTTP receiver 4318.
- Với OTEL_EXPORTER_OTLP_ENDPOINT là base URL HTTP/protobuf, exporter tạo đường dẫn /v1/traces khi gửi trace signal. Nếu dùng OTEL_EXPORTER_OTLP_TRACES_ENDPOINT riêng, phải chỉ rõ đường dẫn /v1/traces phù hợp.
- Thiết lập OTEL_METRICS_EXPORTER và OTEL_LOGS_EXPORTER thành none là để cô lập thử nghiệm tracing; không có nghĩa hệ thống production không cần metrics/logs.
- Sampling 100% chỉ phù hợp với staging hoặc cửa sổ đo nhỏ đã tính đến chi phí. Với production traffic lớn, phải chọn policy thấp hơn hoặc tail sampling có điều kiện.
- Nếu Tomcat chạy dưới systemd, Windows service, Docker hoặc Kubernetes, setenv.sh có thể **không được đọc**. Phải đặt -javaagent/JVM options và environment variables ở đúng service manager đang khởi chạy JVM.

Không đặt OTLP API key thật trong ví dụ, command line hay biến môi trường công khai. Với kết nối Collector qua mạng, bảo vệ TLS/mTLS, credentials và ACL theo hệ thống thu thập thực.

### 7.4. Kiểm tra agent đã được nạp

Không suy từ việc có file JAR trên disk. Hãy kiểm tra:

1. JVM startup arguments của **process Tomcat thực tế** có -javaagent đúng path.
2. Startup log của OTel agent có báo khởi tạo hay lỗi instrumentation không.
3. Request vào /orders có sinh span với service.name=orders-service không.
4. Collector có nhận trace request, pipeline và exporter có lỗi không.
5. Trace backend có hiển thị trace và span theo đúng environment/node không.

Nếu một instance phục vụ nhiều WAR, tất cả có thể cùng được gắn service.name của JVM. Để phân biệt các WAR, có thể dùng resource metadata riêng hoặc tách JVM/Collector routing theo thiết kế; không tùy ý gán service.name theo request một cách làm tăng số service giả hoặc phá tương quan telemetry.

### 7.5. Tránh nhiều agents instrument cùng một thư viện

Khi có OTel Java agent và một commercial APM agent hoặc framework tracing integration khác, có thể xuất hiện duplicate spans hoặc instrumentation conflicts. Kiểm tra các agent đang được nạp, khả năng tương thích và cơ chế disable instrumentation cụ thể.

Không kết luận rằng có hai SERVER spans là độ trễ thực gấp đôi; đó có thể là hai spans lồng nhau/bao trùm cùng request. Cần chỉnh nguồn instrumentation trước khi xây dashboard.

## 8. OTLP Collector và đường đi dữ liệu telemetry

Collector nhận dữ liệu qua receivers, xử lý qua processors và chuyển tiếp qua exporters. Nó có thể thực hiện batch, memory limiting, filtering, sampling và routing; nhưng không thay thế việc đặt đúng spans ở ứng dụng.

### 8.1. Cấu hình tối thiểu để thử trên staging cùng host

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Đây là minh họa cấu trúc Collector phổ biến: OTLP HTTP receiver nhận dữ liệu trên localhost và exporter debug hiển thị thông tin qua log của Collector. Nó **không phải cấu hình production**: chưa có TLS/auth, backend lưu trữ, retention, giới hạn bộ nhớ, đường truyền an toàn hay data sanitization. Debug exporter có thể làm lộ dữ liệu spans vào log, nên chỉ dùng với traffic test không chứa thông tin nhạy cảm và hủy/tắt sau thử nghiệm.

Production thường dùng OTLP gRPC/HTTP qua TLS/mTLS từ app tới Collector, Collector giới hạn nguồn, xử lý batch/memory và chuyển sang backend qua kênh bảo vệ. Khi scale nhiều Collectors, phải tính trace-aware routing cho tail sampling và chi phí lưu trữ.

### 8.2. Nhìn đường lỗi theo chặng

~~~text
Tomcat Java agent
  -> OTLP exporter config
  -> DNS / TCP / TLS
  -> Collector receiver 4318 hoặc 4317
  -> Collector processors
  -> Collector exporter
  -> Trace backend ingestion
  -> Trace UI search
~~~

Nếu trace không xuất hiện trong UI, không mặc định Tomcat agent đã hỏng. Nó có thể bị drop ở sampling, Collector, exporter, backend retention hoặc do bạn tìm nhầm service.name/environment/time window.

### 8.3. Trace storage và thời gian

Các spans có start/end timestamp từ nơi instrument. Khi đồng hồ giữa nodes sai lệch đáng kể, trace viewer có thể vẽ quan hệ thời gian khó hiểu hoặc thời gian child “nằm ngoài” parent. Đồng bộ NTP/clock giữa Tomcat, proxy, các services và backend; phân biệt clock skew với async spans có quan hệ link thay vì parent.

Không dùng trace ID để thay thế timestamp chính xác hoặc sequence nghiệp vụ.

## 9. Thêm manual span cho business logic

Auto instrumentation thường không hiểu tên operation nghiệp vụ như reserveInventory, validatePaymentPolicy hoặc calculateDiscount. Đây là các vị trí phù hợp cho SpanKind.INTERNAL.

### 9.1. Ví dụ Java OTel API

~~~java
package com.example.orders;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderCalculator {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("com.example.orders");

    public long subtotalInCents(long unitPrice, int quantity) {
        Span span = TRACER.spanBuilder("OrderCalculator.subtotal")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope ignored = span.makeCurrent()) {
            span.setAttribute("order.operation", "subtotal");
            span.setAttribute("order.quantity_band",
                    quantity <= 10 ? "small" : "large");

            return Math.multiplyExact(unitPrice, quantity);
        } catch (RuntimeException e) {
            span.recordException(e);
            span.setStatus(StatusCode.ERROR);
            throw e;
        } finally {
            span.end();
        }
    }
}
~~~

Lưu ý:

- getTracer lấy instrumentation scope name, không phải service.name. Service.name thuộc resource configuration.
- Span mặc định lấy Context.current() làm parent. Khi gọi từ một Servlet request đã instrument, span INTERNAL sẽ là child của span hiện tại nếu context propagation đúng.
- makeCurrent() đưa span vào current context của thread trong scope; Scope.close() phục hồi context trước đó. Luôn đóng Scope bằng try-with-resources.
- span.end() phải được gọi dù phương thức thành công hay ném exception. Không end sớm trước khi operation thật kết thúc.
- Các thuộc tính minh họa tránh đưa quantity hoặc order ID chi tiết vào label/metrics derived-from-traces. Nếu ghi một giá trị số cần thiết thì cân nhắc privacy, cardinality và use case.
- Math.multiplyExact có thể ném ArithmeticException; ví dụ bắt RuntimeException để cho thấy recordException và rethrow đúng, không nuốt lỗi.

Mã này yêu cầu dependency OpenTelemetry API phù hợp với runtime, còn SDK và exporter được cấu hình bởi Java agent hoặc phương án cài đặt được lựa chọn. Khi không có SDK/agent, OpenTelemetry API có thể hoạt động ở chế độ no-op và không phát span.

### 9.2. Khi nào nên tạo span và khi nào chỉ thêm event?

| Tình huống | Cách làm hợp lý |
|---|---|
| Business method chạy đáng kể và cần đo duration | Span INTERNAL |
| Chuyển trạng thái nhỏ trong operation đang có span | Span event |
| Một giá trị categorical giải thích hành vi | Span attribute low-cardinality |
| Lỗi xảy ra trong operation | recordException và status theo logic |
| Log kỹ thuật chi tiết | Log với trace/span IDs correlation |
| Đồng hồ / request count / pool occupancy | Metrics thay vì một span cho mỗi lần đọc |

Không tạo 1.000 spans cho từng vòng lặp nhỏ nếu ứng dụng xử lý một batch 1.000 items; overhead và trace size có thể lớn hơn giá trị điều tra.

### 9.3. Trạng thái span và HTTP status không hoàn toàn đồng nhất

OpenTelemetry HTTP semantic conventions phân biệt SERVER và CLIENT spans: một HTTP 404 thường không tự động là ERROR đối với SERVER span; đối với CLIENT span có thể được xem là lỗi theo ngữ cảnh. HTTP 5xx thường là lỗi, nhưng phải xét trường hợp connection failed hoặc cancellation.

Không gán ERROR cho mọi span chỉ vì status code 4xx; ví dụ 404 từ một endpoint kiểm tra tài nguyên không tồn tại có thể là kết quả nghiệp vụ bình thường.

## 10. Servlet Filter instrumentation: điểm hữu ích nhưng dễ sai

Servlet Filter nằm ở đường request trước Servlet/controller, thường thuận tiện để quan sát authentication, request validation, routing hoặc logic dùng chung. Tuy nhiên Filter có nhiều dispatch types (REQUEST, FORWARD, INCLUDE, ASYNC, ERROR) và có thể chạy lại trong một request.

### 10.1. Nếu đã có Java agent, ưu tiên span có sẵn

Đối với request đã có SERVER span, một Filter có thể thêm event/attribute vào current span:

~~~java
import io.opentelemetry.api.trace.Span;

// Bên trong một Filter do Tomcat thực thi, sau khi validation kết thúc.
Span.current().addEvent("security.request.validation.completed");
Span.current().setAttribute("security.validation.result", "accepted");
~~~

Giải pháp này không tạo thêm một server span. Tuy nhiên, nếu không có span được recording hoặc Filter chạy trước nơi agent thiết lập current context, event có thể là no-op. Kiểm thử vị trí tương đối của Filter và auto instrumentation trên đúng runtime.

### 10.2. Filter chỉ dành cho synchronous request (ví dụ học tập)

~~~java
package com.example.orders.web;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import java.io.IOException;

@WebFilter(urlPatterns = "/sync/*")
public final class SynchronousValidationFilter implements Filter {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("com.example.orders.web");

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        Span span = TRACER.spanBuilder("request.validation")
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            chain.doFilter(request, response);
        } catch (IOException | ServletException | RuntimeException e) {
            span.recordException(e);
            span.setStatus(StatusCode.ERROR);
            throw e;
        } finally {
            span.end();
        }
    }
}
~~~

Ví dụ được giới hạn ở các servlet synchronous dưới /sync/* để minh họa lifecycle. Nếu downstream gọi AsyncContext.startAsync() hoặc thực hiện async dispatch, Filter có thể return **trước** khi response thật sự hoàn tất. Khi đó span.end() ở finally trên sẽ đo thời gian synchronous dispatch, không phải toàn bộ request.

Không sao chép Filter trên thành bộ đo HTTP SERVER end-to-end ở môi trường có async request. Với async, phải thiết kế AsyncListener và bảo đảm span end đúng một lần ở onComplete/onTimeout/onError, tính đến onStartAsync re-register, hoặc dùng instrumentation đã hỗ trợ Servlet async. Khi chưa cần manual instrumentation, ưu tiên auto instrumentation để tránh lifecycle bugs.

### 10.3. Các bẫy khi Filter được gọi nhiều lần

- Một forward tới JSP có thể đi qua nhiều Filter mappings.
- ERROR dispatch sau exception có thể tạo thêm nhánh xử lý.
- Async dispatch có thể gọi lại chain và tạo span trùng nếu không kiểm tra dispatch type.
- Filter ordering ảnh hưởng việc nó nhìn thấy một current span.
- Handler có thể ghi response trực tiếp, nên status/headers có thể chỉ rõ sau khi chain return.

Phân biệt việc Filter đo một đoạn processing với server span bao trùm request. Sử dụng test có forward, async, ERROR dispatch và thử nghiệm framework filter chain thực tế trước khi dùng kết quả làm latency SLO.

## 11. HTTP client outbound: nơi cần truyền trace context

Giả sử OrderService gọi pricing-service bằng Java HttpClient, OkHttp, Apache HttpClient hoặc một HTTP framework. Nếu agent/library hỗ trợ HTTP client đó, nó có thể tự tạo CLIENT span và inject traceparent/tracestate.

### 11.1. Luồng span chuẩn

~~~text
orders-service: SERVER  GET /orders/{id}
  orders-service: INTERNAL OrderService.load
    orders-service: CLIENT GET /pricing/{sku}
      pricing-service: SERVER GET /pricing/{sku}
~~~

CLIENT span của orders và SERVER span của pricing là hai spans riêng: một đo lời gọi từ phía client, một đo xử lý nhận ở phía server. Do networking/serialization/scheduling, durations không nhất thiết trùng nhau.

### 11.2. Đừng tự inject header nếu agent đã làm đúng

Nếu HTTP client đã auto-instrument, tự thêm một CLIENT span và inject traceparent có thể tạo hai spans hoặc làm parent chain bất thường. Trước tiên gửi một request test và kiểm tra trace viewer có:

1. Một inbound SERVER span ở orders-service.
2. Một outbound CLIENT span được đặt đúng parent.
3. Một inbound SERVER span tương ứng ở pricing-service với cùng trace ID.

Chỉ thêm manual propagation cho thư viện/protocol chưa được hỗ trợ. Khi gọi tới hệ thống bên ngoài trust boundary, cần xét chính sách trace headers có được gửi hay phải reset/loại bỏ theo bảo mật.

### 11.3. Những thời gian HTTP client không thể kết luận chỉ từ một span

CLIENT span có thể dài vì:

- Đợi trong connection pool của HTTP client.
- DNS resolution hoặc TCP connect.
- TLS handshake/hostname verification.
- Network latency.
- Proxy retransmission/retry.
- Server processing chậm.
- Đọc body lớn hoặc stream bị chặn.

Muốn quy đúng nguyên nhân, cần phân tích CLIENT span, SERVER span downstream, HTTP client metrics, proxy timing và logs. Đừng gán tất cả khoảng chênh CLIENT–SERVER là “độ trễ mạng”.

## 12. JDBC, JNDI DataSource và ranh giới database

Trong Tomcat, một DataSource thường được khai báo qua Context Resource và truy cập bằng JNDI, ví dụ java:comp/env/jdbc/OrdersDB. Đây là **naming/pooling infrastructure**; việc tra cứu thành công không đồng nghĩa câu SQL đã chạy.

~~~mermaid
flowchart TD
    A["Servlet / Service"]
    B["JNDI lookup DataSource"]
    C["DataSource.getConnection"]
    P["JDBC pool acquisition/wait"]
    Q["PreparedStatement.execute"]
    D["Database network/server"]
    A --> B --> C --> P --> Q --> D
~~~

### 12.1. Instrument ở những điểm nào?

| Điểm | Nên thu gì? | Đặc tính |
|---|---|---|
| JNDI lookup | Lỗi naming, factory, wrong resource binding | Thường không cần span trên mỗi request nếu lookup một lần khi init |
| getConnection() | Borrow wait duration, timeout, active/idle/waiters | Rất hữu ích khi connection pool bão hòa |
| SQL execution | DB operation, target, latency, exception | Có thể được JDBC agent tự instrument |
| Commit/rollback | Transaction duration và error khi cần | Tránh spam quá nhiều spans |
| DB server | Query execution, locks, CPU, slow query | Thu qua DB telemetry, không tự có từ JDBC span |

Không đồng nhất thời gian chờ Connection với SQL processing. Một SQL CLIENT span 15 ms có thể cùng request với một pool wait 800 ms.

### 12.2. Dùng JMX/metrics để bổ trợ trace

Tomcat DBCP 2, Tomcat JDBC Pool và các pool của framework có ObjectNames/metrics khác nhau. Cần phát hiện đúng implementation trước khi thu active, idle, waiters, maxTotal, wait time.

Khi traces cho thấy DB CLIENT span nhanh nhưng end-to-end request chậm, hãy xem pool wait, Servlet thread busy, GC và HTTP client calls.

### 12.3. Bảo mật câu SQL

Không thu nguyên statement có literal dữ liệu cá nhân, prepared statement bind values, connection string chứa password hoặc raw database error làm span attribute công khai. OTel database semantic conventions có thể thay đổi giữa phiên bản; chọn các field ổn định/đã kiểm tra trong instrumentation version và áp dụng SQL statement sanitization.

Nhiều hệ thống không cần một span cho mỗi lookup của DataSource hoặc từng ResultSet.next. Bắt đầu từ ranh giới SQL execution và pool acquisition quan trọng, rồi thêm chi tiết khi có bằng chứng cần thiết.

## 13. Executor, CompletableFuture và thread context

OpenTelemetry Context lưu span hiện tại qua cơ chế context thường gắn với thread đang chạy. Khi code chuyển tác vụ sang thread khác, **context không được bảo đảm tự truyền** nếu thư viện/executor không có instrumentation hoặc wrapper tương ứng.

~~~mermaid
flowchart TB
    S["Tomcat request thread: SERVER span"]
    Q["Submit async task vào Executor"]
    T["Worker thread xử lý task"]
    H["Outbound HTTP client"]
    S --> Q --> T --> H
    S -.->|"Phải capture/restore context"| T
~~~

Nếu không truyền context:

~~~text
Trace A: GET /orders/{id}         (Tomcat)
Trace B: HTTP GET pricing        (worker thread)
~~~

Đây là hai trace bị tách dù nghiệp vụ thuộc cùng request. Nguyên nhân có thể là context bị mất khi task được gửi vào queue của Executor.

### 13.1. Dùng Context.taskWrapping

OpenTelemetry Java Context API có wrapper hỗ trợ truyền current context theo thời điểm task được submit:

~~~java
import io.opentelemetry.context.Context;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;

public final class AsyncPriceLookup {
    private final Executor wrappedExecutor;

    public AsyncPriceLookup(ExecutorService sharedExecutor) {
        this.wrappedExecutor = Context.taskWrapping(sharedExecutor);
    }

    public CompletableFuture<String> loadPriceAsync(String sku) {
        // Captures current context at task submission.
        return CompletableFuture.supplyAsync(() -> {
            // HTTP/JDBC child spans here inherit intended context
            // if supported instrumentation is present.
            return "price-for-" + sku; // Placeholder only.
        }, wrappedExecutor);
    }
}
~~~

Thành phần sharedExecutor phải được ứng dụng hoặc container quản lý lifecycle. Không tạo vô hạn ExecutorService trong mỗi request; khi WAR undeploy, cần shutdown executor do ứng dụng sở hữu và tránh giữ classloader cũ.

taskWrapping bọc tasks được submit; nó không tự sửa những thư viện vốn tạo/điều phối thread theo cách riêng, không bảo đảm mọi CompletableFuture continuation ở executor khác đều duy trì context, và không tự tạo business spans. Kiểm tra đường async thực trong trace.

### 13.2. Capture context tường minh khi cần

~~~java
import io.opentelemetry.context.Context;
import java.util.concurrent.Executor;

public final class ContextTask {
    public static void submit(Executor executor, Runnable work) {
        Context captured = Context.current();
        executor.execute(captured.wrap(work));
    }
}
~~~

Context.current() cần capture **trước khi rời request thread**. captured.wrap(work) chỉ kích hoạt context trong thời gian Runnable chạy; sau đó context được phục hồi. Không giữ Scope mở qua hai threads hoặc lưu Scope static.

### 13.3. Task queue wait là thời gian riêng

Nếu request submit task rồi đợi 2 giây mới được executor chạy:

~~~text
submit at 10:00:00.000
task starts at 10:00:02.000
task runs 100 ms
~~~

Một span chỉ được tạo lúc task chạy sẽ đo 100 ms mà **không** phản ánh 2 giây queue wait. Để điều tra thread starvation, instrument queueing delay hoặc lấy metrics Executor queue depth/saturation.

Đừng kéo dài parent SERVER span vô hạn chỉ vì task chạy sau khi HTTP response đã trả. Trong fire-and-forget work, cân nhắc span mới có link tới context của request khởi tạo để thể hiện quan hệ async, không bịa duration synchronous.

## 14. Jakarta Servlet async: span end ở đâu?

Servlet 6 có AsyncContext và AsyncListener cho request xử lý bất đồng bộ. Khi Servlet gọi startAsync, request thread có thể trở về pool trong khi async operation vẫn tiếp tục.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat thread
    participant W as Async worker
    C->>T: HTTP GET /reports
    T->>T: AsyncContext.startAsync()
    T-->>T: Request thread trả về pool
    T->>W: Bắt đầu xử lý background
    W-->>T: Set response rồi complete()
    T-->>C: HTTP response
~~~

### 14.1. Không end HTTP SERVER span khi Filter trả về sớm

Một Filter đo:

~~~java
long start = System.nanoTime();
chain.doFilter(request, response);
long elapsed = System.nanoTime() - start;
~~~

Với async request, nó có thể chỉ đo đoạn synchronous dispatch, chưa bao gồm thời gian async work và response completion.

Nếu cần span bao trùm toàn bộ HTTP request, instrumentation phải tương thích AsyncContext lifecycle: completion, timeout, error và re-dispatch. OpenTelemetry Java agent Servlet instrumentation thường là lựa chọn an toàn hơn việc tự xử lý toàn bộ trạng thái này trong mỗi ứng dụng.

### 14.2. AsyncListener cần quản lý kỹ

Khi tự instrument lifecycle:

- Đăng ký AsyncListener đúng thời điểm sau startAsync.
- End span đúng **một lần** khi request kết thúc, thường theo onComplete; xử lý onTimeout/onError nhưng tránh end trùng khi onComplete cũng đến.
- Với onStartAsync, xem xét đăng ký lại listener khi request bắt đầu một async cycle mới.
- Truyền Context tới worker thread; AsyncListener chỉ cho biết lifecycle, không tự chuyển current span sang mọi thread.
- Không giữ request/response/Scope references lâu hơn vòng đời để tránh leaks.

Không copy AsyncListener sơ sài vào production khi chưa test timeout, client disconnect, async dispatch, ERROR dispatch và container shutdown. Một span “quên end” có thể nằm trong bộ nhớ hoặc không bao giờ được export.

### 14.3. HTTP timeout so với business task vẫn chạy

Khi client/proxy timeout và HTTP response kết thúc, worker background có thể tiếp tục. Trace nên biểu diễn đúng:

1. SERVER span kết thúc khi HTTP operation kết thúc theo định nghĩa instrumentation.
2. Background processing có span riêng hoặc link nếu tiếp tục sau đó.

Không ép toàn bộ background task trở thành child synchronous làm tưởng request client còn mở. Quan hệ link có thể phù hợp hơn nếu task đã tách khỏi request lifecycle.

## 15. Messaging: producer, consumer và context qua queue

Khi OrderService ghi message vào Kafka/RabbitMQ hoặc queue khác, consumer có thể chạy trên một process khác sau vài giây/phút. Không có lời gọi HTTP đồng bộ để tự mang traceparent, nên metadata propagation cần được chèn vào **message headers** hoặc một carrier tương đương.

~~~mermaid
flowchart LR
    H["HTTP request /orders"]
    P["Producer span"]
    Q["Broker / queue"]
    C["Consumer span"]
    D["Database"]
    H --> P --> Q --> C --> D
    P -.->|"Trace context trong headers"| C
~~~

### 15.1. Khi nào dùng parent và khi nào dùng link?

- Với một message trực tiếp dẫn đến một consumer operation, có thể dùng message creation/producer context làm parent cho consumer span theo semantic conventions áp dụng.
- Với batch nhiều messages, nhiều upstream causes, delayed jobs hoặc fan-in, **span links** cho phép consumer liên hệ nhiều contexts mà không giả vờ chỉ có một parent duy nhất.
- Với retry/replay, phải thể hiện attempt và original message relation rõ; không nhân bản trace ID tùy tiện làm méo cây trace.

Đừng tạo một span bao trùm toàn bộ thời gian message nằm trong queue, kéo dài từ publish đến consume qua nhiều giờ. Dùng producer/consumer/processing spans và queue latency metrics phù hợp.

### 15.2. Ví dụ inject/extract trên message headers

Đây là helper làm việc với Map header carrier, minh họa OpenTelemetry TextMapPropagator API:

~~~java
package com.example.orders.trace;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.Map;

public final class TraceHeaders {
    private TraceHeaders() { }

    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(Map<String, String> carrier) {
                    return carrier.keySet();
                }

                @Override
                public String get(Map<String, String> carrier, String key) {
                    return carrier.get(key);
                }
            };

    public static void inject(Map<String, String> headers) {
        GlobalOpenTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);
    }

    public static Context extract(Map<String, String> headers) {
        return GlobalOpenTelemetry.getPropagators()
                .getTextMapPropagator()
                .extract(Context.root(), headers, GETTER);
    }
}
~~~

Ví dụ call site của producer:

~~~java
Span producer = tracer.spanBuilder("order-event publish")
        .setSpanKind(SpanKind.PRODUCER)
        .startSpan();
try (Scope scope = producer.makeCurrent()) {
    Map<String, String> headers = new HashMap<>();
    TraceHeaders.inject(headers);
    // brokerClient.publish(payload, headers) với API thực tế.
} finally {
    producer.end();
}
~~~

Ví dụ call site của consumer:

~~~java
Context incoming = TraceHeaders.extract(headers);
Span consumer = tracer.spanBuilder("order-event process")
        .setParent(incoming)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();
try (Scope scope = consumer.makeCurrent()) {
    // Xử lý message nghiệp vụ, idempotency và database.
} catch (RuntimeException e) {
    consumer.recordException(e);
    consumer.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    consumer.end();
}
~~~

Hai đoạn producer/consumer minh họa các statement tại call site và giả định imports OTel API, Map, HashMap, Tracer, Span và lớp TraceHeaders đã có. Chúng không phải một ứng dụng broker client hoàn chỉnh. Khi Kafka/RabbitMQ library đã có auto instrumentation, **không tự inject/extract trùng** mà chưa kiểm tra behavior thực. Nhiều broker dùng binary headers hoặc cơ chế key khác với Map<String,String>; phải viết carrier adapter phù hợp.

### 15.3. Không gửi baggage bừa qua queue

Chỉ cần traceparent/tracestate để nối trace theo W3C; Baggage chỉ nên dùng với purpose rõ và allowlist key. Trước khi forward message ra queue do đối tác quản lý, xác định có nên gửi correlation headers nội bộ hay reset chúng tại trust boundary.

## 16. WebSocket: tracing handshake khác xử lý message

Tomcat WebSocket bắt đầu bằng HTTP Upgrade. Một HTTP SERVER span cho handshake không mô tả được mọi message gửi/nhận sau đó trong kết nối sống nhiều giờ.

### 16.1. Không giữ một span suốt tuổi kết nối

Không thiết kế một span kéo dài từ @OnOpen đến @OnClose cho hàng chục nghìn WebSocket connections chỉ vì muốn theo dõi “phiên”. Một span sống nhiều giờ tạo trạng thái lớn, chiếm memory và khó xử lý khi node bị kill hoặc không nhận Close.

Thiết kế ưu tiên:

- Span cho HTTP Upgrade khi cần.
- Metrics về WebSocket active connections, heartbeat, send queue và close codes.
- Span ngắn cho **message processing quan trọng**, theo từng operation hoặc batch.
- Context propagation riêng trong message envelope nếu cần liên kết tới request upstream.
- Nếu message được sinh từ nhiều tác nhân async, dùng links phù hợp.

### 16.2. WebSocket message không tự mang HTTP headers

Sau Upgrade, không có HTTP request headers cho mỗi message. Nếu cần trace xuyên một WebSocket message từ client đến service, protocol của ứng dụng phải mang correlation/trace context có kiểm soát trong envelope hoặc metadata mà hai đầu đã thỏa thuận.

Không coi JSESSIONID, WebSocket session ID hoặc close code là traceparent. Nếu client không tin cậy cung cấp trace context, vẫn phải áp dụng chính sách sanitization ở trust boundary như với HTTP headers.

### 16.3. Đo message processing chứ không phải độ dài socket

~~~text
WebSocket message "confirm-order" processing: 80 ms
  OrderService.validate: 12 ms
  JDBC UPDATE: 36 ms
  Kafka PRODUCER publish: 14 ms
~~~

Connection tồn tại 2 giờ nhưng mỗi message processing span chỉ kéo dài theo operation. Thời gian socket mở, heartbeat RTT, send queue depth và số reconnect nên là metrics thay vì một trace khổng lồ.

## 17. Tomcat Valve, Listener và JMX: khi nào không tạo spans?

Tomcat cung cấp Catalina Pipeline và Valves với phạm vi container, khác Servlet Filter thuộc web application. Một Valve có thể nhìn thấy request trước/ngoài một phần Filter chain và có thể ảnh hưởng nhiều Context.

### 17.1. Valves mạnh nhưng có blast radius lớn

Custom tracing Valve có thể phù hợp khi cần đo một container-specific operation chưa được agent instrument. Nhưng:

- Cần hiểu lifecycle và vị trí Valve ở Engine/Host/Context.
- Có nguy cơ tạo thêm SERVER span trên cùng HTTP request.
- Phải xử lý async/ERROR dispatch, exceptions và client disconnect.
- Valve ở Host/Engine ảnh hưởng nhiều WAR.
- Catalina internal APIs có thể thay đổi khi nâng Tomcat version.

Trước khi viết custom Valve, cân nhắc Java agent, access logs, RemoteIpValve và Servlet instrumentation hiện có.

### 17.2. ServletContextListener và Container startup

Các sự kiện deploy, reload, shutdown, JNDI initialization hoặc classloader errors chủ yếu là **lifecycle events** chứ không phải child operation của một request người dùng.

Hãy thu thành structured logs/events/metrics. Nếu một deploy pipeline phân tán qua nhiều dịch vụ, có thể xây trace riêng cho pipeline đó; không gắn mọi startup event vào HTTP request gần nhất.

### 17.3. JMX metrics bổ trợ tracing

Tomcat MBeans thường có:

~~~text
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Manager,*
java.lang:type=Memory
java.lang:type=GarbageCollector,*
~~~

Chúng giúp quan sát busy threads, request counters, session count, heap và GC; **MBeans không tự biểu diễn quan hệ parent/child của từng request**. Khi trace chỉ ra endpoint chậm, dùng JMX kiểm chứng bão hòa thread/pool, xem access log/proxy để bao quát cả request không được sample.

### 17.4. AccessLogValve và trace/log correlation

Tomcat AccessLogValve có thể ghi HTTP headers hoặc request attributes qua pattern, nhưng không nên ghi toàn bộ tracestate/baggage hay headers nhạy cảm. Nếu muốn search theo trace ID trong access log, thiết kế cách lấy ID an toàn từ tracing context được xác minh và giới hạn độ dài/format.

Không lấy trực tiếp traceparent do Internet client tự gửi rồi gắn vào log với quyền tin cậy cao; trace ID là correlation marker, không chứng minh nguồn gốc.

## 18. Semantic conventions và data model thống nhất

OpenTelemetry công bố semantic conventions cho HTTP, RPC, database, messaging, exceptions, resources. Instrumentation version cũ và mới có thể dùng **tên thuộc tính khác nhau**; cần đọc dữ liệu thật và tài liệu phiên bản trước khi xây dashboard.

### 18.1. Những field HTTP thường gặp

| Attribute hiện đại | Ý nghĩa | Ghi chú |
|---|---|---|
| http.request.method | HTTP method | GET, POST, PATCH... |
| http.response.status_code | HTTP status code | Không đồng nghĩa mọi 4xx đều lỗi SERVER |
| http.route | Route template đã match, ví dụ /orders/{id} | Ưu tiên thấp-cardinality; chỉ đặt khi route thật có sẵn |
| url.path | Raw path của request | Có thể chứa ID nhạy cảm, cần sanitization |
| url.scheme | Scheme hiệu lực theo request/proxy được tin | HTTP/HTTPS |
| server.address / server.port | Server destination hoặc host/port | Cân nhắc proxy topology |
| network.protocol.version | Phiên bản network protocol | HTTP/1.1, HTTP/2 theo representation tương ứng |
| error.type | Loại lỗi low-cardinality | Không in exception message/secret |

Ví dụ tên span HTTP server:

~~~text
GET /orders/{id}
POST /orders
GET /health
~~~

Không nên đặt span name GET /orders/7f2a... hoặc GET /orders?token=... vì gây high-cardinality, có thể lộ PII/secret. Nếu framework không biết route template, giữ tên tổng quát như GET thay vì tự dùng raw URI path.

### 18.2. Kế hoạch migration semantic conventions

Một số deployment cũ còn phát các field http.method, http.status_code hoặc http.url; triển khai mới có thể phát http.request.method, http.response.status_code, url.full hoặc url.path. Đừng đổi dashboard mà không kiểm tra dữ liệu của tất cả nodes/agents.

Khi nâng version:

1. Inventory các exporter/agent/instrumentation versions và attributes thực.
2. Dựng dashboard/staging queries tương thích trong giai đoạn chuyển tiếp.
3. Giới hạn thay đổi một service hoặc cụm node trước.
4. So span cardinality, số spans, query hit rate và latency.
5. Loại bỏ field cũ theo lộ trình; không giữ duplicate attributes vô hạn.

### 18.3. Service identity là resource, không phải span name

~~~text
service.name = orders-service
service.namespace = commerce
deployment.environment.name = staging
service.version = 2026.11.28
~~~

Đây là metadata minh họa ở resource level. service.instance.id nên đại diện instance cụ thể theo cách nhất quán và không chứa thông tin nhạy cảm. Nhiều WAR trong cùng JVM dùng cùng Java agent có thể chia sẻ resource identity; nếu cần service separation chính xác, cân nhắc tách tiến trình hoặc instrumentation architecture tương ứng.

## 19. Sampling và chi phí quan sát

Nếu ứng dụng nhận 20.000 requests/giây, xuất toàn bộ spans của mọi request có thể tạo lưu lượng, CPU, memory và chi phí trace storage rất lớn. Sampling quyết định dữ liệu nào được giữ/ghi/export. Nó phải được thiết kế cùng với mục tiêu debugging, quyền riêng tư và SLA quan sát.

### 19.1. Head sampling

Head sampling quyết định từ đầu trace/span dựa trên thuộc tính sẵn có và trace context, ví dụ:

~~~sh
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="0.05"
~~~

Các biến này là **ví dụ** chính sách chọn một tỷ lệ nhỏ ở root mới và tuân theo quyết định parent theo sampler type; không phải công thức chắc chắn sẽ lưu đúng 5% mọi loại request. Incoming sampled flag, sampling policies ở SDK/Collector và đường đi phân tán có thể thay đổi kết quả.

Ưu điểm: giảm lượng span được record/export sớm. Nhược điểm: không biết trước request sẽ lỗi/timeout, nên một trace bất thường có thể bị drop trước khi biết kết quả.

### 19.2. Tail sampling

Tail sampling chọn trace sau khi đã nhìn thấy nhiều spans hoặc tín hiệu kết quả, ví dụ giữ traces lỗi, duration cao và một tỷ lệ traces bình thường.

Ưu điểm: giữ các trace chậm/lỗi phù hợp mục tiêu điều tra. Hạn chế:

- Collector phải giữ dữ liệu tạm đến khi có quyết định.
- Thời gian chờ và memory/capacity tăng.
- Với nhiều Collector instances, spans cùng trace cần được định tuyến nhất quán tới nơi có quyết định tail sampling, nếu không kết quả có thể thiếu.
- Tail sampler không thể khôi phục spans đã bị SDK head sampling loại bỏ trước khi gửi.

Không nên đặt head sampling rất thấp rồi nghĩ tail sampling ở Collector sẽ giữ được tất cả traces có lỗi. Phải thiết kế sampling phối hợp từ SDK đến backend.

### 19.3. Sampling không đồng nghĩa lỗi biến mất khỏi metrics

Traces thường được sample để kiểm soát dung lượng; metrics request count, request duration và error ratio có thể đo toàn bộ theo instrumentation riêng. Đừng dùng số traces lỗi đã được lưu làm tổng số HTTP 500 nếu không có kỹ thuật ước lượng và định nghĩa thống kê phù hợp.

### 19.4. Security tại sampling boundary

Các giá trị traceparent sampled flag từ bên ngoài có thể bị client đặt tùy ý. Không để kẻ tấn công buộc ghi quá nhiều spans chỉ bằng gửi hàng loạt requests có sampled=1. Có thể áp dụng rate limiting, trust boundary và sampling policy riêng cho traffic Internet/unauthenticated requests.

Không dùng việc trace được sample hay không để thay đổi authorization, transaction semantics hoặc response behavior.

## 20. Bảo mật và quyền riêng tư khi instrument

Traces có thể tập hợp nhiều dữ liệu hơn log riêng lẻ vì một trace nối các dịch vụ và có thể cho phép người quan sát suy ra topology, DB names hoặc hành vi người dùng. Phải xem tracing pipeline như một đường truyền dữ liệu nhạy cảm.

### 20.1. Dữ liệu không nên thu mặc định

- Authorization, Cookie, Set-Cookie, API key, OAuth access/refresh token, session ID hoặc password.
- Full request/response body chứa PII, nội dung thanh toán hay dữ liệu kinh doanh nhạy cảm.
- URL query string chứa secret hoặc thông tin khách hàng.
- SQL statements với literal values hoặc prepared statement bind parameters chứa dữ liệu cá nhân.
- Headers chứa thông tin nhận dạng chưa được phép sử dụng.
- Exception messages/cause text có full JDBC URL, credential hoặc file path nhạy cảm.
- Baggage chứa email, phone number, personal ID hoặc tenant secret.

### 20.2. Sanitization gần điểm thu thập

Đừng chờ đến trace backend rồi mới xóa dữ liệu nhạy cảm nếu agent đã xuất dữ liệu qua mạng. Thiết kế danh sách attribute/header được phép, giới hạn độ dài, scrub query strings, SQL statement sanitization và processor filtering như một lớp phòng vệ bổ sung.

Collector có thể lọc/drop spans hay attributes, nhưng dữ liệu đã được ghi trong Java agent debug log hoặc chạy qua mạng không mã hóa vẫn có thể rò rỉ trước khi Collector xử lý.

### 20.3. Chống high cardinality

| Dữ liệu | Không nên dùng | Nên dùng |
|---|---|---|
| URL | /orders/20261128-ALICE-458 | /orders/{id} |
| User | user.email=user@example.com | Auth tier hoặc access result đã tổng hợp |
| SQL | Full statement chứa literal | DB operation/type, normalized statement nếu an toàn |
| Queue | Message UUID làm span name | message.operation=process |
| Exception | Exception message làm metric label | error.type=TimeoutException |
| Environment | Pod hostname thay đổi làm service.name | service.name ổn định, instance metadata riêng |

High cardinality làm dashboard/grouping khó quản lý và có thể tăng chi phí backend; với PII, nguy cơ còn là quyền riêng tư, không chỉ hiệu năng.

### 20.4. TLS/mTLS và endpoint bảo vệ

Trong môi trường nhiều host/cluster, truyền OTLP bằng HTTPS hoặc gRPC TLS và xác minh certificate/truststore. Với service-to-collector authorization, chọn mTLS hoặc token theo thiết kế tổ chức hỗ trợ. Không đưa API key vào JVM command line, log debug hoặc tài liệu công khai.

Giới hạn nguồn được gửi traces, người được truy vấn backend, thời gian retention và cơ chế xóa dữ liệu theo chính sách. Collector/debug UI không mở công khai nếu có dữ liệu nội bộ.

### 20.5. Trace ID là correlation marker, không phải quyền truy cập

Trace ID có thể xuất hiện trong logs, links và support tickets. Biết trace ID không phải bằng chứng sở hữu dữ liệu. Backend trace UI vẫn phải kiểm soát RBAC, tenant separation và quyền xem spans; không coi trace ID đủ để authorize một người dùng đọc toàn bộ trace.

## 21. Logs + traces + metrics: triage cùng nhau

Ba tín hiệu nên có các liên kết có kiểm soát:

~~~mermaid
flowchart LR
    M["Metric: p95 / error rate / busy threads"]
    T["Trace: trace_id / span_id / critical path"]
    L["Log: exception + correlation"]
    M -->|"Điểm bất thường / exemplar"| T
    T -->|"trace_id / span_id"| L
    L -->|"service/time window"| M
~~~

### 21.1. Kết nối logs bằng trace ID

Với logging framework hỗ trợ OTel context injection, một log record bên trong request có thể chứa:

~~~text
2026-11-28T10:00:00Z
service=orders-service
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
level=ERROR
message="downstream request timed out"
~~~

Trace và span IDs nên được lấy từ SpanContext hiện tại qua integration hỗ trợ, **không tự tạo UUID rồi gắn nhãn trace_id**. Việc OTel agent tự thêm MDC keys hay LogRecord trace context phụ thuộc thư viện logging và instrumentation version; cần cấu hình log layout tương ứng, kiểm tra runtime thực tế.

Không nhúng raw traceparent, Baggage hoặc HTTP headers vào log chỉ để tra cứu. Trace/span ID cũng không dùng để truyền credential hoặc tenant identity.

### 21.2. Metrics không thay thế source of truth

Nếu HTTP server tracing chỉ lấy mẫu 5%, dùng số spans export để đếm tổng request sẽ thiếu rất nhiều. Dùng HTTP metrics, Catalina GlobalRequestProcessor counters, proxy access logs hoặc hệ thống metrics phù hợp cho số liệu tổng; dùng trace để khoanh vùng critical path.

### 21.3. Exemplar và nhảy từ p99 tới trace

Một số metrics pipeline hỗ trợ exemplars: một điểm đo histogram có thể mang trace/span context đại diện để người vận hành nhảy từ p99 latency bucket tới trace cụ thể. Tính năng này phụ thuộc SDK, backend, histogram/exemplar configuration và sampling. Không khẳng định dashboard nào cũng tự có exemplars.

### 21.4. Log timestamp và span timing

Log statement có thể ghi sau khi exception xảy ra; span start/end đo khoảng operation; access log có thể ghi sau response. Khi đối chiếu cần xem timezone, clock synchronization và thời điểm đo, không chỉ so những timestamp trông giống nhau.

## 22. Troubleshooting khi trace bị thiếu hoặc đứt

| Triệu chứng | Nghi vấn chính | Cách xác minh |
|---|---|---|
| Không có spans trong backend | Agent không nạp, exporter sai, Collector/backend lỗi hoặc sampling drop | JVM args, agent startup logs, OTLP endpoint, pipeline |
| Agent nạp nhưng chỉ có JVM metrics/logs | Traces exporter/sampler chưa bật hoặc auto instrumentation unsupported | Kiểm tra OTEL_TRACES_EXPORTER, instrumentation version |
| Orders có trace nhưng pricing tạo trace khác | HTTP client không inject hoặc server không extract | Traceparent outgoing/incoming trong staging |
| Same trace ID nhưng parent-child sai | Double instrumentation, context bị ghi đè hoặc manual parent sai | Xem IDs và thứ tự Scope |
| Không thấy business method | Chưa manual instrument, API no-op hoặc sampler drop | TracerProvider/agent, sampling, manual spans |
| Servlet async span kết thúc quá sớm | End ở Filter finally trước AsyncContext.complete | Test async lifecycle |
| Span leak hoặc end muộn | Không gọi end(), giữ Scope mở qua callbacks | Kiểm tra try/finally và edge cases |
| Executor child spans thành root | Mất Context khi submit/callback | taskWrapping/captured.wrap, test continuations |
| Queue consumer thành trace mới | Producer không inject hoặc carrier không đọc được | Broker header adapter, propagator config |
| Traces quá nhiều/duplicate SERVER spans | Agent + Filter/Valve/framework tạo SERVER | Audit instrumentation layers |
| Span name chứa order IDs | Raw URL/ID thay vì route template | Sanitization và span naming |
| Collector nhận OTLP nhưng UI trống | Pipeline/exporter/backend/retention | Collector metrics và backend ingest |
| OTLP HTTP báo 404 | Sai path/protocol/port | http/protobuf 4318 /v1/traces so với gRPC 4317 |
| OTLP TLS handshake error | CA, hostname, mTLS hoặc proxy | Trust material và collector certificate |
| Traces bị thiếu ngẫu nhiên | Sampling, buffer drop, exporter timeout hoặc backend limits | SDK/Collector drop metrics |
| SERVER span ngắn hơn client latency | Proxy queue, DNS/TCP/TLS trước Servlet, streaming | Proxy timings, access logs, Connector |
| DB query span nhanh, HTTP chậm | Pool wait hoặc outbound calls | Pool metrics, pool-wait spans |
| Spans vẽ thời gian ngược | Clock skew hoặc async model | NTP, timestamps, task scheduling |
| Logs không có trace_id | Logging MDC chưa bật hoặc log ngoài scope | Log framework, current span, async propagation |
| Production ghi nhầm staging | Resource metadata sai | Env/agent config của JVM thực |
| Nhiều WAR nhưng UI chỉ một service | service.name ở cấp JVM | Cân nhắc tách JVM hoặc resource strategy |

### 22.1. Debug theo thứ tự

1. Xác nhận request thật sự tới đúng Tomcat instance/Context.
2. Xác nhận agent JAR được JVM nạp và không báo lỗi.
3. Xác nhận SERVER span bằng request test đơn giản.
4. Xác nhận sampler cho phép trace được record.
5. Kiểm tra service.name, environment, time range, backend search.
6. Kiểm tra OTLP protocol, endpoint, Collector receiver/exporter, TLS và ACL.
7. Nếu traces có nhưng đứt, tìm ranh giới đầu tiên mất trace ID.
8. Kiểm tra instrumentation support ở client/library, propagation tại ranh giới đó.
9. Nếu duration sai, kiểm tra start/end, async lifecycle, retries.
10. Tối ưu privacy/sampling/overhead trước rollout rộng.

### 22.2. Không dùng trace ID client làm ground truth

Internet client có thể đưa traceparent tùy ý. Khi triage, kiểm tra logs và span context do instrumentation tin cậy ghi, cùng source/time/network để xác nhận request. Trùng trace ID do user cung cấp không chứng minh trace thuộc cùng user hoặc cùng transaction hợp lệ.

## 23. Các tình huống chẩn đoán thực tế

### 23.1. Case A: HTTP 200 nhưng p99 tăng gấp năm lần

**Bối cảnh:** Sau triển khai, orders-service trả HTTP 200 nhưng người dùng chờ lâu. Metrics p99 tăng từ 300 ms lên 1.500 ms; Tomcat GlobalRequestProcessor ghi requestCount tăng bình thường.

Trace cho request đại diện:

~~~text
orders-service SERVER GET /orders/{id}:      1500 ms
  OrderService.load:                         1420 ms
    acquire JDBC connection:                1100 ms
    jdbc SELECT:                              90 ms
    pricing-service CLIENT:                  150 ms
~~~

Phân tích:

1. SQL execution nhanh nhưng acquire JDBC connection rất lâu.
2. Kiểm tra pool active/idle/waiters và maxTotal ở DataSource factory thực tế.
3. Đối chiếu connection leak, transaction giữ connection lâu và DB connection limit.
4. Kiểm tra số node/Context mới triển khai có làm tổng pool size tăng không.
5. Nếu pool wait đã biến mất sau xử lý, đo lại p99 và error ratio.

Đừng tăng Connector maxThreads trước khi biết nguyên nhân. Nhiều request đồng thời chờ connection có thể chiếm thêm threads, và tăng maxThreads làm vấn đề pool trở nên tệ hơn.

### 23.2. Case B: requests thành công nhưng trace bị tách ở pricing-service

**Bối cảnh:** orders-service tạo SERVER và HTTP CLIENT spans, pricing-service có SERVER spans, nhưng trace IDs không khớp.

Hướng điều tra:

- Xác nhận HTTP client implementation/version có được agent instrument không.
- Xác nhận proxy không loại bỏ traceparent/tracestate.
- Kiểm tra context khi gọi HTTP client: request thread hay worker thread?
- Nếu chuyển qua CompletableFuture, kiểm tra Context propagation tới continuation.
- Xem pricing-service có hỗ trợ W3C Trace Context hay đang chỉ nhận B3/proprietary propagation.
- Kiểm tra inbound context có bị reset theo policy bảo mật tại gateway không.

Không ép hai traces thành một bằng cách copy trace IDs trong log. Cần tìm đúng ranh giới inject/extract hoặc quyết định restart trace ở security boundary.

### 23.3. Case C: Servlet async trả timeout, nhưng trace chỉ 10 ms

**Bối cảnh:** /reports gọi AsyncContext.startAsync rồi trả request thread về Tomcat. Client timeout sau 30 giây, nhưng một Filter tự viết đã end span sau 10 ms.

**Nguyên nhân:** Filter đo synchronous dispatch, không đo async completion.

Hướng xử lý:

1. Kiểm tra Filter dispatch types, onStartAsync/onComplete/onTimeout/onError behavior.
2. Dùng agent Servlet async instrumentation phù hợp hoặc lifecycle listener đã kiểm thử.
3. Truyền OTel Context đúng sang worker thread.
4. Kiểm tra timeout của AsyncContext, reverse proxy, HTTP client và executor.
5. Tách HTTP SERVER span khỏi background task vẫn chạy sau client timeout.

Không coi số 10 ms là bằng chứng Tomcat không chậm; đó có thể là instrumentation boundary đặt sai.

### 23.4. Case D: Trace báo latency lớn, nhưng Tomcat không có span tương ứng

**Bối cảnh:** Ingress đo upstream 2.000 ms và trả 504, còn Tomcat không ghi nhận Servlet SERVER span của request này.

Khả năng:

- Request không tới Tomcat do DNS/TCP/TLS upstream fail.
- Proxy retry hoặc queue khiến thời gian tiêu thụ trước Servlet.
- Tomcat Connector accept queue/backlog hoặc worker saturation.
- Sampling loại mất SERVER span dù request tới.
- Agent instrumentation chưa được nạp ở node mà proxy gọi.

Điều tra access logs, Connector metrics, proxy upstream logs và agent/exporter; không tự tạo giả một SERVER span để lấp khoảng trống.

### 23.5. Case E: Nâng agent làm số lượng spans tăng đột biến

**Bối cảnh:** Một bản Java agent mới hỗ trợ thêm framework hoặc instrumentation library. Sau rollout, trace có nhiều INTERNAL spans giống nhau, chi phí ingestion tăng, nhưng request duration gần như không đổi.

Hướng xử lý:

1. So trace cùng endpoint trước/sau trên staging.
2. Kiểm tra component tạo các spans: agent instrumentation scope, Filter, framework integration.
3. Xem có hai SERVER spans cùng một request hoặc thêm spans redundant.
4. Điều chỉnh instrumentation enable/disable options theo đúng agent version.
5. Đánh giá cardinality và chi phí telemetry, rồi rollout dần.

Không xóa hết spans tự động vì có một nhóm trùng; giữ spans có ý nghĩa ở boundary, bỏ layer redundant.

### 23.6. Case F: Trace của batch worker sai parent

**Bối cảnh:** Một consumer nhận batch gồm 50 messages từ nhiều producers. Code lấy trace context của message đầu tiên làm parent cho span xử lý cả batch.

**Vấn đề:** Parent duy nhất tạo ấn tượng tất cả messages có cùng nguyên nhân upstream. Với batch multi-source, span links có thể mô tả quan hệ nhiều contexts trung thực hơn.

Hướng xử lý: tạo span xử lý batch có các links tới contexts của từng message hoặc grouping hợp lý, giới hạn số links để tránh overhead, và duy trì idempotency/retry semantics riêng ở nghiệp vụ.

### 23.7. Case G: Bật debug exporter làm lộ thông tin

**Bối cảnh:** Collector exporter debug và agent log quá chi tiết được bật trong production để tìm lỗi 404, sau đó server logs chứa raw URL query/exception message.

**Rủi ro:** Telemetry đã được ghi vào logging storage có retention và quyền xem khác với trace backend.

Hướng xử lý:

1. Tắt debug exporter/logging level không cần thiết.
2. Đánh giá dữ liệu đã bị xuất và phạm vi người truy cập.
3. Áp dụng quy trình incident/privacy response nếu cần.
4. Scrub/allowlist tại instrumentation source và Collector.
5. Dùng staging với dữ liệu giả cho lần debug tiếp theo.

## 24. Runbook chẩn đoán request chậm xuyên nhiều dịch vụ

Một trình tự tối thiểu cho incident latency 5xx hoặc p99:

**Bước 1: Xác định phạm vi.** Xác nhận service, endpoint route template, deployment version, Tomcat instance, thời điểm tăng latency và request volume.

**Bước 2: Xem metrics tổng.** HTTP request rate, status counts, p95/p99, Tomcat busy threads, JVM GC, JDBC pool và proxy upstream timings.

**Bước 3: Tìm trace đại diện.** Chọn slow/error trace phù hợp time window, sampling policy và service.name. Không kết luận từ một trace duy nhất.

**Bước 4: Kiểm tra trace completeness.** Có SERVER span inbound, CLIENT spans outbound và spans downstream đúng trace ID/parent links không?

**Bước 5: Khoanh vùng critical path.** Tìm spans nối tiếp/overlap tạo ra độ trễ quan sát; phân biệt tổng duration với thời gian ở những operation song song.

**Bước 6: So khoảng trắng trong timeline.** Một khoảng không có span không có nghĩa không có công việc; có thể là queue wait, connection acquisition, CPU work chưa instrument hoặc context lost.

**Bước 7: Xem logs có cùng trace/span IDs.** Kiểm tra exception, timeout, retry, deploy events; tránh log chứa secret.

**Bước 8: Xác minh tầng chưa được trace.** Connector backlog, TLS handshake, proxy, DNS, DB server, OS scheduler hoặc GC với telemetry phù hợp.

**Bước 9: Tạo giả thuyết đo được.** Ví dụ “pool wait kéo dài khi active=maxTotal trong 10 phút”, thay vì “JDBC có lẽ chậm”.

**Bước 10: Thử điều chỉnh nhỏ.** Sửa đúng nguyên nhân trên staging/canary, giữ rollback plan, so metrics/traces before-after.

**Bước 11: Xác minh end-to-end.** Request thực qua ingress, tracing continuity, status/p99, resource usage và error rate sau triển khai.

**Bước 12: Đóng incident.** Lưu thông tin root cause, vị trí instrumentation cần bổ sung, các dashboard/alert và cách phòng ngừa regression.

### 24.1. Trace không phải bằng chứng đầy đủ nếu sampling thấp

Nếu chỉ 1% traces được record, một request chậm hoặc lỗi có thể không xuất hiện trong trace viewer. Khi triage, trước tiên dựa trên metrics toàn diện và logs, rồi điều chỉnh sampling tạm thời có kiểm soát ở staging/canary hoặc theo policy đã phê duyệt.

### 24.2. Không thay đổi mọi ngưỡng cùng lúc

Nếu latency tăng, không đồng thời tăng Tomcat maxThreads, JDBC maxTotal, HTTP client timeout và sampling ratio rồi kết luận đã sửa. Thay mỗi biến có giả thuyết và đo kết quả; telemetry configuration cũng cần được quản lý phiên bản và rollback.

## 25. Kế hoạch kiểm chứng tracing trên staging

### 25.1. Test một request đồng bộ

1. Triển khai WAR test và agent trên một Tomcat staging.
2. Gọi GET /orders/42 qua ingress hoặc trực tiếp endpoint đã phê duyệt.
3. Tìm SERVER span trong trace backend theo service.name.
4. Xác minh http.request.method, http.route nếu có, http.response.status_code và duration.
5. Xác minh order business span được lồng đúng bên trong server span.
6. Nếu có JDBC/HTTP outbound, xác minh các CLIENT spans tương ứng và không trùng.

### 25.2. Test W3C traceparent end-to-end

Có thể dùng một giá trị traceparent **hợp lệ, không chứa dữ liệu nhạy cảm** để thử trên môi trường được phép:

~~~sh
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  https://staging.example.internal/orders/42
~~~

Sau request:

- Xem phía Tomcat có parse context/giữ trace ID theo policy không.
- Kiểm tra CLIENT span downstream giữ trace ID và parent chain có ý nghĩa.
- Kiểm tra chính sách tại ingress có intentionally restart trace context không.
- Đừng coi mẫu traceparent này là token hoặc authorization credential.

Nếu không thấy trace, cân nhắc sampling/exporter/backend vấn đề trước khi mặc định header bị loại. Với dữ liệu nhạy cảm, không gửi header mẫu hoặc request thật ra ngoài môi trường test.

### 25.3. Test async và thread pool

- Gọi endpoint dùng CompletableFuture hoặc AsyncContext.
- Xác minh spans của worker vẫn nối với parent hoặc có link đúng.
- Tạo một lỗi có kiểm soát trên worker: exception event/status được ghi đúng.
- Mô phỏng timeout và cancellation: không có span leak, không có Scope giữ lâu.
- Kiểm tra result qua một request sync và một request async để thấy khác biệt lifecycle.

### 25.4. Test mất dịch vụ downstream

Trong staging, tạm thời gây timeout HTTP client hoặc DB connection failure:

1. Xác minh HTTP CLIENT/DB CLIENT span thể hiện error phù hợp.
2. Log exception có trace_id/span_id nếu integration hỗ trợ.
3. Response status phản ánh quy tắc ứng dụng, không bị tracing interceptor sửa thành giá trị khác.
4. Telemetry exporter outage không được làm HTTP request fail theo mặc định; xác minh agent/exporter hoạt động best-effort theo chính sách.

### 25.5. Test Collector không có mặt

1. Dừng Collector trên staging hoặc chặn egress có kiểm soát.
2. Kiểm tra application vẫn phục vụ request như thiết kế.
3. Quan sát exporter queue/drop/error logs và CPU/memory.
4. Khôi phục Collector, xác minh pipeline tự hồi phục.
5. Xác nhận các span bị drop trong thời gian outage không bị coi là bằng chứng giao dịch chưa xảy ra.

Không kéo dài test exporter outage ở production; có thể gây áp lực memory, log spam và làm mờ tín hiệu thật.

### 25.6. Test multi-node và rolling deployment

Đối chiếu theo từng node Tomcat:

- Tất cả node có agent compatible và -javaagent startup đúng.
- service.name/environment nhất quán theo policy.
- service.instance.id phân biệt instances khi có nhu cầu.
- Endpoint OTLP và certificate/permissions hoạt động từ mỗi node.
- Không có một node phát traces với schema/semantic convention khác sau rollout.
- Trace continuity vẫn hợp lý qua load balancer và retries.

## 26. Checklist production

1. Đã xác định mục tiêu tracing: root cause latency, error diagnosis, business flow hoặc service dependency mapping.
2. Trước khi thêm manual spans, đã inventory auto instrumentation sẵn có.
3. Mỗi inbound HTTP request có SERVER span hợp lý, không trùng nhiều lớp.
4. Span names ổn định, dùng route template nếu biết, tránh ID/raw SQL.
5. Có service.name và deployment.environment.name rõ ràng ở resource level.
6. Java agent được nạp trong **JVM chạy Tomcat thực**, không chỉ có JAR trên disk.
7. Có version pin, checksum và rollback cho agent/SDK/instrumentation libraries.
8. Đã thử Java 17/21, Tomcat 10.1 và libraries thực của WAR.
9. OTLP protocol và endpoint/port/path khớp Collector receiver.
10. Kết nối telemetry qua mạng được bảo vệ TLS/auth và network ACL.
11. Collector có capacity plan, batch/limits/exporter monitoring và backend retention phù hợp.
12. Có head/tail sampling policy, cân nhắc traffic và errors; không giả định trace sample là toàn bộ request.
13. Inbound trace context từ bên ngoài được kiểm soát theo trust boundary.
14. Không đưa token/password/cookie/PII/SQL literal vào span names, attributes hoặc baggage.
15. SQL statement sanitization và HTTP query/header capture đã được kiểm tra.
16. HTTP client auto instrumentation có inject traceparent đúng; downstream extract được.
17. Async Executor/CompletableFuture propagation đã được kiểm thử, không rò Scope qua threads.
18. Servlet async spans kết thúc đúng lifecycle, không end quá sớm hay quên end.
19. Queue producer/consumer propagation hoặc span links có semantics đúng.
20. WebSocket tracing đo message operations, không tạo một span sống nhiều giờ.
21. JNDI/pool borrow wait và SQL duration được phân biệt, có metrics pool bổ trợ.
22. Tomcat Connector/proxy/JMX telemetry bổ sung các giai đoạn mà Servlet trace không đo.
23. Logs có trace/span correlation ở nơi cần, nhưng không log raw traceparent/baggage không kiểm duyệt.
24. Dashboard/alerts dùng metrics đáng tin cho tổng request, traces cho critical path.
25. Đã thử error, timeout, restart, exporter down, redeploy và multi-node routing trên staging.
26. Tracing không làm thay đổi authentication, authorization hoặc transaction semantics.
27. Không có high-cardinality labels làm bùng số chuỗi metric hoặc trace storage.
28. Có cơ chế tắt/sửa instrumentation an toàn khi overhead hoặc data privacy issue xảy ra.
29. Có quy trình review telemetry retention, access permissions, deletion/incident response.
30. Có runbook để điều tra span bị thiếu, trace bị đứt và exporter lỗi.

## 27. Kết luận

Distributed tracing cung cấp bức tranh theo từng giao dịch mà access log hoặc JMX metrics riêng lẻ không thể hiện đầy đủ. Trong Tomcat, điểm tạo HTTP SERVER span thường thuộc instrumentation của Servlet/HTTP framework, nhưng một request còn đi qua Connector, Valve, Filter, controller, business code, JDBC pool, database, HTTP clients và tác vụ async. Không lớp nào tự quan sát đầy đủ mọi khoảng thời gian.

Hãy bắt đầu bằng OpenTelemetry Java agent tương thích để có inbound/outbound spans, rồi chỉ thêm manual spans tại các ranh giới nghiệp vụ thật sự có ích. Nối traces bằng W3C Trace Context, truyền Context qua thread/queue, và quản lý lifecycle đúng cho Servlet async. Kết hợp traces với metrics, logs, proxy timings và JVM/Tomcat MBeans để tránh kết luận sai về critical path.

Quan trọng nhất: **instrumentation phải đúng ranh giới, có propagation, có end/cleanup, được lấy mẫu có chủ đích và không tiết lộ dữ liệu nhạy cảm**. Trace ID là công cụ tương quan, không phải credential; dữ liệu tracing có giá trị khi được thu thập chính xác và được bảo vệ như một phần của hệ thống production.

## 28. Tài liệu tham khảo

- OpenTelemetry - Java Agent: https://opentelemetry.io/docs/zero-code/java/agent/
- OpenTelemetry - Java Instrumentation: https://opentelemetry.io/docs/languages/java/instrumentation/
- OpenTelemetry - Configure the Java SDK: https://opentelemetry.io/docs/languages/java/configuration/
- OpenTelemetry - Context Propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- OpenTelemetry - Collector: https://opentelemetry.io/docs/collector/
- OpenTelemetry - HTTP Semantic Conventions: https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- OpenTelemetry - OTLP Exporter Protocol: https://opentelemetry.io/docs/specs/otel/protocol/exporter/
- OpenTelemetry - Traces Overview: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry Java Context API (Context.taskWrapping): https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/Context.java
- OpenTelemetry Java Instrumentation project: https://github.com/open-telemetry/opentelemetry-java-instrumentation
- W3C - Trace Context Recommendation: https://www.w3.org/TR/trace-context/
- W3C - Baggage Specification: https://www.w3.org/TR/baggage/
- Apache Tomcat 10.1 - Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 - Valve Component and AccessLogValve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 - The HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - JNDI DataSource How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Jakarta WebSocket 2.1 Specification: https://jakarta.ee/specifications/websocket/2.1/
