# Kiểm chứng danh tính chuỗi, số liệu và exemplar sau khi liên thông

## Mục tiêu bài học

Ứng dụng `checkout` xuất metrics bằng OpenTelemetry SDK. Dữ liệu đi qua OpenTelemetry Collector và được lưu trong Prometheus, rồi Grafana dùng PromQL để theo dõi lỗi và độ trễ. Sau khi “kết nối thành công”, dashboard vẫn có thể **sai mà không báo lỗi**:

- Hai Pods khác nhau bị gộp vào cùng một time series vì cùng `service.instance.id`.
- Tên `http.server.request.duration` được dịch thành tên Prometheus khác dự kiến, khiến query `_bucket` trả rỗng.
- Counter vốn xuất theo **delta temporality** bị nhìn như Counter cumulative, dẫn tới `rate()` và số requests sai.
- Histogram có tổng số mẫu đúng nhưng ranh giới bucket, đơn vị hoặc nhãn `le` sai, làm p95 sai.
- Grafana hiện biểu đồ metrics nhưng không có **exemplar**; hoặc exemplar có `trace_id` nhưng trace backend không tìm được trace đó.

Bài học thuộc chương **OpenTelemetry** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Trong mạch vận hành Prometheus từ time-series, scrape/discovery/relabeling đến PromQL, rules, TSDB và Grafana, chủ đề này đặt ra một bước bắt buộc khi tích hợp hệ thống: **chứng minh dữ liệu vẫn giữ đúng ý nghĩa sau mọi phép chuyển đổi**.

Đến cuối bài, bạn có thể:

1. Vẽ ba đường vận chuyển phổ biến: **OTLP/HTTP trực tiếp vào Prometheus**, **Collector Prometheus exporter để Prometheus scrape**, và **Collector Prometheus remote write exporter**.
2. Phân biệt identity theo OpenTelemetry (Resource, Scope, metric name/type/unit/temporality, data-point Attributes) với identity theo Prometheus (metric name + toàn bộ label set).
3. Tạo **golden dataset** và bảng đối chiếu trước/sau theo các cột: origin, service/instance, metric family, labels, timestamp, value, type, unit, exemplar.
4. Kiểm tra mapping `service.name`/`service.namespace`/`service.instance.id` sang `job`/`instance`, `target_info` và labels được promote.
5. Giải thích vì sao `OTEL_EXPORTER_OTLP_ENDPOINT` và `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` có **quy tắc nối path khác nhau**.
6. Kiểm tra tên metric khi bật translation strategy có/không escaping, unit suffix và `_total`; nhận diện collisions hoặc queries cũ cần migration.
7. Kiểm tra Counter monotonic vs non-monotonic, delta vs cumulative, start timestamps, resets, duplicate writers và out-of-order ingestion.
8. Đối chiếu Gauge, classic histogram buckets, sum/count, quantile và native histogram/exponential histogram theo đúng giao thức.
9. Phân biệt **exemplar metric metadata** với **trace data**; kiểm tra `trace_id`, `span_id`, thời gian và series labels qua Prometheus API.
10. Kiểm tra khả năng xem exemplar từ Grafana tới Tempo/Jaeger hoặc trace backend khác, với bằng chứng truy vấn trace thành công.
11. Thiết kế canary tests, troubleshooting, rollout và cảnh báo để phát hiện **đúng transport nhưng sai dữ liệu**.
12. Thực hành tối thiểu một đường dữ liệu liên thông, ghi kết quả kiểm chứng, làm 20 bài tập có lời giải.

> **Phạm vi và phiên bản:** Semantics trong bài dựa trên tài liệu Prometheus, OpenTelemetry specification và Collector components đang được công bố. Component names như `otlp_http`/`otlphttp` hay `prometheus_remote_write`/`prometheusremotewrite`, translation strategy, exemplar support và feature flags **có thể khác theo release**. Mọi cấu hình cần được so với binary thực bằng `--version`, `--help`, `validate` hoặc công cụ equivalent. Các giá trị metrics và URLs trong bài chỉ là **dữ liệu lab minh họa**, không phải số liệu của một hệ thống đang chạy.

## 1. “Liên thông thành công” phải có ba tầng bằng chứng

### 1.1. Có dữ liệu không đồng nghĩa dữ liệu đúng

Một HTTP 200 từ OTLP receiver chỉ cho biết request được xử lý ở mức protocol/HTTP tương ứng; nó **không chứng minh**:

- Tất cả data points trong batch đã được nhận, không có partial success/rejections.
- Labels/resource identities vẫn đúng sau conversion.
- Counter giữ đúng temporality và số liệu.
- Histogram được lưu với đầy đủ bucket/count/sum.
- Exemplars còn tồn tại và trace được query ở tracing backend.
- Grafana đang dùng đúng datasource, time range và query.

Do đó một lần kiểm chứng phải gồm **transport success**, **metric semantics** và **trace/exemplar usability**.

### 1.2. Ma trận chấp nhận ba lớp

| Lớp | Câu hỏi kiểm chứng | Bằng chứng phải có |
|---|---|---|
| A — Transport | Exporter có gửi, receiver có nhận và lưu samples? | Logs/success-vs-failed counters, receiver query, không có rejected data points |
| B — Series & numbers | Tên, labels, units, timestamps, sample values và metric types còn đúng? | Golden expected vs PromQL/API snapshot, tolerance và label diff |
| C — Exemplars & traces | Exemplar còn gắn đúng series và trace ID có tra cứu được? | `/api/v1/query_exemplars` hoặc backend equivalent; Grafana exemplar→trace link mở trace |

**Không được ký nghiệm thu** nếu chỉ đạt lớp A. Nếu sản phẩm không cần exemplars, hãy ghi lớp C là **NOT_APPLICABLE có căn cứ**, không báo PASS giả.

### 1.3. Luồng dữ liệu tổng quát

```mermaid
flowchart LR
  A["OTel SDK: Resource + Scope + Measurements"] --> B["OTLP metrics"]
  B --> C{"Ingestion route"}
  C -->|HTTP push| D["Prometheus OTLP receiver"]
  C -->|Collector| E["OpenTelemetry Collector"]
  E -->|OTLP HTTP| D
  E -->|Prometheus exporter /metrics| F["Prometheus scrape"]
  E -->|Prometheus remote write| G["Remote-write receiver"]
  D --> H["Prometheus TSDB"]
  F --> H
  G --> I["Remote TSDB"]
  H --> J["PromQL / exemplar API"]
  I --> J
  J --> K["Grafana: panels + exemplar links"]
  B --> L["Trace pipeline riêng"]
  L --> M["Tempo / Jaeger / tracing backend"]
  K --> M
```

Một **Collector deployment không tự động giữ mọi thuộc tính**: receiver, processors, exporters, protocol translation và receiver config đều có thể thay đổi metric name/labels, temporality và exemplar support.

### 1.4. Một source of truth cho từng phép đo

Để so, tạo một workload canary có **đồng hồ và danh tính đo rõ ràng**:

```text
service.name          = checkout
service.namespace     = web
service.instance.id   = checkout-0
deployment.environment.name = staging
k8s.cluster.name      = lab-eu
k8s.pod.name          = checkout-0

metric OTel Counter:
  demo.requests           unit=1, monotonic cumulative
  datapoint attributes    route=/checkout, status=success

metric OTel Gauge:
  demo.queue.depth        unit=1

metric OTel Histogram:
  demo.request.duration   unit=s, explicit bucket boundaries
```

Mục tiêu so sánh là **ý nghĩa**:

- Một logical instance `checkout-0` phát Counter riêng.
- Counter tích lũy tăng, reset hợp lệ khi process khởi động lại.
- Queue depth là Gauge, không được dùng `rate` mặc định để tính “số request/s”.
- Histogram count/sum/buckets mô tả đúng số observations; exemplar được gắn vào một observation có trace context nếu SDK và exporter hỗ trợ.

Không coi ví dụ tên cuối cùng `demo_requests_total` là điều chắc chắn nếu translation strategy/cấu hình chưa được xác nhận.

### 1.5. Bảng “đúng tại từng tầng”

```text
OTel SDK    : Resource + Scope + metric name + instrument + datapoint attributes
Collector   : Resource/Scope có thể bị processor chỉnh; conversions có thể đổi temporality
Prometheus  : __name__ + labels cuối cùng xác định series; storage timestamp/value
Grafana     : Query expression + datasource/time range + exemplar/trace link config
```

Một lỗi ở **tầng đầu** có thể lan đến dashboard dù receiver khỏe. Kinh nghiệm vận hành tốt là giữ **manifest identity và golden values** tại điểm gần source, sau đó so lần lượt sau mỗi hop.

## 2. Danh tính chuỗi: OTel Resource/Scope khác Prometheus label set

### 2.1. Danh tính metric ở OpenTelemetry

Theo OTel Metrics Data Model, một metric stream gắn với:

1. **Resource attributes** của nguồn (process/pod/service/cluster).
2. **Instrumentation Scope** (library/module name, version, có thể schema).
3. **Metric name** và đặc tính định danh như kiểu điểm, đơn vị và intrinsic properties (monotonic/temporality).
4. **Data point attributes** — chia stream thành các series logic riêng.

`Description` không phải thuộc tính định danh; dù vậy thay description vẫn có thể ảnh hưởng metadata/help khi translation.

### 2.2. Danh tính ở Prometheus

Trong Prometheus, time series được phân biệt bằng:

```text
__name__ = "demo_requests_total"
job      = "web/checkout"
instance = "checkout-0"
route    = "/checkout"
status   = "success"
```

Mọi nhãn và tên metric tạo thành **một identity**. Đổi `instance` hay `route` là một series mới; hai nguồn khác nhau bị biến thành cùng label set có thể gây duplicate/out-of-order hoặc Counter reset giả.

**Prometheus không dùng OTel Scope/Resource như các cấu trúc identity riêng trong dữ liệu TSDB truyền thống.** Translation phải map các yếu tố cần phân biệt sang tên/labels/metadata có thể query.

### 2.3. Bảng ánh xạ nguồn → đích

| OTel field | Ví dụ | Prometheus mapping thường gặp | Rủi ro |
|---|---|---|---|
| Resource `service.name` | checkout | `job`, có thể cùng `service.namespace` | Hai services cùng tên ở namespace khác bị nhập chung |
| Resource `service.namespace` | web | `job="web/checkout"` | Nếu bỏ namespace, gây collision |
| Resource `service.instance.id` | checkout-0 | `instance="checkout-0"` | Hai Pods dùng chung instance ID → double writer |
| Resource `k8s.cluster.name` | lab-eu | `target_info.k8s_cluster_name` hoặc promoted label | Query tưởng có label trên series thô trong khi chỉ có info |
| Resource `k8s.pod.name` | checkout-0 | `target_info.k8s_pod_name` hoặc promoted label | Pod name churn; cao cardinality nếu promote không chọn lọc |
| Scope `name`/`version` | otel.demo/1.0 | `otel_scope_name`/metadata tùy exporter | Bỏ Scope có thể nhập hai instruments trùng tên |
| Metric `demo.requests` | Counter | `demo_requests_total` (default translation có suffix) | Wrong naming strategy, metric name collisions |
| DP attribute `route` | /checkout | `route="/checkout"` | Nếu gắn raw URL hay request_id → cardinality tăng |
| DP attribute `status` | success | `status="success"` | Drop label có thể gộp successes/errors |

Đây là **mapping ví dụ**, không phải công thức bất biến mọi Collector phiên bản. Phải đọc **seriesLabels thật** từ Prometheus.

### 2.4. Resource attributes không tự thành label trên mọi metric

Trong **Prometheus OTLP receiver**, mặc định resource attrs không được promote toàn bộ thành metric labels; những attributes không được promote có thể được thể hiện trong metric `target_info`. Với OTel Resource đủ thông tin, Prometheus dùng:

```text
service.name        = checkout
service.namespace   = web
service.instance.id = checkout-0

→ job="web/checkout", instance="checkout-0"
```

Nhãn `k8s.cluster.name` có thể được giữ trên `target_info` dưới tên `k8s_cluster_name`, nhưng query `demo_requests_total{k8s_cluster_name="lab-eu"}` **có thể rỗng** nếu chưa promote resource attribute đó.

### 2.5. `target_info` là metric metadata, không phải một request Counter

Ví dụ Prometheus:

```text
target_info{
  job="web/checkout",
  instance="checkout-0",
  k8s_cluster_name="lab-eu",
  k8s_pod_name="checkout-0",
  deployment_environment_name="staging"
} 1
```

Nó mô tả Resource; giá trị `1` không phải lượng requests. Khi kiểm chứng, phải phân biệt:

- `target_info` có đúng labels không?
- Metric datapoint (Counter/Gauge/histogram) đã có `job`/`instance` để join không?
- Có đúng **một `target_info` hợp lệ cho mỗi cặp `job`/`instance`** ở thời điểm query không?
- Có bị stale/overlap thông tin cũ khi resource attrs đổi không?

### 2.6. Scope có thể là một phần identity bị mất khi chuyển đổi

Giả sử:

```text
Scope A: payments.sdk@1.0 → metric cache.misses (route=/checkout)
Scope B: gateway.sdk@2.0  → metric cache.misses (route=/checkout)
```

Nếu Collector exporter bỏ Scope labels và cả hai được dịch thành cùng `cache_misses_total` với cùng job/instance/route, **hai streams trước đây khác identity có thể va chạm**.

Tài liệu Collector Prometheus exporter mô tả `without_scope_info`. Chỉ bật khi team đã **chứng minh metric names unique** hoặc khác identity được duy trì bằng cơ chế khác; không làm để giảm nhãn một cách tùy tiện.

### 2.7. Quy tắc single-writer

OpenTelemetry metrics specification yêu cầu mỗi metric stream có **một logical writer**. Hai Pods cùng `service.instance.id="checkout"` và cùng DP attrs có thể bị map thành **một** Prometheus identity, dẫn đến số liệu giật hoặc out-of-order.

Phân biệt:

- **Hai ứng dụng instances:** cần `instance`/Resource identity khác nhau.
- **Hai Collector replicas forward cùng dữ liệu:** không được bơm duplicate writes vào receiver trừ khi có HA/dedup architecture rõ.
- **Hai Prometheus HA scrape cùng endpoints:** backend HA labels/replica/query dedup, không chỉ xóa `replica`.

Đừng xem `out_of_order_time_window` là một dạng HA dedup: nó cho phép một tập out-of-order samples được chấp nhận trong cửa sổ, **không tự xác định nguồn nào là đúng**.

## 3. Lập “golden dataset” trước khi tích hợp

### 3.1. Tại sao cần dữ liệu biết trước?

Nếu chỉ xem dashboard đang chạy production, không có ground truth để biết Counter 1000 là **đúng hay nhân đôi**. Với một canary tạo lưu lượng có kiểm soát, ta biết số events, thời gian, label set và trace context cần nhận.

Golden dataset là một bảng bất biến cho **một khoảng kiểm thử** và **một phiên bản instrumentation/translation**. Nó không cần lưu dữ liệu nhạy cảm; dùng values nhân tạo, trace test IDs và services trong lab.

### 3.2. Bộ dữ liệu minh họa

Với đúng một instance `checkout-0`, Counter cumulative:

| Thời điểm UTC | OTel metric | DP labels | Giá trị | Ghi chú |
|---|---|---|---:|---|
| 10:00:00 | `demo.requests` | route=/checkout, status=success | 100 | Monotonic Sum cumulative |
| 10:01:00 | `demo.requests` | route=/checkout, status=success | 160 | +60 events trong 60s |
| 10:02:00 | `demo.requests` | route=/checkout, status=success | 220 | +60 events tiếp |
| 10:00:00 | `demo.queue.depth` | queue=payments | 12 | Gauge, dimensionless |
| 10:01:00 | `demo.queue.depth` | queue=payments | 9 | Gauge giảm 3 |
| 10:02:00 | `demo.queue.depth` | queue=payments | 15 | Gauge tăng 6 |

Các thời điểm là **giả định minh họa**, không phải timestamps hiện tại. OTel points thực mang timestamp nanoseconds, còn Prometheus API thường biểu diễn Unix seconds (float) hoặc milliseconds trong format lưu/giao thức.

### 3.3. Histogram golden sample

Trong cùng một điểm histogram cumulative có 100 observations với **OTel per-bucket counts**:

```text
OTel explicit bounds (seconds): [0.1, 0.3]
OTel bucket_counts:              [40, 50, 10]
                                  ≤0.1  (0.1,0.3]  >0.3
count:                           100
sum:                             17.3 seconds
```

Nếu dịch thành **classic Prometheus histogram**, kết quả kỳ vọng:

```text
demo_request_duration_seconds_bucket{le="0.1"}   40
demo_request_duration_seconds_bucket{le="0.3"}   90
demo_request_duration_seconds_bucket{le="+Inf"} 100
demo_request_duration_seconds_count             100
demo_request_duration_seconds_sum               17.3
```

**Lưu ý quan trọng:** OTel bucket counts là **per-bucket**, còn classic Prometheus `_bucket` là **cumulative upper bounds**. Vì vậy 40, 50, 10 chuyển thành 40, 90, 100; không chuyển thành 40, 50, 10 hay cộng 40+90+100 để làm histogram count.

Đây là một ví dụ số liệu **ở cùng thời điểm/cùng bộ labels**; trong thực tế Prometheus có nhiều series với labels `le` và timestamps tương ứng.

### 3.4. Exemplar golden sample

Một latency measurement `0.27s` trong histogram có context sampled span:

```text
exemplar.value:       0.27
exemplar.time:        10:01:24 UTC (mốc test)
exemplar.trace_id:    4d2f8a2f34b83fc4fb8b39fbb2a58242
exemplar.span_id:     7bc91ae32f0d987a
exemplar.metric:      demo.request.duration (cùng resource + attrs)
exemplar.bucket:      ≤0.3s nếu classic histogram tương ứng
```

