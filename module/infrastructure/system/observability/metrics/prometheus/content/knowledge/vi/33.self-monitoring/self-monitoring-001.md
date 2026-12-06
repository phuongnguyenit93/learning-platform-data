# Thu thập metric của chính Prometheus và nhận biết phụ thuộc vòng

## 1. Tình huống mở đầu: vì sao dashboard Prometheus xanh nhưng lúc Prometheus chết lại không có cảnh báo?

Giả sử nhóm vận hành có một máy Prometheus scrape metrics của nhiều dịch vụ, trong đó có cả chính Prometheus:

```yaml
scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Người vận hành dùng PromQL:

```promql
up{job="prometheus-self"}
```

Thông thường kết quả là `1`. Khi thay đổi config bị lỗi nhẹ, Prometheus vẫn chạy và một alerting rule có thể phát hiện `prometheus_config_last_reload_successful == 0`. Nhưng khi **toàn bộ process Prometheus ngừng hoạt động**, chuyện gì xảy ra?

- Không còn HTTP server tại `:9090` để phục vụ `/metrics`.
- Job self-scrape **không còn thực thi**.
- TSDB local không nhận các samples mới.
- Query engine local và rule evaluation loop **không còn chạy**.
- Prometheus không thể tạo **alert mới** hoặc gửi alert tới Alertmanager.
- Grafana dùng riêng Prometheus này có thể nhận lỗi datasource hoặc "No data", thay vì thấy `up=0`.

Đây là **phụ thuộc vòng trong khả năng tự quan sát và cảnh báo**: hệ thống cần hoạt động để tự chứng minh mình không hoạt động. *Self-scrape là hợp lệ và rất hữu ích*, nhưng **không đủ làm giám sát độc lập về tính sẵn sàng của chính nó**.

### Kết luận định hướng

**Hãy dùng Prometheus tự scrape để theo dõi hiệu năng, chi phí, dữ liệu và lỗi nội bộ khi Prometheus đang chạy; đồng thời dùng một tín hiệu giám sát ở failure domain khác để phát hiện khi Prometheus ngừng chạy hoặc mất khả năng phục vụ.**

Bài thuộc chương **Giám sát nội bộ**, tiêu đề **“Thu thập metric của chính Prometheus và nhận biết phụ thuộc vòng”**, trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Kiến thức gắn với mô hình scrape, service discovery và relabeling, TSDB, PromQL, recording/alerting rules, Grafana, cardinality và vận hành hệ thống Prometheus. Không có ràng buộc bổ sung từ `SPECIAL_NOTE`.

### Mục tiêu học tập

Sau bài, người học sẽ có thể:

1. Cấu hình Prometheus tự scrape `/metrics` một cách tối thiểu, đọc `up` và các metrics nội bộ.
2. Giải thích vì sao self-scrape không phải vòng lặp vô hạn trong Prometheus engine, nhưng vẫn tạo vòng phụ thuộc đối với liveness alerting.
3. Phân biệt **process alive**, **HTTP ready**, **scrape successful**, **TSDB append healthy**, **rules evaluated**, **Alertmanager reached** và **đã gửi notification tới người nhận**.
4. Nhận diện các nhóm metric về target scrape, TSDB/cardinality, WAL, compaction, rule groups, config reload, query load, HTTP server và remote write.
5. Viết PromQL/alerting rules mẫu, nêu giới hạn của từng biểu thức, đặc biệt khi dữ liệu biến mất.
6. Hiểu `up == 0`, `absent`, `absent_over_time`, stale series, lookback và "No data".
7. Thiết kế **observer độc lập** như Prometheus B, probe ngoài hệ thống, query ruler ở remote backend hoặc watchdog/dead-man switch.
8. Giải thích vì sao hai Prometheus giám sát chéo vẫn không giải quyết hoàn toàn sự cố common-mode.
9. Triển khai sơ đồ giám sát có ít nhất một nhánh thoát khỏi vòng phụ thuộc.
10. Tạo lab cục bộ hai Prometheus để chứng minh sự khác biệt giữa self-scrape và external scrape khi một instance dừng.
11. Thiết lập checklist, runbook và cách chọn thresholds phù hợp với phiên bản và tải thực.
12. Tránh mở `/metrics`, `/-/reload`, admin APIs hay write receivers không xác thực trong production.

## 2. Trước hết phân biệt sáu lớp “Prometheus khỏe”

Một Prometheus có thể trả HTTP `200` ở một endpoint nhưng một phần chức năng giám sát đã bị hỏng.

| Lớp | Câu hỏi cần trả lời | Tín hiệu điển hình | Điều KHÔNG chứng minh được |
| --- | --- | --- | --- |
| Process | Process/container còn chạy? | Container liveness, process uptime, TCP | Không chứng minh scrape/rules thành công |
| Web server | HTTP endpoint có trả được? | `/-/healthy`, `/-/ready`, request latency | Không chứng minh dữ liệu vừa ingest |
| Self-scrape | Prometheus có tự lấy `/metrics`? | `up{job="prometheus-self"}` | Không phát hiện được khi chính rule engine ngừng |
| Data ingest | Targets được scrape, samples vào TSDB? | `scrape_samples_scraped`, TSDB append rate | Không chứng minh mỗi target đều có dữ liệu đúng |
| Rule/alert | Alerting/recording rules đang chạy và gửi alerts? | Rule failures/missed iterations, Alertmanager counters | Không chứng minh notification đến điện thoại |
| End-to-end | Người trực đã nhận được tín hiệu? | External watchdog heartbeat / synthetic notification | Một đường nhận duy nhất có thể là điểm lỗi chung |

Trong vận hành thực tế cần quan sát **cả sáu lớp**, không dùng một đèn `up=1` thay cho tất cả.

### 2.1. Availability khác correctness

Prometheus có thể chạy bình thường nhưng:

- Relabeling bỏ nhầm 100% targets cần theo dõi.
- Một rule group bị trễ hoặc expression lỗi.
- TSDB tăng cardinality đột ngột và sắp hết RAM.
- WAL/compaction gây disk pressure.
- Remote write queue backlog tăng hàng giờ.
- Grafana query đang trả dữ liệu **cũ** sau lỗi remote ingest.
- External Alertmanager không nhận được notifications.

Đây là những vấn đề self-metrics thường giúp phát hiện **trước** khi process chết hoàn toàn.

### 2.2. Tính sẵn sàng của dữ liệu cần observer độc lập

Nếu Prometheus A bị kill, hỏi chính A "A có khỏe không?" là câu hỏi không còn người trả lời. Một **Prometheus B**, blackbox monitor hoặc external synthetic checker vẫn hoạt động mới có thể ghi nhận **A đã mất**.

## 3. Self-scrape thực chất vận hành như thế nào?

Prometheus expose metrics nội bộ tại HTTP endpoint `/metrics`, cùng kiểu exposition dùng cho exporters. Scrape engine có thể cấu hình target là chính HTTP server của nó.

```mermaid
flowchart TD
    P["Prometheus process"]
    P --> H["Internal metric registry<br/>/metrics HTTP"]
    P --> S["Scrape scheduler<br/>job=prometheus-self"]
    S -->|"HTTP GET /metrics"| H
    S -->|"Samples + labels"| T["Local TSDB"]
    T --> Q["PromQL + local rules"]
    Q --> A["Alertmanager"]
```

### 3.1. Đây không phải vòng đệ quy vô hạn

Khi Prometheus scrape `/metrics`:

1. Scrape scheduler gửi một HTTP GET.
2. HTTP handler đọc **giá trị metrics nội bộ đã được instrument** và trả exposition.
3. Scrape engine parse, gắn labels, ghi samples vào TSDB.
4. Lần scrape tiếp theo có thể thấy counters HTTP/scrape đã tăng từ lần trước.

HTTP GET `/metrics` **không tự chạy một PromQL query rồi gọi lại chính nó mãi mãi**. Đây là một quan hệ **quan sát chính mình**, không phải vô hạn recursion.

### 3.2. Vòng phụ thuộc thật nằm ở alerting

```mermaid
flowchart LR
    FAIL["Prometheus process stopped"]
    FAIL --> SCRAPE["No self-scrape loop"]
    FAIL --> RULE["No local rule evaluation"]
    RULE --> ALERT["No new alert notification"]
    ALERT --> SILENCE["Operator may hear nothing"]
```

Nếu chính server cần phát hiện process của nó đã tắt, đường phát hiện/đánh giá/sending alert đều phụ thuộc vào process đang tắt.

### 3.3. Self-scrape còn có tác dụng phụ nhỏ

Mỗi request `/metrics` tốn CPU/network, handler request metrics có thể tăng, scrape engine phải parse/append samples. Với khoảng 15–30s và lượng self-metrics bình thường, overhead tương đối nhỏ, nhưng:

- Không đặt self-scrape interval 100ms rồi xem đó là kiểm tra readiness tốt hơn.
- Không tự dùng `metric_relabel_configs` để copy labels động, gây cardinality.
- Nếu query/rule engine đang quá tải, self-scrape cũng có thể bị trễ.
- Nếu cùng query backend chứa nhiều self-scrape replicas không được phân biệt đúng labels, số liệu tổng có thể bị đếm đôi.

## 4. Cấu hình Prometheus tự thu thập /metrics

Theo hướng dẫn Getting Started chính thức của Prometheus, cấu hình tối thiểu có thể là:

```yaml
# prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          monitor_role: primary
```

### 4.1. Ý nghĩa các trường

- `scrape_interval: 15s`: lịch HTTP GET nội bộ.
- `scrape_timeout: 10s`: timeout phải **không lớn hơn** interval.
- `metrics_path: /metrics`: endpoint tự expose metrics của Prometheus.
- `targets: ["127.0.0.1:9090"]`: chỉ hợp lệ khi server scrape và HTTP endpoint chia sẻ cùng network namespace.
- `job: prometheus-self`: nhãn mục tiêu giúp query riêng self-metrics.
- `monitor_role: primary`: nhãn minh họa ổn định; không tạo metric label theo request ID hoặc Pod UID thay đổi liên tục.

### 4.2. Localhost phụ thuộc topology

| Kiến trúc | Dùng `127.0.0.1:9090` để self-scrape? | Giải thích |
| --- | --- | --- |
| Binary Prometheus trên cùng host/network namespace | **Có** nếu web listen trên địa chỉ đó | Server tự gọi HTTP listener |
| Một Prometheus container trong Pod Kubernetes | **Có** khi process web listen tại loopback/all interfaces trong cùng Pod | Pod có network namespace riêng |
| Prometheus B muốn scrape Prometheus A | **Không** | `127.0.0.1` của B là chính B |
| Grafana chạy Pod khác | **Không** | Grafana localhost không phải Prometheus |
| Docker containers trên bridge khác nhau | Thường **không** | Cần service DNS/port network phù hợp |
| Prometheus sau Kubernetes Service load-balancing A/B | Không thích hợp nếu muốn mỗi replica tự scrape đúng bản thân | Service có thể điều phối sang replica khác |

### 4.3. HTTP listen phải khớp

Ví dụ lab:

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./prom-data \
  --web.listen-address=127.0.0.1:9090
```

Nếu production web server chỉ bind vào địa chỉ khác, thay target tương ứng. Không giải quyết bằng cách bật `0.0.0.0` trên public network không có TLS/auth/network policy.

