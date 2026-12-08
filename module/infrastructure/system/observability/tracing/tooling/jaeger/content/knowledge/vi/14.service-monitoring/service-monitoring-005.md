# Tạo metric trước bằng spanmetrics connector và kho tương thích PromQL

Trace cho biết một request đã đi qua những span nào và mỗi thao tác mất bao lâu. Metric giúp theo dõi xu hướng liên tục: tốc độ request, tỷ lệ lỗi và phân bố độ trễ theo service hoặc operation. Với Jaeger v2, có thể tạo metric từ trace bằng spanmetrics connector của OpenTelemetry Collector, sau đó gửi metric tới một kho tương thích Prometheus để truy vấn bằng PromQL.

Connector này chuyển thông tin span thành các metric tổng hợp theo những chiều được chọn. Mô hình thường được gọi là RED metrics:

- **Rate:** số lời gọi hoặc span được quan sát trong một đơn vị thời gian.
- **Errors:** số hoặc tỷ lệ span có trạng thái lỗi.
- **Duration:** phân bố thời lượng span, thường được lưu dưới dạng histogram.

Metric được tạo từ span giúp nối giám sát liên tục với điều tra chi tiết. Dashboard có thể phát hiện service tăng latency hoặc error rate; người vận hành sau đó mở trace tương ứng trong Jaeger để xem dependency và span gây chậm. Cần nhớ rằng metric phản ánh những span mà connector thực sự nhận được. Sampling, filter và lỗi ingest trước connector đều có thể làm số liệu thiếu hoặc lệch.

## 1. Kiến trúc từ span tới PromQL

Spanmetrics connector hoạt động như một cầu nối giữa pipeline traces và pipeline metrics. Trong pipeline trace, connector được tham chiếu như một exporter. Trong pipeline metrics, cùng connector được tham chiếu như một receiver. Connector tổng hợp span thành metric rồi chuyển metric sang exporter metrics.

~~~text
Ứng dụng OpenTelemetry
          |
          | OTLP traces
          v
Jaeger v2 / Collector pipeline
          |
          +------------------------------+
          |                              |
          v                              v
Jaeger storage exporter          spanmetrics connector
          |                              |
          v                              | metrics
    Trace storage                        v
          |                       Metrics pipeline
          v                              |
    Jaeger Query                         v
          |                       Prometheus exporter
          v                              |
       Jaeger UI                         v
                                  Prometheus scrape
                                         |
                                         v
                                Prometheus-compatible
                                   metrics storage
                                         |
                                         v
                                    PromQL
~~~

Jaeger lưu trace để truy vấn từng request. Prometheus-compatible backend lưu chuỗi thời gian metric để vẽ biểu đồ, tính tỷ lệ và tạo cảnh báo. Đây là hai loại dữ liệu bổ trợ nhau; spanmetrics connector không biến Prometheus thành trace storage và cũng không thay thế Jaeger Query.

Trong mô hình scrape, Collector mở endpoint Prometheus exposition và Prometheus chủ động scrape endpoint đó. Trong mô hình push, một exporter như Prometheus Remote Write có thể gửi metric tới backend tương thích remote-write. Chọn một cách dựa trên kiến trúc, bảo mật và khả năng của backend.

## 2. Spanmetrics connector tạo ra metric gì?

Spanmetrics connector tổng hợp span thành một số loại metric phổ biến:

| Metric logic | Loại metric | Mục đích |
|---|---|---|
| Calls | Counter | Đếm số span/lời gọi được quan sát |
| Duration | Histogram | Phân bố thời lượng span |
| Events | Counter tùy chọn | Đếm event trên span nếu cấu hình bật |

Metric calls hỗ trợ tính request rate và số lượng thao tác. Khi kết hợp với dimension trạng thái span, có thể tính số span lỗi và tỷ lệ lỗi. Histogram duration hỗ trợ tính quantile như p50, p95 hoặc p99, đồng thời có thể so sánh latency theo service, operation, span kind hoặc các thuộc tính bổ sung.

