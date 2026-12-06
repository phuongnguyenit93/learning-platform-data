# Phân biệt OTLP metrics và định dạng Prometheus

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích OTLP Metrics data model và Prometheus exposition format.
- Phân biệt giao thức OTLP với định dạng mẫu số liệu Prometheus.
- Phân biệt mô hình push của OTLP với mô hình pull/scrape thường dùng của Prometheus.
- Chọn đúng Collector exporter hoặc receiver cho từng kiến trúc.
- Giải thích cách Resource attributes, metric attributes, tên metric, unit và instrument type được ánh xạ sang Prometheus labels/samples.
- Nhận diện khác biệt giữa Sum, Gauge, Histogram, ExponentialHistogram và Prometheus Counter/Gauge/Histogram/Summary.
- Hiểu temporality, reset, cardinality, exemplars và các giới hạn khi chuyển đổi.
- Kiểm thử pipeline Java/Spring Boot → OTLP → Collector → Prometheus-compatible backend.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, sau đó xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Khi triển khai metrics, hai thuật ngữ thường bị dùng thay thế cho nhau là **OTLP metrics** và **Prometheus metrics**. Chúng có liên quan nhưng không đồng nghĩa:

- **OTLP Metrics** là tín hiệu metrics trong OpenTelemetry, được mã hóa và truyền bằng OpenTelemetry Protocol (OTLP), thường qua gRPC hoặc HTTP/protobuf.
- **Prometheus exposition format** là định dạng văn bản/OpenMetrics-compatible mà Prometheus có thể scrape từ một HTTP endpoint. Nó mô tả metric families và samples theo quy ước Prometheus.

Một Collector có thể nhận OTLP rồi xuất metrics ở định dạng Prometheus để Prometheus scrape. Trong kiến trúc khác, Collector có thể gửi Prometheus Remote Write hoặc gửi OTLP đến backend hỗ trợ OTLP. Hiểu đúng data model, giao thức và hướng truyền giúp tránh cấu hình sai endpoint, sai temporality hoặc mất Resource context.

## 1. OTLP Metrics và Prometheus exposition là hai lớp khác nhau

| Tiêu chí | OTLP Metrics | Prometheus exposition format |
|---|---|---|
| Bản chất | Signal metrics của OpenTelemetry, truyền bằng OTLP. | Định dạng biểu diễn metric families và samples để Prometheus scrape. |
| Data model | ResourceMetrics, ScopeMetrics, Metric, DataPoint, Attributes, temporality và exemplars. | Metric family, metric name, labels, sample value, timestamp tùy chọn và exemplar tùy định dạng. |
| Encoding | Protobuf qua gRPC hoặc HTTP/protobuf. | Text exposition hoặc OpenMetrics; native histogram có encoding riêng theo giao thức. |
| Hướng truyền phổ biến | SDK push đến Collector/backend. | Prometheus pull/scrape HTTP endpoint. |
| Context | Resource và instrumentation scope là phần rõ ràng của data model. | Thường ánh xạ Resource/attributes thành labels hoặc target metadata. |
| Temporality | Sum/Histogram có cumulative hoặc delta temporality. | Counter/Gauge/Histogram được diễn giải theo quy ước Prometheus; không có trường temporality OTLP tương ứng trong mỗi sample. |
| Nơi xử lý | OTel SDK, Collector, OTLP backend. | Prometheus server, scrape target, remote-write receiver hoặc Prometheus-compatible backend. |

OTLP là giao thức và data model. Prometheus exposition là một cách biểu diễn dữ liệu để scraper đọc. Prometheus cũng có thể nhận dữ liệu qua Remote Write hoặc OTLP receiver ở các phiên bản hỗ trợ; các đường đó không phải text exposition scrape.

## 2. OTLP Metrics data model

OTLP Metrics giữ cấu trúc dữ liệu theo nhiều lớp:

```text
ResourceMetrics
  Resource
    service.name = "orders-api"
    service.instance.id = "orders-api-7f8d"
  ScopeMetrics
    Instrumentation Scope
      name = "com.example.orders"
      version = "2.4.0"
    Metric
      name = "app.orders.created"
      unit = "{order}"
      Sum (monotonic, cumulative)
        DataPoint
          attributes = {region="west"}
          start_time = ...
          time = ...
          value = 125
          exemplars = [...]
```

Các thành phần quan trọng:

- **Resource:** mô tả service/process/host/container phát telemetry.
- **Instrumentation Scope:** mô tả thư viện hoặc thành phần instrumentation tạo metric.
- **Metric descriptor:** tên, description, unit và aggregation type.
- **DataPoint:** giá trị đo cùng attributes, timestamps và exemplar.
- **Temporality:** với Sum/Histogram, chỉ ra dữ liệu là cumulative hay delta.
- **Monotonicity:** với Sum, chỉ ra tổng có chỉ tăng hoặc giữ nguyên hay có thể tăng/giảm.

