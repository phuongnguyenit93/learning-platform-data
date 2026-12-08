# Kết nối pipeline trace với pipeline metric bằng connector

## Mục tiêu

Jaeger v2 chủ yếu lưu và truy vấn trace, nhưng dữ liệu span còn có thể tạo ra các chỉ số vận hành như số request, tỷ lệ lỗi và thời gian xử lý. OpenTelemetry Collector dùng **connector** để nối hai pipeline: connector nhận dữ liệu ở cuối pipeline nguồn như một exporter, sau đó phát dữ liệu đầu ra ở đầu pipeline đích như một receiver.

Với truy vết phân tán, trường hợp thường gặp là nối traces pipeline với metrics pipeline bằng Span Metrics connector. Connector tổng hợp span thành các chỉ số RED (Request, Error, Duration). Cùng một span có thể tiếp tục được gửi tới Jaeger storage exporter để lưu trace, đồng thời được connector dùng để tạo metric. Nhờ vậy, người vận hành có thể theo dõi xu hướng request rate, error rate và latency, sau đó mở trace cụ thể trong Jaeger để điều tra.

Sau bài học, bạn có thể:

- Giải thích connector là exporter của pipeline nguồn và receiver của pipeline đích.
- Phân biệt connector với processor và exporter thông thường.
- Cấu hình Span Metrics connector nối traces pipeline với metrics pipeline.
- Giữ nguyên đường lưu trace trong khi tạo metric từ cùng dữ liệu span.
- Kết nối metrics pipeline với Prometheus và cấu hình Jaeger Query đọc metrics backend.
- Kiểm soát cardinality, kiểm tra dữ liệu RED và chẩn đoán khi Monitor tab trống.

## Connector hoạt động như thế nào?

Một pipeline Collector xử lý một loại telemetry: traces, metrics hoặc logs. Connector là component có hai vai trò. Ở pipeline nguồn, nó hoạt động như exporter để nhận dữ liệu đã qua processors. Ở pipeline đích, cùng connector hoạt động như receiver để phát dữ liệu mà nó tạo ra hoặc chuyển tiếp.

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces processors]
    B --> C[Jaeger storage exporter]
    B --> D[Span Metrics connector<br/>exporter của traces]
    C --> E[(Jaeger trace storage)]
    D --> F[Span Metrics connector<br/>receiver của metrics]
    F --> G[Metrics processors]
    G --> H[Prometheus exporter]
    H --> I[Prometheus scrape endpoint]
    I --> J[(Prometheus metrics storage)]
    E --> K[Jaeger Query]
    J --> K
    K --> L[Jaeger UI / Monitor]