### 4.4. Không tự cấp quyền quản trị để scrape metrics

GET `/metrics` là HTTP read. Không cần bật `--web.enable-admin-api` hay `--web.enable-lifecycle` chỉ để có self-scrape. Các flags quản trị tạo endpoints khác và tăng bề mặt tấn công.

Nếu Prometheus web có basic auth/TLS thông qua `--web.config.file` hoặc reverse proxy, self-scrape cần client-side `scheme`, `tls_config` và `authorization`/`basic_auth` thích hợp, không vô hiệu xác thực để cho việc tự scrape hoạt động.

## 5. Quy trình kiểm tra self-scrape từ HTTP đến PromQL

### 5.1. HTTP endpoint hoạt động?

```bash
curl -fsS 'http://127.0.0.1:9090/-/healthy'
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/metrics' | head -n 20
```

Trong lab, các lệnh giả định Prometheus HTTP listener ở loopback 9090. Với production TLS/auth, dùng endpoint bảo vệ và quyền truy cập được cấp.

### 5.2. Prometheus đã scrape chưa?

```promql
up{job="prometheus-self"}
```

Kỳ vọng `1` nếu lần scrape gần nhất thành công và series còn hiện diện tại query timestamp.

### 5.3. Có bao nhiêu samples được lấy?

```promql
scrape_samples_scraped{job="prometheus-self"}
```

Metric này được Prometheus **tự sinh cho target scrape**; thường lớn hơn 0. Không có nghĩa tất cả những samples đều được giữ sau `metric_relabel_configs`.

```promql
scrape_samples_post_metric_relabeling{job="prometheus-self"}
```

Nếu chênh lệch lớn, xem `metric_relabel_configs`: rule có thể đang bỏ nhiều metrics nội bộ cần cho troubleshooting.

### 5.4. Scrape có bị sát timeout?

```promql
scrape_duration_seconds{job="prometheus-self"}
```

So với `scrape_timeout` cấu hình 10 giây; không cần xem vài trăm ms như lỗi nếu hệ thống vẫn khỏe. Nhưng nếu duration tăng cùng CPU/disk pressure, có thể có contention.

### 5.5. Xem target và config runtime

- Prometheus UI → **Status → Targets**: self target, last scrape, last error, health.
- **Status → Service Discovery**: discovered target và relabel result.
- **Status → Configuration**: job đã được nạp chưa.
- Logs: reload errors, scrape failures, TSDB errors.
- Query API: đối chiếu đúng labels `job`/`instance`.

**Lưu ý:** khi Prometheus chết toàn bộ, không còn giao diện web/query để xem các tín hiệu này tại chính server đó.

## 6. Các họ metric self-monitoring nên biết

Prometheus expose nhiều metrics có tiền tố `prometheus_`, ngoài Go runtime metrics `go_` và process metrics `process_`. Ngoài ra có các metrics do scrape engine sinh trên mỗi target.

| Nhóm | Ví dụ metric | Ý nghĩa chủ yếu |
| --- | --- | --- |
| Self-target health | `up`, `scrape_duration_seconds`, `scrape_samples_scraped` | Prometheus có scrape được chính endpoint không |
| Process | `process_cpu_seconds_total`, `process_resident_memory_bytes`, `process_start_time_seconds` | CPU, RAM, restart |
| Go runtime | `go_goroutines`, `go_memstats_heap_alloc_bytes` | Go concurrency/heap |
| TSDB head | `prometheus_tsdb_head_series`, `prometheus_tsdb_head_samples_appended_total` | Số series active trong head, append throughput |
| TSDB compaction | `prometheus_tsdb_compactions_total` và metrics failure/latency theo version | Compaction pressure/failures |
| Config reload | `prometheus_config_last_reload_successful`, `prometheus_config_last_reload_success_timestamp_seconds` | Kết quả reload gần nhất |
| Rule evaluation | `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total` | Rule failures/missed iterations |
| Rule timing | `prometheus_rule_group_last_evaluation_duration_seconds`, `prometheus_rule_group_interval_seconds` | Thời gian đánh giá và interval |
| HTTP/query | `prometheus_http_requests_total`, `prometheus_engine_query_duration_seconds` (cấu trúc type tùy version) | Query/API load |
| Remote write | `prometheus_remote_storage_samples_pending`, `prometheus_remote_storage_samples_failed_total` (tên version-specific) | Backpressure/failures |
| Scrape anomalies | `prometheus_target_scrapes_sample_out_of_order_total`, `prometheus_target_scrapes_sample_duplicate_timestamp_total` | Scraped sample timestamp conflicts |

**Không xem bảng trên là danh mục cố định bất biến.** Metrics có thể được đổi tên/labels/type giữa versions; sau khi cập nhật binary hoặc dùng fork, kiểm tra `GET /metrics` thực tế, HELP/TYPE và dashboard/mixin tương ứng với version.

### 6.1. Ba metric không nên nhầm

- `up{job="prometheus-self"}`: kết quả lần scrape HTTP /metrics; **không** phải tổng sức khỏe mọi job.
- `prometheus_tsdb_head_series`: số series trong TSDB head; **không** phải số ứng dụng/targets đang healthy.
- `process_resident_memory_bytes`: memory resident của **Prometheus process**, không đại diện toàn Node/Pod và không thay Kubernetes memory working set.

### 6.2. Vì sao cần labels ổn định?

Nếu hai Prometheus A/B đều self-scrape, cần phân biệt:

```text
up{job="prometheus-self",instance="prom-a:9090"} 1
up{job="prometheus-self",instance="prom-b:9090"} 1
```

Nếu sau relabel cả hai thành cùng `instance="prometheus"`, bạn có thể gộp nhầm nguồn giám sát hoặc tạo conflicting samples. Nếu dùng `external_labels` như `replica=a/b` với remote storage, hãy hiểu self-metrics local và remote có labels khác nhau; không giả định external labels tự có trong TSDB local.

## 7. Process metrics: CPU, RAM, goroutines và restarts

### 7.1. CPU process rate

```promql
rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
```

Giá trị là CPU-seconds/s, thường có thể **lớn hơn 1** nếu process dùng nhiều lõi CPU. Đừng nhầm `1` với 1% CPU.

Ví dụ `0.7` là khoảng 0.7 CPU core theo thời gian quan sát, không phải 70% của mọi CPU cores trên node.

### 7.2. RAM resident

```promql
process_resident_memory_bytes{job="prometheus-self"}
```

Trong dashboard, đổi đơn vị sang MiB/GiB. So với `memory limit` của container nếu chạy Kubernetes; `process_resident_memory_bytes` không luôn bằng container working set và kernel có thể OOMKill theo cgroup.

### 7.3. Go heap/goroutines

```promql
go_goroutines{job="prometheus-self"}
```

```promql
go_memstats_heap_alloc_bytes{job="prometheus-self"}
```

Chúng hỗ trợ phát hiện tăng goroutines/heap, nhưng không tự chứng minh memory leak. Cần so load/query concurrency, GC pressure, TSDB cardinality và một khoảng quan sát đủ dài.

### 7.4. Process restart

```promql
changes(process_start_time_seconds{job="prometheus-self"}[1h])
```

Nếu process start time đổi trong cửa sổ, Prometheus process đã restart **nếu series và samples còn được ghi/quan sát đầy đủ**.

Nếu process chết và self-scrape dừng, không thể dựa vào query trên chính process chết để alert. Trong HA/remote store, một external observer có thể query history phát hiện restarts.

### 7.5. Khởi động lại không luôn là lỗi

Rolling upgrade/restart theo maintenance có thể được phép; alerts cần annotations, `for` và maintenance silences phù hợp. Nhưng nếu process restart lặp lại cùng TSDB head series tăng/cardinality bùng phát, có thể có OOM pressure.

## 8. Scrape target health của toàn Prometheus

Self-scrape chỉ cho biết **Prometheus tự scrape thành công**; quan sát cả những targets khác:

```promql
count by(job) (up)
```

```promql
sum by(job) (up == 0)
```

Query `sum by(job) (up == 0)` đếm targets có sample `up=0`. **Một target hoàn toàn mất khỏi discovery không nhất thiết xuất hiện như `up=0`**; nó có thể biến mất khỏi vector. Vì vậy cần target inventory hoặc `absent` với selectors biết trước.

### 8.1. Thất bại riêng của một job

```promql
sum by(job) (
  up == 0
)
```

Cũng không phát hiện trường hợp **không còn bất kỳ target nào của job**, vì không có input series. Tùy use case, thêm một cảnh báo điều kiện `absent(up{job="business-critical"})`.

### 8.2. Scrape samples count

```promql
scrape_samples_scraped{job="checkout"}
```

Nếu một target vẫn trả HTTP 200 nhưng exporter không expose metric nghiệp vụ, `up=1` vẫn có thể đúng. Giám sát số samples kỳ vọng/metric family canary để phân biệt target HTTP healthy với instrumentation bị mất.

### 8.3. Target relabeling và sample limits

`relabel_configs` quyết định target tồn tại hay bị drop **trước scrape**, `metric_relabel_configs` lọc samples sau scrape. Nếu rules hoặc relabel thay đổi khiến `up{job=...}` mất, hãy kiểm tra job config/Service Discovery chứ không quy mọi sự cố về network.

### 8.4. Service discovery liên quan

Nếu Kubernetes API list/watch bị Forbidden hoặc cấu hình ServiceMonitor không chọn đúng workloads, Prometheus có thể khỏe nhưng không còn targets cần giám sát. Do đó self-metrics về discovery refresh failures/targets và external inventory checks đều có giá trị.

## 9. TSDB: series, samples và cardinality

### 9.1. Số active head series

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

Kết quả là số series hiện có trong head TSDB của Prometheus process. Đây là một **stock**, không phải requests/s.

Nếu số này nhảy từ 1 triệu lên 3 triệu ngay sau rollout và process memory tăng, nghi ngờ nhãn cardinality/target discovery/new metrics.

### 9.2. Tốc độ append

```promql
rate(
  prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
)
```

Kết quả là samples/s append vào TSDB. Nó bao gồm tất cả data sources được ingest vào local TSDB, không chỉ samples của self-scrape target.

### 9.3. Liên hệ với series × scrape cadence

Một ước tính đơn giản với 100.000 series được scrape mỗi 15s:

\[
100\,000 / 15 \approx 6\,667\ \text{samples/s}.
\]

Thực tế có thể khác vì counters/histogram type, dropped metrics, target churn, missing samples, rule outputs, native histogram và remote receivers.

### 9.4. Vì sao không chỉ nhìn disk usage?

Cardinality tăng có thể gây RAM/CPU pressure ở head TSDB **trước khi** filesystem đầy. Self-monitoring cần quan sát head series, append rate, process RSS và query latency cùng nhau.

### 9.5. Không suy một metric bằng một series

Classic histogram có nhiều bucket time series; một request duration instrument có thể tạo hàng chục series theo `le` × route × method × status. Chỉ bật thêm nhãn `user_id` hoặc `request_id` có thể nhân cardinality mạnh hơn vài lần tự scrape Prometheus.

## 10. WAL, compaction, retention và disk pressure

