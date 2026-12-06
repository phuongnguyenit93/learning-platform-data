# Ranh giới giữa thu thập Prometheus và luồng metric OpenTelemetry

Một ứng dụng Java vốn xuất `/actuator/prometheus` để Prometheus scrape. Sau khi nhóm phát triển bật OpenTelemetry SDK và gửi OTLP metrics qua Collector, dashboard Grafana xuất hiện **hai lần** lưu lượng HTTP, một số metric đổi tên, còn alert `up == 0` không báo khi đường OTLP bị ngắt. Đội vận hành thắc mắc: “OpenTelemetry đã thay Prometheus chưa?”, “Có thể cấu hình Prometheus scrape Collector như cũ không?”, “Tại sao Counter và Histogram có giá trị khác?”

Câu trả lời là **phải tách ba phạm vi**: **instrumentation/metric semantics**, **transport/collection** và **lưu trữ–truy vấn–cảnh báo**. Prometheus thường **pull** metric từ endpoint exposition `/metrics` theo lịch `scrape_configs`; OpenTelemetry SDK thường **export/push** các metric points theo OTLP tới OpenTelemetry Collector, sau đó Collector xử lý/chuyển tiếp. Nhưng đây không phải hai hệ tuyệt đối loại trừ nhau: Collector có **Prometheus receiver** để scrape, **Prometheus exporter** để mở `/metrics`, **Prometheus Remote Write exporter** để push tới backend tương thích, còn các bản Prometheus hỗ trợ **OTLP HTTP receiver** để nhận metric points. Chọn đường nào phụ thuộc nguồn, semantic data và mục tiêu vận hành, chứ không chỉ đuôi URL.

Bài thuộc chương **OpenTelemetry** của module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ mô hình thu thập chuỗi thời gian, scrape/discovery/relabeling đến PromQL, rules, TSDB, Grafana, tối ưu hiệu năng và cardinality. Bài tập trung vào **ranh giới giữa mô hình Prometheus pull và pipeline metric OpenTelemetry**, đồng thời chỉ rõ cách chúng kết nối, cách bảo toàn semantics và cách kiểm chứng dữ liệu đã đi đúng đường.

**Nguyên tắc xuyên suốt:** **OTLP không phải Prometheus text exposition**, `/api/v1/otlp/v1/metrics` không phải `/metrics`, và **Prometheus Remote Write** là một giao thức khác OTLP. Một pipeline hoạt động đúng cần xác nhận **nguồn phát, giao thức, kiểu metric, temporality, identity/labels, trạng thái vận chuyển và điểm truy vấn**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Prometheus scrape**, **OpenTelemetry SDK → Collector OTLP**, **Remote Write** và **federation** ở mức vai trò và giao thức.
2. Đọc sơ đồ dữ liệu để xác định ai **pull**, ai **push**, dữ liệu đi qua đâu và **PromQL chạy ở đâu**.
3. Chọn đúng thành phần Collector: `prometheus` receiver, `otlp` receiver, `prometheus` exporter, `otlphttp`/`otlp` exporter và `prometheus_remote_write` exporter theo bản cài.
4. Hiểu ranh giới giữa **OTel Resource**, metric point attributes và Prometheus **labels/series identity**.
5. Nhận ra khác biệt `Counter` với OTLP `Sum (monotonic/cumulative hoặc delta)`, Gauge và Histogram.
6. Giải thích vì sao **delta → cumulative** phải lưu state hoặc dùng receiver/processor có tính năng tương ứng.
7. Cấu hình một pipeline **OTLP→Collector→Prometheus scrape**, một pipeline **Prometheus scrape→Collector→OTLP backend** và đường **OTLP trực tiếp vào Prometheus receiver**.
8. Nhận biết `OTEL_EXPORTER_OTLP_ENDPOINT` khác `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` về **cách ghép đường dẫn HTTP**.
9. Đo tính đúng của `rate`, error ratio, histogram quantile, nhãn `job/instance` và dữ liệu trùng từ hai đường thu.
10. Viết runbook xác minh từ instrumentation đến TSDB/query/alerting, không coi HTTP 200 hoặc Pod Ready là bằng chứng đầy đủ.

## 2. Bốn lớp cần tách khi nói “metric pipeline”

```mermaid
flowchart LR
    I["Instrumentation: Prom client / OTel SDK"] --> E["Exposure / Export: /metrics hoặc OTLP"]
    E --> C["Collection: Prom scrape hoặc OTel Collector"]
    C --> S["Storage / Query: Prometheus TSDB hoặc backend"]
    S --> V["PromQL / Grafana / Rules / Alerting"]
```

| Lớp | Prometheus-centric | OpenTelemetry-centric |
|---|---|---|
| Instrumentation | Client library tạo Counter, Gauge, Histogram | OTel API/SDK, instruments, aggregation, attributes |
| Exposition/transport | `/metrics` text/OpenMetrics/protobuf cho scrape | OTLP/gRPC hoặc OTLP/HTTP protobuf/JSON |
| Collection | Prometheus Server/Agent scrape theo `scrape_configs` | Collector receivers `otlp` hoặc `prometheus`, processors, exporters |
| Lưu trữ/query | Local Prometheus TSDB, remote storage | OTel **không mặc định cung cấp** một TSDB/PromQL backend |
| Truy vấn/alerts | PromQL/recording/alerting rules | Backend tương thích quyết định API/query/rules |

**Điểm cần nhớ:** **OpenTelemetry là bộ API/SDK, dữ liệu, giao thức và thành phần xử lý telemetry**, không đồng nghĩa có sẵn một “OpenTelemetry database” để Grafana query. Ngược lại, Prometheus cũng có thể **nhận** OTLP trực tiếp nếu bật receiver phù hợp, không bị giới hạn ở scrape.

### 2.1. Sơ đồ Prometheus pull truyền thống

```mermaid
flowchart LR
    PROM["Prometheus Server"] -->|GET /metrics mỗi 15s| APP["Ứng dụng / exporter: /metrics"]
    APP -->|HTTP response exposition| PROM
    PROM --> TSDB["Local TSDB"]
    TSDB --> PROMQL["PromQL, recording/alerting rules"]
    PROMQL --> G["Grafana/Alertmanager"]
```

Prometheus chủ động **discover targets** và tạo HTTP GET tới mỗi `/metrics` theo `scrape_interval`. Đích bị lỗi thường có `up=0` do **Prometheus sinh ra trong quá trình scrape**, không phải exporter phát. Prometheus giữ labels như `job,instance` sau relabeling và TSDB tự quản WAL/Head/blocks.

### 2.2. Sơ đồ OTel OTLP push điển hình

```mermaid
flowchart LR
    SDK["Ứng dụng + OTel SDK/MeterProvider"] -->|OTLP gRPC/HTTP push| COL["OTel Collector: otlp receiver"]
    COL --> PROC["Processors: memory, batch, filter"]
    PROC -->|OTLP hoặc Remote Write| BACK["Prometheus / backend metrics"]
    BACK --> Q["PromQL hoặc query API của backend"]
```

SDK dùng MetricReader/exporter để phát các datapoints theo `OTEL_METRIC_EXPORT_INTERVAL`. Collector nhận qua `receivers`, chuyển đổi/giới hạn bằng `processors` và gửi từ `exporters` trong `service.pipelines.metrics`. **Collector không tự chạy PromQL rules**, cũng không mặc định lưu TSDB dài hạn.

### 2.3. Không lẫn OTLP push với Pushgateway

Prometheus Pushgateway dành cho các trường hợp batch jobs ngắn hạn có ràng buộc riêng: các jobs push metrics tới Pushgateway, rồi **Prometheus vẫn scrape Pushgateway**. Nó **không phải OTLP receiver**, không thay OTel Collector hoặc Remote-Write receiver và có rủi ro stale metrics nếu không quản lý lifecycle. Một HTTP POST thành công vào Pushgateway không nói gì về OTLP compatibility.

## 3. Bảng giao thức: ai gọi ai, trên endpoint nào?

| Luồng | Bên khởi tạo | Giao thức/payload | Đích điển hình | Lưu ý |
|---|---|---|---|---|
| Prometheus scrape | Prometheus/Collector Prometheus receiver | GET exposition format | `http://app:8080/metrics` | Pull, target discovery, generated `up` |
| OTLP/HTTP metrics | OTel SDK/Collector exporter | POST OTLP protobuf/JSON | `http://collector:4318/v1/metrics` | Push, metric points + Resource/Scope |
| OTLP/gRPC metrics | OTel SDK/Collector exporter | gRPC OTLP MetricsService | `collector:4317` | Push qua gRPC, **không có đường /v1/metrics** |
| Prometheus OTLP receiver | OTel SDK/Collector exporter | POST OTLP/HTTP | `http://prometheus:9090/api/v1/otlp/v1/metrics` | Cần `--web.enable-otlp-receiver` |
| Prometheus Remote Write | Prometheus/Collector Remote Write exporter | POST PRW protobuf/Snappy | `https://receiver/api/v1/write` hoặc vendor path | **Không phải OTLP** |
| Federation | Prometheus tầng trên | GET exposition qua `/federate` và `match[]` | `http://leaf:9090/federate` | Pull snapshot từ Prometheus khác |
| Prometheus query | Grafana/client | GET/POST Prometheus HTTP API | `/api/v1/query` và `query_range` | **Truy vấn**, không phải ingest |

**Đừng suy cổng là giao thức.** 4317/4318 là conventions phổ biến của OTLP receiver, 9090 thường là Prometheus HTTP web, 8889 thường dùng cho Collector Prometheus exporter; **cổng có thể được đổi** theo config. Hãy kiểm tra cả `scheme`, path, HTTP method, content type và listener thật.

### 3.1. Một ứng dụng có thể có hai đường metrics

Một Java service dùng Micrometer xuất `/actuator/prometheus` và đồng thời bật OTel SDK metrics export. Khi cả hai đường được ingest vào cùng backend, **có thể trùng sự kiện/metrics** nếu instrumentation đo cùng HTTP requests. Nếu tên metric khác nhau do translation, duplicate có thể khó nhận diện; không có nghĩa có hai nguồn traffic thật.

**Quy tắc chuyển đổi:** chọn một canonical path cho mỗi metric stream/scope, ghi rõ nguồn, đơn vị, nhãn, cách tạo Counter/Histogram; kiểm thử dashboards/rules trước khi tắt đường cũ.

## 4. Điểm bắt đầu: metric được tạo khác nhau

Prometheus instrumentation thường cung cấp trực tiếp họ metric:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",code="200"} 1234
http_requests_total{service="checkout",code="500"} 7
```

OpenTelemetry code instrumentation tạo instruments (tên minh họa):

```text
MeterProvider
  └── Meter("checkout.http")
        ├── Counter("http.server.request.count", unit="{request}")
        ├── Histogram("http.server.request.duration", unit="s")
        └── ObservableGauge("app.queue.depth", unit="{item}")
