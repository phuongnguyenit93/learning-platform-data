# Cấu hình kho metric, tham chiếu trong query và bật mục Monitor

Mục **Monitor** trong Jaeger UI cung cấp Service Performance Monitoring (SPM): các chỉ số RED (Request, Error, Duration) được tổng hợp từ span để xem lưu lượng request, tỷ lệ lỗi và độ trễ theo service hoặc operation. Để trang này hoạt động, Jaeger Query phải đọc được một metrics backend và UI phải bật menu Monitor. Chỉ bật nút trên giao diện mà chưa cấu hình nơi lưu/truy vấn metric thì không đủ; ngược lại, metrics backend đã hoạt động nhưng UI chưa bật thì người dùng vẫn không thấy mục Monitor.

Jaeger v2 hỗ trợ hai cách cung cấp RED metrics. Cách thứ nhất dùng SpanMetrics Connector trong pipeline OpenTelemetry Collector để chuyển span thành metric, export metric đến Prometheus hoặc backend tương thích PromQL, sau đó cấu hình Jaeger Query tham chiếu metrics store đó. Cách thứ hai dùng Elasticsearch hoặc OpenSearch làm cả trace storage và nguồn truy vấn metric; Jaeger Query tính RED metrics trực tiếp từ dữ liệu trace, không cần SpanMetrics Connector hay một metrics pipeline riêng.

Bài học này hướng dẫn cấu hình cả hai kiến trúc, tham chiếu đúng backend trong Jaeger Query, bật `monitor.menuEnabled` trong UI config, xác minh dữ liệu RED và xử lý các lỗi phổ biến như Monitor không xuất hiện, biểu đồ trống, thiếu error rate hoặc Jaeger không truy vấn được Prometheus.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích SPM và các chỉ số RED trong Jaeger Monitor.
- Phân biệt trace storage với metrics storage.
- Cấu hình PromQL-compatible metrics backend và SpanMetrics Connector.
- Nối traces pipeline với metrics pipeline qua connector.
- Cấu hình Prometheus scrape endpoint của metrics exporter.
- Tham chiếu đúng metrics backend trong `jaeger_query.storage.metrics`.
- Cấu hình Elasticsearch/OpenSearch để truy vấn metric trực tiếp từ trace storage.
- Bật Monitor menu bằng UI configuration file.
- Hiểu vai trò của span kind, `status.code`, operation names và cardinality.
- Xác minh metric bằng Prometheus và internal telemetry của Jaeger.
- Chẩn đoán lỗi cấu hình, lỗi quyền truy cập, thiếu dữ liệu và khác biệt tên metric.

## 1. Monitor và Service Performance Monitoring là gì?

SPM là tính năng tổng hợp span data thành các chỉ số hiệu năng theo service và operation. Trong Jaeger UI, tính năng này xuất hiện dưới tab **Monitor**. Mục tiêu là giúp người vận hành phát hiện service hoặc operation có lưu lượng cao, tỷ lệ lỗi tăng hay latency bất thường mà không cần biết trước tên operation để tìm trace.

Jaeger hiển thị ba nhóm RED metrics:

| Nhóm | Ý nghĩa | Ví dụ câu hỏi |
|---|---|---|
| Request rate | Tốc độ request/call theo thời gian | Service đang nhận bao nhiêu request mỗi giây? |
| Error rate | Tỷ lệ hoặc số lượng request có trạng thái lỗi | Tỷ lệ lỗi có tăng sau lần deploy không? |
| Duration | Phân phối thời gian xử lý, thường xem P50/P75/P95 | Độ trễ tail có tăng dù median vẫn ổn định không? |

Monitor tổng hợp ở hai mức:

- **Service-level:** nhìn toàn bộ service để phát hiện nơi có traffic, lỗi hoặc latency đáng chú ý.
- **Operation-level:** mở một service để so sánh các operation bên trong service đó.

Ở cấp operation, Jaeger còn hiển thị chỉ số Impact được tính từ latency và request rate. Chỉ số này giúp phân biệt một operation vốn chậm nhưng ít được gọi với một operation có latency vừa phải nhưng có lưu lượng rất lớn.

Từ biểu đồ Monitor, Jaeger có thể tạo sẵn truy vấn Search với service, operation và khoảng thời gian tương ứng. Người vận hành có thể chuyển từ dấu hiệu RED sang trace cụ thể để xem span, downstream call và lỗi của request.

### Monitor không thay thế metrics hệ thống

