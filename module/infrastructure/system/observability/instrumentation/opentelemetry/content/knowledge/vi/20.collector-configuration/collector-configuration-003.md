# Cấu trúc YAML: receivers, processors, exporters, connectors và extensions

OpenTelemetry Collector được cấu hình bằng YAML để mô tả các thành phần tiếp nhận, xử lý và chuyển tiếp telemetry. Cấu hình có hai phần chính: khai báo component ở cấp cao nhất và lắp ghép chúng thành các pipeline trong `service`. Với traces, metrics và logs, pipeline xác định dữ liệu đi vào từ đâu, đi qua processor nào, rồi được gửi đến exporter nào. Connector nối các pipeline với nhau; extension bổ sung chức năng vận hành cho Collector.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot thường gửi telemetry qua OTLP đến Collector. Bài này giải thích cấu trúc YAML, định danh component, cách khai báo và kích hoạt receivers/processors/exporters/connectors/extensions, cách đọc luồng dữ liệu trong `service.pipelines`, cùng ví dụ cấu hình đa tín hiệu và quy trình kiểm tra.

## 1. Mô hình cấu hình của Collector

Một file cấu hình Collector thường có các nhóm ở cấp cao nhất:

| Nhóm | Vai trò | Ví dụ component |
|---|---|---|
| `receivers` | Nhận telemetry từ ứng dụng hoặc hệ thống khác | `otlp`, `prometheus`, `filelog` |
| `processors` | Biến đổi, lọc, làm giàu hoặc điều tiết telemetry | `memory_limiter`, `batch`, `attributes`, `resource` |
| `exporters` | Gửi telemetry đến backend hoặc hệ thống đích | `otlp`, `otlphttp`, `debug`, `prometheus` |
| `connectors` | Nối pipeline, nhận dữ liệu từ pipeline này và phát dữ liệu sang pipeline khác | `spanmetrics`, `servicegraph`, `forward` |
| `extensions` | Bổ sung chức năng vận hành ngoài luồng tín hiệu chính | `health_check`, `pprof`, `zpages`, `file_storage` |
| `service` | Kích hoạt component và khai báo pipeline thực thi | `service.pipelines`, `service.extensions` |

Các nhóm này là những khối khai báo, không phải các bước tự động chạy theo thứ tự xuất hiện trong file. `service` mới là nơi chỉ ra component nào được sử dụng và cách chúng được nối với nhau.

```mermaid
flowchart TD
    A[OTLP applications / Prometheus targets] --> B[Receivers]
    B --> C[Processors in configured order]
    C --> D[Exporters]
    C --> E[Connectors]
    E --> F[Another signal pipeline]
    F --> G[Processors]
    G --> H[Exporters]
    I[Extensions] -. operational capabilities .-> J[Collector service]
    K[service.pipelines] --> B
    K --> C
    K --> D
    K --> E
```

## 2. Định danh component: type và name

Mỗi component được khai báo bằng loại component và có thể có thêm tên tùy chỉnh. Cú pháp tham chiếu thường có dạng:

```text
<component-type>/<component-name>
```

Ví dụ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

  otlp/edge:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14317
