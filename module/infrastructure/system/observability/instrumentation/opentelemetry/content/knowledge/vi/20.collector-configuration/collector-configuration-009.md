# `service.pipelines`: khai báo pipeline cho traces, metrics và logs

OpenTelemetry Collector nhận telemetry từ ứng dụng, xử lý dữ liệu và chuyển tiếp tới backend. Phần `service.pipelines` xác định những thành phần nào thực sự được ghép với nhau cho từng tín hiệu. Một pipeline thường gồm receiver để nhận dữ liệu, danh sách processor để xử lý theo thứ tự và exporter để gửi kết quả ra ngoài.

Với ứng dụng Java/Spring Boot, SDK hoặc Java Agent thường gửi OTLP tới Collector qua gRPC hoặc HTTP Protobuf. Collector có thể dùng cùng một OTLP receiver để nhận traces, metrics và logs, sau đó đưa từng loại dữ liệu vào pipeline tương ứng. Cấu hình pipeline rõ ràng giúp kiểm soát đường đi của telemetry, tránh bỏ sót tín hiệu, tránh gửi trùng và dễ xác định lỗi ở từng chặng.

## 1. Pipeline là gì?

Pipeline là một đường xử lý telemetry cho một loại tín hiệu. Trong Collector, ba loại pipeline chính là:

- `traces`: xử lý span và trace data.
- `metrics`: xử lý metric data point.
- `logs`: xử lý log records.

Một pipeline có ba nhóm thành phần:

1. **Receivers** nhận dữ liệu từ OTLP, Prometheus scrape, file hoặc nguồn khác.
2. **Processors** biến đổi, lọc, giới hạn hoặc gom dữ liệu trước khi xuất.
3. **Exporters** gửi dữ liệu tới backend, gateway hoặc một đích tiếp theo.

```mermaid
flowchart LR
    A[Application Java / Spring Boot] -->|OTLP| B[Receiver]
    B --> C[Processor 1]
    C --> D[Processor 2]
    D --> E[Exporter]
    E --> F[Telemetry backend]
```

Thứ tự receiver, processor và exporter trong một pipeline thể hiện luồng xử lý. Receiver tiếp nhận dữ liệu; các processor chạy theo thứ tự khai báo; exporter nhận dữ liệu sau khi hoàn tất các processor.

## 2. Cấu trúc `service.pipelines`

Collector khai báo cấu hình component ở các mục cấp cao nhất như `receivers`, `processors`, `exporters` và `connectors`. Phần `service.pipelines` tham chiếu các component đó để kích hoạt và ghép chúng thành pipeline.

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

Trong ví dụ, cùng một receiver `otlp` nhận cả ba tín hiệu. Mỗi pipeline khai báo loại tín hiệu mà nó xử lý, dùng processor `batch` và gửi tới exporter `debug`. Đây là cấu hình kiểm tra để quan sát dữ liệu trong log Collector; `debug` không phải backend lưu trữ production.

### Ba điểm cần phân biệt

- Khai báo `receivers.otlp` tạo cấu hình component, nhưng chưa đủ để component hoạt động.
- Tham chiếu `otlp` trong `service.pipelines` đưa receiver vào một pipeline đang chạy.
- Một component có thể được tham chiếu trong nhiều pipeline nếu component hỗ trợ loại tín hiệu đó.

Tương tự, khai báo `processors.batch` hoặc `exporters.debug` ở cấp cao nhất không tự kích hoạt chúng. Chúng chỉ tham gia pipeline khi được liệt kê trong `service.pipelines`.

## 3. Component ID và tên pipeline

Collector nhận diện component bằng ID có dạng `type` hoặc `type/name`. Phần trước dấu `/` là loại component; phần sau là tên instance tùy chọn.

| ID | Ý nghĩa |
|---|---|
| `otlp` | OTLP receiver không đặt tên riêng |
| `otlp/backend` | OTLP exporter có tên instance `backend` |
| `otlp/archive` | Một OTLP exporter khác, có cấu hình riêng |
| `batch` | Batch processor mặc định |
| `batch/metrics` | Batch processor có tên instance `metrics` |