Prometheus TSDB ghi samples mới vào head, ghi WAL, tạo các blocks và thực hiện compaction. Những bước này có thể hỏng một phần khi HTTP server vẫn trả `/-/healthy`.

### 10.1. Các dấu hiệu cần kết hợp

- Dung lượng filesystem hoặc inode gần hết.
- WAL/compaction latency tăng, errors xuất hiện trong logs.
- Local TSDB append errors, head series/heap tăng bất thường.
- Thời gian phục hồi sau restart dài, nhất là với nhiều WAL segments.
- Retention xóa blocks cũ nhưng không cải thiện bottleneck thực sự.

### 10.2. Metric nhóm TSDB

- `prometheus_tsdb_head_series` và `prometheus_tsdb_head_samples_appended_total`.
- `prometheus_tsdb_compactions_total` và counters duration/failure theo version.
- Các metrics về WAL fsync, checkpoint, head chunks, storage blocks và mmap failures khi có trên binary.
- `process_resident_memory_bytes` và metrics disk/volume từ node exporter, kubelet hoặc hệ thống ngoài.

**Tên metrics TSDB có thể thay đổi giữa versions**; không đoán tên một `prometheus_tsdb_*` chưa tồn tại. Luôn kiểm tra `GET /metrics` của binary thực trước khi triển khai rule.

### 10.3. Vì sao cần đo disk ở ngoài?

Nếu disk đầy khiến Prometheus không ghi được samples mới, chính self-metrics về tình trạng disk có thể **không kịp được lưu**. Một node exporter độc lập được Prometheus khác scrape hoặc monitoring của cloud/PVC mới cho phép tiếp tục ghi nhận outage khi TSDB local đã ngừng.

### 10.4. Retention không bảo đảm dữ liệu ngoài outage

Một Prometheus lưu 15 ngày không có nghĩa có đầy đủ số liệu trong 15 ngày. Khi process chết, các khoảng thời gian không được scrape/ingest có **gaps**. Nếu cần điều tra một outage kéo dài, external observer hoặc remote backend cần có dữ liệu trước đó và có thể truy vấn độc lập.

## 11. Recording/alerting rules: lỗi, chậm và mất vòng đánh giá

Prometheus rule engine đánh giá recording rules và alerting rules theo `evaluation_interval` hoặc group interval. Lỗi query, memory pressure hoặc rule quá tốn CPU có thể làm lần đánh giá thất bại hoặc lỡ lịch.

### 11.1. Rule evaluation failures

```promql
increase(
  prometheus_rule_evaluation_failures_total{job="prometheus-self"}[10m]
)
```

Nếu lớn hơn 0, cần xem labels rule group/file và logs để tìm chính expression hỏng. Không đếm mọi rule failure là process outage.

### 11.2. Missed iterations

```promql
increase(
  prometheus_rule_group_iterations_missed_total{job="prometheus-self"}[10m]
)
```

Missed iterations kéo dài có thể làm `for: 5m` trong alerts không đạt timing kỳ vọng. Cần điều tra query duration, concurrent load và group interval.

### 11.3. Đo rule duration/interval

```promql
(
  prometheus_rule_group_last_evaluation_duration_seconds{job="prometheus-self"}
/
  prometheus_rule_group_interval_seconds{job="prometheus-self"}
)
```

Nếu tỷ số tiến gần `1`, rule group sắp dùng hết interval. Biểu thức giả định hai series có compatible labels; đối chiếu output/labels version thực và sửa vector matching nếu cần.

### 11.4. Bẫy vòng phụ thuộc

Nếu chính Prometheus A evaluate alert “rules của A bị lỗi”, khi rule engine A **ngừng hoàn toàn** thì alert không được đánh giá tiếp. Rule này hữu ích để phát hiện lỗi **khi engine còn sống**, không thay thế external availability checks.

## 12. Config reload: process sống nhưng cấu hình mới chưa áp dụng

Một cấu hình không hợp lệ có thể khiến Prometheus từ chối reload và tiếp tục chạy cấu hình cũ.

### 12.1. Metric reload

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

Giá trị `1` nghĩa là lần reload gần nhất thành công, `0` là thất bại. Metric `prometheus_config_last_reload_success_timestamp_seconds` có thể dùng để ghi nhận mốc thành công cuối.

### 12.2. Alert đơn giản

```promql
prometheus_config_last_reload_successful{
  job="prometheus-self"
} == 0
```

Kết hợp `for: 5m` khi muốn người vận hành có thời gian rollback/điều chỉnh.

### 12.3. Kiểm tra trước và sau deploy

```bash
promtool check config prometheus.yml
promtool check rules rules/self-monitor.yml
```

Đây là kiểm tra **syntax/schema**, không chứng minh process đang chạy đã reload file tương ứng. Phải xem Status → Configuration, logs và reload metric khi apply.

### 12.4. Không mở lifecycle/admin API tùy tiện

`GET /metrics` không cần `--web.enable-lifecycle` hoặc `--web.enable-admin-api`. Endpoint reload và admin operations có quyền thay đổi runtime/TSDB, phải được bảo vệ chặt khi có nhu cầu thực.

### 12.5. Khi job self-scrape bị bỏ

Nếu cấu hình mới xóa job `prometheus-self` nhưng server vẫn còn sống, series `up{job="prometheus-self"}` có thể stale/biến mất. Local rule dùng `absent` có thể phát hiện khi engine còn chạy, nhưng vẫn cần external observer để phát hiện khi cả config/rule engine không hoạt động.

## 13. HTTP, query engine và “server alive nhưng Grafana query timeout”

### 13.1. HTTP server metrics

Prometheus có các HTTP metrics cho số requests, latency, codes. Ví dụ ở một số versions:

```promql
sum by(code) (
  rate(prometheus_http_requests_total{job="prometheus-self"}[5m])
)
```

Thực tế handler metrics và label key `code`/`handler` thay đổi theo version; phải inspect `/metrics` để chắc có family phù hợp trước khi lưu alert.

### 13.2. Query duration metrics

Các phiên bản Prometheus expose metrics query engine, ví dụ family `prometheus_engine_query_duration_seconds`. Không viết `histogram_quantile(..._bucket)` nếu type của family đó là **Summary** chứ không phải classic histogram.

Kiểm tra `# TYPE` exposition. Nếu cần p95 theo nhiều replicas, dùng histogram thật có buckets tương thích hoặc dashboard per-instance summary quantile với nhận thức giới hạn aggregate.

### 13.3. Khi nào nghi ngờ quá tải query?

- Grafana panels timeout, nhưng `/-/healthy` vẫn 200.
- Rule group evaluation duration gần interval.
- CPU/Go heap/memory tăng ở giờ dashboards chạy nhiều queries.
- Queries regex hoặc joins trên nhãn cardinality cao.
- Query frontend chịu concurrency cao hoặc API return HTTP 422/503/504 tùy tình huống.

### 13.4. `vector(1)` không chứng minh ingest khỏe

```promql
vector(1)
```

Query hằng số có thể trả 1 ngay cả khi Prometheus không còn scrape target nào. Nó chỉ chứng minh một phần **query engine**, không kiểm chứng dữ liệu vừa ingest.

Synthetic end-to-end check nên **scrape/push canary metric thật**, rồi query giá trị và timestamp mới qua đúng query path mà người dùng sử dụng.

## 14. Remote Write: local có data nhưng backend xa bị trễ

```mermaid
flowchart LR
    E["Exporters"] --> S["Prometheus scrape"]
    S --> WAL["Local TSDB/WAL"]
    WAL --> RW["Remote write queue"]
    RW -->|"HTTP remote write"| R["Backend Mimir / Cortex / Receive"]
    R --> G["Grafana / remote Ruler"]
```

### 14.1. Một số metrics quan trọng

- `prometheus_remote_storage_samples_pending`: pending samples theo receiver/queue.
- `prometheus_remote_storage_samples_failed_total` hoặc family có tên tương đương theo version.
- `prometheus_remote_storage_samples_retried_total`: số retry.
- `prometheus_remote_storage_queue_highest_sent_timestamp_seconds`: timestamp gần nhất mà remote queue báo đã gửi.
- Shards/queue capacity, send rate, receiver errors.

Prometheus và mixin có giai đoạn **đổi tên remote-write counters**, nên phải xác minh metric names thực tại binary đang vận hành.

### 14.2. Độ trễ gửi

```promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  job="prometheus-self"
}
```

Nếu có dữ liệu và metric này tồn tại, độ chênh giúp xác định write lag. **Timestamp đã gửi không bảo đảm remote backend đã persist và query được**; muốn end-to-end freshness phải query remote.

### 14.3. Pending queue

```promql
prometheus_remote_storage_samples_pending{job="prometheus-self"}
```

Pending cao kéo dài cùng send failures có thể là network outage, backend quota, remote receiver lỗi hoặc queue không đủ năng lực. Một spike ngắn do restart chưa chắc là sự cố cần paging.

### 14.4. Vòng phụ thuộc của remote monitoring

Nếu A remote-write self-metrics đến backend R và R có **ruler độc lập** để cảnh báo mất dữ liệu của A, R có thể phát hiện A không gửi nếu R còn hoạt động. Nhưng remote backend/Ruler cũng là một dependency cần được giám sát ngoài failure domain của nó.

## 15. `up == 0`, `absent`, staleness và “No data”

### 15.1. Khi Prometheus vẫn chạy nhưng self target không scrape được

Nếu scheduler còn hoạt động và target còn được cấu hình, failed scrape thường tạo:

```text
up{job="prometheus-self",instance="127.0.0.1:9090"} 0
```

Khi process Prometheus **đã chết**, scheduler không chạy để ghi `up=0` cho chính nó.

### 15.2. Khi job biến mất

Nếu self-scrape job bị xóa khỏi config, target không còn. Sau staleness/lookback, instant query:

```promql
up{job="prometheus-self"} == 0
```

có thể trả **vector rỗng** chứ không trả 0. Vector rỗng không tạo alert firing chỉ vì biểu thức so sánh `== 0`.

### 15.3. Dùng `absent` để phát hiện thiếu instant series

```promql
absent(
  up{job="prometheus-self",instance="127.0.0.1:9090"}
)
```

Khi không có series phù hợp tại thời điểm query, `absent` trả một vector `1`. Nếu evaluator vẫn còn sống, local rule có thể cảnh báo job mất. Nhưng khi chính evaluator chết, rule `absent` cũng không được chạy.

### 15.4. Dùng `absent_over_time` từ observer khác

```promql
absent_over_time(
  up{job="prometheus-observed",instance="prom-a:9090"}[5m]
)
```

Chạy trên **Prometheus B** hoặc ruler remote có data của A, nó phát hiện không có samples matching suốt 5 phút. Chọn đúng labels của **series quan sát A trong backend B**, không nhầm với local `job="prometheus-self"` của A.

### 15.5. Freshness check

```promql
time() - timestamp(
  up{job="prometheus-observed",instance="prom-a:9090"}
)
```

Cho biết tuổi sample được query engine chọn khi series vẫn hiện diện trong lookback. Nếu series hoàn toàn biến mất, biểu thức có thể rỗng; cần phối hợp với `absent_over_time`.

### 15.6. No data không tự là 0

Trong Grafana, "No data" và "Error" có chính sách xử lý riêng tùy loại alerting. Không đặt mặc định silence khi source không trả series; kiểm tra Grafana-managed alert evaluation engine có độc lập, data source URL, credentials và cấu hình cho No Data/Error.

