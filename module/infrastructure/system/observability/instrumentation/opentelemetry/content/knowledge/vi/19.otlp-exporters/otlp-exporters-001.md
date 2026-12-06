# OTLP: định dạng, truyền tải và giao thức trao đổi telemetry

OpenTelemetry Protocol (OTLP) là giao thức chuẩn để gửi telemetry giữa SDK, agent, OpenTelemetry Collector và các hệ thống tiếp nhận. OTLP định nghĩa cách đóng gói dữ liệu traces, metrics và logs, cách truyền chúng qua mạng, cũng như cách phản hồi khi dữ liệu được nhận toàn bộ hoặc chỉ một phần. Nhờ dùng chung một giao thức, ứng dụng Java/Spring Boot có thể xuất nhiều loại telemetry đến Collector mà không phụ thuộc trực tiếp vào backend cuối.

OTLP có hai kiểu truyền tải phổ biến: **OTLP/gRPC** và **OTLP/HTTP**. Cả hai dùng cùng mô hình dữ liệu OpenTelemetry được định nghĩa bằng Protocol Buffers (Protobuf), nhưng khác nhau ở transport, endpoint, cách biểu diễn request/response và cấu hình kết nối. Với OTLP/HTTP, Protobuf là encoding phổ biến; giao thức cũng định nghĩa cách biểu diễn JSON theo Protobuf JSON mapping, nhưng không phải exporter hoặc receiver nào cũng hỗ trợ mọi encoding.

Bài này giải thích cấu trúc dữ liệu OTLP, hai transport, encoding, endpoint theo signal, headers, TLS, compression, timeout, retry và partial success. Các ví dụ tập trung vào Java/Spring Boot gửi traces, metrics và logs đến OpenTelemetry Collector.

## OTLP nằm ở đâu trong kiến trúc observability?

Ứng dụng instrument bằng OpenTelemetry API/SDK tạo telemetry. Exporter chuyển dữ liệu từ SDK thành request OTLP. Collector nhận request qua receiver OTLP, xử lý bằng processors rồi chuyển đến một hoặc nhiều exporter:

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OpenTelemetry SDK"]
    B --> C["Batch processors"]
    C --> D["OTLP exporter"]
    D -->|"gRPC hoặc HTTP"| E["OTLP receiver"]
    E --> F["Collector processors"]
    F --> G["Backend traces"]
    F --> H["Backend metrics"]
    F --> I["Backend logs"]
~~~

OTLP là giao thức trao đổi giữa các thành phần. Nó không phải database, query language hay giao diện dashboard. Collector có thể nhận OTLP rồi chuyển sang định dạng hoặc giao thức khác mà backend yêu cầu.

Các trách nhiệm nên được phân biệt:

| Thành phần | Trách nhiệm |
|---|---|
| Instrumentation | Tạo span, measurement hoặc log record |
| OpenTelemetry SDK | Quản lý Resource, sampling, aggregation và processor |
| OTLP exporter | Mã hóa và gửi dữ liệu theo OTLP |
| OTLP receiver | Nhận và giải mã request OTLP |
| Collector processor | Batch, filter, transform, enrich hoặc tail-sample theo cấu hình |
| Backend exporter | Chuyển dữ liệu đến hệ thống lưu trữ đích |

Nếu exporter trong ứng dụng gửi trực tiếp đến backend, Collector không bắt buộc phải nằm giữa. Tuy nhiên, Collector thường là điểm tiếp nhận trung tâm để áp dụng chính sách, định tuyến và quản lý credentials.

## Mô hình dữ liệu OTLP

OTLP dùng mô hình dữ liệu OpenTelemetry chung cho ba signal. Mỗi signal có cấu trúc riêng, nhưng đều có thể mang Resource và instrumentation scope:

- **Resource:** mô tả nguồn phát telemetry, ví dụ service.name, service.version, service.instance.id và deployment environment.
- **Instrumentation scope:** mô tả thư viện hoặc thành phần tạo dữ liệu, thường gồm tên và version.
- **Signal data:** span, metric data point hoặc log record.
- **Attributes:** các cặp key/value có kiểu dữ liệu để mô tả nguồn, thao tác và ngữ cảnh.

Các thông điệp cấp cao trong Protobuf:

| Signal | Cấu trúc gốc | Dữ liệu chính |
|---|---|---|
| Traces | ExportTraceServiceRequest → ResourceSpans → ScopeSpans → Span | Trace ID, Span ID, parent, thời gian, kind, status, events, links |
| Metrics | ExportMetricsServiceRequest → ResourceMetrics → ScopeMetrics → Metric | Counter, Gauge, Histogram, Summary và data points |
| Logs | ExportLogsServiceRequest → ResourceLogs → ScopeLogs → LogRecord | Timestamp, severity, body, attributes, trace/span context |

~~~mermaid
flowchart TD
    A["OTLP Export Request"] --> B["Resource group"]
    B --> C["Instrumentation scope"]
    C --> D["Signal records"]
    D --> E["Attributes / timestamps / values"]
~~~

Một Resource có thể chứa nhiều scope và nhiều bản ghi. Nhờ cấu trúc phân cấp, thông tin service không phải lặp lại trên từng span hoặc log record. Backend có thể dùng Resource và scope để phân biệt nguồn phát.

### Traces

Span trong OTLP chứa Trace ID, Span ID, Parent Span ID nếu có, tên span, SpanKind, thời điểm bắt đầu/kết thúc, attributes, events, links và status. Trace ID liên kết các span thuộc cùng trace; Span ID định danh một span. Parent Span ID biểu diễn quan hệ cha-con trong trace.

Trace ID và Span ID được truyền dưới dạng byte trong Protobuf, nhưng thường được hiển thị dưới dạng chuỗi hex trong giao diện và log. Không nhầm chuỗi hiển thị với kiểu dữ liệu wire format.

### Metrics

Metric data có tên, description, unit, loại aggregation và các data points. Tùy loại metric, data point có thể chứa giá trị số, count/sum, bucket counts, explicit bounds, exemplars, attributes và temporality. Các kiểu metric trong OTLP gồm Sum, Gauge, Histogram, ExponentialHistogram và Summary; Counter trong API thường được biểu diễn thành Sum có tính chất đơn điệu.

Với các metric aggregation có temporality, trường này mô tả cách giá trị được biểu diễn theo thời gian:

- **Cumulative:** data point tích lũy từ một điểm bắt đầu đến thời điểm hiện tại.
- **Delta:** data point biểu diễn phần thay đổi trong một khoảng thời gian.

Exporter, Collector và backend cần tương thích với temporality được phát. Không cộng trực tiếp dữ liệu delta và cumulative như cùng một loại chuỗi thời gian nếu chưa chuyển đổi đúng cách.

### Logs

LogRecord có thể mang timestamp, observed timestamp, severity number/text, body, attributes, Resource, instrumentation scope và trace context. Khi log phát trong một span đang active, Trace ID và Span ID giúp liên kết log với trace tương ứng.

OTLP chỉ vận chuyển LogRecord đã được đưa vào OpenTelemetry Logs pipeline. Việc bật OTLP logs exporter không tự biến mọi sự kiện Logback hoặc Log4j thành LogRecord; ứng dụng cần appender hoặc bridge phù hợp.

## Protobuf và JSON encoding

OTLP định nghĩa schema bằng Protocol Buffers. Protobuf cung cấp cấu trúc message có kiểu, biểu diễn nhị phân gọn và tương thích với gRPC. OTLP/HTTP cũng có thể dùng Protobuf JSON mapping khi cả exporter và receiver hỗ trợ.

