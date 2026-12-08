# Dựng SPM rồi đi từ chỉ số bất thường đến trace cụ thể

Bài học này thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**: tìm hiểu Jaeger v2 như backend truy vết phân tán, tiếp nhận trace qua OpenTelemetry/OTLP và quản lý pipeline xử lý, lưu trữ, truy vấn. Service Performance Monitoring (SPM) nối hai góc nhìn thường được vận hành riêng: số liệu tổng hợp cho biết service hoặc operation nào đang bất thường, còn trace cho biết request cụ thể đã đi qua những span nào và chậm ở đâu.

Mục tiêu của bài là dựng được SPM trong Jaeger v2, xác nhận RED metrics được tạo và truy vấn, sau đó thực hiện một cuộc điều tra từ chỉ số bất thường ở tab Monitor đến trace và span gây ra vấn đề.

## 1. SPM giúp trả lời câu hỏi gì?

SPM xuất hiện trong Jaeger UI dưới tab **Monitor**. Nó tổng hợp dữ liệu span thành các chỉ số RED:

- **Request rate:** tốc độ request theo service hoặc operation, thường biểu diễn bằng request mỗi giây.
- **Error rate:** tỷ lệ request có trạng thái lỗi theo quy tắc nhận diện của SPM.
- **Duration:** phân bố thời gian xử lý, thường hiển thị các phân vị p50, p75 và p95.

SPM có hai cấp tổng hợp. Ở cấp service, người vận hành nhìn được service nào đang có lưu lượng, lỗi hoặc latency bất thường. Ở cấp operation, có thể so sánh các endpoint hoặc thao tác trong cùng service.

Jaeger còn hiển thị chỉ số **Impact**, được tính từ latency nhân với request rate. Một operation rất chậm nhưng chỉ chạy một lần mỗi ngày có thể ít ảnh hưởng đến người dùng hơn một operation chậm vừa phải nhưng nhận hàng nghìn request mỗi giây. Impact giúp ưu tiên điều tra dựa trên cả độ chậm và lưu lượng.

SPM phù hợp cho kiểm tra sau deploy, theo dõi xu hướng, điều tra khi có cảnh báo và lập kế hoạch năng lực. Nó không thay thế hệ thống alerting: Prometheus hoặc nền tảng giám sát bên ngoài vẫn có thể phát cảnh báo, còn Jaeger Monitor giúp thu hẹp phạm vi và mở trace cụ thể để tìm nguyên nhân.

## 2. Hai cách tạo RED metrics trong Jaeger v2

Jaeger 2.23 hỗ trợ hai kiến trúc SPM. Cần chọn cách phù hợp với trace storage và hạ tầng metrics hiện có.

| Kiến trúc | Cách tạo RED metrics | Thành phần bổ sung | Backend được hỗ trợ |
|---|---|---|---|
| Pre-computing | SpanMetrics Connector tính metrics khi span đi qua pipeline | Metrics pipeline và PromQL-compatible store như Prometheus | Bất kỳ backend metrics tương thích PromQL |
| Direct to storage | Jaeger Query tính RED metrics khi người dùng truy vấn | Không cần SpanMetrics Connector hoặc metrics store riêng | Elasticsearch hoặc OpenSearch |

### 2.1. Pre-computing với SpanMetrics Connector

Connector nhận span từ traces pipeline, tổng hợp thành metrics rồi chuyển chúng sang metrics pipeline. Một exporter mở endpoint để Prometheus scrape hoặc một exporter khác gửi metrics đến hệ thống tương thích PromQL.

~~~mermaid
flowchart LR
    APP["Ứng dụng / OpenTelemetry SDK"]
    OTLP["OTLP Receiver"]
    SM["SpanMetrics Connector"]
    TRACE["Jaeger Storage Exporter"]
    TRACE_DB[("Trace storage")]
    PROM_EXP["Prometheus Exporter"]
    PROM[("Prometheus / PromQL store")]
    QUERY["Jaeger Query"]
    UI["Jaeger UI: Monitor"]

    APP --> OTLP
    OTLP --> SM
    OTLP --> TRACE
    TRACE --> TRACE_DB
    SM --> PROM_EXP
    PROM_EXP --> PROM
    TRACE_DB --> QUERY
    PROM --> QUERY
    QUERY --> UI
~~~

