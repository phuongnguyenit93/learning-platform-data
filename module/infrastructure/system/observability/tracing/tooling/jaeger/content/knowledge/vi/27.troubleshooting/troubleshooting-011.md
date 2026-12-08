# Monitor trống hoặc đồ thị phụ thuộc thiếu dữ liệu tổng hợp

## Mục tiêu và bối cảnh

Jaeger UI có hai nhóm màn hình tổng hợp thường được dùng để quan sát kiến trúc và hiệu năng: **Monitor** hiển thị request rate, error rate và latency (RED metrics) theo service/operation; **Dependencies/System Architecture** hiển thị quan hệ gọi giữa các service. Các màn hình này không nhất thiết được tạo trực tiếp từ một truy vấn trace giống nhau. Monitor cần nguồn metrics được cấu hình cho Jaeger Query; đồ thị phụ thuộc với distributed storage cần dữ liệu dependency được tổng hợp bởi job phù hợp.

Vì vậy, việc Trace Search vẫn tìm thấy span không chứng minh Monitor hoặc Dependencies đã có dữ liệu. Một trace có thể được lưu thành công nhưng không tạo RED metrics do thiếu SpanMetrics Connector, sai metrics backend, sai span kind hoặc label. Tương tự, trace storage có thể chứa đầy đủ trace nhưng trang Dependencies vẫn trống nếu chưa chạy job xây dựng service graph.

Bài học này thuộc chương **Xử lý sự cố** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là phân biệt nguyên nhân của Monitor trống với đồ thị phụ thuộc thiếu dữ liệu, kiểm tra từ UI đến Query service, metrics backend và trace storage, xác định pipeline/aggregation job bị thiếu, rồi khôi phục dữ liệu tổng hợp mà không nhầm lẫn giữa lỗi ingest và lỗi hiển thị.

## Phân biệt ba màn hình và nguồn dữ liệu

Trước khi điều tra, xác định chính xác màn hình đang gặp vấn đề:

| Màn hình | Nội dung | Nguồn dữ liệu | Cơ chế tạo dữ liệu |
|---|---|---|---|
| Monitor (SPM) | Request rate, error rate, latency P50/P75/P95 theo service/operation | PromQL-compatible metrics backend hoặc Elasticsearch/OpenSearch | SpanMetrics Connector tạo RED metrics trước, hoặc Jaeger Query tính từ trace storage khi dùng backend hỗ trợ. |
| System Architecture / Dependencies | Các cạnh gọi trực tiếp giữa service | Trace storage hoặc dependency data đã tổng hợp | In-memory có thể tính on-demand; distributed storage cần Spark/Flink job theo cấu hình. |
| Deep Dependency Graph | Chuỗi phụ thuộc bắc cầu qua một service được chọn | Các trace trong search results hiện tại | UI dựng graph từ tập trace kết quả tìm kiếm; không phải cùng một kho RED metrics. |

Ba cơ chế này độc lập. Bật menu Monitor không tự tạo metrics; có trace trong storage không tự động tạo dependency index; có metrics RED không đồng nghĩa service graph đã được tính.

### Xác nhận dữ liệu trace gốc trước

Mở Trace Search và kiểm tra một khoảng thời gian đã biết có traffic. Chọn service, operation và lookback rộng hơn một chút so với thời điểm phát sinh request. Nếu không tìm thấy trace:

- Kiểm tra ứng dụng có instrument và export OTLP hay không.
- Kiểm tra Jaeger receiver accepted/refused spans.
- Kiểm tra exporter sent/failed spans và storage backend.
- Kiểm tra sampling, retention và thời gian đồng hồ.

Nếu Trace Search có dữ liệu nhưng Monitor hoặc Dependencies không có, tập trung vào tầng tổng hợp/query của màn hình tương ứng. Không thay đổi sampling hoặc receiver trước khi xác định trace gốc có thực sự thiếu.

## Chẩn đoán Monitor (Service Performance Monitoring)

Monitor hiển thị RED metrics được tổng hợp từ span. Với Jaeger v2, có hai kiến trúc hợp lệ để Query service lấy metrics:

1. **Pre-computed metrics:** SpanMetrics Connector đọc span trong traces pipeline, tạo metrics và ghi vào Prometheus hoặc một PromQL-compatible backend.
2. **Direct query:** Jaeger Query tính RED metrics trực tiếp từ Elasticsearch/OpenSearch trace storage; không cần SpanMetrics Connector hoặc metrics pipeline riêng.

Trước khi kiểm tra cấu hình, xác định deployment đang dùng kiến trúc nào. Không tìm Prometheus exporter ở một deployment dùng direct Elasticsearch/OpenSearch rồi kết luận bị thiếu component.

### Kiểm tra menu Monitor có được bật không

Monitor menu mặc định có thể bị ẩn trong UI configuration. Trong file JSON cấu hình giao diện được Query extension nạp, cần có:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

Trong Jaeger v2, đường dẫn file UI config được cấu hình ở `extensions.jaeger_query.ui.config_file`. Ví dụ phần liên quan:

```yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/config-ui.json
```

Nếu menu Monitor không xuất hiện, kiểm tra file có được mount đúng, Query service có đọc file thành công và browser có đang tải UI config mới hay không. Việc bật `menuEnabled` chỉ làm menu xuất hiện; nó không tạo dữ liệu RED metrics.

### Kiến trúc A: SpanMetrics Connector và Prometheus

Đường dữ liệu phải đầy đủ từ trace receiver đến metrics backend:

```mermaid
flowchart LR
    APP[Ứng dụng / OTLP] --> R[OTLP receiver]
    R -->|spans| T[Trace storage exporter]
    R -->|spans| S[SpanMetrics Connector]
    T --> DB[(Jaeger trace storage)]
    S -->|metrics| PE[Prometheus exporter :8889]
    PE -->|scrape| P[(Prometheus :9090)]
    DB --> Q[Jaeger Query]
    P --> Q
    Q --> UI[Monitor tab]
```

Pipeline traces cần gửi span tới cả storage exporter và connector; metrics pipeline cần nhận output từ connector và xuất metrics:

```yaml
connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2.5s, 5s, 10s]

exporters:
  prometheus:
    endpoint: "0.0.0.0:8889"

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

Đoạn cấu hình là phần minh họa pipeline; ghép vào cấu hình Jaeger v2 thực tế với receiver, exporter và processor đã khai báo. Nếu traces pipeline chỉ có `jaeger_storage_exporter` mà không có `spanmetrics`, Monitor sẽ không có RED metrics theo kiến trúc pre-computed.

Jaeger Query cũng phải trỏ đến metrics backend Prometheus-compatible:

```yaml
extensions:
  jaeger_storage:
    backends:
      trace_backend:
        # Cấu hình trace storage hiện tại
        elasticsearch:
          # server_urls, auth, index settings...
          server_urls: [http://elasticsearch:9200]
    metric_backends:
      metrics_backend:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    traces: trace_backend
    metrics_storage: metrics_backend
```

Trong mô hình này, Prometheus scrape endpoint của Prometheus exporter (ví dụ port `8889`), còn Jaeger Query gọi Prometheus server API (ví dụ port `9090`). Hai địa chỉ này không phải một:

- `8889`: endpoint do Collector Prometheus exporter mở để Prometheus scrape.
- `9090`: HTTP API của Prometheus mà Jaeger Query truy vấn.
- `8888`: internal telemetry của Jaeger/Collector, không phải endpoint SpanMetrics exporter.

Nếu `8889` không được scrape, metrics có thể chỉ tồn tại trong process Collector nhưng không có trong Prometheus. Nếu Jaeger Query trỏ nhầm `8889` thay vì Prometheus API, Monitor không thể lấy dữ liệu.

### Kiến trúc B: Elasticsearch/OpenSearch trực tiếp

Nếu trace storage là Elasticsearch hoặc OpenSearch, Jaeger v2 có thể tính RED metrics trực tiếp từ backend. Cách này không cần SpanMetrics Connector và metrics pipeline riêng.

Ví dụ với Elasticsearch:

```yaml
extensions:
  jaeger_storage:
    backends:
      es_backend: &es_config
        elasticsearch:
          server_urls: [http://elasticsearch:9200]
    metric_backends:
      es_backend: *es_config

  jaeger_query:
    storage:
      traces: es_backend
      metrics: es_backend
```

Với OpenSearch, thay block `elasticsearch` bằng `opensearch` và giữ tham chiếu traces/metrics tới cùng backend đã khai báo. Cú pháp chi tiết của storage backend, authentication, TLS và index prefix phải khớp phiên bản Jaeger đang triển khai.

Nếu đang dùng Cassandra hoặc backend khác, không giả định direct query SPM được hỗ trợ giống Elasticsearch/OpenSearch. Dùng kiến trúc PromQL-compatible backend nếu phù hợp, hoặc xác minh rõ khả năng của storage implementation.

## Kiểm tra theo từng lớp khi Monitor trống

### Lớp 1: Trace Search có span không?

Chọn khoảng thời gian cụ thể và xác nhận trace có service/operation tương ứng. Nếu trace có nhưng Monitor không có service/operation, kiểm tra span kind và resource attributes trước khi xem Prometheus.

Monitor thường dùng span kind `SERVER` cho các phép tổng hợp request nhằm tránh đếm hai lần cả client span và server span của cùng một call. Vì vậy, service có thể xuất hiện trong Trace Search nhưng không xuất hiện trong Monitor nếu instrumentation phát span `CLIENT` hoặc `UNSPECIFIED` cho operation inbound.

Kiểm tra:

- Inbound server operation có `SPAN_KIND_SERVER` không?
- Service có `service.name` ổn định trong resource attributes không?
- Operation name có giá trị hữu ích hay rỗng/động không?
- Span status có được đặt đúng khi request lỗi không?
- Có processor filter/drop span trước SpanMetrics Connector không?

Không đổi mọi span thành `SERVER` chỉ để làm Monitor hiện dữ liệu. Client span cần giữ kind `CLIENT`; chỉ sửa instrumentation của server operation đang khai báo sai.

### Lớp 2: Connector có nhận span và tạo metrics không?

Với kiến trúc Prometheus, xác nhận:

1. `spanmetrics` được khai báo trong `connectors`.
2. Traces pipeline liệt kê `spanmetrics` trong exporters.
3. Metrics pipeline có receiver `spanmetrics`.
4. Metrics pipeline có exporter Prometheus hoặc exporter push phù hợp.
5. Collector không báo lỗi khởi tạo connector, exporter hoặc pipeline.

Kiểm tra endpoint exporter, ví dụ:

```bash
curl -sS http://otel-collector:8889/metrics \
  | grep -E 'traces_span_metrics_(calls|duration)'
```

Tên metric có thể khác nếu connector namespace/units được tùy chỉnh. Với cấu hình mặc định phổ biến, cần tìm các metric tương tự:

- `traces_span_metrics_calls_total`
- `traces_span_metrics_duration_milliseconds_bucket`

Nếu không có các metric này ở endpoint exporter, lỗi nằm ở connector, traces pipeline hoặc metrics pipeline trước khi Prometheus scrape.

### Lớp 3: Prometheus có scrape được endpoint không?

Kiểm tra Prometheus Targets và trạng thái scrape:

- Target có xuất hiện trong Prometheus không?
- `UP` có bằng `1` không?
- Scrape error có phải timeout, connection refused, DNS hoặc HTTP status không?
- `scrape_interval` có phù hợp với flush interval của connector không?
- Label relabeling có vô tình loại các series cần thiết không?

Ví dụ scrape config:

```yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    scrape_interval: 15s
    static_configs:
      - targets: [otel-collector.observability.svc:8889]
```

Endpoint phải truy cập được từ Prometheus Pod/host, không chỉ từ bên trong Collector. Kiểm tra Service/EndpointSlice, port name, NetworkPolicy và listener bind address.

### Lớp 4: Prometheus có lưu series và có dữ liệu trong khoảng thời gian UI hỏi không?

Chạy truy vấn trực tiếp trên Prometheus expression browser hoặc API:

```promql
sum by (service_name, span_name) (
  rate(traces_span_metrics_calls_total[5m])
)
```

Kiểm tra histogram:

```promql
sum by (service_name, span_name, le) (
  rate(traces_span_metrics_duration_milliseconds_bucket[5m])
)
```

Nếu truy vấn trả rỗng:

- Xác nhận metric name thực tế trên `/metrics`.
- Kiểm tra `namespace`, units và exporter suffix.
- Kiểm tra timestamp/clock skew và thời gian query.
- Kiểm tra metric retention và scrape history.
- Kiểm tra có service/operation label đúng với dữ liệu đang xem không.

Đừng copy PromQL ở ví dụ vào production mà không xem label thực tế. Namespace, metric suffix, dimensions và histogram unit có thể khác giữa các phiên bản/cấu hình.

### Lớp 5: Jaeger Query có đọc được metrics backend không?

Jaeger Query cần cấu hình đúng `metric_backends` và tham chiếu backend đó trong `jaeger_query`. Kiểm tra endpoint Prometheus API, DNS, TLS, authentication và quyền truy cập từ Query Pod.

Jaeger internal telemetry có thể cho biết metrics query thành công hay thất bại. Tìm các metric dạng:

- `jaeger_metricstore_requests_total`
- `jaeger_metricstore_latency_bucket`

Label `operation` thường phân biệt các truy vấn như `get_call_rates`, `get_error_rates`, `get_latencies` và `get_min_step_duration`; label `result` cho biết `ok` hay `err`. Nếu `result="err"` tăng, đọc log Query để biết endpoint, status code hoặc lỗi parse.

Internal metrics của Jaeger có thể được expose trên port riêng, ví dụ `8888`. Đây là endpoint telemetry của process, không phải Prometheus exporter cho SpanMetrics. Dùng schema `service.telemetry.metrics.readers` phù hợp phiên bản Collector đang đóng gói; không trộn cấu hình legacy `address` nếu phiên bản hiện tại đã bỏ qua trường đó.

### Lớp 6: Tên metric và schema có khớp điều Jaeger Query mong đợi không?

Prometheus exporter/Collector version có thể thay đổi cách đặt tên counter và histogram. Ví dụ backend có `calls_total` trong khi Jaeger Query đang tìm tên chuẩn hóa khác, hoặc duration metric có suffix đơn vị.

Với Prometheus metric backend, có thể cần bật normalization phù hợp:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      metrics_backend:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true
```

Chỉ bật khi đã xác nhận metric names thực tế không khớp tên Jaeger Query mong đợi. Không bật tùy tiện nếu backend đã xuất đúng schema, vì normalization sai có thể làm Query tìm một tên không tồn tại.

### Lớp 7: Error metrics thiếu nhưng error trace vẫn hiện

Jaeger dùng dimension trạng thái để phân biệt call thành công và lỗi. Nếu `status.code` bị loại khỏi SpanMetrics dimensions, Monitor có thể đếm call nhưng không phân loại error đúng.

Kiểm tra cấu hình connector có loại `status.code` hay không:

```yaml
connectors:
  spanmetrics:
    # Không loại dimension status.code nếu Monitor cần error rate.
    exclude_dimensions: []
```

Đoạn trên chỉ minh họa nguyên tắc; không thêm `exclude_dimensions: []` nếu schema/connector version của bạn không yêu cầu trường này. Hãy bảo đảm `status.code` có mặt trong metrics labels/dimensions mà Jaeger Query cần. Nếu một processor xóa status hoặc instrumentation không đặt span status, error rate cũng không thể được tính đúng.

### Lỗi 403 khi Query metrics

Nếu Jaeger Query gọi Prometheus và nhận HTTP 403, kiểm tra bearer token hoặc authorization policy. Jaeger metrics backend hỗ trợ cấu hình `token_file_path` để đọc token từ file; `token_override_from_context` có thể điều khiển việc ưu tiên token từ request context theo cấu hình được hỗ trợ.

Không nhúng token vào endpoint URL hoặc log. Mount Secret dưới dạng file có quyền đọc tối thiểu và xác minh Query Pod có thể đọc đúng file.

## Chẩn đoán đồ thị phụ thuộc thiếu dữ liệu

### Phân biệt System Architecture và Deep Dependency Graph

Jaeger UI có hai cách nhìn topology:

- **System Architecture:** graph một hop thể hiện các cặp service có quan hệ gọi trực tiếp. Với in-memory storage, graph có thể được tính on-demand; với distributed storage, cần job Spark/Flink để tổng hợp dữ liệu.
- **Deep Dependency Graph:** graph bắc cầu qua một focal service, ví dụ `A → B → C`. Trong Jaeger v2.23, graph này được dựng từ các trace trong search results hiện tại; nó không tự động quét toàn bộ storage để tạo graph tổng thể.

Nếu đang dùng Deep Dependency Graph, chọn focal service và mở một tập search results chứa trace đi qua chuỗi service cần xem. Nếu search results không có đủ trace hoặc time range quá hẹp, graph có thể thiếu node/edge dù dependency aggregation job đang chạy bình thường.

### Distributed storage cần job tổng hợp System Architecture

Với Cassandra, Elasticsearch hoặc OpenSearch, Jaeger không quét toàn bộ trace storage mỗi lần người dùng mở Dependencies vì chi phí quá cao. Cần tạo dependency data bằng job bên ngoài:

- `spark-dependencies`: job Spark đời trước, thường chạy định kỳ để đọc trace và tạo dependency graph theo time window.
- `jaeger-analytics`: các job Flink streaming mới hơn, hiện được tài liệu Jaeger mô tả là experimental, có thể xây dựng service graph liên tục theo các khoảng thời gian nhỏ hơn.

Nếu dùng distributed storage và chưa triển khai một trong các job phù hợp, trang Dependencies có thể trống dù Trace Search hoạt động bình thường.

### Kiểm tra job tổng hợp

Kiểm tra theo các câu hỏi:

1. Job Spark/Flink có được triển khai trong môi trường này không?
2. Job có dùng đúng storage backend, index/table prefix, namespace và credentials như Jaeger Query không?
3. Job đọc đúng time window có dữ liệu không?
4. Job có quyền đọc trace và ghi dependency data không?
5. Job có chạy thành công và cập nhật kết quả gần đây không?
6. Query service có cấu hình cùng dependency storage/reader không?
7. UI đang truy vấn khoảng thời gian nào và dữ liệu tổng hợp đã bao phủ khoảng đó chưa?

Với Spark job chạy theo lịch, dữ liệu có thể trễ đến lần chạy kế tiếp. Ví dụ job chạy mỗi giờ thì trace vừa ingest có thể chưa xuất hiện ngay trong Dependencies. Kiểm tra `endTs`, `lookback`, lịch chạy, watermark và khoảng retention trước khi kết luận job bị lỗi.

Không chạy job với wildcard hoặc time range quá rộng khi chưa đánh giá tải. Job có thể scan nhiều trace, gây áp lực lên storage. Hãy dùng cửa sổ thời gian phù hợp và quan sát job duration, throughput, retries và output freshness.

### Kiểm tra trace có đủ quan hệ service

Dependency graph cần trace thể hiện quan hệ giữa các service. Kiểm tra:

- Inbound/outbound spans có được tạo ở hai phía của call không?
- Trace context có được truyền qua HTTP headers hoặc message headers không?
- Downstream span có cùng trace ID và đúng parent/link không?
- Resource `service.name` có chính xác và ổn định không?
- Instrumentation có tạo span cho network client/server hoặc messaging operation không?
- Processor có drop span trước khi storage ghi không?

Nếu mỗi service tạo một root trace độc lập, Jaeger không thể suy ra quan hệ gọi chỉ từ timestamp gần nhau. Cần sửa context propagation và instrumentation. Với async messaging, phải inject/extract context qua message headers; HTTP propagator không tự truyền qua Kafka.

Sampling cũng ảnh hưởng graph. Nếu chỉ giữ một phần trace, các cạnh hiếm có thể không xuất hiện trong cửa sổ tổng hợp. Nếu sampling khác nhau giữa service hoặc có filter theo operation, graph có thể thiên lệch. Không tăng sampling toàn hệ thống chỉ để làm graph dày hơn; trước hết xác nhận trace context và policy hiện tại.

### UI menu Dependencies và giới hạn graph

Nếu menu Dependencies không xuất hiện, kiểm tra UI config:

```json
{
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  }
}
```

`menuEnabled` điều khiển việc hiển thị menu. `dagMaxNumServices` giới hạn số service trước khi DAG view bị vô hiệu hóa để tránh render graph quá lớn; nếu vượt ngưỡng, cần giới hạn phạm vi dữ liệu hoặc điều chỉnh giá trị sau khi đánh giá hiệu năng UI.

Menu xuất hiện nhưng graph trống thường là vấn đề dependency data, time window hoặc graph generation. Menu biến mất hoàn toàn thường là UI configuration hoặc giới hạn hiển thị. Phân biệt hai trường hợp trước khi kiểm tra storage.

## Ma trận triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Kiểm tra đầu tiên |
|---|---|---|
| Monitor menu không xuất hiện | `monitor.menuEnabled` đang false hoặc UI config không được nạp | Query extension `ui.config_file`, file JSON và browser cache. |
| Monitor mở được nhưng tất cả biểu đồ rỗng | Metrics backend chưa cấu hình, không có metrics hoặc Query không đọc được backend | Kiểm tra kiến trúc SPM, metric backend và Prometheus query. |
| Trace Search có span nhưng Monitor thiếu service | Span kind không phải SERVER hoặc thiếu `service.name` | Xem span kind và resource attributes. |
| Calls có nhưng error rate bằng 0 | Thiếu `status.code`, span status không được đặt hoặc dimension bị exclude | Kiểm tra SpanMetrics labels và instrumentation. |
| Metrics có trên Collector nhưng không có trong Prometheus | Prometheus không scrape đúng endpoint hoặc target DOWN | Kiểm tra target `8889`, scrape error và NetworkPolicy. |
| Prometheus có metrics nhưng Monitor trống | Jaeger Query sai endpoint/auth, metric naming mismatch hoặc query window không có data | `jaeger_metricstore_*`, Query logs, normalization và PromQL. |
| Jaeger Query nhận 403 | Thiếu bearer token/quyền truy cập Prometheus | Kiểm tra `token_file_path` và policy. |
| Dependencies menu không có | UI config tắt menu | `dependencies.menuEnabled`. |
| Dependencies menu có nhưng graph rỗng với Elasticsearch/OpenSearch/Cassandra | Chưa chạy dependency job hoặc job không ghi output | Kiểm tra Spark/Flink job, storage prefix và time window. |
| System Architecture có một số edge nhưng thiếu nhiều edge | Sampling, propagation, job window hoặc instrumentation không đầy đủ | Trace context, sampling và aggregation freshness. |
| Deep Dependency Graph rỗng | Search results không có trace đủ chuỗi hoặc chưa chọn focal service | Chọn service/time range và kiểm tra trace kết quả. |
| Graph chỉ có service mà không có operation | Đang xem service-level graph hoặc dữ liệu không đủ granularity | Kiểm tra graph mode và span operation metadata. |

## Quy trình điều tra end-to-end

### Runbook cho Monitor trống

1. Xác nhận menu Monitor đã bật trong UI config.
2. Chọn một service/time range có trace trong Trace Search.
3. Xác định SPM đang dùng SpanMetrics + Prometheus hay direct Elasticsearch/OpenSearch.
4. Với SpanMetrics: xác nhận connector trong traces pipeline và metrics pipeline nhận connector output.
5. Gọi endpoint exporter (ví dụ `:8889/metrics`) để tìm `calls` và `duration` series.
6. Kiểm tra Prometheus scrape target UP và query trực tiếp metrics.
7. Xác nhận Jaeger Query `metric_backends` trỏ đến Prometheus API đúng, không phải exporter scrape endpoint.
8. Xem `jaeger_metricstore_requests_total` với `result=ok/err` và Query logs.
9. Kiểm tra metric name normalization, `status.code`, `service.name` và `SPAN_KIND_SERVER`.
10. Xác nhận query time range, retention và timestamp nằm trong cửa sổ UI.
11. Nếu dùng direct ES/OpenSearch, xác nhận `jaeger_query.storage.traces` và `storage.metrics` trỏ đúng backend.
12. Refresh UI sau khi metrics mới đã được scrape và query backend đã có dữ liệu.

### Runbook cho Dependencies trống

1. Xác định đang xem System Architecture hay Deep Dependency Graph.
2. Xác nhận Trace Search có trace trong cùng time window và service chain mong đợi.
3. Nếu dùng in-memory storage, kiểm tra trace còn nằm trong memory và chưa bị eviction.
4. Nếu dùng distributed storage, xác nhận Spark dependency job hoặc Flink analytics job được triển khai.
5. Kiểm tra job logs, schedule, read/write permissions và storage prefix.
6. Xác nhận job đọc đúng time window và output được ghi vào dependency storage.
7. Kiểm tra Query service có thể đọc dependency data.
8. Kiểm tra trace context propagation, parent/link relationships và `service.name`.
9. Đánh giá sampling/filtering có loại các trace tạo cạnh hiếm không.
10. Với Deep Dependency Graph, chọn focal service và search results có đủ trace đi qua chuỗi.
11. Kiểm tra UI config `dependencies.menuEnabled` và `dagMaxNumServices`.
12. Chạy lại hoặc chờ aggregation job theo lịch, sau đó xác minh thời điểm dữ liệu mới nhất.

## Các phép kiểm tra cụ thể

### Kiểm tra endpoint Prometheus exporter

```bash
curl -fsS http://otel-collector:8889/metrics \
  | grep -E 'traces_span_metrics_(calls_total|duration_milliseconds_bucket)'
```

Nếu lệnh không trả series, xác minh connector/pipeline trước khi kiểm tra Jaeger Query.

### Kiểm tra internal metric store requests

```bash
curl -fsS http://jaeger-query:8888/metrics \
  | grep jaeger_metricstore_requests_total
```

Nếu counter `result="err"` tăng, lấy log Query trong cùng khoảng thời gian để xác định lỗi Prometheus/backend. Port `8888` chỉ là ví dụ; dùng đúng internal telemetry endpoint đã cấu hình.

### Kiểm tra Prometheus trực tiếp

```bash
curl -G --data-urlencode \
  'query=sum(rate(traces_span_metrics_calls_total[5m]))' \
  http://prometheus:9090/api/v1/query
```

Nếu Prometheus trả vector rỗng, Jaeger Query không thể hiển thị RED metrics từ cùng series đó. Nếu Prometheus có kết quả nhưng Monitor rỗng, tập trung vào Query metric backend, naming normalization, auth và UI time range.

### Kiểm tra trace và service identity

Chọn trace mẫu có nhiều service. Trong mỗi span, kiểm tra resource `service.name`, span kind, operation name, status và parent/link. Đối chiếu service name trong Trace Search với label service trong metrics. Sai khác như `checkout`, `checkout-api` và `checkout-api-prod` tạo ra các nhóm riêng và khiến người vận hành tưởng dữ liệu bị thiếu.

## Lưu ý về sampling, time window và retention

RED metrics và dependency graph được tạo từ dữ liệu trace đã được ingest/sampling. Nếu SDK head-sample 10%, metrics đếm các span được gửi, không tự động đại diện đầy đủ cho 100% request nghiệp vụ. Nếu cần dùng Monitor như nguồn RED chính xác cho SLO, hãy hiểu semantics sampling và cân nhắc lấy metrics nghiệp vụ trực tiếp từ ứng dụng hoặc dùng chính sách sampling phù hợp.

Tail sampling cũng có thể tạo độ trễ trước khi span được gửi vào storage/metrics connector, tùy vị trí connector trong pipeline. Với dependency job chạy định kỳ, graph còn có độ trễ do lịch tổng hợp. Một khoảng lookback ngắn có thể chưa chứa đủ dữ liệu.

Retention của metrics backend và trace/dependency storage phải bao phủ cửa sổ người dùng muốn xem. Nếu Prometheus chỉ giữ metrics vài giờ, Monitor không thể vẽ trend 7 ngày dù trace storage giữ trace 30 ngày. Tương tự, nếu trace bị xóa trước khi dependency job chạy, graph không thể tổng hợp các quan hệ đó.

## Những thay đổi không nên làm khi chưa có bằng chứng

- Không tăng sampling toàn hệ thống chỉ vì Monitor trống; kiểm tra connector và metrics backend trước.
- Không restart tất cả Jaeger Pods khi Prometheus query thất bại; restart không tạo lại metrics đã thiếu.
- Không thêm SpanMetrics Connector nếu deployment đang dùng direct Elasticsearch/OpenSearch SPM.
- Không chạy Spark/Flink job quét toàn bộ storage liên tục mà chưa sizing tài nguyên và cửa sổ dữ liệu.
- Không sửa span kind thành SERVER cho client spans để làm Monitor hiện đủ service.
- Không xóa retention hoặc tăng lookback vô hạn để cố tìm dependency data.
- Không phụ thuộc endpoint nội bộ của Jaeger UI làm API tích hợp lâu dài; dùng API được tài liệu hóa khi cần automation.

## Checklist xác nhận khôi phục

- [ ] Trace Search có trace gốc trong time window được chọn.
- [ ] Đã xác định rõ vấn đề nằm ở Monitor, System Architecture hay Deep Dependency Graph.
- [ ] Monitor menu hoặc Dependencies menu được bật trong UI config.
- [ ] Đã xác định đúng SPM architecture đang sử dụng.
- [ ] SpanMetrics Connector và metrics pipeline hoạt động nếu dùng PromQL backend.
- [ ] Prometheus scrape target UP và có `calls`/`duration` series.
- [ ] Jaeger Query đọc được metrics backend, không có lỗi auth/network kéo dài.
- [ ] Metric names, units, labels và normalization khớp với Query.
- [ ] Span kind, `service.name` và `status.code` đúng.
- [ ] Với distributed storage, dependency aggregation job đang chạy và có output mới.
- [ ] Time window, lookback, retention và aggregation schedule phù hợp.
- [ ] Trace context được truyền qua service và message boundaries.
- [ ] Sampling/filtering không loại mất phần lớn dữ liệu cần cho graph.
- [ ] Sau khôi phục, kiểm tra lại một service/operation/edge cụ thể bằng trace mẫu.

## Ghi nhớ

Monitor và Dependencies là hai luồng tổng hợp riêng. Monitor cần RED metrics và một metrics backend mà Jaeger Query có thể truy cập. Với PromQL-compatible backend, SpanMetrics Connector phải nối traces pipeline sang metrics pipeline, Prometheus scrape đúng exporter endpoint và Query trỏ đến Prometheus API. Với Elasticsearch/OpenSearch, Jaeger Query có thể tính metrics trực tiếp từ trace storage và không cần SpanMetrics Connector. Ngoài ra, `monitor.menuEnabled` chỉ bật menu, không tạo dữ liệu.

Đồ thị System Architecture với distributed storage cần dependency aggregation job như Spark job định kỳ hoặc Flink analytics đang experimental; in-memory có thể tính on-demand. Deep Dependency Graph trong Jaeger v2.23 được dựng từ trace search results hiện tại. Khi dữ liệu thiếu, xác minh trace gốc, span kind, service identity, propagation, sampling, time window, job schedule, storage permissions và UI config theo đúng luồng. Chỉ thay đổi thành phần đã có bằng chứng lỗi.

## Tài liệu tham khảo

- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): hai kiến trúc SPM, SpanMetrics Connector, metrics backend và troubleshooting Monitor.
- [Jaeger v2.23 – Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/): lý do Dependencies page trống với distributed storage và các job Spark/Flink.
- [Jaeger v2.23 – Features](https://www.jaegertracing.io/docs/2.23/features/): System Architecture và Deep Dependency Graph.
- [Jaeger v2.23 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/): `monitor.menuEnabled`, `dependencies.menuEnabled` và `dagMaxNumServices`.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): internal metrics, logs và telemetry của Jaeger.
- [OpenTelemetry Collector – SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector): cấu hình connector tạo metrics từ spans.
- [Prometheus – Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): truy vấn series và time range trong Prometheus.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): span kind, status, attributes và quan hệ trace context.