| Encoding | Đặc điểm | Thường dùng với |
|---|---|---|
| Protobuf binary | Nhị phân, gọn, hiệu quả cho truyền tải | gRPC và HTTP |
| Protobuf JSON mapping | JSON theo quy tắc ánh xạ Protobuf, giữ ngữ nghĩa schema | HTTP khi hai đầu hỗ trợ |

Không nên tự chuyển Protobuf thành JSON thông thường theo cấu trúc tùy ý rồi gửi đến endpoint OTLP. JSON phải tuân theo Protobuf JSON mapping của OTLP. Một số trường byte, enum, oneof và giá trị đặc biệt có quy tắc biểu diễn riêng.

Với Java SDK, lựa chọn phổ biến được hỗ trợ bởi OTLP exporter là gRPC hoặc HTTP với Protobuf. Không giả định property protocol có giá trị http/json chỉ vì đặc tả OTLP/HTTP mô tả JSON encoding. Kiểm tra exporter implementation và version thực tế trước khi chọn encoding.

## Hai transport: OTLP/gRPC và OTLP/HTTP

### OTLP/gRPC

OTLP/gRPC dùng gRPC trên HTTP/2. Request và response mang Protobuf message; mỗi signal được gửi đến một RPC service riêng:

- Traces: opentelemetry.proto.collector.trace.v1.TraceService/Export
- Metrics: opentelemetry.proto.collector.metrics.v1.MetricsService/Export
- Logs: opentelemetry.proto.collector.logs.v1.LogsService/Export

Port mặc định thường dùng cho OTLP/gRPC là 4317. Một endpoint thường có dạng host:port, ví dụ otel-collector:4317. gRPC hỗ trợ metadata headers, TLS, deadline và cơ chế truyền tải dựa trên HTTP/2.

### OTLP/HTTP

OTLP/HTTP dùng HTTP POST. Mỗi signal có đường dẫn mặc định:

| Signal | HTTP method | Path mặc định |
|---|---|---|
| Traces | POST | /v1/traces |
| Metrics | POST | /v1/metrics |
| Logs | POST | /v1/logs |

Port mặc định thường dùng cho OTLP/HTTP là 4318. Ví dụ request traces:

~~~http
POST /v1/traces HTTP/1.1
Host: otel-collector:4318
Content-Type: application/x-protobuf
Content-Encoding: gzip

<Protobuf payload>
~~~

Trong ví dụ, Content-Encoding chỉ xuất hiện khi payload được nén gzip. Với request không nén, bỏ header này. Với Protobuf binary, Content-Type phổ biến là application/x-protobuf. Nếu cả exporter và receiver hỗ trợ Protobuf JSON mapping, OTLP/HTTP có thể dùng Content-Type application/json. Không thay payload Protobuf bằng JSON tự thiết kế; Java OTLP exporter phổ biến thường cấu hình http/protobuf và khả năng chọn JSON mapping phụ thuộc implementation/version.

### So sánh hai transport

| Tiêu chí | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Transport | gRPC trên HTTP/2 | HTTP POST |
| Encoding phổ biến | Protobuf binary | Protobuf binary |
| Port mặc định | 4317 | 4318 |
| Định tuyến | RPC service/method | Path theo signal |
| Proxy/network | Cần proxy hỗ trợ gRPC/HTTP2 | Thường tương thích hạ tầng HTTP hơn |
| Headers | gRPC metadata | HTTP headers |
| Lựa chọn | Hệ thống hỗ trợ gRPC tốt | Mạng doanh nghiệp/proxy chỉ hỗ trợ HTTP hoặc cần cấu hình đơn giản |

Không có transport nào luôn nhanh hơn trong mọi môi trường. Hiệu năng phụ thuộc kích thước batch, latency mạng, TLS, proxy, compression, Collector và backend. Hãy đo trong môi trường gần production.

## Endpoint và cấu hình theo signal

OTLP có cấu hình endpoint chung và endpoint riêng cho từng signal. Cần phân biệt base endpoint với signal-specific endpoint:

- Endpoint chung của OTLP/HTTP thường là base URL; exporter thêm path signal như /v1/traces.
- Endpoint riêng cho traces/metrics/logs thường được dùng nguyên trạng, vì vậy phải cung cấp cả path tương ứng khi giao thức yêu cầu.
- Với gRPC, endpoint thường là địa chỉ server, không thêm path HTTP signal vào URL.

Ví dụ dùng OTLP/HTTP với base endpoint:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Exporter thêm các path theo signal. Nếu đặt endpoint riêng:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://otel-collector:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://otel-collector:4318/v1/logs
~~~

Ví dụ dùng OTLP/gRPC:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Tên biến và giá trị protocol được hỗ trợ có thể phụ thuộc phiên bản OpenTelemetry Java SDK/Agent. Với Java exporter phổ biến, các giá trị thường dùng là grpc và http/protobuf. Hãy xác nhận version đang triển khai nếu cần dùng cấu hình ít phổ biến hoặc endpoint signal-specific.

## Timeout, compression và các tùy chọn exporter

Các tùy chọn chung thường được cấu hình bằng environment variables:

| Biến | Ý nghĩa | Ví dụ |
|---|---|---|
| OTEL_EXPORTER_OTLP_TIMEOUT | Thời gian chờ tối đa cho một lần export, tính bằng millisecond | 10000 |
| OTEL_EXPORTER_OTLP_COMPRESSION | Compression của request nếu exporter hỗ trợ | gzip |
| OTEL_EXPORTER_OTLP_HEADERS | Headers gửi cùng request | Authorization=Bearer%20token |
| OTEL_EXPORTER_OTLP_CERTIFICATE | CA certificate dùng để xác minh server TLS | /etc/otel/ca.pem |
| OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE | Client certificate cho mTLS | /etc/otel/client.crt |
| OTEL_EXPORTER_OTLP_CLIENT_KEY | Private key của client certificate | /etc/otel/client.key |

Một số tùy chọn có biến riêng theo signal như OTEL_EXPORTER_OTLP_TRACES_TIMEOUT. Cấu hình signal-specific thường ghi đè giá trị chung cho signal tương ứng. Tên biến và hỗ trợ cụ thể cần được đối chiếu với phiên bản Java SDK/Agent đang chạy.

Không đặt private key hoặc token trong file cấu hình được commit. Mount secret ở runtime, giới hạn quyền đọc và có quy trình rotate. Compression gzip có thể giảm bandwidth nhưng tăng CPU; hãy đo cả hai phía trước khi bật cho mọi môi trường.

## Cấu hình Java/Spring Boot

### Dùng environment variables với Java Agent hoặc autoconfigure

Một cấu hình cơ bản gửi traces, metrics và logs đến Collector bằng OTLP/HTTP:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

Đây là cấu hình exporter cho ba signal. Để logs thực sự được phát, ứng dụng vẫn phải có nguồn LogRecord, ví dụ OpenTelemetry appender cho Logback/Log4j hoặc logging instrumentation tương ứng. Chỉ bật OTEL_LOGS_EXPORTER không tự thu nhận mọi log event.

Với Spring Boot dùng Micrometer Tracing bridge OTel và cấu hình riêng của Spring Boot, endpoint tracing có thể được đặt bằng property của Boot. Không giả định property management.otlp.tracing.endpoint và OTEL_EXPORTER_OTLP_ENDPOINT là hai tên thay thế trực tiếp; chúng thuộc hai cơ chế cấu hình khác nhau. Chọn một cơ chế sở hữu pipeline và kiểm tra effective configuration.

### Dùng Java SDK trực tiếp

Ví dụ khởi tạo span exporter qua OTLP/gRPC:

~~~java
OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build()
    )
    .setResource(resource)
    .build();
~~~

Với OTLP/HTTP:

~~~java
OtlpHttpSpanExporter spanExporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .build();
~~~