## 16. Sáu mô hình phụ thuộc vòng và rủi ro

### 16.1. Chỉ self-scrape

```text
Prometheus A --> A:/metrics --> A TSDB --> A alert rules
```

Đủ self-health lúc A còn sống; không alert khi A chết.

### 16.2. Chỉ Grafana đọc A

```text
Grafana --> Prometheus A query API
```

Khi A chết, panel báo no data/error. Nếu Grafana có hệ thống alert độc lập và chủ động ping endpoint, có thể phát hiện; dashboard đơn thuần không tự gửi notifications.

### 16.3. Hai replicas A/B nhìn nhau

```text
A --> metrics của B
B --> metrics của A
```

Một replica chết, replica kia có thể alert. **Cả hai chết cùng lúc** thì không còn người alert.

### 16.4. Hai replicas chung node/region/PVC/network

Dù là hai processes, chúng vẫn có thể cùng lỗi do common node, cluster control plane, shared storage, DNS, credentials hoặc network.

### 16.5. Chỉ remote backend do cùng team vận hành

A remote-write sang R; R đánh giá alerts về A. Nếu cả A/R chung failure domain, vòng phụ thuộc được dời đi chứ chưa được cắt hoàn toàn.

### 16.6. Watchdog gửi qua một kênh duy nhất

A rule → Alertmanager → internal webhook trong cùng cluster. Nếu toàn cluster/network lỗi, không có notification đến người trực. Cần **external receiver** phát hiện khi **không còn nhận heartbeat**, không chỉ lúc nhận một alert có trạng thái firing.

## 17. Self-alert rules: phát hiện lỗi khi rule engine còn sống

Một rules file minh họa dùng trong lab (các biểu thức giả định metrics names hiện diện trên binary của bạn):

```yaml
groups:
  - name: prometheus-self
    interval: 30s
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus-self"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được endpoint /metrics của chính nó"

      - alert: PrometheusSelfScrapeMissing
        expr: absent(up{job="prometheus-self"})
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Không còn self-scrape target trong dữ liệu Prometheus"

      - alert: PrometheusConfigReloadFailed
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-self"
          } == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Lần reload cấu hình Prometheus gần nhất thất bại"

      - alert: PrometheusRuleEvaluationFailures
        expr: |
          increase(
            prometheus_rule_evaluation_failures_total{
              job="prometheus-self"
            }[10m]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus có lỗi đánh giá rule"
```

### 17.1. Những giới hạn phải ghi rõ

- Nếu A chết, **không rule nào trên A còn được evaluate**.
- `up == 0` không phát hiện chính process A đã tắt.
- `absent(...)` chỉ phát hiện thiếu target nếu rule engine vẫn chạy.
- Nếu chính label `job` đổi, cả các rules dùng selector cũ cần review.
- Rules chỉ gửi alert khi Prometheus được cấu hình Alertmanager/notification path đúng.
- Alertmanager có thể đang down; việc alert firing trong Prometheus chưa chứng minh người trực đã nhận notification.

### 17.2. Kiểm tra rules trước khi reload

```bash
promtool check rules rules/self-monitor.yml
promtool check config prometheus.yml
```

Không xem syntax check tương đương với end-to-end alert delivery test.

## 18. Cắt vòng phụ thuộc bằng một observer thực sự độc lập

Hãy tách **đối tượng bị giám sát** khỏi **bộ đánh giá tình trạng của nó**.

```mermaid
flowchart TD
    PA["Prometheus A<br/>app monitoring"]
    PB["Prometheus B<br/>meta monitoring / peer"]
    EXT["External heartbeat/probe<br/>other failure domain"]
    AM["Alertmanager"]
    ON["On-call"]

    PA -->|"self /metrics"| PA
    PB -->|"GET A:/metrics + readiness"| PA
    PB -->|"alerts về A"| AM
    PA -->|"Watchdog firing"| AM
    AM -->|"periodic heartbeat"| EXT
    EXT -->|"No heartbeat within deadline"| ON
    AM -->|"normal alerts"| ON
```

Các thành phần trong sơ đồ cần được triển khai với đường mạng, quyền và failure domains được đánh giá cụ thể.

### 18.1. Observer độc lập có những đặc tính gì?

Một observer đủ hữu ích để phát hiện outage của A cần:

- Có **process/runtime riêng** không phụ thuộc A.
- Có nơi **lưu và/hoặc đánh giá** dữ liệu riêng; không query A khi A đang chết để quyết định A có chết không.
- Có đường **notification** tồn tại ngay cả khi A không hoạt động.
- Có inventory nhận dạng từng Prometheus instance/cluster được kỳ vọng.
- Có heartbeat/probe timeout rõ ràng, không chỉ nhìn một sample từ một ngày trước.

### 18.2. Độc lập mức nào là đủ?

- B trên cùng Node với A: bắt một process A chết, **không** bắt khi node chết cả A/B.
- B khác node, cùng Kubernetes cluster: bắt node outage, **không** chắc bắt control-plane/network region outage.
- B khác cluster/region: giảm common-mode region, vẫn có thể cùng DNS/provider/IAM.
- External watchdog service: giúp phát hiện khi alerting pipeline/cluster không gửi heartbeat, nhưng external service và paging channel vẫn có dependencies riêng.

Không có “zero dependency”. Thiết kế theo failure domains quan trọng và mức độ rủi ro chấp nhận được.

### 18.3. Đừng giám sát đơn lẻ bằng load-balanced Service

Nếu một Service phân tải tới hai Prometheus replicas A và B, observer probe Service nhận `200` từ B trong khi A đã chết; bạn mất tín hiệu về **từng instance**.

Nên có:

- Endpoint trực tiếp của A và B cho per-instance health.
- Service-level probe cho availability của **cả dịch vụ**.
- Source labels tách biệt cho per-instance alerts và cluster-level alerts.

## 19. Prometheus B scrape Prometheus A để theo dõi từ bên ngoài

Một cấu hình B đơn giản:

```yaml
# prometheus-b.yml — ví dụ hai jobs
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-b-self
    static_configs:
      - targets: ["127.0.0.1:19091"]

  - job_name: prometheus-a-observed
    static_configs:
      - targets: ["prom-a.internal:9090"]
        labels:
          observed_role: primary
```

**Điều kiện:** `prom-a.internal:9090` là địa chỉ A mà **B** có thể kết nối, không phải chính B. Ví dụ `prom-a.internal` cần được thay bằng DNS đã được triển khai và bảo vệ. Trong lab cùng máy ở phần sau, B có thể gọi `127.0.0.1:19090` vì A/B cùng host/network namespace.

### 19.1. B có thể biết A down

Khi A dừng, B vẫn còn scrape scheduler; B ghi:

```text
up{job="prometheus-a-observed",instance="prom-a.internal:9090"} 0
```

và rule engine B có thể tạo alert.

### 19.2. Cảnh báo B giám sát A

```yaml
groups:
  - name: meta-monitoring
    rules:
      - alert: PrometheusAUnavailable
        expr: |
          up{job="prometheus-a-observed"} == 0
          or
          absent(up{job="prometheus-a-observed"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus A không còn được observer B scrape"
          description: "Điều tra A process, endpoint, network và label/discovery."
```

`or absent(...)` hỗ trợ trường hợp job hoàn toàn biến mất trong khi B vẫn có khả năng evaluate rule. Nhưng đừng dùng matcher quá rộng khi job có nhiều targets: nếu một trong 2 targets biến mất mà target kia vẫn có `up`, `absent(up{job=...})` sẽ không phát hiện target bị mất riêng lẻ; dùng inventory/fixed `instance` hoặc rule cho từng expected source.

### 19.3. Còn nếu B chết?

Rule của B không chạy. Cần A giám sát B, đồng thời có observer/watcher thứ ba độc lập để bắt mất cả cặp hoặc mất alert pipeline.

### 19.4. B không thể biết “process A chết” và “network tới A lỗi” chỉ từ up

`up=0` trên B nói rằng **B không scrape được A**, không tự khẳng định nguyên nhân là process A chết. Cần phối hợp:

- Probe từ nhiều network vantage points.
- Process/systemd/Kubernetes Pod status.
- Logs, TLS/auth/NetworkPolicy.
- Blackbox DNS/TCP/HTTP probing.

Cách ghi summary “A không được observer scrape” chính xác hơn khẳng định “A đã chết”.

## 20. Blackbox probe: kiểm tra HTTP health từ một nơi khác

Prometheus cung cấp hai endpoint health phổ biến:

```text
GET /-/healthy
GET /-/ready
```

- `/-/healthy` thường trả healthy khi web process sẵn sàng xử lý health request.
- `/-/ready` dùng cho readiness; có thể phản ánh giai đoạn startup/TSDB chuẩn bị.
- Hai endpoint **không** chứng minh targets đều scrape thành công, rules/notifications hoạt động hay remote write không trễ.

### 20.1. Blackbox Exporter với HTTP module

Một exporter probe có module `http_2xx` và query:

```text
http://blackbox-exporter:9115/probe?module=http_2xx&target=https://prom-a.example.net/-/ready
```

Nó expose `probe_success` và các metrics HTTP/DNS/TLS/timing. Đây là ví dụ topology, không phải một URL production có thật.

### 20.2. Scrape config của observer

```yaml
scrape_configs:
  - job_name: prometheus-readiness-probe
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://prom-a.example.net/-/ready
          - https://prom-b.example.net/-/ready
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc:9115
```

Cần triển khai Blackbox Exporter với module `http_2xx`, DNS, TLS/credential và network policy thích hợp. Cấu hình này **chỉ đúng** nếu observer Prometheus scrape được Blackbox Exporter và exporter truy cập được URLs cần probe.

### 20.3. Biểu thức alert

```promql
probe_success{job="prometheus-readiness-probe"} == 0
```

`probe_success=0` có thể là HTTP status sai, DNS, timeout, TLS, auth hay network. Không suy ngay process Prometheus chết.

`absent_over_time(probe_success{instance="..."}[5m])` giúp phân biệt probe target biến mất, nhưng rule evaluator vẫn phải hoạt động và source identity phải chính xác.

### 20.4. Vì sao kiểm tra readiness khác query canary?

`/-/ready` trả 200 chỉ chứng minh readiness theo implementation, **không** chạy một query kiểm tra ingest data mới. Nếu muốn end-to-end SLO:

1. Probe web readiness.
2. Query `/api/v1/query` của A hoặc remote frontend.
3. Đọc một metric canary với timestamp mới.
4. Xác minh pipeline alert notifications.

Một hệ thống có thể đạt 1 nhưng thất bại ở 3 hoặc 4.

## 21. Watchdog/dead-man switch: phát hiện sự im lặng của alerting pipeline

Một trong những pattern quan trọng để cắt vòng phụ thuộc là **Watchdog**: rule **luôn firing** khi Prometheus rule engine vẫn đánh giá. Alertmanager định kỳ chuyển notification tới **bộ nhận heartbeat bên ngoài**. Bộ nhận này theo dõi **thời điểm cuối nhận heartbeat** và cảnh báo khi quá hạn.