```

Trong ví dụ, `otlp` và `otlp/edge` là hai instance của cùng loại receiver nhưng có cấu hình riêng. Pipeline tham chiếu đúng ID component, ví dụ `receivers: [otlp]` hoặc `receivers: [otlp/edge]`.

Một component type có thể có nhiều instance với tên khác nhau để nhận từ nhiều nguồn, dùng endpoint khác nhau hoặc áp dụng chính sách riêng. Tên sau dấu `/` là định danh cấu hình, không phải tên plugin mới. Component type vẫn phải có trong distribution Collector đang chạy.

Không dùng cùng một ID cho hai component type khác nhau. Khi đổi tên ID, phải cập nhật mọi tham chiếu trong `service.pipelines` hoặc `service.extensions`.

## 3. Receivers: điểm vào của telemetry

Receiver nhận dữ liệu từ ứng dụng hoặc hệ thống bên ngoài. Một số receiver thường gặp:

- `otlp`: nhận traces, metrics và logs qua OTLP/gRPC hoặc OTLP/HTTP.
- `prometheus`: scrape metrics endpoint theo cấu hình Prometheus.
- `filelog`: đọc logs từ file, thường có trong Collector Contrib hoặc distribution tùy chỉnh.
- `hostmetrics`: thu thập metrics từ máy host, tùy distribution.

Ví dụ receiver OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Receiver này bật cả hai giao thức. Exporter của ứng dụng phải dùng đúng protocol và cổng. Địa chỉ `0.0.0.0` là địa chỉ bind listener bên trong Collector, không phải địa chỉ mà ứng dụng dùng để kết nối.

Một receiver có thể được tham chiếu trong nhiều pipeline. Ví dụ, `otlp` có thể nhận cả traces, metrics và logs; mỗi signal sẽ được đưa vào pipeline tương ứng nếu pipeline đó tham chiếu receiver.

## 4. Processors: xử lý dữ liệu trên đường đi

Processor nhận telemetry từ receiver hoặc connector, thực hiện thao tác rồi chuyển dữ liệu đến component tiếp theo. Processor được khai báo ở cấp cao nhất và được gắn vào pipeline theo thứ tự trong danh sách `processors`.

Một số processor phổ biến:

| Processor | Mục đích |
|---|---|
| `memory_limiter` | Giới hạn bộ nhớ và giảm nguy cơ Collector bị quá tải |
| `batch` | Gom telemetry thành batch trước khi export |
| `attributes` | Thêm, cập nhật, xóa hoặc hash record attributes |
| `resource` | Thay đổi Resource attributes |
| `filter` | Loại bỏ telemetry theo điều kiện |
| `transform` | Biến đổi telemetry bằng các câu lệnh OTTL |

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  batch:
    timeout: 5s
    send_batch_size: 1024

  resource/add-environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
```

Processor `resource/add-environment` có ID đầy đủ là `resource/add-environment`; pipeline cần tham chiếu đúng ID đó. Processor không được kích hoạt chỉ vì đã khai báo trong YAML.

### 4.1. Thứ tự processor ảnh hưởng kết quả

Trong pipeline, processor chạy theo thứ tự liệt kê. Ví dụ:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/add-environment, batch]
      exporters: [otlp/backend]
```

Dữ liệu đi qua `memory_limiter`, sau đó được bổ sung Resource attribute, cuối cùng được gom batch trước khi export. Nếu đổi thứ tự, batch có thể được tạo trước khi dữ liệu được biến đổi; điều đó có thể làm thay đổi hiệu quả hoặc semantics xử lý.

Một quy tắc triển khai thường dùng là đặt `memory_limiter` sớm trong pipeline, áp dụng các processor lọc/làm giàu theo nhu cầu, rồi đặt `batch` gần exporter. Tuy nhiên, thứ tự cuối cùng cần phù hợp với chức năng từng processor và yêu cầu dữ liệu.

## 5. Exporters: điểm ra của telemetry

Exporter gửi dữ liệu đã qua pipeline đến backend hoặc expose dữ liệu cho một hệ thống thu thập khác. Một số loại thường gặp:

- `otlp`: gửi OTLP/gRPC đến backend hoặc Collector khác.
- `otlphttp`: gửi OTLP/HTTP protobuf.
- `debug`: ghi telemetry ra log để kiểm tra trong môi trường phát triển.
- `prometheus`: expose metrics endpoint để Prometheus scrape.

Ví dụ exporter OTLP/gRPC:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false
```

`insecure: false` yêu cầu kết nối TLS theo cấu hình exporter. Production cần CA/trust chain và authentication phù hợp với backend. Nếu backend là endpoint nội bộ thử nghiệm không có TLS, chỉ dùng cấu hình plaintext trong môi trường tin cậy và giới hạn network access.

Một pipeline có thể gửi đến nhiều exporters, ví dụ vừa gửi backend vừa dùng `debug` trong môi trường kiểm thử. Khi đó cùng telemetry được fan-out đến các exporter được khai báo; không bật debug exporter với payload nhạy cảm trong production.

## 6. Connectors: nối hai pipeline

Connector là component có thể nhận telemetry từ một pipeline như một exporter, thực hiện chức năng riêng, rồi phát dữ liệu sang pipeline khác như một receiver. Connector thường có hai vai trò:

- Được liệt kê trong `exporters` của pipeline nguồn.
- Được liệt kê trong `receivers` của pipeline đích.

Nhờ vậy, connector có thể chuyển đổi một signal thành signal khác hoặc nối các pipeline mà không cần gửi dữ liệu ra một backend trung gian.

### 6.1. Ví dụ spanmetrics connector

`spanmetrics` connector nhận spans từ traces pipeline và tạo metrics tổng hợp như số lượng spans và độ trễ. Những metrics này được đưa vào metrics pipeline để export.

```yaml
connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 50ms, 100ms, 500ms, 1s]
    dimensions:
      - name: http.request.method
      - name: http.route
    metrics_flush_interval: 15s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, spanmetrics]

    metrics:
      receivers: [otlp, spanmetrics]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Trong cấu hình này:

1. Traces từ receiver `otlp` đi qua processors của traces pipeline.
2. Dữ liệu được gửi đến backend traces qua `otlp/backend` và đồng thời đến `spanmetrics` connector.
3. Connector tạo metrics từ spans.
4. Metrics được đưa vào metrics pipeline qua receiver `spanmetrics`.
5. Metrics đi qua processors của metrics pipeline rồi được export đến backend.

`spanmetrics` có trong các distribution chứa component tương ứng, thường là Collector Contrib hoặc bản build tùy chỉnh. Kiểm tra component availability và schema theo phiên bản Collector đang dùng. Dimension của spanmetrics cần có cardinality được kiểm soát; tránh thêm ID duy nhất như user ID hoặc order ID.

### 6.2. Không nhầm connector với exporter thông thường

Exporter thông thường gửi dữ liệu ra một đích. Connector nối luồng dữ liệu giữa pipeline trong Collector. Do đó, khi đọc cấu hình connector, phải tìm cả hai tham chiếu: nơi nó xuất dữ liệu và nơi nó nhận dữ liệu. Nếu chỉ tham chiếu ở một phía, chức năng nối pipeline có thể không hoạt động như mong muốn.

## 7. Extensions: chức năng vận hành của Collector

Extension bổ sung chức năng cho Collector nhưng không phải một bước xử lý telemetry trong pipeline signal. Một số extension thường gặp:

| Extension | Chức năng |
|---|---|
| `health_check` | Expose endpoint kiểm tra tình trạng Collector |
| `pprof` | Cung cấp endpoint profiling để chẩn đoán hiệu năng |
| `zpages` | Expose trang chẩn đoán nội bộ của Collector |
| `file_storage` | Lưu trạng thái bền vững, ví dụ exporter sending queue hoặc receiver checkpoint khi component hỗ trợ |

Khai báo extension ở cấp cao nhất chưa đủ để kích hoạt. Cần thêm ID vào `service.extensions`:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

  pprof:
    endpoint: 127.0.0.1:1777

  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [health_check, pprof, zpages]
```

Endpoint `health_check` có thể được probe bởi nền tảng điều phối. `pprof` và `zpages` chứa thông tin chẩn đoán nội bộ, nên giới hạn truy cập ở loopback hoặc mạng quản trị được bảo vệ. Không expose các endpoint này công khai nếu không có lớp bảo vệ phù hợp.

### 7.1. File storage extension

`file_storage` cung cấp storage extension để một số component lưu trạng thái qua restart. Ví dụ exporter có thể dùng persistent sending queue nếu exporter và phiên bản hỗ trợ:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage

service:
  extensions: [file_storage]
```

Thư mục cần tồn tại hoặc được tạo theo quyền của tiến trình Collector, có dung lượng phù hợp và được mount vào persistent volume nếu cần giữ trạng thái qua việc thay thế container/pod. Persistent queue giảm nguy cơ mất dữ liệu khi backend tạm thời gián đoạn, nhưng không bảo đảm lưu trữ vô hạn hoặc loại bỏ mọi khả năng mất dữ liệu.

## 8. `service.pipelines`: nơi lắp ghép các component

Mỗi pipeline được khai báo theo signal và có thể có tên tùy chỉnh. Các signal chuẩn gồm `traces`, `metrics` và `logs`.

```yaml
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

Ở đây, cùng một receiver và exporter được dùng cho cả ba signals, nhưng mỗi pipeline có chuỗi xử lý riêng. Không có nghĩa traces, metrics và logs được trộn thành một loại dữ liệu; Collector vẫn giữ signal type tương ứng.