```

Connector không phải một pipeline độc lập. Nó chỉ hoạt động khi được khai báo và được tham chiếu ở cả hai pipeline. Tên connector phải khớp giữa exporter list của pipeline nguồn và receiver list của pipeline đích.

Ví dụ connector `spanmetrics` nhận span từ traces pipeline, tính toán metric rồi phát metric sang metrics pipeline. Traces pipeline vẫn cần exporter lưu trace vào Jaeger. Nếu chỉ đặt connector làm exporter duy nhất, metric có thể được tạo nhưng span gốc sẽ không được ghi vào trace storage.

## Connector khác processor và exporter như thế nào?

| Thành phần | Vai trò | Ví dụ trong bài |
|---|---|---|
| Processor | Biến đổi, lọc hoặc lấy mẫu dữ liệu bên trong một pipeline | `attributes`, `filter`, `batch` |
| Exporter | Gửi dữ liệu của pipeline tới một đích | `jaeger_storage_exporter`, `prometheus` |
| Connector | Nhận dữ liệu từ pipeline này và phát dữ liệu vào pipeline khác | `spanmetrics` hoặc `span_metrics` |

Processor không thể tự biến traces pipeline thành metrics pipeline. Nó có thể sửa span attributes, nhưng không thể tạo một luồng metrics riêng cho pipeline metrics. Connector giải quyết ranh giới đó bằng cách hỗ trợ một cặp kiểu dữ liệu đầu vào/đầu ra.

Không phải connector nào cũng nối traces sang metrics. Mỗi connector hỗ trợ một số cặp signal nhất định. Span Metrics connector hỗ trợ traces → metrics; Forward connector có thể chuyển tiếp dữ liệu giữa các pipeline theo các cặp signal mà component hỗ trợ. Luôn kiểm tra bảng Supported Pipeline Types của đúng connector và phiên bản.

## Span Metrics connector tạo những chỉ số gì?

Span Metrics connector tổng hợp thông tin từ span thành các metric RED:

- **Request:** số lượng operation được quan sát trong khoảng thời gian.
- **Error:** số lượng hoặc tỷ lệ operation có trạng thái lỗi.
- **Duration:** phân phối thời gian thực hiện operation, thường được biểu diễn bằng histogram.

Metric được tổng hợp theo các dimensions như service, span name, span kind và status code. Ví dụ, số request của operation `GET /orders/{id}` ở `checkout-service` có thể được nhóm theo span kind và trạng thái để phân biệt request thành công với request lỗi.

Span Metrics connector không thay thế trace storage. Metrics là dữ liệu tổng hợp, thích hợp để xem xu hướng và cảnh báo. Trace vẫn cần được lưu để điều tra từng request, xem span con, attributes, events và quan hệ service.

### Dimensions và cardinality

Mỗi dimension mới có thể nhân số lượng time series. Các dimension phổ biến gồm:

- `service.name`
- `span.name`
- `span.kind`
- `status.code`
- Các dimension tùy chỉnh như `http.method`, `http.route` hoặc môi trường triển khai

Tránh dùng giá trị có cardinality cao như request ID, user ID, order ID, session ID hoặc URL chứa ID động làm metric dimension. Ví dụ, `/orders/1001`, `/orders/1002` và `/orders/1003` nên được chuẩn hóa thành `/orders/{orderId}` trước khi trở thành dimension. Nếu mỗi ID tạo một time series riêng, Prometheus có thể tiêu tốn rất nhiều bộ nhớ và query trở nên đắt đỏ.

Hãy chọn các dimension giúp phân loại vận hành, không đưa mọi span attribute vào metrics. Những dữ liệu chi tiết chỉ cần cho điều tra nên ở trace storage.

## Cấu hình traces pipeline fan-out sang storage và connector

Một connector thường được khai báo ở top-level `connectors`. Trong `service.pipelines.traces`, connector được đặt cùng với Jaeger storage exporter để dữ liệu span đi tới cả hai đích.

Ví dụ cấu trúc:

```yaml
connectors:
  spanmetrics: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
```

Đường đi trong ví dụ:

1. OTLP receiver nhận span từ ứng dụng.
2. Traces processors xử lý span.
3. `jaeger_storage_exporter` ghi span vào trace storage.
4. `spanmetrics` nhận cùng span và tổng hợp thành metric.
5. Metrics pipeline nhận metric từ connector.
6. Batch processor gom metric nếu được cấu hình.
7. Prometheus exporter mở endpoint HTTP để Prometheus scrape.

Việc traces pipeline có hai exporter là có chủ đích. Collector fan-out dữ liệu tới cả storage exporter và connector. Lỗi ở một nhánh cần được quan sát riêng; việc metrics pipeline hoạt động không chứng minh trace storage cũng ghi thành công, và ngược lại.

### Tên component `spanmetrics` và `span_metrics`

Tài liệu Service Performance Monitoring của Jaeger v2.23 hiện minh họa tên connector `spanmetrics`. Tài liệu upstream OpenTelemetry Collector Contrib đã đổi component type sang `span_metrics` theo quy ước snake_case và đánh dấu tên `spanmetrics` cũ là deprecated. Tên mà Jaeger binary chấp nhận phụ thuộc phiên bản component được build vào binary.

Vì vậy, trước khi áp dụng cấu hình, kiểm tra tài liệu và component registry của đúng Jaeger release. Nếu binary yêu cầu `span_metrics`, hãy thay nhất quán ở cả khai báo connector, exporter của traces pipeline và receiver của metrics pipeline. Không trộn hai tên trong cùng một cấu hình.

## Kết nối metrics pipeline với Prometheus

Prometheus exporter của Collector mở endpoint để Prometheus server scrape. Ví dụ:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
```

Endpoint `:8889` là nơi Prometheus scrape metric do connector tạo ra. Nó khác endpoint metrics nội bộ của Jaeger, ví dụ `:8888`, dùng để theo dõi chính tiến trình Jaeger. Không cấu hình Prometheus scrape nhầm endpoint telemetry nội bộ nếu mục tiêu là lấy RED metrics từ span.