SPM được tạo từ span. Nó giúp trả lời câu hỏi về hiệu năng request theo service/operation, nhưng không thay thế CPU, memory, disk, queue depth, JVM metrics hoặc business metrics. Nên kết hợp Monitor với Prometheus/Grafana và log để tìm nguyên nhân gốc.

SPM cũng không tự động đảm bảo số liệu bằng tổng request thực tế. Nếu ứng dụng sampling trace trước khi gửi, hoặc span bị mất ở collector, metrics được tạo từ span nhận được sẽ phản ánh tập dữ liệu quan sát được. Khi diễn giải request rate và error rate, hãy hiểu sampling policy và coverage của instrumentation.

## 2. Kiến trúc tổng thể: trace storage và metrics storage

Jaeger v2 dùng OpenTelemetry Collector pipeline để nhận và xử lý trace. Jaeger Storage extension quản lý các backend mà những thành phần khác sử dụng. Trace storage lưu span để truy vấn từng trace; metrics storage cung cấp RED time series để Jaeger Query đọc.

Các tên backend trong cấu hình là tên tham chiếu do người vận hành đặt. Ví dụ `trace_store` và `spm_metrics` không phải tên cố định của Jaeger; chúng phải khớp giữa phần khai báo và phần tham chiếu.

```mermaid
flowchart TB
    A["Ứng dụng OpenTelemetry"] -->|OTLP spans| B["Jaeger v2 receiver"]
    B --> C["Traces pipeline"]
    C --> D["Trace exporter"]
    D --> E["Trace storage"]
    C --> F["SpanMetrics Connector"]
    F --> G["Metrics pipeline"]
    G --> H["Prometheus exporter"]
    H --> I["Prometheus"]
    E --> J["Jaeger Query"]
    I --> J
    J --> K["Jaeger UI - Monitor"]
```

Trong kiến trúc Prometheus, một luồng span được dùng cho hai mục đích:

1. Ghi span vào trace storage để tìm kiếm và xem timeline.
2. Chuyển span qua SpanMetrics Connector để tạo metric rồi ghi vào Prometheus-compatible backend.

Jaeger Query cần biết cả hai backend. Nếu chỉ cấu hình trace storage, Search có thể hoạt động nhưng Monitor không có nguồn metric. Nếu chỉ cấu hình metrics storage, Monitor có thể có dữ liệu nhưng trace search không có dữ liệu tương ứng để mở chi tiết.

## 3. Chọn một trong hai kiến trúc metrics

Jaeger v2.23 hỗ trợ hai cách chính để tạo RED metrics:

| Tiêu chí | SpanMetrics + Prometheus | Elasticsearch/OpenSearch trực tiếp |
|---|---|---|
| Nơi tính RED metrics | SpanMetrics Connector trong Collector pipeline | Jaeger Query truy vấn trace storage |
| Metrics backend | Prometheus hoặc backend tương thích PromQL | Cùng Elasticsearch/OpenSearch đang lưu trace |
| Connector riêng | Cần | Không cần |
| Metrics pipeline riêng | Cần | Không cần |
| Tài nguyên bổ sung | Metrics exporter, Prometheus và time series | Truy vấn tổng hợp trên trace backend |
| Phù hợp | Đã có Prometheus, muốn metrics tách biệt và dùng PromQL | Đang dùng Elasticsearch/OpenSearch và muốn giảm số thành phần |
| Cần chú ý | Cardinality, scrape interval, metric naming | Tải truy vấn trực tiếp lên trace storage |

Không nên cấu hình cả hai chỉ để “chắc chắn có Monitor”. Hãy chọn kiến trúc phù hợp với storage hiện tại, năng lực vận hành và mục tiêu truy vấn. Cấu hình của hai phương án có cấu trúc khác nhau; đặc biệt, không tham chiếu Prometheus backend khi chưa tạo metric từ span.

## 4. Phương án A: SpanMetrics Connector và Prometheus

Đây là kiến trúc pre-compute: SpanMetrics Connector chuyển span thành RED metrics trước khi Jaeger Query cần đọc chúng. Prometheus scrape metric từ endpoint exporter và lưu time series.

Luồng dữ liệu:

```mermaid
flowchart LR
    A["OTLP receiver"] --> B["Traces pipeline"]
    B --> C["Jaeger storage exporter"]
    C --> D["Trace storage"]
    B --> E["SpanMetrics Connector"]
    E --> F["Metrics pipeline"]
    F --> G["Prometheus exporter :8889"]
    G --> H["Prometheus scrape"]
    H --> I["Metrics storage"]
    D --> J["Jaeger Query"]
    I --> J
    J --> K["Monitor UI"]
```

