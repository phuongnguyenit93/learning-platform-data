# Ánh xạ tên metric, đơn vị và thuộc tính tài nguyên thành nhãn

## 1. Vì sao ánh xạ OpenTelemetry sang Prometheus là một hợp đồng dữ liệu?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta sử dụng Prometheus để thu thập chuỗi thời gian, thiết kế labels, viết PromQL và recording/alerting rules, xây dashboard Grafana, kiểm soát cardinality và vận hành TSDB. Khi ứng dụng được instrument bằng **OpenTelemetry (OTel)**, một phép chuyển đổi diễn ra giữa **mô hình metrics của OTLP** và **mô hình metric name + labels của Prometheus**.

Ví dụ, một ứng dụng Checkout phát ra OTel Histogram:

```text
Metric name: http.server.request.duration
Metric unit: s
Metric type: Histogram
Resource:    service.name="checkout-api", service.namespace="shop",
             k8s.namespace.name="checkout", deployment.environment.name="prod"
Datapoint:   http.request.method="GET", http.response.status_code=200
```

Ở đường chuyển đổi có chuẩn hóa tên và hậu tố theo mặc định, nó có thể trở thành các classic histogram series trong Prometheus:

```promql
http_server_request_duration_seconds_bucket{job="shop/checkout-api",instance="...",http_request_method="GET",http_response_status_code="200",le="0.5"}
http_server_request_duration_seconds_sum{job="shop/checkout-api",instance="...",http_request_method="GET",http_response_status_code="200"}
http_server_request_duration_seconds_count{job="shop/checkout-api",instance="...",http_request_method="GET",http_response_status_code="200"}
```

Đây là **hình thức kết quả minh họa**, không bảo đảm mọi pipeline, phiên bản hoặc kiểu histogram đều sinh ra đúng ba series này. Nếu dùng native histogram, tên/sample structure khác; nếu chọn chiến lược UTF-8 không escape, metric/label names còn dấu chấm; Resource attributes có thể nằm trong `target_info` thay vì xuất hiện trên từng series.

Một sơ suất nhỏ khi ánh xạ có thể khiến:

- Dashboard dùng `http_server_request_duration_seconds_count` nhưng dữ liệu mới xuất tên `http.server.request.duration_seconds_count` → **query rỗng**.
- Unit được khai báo `ms` nhưng người xem tưởng giá trị là giây → **SLO latency sai 1.000 lần**.
- `service.name` nằm trong Resource nhưng dashboard lọc nhãn `service_name` chưa hề được promote → **mất phân tách dịch vụ**.
- Mọi Pod UID, request ID hoặc trace ID bị copy lên mỗi metric → **cardinality tăng mạnh**.
- Hai tên OTel khác nhau bị normalize thành cùng một tên Prometheus → **series collision** hoặc lỗi ingest.
- Hai resource khác nhau dùng chung `job/instance` → `target_info` join bị mơ hồ, metric provenance khó khôi phục.

**Tư duy quan trọng:** ánh xạ metric không đơn giản là đổi dấu chấm thành dấu gạch dưới. Đó là quyết định về **tên, đơn vị, kiểu đo, identity, nhãn truy vấn và chi phí vận hành** trên toàn pipeline.

### 1.1. Kết quả học tập

Sau bài thuộc chương **OpenTelemetry**, người học có thể:

1. Nhận diện riêng **Resource attributes, instrumentation scope, metric metadata và datapoint attributes** trong một payload OTLP.
2. Giải thích quy tắc dịch tên có/không escape UTF-8 và với/không hậu tố unit/type; dự đoán tên truy vấn có thể xuất hiện.
3. Diễn giải UCUM units, hậu tố `_seconds`, `_bytes`, `_ratio`, `_total` và histogram families; tránh nhầm đổi tên với đổi giá trị số.
4. Phân biệt metric datapoint attributes thành labels trực tiếp với Resource attributes mặc định thành `job/instance/target_info`.
5. Cấu hình **Prometheus native OTLP receiver** và **OTel Collector prometheus exporter** cho từng chính sách nhãn riêng.
6. Dùng `target_info`/PromQL join hoặc promote resource attributes có chọn lọc; giải thích tác động tới cardinality.
7. Xử lý nhãn Kubernetes/cloud, đồng nhất naming giữa các dịch vụ và tránh collisions/metadata churn.
8. Thiết kế kiểm thử nguồn → Collector/Prometheus → HTTP query API, biết phân biệt thiếu sample, thiếu label và đổi metric name.
9. Lập checklist migration, query/runbook và đánh giá tính đúng dữ liệu trước khi đổi production.

**Phạm vi:** ví dụ tên/nhãn ứng dụng, URL, cluster và các chỉ số đều mang tính học tập; không mặc định exporter/receiver bất kỳ đã được bật. Những option của OTel Collector và Prometheus có thể thay đổi theo phiên bản; dùng tài liệu chính thức và cấu hình thực đang chạy để kiểm chứng.

## 2. Mô hình OTLP: không phải mọi thuộc tính đều là metric label

OTLP Metrics được tổ chức phân cấp:

```mermaid
flowchart TD
    A["ResourceMetrics"] --> R["Resource attributes<br/>service.name, k8s.pod.name, cloud.region"]
    A --> B["ScopeMetrics"]
    B --> S["Instrumentation Scope<br/>name, version, schema URL"]
    B --> M["Metric<br/>name, unit, description, type"]
    M --> D["DataPoints"]
    D --> P["Datapoint attributes<br/>http.request.method, status_code"]
    D --> V["Value, timestamps,<br/>exemplars, buckets"]
```

### 2.1. Resource attributes mô tả thực thể được quan sát

Ví dụ:

```yaml
resource:
  attributes:
    service.name: checkout-api
    service.namespace: shop
    service.instance.id: checkout-7f8c-1
    service.version: 2.7.0
    deployment.environment.name: production
    k8s.cluster.name: test-east
    k8s.namespace.name: checkout
    k8s.pod.name: checkout-7f8c-abc12
    cloud.region: ap-southeast-1
```

Nội dung trên là **mô hình trình bày dễ đọc**, không phải cấu trúc JSON protobuf OTLP gốc. Resource attributes thuộc **ngữ cảnh của một producer**, có thể áp dụng cho nhiều metrics trong cùng ResourceMetrics; chúng **không phải labels của từng Datapoint** theo mô hình OTLP.

### 2.2. Datapoint attributes phân chia một metric thành series

Ví dụ các thuộc tính ở **mẫu đo HTTP request**:

```yaml
datapoint_attributes:
  http.request.method: GET
  http.response.status_code: 503
  url.scheme: https
```

Trong Prometheus, các thuộc tính này thường trở thành **series labels** khi exporter/receiver dịch sang Prometheus. Với underscore escaping:

```text
http.request.method        → http_request_method
http.response.status_code  → http_response_status_code
url.scheme                 → url_scheme
```

Không mặc định dùng `method` hoặc `code` như tên nhãn sau chuyển đổi: những tên này có thể xuất hiện trong instrumentation Prometheus truyền thống, nhưng **OTel semconv dùng key khác**. Dashboard/rules phải dựa trên tên thật ở TSDB.

### 2.3. Metric metadata và datapoint là hai lớp khác nhau

| Lớp OTLP | Ví dụ | Thường thành gì trong Prometheus? |
| --- | --- | --- |
| Metric name | `http.server.request.duration` | Tên metric sau translation |
| Metric unit | `s` | Unit metadata/suffix như `_seconds` theo strategy |
| Metric type | Histogram/Sum/Gauge | Family histogram/counter/gauge, hậu tố khi cần |
| Description | Độ trễ server HTTP | HELP metadata khi exporter hỗ trợ |
| Datapoint attributes | `http.request.method=GET` | Series labels như `http_request_method` |
| Resource attributes | `service.name=checkout-api` | `job/instance/target_info` và/hoặc labels được promote |
| Instrumentation scope | Library name/version | Scope metadata/labels theo exporter/option |
| Exemplars | Measurement liên kết trace | Exemplar data khi path hỗ trợ, **không tự thành labels trace_id** |

### 2.4. Ví dụ cùng Resource, nhiều datapoints

```text
Resource:
  service.name=checkout-api
  service.instance.id=checkout-7f8c-1

Metric:
  http.server.request.duration, unit=s, Histogram

Datapoints:
  {http.request.method=GET,  http.response.status_code=200}
  {http.request.method=POST, http.response.status_code=200}
  {http.request.method=POST, http.response.status_code=503}
```

Ba datapoints có **tổ hợp thuộc tính khác nhau** và khi được dịch có thể tạo nhiều series (với classic histogram còn nhiều bucket series trên mỗi tổ hợp). Resource attributes giống nhau không gộp ba datapoints làm một; chúng chỉ cung cấp ngữ cảnh chung.

### 2.5. Không biến mọi thông tin OTel thành Prometheus labels

OTel có thể đính kèm các giá trị rất động: Pod UID, container ID, URL thô, user identity, request ID hoặc trace/span linkage. Chép mọi thứ vào labels gây:

- Nhiều series mới khi từng giá trị thay đổi.
- Head memory/index/WAL và remote write tăng.
- Truy vấn `sum by(service)`/dashboard chậm hơn.
- Nguy cơ lộ định danh/các giá trị nhạy cảm.
- Join `target_info` khó ổn định khi resource metadata churn.

**Nguyên tắc:** chỉ chọn attributes có ý nghĩa **lọc, nhóm và xác định ownership**, và kiểm tra ngân sách cardinality của từng metric family.

## 3. Ba đường tích hợp OTel → Prometheus cần phân biệt

Một cùng dữ liệu OTLP có thể đi qua các con đường khác nhau với **cấu hình translation ở các điểm khác nhau**.

### 3.1. Đường A — OTel Collector xuất Prometheus exposition để scrape

```mermaid
flowchart LR
    APP["App SDK / OTLP"] --> COL["OpenTelemetry Collector<br/>receivers + processors"]
    COL --> EXP["prometheus exporter<br/>HTTP /metrics"]
    PROM["Prometheus scrape job"] -->|GET /metrics| EXP
    PROM --> TSDB["Local Prometheus TSDB<br/>PromQL / Grafana"]
```

Collector dùng `exporters.prometheus` (trong distro có component này) để **lắng nghe** tại một địa chỉ, công bố Prometheus exposition. Prometheus **kéo** dữ liệu qua scrape. Quy tắc tên và labels đến từ Collector exporter, Prometheus scrape target relabeling và protocol negotiation.

### 3.2. Đường B — Collector đẩy OTLP/HTTP vào Prometheus trực tiếp

```mermaid
flowchart LR
    APP["App SDK / OTLP"] --> COL["OpenTelemetry Collector"]
    COL -->|POST OTLP/HTTP Protobuf| RECEIVER["Prometheus OTLP receiver<br/>/api/v1/otlp/v1/metrics"]
    RECEIVER --> TSDB["Prometheus TSDB<br/>PromQL / Grafana"]
```

Prometheus hỗ trợ **native OTLP receiver** (bật `--web.enable-otlp-receiver`); OTLP/HTTP được gửi bằng POST tới đường `/api/v1/otlp/v1/metrics`. Đây **không phải** Remote Write endpoint và không phải Prometheus `/metrics` scrape endpoint.

Trong đường này, chính **Prometheus config `otlp:`** điều khiển `translation_strategy`, `promote_resource_attributes` và `keep_identifying_resource_attributes`.

### 3.3. Đường C — Collector dùng Prometheus Remote Write exporter

```text
App → OTLP → Collector
       → prometheusremotewrite exporter
       → Remote Write endpoint của backend
       → Query frontend / PromQL-compatible API
```

Remote Write gửi mẫu theo giao thức Prometheus Remote Write, khác với OTLP/HTTP. Một backend nhận Remote Write có thể cung cấp naming/label mapping và query API riêng. Không áp cấu hình `otlp.promote_resource_attributes` của Prometheus server cho Remote Write backend rồi nghĩ nó sẽ có tác dụng.

### 3.4. So sánh để tránh đặt nhầm option

| Câu hỏi | Collector `prometheus` exporter | Prometheus OTLP receiver | Collector remote write exporter |
| --- | --- | --- | --- |
| Ai khởi tạo kết nối dữ liệu cuối? | Prometheus **GET** exporter /metrics | Collector/SDK **POST** OTLP | Collector **POST** Remote Write |
| Hình thức wire | Prometheus/OpenMetrics exposition | OTLP/HTTP protobuf | Prometheus Remote Write |
| Nơi đặt translation strategy chính | `exporters.prometheus.translation_strategy` | `otlp.translation_strategy` của Prometheus | Theo exporter/backend/version |
| Resource → labels | `resource_constant_labels` hoặc mapping trong Collector | `otlp.promote_resource_attributes` | Theo exporter config/translator |
| `target_info` | Có thể xuất theo exporter | Có thể tạo khi ingest OTLP | Theo exporter/backend |
| Prometheus có cần scrape job? | **Có** | **Không** cho luồng OTLP | **Không** cho luồng Remote Write |
| Rủi ro điển hình | Nhiều Collector exporters cùng scrape/target label conflict | OTLP ingress không bảo vệ, resource identity và OOO | Queue/retries, backend labels và ingestion limits |

**Không chọn “bật cả ba đường cho chắc” nếu cùng một metric đi tới cùng TSDB**. Có thể tạo hai copies với labels khác nhau và làm `sum(rate(...))` đếm đôi; hoặc cùng label set/timestamp dẫn tới sample conflict.

## 4. Quy tắc đổi tên metric: dots, suffixes và UTF-8

OpenTelemetry semantic conventions thường dùng tên phân cấp bằng dấu chấm, ví dụ `http.server.request.duration` hoặc `system.filesystem.usage`. Prometheus truyền thống ưu tiên tên gồm chữ, số, dấu gạch dưới/colon. Phiên bản Prometheus 3.x đã hỗ trợ UTF-8 trong metric và label names, nhưng **dịch tên theo quy ước cũ vẫn là mặc định** trong nhiều đường OTLP.

### 4.1. Strategy mặc định: `UnderscoreEscapingWithSuffixes`

Theo tài liệu Prometheus OTLP receiver và Collector exporter:

- Những ký tự không tương thích với quy ước tên cổ điển (như `.`) được chuyển/escape thành `_`.
- Tên metric có thể nhận **unit suffix** có nghĩa theo UCUM.
- Sum đơn điệu/counter có thể nhận hậu tố `_total` theo quy tắc translator.
- Histogram classic exposition còn có các series hậu tố `_bucket`, `_sum`, `_count`.
- Attributes khi thành labels cũng được dịch tên, có các quy tắc riêng về ký tự đầu/underscores.

Ví dụ **theo strategy này**, không xem như tên cố định cho mọi pipeline:

