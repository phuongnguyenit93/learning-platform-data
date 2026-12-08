# Chẩn đoán Monitor trống, thiếu thao tác hoặc truy vấn metric thất bại

## Mục tiêu và bối cảnh

Jaeger UI có tab **Monitor** để theo dõi hiệu năng dịch vụ bằng các chỉ số RED: Request rate, Error rate và Duration. Góc nhìn này tổng hợp span thành số request, tỷ lệ lỗi và phân vị độ trễ ở cấp service hoặc operation. Nó giúp phát hiện service có lưu lượng tăng, thao tác chậm hoặc tỷ lệ lỗi bất thường mà không cần biết trước tên operation để bắt đầu tìm kiếm.

Khi tab Monitor trống, một service không xuất hiện hoặc biểu đồ báo lỗi truy vấn, nguyên nhân có thể nằm ở nhiều lớp: UI chưa bật Monitor, trace không đến được pipeline, spanmetrics không tạo metric, Prometheus không scrape dữ liệu, Jaeger Query không kết nối được metrics backend, hoặc span không có kind/status mà truy vấn mong đợi. Với Elasticsearch/OpenSearch, nguyên nhân có thể nằm ở cấu hình metric backend hoặc quyền truy cập storage.

Bài học này thuộc chương **Giám sát dịch vụ** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là phân biệt hai kiến trúc Service Performance Monitoring (SPM) của Jaeger v2, kiểm tra từng chặng từ span đến RED metrics, xử lý trường hợp thiếu service/operation và khắc phục lỗi query metric.

## Monitor hiển thị những gì?

Monitor là giao diện Service Performance Monitoring (SPM), tổng hợp span thành RED metrics:

| Chỉ số | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Request rate | Số request/operation theo thời gian, thường biểu diễn bằng requests per second (RPS) | Lưu lượng có tăng, giảm hoặc đột biến không? |
| Error rate | Tỷ lệ request được đánh dấu lỗi | Service/operation có đang trả lỗi nhiều hơn baseline không? |
| Duration | Phân vị latency, thường gồm P50, P75 và P95 | Request điển hình và phần đuôi chậm đang thay đổi thế nào? |
| Impact | Chỉ số kết hợp latency và request rate ở cấp operation | Operation nào vừa chậm vừa có nhiều request cần ưu tiên điều tra? |

Monitor cung cấp tổng hợp ở cấp service và operation. Từ một operation đáng chú ý, UI có thể điền sẵn service, operation và lookback period vào trang Trace Search để tìm các trace cụ thể.

RED metrics được tính từ span, không phải từ mọi loại log hoặc metric ứng dụng. Do đó, Monitor phụ thuộc vào chất lượng instrumentation, sampling, pipeline và metrics storage. Một span có thể xuất hiện trong Trace Search nhưng không được đưa vào truy vấn Monitor nếu span kind không phù hợp với cách tổng hợp mặc định.

## Hai kiến trúc SPM được Jaeger v2 hỗ trợ

Jaeger v2 có hai cách tạo và truy vấn RED metrics. Cần xác định kiến trúc đang dùng trước khi kiểm tra cấu hình.

| Kiến trúc | Cách tạo RED metrics | Metrics backend | SpanMetrics Connector |
|---|---|---|---|
| Pre-computed metrics | Collector tạo metric từ span khi ingest | Prometheus hoặc backend tương thích PromQL | Cần có trong traces pipeline |
| Query trực tiếp Elasticsearch/OpenSearch | Jaeger Query tính RED metrics khi truy vấn trace storage | Elasticsearch hoặc OpenSearch đang lưu trace | Không cần connector hoặc pipeline metrics riêng |

### Kiến trúc 1: SpanMetrics Connector và PromQL-compatible backend

Luồng dữ liệu:

```mermaid
flowchart LR
    APP[Ứng dụng gửi OTLP] --> R[OTLP receiver]
    R --> P[Processors]
    P -->|Spans| TEXP[Jaeger storage exporter]
    TEXP --> TS[(Trace storage)]
    P -->|Spans| SMC[SpanMetrics Connector]
    SMC -->|Metrics| PE[Prometheus exporter]
    PE --> PM[(Prometheus / PromQL store)]
    TS --> Q[Jaeger Query]
    PM --> Q
    Q --> UI[Jaeger Monitor]
```