### 4.1. Khai báo SpanMetrics Connector

Trong YAML, khai báo exporter cho metrics, connector và hai pipeline. Ví dụ tối giản:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

connectors:
  spanmetrics: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: trace_store

  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
```

Ý nghĩa:

- Traces pipeline vẫn ghi span qua `jaeger_storage_exporter`.
- Cùng pipeline đưa span vào `spanmetrics` connector.
- Connector tạo metric và đóng vai trò receiver của metrics pipeline.
- Metrics pipeline gửi metric qua `prometheus` exporter.
- Prometheus scrape endpoint `8889/metrics`.

Connector phải xuất hiện trong danh sách exporter của traces pipeline và receiver của metrics pipeline. Chỉ khai báo `connectors.spanmetrics` mà không nối vào cả hai phía thì metric không được tạo hoặc không được export.

Ví dụ trên chỉ minh họa cách nối pipeline. Trong cấu hình đầy đủ, phải khai báo Jaeger Storage và Query extensions, đồng thời dùng đúng trace backend đã khai báo cho exporter. Cần xác minh SpanMetrics Connector và Prometheus exporter có trong Jaeger binary/distribution đang dùng bằng lệnh `jaeger components`; không giả định mọi Collector distribution đều chứa cùng một tập component.

### 4.2. Prometheus scrape endpoint

Prometheus cần scrape endpoint do exporter mở. Ví dụ cấu hình scrape:

```yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - otel-collector:8889
```

Tên host `otel-collector` là ví dụ. Nếu connector và exporter chạy trong Jaeger all-in-one, target phải là hostname/Service của Jaeger tại cổng 8889. Nếu pipeline metrics chạy trong một Collector riêng, Prometheus phải scrape địa chỉ Collector đó.

Không nhầm endpoint này với internal telemetry của Jaeger. Cổng 8889 là nơi Prometheus exporter công bố metrics được sinh từ span; cổng ví dụ 8888 có thể dùng để công bố internal telemetry của chính Jaeger. Hai endpoint có mục đích khác nhau và nên tách biệt.

### 4.3. Khai báo metrics backend trong Jaeger Storage

Trong Jaeger v2, metrics backend được khai báo dưới `metric_backends` của extension `jaeger_storage`:

```yaml
extensions:
  jaeger_storage:
    backends:
      trace_store:
        memory:
          max_traces: 100000

    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true
```

Giải thích:

- `backends.trace_store` là nơi ghi trace.
- `metric_backends.spm_metrics` là nơi Jaeger Query đọc RED metrics.
- `endpoint` là địa chỉ Prometheus hoặc backend tương thích PromQL mà Query có thể truy cập.
- `normalize_calls` và `normalize_duration` điều chỉnh cách Jaeger tìm metric khi tên được Prometheus exporter chuẩn hóa khác với tên mà Query mong đợi.

Các cờ normalize nên bật khi metric thực tế có hậu tố/đơn vị khác với tên Jaeger Query truy vấn; hãy xác minh metric trong Prometheus trước khi dùng. Không bật hoặc tắt theo cảm tính nếu chưa kiểm tra tên time series.

Memory trace backend trong ví dụ chỉ phù hợp local/demo. Với production, thay bằng backend trace bền vững đã được cấu hình. Metrics backend Prometheus có thể độc lập với trace backend.

### 4.4. Tham chiếu metrics store trong Jaeger Query

Jaeger Query cần tham chiếu đúng tên backend được khai báo ở `metric_backends`. Cấu hình Jaeger v2 dùng phần `storage.metrics`:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: trace_store
      metrics: spm_metrics
    ui:
      config_file: /etc/jaeger/ui-config.json
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685
```

Tên `trace_store` phải trùng với key trong `jaeger_storage.backends`; `spm_metrics` phải trùng với key trong `jaeger_storage.metric_backends`. Sai một ký tự có thể khiến Query không khởi tạo được metrics reader hoặc Monitor trả lỗi.

Không dùng cấu hình Jaeger v1 như `METRICS_STORAGE_TYPE=prometheus` để thay thế phần YAML này. Jaeger v2 được cấu hình bằng YAML theo OpenTelemetry Collector; các backend được đặt tên và tham chiếu rõ ràng.