```

SDK kết hợp instruments, **Views/aggregation**, Resource và datapoint attributes để tạo **OTLP Metric**. Nó không nhất thiết tự in `http_requests_total` trên `/metrics`. Nếu dùng Prometheus exporter, translation layer có thể đổi dấu chấm, thêm hậu tố type/unit và tạo metric family theo định dạng đích.

### 4.1. Instrument type không phải metric name

Một OTel `Counter` là API instrument về các lần tăng, nhưng OTLP truyền dạng **Sum có `is_monotonic=true` và aggregation temporality**. Mapping sang Prometheus Counter khi phù hợp có thể thêm suffix `_total` và unit suffix. Do đó:

- Metric name ở SDK có thể là `http.server.request.count`.
- Metric trong Prometheus sau translation có thể dùng underscores và suffix theo translator.
- Tên chính xác **phải được kiểm tra trong backend**, không đoán bằng cách tự thêm `_total`.

### 4.2. Metric semantics quan trọng hơn cùng tên

Nếu một hệ cũ định nghĩa `http_requests_total` là Counter cộng dồn, còn hệ mới tạo Sum **delta trong mỗi khoảng 15s**, **hai giá trị không thể ghép** chỉ vì tên đã được chuẩn hóa giống nhau. Phải chuyển temporality phù hợp hoặc dùng backend hiểu kiểu delta, nếu không `rate`/alert có thể sai.

## 5. Pull và push: ai biết target thất bại?

Prometheus scrape tạo **một mốc quan sát định kỳ cho mỗi target**. Nếu một scrape thất bại:

```promql
up{job="checkout",instance="checkout-1:8080"}
```

thường bằng `0` trong TSDB của Prometheus khi target vẫn thuộc scrape pool. Khi target biến khỏi discovery, series `up` có thể stale/biến mất; không phải lúc nào cũng có giá trị 0.

Trên luồng **OTLP push thuần túy**:

- Không có Prometheus scrape target cho từng SDK exporter.
- Prometheus **không tự tạo một `up{job="otlp-app"}` cho mỗi app OTLP**.
- Ứng dụng có thể ngừng export, Collector vẫn Healthy, receiver vẫn HTTP Ready.
- Dữ liệu vắng mặt phải được phát hiện qua **heartbeat/expected inventory, last-seen timestamp hoặc telemetry pipeline metrics**.

**Đừng chuyển alert `up == 0` sang hệ OTLP push mà cho rằng nó còn ý nghĩa nguyên bản.** Nó có thể giám sát **Collector `/metrics`** hoặc một proxy, chứ không phản ánh trực tiếp trạng thái SDK applications.

### 5.1. Biên giữa target labels và Resource identity

Prometheus gắn `job`/`instance` do scrape configuration và target relabeling. OTLP Resource có `service.name`, `service.namespace`, `service.instance.id`, `k8s.pod.name`, `deployment.environment.name`... Các thuộc tính Resource **không tự trở thành mọi label trên mọi series Prometheus**. Mapping phụ thuộc receiver/exporter và config promote attributes.

Đây là một nguyên nhân chính của dashboard trống sau migration: query `sum by(service)` không thấy nhãn `service`, dù SDK có `service.name`.

## 6. Collector: receiver, processor, exporter là ba vai trò khác nhau

```yaml
# Sơ đồ khái niệm: không phải pipeline triển khai đầy đủ.
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch: {}

exporters:
  debug: {}

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

**Khóa trong `receivers`/`processors`/`exporters` chỉ định nghĩa component; component **chỉ hoạt động** khi được tham chiếu trong `service.pipelines.metrics`. Pipeline traces và logs là **những signal pipelines khác**, không tự vào Prometheus TSDB metrics.

### 6.1. Ranh giới responsibility

| Component | Làm gì | Không tự làm |
|---|---|---|
| OTel SDK | Nhận measurements và xuất metric points | Cung cấp PromQL query server mặc định |
| Collector `otlp` receiver | Nhận OTLP/gRPC và/hoặc OTLP/HTTP | Scrape mọi exporter Prometheus |
| Collector `prometheus` receiver | Scrape Prometheus exposition endpoints | Đánh giá Prometheus recording/alerting rules |
| Collector processors | Transform/filter/batch/memory limiting | Cứu mọi dữ liệu đã bị drop hoặc sai temporality |
| Collector `prometheus` exporter | Mở endpoint `/metrics` cho Prometheus scrape | Tự lưu TSDB/PromQL |
| Collector `otlphttp` exporter | Gửi OTLP/HTTP tới đích hỗ trợ | Gửi Prometheus Remote Write |
| Collector `prometheus_remote_write` exporter | Chuyển OTel metrics sang PRW | Hỗ trợ mọi delta stream mà không cần chuyển đổi |
| Prometheus OTLP receiver | Nhận OTLP/HTTP metrics vào TSDB | Nhận OTLP/gRPC hoặc logs/traces trên cùng endpoint |

**Tính sẵn có của component phụ thuộc distribution/Collector version.** Collector `core`, `contrib` hoặc image tùy biến có danh sách components khác nhau; chạy `otelcol components`/`otelcol validate` theo bản cài nếu hỗ trợ, không giả định một khóa YAML được chấp nhận ở mọi image.

## 7. Ba kiểu kết nối thường gặp và điểm dừng quan sát

**Kiểu A — giữ Prometheus pull ở đích**

```text
OTel SDK → OTLP → Collector otlp receiver
       → Collector prometheus exporter :8889/metrics
       ← Prometheus GET /metrics mỗi 15s → local TSDB → PromQL
```

**Lợi ích:** Prometheus vẫn có scrape target để quan sát `up` của endpoint Collector. **Giới hạn:** `up=1` của Collector endpoint **không chứng minh** SDK gốc còn gửi điểm mới; exporter có thể trả 200 với dữ liệu cũ/tối thiểu hoặc không có metric ứng dụng.

**Kiểu B — chuyển Prometheus pull source vào OTel pipeline**

```text
Ứng dụng /metrics ← Collector prometheus receiver (scrape)
       → Collector processors → OTLP exporter → telemetry backend
```

**Lợi ích:** tận dụng exporters hiện có và xử lý/mở rộng bằng Collector. **Giới hạn:** đây không phải đầy đủ Prometheus Server: Collector Prometheus receiver **không hỗ trợ `rule_files`, `alerting`, `remote_read` hoặc `remote_write` trong phần scrape config**; không tự thay các local rules/TSDB/PromQL.

**Kiểu C — OTLP push vào Prometheus receiver**

```text
OTel SDK → OTLP/HTTP POST
       → Prometheus --web.enable-otlp-receiver
       → /api/v1/otlp/v1/metrics → local TSDB → PromQL
```

**Lợi ích:** không cần chuyển đổi thành exposition `/metrics` trước khi ingest. **Giới hạn:** bảo mật endpoint ingest, kiểm soát ordering/temporality và tái thiết kế giám sát absence vì không có `up` cho từng OTLP sender.

## 8. Chọn luồng theo yêu cầu hệ thống, không theo mốt công cụ

| Yêu cầu | Lựa chọn ưu tiên để đánh giá | Trade-off |
|---|---|---|
| Đã có exporters `/metrics`, recording/alerting rules Prometheus | Prometheus scrape như cũ | Đơn giản, target-based; giữ mô hình pull |
| Muốn thêm trace/log/metric từ OTel SDK vào một nơi | SDK → Collector OTLP → backend | Cần vận hành Collector và tính riêng khả năng từng signal |
| Muốn scrape exporters cũ rồi xuất OTLP | Collector Prometheus receiver → OTLP exporter | Không có rule engine/TSDB Server ở Collector |
| Muốn giữ Grafana Prometheus datasource và scrape Collector | OTel SDK → Collector Prometheus exporter → Prometheus scrape | Cần xử lý resource mapping, TTL/missing data |
| Muốn Prometheus local nhận OTLP trực tiếp | Prometheus OTLP HTTP receiver | Receiver phải bật và bảo vệ; xử lý push temporality/ordering |
| Backend chỉ nhận PRW | Collector Prometheus Remote Write exporter | Cần cumulative conversion và receiver/PRW compatibility |
| Cần lưu dài hạn/cross-cluster | Backend phù hợp với retention/HA/query, OTLP/PRW theo hỗ trợ | Không tự có distributed TSDB nhờ thêm Collector |

**Không có đường nào hoàn hảo cho mọi use case.** Trong một tổ chức, exporter legacy có thể tiếp tục bị scrape, ứng dụng mới dùng OTel SDK, nhưng cần **quy ước một authoritative ingestion path cho mỗi logical metric stream** để tránh nhân đôi.

## 9. Mẫu thực hành A — OTel SDK → Collector → Prometheus scrape

**Mục tiêu:** ứng dụng gửi OTLP/HTTP vào Collector; Collector phát lại metrics dưới Prometheus exposition tại `:8889/metrics`; Prometheus Server scrape endpoint này.

### 9.1. Cấu hình Collector cho lab

```yaml
# otel-collector-a.yaml — config minh họa với distribution có otlp, batch, prometheus.
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:
    timeout: 5s

exporters:
  prometheus:
    endpoint: 127.0.0.1:8889

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Ví dụ dùng **loopback trên cùng máy lab**. Với containers/Pods tách nhau, `127.0.0.1` ở ứng dụng không tự trỏ vào Collector khác Pod; cấu hình service DNS và bind address phù hợp, có TLS/auth/NetworkPolicy. Nếu dùng `otelcol-contrib` hoặc custom distribution, xác minh component `prometheus` exporter có trong binary.

### 9.2. Ứng dụng OTel SDK gửi tới Collector

```bash
# Dùng một ứng dụng đã tích hợp OTel SDK metrics exporter.
export OTEL_SERVICE_NAME=checkout
export OTEL_RESOURCE_ATTRIBUTES='service.namespace=commerce,service.instance.id=checkout-lab-1'
export OTEL_METRICS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:4318/v1/metrics
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

**15.000 là mili giây**, nghĩa là mỗi 15s bắt đầu kỳ export, không phải Prometheus `scrape_interval`. SDK thường có default 60s theo đặc tả/implementation tương ứng; việc đổi interval tác động tần suất network và CPU. Một số SDK/autoconfiguration frameworks cần cấu hình trong code hoặc dùng tên biến riêng; kiểm tra implementation cụ thể.

### 9.3. Prometheus scrape Collector exposition

```yaml
# prometheus.yml — trích đoạn cho Prometheus Server lab.
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: otel-collector-prometheus-exporter
    static_configs:
      - targets: [127.0.0.1:8889]
```

### 9.4. Kiểm chứng ba chặng

1. Ứng dụng có sinh metric mới qua OTel SDK không (debug exporter/logs có kiểm soát)?
2. Collector log có nhận OTLP data hay lỗi transform/export không?
3. `GET http://127.0.0.1:8889/metrics` có metric ứng dụng được dịch sang Prometheus không?
4. Prometheus có `up{job="otel-collector-prometheus-exporter"}=1` không?
5. Query **metric tên thật** trong Prometheus có sample mới theo kỳ xuất không?

```bash
curl -sS http://127.0.0.1:8889/metrics
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="otel-collector-prometheus-exporter"}'
```

**Cạm bẫy:** `up=1` chỉ xác nhận Prometheus scrape thành công **Collector exporter**. Nếu SDK không gửi dữ liệu 10 phút, Collector exporter có thể vẫn trả HTTP 200. Cần thêm **last-sample freshness/heartbeat** của ứng dụng.

### 9.5. Ranh giới loss/retry của mô hình này

Nếu SDK export gặp lỗi, data có thể bị mất tùy SDK queue/retry/lifecycle. Nếu Collector restart, exposition state có thể mất/được xây lại theo config. Nếu Prometheus scrape interval không khớp export interval, có thể thấy **giá trị lặp** hoặc thiếu points giữa hai kỳ scrape. Không coi Collector `prometheus` exporter là một TSDB với historical replay.

## 10. Mẫu thực hành B — Collector scrape `/metrics` rồi gửi OTLP

**Mục tiêu:** giữ exporters Prometheus legacy nhưng đưa metrics vào pipeline OTel để lọc/chuyển tiếp tới OTLP backend.

### 10.1. Cấu hình Collector

