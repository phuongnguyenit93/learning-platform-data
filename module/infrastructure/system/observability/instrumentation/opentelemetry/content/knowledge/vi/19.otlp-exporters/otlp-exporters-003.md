# Endpoint gốc, endpoint theo tín hiệu và đường dẫn HTTP

OpenTelemetry SDK có thể xuất traces, metrics và logs qua OTLP đến Collector hoặc một OTLP receiver khác. Khi cấu hình exporter, cần phân biệt **endpoint gốc dùng chung** với **endpoint riêng theo từng tín hiệu**. Hai kiểu cấu hình này có quy tắc xử lý đường dẫn khác nhau, đặc biệt khi dùng OTLP/HTTP.

Với OTLP/HTTP, endpoint gốc là URL cơ sở; exporter tự nối đường dẫn theo tín hiệu như `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`. Ngược lại, endpoint riêng như `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` được dùng nguyên trạng: ứng dụng phải cung cấp đầy đủ đường dẫn đích. Nhầm hai quy tắc này thường khiến request đi sai route, nhận HTTP 404 hoặc đến một proxy path không có receiver tương ứng.

## 1. OTLP và ba loại dữ liệu

OTLP (OpenTelemetry Protocol) là giao thức truyền telemetry giữa SDK/exporter và hệ thống nhận. Ba tín hiệu chính có các route HTTP riêng:

| Tín hiệu | Đường dẫn OTLP/HTTP mặc định | Dữ liệu |
|---|---|---|
| Traces | `/v1/traces` | ResourceSpans, ScopeSpans và Spans |
| Metrics | `/v1/metrics` | ResourceMetrics, ScopeMetrics và Metric data points |
| Logs | `/v1/logs` | ResourceLogs, ScopeLogs và LogRecords |

Vì mỗi tín hiệu có route riêng, một endpoint HTTP cơ sở có thể phục vụ cả ba tín hiệu. Exporter biết loại dữ liệu đang gửi và chọn đúng đường dẫn. Khi mỗi tín hiệu cần đi đến một receiver hoặc route khác nhau, có thể cấu hình endpoint riêng cho từng tín hiệu.

```mermaid
flowchart TD
    A[OpenTelemetry SDK] --> B[OTLP exporters]
    B --> T[Traces]
    B --> M[Metrics]
    B --> L[Logs]
    T --> TT[POST /v1/traces]
    M --> MM[POST /v1/metrics]
    L --> LL[POST /v1/logs]
    TT --> C[OTLP HTTP receiver / Collector]
    MM --> C
    LL --> C
```

Các đường dẫn trên là route OTLP/HTTP. Với OTLP/gRPC, exporter gọi các RPC service/method tương ứng; không tự nối các đường dẫn HTTP `/v1/...` vào endpoint gRPC.

## 2. Endpoint gốc dùng chung

`OTEL_EXPORTER_OTLP_ENDPOINT` là cấu hình endpoint chung cho các OTLP exporters. Với giao thức HTTP, đây là URL cơ sở. SDK nối đường dẫn chuẩn của từng tín hiệu vào URL đó.

Ví dụ cấu hình OTLP/HTTP:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Các request sẽ được gửi đến:

```text
Traces  -> POST http://otel-collector:4318/v1/traces
Metrics -> POST http://otel-collector:4318/v1/metrics
Logs    -> POST http://otel-collector:4318/v1/logs
```

Nếu Collector được đặt sau reverse proxy có prefix `/otel`, endpoint gốc có thể là:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://observability.example.com/otel
```

Exporter sẽ nối route theo tín hiệu phía sau base path, ví dụ `/otel/v1/traces`. Reverse proxy phải định tuyến các route đó đến OTLP/HTTP receiver tương ứng.

Nên dùng URL cơ sở rõ ràng, tránh tự thêm `/v1/traces` vào endpoint gốc dùng chung. Nếu đã đưa route của một tín hiệu vào base endpoint, exporter có thể nối thêm route lần nữa và tạo URL sai như `/v1/traces/v1/metrics`.

## 3. Endpoint riêng theo từng tín hiệu

OpenTelemetry hỗ trợ endpoint riêng cho traces, metrics và logs:

- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`
- `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`
- `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`