## 5. Phương án B: Elasticsearch hoặc OpenSearch làm metrics backend

Nếu trace đã được lưu trong Elasticsearch hoặc OpenSearch, Jaeger v2 có thể tính RED metrics trực tiếp từ trace data tại thời điểm Query xử lý yêu cầu. Phương án này không cần SpanMetrics Connector, Prometheus exporter hay metrics pipeline riêng.

Trong extension `jaeger_storage`, khai báo cùng một cấu hình backend trong cả `backends` và `metric_backends`. Có thể dùng YAML anchor để tránh lặp cấu hình:

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store: &es_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

    metric_backends:
      es_store: *es_config

  jaeger_query:
    storage:
      traces: es_store
      metrics: es_store
    ui:
      config_file: /etc/jaeger/ui-config.json
```

Ví dụ trên dùng Elasticsearch. Với OpenSearch, thay loại backend thành `opensearch` và endpoint tương ứng:

```yaml
extensions:
  jaeger_storage:
    backends:
      os_store: &os_config
        opensearch:
          server_urls:
            - http://opensearch:9200

    metric_backends:
      os_store: *os_config

  jaeger_query:
    storage:
      traces: os_store
      metrics: os_store
```

Các trường xác thực, TLS, index, shard và các tùy chọn storage khác phụ thuộc môi trường. Hãy ghép phần SPM với cấu hình Elasticsearch/OpenSearch đầy đủ đã được kiểm tra cho phiên bản Jaeger đang chạy.

Điểm quan trọng là `traces` và `metrics` cùng tham chiếu backend tương ứng đã khai báo trong `jaeger_storage`. Với kiến trúc trực tiếp này, Query dùng trace storage để tính metric; không cần cấu hình SpanMetrics Connector.

### Ưu và nhược điểm

Ưu điểm:

- Ít thành phần hơn, không cần Prometheus riêng chỉ để cung cấp Monitor.
- Không phải duy trì metrics pipeline và scrape endpoint.
- Có thể dùng cùng trace storage hiện tại.

Đổi lại, truy vấn RED metrics làm việc trực tiếp trên Elasticsearch/OpenSearch. Điều này có thể tăng tải cho trace backend, đặc biệt khi có nhiều truy vấn Monitor hoặc cửa sổ thời gian rộng. Cần theo dõi query latency, CPU, heap, shard và năng lực storage; không mặc định phương án này luôn rẻ hơn Prometheus.

## 6. Bật mục Monitor trong Jaeger UI

Monitor menu được điều khiển bởi UI configuration file. Thuộc tính cần bật là:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

Lưu nội dung trên thành file JSON, ví dụ `/etc/jaeger/ui-config.json`, rồi tham chiếu từ Query extension:

```yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui-config.json
```

Giá trị mặc định của `monitor.menuEnabled` là `false`. Vì vậy, nếu không cấu hình UI file hoặc đặt thuộc tính thành false, menu Monitor sẽ không xuất hiện.

Trong container hoặc Kubernetes, file UI config phải được mount vào đúng đường dẫn mà Query extension đọc. Ví dụ dùng ConfigMap để cung cấp file JSON không chứa bí mật. Sau khi thay đổi, rollout/restart Query service theo cách triển khai của bạn và kiểm tra log khởi động để xác nhận file được đọc thành công.

### Bật menu không tự tạo dữ liệu

Có hai điều kiện độc lập:

1. Query phải có metrics backend được tham chiếu trong `storage.metrics`.
2. UI config phải bật `monitor.menuEnabled: true`.

Nếu chỉ bật UI, Jaeger có thể không quảng bá capability metrics storage và Monitor không hoạt động. Nếu metrics backend đã cấu hình nhưng menu vẫn ẩn, kiểm tra UI config file, đường dẫn mount, JSON syntax và trạng thái rollout.

## 7. Cấu hình Jaeger Query và UI đầy đủ hơn

Ví dụ dưới đây minh họa các extension được kích hoạt cùng nhau. Phần trace backend và metrics backend cần thay theo một trong hai phương án ở trên:

```yaml
service:
  extensions:
    - jaeger_storage
    - jaeger_query
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      trace_store:
        memory:
          max_traces: 100000
    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    storage:
      traces: trace_store
      metrics: spm_metrics
    ui:
      config_file: /etc/jaeger/ui-config.json
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: trace_store
```

Đây là phần khung cho Query/UI và trace ingestion. Để hoàn thiện phương án Prometheus, phải bổ sung SpanMetrics Connector, Prometheus exporter và metrics pipeline như mục 4. Đối với phương án Elasticsearch/OpenSearch, thay phần backend và query references như mục 5, không thêm metrics pipeline riêng.

Không dùng nguyên cấu hình memory backend này cho production. Nó chỉ giúp minh họa cách đặt tên và tham chiếu backend; triển khai thật cần backend bền vững, cấu hình xác thực/TLS, giới hạn tài nguyên và giám sát phù hợp.

## 8. Hiểu các metric mà Monitor sử dụng

Trong kiến trúc SpanMetrics + Prometheus, connector tạo hai nhóm metric chính:

| Metric | Kiểu | Ý nghĩa |
|---|---|---|
| `calls_total` | Counter | Tổng số span/call được quan sát, bao gồm cả span lỗi |
| `duration_[units]` | Histogram | Phân phối duration/latency của span |

Counter call được phân biệt theo nhãn trạng thái. Jaeger nhận diện lỗi qua label `status_code` có giá trị `STATUS_CODE_ERROR`. Histogram duration tạo các series như count, sum và bucket để tính percentile.

Một số tên time series thường thấy trong ví dụ Jaeger:

```promql
traces_span_metrics_calls_total
traces_span_metrics_duration_milliseconds_bucket
```

Tên chính xác phụ thuộc namespace, cấu hình connector và hành vi của Prometheus exporter. Khi Jaeger Query không tìm được metric, hãy so sánh tên mà Query truy vấn với tên thực tế trong Prometheus.

### Span kind và tránh double-count

Monitor mặc định tập trung vào span kind `SERVER`. Điều này giúp tránh đếm cả client span và server span của cùng một lời gọi liên service như hai request độc lập. Nếu service/operation chỉ có client span hoặc span kind là `UNSPECIFIED`, nó có thể xuất hiện trong Trace Search nhưng không xuất hiện trong Monitor.

Instrumentation cần đặt span kind chính xác:

- Server span mô tả request được service nhận.
- Client span mô tả lời gọi outbound đến service khác.
- Internal span mô tả thao tác nội bộ, không phải request ingress.

Nếu cần thay đổi cách tổng hợp span kind, hãy đánh giá schema metrics và truy vấn của Jaeger trước khi tùy chỉnh connector. Không bỏ span kind một cách tùy tiện vì có thể làm tăng số liệu do đếm hai phía của cùng một request.

### Cardinality và dung lượng time series

Mỗi operation có thể tạo nhiều time series theo status code, span kind và duration buckets. Với cấu hình mặc định được mô tả trong tài liệu Jaeger, số lượng điển hình có thể khoảng 72 series cho mỗi operation; trường hợp tối đa theo các giả định của tài liệu có thể khoảng 324 series cho mỗi operation.

Cardinality thực tế thay đổi theo số operation, status code, span kind, duration buckets và dimensions. Tránh đưa request ID, user ID, email, URL có ID động hoặc giá trị không giới hạn vào dimensions. Tên operation nên được chuẩn hóa, ví dụ `GET /users/{userId}` thay vì một tên riêng cho từng user.

## 9. Chất lượng instrumentation ảnh hưởng đến RED metrics

SPM được tạo từ span, do đó chất lượng span quyết định chất lượng metric:

- Service phải có `service.name` ổn định.
- Server span cần có span kind phù hợp.
- Operation name cần được chuẩn hóa.
- Lỗi phải được ghi vào span status đúng cách để metric error nhận diện được.
- Không loại bỏ dimension `status.code` nếu cần phân biệt lỗi.
- Trace context cần được truyền đúng để span đại diện cho đúng service và operation.
- Sampling và dropped spans cần được tính đến khi so sánh với số request thực tế.

Nếu Trace Search có service nhưng Monitor không có service đó, kiểm tra span kind và metric dimensions trước khi kết luận storage hỏng. Jaeger mặc định lọc theo server span kind để tránh double-count client/server.

Nếu có error span trong Jaeger nhưng error rate không tăng, kiểm tra metric do connector tạo có label `status.code` hay không. Cấu hình SpanMetrics Connector có thể vô tình loại dimension này, khiến Jaeger không thể phân biệt error series.

## 10. Xác minh cấu hình và dữ liệu

Sau khi cấu hình xong, kiểm tra theo thứ tự từ pipeline đến storage rồi đến UI.

### Bước 1 — Xác nhận component

Dùng lệnh:

```bash
jaeger components
```

Kiểm tra distribution có các component cần dùng như SpanMetrics Connector, Prometheus exporter và storage backend tương ứng. Nếu chạy Collector riêng, dùng lệnh/list component của đúng distribution đó.

### Bước 2 — Validate YAML

Với Jaeger v2:

```bash
jaeger validate --config ./jaeger.yaml
```

Kiểm tra:

- `jaeger_storage` và `jaeger_query` được khai báo.
- `service.extensions` kích hoạt các extension.
- `storage.traces` tham chiếu trace backend tồn tại.
- `storage.metrics` tham chiếu metrics backend tồn tại.
- Connector nằm trong traces pipeline và metrics pipeline.
- Prometheus exporter có endpoint hợp lệ.
- UI config path tồn tại trong container.

### Bước 3 — Xác nhận Prometheus scrape

Mở Prometheus Targets page hoặc gọi API/status tương ứng để xác nhận target của spanmetrics exporter đang UP. Sau đó truy vấn metric:

```promql
traces_span_metrics_calls_total
```

và histogram:

```promql
traces_span_metrics_duration_milliseconds_bucket
```

Tên metric có thể khác theo namespace/exporter; hãy dùng danh sách metric thực tế trong Prometheus.

### Bước 4 — Xác nhận Jaeger Query đọc metrics backend

Jaeger v2 có internal telemetry để theo dõi việc Query gọi metrics storage. Bật metrics telemetry ở một endpoint riêng, ví dụ:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
    metrics:
      level: detailed
      address: 0.0.0.0:8888
```