Ưu điểm là RED metrics được tính trước và có thể truy vấn từ metrics store. Mô hình này phù hợp khi tổ chức đã vận hành Prometheus hoặc một backend tương thích PromQL, muốn dùng metrics ở nơi khác hoặc muốn tách chi phí truy vấn metrics khỏi trace storage.

Đổi lại, cần duy trì một pipeline metrics, scrape/exporter, metrics store và cấu hình kết nối từ Jaeger Query. Phải theo dõi cả đường đi của span lẫn đường đi của metrics.

### 2.2. Direct to storage với Elasticsearch hoặc OpenSearch

Trong mô hình này, Jaeger Query tính RED metrics trực tiếp từ dữ liệu trace đã lưu trong Elasticsearch hoặc OpenSearch. Không cần SpanMetrics Connector và không cần Prometheus riêng chỉ để phục vụ SPM.

~~~mermaid
flowchart LR
    APP["Ứng dụng / OpenTelemetry SDK"]
    OTLP["OTLP Receiver"]
    EXP["Jaeger Storage Exporter"]
    DB[("Elasticsearch / OpenSearch")]
    QUERY["Jaeger Query<br/>Trace + RED query"]
    UI["Jaeger UI: Monitor"]

    APP --> OTLP
    OTLP --> EXP
    EXP --> DB
    DB --> QUERY
    QUERY --> UI
~~~

Đây là kiến trúc đơn giản hơn nếu trace storage hiện tại đã là Elasticsearch hoặc OpenSearch. Tuy nhiên, truy vấn SPM sẽ sử dụng chính backend đang phục vụ trace; cần theo dõi tải truy vấn, thời gian phản hồi và năng lực index của backend.

Direct to storage không phải chế độ chung cho mọi storage backend. Tài liệu Jaeger 2.23 giới hạn cách tính trực tiếp này ở Elasticsearch và OpenSearch. Nếu dùng Cassandra hoặc backend khác, hãy chọn mô hình pre-computing với PromQL-compatible metrics store.

## 3. Bật SPM với Prometheus và SpanMetrics Connector

Phần này dựng kiến trúc pre-computing. Ví dụ dùng Jaeger v2, Prometheus và một trace backend đã được cấu hình. Các tên backend primary và spm_metrics chỉ là tên minh họa; phải thống nhất chúng giữa các extension.

### 3.1. Khai báo metrics exporter và connector

Trong file cấu hình Jaeger, khai báo Prometheus exporter và SpanMetrics Connector:

~~~yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889

connectors:
  spanmetrics: {}
~~~

Exporter mở endpoint metrics ở cổng 8889. Prometheus sẽ scrape endpoint này. Connector tạo metrics từ span; nếu cần tùy chỉnh histogram buckets hoặc dimensions, cấu hình theo tài liệu của SpanMetrics Connector và cân nhắc cardinality trước khi thêm nhãn.

### 3.2. Nối connector vào traces và metrics pipeline

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]

  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

Trong traces pipeline, Jaeger Storage Exporter ghi trace vào primary storage, đồng thời SpanMetrics Connector nhận span để tổng hợp RED metrics. Connector trở thành receiver của pipeline metrics/spanmetrics và Prometheus Exporter công bố metrics để Prometheus scrape.

Nếu cấu hình đang có các processor như memory_limiter, attributes hoặc tail_sampling, cần hiểu vị trí của chúng trong pipeline. Connector chỉ nhìn thấy các span đến được connector. Nếu sampling hoặc filter chạy trước connector, RED metrics có thể chỉ phản ánh tập span còn lại thay vì toàn bộ request. Đừng coi số liệu đã sampling là request rate đầy đủ nếu chưa đánh giá ảnh hưởng của sampling.

### 3.3. Khai báo Prometheus làm metric backend

Trong jaeger_storage extension, khai báo metric backend dùng PromQL-compatible store:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090
~~~

Ví dụ trên dùng Elasticsearch cho trace và Prometheus cho RED metrics. Nếu môi trường dùng backend trace khác, thay phần primary bằng cấu hình storage đang vận hành. Endpoint Prometheus phải truy cập được từ Jaeger Query, không chỉ từ máy phát triển hoặc trình duyệt.

Tham chiếu hai backend trong jaeger_query:

~~~yaml
extensions:
  jaeger_query:
    traces: primary
    metrics_storage: spm_metrics