Các cấu hình riêng này có độ ưu tiên cao hơn endpoint gốc tương ứng. Với OTLP/HTTP, giá trị endpoint riêng được sử dụng nguyên trạng; exporter không tự nối thêm `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`.

Ví dụ:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://trace-gateway.example.com/otlp/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://metrics-gateway.example.com/otlp/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=https://logs-gateway.example.com/otlp/v1/logs
```

Mỗi endpoint đã chứa đầy đủ route cho tín hiệu tương ứng. Có thể dùng cách này khi traces, metrics và logs đi qua các gateway, cluster hoặc pipeline khác nhau.

### Quy tắc ưu tiên

| Cấu hình | Vai trò | Cách sử dụng |
|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Endpoint gốc dùng chung | Là base URL cho HTTP; exporter nối route theo tín hiệu |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Endpoint riêng cho traces | Ghi đè endpoint chung cho traces; HTTP dùng nguyên URL đã cấu hình |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Endpoint riêng cho metrics | Ghi đè endpoint chung cho metrics; HTTP dùng nguyên URL đã cấu hình |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | Endpoint riêng cho logs | Ghi đè endpoint chung cho logs; HTTP dùng nguyên URL đã cấu hình |

Ví dụ đặt endpoint gốc và chỉ override traces:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://trace-gateway.example.com/otlp/v1/traces
```

Kết quả:

- Traces gửi đến URL riêng đã khai báo, không nối thêm `/v1/traces`.
- Metrics vẫn gửi đến `http://otel-collector:4318/v1/metrics`.
- Logs vẫn gửi đến `http://otel-collector:4318/v1/logs`.

Đây là cách hữu ích khi chỉ một tín hiệu cần đi qua gateway hoặc receiver riêng.

## 4. Phân biệt OTLP/HTTP với OTLP/gRPC

OTLP hỗ trợ vận chuyển qua HTTP và gRPC. Endpoint cần khớp với protocol mà Collector receiver đang mở.

| Đặc điểm | OTLP/HTTP | OTLP/gRPC |
|---|---|---|
| Protocol config | `http/protobuf` | `grpc` |
| Cổng Collector thường dùng | `4318` | `4317` |
| Route tín hiệu | `/v1/traces`, `/v1/metrics`, `/v1/logs` | RPC method do giao thức định nghĩa |
| Endpoint gốc | Base URL; HTTP exporter nối route tín hiệu | Địa chỉ dịch vụ gRPC; không nối route HTTP `/v1/...` |
| Endpoint riêng theo tín hiệu | Cần cung cấp URL đầy đủ gồm route | Cấu hình địa chỉ đích theo semantics của exporter gRPC; không thêm route HTTP |
| Dễ định tuyến qua reverse proxy HTTP | Thường trực tiếp hơn nếu proxy hỗ trợ POST/protobuf | Proxy phải hỗ trợ HTTP/2 và gRPC đúng cách |

Ví dụ OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Với gRPC, exporter gọi các RPC của OTLP như TraceService Export, MetricsService Export và LogsService Export. Không cấu hình endpoint gRPC thành `http://otel-collector:4317/v1/traces`; chuỗi đó là route của OTLP/HTTP, không phải cách định địa chỉ RPC gRPC.

Port `4317` và `4318` là các cổng mặc định thường gặp của Collector, nhưng cấu hình thực tế có thể thay đổi. Hãy xác nhận receiver đang lắng nghe trên interface, port và protocol nào.

## 5. Cấu hình endpoint bằng system properties trong Java

Java agent và SDK autoconfigure thường hỗ trợ cả biến môi trường lẫn system properties theo quy ước cấu hình OpenTelemetry. Dạng system property dùng dấu chấm và chữ thường:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.service.name=checkout-api \
  -jar checkout-service.jar