Tên pipeline thường là `traces`, `metrics`, `logs`; có thể đặt tên riêng sau dấu `/`, ví dụ `traces/critical` hoặc `metrics/archive`. Phần đầu của tên pipeline xác định loại tín hiệu. Component ID được tham chiếu trong pipeline phải khớp chính xác với ID đã khai báo ở phần cấu hình component.

Ví dụ:

```yaml
processors:
  batch/default:
    timeout: 5s
  batch/fast:
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch/default]
      exporters: [otlp/backend]
    metrics/fast:
      receivers: [otlp]
      processors: [batch/fast]
      exporters: [otlp/backend]
```

Các ID chỉ là ví dụ minh họa. Receiver `otlp` và exporter `otlp/backend` phải được khai báo ở phần tương ứng của cấu hình hoàn chỉnh. Đặt tên rõ ràng giúp đọc cấu hình dễ hơn khi một Collector có nhiều pipeline hoặc nhiều đích xuất.

## 4. Pipeline traces

Pipeline `traces` xử lý span data do ứng dụng gửi. Với Java/Spring Boot, nguồn phổ biến là OpenTelemetry Java Agent, Spring Boot starter hoặc SDK tự cấu hình gửi OTLP tới receiver của Collector.

Một pipeline traces thường cần:

- Receiver hỗ trợ traces, thường là `otlp`.
- Processor giới hạn tài nguyên, chuẩn hóa Resource/attributes, lọc dữ liệu hoặc áp dụng chính sách sampling nếu cần.
- Batch processor để gom span trước khi gửi.
- Exporter tới trace backend hoặc gateway.

Ví dụ pipeline traces gửi tới backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp/traces_backend:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend]
```

`insecure: true` chỉ phù hợp với môi trường thử nghiệm có kiểm soát. Production cần TLS và xác thực theo yêu cầu của backend. Nếu backend nhận OTLP qua HTTP Protobuf, dùng exporter/protocol và endpoint tương ứng thay vì giữ cấu hình gRPC này.

## 5. Pipeline metrics

Pipeline `metrics` xử lý các metric data point như Sum, Gauge, Histogram và ExponentialHistogram. Dữ liệu thường được SDK tổng hợp trước khi Collector nhận; Collector có thể bổ sung Resource, đổi attributes, lọc metric hoặc chuyển tiếp sang backend.

Ví dụ dùng receiver OTLP, giới hạn bộ nhớ, batch processor và exporter riêng:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 10s

exporters:
  otlp/metrics_backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics_backend]
```

Không áp dụng cùng một cách diễn giải cho mọi metric. Cần bảo đảm backend hiểu đúng temporality, monotonicity, unit và loại histogram. Nếu Collector có processor chuyển đổi metric, kiểm tra count, sum, bucket và attributes trước/sau chuyển đổi.

## 6. Pipeline logs

Pipeline `logs` xử lý log records theo OpenTelemetry data model. Nguồn có thể là ứng dụng gửi OTLP trực tiếp, logging bridge/appender hoặc receiver đọc log từ file/container. Khi dùng OTLP receiver, log record có thể đi chung receiver với traces và metrics nhưng được chuyển vào pipeline `logs`.

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp/logs_backend:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs_backend]
```

Pipeline logs chỉ xử lý log records đã được receiver cung cấp. Nó không tự đọc mọi file log hoặc stdout. Nếu nguồn là file/container, cần receiver phù hợp và quyền truy cập nguồn log. Nếu ứng dụng chỉ thêm `trace_id` vào MDC nhưng không xuất log record qua OTLP hoặc receiver log, pipeline `logs` sẽ không tự tạo record đó.

## 7. Một cấu hình hoàn chỉnh cho cả ba tín hiệu

Một Collector có thể dùng một OTLP receiver và một bộ processor chung cho traces, metrics, logs. Các exporter có thể dùng chung một OTLP gateway hoặc tách theo tín hiệu.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug]
```

Trong ví dụ, mỗi pipeline có cùng receiver, processor và exporter. `debug` giúp quan sát dữ liệu trong lúc thử nghiệm; khi chạy production thường bỏ exporter này hoặc chỉ dùng trong thời gian điều tra. Cấu hình exporter backend cần được thay bằng endpoint, TLS và authentication thực tế.

## 8. Thứ tự processor có ý nghĩa