~~~

Tên primary phải trùng với backend trace đã khai báo; spm_metrics phải trùng với metric backend. Nếu tên không khớp, Jaeger Query không thể tìm đúng nơi đọc trace hoặc RED metrics.

### 3.4. Cấu hình Prometheus scrape

Ví dụ prometheus.yml:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: jaeger-spanmetrics
    static_configs:
      - targets:
          - jaeger:8889
~~~

Tên host jaeger phải phân giải được từ network namespace của Prometheus. Nếu Prometheus chạy trong Kubernetes, dùng DNS Service phù hợp. Không dùng địa chỉ localhost nếu Prometheus và Jaeger ở hai Pod hoặc hai container không chia sẻ network namespace.

### 3.5. Bật tab Monitor và internal telemetry

Cấu hình Jaeger UI để hiển thị Monitor tab:

~~~json
{
  "monitor": {
    "menuEnabled": true
  }
}
~~~

Cấu hình internal telemetry của Jaeger trên một cổng khác với endpoint scrape của SpanMetrics:

~~~yaml
service:
  telemetry:
    resource:
      service.name: jaeger
    metrics:
      level: detailed
      address: 0.0.0.0:8888
~~~

Trong ví dụ này:

- Cổng **8889** là endpoint Prometheus scrape do Prometheus Exporter của SpanMetrics mở.
- Cổng **8888** là internal telemetry của Jaeger, dùng để theo dõi các truy vấn metrics mà Jaeger Query gửi đến Prometheus.

Không dùng chung hai cổng này. Cấu hình UI, pipeline và storage là các phần riêng: bật menu Monitor không tự tạo metrics; có metrics trong Prometheus cũng không tự làm Jaeger Query biết endpoint metrics store.

## 4. Bật SPM trực tiếp trên Elasticsearch hoặc OpenSearch

Nếu primary trace storage là Elasticsearch hoặc OpenSearch, có thể dùng cùng cấu hình backend cho trace và metrics. Cách này không cần SpanMetrics Connector hoặc metrics pipeline.

Ví dụ cấu hình Elasticsearch với YAML anchor để tránh lặp lại backend settings:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &elasticsearch_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

    metric_backends:
      elasticsearch_trace_storage: *elasticsearch_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage
~~~

Với OpenSearch, cấu trúc tương tự nhưng dùng loại backend opensearch và tên backend tương ứng:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      opensearch_trace_storage: &opensearch_config
        opensearch:
          server_urls:
            - http://opensearch:9200

    metric_backends:
      opensearch_trace_storage: *opensearch_config

  jaeger_query:
    storage:
      traces: opensearch_trace_storage
      metrics: opensearch_trace_storage
~~~

Đây là các mảnh cấu hình minh họa cho phần SPM. Khi ghép vào cấu hình đầy đủ, vẫn cần khai báo receiver, processor, Jaeger Storage Exporter, query extension, UI và service pipeline theo vai trò Jaeger đang chạy. Production phải cấu hình TLS, xác thực, timeout và các thông số backend theo cụm thực tế.

Direct to storage loại bỏ một metrics pipeline riêng nhưng tăng truy vấn đọc vào Elasticsearch/OpenSearch. Theo dõi CPU, heap, search latency, thread pool, shard và dung lượng index trong lúc mở Monitor tab ở tải đại diện.

## 5. Hiểu các RED metrics và cardinality

Với kiến trúc SpanMetrics, connector tạo hai nhóm metric chính:

- **calls_total:** counter đếm span, gồm cả span lỗi. Trạng thái lỗi được phân biệt qua dimension trạng thái.
- **duration histogram:** histogram phân bố thời gian span. Tên metric có thể có namespace và đơn vị, ví dụ traces_span_metrics_duration_milliseconds_bucket.

Histogram Prometheus có các chuỗi _count, _sum và _bucket. Jaeger sử dụng dữ liệu histogram để tính các phân vị latency hiển thị trong Monitor.

SPM tập trung vào server spans theo mặc định để tránh đếm hai lần cùng một request ở cả client span và server span. Vì vậy, service hoặc operation có thể xuất hiện trong Trace Search nhưng không xuất hiện trong Monitor nếu instrumentation phát span kind là client hoặc unspecified. Hãy đặt span kind đúng theo vai trò của span thay vì thay đổi query để cố đưa mọi loại span vào bảng RED.

