# Connector nối pipeline và hoạt động như cả receiver lẫn exporter

OpenTelemetry Collector xử lý telemetry bằng các pipeline riêng cho traces, metrics và logs. Một pipeline thường gồm receiver tiếp nhận dữ liệu, processor xử lý dữ liệu và exporter gửi dữ liệu tới đích. **Connector** là một thành phần đặc biệt có thể nối hai pipeline: nó nhận telemetry từ pipeline nguồn như một exporter, sau đó phát dữ liệu sang pipeline đích như một receiver.

Connector giúp xây dựng luồng xử lý nhiều chặng mà không cần đưa dữ liệu ra khỏi Collector rồi gửi ngược trở lại qua mạng. Một connector có thể chuyển tiếp cùng loại tín hiệu giữa hai pipeline hoặc chuyển đổi dữ liệu từ tín hiệu này sang tín hiệu khác, tùy chức năng của connector. Ví dụ, `forward` nối pipeline để chuyển tiếp dữ liệu; `spanmetrics` nhận traces rồi tạo metrics tổng hợp từ spans.

## Connector đứng ở đâu trong pipeline?

Trong cấu hình Collector, connector được khai báo ở cấp cao nhất dưới khóa `connectors`, cùng với `receivers`, `processors` và `exporters`. Khi sử dụng, cùng một component ID được tham chiếu ở hai vị trí:

- Trong pipeline nguồn, connector xuất hiện ở danh sách `exporters`.
- Trong pipeline đích, connector xuất hiện ở danh sách `receivers`.

```mermaid
flowchart LR
    A[Source receiver] --> B[Source processors]
    B --> C[Connector as exporter]
    C --> D[Connector as receiver]
    D --> E[Destination processors]
    E --> F[Destination exporter]
```

Ví dụ, một connector có ID `forward` có thể được dùng làm exporter của pipeline `traces/in` và receiver của pipeline `traces/out`. Connector không thay thế receiver hoặc exporter bên ngoài; nó tạo thêm một điểm nối bên trong Collector.

## Khai báo và tham chiếu connector

Ví dụ tối giản dùng `forward` để nối hai pipeline traces:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  forward: {}

exporters:
  otlp/trace_backend:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/in:
      receivers: [otlp]
      exporters: [forward]
    traces/out:
      receivers: [forward]
      exporters: [otlp/trace_backend]
```

Pipeline `traces/in` nhận OTLP từ ứng dụng và gửi dữ liệu vào connector `forward`. Pipeline `traces/out` nhận dữ liệu từ cùng connector rồi export tới backend. Connector ID `forward` được khai báo một lần nhưng được tham chiếu ở cả hai phía.

Trong cấu hình thật, có thể đặt processor ở một hoặc cả hai pipeline tùy mục đích. Processor của pipeline nguồn chạy trước connector; processor của pipeline đích chạy sau khi connector chuyển dữ liệu sang pipeline đó. Điều này hữu ích khi cần chuẩn hóa Resource/attributes trước khi phân nhánh hoặc áp dụng chính sách riêng cho từng nhánh.

## Một connector có thể tạo ra pipeline mới

Không phải connector nào cũng chỉ chuyển tiếp dữ liệu. Một số connector nhận một tín hiệu và tạo ra tín hiệu khác. `spanmetrics` là ví dụ phổ biến: nó nhận traces từ pipeline traces, tổng hợp số lượng và thời lượng span, rồi phát metrics sang pipeline metrics.

```mermaid
flowchart TD
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[spanmetrics connector as exporter]
    C --> D[Metrics pipeline receives spanmetrics]
    D --> E[Batch processor]
    E --> F[Prometheus exporter]
    B --> G[Trace backend exporter]
```

Luồng này cho phép Collector vừa gửi traces gốc tới tracing backend, vừa tạo metrics tổng hợp để Prometheus hoặc metrics backend khác thu thập. Metrics được tạo từ spans có thể dùng để theo dõi request rate, lỗi và latency mà không phải truy vấn toàn bộ trace mỗi lần.

## Ví dụ spanmetrics connector

Cấu hình sau minh họa connector `spanmetrics` trong một pipeline traces và một pipeline metrics:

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
  otlp/trace_backend:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  prometheus:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [spanmetrics, otlp/trace_backend]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
```