Các lớp exporter nằm trong OpenTelemetry Java OTLP exporter module. Ví dụ chỉ minh họa traces; metrics và logs có exporter/reader/processor tương ứng. Trong Spring Boot, đăng ký SDK/provider như bean hoặc dùng autoconfiguration do một integration quản lý. Không tạo SDK thứ hai nếu Java Agent hoặc starter đã sở hữu provider mà ứng dụng đang sử dụng.

## Headers và xác thực

OTLP có thể cần headers để xác thực hoặc định tuyến tenant. Với Java autoconfigure, có thể cấu hình headers qua biến môi trường:

~~~bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20example-token
~~~

Định dạng headers là danh sách key/value theo quy tắc cấu hình của exporter. Cách escape dấu phẩy, dấu bằng hoặc ký tự đặc biệt có thể khác giữa shell và exporter; dùng secret manager hoặc cơ chế cấu hình bảo mật của nền tảng thay vì ghi token trực tiếp vào repository.

Với endpoint signal-specific, có thể cấu hình headers riêng nếu exporter hỗ trợ. Không gửi API key hoặc bearer token đến endpoint không tin cậy. Kiểm tra proxy không ghi lại authorization headers trong access log.

## TLS, mTLS và bảo vệ đường truyền

Trong production, OTLP thường nên được truyền qua TLS. TLS bảo vệ dữ liệu trên đường truyền và xác thực server. Với mutual TLS (mTLS), client cũng cung cấp certificate để server xác thực workload.

Các điểm cần kiểm tra:

- Endpoint dùng https hoặc cấu hình TLS tương ứng của gRPC.
- JVM trust store tin cậy certificate chain của Collector/gateway.
- Hostname/SAN certificate khớp endpoint.
- Nếu dùng mTLS, client certificate và private key được mount an toàn.
- Certificate rotation không yêu cầu đưa private key vào image hoặc source control.
- Proxy/load balancer giữ đúng HTTP/2 nếu dùng gRPC.

Chỉ tắt kiểm tra certificate hoặc dùng insecure transport trong môi trường phát triển cô lập. Không dùng cấu hình insecure làm mặc định production chỉ để xử lý lỗi certificate.

## Compression và kích thước batch

OTLP có thể dùng gzip compression để giảm lượng byte truyền qua mạng. Với HTTP, request có thể dùng Content-Encoding: gzip; với gRPC, compression được thương lượng theo cơ chế gRPC. Exporter Java hỗ trợ cấu hình compression theo phiên bản.

Compression giảm băng thông nhưng tiêu tốn CPU. Batch lớn có thể giảm số request nhưng làm tăng bộ nhớ tạm và độ trễ trước khi dữ liệu được gửi. Batch quá nhỏ làm tăng overhead kết nối và request.

Khi tối ưu, quan sát đồng thời:

- Số span/metric/log record trong mỗi batch.
- Kích thước payload trước và sau compression.
- CPU của ứng dụng và Collector.
- Export latency, queue size và số lần retry.
- Số record bị drop khi queue đầy hoặc shutdown.

Không đặt batch size chỉ dựa trên kích thước payload tối đa của proxy. Cần tính đến giới hạn receiver, memory limiter, queue và kích thước dữ liệu thực tế của từng signal.

## Timeout, retry và lỗi truyền tải

Export có thể thất bại do Collector tạm thời không sẵn sàng, mạng gián đoạn, timeout, rate limit hoặc payload không hợp lệ. Exporter thường dùng timeout và retry policy có backoff để xử lý lỗi tạm thời.

Phân loại lỗi:

| Tình huống | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi tạm thời | Collector unavailable, HTTP 503, gRPC UNAVAILABLE | Retry theo backoff, giới hạn thời gian và queue |
| Quá tải | HTTP 429, gRPC RESOURCE_EXHAUSTED | Giảm tốc độ, tôn trọng Retry-After nếu có, kiểm tra capacity |
| Timeout | Request vượt deadline hoặc network chậm | Kiểm tra batch size, timeout, Collector và network |
| Lỗi dữ liệu | Payload sai schema hoặc request không hợp lệ | Không retry mù; sửa instrumentation hoặc version mismatch |
| Lỗi xác thực | HTTP 401/403 hoặc gRPC UNAUTHENTICATED/PERMISSION_DENIED | Kiểm tra token, certificate, headers và quyền |