### 5.1. Cardinality của metrics

Mỗi operation có thể tạo nhiều time series do kết hợp status code, span kind và latency buckets. Tài liệu Jaeger đưa ra công thức ước lượng cho kiến trúc PromQL:

**Số time series ≈ số status code × số span kind × (1 + số latency bucket) × số operation**

Với mặc định được tài liệu dùng để minh họa, mức điển hình khoảng 72 time series mỗi operation và trường hợp tối đa có thể lên đến 324. Tùy chỉnh dimensions hoặc buckets sẽ thay đổi con số.

Tránh thêm các dimension có giá trị thay đổi gần như mỗi request, ví dụ:

- user ID hoặc customer ID.
- request ID, trace ID hoặc session ID.
- URL đầy đủ có path parameter.
- SQL statement hoặc chuỗi lỗi tự do.
- giá trị timestamp hoặc dữ liệu ngẫu nhiên.

Các dimension này làm tăng cardinality, tốn bộ nhớ và chi phí metrics store. SPM cũng không hỗ trợ truy vấn các custom dimensions tùy ý; các dimension ngoài bộ được hỗ trợ có thể bị gộp khi tính RED. Chỉ thêm dimension có tập giá trị nhỏ và có giá trị vận hành rõ ràng.

## 6. Chuẩn bị dữ liệu để thực hành

SPM cần span thực tế hoặc dữ liệu mô phỏng đủ đa dạng. Có thể dùng ứng dụng mẫu HotROD hoặc Microsim từ hệ sinh thái Jaeger. Trong môi trường lab, cần tạo nhiều service và operation, gồm cả request thành công, request lỗi và request chậm.

Một bộ dữ liệu tốt nên có:

- Nhiều service.name để kiểm tra tổng hợp theo service.
- Nhiều span name/operation trong cùng service.
- Server span có status OK và ERROR.
- Duration có phân bố ngắn, trung bình và dài để histogram có ý nghĩa.
- Các request đi qua nhiều service để có thể lần theo dependency.
- Traffic liên tục trong một khoảng thời gian đủ dài để Prometheus scrape và Jaeger query có dữ liệu theo lookback.

Nếu chỉ gửi vài trace rồi mở Monitor ngay, biểu đồ có thể trống hoặc không đủ điểm dữ liệu. Chờ ít nhất vài chu kỳ scrape, chọn lookback bao trùm thời điểm trace được ghi và kiểm tra giờ hệ thống giữa ứng dụng, Jaeger và Prometheus.

Có thể kiểm tra ingest bằng các metric internal của Jaeger:

~~~bash
curl -s http://jaeger:8888/metrics | grep otelcol_receiver_accepted_spans
curl -s http://jaeger:8888/metrics | grep otelcol_exporter_sent_spans
~~~

Nếu receiver accepted tăng nhưng exporter sent không tăng tương ứng, trace pipeline có thể đang gặp lỗi hoặc backlog. SPM không thể tìm ra trace mà trace storage chưa nhận được.

## 7. Thực hành: từ Monitor đến trace cụ thể

Đây là luồng điều tra chính của bài. Hãy giả định hệ thống vừa deploy phiên bản mới và có cảnh báo latency tăng ở một số request thanh toán.

### Bước 1: Mở Monitor và chọn khoảng thời gian

Mở Jaeger UI, chọn tab **Monitor**. Chọn lookback bao phủ thời điểm sự cố, ví dụ 30 phút gần nhất hoặc khoảng thời gian alert báo lỗi.

Xác nhận Monitor có dữ liệu service-level. Nếu bảng trống, chưa nên kết luận ứng dụng không có traffic. Kiểm tra cấu hình SPM, metrics backend và khoảng thời gian truy vấn trước.

### Bước 2: Tìm service bất thường

So sánh các service theo:

- Request rate có tăng hoặc giảm đột ngột không?
- Error rate có tăng sau deploy không?
- p95 latency có tăng trong khi p50 gần như không đổi không?
- Có service downstream nào có thay đổi cùng thời điểm không?

p50 thể hiện trải nghiệm của request điển hình; p95 cho biết nhóm request chậm ở đuôi phân bố. Nếu p50 ổn định nhưng p95 tăng mạnh, thường cần tìm một nhóm request bị chậm bởi retry, lock, queue, dependency hoặc dữ liệu đầu vào đặc biệt.