OTLP giữ các chiều context riêng biệt. Khi chuyển sang định dạng Prometheus, exporter phải quyết định Resource và Scope sẽ được ánh xạ ra sao vì Prometheus sample chủ yếu có metric name và labels.

## 3. Prometheus data model và exposition format

Prometheus lưu chuỗi thời gian dựa trên metric name và tập label. Mỗi sample có giá trị số và timestamp. Một metric family thường được khai báo bằng các dòng metadata:

```text
# HELP app_orders_created_total Total orders created
# TYPE app_orders_created_total counter
app_orders_created_total{region="west",job="orders-api",instance="orders-api-7f8d"} 125
```

Trong exposition format:

- `# HELP` mô tả metric.
- `# TYPE` khai báo loại metric family như counter, gauge, histogram hoặc summary.
- Sample line chứa metric name, labels và giá trị.
- Timestamp có thể được cung cấp tùy định dạng/producer.
- Exemplar có thể đính kèm trace context nếu format và pipeline hỗ trợ.

Prometheus scrape endpoint định kỳ, đọc nội dung response và lưu samples. Một endpoint có thể trả về nhiều metric families.

### 3.1. Prometheus text format và OpenMetrics

Prometheus text exposition và OpenMetrics là các định dạng scrape liên quan nhưng không nên coi là một tên gọi duy nhất. Scraper và exporter thương lượng content type qua HTTP `Accept`/`Content-Type`. OpenMetrics hỗ trợ một số metadata và exemplar behavior mà Prometheus text format cũ không có cùng cách biểu diễn. Với OpenTelemetry Collector Prometheus exporter, `enable_open_metrics: true` bật OpenMetrics; theo cấu hình exporter hiện hành, exemplars chỉ được xuất trong OpenMetrics và áp dụng cho Histogram cùng monotonic Sum như Counter.

### 3.2. Metric identity trong Prometheus

Một time series được xác định bởi metric name và toàn bộ tập label. Ví dụ:

```text
http_server_requests_total{method="GET",status="200",instance="10.0.1.8:8080"}
http_server_requests_total{method="POST",status="500",instance="10.0.1.8:8080"}
```

Hai series có cùng tên nhưng khác label set. Thêm một label mới hoặc làm label value biến thiên không kiểm soát có thể tạo ra nhiều series mới và tăng cardinality.

### 3.3. Prometheus labels và OTLP attributes

OTLP DataPoint attributes thường được chuyển thành Prometheus labels. Resource attributes có thể được chuyển thành labels theo cấu hình exporter hoặc biểu diễn qua target/resource metadata. Không giả định mọi Resource attribute tự động trở thành label trên mọi pipeline.

Prometheus cũng tự gắn scrape labels như `job` và `instance` theo cấu hình target. Đây là nhãn của scrape target, không nhất thiết tương đương trực tiếp với `service.name` và `service.instance.id` của OpenTelemetry.

Với Collector Prometheus exporter, quy ước phổ biến là kết hợp `service.namespace` và `service.name` để tạo `job`, đồng thời ánh xạ `service.instance.id` sang `instance`. Các Resource attributes còn lại có thể nằm trong `target_info`; khi cần lọc theo một Resource key, có thể join metric với `target_info`:

```promql
app_orders_created_total
  * on (job, instance) group_left(k8s_namespace_name)
    target_info{k8s_namespace_name="production"}
```

Nếu cần truy vấn thường xuyên theo một Resource attribute, có thể cân nhắc sao chép key đó thành metric label bằng `resource_constant_labels` hoặc processor transform. Đánh giá cardinality trước khi làm.

## 4. Push OTLP và pull Prometheus scrape

### 4.1. Đường OTLP push

```mermaid
flowchart LR
    A[Java / Spring Boot OTel SDK]
    B[OTLP gRPC or HTTP]
    C[OpenTelemetry Collector]
    D[OTLP metrics backend]
    A -->|push metrics| B --> C --> D
```

SDK hoặc Java agent export metrics theo chu kỳ đến Collector. Collector nhận OTLP, xử lý pipeline rồi gửi đến backend qua exporter tương ứng. Ứng dụng cần biết endpoint Collector, protocol, TLS/authentication và cấu hình reader/exporter.

### 4.2. Đường Prometheus scrape

```mermaid
flowchart LR
    A[Java app or OTel Collector]
    B[Prometheus exposition endpoint]
    C[Prometheus server]
    D[PromQL / dashboards]
    A -->|expose HTTP samples| B
    C -->|scrape pull| B
    C --> D
```

Prometheus server chủ động gọi endpoint theo scrape interval. Ứng dụng hoặc Collector phải expose HTTP endpoint có định dạng Prometheus-compatible. Prometheus không cần ứng dụng chủ động gửi từng sample đến server trong mô hình scrape này.

### 4.3. Hệ thống có thể kết hợp cả hai

