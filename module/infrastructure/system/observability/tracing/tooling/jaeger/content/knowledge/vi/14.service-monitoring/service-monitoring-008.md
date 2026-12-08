# Bucket thời lượng, đơn vị đo, tên metric và chuẩn hóa cấu hình liên quan

Jaeger Service Performance Monitoring (SPM), hiển thị trong Jaeger UI dưới tab **Monitor**, tổng hợp dữ liệu span thành các chỉ số RED: Request rate, Error rate và Duration. Các biểu đồ giúp nhận ra service hoặc operation có lưu lượng cao, nhiều lỗi hay độ trễ tăng mà không cần bắt đầu bằng việc tìm một trace cụ thể.

Để SPM hiển thị đúng, các thành phần phải thống nhất về bucket histogram, đơn vị thời gian, tên metric và nhãn. Một cấu hình có thể nhận trace bình thường nhưng tab Monitor vẫn trống nếu Collector xuất `calls_total` trong khi Jaeger Query tìm `calls`, hoặc histogram được xuất theo milliseconds nhưng query lại mong đợi seconds. Vì vậy, cần kiểm tra cả metric thực tế trong Prometheus và quy tắc chuẩn hóa của Jaeger.

## 1. SPM tạo RED metrics từ trace như thế nào?

Jaeger SPM tổng hợp span thành ba nhóm chỉ số:

- **Request:** số thao tác được quan sát trong mỗi khoảng thời gian.
- **Error:** số thao tác có status lỗi.
- **Duration:** phân phối thời lượng của span, từ đó tính các percentile như P50, P75 và P95.

Jaeger v2.23 hỗ trợ hai cách kiến trúc:

1. **Tính trước bằng SpanMetrics Connector:** Collector nhận trace, connector tạo metrics, exporter chuyển metrics tới Prometheus hoặc một backend tương thích PromQL. Jaeger Query đọc metrics store này để hiển thị Monitor.
2. **Truy vấn trực tiếp Elasticsearch/OpenSearch:** Jaeger Query tính RED metrics từ trace đã lưu trong Elasticsearch hoặc OpenSearch. Cách này không cần SpanMetrics Connector và không cần một metrics pipeline riêng.

~~~text
Phương án A: tính trước

Ứng dụng --OTLP--> Jaeger/Collector
                         |
                         +--> Trace storage
                         |
                         +--> SpanMetrics Connector
                                   |
                                   v
                             Prometheus exporter
                                   |
                                   v
                             Prometheus storage
                                   |
                                   v
                             Jaeger Query --> Monitor UI

Phương án B: truy vấn trực tiếp

Ứng dụng --OTLP--> Jaeger v2 --> Elasticsearch/OpenSearch
                                      |
                                      v
                                  Jaeger Query
                                      |
                                      v
                                  Monitor UI
~~~

Các thiết lập bucket, unit và tên metric trong bài này chủ yếu áp dụng cho phương án A. Nếu dùng phương án B, Jaeger Query đọc trace storage để tính RED metrics, nên không cần cấu hình SpanMetrics Connector chỉ để tạo histogram SPM. Cả hai phương án đều cần dữ liệu span có service identity và span kind phù hợp.

## 2. Histogram duration và ý nghĩa của bucket

SpanMetrics Connector tính duration bằng chênh lệch giữa thời điểm bắt đầu và kết thúc span, rồi đưa quan sát đó vào một histogram. Với explicit histogram, cấu hình định nghĩa các ranh giới bucket tăng dần.

Ví dụ:

~~~yaml
histogram:
  unit: ms
  explicit:
    buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2.5s, 5s]
~~~

Mỗi ranh giới biểu thị một ngưỡng thời lượng. Trong Prometheus, histogram classic xuất các chuỗi:

- **_bucket:** số quan sát có giá trị nhỏ hơn hoặc bằng ranh giới `le`.
- **_count:** tổng số quan sát đã ghi nhận.
- **_sum:** tổng thời lượng của tất cả quan sát.