Pipeline có thể có tên riêng, ví dụ `traces/ingest` hoặc `metrics/derived`. Khi tham chiếu, tên pipeline phải duy nhất trong nhóm signal và component IDs phải tồn tại.

### 8.1. Pipeline fan-out

Một pipeline có thể tham chiếu nhiều exporters. Dữ liệu sau processors được gửi đến từng exporter đã khai báo. Một receiver cũng có thể được tham chiếu bởi nhiều pipeline. Điều này hữu ích khi cần tách xử lý theo signal hoặc gửi một nguồn đến nhiều đích, nhưng cần cân nhắc duplicate ingestion và chi phí xử lý.

Nếu hai pipeline cùng export đến một backend và dữ liệu đầu vào chồng lấn, backend có thể nhận bản sao. Hãy vẽ data flow trước khi thêm pipeline hoặc exporter mới.

## 9. Cấu hình mẫu hoàn chỉnh cho traces, metrics và logs

Ví dụ dưới đây ghép OTLP receiver, processor chung, exporter OTLP, spanmetrics connector và các extensions vận hành:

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
    limit_mib: 1024
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false

  debug:
    verbosity: basic

connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s]
    metrics_flush_interval: 15s

extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check, pprof]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, spanmetrics]

    metrics:
      receivers: [otlp, spanmetrics]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đây là ví dụ kiến trúc, không phải cấu hình production có thể áp dụng nguyên trạng. Cần xác nhận Collector distribution có `spanmetrics`, `debug` và các extensions đã khai báo; cấu hình chứng thư cho OTLP backend; giới hạn quyền truy cập endpoint health/profiling; điều chỉnh memory, batch và histogram buckets theo tải. `debug` exporter không được gắn vào production pipeline nếu nó có thể làm lộ dữ liệu telemetry.

## 10. Environment variables và quản lý cấu hình

Collector hỗ trợ thay thế giá trị cấu hình bằng biến môi trường theo cú pháp được phiên bản hỗ trợ, ví dụ:

```yaml
exporters:
  otlp/backend:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
```

Giá trị biến cần có trong môi trường chạy Collector. Nếu thiếu biến hoặc giá trị không hợp lệ, Collector có thể không khởi động hoặc exporter không kết nối được. Không đưa token, password hoặc private key trực tiếp vào file YAML đã commit; dùng secret manager hoặc cơ chế secret injection của nền tảng.

Nên tách cấu hình theo môi trường bằng file/config map hoặc cơ chế quản lý cấu hình của nền tảng. Giữ component IDs và pipeline graph nhất quán nếu có thể, chỉ thay endpoint, credentials, resource policy và giới hạn phù hợp từng môi trường.

## 11. Phân biệt khai báo component và kích hoạt component

Một lỗi phổ biến là khai báo component nhưng quên tham chiếu nó trong `service`.

| Khai báo | Tham chiếu kích hoạt |
|---|---|
| `receivers.otlp` | `receivers: [otlp]` trong một hoặc nhiều pipeline |
| `processors.batch` | `processors: [batch]` trong pipeline |
| `exporters.otlp/backend` | `exporters: [otlp/backend]` trong pipeline |
| `connectors.spanmetrics` | Có mặt trong exporters của pipeline nguồn và receivers của pipeline đích |
| `extensions.health_check` | `service.extensions: [health_check]` |

Component khai báo nhưng không được tham chiếu sẽ không tham gia luồng xử lý. Khi một component ID được đổi tên, phải cập nhật toàn bộ chỗ tham chiếu tương ứng.