Ứng dụng có thể gửi OTLP đến Collector, còn Prometheus scrape endpoint do Collector exporter expose. Khi đó ứng dụng chỉ cần biết Collector OTLP endpoint; Prometheus chỉ cần biết Collector scrape endpoint.

Không nên bật đồng thời nhiều đường thu thập cùng một metric vào cùng Prometheus nếu không có mục tiêu rõ ràng. Một metric vừa được scrape trực tiếp từ app vừa được scrape từ Collector có thể xuất hiện thành hai series với label set khác nhau.

## 5. Các kiến trúc tích hợp phổ biến

### 5.1. Ứng dụng → Collector OTLP → Prometheus scrape

Đây là cách thường dùng khi muốn giữ instrumentation theo OpenTelemetry nhưng vẫn dùng Prometheus làm hệ thống scrape:

1. Java SDK/agent gửi OTLP Metrics đến Collector.
2. Collector nhận OTLP và chạy processors cần thiết.
3. Prometheus exporter của Collector mở HTTP endpoint ở cổng cấu hình.
4. Prometheus scrape endpoint đó theo chu kỳ.

Ưu điểm là ứng dụng không cần mở endpoint Prometheus riêng; Collector tập trung xử lý Resource, filtering, batching và chuyển đổi.

### 5.2. Ứng dụng → Collector → Prometheus Remote Write

Collector có thể dùng `prometheusremotewrite` exporter để gửi dữ liệu theo Prometheus Remote Write đến một endpoint tương thích. Đây là mô hình push đến remote-write receiver, khác với Prometheus scrape exposition. Prometheus cảnh báo remote-write receiver tích hợp không phải đường ingest hiệu năng cao và không nhằm thay thế scrape; chỉ cân nhắc cho use case phù hợp/lưu lượng thấp hoặc dùng một backend remote-write chuyên dụng.

Remote Write truyền các time series theo giao thức riêng, không phải OTLP và cũng không phải text exposition. Cần xác minh receiver hỗ trợ phiên bản Remote Write mà exporter phát.

### 5.3. Ứng dụng → Prometheus OTLP receiver

Một số phiên bản Prometheus hỗ trợ nhận OTLP Metrics trực tiếp qua OTLP HTTP receiver khi được bật bằng cấu hình/flag phù hợp. Đường này nhận OTLP thay vì scrape exposition. Kiểm tra phiên bản Prometheus đang chạy, endpoint, giới hạn tính năng và cách cấu hình Resource attributes trước khi sử dụng.

### 5.4. Ứng dụng → Prometheus exposition trực tiếp

Ứng dụng có thể dùng Prometheus client library hoặc OpenTelemetry Prometheus exporter để expose endpoint. Prometheus scrape trực tiếp endpoint đó. Nếu đồng thời gửi OTLP cho cùng metric đến Collector, hãy xác định đường nào là nguồn chính để tránh duplicate ingestion.

## 6. Cấu hình Collector: nhận OTLP và expose Prometheus

Ví dụ pipeline tối giản:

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
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:

exporters:
  prometheus:
    endpoint: 0.0.0.0:9464
    enable_open_metrics: true
    translation_strategy: UnderscoreEscapingWithSuffixes
    resource_constant_labels:
      included:
        - service.version
        - deployment.environment.name

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheus]
```

Trong ví dụ, Collector nhận OTLP gRPC ở `4317` hoặc OTLP HTTP ở `4318`, rồi expose endpoint Prometheus ở `9464`. `resource_constant_labels.included` chọn Resource attributes bổ sung được sao chép thành labels trên các metric. Cấu hình này tránh đưa toàn bộ Resource attributes thành labels một cách vô điều kiện. `enable_open_metrics` yêu cầu xuất OpenMetrics để giữ exemplars theo khả năng exporter; `translation_strategy` chọn cách chuẩn hóa tên metric/label và suffix.

Ở các phiên bản Collector mới, `resource_to_telemetry_conversion` đã deprecated để chuyển sang `resource_constant_labels`; nếu đang dùng bản cũ, schema có thể khác. Đây là cấu hình minh họa cho Collector distribution có các component trên. Xác minh component và schema đúng phiên bản đang triển khai. Trong production, bổ sung TLS/authentication, memory limits, queue/retry phù hợp và cấu hình Resource attributes có chủ đích.

### 6.1. Prometheus scrape config

```yaml
scrape_configs:
  - job_name: "otel-collector"
    scrape_interval: 15s
    honor_labels: true
    static_configs:
      - targets: ["otel-collector:9464"]