Các bucket của Prometheus là tích lũy. Nếu bucket `le="100"` có giá trị 900 và bucket `le="250"` có giá trị 970, điều đó có nghĩa có 900 quan sát không quá 100 ms và 970 quan sát không quá 250 ms. Có 70 quan sát nằm trong khoảng lớn hơn 100 ms và không quá 250 ms.

Bucket không phải là percentile cố định. Prometheus ước lượng quantile từ phân phối histogram bằng `histogram_quantile()`. Ranh giới bucket càng phù hợp với vùng độ trễ cần quan sát thì ước lượng quanh vùng đó càng hữu ích. Histogram có quá ít bucket sẽ làm percentile thô; quá nhiều bucket làm tăng số time series, dung lượng và chi phí truy vấn.

## 3. Chọn bucket theo SLO và hành vi thực tế

Không nên chọn bucket chỉ bằng cách sao chép mặc định. Hãy dựa trên:

- SLO hoặc ngưỡng latency mà người dùng quan tâm.
- Phân phối thực tế từ trace hoặc metric hiện có.
- Độ trễ thường gặp của từng loại operation.
- Các ngưỡng timeout, retry và deadline của dependency.
- Chi phí cardinality và dung lượng metrics backend.

Ví dụ một API có SLO 300 ms. Có thể đặt nhiều ranh giới quanh ngưỡng này:

~~~yaml
histogram:
  unit: ms
  explicit:
    buckets:
      - 5ms
      - 10ms
      - 25ms
      - 50ms
      - 100ms
      - 150ms
      - 200ms
      - 250ms
      - 300ms
      - 400ms
      - 500ms
      - 750ms
      - 1s
      - 2s
      - 5s
~~~

Các ranh giới 250 ms, 300 ms và 400 ms giúp quan sát vùng gần SLO. Nếu mọi bucket đều tập trung ở vài mili giây đầu nhưng request thường kéo dài nhiều giây, histogram sẽ khó mô tả phần đuôi. Ngược lại, nếu chỉ có bucket vài giây, sự khác biệt giữa 50 ms và 250 ms sẽ bị làm mờ.

Có thể dùng một bộ bucket chung cho nhiều service để so sánh nhất quán. Với các nhóm operation có đặc tính rất khác nhau, ví dụ API đồng bộ và batch job, có thể cần cấu hình riêng hoặc tách metrics pipeline. Không thay bucket liên tục theo từng deployment vì dữ liệu lịch sử sẽ có cấu trúc phân phối khác nhau.

SpanMetrics Connector hiện có một bộ explicit bucket mặc định gồm các ngưỡng nhỏ từ 2 ms tới 10 ms, sau đó 50, 100, 200, 400, 800 ms, 1 s, 1.4 s, 2 s, 5 s, 10 s và 15 s. Đây chỉ là giá trị mặc định của phiên bản connector; hãy khai báo rõ bucket nếu dashboard và SLO phụ thuộc vào các ngưỡng cụ thể.

## 4. Đơn vị đo duration: milliseconds và seconds

Đơn vị phải nhất quán ở ba nơi:

1. Cấu hình histogram của SpanMetrics Connector.
2. Tên và giá trị metric được exporter ghi vào backend.
3. Tên metric mà Jaeger Query dùng để truy vấn.

SpanMetrics Connector hỗ trợ **ms** và **s** cho duration histogram. Ví dụ, cùng một span dài 250 ms có thể được ghi thành:

| Cấu hình unit | Giá trị duration | Hậu tố tên histogram Prometheus |
| --- | ---: | --- |
| `ms` | 250 | `duration_milliseconds_bucket` |
| `s` | 0.25 | `duration_seconds_bucket` |

Không chỉ đổi tên metric khi chuyển unit. Giá trị quan sát và ranh giới bucket cũng phải dùng cùng quy ước. Nếu dashboard giả định seconds nhưng dữ liệu thực tế là milliseconds, latency có thể lệch hệ số 1.000.