Các dimension mặc định thường tập trung vào danh tính service, tên span, loại span và trạng thái. Tùy phiên bản connector, tên metric, đơn vị duration, label và dimension mặc định có thể khác. Luôn kiểm tra endpoint metric thực tế và schema của component trong Jaeger v2 image đang chạy trước khi viết dashboard.

### Vì sao dùng histogram?

Histogram giữ các bucket đếm số quan sát có duration nhỏ hơn hoặc bằng từng ngưỡng, cùng tổng số quan sát và tổng duration. PromQL có thể dùng histogram_quantile() để ước lượng percentile từ bucket.

Histogram phù hợp cho latency vì trung bình có thể che khuất tail latency. Ví dụ, phần lớn request có thể hoàn tất trong 30 ms nhưng một tỷ lệ nhỏ mất vài giây. p95/p99 giúp phát hiện nhóm request chậm này.

## 3. Cấu hình spanmetrics connector

Ví dụ sau minh họa cấu hình connector, Prometheus exporter và hai pipeline traces/metrics. Storage dùng memory để đơn giản hóa ví dụ; môi trường thật cần thay bằng backend trace bền vững được Jaeger v2 hỗ trợ.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local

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
    spike_limit_mib: 256
  batch:
    send_batch_size: 1024
    timeout: 1s

connectors:
  spanmetrics:
    namespace: traces_span_metrics
    metrics_flush_interval: 15s
    histogram:
      explicit:
        buckets:
          - 5ms
          - 10ms
          - 25ms
          - 50ms
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2.5s
          - 5s
    dimensions:
      - name: http.request.method
      - name: http.response.status_code
    exemplars:
      enabled: true

exporters:
  jaeger_storage_exporter:
    trace_storage: local
  prometheus:
    endpoint: 0.0.0.0:8889
    namespace: traces_span_metrics

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

Đường đi của dữ liệu:

1. OTLP receiver nhận span từ SDK hoặc agent.
2. Trace pipeline xử lý dữ liệu bằng memory limiter và batch.
3. Jaeger storage exporter ghi trace vào backend.
4. Spanmetrics connector tổng hợp span thành calls, duration và các metric được bật.
5. Metrics pipeline nhận metric từ connector.
6. Prometheus exporter công bố metric tại endpoint cổng 8889.
7. Prometheus scrape endpoint đó và lưu chuỗi thời gian để truy vấn PromQL.

Đây là ví dụ về cách nối hai pipeline, không phải cấu hình production hoàn chỉnh. Jaeger v2 image phải chứa spanmetrics connector và Prometheus exporter. Không phải mọi Jaeger distribution đều đóng gói cùng một tập component OpenTelemetry Collector. Kiểm tra danh sách component và schema theo đúng image/tag/digest. Các trường cấu hình của connector cũng có thể thay đổi theo release.

Nếu backend dùng Prometheus Remote Write, thay exporter scrape bằng exporter remote-write phù hợp và cấu hình endpoint, TLS, xác thực cùng queue/retry theo tài liệu component. Không khai báo cả hai kiểu xuất nếu không có nhu cầu rõ ràng.

## 4. Kiểm tra metric endpoint trước khi cấu hình dashboard

Sau khi Collector khởi động, xác minh endpoint metric đang lắng nghe và Prometheus có thể truy cập:

~~~text
http://<collector-service>:8889/metrics
~~~

Trong output, tìm các metric thuộc namespace đã cấu hình. Với Prometheus exporter, tên metric có thể được chuẩn hóa từ tên OTLP; dấu chấm thường được đổi thành dấu gạch dưới và counter/histogram có hậu tố theo quy tắc Prometheus.

Ví dụ tên thường gặp khi dùng namespace traces_span_metrics có thể giống:

~~~text
traces_span_metrics_calls_total
traces_span_metrics_duration_milliseconds_bucket
traces_span_metrics_duration_milliseconds_sum
traces_span_metrics_duration_milliseconds_count
~~~