Collector nhận span, gửi span đến Jaeger storage exporter và đồng thời chuyển span qua SpanMetrics Connector. Connector tổng hợp span thành metrics; Prometheus exporter mở endpoint để Prometheus scrape hoặc có thể dùng một exporter kiểu push phù hợp. Jaeger Query đọc trace từ trace storage và RED metrics từ metrics backend.

Kiến trúc này phù hợp khi muốn dùng Prometheus hoặc một hệ thống tương thích PromQL để lưu metrics, có thể dùng cùng hệ sinh thái metrics hiện có. Nó cần cấu hình đúng connector, metrics pipeline, scrape target và metrics storage trong Jaeger.

### Kiến trúc 2: truy vấn trực tiếp Elasticsearch/OpenSearch

Với Elasticsearch hoặc OpenSearch, Jaeger Query có thể tính RED metrics trực tiếp từ trace data trong backend. Cách này không cần SpanMetrics Connector, không cần metrics pipeline riêng và không cần Prometheus chỉ để cấp dữ liệu cho Monitor.

Luồng dữ liệu:

```mermaid
flowchart LR
    APP[Ứng dụng gửi OTLP] --> R[OTLP receiver]
    R --> P[Processors]
    P --> E[Jaeger storage exporter]
    E --> ES[(Elasticsearch / OpenSearch)]
    ES --> Q[Jaeger Query: trace và RED queries]
    Q --> UI[Jaeger Monitor]
```

Đây là lựa chọn đơn giản hơn nếu trace storage đã là Elasticsearch/OpenSearch và phiên bản Jaeger đang dùng hỗ trợ direct metrics query cho backend đó. Không áp dụng cấu hình `metrics_storage` của Prometheus vào kiến trúc này; hãy cấu hình trace và metrics storage cùng backend Elasticsearch/OpenSearch theo schema Jaeger v2.

## Bật Monitor trong Jaeger UI

Ngay cả khi backend metrics đã hoạt động, menu Monitor có thể không xuất hiện nếu UI chưa bật tính năng. Trong UI configuration JSON, đặt:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

Giá trị mặc định của `monitor.menuEnabled` là `false`. Hãy xác nhận Jaeger Query đang nạp đúng file UI configuration và khởi động lại/reload thành phần theo cách triển khai nếu thay đổi không được nhận.

Có thể tùy chỉnh nội dung empty state để hướng dẫn người dùng khi chưa có dữ liệu, nhưng việc đổi thông báo không tạo ra RED metrics. Cần sửa pipeline hoặc metrics backend nếu Monitor thực sự không có dữ liệu.

## Cấu hình SPM với Prometheus

### Bật SpanMetrics Connector

Ví dụ cấu hình rút gọn cho Collector pipeline của Jaeger v2:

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
    timeout: 5s

connectors:
  spanmetrics:
    namespace: traces_span_metrics
    dimensions:
      - name: service.name
      - name: span.name
      - name: span.kind
      - name: status.code

exporters:
  jaeger_storage_exporter:
    trace_storage: trace_backend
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

Các điểm quan trọng:

- `spanmetrics` phải được khai báo dưới `connectors`.
- Connector phải xuất hiện trong `exporters` của traces pipeline để nhận span.
- Connector phải xuất hiện trong `receivers` của metrics pipeline để phát metrics.
- Prometheus exporter mở endpoint `8889` trong ví dụ; Prometheus phải scrape endpoint này.
- Giữ dimension `status.code` để Jaeger có thể phân biệt span lỗi khi tính Error rate.
- Tên namespace, bucket và dimensions cần được thống nhất với metric query mà Jaeger Query mong đợi.

Tên metric cụ thể có thể thay đổi theo cấu hình namespace, đơn vị duration và phiên bản Collector/Prometheus exporter. Ví dụ bên dưới dùng namespace `traces_span_metrics` và duration milliseconds.

