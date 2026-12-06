# Phân biệt receiver, processor và connector khi xây luồng dữ liệu

OpenTelemetry Collector tiếp nhận, xử lý và chuyển tiếp traces, metrics, logs. Một pipeline mô tả đường đi của một loại tín hiệu qua các thành phần: **receiver** nhận dữ liệu, **processor** xử lý dữ liệu theo thứ tự cấu hình, và **exporter** gửi dữ liệu tới đích. **Connector** là thành phần đặc biệt có thể nối hai pipeline: nó xuất dữ liệu khỏi pipeline nguồn và tiếp nhận dữ liệu ở pipeline đích. Một số connector chỉ chuyển tiếp; một số khác tổng hợp hoặc chuyển đổi tín hiệu.

Khi triển khai OpenTelemetry cho Java/Spring Boot, ứng dụng thường gửi OTLP tới Collector. Collector sau đó có thể lọc hoặc chuẩn hóa dữ liệu, tách nhánh tới nhiều backend, hoặc tạo metrics từ traces. Hiểu đúng vai trò của từng thành phần giúp cấu hình pipeline rõ ràng, tránh gửi trùng dữ liệu và xác định chính xác nơi cần xử lý khi telemetry không tới được backend.

## Bốn vai trò trong một pipeline

| Thành phần | Vị trí | Nhiệm vụ | Ví dụ |
| --- | --- | --- | --- |
| Receiver | Đầu pipeline | Nhận telemetry từ ứng dụng, agent, gateway hoặc một connector. | `otlp`, `jaeger`, `prometheus` |
| Processor | Giữa pipeline | Biến đổi, lọc, làm giàu, lấy mẫu, giới hạn tài nguyên hoặc gom batch. | `memory_limiter`, `attributes`, `batch`, `filter` |
| Exporter | Cuối pipeline | Gửi telemetry tới backend hoặc hệ thống khác. | `otlp`, `otlphttp`, `prometheus`, `debug` |
| Connector | Cuối pipeline nguồn và đầu pipeline đích | Nhận dữ liệu từ pipeline này rồi phát dữ liệu sang pipeline khác, có thể cùng hoặc khác signal. | `forward`, `spanmetrics`, `servicegraph` |

Một pipeline cơ bản có dạng:

```text
Receiver -> Processor(s) -> Exporter(s)
```

Nếu pipeline có connector, connector xuất hiện ở cuối pipeline nguồn và đồng thời là receiver ở đầu pipeline đích:

```text
Pipeline nguồn                         Pipeline đích
Receiver -> Processor -> Connector  ->  Connector -> Processor -> Exporter
                           exporter       receiver
```

Connector không phải processor. Nó tạo ranh giới giữa hai pipeline và cho phép Collector chuyển tiếp hoặc tạo tín hiệu mới theo chức năng của component.

## Receiver: nơi dữ liệu đi vào Collector

Receiver nhận telemetry từ một giao thức hoặc nguồn dữ liệu cụ thể. Với ứng dụng Java/Spring Boot, receiver OTLP thường nhận traces, metrics và logs được gửi từ SDK hoặc Java Agent. Receiver có thể hỗ trợ push, pull hoặc một cơ chế thu thập riêng tùy loại component.

Ví dụ khai báo OTLP receiver nhận gRPC và HTTP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Ứng dụng cấu hình endpoint và protocol khớp với receiver đang mở. Nếu Java exporter dùng OTLP/gRPC, endpoint thường trỏ tới cổng gRPC; nếu dùng OTLP/HTTP, endpoint phải trỏ tới cổng HTTP và đường dẫn signal phù hợp.

Khai báo receiver trong mục `receivers` chưa đủ để Collector sử dụng nó. Receiver phải được tham chiếu trong `service.pipelines` của signal tương ứng. Nếu receiver không nằm trong pipeline đang chạy, nó không tham gia luồng dữ liệu.

## Processor: xử lý dữ liệu trong pipeline

