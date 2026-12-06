# Endpoint OTLP chung và endpoint riêng cho từng tín hiệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt endpoint OTLP chung với endpoint được cấu hình riêng cho traces, metrics và logs.
- Chọn đúng transport OTLP/gRPC hoặc OTLP/HTTP và xác định cổng, scheme, URL path tương ứng.
- Giải thích quy tắc tạo URL khi dùng endpoint chung và khi dùng endpoint riêng cho từng signal.
- Cấu hình endpoint, protocol, headers, timeout và TLS bằng biến môi trường hoặc cấu hình Java SDK.
- Thiết kế Collector nhận telemetry từ một endpoint chung hoặc nhiều endpoint riêng, đồng thời kiểm tra lỗi export.
- Tránh cấu hình sai đường dẫn HTTP, gửi nhầm protocol và xuất trùng dữ liệu qua nhiều exporter.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, sau đó xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Một ứng dụng có thể gửi cả ba tín hiệu đến cùng một OpenTelemetry Collector. Trong hệ thống lớn hơn, traces có thể đi đến một gateway chuyên xử lý trace, metrics đến một hệ thống metrics riêng và logs đến một nền tảng log tập trung. OpenTelemetry OTLP exporter hỗ trợ cả hai mô hình bằng endpoint chung và endpoint riêng cho từng signal.

Chọn sai endpoint hoặc protocol có thể khiến ứng dụng vẫn khởi động bình thường nhưng telemetry không đến được backend. Lỗi thường gặp gồm gửi gRPC vào cổng HTTP, quên `/v1/traces` khi dùng endpoint HTTP riêng, dùng endpoint giao diện web của backend thay cho OTLP receiver, hoặc đặt biến môi trường mà exporter thực tế không đọc.

## 1. OTLP endpoint và transport

OTLP (OpenTelemetry Protocol) là giao thức truyền telemetry giữa SDK/instrumentation, Collector và backend. OTLP định nghĩa cách mã hóa dữ liệu và hai transport phổ biến:

| Transport | Cách truyền | Cổng Collector thường dùng | Đặc điểm |
|---|---|---:|---|
| OTLP/gRPC | Protobuf qua gRPC/HTTP/2 | `4317` | Dùng một target gRPC; không gắn path HTTP `/v1/traces` vào endpoint. |
| OTLP/HTTP | HTTP POST với Protobuf | `4318` | Dùng URL HTTP; mỗi signal có path riêng như `/v1/traces`. |

Cổng `4317` và `4318` là cổng mặc định thường gặp của OTLP receiver trong Collector. Cấu hình thực tế có thể đổi cổng, host, TLS hoặc đường dẫn; phải đối chiếu với receiver đang chạy.

Endpoint là địa chỉ nhận OTLP, thường là Collector hoặc gateway. Endpoint không phải URL của trang dashboard hay trang quản trị backend. Một URL như `https://observability.example.com/ui` có thể mở giao diện web nhưng không nhất thiết là OTLP receiver.

### 1.1. Chọn protocol phù hợp

Trong cấu hình OpenTelemetry Java, các giá trị thường dùng là:

- `grpc`: OTLP qua gRPC.
- `http/protobuf`: OTLP qua HTTP với payload Protobuf.

Hãy chọn protocol mà receiver hỗ trợ. Nếu Collector chỉ bật receiver `otlp.protocols.http`, ứng dụng gửi gRPC sẽ không kết nối được. Tương tự, nếu chỉ bật gRPC receiver thì gửi HTTP/Protobuf đến cổng đó sẽ thất bại.

Scheme cũng quan trọng:

- `http://` biểu thị kết nối không mã hóa.
- `https://` biểu thị kết nối TLS.

Kết nối không mã hóa có thể dùng trong môi trường phát triển nội bộ được kiểm soát. Production nên dùng TLS, xác thực và giới hạn mạng phù hợp.

## 2. Endpoint OTLP chung

Biến môi trường `OTEL_EXPORTER_OTLP_ENDPOINT` cấu hình endpoint cơ sở cho các tín hiệu được OTLP exporter gửi đi. Khi traces, metrics và logs cùng đến một Collector, một endpoint chung giúp cấu hình đơn giản.

Ví dụ OTLP/HTTP:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Với OTLP/HTTP, exporter tạo URL riêng cho từng signal bằng cách nối path chuẩn vào endpoint cơ sở:

| Signal | URL được tạo |
|---|---|
| Traces | `http://otel-collector:4318/v1/traces` |
| Metrics | `http://otel-collector:4318/v1/metrics` |
| Logs | `http://otel-collector:4318/v1/logs` |

Vì vậy, khi dùng `OTEL_EXPORTER_OTLP_ENDPOINT` làm endpoint cơ sở cho OTLP/HTTP, thông thường chỉ cần cung cấp scheme, host và port. Exporter tự thêm path của từng signal.

### 2.1. Endpoint chung với OTLP/gRPC

Với gRPC, endpoint là target kết nối đến gRPC receiver:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Exporter sử dụng các RPC method OTLP tương ứng sau khi kết nối. Không nối `/v1/traces`, `/v1/metrics` hoặc `/v1/logs` vào endpoint gRPC.

### 2.2. Khi nào nên dùng endpoint chung?

Endpoint chung phù hợp khi:

- Một Collector hoặc gateway nhận cả traces, metrics và logs.
- Các signal dùng chung transport, xác thực và chính sách mạng.
- Đội ngũ muốn quản lý endpoint ở một cấu hình duy nhất.
- Collector chịu trách nhiệm tách pipeline và định tuyến từng signal đến backend phù hợp.

Mô hình này giảm số cấu hình ở ứng dụng. Collector có thể nhận cả ba tín hiệu rồi dùng các pipeline riêng để xử lý và export.

## 3. Endpoint riêng cho từng signal

OpenTelemetry cho phép đặt endpoint riêng cho từng tín hiệu bằng các biến:

| Signal | Biến endpoint |
|---|---|
| Traces | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` |
| Metrics | `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` |
| Logs | `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` |

Endpoint riêng của signal có độ ưu tiên cao hơn endpoint chung cho signal đó. Nếu chỉ đặt endpoint riêng cho metrics, traces và logs vẫn có thể dùng endpoint chung.

### 3.1. Ví dụ OTLP/HTTP gửi đến ba gateway

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://traces-gateway.example.com/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com/v1/logs
```

Trong ví dụ này, mỗi signal được gửi đến gateway riêng. Các endpoint riêng cho OTLP/HTTP phải chứa path của signal. Exporter dùng URL riêng như được khai báo, không tự thêm `/v1/traces`, `/v1/metrics` hoặc `/v1/logs` lần nữa.

### 3.2. Điểm khác biệt quan trọng của URL path

Quy tắc URL của OTLP/HTTP phụ thuộc biến được sử dụng:

| Cấu hình | Cách xử lý path |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318` | Exporter tự thêm path signal, ví dụ `/v1/traces`. |
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318/otlp/` | Exporter nối path signal tương đối, ví dụ `/otlp/v1/traces`. |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://collector:4318/v1/traces` | Dùng nguyên URL đã khai báo cho traces. |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://collector:4318` | Dùng root path `/`; không tự thêm `/v1/traces`. |

Đây là điểm dễ gây lỗi 404 nhất. Khi dùng endpoint riêng cho OTLP/HTTP, hãy khai báo đầy đủ path mà receiver mong đợi. Nếu dùng endpoint chung, hãy để exporter thêm path theo signal.

### 3.3. Endpoint riêng với OTLP/gRPC

Với gRPC, các endpoint riêng chỉ xác định target cho từng signal. Không dùng các path HTTP:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://traces-gateway.example.com:4317
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com:4317
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com:4317
```

Receiver ở mỗi gateway phải hỗ trợ OTLP/gRPC và đúng signal được gửi đến. Nếu gateway yêu cầu TLS hoặc xác thực, cần cấu hình chứng thư và headers tương ứng.

## 4. Endpoint và protocol có thể ghi đè riêng

Ngoài endpoint, protocol cũng có thể được cấu hình chung hoặc riêng:

| Phạm vi | Endpoint | Protocol |
|---|---|---|
| Chung | `OTEL_EXPORTER_OTLP_ENDPOINT` | `OTEL_EXPORTER_OTLP_PROTOCOL` |
| Traces | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL` |
| Metrics | `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | `OTEL_EXPORTER_OTLP_METRICS_PROTOCOL` |
| Logs | `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | `OTEL_EXPORTER_OTLP_LOGS_PROTOCOL` |