Sau đó truy vấn:

```bash
curl -s http://jaeger:8888/metrics | grep jaeger_metricstore
```

Các metric đáng chú ý:

- `jaeger_metricstore_requests_total`
- `jaeger_metricstore_latency_bucket`

Nhãn `operation` phân biệt thao tác như `get_call_rates`, `get_error_rates`, `get_latencies` và `get_min_step_duration`. Khi hoạt động bình thường, kết quả `result="ok"` tăng; nếu backend lỗi, `result="err"` sẽ tăng.

Cổng 8888 trong ví dụ là internal telemetry của Jaeger; không dùng chung với cổng 8889 của Prometheus exporter nếu cả hai endpoint cùng tồn tại.

### Bước 5 — Mở Monitor

Mở Jaeger UI, chọn tab Monitor và chọn service có span dữ liệu. Nếu chưa có biểu đồ, chờ đủ thời gian để Prometheus scrape và tích lũy time series. Kiểm tra khoảng thời gian UI đang chọn và bảo đảm service có đủ span trong cửa sổ đó.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Monitor tab không xuất hiện | UI config chưa bật hoặc Query không có metrics backend | Kiểm tra `monitor.menuEnabled`, `storage.metrics` và UI config mount |
| Monitor tab xuất hiện nhưng trống | Metrics backend chưa có dữ liệu hoặc Query không truy cập được | Kiểm tra Prometheus targets, metricstore telemetry và khoảng thời gian |
| Jaeger báo không tìm thấy metrics storage | Tên `storage.metrics` không khớp key trong `metric_backends` | So sánh chính xác tên backend ở hai vị trí |
| Prometheus target DOWN | Sai hostname/port, network policy hoặc exporter chưa mở | Kiểm tra endpoint 8889 và scrape target |
| Prometheus có metric nhưng Monitor trống | Metric name/schema không khớp với Query | Kiểm tra raw series và cân nhắc `normalize_calls`, `normalize_duration` |
| Error rate luôn bằng 0 | Thiếu label `status.code` hoặc span status không được instrument | Kiểm tra connector dimensions và span status |
| Service có trong Search nhưng thiếu ở Monitor | Span không phải SERVER hoặc span kind unspecified | Kiểm tra instrumentation span kind |
| Query trả HTTP 403 | Prometheus yêu cầu bearer token | Cấu hình `token_file_path` và quyền đọc secret |
| Query latency cao | Truy vấn trực tiếp trên ES/OS hoặc Prometheus quá tải | Theo dõi storage, query range, cardinality và tài nguyên |
| Metric tăng chậm hơn trace | Scrape interval, metrics flush interval hoặc ingestion delay | Kiểm tra thời gian flush, scrape và cửa sổ truy vấn |
| Một operation tạo quá nhiều series | Operation name hoặc dimensions có cardinality cao | Chuẩn hóa tên operation và loại bỏ dimension không giới hạn |