Processor thực hiện thao tác trên telemetry sau khi receiver tiếp nhận và trước khi exporter gửi đi. Thứ tự processor trong danh sách cấu hình là thứ tự xử lý. Vì vậy, vị trí processor có thể ảnh hưởng tới kết quả.

Một số processor thường dùng:

- `memory_limiter`: kiểm soát áp lực bộ nhớ và tạo backpressure khi Collector quá tải.
- `attributes`: thêm, cập nhật, hash hoặc xóa attributes.
- `resource`: chỉnh sửa Resource attributes như thông tin service hoặc môi trường.
- `filter`: loại bỏ telemetry không cần thiết theo điều kiện.
- `batch`: gom dữ liệu trước khi export để giảm số lần gửi.
- `transform`: biến đổi telemetry bằng các câu lệnh chuyển đổi được hỗ trợ.
- `tail_sampling`: quyết định giữ trace dựa trên thông tin thu thập được ở cuối luồng.

Ví dụ pipeline đặt memory limiter trước processor xử lý attributes và batch:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 1024
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlp/traces]
```

Trong ví dụ, Collector kiểm tra áp lực bộ nhớ trước, xóa attribute nhạy cảm sau đó gom batch. Nếu đặt `batch` trước `memory_limiter`, batch có thể giữ thêm dữ liệu trong bộ nhớ trước khi limiter kiểm tra. Processor chỉ có tác dụng khi được tham chiếu trong pipeline; khai báo ở mục `processors` không tự kích hoạt nó.

## Exporter: gửi dữ liệu tới đích

Exporter chuyển telemetry ra khỏi pipeline tới backend hoặc hệ thống tiếp nhận khác. Một exporter thường đại diện cho một đích và một giao thức. Ví dụ, `otlp` có thể gửi tới tracing/observability backend qua gRPC; `otlphttp` có thể gửi qua HTTP; `debug` giúp kiểm tra dữ liệu trong môi trường phát triển.

```yaml
exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  debug:
    verbosity: basic
```

`tls.insecure: true` chỉ dùng cho môi trường thử nghiệm không mã hóa. Production cần cấu hình TLS, xác thực và quản lý chứng chỉ phù hợp. Tên component có thể có dạng `type/name`; phần `otlp/traces` là component ID đầy đủ được tham chiếu trong pipeline.

Một pipeline có thể có nhiều exporter để fan-out dữ liệu tới nhiều đích. Mỗi exporter trong danh sách nhận dữ liệu đi qua các processor của pipeline đó. Fan-out không phải định tuyến có điều kiện: nếu cần gửi các nhóm dữ liệu khác nhau tới đích khác nhau, cần thiết kế filter/routing hoặc các pipeline phù hợp. Cấu hình nhiều exporter cùng gửi một loại dữ liệu tới các backend giống nhau có thể gây dữ liệu trùng và tăng chi phí.

## Connector: nối pipeline nguồn với pipeline đích

Connector được khai báo dưới khóa `connectors` ở cấp cao nhất. Trong pipeline nguồn, connector được đặt ở danh sách `exporters`. Trong pipeline đích, cùng component ID được đặt ở danh sách `receivers`.

```yaml
connectors:
  forward: {}

service:
  pipelines:
    traces/in:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [forward]
    traces/out:
      receivers: [forward]
      processors: [batch]
      exporters: [otlp/traces]
```

Ở đây `forward` nhận traces từ pipeline `traces/in` như một exporter, sau đó phát chúng sang pipeline `traces/out` như một receiver. `forward` chuyển tiếp dữ liệu cùng signal; nó không tự tạo metrics hoặc thay đổi nội dung span.

Một số connector có thể chuyển đổi hoặc tổng hợp tín hiệu. Ví dụ `spanmetrics` nhận spans từ pipeline traces và tạo metrics trong pipeline metrics. Vì thế connector vừa là exporter ở pipeline traces vừa là receiver ở pipeline metrics.

## Pipeline được định nghĩa theo signal

Collector thường có pipeline riêng cho từng signal: `traces`, `metrics` và `logs`. Có thể khai báo nhiều pipeline cùng signal với hậu tố tên để phân biệt luồng xử lý, ví dụ `traces/ingest`, `traces/archive` hoặc `metrics/spanmetrics`.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
```