Trong tài liệu SpanMetrics Connector hiện tại, mặc định duration unit là milliseconds và có cảnh báo thay đổi mặc định sang seconds trong chu kỳ phát hành tiếp theo để phù hợp semantic conventions. Do đó, đừng dựa vào default của một bản Collector khác. Hãy đặt tường minh `histogram.unit: ms` hoặc `histogram.unit: s`, cố định phiên bản Collector và kiểm tra tên metric sau khi nâng cấp.

Đối với SPM PromQL trên Jaeger 2.23, ví dụ chuẩn hóa trong tài liệu Jaeger ánh xạ tên logic `duration_bucket` sang `duration_milliseconds_bucket`. Vì vậy, cấu hình `unit: ms` là lựa chọn tương thích trực tiếp với ví dụ được tài liệu hóa. Nếu chọn seconds, metric sẽ có hậu tố `duration_seconds_bucket`; cần xác minh phiên bản Jaeger Query đang dùng hỗ trợ tên đó hoặc chuyển đổi metric một cách có chủ đích trước khi Jaeger truy vấn. Không giả định `normalize_duration` tự đổi giá trị thời gian hoặc luôn hỗ trợ mọi unit.

## 5. Tên metric trước và sau Prometheus exporter

SpanMetrics Connector tạo metric theo mô hình OpenTelemetry. Với namespace mặc định, hai metric chính là:

| Mục đích | Tên metric trong OTel | Dạng Prometheus thường gặp |
| --- | --- | --- |
| Số lần gọi | `traces.span.metrics.calls` | `traces_span_metrics_calls_total` |
| Histogram duration, unit ms | `traces.span.metrics.duration` | `traces_span_metrics_duration_milliseconds_bucket`, `_count`, `_sum` |
| Histogram duration, unit s | `traces.span.metrics.duration` | `traces_span_metrics_duration_seconds_bucket`, `_count`, `_sum` |

Tên metric thay đổi do quy tắc chuyển đổi của Prometheus exporter:

- Dấu chấm trong namespace được chuyển thành dấu gạch dưới.
- Counter có thể được xuất với hậu tố `_total`.
- Histogram có hậu tố đơn vị thời gian, ví dụ `_milliseconds` hoặc `_seconds`, và các chuỗi `_bucket`, `_count`, `_sum`.

Jaeger SPM có logic truy vấn metric theo tên mà Jaeger Query mong đợi. Tài liệu Jaeger 2.23 mô tả các tên logic `calls` và `duration_bucket`; trong khi Prometheus exporter có thể xuất `calls_total` và `duration_milliseconds_bucket`. Nếu hai phía không khớp, metrics có thể tồn tại trong Prometheus nhưng Jaeger Monitor không đọc được.

## 6. Chuẩn hóa tên metric trong Jaeger metric backend

Với PromQL-compatible backend, Jaeger cho phép chuẩn hóa tên metric trong cấu hình `metric_backends`. Hai tùy chọn quan trọng là:

- **normalize_calls:** xử lý khác biệt giữa metric calls mà Jaeger truy vấn và tên counter có hậu tố `_total`.
- **normalize_duration:** xử lý khác biệt về tên histogram duration và hậu tố đơn vị do exporter tạo.

Ví dụ phần cấu hình Jaeger v2.23:

~~~yaml
extensions:
  jaeger_storage:
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true

  jaeger_query:
    storage:
      traces: primary
      metrics: prometheus_metrics
~~~

Tên `primary` phải khớp backend trace được khai báo trong `jaeger_storage`. `prometheus_metrics` là tên logic của metrics backend và được tham chiếu trong Jaeger Query. Endpoint phải là địa chỉ Prometheus mà tiến trình Jaeger Query truy cập được.