Nếu đường đi hỗ trợ exemplar, kỳ vọng nó gắn với **series histogram tương ứng**, còn trace backend phải có **trace cùng ID** và chứa span có thể xem. **Không phải mọi measurement đều tạo exemplar**: SDK có sampling filter/reservoir, và exporter có thể giới hạn số exemplars.

### 3.5. Contract kiểm chứng theo từng trường

| Field | Invariant mong đợi | Phương pháp |
|---|---|---|
| Source identity | `web/checkout` + `checkout-0`, không nhầm pod khác | Prometheus `/api/v1/series` + `target_info` |
| DP labels | route/status giữ ý nghĩa và các allowed values | Exact set diff theo series labels |
| Metric name | Theo translation policy đã chốt | `/api/v1/label/__name__/values` và instant query |
| Counter | Giá trị tích lũy 100→160→220 hoặc conversion đã được duyệt | Raw samples / range query / `increase`/`rate` |
| Gauge | 12→9→15 đúng timestamp | Raw query range, không mặc định `rate` |
| Histogram | `_count=100`, `_sum=17.3`, buckets 40/90/100 | Query family theo `le` và metadata |
| Unit | Histogram là seconds; không nhân/chiết đơn vị hai lần | Unit contract + sample values |
| Exemplars | Sample value, time, trace/span ID đúng series | `/api/v1/query_exemplars` hoặc backend API |
| Trace link | Query trace ID ở tracing backend thành công | Grafana Explore link hoặc trace backend API |
| Data completeness | Các points mong đợi đều có mặt, không duplicate | Timestamp/value multiset diff |

### 3.6. Dùng hai bảng: trước và sau

**Bảng A — OTLP trước Collector transformations**:

```text
resource_id | scope | otel_name | type | temporality | unit |
datapoint_labels | start_time | point_time | value | exemplar_ids
```

**Bảng B — Prometheus sau ingestion**:

```text
__name__ | final_labels | sample_timestamp | sample_value |
metadata_type | exemplar_seriesLabels | exemplar_labels | exemplar_timestamp
```

So **có giải thích**: OTel `demo.requests` và Prometheus `demo_requests_total` là mapping tên được công nhận; việc khớp số liệu/labels vẫn cần test. Không yêu cầu hai định dạng có chuỗi tên y hệt nhau nếu translation được thiết kế đổi tên.

### 3.7. Độ trễ, precision và tolerance

Các giới hạn hợp lý trong test:

- OTel timestamp có độ phân giải **nanosecond**, Prometheus samples thường được biểu diễn tới **millisecond** trong nhiều đường nhập/xuất. So timestamp với tolerance theo resolution/transport có căn cứ; không so string representations.
- Counter/Gauge số nguyên dùng **so sánh exact** khi không có aggregation/resampling. Float và histogram sum dùng tolerance nhỏ, nêu rõ do floating-point rounding.
- `rate`/`increase` trong PromQL có **extrapolation** theo window và missing samples; không bắt buộc bằng exact raw difference ở các điểm biên cửa sổ.
- Collector batch/export interval và delay giữa source/receiver làm samples tới trễ. So sau một **settle window** đã đo, không query ngay sau một measurement rồi kết luận data loss.

## 4. Ba đường liên thông và nơi nên lấy bằng chứng

### 4.1. Đường A — SDK OTLP/HTTP trực tiếp vào Prometheus

```text
OTel SDK
  │ OTLP HTTP/protobuf POST /api/v1/otlp/v1/metrics
  ▼
Prometheus OTLP receiver
  │ translate name/resource/temporality
  ▼
Prometheus TSDB → PromQL / exemplar API
```

Ưu: ít hops, ít nơi transform. Nhược: SDK phải tới được Prometheus receiver, cần bảo vệ endpoint nhận push và kiểm tra khả năng retry/backpressure; không có Collector để quản lý common policy. Prometheus hỗ trợ **OTLP metrics ingestion**, không phải một OTLP traces backend.

### 4.2. Đường B — SDK → Collector Prometheus exporter → Prometheus scrape

```text
SDK → Collector OTLP receiver
             │ processors
             ▼
      Prometheus exporter
        GET /metrics (pull)
             │
             ▼
         Prometheus scrape
```

Ưu: phù hợp mô hình pull của Prometheus, dễ dùng scrape targets/discovery. Cần kiểm tra collector exporter:

- `endpoint` đang listen ở đâu, ví dụ `:8889`.
- `enable_open_metrics` để xuất exemplars (theo tài liệu exporter hiện hành).
- Mapping `job`/`instance`/`target_info` và Scope labels.
- Classic histogram vs native histogram exposition support.
- `metric_expiration`/`send_timestamps` và tác động khi source ngừng gửi.

Lưu ý Collector exporter có thể tập hợp metrics **từ nhiều resources** vào một endpoint `/metrics`: Prometheus scrape target `instance=collector:8889` **không thể thay thế** Resource `service.instance.id` nếu bạn không map identity chính xác.

### 4.3. Đường C — SDK → Collector → Prometheus Remote Write

```text
SDK → OTLP → Collector
                   │
                   ▼
         prometheus_remote_write exporter
                   │
                   ▼
           Remote Write receiver
                   │
                   ▼
           Backend storage/query
```

Ưu: Collector có retry/queue/batching policies và dễ fan-out đến remote-compatible backends. Cần kiểm tra:

- Receiver có **bật remote-write endpoint** và protocol tương thích.
- Resource promotion/translation/exemplar support của exporter phiên bản cụ thể.
- Counter temporality, histograms/native histogram support và formats.
- Partial rejects, queue/WAL, duplicated requests và out-of-order.

`/api/v1/write` (remote write) **khác** `/api/v1/otlp/v1/metrics` (OTLP HTTP) về payload/schema. Không POST OTLP JSON/protobuf trực tiếp vào remote-write endpoint rồi coi hai API tương đương.

### 4.4. Bảng so sánh theo yêu cầu kiểm chứng

| Yêu cầu | OTLP vào Prometheus | Collector Prom exporter | Collector Remote Write |
|---|---|---|---|
| Giao thức tới Prometheus | OTLP/HTTP | HTTP Prometheus/OpenMetrics scrape | Prometheus Remote Write |
| Ai chủ động gửi? | SDK/Collector push | Prometheus pull | Collector push |
| Nơi đổi metric names | Prometheus OTLP receiver | Collector exporter + scrape | Collector remote write translator |
| Nơi map Resource | Prometheus OTLP receiver | Collector exporter, `target_info`/labels | Collector remote-write exporter |
| Exemplars | Theo OTLP receiver/TSDB support | Cần exporter/format hỗ trợ, thường `enable_open_metrics` | Theo exporter/protocol/backend version |
| Debug transport | HTTP OTLP response + server logs | Targets `up`/lastError | Exporter queue/retry + receiver |
| Rủi ro identity | `job`/`instance` thiếu, resource collision | Một exporter chứa nhiều resources | Multi-writer/HA labels, dropped identity |

**Không chọn đường liên thông chỉ vì “đã có metrics”.** Chọn theo yêu cầu về identity, data types, exemplars, SLO latency, authentication và backend compatibility.

## 5. OTLP/HTTP trực tiếp: URL, receiver và cấu hình có thể kiểm tra

### 5.1. Bật OTLP metrics receiver trên Prometheus

Theo hướng dẫn chính thức Prometheus, OTLP HTTP receiver **tắt mặc định**; cần bật:

```bash
# Lab only; production cần auth/TLS/network controls bên ngoài.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=:9090 \
  --web.enable-otlp-receiver
```

Endpoint được công bố:

```text
POST http://prometheus:9090/api/v1/otlp/v1/metrics
Content-Type: application/x-protobuf
Body: OTLP ExportMetricsServiceRequest protobuf
```

Không chạy thử `curl -X POST -d 'hello'` rồi kết luận server lỗi khi trả 400: body không phải OTLP protobuf hợp lệ. Dùng SDK/Collector đã được cấu hình đúng, hoặc một test OTLP producer được kiểm chứng.

### 5.2. Quy tắc URL rất dễ cấu hình sai

Theo **OTLP Exporter specification**, hai biến môi trường không giống nhau:

```bash
# A: Biến base URL chung, SDK tự thêm /v1/metrics.
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus:9090/api/v1/otlp

# Kết quả metrics URL:
# http://prometheus:9090/api/v1/otlp/v1/metrics
```

Hoặc:

```bash
# B: Biến endpoint RIÊNG metrics phải là FULL URL,
# SDK KHÔNG tự append /v1/metrics theo OTLP spec.
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp/v1/metrics
```

**Lưu ý đối chiếu tài liệu:** Một số guide cũ/SDK examples đặt `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` bằng base URL và dựa vào behavior của SDK; **quy tắc chuẩn hiện hành** cho biến signal-specific là **dùng nguyên URL**, còn chỉ biến chung `OTEL_EXPORTER_OTLP_ENDPOINT` mới nối `/v1/metrics`. Cần xác minh implementation/version thực; nếu gửi tới `/api/v1/otlp` và bị 404, đây là một nghi vấn đầu tiên.

### 5.3. Không dùng gRPC vào HTTP receiver

OTLP/gRPC thường dùng port 4317 trên Collector; OTLP/HTTP thường dùng 4318 trên Collector, nhưng **Prometheus built-in OTLP endpoint là HTTP path trên web listener của Prometheus**. Nếu SDK mặc định gRPC mà bạn chỉ trỏ `http://prometheus:9090/api/v1/otlp/v1/metrics`, connection/protocol sẽ thất bại.

Nhất quán:

```text
Exporter protocol = http/protobuf
Receiver listener = HTTP web port của Prometheus
Receiver path     = /api/v1/otlp/v1/metrics
Auth/security     = ingress/proxy/TLS theo thiết kế
```

### 5.4. Cấu hình server cho resource attributes

Một phần `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

otlp:
  # Giữ chiến lược dịch tên mặc định có suffix trong bài lab:
  translation_strategy: UnderscoreEscapingWithSuffixes
  promote_resource_attributes:
    - k8s.cluster.name
    - deployment.environment.name
  keep_identifying_resource_attributes: true
```

Các điểm phải nhớ:

- Đây là cấu hình **OTLP receiver trong Prometheus**, không phải Collector `processors`.
- `promote_resource_attributes` thêm các resource attributes được chọn lên mỗi metric series, **có thể tăng cardinality** và tạo identity mới.
- `keep_identifying_resource_attributes` giúp giữ các identifying resource attrs trên `target_info` ngoài mapping `job`/`instance`, phục vụ audit; phải kiểm tra behavior/version.
- Không promote toàn bộ resources trong production chỉ để query tiện: `container.id`, `process.pid`, `pod.uid` có thể churn cao.
- `translation_strategy` quyết định metric/label naming; đổi giá trị là **thay đổi schema/identity**, cần migration tests.

### 5.5. Cửa sổ out-of-order ingestion

OTel Collector có thể batch/retry, hai replicas có thể đưa samples tới Prometheus theo thứ tự không hoàn hảo. Prometheus guide có ví dụ:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

Điều này có thể cho phép ingest **một số samples tới muộn**, nhưng:

- Không tự sửa hai logical writers gửi vào cùng series.
- Không bảo đảm mọi duplicate timestamp sẽ được nhận.
- Không ngăn Counter delta bị cộng/trừ sai khi có replay/duplicate.
- Không sửa timestamps ở tương lai quá xa hoặc cấu hình receiver không tương thích.
- Tăng tài nguyên/complexity; production phải đánh giá window bằng latency thực tế.

### 5.6. Dùng OTLP receiver không có nghĩa Prometheus lưu traces

Prometheus receiver ở đây nhận **OTLP Metrics**, không phải `/v1/traces` hay `/v1/logs`. Để người dùng bấm exemplar sang trace, SDK/Collector cần một **traces pipeline riêng** tới Tempo, Jaeger hoặc backend tương thích.

```text
Metrics: SDK → Prometheus OTLP receiver → TSDB/exemplars
Traces : SDK → Collector/trace receiver → Tempo/Jaeger
                                         ▲
                         exemplar.trace_id lookup
```

Chỉ có `trace_id` trên exemplar nhưng **không gửi trace đến tracing backend** thì click link vẫn thất bại.

## 6. Collector trung gian: giữ nguyên hay biến đổi dữ liệu?

### 6.1. Collector không chỉ là một “ống dẫn”

Collector có **receivers → processors → exporters**, được gắn vào `service.pipelines`. Một pipeline metrics có thể thêm resource attrs, bỏ labels, đổi metric names, batch, filter hoặc convert temporality.

```mermaid
flowchart LR
  A["SDK OTLP"] --> B["Collector otlp receiver"]
  B --> C["memory_limiter / resource / transform / batch"]
  C --> D["OTLP HTTP exporter"]
  C --> E["Prometheus exporter"]
  C --> F["Prometheus remote write exporter"]
  D --> G["Prometheus OTLP receiver"]
  E --> H["Prometheus scrape"]
  F --> I["Remote write receiver"]
```

**Nếu có nhiều exporters trên cùng pipeline**, đừng mặc định cả ba nhận/giữ dữ liệu giống nhau: mỗi exporter có rules/protocol translation riêng.

### 6.2. Pipeline OTLP → OTLP HTTP Prometheus

Một ví dụ Collector mới, dùng tên component hiện hành `otlp_http`:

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

exporters:
  otlp_http/prometheus:
    endpoint: http://prometheus-lab:9090/api/v1/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/prometheus]
```

OTLP HTTP exporter dùng **base endpoint** rồi nối `/v1/metrics` theo contract của component, nên đích cuối là `http://prometheus-lab:9090/api/v1/otlp/v1/metrics`. Nếu dùng `metrics_endpoint` **full URL** thay vì `endpoint`, phải kiểm tra semantics của Collector version.

**Phiên bản:** một số bản Collector dùng tên `otlphttp` thay vì `otlp_http`. Theo README mới, `otlphttp` là alias cũ đã deprecated. Bản distro của bạn phải bao gồm component được dùng; chạy validate/config dry-run trong môi trường phù hợp trước khi triển khai.

### 6.3. Processor thêm Resource và tác động danh tính

Ví dụ resource processor:

```yaml
processors:
  resource/lab:
    attributes:
      - key: k8s.cluster.name
        value: lab-eu
        action: upsert
```

Nếu mọi metrics trong Collector đều đến từ **một** cluster lab-eu, rule này có thể hợp lý. Nhưng nếu Collector nhận từ nhiều clusters, nó sẽ gán sai nguồn cho mọi series, khiến Prometheus label `k8s_cluster_name` và query cross-cluster bị sai.

**Quy tắc:** chỉ bổ sung Resource khi pipeline có đủ **ngữ cảnh đáng tin của từng nguồn**. Không dùng một `upsert k8s.cluster.name` toàn cục trên shared Collector đa-cluster trừ khi logic đã phân tuyến.

### 6.4. Processor có thể xóa “key join”

Ví dụ pipeline vô tình bỏ `service.instance.id`:

```text
SDK Resource:
  service.name=checkout
  service.namespace=web
  service.instance.id=checkout-0

Collector Resource processor:
  DELETE service.instance.id

Prometheus:
  job="web/checkout"
  instance="" hoặc absent/khác theo exporter
```

Nếu Collector đồng thời nhận `checkout-1`, hai resources có thể trở thành **không phân biệt** ở backend; Counter values của hai processes có thể va chạm. Không nên xóa identifying Resource mà không tạo khóa thay thế đủ unique.

### 6.5. Đừng đổi `service.instance.id` theo mỗi batch

`service.instance.id` cần xác định **nguồn logic**. OTel guide gợi ý tạo ID riêng khi khởi động instance; nếu đổi ngẫu nhiên **mỗi export interval** hoặc mỗi Collector hop, một process sẽ tạo rất nhiều time series mới và phép `rate` khó ổn định.

Mô hình:

```text
instance start / restart → identity thích hợp cho nguồn mới
1 metric export interval → không đổi instance id
1 batch / 1 HTTP request → không đổi instance id
```

Khi chọn Pod name/UID hay UUID, hãy xét yêu cầu single-writer, churn và cách receiver dedup. Không gắn `request_id`, `trace_id` hoặc `span_id` làm label trên **mọi metric sample** để tạo uniqueness — các ID đó thuộc ngữ cảnh exemplar/trace, không phải primary time-series identity.

### 6.6. Batching thay đổi arrival time, không được đổi thời điểm đo tùy tiện

Collector `batch` gom datapoints để giảm request count. Nếu measurements xảy ra lúc 10:00:00 nhưng request tới Prometheus 10:00:30, receiver nên lưu **sample timestamp thích hợp của OTLP point** theo semantics/flags, không tự coi timestamp vận chuyển là thời gian phát sự kiện trong mọi trường hợp.

Khi kiểm chứng:

- So `TimeUnixNano` của OTLP point với sample timestamp trên Prometheus.
- Ghi `StartTimeUnixNano` để hiểu Counter reset/temporality.
- Cho phép một khoảng **end-to-end delivery delay** khi chờ mẫu xuất hiện.
- Nếu values xuất hiện lệch một interval, kiểm tra SDK export interval, Collector batch timeout, retries và query_range evaluation step.

### 6.7. Retry/queue không làm data semantics tự đúng

Collector exporter có retry/queue policy. Một request **được retry** có thể gây duplicate delivery ở hệ thống không dedup/ghi idempotent phù hợp; hai Collector replicas gửi cùng stream có thể gây out-of-order.

Những gì cần kiểm chứng:

1. Exporter thực sự gửi được bao nhiêu data points?
2. Có failure, partial success, dropped, retry storm hoặc queue full?
3. Receiver nhận samples nào và ở timestamps nào?
4. Có duplicate timestamp/series identity không?
5. Có ingest data cũ quá giới hạn acceptance window?

Chỉ bật `storage.tsdb.out_of_order_time_window` khi có căn cứ; nó không ngăn một app dùng sai metric unit hay một Collector nhân đôi Counter.

### 6.8. Log/debug output cũng phải bảo vệ dữ liệu

Collector `debug` exporter hoặc detailed logs có thể in Resource attrs, metric labels và exemplar trace IDs. Lab được phép dùng, nhưng trong production:

- Không log tokens/secrets/PII.
- Giới hạn debug verbosity và retention.
- Redact fields nhạy cảm.
- Đánh giá chi phí CPU/log volume và nguy cơ sample data leak.

**Trace IDs** không phải credential, nhưng có thể liên kết tới traces chứa dữ liệu nhạy cảm; không công khai chúng tùy tiện.

## 7. Collector `prometheus` exporter: bảo toàn identity và exemplar khi scrape

### 7.1. Cấu hình exporter pull

Theo Collector Prometheus exporter README, một ví dụ tối thiểu:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    enable_open_metrics: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [prometheus]
```

Prometheus scrape:

```yaml
scrape_configs:
  - job_name: otel-collector-metrics
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["otel-collector:8889"]
```

`otel-collector` là DNS placeholder. Trong containers/cluster khác, `localhost` của Prometheus không đồng nghĩa localhost của Collector.

### 7.2. Vì sao cần `enable_open_metrics` để xem exemplar?

Tài liệu Collector Prometheus exporter hiện hành:

> Exemplars are only exported in the OpenMetrics format.

Nói cách khác, nếu exporter phục vụ Prometheus text exposition không có exemplar, bạn có thể vẫn thấy `_bucket`/`_count`/`_sum` **đúng số** nhưng `/api/v1/query_exemplars` **rỗng**.

Để kiểm tra:

1. `enable_open_metrics: true` đã được exporter hỗ trợ/bật.
2. Prometheus scrape **negotiated OpenMetrics format** phù hợp (đọc `Content-Type` của response).
3. OTel SDK/Collector thực sự có exemplar trong data points.
4. Exemplar thuộc metric type exporter hỗ trợ, đi qua pipeline và được ingested.
5. Prometheus exemplar storage/query có bật/hỗ trợ trên version đích.

Tài liệu exporter hiện hành ghi exemplar hỗ trợ qua OpenMetrics chủ yếu cho **histogram và monotonic sum (Counter)**; **native histogram exemplars chưa được hỗ trợ** ở exporter này tại thời điểm tài liệu được kiểm tra. Vì vậy không suy “native histogram đã scrape được” là “native histogram exemplars cũng đã tới”.

### 7.3. Mở raw `/metrics` với content negotiation

Một cách xem có điều kiện trong lab:

```bash
curl -i \
  -H 'Accept: application/openmetrics-text; version=1.0.0' \
  http://otel-collector:8889/metrics
```

Kiểm tra:

- `Content-Type: application/openmetrics-text; version=1.0.0...` khi server chọn OpenMetrics.
- Dòng `# TYPE`, `# UNIT` (nếu có), các series.
- Exemplar notation phía sau sample như `# {trace_id="...",span_id="..."} value timestamp` khi exporter thực sự phát exemplar.
- `# EOF` theo OpenMetrics 1.0.

**Không có exemplar notation không nhất thiết là bug exporter**: instrument/canary có thể chưa tạo một sampled trace, exemplar reservoir không chọn measurement, pipeline đã drop hoặc version không hỗ trợ trường hợp đó.

### 7.4. `target_info` và Scope info

Collector prometheus exporter có thể tạo `target_info` cho resource attrs và `otel_scope_info`/Scope labels tùy version. Kiểm tra:

```promql
target_info

# Chỉ query nếu exporter thực sự phát metric này:
otel_scope_info
```

Với Collector multiplex nhiều Resources:

```text
checkout-0 → target_info{job="web/checkout",instance="checkout-0",...}
checkout-1 → target_info{job="web/checkout",instance="checkout-1",...}
```

Nếu cả hai resource points thiếu identity và exporter map cùng `job`/`instance`, hai nguồn có thể va chạm dù scrape target `otel-collector:8889` chỉ là **một** endpoint.

### 7.5. `resource_constant_labels` và cái bẫy promote tất cả

Exporter mới có `resource_constant_labels` để chọn resource attrs đưa lên metrics; `resource_to_telemetry_conversion.enabled` được tài liệu đánh dấu **deprecated**.

Ví dụ định hướng:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    enable_open_metrics: true
    resource_constant_labels:
      included:
        - k8s.cluster.name
        - deployment.environment.name
```

Chỉ dùng sau khi xác nhận component version/field support. Các tên attributes được translator chuẩn hóa thành labels như `k8s_cluster_name` khi chọn escaping. Không đưa `service.instance.id`/`process.pid`/toàn bộ tags lên mọi series tràn lan nếu query không cần.

### 7.6. `send_timestamps` và vấn đề scrape timestamp

Collector exporter có `send_timestamps`, tài liệu ghi default `false`. Khi false, Prometheus thường dùng **thời điểm scrape** làm timestamp của samples nhận từ exposition; điều này khác với OTLP point timestamps.

Vì thế nếu golden test so **exact timestamp** từ SDK tới Prometheus qua pull exporter, phải:

- Xem exporter `send_timestamps` và parser/format behavior.
- Quy định tolerance theo scrape interval.
- Không kết luận “time bị sai” khi kiến trúc chọn scrape time một cách chủ đích.
- Với Golden timing test cần exact event timestamps, ưu tiên đường OTLP push hoặc cấu hình timestamp handling hỗ trợ (sau khi xem rủi ro stale/out-of-order).

### 7.7. `metric_expiration` và data vắng

Exporter `metric_expiration` quy định thời gian metrics được tiếp tục expose khi không có update từ upstream (giá trị default theo README đang công bố là `5m`). Nếu SDK ngừng gửi, Prometheus có thể còn scrape **giá trị cũ** một thời gian; sau đó series biến mất/stale.

Đừng chỉ nhìn `up{job="otel-collector-metrics"}=1` rồi kết luận ứng dụng checkout vẫn gửi metrics. `up` lúc đó chỉ chứng minh **Collector exporter endpoint khỏe**, không chứng minh Resource checkout đang có data mới.

### 7.8. Native histograms và exemplar support không đồng đều

README Collector Prometheus exporter ghi hỗ trợ chuyển OTel ExponentialHistogram sang native histogram, nhưng để scrape có thể phải cấu hình Prometheus accept protobuf/native histogram format đúng version. Nó đồng thời cảnh báo **chưa hỗ trợ exemplar cho native histograms** qua exporter này.

Nghiệm thu phải tách:

- **Native histogram sample** đã tới?
- **Hist count/sum/distribution** có đúng?
- **Exemplar trên native histogram** có được chuyển? (Có thể **NOT_SUPPORTED** theo version.)

Không ghi `EXEMPLAR_PASS` cho path mà exporter chính thức chưa hỗ trợ.

## 8. Remote write exporter và khác biệt với OTLP receiver

### 8.1. Cấu hình định hướng

Collector exporter hiện hành dùng tên `prometheus_remote_write` trong những bản mới:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  prometheus_remote_write:
    http:
      endpoint: https://remote.example.invalid/api/v1/write

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [prometheus_remote_write]
```

Đây là cấu hình **minh họa**, cần thêm authentication/TLS, queue policy, distro và receiver compatibility. Một số Collector versions dùng alias `prometheusremotewrite` và cấu hình `endpoint` top-level; hãy theo API reference phiên bản mình đang chạy.

### 8.2. Bật đúng receiver

Nếu receiver là **Prometheus server**:

- `--web.enable-remote-write-receiver` mở `/api/v1/write` cho Prometheus Remote Write.
- `--web.enable-otlp-receiver` mở `/api/v1/otlp/v1/metrics` cho OTLP HTTP.

Hai cờ/paths **không thay thế nhau**; built-in remote write receiver của Prometheus hữu ích cho **lab/integration** và không mặc định thay được một remote storage backend được thiết kế cho ingest quy mô lớn.

### 8.3. `remote_write_queue` khác `sending_queue`

README remote write exporter mới giải thích exporter có **remote_write_queue** riêng; đừng giả định `sending_queue` của một OTLP exporter khác hoạt động giống y hệt. Nếu bật WAL/queue, nó cũng có limits, retry, drop/expiry behavior cần quan sát.

Một request được xác nhận thành công ở exporter chưa chứng minh **đúng số lượng unique logical time series** nếu có duplicate senders hay label collision.

### 8.4. Resource labels trên remote write

Prometheus Remote Write truyền **Prometheus label sets**; Resource/Scope không phải object native của remote-write v1 tương tự OTLP. Collector translator có thể:

- Map `service.name`/`service.namespace`/`service.instance.id` thành `job`/`instance`.
- Tạo `target_info`.
- Promote một tập resource attributes.
- Gắn metadata/scope labels tùy version/protocol.

Nếu một đường dùng OTLP direct, đường khác dùng remote write translator mà cùng nhìn vào **một backend**, tên/labels cuối có thể khác. Không coi hai nguồn là cùng schema chỉ vì chúng xuất phát từ một SDK.

### 8.5. Exemplar với remote write

Prometheus Remote Write formats có hỗ trợ exemplar **tùy protocol version/implementation**. Cần xác minh:

- OTel source points còn exemplars sau processors?
- Exporter phiên bản đó có encode exemplars cho metric type tương ứng không?
- Receiver có nhận/store/query exemplars không?
- Có truncation/retry/limits làm exemplar không còn?

Không dựa trên việc `prometheus_remote_write` đã gửi `_bucket` thành công để suy nó đã gửi exemplar.

### 8.6. Multi-backend và tính nhất quán

Nếu Collector fan-out tới OTLP receiver A và Remote Write receiver B, hai backends có thể lưu:

```text
A: demo_requests_total{job="web/checkout",instance="checkout-0",...}
B: demo_requests_total{job="web/checkout",instance="checkout-0",...}
```

hoặc có **khác biệt** ở unit suffix, scope, resource promotion, timestamps hay native histograms. Điều đó phải được phát hiện trong golden contract test. Tất cả các đường có thể “khỏe” về network nhưng **không tương đương về query**.

## 9. Kiểm chứng metric name, unit và translation strategy

### 9.1. Metric name có thể đổi theo quy tắc, không phải lỗi

Tên OTel theo semantic conventions thường chứa dấu chấm:

```text
http.server.request.duration
```

Với `UnderscoreEscapingWithSuffixes`, type Histogram dùng unit giây, có thể nhận classic family:

```text
http_server_request_duration_seconds_bucket
http_server_request_duration_seconds_sum
http_server_request_duration_seconds_count
```

**Không suy** mọi đường xuất metric Histogram đều sinh `_bucket`. ExponentialHistogram có thể được biến thành Prometheus native histogram theo protocol/version.

### 9.2. Bốn translation strategies trong tài liệu Prometheus OTLP

| Strategy | Escaping | Suffix type/unit | Cần kiểm tra |
|---|---|---|---|
| `UnderscoreEscapingWithSuffixes` | Classic underscores | Có | Query tên `_seconds`/`_total` |
| `UnderscoreEscapingWithoutSuffixes` | Classic underscores | Không | Collisions giữa metrics khác type/unit |
| `NoUTF8EscapingWithSuffixes` | Giữ dấu chấm/UTF-8 | Có | PromQL quoted metric name |
| `NoTranslation` | Không đổi tên | Không | Cẩn thận va chạm metric names và migration |

Các phiên bản cũ có thể chưa hỗ trợ mọi option. Sau khi đổi strategy, phải xác minh bằng `promtool check config`, inventory metric names và query actual.

### 9.3. Cú pháp truy vấn metric names không phải identifier classic

```promql
# Tên classic, dạng cũ:
http_server_request_duration_seconds_count

# Tên có dấu chấm/UTF-8, dùng selector với tên quoted:
{"http.server.request.duration"}

# Label name có dấu chấm cũng phải được quoted:
{"http.server.request.duration", "http.request.method"="GET"}
```

Prometheus 3.x hỗ trợ UTF-8, nhưng không thể viết tên OTel chứa dấu chấm như một bare identifier classic.

### 9.4. Đổi translation strategy là thay đổi schema

Nếu trước đây dashboard truy vấn `demo_requests_total`, đổi sang `NoTranslation` có thể tạo metric tên `demo.requests`. Dữ liệu cũ trong backend **không tự được rename**. Muốn chuyển phải:

1. Chụp danh sách metric names và labels cũ.
2. Kiểm tra dashboards, recording/alerting rules và Grafana variables đang dùng.
3. Xác định va chạm tên giữa các metrics khác type/unit.
4. Chạy canary hai versions hoặc hai nguồn tách biệt để so expected values.
5. Triển khai query migration và rollback có timeline, không nhân đôi khi dual-write.

### 9.5. Unit phải được xét cùng giá trị

```text
OTel latency unit = s:   observation 0.25  → 0.25 seconds.
OTel latency unit = ms:  observation 250   → 250 milliseconds.
```

Giá trị 250 không tương đương 0.25 nếu bỏ qua đơn vị. Nếu translator đổi suffix `_milliseconds` thành `_seconds` nhưng không đổi numeric value đúng cách, dashboards có thể hiển thị latency sai gấp 1000 lần.

**Contract kiểm tra:** metric name + type + unit + data-point value scaling + temporality.

### 9.6. Va chạm khi bỏ suffix

```text
demo.operation.duration [s]  Histogram
demo.operation.duration [ms] Gauge
```

OTel có thể phân biệt qua type/unit, nhưng Prometheus time series identity chủ yếu là `__name__`+labels. Dùng `NoTranslation` mà cả hai có cùng tên và labels có thể gây schema conflict. Không chọn NoTranslation chỉ để tiện mắt mà chưa audit.

### 9.7. Metadata không thay thế số liệu thực

Prometheus metadata API có thể cung cấp type/help/unit, nhưng metadata có thể thiếu hoặc stale khi qua Collector/remote. Kiểm tra cả raw series values/timestamps và source instrument, không chỉ `type=counter` trong API.

```bash
curl -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=demo_requests_total'
```

## 10. Kiểm chứng Resource attributes, labels và `target_info`

### 10.1. So series label sets thực tế

```bash
curl -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=demo_requests_total{job="web/checkout"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:10:00Z'
```

Thời gian chỉ minh họa. API `series` trả label sets trong time range, **không** chứng minh sample ở mọi mốc. Dùng `query_range`/raw samples để kiểm tra số liệu và timestamps.

### 10.2. So `job`/`instance` với OTel Resource

Nguồn:

```yaml
service.name: checkout
service.namespace: web
service.instance.id: checkout-0
```

Mapping mong đợi qua OTLP receiver phổ biến:

```text
job      = web/checkout
instance = checkout-0
```

Nếu thấy `job="checkout"`, `instance="otel-collector:8889"`, có thể bạn đang query nhầm **Collector self-metrics** hoặc exporter/scrape đã thay identity. Cần tìm rõ nguồn. Một Collector chứa nhiều services không được làm các nguồn mất tính phân biệt.

### 10.3. Promoted labels và `target_info`

```yaml
otlp:
  promote_resource_attributes:
    - k8s.cluster.name
    - deployment.environment.name
```

Khi được promote, metric có thể mang `k8s_cluster_name="lab-eu"`. Nếu chưa promote, Resource này có thể xuất hiện trên `target_info` chứ **không** trên mọi metric time series.

Ví dụ:

```promql
# Có thể empty nếu chưa promote resource attribute:
demo_requests_total{k8s_cluster_name="lab-eu"}

# Kiểm tra metadata:
target_info{job="web/checkout",instance="checkout-0"}
```

### 10.4. Join `target_info` theo identifying labels

```promql
rate(demo_requests_total[5m])
* on (job, instance) group_left(k8s_cluster_name)
target_info
```

Điều kiện:

- `job`/`instance` thực sự mapping đúng trên cả hai metric families.
- Có tối đa một `target_info` khớp cho mỗi input series trong thời điểm query.
- `target_info` có giá trị thường là 1, phép nhân không làm thay đổi rate.
- Nếu resource attrs thay đổi khiến hai phiên bản `target_info` cùng hiện diện trong lookback, raw join có thể gặp lỗi multiple matches.

### 10.5. Prometheus `info()`: experimental theo guide

```promql
info(
  rate(demo_requests_total[5m]),
  {k8s_cluster_name=~".+"}
)
```

Tài liệu Prometheus giới thiệu `info` và flag `--enable-feature=promql-experimental-functions` ở các bản được mô tả. Function có logic chọn metadata mới nhất để tránh một số lỗi join sau khi Resource thay đổi; không dùng nếu binary đang chạy chưa hỗ trợ.

### 10.6. Vắng nhãn, rỗng và sai giá trị là ba lỗi khác

```text
Không có k8s_cluster_name → xem target_info và promote config.
k8s_cluster_name=""        → xem Resource/processor có tạo value rỗng.
k8s_cluster_name="lab-us"  → có thể routing/enrichment sai cluster.
```

Không dùng PromQL `label_replace` để che lỗi nguồn nếu identity thật bị gán nhầm.

### 10.7. Collision sau underscore escaping

```text
OTel attribute A: k8s.cluster.name
OTel attribute B: k8s_cluster_name
```

Khi cả hai được normalize về `k8s_cluster_name`, translator phải xử lý collision theo spec/implementation. Hãy audit collisions trước ingestion; đừng cho hai keys khác ngữ nghĩa chuyển thành cùng Prometheus label.

### 10.8. Promote Resource có thể tạo series churn

Promote `service.version` hoặc `k8s.pod.name` có thể rất hữu ích để filter, nhưng rollout sẽ tạo label sets mới khi version/pod thay đổi. Chi phí gồm remote active series churn, recording/alerts selectors cần update, `rate` qua restart, và hai `target_info` versions có thể chồng lấn.

Chỉ promote những trường cần để phân biệt/cắt query; những metadata mô tả phụ có thể nằm ở `target_info` thay vì lặp trên từng metric.

### 10.9. Bảng phân biệt nhiều instances

| OTel Resource | job kỳ vọng | instance kỳ vọng | Điều kiện đúng |
|---|---|---|---|
| checkout Pod A | web/checkout | checkout-0 | Counter A riêng |
| checkout Pod B | web/checkout | checkout-1 | Counter B riêng |
| payment Pod A | web/payment | payment-0 | Job khác |
| checkout staging | web/checkout | checkout-staging-0 | Environment/cluster/tenant đủ để không collision |