Một scrape config đơn giản của Prometheus có thể là:

```yaml
scrape_configs:
  - job_name: jaeger-span-metrics
    static_configs:
      - targets: ["jaeger:8889"]
```

Tên `jaeger` cần phân giải được từ Prometheus. Nếu Jaeger và Prometheus chạy trong các container hoặc pod khác nhau, dùng DNS service tương ứng và bảo đảm network policy cho phép truy cập cổng scrape.

## Cấu hình Jaeger Query đọc metrics backend

Để Jaeger UI dùng các RED metrics, Jaeger Query cần biết metrics backend Prometheus. Jaeger v2 khai báo backend metrics trong `jaeger_storage.metric_backends`, sau đó tham chiếu backend đó từ `jaeger_query.storage.metrics`.

Ví dụ:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000
    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true

  jaeger_query:
    storage:
      traces: traces_primary
      metrics: metrics_prometheus
    http:
      endpoint: 0.0.0.0:16686
```

`endpoint: http://prometheus:9090` ở đây là địa chỉ Jaeger Query dùng để gửi PromQL query tới Prometheus. Nó không phải endpoint scrape `:8889` mà Prometheus đọc từ Jaeger exporter.

Hai đường kết nối cần phân biệt:

- Prometheus scrape `http://jaeger:8889/metrics` để lấy metric được sinh từ span.
- Jaeger Query gọi `http://prometheus:9090` để đọc metric và hiển thị Monitor tab.

`normalize_calls` và `normalize_duration` giúp Jaeger Query tương thích với một số quy ước tên metric được Prometheus exporter thêm hoặc chuẩn hóa. Chỉ bật theo nhu cầu và xác minh tên metric thực tế được scrape.

Ngoài cấu hình backend, Jaeger UI cần bật tính năng Monitor tab trong UI configuration, ví dụ `monitor.menuEnabled: true`. Cách truyền file UI config vào Jaeger tùy cách triển khai; hãy tham khảo cấu hình UI của phiên bản Jaeger đang chạy.

## Ví dụ cấu hình tổng hợp

Đoạn YAML sau ghép các phần quan trọng thành một cấu hình tham khảo. Nó giả định Jaeger binary có OTLP receiver, Span Metrics connector, Prometheus exporter và Jaeger storage components tương ứng. Memory storage chỉ phù hợp cho local; môi trường production cần backend trace bền vững.

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000
    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true

  jaeger_query:
    storage:
      traces: traces_primary
      metrics: metrics_prometheus
    http:
      endpoint: 0.0.0.0:16686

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
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary
  prometheus:
    endpoint: 0.0.0.0:8889

