# Chọn giao thức OTLP và đối chiếu giá trị mặc định theo cách tích hợp

Ứng dụng Java/Spring Boot có thể gửi traces, metrics và logs tới OpenTelemetry Collector bằng OpenTelemetry Protocol (OTLP). Hai transport thường dùng là **OTLP/gRPC** và **OTLP/HTTP với Protobuf**. Cả hai đều truyền dữ liệu theo mô hình OpenTelemetry, nhưng khác cổng kết nối, cách xác định endpoint, yêu cầu mạng và cấu hình ở SDK.

Việc chọn giao thức cần dựa trên cách ứng dụng khởi tạo telemetry. OpenTelemetry Java Agent và SDK autoconfigure thường dùng cấu hình OTLP chung qua các biến `OTEL_EXPORTER_OTLP_*`. Spring Boot Actuator có thể xuất metrics bằng Micrometer OTLP registry với nhóm thuộc tính `management.otlp.metrics.export.*`, có endpoint và mặc định riêng. Ứng dụng tự cấu hình SDK bằng Java code lại chọn exporter gRPC hoặc HTTP trực tiếp. Vì vậy, không nên sao chép một endpoint từ cách tích hợp này sang cách tích hợp khác mà chưa kiểm tra protocol và đường dẫn tín hiệu.

## 1. OTLP giữ nguyên mô hình dữ liệu, thay đổi cách vận chuyển

OTLP định nghĩa cách biểu diễn và truyền dữ liệu traces, metrics và logs. Dữ liệu vẫn chứa Resource, thuộc tính, timestamp, span context, metric data points hoặc log records. Transport quyết định cách gửi payload tới receiver.

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[OpenTelemetry SDK hoặc Micrometer registry]
    B --> C{Transport OTLP}
    C -->|gRPC| D[Collector OTLP gRPC receiver :4317]
    C -->|HTTP Protobuf| E[Collector OTLP HTTP receiver :4318]
    D --> F[Collector pipelines]
    E --> F
    F --> G[Traces backend]
    F --> H[Metrics backend]
    F --> I[Logs backend]