```mermaid
flowchart LR
    P["Prometheus rule engine"] -->|"Watchdog vector(1)"| AM["Alertmanager"]
    AM -->|"repeat notifications"| D["External dead-man checker"]
    D -->|"Heartbeat missing"| N["Independent notification / on-call"]
```

### 21.1. Rule Watchdog

```yaml
groups:
  - name: watchdog
    interval: 30s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Heartbeat của pipeline cảnh báo Prometheus"
```

`vector(1)` trả một instant vector không phụ thuộc vào source metrics nên khi rule engine còn chạy, alert luôn firing.

### 21.2. Vì sao đây là kiểm tra end-to-end?

Một alert luôn firing chỉ có ý nghĩa nếu **nơi nhận cuối cùng** kỳ vọng có notification lặp lại.

- Prometheus dừng → không đánh giá/gửi Watchdog tiếp.
- Prometheus gửi nhưng Alertmanager dừng → heartbeat không đến.
- Alertmanager hoạt động nhưng webhook credentials/network lỗi → heartbeat không đến.
- External checker thấy **không còn nhận notification đúng hạn** → phát báo động qua đường cảnh báo riêng.

### 21.3. Alertmanager phải route riêng

Ví dụ **trích route** minh họa (không phải một Alertmanager config hoàn chỉnh):

```yaml
route:
  receiver: primary-notifications
  routes:
    - receiver: external-deadman
      matchers:
        - alertname="Watchdog"
      group_wait: 0s
      group_interval: 1m
      repeat_interval: 5m
```

Cấu hình hoàn chỉnh phải khai báo `receivers`, credentials, timeouts và đường gửi cụ thể; không copy snippet này như một deployable config không có receivers.

### 21.4. Chọn timeout của external checker

Nếu heartbeat dự kiến tới mỗi 5 phút, external checker có thể cảnh báo khi không thấy heartbeat khoảng 10–15 phút, **tùy SLA và jitter thực tế**. Cần đo repeat behavior, backoff, Alertmanager group_interval, network variance và maintenance silences trước khi chốt.

Timeout quá ngắn gây false pages; quá dài làm phát hiện chậm. Đây là SLO về **giám sát im lặng**, không tự đồng nghĩa với SLO dịch vụ checkout.

### 21.5. Watchdog không thay mọi loại alert

Watchdog chứng minh một đường rule→Alertmanager→receiver vẫn có heartbeat. Nó **không** chứng minh:

- Mọi metric source được scrape.
- Một alert business-critical có expression đúng.
- Mọi notification route/channel đều hoạt động.
- Remote write không backlog.
- Toàn bộ Prometheus replicas cùng khỏe nếu Watchdog của hai replicas bị Alertmanager gộp thành một.

### 21.6. HA Watchdog identities

Nếu A/B cùng gửi Watchdog với cùng labels, Alertmanager có thể group/dedup chúng thành một alert logical. Khi một replica ngừng nhưng replica kia vẫn còn, external heartbeat có thể **không mất**.

Muốn monitor **mỗi replica**, dùng stable identity phân biệt và routing/thời gian kỳ vọng riêng, đồng thời cân nhắc tránh paging trùng. Muốn monitor **cluster-level alert availability**, một Watchdog chung có thể hợp lý, nhưng bổ sung per-replica external scrape.

### 21.7. Không dùng chính Alertmanager làm checker duy nhất

Alertmanager hiển thị Watchdog firing có ích khi nó đang chạy. Nếu chính Alertmanager down, bạn không thể hỏi nó alert còn firing hay không. Bộ nhận heartbeat **ngoài Alertmanager** mới nhận diện việc không còn notifications.

## 22. Ba tầng quan sát nên ghép lại

| Tầng | Observer | Phát hiện | Không phát hiện hoàn toàn |
| --- | --- | --- | --- |
| Nội bộ (self) | Prometheus A tự scrape | TSDB cardinality, rule failures, memory, reload, remote backlog khi A sống | A chết hoàn toàn |
| Peer/external scrape | Prometheus B hoặc blackbox từ nơi khác | A không reachable, HTTP không ready, A self-metrics biến mất | B và A cùng mất nếu chung failure domain |
| End-to-end external heartbeat | Dead-man receiver độc lập | Alerting pipeline ngừng gửi Watchdog | Một business metric bị sai nhưng pipeline vẫn gửi heartbeat |

Một deployment quan trọng nên có **ít nhất hai tầng ở hai failure domains**, và nếu pager quan trọng, thêm heartbeat end-to-end.

### 22.1. Thiết kế cho multi-cluster

```mermaid
flowchart TD
    subgraph prod["Production cluster"]
      PA["Prometheus A"]
      PB["Prometheus B"]
      AM["Alertmanager"]
      PA --> AM
      PB --> AM
    end
    subgraph observer["Observer cluster / service"]
      PX["Meta Prometheus / external probe"]
      DM["External Watchdog receiver"]
    end
    PX -->|"Scrape/query A and B"| PA
    PX -->|"Scrape/query A and B"| PB
    AM -->|"Watchdog"| DM
    PX -->|"Alerts via independent path"| DM
```

Triển khai thực tế có thể dùng managed synthetic monitor thay meta Prometheus. Quan trọng là **dịch vụ giám sát A không phụ thuộc toàn bộ vào A**.

## 23. Kubernetes và Prometheus Operator: self-metrics ở đâu?

Trong Kubernetes, Prometheus thường chạy StatefulSet/Pods, có thể được tạo bởi Prometheus Operator và kube-prometheus-stack.

### 23.1. Self-scrape từ chính Pod

Mỗi Prometheus Pod có thể expose `/metrics` tại port web (thường 9090). Nếu tự scrape qua `127.0.0.1:9090`, đó là **chính Pod replica**.

Trong HA StatefulSet có 2 replicas, mỗi replica tự thu self-metrics local; external labels/replica labels cần đúng khi đưa dữ liệu tới hệ thống query liên cụm.

### 23.2. Scrape từ observer qua Service

Nếu observer dùng Service load-balancing đến hai Prometheus Pods, chỉ có thể thấy một replica mỗi lần. Dùng PodMonitor/EndpointSlice discovery hoặc per-Pod headless Service/stable address khi cần **monitor từng instance**.

### 23.3. Operator self-metrics là lớp khác

Prometheus Operator controller, kube-state-metrics, Alertmanager và Prometheus server là **các processes riêng**. Scrape metrics của Operator không thay thế scrape của Prometheus server; giám sát Alertmanager readiness không tự chứng minh Prometheus rule engine đang chạy.

### 23.4. Pod health vs TSDB readiness

- Kubernetes liveness probe xác định có nên restart Pod.
- Readiness probe quyết định Pod có sẵn sàng nhận requests.
- Metrics probe/scrape giúp quan sát chi tiết bên trong.
- External observer nên có đường biết **Pod mất hoàn toàn** khi cluster/metrics server không thể cung cấp samples mới.

### 23.5. RBAC không cần thêm quyền để self-scrape loopback

Self-scrape `127.0.0.1:9090/metrics` là HTTP nội bộ Pod, **không** cần Kubernetes API `get/list/watch pods`. Nhưng nếu observer dùng Kubernetes Service Discovery để tìm Prometheus Pods, observer ServiceAccount cần RBAC đọc Pods/Services/EndpointSlices phù hợp scope. Hai quyền khác nhau.

### 23.6. Đừng dùng Pod UID làm nguồn định danh duy nhất

Pod UID đổi sau restart, dễ tạo series churn và làm khó detection. Với HA StatefulSet, dùng stable Pod name/Prometheus replica identity, cluster/namespace labels ổn định, đồng thời lưu `process_start_time_seconds` để phát hiện restarts.

## 24. Grafana và cảnh báo “No Data” cho Prometheus datasource

Grafana dashboard hiển thị self-metrics Prometheus từ datasource Prometheus A sẽ mất data khi A không query được.

### 24.1. Dashboard không phải alert

Một panel đỏ, spinner hoặc “No data” không tự gửi notification. Nếu cần alert dựa trên sự cố datasource, phải dùng cơ chế Grafana-managed alerting có **rule evaluator riêng**, notification contact point và policy phù hợp cho “Error”/“No Data”.

### 24.2. Grafana cũng có failure domains

Nếu Grafana chạy cùng cluster/node/network với A, một outage chung có thể làm Grafana cũng ngừng evaluate/send alerts. Không xem Grafana như một independent external monitor nếu còn shared dependencies đáng kể.

### 24.3. Bài kiểm tra end-to-end qua Grafana

- Dashboard dùng đúng datasource/backend nào?
- Endpoint query có sẵn sau khi A process dừng?
- Grafana rule evaluator có tiếp tục chạy không?
- Rule đánh giá “Error/No Data” thế nào?
- Contact point còn kết nối mạng khi cluster outage không?
- Có synthetic test xác minh notification đã đến hệ thống trực ca không?

### 24.4. Tránh dashboards bị che bởi historical data

Một panel `last 24h` có thể vẫn hiển thị chuỗi lịch sử khi A đã mất vài phút. Thêm panel freshness, query recent window và chỉ báo “last sample age” trên **observer backend**, không chỉ vẽ trend dài hạn.

## 25. Lab: hai Prometheus độc lập trên một host để chứng minh giới hạn của self-scrape

**Mục tiêu:** chạy Prometheus A và B dưới hai processes riêng. A tự scrape mình; B tự scrape mình **và** scrape A. Khi tắt A:

- Không thể query A vì HTTP server A đã ngừng.
- B còn chạy và ghi `up{job="observe-prom-a"}=0`.
- Rule `PrometheusALost` của B có thể chuyển sang firing.
- B tự scrape không thay thế cho Watchdog/Alertmanager nếu cần **gửi notifications**.

Đây là lab trên **một host**, minh họa tính độc lập ở mức **process**, không chứng minh HA khi cả host/network/storage cùng chết. Worker **không chạy lab**; mã dành cho người học thực hiện trong môi trường thử nghiệm được cấp quyền.

### 25.1. Chuẩn bị và giới hạn

Cần:

- Binary `prometheus` và `promtool` cùng phiên bản tương thích.
- Terminal Linux/WSL/macOS với `curl`, quyền chạy hai processes.
- Ports `19090` và `19091` còn trống.
- Dung lượng disk tạm đủ cho hai TSDBs.
- Không có credentials production hoặc endpoints public.

Kiểm tra thư mục lab không tồn tại trước khi dùng:

```bash
LAB="/tmp/prom-self-monitor-lesson"

test ! -e "$LAB" || {
  echo "Directory already exists; choose a new lab path" >&2
  exit 1
}

mkdir -p "$LAB/a-data" "$LAB/b-data"
```

Không dùng `rm -rf` cho một TSDB path còn tồn tại hoặc đang có process khác ghi.

### 25.2. Config Prometheus A

Lưu `/tmp/prom-self-monitor-lesson/a.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prom-a-self
    static_configs:
      - targets: ["127.0.0.1:19090"]
        labels:
          observer_role: self
```

A chỉ có self-scrape job.

### 25.3. Config Prometheus B

Lưu `/tmp/prom-self-monitor-lesson/b.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

rule_files:
  - /tmp/prom-self-monitor-lesson/b-rules.yml

scrape_configs:
  - job_name: prom-b-self
    static_configs:
      - targets: ["127.0.0.1:19091"]

  - job_name: observe-prom-a
    static_configs:
      - targets: ["127.0.0.1:19090"]
        labels:
          observed_role: primary
```