Đây là tên minh họa. Tên thực tế phụ thuộc phiên bản connector, unit, namespace và quy tắc chuyển đổi của exporter. Trước khi viết PromQL, xác nhận:

- Tên metric chính xác.
- Label names và label values.
- Unit của duration.
- Metric type là counter, histogram hay gauge.
- Metric có xuất hiện sau khi gửi trace mẫu hay không.

Nếu endpoint không có metric, kiểm tra component có được build vào image, connector có được khai báo và nối vào traces pipeline, metrics pipeline có tham chiếu connector, và span có thực sự tới được connector hay không.

## 5. Cấu hình Prometheus scrape

Với Prometheus scrape model, cấu hình một scrape job trỏ tới endpoint Prometheus exporter:

~~~yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - jaeger-collector.monitoring.svc.cluster.local:8889
~~~

Tên DNS là ví dụ cho Kubernetes Service. Trong môi trường khác, dùng địa chỉ và port có thể truy cập từ Prometheus. Nếu Collector có nhiều replica, cần scrape tất cả endpoint hoặc dùng cơ chế discovery phù hợp để không bỏ sót metric của replica.

Nếu dùng Prometheus Operator, có thể khai báo ServiceMonitor hoặc PodMonitor thay vì static_configs. Khi đó, selector, namespace, port name và label của Service phải khớp với resource monitor. Xác nhận Prometheus target ở trạng thái UP và metric có sample mới.

Scrape interval cần phù hợp với metrics_flush_interval của connector. Nếu connector flush mỗi 15 giây nhưng Prometheus scrape mỗi 60 giây, metric vẫn có thể được thu thập, song độ trễ hiển thị tăng và các đợt flush trung gian không được quan sát như các mẫu riêng. Đặt hai khoảng có chủ đích và kiểm tra độ trễ end-to-end.

## 6. Ví dụ PromQL cho RED metrics

Các truy vấn dưới đây giả định metric names đã được xác minh theo ví dụ namespace và exporter ở trên. Label có thể được đổi tên hoặc khác giá trị giữa các phiên bản; điều chỉnh truy vấn dựa trên /metrics thực tế.

### Request rate theo service

~~~promql
sum by (service_name) (
  rate(traces_span_metrics_calls_total[5m])
)
~~~

rate() tính tốc độ tăng trung bình của counter trên cửa sổ 5 phút. Kết quả gần với số span mỗi giây theo từng service. Metric calls được tạo từ span, vì vậy cần xác định loại span nào đang được đếm; nếu CLIENT và SERVER đều được ghi, cùng một thao tác phân tán có thể tạo nhiều span.

### Error rate theo service

~~~promql
sum by (service_name) (
  rate(traces_span_metrics_calls_total{status_code="Error"}[5m])
)
/
sum by (service_name) (
  rate(traces_span_metrics_calls_total[5m])
)
~~~

Truy vấn minh họa tỷ lệ span có trạng thái Error trên tổng span. Xác nhận label trạng thái thực tế và giá trị của nó trên metric endpoint; có bản có thể dùng tên label hoặc value khác. Có thể nhân kết quả với 100 để hiển thị phần trăm.

Khi tổng rate bằng 0, phép chia có thể không có kết quả hữu ích. Dashboard có thể dùng clamp_min() hoặc điều kiện để tránh hiển thị NaN/Inf, nhưng cần giữ đúng ý nghĩa “không có dữ liệu” thay vì tự động hiển thị 0% lỗi.

### p95 duration theo service

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
)
~~~

Nếu histogram metric có unit milliseconds như tên ví dụ, kết quả cũng ở milliseconds. Nếu connector/exporter công bố unit khác, đổi ngưỡng và nhãn dashboard cho phù hợp. Khi tính quantile, phải giữ label le để Prometheus biết bucket boundary.

### p99 theo operation

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service_name, span_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
)
~~~

Query theo span_name giúp tìm operation có tail latency cao. Không thêm quá nhiều dimension tùy ý vì mỗi tổ hợp label tạo một chuỗi thời gian riêng.

### Tổng số span trong cửa sổ