```

Endpoint riêng theo tín hiệu có dạng:

```bash
-Dotel.exporter.otlp.traces.endpoint=https://trace-gateway.example.com/otlp/v1/traces
-Dotel.exporter.otlp.metrics.endpoint=https://metrics-gateway.example.com/otlp/v1/metrics
-Dotel.exporter.otlp.logs.endpoint=https://logs-gateway.example.com/otlp/v1/logs
```

Tên property cụ thể và khả năng hỗ trợ có thể phụ thuộc phiên bản Java agent/SDK. Nếu dùng Spring Boot starter hoặc tự cấu hình exporter bằng Java builder, cần xác định integration đang đọc cấu hình từ đâu; không phải mọi property của Spring đều tự ánh xạ sang OTLP exporter.

## 6. Cấu hình endpoint trực tiếp bằng Java builder

Khi tự tạo exporter, endpoint được đặt trên exporter builder. Với OTLP/HTTP, endpoint riêng của exporter cần là URL đầy đủ cho tín hiệu đó.

Ví dụ traces qua OTLP/HTTP:

```java
import io.opentelemetry.exporter.otlp.http.trace.OtlpHttpSpanExporter;
import io.opentelemetry.sdk.trace.export.SpanExporter;

SpanExporter spanExporter = OtlpHttpSpanExporter.builder()
        .setEndpoint("https://trace-gateway.example.com/otlp/v1/traces")
        .build();
```

Với OTLP/gRPC:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.export.SpanExporter;

SpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();
```

Các builder trên minh họa exporter cho traces. Metrics và logs có exporter tương ứng; mỗi exporter phải được nối với provider/reader/processor phù hợp. Khi cấu hình thủ công, không có một biến môi trường tự động thay đổi endpoint của builder nếu ứng dụng không chủ động đọc và áp dụng biến đó.

Nếu ứng dụng đã dùng Java agent hoặc starter tự cấu hình exporter, không tạo thêm exporter thủ công chỉ để ghi đè endpoint mà không xem xét toàn bộ SDK ownership. Hãy dùng một cơ chế cấu hình nhất quán.

## 7. Đường dẫn khi có reverse proxy hoặc gateway

Trong môi trường production, Collector có thể không được expose trực tiếp. Request đi qua ingress, API gateway hoặc reverse proxy có path prefix. Cần phân biệt:

1. Path prefix bên ngoài, ví dụ `/observability`.
2. Route OTLP/HTTP theo tín hiệu, ví dụ `/v1/traces`.
3. Route upstream mà proxy chuyển tiếp đến Collector.

Ví dụ proxy công khai route `/observability/v1/traces` và chuyển tiếp đến Collector `/v1/traces`:

```text
Exporter URL:
https://telemetry.example.com/observability/v1/traces

Reverse proxy:
/observability/v1/traces  ->  http://otel-collector:4318/v1/traces
```

Nếu dùng endpoint gốc:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://telemetry.example.com/observability
```

HTTP exporter tự nối `/v1/traces`, tạo URL `/observability/v1/traces`. Nếu dùng endpoint riêng cho traces, phải khai báo đầy đủ:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://telemetry.example.com/observability/v1/traces
```

Không cấu hình endpoint riêng chỉ là `https://telemetry.example.com/observability` rồi kỳ vọng exporter tự nối `/v1/traces`; endpoint riêng được dùng nguyên trạng.

Proxy phải chuyển tiếp POST body, content type và response OTLP hợp lệ. Nếu proxy rewrite path, kiểm tra path bên ngoài và path upstream độc lập. Với gRPC, proxy phải hỗ trợ HTTP/2 và gRPC; cấu hình rewrite HTTP `/v1/...` không áp dụng cho gRPC RPC.

## 8. Cấu hình Collector receiver tương ứng

Collector phải bật receiver đúng protocol và port. Ví dụ cấu hình rút gọn cho OTLP/gRPC và OTLP/HTTP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: []
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: []
      exporters: [debug]