### Metric backend trả 403

Nếu Prometheus yêu cầu bearer token, Jaeger metrics backend hỗ trợ đọc token từ file:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          token_file_path: /var/run/secrets/prometheus/token
          token_override_from_context: true
```

Mount token bằng Secret hoặc secret provider. Không ghi token trực tiếp vào YAML, image hoặc command line. Đường dẫn file phải tồn tại và process Jaeger có quyền đọc.

### Metric naming mismatch

Một số phiên bản Prometheus exporter có thể thêm hậu tố `_total` cho counter hoặc thêm đơn vị vào histogram name. Jaeger có tùy chọn normalize:

```yaml
metric_backends:
  spm_metrics:
    prometheus:
      endpoint: http://prometheus:9090
      normalize_calls: true
      normalize_duration: true
```

Trước khi bật, kiểm tra tên metric thực tế. Mục tiêu là để Query tìm đúng time series được ghi, không phải thay đổi dữ liệu gốc.

## 12. Triển khai với Docker và Kubernetes

Trong Docker Compose, Jaeger Query cần phân giải được hostname Prometheus bằng DNS của network Compose. Ví dụ endpoint `http://prometheus:9090` chỉ hoạt động nếu service thực sự có tên `prometheus` và cả hai container nằm trên network có thể giao tiếp.