Processors chạy theo thứ tự trong danh sách `processors`. Thứ tự này có thể thay đổi kết quả và chi phí xử lý.

Một quy tắc thường dùng:

1. Đặt `memory_limiter` sớm để giảm áp lực bộ nhớ khi Collector bị quá tải.
2. Đặt processor cần chuẩn hóa Resource hoặc attributes trước các bước cần dùng những giá trị đó.
3. Đặt processor filter/transform theo đúng logic dữ liệu cần giữ hoặc loại bỏ.
4. Đặt `batch` gần cuối để gom dữ liệu sau các bước biến đổi.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
  batch:
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlp/backend]
```

Ví dụ trên minh họa việc xóa một attribute nhạy cảm trước khi export. Trong cấu hình hoàn chỉnh, phải khai báo receiver và exporter được tham chiếu. Kiểm tra processor và cú pháp của distribution Collector đang dùng; component hoặc option có thể khác theo phiên bản.

Không đặt batch trước một processor cần quan sát hoặc lọc từng record nếu hành vi của processor đó yêu cầu dữ liệu trước batching. Hãy đọc mô tả component và kiểm thử thứ tự bằng dữ liệu mẫu.

## 9. Một receiver và exporter có thể dùng ở nhiều pipeline

Một receiver hỗ trợ nhiều tín hiệu có thể được tham chiếu trong các pipeline tương ứng. OTLP receiver là ví dụ phổ biến: cùng endpoint có thể nhận traces, metrics và logs, còn Collector phân loại dữ liệu theo signal pipeline.

Một exporter hỗ trợ nhiều tín hiệu cũng có thể được tham chiếu trong nhiều pipeline. Ví dụ `otlp/backend` có thể nhận dữ liệu từ cả ba pipeline và gửi tới cùng một gateway. Nếu backend traces, metrics và logs là các hệ thống khác nhau, khai báo các exporter riêng như `otlp/traces_backend`, `otlp/metrics_backend` và `otlp/logs_backend`.

Khi tái sử dụng component, kiểm tra:

- Component có hỗ trợ loại tín hiệu của pipeline không.
- Component ID trong danh sách có khớp cấu hình cấp cao nhất không.
- Endpoint và protocol của exporter đích có phù hợp với tín hiệu không.
- Processor có thể dùng lại cấu hình đó mà không làm sai semantics của signal khác không.
- Resource và attributes được chuẩn hóa nhất quán hay cần chính sách riêng theo tín hiệu.

Không giả định một processor bất kỳ hỗ trợ cả ba tín hiệu. Mỗi component có phạm vi signal được tài liệu hóa; pipeline phải tham chiếu đúng loại.

## 10. Một pipeline có thể gửi tới nhiều exporter

Danh sách `exporters` có thể chứa nhiều exporter. Đây là fan-out: cùng dữ liệu sau processors được gửi tới nhiều đích.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
```

Fan-out phù hợp khi cần gửi một bản tới backend truy vấn và một bản tới kho lưu trữ dài hạn. Mỗi exporter phải được khai báo ở phần `exporters` với cấu hình endpoint và xác thực riêng.

Fan-out cũng làm tăng băng thông và tải xử lý. Nếu một exporter chậm hoặc lỗi, cần hiểu hành vi retry, timeout và backpressure của pipeline cũng như từng exporter. Không thêm exporter debug vào production lâu dài nếu log dữ liệu có thể chứa thông tin nhạy cảm hoặc gây tăng chi phí.

## 11. Nhiều pipeline cùng một tín hiệu

Collector cho phép khai báo nhiều pipeline cùng signal bằng tên riêng, ví dụ `traces/critical` và `traces/archive`. Điều này hữu ích khi cùng một nguồn dữ liệu cần các chính sách xử lý hoặc đích xuất khác nhau.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch/primary:
    timeout: 2s
  batch/archive:
    timeout: 10s

exporters:
  otlp/primary:
    endpoint: traces-primary:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [batch/primary]
      exporters: [otlp/primary]
    traces/archive:
      receivers: [otlp]
      processors: [batch/archive]
      exporters: [otlp/archive]