| OTel metric name | Unit | Kiểu giả định | Prometheus name/family thường gặp |
| --- | --- | --- | --- |
| `http.server.request.duration` | `s` | Explicit Histogram | `http_server_request_duration_seconds_bucket/_sum/_count` |
| `http.server.request.count` | `{request}` | Monotonic Sum | `http_server_request_count_total` |
| `system.filesystem.usage` | `By` | Gauge | `system_filesystem_usage_bytes` |
| `system.memory.utilization` | `1` | Gauge | `system_memory_utilization_ratio` (theo quy tắc translator hiện hành) |
| `system.network.dropped` | `{packet}` | Monotonic Sum | `system_network_dropped_total` |
| `app.queue.depth` | `{item}` | Gauge | `app_queue_depth` |
| `checkout.payment.latency` | `ms` | Histogram | `checkout_payment_latency_milliseconds_bucket/_sum/_count` |

**Lưu ý:** một số cách đặt tên lịch sử/SDK và conversion modules khác nhau theo phiên bản. Không dự đoán metric name chỉ bằng thay dấu chấm; phải xem **type, unit, translation strategy, name collision handling và output thực tế**.

### 4.2. Không thêm hậu tố hai lần

Một OTel metric đã mang hậu tố biểu thị unit/type trong tên có thể đi qua translator vốn cũng muốn thêm suffix. Translator có các quy tắc tránh một số hậu tố trùng, nhưng **không có nghĩa mọi tên tự đặt đều được sửa thông minh**.

Khuyến nghị từ OTel semantic conventions: **đặt tên metric mô tả đại lượng, khai báo unit trong metadata**, không tự nhúng unit suffix nếu đang theo chuẩn OTel. Ví dụ ưu tiên `checkout.payment.latency`, unit `s` thay vì tên `checkout_payment_latency_seconds` cộng unit `ms` mâu thuẫn.

### 4.3. Bốn chiến lược translation

| Chiến lược | Tên chứa dấu chấm | Unit/type suffix | Khi nào cân nhắc |
| --- | --- | --- | --- |
| `UnderscoreEscapingWithSuffixes` | Đổi sang `_` | Có | Mặc định, dễ tích hợp dashboards Prometheus cổ điển |
| `UnderscoreEscapingWithoutSuffixes` | Đổi sang `_` | Không | Khi muốn không thêm suffix nhưng chấp nhận rủi ro collision |
| `NoUTF8EscapingWithSuffixes` | Giữ ký tự như `.` | Có | Prometheus 3.x và đường đọc hiểu UTF-8 |
| `NoTranslation` | Giữ nguyên tên | Không | Chỉ với kiểm thử chặt vì collision/PromQL UX; trạng thái có thể experimental tùy component |

Với một **counter** có tên `checkout.requests` và unit `{request}`, kết quả thường là:

```text
UnderscoreEscapingWithSuffixes     → checkout_requests_total
UnderscoreEscapingWithoutSuffixes  → checkout_requests
NoUTF8EscapingWithSuffixes         → checkout.requests_total
NoTranslation                      → checkout.requests
```

### 4.4. UTF-8 support khác name translation

Prometheus có thể **chấp nhận** tên có dấu chấm/UTF-8, nhưng nếu OTLP receiver vẫn đặt `translation_strategy: UnderscoreEscapingWithSuffixes`, nó vẫn lưu tên dạng gạch dưới. Muốn giữ các tên OTel khi Prometheus hỗ trợ cần **chọn strategy có chủ đích** và kiểm tra:

- PromQL syntax, dashboards và alert/recording rules.
- Exporter content negotiation và `Accept` header/escaping scheme khi đi qua scrape.
- Prometheus UI, Grafana và các công cụ downstream có hỗ trợ tên mới không.
- Không phát sinh name collisions khi loại bỏ suffixes.

Để query tên có dấu chấm trên Prometheus hỗ trợ extended name syntax, một cách rõ ràng là:

```promql
{__name__="checkout.requests_total",job="shop/checkout-api"}
```

Trong khi với tên đã normalize:

```promql
checkout_requests_total{job="shop/checkout-api"}
```

**Không thay tất cả dashboards sang cách viết mới chỉ vì server đã là Prometheus 3.x**; phải kiểm chứng tên mẫu đã ingest và khả năng tương thích toàn chuỗi.

## 5. Đơn vị đo: suffix không đồng nghĩa chuyển đổi giá trị số

OpenTelemetry khuyến nghị unit theo **UCUM (Unified Code for Units of Measure)**. Metric unit thường là metadata của instrument/metric; Prometheus convention lại hay thể hiện unit trong **tên metric**.

### 5.1. Bảng quy chiếu UCUM hay gặp

| OTel unit | Đại lượng | Tên hậu tố Prometheus thường dùng | Ghi chú |
| --- | --- | --- | --- |
| `s` | Thời gian | `_seconds` | Đơn vị chuẩn Prometheus cho duration |
| `ms` | Mili giây | `_milliseconds` | **Không tự khẳng định giá trị đổi thành giây** |
| `us` | Micro giây | `_microseconds` | Cần kiểm tra decimal scaling nếu tổ chức chuẩn hóa |
| `ns` | Nano giây | `_nanoseconds` | Vẫn là nanoseconds trừ khi conversion thật |
| `By` | Bytes | `_bytes` | OTel phân biệt `By` và `B`/ký hiệu khác |
| `KiBy` | KiB | `_kibibytes` | Cơ số 1024 |
| `MiBy` | MiB | `_mebibytes` | Không đồng nhất với `_bytes` |
| `1` | Không thứ nguyên | Có thể `_ratio` cho một số Gauge translator | Thường dùng 0–1 cho utilization, tùy semconv |
| `%` | Phần trăm | `_percent` | 75 thường là 75%, khác 0,75 ratio |
| `{request}` | Đếm sự kiện request | Không thêm đơn vị từ dấu ngoặc nhọn | Kiểu counter có thể thêm `_total` |
| `{packet}` | Đếm packet | Không thêm hậu tố unit | Không nhất thiết tên đã có `packets` |
| `By/s` | Tốc độ truyền byte | `_bytes_per_second` | Chỉ là tên nếu conversion không đổi giá trị |

Những hậu tố phản ánh **quy tắc translator** đang dùng. Cần xem metadata trên OTel source và kết quả thực trong Prometheus để tránh suy từ quy ước một cách tuyệt đối.

### 5.2. Ví dụ quan trọng: mili giây không phải giây

Giả sử OTel Histogram:

```text
name: checkout.payment.latency
unit: ms
sum of observed durations: 1500
count: 3
```

Với translator thường dùng, family có thể là:

```text
checkout_payment_latency_milliseconds_sum   1500
checkout_payment_latency_milliseconds_count 3
```

Trung bình = `1500/3=500 milliseconds`, tương đương **0,5 giây**. Nếu một nhóm chỉ đổi tên thành `checkout_payment_latency_seconds` nhưng **không chia mẫu durations/bucket boundaries cho 1000**, dashboard có thể hiểu thành **500 giây**.

**Không dùng phép đổi tên label/metric như thay thế phép chuyển đơn vị dữ liệu.** Các translator có thể làm unit suffix nhưng không tự scale mọi giá trị sang base unit; README của translator OpenTelemetry ghi rõ nó không cố chuyển các đơn vị không phải base về base units.

### 5.3. Histogram đổi unit phức tạp hơn một gauge

Muốn chuyển histogram `ms → s` một cách đúng nghĩa cần xét:

- **Sum** đo durations phải chia 1000.
- **Explicit bucket boundaries** từ 50, 100, 500 milliseconds phải trở thành 0,05; 0,1; 0,5 seconds.
- **Bucket counts** và total count không bị nhân/chia 1000.
- **Exemplars**/sample values nếu thể hiện cùng đơn vị cũng phải được diễn giải đúng.
- **Native histogram** có cơ chế bucket schema riêng; không thể thao tác trực tiếp `le` theo một quy tắc classic histogram nếu mẫu là native.

Đổi `_milliseconds` thành `_seconds` trong metric name mà không đổi boundaries/sum sẽ tạo **p95 sai có hệ thống**. Chuyển ở instrumentation/processor có kiểm thử, rồi cập nhật dashboard/rules.

### 5.4. Unit `1` và `%` không thay thế nhau

```text
CPU utilization 0.82 with unit "1" → 82% khi hiển thị percent (0–1)
CPU utilization 82   with unit "%" → 82% khi hiển thị percent (0–100)
```

Nếu data 0.82 đã ở ratio scale mà Grafana panel được đặt percent (0–100), người xem có thể thấy **0,82% thay vì 82%**. Ngược lại, nhân 100 trên metric vốn là percent sẽ tạo 8.200%.

Khi có `system_memory_utilization_ratio`, đừng đoán việc unit và ratio suffix khiến dữ liệu được nhân 100. Hãy so **sample value, OTel instrument unit và panel unit**.

### 5.5. Naming conventions không thay thế metric semantics

Một metric tên `checkout_payment_errors_total` không chứng minh dữ liệu đang là counter monotonic cumulative nếu upstream instrument lại ghi giá trị reset/interval. Một metric `*_bytes` không chắc là RSS hay working set. **Tên là lời hứa contract**, cần kiểm tra OTel instrument type, temporality, description và cách thu thập.

## 6. Kiểu metric ảnh hưởng tới Prometheus family và phép truy vấn

Trong OTLP, kiểu đo gồm **Gauge, Sum, Histogram, ExponentialHistogram, Summary** theo data model/producer hỗ trợ. Trong Prometheus, float/counter, classic/native histograms và metadata có các cách truy vấn khác nhau.

### 6.1. Monotonic Sum → Counter (nếu temporality phù hợp)

Một OTel Sum **monotonic và cumulative** mô tả đại lượng không giảm giữa các lần reset, phù hợp với Prometheus Counter.

```text
OTel:
  name = checkout.payment.attempts
  unit = {attempt}
  type = Sum
  is_monotonic = true
  aggregation_temporality = CUMULATIVE

Prometheus under WithSuffixes:
  checkout_payment_attempts_total
```

Query:

```promql
sum by (job, result) (
  rate(checkout_payment_attempts_total[5m])
)
```

Ở đây `result` phải là một datapoint attribute thực có; không mặc định mọi instrument đã phát nó. `rate()` phù hợp với **cumulative counter**, không phải raw Delta sums được gửi mà không chuyển đổi.

### 6.2. Delta temporality: không được coi mọi Sum là counter cumulative

OTel hỗ trợ **Delta** và **Cumulative** temporality. Với Delta, mỗi datapoint có thể mô tả phần tăng trong một khoảng thời gian, không phải counter từ khi process bắt đầu.

Ví dụ:

```text
Interval 1: 10 requests
Interval 2: 15 requests
Interval 3: 8 requests
```

Nếu lưu lần lượt `10, 15, 8` như một counter cumulative và tính `rate()`, dữ liệu có thể bị hiểu sai ở bước 15 → 8 như một **counter reset**, trong khi 8 chỉ là số lần phát sinh ở interval thứ ba.

Để dùng Prometheus Counter semantics đúng, cần **conversion Delta → Cumulative** theo pipeline/backend được hỗ trợ. Prometheus OTLP receiver có tính năng chuyển delta-cumulative được tài liệu giới thiệu với feature flag **experimental**; không coi nó tự bật ở mọi phiên bản. Chọn temporality ở SDK/Collector và test reset/restart trước khi nghiệm thu.

### 6.3. Non-monotonic Sum và Gauge

Một OTel Sum không monotonic hoặc một Gauge thể hiện giá trị có thể tăng/giảm, ví dụ queue depth/current connections. Không tự thêm `_total` và dùng `rate()` theo giả định kiểu counter:

```promql
app_queue_depth{job="shop/checkout-api"}
```

hoặc:

```promql
max_over_time(app_queue_depth{job="shop/checkout-api"}[10m])
```

Việc OTel Sum non-monotonic nên thành metric type nào phụ thuộc translator/spec; xác minh `TYPE`/OTLP source thay vì chỉ nhìn suffix.

### 6.4. Explicit Histogram → classic histogram (khi path chọn dạng này)

OTel Histogram có bucket counts, boundaries, sum/count. Khi được xuất thành classic histogram, Prometheus thường có:

```promql
http_server_request_duration_seconds_bucket{le="0.5",job="shop/checkout-api"}
http_server_request_duration_seconds_sum{job="shop/checkout-api"}
http_server_request_duration_seconds_count{job="shop/checkout-api"}
```

Nếu bucket boundaries là seconds, `le="0.5"` nghĩa là **≤0,5 giây**. p95:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Chỉ dùng biểu thức này khi các buckets là classic float counter series và `job` là dimension bạn muốn nhóm. Nếu cần phân tách service namespace/Kubernetes namespace mà nhãn chưa có, phải xử lý Resource attributes trước.

### 6.5. ExponentialHistogram → native histogram khi hỗ trợ

Trong OTel Collector Prometheus exporter hiện hành, **ExponentialHistogram** có thể được đưa ra dưới dạng **Prometheus native histogram**, nếu Prometheus scraper/protocol nhận được native samples. Đây không đồng nghĩa mọi Prometheus version/endpoint đã bật hỗ trợ hoặc backend sẽ lưu native không mất thông tin.