### Cấu hình Prometheus scrape

Ví dụ Prometheus scrape config:

```yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    static_configs:
      - targets: ["jaeger:8889"]
    scrape_interval: 15s
    metrics_path: /metrics
```

Endpoint `jaeger:8889` là endpoint Prometheus exporter của SpanMetrics Connector trong ví dụ. Tên host phải phân giải được từ Prometheus; nếu Prometheus chạy ngoài Docker/Kubernetes network, dùng địa chỉ và port có thể truy cập từ môi trường đó.

### Khai báo metrics backend trong Jaeger

Trong `jaeger_storage` extension, khai báo trace backend và metrics backend riêng:

```yaml
extensions:
  jaeger_storage:
    backends:
      trace_backend:
        # Cấu hình trace storage thực tế ở đây
        memory:
          max_traces: 100000
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    traces: trace_backend
    metrics_storage: prometheus_metrics
```

`trace_backend` là nơi Jaeger lưu span; `prometheus_metrics` là nơi Jaeger Query đọc RED metrics. Hai backend có thể là hai dịch vụ độc lập. Trong production, thay ví dụ memory bằng trace storage bền vững và bảo đảm Prometheus endpoint truy cập được từ Jaeger Query.

Đừng nhầm địa chỉ Prometheus scrape endpoint `jaeger:8889` với địa chỉ Prometheus query API `http://prometheus:9090`. Jaeger Query đọc metric từ Prometheus server; Prometheus server đọc metric từ exporter.

## Cấu hình SPM với Elasticsearch/OpenSearch

Nếu dùng Elasticsearch hoặc OpenSearch làm trace storage, cấu hình cùng backend trong `metric_backends` và tham chiếu nó cho cả traces lẫn metrics.

Ví dụ Elasticsearch:

```yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &elasticsearch_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          index_prefix: jaeger
    metric_backends:
      elasticsearch_trace_storage: *elasticsearch_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage
```

Ví dụ OpenSearch có cấu trúc tương tự, dùng component `opensearch` và cùng một backend name cho `metric_backends`, `traces` và `metrics`.

Trong kiến trúc này:

- Không cần `spanmetrics` connector.
- Không cần metrics pipeline riêng chỉ để cấp Monitor.
- Không cần Prometheus chỉ để tính RED metrics.
- Jaeger Query thực hiện metrics query trực tiếp trên Elasticsearch/OpenSearch.

Đổi backend trace storage mà quên metrics backend hoặc tham chiếu khác tên có thể làm Trace Search vẫn hoạt động nhưng Monitor thất bại. Kiểm tra cả hai đường query khi thay đổi storage config.

## Phân biệt các cổng metrics thường gặp

Một lỗi cấu hình phổ biến là dùng nhầm cổng nội bộ Jaeger và cổng xuất spanmetrics.

| Cổng ví dụ | Thành phần | Mục đích |
|---:|---|---|
| `4317` | OTLP receiver | Ứng dụng gửi trace bằng OTLP/gRPC. |
| `4318` | OTLP receiver | Ứng dụng gửi trace bằng OTLP/HTTP. |
| `8888` | Jaeger internal telemetry | Prometheus scrape metrics do chính Jaeger phát, bao gồm trạng thái query metrics store. |
| `8889` | SpanMetrics Prometheus exporter | Prometheus scrape RED metrics được tạo từ span. |
| `9090` | Prometheus server (ví dụ) | Jaeger Query gửi PromQL queries đến metrics backend. |
| `16686` | Jaeger Query/UI (mặc định thường gặp) | Người dùng mở UI và truy vấn trace. |

`8888` và `8889` không thay thế nhau. Nếu scrape `8888`, bạn đang xem sức khỏe của Jaeger; nếu scrape `8889`, bạn đang thu thập metrics do SpanMetrics Connector tạo. Jaeger Query cần đọc Prometheus server ở `9090` trong ví dụ, không đọc exporter scrape endpoint `8889` như thể đó là Prometheus API.

## Runbook khi tab Monitor hoàn toàn trống

Thực hiện theo thứ tự để xác định lớp mất dữ liệu:

1. **UI:** xác nhận `monitor.menuEnabled=true` và Jaeger UI đang dùng đúng UI config.
2. **Có trace hay không:** mở Trace Search, chọn service và kiểm tra có span trong cùng time window không.
3. **Có dữ liệu span đầu vào không:** xem `otelcol_receiver_accepted_spans` và `otelcol_receiver_refused_spans` trên internal telemetry endpoint của Jaeger.
4. **Có xử lý và ghi trace không:** xem `otelcol_exporter_sent_spans` và `otelcol_exporter_send_failed_spans`.
5. **Đúng kiến trúc SPM:** xác định đang dùng PromQL backend hay Elasticsearch/OpenSearch direct query.
6. **Nếu dùng Prometheus:** xác nhận connector có trong traces pipeline, metrics pipeline có nhận connector, exporter có endpoint và Prometheus đang scrape.
7. **Nếu dùng Elasticsearch/OpenSearch:** xác nhận metrics backend được khai báo và `jaeger_query.storage.metrics` trỏ đúng backend.
8. **Query metrics backend trực tiếp:** kiểm tra RED series có dữ liệu trong đúng khoảng thời gian.
9. **Kiểm tra Jaeger Query:** xem internal metric `jaeger_metricstore_*` và log query.
10. **Kiểm tra span kind:** xác nhận span được phát với kind phù hợp, đặc biệt `SERVER` cho ingress operation mặc định.

Nếu Trace Search cũng trống, xử lý ingest/sampling/storage trước. Nếu Trace Search có trace nhưng Monitor trống, tập trung vào SPM pipeline, metrics backend, UI config và span kind.

## Kiểm tra Jaeger Query có đọc được metrics backend không

Bật internal metrics endpoint cho Jaeger, ví dụ:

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

Các metric quan trọng:

| Metric | Ý nghĩa |
|---|---|
| `jaeger_metricstore_requests_total` | Số lần Jaeger Query gọi metrics store, có nhãn operation và result. |
| `jaeger_metricstore_latency_bucket` | Phân bố latency khi Jaeger Query đọc metrics store. |

Các operation thường thấy gồm `get_call_rates`, `get_error_rates`, `get_latencies` và `get_min_step_duration`. Khi kết nối hoạt động, series có `result="ok"` cần tăng theo các lần query. Nếu `result="err"` tăng, Jaeger Query đang gặp lỗi khi đọc metrics backend; xem log để biết lỗi DNS, timeout, authentication, query syntax hoặc backend availability.

Nếu endpoint `8888` không mở, xác nhận `service.telemetry.metrics.address` và port publish/network policy. Đây là endpoint observability nội bộ của Jaeger, không phải endpoint spanmetrics `8889`.

## Query Prometheus trực tiếp

Với kiến trúc SpanMetrics Connector, kiểm tra Prometheus có nhận series do connector tạo hay không. Ví dụ các metric names thường gặp:

```promql
traces_span_metrics_calls_total
```

```promql
traces_span_metrics_duration_milliseconds_bucket
```

Counter calls và histogram duration phải tăng khi trace mới được ingest và connector xử lý. Nếu cả hai không có dữ liệu:

- Prometheus có thể chưa scrape endpoint `8889`.
- SpanMetrics Connector có thể chưa được nối vào traces/metrics pipeline.
- Ứng dụng có thể chưa gửi span hoặc sampling loại trace.
- Filter processor có thể loại span trước connector.
- Exporter có thể bind sai interface hoặc Prometheus không truy cập được endpoint.
- Metric namespace hoặc tên metric thực tế có thể khác cấu hình truy vấn.

Nếu series có dữ liệu nhưng Monitor vẫn trống, chuyển sang kiểm tra metric normalization, dimensions và Jaeger Query logs.

## Khắc phục sai khác tên metric

Một số phiên bản Prometheus exporter thêm hậu tố `_total` vào counter và thêm đơn vị vào histogram name. Jaeger Query có thể tìm metric theo tên logic như `calls` hoặc `duration_bucket`, trong khi Prometheus thực tế lưu `calls_total` và `duration_milliseconds_bucket`.