Ví dụ trên tạo ba pipeline riêng nhưng dùng chung loại receiver OTLP. Mỗi pipeline khai báo processor và exporter phù hợp với signal. Traces, metrics và logs có chu kỳ, kích thước và yêu cầu xử lý khác nhau; không nên giả định cấu hình tối ưu cho một signal cũng tối ưu cho hai signal còn lại.

## Cách đọc component ID và tham chiếu

Component ID có dạng `type` hoặc `type/name`. Ví dụ:

| Component ID | Loại | Ý nghĩa |
| --- | --- | --- |
| `otlp` | Receiver | OTLP receiver không có tên bổ sung. |
| `otlp/traces` | Exporter | OTLP exporter được đặt tên để gửi traces. |
| `otlp/metrics` | Exporter | Một exporter OTLP khác được cấu hình cho metrics. |
| `attributes/remove_sensitive` | Processor | Processor attributes với cấu hình riêng. |
| `spanmetrics` | Connector | Connector tổng hợp metrics từ spans. |

Khi tham chiếu trong `service.pipelines`, ID phải khớp chính xác với component đã khai báo và phải nằm trong đúng nhóm vai trò. Ví dụ, không thể đặt `memory_limiter` trong danh sách `exporters` hoặc đặt `otlp/traces` trong `receivers` nếu component đó được khai báo là exporter.

## Ví dụ hoàn chỉnh: ứng dụng OTLP, xử lý và export traces

Ví dụ sau thể hiện đầy đủ ba vai trò receiver, processor và exporter trong pipeline traces:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
```

Luồng dữ liệu là: ứng dụng Java gửi OTLP tới receiver; memory limiter kiểm tra bộ nhớ; batch gom spans; exporter OTLP gửi batch tới tracing backend. Nếu Collector không có receiver, exporter hoặc pipeline được tham chiếu đúng, component khai báo có thể không được kích hoạt.

## Ví dụ chuyển traces thành metrics bằng spanmetrics connector

Khi muốn tạo request rate và latency metrics từ spans, có thể dùng `spanmetrics` connector nếu bản phân phối Collector đang chạy có component này:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [2ms, 6ms, 10ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - name: http.request.method
      - name: http.response.status_code
    metrics_flush_interval: 15s

processors:
  batch: {}

exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [spanmetrics, otlp/traces]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
```

Trong pipeline traces, `spanmetrics` là exporter và `otlp/traces` cũng là exporter. Như vậy, spans vừa được chuyển tới tracing backend vừa được đưa vào connector để tổng hợp metrics. Pipeline `metrics/spanmetrics` nhận dữ liệu do connector phát ra rồi gửi tới metrics backend.

Dimensions cần khớp với attributes thực tế trên spans. Chỉ chọn các chiều hữu ích và có miền giá trị hợp lý; route template thường an toàn hơn URL path chứa ID động. Nếu traces đã bị sampling drop trước khi tới Collector, spanmetrics không thể tạo metrics từ những spans không được gửi. Với các số liệu cần đầy đủ, cân nhắc instrument metrics trực tiếp trong ứng dụng hoặc điều chỉnh chính sách sampling.

## Thứ tự xử lý và ranh giới pipeline

Thứ tự khai báo trong `processors` quyết định thứ tự xử lý dữ liệu trong pipeline. Connector ở cuối pipeline nguồn nhận dữ liệu sau các processor của pipeline đó. Khi connector phát dữ liệu sang pipeline đích, dữ liệu tiếp tục đi qua processor của pipeline đích trước khi tới exporter cuối.

Ví dụ:

```text
OTLP receiver
    |
    v
memory_limiter
    |
    v
attributes processor
    |
    v
spanmetrics connector (exporter của traces)
    |
    v
spanmetrics connector (receiver của metrics)
    |
    v
batch processor
    |
    v
OTLP metrics exporter
```

Một processor ở pipeline nguồn không tự động chạy lại trong pipeline đích. Nếu muốn xử lý dữ liệu sau khi connector tạo tín hiệu mới, phải khai báo processor trong pipeline đích. Ngược lại, processor ở pipeline đích không thể thay đổi dữ liệu đã được gửi trực tiếp tới một exporter khác ở pipeline nguồn.

## Fan-out, nhiều pipeline và tránh dữ liệu trùng

Có thể cấu hình một pipeline có nhiều exporter để gửi cùng dữ liệu tới nhiều đích. Cũng có thể dùng connector để chuyển dữ liệu sang pipeline khác và áp dụng xử lý riêng. Hãy phân biệt hai mục đích:

- **Fan-out:** gửi cùng dữ liệu tới nhiều exporter.
- **Pipeline nối tiếp/chuyển đổi:** connector phát dữ liệu sang pipeline đích để tiếp tục xử lý hoặc đổi signal.

Không cấu hình vòng lặp giữa pipeline nguồn và đích. Ví dụ, pipeline A gửi vào connector, pipeline B nhận connector rồi lại gửi vào chính connector hoặc quay lại A có thể khiến dữ liệu bị xử lý lặp hoặc cấu hình không hợp lệ. Vẽ sơ đồ luồng một chiều và kiểm tra mọi tham chiếu trước khi triển khai.

Nếu nhiều nhánh cùng export traces tới một backend, backend có thể nhận span trùng. Nếu nhiều pipeline cùng nhận từ một receiver, kiểm tra semantics của receiver và cách Collector tạo pipeline instance trong phiên bản đang dùng. Không suy luận rằng việc khai báo cùng một receiver ID ở nhiều nơi luôn tạo các kết nối độc lập.

## Chọn processor và connector theo mục tiêu

| Nhu cầu | Thành phần phù hợp | Lý do |
| --- | --- | --- |
| Giới hạn bộ nhớ trước khi xử lý sâu | `memory_limiter` processor | Bảo vệ Collector và tạo backpressure. |
| Chuẩn hóa hoặc xóa attributes | `attributes` / `resource` processor | Chỉnh sửa dữ liệu trong pipeline hiện tại. |
| Loại bỏ spans/logs không cần | `filter` processor | Lọc dữ liệu trước export. |
| Gom dữ liệu theo batch | `batch` processor | Giảm số lần export. |
| Chuyển tiếp sang pipeline khác | `forward` connector | Nối pipeline cùng signal. |
| Tạo metrics từ traces | `spanmetrics` connector | Chuyển đổi spans thành metrics tổng hợp. |
| Tạo metrics quan hệ giữa services | `servicegraph` connector | Tổng hợp quan hệ client/server từ traces. |

Danh sách component có sẵn phụ thuộc Collector distribution và phiên bản. Một số connector/processor nằm trong Contrib hoặc distribution tùy chỉnh, không nhất thiết có trong binary core. Luôn xác minh component được đóng gói trong binary triển khai và đọc tài liệu cấu hình đúng phiên bản.

## Kiểm tra cấu hình và dữ liệu thực tế

Trước khi triển khai, kiểm tra các điểm sau:

1. Component đã khai báo ở đúng nhóm `receivers`, `processors`, `exporters` hoặc `connectors`.
2. Component được tham chiếu trong `service.pipelines` và đúng signal.
3. Thứ tự processor phản ánh đúng thứ tự xử lý mong muốn.
4. Connector được đặt ở `exporters` của pipeline nguồn và `receivers` của pipeline đích.
5. Signal mà connector nhận và phát khớp với hai pipeline.
6. Không có vòng lặp hoặc nhánh export trùng ngoài ý muốn.
7. Endpoint, TLS, authentication và protocol của exporter đúng.
8. Attributes/dimensions không làm tăng cardinality hoặc lộ dữ liệu nhạy cảm.