## 12. Các lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector không khởi động | YAML sai indent, sai key hoặc component không có trong distribution | Chạy validate với đúng binary và đọc lỗi startup |
| Receiver chạy nhưng không nhận telemetry | Chưa gắn receiver vào pipeline hoặc bind sai địa chỉ/cổng | Kiểm tra `service.pipelines` và listener |
| Processor không có tác dụng | Đã khai báo nhưng chưa tham chiếu trong pipeline | Kiểm tra đúng component ID trong `processors` |
| Exporter không gửi dữ liệu | Exporter không nằm trong pipeline hoặc endpoint/TLS sai | Kiểm tra `exporters` và Collector logs |
| Connector không tạo metrics | Thiếu tham chiếu ở một trong hai phía pipeline | Kiểm tra exporter pipeline traces và receiver pipeline metrics |
| Extension không hoạt động | Chưa thêm vào `service.extensions` | Kiểm tra danh sách extension được bật |
| Component ID không tìm thấy | Tham chiếu sai tên hoặc sai loại | Đối chiếu ID ở top-level và pipeline |
| Collector quá tải bộ nhớ | Thiếu/đặt sai memory limiter, queue hoặc batch | Kiểm tra processor order và capacity |
| Metrics bị nhân đôi | Receiver/pipeline/exporter fan-out chồng lấn | Vẽ data flow và kiểm tra các đường export |
| Collector Contrib component không tồn tại | Đang chạy core distribution không chứa component | Dùng distribution có component hoặc build tùy chỉnh |

## 13. Kiểm tra cấu hình trước khi triển khai

Quy trình kiểm tra nên dùng đúng phiên bản và đúng distribution Collector dự kiến chạy:

1. Kiểm tra cú pháp YAML và indentation.
2. Xác nhận tất cả component type có trong binary/container Collector.
3. Đối chiếu component IDs ở phần khai báo với tham chiếu trong `service`.
4. Kiểm tra receiver endpoints và port binding.
5. Kiểm tra thứ tự processors trong từng signal pipeline.
6. Kiểm tra exporter endpoint, protocol, TLS và authentication.
7. Kiểm tra connector có tham chiếu ở pipeline nguồn và pipeline đích.
8. Kiểm tra extensions được kích hoạt qua `service.extensions`.
9. Chạy lệnh validate của Collector version đang dùng, ví dụ `otelcol validate --config=collector.yaml` hoặc lệnh tương ứng của binary distribution.
10. Khởi chạy trong môi trường staging, gửi thử traces/metrics/logs và xác nhận dữ liệu ở backend.

Tên binary có thể là `otelcol`, `otelcol-contrib` hoặc tên riêng của distribution. Dùng đúng binary đang triển khai; một cấu hình hợp lệ với Contrib chưa chắc hợp lệ với Core.

## 14. Quy trình thiết kế Collector YAML

Khi tạo hoặc sửa cấu hình cho module:

1. Xác định các nguồn telemetry: OTLP từ Java/Spring Boot, Prometheus scrape, file logs hoặc nguồn khác.
2. Khai báo receivers và bind/listener phù hợp với network topology.
3. Chọn processors cần thiết cho memory, batch, filtering và enrichment.
4. Khai báo exporters theo backend và cấu hình TLS/authentication.
5. Chỉ thêm connectors khi cần nối pipeline hoặc tạo signal dẫn xuất.
6. Chỉ thêm extensions phục vụ health, profiling, zpages hoặc persistent storage.
7. Lắp ghép component trong `service.pipelines` theo từng signal.
8. Kích hoạt extensions trong `service.extensions`.
9. Kiểm tra component IDs, thứ tự processor và mọi đường fan-out.
10. Validate bằng binary đúng distribution, sau đó kiểm tra end-to-end tại staging.

## 15. Những điểm cần ghi nhớ

- Top-level YAML khai báo receivers, processors, exporters, connectors và extensions.
- `service.pipelines` lắp ghép component thành luồng riêng cho traces, metrics và logs.
- Component ID thường có dạng `type` hoặc `type/name`; pipeline phải tham chiếu đúng ID.
- Receivers nhận dữ liệu; processors xử lý theo thứ tự; exporters gửi dữ liệu ra ngoài.
- Connector thường được dùng như exporter ở pipeline nguồn và receiver ở pipeline đích.
- Extensions cung cấp chức năng vận hành và phải được bật qua `service.extensions`.
- Khai báo component chưa đủ để kích hoạt; component phải được tham chiếu trong `service`.
- Processor order, fan-out và connector graph quyết định dữ liệu thực sự đi qua hệ thống.
- Component availability phụ thuộc Collector distribution; Core và Contrib không có cùng tập component.
- Validate bằng đúng binary/version trước khi triển khai và kiểm tra end-to-end sau khi khởi động.