```

Prometheus gọi endpoint do Collector expose. `otel-collector` phải resolve được từ network namespace của Prometheus. `honor_labels: true` giữ `job`/`instance` labels do Collector exporter gắn theo Resource của từng service; nếu để mặc định `false`, Prometheus có thể đổi các label xung đột thành `exported_job`/`exported_instance` và gắn nhãn scrape target lên sample. Chỉ bật sau khi đã kiểm soát nguồn scrape đáng tin cậy và hiểu rõ label ownership. Nếu chạy Docker Compose hoặc Kubernetes, dùng service DNS và port nội bộ phù hợp, không mặc định `localhost` trỏ đến container khác.

### 6.2. Resource attributes và label mapping

Trong Prometheus exporter của Collector, `service.name` và `service.namespace` thường được kết hợp thành label `job`; `service.instance.id` được ánh xạ thành `instance`. Resource attributes khác thường được biểu diễn trong metric `target_info` hoặc được bỏ qua theo cấu hình. Muốn sao chép một số Resource attributes thành labels trên từng metric, dùng `resource_constant_labels.included`/`excluded` để chọn keys cụ thể.

Kiểm tra output thực tế để biết cách exporter chuẩn hóa tên label, xử lý key có dấu chấm và xử lý trùng với DataPoint attributes. Nếu cần lọc theo Resource attribute nằm trong `target_info`, có thể join qua `job` và `instance`; nếu cần truy vấn đơn giản hơn, cân nhắc sao chép có chọn lọc thành metric labels, nhưng đánh giá cardinality trước.

Không chuyển mọi Resource attribute thành label một cách vô điều kiện. `service.instance.id` có thể tạo series riêng theo instance; thông tin pod UID, container ID hoặc deployment revision có thể làm series churn cao khi workload thay đổi.

## 7. Cấu hình Prometheus Remote Write từ Collector

Ví dụ cấu hình exporter riêng:

```yaml
exporters:
  prometheusremotewrite:
    endpoint: http://prometheus:9090/api/v1/write

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheusremotewrite]
```

Prometheus server phải bật remote-write receiver nếu đang nhận trực tiếp, hoặc endpoint đích phải là hệ thống tương thích Remote Write. Với Prometheus server, receiver thường được bật bằng flag `--web.enable-remote-write-receiver`; kiểm tra hướng dẫn phiên bản đang dùng và bảo vệ endpoint này bằng network policy/authentication phù hợp.

Không đặt URL OTLP như `/v1/metrics` vào `prometheusremotewrite.endpoint`. Đây là hai giao thức khác nhau. OTLP exporter gửi protobuf theo OTLP; Remote Write exporter gửi request theo Prometheus Remote Write protocol.

## 8. Prometheus OTLP receiver

Nếu phiên bản Prometheus hỗ trợ OTLP receiver, có thể gửi OTLP HTTP metrics trực tiếp đến endpoint receiver được tài liệu phiên bản công bố. Ở các phiên bản hỗ trợ receiver tiêu chuẩn, endpoint thường có dạng:

```text
http://prometheus:9090/api/v1/otlp/v1/metrics
```

Receiver cần được bật rõ ràng bằng flag `--web.enable-otlp-receiver`. Kiểm tra đúng phiên bản vì tính năng, endpoint và khả năng xử lý Resource/temporality có thể khác nhau.

Ví dụ bật receiver và cấu hình Java SDK/agent dùng OTLP HTTP:

```bash
# Prometheus server
prometheus --web.enable-otlp-receiver

# Java process / OpenTelemetry Java Agent
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp
```

Với biến signal-specific `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, SDK tự nối `/v1/metrics`; vì vậy giá trị là base URL `/api/v1/otlp`, không tự thêm hậu tố signal lần nữa. Endpoint cuối cùng sẽ là `/api/v1/otlp/v1/metrics`.

Prometheus khuyến cáo OTLP receiver tích hợp không phải lựa chọn ingest hiệu năng cao và không thay thế mô hình scrape thông thường. Dùng cho trường hợp có chủ đích, thường là workload/lưu lượng thấp; với pipeline production lớn, cân nhắc Collector và backend metrics phù hợp.

Đường này giúp bỏ qua bước Collector Prometheus exporter khi kiến trúc đơn giản, nhưng Collector vẫn hữu ích nếu cần enrich/filter, routing, retry, authentication hoặc fan-out đến nhiều backend. Ở Prometheus v3.2 trở lên, có tùy chọn chuyển delta temporality sang cumulative bằng feature `otlp-deltatocumulative`, bật bằng `--enable-feature=otlp-deltatocumulative` cùng OTLP receiver nếu cần. Ví dụ:

```bash
prometheus --web.enable-otlp-receiver --enable-feature=otlp-deltatocumulative
```

Kiểm tra tài liệu phiên bản trước khi bật. Các bản trước hoặc pipeline khác cần xử lý delta bằng Collector processor phù hợp trước khi Prometheus nhận dữ liệu.

## 9. Mapping giữa OpenTelemetry và Prometheus

Khi chuyển OTLP Metrics sang Prometheus, exporter cần ánh xạ data model khác nhau. Không phải mọi trường đều có tương đương một-một.