Khi log Jaeger cho thấy query đang tìm tên khác với tên series trong Prometheus, bật normalization tương ứng trong cấu hình Prometheus metric backend:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true
```

Chỉ bật các tùy chọn này khi metric names thực tế có dạng tương ứng. Trước khi thay đổi, so sánh tên trong Prometheus UI/API với query ghi trong Jaeger debug log. Nếu namespace hoặc unit được tùy chỉnh, xác nhận chúng vẫn khớp với quy tắc normalization.

## Monitor thiếu service hoặc operation

Một trường hợp dễ nhầm: service và operation xuất hiện trong Trace Search dropdown nhưng không có trong Monitor. Nguyên nhân thường gặp là span kind.

Các truy vấn Monitor mặc định tập trung vào span kind `SERVER`. Mục tiêu là đếm ingress operation một lần, tránh đếm trùng cả server span ở phía nhận và client span ở phía gọi. Vì vậy:

- Server span thường đại diện request đi vào service và được dùng cho service/operation RED metrics.
- Client span thường đại diện lời gọi đi ra; nó không nhất thiết xuất hiện như một operation riêng trong Monitor.
- Span có kind `UNSPECIFIED` hoặc kind không phù hợp có thể không được tổng hợp như mong đợi.

Nếu instrumentation không đặt `SpanKind.SERVER` cho inbound request, service có thể có trace nhưng Monitor không thấy operation. Hãy sửa instrumentation hoặc semantic instrumentation layer để server/client kind đúng vai trò. Không đổi mọi span thành `SERVER` vì sẽ làm sai ngữ nghĩa và có thể đếm trùng.

Kiểm tra raw span hoặc trace JSON để xem `kind`. Với HTTP server instrumentation, xác nhận middleware/agent thực sự tạo server span. Với RPC, database và messaging, dùng span kind phù hợp với semantic convention của loại operation.

## Monitor không hiển thị Error rate

Nếu trace có span status Error nhưng Error rate bằng 0 hoặc không có dữ liệu, kiểm tra dimension `status.code` trong SpanMetrics Connector. Jaeger cần nhãn trạng thái để xác định request lỗi.

Ví dụ dimension cần có:

```yaml
connectors:
  spanmetrics:
    dimensions:
      - name: service.name
      - name: span.name
      - name: span.kind
      - name: status.code
```

Nếu cấu hình có `exclude_dimensions: ["status.code"]`, metric có thể không còn nhãn mà Jaeger dùng để nhận diện error. Bỏ cấu hình loại trừ đó hoặc bảo đảm có dimension thay thế được Jaeger hỗ trợ. Sau thay đổi, kiểm tra raw metric labels trong Prometheus trước khi kết luận Monitor đã sửa.

Ngoài ra, xác nhận instrumentation thực sự đặt span status là Error khi thao tác thất bại. Chỉ ghi exception event mà không đặt status có thể không tạo ra Error rate như mong muốn tùy instrumentation và quy tắc truy vấn.

## Khắc phục lỗi 403 khi Jaeger Query gọi Prometheus

Nếu log có lỗi tương tự:

```text
failed executing metrics query: client_error: client error: 403
```

Prometheus hoặc metrics backend có thể yêu cầu bearer token. Jaeger cần được cấu hình để gửi token khi query metrics store.

Ví dụ:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          token_file_path: /etc/jaeger/secrets/prometheus-token
          token_override_from_context: true
```

Đảm bảo file token được mount đúng path, process Jaeger có quyền đọc và token có quyền query các metric cần thiết. Không ghi token trực tiếp vào YAML đã commit hoặc log. `token_override_from_context` quyết định cách token từ request context tương tác với token file theo cấu hình backend; chỉ bật theo chính sách xác thực của hệ thống.

Nếu lỗi là `401`, kiểm tra token hết hạn hoặc thiếu. Nếu `403`, token có thể hợp lệ nhưng không đủ quyền. Cũng kiểm tra reverse proxy, tenant header và policy của metrics backend.

## Tăng log để tìm lỗi query