```yaml
# otel-collector-b.yaml — tùy distribution có prometheus receiver + otlphttp exporter.
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: node-exporter
          scrape_interval: 15s
          static_configs:
            - targets: [127.0.0.1:9100]

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
  batch:
    timeout: 5s

exporters:
  otlphttp:
    endpoint: http://127.0.0.1:4318

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [memory_limiter, batch]
      exporters: [otlphttp]
```

`otlphttp` exporter ở cấu hình này gửi tới **OTLP receiver** và dùng đường dẫn signal cụ thể theo cấu hình của chính Collector exporter. `endpoint` là ví dụ OTLP HTTP base; **không gửi payload này tới `/metrics` hoặc `/api/v1/write`**. Mọi target và backend trong mẫu đều dùng loopback **cùng host lab**; thay bằng DNS phù hợp nếu chạy phân tán.

### 10.2. Vì sao Collector Prometheus receiver không phải Server?

Nó hỗ trợ cấu hình scrape tương tự Prometheus, nhưng **không** cung cấp các tính năng Prometheus Server:

```yaml
# Các phần này KHÔNG được đặt vào scrape config của Collector prometheus receiver.
rule_files:
  - /etc/prometheus/rules.yml

remote_write: []
remote_read: []
alerting:
  alertmanagers: []
```

Đây là **anti-example**. Collector Prometheus receiver không phải rule evaluator và không có local Prometheus TSDB/query engine. Hãy để recording/alerting rules ở backend có PromQL/rule engine tương ứng.

### 10.3. Rủi ro khi scale nhiều Collector replicas

Prometheus receiver là **stateful** và scrape theo lịch. Nếu chạy **3 Collector replicas với cùng `scrape_configs`**, mỗi target có thể bị scrape **3 lần**, khiến exporter tốn tài nguyên và backend có thể nhận duplicate points/label collisions.

Giải pháp tùy kiến trúc:

- **Target sharding** thật: mỗi Collector nhận tập targets riêng.
- OpenTelemetry Operator **Target Allocator** ở môi trường Kubernetes khi phù hợp.
- HA replicas có nhãn nguồn riêng và downstream dedup nếu muốn redundancy thực.
- Đừng giả định scaling replicas của Collector tự chia đều targets.

### 10.4. Kiểm tra mất semantics khi chuyển Prometheus → OTLP

Prometheus Counter → OTLP monotonic cumulative Sum; Gauge → Gauge; classic Histogram được chuyển thành OTLP Histogram theo compatibility spec, cùng timestamps/attributes và target Resource tương ứng. Các label `job`/`instance` có thể trở thành **Resource identity**, không hiện nguyên dạng metric point attributes. **Không so payload YAML/JSON fields một cách máy móc**; so **semantic mapping**: metric name, unit, start/end, counter reset, buckets, Resource và datapoint attributes.

## 11. Mẫu thực hành C — gửi OTLP trực tiếp vào Prometheus

Prometheus hỗ trợ **OTLP HTTP metrics receiver** khi bật cờ:

```bash
# Chỉ triển khai vào lab và chỉ cho phép sender được ủy quyền.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-otlp-receiver
```

**Endpoint OTLP nhận metrics** của Prometheus là:

```text
POST http://127.0.0.1:9090/api/v1/otlp/v1/metrics
```

Đây là **OTLP/HTTP**; không hỗ trợ direct OTLP/gRPC tại HTTP route này. Cờ receiver bị **tắt mặc định** vì Prometheus không mặc định xác thực client push, do đó không bật công khai trên Internet. Đặt sau reverse proxy/TLS/auth hoặc giới hạn network phù hợp.

### 11.1. SDK set URL chính xác

```bash
export OTEL_METRICS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp/v1/metrics
export OTEL_SERVICE_NAME=payments
export OTEL_RESOURCE_ATTRIBUTES='service.namespace=commerce,service.instance.id=payments-lab-1'
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

SDK sẽ gửi OTLP protobuf metric messages qua HTTP POST. **Không gửi vào `/api/v1/write`** vì đó là Remote Write receiver; **không GET `/api/v1/otlp/v1/metrics`** vì đây không phải exposition path.

### 11.2. Prometheus config khi cần giữ một số Resource attributes

```yaml
# Ví dụ nếu bản Prometheus hỗ trợ otlp.promote_resource_attributes.
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - deployment.environment.name
    - k8s.cluster.name
```

Không promote **tất cả** resource attributes mặc định: `service.instance.id`, `k8s.pod.uid` và các identifiers động có thể làm tăng cardinality; nhưng bỏ identity cần thiết lại có thể tạo label collisions. Chọn có chủ đích và kiểm tra output ở TSDB.

### 11.3. Kiểm tra data ở Prometheus

```bash
curl -sS http://127.0.0.1:9090/-/ready
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=target_info'
```

Nếu SDK đã gửi data kèm Resource nhận dạng, `target_info` có thể xuất hiện. **Đừng dùng việc `target_info` tồn tại làm chứng cứ mọi metric đều được ingest đúng**: cần query metric app thực và so giá trị/timestamp với SDK. Nếu không có `target_info`, xem Resource identity, phiên bản, translator config và đường nhận, không kết luận receiver down ngay.

### 11.4. HTTP receiver không làm Prometheus thành OTel Collector đầy đủ

Prometheus nhận **metrics OTLP/HTTP** vào TSDB và cho phép PromQL/rules; không vì vậy mà biến thành OTLP logs/traces backend, không chạy Collector processors như `k8sattributes`/`memory_limiter` và không cung cấp ingestion authorization mặc định. Với production use case nhiều sender, tài liệu OTel khuyến nghị **Collector làm trung gian**, cho phép kiểm soát auth, transformations, retry/queue và scaling.

## 12. OTLP endpoint: quy tắc ghép đường dẫn dễ sai nhất

**Theo đặc tả OTLP Exporter hiện hành**:

- `OTEL_EXPORTER_OTLP_ENDPOINT` là **base URL** cho OTLP/HTTP. SDK **tự ghép** `/v1/metrics`, `/v1/traces`, `/v1/logs` theo signal.
- `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` là **URL riêng cho metrics**. SDK dùng **nguyên URL đó**, **không tự nối thêm** `/v1/metrics`.
- Cấu hình gRPC dùng **gRPC target**, không thêm path HTTP `/v1/metrics` vào endpoint.

| Biến và giá trị | URL thực mà SDK dùng cho metrics |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318` | `http://collector:4318/v1/metrics` |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://collector:4318/v1/metrics` | Chính URL đó |
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://prom:9090/api/v1/otlp` | `http://prom:9090/api/v1/otlp/v1/metrics` |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp/v1/metrics` | Chính URL đó |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp` | **Sai path** với SDK tuân thủ spec: thiếu `/v1/metrics` |
| `OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=grpc` + endpoint `collector:4317` | gRPC service method, không có HTTP path |