Do hai processes chạy **cùng host/network namespace**, B có thể dùng `127.0.0.1:19090` để gọi A. Trong hai Pods Kubernetes khác nhau, **không được copy địa chỉ localhost này**; dùng DNS/Pod address đúng.

### 25.4. Rule trên B phát hiện A mất

Lưu `/tmp/prom-self-monitor-lesson/b-rules.yml`:

```yaml
groups:
  - name: meta-monitoring
    interval: 5s
    rules:
      - alert: PrometheusALost
        expr: |
          up{
            job="observe-prom-a",
            instance="127.0.0.1:19090"
          } == 0
          or
          absent(
            up{
              job="observe-prom-a",
              instance="127.0.0.1:19090"
            }
          )
        for: 20s
        labels:
          severity: warning
        annotations:
          summary: "B không thể scrape Prometheus A"
          description: "Kiểm tra A process, network và target config."
```

Vì rule dùng exact `job`/`instance`, khi job này hoàn toàn biến mất trong B nhưng B vẫn còn rule engine, `absent` vẫn tạo kết quả. Không dùng `absent(up{job=...})` cho một tập targets nhiều instances nếu muốn phát hiện mất một instance riêng lẻ.

### 25.5. Kiểm tra config/rules

```bash
promtool check config "$LAB/a.yml"
promtool check config "$LAB/b.yml"
promtool check rules "$LAB/b-rules.yml"
```

Lưu ý `b.yml` tham chiếu rule file bằng đường dẫn tuyệt đối. Nếu đổi `LAB` path, **phải sửa đường dẫn rule_files bên trong b.yml**, vì Prometheus không tự thay shell environment variable trong YAML path.

### 25.6. Chạy Prometheus A

Terminal A:

```bash
prometheus \
  --config.file="$LAB/a.yml" \
  --storage.tsdb.path="$LAB/a-data" \
  --web.listen-address=127.0.0.1:19090
```

### 25.7. Chạy Prometheus B

Terminal B:

```bash
prometheus \
  --config.file="$LAB/b.yml" \
  --storage.tsdb.path="$LAB/b-data" \
  --web.listen-address=127.0.0.1:19091
```

Không để hai processes cùng ghi vào **một** TSDB directory; Prometheus không hỗ trợ hai writers tự do trên một local TSDB path.

### 25.8. Kiểm tra lúc cả hai khỏe

Terminal thứ ba:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'
curl -fsS 'http://127.0.0.1:19091/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="prom-a-self"}'

curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="observe-prom-a"}'
```

Sau vài lần scrape, kỳ vọng A tự thấy `up=1` và B quan sát A cũng `up=1`.

### 25.9. Tắt riêng A

Tại terminal A, dừng Prometheus A có kiểm soát bằng Ctrl+C. **Giữ B đang chạy**.

Truy vấn A:

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="prom-a-self"}'
```

Sẽ không kết nối được (nếu A đã ngừng thực sự). Quan trọng: bạn **không nhìn thấy local `up=0` trên A**, vì không còn A để query.

### 25.10. Query B sau khi A dừng

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="observe-prom-a"}'
```

Kỳ vọng `0` nếu B vẫn có job và scrape thất bại.

Khi rule trên B đã evaluate quá `for: 20s`:

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="PrometheusALost",alertstate="firing"}'
```

Kỳ vọng có một alert series firing. Nếu chưa có, kiểm tra:

- B đang chạy và job target đúng.
- Thời gian đã vượt `for` và lần evaluation.
- Rule file thực sự được nạp.
- `promtool check rules` có lỗi không.
- Giá trị `up` có 0 hay job name khác không.

### 25.11. Phân biệt firing với notification đã gửi

Lab trên **chưa cấu hình Alertmanager**, nên chỉ chứng minh B có thể **evaluate** alert. Không được viết “đã nhận notification” nếu chưa cấu hình B→Alertmanager→receiver và kiểm tra bằng cách nhận notification thật.

Để kiểm tra delivery, triển khai Alertmanager và kênh thử nghiệm an toàn, xác nhận receiver thực sự nhận đúng alert. Đó là bước riêng, không nhất thiết để hiểu self-scrape circular dependency.

### 25.12. Khởi động lại A

Khởi động lại tiến trình A bằng lệnh ở mục 25.6. B sẽ quay lại thấy `up=1`; alert `PrometheusALost` có thể chuyển resolved theo rule evaluation và Alertmanager configuration.

Quan sát `process_start_time_seconds` của A để thấy mốc restart đã đổi.

### 25.13. Thử dừng B (chỉ lab)

Nếu A đang chạy mà B dừng, **rule trên B không chạy**. Vì A trong lab không quan sát B, không có bộ phát hiện B down. Đây là minh họa rằng giám sát chéo phải được thiết kế cố ý, và **thậm chí A+B cross-watch cũng không đủ cho common-mode outage**.

### 25.14. Giới hạn rõ ràng

Lab không kiểm tra:

- Hai nodes, multi-zone/region và HA storage.
- Kubernetes Operator reconciliation.
- Alertmanager delivery và external Watchdog.
- SLO latency của external checker.
- Remote write failover hoặc HA dedup.
- Storage retention/TSDB corruption recovery.

Không dùng lab 2 processes cùng host để tuyên bố kiến trúc đã đạt HA production.

### 25.15. Kết thúc an toàn

Dừng A/B processes từ đúng terminals. Chỉ dọn folders do lab tạo sau khi xác minh không còn processes dùng TSDB paths; không xóa nhầm dữ liệu của deployment thật.

## 26. Lab mở rộng: Watchdog mất nhịp khi pipeline dừng

Phần này là **bài thực hành thiết kế**, cần một Alertmanager và external heartbeat receiver được cấp quyền (staging) để chạy thật.

### 26.1. Thêm Watchdog rule

```yaml
groups:
  - name: watchdog
    interval: 30s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Heartbeat của hệ thống alerting"
```

### 26.2. Route đến external checker

Alertmanager cần `route` đặc thù `alertname="Watchdog"` và receiver webhook/paging integration mà external checker quản lý. Một địa chỉ endpoint riêng được cấu hình qua secret/TLS; không dùng webhook public không xác thực.

### 26.3. Xây thời gian kỳ vọng

Giả sử `repeat_interval=5m`, hãy ghi lại:

- Thời điểm receiver bắt đầu nhận Watchdog.
- Khoảng cách thực giữa heartbeat notifications.
- Thời gian Alertmanager restart/silence.
- False positives trong network jitter.
- Timeout checker dùng để page nếu không nhận trong 10–15m hoặc ngưỡng do SLO chọn.

### 26.4. Thử nghiệm có kiểm soát

Chỉ trong staging:

1. Xác nhận external checker nhận ít nhất vài heartbeats.
2. Tạm chặn/stop đúng một component alert pipeline staging.
3. Quan sát checker báo mất heartbeat sau deadline.
4. Khôi phục pipeline.
5. Xác nhận checker đánh dấu recovered khi heartbeat trở lại.

**Không tắt hệ thống cảnh báo production để thử watchdog**, trừ khi đã có change window, owner/on-call đồng ý và kế hoạch rollback.

### 26.5. Kết quả nghiệm thu

- Receiver độc lập không cần query Prometheus A mới biết heartbeat đã mất.
- Pipeline lỗi ở Prometheus hoặc Alertmanager đều dẫn tới heartbeat timeout.
- Một Watchdog chung cho cặp HA **không** tự báo khi chỉ một replica mất nếu replica kia duy trì cùng alert identity.

## 27. Bộ dashboard meta-monitoring tối thiểu

Đề xuất 10 panels, phân biệt **nguồn nội bộ** và **nguồn độc lập**.

| Panel | Query/tín hiệu | Observer phù hợp | Vì sao cần? |
| --- | --- | --- | --- |
| Prometheus instance reachability | `up{job="prometheus-observed"}` hoặc `probe_success` | B/external | Bắt A unreachable |
| Self-scrape health | `up{job="prometheus-self"}` | A, có thể remote | Kiểm tra scrape loop nội bộ |
| Process CPU | `rate(process_cpu_seconds_total[5m])` | A/B | Capacity/CPU saturation |
| Process RSS | `process_resident_memory_bytes` | A/B | RAM pressure |
| Head series | `prometheus_tsdb_head_series` | A/B | Cardinality |
| TSDB append rate | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | A/B | Throughput |
| Config last reload | `prometheus_config_last_reload_successful` | A/B | Deployment health |
| Rule failures/missed iterations | `increase(prometheus_rule_evaluation_failures_total[10m])`, `increase(prometheus_rule_group_iterations_missed_total[10m])` | A/B | Rules health |
| Remote write pending/lag | Metrics remote queue tương ứng version | A/B | Data freshness downstream |
| External heartbeat | External checker last-seen age | Out-of-band | Alert delivery still working |

### 27.1. Label contract cho dashboards

Không dùng `sum` để trộn process memory của Prometheus A và B rồi gọi đó là memory của “Prometheus một instance”. Có thể dùng `sum by(cluster)` khi chủ ý đo tổng capacity, nhưng per-instance panel vẫn cần identity riêng.

### 27.2. Khoảng thời gian và data freshness

- Raw process metrics có thể cập nhật mỗi 15s; đừng dùng query quá ngắn trong lúc startup.
- Rule errors dùng `increase(...[10m])` hoặc ngưỡng phù hợp tải.
- Historical 24h graph vẫn có thể trông bình thường khi last sample đã cách 20m; bổ sung external freshness check.
- Khi data source lỗi, Grafana có thể không tự vẽ `0`: phân biệt Error/No Data.

### 27.3. Monitor của Monitor

Nếu B là meta-monitor, B cũng cần self-metrics và một external checker biết B còn làm việc. Có thể dùng external heartbeat của B hoặc external probe cả A/B. Không lặp vô hạn: thiết kế **tầng giám sát cuối có timeout khi mất heartbeat**, không cố mỗi monitor phải có một Prometheus mới giám sát nó mãi mãi.

## 28. Runbook khi Prometheus hoàn toàn không trả lời

### Bước 1 — Xác định điểm nhìn

Ai đang báo lỗi?

- Một client Grafana không query được A?
- Prometheus B scrape A thất bại?
- Kubernetes liveness/readiness nói Pod không sẵn sàng?
- External Watchdog receiver không nhận heartbeat?
- Nhiều tenants/service owners cùng báo mất metrics?

Quan sát từ nhiều điểm nhìn giúp phân biệt A outage với lỗi network cục bộ.

### Bước 2 — Kiểm tra reachability từ observer khác

Trong môi trường được cấp quyền:

```bash
curl -fsS --max-time 5 'https://prom-a.example.net/-/ready'
```

Đây là URL minh họa; cần đúng endpoint/TLS/auth thực. Nếu timeout, kiểm tra DNS, routing, proxy/LB và firewall trước khi kết luận process A chết.

### Bước 3 — Kiểm tra process/pod/host độc lập

Tùy deployment:

- Process/service manager status.
- Kubernetes Pod Ready/restarts/OOMKilled/scheduling.
- Node memory, CPU, filesystem, PVC availability.
- NetworkPolicy, TLS cert expiry, external secret mounts.
- Logs gần thời điểm outage qua hệ thống logs độc lập.