Khi `jaeger_metricstore_requests_total{result="err"}` tăng hoặc Monitor không có dữ liệu dù Prometheus có series, tạm tăng log level của Jaeger Query trong môi trường có kiểm soát:

```yaml
service:
  telemetry:
    logs:
      level: debug
```

Debug log có thể cho thấy query Jaeger gửi đến Prometheus, time range, step và metric name. So sánh query này với series thực tế trong Prometheus để phát hiện:

- Sai tên metric hoặc namespace.
- Thiếu label như `service_name`, `span_name`, `span_kind` hoặc `status_code`.
- Sai đơn vị histogram duration.
- Time range không có sample hoặc scrape interval quá dài.
- Metrics store trả lỗi xác thực hoặc query timeout.

Không để debug logging ở mức cao lâu dài trong production nếu volume log lớn hoặc query có metadata nhạy cảm. Sau khi xác định nguyên nhân, trả log level về mức vận hành phù hợp.

## Ma trận triệu chứng và hướng xử lý

| Triệu chứng | Nơi kiểm tra đầu tiên | Hành động |
|---|---|---|
| Không thấy tab Monitor | UI config | Bật `monitor.menuEnabled=true`, xác nhận đúng UI config. |
| Tab Monitor có nhưng toàn bộ biểu đồ trống | Metrics pipeline/storage | Xác định kiến trúc SPM; kiểm tra connector hoặc direct metrics backend. |
| Trace Search cũng không có span | Ingest/sampling/storage | Kiểm tra OTLP receiver, sampler, exporter và trace storage trước. |
| Trace có nhưng Monitor không có service | Span kind và metrics aggregation | Kiểm tra server span kind, spanmetrics series và time window. |
| Có service nhưng thiếu một số operation | Operation span kind/name | Kiểm tra `SERVER` kind, tên span và instrumentation. |
| Request rate có nhưng Error rate trống | Span status dimension | Giữ `status.code`, kiểm tra status Error và metric labels. |
| P95/P75/P50 trống | Duration histogram | Kiểm tra duration bucket series, unit và normalization. |
| Jaeger metricstore `result="err"` tăng | Jaeger Query → metrics backend | Đọc log, kiểm tra URL, DNS, timeout, TLS và authentication. |
| Prometheus có series nhưng UI trống | Query/metric naming | So sánh query log, bật `normalize_calls`/`normalize_duration` khi cần. |
| Lỗi 403 | Token và authorization | Cấu hình `token_file_path`, quyền file và quyền query. |
| Chỉ dữ liệu cũ xuất hiện | Scrape, flush interval và time range | Kiểm tra scrape interval, connector flush interval và thời gian truy vấn. |
| Monitor hoạt động sau khi gửi nhiều trace nhưng trống lúc đầu | Chưa có đủ dữ liệu hoặc chưa đến lần scrape/flush | Tạo traffic thử nghiệm, chờ flush/scrape rồi truy vấn lại. |

## Quy trình kiểm chứng từ đầu đến cuối

1. Gửi một số request thử nghiệm qua service có inbound server instrumentation.
2. Xác nhận trace xuất hiện trong Jaeger Trace Search.
3. Kiểm tra span có `service.name`, tên operation, `SpanKind.SERVER` và status phù hợp.
4. Với PromQL architecture, xác nhận SpanMetrics Connector nhận span và xuất `calls_total` cùng duration histogram.
5. Xác nhận Prometheus scrape endpoint connector và query được các series mới.
6. Xác nhận Jaeger Query đọc được metrics backend qua `jaeger_metricstore_*` với `result="ok"`.
7. Xác nhận UI config bật Monitor.
8. Chọn đúng time range và service; xem request rate, error rate và duration percentiles.
9. Từ operation có latency/error cao, mở Trace Search để xác định trace mẫu.
10. Nếu dùng Elasticsearch/OpenSearch direct mode, bỏ qua connector/Prometheus và kiểm tra metrics backend tham chiếu cùng trace storage.

Một kiểm thử tốt nên có cả request thành công và request lỗi có span status Error, đồng thời có operation được instrument đúng span kind. Như vậy có thể xác nhận cả Request rate lẫn Error rate và latency histogram.