```

OTLP/gRPC và OTLP/HTTP không phải hai định dạng dữ liệu quan sát khác nhau. Chúng là hai cách vận chuyển OTLP. Collector có thể bật một hoặc cả hai receiver; ứng dụng và receiver phải thống nhất giao thức, địa chỉ, TLS và xác thực.

## 2. OTLP/gRPC

OTLP/gRPC dùng gRPC và Protobuf để gửi telemetry qua HTTP/2. Cổng mặc định thường gặp của OTLP gRPC receiver trong Collector là `4317`. Endpoint thường có dạng:

```text
http://otel-collector:4317
```

Với gRPC, endpoint là địa chỉ receiver. Không nối thêm `/v1/traces`, `/v1/metrics` hoặc `/v1/logs` vào URL như cách cấu hình HTTP. Từng loại tín hiệu được phân biệt trong nội dung request gRPC.

### Khi nào chọn gRPC?

gRPC phù hợp khi hạ tầng hỗ trợ HTTP/2 end-to-end và Collector có receiver gRPC. SDK autoconfigure của OpenTelemetry Java thường mặc định dùng gRPC; Java Agent 2.x mặc định dùng HTTP/Protobuf, nên cần đặt protocol rõ ràng nếu muốn Agent gửi qua gRPC. Một số hệ thống có thể hưởng lợi từ cơ chế truyền của gRPC, nhưng hiệu năng thực tế phụ thuộc payload, batch, mạng, proxy và backend; không nên chọn chỉ dựa trên giả định rằng gRPC luôn nhanh hơn HTTP.

Các điểm cần xác nhận:

- Load balancer, ingress hoặc service mesh cho phép HTTP/2 và gRPC tới Collector.
- Cổng `4317` được mở đúng chiều từ ứng dụng tới Collector.
- TLS, chứng thư và xác thực tương thích với gRPC receiver.
- Network proxy không chặn hoặc chuyển đổi giao thức gRPC theo cách làm hỏng request.

Nếu proxy chỉ hỗ trợ HTTP/1.1 hoặc không xử lý gRPC đúng cách, ứng dụng có thể kết nối được tới host nhưng export vẫn thất bại. Khi đó cần cấu hình lại proxy hoặc cân nhắc OTLP/HTTP.

## 3. OTLP/HTTP với Protobuf

OTLP/HTTP gửi payload Protobuf bằng HTTP POST. Cổng mặc định thường gặp của OTLP HTTP receiver trong Collector là `4318`. Mỗi tín hiệu có một đường dẫn riêng:

| Tín hiệu | Đường dẫn OTLP/HTTP |
|---|---|
| Traces | `/v1/traces` |
| Metrics | `/v1/metrics` |
| Logs | `/v1/logs` |

Ví dụ endpoint đầy đủ cho traces:

```text
http://otel-collector:4318/v1/traces
```

OTLP/HTTP Protobuf thường thuận tiện hơn khi mạng và proxy đã được thiết kế cho HTTP thông thường. Có thể định tuyến qua ingress hoặc gateway HTTP nếu chúng giữ nguyên phương thức POST, content type, body và đường dẫn cần thiết. Cần xác nhận proxy không loại bỏ header, giới hạn body quá nhỏ hoặc timeout request trước khi Collector nhận xong batch.

Không nhầm OTLP/HTTP Protobuf với JSON. Payload mặc định của giao thức HTTP trong các exporter OpenTelemetry Java được nói tới ở đây là Protobuf. Một số hệ sinh thái hoặc công cụ có thể hỗ trợ encoding khác theo phiên bản; hãy đối chiếu khả năng của exporter và receiver thực tế.

## 4. So sánh hai transport

| Tiêu chí | OTLP/gRPC | OTLP/HTTP Protobuf |
|---|---|---|
| Transport | gRPC trên HTTP/2 | HTTP POST |
| Cổng Collector thường dùng | `4317` | `4318` |
| Đường dẫn tín hiệu | Không thêm `/v1/...` vào endpoint | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Khả năng đi qua proxy HTTP phổ thông | Cần proxy hỗ trợ gRPC/HTTP2 | Thường dễ tích hợp hơn nếu proxy cho phép POST và body Protobuf |
| Cấu hình exporter Java | OTLP gRPC exporter hoặc `protocol=grpc` | OTLP HTTP exporter hoặc `protocol=http/protobuf` |
| Lưu ý chính | HTTP/2, gRPC, TLS và ingress | Đường dẫn, HTTP headers, body size và timeout |

Không có giao thức phù hợp cho mọi môi trường. Nếu mạng nội bộ đã hỗ trợ gRPC ổn định và Collector nhận gRPC, có thể giữ cấu hình gRPC. Nếu ứng dụng đi qua gateway HTTP chỉ hỗ trợ HTTP thông thường, OTLP/HTTP Protobuf thường dễ vận hành hơn. Hãy đo tải thực tế và kiểm tra độ tin cậy của đường truyền trước khi quyết định chuẩn chung cho toàn hệ thống.

## 5. Đối chiếu mặc định của Java Agent và SDK autoconfigure

OpenTelemetry Java Agent và SDK autoconfigure đọc các thuộc tính chuẩn `OTEL_EXPORTER_OTLP_*` hoặc system properties tương ứng. Giá trị mặc định phụ thuộc vào cách tích hợp và phiên bản. Theo cấu hình hiện hành của OpenTelemetry Java, SDK autoconfigure mặc định dùng `grpc`, trong khi OpenTelemetry Java Agent 2.x và OpenTelemetry Spring Boot Starter mặc định dùng `http/protobuf`. Endpoint mặc định đi theo protocol tương ứng.

| Cách tích hợp | Protocol mặc định thường gặp | Endpoint mặc định tương ứng |
|---|---|---|
| OpenTelemetry Java SDK autoconfigure | `grpc` | `http://localhost:4317` |
| OpenTelemetry Java Agent 2.x | `http/protobuf` | `http://localhost:4318` |
| OpenTelemetry Spring Boot Starter | `http/protobuf` | `http://localhost:4318` |

Các mặc định trên thuộc các cách tích hợp nêu trong bảng và có thể thay đổi theo phiên bản. Đặc biệt, không suy ra mặc định của Java Agent từ SDK autoconfigure chỉ vì agent sử dụng SDK bên dưới. Trong triển khai, nên khai báo rõ protocol và endpoint để tránh cấu hình phụ thuộc vào phiên bản hoặc cách đóng gói.