Với native histogram, PromQL thường truy vấn **metric không có hậu tố `_bucket`**:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_server_request_duration_seconds[5m])
  )
)
```

Đừng truy vấn classic `_bucket` nếu pipeline chỉ lưu native histogram. Kiểm tra **sample type và data path thực tế**. Khi classic và native coexist, query may include mixed types with warnings/dropped series tùy operator và version.

### 6.6. Exemplars không được chuyển thành labels cho mọi sample

Exemplar có thể mang trace/span correlation, ví dụ một measurement latency gắn trace ID. **Không biến `trace_id`/`span_id` thành labels của mọi histogram bucket hoặc HTTP request**: cardinality cực lớn và vi phạm nguyên tắc bảo mật.

Nếu endpoint/backend hỗ trợ exemplar storage/query, giữ correlation ở **exemplar layer**. Không suy rằng OTel hỗ trợ exemplars nghĩa là Prometheus exporter/backend truyền end-to-end đầy đủ; từng đường và version có hạn chế riêng.

### 6.7. Kiểm tra TYPE/UNIT metadata sau chuyển đổi

Qua Prometheus exposition của Collector:

```text
# HELP checkout_payment_attempts_total Number of payment attempts
# TYPE checkout_payment_attempts_total counter
checkout_payment_attempts_total{job="shop/checkout-api",result="ok"} 150
```

Một endpoint native OTLP không tự trả Prometheus exposition bằng GET; muốn xác minh sau OTLP ingest dùng **Prometheus query API và metadata API** của phiên bản/backend. Không nhầm đường POST ingest với đường scrape GET.

## 7. Datapoint attributes: biến thành nhãn nhưng phải giữ đúng ngữ nghĩa

Các attributes thuộc **một datapoint** thường xác định các time series khác nhau sau translation. Với mặc định underscore escaping:

| OTel datapoint attribute key | Prometheus label name thường gặp | Giá trị ví dụ |
| --- | --- | --- |
| `http.request.method` | `http_request_method` | `GET` |
| `http.response.status_code` | `http_response_status_code` | `503` |
| `server.address` | `server_address` | `api.internal.example.org` |
| `network.protocol.name` | `network_protocol_name` | `http` |
| `url.scheme` | `url_scheme` | `https` |
| `db.system.name` | `db_system_name` | `postgresql` |
| `messaging.operation.type` | `messaging_operation_type` | `process` |
| `error.type` | `error_type` | `TimeoutError` |

Không mặc định mọi attribute ở bảng đều được instrument vào **mọi metric**; semconv, SDK và instrumentation library có thể khác, đồng thời stability của một số convention đang thay đổi.

### 7.1. Value types: string, bool, int và non-string

Prometheus label values là **chuỗi**. Nếu OTel attribute là integer HTTP status `503`, Prometheus label value thường hiển thị `"503"`. Với boolean `true`, kết quả có thể là string `"true"` nếu exporter chọn giữ nó. Các kiểu phức tạp như arrays/bytes cần mapping/serialization theo translator, không tự giả định mọi value type chuyển losslessly thành label.

Do đó:

```promql
http_server_request_duration_seconds_count{http_response_status_code="503"}
```

là selector nhãn dạng chuỗi; không viết `http_response_status_code=503` như toán tử số trong label matcher.

### 7.2. Tên nhãn có thể đụng nhau sau normalize

Hai attributes:

```text
host.name = "node-a"
host_name = "node-b"
```

có thể cùng được dịch thành **`host_name`** theo underscore escaping. Một Prometheus series không thể có hai labels cùng tên với hai giá trị độc lập. Tùy converter, dữ liệu có thể bị drop/reject, ghi đè, thiếu label hoặc bị gộp sai.

**Giải pháp:** chuẩn hóa semantic convention tại nguồn; chọn một canonical attribute key và loại/migrate key còn lại ở pipeline trước translator. Không “sửa” bằng cách đổi tên sau khi Prometheus đã nhận nếu series identity đã bị hỏng.

### 7.3. Reserved labels và labels do histogram sinh ra

Prometheus sử dụng các nhãn có ý nghĩa riêng:

- `__name__` định danh tên metric trong selector nội bộ.
- Các nhãn bắt đầu bằng `__` thường dành cho cơ chế internal/special.
- `le` đại diện bucket boundary trong classic histogram.
- `quantile` thường dùng trong summary exposition.
- `job/instance` trong OTLP mapping có ý nghĩa resource identity/target.

Nếu OTel datapoint đã có attribute mang một trong những key này, cần kiểm thử conflict resolution. Không được đưa payload do người dùng điều khiển thành `__name__` hoặc `le` một cách vô kiểm soát.

### 7.4. Mỗi tổ hợp label values có thể là một series khác

Giả sử:

```text
5 HTTP methods × 6 status codes × 12 routes × 40 Pods
= 14.400 tổ hợp nhãn
```

Đó là tối đa **14.400 label combinations cho một metric** nếu mọi tổ hợp đều xuất hiện. Với classic histogram 12 bucket boundaries, mỗi combination có thể tạo 12 `_bucket` series + `_sum` + `_count`:

```text
14.400 × (12 + 2) = 201.600 series
```

Đây là **kịch bản ước lượng**, không số đo thực. Nếu thêm `customer_id` 10.000 giá trị, con số có thể tăng khổng lồ. Nhãn `http.route` là **route template** như `/orders/{orderId}`, không phải raw URL path chứa ID.

### 7.5. Không copy trace context vào labels

OTel tracing và metrics có mục tiêu khác nhau. Nhu cầu truy từ spike latency sang một request cụ thể nên dùng **exemplars/traces**, không tạo `trace_id`/`span_id` thành labels với hàng triệu giá trị.

### 7.6. Vì sao `sum by(job)` có thể mất ngữ cảnh HTTP?

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Query đã bỏ `http_request_method` và `http_response_status_code` có chủ đích. Nếu dashboard muốn tỷ lệ 5xx, phải giữ/chọn trạng thái trước khi aggregate, không kỳ vọng label bị bỏ sẽ xuất hiện lại:

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count{
    http_response_status_code=~"5.."
  }[5m])
)
```

Query này tính request rate 5xx từ histogram `_count` khi có metrics đó, không tự biến thành **tỷ lệ phần trăm** cho tới khi chia cho tổng request rate.

## 8. Resource attributes: `job`, `instance` và `target_info`

Resource attributes mang ngữ cảnh về thực thể phát metrics (dịch vụ, instance, Pod, region...). Trong Prometheus OTLP receiver, **không phải tất cả Resource attributes mặc định được copy lên từng series**.

### 8.1. Hai thuộc tính đặc biệt của service identity

Theo hướng dẫn Prometheus OTLP:

```text
service.name          → job
service.namespace     → prefix của job, nếu có
service.instance.id   → instance
```

Ví dụ:

```text
service.name        = checkout-api
service.namespace   = shop
service.instance.id = checkout-7f8c-1

Prometheus:
  job      = "shop/checkout-api"
  instance = "checkout-7f8c-1"
```

Nếu không có `service.namespace`, `job` thường chỉ là `service.name`. Một process restart phải có chiến lược sinh **instance ID độc nhất và ổn định trong vòng đời instance**, nếu muốn tránh nhiều tài nguyên khác nhau bị xem là cùng identity. OTel resource thiếu nhận dạng có thể dẫn tới dữ liệu khó query/khó join.

### 8.2. `target_info` chứa ngữ cảnh Resource chưa promote

Một resource:

```yaml
service.name: checkout-api
service.namespace: shop
service.instance.id: checkout-7f8c-1
k8s.cluster.name: test-east
k8s.namespace.name: checkout
k8s.pod.name: checkout-7f8c-abc12
cloud.region: ap-southeast-1
```

có thể sinh một info series minh họa:

```promql
target_info{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  k8s_cluster_name="test-east",
  k8s_namespace_name="checkout",
  k8s_pod_name="checkout-7f8c-abc12",
  cloud_region="ap-southeast-1"
} 1
```

Giá trị `1` của info metric **không phải CPU, QPS hay số Pod**; nó dùng để mang Resource metadata và làm cơ sở join với metrics có cùng identity.

### 8.3. Ba identifying attributes có thể không xuất hiện nguyên tên

Mặc định ở Prometheus OTLP receiver, `service.name`, `service.namespace` và `service.instance.id` **được chuyển thành `job/instance`**, nên không nhất thiết xuất hiện ở `target_info` dưới dạng `service_name/service_namespace/service_instance_id`.

Muốn **giữ thêm** ba thuộc tính nhận dạng này trên `target_info`:

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

Đây là **lựa chọn cho Prometheus OTLP receiver**, không phải mặc định của mọi Collector exporter/backend. Nó không tự copy **mọi** Resource attributes lên **mọi** metric series. Đừng nhầm giữ trên `target_info` với promote lên data series.

### 8.4. Điều kiện để sinh `target_info`

Theo hướng dẫn Prometheus OTLP, info metric thường được tạo khi Resource có `service.name` và/hoặc `service.instance.id` làm identity. Nếu thiếu cả hai, không bảo đảm `target_info` được sinh; bên cạnh đó SDK có thể tự tạo `service.name` dạng `unknown_service...`.

Nếu query join không có `target_info`, cần kiểm tra **resource metadata từ nguồn và chính đường receiver**, không tự giả định Collector đã đánh rơi nhãn.

### 8.5. Data point attribute khác Resource attribute cùng tên

Ví dụ `k8s.namespace.name` nằm trong Resource và `namespace` nằm trong datapoint. Khi translation, hai labels có thể lần lượt thành:

```text
k8s_namespace_name  (nếu được promote/join từ Resource)
namespace           (nếu thuộc Datapoint)
```

Không đồng nhất hoặc ép đổi tên một cách mù quáng. `namespace` có thể ám chỉ **Kubernetes namespace**, **service namespace** hoặc một khái niệm nghiệp vụ khác tùy instrumentation. Thiết kế label contract phải khai báo nguồn và ý nghĩa rõ ràng.

## 9. Prometheus OTLP receiver: chọn Resource attributes nào trở thành labels?

Trên đường **OTLP/HTTP → Prometheus server**, cấu hình `otlp:` của Prometheus quyết định cách xử lý Resource attributes và metric names. Đừng đặt các tùy chọn dưới `scrape_configs` rồi kỳ vọng chúng áp dụng cho OTLP receiver.

### 9.1. Bật OTLP ingestion theo cách được bảo vệ

Prometheus server hỗ trợ endpoint:

```http
POST /api/v1/otlp/v1/metrics
Content-Type: application/x-protobuf
```

Kích hoạt bằng CLI flag:

```bash
prometheus --web.enable-otlp-receiver --config.file=prometheus.yml
```

Lệnh chỉ minh họa **flag**, không phải cấu hình triển khai production đầy đủ (cần storage path, listen address, flags thực tế). **OTLP receiver mặc định tắt** vì Prometheus có thể được dùng không có authentication; bật một endpoint ghi mà không giới hạn network/auth có thể gây ingest abuse và lộ telemetry.

Trong lab, chỉ expose receiver trên loopback/private network; production cần proxy/gateway, TLS, authentication, quotas và network policies phù hợp.

### 9.2. Cấu hình promote chọn lọc

Một `prometheus.yml` minh họa:

```yaml
global:
  scrape_interval: 30s

otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  keep_identifying_resource_attributes: true
  promote_resource_attributes:
    - service.name
    - service.namespace
    - deployment.environment.name
    - k8s.cluster.name
    - k8s.namespace.name

storage:
  tsdb:
    out_of_order_time_window: 30m
```

**Chú ý:** `out_of_order_time_window` là một lựa chọn có điều kiện để Prometheus cho phép ingest OTLP samples tới không theo thứ tự trong khoảng đặt trước. Nó **không bắt buộc cho ánh xạ labels**, có tác động tới memory/TSDB semantics; chỉ dùng khi pipeline batch/replicas thật sự cần và đã benchmark. Các giá trị trong cấu hình là **ví dụ lab** và phải đối chiếu phiên bản Prometheus.

Với Resource:

```text
service.name = checkout-api
service.namespace = shop
deployment.environment.name = production
k8s.cluster.name = test-east
k8s.namespace.name = checkout
```

các series có thể có:

```promql
http_server_request_duration_seconds_count{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  service_name="checkout-api",
  service_namespace="shop",
  deployment_environment_name="production",
  k8s_cluster_name="test-east",
  k8s_namespace_name="checkout"
}
```

Nếu không promote, **những resource labels đó không tự xuất hiện trên mọi metric series**, dù `target_info` có thể mang chúng. `service_name` và `service_namespace` ở đây được **promote chủ động**, nên chúng có thể trùng thông tin đã có trong `job`.

### 9.3. Không nhất thiết nên promote tất cả

Tài liệu Prometheus còn có:

```yaml
otlp:
  promote_all_resource_attributes: true
  ignore_resource_attributes:
    - k8s.pod.uid
    - container.id
```

Theo cấu hình Prometheus hiện hành, `promote_all_resource_attributes` không dùng đồng thời với một list `promote_resource_attributes`. Tùy chọn promote-all có thể tạo **churn/cardinality rất lớn**, nhất là khi resource metadata thay đổi qua deploy/restart; nếu dùng ignore-list thì phải kiểm tra đầy đủ tất cả attribute keys mới phát sinh.

**Khuyến nghị mặc định của bài:** chọn **allowlist rõ ràng** những attributes cần query/aggregate. Chỉ dùng promote-all khi có lý do và cơ chế bảo vệ/cảnh báo trên series cardinality.

### 9.4. `keep_identifying_resource_attributes` không phải promote-all

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

giữ thêm các trường nhận dạng `service.name`, `service.namespace`, `service.instance.id` trên **`target_info`**, ngoài `job/instance`; nó **không bật tự động `service_name` trên tất cả business metrics**.

Ngược lại:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
```

đưa `service_name` (với underscore escaping) lên mỗi series phù hợp. Hai tính năng có thể dùng cùng lúc nhưng tạo **nhiều bản thể hiện cùng thông tin**; cần biết tại sao dashboard cần mỗi label.

### 9.5. Tham số `translation_strategy` cần nhất quán

```yaml
otlp:
  translation_strategy: NoUTF8EscapingWithSuffixes
```

giữ dấu chấm trong metric/label names nếu server/PromQL clients hỗ trợ tên UTF-8, nhưng vẫn thêm hậu tố unit/type. Khi đổi từ mặc định sang strategy mới, metric name/label keys **thay đổi**, TSDB có thể lưu **series mới**. Historical dashboards, recording rules và alerts phải được migration, không nên đổi trong một lần rollout không chuẩn bị.

### 9.6. OTLP endpoint khác remote write endpoint

| Tiêu chí | OTLP receiver | Remote Write receiver |
| --- | --- | --- |
| Enable flag | `--web.enable-otlp-receiver` | `--web.enable-remote-write-receiver` |
| URL mặc định theo Prometheus | `/api/v1/otlp/v1/metrics` | `/api/v1/write` |
| Protocol | OTLP/HTTP protobuf | Prometheus Remote Write |
| `otlp.promote_resource_attributes` | **Áp dụng** | Không áp dụng như một bộ chuyển đổi OTLP |
| Input labels | Resource + datapoint attributes | Prometheus series labels đã được sender/exporter xác định |

Một sender HTTP 200 khi POST vào Remote Write endpoint **không chứng minh** Prometheus đã xử lý Resource attributes kiểu OTLP; chúng đã được dịch trước ở exporter, nếu có.

### 9.7. Đặt đúng endpoint trong Collector

Nếu dùng OTel Collector exporter `otlphttp` với đường URL chính xác:

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: http://127.0.0.1:9090/api/v1/otlp/v1/metrics
```

Các trường `endpoint` (base URL) và `metrics_endpoint` (full signal URL) trong exporter có **semantics khác nhau**. Với base endpoint, exporter thường append `/v1/metrics`; với full metrics endpoint thì không thêm signal path. Nếu cấu hình sai, có thể vô tình POST tới `.../v1/metrics/v1/metrics` và nhận 404.

**Lưu ý:** ví dụ dùng `127.0.0.1` chỉ khi Collector và Prometheus server chia sẻ một network namespace hoặc cùng host. Trong hai Kubernetes Pods khác nhau, loopback là **Pod riêng**; phải dùng Service DNS/TLS theo topology thực tế.

## 10. OTel Collector `prometheus` exporter: mapping ngay ở Collector

Khi ứng dụng gửi OTLP tới Collector và **Prometheus scrape `/metrics` từ Collector**, các trường cho Resource labels nằm ở **exporter của Collector**, không phải `otlp:` trong Prometheus.

### 10.1. Pipeline lab tối giản

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: 127.0.0.1:8889
    translation_strategy: UnderscoreEscapingWithSuffixes
    resource_constant_labels:
      included:
        - service.name
        - service.namespace
        - deployment.environment.name
        - k8s.cluster.name
        - k8s.namespace.name

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Điều kiện: bản Collector **được đóng gói có `prometheus` exporter**, processes chạy trong lab mà `127.0.0.1:4317/4318/8889` dùng được. Đây là **cấu hình minh họa**, không phải manifest Kubernetes an toàn đầy đủ; cần auth/TLS và đúng network exposure khi triển khai.