```

Khi một receiver được dùng trong hai pipeline, dữ liệu có thể được đưa vào cả hai đường. Đây là fan-out có chủ đích, nhưng backend sẽ nhận hai bản theo hai mục tiêu lưu trữ. Nếu cả hai pipeline cùng export vào một backend và cùng tenant mà không có phân biệt, trace có thể bị nhân đôi.

Nhiều pipeline cùng signal cũng có thể cần processor riêng. Không giả định hai pipeline dùng cùng tên processor thì chia sẻ trạng thái hoặc cấu hình; mỗi pipeline có chuỗi xử lý của nó. Đặt tên component riêng để thể hiện mục đích và tránh nhầm cấu hình.

## 12. Pipeline và connector

Connector là loại component đặc biệt nối hai pipeline. Nó hoạt động như exporter ở pipeline nguồn và receiver ở pipeline đích. Ví dụ, một connector có thể tạo metric từ trace data rồi đưa kết quả vào metrics pipeline.

Khái niệm luồng:

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[Span processor]
    C --> D[Connector]
    D --> E[Metrics pipeline receiver]
    E --> F[Metric processor]
    F --> G[Metrics exporter]
```

Connector phải được khai báo trong mục `connectors` và tham chiếu ở cả hai phía pipeline theo đúng loại signal mà connector hỗ trợ. Không phải connector nào cũng nhận mọi signal hoặc tạo cùng loại dữ liệu; cần kiểm tra component cụ thể và phiên bản Collector. Nếu chỉ cần chuyển tiếp traces/metrics/logs tới backend, receiver–processor–exporter thông thường là đủ.

## 13. `service.extensions` không phải pipeline

Extensions cung cấp chức năng hỗ trợ cho Collector, chẳng hạn health check, pprof hoặc zPages. Chúng được khai báo ở phần `extensions` cấp cao nhất và bật trong `service.extensions`, không nằm trong danh sách receiver/processors/exporters của pipeline.