Nếu prod/staging có cùng bộ job+instance nhưng environment/cluster không được promote và không có tenant separation, backend có thể xem chúng là **cùng series**. `target_info` một mình không đủ để tách hai data streams đã va chạm.

## 11. Counter: temporality, monotonicity, reset và duplicate writers

### 11.1. OpenTelemetry Sum chưa chắc là Prometheus Counter

OTel `Sum` có những thuộc tính quan trọng:

- `IsMonotonic=true` + cumulative temporality thường có thể map sang Prometheus Counter.
- `IsMonotonic=false` có semantics non-monotonic, thường được chuyển sang Gauge/tương ứng; không mặc định dùng `rate()` như Counter.
- `AggregationTemporality=DELTA` khác `CUMULATIVE`, dù cùng instrument và unit.

Đừng suy từ tên chứa `requests` rằng luôn có Counter semantics. Cần kiểm tra source instrument và translator.

### 11.2. Golden cumulative Counter

```text
10:00:00  100
10:01:00  160
10:02:00  220
```

Từ hai điểm biên t=10:00 và 10:02:

```text
Raw increase = 220 - 100 = 120 events
Mean rate    = 120 events / 120s = 1 event/s
```

PromQL:

```promql
rate(demo_requests_total{instance="checkout-0"}[5m])
increase(demo_requests_total{instance="checkout-0"}[5m])
```

**Không khẳng định `increase[5m]=120`** khi golden dataset chỉ có 2 phút điểm đo: `rate`/`increase` có extrapolation theo window. Muốn so raw difference exact, lấy raw timestamps/values, xác nhận không reset và không có missing samples.

### 11.3. Golden delta Counter

OTel producer phát:

```text
10:00–10:01  60 events
10:01–10:02  60 events
```

Nếu receiver nhầm hai deltas thành Counter cumulative `60,60`:

```text
raw difference = 0
rate(...) ≈ 0/s
```

Số liệu sai trong khi nhận request thành công! Cần chuyển **delta→cumulative có state**, ví dụ có thể thu được chuỗi tích lũy `60,120` cho cùng logical writer với baseline thích hợp.

### 11.4. Delta conversion phụ thuộc đường đi và version

Guide Prometheus có mô tả feature experimental `otlp-deltatocumulative`:

```bash
# Chỉ dùng với binary đã xác minh flag và có test end-to-end.
prometheus \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-deltatocumulative \
  --config.file=/etc/prometheus/prometheus.yml
```

Một Collector cũng có thể có delta-to-cumulative processor; tuy nhiên:

- Chỉ đặt **một nơi chuyển đổi** cho một source stream.
- Conversion cần nhớ previous delta windows, start timestamps và reset.
- Stateful processor có thể mất state khi restart, gây reset hoặc gap.
- Multi-replica Collectors cần bảo đảm single-writer affinity khi có stateful conversion.
- Nếu backend/exporter có cumulative requirement và SDK có thể gửi cumulative đúng, đó có thể là lựa chọn đơn giản hơn.

Không đặt conversion tùy tiện khi nguồn đã cumulative; không cộng delta bằng `sum()` PromQL rồi tưởng đã xử lý temporality.

### 11.5. Start timestamps và reset hợp lệ

```text
10:01:00 start=09:55:00 value=160
10:02:00 start=10:01:30 value=12   (instance restart)
```

Prometheus Counter xử lý reset trong `rate` khi giá trị giảm. Nhưng việc `160→12` có thể do:

- Restart process hợp lệ.
- Delta converter restart state.
- Hai sources bị gộp vì trùng `service.instance.id`.
- Mẫu tới out-of-order.
- Instrument/SDK sai semantics.

Để xác định, so `StartTimeUnixNano`/process startup, logs và Resource identity; **không** khẳng định reset nào cũng là lỗi.

### 11.6. Multi-writer làm Counter trông như reset liên tục

Hai Pods A/B cùng job+instance, values xen kẽ:

```text
t0: Pod A → 120
t1: Pod B → 5
t2: Pod A → 140
t3: Pod B → 8
```

Receiver nhìn một time series có nhiều lần giảm bất thường, `rate` có thể cho kết quả sai lớn. Cần tách identity (`service.instance.id` và label cluster/tenant khi cần) thay vì tăng `out_of_order_time_window`.

### 11.7. Out-of-order sample khác duplicate sample

```text
Arrival sequence:
  t=10:02 v=220
  t=10:01 v=160   ← out-of-order
  t=10:02 v=221   ← same timestamp different value
```

Một out-of-order window có thể cho phép point cũ trong giới hạn, nhưng **không tự chọn giá trị đúng** nếu cùng timestamp có hai values khác nhau; cần điều tra retries, collectors và writer identity. So receiver ingestion errors/rejections cùng raw history.

### 11.8. Các truy vấn chẩn đoán Counter

```promql
demo_requests_total{job="web/checkout",instance="checkout-0"}

timestamp(demo_requests_total{job="web/checkout",instance="checkout-0"})

resets(demo_requests_total{job="web/checkout",instance="checkout-0"}[15m])

rate(demo_requests_total{job="web/checkout",instance="checkout-0"}[5m])

sum by (job) (
  rate(demo_requests_total{job="web/checkout"}[5m])
)
```

`timestamp` trả timestamp của sample được PromQL chọn, không phải thời gian đang mở Grafana. `resets` không đủ để kết luận có lỗi — xem single-writer và logs.

### 11.9. Các điều kiện nghiệm thu Counter

- [ ] OTel source metric type đúng và `IsMonotonic` nhất quán.
- [ ] Source temporality được xác định theo SDK/exporter config **thực tế**.
- [ ] Delta-to-cumulative chỉ chạy đúng nơi được chỉ định.
- [ ] Mỗi stream có một logical writer và stable job/instance identity trong lifetime.
- [ ] Raw cumulative points đúng hoặc reset hợp lệ.
- [ ] Không có duplicate/out-of-order failed samples vô giải thích.
- [ ] So `rate`/`increase` trên windows đủ sample, không dùng extrapolation làm exact-count audit.

## 12. Gauge: đúng thời điểm và đúng đơn vị quan trọng hơn “đi lên/đi xuống”

### 12.1. Golden Gauge

```text
10:00   demo.queue.depth = 12
10:01   demo.queue.depth = 9
10:02   demo.queue.depth = 15
```

Đây là số phần tử đang chờ tại từng mốc. `15-12=3` là chênh lệch tồn hàng đợi, **không** phải số jobs đã enqueue hay processed trong hai phút.

### 12.2. Query Gauge

```promql
demo_queue_depth{instance="checkout-0"}

avg_over_time(demo_queue_depth{instance="checkout-0"}[5m])

max_over_time(demo_queue_depth{instance="checkout-0"}[5m])

delta(demo_queue_depth{instance="checkout-0"}[5m])
```

`delta` có extrapolation theo window cho Gauge, không tự bằng raw last-first ở mọi cửa sổ. `deriv` là slope linear regression per second; không gọi `rate` cho một Gauge chỉ vì muốn “tốc độ queue”.

### 12.3. Tại sao giá trị cuối khác nhau giữa OTLP và scrape?

Với OTLP push, SDK export mỗi 60s; Collector batch có thể delay 10s. Với Prometheus scrape exporter mỗi 15s, Prometheus có thể **scrape lại cùng giá trị OTel Gauge** ở nhiều thời điểm nếu chưa có bản cập nhật mới.

```text
10:00:00 SDK exports Gauge 12
10:00:15 Prometheus scrapes Collector: 12
10:00:30 Prometheus scrapes Collector: 12
10:00:45 Prometheus scrapes Collector: 12
10:01:00 SDK exports Gauge 9
10:01:15 Prometheus scrapes Collector: 9
```

Điều đó không nhất thiết là nhân đôi phép đo ở **SDK**, mà là scraper lưu nhiều samples cho cùng giá trị hiện tại. Khi so histogram/Counter qua push vs pull, phải xác định **measurement time vs scrape time**; không đếm số Prometheus samples rồi coi là số sự kiện ứng dụng.

### 12.4. Không áp normalization nhãn làm hai Gauges nhập chung

Hai queues `queue="payments"` và `queue="fulfillment"` có thể cùng metric name/instance; xóa label `queue` làm chúng trở thành cùng series. Nếu muốn tổng queue depth, dùng:

```promql
sum by (job) (demo_queue_depth)
```

chứ không dùng `labeldrop(queue)` trước ingest rồi kỳ vọng backend tự cộng.

### 12.5. Missing Gauge khác zero

`demo_queue_depth=0` là ứng dụng báo hàng đợi rỗng. **Không có series** có thể do SDK exporter down, resource đổi, labels bị drop, hoặc dữ liệu stale. Không gán giá trị 0 trong dashboard cho mọi khoảng no data nếu điều đó che mất sự cố.

## 13. Histogram: kiểm tra buckets, sum/count và native conversion

### 13.1. Một OTel Histogram và ba loại Prometheus output

OTel Histogram có `count`, `sum` (khi được cung cấp), explicit boundaries, per-bucket counts và temporality. Khi tới Prometheus có thể xuất:

- **Classic histogram:** nhiều float time series `_bucket` với label `le`, cộng với `_sum` và `_count`.
- **Native histogram:** một series chứa histogram sample, không bắt buộc có `_bucket` labels cổ điển.
- **Bị drop/convert khác:** nếu protocol/exporter không hỗ trợ kiểu, temporality hoặc bounds.

Phải biết loại output **thực tế**, không dùng cùng query `histogram_quantile` cho một family không tồn tại.

### 13.2. Chuyển per-bucket thành cumulative buckets

Golden OTel:

```text
Bounds:       [0.1, 0.3] seconds
BucketCounts: [40, 50, 10]
count:         100
sum:           17.3 seconds
```

Classic Prometheus:

```text
le=0.1  → 40
le=0.3  → 40+50=90
le=+Inf → 40+50+10=100
count   → 100
sum     → 17.3
```

**Tất cả phải thuộc cùng Resource/datapoint labels/time point**. Không so bucket của `instance=checkout-0` với sum của `checkout-1`.

### 13.3. Invariants của classic histogram

Với buckets hợp lệ:

```text
bucket(le nhỏ) ≤ bucket(le lớn) ≤ bucket(+Inf)
bucket(+Inf) = _count   (với bộ data không bị drop bất thường)
_count       ≥ 0
_sum         là tổng các observations theo cùng unit
```

Histogram sum không nhất thiết luôn monotonic nếu observations có thể âm; `rate(_sum)` cho những histogram có giá trị âm cần phân tích semantics. Ví dụ latency phải không âm, nên sum thường monotonic khi cumulative.

### 13.4. PromQL cho classic histogram

```promql
# Requests/s từ histogram count Counter:
sum by (job) (
  rate(demo_request_duration_seconds_count[5m])
)

# Mean latency (seconds) trong window:
sum(rate(demo_request_duration_seconds_sum[5m]))
/
sum(rate(demo_request_duration_seconds_count[5m]))

# p95 latency:
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(demo_request_duration_seconds_bucket[5m])
  )
)
```

Bucket boundaries quyết định độ phân giải quantile. Không hứa p95 chính xác tới milliseconds nếu bucket coarse; kết quả là **ước lượng** từ phân phối.

### 13.5. Không dùng `sum(_bucket)` để đếm observations

Nếu buckets cumulative là 40,90,100 thì:

```text
40 + 90 + 100 = 230  (sai nếu coi là total observations)
```

`_count=100` mới là số observations. `le="+Inf"` cũng thường bằng count cho classic histogram.

### 13.6. Native histogram từ OTel ExponentialHistogram

OTel ExponentialHistogram dùng scale/bucket index kiểu exponential. Prometheus native histogram có schema/buckets tương ứng; compatibility spec mô tả mapping, nhưng **không phải mọi exporter/receiver path/version đều hỗ trợ đủ**.

Ví dụ query trên native histogram:

```promql
histogram_count(rate(demo_request_duration_seconds[5m]))

histogram_sum(rate(demo_request_duration_seconds[5m]))

histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_request_duration_seconds[5m])
  )
)
```

Đây là query native histogram, **không có `le`**. Query `_bucket` rỗng không có nghĩa histogram đã mất nếu data thực được lưu dạng native.

### 13.7. Native histogram compatibility không đồng nghĩa exemplar support

Collector Prometheus exporter README ghi hỗ trợ native histograms, nhưng ở phiên bản tài liệu được kiểm tra **chưa hỗ trợ native histogram exemplars**. Phải tách ba kết quả:

```text
NATIVE_HISTOGRAM_PRESENT
NATIVE_HISTOGRAM_NUMBERS_CORRECT
NATIVE_HISTOGRAM_EXEMPLAR_PRESENT_OR_NOT_SUPPORTED
```

Không đánh dấu toàn bộ “histogram + exemplar pass” chỉ vì query p95 chạy được.

### 13.8. Histogram unit normalization

Nếu OTel hist dùng unit `ms` nhưng Prometheus family tên có `_seconds`, phải biết exporter có **thực sự scale numeric values** không. Có thể so một measurement 250ms với 0.25s; nếu units không nhất quán, mean và p95 sai gấp 1000.

Kiểm tra metadata Unit, name suffix, sample values, bucket boundaries và query formatting trong Grafana; không chỉ đổi tên metric.

### 13.9. Kiểm tra đầy đủ families trước khi chốt

| Classic histogram field | Câu hỏi |
|---|---|
| `_bucket{le="..."}` | Có đủ boundaries và `+Inf`? Labels thống nhất? |
| `_sum` | Có đúng đơn vị, cùng identity, đúng tổng? |
| `_count` | Có bằng số observations và +Inf bucket? |
| Reset/temporality | Values cumulative hoặc đã được chuyển đúng? |
| Exemplars | Có exemplar trên supported bucket/series? |
| Native output | Nếu dùng native, các query classic có cần migration? |

### 13.10. Histogram test cho hai Pods

Nếu `checkout-0` có 100 observations còn `checkout-1` có 80, query:

```promql
sum by (job) (
  demo_request_duration_seconds_count{job="web/checkout"}
)
```

có thể là 180 **nếu cả hai cùng cumulative start period và query time phù hợp**. Nhưng để đo số requests **trong 5 phút**, dùng `sum(rate(..._count[5m]))` hoặc `sum(increase(..._count[5m]))`; không lấy raw cumulative 180 làm traffic trong 5 phút.

## 14. Exemplar: giữ một phép đo cụ thể gắn với context của trace

### 14.1. Exemplar là gì?

OpenTelemetry exemplar là **một measurement được giữ lại từ tập nhiều measurements đang được aggregate**, có thể kèm:

- Giá trị observation (`value`).
- Timestamp lúc observation (`time_unix_nano`).
- `trace_id` (nếu có).
- `span_id` (nếu có).
- `filtered_attributes` — những measurement attributes không nằm trong time-series attributes sau aggregation.

Ví dụ latency Histogram `0.27s` được ghi trong một request có sampled trace. Histogram tổng hợp thành bucket/count/sum, còn exemplar cung cấp **đường dẫn tới một request minh họa cụ thể**.

### 14.2. Exemplar không phải một time series mới

Đừng biến `trace_id` thành label của **tất cả** histogram samples:

```text
BAD:
demo_request_duration_seconds_bucket{
  trace_id="4d2f...",
  route="/checkout",
  le="0.3"
}
```

Mỗi request tạo trace ID khác nhau sẽ làm cardinality tăng rất lớn. Cách đúng:

```text
Metric time series identity:
  __name__=demo_request_duration_seconds_bucket,
  route=/checkout, status=success, le=0.3,
  job=web/checkout, instance=checkout-0

Exemplar đính kèm:
  value=0.27, time=..., trace_id=..., span_id=...
```

Trace ID là **exemplar label metadata** chứ không phải một label bình thường của metric series.

### 14.3. Exemplar “có thể có” chứ không phải “phải có ở mọi point”

Theo OTel Metrics SDK spec:

1. `ExemplarFilter` chọn measurements **đủ điều kiện**.
2. `ExemplarReservoir` giữ **một số** measurements trong số được đề cử.
3. Exporter có thể hỗ trợ/không hỗ trợ exemplars cho từng metric type/protocol.
4. Receiver/storage có chính sách lưu, giới hạn và query.

Vì vậy 100 requests và 100 histogram observations **không có nghĩa** 100 exemplars. Trong một window có thể chỉ có vài exemplars hoặc không có exemplar nào, tùy sampler và traffic.

### 14.4. TraceBased, AlwaysOn, AlwaysOff

OTel Metrics SDK spec yêu cầu ba lựa chọn filter:

| Filter | Điều kiện đủ để cân nhắc exemplar | Lưu ý |
|---|---|---|
| `TraceBased` | Measurement nằm trong context có parent span **sampled** | Thường mặc định theo SDK spec; phải kiểm tra SDK language/version |
| `AlwaysOn` | Mọi measurements có thể được đề cử | Reservoir vẫn có thể giới hạn; không bảo đảm trace_id |
| `AlwaysOff` | Không có measurement eligible | Exemplar pipeline tắt có chủ đích |

Ví dụ một SDK Java có property `otel.metrics.exemplar.filter=TRACE_BASED`, nhưng **tên property và mức hỗ trợ** khác theo ngôn ngữ/SDK. Không bắt SDK bất kỳ chấp nhận cùng một biến runtime nếu chưa đọc docs.

### 14.5. Trace sampling ảnh hưởng exemplar

Nếu request không có active sampled span, `TraceBased` không đề cử exemplar cho measurement đó (theo semantics). Khi một team giảm trace sampling từ 100% xuống 1%, số exemplars gắn trace có thể giảm mạnh **dù số metrics vẫn giữ nguyên**.

Không sửa bằng cách biến `trace_id` thành metric label hoặc bật full tracing sampling ở production không kiểm soát chi phí. Thực hành với **canary sampled traces**, rồi điều chỉnh policy hợp lý.