Retry có thể gây gửi lại request nếu client không nhận được response dù server đã xử lý. Backend và pipeline cần chấp nhận khả năng at-least-once ở các ranh giới truyền tải; không giả định mọi exporter/receiver tạo ra exactly-once delivery.

BatchSpanProcessor, metric reader và LogRecordProcessor có queue, lịch flush và giới hạn riêng. Khi queue đầy, telemetry có thể bị drop. Theo dõi exporter errors và dropped data, đồng thời gọi shutdown/close đúng cách để flush dữ liệu còn lại khi ứng dụng dừng.

## Partial success

OTLP response có thể báo request được xử lý một phần. Ví dụ receiver chấp nhận phần lớn span nhưng từ chối một số span, hoặc metric/log records có một phần không hợp lệ. Response partial success có trường mô tả số lượng bị từ chối và thông báo lỗi.

Partial success khác với lỗi transport:

- Request đã đến receiver và receiver đã xử lý một phần.
- Response có thể vẫn là thành công ở tầng HTTP/gRPC.
- Exporter không được retry request chỉ vì response báo partial success; receiver đã xác nhận xử lý request và retry có thể tạo duplicate cho phần đã thành công.
- rejected count và error message cần được theo dõi để tìm nguyên nhân dữ liệu bị loại.

Nếu Collector báo partial success, kiểm tra log của receiver/processor và backend. Một số bản ghi có thể bị từ chối do giới hạn, dữ liệu không hợp lệ hoặc lỗi chuyển đổi. Không chỉ nhìn HTTP status 200 rồi kết luận toàn bộ telemetry đã được nhận.

Với OTLP/HTTP, response thành công thường dùng HTTP 200 và có thể mang Export response Protobuf (hoặc JSON mapping nếu hai đầu hỗ trợ). Với gRPC, RPC thành công có thể chứa trường partial_success trong response message. Hãy kiểm tra cả status code lẫn nội dung response; partial success không giống một response lỗi transport có thể retry.

## Cấu hình OTLP receiver trong Collector

Collector cần bật receiver phù hợp với transport mà ứng dụng sử dụng. Ví dụ mở cả gRPC và HTTP:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Ví dụ dùng debug exporter để kiểm tra dữ liệu trong môi trường phát triển. Trong production, thay bằng exporter phù hợp với backend và cấu hình authentication/TLS. Địa chỉ 0.0.0.0 cho phép Collector lắng nghe trên các network interface trong container/host; cần kết hợp firewall, network policy và xác thực để giới hạn nguồn truy cập.

Nếu Collector chạy cùng một container network, ứng dụng thường gọi service DNS của Collector như otel-collector, không dùng localhost vì localhost bên trong container là chính container ứng dụng. Nếu Collector chạy trên cùng host, chọn địa chỉ có thể truy cập được từ JVM.

## Chẩn đoán khi exporter không gửi được dữ liệu

Kiểm tra theo thứ tự:

1. **SDK:** xác nhận signal có được tạo và exporter đã được đăng ký.
2. **Endpoint:** kiểm tra host, port, path và protocol.
3. **Network:** kiểm tra DNS, route, firewall, proxy và container network.
4. **TLS/auth:** kiểm tra certificate chain, hostname, token và headers.
5. **Receiver:** xác nhận Collector đã bật OTLP protocol tương ứng và lắng nghe đúng interface.
6. **Pipeline:** xác nhận receiver được nối vào pipeline đúng signal.
7. **Processor:** kiểm tra filter, transform, memory limiter hoặc sampling có loại dữ liệu không.
8. **Exporter đích:** xác nhận backend exporter hoạt động và có quyền ghi.
9. **Response:** xem status, partial success, retry và error message.