Ví dụ, traces có thể dùng gRPC còn metrics và logs dùng HTTP/Protobuf nếu từng receiver hỗ trợ:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com/v1/metrics
OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf

OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com/v1/logs
OTEL_EXPORTER_OTLP_LOGS_PROTOCOL=http/protobuf
```

Ở ví dụ này, traces dùng endpoint/protocol chung. Metrics và logs ghi đè cả endpoint lẫn protocol. Khi một signal có cấu hình riêng, hãy kiểm tra cặp endpoint/protocol đó cùng nhau; không giả định protocol chung luôn tương thích với endpoint riêng.

## 5. Các tùy chọn exporter dùng chung và riêng

Nhiều tùy chọn OTLP exporter cũng có biến chung và biến riêng cho từng signal:

| Tùy chọn | Chung | Riêng cho traces | Riêng cho metrics | Riêng cho logs |
|---|---|---|---|---|
| Headers | `OTEL_EXPORTER_OTLP_HEADERS` | `OTEL_EXPORTER_OTLP_TRACES_HEADERS` | `OTEL_EXPORTER_OTLP_METRICS_HEADERS` | `OTEL_EXPORTER_OTLP_LOGS_HEADERS` |
| Timeout | `OTEL_EXPORTER_OTLP_TIMEOUT` | `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT` | `OTEL_EXPORTER_OTLP_METRICS_TIMEOUT` | `OTEL_EXPORTER_OTLP_LOGS_TIMEOUT` |
| Compression | `OTEL_EXPORTER_OTLP_COMPRESSION` | `OTEL_EXPORTER_OTLP_TRACES_COMPRESSION` | `OTEL_EXPORTER_OTLP_METRICS_COMPRESSION` | `OTEL_EXPORTER_OTLP_LOGS_COMPRESSION` |
| Certificate | `OTEL_EXPORTER_OTLP_CERTIFICATE` | `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE` | `OTEL_EXPORTER_OTLP_METRICS_CERTIFICATE` | `OTEL_EXPORTER_OTLP_LOGS_CERTIFICATE` |

Tùy chọn client certificate và client key cũng có biến chung và biến riêng tương ứng trong các SDK hỗ trợ mTLS. Mỗi signal-specific option có thể ghi đè tùy chọn chung của nó.

### 5.1. Headers và xác thực

Headers thường được dùng để gửi API key hoặc thông tin xác thực đến gateway. Ví dụ:

```bash
OTEL_EXPORTER_OTLP_HEADERS=x-tenant-id=commerce,api-key=REDACTED
OTEL_EXPORTER_OTLP_TRACES_HEADERS=api-key=TRACE_KEY_FROM_SECRET_STORE
```

Header chung áp dụng cho các signal; header riêng cho traces thay thế cấu hình header chung theo hỗ trợ của exporter. Cú pháp headers là danh sách cặp `key=value` phân tách bằng dấu phẩy. Giá trị chứa dấu phẩy hoặc ký tự đặc biệt cần tuân theo quy tắc encoding của OTLP exporter.

Không ghi API key hoặc bearer token trực tiếp vào repository. Nên lấy giá trị từ secret manager, secret mount hoặc cơ chế quản lý bí mật của nền tảng triển khai.

### 5.2. Timeout và compression

Timeout giới hạn thời gian exporter chờ một lần export, bao gồm các lần thử lại và khoảng chờ retry theo định nghĩa của exporter. Nếu timeout quá ngắn, batch có thể thất bại khi Collector bận hoặc mạng có độ trễ cao. Nếu quá dài, dữ liệu có thể bị giữ lâu khi endpoint mất kết nối.

Compression `gzip` có thể giảm băng thông nhưng tiêu tốn CPU. Hãy đo tải thực tế trước khi bật trên mọi signal. Logs có volume lớn có thể hưởng lợi nhiều hơn traces có payload nhỏ, tùy workload.

## 6. Cấu hình trong OpenTelemetry Java

OpenTelemetry Java hỗ trợ cấu hình exporter bằng biến môi trường hoặc system properties khi dùng cơ chế autoconfigure phù hợp. Các system properties có cấu trúc tương ứng, ví dụ:

| Biến môi trường | Java system property |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `otel.exporter.otlp.endpoint` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `otel.exporter.otlp.protocol` |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | `otel.exporter.otlp.traces.endpoint` |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | `otel.exporter.otlp.metrics.endpoint` |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | `otel.exporter.otlp.logs.endpoint` |

Ví dụ chạy Java agent với endpoint chung:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Ví dụ cấu hình endpoint riêng:

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://traces.example.com/v1/traces
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics.example.com/v1/metrics
export OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs.example.com/v1/logs

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Các biến môi trường chỉ có hiệu lực khi agent hoặc SDK autoconfigure đang dùng hỗ trợ và đọc chúng. Nếu ứng dụng tự tạo `OpenTelemetrySdk` bằng builder thủ công, việc đặt biến môi trường không tự động cấu hình exporter; ứng dụng phải khởi tạo exporter với endpoint tương ứng hoặc chủ động dùng autoconfigure.

### 6.1. Java SDK tự cấu hình exporter

Khi tự cấu hình SDK, mỗi signal có exporter riêng. Với Java API, endpoint được đặt trực tiếp trên exporter tương ứng. Ví dụ về nguyên tắc:

```java
OtlpHttpSpanExporter spanExporter = OtlpHttpSpanExporter.builder()
    .setEndpoint("https://traces.example.com/v1/traces")
    .build();