~~~promql
sum by (service_name) (
  increase(traces_span_metrics_calls_total[1h])
)
~~~

increase() ước lượng số span tăng thêm trong một giờ, có xử lý counter reset. Kết quả không nhất thiết bằng số request HTTP của người dùng vì span có thể đại diện cho nhiều loại thao tác, bao gồm CLIENT, SERVER, INTERNAL, producer và consumer.

## 7. Chọn histogram bucket theo workload

Histogram bucket quyết định độ chi tiết của percentile. Nếu mọi bucket đều thấp hơn latency thực tế, p95 có thể bị giới hạn ở bucket cuối hoặc khó diễn giải. Nếu bucket quá rộng, dashboard không phân biệt được các mức latency gần nhau.

Ví dụ chọn bucket:

| Loại workload | Dải bucket cần cân nhắc |
|---|---|
| Cache hoặc service nội bộ rất nhanh | Vài ms tới vài trăm ms |
| API đồng bộ | Vài ms tới vài giây |
| Database hoặc RPC có tail latency dài | Vài ms tới nhiều giây |
| Batch/background job | Vài giây tới vài phút, tùy tác vụ |

Hãy chọn bucket dựa trên SLO và phân bố thực tế. Nếu SLO API là p95 dưới 300 ms, cần bucket đủ chi tiết quanh 100–500 ms. Nếu hệ thống có job kéo dài vài phút, bucket chỉ tới 5 giây không phù hợp.

Histogram bucket là cấu hình có ảnh hưởng đến số chuỗi thời gian và độ chính xác quantile. Thay đổi bucket giữa các collector replica hoặc giữa các phiên bản triển khai có thể làm dữ liệu khó tổng hợp. Rollout cấu hình đồng nhất và đánh giá dashboard sau thay đổi.

## 8. Cardinality: giới hạn dimension có kiểm soát

Mỗi dimension được thêm vào metric tạo ra nhiều tổ hợp label. Nếu dimension có giá trị gần như duy nhất cho từng request, số chuỗi thời gian có thể tăng rất nhanh.

Dimension nên cân nhắc:

- service.name: thường có cardinality vừa phải nếu tên service ổn định.
- span.name: hữu ích cho operation, nhưng tránh tên chứa ID động.
- span.kind: số giá trị nhỏ.
- status.code: số giá trị nhỏ.
- http.request.method: số giá trị thường nhỏ.
- http.response.status_code: số giá trị có giới hạn.
- deployment.environment.name: hữu ích khi phân biệt môi trường.

Dimension nên tránh:

- trace_id hoặc span_id.
- user_id, session_id, order_id hoặc request_id.
- URL đầy đủ có path parameter hoặc query string động.
- SQL statement nguyên văn.
- IP client hoặc giá trị tùy ý có số lượng lớn.
- Exception message hoặc nội dung request.

Không đưa trace ID vào label Prometheus. Trace ID có cardinality rất cao; việc này có thể làm tăng RAM, disk, index và chi phí query đến mức metrics backend không còn ổn định. Dùng exemplar hoặc log/trace link để nối metric với trace cụ thể.

Theo dõi số series, số label combinations, memory của Collector và dung lượng metrics backend sau khi thêm dimension. Nếu cardinality tăng đột biến, xác định dimension nào tạo ra giá trị động và loại bỏ hoặc chuẩn hóa nó.

## 9. Exemplars: nối metric với trace

Exemplar là mẫu tham chiếu gắn với một điểm đo trong metric, thường chứa trace ID và span ID. Khi metrics backend, scraper và giao diện dashboard hỗ trợ exemplar, người vận hành có thể chọn điểm p95 hoặc bucket có exemplar rồi mở trace tương ứng trong Jaeger.

Luồng điều tra:

1. Dashboard hiển thị p95 tăng hoặc error rate bất thường.
2. Người vận hành chọn một exemplar ở khoảng thời gian đó.
3. Giao diện đọc trace ID/span ID trong exemplar.
4. Link mở Jaeger với trace ID tương ứng.
5. Người vận hành xem span, dependency, event và status để tìm nguyên nhân.