Không dựa vào query `process_start_time_seconds` từ A khi API A không phản hồi.

### Bước 4 — Xác định failure domain

- Chỉ A down, B còn?
- Cả A/B down nhưng query frontend còn?
- Alertmanager còn gửi?
- Remote backend/querier còn query được data cũ không?
- External heartbeat có timeout chưa?

Việc chọn cách khắc phục phụ thuộc vào phạm vi, không chỉ một alert `PrometheusDown`.

### Bước 5 — Khôi phục có kiểm soát

Theo runbook của tổ chức:

- Bảo vệ/không xóa TSDB data/WAL trước khi điều tra.
- Kiểm tra resource pressure và storage errors.
- Sửa config lỗi trước restart/reload.
- Nếu cần failover sang B, xác minh target discovery, labels, HA dedup và alert routing.
- Sau recovery, kiểm tra data gaps và backlog remote write.

### Bước 6 — Nghiệm thu từ ngoài

- Observer B thấy `up=1` trở lại.
- External readiness probe thành công.
- Self-scrape A có samples mới.
- TSDB append rate và key target scrapes trở lại.
- Rule engine đánh giá đúng/Alertmanager nhận alerts.
- External Watchdog có nhịp bình thường.
- Grafana query và datasource freshness được xác minh.

### Bước 7 — Ghi hậu kiểm

Ghi timestamps outage, mất dữ liệu, missed notifications, nguyên nhân chung A/B và các cải thiện: health probes, resource limits, external heartbeat, independent network path, backup/retention.

## 29. Runbook khi self-metrics biến mất nhưng Prometheus vẫn trả HTTP

Một tình huống khác total outage: Prometheus web còn phục vụ, nhưng self-scrape metrics không hiện trong PromQL.