| OpenTelemetry | Prometheus | Ghi chú |
|---|---|---|
| Metric name | Metric family/sample name | Có thể chuẩn hóa dấu chấm/ký tự và thêm suffix theo unit/type. Quy tắc phụ thuộc exporter. |
| DataPoint attributes | Labels | Mỗi tổ hợp label tạo một series. |
| Resource attributes | `job`, `instance`, `target_info` hoặc constant labels | Collector Prometheus exporter có quy tắc riêng; các Resource keys khác cần cấu hình chọn lọc nếu muốn thành labels trên mọi metric. |
| Instrumentation Scope | Scope metadata hoặc labels tùy pipeline | Có thể không được giữ đầy đủ trong Prometheus sample model. |
| Counter / monotonic Sum | Counter | Cần cumulative semantics phù hợp với Prometheus counter. |
| UpDownCounter / non-monotonic Sum | Gauge-like representation | Không được diễn giải như monotonic counter. |
| Gauge | Gauge | Thường ánh xạ thành last-value sample. |
| Histogram | Classic Histogram hoặc native histogram nếu được hỗ trợ | Bucket/count/sum mapping phụ thuộc exporter. |
| ExponentialHistogram | Native histogram hoặc chuyển đổi | Không giả định mọi exporter/backend hỗ trợ cùng cách. |
| Exemplars | Prometheus exemplars | Cần exporter, scrape path và backend giữ exemplar. |
| Start/end timestamps | Sample timestamp/stream handling | Prometheus sample không mang đầy đủ OTLP temporality metadata. |

### 9.1. Tên metric và unit

OTLP metric name có thể dùng dấu chấm và unit riêng. Prometheus metric names thường dùng chữ, số, dấu gạch dưới và một số ký tự đặc biệt theo quy tắc tên metric. Exporter có thể chuẩn hóa `app.orders.created` thành `app_orders_created_total` hoặc thêm suffix unit/type.

Không hardcode tên Prometheus đã dịch nếu exporter có thể thay đổi translation strategy theo version/config. Kiểm tra exposition endpoint thực tế và dùng đúng tên đã xuất trong PromQL.

Với duration, unit giây thường được biểu diễn bằng suffix `_seconds`; bytes thường dùng `_bytes`. Giữ unit nhất quán và không chuyển đổi giá trị mà quên đổi suffix.

### 9.2. Attribute key và label name

OTLP attribute key có thể chứa dấu chấm, còn Prometheus label names thường dùng ký tự giới hạn hơn. Exporter sẽ chuẩn hóa key hoặc từ chối/biến đổi tùy cấu hình. Kiểm tra các key sau translation, nhất là khi hai key khác nhau có thể trở thành cùng label name sau chuẩn hóa.

### 9.3. Resource và scrape labels

`service.name` mô tả service phát telemetry; `job` thường mô tả scrape job; `instance` thường mô tả target được scrape. Không tự động thay thế ba khái niệm này cho nhau. Thiết kế label mapping sao cho truy vấn có thể phân biệt service logic, service instance và Collector scrape target.

## 10. Mapping instrument types

### 10.1. Counter và monotonic Sum

OpenTelemetry Counter tạo monotonic Sum. Prometheus Counter cũng biểu diễn giá trị tích lũy chỉ tăng, ngoại trừ reset khi process/stream khởi động lại. Prometheus thường dùng suffix `_total` cho counter metric name.

Ví dụ PromQL:

```promql
rate(app_orders_created_total[5m])
```

`rate()` tính tốc độ tăng dựa trên các sample counter và xử lý reset theo quy tắc Prometheus. Nếu exporter đưa delta values vào như thể cumulative counter, rate sẽ sai. Kiểm tra temporality và chuyển đổi trước khi đưa dữ liệu vào Prometheus.

### 10.2. UpDownCounter và non-monotonic Sum

OpenTelemetry UpDownCounter cho phép giá trị tăng hoặc giảm. Trong Prometheus, giá trị này thường cần được biểu diễn như Gauge vì Gauge có thể tăng/giảm. Không gắn suffix `_total` hoặc áp dụng `rate()` như một monotonic Counter chỉ vì instrument gốc có tên Counter.

Ví dụ active requests:

```promql
app_requests_active
```

Giá trị hiện tại được truy vấn trực tiếp hoặc dùng `avg_over_time`/`max_over_time` tùy mục đích. Chọn query theo ý nghĩa trạng thái, không dùng counter rate.

### 10.3. Histogram

OpenTelemetry Histogram có count, sum và bucket counts. Prometheus classic Histogram thường biểu diễn thành nhiều series:

```text
app_request_duration_seconds_bucket{le="0.1"} 42
app_request_duration_seconds_bucket{le="0.5"} 91
app_request_duration_seconds_bucket{le="+Inf"} 100
app_request_duration_seconds_sum 18.7
app_request_duration_seconds_count 100
```