```

Đây là ví dụ minh họa receiver và pipeline; cấu hình thực tế cần dùng exporter phù hợp với backend, processors cần thiết, TLS/authentication và giới hạn tài nguyên. Không expose receiver trên mọi interface nếu network policy yêu cầu chỉ nhận từ mạng nội bộ hoặc sidecar.

Nếu receiver chỉ bật `grpc`, HTTP exporter đến port 4318 sẽ thất bại. Nếu chỉ bật `http`, gRPC exporter đến port 4317 sẽ thất bại. Cấu hình endpoint phía ứng dụng và receiver phía Collector phải khớp protocol.

## 9. Headers, xác thực và TLS

Khi Collector hoặc gateway yêu cầu authentication, exporter có thể cần gửi headers. Cấu hình chung và cấu hình theo tín hiệu có thể được hỗ trợ tùy SDK/exporter. Không đưa token hoặc API key vào file cấu hình được commit vào repository.

Ví dụ minh họa biến môi trường header:

```bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20example-token
```

Giá trị header thực tế cần tuân theo cú pháp encoding mà exporter yêu cầu. Bảo vệ biến môi trường bằng secret manager hoặc cơ chế secret của nền tảng triển khai. Không in headers xác thực ra startup log hoặc log debug.

Với TLS, dùng `https://` cho OTLP/HTTP hoặc cấu hình TLS tương ứng cho gRPC. Đảm bảo certificate chain, hostname/SAN và trust store phù hợp. Nếu có mTLS, exporter cần certificate/key client và Collector/proxy phải yêu cầu, xác minh client certificate. Cấu hình TLS riêng có thể khác giữa Java agent, SDK autoconfigure và exporter builder; hãy dùng hướng dẫn đúng phiên bản.

## 10. Endpoint theo tín hiệu có thể đưa dữ liệu đến các đích khác nhau

Endpoint riêng cho phép routing tách biệt, ví dụ traces đi đến trace gateway, metrics đến metrics gateway và logs đến log pipeline. Điều này hữu ích khi mỗi tín hiệu có backend, chính sách retention hoặc quyền truy cập khác nhau.

Tuy nhiên, tách endpoint cũng làm tăng số cấu hình cần vận hành:

- Mỗi đích cần DNS, TLS, authentication và network policy riêng.
- Mỗi pipeline cần được giám sát về lỗi export và độ trễ ingestion.
- Một tín hiệu có thể đến backend trong khi tín hiệu khác thất bại.
- Khi thay đổi endpoint, cần triển khai cấu hình đồng bộ giữa các instance.

Nếu một Collector có thể nhận cả ba tín hiệu và định tuyến chúng đến backend tương ứng, endpoint gốc dùng chung thường đơn giản hơn. Chỉ tách endpoint khi có yêu cầu kiến trúc hoặc bảo mật rõ ràng.

## 11. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| HTTP 404 tại `/v1/traces/v1/traces` | Đã đặt đường dẫn tín hiệu trong endpoint gốc, exporter nối thêm lần nữa | Đặt endpoint gốc chỉ là base URL hoặc dùng endpoint riêng đầy đủ |
| HTTP 404 tại `/` | Endpoint riêng thiếu `/v1/{signal}` | Thêm đầy đủ route vào endpoint riêng |
| HTTP 404 khi đi qua ingress | Reverse proxy không route path prefix hoặc rewrite sai | So sánh URL bên ngoài và upstream path |
| HTTP 415 Unsupported Media Type | Receiver/proxy không chấp nhận content type OTLP hoặc protocol không khớp | Kiểm tra `http/protobuf`, receiver và proxy |
| Connection refused trên 4318 | Collector không bật OTLP/HTTP hoặc sai port | Kiểm tra receiver và port đang listen |
| gRPC UNAVAILABLE trên 4317 | Receiver gRPC chưa bật, network/TLS hoặc HTTP/2 proxy lỗi | Kiểm tra gRPC receiver, DNS, TLS và proxy |
| Traces hoạt động nhưng metrics/logs không có | Chỉ cấu hình endpoint/receiver cho traces hoặc pipeline thiếu signal | Kiểm tra endpoint riêng, exporter và Collector pipeline của từng signal |
| Endpoint riêng không dùng base path như mong đợi | Signal-specific endpoint được dùng nguyên trạng | Ghi đầy đủ path trong endpoint riêng |
| 401/403 | Thiếu hoặc sai auth headers/credentials | Kiểm tra secret, header syntax và quyền tại gateway |
| TLS handshake failure | Certificate, hostname, trust store hoặc mTLS không khớp | Kiểm tra chuỗi chứng thư và cấu hình TLS hai phía |