Hai cờ normalize không sửa dữ liệu trong Prometheus và không chuyển đổi giá trị thời gian. Trong ví dụ Jaeger 2.23, `normalize_calls` làm Jaeger tìm counter có hậu tố `_total`; `normalize_duration` làm Jaeger tìm histogram theo dạng `duration_milliseconds_bucket`. Sau khi bật, vẫn phải xác nhận metric thực tế tồn tại và label tương thích. Nếu dùng custom namespace, unit seconds hoặc một exporter khác, hãy kiểm tra truy vấn mà Jaeger thực sự phát ra trước khi kết luận cấu hình đã đúng.

## 7. Ví dụ cấu hình Collector cho SpanMetrics Connector

Ví dụ dưới đây dùng tên component `spanmetrics` như trong hướng dẫn SPM Jaeger 2.23. Một số bản OpenTelemetry Collector Contrib mới đã đổi tên component theo quy ước snake_case thành `span_metrics`; tên cũ có thể còn hoạt động nhưng bị deprecated trong các bản tương ứng. Hãy dùng đúng tên được đăng ký trong bản Collector đang chạy và giữ tên đó nhất quán trong phần khai báo connector cùng pipeline.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889

connectors:
  spanmetrics:
    namespace: traces.span.metrics
    histogram:
      unit: ms
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - name: http.request.method
      - name: http.route
    metrics_flush_interval: 15s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

Đây là phần cấu hình minh họa cho pipeline Jaeger/Collector có exporter lưu trace được khai báo riêng. `spanmetrics` nối traces pipeline với metrics pipeline: connector nhận span như exporter của traces pipeline và phát metrics như receiver của metrics pipeline. Prometheus scrape endpoint `8889` của Collector; Jaeger Query kết nối tới Prometheus ở endpoint `9090`.

Nếu dùng tên component mới `span_metrics`, đổi đồng thời khóa trong `connectors`, exporter của traces pipeline và receiver của metrics pipeline. Không đổi tên ở một vị trí rồi để vị trí còn lại tham chiếu tên cũ.

Trong cấu hình thật, kiểm tra `service.name`, `span.name`, `span.kind` và status code được tạo nhất quán. Không loại dimension status code nếu Jaeger cần nó để phân biệt error spans. Đặc biệt, tránh loại `status.code` khỏi connector chỉ để giảm nhãn; tài liệu SPM của Jaeger dùng nhãn này để tính error rate.

## 8. Dimension, span kind và cardinality

SpanMetrics Connector tạo các dimension chung, thường gồm:

- `service.name`
- `span.name`
- `span.kind`
- `status.code` (một số cấu hình/feature gate dùng `otel.status_code`)
- `collector.instance.id`

Các dimension bổ sung có thể lấy từ span attributes hoặc Resource attributes. Chỉ thêm dimension có tập giá trị giới hạn và có nhu cầu lọc/nhóm thực tế. Jaeger SPM 2.23 không hỗ trợ truy vấn các custom dimensions này như điều kiện nhóm riêng; chúng có thể được tổng hợp lại trong Monitor. Dùng custom dimension cho metrics hoặc dashboard khác nếu cần phân tích sâu hơn.

| Dimension | Đặc điểm | Khuyến nghị |
| --- | --- | --- |
| `service.name` | Ít giá trị, ổn định | Giữ |
| `span.name` theo route template | Tập operation có giới hạn | Giữ |
| `span.kind` | Tập giá trị nhỏ | Giữ |
| `status.code` | Tập giá trị nhỏ | Giữ để tính lỗi |
| `http.request.method` | GET, POST, PUT... | Có thể thêm |
| `http.route` | Route đã chuẩn hóa | Có thể thêm nếu cần |
| `request.id` | Gần như duy nhất mỗi request | Tránh |
| `user.id` | Cardinality có thể rất lớn | Tránh |
| URL chứa product ID hoặc query string | Giá trị biến thiên liên tục | Chuẩn hóa route trước khi tạo span/metric |