connectors:
  spanmetrics: {}

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
```

Đây là ví dụ kiến trúc để hiểu mối nối giữa các component. Trước khi chạy, xác minh tên connector đúng với binary, cấu hình UI Monitor tab, cấu hình scrape target Prometheus và chọn storage backend phù hợp. Nếu dùng Jaeger storage exporter với `queue.wait_for_result: true` để yêu cầu durability, hãy tuân thủ hướng dẫn Jaeger v2 về batch processor; không thêm batch processor vào pipeline theo cách làm mất ngữ nghĩa xác nhận ghi.

## Tác động của sampling và filter tới metrics

Span Metrics connector chỉ tính metric từ span mà nó nhận được. Nếu SDK head sampling loại trace trước khi export, connector không thể tính request hoặc latency của trace đó. Nếu filter processor đứng trước connector và loại span, các span đó cũng không được tính vào metrics.

Điều này có nghĩa RED metrics phản ánh tập span sau các bước sampling/filter trong traces pipeline, không nhất thiết là tổng số request thực tế của ứng dụng. Khi cần tỷ lệ request chính xác cho SLO, hãy cân nhắc sampling policy, nguồn metric và mức độ đại diện của dữ liệu.

Vị trí connector trong exporter list cũng quan trọng. Nó nhận dữ liệu đã qua processors. Nếu bạn muốn metrics dựa trên attributes đã được chuẩn hóa hoặc environment được enrichment, hãy đặt các processor đó trước connector bằng cách cấu hình chúng trong traces pipeline.

Không nhầm metrics do connector tạo với metrics nội bộ của Jaeger. Metrics nội bộ mô tả trạng thái collector/query, ví dụ request export hoặc lỗi backend. Span-derived metrics mô tả hành vi của ứng dụng như số request, error rate và latency theo service/operation.

## Cardinality, histogram và chi phí vận hành

Span Metrics connector có thể tạo nhiều time series vì metrics được nhóm theo dimensions. Số operation, span kind, status code, histogram buckets và custom dimensions ảnh hưởng trực tiếp tới cardinality.

Một số biện pháp kiểm soát:

- Dùng route template thay vì URL có ID động.
- Chỉ thêm dimensions thực sự cần cho dashboard hoặc alert.
- Không đưa user ID, order ID, request ID hoặc session ID vào dimensions.
- Giới hạn histogram buckets theo dải latency cần theo dõi.
- Đo số series được tạo sau khi bật connector trước khi áp dụng toàn hệ thống.
- Xem xét dimension `collector.instance.id` trong triển khai nhiều replica và Single Writer Principle của connector.

Histogram duration hỗ trợ tính percentile như P50, P75 và P95 ở backend metrics. Số bucket càng nhiều thì số time series và chi phí lưu trữ càng cao. Chọn bucket phù hợp với SLO, ví dụ các ngưỡng latency mà hệ thống thực sự quan tâm, thay vì dùng dải quá chi tiết.

Connector Span Metrics trong upstream hiện có mức ổn định alpha. Kiểm tra trạng thái ổn định, thay đổi tên metric, đơn vị duration và feature gates của phiên bản được đóng gói. Thay đổi giữa các phiên bản có thể làm dashboard và PromQL query cũ không còn khớp.

## Kiểm chứng end-to-end

Thực hiện theo thứ tự sau trong môi trường local hoặc staging:

1. Khởi động Jaeger v2 với traces pipeline có OTLP receiver, storage exporter và Span Metrics connector.
2. Khởi động Prometheus với scrape target trỏ tới endpoint `:8889` của Jaeger.
3. Cấu hình Jaeger Query đọc metrics backend Prometheus tại `:9090`.
4. Bật Monitor tab trong Jaeger UI.
5. Gửi request thành công và request lỗi từ một ứng dụng đã instrument.
6. Mở Prometheus UI, kiểm tra metric calls và duration được tạo từ span.
7. Mở Jaeger UI, chọn Monitor tab và kiểm tra service/operation có request rate, error rate và latency.
8. Chọn service hoặc operation có bất thường, chuyển sang trace search và mở một trace cụ thể.
9. So sánh số liệu RED với trace thực tế và kiểm tra sampling/filter có làm giảm tập span đầu vào không.

Kết quả mong đợi là cùng một request tạo ra hai dạng dữ liệu: span được lưu trong Jaeger trace storage và metric tổng hợp được scrape vào Prometheus. Jaeger Monitor dùng metrics backend để hiển thị xu hướng, trong khi trace search dùng trace storage để xem chi tiết từng request.

## Chẩn đoán khi metrics hoặc Monitor tab trống

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace có trong Jaeger nhưng Prometheus không có metric | Connector chưa được nối vào traces pipeline hoặc metrics pipeline chưa nhận connector | Kiểm tra `connectors` và cả hai pipeline trong `service.pipelines` |
| Prometheus không scrape được endpoint | Sai target, port, DNS hoặc network policy | Kiểm tra target `jaeger:8889`, log Prometheus và endpoint `/metrics` |
| Prometheus có metric nhưng Monitor tab trống | Jaeger Query chưa trỏ đúng metrics backend hoặc UI chưa bật Monitor | Kiểm tra `jaeger_query.storage.metrics`, endpoint Prometheus và UI config |
| Jaeger Query báo lỗi đọc metrics | Prometheus không reachable hoặc xác thực thất bại | Kiểm tra `jaeger_storage.metric_backends`, token/TLS và log Query |
| Có calls nhưng thiếu error metrics | Dimension status bị loại hoặc span không có status lỗi | Kiểm tra dimensions, span status và connector config |
| Service/operation không xuất hiện | Span kind không phù hợp với truy vấn Monitor hoặc instrumentation thiếu kind | Kiểm tra SERVER span và dữ liệu metric labels |
| Metric có nhưng tên không khớp truy vấn | Prometheus exporter đổi suffix hoặc đơn vị histogram | Kiểm tra raw metric và `normalize_calls`/`normalize_duration` |
| Prometheus tăng memory nhanh | Cardinality cao do dimensions hoặc operation động | Loại dimensions không cần thiết và chuẩn hóa route |
| Metrics thấp hơn số request thực tế | Head sampling, filter hoặc thiếu instrumentation | Kiểm tra tỷ lệ sampling và số span đến connector |

Quy trình khoanh vùng:

1. Xác nhận traces pipeline vẫn ghi span vào Jaeger storage.
2. Kiểm tra connector có được khai báo và dùng như exporter của traces pipeline không.
3. Kiểm tra cùng connector có được dùng làm receiver của metrics pipeline không.
4. Kiểm tra Prometheus scrape endpoint và raw metric names.
5. Kiểm tra Jaeger Query có kết nối tới đúng metrics backend không.
6. Xác nhận Monitor tab được bật và query metrics dùng đúng tên/label.
7. Đối chiếu sampling, filter và span kind nếu số liệu thiếu hoặc service không xuất hiện.

## Khi nào không cần Span Metrics connector?

Jaeger SPM còn có một phương án khác khi trace storage là Elasticsearch hoặc OpenSearch được hỗ trợ: Jaeger Query có thể tính RED metrics trực tiếp từ dữ liệu trace đã lưu. Kiến trúc này không cần Span Metrics connector và không cần metrics pipeline riêng.

Với backend PromQL-compatible như Prometheus, cách pre-compute qua Span Metrics connector thường được dùng: connector tạo metric, Prometheus lưu metric và Jaeger Query đọc chúng. Với Elasticsearch/OpenSearch, có thể chọn cách query trực tiếp theo tài liệu SPM của Jaeger v2.23. Chọn kiến trúc theo storage backend, tải truy vấn, chi phí cardinality và yêu cầu vận hành.

## Checklist review cấu hình

- [ ] Connector được khai báo trong top-level `connectors`.
- [ ] Connector được dùng làm exporter trong traces pipeline.
- [ ] Traces pipeline vẫn có Jaeger storage exporter để lưu span gốc.
- [ ] Cùng connector được dùng làm receiver trong metrics pipeline.
- [ ] Metrics pipeline có exporter phù hợp, ví dụ Prometheus exporter.
- [ ] Prometheus scrape đúng endpoint do exporter mở.
- [ ] `jaeger_storage.metric_backends` trỏ tới đúng metrics backend.
- [ ] `jaeger_query.storage.metrics` tham chiếu đúng tên backend metrics.
- [ ] Jaeger Query và Prometheus có thể kết nối hai chiều theo đúng vai trò.
- [ ] Monitor tab đã được bật trong UI configuration.
- [ ] Dimensions được giới hạn để tránh cardinality cao.
- [ ] Đã kiểm tra metric names, units, status labels và span kinds.
- [ ] Đã xác minh sampling/filter không làm sai cách diễn giải RED metrics.
- [ ] Tên component connector phù hợp với Jaeger binary đang chạy.

## Nguyên tắc ghi nhớ

Connector nối hai pipeline bằng cách làm exporter ở pipeline nguồn và receiver ở pipeline đích. Span Metrics connector biến span thành RED metrics, trong khi Jaeger storage exporter vẫn lưu trace gốc. Metrics pipeline có thể xuất metric tới Prometheus; Jaeger Query đọc Prometheus để hiển thị Monitor tab. Hãy kiểm tra cả hai nhánh dữ liệu, kiểm soát cardinality và nhớ rằng sampling/filter trước connector ảnh hưởng trực tiếp tới số liệu được tạo.

## Tài liệu tham khảo

- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — các component OpenTelemetry được đóng gói, bao gồm Span Metrics connector.
- [Jaeger Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/) — cấu hình connector, Prometheus metrics backend và Jaeger Monitor tab.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — `jaeger_storage.metric_backends` và `jaeger_query.storage`.
- [OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/) — connector như exporter và receiver nối hai pipeline.
- [OpenTelemetry Collector Connectors](https://github.com/open-telemetry/opentelemetry-collector/blob/main/connector/README.md) — các cặp signal được hỗ trợ và cách sử dụng connector.
- [Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector) — RED metrics, dimensions, histogram và thay đổi tên component `spanmetrics`/`span_metrics`.