Các dấu hiệu phổ biến:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Connection refused | Không có receiver lắng nghe hoặc port sai | Collector endpoint và port 4317/4318 |
| HTTP 404 | Path signal sai hoặc reverse proxy bỏ path | /v1/traces, /v1/metrics, /v1/logs |
| HTTP 415 | Content-Type/encoding không được receiver hỗ trợ | Protobuf hoặc JSON mapping theo exporter/receiver |
| HTTP 401/403 | Thiếu hoặc sai credential | Headers, token, auth extension |
| TLS handshake failure | Certificate, trust store, hostname hoặc protocol | CA chain, SAN và TLS config |
| gRPC UNAVAILABLE | Collector/network/proxy không truy cập được | DNS, port, HTTP/2, receiver |
| Export timeout | Batch lớn, Collector quá tải hoặc network chậm | Timeout, queue, CPU, memory và payload |
| Partial success | Một phần record bị receiver/processor từ chối | rejected count, error message và Collector logs |
| Chỉ một signal bị mất | Pipeline hoặc exporter của signal đó chưa bật | traces/metrics/logs pipeline riêng |

## Kiểm thử OTLP end-to-end

Một test tích hợp nên kiểm tra từ SDK đến Collector:

- Tạo một span có tên và attribute dễ nhận diện.
- Ghi một metric measurement có giá trị xác định.
- Gửi một LogRecord nếu Logs SDK/appender đã được cấu hình.
- Export bằng transport dự kiến: gRPC hoặc HTTP.
- Kiểm tra Collector nhận đúng signal và Resource.
- Kiểm tra trace/span context, metric unit/temporality và log severity/body.
- Thử gửi payload lớn hoặc tăng tải để quan sát batch, timeout và queue.
- Tắt Collector tạm thời trong staging để xác minh retry và shutdown behavior.

Đừng chỉ kiểm tra TCP port mở. Port có thể mở nhưng path, protocol, TLS hoặc pipeline chưa đúng. Cần xác minh một record thực sự đi qua receiver và đến exporter đích.

## Checklist lựa chọn và vận hành OTLP

- Chọn OTLP/gRPC hoặc OTLP/HTTP theo khả năng network/proxy và exporter.
- Dùng Protobuf binary theo mặc định được hỗ trợ; chỉ chọn JSON khi cả hai đầu xác nhận hỗ trợ Protobuf JSON mapping.
- Dùng đúng port mặc định 4317 cho gRPC và 4318 cho HTTP nếu không cấu hình khác.
- Với HTTP, kiểm tra path /v1/traces, /v1/metrics và /v1/logs.
- Phân biệt base endpoint với signal-specific endpoint.
- Cấu hình headers và credentials qua secret manager.
- Dùng TLS/mTLS trong production và quản lý certificate rotation.
- Cân nhắc gzip theo CPU, bandwidth và kích thước payload.
- Đặt batch, timeout và retry theo capacity của ứng dụng/Collector.
- Theo dõi partial success và số record bị từ chối.
- Kiểm tra receiver, processor và exporter riêng cho từng signal.
- Đảm bảo shutdown flush dữ liệu còn trong queue.
- Kiểm thử end-to-end bằng record thực tế thay vì chỉ kiểm tra port.

OTLP cung cấp một giao thức chung để vận chuyển traces, metrics và logs từ OpenTelemetry SDK đến Collector hoặc backend. Protobuf định nghĩa mô hình dữ liệu có cấu trúc; gRPC và HTTP cung cấp hai cách truyền tải với endpoint và đặc tính vận hành khác nhau. Khi cấu hình đúng protocol, encoding, path, TLS, headers và retry, đồng thời theo dõi partial success và queue, ứng dụng Java/Spring Boot có thể gửi telemetry ổn định và dễ chẩn đoán qua toàn bộ pipeline observability.