Trong Kubernetes, Jaeger Query thường tham chiếu Prometheus qua Service DNS:

```yaml
metric_backends:
  spm_metrics:
    prometheus:
      endpoint: http://prometheus.monitoring.svc.cluster.local:9090
```

Thay service, namespace và cluster domain theo môi trường. NetworkPolicy phải cho phép Query pod truy cập Prometheus Service. Nếu dùng SpanMetrics Connector trong một Collector riêng, Prometheus cũng cần được phép scrape exporter endpoint của Collector.

UI config JSON có thể được lưu trong ConfigMap và mount vào Query pod. Cấu hình storage, certificate và token nên dùng Secret hoặc cơ chế quản lý bí mật phù hợp. Sau khi đổi ConfigMap, bảo đảm pod thực sự nạp phiên bản config mới; mount file không có nghĩa ứng dụng luôn reload mọi cấu hình nóng.

Khi triển khai nhiều replica Query, tất cả replica phải dùng cùng tên metrics backend và UI config. Khi dùng Prometheus, chúng nên truy vấn cùng metrics store hoặc cùng cụm Prometheus-compatible backend để người dùng nhận được kết quả nhất quán.

## 13. API của Service Performance Monitoring

Jaeger UI dùng HTTP metrics API để lấy dữ liệu cho biểu đồ Monitor. Các endpoint thường có dạng:

```text
/api/metrics/calls
/api/metrics/errors
/api/metrics/latencies
```

API nhận service, khoảng thời gian, bước lấy mẫu và các tùy chọn như group theo operation hoặc quantile. HTTP JSON API được Jaeger SPM documentation mô tả là được dùng nội bộ bởi Monitor UI. Nếu xây dựng tích hợp chương trình lâu dài, nên dùng gRPC MetricsQueryService được định nghĩa trong Jaeger IDL và kiểm tra hợp đồng API của đúng phiên bản.

Không nên gọi endpoint nội bộ của UI như một API công khai ổn định nếu tài liệu không cam kết tương thích. Với tích hợp, hãy quản lý version, timeout, quyền truy cập và xử lý lỗi metrics backend.

## 14. Bài thực hành: bật Monitor với Prometheus

Mục tiêu: tạo RED metrics từ trace và hiển thị trong Jaeger Monitor.

**Bước 1 — Chuẩn bị các thành phần.** Khởi chạy Jaeger v2, Prometheus và Collector/pipeline có SpanMetrics Connector. Dùng cùng Docker network hoặc Kubernetes network để các service phân giải được hostname của nhau.

**Bước 2 — Nối traces pipeline.** Đưa `spanmetrics` vào danh sách exporter của traces pipeline và receiver của metrics pipeline. Giữ trace exporter ghi span vào Jaeger storage.

**Bước 3 — Mở Prometheus exporter.** Cấu hình endpoint, ví dụ `0.0.0.0:8889`, và thêm scrape target tương ứng trong Prometheus.

**Bước 4 — Khai báo metric backend.** Trong Jaeger `jaeger_storage.metric_backends`, tạo key `spm_metrics` với loại `prometheus` và endpoint Prometheus.