## Lưu ý về sampling và cardinality

SPM tính RED metrics từ các span được Collector nhận. Nếu SDK sampling quá thấp, metrics sẽ phản ánh tập trace đã lấy mẫu thay vì toàn bộ request thật. Hãy xem xét sampling policy khi so sánh request rate của Monitor với request counter từ ứng dụng hoặc gateway.

SpanMetrics Connector tạo time series theo các dimensions như service, operation, span kind và status. Thêm dimension có giá trị biến thiên cao như user ID, request ID, raw URL hoặc order ID có thể làm cardinality tăng mạnh, gây tốn RAM, disk và chi phí metrics backend. Chỉ dùng dimensions có cardinality thấp, ổn định và thực sự cần cho truy vấn.

Không thêm trace ID làm dimension của spanmetrics. Dùng trace ID qua exemplar hoặc liên kết log để chuyển từ metric sang trace nếu hệ thống hỗ trợ; không tạo một time series riêng cho mỗi trace.

## Checklist vận hành Monitor

- [ ] Đã bật `monitor.menuEnabled=true` trong UI configuration.
- [ ] Đã xác định rõ đang dùng PromQL-compatible backend hay Elasticsearch/OpenSearch direct query.
- [ ] Nếu dùng Prometheus, SpanMetrics Connector được nối vào cả traces và metrics pipeline.
- [ ] Prometheus scrape đúng endpoint exporter, ví dụ `8889`.
- [ ] Jaeger Query tham chiếu đúng metrics backend và endpoint Prometheus API, ví dụ `9090`.
- [ ] Nếu dùng Elasticsearch/OpenSearch, `traces` và `metrics` cùng tham chiếu backend phù hợp.
- [ ] Internal telemetry Jaeger có endpoint riêng, ví dụ `8888`, không nhầm với connector exporter.
- [ ] `status.code` không bị loại nếu cần Error rate.
- [ ] Inbound operation có `SpanKind.SERVER` đúng ngữ nghĩa.
- [ ] Metric names và duration units khớp với truy vấn Jaeger; normalization chỉ bật khi cần.
- [ ] Jaeger metricstore query có `result="ok"` và không tăng lỗi.
- [ ] Bearer token và quyền metrics query được cấu hình nếu backend yêu cầu.
- [ ] Sampling và dimensions được kiểm soát để RED metrics có ý nghĩa và cardinality phù hợp.
- [ ] Đã kiểm tra Monitor bằng request thành công, request lỗi và nhiều operation.

## Ghi nhớ

Monitor của Jaeger v2 là Service Performance Monitoring, hiển thị RED metrics theo service và operation. Có hai kiến trúc: tạo metric từ span bằng SpanMetrics Connector rồi lưu trong PromQL-compatible backend; hoặc để Jaeger Query tính metric trực tiếp từ Elasticsearch/OpenSearch. Cần bật `monitor.menuEnabled` trong UI config.

Khi Monitor trống, kiểm tra từ UI, trace ingest, spanmetrics, metrics backend đến Jaeger Query. Nếu service/operation có trong Trace Search nhưng thiếu ở Monitor, kiểm tra `SpanKind.SERVER`. Nếu Error rate thiếu, giữ dimension `status.code`. Nếu Prometheus có dữ liệu nhưng UI trống, so sánh metric names/labels với query log và kiểm tra normalization. Phân biệt cổng internal telemetry của Jaeger (ví dụ `8888`), cổng exporter spanmetrics (ví dụ `8889`) và Prometheus query API (ví dụ `9090`).

## Tài liệu tham khảo

- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): Monitor tab, RED metrics, hai kiến trúc SPM và runbook troubleshooting.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình Collector pipeline, storage và Jaeger Query extension.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): internal telemetry, receiver/exporter metrics và health checks.
- [OpenTelemetry Collector – SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector): tạo RED metrics từ span và cấu hình dimensions/buckets.
- [OpenTelemetry Collector – Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/): kiểm tra receiver, processor, exporter và telemetry pipeline.