Trong pipeline `traces`, `spanmetrics` đóng vai trò exporter. Khi connector nhận spans, nó tổng hợp các phép đo metrics và đưa chúng vào pipeline `metrics/spanmetrics`, nơi nó đóng vai trò receiver. Cùng lúc, exporter `otlp/trace_backend` gửi traces gốc tới tracing backend.

Các dimensions bổ sung chỉ nên chứa thuộc tính có giá trị hữu hạn và có ích cho phân tích. Tên thuộc tính cần khớp với dữ liệu span thực tế và Semantic Conventions mà instrumentation đang phát. Nếu thuộc tính không tồn tại trên spans, dimension tương ứng không giúp phân loại metrics như mong đợi. Hãy kiểm tra tên thuộc tính trong trace trước khi cấu hình connector.

## Connector khác gì processor?

Processor xử lý dữ liệu bên trong một pipeline, chẳng hạn batch, memory limiter, attributes hoặc filtering. Processor không tự tạo một pipeline khác và không được tham chiếu ở vị trí receiver/exporter.

Connector nối pipeline và có thể thực hiện chuyển đổi hoặc tổng hợp trong lúc chuyển dữ liệu. Vì vậy, nó có hai vai trò trong cấu hình: exporter ở phía nguồn và receiver ở phía đích.

| Thành phần | Vị trí trong pipeline | Vai trò |
| --- | --- | --- |
| Receiver | Đầu pipeline | Nhận telemetry từ ứng dụng, agent, gateway hoặc connector. |
| Processor | Giữa receiver và exporter | Biến đổi, lọc, batch hoặc kiểm soát dữ liệu. |
| Exporter | Cuối pipeline | Gửi telemetry ra endpoint hoặc component khác. |
| Connector | Cuối pipeline nguồn và đầu pipeline đích | Nhận dữ liệu từ pipeline nguồn rồi phát dữ liệu sang pipeline đích. |

Một connector có thể hoạt động như cầu nối cùng loại tín hiệu, hoặc chuyển đổi traces thành metrics, tùy component. Không cấu hình connector ở mục `processors`; nó có component type riêng.

## Các trường hợp sử dụng phổ biến

| Connector | Dữ liệu nhận | Dữ liệu phát | Mục đích |
| --- | --- | --- | --- |
| `forward` | Một tín hiệu từ pipeline nguồn | Cùng tín hiệu sang pipeline đích | Chia pipeline thành các chặng xử lý hoặc định tuyến nội bộ. |
| `spanmetrics` | Traces | Metrics | Tạo request count, duration histogram và các số đo tổng hợp từ spans. |
| `servicegraph` | Traces | Metrics | Tạo metrics mô tả quan hệ giữa các dịch vụ trong hệ thống phân tán. |

Danh sách connector có sẵn phụ thuộc bản phân phối Collector và phiên bản được triển khai. Một số connector thuộc OpenTelemetry Collector Contrib hoặc bản phân phối tùy chỉnh, không nhất thiết có trong Collector core. Trước khi tham chiếu component, kiểm tra distribution đang chạy có đóng gói connector đó hay không và đọc cấu hình theo đúng phiên bản.

## Tách xử lý bằng forward connector

`forward` phù hợp khi muốn chia một pipeline thành nhiều chặng. Ví dụ, pipeline đầu tiên nhận dữ liệu và áp dụng processor chung; pipeline tiếp theo thực hiện bước xử lý riêng trước khi export.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  forward: {}

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces/ingest:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [forward]
    traces/final:
      receivers: [forward]
      exporters: [debug]
```

Ví dụ dùng debug exporter để quan sát dữ liệu trong môi trường thử nghiệm. Pipeline `traces/ingest` áp dụng memory limiter và batch trước khi chuyển qua connector. Pipeline `traces/final` nhận dữ liệu từ connector, có thể áp dụng thêm processor rồi export. Nếu cùng một processor hoặc cùng một xử lý được đặt ở cả hai phía, cần xác định rõ mục đích để tránh lặp thao tác hoặc làm tăng overhead.

## Phân nhánh dữ liệu và tránh gửi trùng

Một pipeline có thể tham chiếu nhiều exporter, bao gồm exporter ra backend và connector. Điều đó tạo ra hai nhánh xử lý từ cùng dữ liệu đầu vào. Ví dụ, traces có thể vừa được gửi tới tracing backend vừa đi vào `spanmetrics` để tạo metrics.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/trace_backend, spanmetrics]
```