### 14.6. Filtered attributes có thể chứa thông tin nhạy cảm

Ví dụ metric DP labels sau View:

```text
route=/checkout
status=success
```

nhưng measurement ban đầu có:

```text
user.email = alice@example.invalid
request.id = req-123
```

OTel exemplar có thể giữ attributes **bị loại khỏi metric stream** như filtered attributes. Điều này có thể làm lộ PII nếu exporter/backend/trace links cho phép xem. Tài liệu SDK cảnh báo cần cân nhắc `AlwaysOff` hoặc custom exemplar filter/reservoir và redaction khi filtered attributes nhạy cảm.

**Không coi việc loại email khỏi metrics labels là đủ bảo vệ**; cần audit cả exemplars và trace contents.

### 14.7. Exemplar qua các đường data khác nhau

| Đường đi | Điều kiện quan trọng | Failure mode |
|---|---|---|
| SDK → OTLP HTTP → Prometheus | OTLP point có exemplar; receiver/TSDB lưu hỗ trợ | Exporter SDK không phát exemplar, receiver không lưu |
| SDK → Collector → OTLP HTTP | Processors không drop exemplar; exporter giữ OTLP field | Filter/transform/drop/partial rejects |
| SDK → Collector Prometheus exporter | `enable_open_metrics` và scrape negotiation hỗ trợ; metric type phù hợp | Prometheus text exposition không có exemplar |
| SDK → Collector Remote Write | Exporter/protocol/backend có exemplar support | PRW translation không encode hoặc backend reject |
| OTel ExponentialHistogram → native via Collector Prometheus exporter | Native histogram sample có thể được scrape | README exporter cảnh báo **native histogram exemplar chưa hỗ trợ** |

Hãy ghi trạng thái **SUPPORTED/NOT_SUPPORTED/NOT_CONFIGURED/PRESENT** theo từng đường; đừng biến hạn chế chính thức thành “bug không rõ nguyên nhân”.

### 14.8. Exemplar có trace ID nhưng trace backend không có trace

Một exemplar có thể đến Prometheus và giữ `trace_id`, trong khi trace lookup thất bại do:

- SDK traces exporter không được cấu hình.
- Traces bị sampling/drop ở Collector khác đường metrics.
- Trace backend retention quá ngắn hoặc chưa ingest.
- Grafana map sai datasource/link hoặc timestamp nằm ngoài lookup window.
- Trace ID đã bị sửa/format sai.
- Quyền truy cập trace tenant khác metric tenant.

**Kiểm chứng hai việc riêng:** exemplar đã được lưu ở metrics backend; trace ID đó được query thành công ở tracing backend.

### 14.9. Giá trị/timestamp exemplar phải đúng ngữ nghĩa

Golden exemplar:

```text
source histogram observation = 0.27 seconds
event time                   = 10:01:24 UTC
trace_id                     = 4d2f8a2f34b83fc4fb8b39fbb2a58242
span_id                      = 7bc91ae32f0d987a
```

Ở classic histogram với `le=0.3`, exemplar có thể xuất hiện trên series bucket nhận observation. Khi có nhiều observations/reservoir replacements, **không bắt buộc** golden exemplar này là điểm duy nhất được giữ; để test deterministic hơn, tạo một canary measurement trong một window rõ, giữ trace sampling predictable và tránh nhiều cạnh tranh trong reservoir.

### 14.10. Exemplar labeling trong OTel → Prometheus

OTel compatibility spec quy định khi protocol hỗ trợ, trace/span IDs được chuyển thành exemplar labels `trace_id` và `span_id`; filtered attributes có thể được thêm theo limits. Nếu filtered attributes cũng đặt key `trace_id`, trace ID chính thức được ưu tiên trong mapping.

Đừng coi exemplar labels là **Prometheus matchers của time series**. Query series bằng metric name + DP labels, rồi query exemplars cho khoảng thời gian tương ứng.

## 15. Đọc exemplar qua Prometheus API và Grafana

### 15.1. Prometheus API chuyên dụng

Prometheus cung cấp endpoint (được docs đánh dấu **experimental**):

```text
GET /api/v1/query_exemplars
POST /api/v1/query_exemplars
```

Tham số:

- `query`: biểu thức PromQL thích hợp với metric có exemplar.
- `start`, `end`: RFC3339 hoặc Unix timestamp.
- Trả danh sách `seriesLabels` và `exemplars[]` với `labels`/`value`/`timestamp`.

Ví dụ:

```bash
curl -G 'http://localhost:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_request_duration_seconds_bucket{job="web/checkout"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
```

Các timestamps là dữ liệu lab minh họa; hãy thay đúng cửa sổ exemplar được tạo. Nếu là native histogram, query metric name **không có `_bucket`**, và API support phụ thuộc backend/version.

### 15.2. Cấu trúc kết quả minh họa

```json
{
  "status": "success",
  "data": [
    {
      "seriesLabels": {
        "__name__": "demo_request_duration_seconds_bucket",
        "job": "web/checkout",
        "instance": "checkout-0",
        "route": "/checkout",
        "le": "0.3"
      },
      "exemplars": [
        {
          "labels": {
            "trace_id": "4d2f8a2f34b83fc4fb8b39fbb2a58242",
            "span_id": "7bc91ae32f0d987a"
          },
          "value": "0.27",
          "timestamp": 1796119284
        }
      ]
    }
  ]
}
```

JSON này là **schema minh họa**, không phải output đã được tool chạy; timestamp `1796119284` tương ứng **2026-12-01 10:01:24 UTC** trong ví dụ. Khi thực hành, phải dùng timestamp từ API thật và so bằng công cụ chuẩn, không copy literal timestamp ví dụ để khẳng định PASS.

### 15.3. Diễn giải `seriesLabels` và `labels`

- `seriesLabels`: identity của metric series chứa exemplar; thường gồm `__name__`, `job`, `instance` và datapoint labels.
- `exemplars[].labels`: nhãn riêng của **measurement exemplar**, có thể chứa `trace_id`/`span_id` và filtered attrs.
- `exemplars[].value`: observation mẫu, không phải value `_bucket` cumulative.
- `exemplars[].timestamp`: thời điểm observation (API trả seconds).

Nếu `seriesLabels.instance=checkout-1` nhưng expected exemplar được tạo ở checkout-0, phải điều tra mapping resource/labels hoặc duplicate writers.

### 15.4. Query trả `data=[]` không cùng nghĩa với HTTP error

Một API response:

```json
{"status":"success","data":[]}
```

nghĩa là request query thành công nhưng **không tìm được exemplar khớp** trong interval. Có nhiều nguyên nhân:

- Chưa có eligible measurement/sampled span.
- Exemplar filter/reservoir không chọn measurement.
- Collector exporter không hỗ trợ exemplar trên metric/protocol.
- Prometheus chưa lưu/query exemplars theo setting/version.
- Query metric name khác sau translation.
- Time range sai timezone hoặc ngoài retention.
- Exemplars bị cắt trong retention/limit.

Đừng kết luận “Prometheus lỗi” nếu không kiểm tra nguồn và path trước.

### 15.5. Kết hợp `query_range` và `query_exemplars`