Có thể dùng lệnh validate của Collector distribution đang triển khai, ví dụ:

```bash
otelcol-contrib validate --config=collector.yaml
```

Tên binary và cú pháp lệnh có thể khác ở bản core hoặc distribution tùy chỉnh. Validate chỉ kiểm tra cấu hình có thể được parser/component chấp nhận; vẫn cần chạy smoke test để xác nhận dữ liệu thực sự đi qua từng pipeline.

Trong môi trường test, dùng debug exporter ở pipeline đích để quan sát dữ liệu sau processor/connector. Gửi một request Java/Spring Boot tạo server span, gọi database hoặc HTTP client, rồi kiểm tra traces ở Collector. Nếu dùng spanmetrics, đợi ít nhất một chu kỳ flush và xác nhận metrics xuất hiện trong pipeline metrics. Nếu dữ liệu vào pipeline nguồn nhưng không ra pipeline đích, kiểm tra connector ID và hai tham chiếu exporter/receiver.

## Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Component được khai báo nhưng không hoạt động | Chưa tham chiếu trong `service.pipelines`. | Thêm đúng component ID vào pipeline tương ứng. |
| Collector báo component không tồn tại | Binary không đóng gói component hoặc sai ID. | Dùng distribution có component và kiểm tra tên chính xác. |
| Processor không thay đổi dữ liệu | Processor chưa được thêm vào pipeline hoặc đặt sai thứ tự. | Kiểm tra danh sách `processors` và vị trí trong pipeline. |
| Connector không chuyển dữ liệu | Thiếu một phía tham chiếu: exporter nguồn hoặc receiver đích. | Dùng cùng connector ID ở hai pipeline. |
| Connector nhận traces nhưng pipeline metrics trống | Connector không phát metrics hoặc pipeline đích sai signal. | Kiểm tra loại connector và khai báo pipeline metrics. |
| Metrics từ spanmetrics có cardinality cao | Dimensions chứa ID/route động hoặc nhiều thuộc tính. | Giảm dimensions và chuẩn hóa route. |
| Backend nhận dữ liệu trùng | Nhiều nhánh export cùng dữ liệu hoặc pipeline vòng lặp. | Rà lại fan-out, connector và exporter references. |
| Validate thành công nhưng backend trống | Exporter đích, endpoint hoặc network lỗi. | Dùng debug exporter và kiểm tra chặng cuối. |

## Nguyên tắc xây pipeline dễ vận hành

- Xác định signal và nguồn dữ liệu trước khi chọn component.
- Dùng receiver để tiếp nhận, processor để xử lý theo thứ tự, exporter để gửi ra ngoài.
- Dùng connector khi cần nối hai pipeline hoặc chuyển đổi/tổng hợp tín hiệu.
- Đặt `memory_limiter` sớm trong pipeline và `batch` gần exporter theo nhu cầu.
- Tạo pipeline riêng cho traces, metrics và logs khi chính sách xử lý khác nhau.
- Dùng component ID rõ ràng, nhất quán và tham chiếu đúng vai trò.
- Kiểm soát fan-out, tránh vòng lặp và export trùng.
- Xác minh component availability theo Collector distribution/version.
- Validate cấu hình rồi smoke test dữ liệu ở cả đầu vào và đầu ra.

Receiver, processor và connector giải quyết ba phần khác nhau của luồng telemetry: nhận dữ liệu, xử lý dữ liệu và nối pipeline. Exporter gửi dữ liệu tới đích bên ngoài, còn connector đóng vai trò exporter ở pipeline nguồn và receiver ở pipeline đích. Với Java/Spring Boot, cấu hình OTLP receiver, các processor cần thiết và exporter tới backend tạo thành đường đi cơ bản; khi cần tách chặng hoặc tạo metrics từ traces, connector giúp nối các pipeline mà vẫn giữ luồng dữ liệu rõ ràng và có thể kiểm chứng.