Trong ví dụ, hai exporter nhận cùng dữ liệu sau processor của pipeline traces. Nếu pipeline đích của connector lại export traces về chính backend đã được gửi từ pipeline nguồn, dữ liệu có thể bị trùng. Hãy vẽ luồng dữ liệu trước khi cấu hình và xác định mỗi nhánh chịu trách nhiệm xuất loại tín hiệu nào.

Khi một connector nhận dữ liệu từ nhiều pipeline nguồn, kiểm tra khả năng chia sẻ state, giới hạn và semantics của component. Không mặc định mọi connector có thể dùng chung an toàn giữa nhiều pipeline hoặc nhiều tenant; đọc tài liệu component và thử nghiệm theo cấu hình triển khai.

## Đặt tên pipeline và tham chiếu component

Pipeline có tên theo dạng `signal[/name]`, ví dụ `traces`, `traces/ingest`, `metrics/spanmetrics` hoặc `logs/archive`. Tên pipeline giúp phân biệt các luồng cùng tín hiệu nhưng có mục tiêu xử lý khác nhau.

Component ID có thể có dạng `type` hoặc `type/name`, ví dụ `otlp`, `otlp/trace_backend`, `prometheus` và `spanmetrics`. Tên được dùng trong danh sách `receivers`, `processors`, `exporters` phải khớp chính xác với component đã khai báo.

Một connector có thể được tham chiếu trong nhiều pipeline nếu component hỗ trợ mô hình đó. Tuy nhiên, cần tránh tạo vòng lặp pipeline, trong đó dữ liệu quay lại connector hoặc pipeline trước và bị xử lý lặp vô hạn. Thiết kế luồng một chiều, đặt tên pipeline theo chức năng và ghi chú mục đích của từng nhánh.

## Cấu hình và vận hành spanmetrics có kiểm soát

Spanmetrics có thể tạo nhiều metric data point khi kết hợp các dimensions. Nếu thêm route, method, status, service và các thuộc tính tùy chỉnh, số tổ hợp có thể tăng nhanh. Hãy:

- Chọn dimension cần thiết cho dashboard hoặc cảnh báo.
- Dùng route template thay vì URL chứa ID động.
- Tránh user ID, request ID, trace ID, session ID và cache key.
- Chọn histogram buckets phù hợp với SLO/latency mục tiêu.
- Đặt flush interval phù hợp với độ trễ metrics chấp nhận được.
- Theo dõi số lượng data point và cardinality ở metrics backend.

Spanmetrics tổng hợp từ spans mà connector nhận được. Nếu traces đã bị sampling drop ở upstream, connector không thể tạo metrics từ những spans chưa bao giờ tới Collector. Nếu cần metrics request count/latency đầy đủ, cân nhắc instrument metrics trực tiếp trong ứng dụng hoặc đặt chính sách sampling và pipeline phù hợp.

## Cấu hình pipeline theo tín hiệu

Collector xử lý traces, metrics và logs bằng các pipeline riêng. Connector phải hỗ trợ tín hiệu nguồn và đích được khai báo. Ví dụ `spanmetrics` nhận traces và phát metrics, do đó phải xuất hiện trong pipeline traces như exporter và pipeline metrics như receiver.

Không đưa connector tạo metrics vào pipeline logs hoặc khai báo nó như receiver traces. Loại tín hiệu ở hai đầu phải khớp với khả năng component công bố. Với connector chuyển tiếp cùng tín hiệu, cả hai pipeline phải dùng đúng signal đó.

## Kiểm tra cấu hình connector

Trước khi triển khai, xác minh:

1. Bản phân phối Collector có chứa connector cần dùng.
2. Cấu hình component nằm dưới khóa `connectors` ở cấp cao nhất.
3. Connector ID xuất hiện trong `exporters` của pipeline nguồn.
4. Cùng connector ID xuất hiện trong `receivers` của pipeline đích.
5. Signal nguồn/đích đúng với loại dữ liệu component hỗ trợ.
6. Pipeline đích có processor và exporter phù hợp để xử lý dữ liệu connector phát ra.
7. Không có vòng lặp hoặc nhánh export trùng ngoài ý muốn.
8. Attributes/dimensions và cardinality được kiểm soát.