Đầu tiên chứng minh **metric series tồn tại**:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=demo_request_duration_seconds_count{job="web/checkout"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z' \
  --data-urlencode 'step=15s'
```

Sau đó query exemplars trên **bucket/native series phù hợp**, với cùng cửa sổ. Hai API có mục đích khác:

- `query_range` trả kết quả expression tại các **evaluation timestamps**, có lookback/staleness.
- `query_exemplars` trả **exemplar events** trong khoảng được yêu cầu.

`query_range step=15s` **không đòi** exemplar xuất hiện đúng tại mọi step; nó không phải “các mốc đo raw” của exemplar.

### 15.6. Grafana: phải cấu hình exemplar link tới trace datasource

Trong Grafana Prometheus datasource, có thể khai exemplar field label `trace_id` và liên kết tới Tempo/Jaeger datasource hoặc URL tracing backend tương thích. Grafana Explore/Time series panel có thể hiển thị các dấu exemplar trên biểu đồ và cho phép click.

**Ba phép xác minh tách biệt**:

1. Prometheus API trả `exemplars[]` có `trace_id`.
2. Grafana hiển thị exemplar trên **đúng panel/query/time range**.
3. Click exemplar mở **trace thật có cùng trace ID** trong tracing datasource/tenant hợp lệ.

Đạt (1) mà không đạt (2) là lỗi datasource/UI/query support hoặc panel config; đạt (2) mà không đạt (3) là lỗi trace link/trace backend.

### 15.7. Trace ID phải được so nguyên vẹn

OTel trace ID thường biểu diễn dưới dạng **32 ký tự hex** cho 16-byte ID; span ID 16 ký tự hex cho 8-byte ID. Một exemplar trace ID hợp lệ **không** chứng minh backend còn trace, nhưng nếu link vô tình cắt bớt byte, thêm dấu ngoặc, encode sai hoặc map nhãn `traceID` thay vì `trace_id` thì lookup chắc chắn dễ thất bại.

Không đem trace ID làm metric primary label để “fix link”. Chỉnh đúng **Grafana exemplar label mapping** và trace ingestion.

### 15.8. Sampled trace nhưng không có exemplar?

Một sampled trace có thể tồn tại trong Tempo, còn metrics không có exemplar do:

- Measurement không được thực hiện trong **active span context** phù hợp.
- Metric instrument/SDK không bật exemplar sampling.
- Reservoir loại observation đó vì chỉ giữ một số entries.
- Exporter/collector không chuyển exemplar trong chosen format.
- Trace được sampled nhưng metric aggregation window đã reset/retention qua.

Kiểm tra **SDK metric event association**, không chỉ exporter traces hoạt động.

### 15.9. Exemplar có nhưng trace không tồn tại?

Nếu query exemplar ra trace ID nhưng Tempo/Jaeger không tìm được:

1. Kiểm tra tracing pipeline đang bật và export thành công.
2. Kiểm tra sampling decision, tail-sampling và late arrivals.
3. Kiểm tra trace backend retention/quota và query time range.
4. Kiểm tra Grafana datasource URL/tenant headers/permissions.
5. So cùng một trace ID từ exemplar payload và trace backend, không tự suy do metrics pipeline.

### 15.10. Bảo mật exemplar và trace link

Trace spans có thể chứa HTTP attributes, SQL metadata, user identifiers hoặc payload fragments. Khi Grafana cho click exemplar vào trace, người xem metrics có thể tiếp cận một **dữ liệu nhạy cảm hơn**. Cần **RBAC/tenancy** nhất quán giữa metrics và trace stores; không coi một trace ID ngẫu nhiên là cơ chế authorization.

## 16. Ma trận kiểm thử end-to-end: chứng minh identity, số liệu, exemplar

### 16.1. Chuẩn bị test contract

Mỗi phép thử nên có một ID và các trường:

```text
test_id
source_service / source_instance / source_cluster
source_metric_name / type / unit / temporality
source_datapoint_attributes
source_start_time / source_timestamp / source_value
expected_prom_metric_name
expected_prom_series_labels
expected_prom_timestamp_and_value
expected_exemplar_value_time_trace_id
allowed_tolerance / settle_time
actual_api_result / status / failure_reason
```

Khi chuyển từ SDK sang Prometheus, tên/labels có thể thay đổi **theo mapping đã phê duyệt**. Bảng `expected` phải chứa **output schema dự kiến**, không chỉ copy input rồi báo mọi rename là lỗi.

### 16.2. Bộ test tối thiểu

| ID | Ý định | Expected | Nếu fail cần xem |
|---|---|---|---|
| ID-01 | Một Resource, một Counter | Một series duy nhất với job/instance đúng | Resource mapping, name translation |
| ID-02 | Hai Pods cùng service | Hai series phân biệt instance | `service.instance.id` bị trùng/bỏ |
| ID-03 | Hai status labels | `success`/`error` là hai streams | Attr processor/filter/collision |
| ID-04 | Resource cluster | Promoted label hoặc target_info theo policy | Promote config, target_info join |
| ID-05 | Đổi version | Identity churn đúng như contract | Resource promotion |
| NUM-01 | Counter 100→160→220 | Raw points/timestamps đúng; rate hợp lý | Temporality, reset, duplicate |
| NUM-02 | Gauge 12→9→15 | Raw Gauge đúng, không cộng delta Counter | Scrape timestamps, caching |
| NUM-03 | Classic histogram | 40/90/100, count=100, sum=17.3 | Bucket mapping, labels, unit |
| NUM-04 | Native histogram | Histogram sample/base name và count/sum đúng | Protocol support/version |
| NUM-05 | Out-of-order/retry | No unexplained lost/rejected points | Queue/logs, TSDB window |
| EX-01 | TraceBased sampled measurement | Có exemplar khi pipeline hỗ trợ và reservoir chọn | SDK context/filter/reservoir |
| EX-02 | Exemplar belongs to series | `seriesLabels` khớp instance/route/bucket | Mapping/collision |
| EX-03 | Exemplar value/time | Value 0.27s, timestamp phù hợp test | Unit/time conversion |
| EX-04 | Grafana trace link | Lookup đúng trace_id/span_id | Datasource/auth/trace retention |
| SEC-01 | Attribute nhạy cảm | Không lộ vào labels/exemplars | Filtering/redaction policy |

### 16.3. Đừng chỉ dùng một test “target UP”

`up=1` là tín hiệu **Prometheus scrape target khỏe** trên đường pull. Nó **không tồn tại** tự nhiên như một health probe tương đương cho **OTLP push**. Nếu dùng OTLP HTTP direct, kiểm tra exporter success/rejected metrics và query data tại receiver; không đòi một `up{job="checkout"}` bắt buộc được tạo như khi Prometheus scrape ứng dụng.

Tương tự `up{job="otel-collector"}=1` chỉ chứng minh Prometheus scrape Collector exporter thành công, không chắc SDK checkout đã export một data point mới.

### 16.4. So sample count khác so số events

Một SDK export Counter cumulative 100,160,220 ở ba mốc; Prometheus scrape exporter 12 lần trong hai phút, có thể ghi 12 samples dù ứng dụng chỉ export 3 snapshots.

**Tách ba số:**

```text
Number of recorded application events   = 220 - baseline
Number of OTel exported data points       = 3 snapshots in example
Number of Prometheus scraped TSDB samples = 12 snapshots (nếu pull 15s)
```

Không lấy số samples ingestion làm số requests nếu không có một hệ thống mapping có căn cứ.

### 16.5. So `query_range` với `count_over_time`

```promql
count_over_time(demo_requests_total{instance="checkout-0"}[5m])
```

đếm số **raw samples hiện có trong cửa sổ** cho series đó; không phải số requests.

```promql
increase(demo_requests_total{instance="checkout-0"}[5m])
```

ước tính số **events tăng** trong cửa sổ, có reset correction/extrapolation.

`query_range(step=15s)` trả nhiều evaluation points, không phải “15 giây = một sample raw thật”. Đối chiếu raw samples và event counts riêng.

### 16.6. Dùng tolerance đúng theo kiểu

| Data | Cách so | Tolerance gợi ý |
|---|---|---|
| `job`/`instance`/route/status | Exact label set/key values | Không chấp nhận sai |
| Cumulative Counter không reset | Exact raw integer values | Thường exact |
| Gauge integer | Exact raw snapshot khi time khớp | Thường exact |
| Float Gauge/hist sum | Absolute/relative error | Ví dụ ≤1e-9 hoặc theo precision nguồn |
| Histogram buckets/count | Integer counts/bounds đúng | Exact nếu không có sampling/drop |
| Timestamp | So epoch quy đổi precision | Theo millisecond/scrape-time policy |
| `rate`/quantile | So xu hướng/ước lượng | Theo query window, buckets, scrape jitter |
| Exemplar trace ID | Exact value string/bytes | Không chấp nhận mất/đổi |
| Trace lookup | Trả trace cùng ID trong retention | Exact identity |

Tolerances chỉ là **đề xuất cho lab**; các phép biến đổi hợp pháp (aggregation, temporal conversion, downscaling histogram) có thể cần tiêu chí khác đã được ghi lại trước test.

### 16.7. Không “PASS” bằng cách bỏ nhãn cần thiết

Nếu expected có `instance="checkout-0"`, actual lại không có `instance`, query:

```promql
sum by (job) (demo_requests_total)
```

vẫn có thể ra đúng **tổng value** trong một thời điểm. Nhưng nguồn đã mất identity, có thể gây lỗi khi thêm checkout-1 hoặc khi reset. Vì vậy nghiệm thu phải kiểm tra **per-instance labels** trước aggregation.

### 16.8. Cần kiểm tra nhãn thừa

Nếu actual có:

```text
trace_id="different-per-request"
```

trên metric **series**, đó là rủi ro cardinality khổng lồ dù các nhãn expected đều có. Schema diff nên so **cả labels thừa** với allowlist, không chỉ assert labels cần thiết.

### 16.9. Kiểm tra data từ hai backends

Nếu một canary gửi đồng thời:

```text
OTLP direct → Prometheus A
Remote Write → Prometheus B
```

thì hãy so các output sau khi:

1. Chọn cùng Resource và datapoint attributes.
2. Dùng cùng source temporality hoặc có converter đã biết.
3. Chuyển về cùng units.
4. Áp mapping tên/labels cho mỗi backend.
5. Bỏ qua differences **có chủ đích** như scrape-time timestamps.
6. So values/counts/exemplars trong window được hỗ trợ.

Không cộng cả hai feeds vào **một series receiver** nếu không có de-duplication thiết kế, vì dual-write rất dễ gây collisions.

### 16.10. Một mẫu báo cáo PASS/FAIL

```text
Run ID: otel-prom-2026-12-06-staging-01
Path: Collector → OTLP HTTP → Prometheus
Versions: SDK=..., Collector=..., Prometheus=...
Resource ID: web/checkout:checkout-0
Translation: UnderscoreEscapingWithSuffixes
Temporality: CUMULATIVE

ID-01 series identity            PASS
ID-02 two-instance uniqueness    PASS
NUM-01 raw Counter points        PASS
NUM-03 histogram buckets         PASS
EX-01 exemplar exists            PASS
EX-02 exemplar series match      PASS
EX-04 trace lookup               FAIL (Tempo tenant authorization)
Overall: NOT_ACCEPTED / blocker EX-04
```

Một phản hồi `HTTP 200` hay `up=1` có thể là **số liệu phụ**, không thay thế kết quả nghiệm thu theo contract.

## 17. Troubleshooting: từ mạng đúng đến dữ liệu sai

### 17.1. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
|---|---|---|
| OTLP HTTP 404 | Base/full endpoint nhầm; receiver flag chưa bật | URL cuối `/api/v1/otlp/v1/metrics`, env var semantics |
| OTLP HTTP 415/400 | Gửi JSON/text sai Content-Type/protobuf | Protocol `http/protobuf`, SDK/exporter logs |
| OTLP gRPC tới Prom HTTP | Sai transport/protocol | gRPC vs HTTP config, listener |
| OTLP 401/403 | Reverse proxy/tenant auth | Token, headers, TLS, scope, receiver logs |
| Collector pipeline không có metrics | Chưa khai pipeline hoặc exporter thiếu trong service | Config validate, pipeline topology |
| Collector metrics pipeline nhận nhưng exporter không có output | Processor filter/drop hoặc exporter lỗi | Collector logs/telemetry, debug test |
| Prometheus scrape Collector `UP` nhưng app metric vắng | SDK không gửi, exporter expiration, naming đổi | OTLP source, `/metrics` raw, `target_info` |
| Metric có nhưng khác tên | Translation policy, unit/type suffix | Inventory actual metric names |
| `job`/`instance` rỗng hoặc trùng | Resource thiếu/trùng identifying attrs | `service.name/namespace/instance.id` |
| `k8s_cluster_name` chỉ thấy ở `target_info` | Resource không promoted | `otlp.promote_resource_attributes`/join |
| Counter `rate≈0` dù traffic có | Delta bị lưu như cumulative; identity collision | Source temporality, converter, raw samples |
| Counter rate spikes/reset nhiều | Multi-writer, restart, out-of-order, duplicate | `resets`/timestamps/instance labels |
| Gauge giữ nguyên khi app đã đổi | Export interval, collector metric_expiration/caching | SDK export and scrape timestamps |
| Histogram p95 sai | Buckets per-bucket vs cumulative, unit wrong | `_bucket`/`_sum`/`_count`/bounds |
| Không có `_bucket` nhưng native hist có | Exponential→native conversion | Base histogram name/native PromQL |
| Exemplars rỗng nhưng metrics có | Filter/TraceBased/reservoir, format/protocol, retention | SDK metrics exemplars, OpenMetrics, API |
| Collector pull expo không có exemplars | `enable_open_metrics=false` hoặc format negotiation | HTTP Accept, raw body |
| Native histogram có nhưng exemplar vắng | Exporter native exemplar not supported | Component README/version |
| Exemplar có trace ID nhưng Grafana không hiện | Datasource/panel/query/time-range | `/api/v1/query_exemplars` vs UI |
| Grafana hiện exemplar nhưng click trace 404 | Trace pipeline, retention, tenant, link mapping | Trace backend direct query |
| Hai Pods cùng labels, values giật | Single-writer violation | Resource IDs/label diff |
| Wrong series after rollout | Resource/version promotion changed | Label inventory, migration logs |
| Data arrives out-of-order | Batch/retry/parallel Collector replicas | OTLP data timestamps, TSDB rejection |
| Exemplar chứa PII | Filtered attributes kept | Exemplar payload audit, SDK View/filter |

### 17.2. Luồng quyết định theo ba tầng

```mermaid
flowchart TD
  A["Dashboard/metric sai"] --> B{"Receiver có samples mới?"}
  B -->|Không| C["Transport: SDK, Collector, OTLP URL, auth, queue, API"]
  B -->|Có| D{"Metric names + resource identities đúng?"}
  D -->|Không| E["Translator, Resource/Scope, labels, target_info, collision"]
  D -->|Có| F{"Type/temporality/unit/value/timestamps đúng?"}
  F -->|Không| G["Delta conversion, hist buckets, reset, out-of-order"]
  F -->|Có| H{"Yêu cầu exemplar?"}
  H -->|Không| I["Metric pipeline PASS"]
  H -->|Có| J{"query_exemplars có data?"}
  J -->|Không| K["SDK filter/reservoir + exporter/format/storage"]
  J -->|Có| L{"Trace lookup thành công?"}
  L -->|Không| M["Trace pipeline/datasource/tenant/retention"]
  L -->|Có| N["End-to-end PASS"]
```

### 17.3. Trường hợp A — OTLP HTTP sai path

```text
Configured:
  OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp

Expected according to OTLP per-signal endpoint spec:
  Full URL required: .../api/v1/otlp/v1/metrics
```

Nếu SDK không tự append, request tới `/api/v1/otlp` trả 404. Sửa thành **full signal endpoint** hoặc dùng biến base `OTEL_EXPORTER_OTLP_ENDPOINT`.

### 17.4. Trường hợp B — một service có hai instance bị nhập chung

```text
checkout-0: service.instance.id = "checkout"
checkout-1: service.instance.id = "checkout"
```

Receiver nhận một label set `job=web/checkout,instance=checkout` cho cả hai. Có thể thấy out-of-order, duplicate, resets, số requests sai. Sửa source identity, không tăng scrape interval hay chỉnh Grafana panel để “làm đẹp”.

### 17.5. Trường hợp C — OTel resource attrs chỉ nằm ở `target_info`

Query:

```promql
demo_requests_total{k8s_cluster_name="lab-eu"}
```

rỗng, nhưng:

```promql
target_info{k8s_cluster_name="lab-eu"}
```

có data. Đây có thể là **bình thường** theo config không promote. Chọn join `target_info` hoặc promote có chọn lọc; không giả định missing label đồng nghĩa ingestion failure.

### 17.6. Trường hợp D — Counter rates khác dù raw points có mặt

Kiểm tra:

1. OTel Sum monotonic?
2. Temporality delta hay cumulative?
3. SDK export interval và Counter start time?
4. Collector có stateful conversion? Có bị restart?
5. Resource identity có unique?
6. Có samples bị reject/out-of-order?
7. `rate[5m]` có đủ raw points và không bị extrapolation hiểu nhầm?

Đừng lấy tổng `sum(rate(...))` trên hai duplicate streams làm bằng chứng traffic gấp đôi thật.

### 17.7. Trường hợp E — Histogram count đúng, p95 sai

Nếu `_count=100` đúng nhưng p95 bất thường, có thể do:

- OTel bucket boundaries ở milliseconds nhưng output labels tính seconds.
- Không chuyển OTel per-bucket counts thành Prom cumulative buckets.
- `le` labels bị mất hoặc không có `+Inf`.
- Query `sum by(le)` thiếu các labels phân biệt groups cần thiết.
- Native vs classic histogram query sai.
- Quantile là **ước lượng từ bucket boundaries**, không thể kỳ vọng trùng p95 raw observations với bucket coarse.

### 17.8. Trường hợp F — metrics có, exemplar không có

Quy trình:

1. Tạo một request canary với **sampled span**, ghi trace ID.
2. Xác minh SDK instrument ghi measurement **trong active span context**.
3. Kiểm tra exemplar filter (TraceBased/AlwaysOff), reservoir và SDK support.
4. Nếu dùng Collector, kiểm tra pipeline có nhận exemplar và exporter có hỗ trợ.
5. Với Prometheus pull exporter, xác minh `enable_open_metrics`, Content-Type/Accept, metric type support.
6. Với native histogram, xem giới hạn exemplar của exporter version.
7. Query `/api/v1/query_exemplars` bằng metric name/time range thật.
8. Nếu không có, phân loại **NOT_SUPPORTED/NOT_GENERATED/DROPPED/NOT_STORED** thay vì đoán.

### 17.9. Trường hợp G — exemplar có nhưng trace mất

`/api/v1/query_exemplars` có:

```json
{"labels":{"trace_id":"4d2f8a2f34b83fc4fb8b39fbb2a58242"}}
```

Nhưng Grafana click báo “trace not found”. Kiểm tra Tempo/Jaeger pipeline, sampled trace export, retention, tenant headers, role permissions và Grafana link label mapping. Không sửa histogram buckets/PromQL `rate` khi exemplar đã được stored đúng.

### 17.10. Khi sự cố chỉ xuất hiện sau upgrade

Các thay đổi cần so diff:

- SDK exporter temporality default.
- Collector component name/setting deprecations.
- Translation strategy và name escaping.
- Resource promotion defaults, Scope info.
- Prometheus native histogram/OTLP receiver capabilities.
- Exemplar storage/retention và Grafana datasource settings.
- Processor order và concurrency/queue semantics.

Rollback config có thể đưa **samples mới** quay về schema cũ nhưng không tự rename series/metadata đã ghi trong thời gian upgrade.

## 18. Rollout, bảo mật và trách nhiệm dữ liệu khi liên thông

### 18.1. Bắt đầu bằng canary

Không bật OTLP receiver công khai hoặc đổi translation/temporality cho toàn bộ services cùng lúc. Một trình tự:

1. Chốt **expected source streams** và golden dataset.
2. Chọn một canary service/instance trong lab hoặc staging.
3. Giữ một ingestion path rõ; không dual-write trùng series vào cùng backend.
4. Cấu hình OTLP receiver/protocol/SDK/Collector theo version cụ thể.
5. Test label identity/values/histograms.
6. Test exemplar/tracing nếu có yêu cầu.
7. So dashboards/alerting rules trước sau, đo cardinality và ingestion errors.
8. Rollout rộng dần sau khi đủ bằng chứng; ghi rollback.

### 18.2. Cấp quyền cho OTLP receiver

Prometheus OTLP receiver tắt mặc định để giảm nguy cơ nhận push không được xác thực. Khi bật `--web.enable-otlp-receiver`, cần:

- Bind/ingress network giới hạn tới SDK/Collector được phép.
- TLS termination/mTLS hoặc auth proxy/ingress phù hợp.
- Tenant/instance/resource identity từ nguồn đáng tin.
- Rate limits/quotas khi receiver/backend hỗ trợ.
- Logs/metrics về rejected points, overload, out-of-order.

Không dựng endpoint ghi metrics trên Internet không có auth và kỳ vọng `service.name` label là bảo mật.

### 18.3. Data labels và exemplar có thể chứa PII

OTel Resource/DP attrs có thể chứa tenant/project identifiers; exemplar filtered attrs có thể chứa request-level fields mà team đã loại khỏi primary metrics labels. Phải audit:

```text
Source instrumentation attributes
→ Collector processors/redaction
→ Prometheus metric labels
→ target_info labels
→ exemplar filtered attributes
→ tracing backend spans/logs
→ Grafana permissions
```

Không nghĩ loại `user.email` khỏi metric labels đã làm dữ liệu biến mất ở exemplar/trace.

### 18.4. Đừng dùng Trace ID làm authorization

Trace ID là khóa tra cứu, không phải token xác thực. Viewer có trace ID vẫn cần quyền tenant/role để mở trace. Grafana datasource nên map tenant/auth headers đúng và không tạo URL public vô hạn.

### 18.5. Canary so resource promotion/cardinality

Trước khi thêm label `k8s.pod.uid` hoặc `service.version` lên mọi metric series, đo:

- Số active series tăng thêm.
- Số label values mới/series churn khi rollout.
- TSDB head memory/index/remote-write cost.
- CPU/query fan-out cho dashboards.
- Có nhu cầu filter mỗi metric theo label đó thật không?

Nếu chỉ dùng để diễn giải service metadata tại query time, `target_info` có thể giảm số labels lặp lại nhưng join queries cũng có tradeoffs.

### 18.6. Release schema contract

Một thay đổi cần review như API schema migration khi ảnh hưởng:

| Thay đổi | Ảnh hưởng |
|---|---|
| `service.instance.id` | New series identity, single-writer correctness |
| Translation strategy | Metric names/label keys, dashboards |
| Source temporality | Counter values/rate, reset |
| Histogram instrument type | Classic vs native query/API |
| Resource promotion | Series cardinality/identity |
| Exemplar policy | Sampled trace links, privacy/cost |
| Collector processors | Data drop/rename/aggregation semantics |
| Tracing backend routing | Grafana trace lookup/tenant access |

### 18.7. Rollback không tự sửa lịch sử

Nếu một release đã viết Counter delta như cumulative trong hai giờ, rollback chỉ sửa samples mới. **Không tự sửa lịch sử sai** trong Prometheus TSDB. Có thể cần đánh dấu giai đoạn bị ảnh hưởng, loại khỏi SLO evaluation theo policy, hoặc backfill từ nguồn lưu raw events hợp lệ với API receiver hỗ trợ.

Nếu hai versions cùng gửi time series trùng identity vào một backend khi rollback, có thể tạo thêm duplicate/out-of-order. Kế hoạch release phải nói rõ **ai là writer** trước/sau cutover.

### 18.8. Checklist điều hành sự cố

Trong incident, hãy ghi:

```text
START: thời điểm release/khởi phát
AFFECTED: services/instances/clusters/metrics/tenants
PATH: OTLP direct / Collector pull / Remote Write
TRANSPORT: requests/retries/rejections
IDENTITY: affected label sets và sources
SEMANTICS: Counter/Gauge/hist type-unit-temporality
EXEMPLAR: present/missing/not supported
TRACE: trace backend accessible/tenant/timestamp
MITIGATION: rollback/config patch/limit ingestion
DATA QUALITY: khoảng dữ liệu sai/thiếu, RPO và SLO impact
OWNER: app, Collector, Prometheus, Grafana/trace teams
```

Không chỉ ghi “Grafana đã hiện biểu đồ trở lại”; cần lưu lại trạng thái dữ liệu có thể dùng để ra quyết định hay chưa.

## 19. Lab: xác minh source → Collector/Prometheus → Grafana/tracing

> **Thực hành trong môi trường lab được ủy quyền**, không gửi dữ liệu test vào receiver production. Nội dung này mô tả quy trình và cấu hình ví dụ; các lệnh/queries không được khẳng định đã chạy trên cluster thật. URLs `prometheus-lab`, `otel-collector`, `tempo-lab` là placeholder trong network lab riêng. Tùy nhu cầu, chọn **một** đường A hoặc B hoặc C để chạy; không cần triển khai cả ba và không dual-write trùng data vào cùng backend.

### 19.1. Sơ đồ lab khuyến nghị: OTLP HTTP direct

```text
                    Metrics
checkout canary SDK ------------> Prometheus OTLP receiver
    │                                   │
    │                                   ▼
    │                             TSDB + exemplars
    │                                   │
    │                                   ▼
    │                               Grafana
    │                                   │ link trace_id
    │  Traces                           ▼
    └-----------------------------> Tempo / Jaeger
```

Nếu muốn kiểm tra Collector, thêm nó giữa SDK và Prometheus để tạo **luồng B**; không thay đổi cùng lúc SDK, Collector, receiver và Grafana để dễ khoanh vùng lỗi.

### 19.2. Chuẩn bị thành phần

- Một Prometheus server có OTLP receiver của phiên bản hỗ trợ, ở network lab riêng.
- Một ứng dụng canary có **OpenTelemetry SDK Metrics và Traces**, xuất Counter, Gauge, Histogram; có cách tạo requests có kiểm soát.
- Tùy chọn OpenTelemetry Collector có `otlp` receiver và `otlp_http`/`prometheus` exporter được distro hỗ trợ.
- Grafana Prometheus datasource trỏ Prometheus lab; tracing datasource trỏ Tempo/Jaeger lab nếu cần kiểm tra exemplar→trace.
- Quyền xem Prometheus HTTP API và logs/counters SDK/Collector; không cần quyền admin production.

Nếu không có tracing backend, có thể kiểm tra **exemplar metadata** bằng Prometheus API nhưng không đánh dấu trace lookup là PASS.

### 19.3. Config Prometheus lab

Một file cấu hình minh họa:

```yaml
global:
  scrape_interval: 15s

otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  keep_identifying_resource_attributes: true
  promote_resource_attributes:
    - k8s.cluster.name
    - deployment.environment.name

storage:
  tsdb:
    out_of_order_time_window: 30m

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Khởi động:

```bash
prometheus \
  --config.file=/tmp/prometheus-otel-lab.yml \
  --storage.tsdb.path=/tmp/prometheus-otel-lab-data \
  --web.listen-address=:9090 \
  --web.enable-otlp-receiver
```

Giá trị `out_of_order_time_window: 30m` chỉ phục vụ quan sát khả năng chịu arrival disorder trong lab. Nó **không cần thiết cho mọi kiến trúc**; production chọn dựa trên jitter/batching thực, tài nguyên và chính sách chấp nhận lỗi.

### 19.4. SDK metrics configuration đúng endpoint

Với exporter chuẩn theo OTLP specification:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=web,service.instance.id=checkout-0,k8s.cluster.name=lab-eu,deployment.environment.name=staging"
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus-lab:9090/api/v1/otlp
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

**Chỉ cho lab metrics direct**: nếu SDK cũng xuất traces, biến `OTEL_EXPORTER_OTLP_ENDPOINT` ở trên có thể khiến traces cố đi tới **Prometheus**, nơi không có OTLP traces receiver. Khi chạy đồng thời metrics và traces, hãy dùng **signal-specific endpoints**:

```bash
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus-lab:9090/api/v1/otlp/v1/metrics
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf

export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

Nếu không cần traces trong một test chỉ metrics, có thể đặt `OTEL_TRACES_EXPORTER=none`; nhưng khi đó **không thể kỳ vọng** trace lookup thật từ exemplars. Với end-to-end exemplar, tracing pipeline phải hoạt động.

### 19.5. Bắt đầu với một nguồn Golden

Tạo một canary có:

```text
Resource:
  service.name         = checkout
  service.namespace    = web
  service.instance.id  = checkout-0
  k8s.cluster.name     = lab-eu

Counter:
  100 → 160 → 220 (cumulative snapshots)
  route=/checkout, status=success

Gauge:
  12 → 9 → 15
  queue=payments

Histogram:
  100 observations, bounds [0.1,0.3] seconds
  per-bucket counts [40,50,10], sum=17.3 seconds
```

Canary có thể là một ứng dụng test có instrument support; không cần sinh raw OTLP protobuf thủ công khi SDK có thể phát metrics đúng. Nếu values thực không thể được ép chính xác, ghi **ground truth từ application event logs** và dùng tolerance phù hợp; không tuyên bố đã tạo đúng số liệu khi không có nguồn chứng minh.

### 19.6. Chốt timeline test

```text
t0:   xác nhận config & scrape/receiver healthy
t1:   bắt đầu canary load, record source Resource/labels
t2:   phát Counter/Gauge/Histogram measurements, có sampled trace
t3:   đợi > SDK export interval + Collector batch/retry SLA
t4:   query Prometheus metric name/label sets
t5:   query raw values/timestamps/Histogram
t6:   query exemplars và trace backend
t7:   so golden vs actual, ghi PASS/FAIL
```

Không dùng query_range evaluation step làm “ground truth event timestamps”. Bảng timeline do test harness tạo phải nêu **UTC** để tránh lệch múi giờ.

### 19.7. Bước 1 — xác nhận receiver và SDK gửi

```bash
prometheus --version
promtool check config /tmp/prometheus-otel-lab.yml

curl -fsS 'http://prometheus-lab:9090/api/v1/status/flags'
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
```

Kiểm tra Prometheus logs nhận OTLP, exporter SDK/Collector không báo HTTP 404/401/415/partial-success rejection. Không dùng `curl -I` vào `/api/v1/otlp/v1/metrics` để kết luận endpoint nhận metrics đúng, vì OTLP receiver cần **POST protobuf**.

### 19.8. Bước 2 — xác minh metric names

Với Prometheus:

```bash
curl -G 'http://prometheus-lab:9090/api/v1/label/__name__/values'
```

Tìm `demo_requests_total`, `demo_queue_depth`, `demo_request_duration_seconds_*` **theo mapping version đã chọn**. Nếu tên không trùng, kiểm tra translation strategy, unit, monotonic property và histogram representation trước khi thay query.

### 19.9. Bước 3 — xác minh job/instance và Resource labels

```promql
demo_requests_total{job="web/checkout"}

target_info{job="web/checkout"}

count by (job, instance) (
  demo_requests_total{job="web/checkout"}
)
```

Với một instance canary, mong đợi **một** bộ job/instance cho Counter stream đó; nếu resource missing, có thể thấy labels khác. So `target_info` và Prometheus config cho resource promotion.

### 19.10. Bước 4 — so số liệu Counter/Gauge

```promql
demo_requests_total{job="web/checkout",instance="checkout-0"}

demo_queue_depth{job="web/checkout",instance="checkout-0"}

resets(demo_requests_total{job="web/checkout",instance="checkout-0"}[15m])
```

Lưu raw samples và timestamps; expected Counter 100/160/220 hoặc phép biến đổi cumulative có căn cứ. Nếu có reset do canary restart, ghi `StartTimeUnixNano`. Nếu `resets>0` khi không restart, điều tra collisions/duplicate sources.

### 19.11. Bước 5 — so histogram

```promql
demo_request_duration_seconds_bucket{job="web/checkout",instance="checkout-0"}

demo_request_duration_seconds_sum{job="web/checkout",instance="checkout-0"}

demo_request_duration_seconds_count{job="web/checkout",instance="checkout-0"}
```

Kỳ vọng golden classic:

```text
le=0.1  40
le=0.3  90
le=+Inf 100
count   100
sum     17.3
```

Nếu những metrics này không có, kiểm tra output có native histogram `demo_request_duration_seconds` hoặc metric name được dịch khác. Không báo “mất histogram” chỉ vì thiếu `_bucket`.

### 19.12. Bước 6 — query exemplar

```bash
curl -G 'http://prometheus-lab:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_request_duration_seconds_bucket{job="web/checkout",instance="checkout-0"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
```

Thay times với canary run thực tế. Đối chiếu:

```text
seriesLabels.instance = checkout-0
exemplar.value        = expected measurement unit
exemplar.timestamp    = measurement time
exemplar.labels.trace_id = trace test ID
```

Nếu no exemplars, không tự tắt sampling/verification ở production; kiểm tra `TraceBased`/reservoir và protocol. Có thể cần tạo nhiều canary observations với sampled span để có exemplar được chọn.

### 19.13. Bước 7 — click trace trong Grafana

Trong Grafana:

1. Chọn **Prometheus datasource** có exemplar API support.
2. Mở Explore/Time series panel với metric phù hợp và test time range.
3. Bật exemplar display nếu phiên bản/UI yêu cầu.
4. Cấu hình exemplar trace ID label `trace_id` liên kết với Tempo/Jaeger datasource.
5. Click exemplar và ghi trace ID được mở.
6. Đối chiếu trace ID với Golden/Prometheus exemplar; trace backend phải có span tương ứng.

Nếu trace không tìm được, xem traces pipeline, retention, tenant/auth và sampling. Không đánh dấu pass chỉ vì biểu đồ có chấm exemplar.

### 19.14. Bước 8 — thử hai instances để phát hiện collision

Thêm `checkout-1` với:

```text
same service.name=checkout
same service.namespace=web
different service.instance.id=checkout-1
```

Query:

```promql
count by (job, instance) (
  demo_requests_total{job="web/checkout"}
)
```

Mong đợi có hai instances khác nhau, không có series mất `instance`. Tạo traffic khác nhau ở A/B và xác minh Counter rates per-instance, không chỉ tổng `sum by(job)`.

### 19.15. Bước 9 — thử một lỗi schema được kiểm soát

Trong một canary/receiver lab **tách biệt**, đổi translation strategy có chủ đích; ghi:

```text
Before: __name__=demo_requests_total
After : __name__="demo.requests" (nếu NoTranslation)
```

Xem query cũ rỗng, query mới xuất hiện; đừng sửa cả production dashboards. Sau test, khôi phục config version cũ và ghi nhận data đã tạo dưới identity thử nghiệm để không nhầm khi đối chiếu.

### 19.16. Bước 10 — thử delta temporality

Trong lab tách biệt, để SDK phát Delta Sum hai lần 60. Kiểm tra:

1. Translator có yêu cầu cumulative không?
2. Delta-to-cumulative converter được bật ở **một** hop được hỗ trợ?
3. Sau conversion, raw Counter tăng từ baseline đúng thay vì bị giữ nguyên 60/60?
4. Nếu stateful converter restart, có reset hợp lệ được ghi lại không?
5. Query `rate`/`increase` có phản ánh khoảng lưu lượng mong đợi không?

Nếu phiên bản đích chưa hỗ trợ conversion, ghi **NOT_SUPPORTED** và cấu hình source phát cumulative; không tùy tiện bơm delta vào backend không nhận.

### 19.17. Biên bản lab đầy đủ

| Kiểm tra | Expected | Actual | PASS/FAIL |
|---|---|---|---|
| OTLP receiver reachable | POST success, no reject | (Điền từ logs/metrics) | |
| Metric name | Theo strategy đã chốt | | |
| Job/instance | web/checkout, checkout-0 | | |
| Resource cluster | lab-eu qua promote hoặc target_info | | |
| Counter raw values | 100/160/220 nếu cumulative | | |
| Gauge snapshots | 12/9/15 đúng window | | |
| Hist buckets | 40/90/100 | | |
| Hist count/sum | 100/17.3 seconds | | |
| Exemplar stored | Theo eligible sampled measurement | | |
| Exemplar series identity | checkout-0/route/status đúng | | |
| Trace lookup | Same trace ID, backend query returns span | | |
| No duplicate writers | checkout-0/checkout-1 tách | | |
| No privacy leak | Không có PII trong labels/exemplars | | |

Nếu pipeline không hỗ trợ exemplar type đã chọn, ghi **NOT_SUPPORTED** kèm version/documentation và chọn một path khác nếu feature là yêu cầu bắt buộc.

### 19.18. Tiêu chí nghiệm thu lab

Người học phải giải thích được:

- Vì sao HTTP 200 không đủ và vì sao `up` không tương đương với OTLP push health.
- Cặp `job`/`instance` đến từ Resource nào, Scope có ảnh hưởng identity ra sao.
- Tên metric được dịch theo strategy nào, có suffix và unit gì.
- Vì sao Counter delta 60/60 không được dùng thẳng làm cumulative.
- Vì sao histogram OTel [40,50,10] thành Prom [40,90,100].
- Vì sao `target_info` có nhãn mà metric gốc không có.
- Vì sao có exemplar nhưng không có trace, hoặc có trace mà không có exemplar.
- Cách trình bày **bằng chứng API** cho cả series identity, values và exemplar trace ID.

## 20. Hai mươi bài tập có lời giải

**Giả định chung:** Prometheus server hỗ trợ OTLP HTTP receiver và translation strategy đã được xác nhận, trừ khi câu hỏi có ngữ cảnh khác. Bộ Golden gồm Resource `web/checkout`, instance `checkout-0`, Counter `demo.requests`, Gauge `demo.queue.depth`, histogram `demo.request.duration`, exemplar `0.27s`. Những ví dụ không phải kết quả đã chạy trên production.

### 20.1. Bài 1 — HTTP 200 đã đủ nghiệm thu?

SDK gửi một OTLP HTTP request tới Prometheus, nhận response HTTP 200. Team đánh dấu integration PASS, không query Prometheus.

**Hỏi:** thiếu những kiểm tra nào?

**Lời giải:** ít nhất phải xác minh **không bị partial reject**, đúng metric name/label sets, đúng Counter/Gauge/histogram values/timestamps và exemplar/trace link nếu thuộc yêu cầu. HTTP success chỉ là một chỉ báo transport; receiver có thể translate sai/thiếu Resource hoặc schema mismatch.

### 20.2. Bài 2 — base URL và signal-specific URL

Đặt:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp
```

Theo OTLP spec, SDK sẽ tự nối `/v1/metrics` không?

**Lời giải:** **không** đối với biến **metrics-specific endpoint**; exporter dùng URL đó **as-is**. Nếu muốn dùng base và append, đặt `OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus:9090/api/v1/otlp`; nếu dùng `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` thì đặt full `.../api/v1/otlp/v1/metrics`. Xác minh SDK language/version cụ thể.

### 20.3. Bài 3 — Prometheus OTLP HTTP có phải gRPC?

Prometheus chạy `--web.enable-otlp-receiver`, web listener 9090. SDK mặc định gửi OTLP/gRPC tới `prometheus:9090`, nhưng không có metrics. Vì sao?

**Lời giải:** built-in OTLP receiver của Prometheus trong guide nhận **OTLP/HTTP** tại `/api/v1/otlp/v1/metrics`. Cần cấu hình `http/protobuf` và đúng URL, hoặc gửi qua Collector gRPC receiver rồi export OTLP/HTTP. Port của Prometheus web server không tự là gRPC receiver.

### 20.4. Bài 4 — job/instance từ Resource

OTel Resource:

```text
service.namespace = web
service.name = checkout
service.instance.id = checkout-0
```

Prometheus OTLP receiver thường tạo nhãn gì?

**Lời giải:** `job="web/checkout"` và `instance="checkout-0"`; cùng metric name và datapoint attributes tạo series. Nếu đang dùng route khác, verify actual label mapping trên receiver trước khi so.

### 20.5. Bài 5 — hai Pods dùng chung instance ID

`checkout-0` và `checkout-1` đều khai `service.instance.id="checkout"`, có cùng DP attributes. Prometheus có thể nhận một series duy nhất. Hãy nêu hai triệu chứng có thể xảy ra.

**Lời giải:** Counter values xen kẽ gây resets giả/sai `rate`, và duplicate/out-of-order samples hoặc rejected writes. Cần **unique Resource identity** cho mỗi logical writer; không đơn giản thêm query `sum` để chữa.

### 20.6. Bài 6 — không thấy `k8s_cluster_name` trên metric

`target_info{k8s_cluster_name="lab-eu"}` tồn tại, nhưng:

```promql
demo_requests_total{k8s_cluster_name="lab-eu"}
```

rỗng. Có nghĩa metric đã bị mất không?

**Lời giải:** không nhất thiết. Resource attr có thể chỉ nằm ở `target_info` theo default, chưa promote. Query `demo_requests_total` không có matcher cluster, hoặc dùng join `target_info` theo `on(job, instance) group_left(k8s_cluster_name)`. Nếu cần filter trực tiếp, cấu hình `otlp.promote_resource_attributes` có cân nhắc cardinality.

### 20.7. Bài 7 — Scope bị bỏ

Hai OTel instrumentation scopes phát cùng tên `cache.misses`, cùng Resource/DP labels. Exporter bật `without_scope_info`, output thành một label set. Rủi ro?

**Lời giải:** metrics khác Scope có thể **collision** vì Scope trước đó là một phần định danh OTel. Bỏ scope information chỉ an toàn khi bảo đảm metric names/labels unique bằng các cơ chế khác. Kiểm tra actual exporter mapping và duplicate samples.

### 20.8. Bài 8 — Counter cumulative

Golden Counter có raw values:

```text
10:00 100
10:01 160
10:02 220
```

Tính raw tăng và rate trung bình giữa hai điểm đầu/cuối, khi không có resets.

**Lời giải:** tăng `220-100=120 events` trong `120s`, rate trung bình = `1 event/s`. Nhưng `increase(...[5m])` có extrapolation theo query window nên không hứa trả đúng 120 nếu chỉ có ba samples trong hai phút.

### 20.9. Bài 9 — Counter Delta

SDK gửi `60`, `60` theo Delta Sum 1 phút. Receiver lưu chúng dưới dạng Counter cumulative `60,60`. Kết quả `rate` gần bằng 0. Lỗi ở đâu?

**Lời giải:** nhầm **delta temporality thành cumulative**. Cần delta-to-cumulative conversion tại một hop có state/identity đúng hoặc source phát cumulative. Không sửa bằng `sum()` PromQL trên hai points hay đổi tên suffix.

### 20.10. Bài 10 — Count samples khác Count events

Một SDK export ba Counter snapshots trong 2 phút; Collector Prometheus exporter được scrape 15 giây/lần và ghi ~8 samples cho cùng Counter. Có nghĩa ứng dụng thực hiện 8 requests?

**Lời giải:** không. Số **Prometheus samples** là số lần scrape đã ghi snapshots; số **events** phải rút ra từ Counter tăng (với reset correction khi cần). Một lần scrape có thể đọc lại cùng cumulative value; đừng dùng `count_over_time` để đếm requests.

### 20.11. Bài 11 — Gauge giảm có phải Counter reset?

`demo_queue_depth` có giá trị 12→9→15. Team dùng `resets(demo_queue_depth[5m])` rồi báo có một process restart.

**Lời giải:** sai semantics. Gauge được phép tăng/giảm tự nhiên, không phải Counter. Dùng `delta`, `max_over_time` hoặc `avg_over_time` cho câu hỏi phù hợp; nếu muốn xác định process restart, dùng dấu hiệu restart riêng, không dựa vào Gauge giảm.

### 20.12. Bài 12 — OTel histogram bucket counts

OTel Histogram có bounds [0.1,0.3] và per-bucket counts [40,50,10]. Hãy viết classic Prometheus buckets và count.

**Lời giải:**

```text
_bucket{le="0.1"}  = 40
_bucket{le="0.3"}  = 90
_bucket{le="+Inf"} = 100
_count             = 100
```

OTel per-bucket counts được **cộng dồn** thành Prometheus classic buckets. Không lấy `40+90+100` làm observations count.

### 20.13. Bài 13 — Mean latency và unit

Histogram cumulative `count=100` và `sum=17.3 seconds`. Mean latency của 100 observations là bao nhiêu?

**Lời giải:** `17.3/100=0.173s=173ms`. Trong một cửa sổ `rate`, mean latency tương ứng là `rate(_sum[5m])/rate(_count[5m])` khi dữ liệu cumulative, unit nhất quán; không dùng cumulative sum/count từ hai mốc khác nhau.

### 20.14. Bài 14 — Classic `_bucket` rỗng nhưng native histogram có

Query `demo_request_duration_seconds_bucket` trả empty, còn query `demo_request_duration_seconds` trả histogram samples. Có mất distribution không?

**Lời giải:** không, có thể output là **native histogram**. Kiểm tra `histogram_count(rate(...[5m]))` và `histogram_quantile(..., sum by(job)(rate(...[5m])))` theo native format. Không bắt backend tự sinh classic buckets.

### 20.15. Bài 15 — Metrics có nhưng không có exemplar

Collector prometheus exporter đang bật:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    enable_open_metrics: false
```

Prometheus scrape Count/Bucket thành công, `query_exemplars` rỗng. Có thể do đâu?

**Lời giải:** theo exporter README, exemplars chỉ được phát qua **OpenMetrics format**, nên cần bật `enable_open_metrics: true` và xác minh scrape content negotiation, SDK exemplar generation và Prometheus support. Chỉ đổi setting là **điều kiện cần, chưa đủ** nếu không có sampled measurement.

### 20.16. Bài 16 — TraceBased và sampled spans

Ứng dụng đo 10.000 requests nhưng tracing sampling gần như không tạo sampled spans. OTel `ExemplarFilter=TraceBased`; metrics vẫn đầy đủ nhưng exemplar rất ít. Có lỗi Counter không?

**Lời giải:** không. Counter/histogram aggregate mọi measurements phù hợp, còn exemplar filter chỉ đề cử các measurements trong context có sampled parent span. Reservoir còn giới hạn số exemplars. Không biến trace ID thành metric label hoặc bật trace sampling 100% production mà không đánh giá chi phí.

### 20.17. Bài 17 — Exemplars có nhưng trace backend rỗng

`/api/v1/query_exemplars` trả `trace_id=4d2f...`, Grafana hiển thị exemplar nhưng click tới Tempo báo “not found”. Kết luận gì?

**Lời giải:** metrics/exemplar pipeline **đã qua** các tầng nhất định; lỗi nằm ở **traces pipeline, backend retention, query scope/tenant, trace sampling hoặc Grafana link config**. Kiểm tra trace ID chính xác trong backend trước khi thay Histogram/PromQL.

### 20.18. Bài 18 — Exemplar chứa thông tin nhạy cảm

Team bỏ `user.email` khỏi metric labels qua View nhưng exemplar response vẫn có `filtered_attributes.user.email`. Tại sao?

**Lời giải:** OTel SDK có thể giữ attributes bị loại khỏi metric aggregation trong **exemplar filtered attributes**. Cần redaction/filtering riêng, giới hạn quyền đọc exemplars/traces hoặc tắt exemplar sampling theo policy; không coi metric label filtering đã loại dữ liệu khỏi toàn pipeline.

### 20.19. Bài 19 — Đổi translation strategy

Trước deploy, `demo.requests` được lưu dưới tên `demo_requests_total`. Sau bật `NoTranslation`, query cũ rỗng; query `{"demo.requests"}` có data. Có phải mất data?

**Lời giải:** có thể chỉ là **schema migration/metric identity mới**, không mất points. Cần kiểm tra names, units, type, labels, timestamps. Backfill/rename lịch sử không tự xảy ra; cập nhật dashboards/recording/alert rules và rollback plan.

### 20.20. Bài 20 — nhận dữ liệu out-of-order

Receiver thấy arrival thứ tự: t=10:02 v=220, sau đó t=10:01 v=160. Bạn bật `out_of_order_time_window=30m` rồi tuyên bố “đã chống duplicate metrics/HA”. Nhận định đúng không?

**Lời giải:** **không**. Out-of-order window cho phép một số samples tới muộn được ingest, nhưng **không** sửa duplicate writers, same-timestamp different values, delta conversion sai hay label collisions. Cần kiểm tra errors/rejections, source identity và backend acceptance.

### 20.21. Bài tổng hợp — chọn đường liên thông và bằng chứng

Một đội có:

```text
Source: 3 Pods checkout ở prod-eu, OTel SDK Metrics + Traces.
Prometheus: lưu Counter, Gauge, Histogram và exemplars.
Grafana: hiển thị p95 và click exemplar mở Tempo trace.
Collector: đang nhận OTLP gRPC, có transform resource attributes.
Yêu cầu: giữ service.instance.id, route/status, trace link; không lộ PII.
```

Đề xuất một kế hoạch kiểm chứng trước production.

**Lời giải mẫu:**

1. **Contract:** chốt `Resource(service.name,service.namespace,service.instance.id,k8s.cluster.name)`, metric names/types/units/temporality, DP attributes và exemplar policies.
2. **Transport:** dùng SDK→Collector `otlp` receiver→`otlp_http` exporter→Prometheus `--web.enable-otlp-receiver`; chọn full/base URL đúng, không dùng gRPC vào Prometheus HTTP.
3. **Identity:** xác minh ba distinct `instance` label sets, `target_info` và promoted cluster phù hợp. Không cho hai pods cùng instance ID.
4. **Numbers:** phát Counter cumulative/golden Gauge và histogram bucket test; xác minh raw samples `query_range` với timestamps, histogram count/sum/buckets, không so `rate` bằng exact difference khi window khác.
5. **Exemplars:** tạo sampled trace canary measurement có `trace_id` biết trước; kiểm tra `/api/v1/query_exemplars` có seriesLabels đúng và value/time hợp lý.
6. **Traces:** Collector traces pipeline gửi Tempo; Grafana Prometheus exemplar link map `trace_id` tới Tempo, click trả trace đúng.
7. **Privacy:** rà DP/resource labels, `target_info`, exemplar filtered attrs và traces; loại PII bằng policy phù hợp trước production.
8. **Cardinality:** so active series cho 3 Pods trước/sau promote, kiểm tra labels không có request_id/trace_id.
9. **Fault tests:** sai OTLP endpoint, duplicate instance ID, missing sampled span, Collector exporter failure; đảm bảo giám sát phát hiện.
10. **Rollout:** canary→staging→production, ghi PASS/FAIL từng lớp cùng version, sở hữu/rollback schema và dữ liệu sai lịch sử.

**Điều kiện pass:** metrics present **và** identities đúng, số liệu đúng, histogram hợp lệ, exemplars thực sự được lưu, Grafana tra được trace, và không có lộ PII hay duplicate time series không được xử lý.

## 21. Checklist nghiệm thu và tài liệu tham khảo

### 21.1. Transport và cấu hình đường liên thông

- [ ] Đã chọn **một đường ingest chính** cho từng logical metric stream, không dual-write trùng một series vào cùng backend.
- [ ] Prometheus/Collector/SDK versions và component availability được ghi trong biên bản.
- [ ] Nếu dùng OTLP trực tiếp, đã bật `--web.enable-otlp-receiver` và bảo vệ endpoint push khỏi truy cập không được phép.
- [ ] OTLP HTTP endpoint cuối đúng `/api/v1/otlp/v1/metrics` trên Prometheus receiver.
- [ ] Biết `OTEL_EXPORTER_OTLP_ENDPOINT` là **base URL** nối `/v1/metrics` còn `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` là **full signal URL** theo OTLP spec.
- [ ] Không dùng gRPC khi server chỉ hỗ trợ OTLP HTTP trên web listener.
- [ ] Có số liệu exporter success/fail/retry/partial reject; không dừng kiểm chứng ở HTTP 200.
- [ ] Collector `service.pipelines.metrics` thực sự tham chiếu receivers/processors/exporters cần thiết.
- [ ] Đã ghi transformations có thể làm đổi Resource/DP attributes, metric name, unit và temporality.
- [ ] Nếu dùng Collector `prometheus` exporter, Prometheus đã scrape đúng `/metrics` endpoint.
- [ ] Nếu yêu cầu exemplar qua Prometheus pull exporter, `enable_open_metrics` và exposition/content negotiation được kiểm chứng.
- [ ] Nếu dùng remote write, đã bật đúng receiver/protocol, không nhầm Remote Write path với OTLP HTTP path.
- [ ] TLS/auth/tenant/NetworkPolicy và quotas phù hợp; không expose unauthenticated ingest ra ngoài.

### 21.2. Resource, Scope và identity

- [ ] Đã kiểm tra `service.name`, `service.namespace` và `service.instance.id` có đầy đủ trong SDK Resource.
- [ ] Các instances khác nhau có **distinct logical identities**; không có duplicate writers cho một Prometheus label set.
- [ ] `job`/`instance` output đúng mapping của đường ingest được chọn.
- [ ] Đã so datapoint attributes `route`/`status` cùng labels cuối trong Prometheus.
- [ ] Không có nhãn mất/ngẫu nhiên hoặc attr collisions khi normalize dấu chấm→underscore.
- [ ] `Instrumentation Scope` không bị bỏ nếu cần phân biệt instruments cùng name.
- [ ] `target_info` xuất hiện với correct Resource info khi điều kiện generate thỏa.
- [ ] Những Resource attrs dùng để filter trực tiếp đã được promote **có chọn lọc** hoặc query join hợp lệ.
- [ ] Không nhầm Resource metadata trên `target_info` với labels trên từng DP metric.
- [ ] Không promote `trace_id`, `request_id` hay user IDs thành metric series labels.
- [ ] Đã kiểm tra scope/resource changes và rollout tạo series churn đúng contract.
- [ ] Không dùng một global processor để gắn sai cluster/tenant cho shared Collector nhận đa nguồn.
- [ ] Có inventory per-instance và per-environment/cluster/tenant để phát hiện collisions.

### 21.3. Metric names và số liệu

- [ ] Translation strategy được ghi rõ: `UnderscoreEscapingWithSuffixes` hoặc giá trị khác có lý do.
- [ ] Metric name inventory và query compatibility được xác minh sau đổi naming/UTF-8 policy.
- [ ] Metric type/monotonicity/unit thực tế đúng với instrument tại source.
- [ ] Counter temporality **cumulative/delta** được xác định và chuyển đổi ở đúng một hop nếu cần.
- [ ] Có kiểm tra Counter raw points/timestamps và resets hợp lệ, không nhầm multi-writer với restart.
- [ ] Không dùng `sum()` để “đổi delta thành cumulative” hoặc xử lý HA dedup.
- [ ] Không dùng `increase(...[5m])` như phép đếm raw events exact nếu query window/extrapolation khác golden interval.
- [ ] Gauge values được so với snapshots và timestamps nguồn, không coi Gauge giảm là Counter reset.
- [ ] Đã phân biệt số Prometheus scrape samples và số application events.
- [ ] Classic histogram OTel per-bucket counts được đổi thành cumulative `_bucket{le}` đúng.
- [ ] Histogram `_count`, `_sum`, `+Inf`, units và labels nhất quán cùng observation set.
- [ ] Native histogram có proper query riêng, không đòi phải có classic `_bucket`.
- [ ] PromQL `histogram_quantile` được hiểu là ước lượng theo bucket resolution.
- [ ] Không có unexplained duplicate/out-of-order/too-old rejects hoặc samples mất do retry limits.
- [ ] Timestamps được so với tolerance có căn cứ (nanoseconds vs milliseconds, push time vs scrape time).
- [ ] Float values được so với relative/absolute tolerance hợp lý; integers dùng exact khi không biến đổi.

### 21.4. Exemplars và traces

- [ ] SDK implementation có bật exemplar support phù hợp metric type.
- [ ] Biết filter `TraceBased`/`AlwaysOn`/`AlwaysOff` và reservoir có thể giữ ít exemplars.
- [ ] Có ít nhất một canary measurement được ghi trong context có **sampled trace** nếu test yêu cầu trace-linked exemplar.
- [ ] Không giả định mọi histogram observation đều được giữ làm exemplar.
- [ ] Exemplar không mang `trace_id` như primary metric series label.
- [ ] Pipeline/exporter hỗ trợ truyền exemplars trên **giao thức/metric type** đang dùng.
- [ ] Với Collector Prometheus exporter, OpenMetrics exposition/negotiation phù hợp; native-hist exemplar limitation được ghi theo version.
- [ ] Prometheus/backends có lưu và query exemplars; đã đối chiếu API `/api/v1/query_exemplars`.
- [ ] `seriesLabels` đúng metric name/instance/route/status/bucket identity của source.
- [ ] `exemplars[].labels.trace_id`/`span_id` khớp canary context, value/time phù hợp unit.
- [ ] Grafana Prometheus datasource có exemplar visualization và mapping `trace_id` đúng.
- [ ] Click exemplar mở **trace thật** ở Tempo/Jaeger/tracing backend cùng tenant/role.
- [ ] Nếu trace không có, đã điều tra traces pipeline/retention/sampling/auth riêng, không báo metrics sai vô cớ.
- [ ] `filtered_attributes` của exemplars không lộ PII/secrets dù đã loại DP metrics labels.
- [ ] Nếu một path không hỗ trợ native hist exemplars, ghi **NOT_SUPPORTED** rõ ràng và quyết định chọn kiến trúc khác nếu tính năng bắt buộc.

### 21.5. Rollout và vận hành

- [ ] Có Golden input data trước tích hợp cùng expected output label schemas.
- [ ] Có matrix PASS/FAIL cho transport, identity, Counter/Gauge/histogram, exemplars/tracing và privacy.
- [ ] Có settle window phù hợp export/batch/scrape intervals và retry behavior.
- [ ] Có test multi-instance và resource changes qua rollout.
- [ ] Đã so Prometheus/Collector rejection metrics, không chỉ dashboards.
- [ ] Có canary test trước khi bật trên toàn tổ chức.
- [ ] Có recording/alerting rule và Grafana query migration plan khi metric names đổi.
- [ ] Có rollback plan bao gồm config + source schema + trace datasource/tenant routing.
- [ ] Biết rollback không tự rename hay khôi phục lịch sử dữ liệu đã viết sai.
- [ ] Có báo cáo data quality và khoảng timestamps bị ảnh hưởng khi cần thay thế dữ liệu lịch sử.
- [ ] Đã phân công owner rõ cho instrumentation, Collector, Prometheus, Grafana và trace backend.

### 21.6. Bảng ghi nhớ một phút

| Bạn thấy | Hãy kiểm tra |
|---|---|
| OTLP POST success | Query receiver và kiểm tra partial success/rejections |
| Có metric nhưng mất `instance` | OTel Resource, Collector transforms, job/instance mapping |
| Thiếu `k8s_cluster_name` trên metric | `target_info` vs promoted resource |
| Counter values không tăng đúng | Delta/cumulative, start time, multi-writer, out-of-order |
| Gauge “đứng yên” | Export interval, Collector exporter caching, scrape timestamps |
| `_bucket` rỗng | Metric name translation, native histogram representation |
| Histogram p95 sai | Boundaries, units, bucket cumulative, query grouping |
| Exemplar không có | SDK filter/reservoir, exporter support, OpenMetrics/OTLP, API |
| Exemplar có, trace không tìm được | Tracing pipeline, Grafana link, tenant, retention |
| Metrics đúng nhưng cardinality tăng | Resource promotion, Scope labels, version/pod/trace IDs |

### 21.7. Năm quy tắc cốt lõi

**1. Danh tính của source phải được chứng minh ở Prometheus.** OTel Resource + Scope + datapoint attributes không tự bảo toàn nếu translator/processor làm mất keys. Trong Prometheus hãy xác minh metric `__name__` và toàn bộ label set, đặc biệt job/instance.

**2. Giá trị đúng đòi hiểu temporality và units.** Cumulative Sum, Delta Sum, Gauge, Histogram/ExponentialHistogram không thể được kiểm chứng chỉ bằng nhìn đường biểu đồ. Raw points, Counter resets, histogram count/sum/buckets và times phải được kiểm tra cụ thể.

**3. Exemplars nằm ngoài primary series labels.** `trace_id`/`span_id` thuộc exemplar metadata; exemplar sampling không đồng nghĩa trace sampling đầy đủ và không tạo exemplar cho mọi observation.

**4. Một exemplar có thể đúng mà trace lookup vẫn fail.** Prometheus exemplar storage và Tempo/Jaeger tracing pipeline là hai hệ thống khác. Cần link Grafana đúng, trace tồn tại, query scope/auth/retention hợp lệ.

**5. Nghiệm thu theo ba lớp, có bằng chứng.** Transport **PASS**, Metric schema/numbers **PASS**, Exemplar+Trace **PASS** khi được yêu cầu; nếu path không hỗ trợ, ghi rõ NOT_SUPPORTED, không đánh dấu xanh giả.

### 21.8. Tài liệu chính thức: Prometheus

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP HTTP receiver, `--web.enable-otlp-receiver`, Resource mapping, `target_info`, translation strategies, out-of-order và delta temporality.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `series`, `metadata` và `/api/v1/query_exemplars` (experimental).
- [Prometheus — UTF-8](https://prometheus.io/docs/guides/utf8/): name translation, quoted metric/label names và compatibility với OTel metrics.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name + labels tạo time-series identity.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, timestamps/lookback/staleness.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, `on`/`group_left`, histogram aggregation.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `histogram_quantile`, `histogram_count`/`histogram_sum`, `info`.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): histogram samples, schema và conversion/query.
- [Prometheus — Remote Write 1.0](https://prometheus.io/docs/specs/prw/remote_write_spec/) và [Remote Write 2.0](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): wire formats khác OTLP và compatibility.

### 21.9. Tài liệu chính thức: OpenTelemetry

- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): Resource/Scope, metric identity, temporality, single-writer, Gauge/Sum/Histogram/ExponentialHistogram và exemplar semantics.
- [OpenTelemetry — Metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/): ExemplarFilter (TraceBased/AlwaysOn/AlwaysOff), reservoir và nguy cơ filtered attributes chứa thông tin bị loại khỏi metrics.
- [OpenTelemetry — Prometheus/OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): conversion of Counter/Histogram/native hist/exemplar, `trace_id`/`span_id`, Resource/Scope mapping.
- [OpenTelemetry — OTLP Exporter Protocol](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): khác biệt endpoint base và per-signal URL, HTTP/gRPC và retry semantics.
- [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receiver/processor/exporter pipelines và config validation.
- [OpenTelemetry — Transforming telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/): processors thay Resource/attributes, filter, rename, tác động tới identity.
- [OpenTelemetry — Prometheus client libraries compatibility](https://opentelemetry.io/docs/compatibility/prometheus/client-libraries/): resource/target_info, Scope info, cumulative temporality.
- [OpenTelemetry — OTLP Metrics export to Prometheus](https://opentelemetry.io/docs/compatibility/prometheus/otlp-metrics-export/): cấu hình SDK/Prometheus OTLP ingestion, đối chiếu per-signal URL với OTLP specification.

### 21.10. Collector component docs và Grafana

- [OpenTelemetry Collector — Prometheus exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): `enable_open_metrics`, Scope/Resource mapping, `target_info`, `metric_expiration`, `send_timestamps` và native histogram exemplar limitation.
- [OpenTelemetry Collector — Prometheus remote write exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): exporter queue/WAL, config/version aliases, resource labeling.
- [OpenTelemetry Collector — OTLP HTTP exporter README](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/otlphttpexporter/README.md): signal endpoints, component naming và HTTP OTLP export.
- [Grafana — Configure Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): exemplars, trace ID label mapping và linking tới tracing datasource.
- [OpenTelemetry — Exemplars in Grafana (.NET example)](https://opentelemetry.io/docs/languages/dotnet/metrics/exemplars/): tạo exemplar trong sampled span context và visualization.

**Kết luận:** Liên thông OpenTelemetry–Prometheus chỉ được coi là thành công khi từ **một đo đạc cụ thể**, bạn lần theo được **Resource/Scope identity → Prometheus series labels → values và timestamps đúng → exemplar đúng series → trace tương ứng truy xuất được**. Ghi bằng chứng cho từng bước; một biểu đồ có dữ liệu không thể thay cho xác minh tính đúng đắn của dữ liệu.