**Chú ý xung đột hướng dẫn:** một số ví dụ trong guide Prometheus ghi `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` dưới dạng base path và mô tả SDK tự thêm `/v1/metrics`; điều này **không khớp đặc tả OTLP Exporter per-signal endpoint hiện hành**. Trong bài này, sử dụng **URL đầy đủ** cho biến riêng và **base URL** cho biến chung; với SDK ngôn ngữ/version cụ thể, kiểm tra exporter logs/HTTP request thực trước khi kết luận. Tài liệu chuẩn: [OTLP Exporter — Endpoint URLs](https://opentelemetry.io/docs/specs/otel/protocol/exporter/#endpoint-urls-for-otlphttp).

### 12.1. HTTP 404, 405, 415 nói lên gì?

- **404**: route sai, receiver chưa bật, ingress rewrite sai; xác minh URL/path.
- **405**: HTTP method sai, chẳng hạn GET thay vì POST tới OTLP receiver.
- **415**: content type/encoding không được hỗ trợ; kiểm tra `application/x-protobuf` hoặc JSON OTLP theo endpoint.
- **400**: payload/schema/samples invalid hoặc temporality/translation error; đọc body/logs.
- **401/403**: auth/proxy/tenant sai; không tăng retry mù.
- **429/503**: receiver quá tải/throttling; cần backoff/queue/quotas và đánh giá mất dữ liệu.

**Không dùng curl POST với text `# HELP ...` làm phép kiểm thử OTLP.** Payload phải là **OTLP metrics message được encode đúng**. Test đơn giản nhất là dùng SDK/Collector debug exporter; curl chỉ phù hợp kiểm tra reachability/method, không chứng minh ingest hợp lệ nếu không có protobuf.

## 13. Remote Write là một đường khác OTLP

Khi backend metrics chỉ nhận Prometheus Remote Write, Collector có thể đóng vai trò **translator + sender**:

```mermaid
flowchart LR
    SDK["OTel SDK OTLP"] --> COL["OTel Collector otlp receiver"]
    COL --> PRW["prometheus_remote_write exporter: convert"]
    PRW -->|POST PRW protobuf + Snappy| RC["Remote Write receiver / TSDB"]
```

Mẫu với distribution hỗ trợ `prometheus_remote_write`:

```yaml
# otel-collector-d.yaml — cần receiver PRW và điều chỉnh auth/TLS cho production.
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:
    timeout: 5s

exporters:
  prometheus_remote_write:
    http:
      endpoint: http://127.0.0.1:9090/api/v1/write
      tls:
        insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus_remote_write]
```

Đích Prometheus phải bật `--web.enable-remote-write-receiver` **nếu dùng Prometheus Server làm receiver PRW**; cờ này **khác** `--web.enable-otlp-receiver`. `http.tls.insecure: true` chỉ dành cho **loopback HTTP lab không TLS**, do exporter mặc định yêu cầu TLS; production cần HTTPS với CA/certificate và authentication đúng thay vì sao chép lựa chọn này. Nhiều vendor backends có path khác; không sao chép `/api/v1/write` cho mọi service.

### 13.1. Chuyển đổi Delta trước khi gửi PRW

Theo tài liệu exporter Collector hiện hành, các stream **non-cumulative monotonic**, histogram và summary không tương thích có thể **bị drop** nếu không chuyển sang cumulative representation. Với nguồn gửi `Delta`:

- Dùng OTel SDK exporter `cumulative` nếu có thể và phù hợp.
- Hoặc dùng component **delta-to-cumulative** trong Collector có state, với thiết kế routing/HA phù hợp.
- Tránh thay giá trị delta 10, 15, 8 thành các Counter samples 10 → 15 → 8 rồi chạy `rate`: đó không phải cùng semantics.

**Không xem việc bật queue/retry đủ để sửa sai temporality.** Sự tương thích của native histogram, exemplars, metadata và PRW 2.0 còn phụ thuộc version/gates của exporter và backend.

### 13.2. Tên exporter theo version

Các bản OTel Collector cũ thường gọi component `prometheusremotewrite`; tài liệu đóng góp hiện hành sử dụng `prometheus_remote_write` và xem tên cũ là deprecated alias. **Đối chiếu binary thực** (component list/`validate`/docs của distribution) trước khi copy YAML. Tương tự, `http.endpoint` là cách mới, còn `endpoint` top-level có thể là compatibility legacy; không tuyên bố mọi version hỗ trợ cả hai.

### 13.3. Không có “one-size-fits-all replay”

Collector `batch` processor gom dữ liệu; sending queue/retry của exporter (khi bật/hỗ trợ) giảm mất dữ liệu khi lỗi tạm. Nhưng một queue memory không phải WAL bền vững; disk persistent queue hay WAL chỉ tồn tại khi cấu hình và supported. Khi receiver outage vượt buffer/retention, điểm có thể bị drop. **Mỗi chặng có policy riêng**, không mặc định OTel Collector có mức bảo đảm giống Prometheus TSDB WAL.

## 14. OTel Resource, datapoint attributes và Prometheus labels

Giả sử OTel resource:

```text
Resource:
  service.name = "checkout"
  service.namespace = "commerce"
  service.instance.id = "pod-42"
  k8s.namespace.name = "shop"
  k8s.pod.name = "checkout-7abc"
  deployment.environment.name = "production"

Metric: http.server.request.duration
Unit: s
Data point attributes:
  http.request.method = "GET"
  http.response.status_code = 200
```

Resource mô tả **nguồn phát**; datapoint attributes mô tả **chiều của phép đo**. Prometheus time series được định danh bằng **metric name + bộ label key/value**. Bộ chuyển đổi thường:

1. Ánh xạ `service.namespace/service.name` vào `job` (nếu namespace có giá trị).
2. Ánh xạ `service.instance.id` vào `instance`.
3. Chuyển **datapoint attributes** thành Prometheus labels theo translation strategy.
4. Đưa các Resource attributes khác vào `target_info` hoặc promote thành labels, tùy receiver/exporter.
5. Chuẩn hóa tên (thí dụ dấu chấm thành underscore) nếu translation strategy yêu cầu.

**Không giả định mọi Resource attribute tự có trên mỗi series.** Query `sum by(k8s_namespace_name)` sẽ không chạy như mong muốn nếu attribute chỉ ở `target_info` mà chưa join/promote.

### 14.1. `target_info` là bảng ghép metadata, không phải Counter ứng dụng

Prometheus OTLP receiver có thể tạo `target_info` cho các resource có `service.name` hoặc `service.instance.id` theo mapping, với `job`/`instance` dùng làm join keys. Một metric ứng dụng sau translation có thể trông như:

```text
http_server_request_duration_seconds_count{
  job="commerce/checkout",
  instance="pod-42",
  http_request_method="GET",
  http_response_status_code="200"
}

target_info{
  job="commerce/checkout",
  instance="pod-42",
  k8s_namespace_name="shop",
  deployment_environment_name="production"
} 1
```

**Đây là ví dụ nhãn và tên sau translation**, không phải lời hứa format cố định ở mọi phiên bản. Tên có thể phụ thuộc semantic conventions, translation strategy, SDK views và receiver version.

### 14.2. Query join khi resource chưa promote

```promql
rate(http_server_request_duration_seconds_count[5m])
  * on (job, instance) group_left (k8s_namespace_name)
  target_info
```

Điều kiện: `target_info` thực có label `k8s_namespace_name`, mỗi `job,instance` có **một matching info series**, và metric ứng dụng mang đúng join keys. Nếu có hai info series cùng keys trong lookback (chẳng hạn resource metadata thay đổi), PromQL many-to-many error có thể xảy ra. Trong bản hỗ trợ experimental `info()`, có thể dùng hàm này theo hướng dẫn Prometheus khi được bật; không xem mọi Prometheus bản cũ đều có hàm.

### 14.3. Promoting resource attributes có giá

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.namespace.name
    - deployment.environment.name
```

Mỗi label mới thêm vào mọi series có thể tăng **số tổ hợp labelsets** và RAM/index. Các nhãn như `user.id`/`session.id`/`request.id` tuyệt đối không nên promote như metric labels; vừa high cardinality vừa tiềm ẩn thông tin nhạy cảm. Với `service.instance.id`, thường cần identity đúng để tránh collision, nhưng lifecycle/churn phải được đo.

## 15. Ranh giới lớn nhất của Counter: cumulative và delta temporality

Prometheus Counter là chuỗi giá trị cộng dồn thường tăng theo thời gian, với restart/reset được `rate`/`increase` xử lý. OTel OTLP Sum có **hai thông tin độc lập**:

- **Monotonicity:** `is_monotonic=true` nghĩa là biến đếm tăng (không tính reset).
- **Temporality:** `CUMULATIVE` nghĩa là kể từ điểm start; `DELTA` nghĩa là trong từng khoảng quan sát.

Ví dụ một service xử lý:

```text
Tại timestamp     Sự kiện trong kỳ      Counter cumulative     OTLP Delta Sum
t=0                       0                    0                    —
t=15s                    10                   10                   10
t=30s                    20                   30                   20
t=45s                     5                   35                    5
t=60s                    15                   50                   15
```

**Sai** nếu đưa cột delta `10, 20, 5, 15` thẳng vào Prometheus như Counter liên tục rồi:

```promql
rate(http_requests_total[1m])
```

vì `rate` sẽ hiểu `20→5` là một **Counter reset**, không phải “15s vừa rồi có năm requests”. Khi chuyển delta sang cumulative đúng, chuỗi phải là `10,30,35,50` (nếu không có gaps/restarts và state được giữ).

### 15.1. Mô tả hai timestamp trong OTLP

Các datapoints Sum/Histogram OTLP có:

- `StartTimeUnixNano`: đầu chuỗi cộng dồn hoặc đầu interval của delta.
- `TimeUnixNano`: thời điểm kết thúc/quan sát.

Với cumulative, `StartTimeUnixNano` thường **giữ nguyên** tới khi reset/new process start; với delta, mỗi khoảng liên tiếp có start bằng end của khoảng trước.

```text
Cumulative:
(t0,t15] = 10
(t0,t30] = 30
(t0,t45] = 35

Delta:
(t0,t15] = 10
(t15,t30] = 20
(t30,t45] = 5
```

Start time giúp consumer nhận biết reset/gaps; khi translation làm mất start-time semantics, một phần khả năng phân biệt restart cũng có thể bị giảm.

### 15.2. Delta → cumulative là phép biến đổi có state

Một processor phải nhớ previous value/last timestamp **theo từng stream identity**, rồi cộng delta liên tiếp:

```text
State ban đầu: 0
Delta 10 → cumulative 10
Delta 20 → cumulative 30
Delta  5 → cumulative 35
Delta 15 → cumulative 50
```

Nếu gap ở interval hoặc restart nguồn, cách xử lý tùy semantics/implementation: có thể mở chuỗi mới, drop dữ liệu muộn hoặc báo lỗi. **Không được “sum hết mọi batch không cần identity”** vì hai services/instances bị gộp nhầm.

**Bản Prometheus hiện hành** có feature thử nghiệm `--enable-feature=otlp-deltatocumulative` để chuyển OTLP delta khi nhận; **kiểm tra tài liệu/`--help` theo phiên bản** và đánh giá mức ổn định trước khi dùng production. Nếu không bật/hỗ trợ, ưu tiên gửi cumulative từ SDK hoặc chuyển đổi ở Collector.

### 15.3. HA của delta converter phức tạp hơn HA scrape

Nếu hai Collector replicas xử lý các delta của **cùng một stream** luân phiên:

```text
t15 delta=10 → Collector A, state A=10
t30 delta=20 → Collector B, state B=20
t45 delta=5  → Collector A, state A=15
```

Không Collector nào có đầy đủ cumulative stream `10,30,35`. Cần **sticky routing theo stream identity**, sharding/aggregation state phù hợp hoặc chuyển cumulative ngay từ SDK. Mở thêm ba Collector Pods **không tự bảo đảm** tính đúng delta conversion.

### 15.4. Cùng một OTel Counter nhưng exporter khác có temporality khác

Hai SDK/exporter có thể có defaults khác nhau hoặc bị cấu hình:

```bash
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
```

```bash
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
```

Trong chuẩn SDK config, `cumulative`/`delta`/`lowmemory` là các preferences; việc áp từng loại instrument tùy spec và implementation. **Không đoán temporality chỉ từ tên instrument Counter**, đọc exporter config và debug datapoint thực.

## 16. Gauge: không dùng `rate` hoặc cộng nhầm đại lượng

OTel Gauge và Prometheus Gauge thể hiện giá trị quan sát tại một thời điểm:

```text
app.queue.depth = 18
process.memory.usage = 1073741824 bytes
node.temperature = 42.3 °C
```

Tùy nghiệp vụ:

- Tổng `queue_depth` các workers có thể dùng `sum` để biết tổng backlog.
- `max` cho biết worker có queue lớn nhất.
- `avg` nhiệt độ chỉ có ý nghĩa nếu đang so cùng đơn vị/thiết bị.
- `rate(queue_depth[5m])` **không** biến thành số jobs/second processed; đó là tốc độ **thay đổi độ sâu queue**, khác throughput thật.

**Ranh giới:** Collector `batch` processor không biến Gauge thành Counter, và việc đổi tên `queue_depth_total` cũng không làm nó thành Counter. Loại đại lượng phụ thuộc semantics và OTel metric point type.

## 17. Histogram: hai mô hình bucket và điều kiện tính quantile

Prometheus **classic histogram** biểu diễn các series Counter:

```text
http_request_duration_seconds_bucket{le="0.1"} 100
http_request_duration_seconds_bucket{le="0.5"} 180
http_request_duration_seconds_bucket{le="+Inf"} 200
http_request_duration_seconds_sum 38.4
http_request_duration_seconds_count 200
```

Bucket counts theo `le` là **cộng dồn** (≤ boundary). OTel **explicit bucket Histogram** trong OTLP thường mang một datapoint có **count, sum, explicit_bounds và bucket_counts**; trong dữ liệu OTLP, `bucket_counts` thuộc các khoảng bucket, **không mặc định là các Counter series cumulative theo `le`**. Translator phải chuyển nghĩa đúng nếu xuất classic Prometheus histograms.

### 17.1. Cách gộp histogram trước khi tính p95

Với classic histogram vào Prometheus:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Phải giữ `le` khi tổng các bucket rates. Không dùng `avg` của p95 per Pod rồi gọi là p95 toàn service; quantile không có phép trung bình hợp lệ như sum/count.

### 17.2. Mean latency không phải p95

```promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Biểu thức trên là **mean duration**, không phải quantile. Nó cần hai components cộng được và cùng đơn vị/labelset. Một Histogram OTLP đã bị drop sum/count hoặc mất buckets không thể tự dựng p95 sau đó.

### 17.3. OTel Exponential Histogram và Prometheus Native Histogram

OTel có **ExponentialHistogram** với buckets theo scale lũy thừa; Prometheus có **native histogram** (không yêu cầu tập cố định classic `le` series). Chuyển đổi có thể hỗ trợ tùy endpoint/exporter, protobuf negotiation, feature flags và metric type. Không suy rằng mọi OTel Histogram đương nhiên thành native histogram; nhiều pipeline vẫn export classic buckets.

Trong Prometheus:

```promql
# Với native histogram vector tương thích:
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
```

**Tên metric là ví dụ**, phải xác minh backend đang lưu **native histogram samples** (không phải classic `_bucket`). Nếu vector chứa hỗn hợp float và native histogram không tương thích, PromQL có thể bỏ samples và tạo annotations/warnings. Đọc query API warnings và kiểu sample.

### 17.4. Exemplars không phải label thông thường

OTel metric exemplars có thể mang Trace ID/Span ID để liên kết một measurement với trace. Khi exporter/receiver và format hỗ trợ, exemplar có thể được chuyển sang Prometheus exemplar. **Không nhét trace_id vào labels của mọi metric samples** vì cardinality bùng nổ. Muốn trace correlation, dùng exemplar storage/query UI/trace backend tương ứng; không hứa mọi exporter giữ exemplars qua conversion.

## 18. Metric names, units và UTF-8: không ghi cứng một tên giả định

Prometheus 3.x hỗ trợ UTF-8 trong metric/label names; mặc định **OTLP receiver vẫn dùng tên đã chuẩn hóa** theo translation strategy `UnderscoreEscapingWithSuffixes` nếu không thay config. Ví dụ:

```text
OTel metric: http.server.request.duration
Unit: s
OTel attributes: http.request.method, http.response.status_code

Prometheus metric name (ví dụ):
http_server_request_duration_seconds
Prometheus label keys (ví dụ):
http_request_method, http_response_status_code
```

**Không cam kết chính xác mọi suffix**: loại Sum/Histogram, unit, semantic conventions và exporter's translation mode quyết định metric names. Query migration phải inventory tên thật trong `/metrics` hoặc TSDB.

### 18.1. Bốn strategy thường gặp ở Prometheus OTLP receiver

| Strategy | Ý nghĩa | Rủi ro |
|---|---|---|
| `UnderscoreEscapingWithSuffixes` | Dịch ký tự không tương thích sang underscore, thêm unit/type suffix | Tên khác OTel gốc |
| `UnderscoreEscapingWithoutSuffixes` | Dịch tên, bỏ suffix | Collision khi khác unit/type |
| `NoUTF8EscapingWithSuffixes` | Giữ ký tự UTF-8, vẫn thêm suffix | Cần PromQL syntax đúng cho metric name đặc biệt |
| `NoTranslation` | Bảo toàn tên/labels nhiều nhất, không thêm suffix | Dễ collision nếu cùng name khác unit/type |

Ví dụ chuyển dùng names gốc:

```yaml
otlp:
  translation_strategy: NoTranslation
```

**Chỉ cân nhắc trên Prometheus versions hỗ trợ UTF-8**, khi toàn bộ pipeline/client/query expressions đã kiểm. Nếu hai metrics cùng tên nhưng type/unit khác, strategy không suffix có thể làm chúng va nhau.

### 18.2. PromQL selector khi tên có dấu chấm

Nếu metric name được giữ nguyên `http.server.request.duration`, PromQL không thể viết như legacy identifier:

```promql
{"http.server.request.duration"}
```

Ví dụ khi label name cũng có dấu chấm:

```promql
{"http.server.request.duration", "http.request.method"="GET"}
```

Với metric name đã normalize thành `http_server_request_duration_seconds`, dùng syntax PromQL truyền thống. **Không đổi translation strategy production mà không sửa tất cả dashboards/rules/recording queries**.

## 19. Ranh giới về dữ liệu thiếu: `up`, absence và freshness

Trên Prometheus scrape:

```promql
up{job="node-exporter"} == 0
```

được sinh theo scrape target. Trên OTLP pushed metrics, không có target scrape tương ứng từng SDK để phát một `up` mới. Vì vậy cần một metric heartbeat ứng dụng **được thiết kế rõ** hoặc expected service inventory.

Một ví dụ app phát `app_heartbeat_timestamp_seconds`, chứa thời điểm UNIX hiện tại (Gauge):

```promql
time() - app_heartbeat_timestamp_seconds{service="checkout"} > 120
```

Điều này chỉ có ý nghĩa khi metric hiện diện và timestamps **được cập nhật thực** (không cache giá trị cũ). Nếu series biến mất khỏi query hoàn toàn, điều kiện trên **trả empty**, nên phải có separate **absence signal** dựa trên expected identity, ví dụ:

```promql
absent(app_heartbeat_timestamp_seconds{service="checkout"})
```

**Cạm bẫy:** heartbeat absent có thể do resource labels đổi tên, processor filter hoặc receiver mất data, không nhất thiết ứng dụng đã chết. Một alert tốt có **tuyến điều tra phân biệt lỗi nguồn với lỗi đường truyền**.

### 19.1. Đừng xem `Collector /-/healthy` là tất cả SDK healthy

Collector có thể chạy tốt trong khi:

- SDK exporter bị cấu hình sai endpoint.
- OTLP receiver có kết nối nhưng processor filter drop metric.
- Exporter tới Prometheus receiver bị 401/429/5xx.
- Một Collector replica mất state delta conversion.
- Backend query dùng sai `job/instance` hoặc tenant.
- Chỉ một trong hai pipelines (metrics/traces) đang hoạt động.

**SLO cho pipeline phải có telemetry ở mỗi chặng**, không chỉ một health endpoint.

## 20. HA, sharding, retry và statefulness của Collector

Collector có thể triển khai Agent/DaemonSet, Gateway/Deployment hoặc sidecar tùy mục tiêu:

```text
OTel SDK A/B/C
     ↓ OTLP
Edge Collector(s)
     ↓ OTLP
Gateway Collector(s)
     ↓ OTLP / PRW
Metrics backend
```

Nhưng **nhiều replicas không đồng nghĩa HA tự động**:

- **Prometheus receiver scrape**: nếu mọi replica có cùng `scrape_configs`, các targets bị scrape trùng; cần target allocation/sharding.
- **Delta-to-cumulative processor**: state theo stream, cần đảm bảo routing affinity và reset handling.
- **PRW exporter**: nhiều consumers có thể làm out-of-order nếu backend yêu cầu theo thứ tự; kiểm tra exporter version/queue settings.
- **OTLP push**: load-balancing sender giữa gateways có thể tạo out-of-order hoặc state dispersion tùy exporter/processor.
- **Exporter queue**: memory queue có thể mất dữ liệu khi process restart; persistent queue/WAL chỉ tồn tại khi được cấu hình và được hỗ trợ.

### 20.1. Ba giới hạn cần tách

| Lỗi | Prometheus scrape thuần | OTel/Collector push |
|---|---|---|
| Exporter/SDK ngừng | Prometheus `up=0` nếu target còn discovered | Receiver không tự có `up` per SDK; dùng heartbeat/inventory |
| Collector/Prometheus node ngừng | Local scrape dừng, TSDB có gap nếu không có HA replica | SDK retry/buffer có thể giúp một phần, tùy implementation |
| Backend không nhận | Prometheus local có thể còn TSDB, remote write queue backlog | Collector exporter retry/queue theo config; không mặc định có durable TSDB |

Không gắn một nhãn “lossless” cho toàn pipeline. Mỗi đường cần **RPO/RTO, queue capacity, retry policy, timeout, receiver quota, security và backpressure** được đo/thử.

### 20.2. Một collector gateway có thể là single point of failure

Nếu mọi SDK gửi tới `collector-gateway-1:4318`, dù Prometheus backend có HA, gateway vẫn là điểm lỗi. Thêm hai gateways chỉ có ích khi **load balancer/service discovery và stateful processors** được thiết kế đúng. Với Prometheus receiver, chia targets hoặc Target Allocator; với temporality conversion, tránh phân tán chunks/deltas của cùng stream tùy ý.

## 21. Tránh double ingestion: cùng logical metric qua hai pipeline

Một ứng dụng có hai tuyến:

```text
Micrometer /actuator/prometheus ──scrape──► Prometheus
OTel SDK ──OTLP──► Collector ──OTLP/PRW──► cùng backend
```

Nếu cả hai đo **cùng requests**, backend có thể nhận **hai series cùng ý nghĩa**. Trường hợp xấu hơn, sau name/label translation chúng có **cùng labelset và timestamp không hợp lệ**, tạo duplicate/out-of-order rejects. Trường hợp khác, tên khác nhau nên query metrics A+B vô tình **đếm gấp đôi**.

### 21.1. Phân biệt hai loại trùng

| Loại | Ví dụ | Hệ quả |
|---|---|---|
| **Duplicate logical measurement** | Hai instruments cùng đếm HTTP requests | Dashboard/alert cộng hai đường thành 2× |
| **Duplicate series identity** | Cả hai viết vào `http_requests_total{job="x",instance="y"}` | Duplicate/out-of-order ingestion, sample conflict |
| **HA collection intentionally duplicated** | Hai replicas scrape cùng target, labels replica khác | Cần dedup theo chính sách backend |
| **Hai workloads khác nhau** | Hai Pods cùng service nhưng `instance` khác | **Không** được dedup nhầm |

### 21.2. Canonical source contract

Mỗi metric quan trọng cần một bản mô tả:

```text
logical_signal: HTTP requests completed
source_owner: checkout service
canonical_path: OpenTelemetry SDK → Collector OTLP → backend
legacy_path: Micrometer /actuator/prometheus (tạm giữ để so sánh)
metric_type: monotonic cumulative Sum/Prometheus Counter
unit: requests
identity: service.namespace, service.name, service.instance.id
dimensions: method, status_code, route_template
drop_policy: không đưa request_id, user_id, raw_url vào metric labels
retirement_gate: query parity + alert parity + missing-data coverage PASS
```

Không dùng trường `route` chứa raw URLs (chẳng hạn `/users/1234`) thay route template ổn định `/users/{id}`. Prometheus hay OTLP đều không giải được high cardinality khi mỗi request tạo một label value mới.

## 22. Metrics tự quan sát của OpenTelemetry Collector

Collector thường cung cấp **internal telemetry** giúp phân biệt:

| Nhóm | Metric tham khảo | Ý nghĩa |
|---|---|---|
| Ingress | `otelcol_receiver_accepted_metric_points` | Điểm metric được receiver chấp nhận |
| Receiver error | `otelcol_receiver_refused_metric_points` | Điểm bị receiver từ chối |
| Egress | `otelcol_exporter_sent_metric_points` | Điểm exporter gửi thành công |
| Export failures | `otelcol_exporter_send_failed_metric_points` | Điểm gặp lỗi gửi, có thể còn retry |
| Enqueue failures | `otelcol_exporter_enqueue_failed_metric_points` | Điểm không được đưa vào sending queue |
| Queue | `otelcol_exporter_queue_size` | Kích thước queue hiện tại (đơn vị theo metric HELP) |
| Queue capacity | `otelcol_exporter_queue_capacity` | Capacity của sending queue tương ứng |

**Tên có thể thêm `_total`/unit suffix hoặc thay metadata theo version/telemetry config**, kiểm tra `/metrics`, `HELP`/`TYPE` của chính Collector. Các counter metrics trên được tài liệu OTel liệt kê không nhất thiết có `_total` trong tên xuất hiện ở một bản. Không hardcode dashboard nếu Collector distro/translator đổi phiên bản.

### 22.1. PromQL mẫu trên datasource đã scrape Collector

```promql
rate(
  otelcol_receiver_accepted_metric_points[5m]
)
```

```promql
rate(
  otelcol_exporter_send_failed_metric_points[5m]
)
```

```promql
otelcol_exporter_queue_size
/
otelcol_exporter_queue_capacity
```

**Những metric là ví dụ phải đối chiếu names/labels thật**. Với nhiều exporters, cần filter theo `exporter` và tránh chia 0 khi capacity chưa khai báo hoặc queue bị disable. Một exporter `debug` có thể làm `sent_metric_points` tăng ngay cả khi **backend chính** không nhận.

### 22.2. Đừng lấy sent/accepted làm tỷ lệ “không mất dữ liệu” trong mọi pipeline

Tổng số metric points vào Collector có thể **khác** số điểm ra vì filter, aggregation, routing, connectors, dropped data, batching, retries hoặc nhiều exporters nhận cùng points. Một Counter có `100 accepted` nhưng `80 sent` ngay trong cửa sổ ngắn chưa chắc mất 20 — queue có thể đang giữ 20.

Quan sát **theo đúng pipeline/receiver/exporter** và cùng khoảng thời gian, kết hợp logs/queue metrics và **query readback backend**. HTTP 200 từ OTLP receiver không chứng minh backend đã lưu bền vững hay Grafana đã thấy.

## 23. Khi Collector tự xuất `/metrics` thì ai giám sát nó?

Collector có **hai khái niệm khác nhau**:

- **Application metrics exporter `prometheus`** trong pipeline: phát metric points đi qua pipeline ở `:8889/metrics` trong ví dụ.
- **Collector internal telemetry**: metrics của chính Collector receivers/processors/exporters, thường có endpoint khác, phụ thuộc `service.telemetry.metrics` và Collector version.

```text
Prometheus scrape application exporter: collector:8889/metrics
Prometheus scrape Collector self-telemetry: collector:8888/metrics (nếu cấu hình)
```

**Không mặc định mọi Collector chạy cả hai endpoints hoặc ở 8888/8889**. Có distribution không bật self-metrics listener nếu chưa cấu hình; kiểm tra `otelcol --config...`/startup logs và `service.telemetry` của phiên bản cụ thể.

### 23.1. Tách hai jobs ở Prometheus

```yaml
scrape_configs:
  - job_name: collector-app-exposition
    static_configs:
      - targets: [collector-lab:8889]

  - job_name: collector-self-telemetry
    static_configs:
      - targets: [collector-lab:8888]
```

Mẫu giả định hai endpoints **đã được cấu hình và reachable**. Không dùng một job để đếm cả self-metrics và application metrics rồi gọi `up=1` là “ứng dụng đang healthy”.

### 23.2. Monitor độc lập khi Collector hỏng

Nếu Collector tự gửi internal metrics qua **chính pipeline đang lỗi**, metrics sẽ biến mất cùng pipeline đó. Một Prometheus Server độc lập scrape Collector self-telemetry hoặc external synthetic probe giúp phân biệt “Collector hỏng” với “app idle”.

## 24. Label cardinality: bài toán cụ thể khi promote Resource

Giả sử mỗi service có:

```text
20 service instances
10 route templates
4 HTTP methods
6 status codes
2 clusters
```

Tối đa theo tích:

```text
20 × 10 × 4 × 6 × 2 = 9.600 series cho một metric family
```

Nếu vô tình thêm `request.id` với 50.000 giá trị khác nhau vào data point attributes, cardinality có thể vượt xa cấu hình ổn định. Cả Prometheus TSDB lẫn backend nhận OTLP/PRW đều chịu áp lực labels, index, memory, network và query.

**Không so sánh OTel SDK và Prometheus client theo số giá trị trong một export batch**; so:

- **Distinct metric names** sau translation.
- **Distinct labelsets/time series** mỗi nguồn.
- Sample points/s, số series created/s và churn.
- Distribution của nhãn động mới.
- Dung lượng pipeline exporter queue, receiver rejects và TSDB Head.

### 24.1. Một thay đổi khiến metrics biến mất

Giả sử trước đây query:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Sau migration, name dịch thành `http_server_request_duration_seconds_count` và `service` không còn là label trực tiếp, nhưng `job="commerce/checkout"` được tạo từ Resource. Query cũ có thể trả empty, **không phải ứng dụng không còn HTTP requests**. Cần review metric catalog, mapping semantics, labels và consumer queries, không “điền lại service label” bừa bãi.

### 24.2. Unit nhất quán

Nếu OTel histogram dùng `ms` còn Prometheus query giả định seconds, p95 sai **1.000 lần** dù metrics ingest thành công. Khi translator thêm unit suffix `_milliseconds`/`_seconds` theo config, phải cập nhật dashboards/thresholds. **Không chuẩn hóa tên mà bỏ qua đơn vị**; tên metric là chỉ dấu, giá trị source unit phải được xác nhận.

## 25. Độ tươi dữ liệu: scrape interval, export interval và batch timeout

Ba nhịp riêng:

```text
Ứng dụng OTel SDK MetricReader export: mỗi 15s
Collector batch timeout: 5s
Prometheus scrape Collector exporter: mỗi 30s
```

Các nhịp không nhất thiết đồng bộ. Một observation phát sinh ngay sau kỳ SDK export có thể đợi tới lần export tiếp theo. Batch processor có thể thêm độ trễ. Nếu Prometheus chỉ scrape mỗi 30s, nó chỉ thấy **snapshot exposition hiện tại**, không nhất thiết thu được **mọi OTLP datapoint từng đi qua Collector**.

### 25.1. Ước lượng đơn giản

```text
Từ observation → SDK export:   tối đa gần 15s theo lịch, nếu không lỗi
SDK → Collector batch:        tới ~5s theo timeout nếu chưa đủ batch
Collector → Prom scrape:      tối đa gần 30s theo lịch, nếu không lỗi
Độ trễ theo lịch cực trị:     ~15 + 5 + 30 = 50s
```

**Đây là bài toán minh họa, không phải bound SLA cứng**: exporter network retry, scheduler jitter, queue backlog, timestamps và scrape failure có thể làm lớn hơn. Nếu giảm một interval để dashboard tươi, cần đo overhead request rate/batch sizes/CPU trước khi áp dụng diện rộng.

### 25.2. Cửa sổ `rate` cần đủ mẫu thực

Nếu chỉ có 1 điểm trong cửa sổ:

```promql
rate(http_requests_total[30s])
```

thường không đủ dữ kiện để tính rate. Cùng tên metric không bảo đảm cadence. Khi SDK export 60s nhưng parent scrape 15s, có thể quan sát nhiều lần giá trị lặp; query `rate[1m]` có thể không đáng tin. Chọn range thường **lớn hơn vài lần interval mẫu thực**, theo mục tiêu SLO và các trường hợp scrape thất bại.

### 25.3. Cảnh giác timestamps trong Collector Prometheus exporter

Collector `prometheus` exporter có lựa chọn về việc gửi timestamps gốc. Nếu disabled (cấu hình phổ biến), Prometheus gán **scrape time** cho giá trị lấy được, làm dashboard có thể trông “tươi” dù upstream SDK đã ngừng xuất. Vì thế freshness phải dựa trên **last observed source heartbeat** hoặc metric timestamp do ứng dụng phát, không chỉ timestamp TSDB của scrape Collector.

## 26. Bảo mật: OTel pipeline đưa ra thêm ingress và egress

Khi thêm Collector hoặc bật Prometheus OTLP receiver:

1. OTLP receiver có thể mở các ports `4317/4318`; **không expose công khai** nếu chưa có auth/TLS/rate limits.
2. Dùng TLS/mTLS hoặc auth extensions và tenant headers phù hợp; không đưa bearer tokens vào metric labels.
3. Áp network policy/ingress để chỉ clients được ủy quyền có thể gửi telemetry.
4. Giới hạn tài nguyên receiver/Collector và cardinality khi ingest từ bên ngoài.
5. Không promote PII: `user.email`, `request.id`, access tokens, raw URLs.
6. Bảo đảm secrets không bị ghi vào `debug` exporter logs ở production.
7. Audit transformers/processors để không bỏ nhầm nhãn định danh hoặc gửi telemetry qua sai tenant.
8. Phân tách OTLP signal endpoints: metrics receiver không phải nơi tiếp nhận traces/logs.

### 26.1. Ví dụ Collector OTLP receiver với TLS (mẫu)

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
          client_ca_file: /etc/otel/certs/client-ca.crt
```

**Đây chỉ là phần receiver**, cần exporter và pipeline hoàn chỉnh mới chạy được. Client phải cấu hình TLS/mTLS đúng, mount certs, SAN và CA. Đặt `0.0.0.0` để lắng nghe network có chủ đích; không copy vào production mà thiếu firewall và client authentication.

## 27. Quy trình migration từ Prometheus scrape sang OTel metrics

Đây là migration **semantics + data source**, không chỉ chuyển một URL từ `/metrics` sang `/v1/metrics`.

### Giai đoạn 1 — inventory nguồn hiện tại

Tập hợp theo ứng dụng:

- Các endpoints exposition đang được scrape và labels sau relabeling.
- Metric families quan trọng cho recording rules, alerts, SLO, dashboards.
- Counter/Gauge/Histogram semantics, unit, zero/absence policy.
- Cardinality và sample rate baseline tại Prometheus.
- Nguồn phát thực: Prometheus client/Micrometer/StatsD hay OTel SDK.
- Các jobs hiện có tự sinh `up`; có external monitoring nào không.

### Giai đoạn 2 — xác định pipeline mục tiêu

Ví dụ chọn:

```text
OTel SDK → Collector OTLP HTTP → Prometheus OTLP receiver
```

Hoặc:

```text
OTel SDK → Collector Prometheus exporter /metrics → Prometheus scrape
```

Hai đường **không giống nhau** về `up`, timestamps, possible dedup và failure detection. Thống nhất trước khi thay alert.

### Giai đoạn 3 — đối chiếu metric contracts

| Trước | Sau | Điều phải được chứng minh |
|---|---|---|
| `http_requests_total` Counter | OTLP monotonic Sum | Cumulative đúng, rate giữ gần baseline |
| `http_duration_seconds_bucket` | OTLP Histogram | Bounds/counts/units đúng, p95 gần baseline |
| `job/instance/service` labels | Resource `service.name/instance.id` | Identity không trùng hoặc mất |
| `up` từ scrape | OTLP push | Có tín hiệu absence/heartbeat thay thế |
| Direct Prom TSDB | Collector + backend | Data visible, freshness và query semantics |
| 1 đường thu | Có thể 2 đường trong canary | Không double count khi báo SLO |

### Giai đoạn 4 — canary và shadow comparison

1. Chạy pipeline OTel trên một subset service/instance có **labels nguồn tách biệt** hoặc backend test.
2. So **raw logical counts/rates/histogram** trước/sau; không cộng hai data sources để làm dashboard production.
3. Kiểm tra từng bước **SDK→receiver→processor→exporter→backend query**.
4. Mô phỏng outage nhỏ trong lab, quan sát retry/queue, delta conversion và staleness.
5. Cập nhật rules/Grafana selectors vì tên/labels có thể đổi.
6. Xem audit/PII/cardinality/resource promotion.

### Giai đoạn 5 — cutover có rollback

Chọn một nguồn canonical cho mỗi metric và đổi consumers sau khi parity đạt. Đừng tắt endpoint `/metrics` của toàn bộ services trước khi đã chuyển các alerts dựa trên `up`. Giữ rollback plan để khôi phục scrape job/old datasource nếu OTel pipeline mất data. Sau cutover, theo dõi cả app coverage và Collector internal telemetry.

## 28. Bài thực hành A — xác định giao thức từ HTTP request

Cho các requests minh họa:

```text
A. GET  http://app:8080/metrics
B. POST http://collector:4318/v1/metrics
C. POST http://prometheus:9090/api/v1/otlp/v1/metrics
D. POST http://prometheus:9090/api/v1/write
E. GET  http://prometheus-leaf:9090/federate?match[]=...
F. GET  http://prometheus:9090/api/v1/query?query=up
```

| Request | Phân loại | Bên khởi tạo điển hình |
|---|---|---|
| A | Prometheus exposition scrape | Prometheus Server/Agent hoặc Collector prometheus receiver |
| B | OTLP/HTTP metrics ingest | OTel SDK hoặc Collector otlphttp exporter |
| C | OTLP/HTTP receiver của Prometheus | OTel SDK/Collector, Prometheus cần bật receiver |
| D | Prometheus Remote Write ingest | Prometheus remote-write queue hoặc Collector PRW exporter |
| E | Prometheus federation scrape | Prometheus tầng trên |
| F | Prometheus query HTTP API | Grafana hoặc query client |

**Câu hỏi bổ sung:** Request D không thể thay Request C dù cùng dùng HTTP POST, vì **protobuf schema/content type và receiver flags khác nhau**. Request A và E là pull, nhưng E chọn **series đã lưu trong Prometheus khác**, không scrape application exporter raw.

## 29. Bài thực hành B — sửa lỗi endpoint OTLP/HTTP

Prometheus lab bật `--web.enable-otlp-receiver` ở port 9090. Hãy xác định URL đúng:

| SDK config | SDK gửi tới URL nào? | Kết quả |
|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://prom:9090/api/v1/otlp` | `/api/v1/otlp/v1/metrics` | Đúng base path |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp/v1/metrics` | Giữ nguyên URL | Đúng per-signal path |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp` | Giữ nguyên URL | **Sai, thiếu /v1/metrics** |
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://prom:9090/api/v1/otlp/v1/metrics` | Nối thêm `/v1/metrics` | **Sai, bị lặp path** |
| `OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=grpc` với endpoint HTTP Prometheus | gRPC không tương thích listener HTTP | **Sai giao thức** |

**Câu hỏi:** Nếu `GET /api/v1/otlp/v1/metrics` trả HTTP 405 thì receiver có hoạt động không? **Chưa kết luận**: route có thể tồn tại nhưng yêu cầu POST. Không cần tạo protobuf bằng curl thủ công; dùng OTel SDK/Collector exporter và kiểm tra logs.

### 29.1. Dùng một môi trường có thể kiểm chứng

```bash
prometheus --version
prometheus --help
otelcol --version
otelcol validate --config=/lab/otel-collector-a.yaml
```

`otelcol` là tên binary minh họa; nhiều distributions dùng `otelcol-contrib` hoặc tên tùy biến, và một số phiên bản có syntax validate khác. **Không tuyên bố các lệnh đã được chạy** khi chưa chạy trong lab.

## 30. Bài thực hành C — tính Counter delta-to-cumulative

Ứng dụng xuất các điểm Delta Sum (monotonic):

```text
Interval              Delta points
(00:00, 00:15]              4
(00:15, 00:30]              8
(00:30, 00:45]              6
(00:45, 01:00]              2
```

Nếu bắt đầu cumulative từ 0 và **không có gaps/reset**, converter phải tạo:

```text
Timestamp         Cumulative
00:15                   4
00:30                  12
00:45                  18
01:00                  20
```

Tổng observations trong 60s là **20**; rate trung bình theo toàn cửa sổ lý tưởng:

```text
20 / 60 = 0,3333 events/s
```

**Chú ý:** `rate` thực trong Prometheus extrapolate theo samples và xử lý offset/reset; với chỉ bốn points bắt đầu ở giây 15, `rate(...[1m])` không nhất thiết đúng bằng phép chia lý tưởng 20/60, vì cần đủ đầu mút và cửa sổ. Bài toán minh họa **temporality conversion**, không dùng để cam kết output chính xác của PromQL.

### 30.1. Câu hỏi mất một delta

Nếu interval `(00:15,00:30]` bị mất hoàn toàn, converter không thể đơn giản tiếp tục cộng `6` và tuyên bố có đủ 20 events trong 60s. Nó cần xử lý **gap/reset policy** theo đặc tả/implementation. Retrying late delta có thể làm sai thứ tự nếu backend không nhận out-of-order; thiết kế route/queue/processor phải đi cùng.

### 30.2. Câu hỏi hai gateways

Nếu gateway A nhận Delta `4,6` và gateway B nhận `8,2`, hai gateway tự chạy delta-to-cumulative **không tạo cùng chuỗi 4,12,18,20**. Giải pháp là **sticky routing/sharding state hoặc exporter cumulative tại nguồn**, không chỉ tăng CPU của gateway.

## 31. Bài thực hành D — Resource mapping và truy vấn PromQL

Cho:

```text
Resource:
  service.namespace = "commerce"
  service.name = "checkout"
  service.instance.id = "checkout-42"
  k8s.namespace.name = "shop"

Metric point attributes:
  http.request.method = "POST"
  http.response.status_code = 500
```

Khi Prometheus OTLP receiver dùng default naming strategy và mapping thông thường:

| Trường | Chuyển đổi mong đợi để kiểm tra |
|---|---|
| `service.namespace/service.name` | `job="commerce/checkout"` |
| `service.instance.id` | `instance="checkout-42"` |
| `http.request.method` | Label tương ứng, thường `http_request_method="POST"` |
| `http.response.status_code` | Label tương ứng, thường `http_response_status_code="500"` |
| `k8s.namespace.name` | `target_info` nếu chưa promote |

**Bài tập:** muốn lọc request rate theo namespace Kubernetes `shop`, có hai lựa chọn:

1. Promote `k8s.namespace.name` thành label trong receiver/Collector, sau đó group/filter trực tiếp.
2. Join với `target_info` theo `on(job,instance) group_left(k8s_namespace_name)`, sau khi xác minh uniqueness.

**Không thêm `k8s.namespace.name` bằng `label_replace` từ tên Pod nếu không có source mapping đáng tin**, và không giả định mọi datapoint có đủ Resource fields.

## 32. Bài thực hành E — phát hiện duplicate ingestion

Giả sử cùng logical source xử lý 1.000 requests trong 100 giây. Hai pipelines cùng đo HTTP requests:

```text
Micrometer → Prometheus scrape:         ~10 req/s
OTel SDK → Collector → PRW receiver:   ~10 req/s
```

Nếu backend giữ cả hai dưới metric names khác nhau và Grafana dùng:

```promql
sum(rate(http_requests_total[5m]))
  +
sum(rate(http_server_request_duration_seconds_count[5m]))
```

thì dashboard có thể báo ~20 req/s dù traffic thật ~10 req/s, nếu hai metrics đại diện cùng events.

**Đáp án:** không cộng hai nguồn; chọn canonical metric và dùng đường còn lại để **so parity trong canary**, filter/shadow theo labels tách biệt. Nếu hai metrics đo **khác populations** (ví dụ request accepted vs completed), không coi chúng là duplicates mà phải mô tả khác biệt semantics.

### 32.1. Kiểm tra histogram/method/route

Đừng chỉ so rate tổng. So thêm status distribution, route-template labels, latency p95 và unit. Hai pipelines có thể đều báo ~10 req/s nhưng một bên **lọc 5xx**, sampling, hoặc dùng khác route normalization; khi đó error SLO vẫn sai.

## 33. Runbook: metrics mất, sai giá trị hoặc bị nhân đôi

### 33.1. Tình huống A — SDK gửi nhưng Collector không thấy data

1. SDK instrument có thực sự record measurement? Dùng debug exporter trong lab.
2. `OTEL_METRICS_EXPORTER` có bật `otlp`, reader đã khởi tạo và được flush định kỳ không?
3. Export protocol là `grpc` hay `http/protobuf`; Collector có listener phù hợp không?
4. Dùng đúng **base endpoint** hay **per-signal endpoint**? Có lặp/thiếu `/v1/metrics` không?
5. Container/Pod `localhost` có trỏ nhầm vào chính ứng dụng thay Collector khác Pod không?
6. TLS CA/token/auth/tenant headers có hợp lệ không?
7. Collector `receivers.otlp` có được tham chiếu trong `service.pipelines.metrics` không?
8. Kiểm tra `otelcol_receiver_accepted_metric_points`, `refused` và receiver logs.

**Không sửa PromQL khi SDK chưa gửi data tới Collector.** Lỗi nằm trước tầng TSDB.

### 33.2. Tình huống B — Collector nhận rồi nhưng backend không có data

1. Kiểm tra `service.pipelines.metrics.exporters` có chứa đúng exporter mục tiêu.
2. Xem processor `filter`/`transform`/`resource` có drop/rename metric/attributes không.
3. Xem `otelcol_exporter_queue_size`, queue capacity, enqueue failure, send failures và retries.
4. Nếu gửi OTLP/HTTP, endpoint backend có thật là OTLP receiver không?
5. Nếu gửi PRW, backend có bật **PRW receiver**, exporter có chuyển cumulative/temporality đúng không?
6. Kiểm tra HTTP 400/401/403/404/415/429/5xx, TLS và tenant.
7. Query metric name thực trong backend, không chỉ query name trước migration.
8. Đối chiếu sample timestamps và resource labels, nhất là `job/instance`.

**HTTP 200 trên request batch không tuyệt đối chứng minh query visibility**, vì backend có thể có ingestion delay, compaction/tenant routing hoặc một phần dữ liệu đã bị filter trước đó.

### 33.3. Tình huống C — Prometheus `up=1` nhưng app không còn data

Nếu Prometheus scrape **Collector Prometheus exporter**, `up=1` nói Collector endpoint hoạt động. Để chứng minh app sống:

1. Kiểm tra source OTel SDK có emit metric heartbeat mới không.
2. Xem last reception timestamp/resource identity ở Collector/backend.
3. Kiểm tra Collector exporter metric expiration/last-value cache behavior.
4. Có series metric app nhưng giá trị không thay đổi vì app idle, hay thật sự missing?
5. Kết hợp target/process inventory độc lập và app business events.

**Không sửa bằng `or vector(0)` cho mọi metric**: missing data và business zero là hai trạng thái khác nhau.

### 33.4. Tình huống D — Counter rate cao/thấp bất thường sau migration

1. Xem OTLP Sum `is_monotonic` và `aggregation_temporality`.
2. Nếu Delta, xác nhận converter state và routing theo identity.
3. Nếu Cumulative, xác nhận `StartTimeUnixNano`/reset semantics.
4. Kiểm tra metric name/type suffix, units và labels sau translation.
5. Xem source có bị scrape và push đồng thời gây double ingestion không.
6. So `increase`/`rate` với số sự kiện thực trong cửa sổ hợp lý.
7. Kiểm tra out-of-order logs khi nhiều consumers/exporters ghi cùng series.

**Không tăng scrape frequency để “sửa” Counter Delta bị hiểu thành Cumulative**. Phải sửa semantics trước.

### 33.5. Tình huống E — OTLP ingestion out-of-order

Khi Collector batching, retry hoặc nhiều replicas gửi điểm cùng series tới Prometheus, samples có thể đến không theo timestamp tăng dần. Prometheus có cấu hình **`storage.tsdb.out_of_order_time_window`** để chấp nhận mẫu trễ trong giới hạn khi phiên bản hỗ trợ:

```yaml
# Ví dụ minh họa chỉ khi cần và đã đo nguy cơ out-of-order:
storage:
  tsdb:
    out_of_order_time_window: 10m
```

**Không bật 10m/30m một cách mù quáng**: tính năng dùng thêm memory/storage và thay đổi khả năng chấp nhận late samples; điều kiện cần là receiver hỗ trợ và **nguyên nhân ordering thực sự được hiểu**. Nó không tự sửa **duplicate same-timestamp, conflicting values**, sai routing tenant hoặc converter Delta có state sai.

### 33.6. Tình huống F — Histogram p95 sai hoặc biến mất

- Xem OTel Histogram là **explicit** hay **exponential**, temporality nào.
- Translator xuất classic `_bucket`/`_sum`/`_count` hay native histogram samples?
- Có giữ `le` trong classic histogram aggregation không?
- Prometheus scrape có bật accept/negotiation native histogram theo version chưa?
- Có drop negative sum, incomplete bounds, incompatible schema hoặc annotations không?
- Các units có giống nhau giữa pipelines? `ms` hay `s`?
- Các instance có duplicate HA labels hoặc missing buckets không?

**Không lấy trung bình p95 của hai instances để “khắc phục” histogram bị thiếu**; quantile không thể gộp bằng trung bình scalar.

### 33.7. Bảng quyết định chặng điều tra

| Hiện tượng | Chặng ưu tiên | Bằng chứng |
|---|---|---|
| SDK logs không export | Instrumentation/reader | Debug exporter, `OTEL_METRIC_EXPORT_INTERVAL` |
| SDK 404 | Endpoint mapping | Per-signal URL, HTTP path, listener |
| SDK 415 | Giao thức/encoding | Content type, http/protobuf vs grpc |
| Collector receiver accepted = 0 | Input | DNS/auth/TLS/client/receiver pipeline |
| Collector accepted tăng, sent = 0 | Processor/exporter | Filters, pipeline wiring, queue, send failures |
| Prometheus `up=0` cho Collector exporter | Pull scrape | Target/port/network/exposition |
| Prometheus `up=1` nhưng business metric stale | Upstream SDK hoặc cache | Last source observation/heartbeat |
| Receiver 400 out-of-order | Transport/identity | Timestamps, consumers, duplicate streams |
| Metrics có nhưng Query empty | Naming/labels/tenant | Translation strategy, `target_info`, query selector |
| HTTP rate gấp đôi | Double ingestion | Hai SDK/Prom paths, HA dedup |
| p95 sai 1000× | Unit hoặc type | `ms`/`s`, histogram schema |
| Queue đầy kéo dài | Backend bottleneck | Receiver quota/latency, queue size/capacity |
| Mất metrics sau restart Collector | Queue/state persistence | Persistent buffering, delta converter reset |
| Cardinality tăng đột ngột | New attributes/promote | `request.id`, `service.instance.id` churn |
| OTLP traces hoạt động, metrics không | Sai signal pipeline | `service.pipelines.metrics`, metrics endpoint |

## 34. Câu hỏi tự kiểm tra

1. **Prometheus mặc định thu ứng dụng bằng pull hay push?** Pull/scrape.
2. **Prometheus có thể nhận OTLP metrics không?** Có, qua OTLP HTTP receiver khi bật cờ phù hợp.
3. **Endpoint OTLP HTTP của Prometheus là gì?** `/api/v1/otlp/v1/metrics`.
4. **Cờ bật nó là gì?** `--web.enable-otlp-receiver`.
5. **Cờ Remote Write receiver giống OTLP không?** Không, `--web.enable-remote-write-receiver` là đường khác.
6. **OTLP/gRPC có dùng path HTTP `/v1/metrics` không?** Không, gRPC dùng service methods.
7. **`/metrics` của app được gọi bằng GET hay POST?** Thường GET trong scrape.
8. **OTLP/HTTP dùng GET hay POST?** POST.
9. **Biến chung `OTEL_EXPORTER_OTLP_ENDPOINT` có tự nối path metrics không?** Có với OTLP/HTTP.
10. **Biến riêng `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` có tự nối không?** Không theo spec, dùng nguyên URL.
11. **OTel SDK có bắt buộc mở `/metrics`?** Không; OTLP exporter có thể push.
12. **Collector có phải database PromQL không?** Không.
13. **Collector Prometheus receiver có chạy recording rules không?** Không.
14. **Collector Prometheus exporter làm gì?** Phát exposition endpoint để Prometheus scrape.
15. **`service.pipelines.metrics` có bắt buộc để kích hoạt metrics receivers/exporters không?** Có.
16. **Cứ có `otlp` receiver thì traces/logs tự thành metrics không?** Không, signal pipelines riêng.
17. **`up=1` của Collector có chứng minh app SDK gửi metric mới?** Không.
18. **OTLP push tự tạo `up` theo từng app không?** Không.
19. **OTLP Sum monotonic cumulative tương ứng loại nào ở Prometheus?** Counter khi dịch đúng.
20. **Delta 10,20,5 có thể được coi là Counter 10→20→5 không?** Không.
21. **Delta-to-cumulative cần state không?** Có.
22. **Delta converter có thể load balance tùy ý từng interval không?** Không nếu không giữ state theo stream.
23. **`rate` trên Gauge queue_depth cho throughput jobs đúng không?** Không.
24. **OTLP Histogram bucket counts và Prom classic cumulative `le` giống nhau nguyên dạng không?** Không, cần translator.
25. **Có thể `avg` p95 của Pods thành p95 service không?** Không.
26. **Khi không promote Resource `k8s.namespace.name`, nó có thể ở đâu?** `target_info`.
27. **`service.namespace/service.name` thường ánh xạ thành nhãn nào?** `job`.
28. **`service.instance.id` thường ánh xạ thành gì?** `instance`.
29. **Prometheus có thể giữ UTF-8 metric names nhưng receiver vẫn normalize mặc định?** Có.
30. **Dùng `NoTranslation` có thể tạo name collision không?** Có.
31. **Để biết Collector nhận metrics, xem gì?** Accepted/refused metric points và logs.
32. **Exporter send_failed tăng có chắc dữ liệu đã mất vĩnh viễn?** Không; có thể còn retry/queue.
33. **Collector queue size cao liên tục nên tăng workers vô hạn?** Không; xem bottleneck receiver/backend.
34. **Hai pipelines cùng đếm requests có thể làm traffic báo gấp đôi không?** Có.
35. **Trace ID có nên thành metric label mọi request không?** Không, dùng exemplars.
36. **Một ứng dụng không gửi metric do idle có luôn là outage không?** Không; cần expected activity/heartbeat.
37. **Tại sao phải so units khi migration?** Sai `ms`/`s` có thể làm p95 lệch 1000×.
38. **Prometheus HTTP 200 cho OTLP batch chứng minh query visibility?** Chưa; cần backend query readback.
39. **Muốn monitoring end-to-end cần bao nhiêu tầng bằng chứng?** Source → Collector ingress → processors/exporter → receiver/storage → query.
40. **Điều cần giữ nhất khi đổi giao thức?** Type/temporality/units/identity/labels/freshness và data coverage.

## 35. Checklist nghiệm thu Prometheus ↔ OpenTelemetry pipeline

| Hạng mục | Tiêu chí đạt |
|---|---|
| Phạm vi migration | Có danh sách ứng dụng, metrics, SLO/rules/dashboards |
| Canonical source | Một nguồn chính cho mỗi logical metric stream |
| Source instrumentation | OTel SDK/Micrometer tạo đúng instruments/measurements |
| Protocol | Scrape GET, OTLP HTTP/gRPC hoặc PRW được chọn rõ ràng |
| HTTP path | `/metrics`, `/v1/metrics`, `/api/v1/otlp/v1/metrics` hoặc `/api/v1/write` đúng đích |
| Endpoint variables | Base vs per-signal URL không thiếu/lặp path |
| Receiver enabled | Collector pipeline/Prometheus flag tồn tại và active |
| Collector distro | Có đủ component types, config `validate` PASS |
| Pipeline wiring | Receivers/processors/exporters tham chiếu trong `service.pipelines.metrics` |
| Temporality | Cumulative/Delta và monotonicity được kiểm bằng data points |
| Counter resets | `StartTimeUnixNano` và rate xử lý restart đúng |
| Delta converter | Có state, sticky routing và gap policy khi dùng |
| Histogram | Explicit/native, bucket boundaries, sum/count và units được giữ đúng |
| Exemplars | Có khi backend hỗ trợ, không dùng trace_id label thường |
| Metric naming | Translation strategy đã chốt, PromQL queries cập nhật |
| Resource mapping | `job/instance` và `target_info` có identity duy nhất |
| Label promotion | Chỉ promote chiều hữu ích, không PII/high-cardinality IDs |
| Missing-data policy | Có heartbeat/expected inventory, không dựa `up` của OTLP SDK |
| SDK cadence | `OTEL_METRIC_EXPORT_INTERVAL` phù hợp latency/overhead |
| Prom scrape cadence | Không giả định scrape bắt mọi OTLP export interval |
| Exporter queue/retry | Capacity và error telemetry được giám sát, RPO rõ |
| Out-of-order | Có chính sách order/batch/receiver window hợp lý |
| Scaling | Scrape targets được shard, delta stateful processors giữ affinity |
| Collector self-telemetry | Accepted/refused/sent/failed/queue có datasource độc lập |
| Data readback | Query metric thật ở backend đúng tenant/labels |
| Rules/Grafana | Query/alert unit and selectors parity trước–sau |
| Duplicate ingestion | Không cộng cùng logical measurement từ hai paths |
| Security | TLS/auth/network policy, secrets/PII được bảo vệ |
| Canary | Có shadow compare, control group và baseline cardinality |
| Rollback | Có config/target selectors cũ, owner/change window |
| Documentation | Lưu version, source metric mapping và evidence links |

## 36. Tài liệu tham khảo chính thức

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP receiver `--web.enable-otlp-receiver`, OTLP HTTP path, `promote_resource_attributes`, `target_info`, delta conversion và naming.
- [Prometheus — UTF-8 in Prometheus](https://prometheus.io/docs/guides/utf8/): hỗ trợ UTF-8, translation strategy và cú pháp PromQL cho metric/label names đặc biệt.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape, relabeling, `otlp` config, `storage.tsdb.out_of_order_time_window`.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): metric name, labels, timeseries identity và sample timestamps.
- [Prometheus — Remote Write 1.0 Specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): PRW protobuf/Snappy HTTP semantics, khác với OTLP.
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, Histogram, Summary và Prometheus sample semantics.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): cách tính rate, mean/p95 và gộp bucket đúng.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): Sum monotonicity/temporality, Histogram, Exponential Histogram, StartTime và các phép chuyển đổi.
- [OpenTelemetry — OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): endpoint per-signal **dùng nguyên URL**, base endpoint **thêm /v1/metrics** khi HTTP.
- [OpenTelemetry — SDK OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/): protocol, endpoint, metrics temporality preference, histogram aggregation.
- [OpenTelemetry — SDK Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): `OTEL_METRIC_EXPORT_INTERVAL`, timeout và cấu hình chuẩn.
- [OpenTelemetry — Prometheus/OpenMetrics Compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): ánh xạ Prometheus Counter/Gauge/Histogram/labels ↔ OTLP, Resource/target_info.
- [OpenTelemetry — Collector Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers/processors/exporters/service.pipelines và bảo mật endpoint.
- [OpenTelemetry — Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): accepted/refused/sent/send_failed/enqueue_failed/queue_size.
- [OpenTelemetry — Collector Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/): debug exporter và điều tra lỗi pipeline.
- [OpenTelemetry — Scaling the Collector](https://opentelemetry.io/docs/collector/scaling/): sharding Prometheus scrape receivers và backend bottleneck.
- [OpenTelemetry — Kubernetes Collector Components](https://opentelemetry.io/docs/platforms/kubernetes/collector/components/): giới hạn Prometheus receiver và Target Allocator.
- [OpenTelemetry Collector Contrib — Prometheus Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): exposition `/metrics`, timestamps, translation strategy và histogram.
- [OpenTelemetry Collector Contrib — Prometheus Remote Write Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): exporter type, PRW compatibility, cumulative requirement, queues/WAL.

**Ghi nhớ:** **Prometheus scrape** là cơ chế **pull** các exposition metrics từ targets, còn **OpenTelemetry metrics** là **mô hình dữ liệu + instrumentation + pipeline** thường export **OTLP push** qua SDK/Collector. Hai hệ có thể kết nối nhiều chiều, nhưng **OTLP, Prometheus exposition và Remote Write là ba giao thức khác nhau**. Khi chuyển đổi, phải giữ đúng **type, cumulative/delta temporality, timestamps, đơn vị, Resource/labels, histogram distribution, identity và absence semantics**. Thành công chỉ được xác nhận khi telemetry **đi hết các chặng và được query đúng ở backend**, không phải khi một Pod Ready, `up` của Collector bằng 1 hoặc một HTTP request trả 200.