### Bước 3: Đi xuống operation-level

Chọn service đáng ngờ để xem các operation bên trong. So sánh calls, errors, p50/p75/p95 và Impact.

Một operation có p95 cao nhưng request rate rất thấp có thể là batch job hoặc tác vụ nền vốn chậm. Operation có p95 tăng cùng request rate cao thường đáng ưu tiên hơn vì ảnh hưởng nhiều request hơn.

Ghi lại service, operation, time range và loại bất thường. Những giá trị này sẽ dùng để thu hẹp Trace Search.

### Bước 4: Mở Trace Search từ operation

Jaeger UI có thể tạo sẵn Trace Search từ aggregation đang xem, điền service, operation và lookback period liên quan. Kiểm tra lại bộ lọc trước khi chạy tìm kiếm.

Nếu cần, bổ sung điều kiện:

- Status/error để tìm request lỗi.
- Minimum duration để tập trung vào request chậm.
- Khoảng thời gian hẹp hơn quanh thời điểm p95 tăng.
- Tag hoặc thuộc tính đã được instrumentation chuẩn hóa.

Không đặt ngưỡng duration quá cao ngay từ đầu vì có thể bỏ qua các trace chậm vừa phải nhưng có số lượng lớn. Hãy bắt đầu với khoảng thời gian và operation đã chọn, rồi điều chỉnh theo phân bố thực tế.

### Bước 5: Chọn trace đại diện và đọc span

Mở một trace lỗi hoặc trace có duration cao. Đọc timeline và span tree:

1. Xác định root span và tổng duration của request.
2. Tìm span có duration lớn hoặc nằm trên critical path.
3. Kiểm tra service, operation, span kind và status.
4. Đọc attributes và events quanh thời điểm lỗi hoặc chờ lâu.
5. Kiểm tra retry, timeout, exception, database call hoặc lời gọi HTTP đến service khác.
6. So sánh thời gian bắt đầu/kết thúc giữa span cha và span con.

Một span có duration lớn chưa chắc là nguyên nhân duy nhất. Span song song có thể chạy đồng thời; cộng duration của tất cả span con không bằng duration request. Hãy dùng quan hệ cha-con và critical path để xác định phần thời gian thực sự kéo dài request.

### Bước 6: Lần theo dependency

Nếu span chậm gọi một service khác, ghi lại downstream service và operation. Quay lại Monitor hoặc Trace Search với service đó, cùng khoảng thời gian, rồi xem RED metrics của downstream.

Tiếp tục cho đến khi tìm được điểm bất thường cụ thể như database query chậm, service timeout, queue wait, retry storm hoặc tài nguyên bị bão hòa. Một trace cho thấy đường đi của request; SPM cho biết vấn đề có lặp lại trên diện rộng hay chỉ xuất hiện ở một vài request.

### Bước 7: Đối chiếu nhiều trace

Không kết luận nguyên nhân từ một trace duy nhất. Chọn thêm một số trace trong cùng khoảng thời gian:

- Trace cùng operation nhưng thành công.
- Trace có duration gần p50.
- Trace nằm gần p95 hoặc p99.
- Trace có lỗi cùng loại.

So sánh span bất thường có xuất hiện ở tất cả trace chậm hay chỉ một nhánh. Nếu cùng một downstream span chậm trong nhiều trace, đó là dấu hiệu dependency có vấn đề. Nếu chỉ một trace có thuộc tính đầu vào đặc biệt, nguyên nhân có thể gắn với dữ liệu hoặc một nhánh xử lý riêng.

## 8. Ví dụ điều tra sự cố checkout

Giả sử sau một lần deploy, service checkout-service có các chỉ số minh họa:

| Chỉ số | Trước deploy | Sau deploy |
|---|---:|---:|
| Request rate | 420 req/s | 435 req/s |
| Error rate | 0,3% | 4,8% |
| p50 duration | 180 ms | 205 ms |
| p95 duration | 420 ms | 2.400 ms |
| Impact (p95 × request rate) | 176.400 | 1.044.000 |

Đây là số liệu giả định để thực hành, không phải số đo từ hệ thống thật. Request rate gần như ổn định nhưng error rate tăng và p95 tăng nhiều lần. Operation POST /checkout có Impact tăng rõ rệt, vì vậy nên ưu tiên điều tra operation này.