Cardinality tăng theo số tổ hợp dimension, không chỉ theo số tên dimension. Nếu có 100 service, 200 operation, 3 span kind, 3 status code và 10 bucket, số time series có thể tăng rất nhanh. Thêm request ID hoặc URL thô sẽ làm số chuỗi tăng theo lưu lượng, gây tốn RAM và dung lượng Prometheus.

Tên span HTTP nên dùng route template như `GET /products/{productId}`, không dùng URI thực tế như `GET /products/8f3a...`. Khi operation name có cardinality cao, sửa instrumentation hoặc dùng transform processor để chuẩn hóa trước connector. Giới hạn aggregation cardinality chỉ là biện pháp bảo vệ bổ sung, không thay thế việc đặt tên span đúng semantic convention.

## 9. Span kind và error status ảnh hưởng tới Monitor

Jaeger Monitor thường tổng hợp service/operation theo server span kind để tránh đếm đôi cả phía client lẫn server của cùng một request. Vì vậy, một service hoặc operation có thể xuất hiện trong Trace Search nhưng không xuất hiện trong Monitor nếu instrumentation chỉ phát span kind `CLIENT` hoặc `UNSPECIFIED`.

Hãy xác nhận:

- Ingress HTTP/RPC span được đặt `SERVER`.
- Outgoing HTTP/RPC span được đặt `CLIENT`.
- Status code được ghi nhận cho span có lỗi.
- Connector giữ dimension status code cần thiết.
- Tên service và operation ổn định.

Nếu trace có span status ERROR nhưng metric error không tăng, kiểm tra nhãn status trong metric exposition. Jaeger 2.23 mô tả nhãn `status_code` với giá trị lỗi `STATUS_CODE_ERROR`; tùy phiên bản connector hoặc feature gate, tên nhãn có thể khác. Cần căn chỉnh cấu hình Jaeger và Collector theo đúng phiên bản.

## 10. Histogram và truy vấn percentile trong Prometheus

Khi Prometheus nhận histogram classic, có thể tính request rate và percentile. Ví dụ với tên metric minh họa theo namespace mặc định, unit milliseconds:

~~~promql
# Request rate theo service và operation
sum by (service_name, span_name) (
  rate(traces_span_metrics_calls_total[5m])
)

# Error rate theo service và operation
sum by (service_name, span_name) (
  rate(traces_span_metrics_calls_total{status_code="STATUS_CODE_ERROR"}[5m])
)