Ví dụ:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
```

Extension không thay thế pipeline. Một Collector có health check endpoint vẫn cần `service.pipelines` để nhận và xử lý telemetry. Ngược lại, pipeline hoạt động không có nghĩa health check extension đã được bật.

## 14. Lỗi cấu hình pipeline thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector khởi động nhưng không nhận telemetry | Receiver được khai báo nhưng không tham chiếu trong pipeline | Kiểm tra `service.pipelines.*.receivers` |
| Pipeline không khởi tạo | Component ID sai hoặc component chưa được khai báo | So khớp ID ở top-level và pipeline |
| Traces có nhưng metrics/logs mất | Chỉ khai báo pipeline traces hoặc receiver không hỗ trợ tín hiệu | Kiểm tra từng signal pipeline và receiver capability |
| Exporter không được dùng | Chỉ khai báo exporter, chưa thêm vào pipeline | Kiểm tra `service.pipelines.*.exporters` |
| Processor không chạy | Không được liệt kê hoặc nằm sai thứ tự | Kiểm tra `processors` list và thứ tự xử lý |
| Dữ liệu xuất hai lần | Cùng receiver được fan-out vào nhiều pipeline hoặc nhiều exporter cùng đích | Lập sơ đồ routing và kiểm tra backend/tenant |
| Pipeline nhận sai signal | Tên pipeline không đúng loại hoặc component không hỗ trợ signal | Kiểm tra tên `traces`, `metrics`, `logs` và component docs |
| Collector báo component không tồn tại | Binary distribution không đóng gói component hoặc sai tên | Kiểm tra distribution và component ID |
| Backend không nhận dữ liệu | Endpoint, TLS, authentication hoặc network sai | Kiểm tra exporter logs và kết nối từ Collector |
| Collector quá tải | Batch/queue, memory limit hoặc số pipeline không phù hợp | Theo dõi memory, queue, export latency và dropped data |

## 15. Kiểm tra cấu hình trước khi triển khai

Trước khi restart Collector, kiểm tra cấu hình theo từng lớp:

1. Component được khai báo ở top-level đúng loại: receiver, processor, exporter, connector hoặc extension.
2. Component ID được tham chiếu chính xác trong pipeline.
3. Mỗi pipeline có tên signal hợp lệ: `traces`, `metrics` hoặc `logs`, có thể kèm tên riêng.
4. Receiver hỗ trợ signal của pipeline.
5. Processor hỗ trợ signal và được đặt theo đúng thứ tự.
6. Exporter hỗ trợ signal và có endpoint/protocol hợp lệ.
7. Pipeline được kích hoạt dưới `service.pipelines`.
8. Extensions cần thiết được bật riêng dưới `service.extensions`.
9. Không có fan-out ngoài ý muốn tới cùng backend.
10. Resource, attributes, sampling, temporality và bảo mật phù hợp với chính sách của hệ thống.

Dùng lệnh validate của đúng binary Collector đang triển khai, ví dụ:

```bash
otelcol validate --config=/etc/otelcol/config.yaml
```

Nếu dùng bản phân phối contrib, thay `otelcol` bằng tên binary tương ứng. Lệnh validate kiểm tra cấu trúc và khả năng khởi tạo component theo binary đó; nó không chứng minh endpoint backend có thể truy cập hoặc dữ liệu thực tế được truy vấn đúng.

Sau khi cấu hình hợp lệ, chạy Collector trong môi trường staging và gửi một request thử nghiệm từ ứng dụng Java/Spring Boot. Kiểm tra log Collector, debug exporter hoặc backend để xác nhận từng signal đi đúng pipeline. Chỉ triển khai production sau khi xác minh cả đường nhận lẫn đường xuất.

## 16. Ví dụ kết nối với ứng dụng Java/Spring Boot

Giả sử ứng dụng gửi cả ba tín hiệu qua OTLP HTTP Protobuf tới Collector:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Collector bật HTTP receiver và tham chiếu receiver trong cả ba pipeline:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Ứng dụng gửi HTTP Protobuf tới cổng `4318`; Collector chuyển tiếp tới backend qua OTLP gRPC cổng `4317`. Hai đầu có thể dùng protocol khác nhau. Trong production, cấu hình TLS và authentication cho exporter backend; `insecure: true` ở đây chỉ nhằm minh họa môi trường thử nghiệm.

Nếu ứng dụng chỉ bật traces exporter, pipeline metrics/logs vẫn không tự có dữ liệu. Cần bật instrumentation và exporter tương ứng ở ứng dụng, đồng thời kiểm tra pipeline phía Collector.

## 17. Checklist thiết kế `service.pipelines`

- [ ] Đã xác định nguồn dữ liệu của traces, metrics và logs.
- [ ] Mỗi component được khai báo ở top-level và tham chiếu trong service.
- [ ] Có pipeline riêng cho từng signal cần nhận.
- [ ] Tên pipeline khớp signal và component ID.
- [ ] Receiver hỗ trợ signal được khai báo.
- [ ] Processor đúng loại và đúng thứ tự.
- [ ] Batch được đặt sau các bước filter/transform cần thiết.
- [ ] Exporter có endpoint, protocol, TLS và authentication phù hợp.
- [ ] Fan-out và nhiều pipeline cùng signal là có chủ đích.
- [ ] Connector, nếu có, được nối đúng ở pipeline nguồn và đích.
- [ ] Extension được bật riêng trong `service.extensions`.
- [ ] Cấu hình đã validate bằng đúng Collector distribution.
- [ ] Đã gửi dữ liệu thử và xác minh ở Collector/backend cho từng signal.
- [ ] Có theo dõi export failure, queue pressure, memory và dropped telemetry.

## 18. Nguyên tắc thiết kế

`service.pipelines` là nơi kích hoạt và ghép receiver, processors, exporters cho từng signal. Pipeline traces xử lý span data; metrics xử lý metric data point; logs xử lý log records. Component phải được khai báo ở phần cấu hình tương ứng và tham chiếu bằng đúng ID trong pipeline. Processor chạy theo thứ tự liệt kê; exporter nhận dữ liệu sau các bước xử lý.

Với Java/Spring Boot, một OTLP receiver có thể nhận cả ba tín hiệu, nhưng Collector vẫn cần pipeline tương ứng và ứng dụng phải thực sự gửi từng tín hiệu. Chỉ tạo nhiều pipeline, fan-out hoặc connector khi có mục tiêu routing rõ ràng; kiểm tra component support, duplicate paths, endpoint và thứ tự processor. Validate cấu hình bằng đúng binary, rồi gửi dữ liệu thử qua từng signal để xác nhận đường đi end-to-end trước khi triển khai production.