Ví dụ cấu hình Java Agent hoặc SDK autoconfigure gửi cả ba tín hiệu qua gRPC:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Để dùng OTLP/HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Khi dùng HTTP với endpoint chung, SDK áp dụng đường dẫn theo tín hiệu, ví dụ `/v1/traces`, `/v1/metrics` và `/v1/logs`. Nếu cấu hình endpoint riêng cho từng tín hiệu, giá trị endpoint riêng cần chứa đường dẫn đầy đủ theo tín hiệu.

### Endpoint chung và endpoint riêng theo tín hiệu

Có thể cấu hình một endpoint chung:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Hoặc cấu hình riêng từng tín hiệu:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

Endpoint riêng theo tín hiệu có độ ưu tiên cao hơn endpoint chung cho tín hiệu tương ứng. Với OTLP/HTTP, endpoint riêng được dùng như URL đầy đủ; không dựa vào SDK để tự nối thêm đường dẫn lần nữa. Đây là nguyên nhân thường gặp khiến URL sai thành `/v1/traces/v1/traces` hoặc gửi request tới đường dẫn gốc không được receiver chấp nhận.

Khi chỉ định endpoint chung cho HTTP, không đặt sẵn `/v1/traces` trong endpoint chung nếu SDK sẽ tự thêm đường dẫn cho từng tín hiệu. Nếu dùng endpoint riêng, hãy đặt đúng path của tín hiệu đó.

### Headers, TLS và xác thực

Một số Collector hoặc gateway yêu cầu header xác thực. Java Agent và SDK autoconfigure hỗ trợ cấu hình header OTLP chung hoặc riêng theo tín hiệu, tùy phiên bản:

```bash
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer ${OTLP_TOKEN}"
```

Giá trị trên minh họa cách truyền header; token cần được cung cấp từ secret store hoặc cơ chế quản lý bí mật của nền tảng. Không ghi token thật vào image, source code, manifest công khai hoặc log.

Với TLS, cấu hình chứng thư và xác minh máy chủ theo yêu cầu của Collector/gateway. Nếu dùng chứng thư CA riêng hoặc mutual TLS, kiểm tra các thuộc tính chứng thư được hỗ trợ bởi phiên bản exporter đang dùng. Không tắt xác minh TLS trong production để xử lý tạm lỗi chứng thư; hãy sửa trust chain, hostname hoặc cấu hình chứng thư client.

## 6. Spring Boot Actuator và Micrometer OTLP registry có cấu hình riêng

Spring Boot Actuator có thể xuất metrics qua Micrometer OTLP registry. Đây là một đường xuất metrics của Micrometer, có cấu hình riêng và không đồng nghĩa với việc toàn bộ traces, metrics, logs của OpenTelemetry SDK đều dùng cùng endpoint.

Ví dụ cấu hình Micrometer OTLP metrics exporter:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
```

Thuộc tính `management.otlp.metrics.export.url` là URL của Micrometer OTLP metrics registry. Trong các phiên bản Spring Boot/Micrometer có cấu hình này, mặc định thường gặp là `http://localhost:4318/v1/metrics`; chu kỳ export mặc định thường là một phút. Hãy kiểm tra reference documentation của đúng phiên bản Spring Boot và Micrometer đang dùng trước khi dựa vào các giá trị mặc định này.

Đường xuất Micrometer này thường dùng OTLP/HTTP và chỉ xử lý metrics. Nó không được điều khiển bởi `OTEL_EXPORTER_OTLP_PROTOCOL` theo cách của OpenTelemetry Java Agent/SDK autoconfigure. Do đó, một ứng dụng có thể có:

- Traces do Java Agent gửi qua OTLP/gRPC tới cổng `4317`.
- Metrics Micrometer do Actuator gửi qua OTLP/HTTP tới đường dẫn `/v1/metrics` ở cổng `4318`.
- Logs được chuyển qua logging appender hoặc pipeline log riêng.

Đây là kiến trúc có thể hoạt động, miễn là Collector mở cả hai receiver và các pipeline nhận đúng tín hiệu. Tuy nhiên, cần thống nhất Resource attributes và kiểm tra không có hai đường cùng xuất một metric.

Nếu muốn metrics đi qua OpenTelemetry SDK thay vì Micrometer OTLP registry, hãy chọn bridge hoặc instrumentation phù hợp và cấu hình `MeterProvider`/metric exporter. Không thêm cả hai đường cho cùng một meter nếu chưa có chủ đích rõ ràng.