Trong Trace Search, lọc checkout-service, operation POST /checkout, khoảng thời gian sau deploy và minimum duration khoảng 1,5 giây. Mở một trace có duration 2,7 giây:

| Span | Service | Duration | Quan sát |
|---|---|---:|---|
| POST /checkout | checkout-service | 2.700 ms | Root span |
| reserve_inventory | inventory-service | 90 ms | Bình thường |
| authorize_payment | payment-service | 2.350 ms | Chậm, có retry event |
| SELECT payment_status | payment-db | 2.100 ms | Nằm trong span payment |
| publish_receipt | notification-service | 40 ms | Không phải bottleneck |

Trace gợi ý phần lớn thời gian nằm ở payment service và database. Để xác nhận, mở nhiều trace khác của cùng operation. Nếu các trace chậm đều có database span dài và retry event, nhóm vận hành có thể tập trung kiểm tra query plan, connection pool, lock hoặc thay đổi schema sau deploy.

Không kết luận chỉ từ một trace. Cần đối chiếu attributes, events, log liên quan và metrics của database trước khi thay đổi production.

## 9. Troubleshooting khi Monitor trống hoặc số liệu sai

### 9.1. Monitor tab không xuất hiện

Kiểm tra cấu hình Jaeger UI có monitor.menuEnabled=true. Việc bật menu chỉ hiển thị giao diện; vẫn phải cấu hình một trong hai kiến trúc SPM và bảo đảm Jaeger Query đọc được metrics.

### 9.2. Prometheus không có metrics từ SpanMetrics

Kiểm tra:

- Collector/Jaeger có nhận OTLP spans không.
- Traces pipeline có export sang spanmetrics không.
- Metrics pipeline có receiver spanmetrics và exporter Prometheus không.
- Prometheus có scrape đúng endpoint và target đang UP không.
- Metric names có xuất hiện và counter có tăng theo traffic không.

Một số metric cần tìm:

~~~text
traces_span_metrics_calls_total
traces_span_metrics_duration_milliseconds_bucket
~~~

Nếu hai metric này không có hoặc không tăng, vấn đề thường nằm ở Collector pipeline, receiver OTLP, scrape target hoặc upstream instrumentation.

### 9.3. Jaeger Query không đọc được Prometheus

Jaeger cần internal telemetry endpoint để theo dõi metrics store request. Dùng cổng riêng, ví dụ 8888:

~~~bash
curl -s http://jaeger:8888/metrics | grep jaeger_metricstore
~~~

Các metric đáng chú ý:

- jaeger_metricstore_requests_total
- jaeger_metricstore_latency_bucket

Những request có label result="ok" phải tăng khi Monitor đọc metrics thành công. Nếu result="err" tăng, kiểm tra log Jaeger Query, DNS, network policy, endpoint Prometheus, TLS và credential.

Nếu Jaeger kết nối Prometheus cần bearer token, cấu hình token file cho metric backend theo tài liệu phiên bản Jaeger đang dùng. Không ghi token trực tiếp vào YAML hoặc log.

### 9.4. Error span xuất hiện trong Trace Search nhưng Error Rate bằng 0

SPM cần dimension trạng thái để phân biệt span lỗi. Kiểm tra:

- Instrumentation có gán status ERROR cho span khi request lỗi không.
- SpanMetrics Connector có giữ dimension status.code không.
- Cấu hình có vô tình loại dimension này bằng exclude_dimensions không.
- Metrics thô trong Prometheus có label trạng thái lỗi không.

Nếu thiếu status dimension, Jaeger có thể đếm request nhưng không phân biệt được error series đúng cách.

### 9.5. Service có trong Trace Search nhưng không có trong Monitor

SPM mặc định truy vấn server span kind để tránh đếm hai lần cả client và server span cho cùng một request. Nếu instrumentation phát span kind là client hoặc unspecified, service/operation có thể xuất hiện trong Trace Search nhưng vắng trong Monitor.

Kiểm tra span kind ở instrumentation. Đặt SERVER cho span đại diện server xử lý request đến; đặt CLIENT cho span gọi dependency. Không đổi tất cả span thành server chỉ để làm Monitor có dữ liệu vì sẽ gây đếm trùng và làm sai RED metrics.

### 9.6. Metrics có trong Prometheus nhưng Monitor vẫn trống