Có thể kiểm tra cấu hình bằng chế độ validate của binary Collector đang dùng, ví dụ:

```bash
otelcol-contrib validate --config=collector.yaml
```

Tên binary và lệnh validate phụ thuộc distribution. Nếu bản cài đặt dùng `otelcol` hoặc binary tùy chỉnh, dùng lệnh và tài liệu tương ứng của bản đó. Validate chỉ xác nhận cấu hình được parser/component chấp nhận; vẫn cần chạy smoke test để chứng minh dữ liệu thực sự đi qua connector.

## Kiểm thử dữ liệu qua connector

Với `forward`, gửi một trace thử nghiệm tới OTLP receiver rồi xác nhận trace xuất hiện ở exporter của pipeline đích. Với `spanmetrics`, gửi một số spans có service, span name, kind, status và các attributes cần thiết; sau một chu kỳ flush, xác nhận metrics được phát trong pipeline metrics.

Trong môi trường thử nghiệm, dùng debug exporter để quan sát dữ liệu ở mỗi chặng. Nếu pipeline nguồn nhận dữ liệu nhưng pipeline đích không có, kiểm tra component ID, signal, connector distribution, pipeline reference và log Collector. Nếu trace có nhưng metrics thiếu dimension, kiểm tra tên attribute trên span và cấu hình dimensions. Nếu metrics xuất hiện quá nhiều chuỗi, giảm dimensions và chuẩn hóa giá trị.

## Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Collector báo connector không tồn tại | Distribution không đóng gói component hoặc sai component ID. | Dùng bản phân phối có connector và kiểm tra ID theo tài liệu. |
| Connector chỉ được khai báo nhưng không có dữ liệu | Chưa tham chiếu ở cả hai pipeline hoặc pipeline nguồn không nhận signal. | Đặt connector trong `exporters` nguồn và `receivers` đích. |
| Sai signal ở pipeline đích | Connector phát metrics nhưng được khai báo ở pipeline traces. | Đối chiếu loại tín hiệu đầu vào/đầu ra của connector. |
| Dữ liệu bị xử lý hai lần | Cấu hình vòng lặp hoặc nhánh export trùng. | Vẽ lại luồng một chiều và kiểm tra mọi exporter/receiver reference. |
| Spanmetrics không có dimension mong đợi | Attribute không tồn tại hoặc tên khác với cấu hình. | Kiểm tra span thực tế và Semantic Conventions của instrumentation. |
| Cardinality metrics tăng nhanh | Quá nhiều dimensions hoặc có ID động. | Giảm dimensions, chuẩn hóa route và loại bỏ định danh riêng. |
| Cấu hình hợp lệ nhưng backend không có dữ liệu | Exporter ở pipeline đích hoặc backend bị lỗi. | Dùng debug exporter tại pipeline đích và kiểm tra chặng export tiếp theo. |

## Nguyên tắc thiết kế

- Xem connector là cầu nối giữa hai pipeline: exporter ở nguồn, receiver ở đích.
- Khai báo connector trong mục `connectors`, không phải `processors`.
- Dùng `forward` để chia chặng pipeline; dùng connector chuyển đổi như `spanmetrics` khi cần tạo tín hiệu mới.
- Kiểm tra component có trong distribution Collector và đúng phiên bản.
- Đặt processor ở đúng phía theo thứ tự xử lý mong muốn.
- Kiểm soát dimensions, cardinality và dữ liệu nhạy cảm khi tạo metrics từ traces.
- Tránh vòng lặp, gửi trùng và giả định connector nào cũng hỗ trợ mọi signal.
- Validate cấu hình và smoke test dữ liệu thực tế ở cả pipeline nguồn lẫn đích.

Connector giúp OpenTelemetry Collector kết nối các pipeline theo cách rõ ràng và có thể tái sử dụng. Bằng cách tham chiếu cùng component như exporter ở pipeline nguồn và receiver ở pipeline đích, Collector có thể chuyển tiếp hoặc chuyển đổi telemetry ngay bên trong tiến trình. Với ứng dụng Java/Spring Boot, `forward` có thể tách các chặng xử lý; `spanmetrics` có thể chuyển traces thành metrics tổng hợp. Hãy xác minh component theo distribution, thiết kế luồng không vòng lặp, kiểm soát cardinality và kiểm thử dữ liệu ở cả hai phía connector.