Các bucket là cumulative theo ranh giới `le`. Query percentile thường dùng `histogram_quantile()` kết hợp rate trên bucket counters:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(app_request_duration_seconds_bucket[5m]))
)
```

Kiểm tra bucket boundaries, unit, temporality và label dimensions. Histogram chuyển đổi sai có thể làm percentile hoặc count không chính xác.

### 10.4. ExponentialHistogram và Prometheus native histogram

OpenTelemetry ExponentialHistogram có cấu trúc bucket theo exponential scale, giúp biểu diễn phân phối với độ phân giải linh hoạt. Prometheus native histogram là một data representation khác có thể hỗ trợ chuyển đổi phù hợp, nhưng khả năng phụ thuộc Collector exporter, Prometheus version và backend.

Collector Prometheus exporter hiện có thể tự chuyển OpenTelemetry ExponentialHistogram thành Prometheus native histogram. Để scrape loại native histogram này, Prometheus phải được cấu hình nhận native histograms và scraper cần dùng protobuf scrape format phù hợp. Hãy kiểm tra support theo phiên bản và cấu hình scrape thực tế.

Nếu pipeline không hỗ trợ native histogram end-to-end, cần chuyển đổi có chủ đích sang classic histogram hoặc một representation khác được hỗ trợ. Việc chuyển đổi có thể làm mất độ phân giải hoặc thay đổi bucket layout. Collector Prometheus exporter hiện không xuất exemplars cho native histograms; nếu trace exemplar là yêu cầu, kiểm tra loại histogram và đường xuất cụ thể.

### 10.5. Prometheus Summary không tương đương trực tiếp với OTel Histogram

Prometheus Summary có thể export quantile samples đã tính ở client cùng `_sum` và `_count`. Quantile của từng instance không thể cộng/gộp chính xác thành quantile toàn cluster. OpenTelemetry Histogram lưu phân phối dạng bucket để backend có thể tổng hợp rồi tính quantile.

Khi thiết kế instrumentation mới, thường ưu tiên Histogram nếu cần percentile có thể tổng hợp giữa nhiều instance. Không chuyển một OTel Histogram thành Summary bằng cách tính percentile riêng từng process rồi cộng các quantile.

## 11. Temporality: cumulative và delta

OTLP Sum/Histogram có thể dùng cumulative hoặc delta temporality. Prometheus Counter và classic Histogram thường được diễn giải như các chuỗi tích lũy; Prometheus scrape không có trường OTLP temporality riêng để nói một sample là delta hay cumulative.

Vì vậy, khi chuyển OTLP sang Prometheus:

- Counter monotonic cần cumulative semantics hoặc bộ chuyển đổi delta-to-cumulative có state đúng.
- Histogram cần cumulative buckets/count/sum phù hợp với cách Prometheus truy vấn.
- UpDownCounter không đơn điệu không được chuyển thành monotonic counter.
- Reset phải được nhận diện theo stream/resource identity.
- Không cộng delta trùng hoặc bỏ qua gap khi chuyển đổi.

Collector exporter/receiver có thể có yêu cầu temporality riêng theo phiên bản. Hãy xác minh tài liệu component và kiểm tra giá trị thực tế ở endpoint hoặc backend. Không dựa vào tên exporter để suy ra nó tự chuyển đổi mọi temporality.

## 12. Exemplars và liên kết trace-metrics

OpenTelemetry metrics có thể mang exemplars chứa trace/span context liên quan đến measurement. OpenMetrics và một số backend hỗ trợ exemplar để người dùng nhảy từ metric spike đến trace tương ứng. Với Collector Prometheus exporter, cần bật `enable_open_metrics: true`; exporter hiện chỉ xuất exemplars cho Histogram và monotonic Sum như Counter, không phải mọi metric type.

Để giữ liên kết:

1. SDK cần tạo exemplar theo cấu hình và sampling behavior phù hợp.
2. Collector/exporter phải giữ hoặc chuyển đổi exemplar; với Prometheus exporter, bật OpenMetrics và kiểm tra loại metric được hỗ trợ.
3. Prometheus scrape path/backend cần hỗ trợ nhận exemplar.
4. UI cần được cấu hình để mở trace từ trace ID trong exemplar.

Không đưa trace ID vào label thông thường cho mọi metric point. Trace ID thay đổi gần như mỗi request, tạo cardinality cực lớn. Exemplar là cơ chế phù hợp hơn khi được pipeline hỗ trợ.

## 13. Cardinality và chi phí

OTLP attributes và Prometheus labels có thể tạo ra nhiều tổ hợp series. Prometheus đặc biệt nhạy với label cardinality vì mỗi label set tạo một time series riêng.

Nên dùng dimensions có tập giá trị hữu hạn:

- `http.request.method`: GET, POST, PUT, DELETE.
- `http.response.status_code`: nhóm status hoặc mã status theo nhu cầu.
- `http.route`: route template như `/orders/{orderId}`.
- `deployment.environment.name`: dev, staging, production.
- `job` (được ánh xạ từ `service.name` và có thể `service.namespace`): định danh service ổn định trong Prometheus exporter pipeline.

Tránh:

- User ID, email, session ID hoặc request ID.
- URL đầy đủ chứa path/query động.
- Trace ID hoặc Span ID làm label.
- Exception message, SQL statement đầy đủ hoặc giá trị không giới hạn.
- Pod UID/container ID nếu không thực sự cần phân tích theo từng instance.

Khi bật Resource-to-label conversion, kiểm tra số series sau scrape. Một Resource attribute có cardinality cao có thể nhân số series với mọi DataPoint attribute set.

## 14. PromQL và cách truy vấn sau khi chuyển đổi

Sau khi Prometheus scrape thành công, truy vấn dựa trên metric name/labels sau translation. Ví dụ:

```promql
# Tổng tốc độ tạo đơn theo service
sum by (job) (rate(app_orders_created_total[5m]))