**Bước 5 — Tham chiếu trong Query.** Đặt `jaeger_query.storage.metrics: spm_metrics`; đồng thời giữ `storage.traces` trỏ đúng trace backend.

**Bước 6 — Bật UI menu.** Tạo UI JSON có `monitor.menuEnabled: true`, mount file và tham chiếu bằng `jaeger_query.ui.config_file`.

**Bước 7 — Validate và khởi động.** Chạy `jaeger validate`, kiểm tra component có sẵn và đọc log khởi động.

**Bước 8 — Gửi trace.** Dùng ứng dụng đã instrument hoặc trace generator gửi span qua OTLP. Tạo đủ request thành công và request lỗi trong nhiều operation.

**Bước 9 — Xác minh Prometheus.** Kiểm tra target UP, truy vấn calls counter và duration histogram. Xác nhận label status code có mặt.

**Bước 10 — Mở Monitor.** Chọn service, xem request rate, error rate và percentile latency. Chọn một operation có dấu hiệu bất thường và chuyển sang Search để mở trace tương ứng.

Kết quả mong đợi: Jaeger nhận span, trace storage lưu span, SpanMetrics Connector tạo RED metrics, Prometheus lưu time series và Jaeger Query đọc metrics backend để hiển thị Monitor.

### Thử phương án Elasticsearch/OpenSearch

Nếu hệ thống đã dùng Elasticsearch hoặc OpenSearch, lặp lại bài thực hành với direct-query architecture:

1. Khai báo cùng backend trong `jaeger_storage.backends` và `jaeger_storage.metric_backends`.
2. Đặt `jaeger_query.storage.traces` và `jaeger_query.storage.metrics` cùng tham chiếu backend đó.
3. Bỏ SpanMetrics Connector, Prometheus exporter và metrics pipeline.
4. Giữ UI config bật Monitor.
5. Gửi trace và mở Monitor.
6. Theo dõi query latency và tải Elasticsearch/OpenSearch khi mở biểu đồ.

Kết quả mong đợi: Query tính RED metrics trực tiếp từ trace storage, không cần metrics store riêng.

## 15. Checklist trước khi đưa vào production

- [ ] Đã chọn rõ PromQL-compatible backend hoặc Elasticsearch/OpenSearch direct query.
- [ ] Trace storage và metrics storage được phân biệt rõ trong cấu hình.
- [ ] Tên backend trong `jaeger_query.storage` khớp với key trong `jaeger_storage`.
- [ ] Với Prometheus, SpanMetrics Connector nối đúng traces và metrics pipelines.
- [ ] Prometheus scrape đúng endpoint exporter, không nhầm cổng internal telemetry.
- [ ] `jaeger_query.storage.metrics` được cấu hình.
- [ ] UI JSON có `monitor.menuEnabled: true`.
- [ ] Query extension đọc đúng UI config file.
- [ ] Instrumentation đặt `service.name`, span kind và status đúng.
- [ ] Dimension `status.code` không bị loại nếu cần error rate.
- [ ] Operation names và dimensions không tạo cardinality quá cao.
- [ ] Đã kiểm tra metric name thực tế trong backend.
- [ ] Đã xác minh metricstore internal telemetry và lỗi query.
- [ ] Token/certificate được quản lý bằng Secret hoặc secret provider.
- [ ] Query latency và tải metrics/trace storage được giám sát.
- [ ] Có kiểm thử Monitor sau rollout và sau mỗi lần nâng cấp Jaeger/Collector.

## Kết luận

Để bật Monitor trong Jaeger v2, cần cấu hình nơi tạo/lưu RED metrics, tham chiếu metrics backend trong `jaeger_query.storage.metrics` và bật `monitor.menuEnabled` trong UI configuration. Với Prometheus, SpanMetrics Connector chuyển span thành metric qua một metrics pipeline riêng; với Elasticsearch/OpenSearch, Jaeger Query có thể tính metric trực tiếp từ trace storage. Sau khi cấu hình, hãy xác minh cả pipeline, time series, metricstore connectivity và chất lượng span. Monitor chỉ phản ánh dữ liệu span đã được nhận và xử lý, vì vậy sampling, span kind, status và cardinality đều ảnh hưởng đến kết quả.

## Tài liệu tham khảo

- [Jaeger v2.23 — Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger v2.23 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger — Service Performance Monitoring Demo](https://github.com/jaegertracing/jaeger/tree/main/docker-compose/monitor)
- [OpenTelemetry Collector Contrib — SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