## 12. Quy trình xác minh endpoint

Khi một tín hiệu không đến Collector, kiểm tra theo thứ tự:

1. Xác định exporter đang dùng OTLP/gRPC hay OTLP/HTTP.
2. Xác định endpoint hiệu lực: signal-specific có ghi đè endpoint chung không?
3. Với HTTP, xác định URL cuối cùng sau khi nối path; với endpoint riêng, không tự nối thêm path.
4. Kiểm tra Collector có bật receiver đúng protocol, port và interface không.
5. Nếu có proxy, kiểm tra path bên ngoài, rewrite rule và upstream path.
6. Kiểm tra DNS, network policy, TLS và authentication.
7. Kiểm tra Collector receiver logs/metrics và pipeline signal tương ứng.
8. Xác nhận backend nhận đúng Resource và dữ liệu signal.

Có thể kiểm tra endpoint HTTP bằng request thử có payload OTLP hợp lệ từ môi trường kiểm thử. Một request rỗng hoặc payload sai định dạng có thể nhận lỗi 400 dù route và kết nối đúng; cần phân biệt lỗi route, lỗi protocol và lỗi payload. Không dùng `curl` với body giả để kết luận exporter hoặc Collector pipeline đã hoạt động đầy đủ.

## Checklist cấu hình

- [ ] Chọn OTLP/gRPC hoặc OTLP/HTTP và cấu hình protocol rõ ràng.
- [ ] Nếu dùng endpoint gốc với HTTP, chỉ đặt base URL; exporter nối `/v1/traces`, `/v1/metrics`, `/v1/logs`.
- [ ] Nếu dùng endpoint riêng theo tín hiệu với HTTP, khai báo URL đầy đủ gồm route tương ứng.
- [ ] Nhớ endpoint riêng có độ ưu tiên cao hơn endpoint gốc và được dùng nguyên trạng.
- [ ] Không thêm `/v1/{signal}` vào endpoint gốc dùng chung.
- [ ] Không thêm route HTTP `/v1/...` vào endpoint gRPC.
- [ ] Đảm bảo Collector bật đúng receiver, port và protocol.
- [ ] Nếu qua reverse proxy, xác minh path prefix và upstream rewrite.
- [ ] Cấu hình TLS, authentication và secret theo chính sách nền tảng.
- [ ] Kiểm tra riêng traces, metrics và logs; một tín hiệu thành công không chứng minh các tín hiệu khác đã hoạt động.
- [ ] Theo dõi lỗi exporter và Collector để phát hiện mất dữ liệu hoặc ingestion delay.

Endpoint gốc giúp dùng một URL cơ sở cho nhiều tín hiệu; endpoint riêng giúp định tuyến từng tín hiệu độc lập. Với OTLP/HTTP, endpoint gốc được nối thêm route chuẩn, còn endpoint riêng phải chứa route đầy đủ và được dùng nguyên trạng. Với OTLP/gRPC, exporter dùng endpoint dịch vụ gRPC và RPC method do giao thức định nghĩa. Hiểu đúng các quy tắc này giúp cấu hình Java/Spring Boot khớp với Collector, reverse proxy và backend, tránh lỗi path, protocol mismatch và mất telemetry.