# Request đang hoạt động theo service
sum by (job) (app_requests_active)

# Tỷ lệ request lỗi theo route
sum by (job, http_route) (
  rate(http_server_requests_total{status=~"5.."}[5m])
)
```

Các tên metric/label trong ví dụ là tên giả định sau khi translation. Trước khi dùng PromQL, mở `/metrics` hoặc Prometheus Targets/Graph để kiểm tra tên và label thực tế. Không copy query trước migration nếu exporter đã đổi metric naming hoặc Resource mapping.

## 15. Kiểm thử pipeline

### 15.1. Kiểm tra OTLP ingestion

Gửi một metric có tên, unit, Resource và attribute cố định từ Java test app đến Collector. Xác nhận Collector nhận đúng ResourceMetrics/ScopeMetrics và metric type. Nếu dùng SDK thủ công, có thể kiểm tra trước bằng in-memory metric reader/exporter.

### 15.2. Kiểm tra Prometheus exposition

Mở endpoint Collector exporter, ví dụ:

```bash
curl -s http://localhost:9464/metrics
```

Kiểm tra:

- Metric family và `# TYPE` đúng.
- Metric name và unit suffix đúng.
- Labels chứa các dimensions mong muốn.
- Resource attributes được ánh xạ theo cấu hình.
- Không có label nhạy cảm hoặc cardinality cao.
- Counter/Histogram có giá trị cumulative phù hợp.

### 15.3. Kiểm tra Prometheus scrape

- Mở Prometheus Targets và xác nhận target `otel-collector` ở trạng thái UP.
- Kiểm tra scrape error, scrape duration và số sample.
- Truy vấn metric đã expose bằng PromQL.
- Xác nhận series có service/environment labels mong muốn.
- Kiểm tra không có duplicate do scrape đồng thời app và Collector.

### 15.4. Kiểm tra Remote Write hoặc OTLP receiver

Nếu dùng Remote Write, xác minh receiver endpoint, phiên bản protocol, authentication và metric labels. Nếu dùng Prometheus OTLP receiver, xác minh receiver đã bật, endpoint đúng và dữ liệu OTLP được chuyển thành Prometheus series như mong đợi.

### 15.5. Kiểm tra reset, temporality và histogram

Tạo một process restart để kiểm tra counter reset. Gửi nhiều collection cycles để xác minh cumulative/delta handling. Với histogram, kiểm tra bucket count, sum, count và percentile query. Với exemplar, xác nhận trace ID được giữ qua exporter và backend.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Prometheus target DOWN | Collector exporter chưa bind đúng interface/port hoặc DNS/network sai. | Kiểm tra Collector logs, endpoint và scrape target. |
| `/metrics` không có metric từ ứng dụng | OTLP receiver/pipeline không nhận dữ liệu hoặc exporter không được gắn vào pipeline. | Kiểm tra SDK endpoint, Collector receiver và service pipeline. |
| Metric name khác tên OTel | Exporter chuẩn hóa dấu chấm, thêm suffix unit/type hoặc dùng translation strategy khác. | Kiểm tra exposition thực tế và cập nhật PromQL. |
| Không thấy service identity | Thiếu `service.name`/`service.instance.id`, hoặc label `job`/`instance` bị scrape relabel. | Kiểm tra Resource, `resource_constant_labels`, `target_info` và `honor_labels`. |
| Có hai series cho cùng metric | Scrape cả app và Collector hoặc Resource/target labels khác nhau. | Chọn một đường ingest chính và chuẩn hóa labels. |
| Counter rate sai/âm | Delta bị coi là cumulative, reset không được nhận diện hoặc series bị trộn. | Kiểm tra temporality, start time và stream identity. |
| Histogram percentile sai | Bucket/unit/temporality bị chuyển đổi không đúng. | Kiểm tra `_bucket`, `_sum`, `_count` và query. |
| ExponentialHistogram mất độ phân giải | Exporter/backend không hỗ trợ native histogram hoặc chuyển sang classic buckets. | Xác minh support và cấu hình conversion. |
| Cardinality tăng đột biến | Attribute động trở thành Prometheus label. | Giới hạn dimensions, bỏ ID/URL động và kiểm tra Resource labels. |
| Không có exemplar | SDK không tạo exemplar hoặc exporter/backend bỏ qua. | Kiểm tra sampling, exporter, scrape format và backend support. |
| Remote Write bị từ chối | Receiver chưa bật, URL sai hoặc protocol version không tương thích. | Kiểm tra endpoint và receiver capability. |