OtlpHttpMetricExporter metricExporter = OtlpHttpMetricExporter.builder()
    .setEndpoint("https://metrics.example.com/v1/metrics")
    .build();
```

Đoạn mã minh họa cấu hình endpoint cho traces và metrics. Cần thêm span processor, metric reader, Resource, provider, exporter cho logs nếu dùng OTel Logs SDK, cùng lifecycle shutdown phù hợp. Tên class và package phải khớp phiên bản `opentelemetry-exporter-otlp` của dự án.

### 6.2. Spring Boot và Micrometer

Nếu ứng dụng dùng Spring Boot Actuator/Micrometer Tracing, cần xác định thành phần nào đang sở hữu exporter. `OTEL_EXPORTER_OTLP_*` được dùng bởi OpenTelemetry agent/SDK autoconfigure tương thích; Micrometer `MeterRegistry` hoặc một Spring Boot exporter có thể dùng property namespace riêng.

Ví dụ, Micrometer Tracing bridge kết nối tracing abstraction với OpenTelemetry nhưng không tự cấu hình đường xuất metrics của mọi `MeterRegistry`. Nếu metrics đi qua registry riêng, hãy đặt endpoint ở cấu hình registry đó và xác minh dữ liệu đến đúng nơi. Không giả định endpoint chung của OTel SDK sẽ tự áp dụng cho tất cả registry hoặc logging appender trong ứng dụng.

## 7. Cấu hình Collector nhận OTLP

Collector cần bật receiver tương ứng với transport mà ứng dụng sử dụng. Ví dụ cấu hình nhận cả gRPC và HTTP:

```yaml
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
```

Đây là cấu hình kiểm thử rút gọn; `debug` dùng để quan sát dữ liệu trong log Collector, không phải backend lưu trữ production. Cú pháp và component có thể thay đổi theo bản phân phối Collector. Trong production, cấu hình TLS, xác thực, giới hạn mạng, memory limiter, retry/queue và exporter đến backend phù hợp.

Nếu ứng dụng dùng endpoint chung, Collector có thể nhận cả ba signal tại một receiver và tách thành các pipeline riêng. Nếu ứng dụng dùng endpoint riêng, mỗi gateway/Collector đích phải bật receiver cho đúng protocol và signal được gửi đến.

### 7.1. Phân tách pipeline phía Collector

Một endpoint OTLP chung không có nghĩa mọi tín hiệu phải đi cùng một đường xử lý phía sau. Collector có thể:

- Batch traces và gửi đến trace backend.
- Chuẩn hóa hoặc lọc metrics rồi gửi đến metrics backend.
- Redact, giới hạn hoặc định tuyến logs đến log backend.

Việc tách pipeline trong Collector thường giúp ứng dụng giữ cấu hình endpoint đơn giản trong khi nền tảng quan sát kiểm soát routing tập trung.

## 8. Chọn endpoint chung hay endpoint riêng

| Tiêu chí | Endpoint chung | Endpoint riêng từng signal |
|---|---|---|
| Số cấu hình ở ứng dụng | Ít | Nhiều hơn |
| Routing | Collector/gateway định tuyến phía sau | Ứng dụng chọn đích ngay khi export |
| Chính sách xác thực | Có thể dùng chung | Có thể khác theo signal |
| Network boundary | Các signal đi đến cùng điểm nhận | Có thể đi qua các mạng/gateway khác nhau |
| Vận hành | Đơn giản ở ứng dụng, tập trung ở Collector | Linh hoạt nhưng nhiều endpoint cần giám sát |
| Khi phù hợp | Một Collector nhận tất cả signal | Signal có backend, vùng mạng hoặc chính sách độc lập |

Ưu tiên endpoint chung khi một Collector có thể tiếp nhận tất cả tín hiệu và định tuyến theo pipeline. Chọn endpoint riêng khi có yêu cầu thực tế về tách biệt mạng, xác thực, backend hoặc chính sách xử lý. Mỗi endpoint riêng làm tăng số điểm cần theo dõi: DNS, TLS certificate, credentials, timeout, retry và năng lực nhận dữ liệu.

## 9. Chẩn đoán lỗi endpoint và export

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Connection refused | Collector chưa chạy, sai host/port hoặc receiver chưa bind cổng. | Kiểm tra trạng thái Collector, DNS, port và receiver protocol. |
| Timeout | Mạng chậm, gateway quá tải, timeout quá ngắn hoặc queue bị nghẽn. | Kiểm tra exporter logs, Collector queue, latency và timeout. |
| HTTP 404 | Sai path; endpoint riêng thiếu `/v1/{signal}`; reverse proxy route sai. | Kiểm tra URL cuối cùng và route của OTLP receiver. |
| HTTP 401/403 | Thiếu hoặc sai header xác thực, credential hết hạn hoặc policy từ chối. | Kiểm tra header riêng/chung và quyền của credential từ secret store. |
| HTTP 415 hoặc lỗi decode | Protocol/payload không khớp receiver. | Kiểm tra `http/protobuf`, content type và cấu hình receiver. |
| gRPC unavailable | Gửi gRPC vào cổng HTTP, receiver chưa bật hoặc network policy chặn. | Kiểm tra `grpc` protocol, port 4317 và log Collector. |
| TLS handshake failed | Certificate không tin cậy, hostname mismatch hoặc cấu hình mTLS thiếu. | Kiểm tra CA, certificate, client key/certificate và hostname. |
| Chỉ thiếu một signal | Endpoint riêng, protocol hoặc exporter của signal đó bị cấu hình sai/tắt. | Kiểm tra `TRACES`, `METRICS`, `LOGS` exporter và các biến override. |
| Dữ liệu xuất hai lần | Agent, SDK thủ công, Micrometer registry hoặc appender cùng export. | Kiểm kê exporter và instrumentation owner cho từng signal. |

Không dùng một phép kiểm tra kết nối TCP để kết luận telemetry đã export thành công. Cần xác nhận exporter gửi đúng protocol, Collector nhận được signal và pipeline chuyển dữ liệu đến backend.

## 10. Quy trình kiểm thử cấu hình endpoint

1. **Xác định signal cần export.** Ghi rõ traces, metrics và logs nào đang bật; tránh kiểm tra một signal rồi suy ra các signal còn lại hoạt động.
2. **Chọn transport.** Chọn gRPC hoặc HTTP/Protobuf dựa trên receiver và network path.
3. **Xác nhận endpoint receiver.** Kiểm tra host, port, scheme, TLS và signal path mà Collector/gateway hỗ trợ.
4. **Chọn endpoint chung hoặc riêng.** Nếu dùng HTTP riêng, ghi rõ path `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`.
5. **Kiểm tra precedence.** Xác nhận signal-specific endpoint/protocol/header có ghi đè cấu hình chung đúng như dự kiến.
6. **Kiểm tra xác thực và timeout.** Dùng secret store; xác nhận TLS, headers, timeout và compression.
7. **Chạy ứng dụng và tạo dữ liệu.** Tạo request HTTP, phép đo metrics và log record có chủ đích.
8. **Đối chiếu Collector/backend.** Xác minh từng signal đến đúng pipeline và đúng service resource.
9. **Kiểm tra retry và shutdown.** Tắt endpoint thử nghiệm hoặc dừng ứng dụng có kiểm soát để quan sát lỗi export, flush và shutdown.

### 10.1. Kiểm thử endpoint chung

Trong môi trường test, cấu hình một endpoint OTLP/HTTP chung đến Collector, bật cả ba pipeline và tạo ít nhất một span, một metric và một log record. Xác nhận Collector nhận đủ ba signal tại các path chuẩn.

### 10.2. Kiểm thử endpoint riêng

Đặt endpoint traces, metrics và logs đến các receiver/gateway thử nghiệm khác nhau. Dùng log Collector hoặc mock server để xác nhận mỗi signal đến đúng host, port và path. Thử bỏ path khỏi một endpoint riêng để xác nhận test phát hiện lỗi root path, thay vì chỉ kiểm tra ứng dụng khởi động thành công.

### 10.3. Kiểm thử cấu hình override

Đặt endpoint chung trỏ đến Collector A và endpoint riêng của metrics trỏ đến Collector B. Tạo traces và metrics. Kết quả mong đợi: traces đến A; metrics đến B. Thực hiện tương tự với protocol và headers nếu ứng dụng dùng cấu hình riêng cho từng signal.

## 11. Những nhầm lẫn thường gặp

- **Endpoint chung và endpoint riêng có cùng quy tắc path.** Với OTLP/HTTP, endpoint chung là base URL để exporter nối path; endpoint riêng được dùng nguyên trạng.
- **Có thể thêm `/v1/traces` vào gRPC endpoint.** Các path này dành cho OTLP/HTTP; gRPC dùng target service method sau khi kết nối.
- **Cấu hình endpoint riêng cho metrics sẽ đổi endpoint của traces.** Signal-specific endpoint chỉ ghi đè signal tương ứng.
- **Cổng 4317 và 4318 có thể dùng thay thế nhau.** Thông thường 4317 là gRPC và 4318 là HTTP; phải khớp receiver thực tế.
- **Đặt `OTEL_*` là mọi exporter trong Spring Boot đều đọc được.** Chỉ agent/SDK autoconfigure tương thích mới đọc các biến này; Micrometer registry hoặc appender có cấu hình riêng.
- **Collector nhận OTLP là backend đã lưu dữ liệu.** Receiver chỉ tiếp nhận; pipeline cần processor và exporter đến backend.
- **Ứng dụng khởi động thành công nghĩa là export thành công.** Cần kiểm tra exporter logs và xác nhận dữ liệu ở Collector/backend.

## 12. Checklist tự đánh giá

- [ ] Tôi phân biệt được OTLP/gRPC và OTLP/HTTP.
- [ ] Tôi biết endpoint chung được dùng làm base URL cho HTTP và exporter tự thêm path signal.
- [ ] Tôi biết endpoint riêng cho HTTP phải chứa path signal đầy đủ.
- [ ] Tôi không thêm `/v1/{signal}` vào endpoint gRPC.
- [ ] Tôi hiểu endpoint/protocol riêng ghi đè cấu hình chung cho signal tương ứng.
- [ ] Tôi cấu hình được headers, timeout, compression và TLS phù hợp.
- [ ] Tôi biết Java agent/SDK autoconfigure và Spring Boot/Micrometer có thể đọc các cấu hình khác nhau.
- [ ] Collector bật đúng receiver và pipeline cho traces, metrics, logs.
- [ ] Tôi kiểm tra riêng từng signal ở Collector/backend.
- [ ] Tôi có thể chẩn đoán lỗi path, protocol, xác thực, TLS và endpoint không sẵn sàng.

## Kết luận

OTLP hỗ trợ endpoint chung để đơn giản hóa cấu hình khi traces, metrics và logs cùng gửi đến một Collector, đồng thời cho phép endpoint riêng khi mỗi signal cần gateway, backend hoặc chính sách mạng khác nhau. Với OTLP/HTTP, endpoint chung là base URL để exporter tự nối path chuẩn; endpoint riêng phải khai báo URL signal đầy đủ. Với OTLP/gRPC, endpoint là target gRPC và không dùng các path HTTP. Trong Java/Spring Boot, cần xác định exporter nào thực sự sở hữu từng signal, cấu hình protocol, endpoint, headers và TLS tương ứng, sau đó kiểm tra dữ liệu đầu cuối ở Collector và backend. Khi quy tắc path, precedence và transport được hiểu đúng, việc định tuyến telemetry trở nên rõ ràng và dễ vận hành.