Có thể tên metric mà Jaeger Query tìm khác tên do phiên bản Prometheus Exporter hoặc cách chuẩn hóa counter/histogram. Kiểm tra raw metric và log debug của Jaeger Query. Với Prometheus backend, có thể cần:

~~~yaml
metric_backends:
  spm_metrics:
    prometheus:
      endpoint: http://prometheus:9090
      normalize_calls: true
      normalize_duration: true
~~~

Hai tùy chọn normalization giúp Jaeger tìm đúng tên counter/histogram trong những trường hợp exporter thêm hậu tố _total hoặc đơn vị vào tên duration metric. Chỉ bật sau khi đối chiếu tên metric thực tế và hướng dẫn của phiên bản đang dùng.

### 9.7. Dữ liệu SPM bị thiếu hoặc lệch so với traffic thật

SPM tính từ span được ingest. Nếu SDK sampling, Collector filter hoặc exporter drop span trước khi metrics được tạo, RED metrics có thể không đại diện toàn bộ request. Kiểm tra sampling policy, filter processor, receiver refused, exporter send failure và queue.

Cũng cần kiểm tra thời gian scrape, flush interval, lookback và clock của các thành phần. Một khoảng thời gian quá ngắn hoặc vừa mới bật SPM có thể chưa có đủ bucket để tính percentile ổn định.

## 10. Kết quả cần lưu sau mỗi cuộc điều tra

Một cuộc điều tra có thể được lặp lại nếu ghi lại đủ thông tin:

| Thông tin | Nội dung cần lưu |
|---|---|
| Thời gian | Khoảng thời gian bất thường và thời điểm bắt đầu/kết thúc |
| Service | Tên service có RED metrics bất thường |
| Operation | Operation có error rate, p95 hoặc Impact đáng chú ý |
| Metrics | Request rate, error rate, p50/p75/p95 trước và trong sự cố |
| Trace ID | Một số trace lỗi, trace chậm và trace bình thường để so sánh |
| Span nghi vấn | Service, operation, duration, status, attributes và events |
| Dependency | Downstream service hoặc database liên quan |
| Giả thuyết | Nguyên nhân dự kiến và bằng chứng ủng hộ/phản bác |
| Hành động | Thay đổi được đề xuất, người phụ trách và kết quả xác minh |

Không đưa toàn bộ trace JSON vào ticket nếu không cần. Chỉ chia sẻ trace ID, span liên quan và phần attributes đã được kiểm tra dữ liệu nhạy cảm. Nếu cần gửi trace ra ngoài nhóm vận hành, dùng quy trình anonymize và kiểm soát quyền truy cập.

## 11. Checklist nghiệm thu bài thực hành

- [ ] Đã chọn kiến trúc SPM phù hợp: SpanMetrics + PromQL hoặc direct Elasticsearch/OpenSearch.
- [ ] Traces pipeline ghi span vào Jaeger storage.
- [ ] Nếu dùng SpanMetrics, connector được nối vào traces và metrics pipeline.
- [ ] Prometheus scrape đúng endpoint metrics và có raw metrics tăng theo traffic.
- [ ] Jaeger Query tham chiếu đúng trace backend và metric backend.
- [ ] Jaeger UI có monitor.menuEnabled=true.
- [ ] Monitor hiển thị service-level và operation-level RED metrics.
- [ ] Span kind được instrumentation khai báo đúng, đặc biệt server spans.
- [ ] Error spans có status dimension để tính error rate.
- [ ] Đã chọn service/operation bất thường và mở Trace Search với đúng time range.
- [ ] Đã mở trace, đọc critical path và xác định span chậm/lỗi.
- [ ] Đã đối chiếu nhiều trace và downstream dependency trước khi kết luận.
- [ ] Đã kiểm tra cardinality, sampling/filter và bảo vệ dữ liệu trace.

## Tài liệu tham khảo

- [Jaeger 2.23 — Service Performance Monitoring (SPM)](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger 2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger 2.23 — Monitoring Jaeger](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [OpenTelemetry Collector Contrib — SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [Prometheus — Metric types and histograms](https://prometheus.io/docs/concepts/metric_types/)
- [Jaeger — SPM configuration example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-spm.yaml)
- [Jaeger — SPM Elasticsearch configuration example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-spm-elasticsearch.yaml)