## 17. Quy trình chọn kiến trúc

1. **Xác định nguồn instrumentation.** Java agent, Spring Boot starter hay SDK thủ công.
2. **Chọn data model nội bộ.** Dùng OpenTelemetry Metrics API/SDK nếu muốn giữ Resource, Scope, attributes và OTLP pipeline.
3. **Xác định backend ingestion.** Backend nhận OTLP, Prometheus scrape, Remote Write hay OTLP receiver.
4. **Chọn đường chuyển đổi.** Collector Prometheus exporter, Remote Write exporter hoặc direct OTLP receiver.
5. **Xác minh temporality.** Counter/Histogram phải có semantics phù hợp với Prometheus.
6. **Thiết kế Resource/labels.** Quyết định Resource attributes nào trở thành labels và kiểm soát collision/cardinality.
7. **Kiểm tra histogram/exemplars.** Xác minh format và backend support trước khi dựa vào percentile hoặc trace linking.
8. **Viết PromQL theo schema thực tế.** Kiểm tra endpoint và metric names sau translation.
9. **Kiểm thử reset/duplicate/gap.** Đảm bảo số liệu không bị đếm đôi hoặc mất khi restart.
10. **Theo dõi vận hành.** Giám sát scrape health, exporter failures, queue, sample count và series cardinality.

## 18. Những nhầm lẫn thường gặp

- **OTLP metrics là Prometheus format.** OTLP là protocol/data model; Prometheus exposition là định dạng scrape.
- **Prometheus chỉ có thể nhận scrape.** Prometheus-compatible systems còn có thể nhận Remote Write hoặc OTLP ở phiên bản hỗ trợ.
- **Collector Prometheus exporter push dữ liệu vào Prometheus.** Exporter này expose endpoint để Prometheus pull/scrape.
- **Remote Write là OTLP HTTP.** Đây là giao thức khác, endpoint và encoding khác.
- **Mỗi OTel attribute tự động thành Prometheus label.** Mapping phụ thuộc exporter/configuration và Resource conversion.
- **`service.name` giống `job`, `service.instance.id` giống `instance`.** Chúng có ý nghĩa khác nhau và cần mapping rõ.
- **Mọi OTel Sum đều là Prometheus Counter.** UpDownCounter là non-monotonic và thường cần biểu diễn như Gauge.
- **Prometheus Summary tương đương OTel Histogram.** Quantile của Summary không thể gộp như histogram buckets.
- **ExponentialHistogram luôn trở thành native histogram.** Cần exporter và backend hỗ trợ.
- **Trace ID nên là label.** Dùng exemplar để liên kết metric với trace khi pipeline hỗ trợ.

## 19. Checklist tự đánh giá

- [ ] Tôi phân biệt OTLP Metrics với Prometheus exposition format.
- [ ] Tôi mô tả được ResourceMetrics, ScopeMetrics, Metric và DataPoint.
- [ ] Tôi giải thích được push OTLP và pull Prometheus scrape.
- [ ] Tôi biết Collector Prometheus exporter expose endpoint để scrape.
- [ ] Tôi phân biệt Prometheus Remote Write với OTLP.
- [ ] Tôi hiểu cách Resource attributes và DataPoint attributes được ánh xạ thành labels.
- [ ] Tôi phân biệt monotonic Sum, non-monotonic Sum và Gauge.
- [ ] Tôi hiểu Histogram, ExponentialHistogram và Summary khác nhau.
- [ ] Tôi kiểm tra temporality, reset, bucket và exemplar.
- [ ] Tôi kiểm soát label cardinality và không dùng trace ID làm label.
- [ ] Tôi kiểm thử endpoint, Prometheus Targets, PromQL và duplicate ingestion.

## Kết luận

OTLP Metrics là data model và giao thức của OpenTelemetry, giữ Resource, instrumentation scope, attributes, aggregation, temporality và exemplars. Prometheus exposition là định dạng metric families/samples để Prometheus scrape; Prometheus cũng có các đường nhận khác như Remote Write hoặc OTLP receiver tùy phiên bản. Collector thường đóng vai trò cầu nối: nhận OTLP từ Java/Spring Boot rồi expose Prometheus endpoint, gửi Remote Write hoặc export OTLP đến backend. Khi chuyển đổi, cần kiểm tra tên/unit, label mapping, Resource, Counter/UpDownCounter, Histogram, temporality và cardinality. Hãy xác minh output thực tế và viết query theo schema sau translation; không giả định hai data model tương đương một-một.