Prometheus scrape Collector exporter trên **cùng host**:

```yaml
scrape_configs:
  - job_name: otel-collector-checkout
    scrape_interval: 30s
    static_configs:
      - targets:
          - 127.0.0.1:8889
```

Trong môi trường Kubernetes, dùng private Collector Service DNS/name/port và RBAC/NetworkPolicy thích hợp, **không** trỏ tới loopback của Prometheus Pod nếu Collector nằm Pod khác.

### 10.2. `resource_constant_labels` là allowlist, không phải toàn bộ Resource

Tài liệu `prometheusexporter` hiện hành hỗ trợ:

```yaml
resource_constant_labels:
  included:
    - service.name
    - k8s.namespace.name
  excluded:
    - k8s.pod.uid
```

- `included` chọn keys/patterns được copy lên từng metric.
- `excluded` loại các keys cần tránh theo policy, ưu tiên hơn include.
- Nếu `included` để rỗng mà `excluded` có giá trị, cấu hình có thể diễn giải như **include mọi attribute trừ excluded** theo tài liệu exporter — không phải “không promote gì”.
- Output labels vẫn đi qua `translation_strategy`.
- Các Resource attributes được chọn có thể vẫn xuất trên `target_info` theo hợp đồng exporter/spec.

**Không cấu hình `included: ["*"]` một cách vô thức**, vì có thể mở rộng thành Pod UID, container ID, deployment hashes và thông tin nhạy cảm.

### 10.3. Tránh dựa vào cấu hình đã deprecated

Một số bài viết cũ hướng dẫn:

```yaml
resource_to_telemetry_conversion:
  enabled: true
```

Tài liệu Collector contrib hiện hành đã đánh dấu **deprecated**, thay bằng `resource_constant_labels`; feature gates/defaults có thể thay đổi theo release. Nếu đang vận hành Collector version cũ, phải kiểm tra schema/feature gates thực tế, nhưng với tài liệu mới nên ưu tiên allowlist resource labels có kiểm soát.

### 10.4. Collector exporter vẫn có `target_info`

Ở exporter `prometheus`, Resource metadata mặc định được biểu diễn trên một metric như `target_info` (theo đường exporter và điều kiện dữ liệu). Nếu resource attrs không được copy thành metric labels, chúng vẫn có thể truy vấn qua info metric/join theo identity.

Một số bản exporter có feature gate để giữ thêm ba identifying resource attributes trên `target_info`; **không suy rằng `keep_identifying_resource_attributes` của Prometheus OTLP receiver là một option hợp lệ đặt thẳng dưới `exporters.prometheus`**. Tên config/feature gates thuộc từng component, cần đối chiếu README và version.

### 10.5. Target labels do Prometheus scrape có thể xung đột

Collector exporter có thể phát:

```text
checkout_requests_total{job="shop/checkout-api",instance="checkout-7f8c-1"} 150
```

Trong khi Prometheus scrape job mặc định cũng gắn `job="otel-collector-checkout"` và `instance="collector:8889"`. Với các tình huống nhãn trùng, `honor_labels` trong scrape config quyết định ưu tiên và có thể tạo `exported_job/exported_instance`.

**Khác biệt quan trọng:** trên đường **native OTLP receiver**, không có bước Prometheus scrape nhãn Collector target tương ứng; trên đường **Collector exporter /metrics**, có một bước scrape và target labels bổ sung. Cùng dữ liệu OTLP có thể cho output labels khác nếu không thiết kế rõ.

### 10.6. Scope metadata và exporter namespacing

Instrumentation scope có thể được biểu diễn bằng `otel_scope_info` hoặc các nhãn như `otel_scope_name`, `otel_scope_version` tùy exporter/receiver và version. Collector exporter cũng hỗ trợ `namespace` prefix, chẳng hạn:

```yaml
exporters:
  prometheus:
    endpoint: 127.0.0.1:8889
    namespace: platform
```

có thể làm metric name mang thêm prefix `platform_...`. Đây là **namespace prefix của metric name**, không phải Kubernetes namespace/resource attribute. Một khi dashboard dùng tên mới, việc gỡ prefix lại là một migration.

## 11. Enrichment resource attributes trong Kubernetes và cloud

SDK không phải lúc nào cũng biết Kubernetes cluster/namespace/pod/deployment, nhất là khi chạy ở container, qua gateway Collector hoặc library chưa gắn đầy đủ Resource detectors.

### 11.1. Nguồn Resource attributes

| Nguồn | Attributes điển hình | Rủi ro |
| --- | --- | --- |
| SDK resource configuration | `service.name`, `service.version`, `service.instance.id` | Chưa đặt tên/instance ID, dùng giá trị chung cho mọi process |
| Environment variables | `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES` | Hard-code sai trong deployment template |
| Kubernetes attributes processor | `k8s.namespace.name`, `k8s.pod.name`, `k8s.node.name` | Không match Pod hoặc thiếu RBAC |
| Cloud resource detectors | `cloud.provider`, `cloud.region`, `cloud.availability_zone` | Metadata không sẵn sàng/không đồng nhất zones |
| Custom processors | `deployment.environment.name`, workload labels | Lấy dữ liệu user-controlled, chèn thông tin nhạy cảm |

### 11.2. Thiết lập service identity ở SDK

Với ứng dụng/SDK hỗ trợ OTel environment variables:

```bash
export OTEL_SERVICE_NAME="checkout-api"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=shop,deployment.environment.name=staging"
```

**Không nên hard-code cùng một `service.instance.id` cho mọi Pod replicas.** Mỗi instance cần identity nhất quán và phân biệt để Prometheus nhận ra các nguồn song song. Nếu orchestrator tái tạo Pod/process, policy tạo instance ID cần tránh reuse gây collision trong những Resource attributes khác nhau.

### 11.3. Kubernetes attributes processor minh họa

Khi Collector distribution có processor `k8sattributes` và đủ quyền API:

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.node.name
        - k8s.deployment.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection
```

**Đây là snippet của processor**, chưa phải Collector pipeline đầy đủ. Cần thêm nó vào `service.pipelines.metrics.processors` tại vị trí phù hợp và xác minh API version/distro.

Giải thích:

- Processor tìm mối liên hệ telemetry ↔ Pod từ Resource attribute `k8s.pod.uid` nếu có.
- Fallback association dựa vào connection có thể phù hợp với **agent/DaemonSet nhận trực tiếp từ Pod**, nhưng **không đáng tin khi Collector gateway nhận qua proxy/NAT/SDK collector khác**.
- RBAC cần quyền list/watch Pods/namespaces/node metadata phù hợp; thiếu RBAC có thể khiến enrich không hoạt động.
- Dữ liệu Kubernetes có thể không chứa label `service.name` đáng tin; cần standardize từ SDK hoặc metadata nguồn có ownership.

### 11.4. Resource metadata từ Kubernetes không tự thành metric labels

Khi `k8sattributes` thêm `k8s.namespace.name="checkout"` vào Resource, Collector đã làm **enrichment**, nhưng nếu `resource_constant_labels`/`promote_resource_attributes` không chọn key này, query:

```promql
http_server_request_duration_seconds_count{k8s_namespace_name="checkout"}
```

có thể **rỗng**. Cần kiểm tra `target_info`, chọn promotion hoặc join. **Hai bước enrichment và promotion là độc lập**.

### 11.5. Label contract liên dịch vụ

Một hợp đồng có thể quy định:

| Thông tin | Resource attr chuẩn | Prometheus label khi underscore escape/promote |
| --- | --- | --- |
| Service logic | `service.name` | `service_name`; đồng thời `job` mang service identity |
| Nhóm service | `service.namespace` | `service_namespace`; đồng thời prefix `job` |
| Instance | `service.instance.id` | `service_instance_id`; đồng thời `instance` |
| Kubernetes cluster | `k8s.cluster.name` | `k8s_cluster_name` |
| K8s namespace | `k8s.namespace.name` | `k8s_namespace_name` |
| K8s Pod | `k8s.pod.name` | `k8s_pod_name` |
| Deployment | `k8s.deployment.name` | `k8s_deployment_name` |
| Environment | `deployment.environment.name` | `deployment_environment_name` |
| Cloud region | `cloud.region` | `cloud_region` |

**Không nhầm** `service.namespace` với `k8s.namespace.name`: một tổ chức có thể nhóm nhiều services vào logical namespace `payments` trong khi chúng chạy tại Kubernetes namespace `production-apps`.

### 11.6. Stability và churn của resource labels

- `service.name` thường khá ổn định.
- `deployment.environment.name` ít thay đổi trên một môi trường.
- `k8s.cluster.name` phân vùng nhiều clusters có tên service giống nhau.
- `k8s.namespace.name` thường hữu ích cho query Kubernetes.
- `service.version` đổi mỗi release — có ích để so canary, nhưng tạo thêm series identities qua deploy.
- `k8s.pod.name` đổi khi rollout — có ích cho Pod debug nhưng tăng churn.
- `k8s.pod.uid` và `container.id` đổi mỗi lần recreate — thường không nên promote rộng.

Ngưỡng cardinality phải xem **số versions/pods/restarts, metric families và thời gian lưu giữ**, không chỉ số active series tại một thời điểm.

## 12. Query-time join với `target_info` khi không muốn promote mọi Resource

Khi resource attribute chỉ có trên `target_info`, Prometheus có thể ghép nó vào business metric qua **nhãn định danh chung** như `job` và `instance`.

### 12.1. Ví dụ dữ liệu trước khi join

```promql
checkout_payment_attempts_total{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  result="ok"
} 150
```

```promql
target_info{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  k8s_namespace_name="checkout",
  k8s_cluster_name="test-east"
} 1
```

Ví dụ trên là **những series giả lập**: mỗi mẫu phải được ingest thật để có thể query, và Resource identity phải nhất quán giữa business metric và `target_info`.

### 12.2. PromQL join bằng `group_left`

```promql
sum by (job, k8s_namespace_name) (
  rate(checkout_payment_attempts_total[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

Diễn giải:

1. `rate()` tính tốc độ Counter per original series.
2. `on(job,instance)` chọn identity chung cho hai phía.
3. `group_left(k8s_namespace_name)` lấy label Resource cần thêm từ info series.
4. Nhân với info gauge bằng 1 giúp **giữ giá trị rate** mà enrich label.
5. `sum by(job,k8s_namespace_name)` gộp các result/status hoặc instances theo scope.

Điều kiện: bên phải phải có **một `target_info` phù hợp cho mỗi cặp job/instance** trong thời điểm đánh giá. Nếu hai phiên bản `target_info` khác nhau cùng tồn tại trong lookback, Prometheus có thể báo lỗi matching.

**Không coi `group_left` là cách vô hiệu lỗi many-to-many.** Nếu phía “one” có nhiều series cùng join key, phải xử lý identity/churn hoặc chọn cơ chế join phù hợp.

### 12.3. Hàm `info()` có thể đơn giản hóa

Hướng dẫn Prometheus mô tả hàm `info()` thuộc nhóm **experimental PromQL functions** (tùy version/cờ bật):

```promql
info(
  rate(checkout_payment_attempts_total[5m]),
  {k8s_namespace_name=~".+"}
)
```

Khi được hỗ trợ, hàm có thể bổ sung nhãn từ `target_info` và chọn info series mới hơn khi resource metadata churn. Nó **không mặc định có trong mọi Prometheus/server hoặc backend**; một số phiên bản yêu cầu:

```text
--enable-feature=promql-experimental-functions
```

Vì đây là tính năng thử nghiệm, cần kiểm tra supported version và query behavior trong lab. Không dùng nó làm điều kiện duy nhất cho alert P0 trước khi được phê duyệt.

### 12.4. Join có thể rỗng dù business metric vẫn có data

Nếu không có matching `target_info`:

```promql
rate(checkout_payment_attempts_total[5m])
* on (job, instance) group_left (k8s_namespace_name)
  target_info{k8s_namespace_name!=""}
```

có thể trả **vector rỗng** cho những series không match. Điều này không chứng minh Checkout ngừng xử lý payments; có thể chỉ thiếu resource metadata hoặc identity đã đổi.

Vì vậy:

- Alert “Checkout requests dropped to zero” không nên dựa hoàn toàn trên phép join metadata chưa được kiểm chứng.
- Với dimension dùng thường xuyên (cluster/namespace/service), **promotion có chọn lọc** có thể đơn giản hơn.
- Với metadata ít dùng, query-time join qua `target_info` giảm việc copy labels vào mọi series nhưng tăng độ phức tạp và query overhead.

### 12.5. Churn ở `target_info` gây lỗi identity

Một resource cùng `job/instance` đổi `service.version=2.7.0 → 2.8.0`. Nếu old/new info series đều còn trong lookback và labels khác nhau, raw join có thể gặp RHS duplicate. Đây là **data identity problem** chứ không chỉ là lỗi cú pháp `on()`.

Kiểm tra:

```promql
count by (job, instance) (target_info)
```

Kết quả lớn hơn 1 cần giải thích. Khi một instance ID được reuse cho hai Pod thực sự khác nhau, tăng/promote thêm labels bừa bãi không tự sửa identity; phải chỉnh nguồn tạo `service.instance.id` hoặc quy tắc ingest.

## 13. Những lỗi chuyển đổi ngầm làm sai dữ liệu

### 13.1. Metric name collision do dấu chấm và dấu gạch dưới

Hai OTel metrics được phát cùng thời điểm:

```text
checkout.payment.attempts
checkout_payment_attempts
```

Với underscore escaping, **cả hai có thể thành cùng prefix** `checkout_payment_attempts`. Nếu type/unit/labels cũng trùng, chúng có thể tạo series collision hoặc bị xử lý như dữ liệu một metric logic dù semantic khác nhau.

**Giải pháp:** xây inventory tên OTLP **trước translate**, kiểm tra unique keys sau translate; đổi/migrate instrument name ở nguồn, không cố dùng labeldrop để giải quyết.

### 13.2. Collision do bỏ unit/type suffix

```text
Metric A: temperature, unit=Cel, Gauge
Metric B: temperature, unit=1, Gauge
```

Nếu `NoTranslation` hoặc `UnderscoreEscapingWithoutSuffixes`, cả hai có thể cùng tên `temperature`, trong khi một là degrees Celsius và một là unitless ratio. Đây là **collision mang nghĩa số học**, nghiêm trọng hơn việc không tìm thấy series.

Suffixes giúp giảm rủi ro này, không bảo đảm triệt tiêu mọi collision khi metric names vốn không thống nhất.

### 13.3. Collision do attribute key normalize

```text
deployment.environment.name  → deployment_environment_name
deployment_environment_name  → deployment_environment_name
```

Nếu hai keys tồn tại với giá trị khác nhau, translator có thể gặp hai source attributes cùng output key. Không dựa vào thứ tự map iteration hay behavior overwrite tùy tình huống. **Chuẩn hóa input keys** trong OTel semantic conventions và Collector transform processor.

### 13.4. Nhầm service namespace với Kubernetes namespace

```text
service.namespace      = "payments"
k8s.namespace.name     = "production"
```

Không nên đặt cả hai thành nhãn chung `namespace` mà không có contract, vì một nhãn sẽ mất nghĩa hoặc bị override. Giữ `service_namespace` và `k8s_namespace_name` (hoặc canonical keys của tổ chức) cho tới khi có quy tắc rõ.

### 13.5. Thay đổi strategy tạo series mới, có thể trông như mất metrics

Trước migration:

```promql
http_server_request_duration_seconds_count
```

Sau đổi `NoUTF8EscapingWithSuffixes`:

```promql
{__name__="http.server.request.duration_seconds_count"}
```

Prometheus coi đây là **hai metric identities khác nhau**. Bảng Grafana/query cũ có thể rỗng ở thời gian hiện tại dù dữ liệu mới vẫn ingest; dữ liệu lịch sử cũ vẫn thuộc tên cũ theo retention.

Muốn migration an toàn, cần đo cả hai tên ở cùng mốc và cập nhật recording rules/dashboards/alerts theo kế hoạch, không auto `sum` hai forms nếu chúng đại diện cho cùng một workload, vì sẽ double count trong giai đoạn chồng lặp.

### 13.6. Đổi Resource attributes gây series churn

Một service dùng `service.instance.id=checkout-a` trong 10 Pods khiến mọi instance có cùng label; rồi deployment đổi sang Pod UID duy nhất. Kết quả:

- Trước migration có thể bị collision hoặc dữ liệu nhiều instances lẫn nhau.
- Sau migration sinh nhiều `instance` values mới.
- Raw `target_info` join/alerts theo `instance` có thể bị mất continuity.
- TSDB Head/index và query cardinality biến động.

Đừng suy rằng nhiều series mới là “ứng dụng tăng tải”; có thể chỉ là **identity contract đổi**.

### 13.7. Những vấn đề metadata không sửa được bằng query

- Giá trị gốc đơn vị milliseconds nhưng metric gắn nhãn seconds: dữ liệu số **đã sai**, không thể chỉ đổi query selector.
- Dữ liệu từ hai nguồn dùng cùng job/instance và cùng labels: **collision/khó phân tách nguồn**, thường cần sửa pipeline/identity.
- Metrics thiếu Resource attributes vì SDK không gửi: `promote_resource_attributes` không thể tạo thông tin chưa có.
- Resource metadata thay đổi mạnh: `target_info` có thể churn và join errors.
- Histogram mất bucket information trong translation: không thể khôi phục p99 chính xác từ count/sum.

**Nguyên tắc:** biến đổi làm mất thông tin phải được ngăn **trước ingestion**, không chỉ xử lý trong Grafana sau cùng.

## 14. PromQL và Grafana sau mapping: query đúng identity và unit

### 14.1. Request throughput theo service

Nếu HTTP Histogram là classic histogram family, dùng `_count` làm counter tổng số observations:

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Giả định metric duration có **một observation cho mỗi HTTP request**, đây gần tương đương requests/second. Nếu metric chỉ đo subset requests, không được gọi kết quả là toàn bộ QPS.

### 14.2. Tỷ lệ HTTP 5xx

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count{
    http_response_status_code=~"5.."
  }[5m])
)
/
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Kết quả là ratio **0–1**. Khi muốn percent **0–100**, nhân 100 hoặc chọn unit Grafana phù hợp. Nếu không có traffic hoặc 5xx series chưa được khởi tạo, PromQL có thể rỗng/NaN, không thể coi mọi trường hợp là 0% lỗi.

### 14.3. p95 theo namespace sau promotion

```promql
histogram_quantile(
  0.95,
  sum by (k8s_namespace_name, le) (
    rate(http_server_request_duration_seconds_bucket{
      k8s_cluster_name="test-east"
    }[5m])
  )
)
```

Chỉ hợp lệ khi:

- Input là **classic histogram** dưới dạng `_bucket`.
- Bucket unit là **seconds**.
- `k8s_namespace_name` và `k8s_cluster_name` **đã được promote**, nếu không nhóm/selector có thể sai.
- Histogram buckets trên các instances phù hợp để aggregate.
- HA copies không bị tính hai lần.

Với native histogram, sử dụng kiểu PromQL histogram trực tiếp và xác minh server support. Không thay `_bucket` bằng metric name mới một cách mù quáng nếu schema native/temporality chưa đúng.

### 14.4. Khi chỉ có `target_info`, query namespace bằng join

```promql
sum by (k8s_namespace_name) (
  rate(http_server_request_duration_seconds_count[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

Đây là giải pháp khi không promote namespace lên mọi business series. Nó cần one-to-one identity; nếu `target_info` thiếu/churn, query có thể fail/rỗng. Với dashboard được dùng nhiều, promotion chọn lọc có thể giảm query complexity nhưng tăng số dimensions trên TSDB.

### 14.5. Nhóm theo `job` chưa chắc thay thế nhóm theo `service_name`

Với `service.namespace=shop`, `service.name=checkout-api`, nhãn `job` có thể là `shop/checkout-api`. Điều này khá tiện, nhưng nếu cần dashboard theo namespace và service riêng, lọc `service_name` hoặc `service_namespace` chỉ hoạt động **sau khi promotion**.

Chưa promote:

```promql
http_server_request_duration_seconds_count{service_name="checkout-api"}
```

có thể rỗng. Đã promote:

```promql
http_server_request_duration_seconds_count{
  service_name="checkout-api",
  service_namespace="shop"
}
```

có thể match. Không “đổ lỗi dashboard” trước khi đối chiếu Resource attributes và chính sách labels.

### 14.6. So metric raw trước khi kết luận về tỷ lệ

Trong Grafana Explore/Prometheus expression browser:

```promql
count by (__name__) ({job="shop/checkout-api"})
```

Query trên có thể trả số samples/series theo metric names, nhưng với metric selector quá rộng sẽ tốn tài nguyên và không phải lựa chọn tốt trên production có hàng triệu series. Dùng scoped selectors và HTTP API `/series`/`/labels` với time range hợp lý để kiểm tra naming.

Khi Prometheus 3 hỗ trợ UTF-8 names, không coi metric name có dấu chấm là lỗi. Nhưng đừng trộn hai strategies trong cùng báo cáo latency nếu hậu tố/unit semantics khác.

## 15. Cardinality và dữ liệu nhạy cảm: mặt trái của promotion

### 15.1. Vì sao promote nhiều Resource attributes có thể tốn kém?

Khi một Resource attribute được promote lên mọi metric, số series không tự tăng **nếu thuộc tính đó luôn là hàm của một identity đã có** (ví dụ từng `instance` chỉ có một `k8s.namespace.name`). Tuy nhiên nó vẫn:

- Tăng độ dài label sets/index bytes.
- Tạo **series mới khi attribute value đổi** trong vòng đời logical instance.
- Mở rộng số tổ hợp nếu trước đó nhiều sources bị gộp do thiếu identity (điều này có thể là sửa đúng, nhưng tăng series).
- Tăng chi phí query/index/remote write và khả năng rò rỉ metadata.
- Khi khác replicas/Collector pipelines nhận metadata không đồng nhất, có thể khiến metrics bị tách thành nhiều identities.

Không được khẳng định “promote thêm 5 labels luôn nhân series ×5”. Cardinality phụ thuộc **số tổ hợp giá trị thực tế và quan hệ giữa dimensions**.

### 15.2. Một bài toán ước lượng

Giả định HTTP duration classic histogram có:

```text
40 Pods
4 Methods
6 Status Codes
12 Route Templates
12 finite Buckets (+ sum, count)
```

Nếu mọi tổ hợp xuất hiện:

```text
40 × 4 × 6 × 12 = 11.520 groups
11.520 × (12 + 2) = 161.280 series
```

Đây là **upper-bound minh họa**, không phải số active series đã đo. Thêm `http.target`/raw URL chứa order IDs có thể khiến số tổ hợp tăng không kiểm soát. Tốt hơn là dùng `http.route="/orders/{id}"`.

### 15.3. Những thuộc tính nên cân nhắc theo mức rủi ro

| Attribute | Lợi ích | Rủi ro | Quyết định mặc định |
| --- | --- | --- | --- |
| `service.name` | Phân nhóm service | Thấp nếu tên ổn định | Dùng `job`, promote thêm nếu query yêu cầu |
| `service.namespace` | Tách nhóm service | Thấp–trung bình | Có thể promote |
| `deployment.environment.name` | Production/staging | Thấp | Có thể promote |
| `k8s.cluster.name` | Tách clusters | Thấp nếu ổn định | Thường nên promote nếu multi-cluster |
| `k8s.namespace.name` | Kubernetes ownership | Thấp–trung bình | Thường hữu ích |
| `cloud.region` | Region segmentation | Thấp | Theo use case |
| `service.version` | So sánh rollout | Churn qua releases | Chỉ khi cần dashboard/version |
| `k8s.pod.name` | Debug từng Pod | Churn do rollout | Chọn lọc theo metrics cần thiết |
| `k8s.pod.uid` | Định danh Pod chính xác | Cao về churn | Thường không promote rộng |
| `container.id` | Debug container | Cao về churn | Thường không promote rộng |
| `user.id`/`customer.id` | Query cá nhân | Rất cao, nhạy cảm | Không đưa vào metric labels |
| `trace.id`/`span.id` | Link từng request | Gần như unique mỗi request | Dùng exemplars/traces, không labels |

Đây là **hướng dẫn kỹ thuật**, không thay thế data classification/retention policies của tổ chức.

### 15.4. Prometheus có giới hạn tổng tài nguyên

Một thiết kế có thể tăng memory/head series, query fan-out, WAL/blocks và remote write queue. Cần theo dõi:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

và metrics cụ thể của Collector/exporter trên phiên bản thực tế (accepted, refused, dropped, queue, CPU/RAM). Đừng coi 0 dropped trên Collector là bảo đảm các label mappings hoặc backend query semantics đều đúng.

### 15.5. Quan hệ với privacy và tenant isolation

Metric labels thường được sao chép vào TSDB, federation, remote write, Grafana, query logs, exports và alerts. Một label chứa email/token/PII có thể đi qua **nhiều hệ thống**, kéo dài retention và phạm vi truy cập.

Các biện pháp:

1. Không instrument raw user identifiers vào metrics.
2. Làm sạch/loại attributes tại SDK/Collector trước exporter.
3. Dùng allowlist `resource_constant_labels`/`promote_resource_attributes`.
4. Đặt auth/TLS/tenant separation và quotas trên OTLP receiver/backend.
5. Kiểm tra label names/values sau ingestion bằng query **scope hẹp**.
6. Có quy trình xử lý dữ liệu đã ingest theo retention/deletion thực tế, không giả định đổi config sẽ xóa lịch sử cũ.

### 15.6. Không lấy `target_info` làm vùng chứa bí mật “an toàn”

Vì `target_info` cũng là một Prometheus metric series, các labels của nó có thể bị query/remote write/Grafana hiển thị. **Không được gửi secret vào Resource attributes dù bạn không promote chúng lên business metrics**. Việc không promote chỉ giảm bản sao thông tin, không biến dữ liệu thành bí mật.

## 16. Quy trình migration và nghiệm thu mapping contract

### 16.1. Tạo bảng quy đổi trước khi bật production

Một migration từ instrumentation Prometheus gốc sang OTel nên có một bảng:

| Old Prometheus | New OTel name/unit/type | Strategy | Expected new Prometheus | Notes |
| --- | --- | --- | --- | --- |
| `http_request_duration_seconds_bucket` | `http.server.request.duration`, `s`, Histogram | WithSuffixes | `http_server_request_duration_seconds_bucket` | Tên đổi, histogram buckets cần so |
| `http_requests_total` | `checkout.requests`, `{request}`, monotonic Sum | WithSuffixes | `checkout_requests_total` | Semantics và labels cần đồng nhất |
| `process_resident_memory_bytes` | `process.memory.usage`, `By`, Gauge | WithSuffixes | `process_memory_usage_bytes` | Không tự khẳng định cùng nghĩa RSS |
| `custom_latency_milliseconds` | `checkout.payment.latency`, `ms`, Histogram | WithSuffixes | `checkout_payment_latency_milliseconds_*` | Không đổi giá trị ms thành s |

**Không dùng bảng này như một alias tự động**. Một old metric và new metric có thể có ý nghĩa khác: dù tên gần giống, instrumentation source/filter/sampling/histogram buckets có thể khác.

### 16.2. Inventory ở ba tầng

1. **OTLP nguồn:** metric name, unit, type/temporality, description, Resource attributes và Datapoint attributes.
2. **Exporter/receiver:** translation strategy, resource promotion, namespace prefix, target/scope labels, routing.
3. **Prometheus TSDB/query:** final metric names, labels, sample types, HTTP API response, timestamps, cardinality.

Đừng chỉ kiểm tra bước 3 và suy ngược mọi dữ liệu nguồn; những phép biến đổi đã mất thông tin có thể không thể khôi phục từ TSDB.

### 16.3. Đối chiếu cùng workload và thời gian

Khi so old/new instrumentation:

- Chọn cùng service/route/traffic và cùng evaluation timestamp.
- So **Counter rate**, không chỉ raw value của hai counters bắt đầu ở thời điểm khác.
- So histogram buckets/unit/sum/count trước khi so p95.
- So labels `job/instance/service_name/k8s_namespace_name` và number of series.
- Kiểm tra exemplars/native histogram nếu workload cần.
- Xem missed samples, OOO, duplicated series và tempo mismatch.
- Tránh query `sum(old_metric) + sum(new_metric)` khi hai sources mô tả cùng traffic.

### 16.4. Thay đổi recording rules, dashboards, alerts có kiểm soát

Một kế hoạch:

```text
Prepare: instrument source with correct OTel schema
        ↓
Shadow/test: send to isolated test endpoint, inspect metrics
        ↓
Map: write naming/labels/units equivalence table
        ↓
Verify: rates/histograms/identity under controlled traffic
        ↓
Migrate: update recording/alert rules and dashboards in stages
        ↓
Monitor: cardinality, query health, missed samples, duplicate counts
        ↓
Retire: remove old path after validated cutover/retention policy
```

Không dùng “dual ingest vào cùng production TSDB” không kiểm soát; nếu test song song, cần **label scope/test tenant/destination riêng** để tránh collision và double count.

### 16.5. Không đoán config support từ một bài blog

Các options như `resource_to_telemetry_conversion`, `resource_constant_labels`, `keep_identifying_resource_attributes`, `NoTranslation`, `promote_scope_metadata` hoặc delta-to-cumulative feature gates **có vòng đời riêng**. Trước migration:

1. Ghi Prometheus version và Collector distribution/version.
2. Xem schema/help thực tế của từng binary.
3. Xác nhận component `prometheus` exporter/`k8sattributes` processor có trong distro.
4. Test config validation và metrics output trên sandbox.
5. Có rollback cho dashboards/rules và tái khởi động ingestion.

## 17. Runbook: metric có trên OTLP nhưng PromQL không thấy đúng tên/nhãn

Thứ tự chẩn đoán cần đi từ **nguồn tạo dữ liệu → Collector/processors → exporter/receiver translation → TSDB → query**. Không đổi tên metric/selector ở Grafana trước khi biết dữ liệu dừng ở tầng nào.

```mermaid
flowchart TD
    A["Grafana/PromQL mất series<br/>hoặc sai đơn vị/labels"] --> B{"Nguồn OTLP có metric đúng?"}
    B -->|Không| C["Kiểm tra SDK/instrument,<br/>temporality, Resource attrs"]
    B -->|Có| D{"Collector nhận/forward data?"}
    D -->|Không| E["Kiểm tra OTLP URL/protocol,<br/>auth, pipeline, processors, errors"]
    D -->|Có| F{"Dùng exporter scrape hay<br/>Prometheus OTLP receiver?"}
    F -->|Scrape| G["Kiểm tra /metrics,<br/>translation_strategy,<br/>resource_constant_labels"]
    F -->|OTLP push| H["Kiểm tra OTLP receiver flag,<br/>otlp: translation/promote"]
    G --> I{"Final metric name và<br/>label set đúng?"}
    H --> I
    I -->|Không| J["Xem suffix/unit/type,<br/>collision, target_info, job/instance"]
    I -->|Có| K{"Sample queryable/correct?"}
    K -->|Không| L["Kiểm tra OOO, stale,<br/>delta/cumulative, histogram, TSDB"]
    K -->|Có| M["Xem query selector, aggregation,<br/>Grafana unit, panel time range"]
```

### 17.1. Triệu chứng A — Tên OTel có dots nhưng query dưới tên dots rỗng

OTel source:

```text
http.server.request.duration, unit=s
```

Prometheus metric:

```promql
http_server_request_duration_seconds_count
```

Nguyên nhân có thể là `UnderscoreEscapingWithSuffixes`. Dùng đúng tên sau translation và metric family. Không tự đổi sang `NoTranslation` chỉ để dashboard cũ trông có cùng tên OTel; phải cân nhắc collisions và toàn bộ downstream.

### 17.2. Triệu chứng B — Không thấy `service_name` nhưng thấy `job`

Quan sát:

```text
job="shop/checkout-api"
instance="checkout-7f8c-1"
```

nhưng không có `service_name`.

Khả năng: OTel Resource `service.name` đã được chuyển thành `job` nhưng **chưa được promote thành label riêng**. Kiểm tra `otlp.promote_resource_attributes` hoặc `resource_constant_labels` tùy đường ingest. Nếu chỉ cần query theo service namespace/name và `job` đủ ổn định, chưa chắc phải promote thêm để giải quyết use case.

### 17.3. Triệu chứng C — `k8s_namespace_name` có trên target_info nhưng không trên business metrics

Đây có thể là **mặc định chính xác** khi chưa promote Resource attribute. Lựa chọn:

1. Query-time join có kiểm tra `job/instance`.
2. Promote `k8s.namespace.name` có chọn lọc.
3. Nếu Resource ban đầu thiếu thuộc tính, cấu hình OTel SDK/Collector k8sattributes processor trước khi promote.

Không viết một PromQL selector có nhãn mà series chưa có, rồi kết luận Prometheus đã “mất metrics”.

### 17.4. Triệu chứng D — `target_info` hoàn toàn vắng

Điều tra:

- Resource có `service.name` hoặc `service.instance.id` không?
- SDK dùng `unknown_service` hoặc instance identity trống?
- Exporter có tắt target info theo version/config không?
- Có filter/processor loại Resource attributes?
- Có scrape `target_info` từ Collector exporter không, hay Prometheus native OTLP receiver đang nhận trực tiếp?
- Không có dữ liệu trong cửa sổ truy vấn hoặc Prometheus ingest bị từ chối?

Đừng fake `target_info=1` qua recording rule nếu chưa xác minh identity; nó có thể khiến vector matching gộp nhầm services.

### 17.5. Triệu chứng E — Metric name có `_milliseconds`, panel gắn unit seconds

Kiểm tra **OTel unit metadata** và mẫu số cụ thể. Nếu muốn hiển thị giây, dùng chuyển đổi số có căn cứ và đúng histogram boundaries/sum. Không chỉ rename metric rồi giữ bucket boundaries cũ.

### 17.6. Triệu chứng F — Query rate ra đường nhấp nhô/giá trị âm hoặc “reset”

OTel Sum có thể dùng Delta temporality. Khi backend đọc Delta points như cumulative, `rate()` có thể diễn giải sai. Kiểm tra:

- OTel aggregation temporality tại source/exporter.
- Collector temporality conversion/delta-to-cumulative processor nếu có.
- Sample timestamps và out-of-order write errors.
- SDK/instance restart và counter reset behavior.
- Histogram counts/buckets có tăng tích lũy đúng hay không.

**Không “sửa” bằng cách clamp toàn bộ rate âm về 0** mà bỏ qua mismatch temporality, vì sẽ che sai số liệu.

### 17.7. Triệu chứng G — Lỗi duplicate sample hoặc out-of-order sau đổi labels

Khả năng:

- Hai process cùng `service.instance.id` và cùng datapoint attributes.
- Hai Collector exporters/ingest paths gửi cùng metric tới một TSDB.
- Hai OTel names normalize về cùng metric name.
- Nhãn Resource bị xóa, làm nhiều sources trùng final label sets.
- Collector batch/OTLP receiver nhận dữ liệu tới không theo thứ tự.

Kiểm tra logs/counters ingest, scope/tenant, final labels và timestamps. Chỉ cấu hình out-of-order window nếu có **nguyên nhân timing hợp lệ**; nó không sửa lỗi hai nguồn khác nhau trùng series identity.

### 17.8. Triệu chứng H — Sau rollout nhãn số series tăng mạnh

So các thay đổi:

- `promote_all_resource_attributes` mới được bật?
- Prometheus exporter cũ `resource_to_telemetry_conversion.enabled: true` trước đây chỉ vài keys hay thật sự mọi Resource?
- `resource_constant_labels.included: ["*"]` có đang copy Pod UID/container ID?
- Một datapoint attribute mới chứa raw route/customer identifiers?
- `service.instance.id` đổi theo từng request thay vì theo process?
- Metric name unit/type/UTF-8 strategy đổi, làm parallel identities?

Không đơn giản tăng RAM mà không biết series mới có ý nghĩa hay không. Ưu tiên fix source mapping và allowlist có số liệu trước/sau.

### 17.9. Triệu chứng I — Query `group_left` báo many-to-many

```promql
count by (job, instance) (target_info)
```

nếu một identity có nhiều info series tại cùng evaluation time, hãy xác định metadata churn/identity reuse/duplicate ingestion. Với thông tin từ nhiều Pods cùng job/instance, cần sửa **resource identity**; không thêm `group_left`/`group_right` ngẫu nhiên.

### 17.10. Triệu chứng J — Không thấy native histograms hoặc exemplars

Kiểm tra đường ingest:

- OTel Histogram hay ExponentialHistogram?
- Collector exporter/Prometheus version có hỗ trợ native samples không?
- Prometheus scrape content negotiation có nhận protobuf/native histograms không?
- OTLP receiver/backend có bật tính năng cần thiết không?
- Histogram data đã được translate thành **classic _bucket** hay native sample?
- Exemplars có bị bỏ vì exporter/backend limitation?

Không coi thiếu `_bucket` là metric mất nếu đang dùng native histogram, cũng không coi `_count` tồn tại là exemplar chắc chắn đã tới backend.

### 17.11. Bảng xử lý nhanh

| Hiện tượng | Kiểm tra ưu tiên | Tránh |
| --- | --- | --- |
| Query tên có dots rỗng | Translation strategy + metric names đã ingest | Đổi PromQL toàn hệ thống ngay |
| `service_name` thiếu | `job` và promotion config | Gán nhãn mới không có trong source |
| `target_info` thiếu | Resource service identity, exporter options | Fake info metric không có identity |
| `k8s_namespace_name` chỉ có trên `target_info` | Resource promotion/Collector pipeline | Khẳng định dữ liệu không được nhận |
| `_milliseconds` khi panel seconds | Unit metadata, conversion thật | Chỉ rename suffix |
| Counter rate bất thường | Delta/Cumulative, reset, OOO | Giấu lỗi bằng clamp |
| Many-to-many join | `count by(job,instance)(target_info)` | Dùng `group_left` tùy tiện |
| Series cardinality tăng | New attributes, promotion, Pod IDs | Chỉ tăng memory quota |
| Histogram `_bucket` rỗng | Classic vs native sample type | Suy đoán exporter làm mất histogram |
| HTTP OTLP 404 | Full endpoint path, base-vs-metrics URL | POST lại cùng URL không kiểm tra |
| Scrape exporter `UP` nhưng không có business metric | Collector OTLP input, metric expiration, output text | Coi `up=1` là data complete |
| UTF-8 name không query được | Prometheus version, strategy, PromQL syntax | Chuyển toàn backend sang NoTranslation |
| Resource metadata có PII | SDK/Collector filtering, target_info retention | Tin rằng không promote là bí mật |

## 18. Bài lab nghiệm thu: từ ResourceMetrics tới Prometheus series

**Mục tiêu:** dùng một test service/OTLP pipeline **đã được cấp quyền** để xác nhận các bước ánh xạ tên, units, datapoint labels, Resource promotion và `target_info`. Phần chính là **quan sát/read-only**; mọi đổi cấu hình exporter/receiver chỉ thực hiện trên **sandbox**, không bật công khai ingestion endpoint hoặc xóa dữ liệu production.

### 18.1. Điều kiện đầu vào

Giả định:

```text
Test service:              checkout-api
service.namespace:         shop
service.instance.id:       checkout-lab-1
deployment.environment.name: lab
k8s.cluster.name:          test-east
k8s.namespace.name:        checkout
Metric name:               checkout.payment.attempts
Metric unit:               {attempt}
Metric type:               Monotonic cumulative Sum
Datapoint attribute:       result=ok/failure
Histogram name:            http.server.request.duration
Histogram unit:            s
Prometheus read API:       http://127.0.0.1:9090
```

Các địa chỉ và metrics trên là **fixture giả định**. Chỉ báo “PASS” khi có exporter/Collector/Prometheus thực đang chạy với dữ liệu fixture hoặc một bộ dataset hợp lệ. Nếu chưa có hạ tầng lab, hoàn thành phần phân tích theo bài tập và đánh dấu các bước runtime **NOT TESTED**.

### 18.2. Bước 1 — Xác định đường dữ liệu đang dùng

Ghi rõ một trong ba:

```text
A. SDK → Collector prometheus exporter → Prometheus scrape
B. SDK → Collector otlphttp exporter → Prometheus native OTLP receiver
C. SDK → Collector prometheusremotewrite exporter → remote backend
```

Không chạy cùng A và B vào một TSDB rồi dùng tổng series chung để so nếu chưa có kế hoạch tránh double count. Học phần lab này tập trung vào A và B, còn C cần kiểm tra tài liệu exporter/backend riêng.

### 18.3. Bước 2 — Kiểm tra nguồn trước khi dịch

Từ môi trường thử nghiệm có quyền xem telemetry, xác nhận:

```text
name = checkout.payment.attempts
unit = {attempt}
type = Sum; monotonic = true; temporality = cumulative
resource.service.name = checkout-api
resource.service.namespace = shop
resource.service.instance.id = checkout-lab-1
resource.k8s.namespace.name = checkout
datapoint.attributes.result = ok / failure
```

Nếu có Collector và cần xem dữ liệu trước translator, một **debug exporter trong lab** có thể xuất thông tin theo dạng dễ đọc; không bật detailed telemetry logging trên production có nguy cơ lộ Resource/Datapoint attributes.

```yaml
exporters:
  debug:
    verbosity: detailed
```

Đây là **snippet tùy chọn**; phải ghép nó vào đúng metrics pipeline, distro version và dùng quy trình privacy review.

### 18.4. Bước 3A — Đọc Collector Prometheus exporter ở đường A

Trên host/network namespace có quyền truy cập exporter:

```bash
curl -fsS 'http://127.0.0.1:8889/metrics' \
  | grep -E 'checkout_payment_attempts|target_info|http_server_request_duration'
```

Kiểm tra:

- Tên counter có hậu tố `_total` khi strategy mặc định.
- Unit của Histogram tạo hậu tố `_seconds` khi dùng `s`.
- Datapoint attr `result` xuất trong label set.
- `job/instance` có phản ánh resource service identity không?
- `k8s_namespace_name` có được copy lên business metric khi `resource_constant_labels` include không?
- `target_info` có các Resource attrs cần query không?

Đây là **read-only** trên exporter lab, không cần POST payload thô tới production.

### 18.5. Bước 3B — Kiểm tra native OTLP receiver ở đường B

Trên Prometheus server được phép kiểm tra:

- Flag `--web.enable-otlp-receiver` thực bật không?
- OTLP metrics endpoint có đúng `/api/v1/otlp/v1/metrics` không?
- Collector dùng `otlphttp` và **full metrics endpoint**, không phải nhầm base URL?
- `prometheus.yml` có `otlp.translation_strategy`/promotion như thiết kế không?
- Có TLS/auth/gateway/rate limiting bảo vệ write endpoint không?

Lệnh kiểm tra cấu hình Prometheus trong môi trường có file:

```bash
promtool check config prometheus.yml
```

Kiểm tra read API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep -A 12 '^otlp:'
```

Nếu query API trả JSON, cú pháp jq phụ thuộc response và quyền đọc config; Prometheus có thể không expose config qua proxy. **Không đăng cấu hình có credentials lên ticket/log**.

### 18.6. Bước 4 — Kiểm tra tên metric sau translation

Với strategy `UnderscoreEscapingWithSuffixes`:

```promql
checkout_payment_attempts_total{job="shop/checkout-api"}
```

Nếu vector rỗng, trước khi suy lỗi nhận dữ liệu hãy kiểm tra:

1. OTel metric name có đúng không?
2. Sum monotonic/cumulative không, và có samples thật?
3. Strategy có đổi tên kiểu UTF-8/no suffix không?
4. Có `namespace` prefix ở Collector exporter không?
5. `job` đang là `shop/checkout-api` hay bị thay bởi scrape job `otel-collector-checkout`?

### 18.7. Bước 5 — Kiểm tra nhãn datapoint

```promql
sum by (job, result) (
  rate(checkout_payment_attempts_total[5m])
)
```

Kỳ vọng kết quả theo `result="ok"`/`"failure"` khi fixture đã phát các giá trị. Nếu source không phát một result category, không thể tự sinh series còn thiếu bằng PromQL.

### 18.8. Bước 6 — Kiểm tra Resource identity và info metric

```promql
target_info{job="shop/checkout-api"}
```

So:

```promql
count by (job, instance) (target_info)
```

Kỳ vọng mỗi instance identity có một info series hợp lệ, trừ khi mô hình backend/metadata có lý do khác. Nếu `target_info` vắng, kiểm tra Resource service identity và exporter/receiver config; nếu nhiều copies, kiểm tra reused instance ID/HA/metadata churn.

### 18.9. Bước 7 — Kiểm tra Resource promotion

Trước promotion (tùy đường ingest), query:

```promql
checkout_payment_attempts_total{k8s_namespace_name="checkout"}
```

có thể rỗng. Sau khi được **người quản trị sandbox** bật promotion chọn lọc và ingest những samples tiếp theo:

```yaml
otlp:
  promote_resource_attributes:
    - k8s.namespace.name
```

hoặc trong Collector exporter:

```yaml
resource_constant_labels:
  included:
    - k8s.namespace.name
```

query trên có thể có dữ liệu. Đây là **hai snippet thuộc hai hệ thống khác nhau**; không copy cả hai dưới một `otlp` section.

**Lưu ý:** thay labels có thể tạo series mới; dữ liệu lịch sử của series cũ không tự được viết lại. So old/new selectors theo cùng thời điểm, không tự kết luận migration đã bảo toàn lịch sử.

### 18.10. Bước 8 — Kiểm tra query-time join

Nếu chưa promote:

```promql
sum by (k8s_namespace_name) (
  rate(checkout_payment_attempts_total[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

Kiểm tra uniqueness của `target_info` và label `k8s_namespace_name` có trong info series. Nếu join không match, không được gán kết quả là rate=0.

### 18.11. Bước 9 — Kiểm tra unit và histogram family

Với `http.server.request.duration`, unit `s`:

```promql
http_server_request_duration_seconds_count
```

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Chỉ dùng query thứ hai nếu exporter đã tạo **classic histogram buckets**. Nếu sample là native histogram, kiểm tra tên metric không `_bucket` và query native tương ứng. So unit thực tế với Grafana panel trước khi nghiệm thu SLO.

### 18.12. Bước 10 — Kiểm tra cardinality trước/sau

Trên Prometheus runtime:

```promql
prometheus_tsdb_head_series
```

Với scope hẹp của fixture:

```promql
count by (job) (
  checkout_payment_attempts_total
)
```

Ghi trước/sau:

- Tổng Head series và số series thuộc fixture.
- Nhãn mới được promote, số giá trị khác nhau thực tế.
- Memory/CPU của Collector và Prometheus.
- Sample ingestion rate, dropped/failed/OOO errors.
- Có secrets/PII lộ trong `target_info` hoặc label values không?

Đừng dùng một query `{__name__=~".*"}` trên production toàn tenant chỉ để liệt kê mọi series; scope hẹp, dùng API metadata phù hợp.

### 18.13. Bước 11 — Test collision bằng phân tích hoặc sandbox

Không gửi dữ liệu giả mạo vào TSDB production. Trên giấy, xét hai inputs:

```text
otel metric checkout.payment.attempts
otel metric checkout_payment_attempts
unit={attempt}, type=monotonic cumulative Sum
```

Với `UnderscoreEscapingWithSuffixes`, hai tên có thể cùng thành:

```text
checkout_payment_attempts_total
```

Kết luận: đây là **cảnh báo naming collision**, phải đổi một tên metric ở source hoặc chọn cơ chế phân biệt được review; không chỉ thêm một label sau khi hai streams đã lẫn trong cùng series.

### 18.14. Bước 12 — Kiểm tra consistency của service identity

Lập bảng giữa các Pods:

| Pod | `service.name` | `service.namespace` | `service.instance.id` |
| --- | --- | --- | --- |
| checkout-a | checkout-api | shop | checkout-a-id |
| checkout-b | checkout-api | shop | checkout-b-id |
| checkout-c | checkout-api | shop | checkout-c-id |

Ba Pods **cùng service identity** ở job level, nhưng **khác instance identity**. Nếu cả ba dùng `checkout-default` làm instance ID và label sets còn lại giống nhau, có thể xảy ra collision. Khi scale/rollout, instance IDs cần policy ổn định theo process lifetime/unique theo instance.

### 18.15. Bước 13 — Kiểm tra security

Kiểm tra:

- OTLP write endpoint **không** public không-auth.
- Collector exporter `/metrics` chỉ có mạng/clients được phép.
- Resource attributes không chứa secrets/email/raw user IDs.
- Không log detailed OTLP payload production vào nơi truy cập rộng.
- Quyền truy cập Prometheus query API và retention của `target_info` phù hợp.
- Có giới hạn ingest sample rate/series cardinality theo deployment/backend.

### 18.16. Bước 14 — Điền biên bản nghiệm thu

```text
Test ID: OTEL-MAPPING-004
Path: A / B / C
Collector distro/version: ...
Prometheus/backend version: ...
Translation strategy: ...
Resource promotion policy: ...

Metric name/source unit/type: ...
Expected Prometheus name/family: ...
Observed Prometheus name/family: ...
Observed labels and values: ...
job/instance identity: ...
target_info completeness: ...
Histogram unit/buckets/native type: ...
Counter temporality: ...
Cardinality before/after: ...
Security/PII check: ...
Query output/timestamps: ...

NAME_MAPPING: PASS / FAIL / NOT TESTED
UNIT_SEMANTICS: PASS / FAIL / NOT TESTED
RESOURCE_LABELS: PASS / FAIL / NOT TESTED
IDENTITY_UNIQUENESS: PASS / FAIL / NOT TESTED
QUERY_CORRECTNESS: PASS / FAIL / NOT TESTED
CARDINALITY_SECURITY: PASS / FAIL / NOT TESTED

Owner, reviewer, evidence links, rollback: ...
```

Không điền PASS bằng những metrics giả định trong bài. Nếu thiếu cluster/Collector, chỉ hoàn tất phần phân tích và ghi **NOT TESTED** cho test runtime.

## 19. Bài tập vận dụng có đáp án

### Bài 1 — Phân loại bốn lớp dữ liệu OTLP

Một payload có `service.name`, `otel.scope.name`, `http.server.request.duration`, `http.response.status_code`. Trường nào là Resource, scope, metric, datapoint attribute?

**Đáp án:** `service.name` thuộc Resource; thông tin tên instrumentation library thuộc Scope; `http.server.request.duration` là Metric name; `http.response.status_code` là Datapoint attribute khi được gắn trên measurement. Chúng **không cùng một lớp** và không mặc nhiên đều trở thành label trên Prometheus sample.

### Bài 2 — Hai đường ingest có cùng cấu hình mapping không?

Một team đặt `otlp.promote_resource_attributes` trong `prometheus.yml`, nhưng thực tế Prometheus đang scrape `/metrics` của Collector.

**Đáp án:** Không đúng chỗ. Collector `prometheus` exporter thực hiện chuyển đổi trong đường scrape; dùng `resource_constant_labels` ở Collector (hoặc processors) và kiểm tra `honor_labels` của scrape job. `otlp.promote_resource_attributes` áp dụng cho **Prometheus native OTLP receiver**, không tự sửa output Collector exporter.

### Bài 3 — Đổi tên dot-style sang underscore

OTel metric `http.server.request.duration` có unit `s` và kiểu Histogram, strategy mặc định.

**Đáp án:** Với classic histogram, thường có `http_server_request_duration_seconds_bucket`, `_sum`, `_count`. Nếu là native histogram, sample có thể dùng metric family không có `_bucket`; cần kiểm tra kiểu thực. Đừng chỉ dựa vào tên OTel mà đoán sample structure.

### Bài 4 — Counter suffix với unit có ngoặc nhọn

OTel `checkout.payment.attempts`, unit `{attempt}`, monotonic cumulative Sum.

**Đáp án:** Theo `UnderscoreEscapingWithSuffixes`, tên thường là `checkout_payment_attempts_total`. Unit `{attempt}` là annotation đếm sự kiện, không tự sinh `_attempt`; hậu tố `_total` xuất phát từ counter semantics.

### Bài 5 — Unit metadata `ms` có tự trở thành giây?

Histogram latency ghi tổng 1500 với count 3, unit `ms`. Prometheus exporter đặt tên hậu tố `_milliseconds`. Trung bình bao nhiêu giây?

**Đáp án:** `1500/3=500ms=0,5s`. Không có lý do để gọi dữ liệu 500 là 500 giây. Muốn chuyển dữ liệu sang seconds phải chuyển đúng **numeric values và bucket boundaries**, không chỉ rename suffix.

### Bài 6 — `1` và `%` có giống nhau?

Một gauge CPU utilization đo `0.82` với unit `1`. Dashboard hiển thị 0,82%.

**Đáp án:** Dashboard đang dùng sai unit scale nếu `0.82` là ratio; nó tương ứng **82%**. OTel unit `1` mô tả đại lượng không thứ nguyên; unit `%` thường có giá trị phần trăm 0–100. Phải kiểm tra datasource value trước khi đặt Grafana unit.

### Bài 7 — `service.name` tạo nhãn gì?

Resource có `service.name="checkout-api"`, `service.namespace="shop"`. Query `{service_name="checkout-api"}` rỗng nhưng `{job="shop/checkout-api"}` có dữ liệu.

**Đáp án:** Đây có thể là mapping mặc định Resource identity → `job`; `service_name` chưa được promote lên mỗi series. Nếu cần `service_name` trực tiếp, cấu hình allowlist promotion ở đúng exporter/receiver; không mặc định một Resource attribute có cùng tên nhãn trong TSDB.

### Bài 8 — `service.instance.id` dùng để làm gì?

Ba Pod Checkout đặt cùng `service.instance.id="checkout"`.

**Đáp án:** Các Pods có thể cùng `job/instance` identity, gây collision/mơ hồ `target_info`, especially nếu datapoint attrs giống nhau. Instance ID phải phân biệt các instances thực và nhất quán trong vòng đời process. Một giá trị theo service name **không đủ** cho mỗi replica.

### Bài 9 — `target_info` đo CPU hay chỉ metadata?

Query:

```promql
target_info{job="shop/checkout-api"}
```

trả value 1.

**Đáp án:** Đây là **info metric** mang Resource metadata, không phải CPU core count, QPS hay số replicas. Dùng nó để join/enrich labels theo identity; không cộng giá trị của nó như business metric.

### Bài 10 — `keep_identifying_resource_attributes` làm gì?

Một người bật:

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

rồi mong mọi business metric có `service_name`.

**Đáp án:** Tùy chọn này giữ thêm ba identifying attrs trên `target_info` trong Prometheus OTLP receiver; không tự động promote lên mọi metric. Muốn label `service_name` trên data series, cần `promote_resource_attributes: [service.name]` khi phù hợp.

### Bài 11 — `resource_constant_labels` và `resource_to_telemetry_conversion`

Một Collector phiên bản mới từ chối/không áp dụng đúng cấu hình `resource_to_telemetry_conversion.enabled: true` từ bài blog cũ.

**Đáp án:** Tài liệu Collector contrib hiện hành đã đánh dấu cơ chế cũ deprecated và khuyến nghị `resource_constant_labels`. Kiểm tra version/distribution/feature gates, sau đó dùng allowlist keys cần thiết, không giả định cấu hình từ bản cũ còn hiệu lực.

### Bài 12 — UTF-8 tên metric

Sau đổi sang `NoUTF8EscapingWithSuffixes`, query `checkout_requests_total` không còn thấy dữ liệu, nhưng ingestion metrics vẫn tăng.

**Đáp án:** Metric mới có thể lưu dưới tên `checkout.requests_total`. Truy vấn bằng `{__name__="checkout.requests_total"}` khi phiên bản hỗ trợ và kiểm tra actual labels. Đổi strategy là một **name migration**; cần cập nhật recording rules/alerts/dashboards có kiểm soát.

### Bài 13 — Hai tên metrics collision

`checkout.payment.attempts` và `checkout_payment_attempts` là hai metrics khác nghĩa nhưng cùng unit/type/labels.

**Đáp án:** Cả hai có thể normalize thành cùng `checkout_payment_attempts_total`. Có nguy cơ collisions/ingestion errors hoặc data bị gộp sai. Cần thống nhất tên OTel **trước** translator, không chỉ nhìn metric cuối rồi “sửa” bằng sum.

### Bài 14 — Hai attribute keys collision

Resource chứa cả `host.name=node-a` và `host_name=node-b`.

**Đáp án:** Với underscore escaping, cả hai có thể thành `host_name`. Một Prometheus series không thể biểu diễn hai nhãn trùng tên khác giá trị. Loại/rename một key theo canonical semantic convention ở source/Collector và test output; không dựa vào behavior ghi đè không được bảo đảm.

### Bài 15 — Delta Sum có thể tính `rate()` trực tiếp?

OTel Delta Sum phát 10, 15, 8 requests trên ba intervals. Prometheus lưu những số ấy như một Counter Cumulative.

**Đáp án:** Đây là **mismatch temporality**. `rate()` có thể coi 15→8 như counter reset và đưa ra giá trị sai. Chọn cumulative temporality ở source hoặc Delta→Cumulative conversion được backend/Collector hỗ trợ, rồi kiểm tra correctness qua restart/batch/OOO.

### Bài 16 — Instrumentation scope có phải Resource?

Một library báo `scope.name="io.opentelemetry.instrumentation.http"` và Resource `service.name="checkout-api"`.

**Đáp án:** Scope định danh library tạo metric; Resource định danh service/process. Theo exporter/config, scope metadata có thể được đưa thành nhãn `otel_scope_name` hoặc info metric, nhưng **không thay thế** `service.name` và `service.instance.id`.

### Bài 17 — Kubernetes enrichment đã tự thêm labels vào Prometheus chưa?

Collector `k8sattributes` thêm `k8s.namespace.name="checkout"` vào Resource. Dashboard lọc `k8s_namespace_name="checkout"` vẫn rỗng.

**Đáp án:** Enrichment và promotion là **hai bước riêng**. Kiểm tra Resource attr thực được enrich chưa, sau đó `resource_constant_labels` (Collector exporter) hoặc `otlp.promote_resource_attributes` (Prometheus receiver). Hoặc query qua `target_info` nếu chưa promote.

### Bài 18 — K8s gateway association dựa trên connection IP

Collector gateway nhận OTLP qua proxy, Pod association chỉ dùng `from: connection` và gán nhầm Pod.

**Đáp án:** Connection có thể là IP của proxy/gateway thay vì Pod gốc. Ưu tiên nguồn nhận dạng đáng tin như `k8s.pod.uid` trong Resource và cấu hình `k8sattributes.pod_association` tương ứng; đồng thời kiểm tra RBAC và topology.

### Bài 19 — Thiếu `target_info` thì business metric có thể còn không?

OTLP payload thiếu cả `service.name` và `service.instance.id`. Prometheus vẫn có một số metric samples.

**Đáp án:** Theo hướng dẫn Prometheus OTLP, không chắc có `target_info` nếu thiếu cả hai identifying attrs. Business metrics có thể còn nhưng thiếu identity. Cần bổ sung service resource identity trước; không kết luận rằng không có `target_info` thì toàn bộ OTLP ingest fail.

### Bài 20 — Tính cardinality classic histogram

Có 40 Pods, 4 methods, 6 statuses, 12 routes, 12 finite buckets và hai series `_sum/_count` cho mỗi tổ hợp.

**Đáp án:**

```text
40 × 4 × 6 × 12 = 11.520 tổ hợp
11.520 × (12 + 2) = 161.280 series
```

Là **mức giả định khi mọi tổ hợp xuất hiện**, không phải số đo thực tế. Thêm raw user IDs/routes có thể tăng mạnh hơn nữa; promotion chỉ làm tăng số series khi tạo thêm tổ hợp label thực tế/series identity mới.

### Bài 21 — Vì sao `k8s.pod.uid` không nên promote lên mọi metric?

Mỗi rollout đổi UID và cùng lúc xuất hàng nghìn metric families.

**Đáp án:** UID biến động liên tục gây series churn/index/WAL và tăng chi phí khi nhân với số metric families. Chỉ dùng khi thực sự cần uniqueness/debug; mặc định ưu tiên service/namespace/cluster ổn định, giữ UID ở Resource metadata có kiểm soát.

### Bài 22 — Sử dụng `target_info` để nhóm theo namespace

Business Counter có `job,instance`, Resource `k8s.namespace.name` chỉ ở `target_info`. Viết PromQL rate theo namespace.

**Đáp án:**

```promql
sum by (k8s_namespace_name) (
  rate(checkout_payment_attempts_total[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

Cần **một RHS info series** per job/instance tại evaluation time; nếu metadata churn hoặc reused instance ID, join có thể lỗi/không khớp.

### Bài 23 — Raw `target_info` join bị many-to-many

`count by(job,instance)(target_info)` trả 2 cho một instance sau deploy.

**Đáp án:** Kiểm tra hai phiên bản Resource metadata cùng tồn tại trong lookback, duplicate ingest hoặc instance identity bị reuse. Chỉnh identity/source và xem `info()` nếu được hỗ trợ/được bật; không dùng `group_left` tùy tiện để chọn ngẫu nhiên một Resource.

### Bài 24 — Trace ID có nên là Prometheus label?

Checkout muốn tìm request chậm bằng cách thêm `trace_id` vào mọi histogram observation.

**Đáp án:** Không. Trace IDs có cardinality rất cao, làm TSDB khó vận hành và có rủi ro lộ dữ liệu. Dùng **exemplars + distributed tracing**, không gắn trace ID vào labels mọi sample.

### Bài 25 — Full OTLP endpoint khác base endpoint

Collector `otlphttp` được cấu hình base URL `http://prometheus:9090/api/v1/otlp/v1/metrics`, exporter lại append `/v1/metrics`.

**Đáp án:** Đã nhầm **base endpoint** với **full metrics endpoint**. Sử dụng `metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics` khi hỗ trợ, hoặc `endpoint: http://prometheus:9090/api/v1/otlp` và để exporter append signal path. Kiểm tra request URL cuối và OTLP/HTTP protobuf.

### Bài 26 — `up=1` với Collector exporter có nghĩa dữ liệu OTel đến đủ?

Prometheus scrape được Collector `/metrics`, nhưng `checkout_payment_attempts_total` không tồn tại.

**Đáp án:** `up=1` chỉ xác nhận lần scrape thành công. Collector có thể chưa nhận OTLP traffic, pipeline filters đã drop metric, metric expiration đã loại series, translator đổi tên hay Resource identity khác selector. Kiểm tra input OTLP, Collector metrics/logs, raw exporter exposition rồi runtime PromQL.

### Bài 27 — Bật cả scrape exporter lẫn native OTLP vào cùng backend

Team bật cả đường A và B cho cùng telemetry để “tăng độ chắc chắn”.

**Đáp án:** Có thể đưa cùng measurements vào TSDB hai lần, tạo hai series với labels khác nhau khiến `sum(rate())` double count, hoặc collision/OOO nếu identity giống. Cần một đường ingest canonical hoặc tách sandbox/test tenant khi shadow migration.

### Bài 28 — Query lỗi sau chuyển chiến lược UTF-8

Recording rule cũ:

```promql
sum(rate(checkout_requests_total[5m]))
```

Sau chuyển NoUTF8EscapingWithSuffixes, metric mới tên `checkout.requests_total`.

**Đáp án:** Rule cũ chọn tên không còn phát sample mới. Trên backend hỗ trợ, cập nhật selector như `{__name__="checkout.requests_total"}` và kiểm tra giá trị trước/sau; đừng cộng old+new khi chúng trùng traffic. Migration phải được rollout có kiểm thử và rollback.

### Bài 29 — Tính tỷ lệ HTTP 5xx từ Histogram count

OTel HTTP request duration Histogram được translate thành classic `http_server_request_duration_seconds_count`, có label `http_response_status_code`. Viết biểu thức tỷ lệ lỗi 5xx.

**Đáp án:**

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count{
    http_response_status_code=~"5.."
  }[5m])
)
/
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Kết quả là ratio 0–1, không tự là percent 0–100. Chỉ hợp lệ nếu metric ghi **mọi HTTP requests cần đo**, có đủ mẫu và không bị HA double count.

### Bài 30 — Vì sao 200 OK không đủ nghiệm thu mapping?

Collector gửi OTLP/HTTP tới Prometheus thành công, nhưng dashboard 5xx rỗng và unit latency có vẻ sai.

**Đáp án:** HTTP success chỉ là một bước trong ingestion path. Cần chứng minh **metric name + unit/type + datapoint labels + Resource identity/promotion + query correctness + cardinality + security** bằng dữ liệu thực. Đọc response query/metadata, so source OTLP, kiểm tra strategy và histogram units, rồi mới đánh dấu PASS.

## 20. Checklist production và tổng kết

### 20.1. Checklist trước khi chấp nhận dữ liệu OTel trong Prometheus

| Hạng mục | Tiêu chí nghiệm thu |
| --- | --- |
| **Chủ sở hữu instrumentation xác định?** | Service/team chịu trách nhiệm metric schema, unit, labels và version |
| Có bảng tên metric nguồn? | OTel name, unit, type/temporality và expected Prometheus name |
| Đường ingest được ghi rõ? | Collector exporter scrape, native OTLP receiver hay remote write |
| Không ingest trùng hai đường? | Canonical path rõ; shadow path tách sandbox/tenant |
| Phiên bản được kiểm chứng? | SDK/semconv, Collector distro, Prometheus/backend và feature gates |
| `translation_strategy` được chọn có chủ đích? | Biết dots→underscores hay UTF-8, có/không suffixes |
| Name normalization có kiểm thử? | Metric names và attribute keys không collisions sau translation |
| Units UCUM được khai báo đúng? | `s`/`ms`/`By`/`1`/`%` và unit suffix phù hợp |
| Không nhầm rename với numeric conversion? | Histogram buckets/sums/values đúng unit |
| Counter semantics đúng? | Sum monotonic và temporality phù hợp cho `rate()` |
| Delta data được xử lý? | Có conversion được hỗ trợ nếu cần, test restart/batch |
| Classic histogram đúng family? | `_bucket/_sum/_count` và `le`/unit chính xác |
| Native histogram được kiểm tra? | Exporter/receiver/scrape/backend hỗ trợ type, query đúng |
| Exemplars có yêu cầu? | Đã test pipeline thực, không suy từ OTel source có |
| Datapoint attrs được bảo toàn? | Method/status/route/result labels đúng tên, value string |
| Attribute key collision được xử lý? | Không có `host.name`/`host_name` cùng output key khác nghĩa |
| Reserved labels được kiểm soát? | `__name__`, `le`, `quantile` và `job/instance` không bị override sai |
| Resource identity đầy đủ? | `service.name`, `service.namespace`, unique `service.instance.id` |
| `job/instance` có đúng không? | Query output và source Resource semantics phù hợp |
| `target_info` có đúng không? | Có labels cần thiết, không có duplicate per job/instance ngoài policy |
| `keep_identifying_resource_attributes` hiểu đúng? | Chỉ giữ thêm attr trên target_info, không nhầm promotion |
| Resource attrs được enrich trước promotion? | OTel SDK/k8sattributes/cloud metadata thực có |
| Promotion allowlist được review? | Chỉ keys cần thiết, không bật all-resource thiếu ngân sách |
| Dùng đúng config cho đường A? | Collector `resource_constant_labels` và exporter strategy |
| Dùng đúng config cho đường B? | Prometheus `otlp.promote_resource_attributes`/`translation_strategy` |
| Đường C được cấu hình theo backend? | Không dùng OTLP config cho remote write backend |
| `resource_to_telemetry_conversion` cũ được rà soát? | Version/feature gate/deprecation được đánh giá |
| `k8sattributes` association tin cậy? | RBAC và Pod UID/connection topology được kiểm chứng |
| `service.namespace` vs `k8s.namespace.name` phân biệt? | Hai nghĩa không bị ép vào một label chung |
| `target_info` join an toàn? | RHS uniqueness, không che missing metadata thành zero |
| `info()` chỉ dùng khi hỗ trợ? | Version/experimental flag và behavior đã test |
| Cardinality có baseline? | Head series, ingestion rate, label churn trước/sau |
| Không có nhãn raw user/trace ID? | Không phát PII/tokens/unique IDs trong series/target_info |
| OTLP endpoint an toàn? | TLS/auth/private network/tenant boundaries, ingest limits |
| Collector scrape endpoint an toàn? | Chỉ mạng được phép, không open public /metrics |
| Query correctness đo bằng dữ liệu thật? | Count/rate/histogram/units/timestamps so source OTLP |
| Grafana units và labels cập nhật? | Panel dùng đúng metric name, unit và actual selectors |
| Alert/recording rules được migration? | Không silently empty sau đổi strategy/labels |
| Không double count old/new series? | Có cutover policy và time overlap riêng |
| Có rollback? | Versioned config, dashboard/rule rollback, ingestion ownership |
| Evidence và sign-off? | NAME/UNIT/RESOURCE/IDENTITY/QUERY/CARDINALITY đều có PASS/FAIL |

### 20.2. Sơ đồ tư duy cuối bài

```text
OTel SDK / instrument
      │
      ├── Metric name ─────────────> translation_strategy ────┐
      ├── Unit + type ─────────────> suffixes/family ──────────┤
      ├── Datapoint attributes ────> Prometheus sample labels ─┤
      ├── Resource attributes ─────> job / instance ───────────┤
      │                             target_info ───────────────┤
      │                             (optional promotion) ─────┤
      └── Instrumentation scope ───> scope metadata/labels ────┤
                                                               ▼
                                                 Prometheus metric series
                                                 name + labels + samples
                                                               │
                                      ┌────────────────────────┼─────────────┐
                                      ▼                        ▼             ▼
                                    PromQL                   Grafana       Rules
                                      │                        │             │
                                      └────── query semantics + unit ────────┘
```

### 20.3. Sáu nguyên tắc cần nhớ

1. **Tên OTel không tự bằng tên Prometheus.** Strategy mặc định thường chuẩn hóa dấu chấm thành gạch dưới và thêm hậu tố đơn vị/kiểu. Prometheus 3.x hỗ trợ UTF-8 không có nghĩa mọi pipeline tự giữ tên gốc.
2. **Unit không chỉ là một chuỗi suffix.** `ms` và `s` có hệ số 1000; histogram conversion phải đổi đúng sum/bucket boundaries. `1` và `%` cũng có scale khác nhau.
3. **Datapoint attributes khác Resource attributes.** Datapoint attrs thường thành series labels; Resource attrs mặc định chủ yếu xuất ở `job/instance/target_info` và chỉ thành labels trên mọi metric khi được **promote**.
4. **Đúng exporter/receiver thì mới đúng option.** Collector `prometheus` exporter dùng `resource_constant_labels`; Prometheus native OTLP receiver dùng `otlp.promote_resource_attributes`. Remote Write backend có cơ chế riêng.
5. **Giữ identity và cardinality ổn định.** Tránh key collisions, Pod UID/request IDs trên mọi series, reused `service.instance.id`, metadata churn và duplicate ingest. Nhãn nhiều hơn không phải lúc nào cũng tốt.
6. **Nghiệm thu bằng dữ liệu end-to-end.** Đối chiếu source OTLP name/unit/type/Resource với exporter/receiver output, Prometheus TSDB, PromQL/Grafana và rule correctness; một HTTP 2xx hoặc `up=1` không chứng minh toàn bộ ánh xạ đúng.

### 20.4. Khi nào nên promote, khi nào nên join?

**Promote có chọn lọc** khi thuộc tính (ví dụ `k8s.cluster.name`, `k8s.namespace.name`, `deployment.environment.name`) xuất hiện trong hầu hết các query/alert, có giá trị tương đối ổn định và ngân sách series cho phép. **Giữ trong `target_info` và join** khi metadata ít dùng, không muốn gắn thêm nhãn vào tất cả business metrics và query path có thể chấp nhận join complexity/churn.

Cả hai cách phải dựa trên Resource identity đầy đủ. Nếu nguồn không có `service.instance.id` đúng, hoặc keys normalize trùng nhau, không có PromQL query nào có thể tái tạo hoàn toàn thông tin đã mất.

### Tài liệu tham khảo chính thức

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP receiver, `job/instance`, `target_info`, Resource promotion, UTF-8, query-time join và Delta temporality.
- [Prometheus — Configuration reference: otlp](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `translation_strategy`, `promote_resource_attributes`, `promote_all_resource_attributes`, `ignore_resource_attributes`, `keep_identifying_resource_attributes`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric naming, units, labels và cardinality guidelines.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, UTF-8 metric names, sample time/lookback.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on/ignoring/group_left`, aggregation và many-to-one constraints.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `info` và các phiên bản experimental.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query, series/labels, metadata, status và kiểm tra dữ liệu đã ingest.
- [OpenTelemetry — Prometheus and OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): chuyển metric types, labels, scope metadata, name/unit suffixes.
- [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): ResourceMetrics, ScopeMetrics, datapoints, Gauge/Sum/Histogram, temporality.
- [OpenTelemetry — Semantic conventions for metrics](https://opentelemetry.io/docs/specs/semconv/general/metrics/): đặt tên, UCUM units, conventions và instrument semantics.
- [OpenTelemetry — Metrics SDK Prometheus exporter](https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/prometheus/): exporter contract, translation strategy, scope/target info và content negotiation.
- [OTel Collector contrib — Prometheus exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): `resource_constant_labels`, strategy, deprecations, metric expiration, native histograms.
- [OTel Collector contrib — Prometheus translation](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/pkg/translator/prometheus/README.md): quy tắc name/attribute sanitization, unit/type suffixes và examples.
- [OTel Collector contrib — Prometheus Remote Write exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): trường hợp gửi Remote Write và các lựa chọn riêng.
- [OTel Collector contrib — Kubernetes Attributes processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/k8sattributesprocessor): Kubernetes metadata association/extraction và RBAC.
- [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receivers/processors/exporters/pipelines và cấu trúc config.