### Bước 1 — Phân biệt endpoint và data

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/metrics' | head -n 20
```

- Cả hai lỗi: xem process/network/TLS/web route.
- Ready 200 nhưng `/metrics` lỗi: xem authentication, handler, proxy.
- Cả hai 200 nhưng PromQL thiếu series: xem scrape job, relabeling, TSDB append.

### Bước 2 — Xem Status → Targets

Tìm `job="prometheus-self"`:

- Có target không?
- Target hiện `UP` hay `DOWN`?
- Error text là HTTP/TLS/parse/timeout?
- Scrape interval/timeout và last scrape?
- Endpoint URL có đúng 127.0.0.1/network namespace?

### Bước 3 — Xem target relabel và metric relabel

Nếu target bị drop ở discovery/relabel, `up` có thể không được sinh cho target đó. Nếu `metric_relabel_configs` lọc nhiều metrics, một số self-metrics có thể vắng trong khi `up=1`.

### Bước 4 — Kiểm tra TSDB/rule engine

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

Nếu một biểu thức rỗng, inspect raw series, metric names/labels và reload status; không vội kết luận giá trị phải bằng 0.

### Bước 5 — Đối chiếu phiên bản

Khi nâng Prometheus binary, một metric family có thể đổi tên/labels/type. So `GET /metrics` với dashboard/alert rules tương ứng version. Không sửa mọi rules bằng `or vector(0)` cho rỗng, vì như vậy có thể **che mất metric thật**.

### Bước 6 — Nghiệm thu

- Job self-scrape tồn tại.
- `up=1`, scrape samples > 0.
- TSDB/head/process metrics có samples mới.
- Rule evaluation theo interval.
- Observer bên ngoài tiếp tục nhìn thấy A và Watchdog path hoạt động.

## 30. Chọn ngưỡng cảnh báo dựa trên failure modes, không chỉ số đẹp

### 30.1. Ba loại threshold

| Loại | Ví dụ | Cách chọn |
| --- | --- | --- |
| Availability | `probe_success=0` hoặc `up=0` trong 2–5 phút | Theo thời gian phát hiện outage/SLO |
| Saturation | RAM/series, rule duration/interval | Theo baseline, capacity và headroom |
| Data correctness/freshness | sample lag > 5m, không có canary | Theo scrape/push interval, jitter và use case |

### 30.2. Vì sao `for` quan trọng?

Một scrape interval 15s có thể bị timeout đơn lẻ trong lúc deploy/network jitter. Rule `up == 0 for: 2m` giảm false pages nếu có scrape failure ngắn.

Nhưng nếu mục tiêu là phát hiện monitoring outage trong 30s, timeout 2m đã chậm hơn SLO. Cần cân bằng alert latency và noise, có external probe phù hợp.

### 30.3. Rate range phải đủ samples

Nếu scrape interval 15s, `rate(counter[1m])` thường có khoảng 4–5 points khi hoạt động ổn định; `rate(counter[15s])` dễ thiếu 2 points hoặc dao động. Với self-metrics process counters/rule failures, dùng 5m/10m hoặc range phù hợp volume.

### 30.4. Không chồng nhiều alerts thành bão thông báo

Một sự cố A down có thể kích hoạt:

- Prometheus A unreachable.
- HTTP readiness 0.
- Self-metrics missing.
- Remote write freshness missing.
- Watchdog heartbeat timeout.
- Grafana datasource error.

Tất cả có thể mô tả một incident. Sử dụng labels, grouping, inhibitions và routing để giảm flood, nhưng **không inhibit chính external Watchdog** đến mức mất cảnh báo khi toàn alert pipeline chết.

### 30.5. Cách thử threshold trước production

1. Thu baseline giờ bình thường và giờ tải cao.
2. Ghi số lượng false alarms trong staging.
3. Thử lỗi process, lỗi HTTP/TLS, hết disk, lỗi remote write, rule query timeout.
4. Đo end-to-end time-to-detect và time-to-notify.
5. Chọn `for`/timeout dựa trên SLO và mức rủi ro, không copy nguyên threshold của môi trường khác.

## 31. Security: self-monitoring vẫn mở dữ liệu và endpoints nhạy cảm

### 31.1. Metrics endpoint có thông tin vận hành

`/metrics` của Prometheus có thể tiết lộ số targets, queue destinations, handlers, lỗi nội bộ và metadata operational. Hạn chế truy cập bằng network segmentation, TLS/auth proxy hoặc Prometheus web config theo policy.

### 31.2. Không expose admin/reload APIs để debug

`--web.enable-lifecycle` và `--web.enable-admin-api` không cần thiết cho self-scrape. Những endpoint có thể thay đổi runtime/TSDB, cần bảo vệ nghiêm ngặt nếu bật cho vận hành.

### 31.3. TLS/auth của external observers

Một Prometheus B/Blackbox Exporter ở network khác cần quyền đọc endpoints phù hợp. Không phát credentials trong `static_configs.labels` hoặc nhúng bearer token vào URL metrics vì có thể leak qua logs/labels. Dùng secrets/credentials file hoặc quản lý khóa an toàn.

### 31.4. Watchdog receiver cần bảo mật

External heartbeat service phải xác minh sender/secret/TLS; nếu ai đó có thể giả mạo heartbeat, checker có thể thấy "alive" dù pipeline thật đã chết. Có replay/clock-skew protections khi thiết kế high-assurance.

### 31.5. RBAC Kubernetes riêng cho discovery

Một self-scrape job trên loopback không cần `list pods/nodes/secrets`. External meta Prometheus dùng Kubernetes discovery mới cần ServiceAccount RBAC read-only, namespace scope và API group đúng. Tránh dùng `cluster-admin` để monitor Prometheus Pods.

### 31.6. Tránh vòng giám sát qua cùng credential

Nếu A/B/Alertmanager/Watchdog đều dùng một secret hoặc identity hết hạn cùng lúc, monitoring có common-mode failure. Quản lý credential expiry/renewal và độc lập hợp lý theo môi trường.

## 32. Checklist triển khai self-monitoring và loại bỏ phụ thuộc vòng

### 32.1. Self-scrape

- [ ] Có job riêng `prometheus-self` trong Prometheus A.
- [ ] Target URL đúng với network namespace và web listener.
- [ ] `scrape_interval`/`scrape_timeout` hợp lý.
- [ ] `up=1` và `scrape_samples_scraped>0` sau startup.
- [ ] Các metrics process/Go/TSDB/rules/reload hiện diện theo version.
- [ ] Target labels ổn định, phân biệt instance/replica khi cần.
- [ ] Không cho phép `metric_relabel_configs` vô tình drop các self-metrics trọng yếu.
- [ ] Không bật lifecycle/admin APIs chỉ để self-scrape.

### 32.2. TSDB, rule engine và remote write

- [ ] Có panel head series và append rate.
- [ ] Có panel RAM/CPU và disk/PVC từ nguồn thích hợp.
- [ ] Monitor compaction/WAL errors theo metric names hiện diện.
- [ ] Monitor `prometheus_config_last_reload_successful`.
- [ ] Monitor rule evaluation failures/missed iterations/duration.
- [ ] Monitor remote write backlog/failures và remote data freshness khi có.
- [ ] Có alert khi target critical biến mất, không chỉ `up == 0`.
- [ ] Rule files/config được kiểm tra bằng `promtool` và runtime readback.

### 32.3. Observer độc lập

- [ ] Có Prometheus B/external probe nhìn thấy endpoint A từ failure domain khác.
- [ ] B không dùng A làm **nơi duy nhất** để lưu/query kết quả quan sát A.
- [ ] Mỗi A/B instance có identity ổn định và target inventory expected.
- [ ] Service-level probe không che per-instance failure qua load balancer.
- [ ] External evaluator có rule `up == 0` hoặc `absent_over_time`/freshness đúng.
- [ ] A/B common-mode outage được external checker phát hiện.
- [ ] Có đường notification độc lập không phụ thuộc toàn bộ vào A.

### 32.4. End-to-end alerting

- [ ] Rule Watchdog `vector(1)` được evaluate thường xuyên khi engine sống.
- [ ] Alertmanager route Watchdog tới external dead-man receiver đúng.
- [ ] External checker có heartbeat timeout và đường thông báo riêng.
- [ ] Đã thử mất heartbeat staging có kiểm soát.
- [ ] Xác minh **notification đến người nhận**, không chỉ `ALERTS=1`.
- [ ] Kiểm tra Alertmanager grouping/dedup A/B không che outage một replica cần được giám sát.
- [ ] Mỗi loại alarm có runbook, severity và owner/on-call.

### 32.5. Sau rollout

- [ ] Prometheus A self-metrics mới và observer B sees A healthy.
- [ ] Grafana queries dùng đúng datasource/có No Data/Error policy rõ.
- [ ] Không có double-count giữa HA replicas ở remote backend.
- [ ] Có data-quality canary mới và alerting pipeline heartbeat.
- [ ] Kiểm tra tắt A trong lab/staging → observer vẫn phát hiện.
- [ ] Kiểm tra failover/alert timeout phù hợp thời gian phục hồi mục tiêu.
- [ ] Lưu mốc outage, gaps, false positives và lesson learned.

## 33. Bài tập suy luận có đáp án

**Bài 1.** Prometheus A tự scrape `127.0.0.1:9090/metrics` và query `up{job="prometheus-self"}` ra 1. Có chứng minh A sẽ alert khi chính A chết không?

*Đáp án:* Không. Khi A chết, self-scrape và rule engine A cũng dừng, không gửi alert mới.

**Bài 2.** Self-scrape có tạo HTTP recursion vô hạn không?

*Đáp án:* Không. `/metrics` trả snapshot nội bộ; một scrape request có thể tăng handler counter thấy ở lần sau, không tự gọi query vô hạn.

**Bài 3.** A chạy trong Pod, B chạy Pod khác. B dùng `127.0.0.1:9090` để scrape A có đúng không?

*Đáp án:* Không. Loopback của B là network namespace B. B cần địa chỉ A có thể định tuyến.

**Bài 4.** Một Service load-balance A/B trả 200 khi A chết. Có chứng minh hai replicas đều sống không?

*Đáp án:* Không. Có thể B trả lời thay; phải probe per-replica identity.

**Bài 5.** `up == 0` và `absent(up)` khác gì?

*Đáp án:* `up == 0` chọn series có value 0; `absent` trả 1 khi không có series matching. Cả hai cần evaluator còn chạy.

**Bài 6.** Khi A chết, local `absent(up{job="prometheus-self"})` trên A có firing không?

*Đáp án:* Không, vì rule engine A không evaluate.

**Bài 7.** B quan sát A, khi A không reachable B ghi gì?

*Đáp án:* `up{job="observe-prom-a"}=0` nếu B vẫn chạy và job còn tồn tại.

**Bài 8.** Hai Prometheus giám sát chéo đã loại hết mọi common-mode failure?

*Đáp án:* Không, cả hai có thể mất cùng node/cluster/region/network; cần observer ở failure domain khác.

**Bài 9.** Watchdog rule là gì?

*Đáp án:* Alert luôn firing, thường `expr: vector(1)`, được gửi định kỳ qua Alertmanager tới external checker.

**Bài 10.** Watchdog chỉ hiển thị firing trong Prometheus UI có đủ chưa?

*Đáp án:* Chưa. External checker phải nhận heartbeat thật và page khi **không nhận** đúng deadline.

**Bài 11.** Hai HA replicas cùng gửi Watchdog nhưng Alertmanager dedup thành một alert. Rủi ro gì?

*Đáp án:* Một replica chết có thể không làm heartbeat chung mất; bổ sung per-instance availability probes.

**Bài 12.** `/-/ready` trả 200 có chứng minh remote write không lag?

*Đáp án:* Không. Phải theo dõi remote queue và query remote data freshness.

**Bài 13.** `vector(1)` trả dữ liệu có chứng minh TSDB đang ingest không?

*Đáp án:* Không. Đó là constant query không phụ thuộc samples thực.

**Bài 14.** `prometheus_tsdb_head_series` tăng nhanh biểu thị gì?

*Đáp án:* Cardinality/head TSDB size tăng; điều tra nhãn dynamic, targets/metrics mới, không tự coi là lỗi nếu capacity còn đủ.

**Bài 15.** CPU rate `process_cpu_seconds_total` ra 1.5 nghĩa là gì?

*Đáp án:* Xấp xỉ 1.5 CPU cores sử dụng theo khoảng quan sát; không phải 150% toàn bộ máy.

**Bài 16.** Config reload fail thì process có luôn chết không?

*Đáp án:* Không. Prometheus có thể tiếp tục config cũ; `prometheus_config_last_reload_successful=0` giúp phát hiện.

**Bài 17.** Rule group evaluation duration gần group interval có ý nghĩa gì?

*Đáp án:* Nguy cơ miss evaluation iterations; cần tối ưu PromQL, cardinality, concurrency hoặc group interval.

**Bài 18.** Remote backend có self-metrics A từ 2 giờ trước. Có chứng minh A đang khỏe không?

*Đáp án:* Không. Cần kiểm tra timestamp freshness và `absent_over_time`.

**Bài 19.** Vì sao chỉ dùng biểu thức `time() - timestamp(series)` có thể bỏ sót khi series hoàn toàn mất?

*Đáp án:* Nếu series rỗng sau lookback/staleness, biểu thức cũng rỗng; cần thêm absent/no-data policy.

**Bài 20.** Blackbox Exporter probe A fail có chắc A process chết không?

*Đáp án:* Không, có thể DNS, TLS, auth, network hoặc HTTP path lỗi. Cần đa điểm nhìn.

**Bài 21.** Khi Prometheus A chết, B còn chạy nhưng chưa cấu hình Alertmanager. Query `ALERTS` trên B có firing. Người trực đã được page chưa?

*Đáp án:* Chưa có bằng chứng. Firing trong B không đồng nghĩa đã gửi notification tới người trực.

**Bài 22.** Vì sao phải theo dõi disk bằng một observer khác?

*Đáp án:* Khi TSDB không thể ghi vì disk đầy, self-metrics có thể không được lưu mới; observer khác vẫn ghi lại host/volume failure.

**Bài 23.** Prometheus trong Kubernetes tự scrape loopback có cần list Pods RBAC không?

*Đáp án:* Không cho chính HTTP self-scrape; external Kubernetes SD mới cần RBAC phù hợp.

**Bài 24.** Một dashboard last 24h vẫn có đường biểu đồ sau khi A chết. Có nên kết luận A đang hoạt động?

*Đáp án:* Không. Historical samples vẫn còn; kiểm tra last sample age hoặc independent readiness probe.

**Bài 25.** Self-monitoring và meta-monitoring khác nhau?

*Đáp án:* Self-monitoring đọc internal metrics để thấy sức khỏe khi process còn sống; meta-monitoring dùng observer khác để phát hiện lỗi của monitoring system, đặc biệt total outage và mất notification.

## 34. Câu hỏi phỏng vấn kỹ sư vận hành

**1.** Vì sao Prometheus scrape chính mình nhưng vẫn có blind spot?

*Gợi ý:* Alerting evaluation và scrape scheduler cũng là một phần của chính process đó.

**2.** `up{job="prometheus-self"}` phản ánh điều gì?

*Gợi ý:* Kết quả HTTP scrape target, không toàn bộ pipeline health.

**3.** Phân biệt `/-/healthy` và `/-/ready` so với `/metrics` và PromQL canary.

*Gợi ý:* Liveness/readiness, internal exposition, ingest/query correctness.

**4.** Có gì sai khi B scrape `localhost:9090` để kiểm tra A trên máy khác?

*Gợi ý:* Network namespace/hostname resolution.

**5.** Vì sao `absent` không tự giải quyết outage của evaluator?

*Gợi ý:* Không còn rule engine để tính biểu thức.

**6.** Làm sao phát hiện cả A và B cùng chết?

*Gợi ý:* External heartbeat checker hoặc probe từ failure domain khác.

**7.** Cơ chế Watchdog/dead-man switch hoạt động thế nào?

*Gợi ý:* Always-firing alert + Alertmanager repeat notifications + outside receiver alert on silence.

**8.** Vì sao Watchdog không chứng minh tất cả business metrics đang đúng?

*Gợi ý:* `vector(1)` không có data dependencies; chỉ chứng minh một alert pipeline.

**9.** Những self-metrics nào nên theo dõi khi TSDB cardinality tăng?

*Gợi ý:* Head series/append rate, process memory, rule/query load và disk.

**10.** Cần làm gì khi rule evaluation duration gần group interval?

*Gợi ý:* Inspect PromQL, cardinality, concurrency, rule errors/missed iterations.

**11.** Vì sao remote write metrics không đủ để chứng minh data đã tới Grafana?

*Gợi ý:* Queue highest sent timestamp không đồng nghĩa backend persist/query; cần end-to-end freshness query.

**12.** Nghiệm thu một kiến trúc meta-monitoring nên có bài test nào?

*Gợi ý:* Stop A trong lab; observer B còn chạy và alert; test Watchdog delivery timeout staging; test common-mode assumptions.

## 35. Tổng kết và tài liệu tham khảo

### 35.1. Những điều phải nhớ

1. **Prometheus có thể scrape `/metrics` của chính mình**, giúp theo dõi CPU, memory, target scrapes, TSDB, rule engine, query performance và remote write.
2. Self-scrape **không gây infinite recursion**: nó lấy snapshot internal metrics như một exporter bình thường.
3. Vòng phụ thuộc ở chỗ **Prometheus cần hoạt động mới có thể tự scrape, evaluate local alerts và gửi notifications**; process chết thì local self-alert không được kích hoạt mới.
4. `up == 0` phát hiện failed scrape khi scheduler còn chạy; `absent` phát hiện series mất khi evaluator còn chạy. **Không hàm PromQL nào có thể cứu một evaluator đã chết trên cùng process.**
5. `process_*`/`go_*`, `prometheus_tsdb_*`, `prometheus_rule_*`, config reload, query/HTTP và remote-write metrics giúp phát hiện suy giảm sớm.
6. Liveness/readiness/`up`/TSDB append/rule evaluate/alert delivery là **những tầng khác nhau**.
7. **Prometheus B hoặc blackbox monitor độc lập** có thể thấy A unreachable khi A không tự báo được.
8. Hai replicas giám sát chéo vẫn có common-mode failure; cần observer ở failure domain đủ độc lập để đạt mục tiêu.
9. **Watchdog** với `vector(1)` + Alertmanager repeat + **external dead-man receiver** giúp phát hiện cả alert pipeline im lặng.
10. Đừng xem alert firing trên local UI là bằng chứng đã page người trực; test từ đầu đến cuối.
11. Monitor per-instance identity, không chỉ load-balanced Service; kiểm tra freshness, no-data và historical lookback.
12. Bảo vệ web/`/metrics`, kube RBAC, TLS/auth và không mở admin APIs khi không cần.
13. Lab hai processes chỉ chứng minh process independence, **không chứng minh regional HA** hay notification delivery production.
14. Nội dung được viết theo STEP 4 NEW; vòng kiểm định chuyên môn/content QA STEP 6 là một bước riêng.

### 35.2. Tài liệu tham khảo

- [Prometheus — Getting Started](https://prometheus.io/docs/prometheus/latest/getting_started/): self-scrape `localhost:9090`, `/metrics`, cấu hình cơ bản.
- [Prometheus — First Steps](https://prometheus.io/docs/introduction/first_steps/): thực hành process và metric của chính Prometheus.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `rule_files`, alerting, relabel, remote write.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): web listen, lifecycle/admin flags, TSDB/OTLP controls.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, active/firing semantics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, `absent_over_time`, `timestamp`.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): staleness, lookback, instant/range vectors.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, blocks, compaction và retention.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): samples pending, queue/shards, WAL và backlog.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counters/gauges và metric design.
- [Prometheus official mixin alert definitions](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet): config reload, rule failures, TSDB/remote write examples.
- [PromLabs — End-to-End Watchdog Alerts](https://training.promlabs.com/training/monitoring-and-debugging-prometheus/metrics-based-meta-monitoring/end-to-end-watchdog-alerts/): dead-man switch và heartbeat check.
- [kube-prometheus Runbooks — Watchdog](https://runbooks.prometheus-operator.dev/runbooks/general/watchdog/): lý do phải có watchdog trong pipeline.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, dedup, repeat notifications, routing.
- [Prometheus Blackbox Exporter](https://github.com/prometheus/blackbox_exporter): probe HTTP, DNS/TLS và `probe_success`.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): Prometheus/ServiceMonitor config, discovery và Kubernetes diagnostics.