Exemplar không thay thế metric và không lưu toàn bộ trace. Nó là liên kết tới một ví dụ cụ thể. Việc sử dụng cần bật ở connector/exporter và được backend hỗ trợ lưu/hiển thị. Prometheus-compatible không đồng nghĩa mọi sản phẩm hoặc phiên bản đều có cùng khả năng exemplar; kiểm tra tính năng của backend và dashboard.

## 10. Sampling ảnh hưởng metric span như thế nào?

Spanmetrics connector chỉ đếm những span mà nó nhận được. Nếu SDK head sampling loại trace trước khi gửi, connector không thể tính calls hoặc duration cho trace đó. Nếu Collector tail sampling hoặc filter chạy trước spanmetrics connector, metric cũng chỉ phản ánh phần span còn lại sau xử lý.

Điều này ảnh hưởng cách diễn giải:

- Request rate từ spanmetrics có thể thấp hơn traffic thực tế nếu có sampling.
- Error rate có thể bị lệch nếu sampling không giữ trace lỗi với xác suất tương đương trace bình thường.
- p95/p99 có thể không đại diện cho toàn bộ workload nếu sampler ưu tiên hoặc loại các nhóm trace nhất định.
- Filter health check hoặc span nội bộ làm thay đổi định nghĩa “request” được đếm.

Nếu cần metric RED đại diện cho mọi request, hãy đặt spanmetrics connector trên đường dữ liệu nhận đủ span trước sampling/filter có thể loại chúng, hoặc tạo một nhánh metrics riêng. Nếu muốn metrics phản ánh đúng tập trace được giữ trong Jaeger, đặt connector sau chính sách sampling tương ứng. Ghi rõ metric đang đại diện cho toàn bộ traffic hay chỉ sampled traces.

Khi tạo nhánh riêng, receiver có thể được tham chiếu trong nhiều pipeline. Cần đánh giá tải CPU/memory tăng thêm, thứ tự processor và chính sách redaction. Không mặc định một connector ở cuối pipeline sau tail sampling sẽ đại diện cho toàn bộ traffic.

## 11. Tách metric generation khỏi trace storage

Một triển khai có thể cần lưu mọi trace được phép vào Jaeger, đồng thời tạo metric trước một bước filter hoặc sampling. Có thể tách thành hai pipeline:

~~~yaml
service:
  pipelines:
    traces/jaeger:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
    traces/metrics:
      receivers: [otlp]
      processors: [memory_limiter/metrics]
      exporters: [spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

Đoạn trên chỉ minh họa ý tưởng tách đường metrics và storage. Cần khai báo các instance processor riêng, connector và exporters đầy đủ; xác minh receiver dùng chung và semantics của bản Collector. Hai pipeline nhận cùng OTLP đầu vào, vì vậy mỗi span được xử lý hai lần ở hai nhánh. Đánh giá năng lực và đảm bảo cả hai nhánh áp dụng chính sách bảo vệ dữ liệu phù hợp.

Không dùng hai pipeline chỉ để né một vấn đề cấu hình mà chưa hiểu luồng dữ liệu. Việc tách nhánh cần có mục tiêu đo rõ ràng: metrics toàn traffic, metrics sau filter hay metrics của trace được lưu. Ghi định nghĩa đó trong dashboard và runbook.

## 12. Metric không thay thế trace

Spanmetrics tạo số liệu tổng hợp, không giữ đầy đủ parent-child relationship, event, link và attribute của từng request. PromQL có thể chỉ ra service hoặc operation có latency tăng, nhưng không giải thích đầy đủ nguyên nhân.

| Câu hỏi | Nguồn phù hợp |
|---|---|
| Request rate tăng bao nhiêu? | Calls counter và PromQL |
| Error rate theo service? | Calls theo status dimension |
| p95/p99 duration? | Histogram và histogram_quantile |
| Request cụ thể gọi dependency nào? | Trace trong Jaeger |
| Span nào ghi exception? | Trace span events/status |
| Quan hệ parent-child hoặc async link? | Trace context và span graph |
| CPU/memory của service? | Host/container/application metrics |

Metric cho xu hướng và cảnh báo; trace cho điều tra từng request. Kết hợp hai nguồn giúp phát hiện nhanh và khoanh vùng sâu hơn.

## 13. Chẩn đoán khi metric không xuất hiện

Nếu Prometheus không có metric spanmetrics, kiểm tra theo đường đi:

1. **Ứng dụng:** SDK có tạo và export span không? Endpoint OTLP có đúng không?
2. **Receiver:** Jaeger v2 có nhận span không? Có lỗi protocol, TLS hoặc request size không?
3. **Trace pipeline:** connector có được tham chiếu trong exporters của traces pipeline không?
4. **Connector:** component có trong image và cấu hình có được parse không?
5. **Metrics pipeline:** connector có được tham chiếu trong receivers của metrics pipeline không?
6. **Prometheus exporter:** endpoint có bind đúng địa chỉ/port và trả metric không?
7. **Scrape:** target có UP, scrape errors bằng 0 và sample mới không?
8. **Query:** metric name, label và PromQL có khớp dữ liệu thực tế không?

Nếu trace có trong Jaeger nhưng metric không có, tập trung vào connector và metrics pipeline. Nếu metric có ở endpoint nhưng không có trong Prometheus, kiểm tra scrape target và network. Nếu Prometheus có metric nhưng query trả rỗng, kiểm tra tên metric, label, time range và counter rate window.

## 14. Chẩn đoán số liệu sai hoặc bất thường

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Calls thấp hơn request count | SDK sampling, filter, span kind hoặc metric chỉ đếm một tập span | Xác nhận sampling và định nghĩa metric |
| Calls cao hơn request count | Một request tạo nhiều span; CLIENT và SERVER đều được đếm | Nhóm theo span.kind và service |
| Error rate luôn bằng 0 | Status không được ghi hoặc label value sai | Xem status.code dimension trên endpoint |
| p95 không đổi dù trace chậm | Bucket không phù hợp, scrape/flush chậm hoặc sampling lệch | Kiểm tra histogram bucket, flush interval và sampling |
| p95 luôn chạm bucket cao nhất | Latency vượt bucket cuối | Bổ sung bucket cao hơn theo SLO |
| Số series tăng đột biến | Dimension cardinality cao hoặc label động | Kiểm tra label values và bỏ ID động |
| Metric mất sau restart | Collector dùng aggregation state trong bộ nhớ | Xem behavior flush và scrape; không coi connector là persistent queue |
| Exemplar không có link | Backend/dashboard chưa hỗ trợ hoặc chưa bật | Kiểm tra connector, exporter và metrics backend |
| Một replica có metric, replica khác không | Cấu hình/image hoặc scrape discovery không đồng nhất | So sánh digest, config hash và targets |

Metric từ span có thể được flush theo chu kỳ. Khi Collector restart, trạng thái aggregation đang giữ trong bộ nhớ có thể mất trước lần flush kế tiếp. Prometheus scrape cũng có thể bỏ lỡ endpoint nếu pod bị thay thế hoặc discovery chưa cập nhật. Theo dõi replica, flush interval và scrape target để phân biệt mất metric tạm thời với lỗi ingest.

## 15. Cảnh báo dựa trên PromQL

Ví dụ cảnh báo p95 vượt 500 ms trong 10 phút:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
) > 500
~~~

Ví dụ cảnh báo error ratio vượt 2%:

~~~promql
(
  sum by (service_name) (
    rate(traces_span_metrics_calls_total{status_code="Error"}[5m])
  )
  /
  sum by (service_name) (
    rate(traces_span_metrics_calls_total[5m])
  )
) > 0.02
~~~

Đây là điều kiện truy vấn minh họa; alert rule thực tế cần có for, xử lý no-data, nhãn môi trường, ngưỡng theo SLO và xác nhận metric/label name của backend. Không dùng cảnh báo trên metric đã sampling như thể đó là tỷ lệ lỗi tuyệt đối nếu sampling policy có thể thiên lệch theo status.