## 7. Cấu hình khi tự khởi tạo OpenTelemetry Java SDK

Khi ứng dụng tự quản lý SDK bằng code, chọn lớp exporter phù hợp thay vì chỉ đổi endpoint. Ví dụ exporter traces:

```java
OtlpGrpcSpanExporter grpcExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

OtlpHttpSpanExporter httpExporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .build();
```

Đây là hai lựa chọn thay thế nhau cho một pipeline traces. Chọn một exporter và gắn nó vào `BatchSpanProcessor` của `SdkTracerProvider`. Với metrics, dùng exporter metrics cùng `MetricReader`; với logs, dùng log exporter cùng `LogRecordProcessor`. Không dùng `SpanExporter` để xuất metrics hoặc logs.

Ví dụ ghép exporter gRPC vào provider:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(grpcExporter).build())
    .setResource(resource)
    .build();
```

Nếu chọn HTTP, thay `grpcExporter` bằng `httpExporter`. Khi tự cấu hình SDK, endpoint, TLS, headers, timeout và retry cần được đặt qua builder hoặc cấu hình tương ứng của exporter. Các biến môi trường chuẩn chỉ tự động áp dụng nếu ứng dụng dùng SDK autoconfigure hoặc thành phần tích hợp có đọc chúng.

## 8. Bật receiver tương ứng trong OpenTelemetry Collector

Collector phải mở đúng transport mà ứng dụng sử dụng. Có thể bật cả gRPC và HTTP trên cùng OTLP receiver:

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
    timeout: 5s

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

Ví dụ dùng `debug` exporter để xác nhận dữ liệu đến Collector trong môi trường thử nghiệm. Khi triển khai thực tế, thay bằng exporter tới backend và cấu hình TLS/xác thực phù hợp. Endpoint `0.0.0.0` lắng nghe trên mọi interface của container; chỉ mở cổng trong phạm vi mạng cần thiết và áp dụng firewall/network policy. Nếu chỉ cần nhận kết nối cục bộ, có thể bind vào loopback.

Nếu Collector chỉ bật `grpc`, ứng dụng HTTP/protobuf sẽ không thể gửi tới receiver đó. Nếu chỉ bật `http`, exporter gRPC sẽ thất bại. Mở cả hai receiver giúp migration dễ hơn, nhưng không bắt buộc nếu toàn hệ thống đã thống nhất một giao thức.

## 9. Chọn giao thức theo môi trường triển khai

Khi quyết định chuẩn OTLP cho các dịch vụ, hãy đánh giá các yếu tố sau:

| Điều kiện | Hướng cân nhắc |
|---|---|
| Mạng nội bộ hỗ trợ HTTP/2 và gRPC ổn định | OTLP/gRPC là lựa chọn phù hợp |
| Ingress/proxy chỉ hỗ trợ HTTP thông thường | Ưu tiên kiểm tra OTLP/HTTP Protobuf |
| Backend hoặc gateway chỉ hỗ trợ một transport | Dùng transport mà receiver hỗ trợ |
| Cần định tuyến traces, metrics và logs qua các gateway khác nhau | Cấu hình endpoint riêng theo tín hiệu |
| Cần cấu hình đơn giản cho nhiều dịch vụ | Dùng endpoint chung và protocol thống nhất nếu hạ tầng cho phép |
| Dùng Micrometer OTLP metrics registry của Spring Boot | Cấu hình URL riêng của Micrometer, thường là HTTP `/v1/metrics` |

Với hệ thống nhiều dịch vụ, có thể chọn một transport thống nhất cho Java Agent/SDK và để Collector xử lý việc chuyển tiếp tới backend. Nếu một số thành phần vẫn dùng Micrometer OTLP registry, hãy ghi nhận rõ đường xuất riêng của chúng để vận hành và chẩn đoán.

## 10. Các lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `connection refused` ở cổng `4317` | Collector chưa mở gRPC receiver hoặc sai host/port | Kiểm tra receiver và network policy |
| HTTP `404` ở `/v1/traces` | Sai path hoặc receiver HTTP chưa bật | Kiểm tra URL đầy đủ và OTLP HTTP receiver |
| HTTP `415 Unsupported Media Type` | Content type hoặc payload không được receiver hỗ trợ | Xác nhận exporter dùng OTLP/HTTP Protobuf tương thích |
| gRPC `UNAVAILABLE` | Collector không nghe gRPC, proxy hoặc HTTP/2 lỗi | Kiểm tra cổng, gRPC routing và HTTP/2 |
| Chỉ traces xuất hiện | Chỉ cấu hình traces exporter hoặc pipeline metrics/logs chưa bật | Kiểm tra từng provider/reader/processor và Collector pipeline |
| HTTP gọi tới `/v1/traces/v1/traces` | Endpoint chung đã chứa path trong khi SDK tự thêm path | Dùng base endpoint hoặc endpoint riêng có full path, không trộn hai cách |
| `401` hoặc `403` | Thiếu hoặc sai header xác thực | Kiểm tra headers và credential tại secret store |
| Lỗi handshake TLS | CA, hostname, client certificate hoặc chế độ TLS không khớp | Kiểm tra trust chain và cấu hình TLS hai đầu |
| Metrics Micrometer không đi theo protocol của Java Agent | Micrometer registry có cấu hình endpoint/protocol riêng | Kiểm tra `management.otlp.metrics.export.*` |

Đừng đổi protocol chỉ vì thấy telemetry không xuất hiện. Trước tiên xác định thành phần nào đang gửi dữ liệu, exporter nào được khởi tạo, protocol thực tế và receiver nào đang lắng nghe. Một ứng dụng có thể có nhiều pipeline với endpoint khác nhau.

## 11. Quy trình xác minh OTLP từ ứng dụng tới backend

Có thể kiểm tra một lần triển khai theo trình tự sau:

1. Xác định nguồn telemetry: Java Agent, SDK autoconfigure, SDK tự cấu hình hay Micrometer OTLP registry.
2. Ghi rõ protocol, host, port và endpoint đầy đủ cho từng tín hiệu.
3. Kiểm tra Collector mở đúng receiver và đúng cổng; xác nhận pipeline traces, metrics, logs có receiver tương ứng.
4. Gửi một request thử nghiệm để tạo span, ghi một metric có giá trị dễ nhận biết và một log record nếu pipeline logs được bật.
5. Kiểm tra log exporter của ứng dụng và log/telemetry của Collector để xác nhận receiver đã nhận dữ liệu.
6. Kiểm tra backend giữ `service.name`, Resource attributes, trace context, metric attributes và log fields cần thiết.
7. Thử tình huống Collector tạm ngừng hoặc mạng chậm để quan sát timeout, retry, batch queue và dropped telemetry.
8. Khởi động lại ứng dụng và xác nhận shutdown/flush không làm mất dữ liệu đang chờ ngoài giới hạn đã chấp nhận.

Khi cần kiểm tra endpoint HTTP, có thể quan sát request path và status ở gateway hoặc Collector. Với gRPC, kiểm tra trạng thái RPC, lỗi HTTP/2 và log receiver. Việc kết nối TCP thành công chưa chứng minh OTLP payload đã được chấp nhận; cần xác nhận Collector nhận đúng tín hiệu và pipeline đã xử lý nó.

## 12. Nguyên tắc cấu hình

Chọn OTLP/gRPC khi hạ tầng hỗ trợ HTTP/2 và receiver gRPC; chọn OTLP/HTTP Protobuf khi cần tích hợp qua đường HTTP phổ thông hoặc gateway chỉ hỗ trợ HTTP. Với Java Agent và SDK autoconfigure, khai báo rõ `OTEL_EXPORTER_OTLP_PROTOCOL` cùng endpoint phù hợp. Với Micrometer OTLP registry trong Spring Boot, cấu hình `management.otlp.metrics.export.url` và chu kỳ export theo đúng phiên bản. Với SDK tự cấu hình, chọn exporter class tương ứng và gắn vào pipeline của từng tín hiệu.

Khi các giá trị mặc định được đối chiếu đúng với cách tích hợp, endpoint không bị nhầm giữa cổng gRPC và HTTP, còn Collector mở đúng receiver, traces, metrics và logs có thể được vận chuyển nhất quán tới hệ thống quan sát. Đây là điều kiện để tiếp tục kiểm tra Resource, sampling và liên kết dữ liệu trong toàn bộ ứng dụng Java/Spring Boot.