# P95 duration theo service và operation, kết quả tính bằng milliseconds
histogram_quantile(
  0.95,
  sum by (le, service_name, span_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
)
~~~

Tên label Prometheus có thể được chuẩn hóa từ OTel attribute, ví dụ `service.name` thành `service_name`, `span.name` thành `span_name`. Hãy kiểm tra `/metrics` exposition hoặc Prometheus label browser để dùng đúng tên trong truy vấn.

Với unit seconds, Prometheus có thể cung cấp metric `traces_span_metrics_duration_seconds_bucket` và kết quả percentile tính bằng seconds. Đừng nhân/chia 1.000 hai lần. Tuy nhiên, việc Prometheus query được metric seconds không đồng nghĩa Jaeger 2.23 SPM đã được cấu hình để đọc tên đó; đối chiếu log Jaeger Query và quy tắc normalization trước khi dùng nó cho Monitor. Khi chuyển dashboard giữa milliseconds và seconds, cập nhật cả tên metric, trục biểu đồ, alert threshold và cách diễn giải SLO.

Histogram percentile là ước lượng từ bucket. Nếu bucket quá rộng quanh ngưỡng quan trọng, P95 có thể nhảy giữa hai ranh giới và không thể mô tả chính xác thay đổi nhỏ. Chọn bucket theo mục tiêu đo, không chỉ theo độ mịn mong muốn.

## 11. Cấu hình trực tiếp Elasticsearch/OpenSearch

Jaeger 2.23 cũng hỗ trợ tính SPM trực tiếp từ Elasticsearch hoặc OpenSearch. Trong kiến trúc này, `jaeger_storage` khai báo metrics backend dùng cùng cấu hình backend trace; `jaeger_query` trỏ cả trace storage và metrics storage tới cùng backend.

Ví dụ cấu trúc:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &es_config
        elasticsearch:
          # endpoint, authentication, TLS và index settings
          # được khai báo theo môi trường triển khai
          ...
    metric_backends:
      elasticsearch_trace_storage: *es_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage
~~~

Ví dụ chỉ minh họa mối liên kết giữa hai extension; phần `...` phải được thay bằng cấu hình Elasticsearch thực tế và đúng schema của Jaeger 2.23. Với OpenSearch, dùng component `opensearch` và cùng nguyên tắc tham chiếu backend.

Ở phương án trực tiếp, không cần SpanMetrics Connector, Prometheus exporter hoặc bộ bucket duration do connector tạo. Nếu chọn kiến trúc này chỉ để bật Monitor, không thêm một metrics pipeline song song nếu chưa có nhu cầu vận hành rõ ràng. Cần cân nhắc tải truy vấn trực tiếp lên trace storage và khả năng backend được hỗ trợ.

## 12. Bật Monitor và kiểm tra kết nối

Sau khi cấu hình metrics store, bật menu Monitor trong UI theo cấu hình Jaeger:

~~~text
monitor.menuEnabled=true
~~~

Với phương án Prometheus, Collector exporter và Prometheus scrape endpoint phải hoạt động. Ví dụ Collector mở metrics ở cổng `8889`; Prometheus scrape cổng này; Jaeger Query truy vấn Prometheus qua endpoint nội bộ. Không nhầm cổng metrics do SpanMetrics Connector export với endpoint telemetry nội bộ của Jaeger. Có thể dùng cổng `8888` cho Jaeger internal telemetry và `8889` cho metrics của connector.

Kiểm tra lần lượt:

1. Ứng dụng gửi span tới OTLP receiver.
2. Jaeger lưu trace thành công.
3. SpanMetrics Connector nhận span và phát `calls` cùng `duration`.
4. Prometheus scrape được endpoint Collector và có time series tương ứng.
5. Jaeger Query kết nối được metrics backend.
6. Jaeger UI đã bật Monitor và truy vấn đúng service/operation.

Metric nội bộ Jaeger có thể giúp kiểm tra query tới metrics store, ví dụ `jaeger_metricstore_requests_total` và `jaeger_metricstore_latency_bucket`. Tên metric và nhãn có thể thay đổi theo phiên bản; xem endpoint telemetry thực tế thay vì giả định một chuỗi cố định.

## 13. Troubleshooting bucket, unit và metric name

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Prometheus có `calls_total` nhưng Monitor trống | Jaeger đang tìm `calls` | Bật `normalize_calls: true` và xác minh query |
| Có histogram nhưng Jaeger không đọc được | Tên `duration_*_bucket` khác tên Jaeger mong đợi | Bật `normalize_duration: true`; kiểm tra unit và namespace |
| Latency lệch 1.000 lần | Collector và dashboard/Jaeger hiểu khác milliseconds và seconds | Kiểm tra `histogram.unit`, hậu tố metric và đơn vị trục |
| Không thấy percentile hoặc histogram | Connector chưa được nối vào metrics pipeline hoặc histogram bị disable | Kiểm tra traces exporter và metrics receiver của connector |
| Request rate có nhưng error rate bằng 0 | Thiếu status dimension hoặc span status không được đặt ERROR | Kiểm tra `status.code`/`otel.status_code` và không exclude nhãn cần thiết |
| Service có trong Trace Search nhưng thiếu trong Monitor | Span kind không phải SERVER hoặc bị UNSPECIFIED | Kiểm tra instrumentation và span kind |
| Monitor thiếu một số operation | Operation name có cardinality cao hoặc span kind bị lọc | Kiểm tra span name, route template và loại span |
| Prometheus không có series mới | Scrape sai endpoint, connector không nhận span hoặc exporter lỗi | Kiểm tra Collector logs, `/metrics` và Prometheus targets |
| Jaeger trả lỗi khi truy vấn metrics | Endpoint, TLS, auth hoặc backend metric store sai | Kiểm tra `metric_backends`, credentials, network và log Query |
| P95 dao động mạnh quanh một ngưỡng | Bucket quá thưa ở vùng latency quan trọng | Thêm bucket quanh SLO và đánh giá lại cardinality |

Một quy trình chẩn đoán hiệu quả:

1. Kiểm tra metric thô tại endpoint Collector.
2. Kiểm tra time series trong Prometheus bằng tên thực tế.
3. Xác nhận hậu tố `_total`, `_milliseconds_bucket` hoặc `_seconds_bucket`.
4. So sánh các label `service_name`, `span_name`, `span_kind`, `status_code`.
5. Kiểm tra `normalize_calls` và `normalize_duration` trong Jaeger metric backend.
6. Xem log Jaeger Query để biết tên PromQL mà nó thực sự gửi.
7. Kiểm tra `jaeger_metricstore_requests_total` để phân biệt query thành công và thất bại.

Không đổi đồng thời bucket, unit, namespace và normalizer khi chưa ghi nhận metric hiện tại. Hãy thay từng phần, xác minh lại exposition và query để biết chính xác thay đổi nào giải quyết vấn đề.

## 14. Bài thực hành

Triển khai Jaeger v2.23 với Collector và Prometheus cho một ứng dụng checkout. Gửi span có Resource `service.name=checkout`, span kind `SERVER`, operation theo route template, status OK và ERROR, cùng các duration khác nhau.

Thực hiện:

1. Cấu hình SpanMetrics Connector với explicit buckets và `histogram.unit: ms`.
2. Nối connector vào traces pipeline và metrics pipeline; cấu hình Prometheus scrape endpoint.
3. Kiểm tra `calls_total`, `duration_milliseconds_bucket`, `duration_milliseconds_count` và `duration_milliseconds_sum`.
4. Bật `normalize_calls` và `normalize_duration` ở Jaeger Prometheus metric backend.
5. Bật Monitor và xác nhận request rate, error rate, P50/P75/P95 xuất hiện.
6. Thay unit sang seconds trong môi trường thử nghiệm; kiểm tra metric name và giá trị mới. Xác minh Jaeger Query có truy vấn đúng hậu tố seconds hay không; nếu chưa hỗ trợ trong phiên bản đang dùng, giữ SPM ở milliseconds hoặc chuyển đổi metric trước khi Jaeger đọc.
7. Thay bucket để có nhiều ranh giới quanh SLO 300 ms; so sánh độ chi tiết percentile và số time series.
8. Loại thử status dimension trong môi trường lab để quan sát tác động tới error rate, sau đó khôi phục cấu hình đúng.
9. Đổi tên connector từ `spanmetrics` sang `span_metrics` nếu bản Collector yêu cầu, cập nhật mọi tham chiếu pipeline và khởi động lại để xác nhận cấu hình hợp lệ.

Người học hoàn thành khi giải thích được bucket tích lũy, phân biệt milliseconds với seconds, nhận diện tên metric trước/sau Prometheus exporter, cấu hình được hai normalizer của Jaeger và khoanh vùng được lỗi khi metrics đã có trong Prometheus nhưng tab Monitor vẫn trống.

## 15. Tài liệu tham khảo

- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): hai kiến trúc SPM, SpanMetrics Connector, metric names, normalizers và troubleshooting.
- [OpenTelemetry Collector Contrib – Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector): histogram buckets, unit, metric namespace, dimensions và thay đổi tên connector.
- [OpenTelemetry Collector Contrib – Service Graph Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector): metrics request, error và latency cho service graph.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): bucket tích lũy, count, sum và ước lượng quantile.
- [OpenTelemetry – Metrics semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/metrics/): quy ước metric và đơn vị đo.