Để tránh cảnh báo nhiễu, có thể yêu cầu số lượng span tối thiểu trong cửa sổ:

~~~promql
sum by (service_name) (
  increase(traces_span_metrics_calls_total[5m])
) > 100
~~~

Ngưỡng 100 chỉ là ví dụ. Chọn ngưỡng theo lưu lượng bình thường và đặc tính service. Với service ít traffic, dùng cửa sổ dài hơn hoặc điều kiện khác thay vì bỏ qua hoàn toàn cảnh báo.

## 16. Vận hành trong Kubernetes

Trong Kubernetes, Prometheus cần truy cập được endpoint exporter trên các collector pod hoặc Service. Hãy kiểm tra:

- Collector Service công bố đúng metrics port, ví dụ 8889.
- Prometheus target discovery bao phủ các replica cần scrape.
- NetworkPolicy cho phép Prometheus tới collector metrics endpoint.
- Endpoint chỉ được mở trong mạng monitoring cần thiết; không công khai tùy tiện.
- ConfigMap và image digest giống nhau trên các replica.
- Resource requests/limits tính cả trace processing và metric aggregation.
- Readiness phản ánh tiến trình đã khởi động connector và exporter.
- Scrape interval tương thích với metrics flush interval.

Ví dụ Service metrics nội bộ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-spanmetrics
  labels:
    app: jaeger
spec:
  selector:
    app: jaeger
  ports:
    - name: metrics
      port: 8889
      targetPort: 8889
      protocol: TCP
~~~

Selector và label cần khớp với pod thực tế. Nếu dùng Service chung cho nhiều replica, Prometheus có thể scrape một endpoint tại mỗi lần resolve tùy discovery; để thu thập mọi replica, dùng PodMonitor/ServiceMonitor hoặc discovery phù hợp. Tránh chỉ scrape một load-balanced ClusterIP nếu mục tiêu là thu metric riêng của từng collector replica.

## 17. Checklist triển khai

Trước khi đưa spanmetrics vào production:

- Jaeger v2 image/build chứa spanmetrics connector và exporter cần thiết.
- Trace pipeline tham chiếu connector trong danh sách exporters.
- Metrics pipeline tham chiếu connector trong danh sách receivers.
- Định nghĩa metric: calls, duration, events và span kinds được đếm.
- Histogram bucket phù hợp SLO và workload.
- Dimension được giới hạn; không có trace ID, user ID hoặc request ID làm label.
- Sampling/filter được đặt ở vị trí phù hợp với mục tiêu đo.
- Prometheus exporter endpoint truy cập được và target scrape ở trạng thái UP.
- PromQL dùng đúng metric name, label và duration unit đã quan sát.
- Exemplar được bật và hỗ trợ nếu cần liên kết metric với Jaeger trace.
- Collector memory, flush interval và Prometheus scrape interval được theo dõi.
- Dashboard ghi rõ metric phản ánh toàn bộ span hay chỉ sampled/filtered spans.
- Alert có ngưỡng, cửa sổ đánh giá và xử lý no-data phù hợp.

## 18. Kết luận

Spanmetrics connector giúp chuyển span thành metric RED để theo dõi calls, errors và duration bằng PromQL. Trong Jaeger v2, connector được nối như exporter của traces pipeline và receiver của metrics pipeline. Prometheus exporter có thể công bố metric để Prometheus scrape; một remote-write exporter phù hợp có thể chuyển metric tới backend tương thích khác.

Độ tin cậy của metric phụ thuộc vào vị trí connector trong pipeline, sampling, filter, dimension và histogram bucket. Hãy xác nhận metric name/label trên endpoint thực tế, kiểm soát cardinality và ghi rõ số liệu đại diện cho toàn bộ traffic hay chỉ span được giữ. Dùng metric để phát hiện xu hướng và cảnh báo, sau đó mở trace trong Jaeger để hiểu request cụ thể, dependency và nguyên nhân của latency hoặc lỗi.
