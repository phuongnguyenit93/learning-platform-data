# Thiết kế dashboard sức khỏe cho hệ thống giám sát

## 1. Bài toán: khi monitoring bị hỏng, ai phát hiện?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập time series bằng scrape, discovery và relabeling; lưu dữ liệu trong TSDB, đánh giá PromQL/recording/alerting rules, tích hợp Alertmanager, Grafana và hệ thống lưu trữ từ xa. Nhưng một hệ thống giám sát chỉ hữu ích khi **bản thân đường giám sát còn hoạt động**.

Ví dụ lúc 10:00, dashboard Grafana của dịch vụ thanh toán vẫn hiển thị latency bình thường. Lúc 10:12, on-call mới phát hiện Prometheus đã mất quyền đọc Kubernetes API từ 09:55; dữ liệu trên dashboard là những samples cũ trong quá khứ. `up` của vài targets từng hoạt động vẫn được biểu diễn trên time range, Alertmanager chưa nhận alert mới, nhưng dashboard không có bất cứ ô nào cảnh báo **đường giám sát bị mất**.

Một dashboard sức khỏe tốt phải trả lời theo thứ tự:

1. **Hệ thống còn sống không?** Prometheus, Grafana, Alertmanager, Collector/Agent, remote backend và query endpoint.
2. **Dữ liệu có đến không?** Inventory targets, tỷ lệ scrape thành công, data freshness, series mất hoàn toàn và timestamps.
3. **Dữ liệu được xử lý đúng không?** TSDB ingestion, WAL, cardinality, query/rule evaluations, recording/alerting outputs.
4. **Cảnh báo có tới người nhận không?** Prometheus → Alertmanager → notification integration.
5. **Lịch sử và đường truy vấn ổn không?** Retention, storage, remote write queue, query latency/errors.
6. **Nếu toàn bộ Prometheus/Grafana chết, có ai khác biết không?** Watchdog ngoài failure domain.

**Định nghĩa sức khỏe:** không đồng nhất `process_up=1`, `up=1` hay giao diện Grafana mở được với việc người dùng **nhận đủ, đúng và kịp thời metrics/alerts**.

### Mục tiêu bài học

Sau bài này, người học có thể thiết kế một **dashboard meta-monitoring** độc lập với dashboard ứng dụng, tổ chức panel theo hành động vận hành, viết PromQL đúng với labels/intervals, phát hiện **No Data** và data age, xác định bottleneck scrape/SD/TSDB/query/rules/remote write, lựa chọn giám sát ngoài hệ thống, thiết kế drilldowns/runbooks, thực hiện canary/test outage có kiểm soát và nghiệm thu theo SLO.

> **Phạm vi:** Query/metric names phía dưới là mẫu Prometheus và hệ sinh thái phổ biến; exporters, Collector, Alertmanager và Grafana có thể đổi tên hoặc labels theo version. **Phải kiểm metrics thực tế trước khi đưa lên production.** Không làm gián đoạn monitoring production chỉ để thử dashboard.

## 2. Tư duy meta-monitoring: quan sát người quan sát

```mermaid
flowchart LR
    APP["Applications / exporters"] -->|"Metrics response"| P["Prometheus Server"]
    P -->|"Rules & alerts"| AM["Alertmanager"]
    AM -->|"Notifications"| ON["On-call"]
    P -->|"Remote Write"| RB["Remote backend"]
    G["Grafana"] -->|"PromQL"| P
    C["Collector / Agent"] -->|"OTLP or Remote Write"| RB
    W["Independent watchdog"] -->|"Blackbox checks"| G
    W -->|"Blackbox /ready + API"| P
    W -->|"Separate notifications"| ON
```

**Lưu ý:** Exporter trả HTTP response cho kết nối scrape **do Prometheus khởi tạo**. Watchdog phải có **đường lưu trữ/đánh giá/notification đủ độc lập**; nếu mọi thành phần cùng node, cùng PVC hoặc cùng Alertmanager thì outage chung có thể làm cả monitoring và monitor-of-monitoring im lặng.

### Tầng giám sát bên trong và bên ngoài

| Nguồn đo | Đo được | Không đảm bảo |
| --- | --- | --- |
| Prometheus tự scrape `/metrics` | TSDB/head, query/rules process self-metrics | Không báo được khi bản thân Prometheus chết |
| Một Prometheus thứ hai scrape Prometheus chính | Process availability, latency/metrics độc lập | Không tự biết hết data correctness nếu thiếu inventory |
| Blackbox probe từ vùng độc lập | HTTP/TLS/DNS/network reachability UI/API | Không chứng minh sample freshness/alerts delivery |
| Grafana dashboard | Tổng hợp metrics/quyết định trực quan | Không hoạt động nếu Grafana/datasource/query path hỏng |
| Synthetic/canary metrics | End-to-end telemetry continuity | Phụ thuộc canary generator và contract |
| Notification heartbeat | Tín hiệu tới on-call đã định | Không chứng minh từng service metric đều đầy đủ |

## 3. Năm tầng sức khỏe theo hành trình một sample

```mermaid
flowchart TD
    T["1. Target existence / discovery"] --> S["2. Scrape success / sample freshness"]
    S --> I["3. TSDB ingestion / WAL / retention"]
    I --> R["4. PromQL & recording/alerting rules"]
    R --> O["5. Notification / query visibility"]
    I --> RW["Remote write / long-term query"]
    W["Independent monitor"] --> T
    W --> O
```

**Các tầng hỏng độc lập**:

- Target còn trong inventory nhưng scrape HTTP 403 → `up=0`.
- Target biến mất khỏi discovery → **không còn `up` series hiện tại**, không nhất thiết `up=0`.
- `up=1` nhưng exporter ngừng cập nhật một custom metric → ứng dụng chưa chắc khỏe.
- Prometheus scrape tốt nhưng rule evaluation timeout → alerts/recording data không đáng tin.
- Prometheus TSDB ghi tốt nhưng remote queue kẹt → dữ liệu local và global khác nhau.
- Alertmanager nhận alert nhưng SMTP/webhook lỗi → người trực không được thông báo.
- Dashboard panel có data nhưng timestamp sample cũ → người xem kết luận sai.

Mỗi tình huống cần **panel và đường truy vết khác nhau**, không thể nén thành một biểu tượng “Healthy” duy nhất.

## 4. Xác định SLI/SLO của chính nền tảng observability

Một số **SLI phù hợp**, chọn theo hợp đồng vận hành:

| SLI | Đơn vị quan sát | Cách đo | Ví dụ mục tiêu |
| --- | --- | --- | --- |
| Availability query API | HTTP probes từ bên ngoài | Successful/total synthetic checks | >=99,9% mỗi 30 ngày |
| Scrape success | Lần scrape hoặc target-time slots | `up`/scrape metrics, có inventory | >=99,5% target-time slots |
| Data freshness | Tuổi sample metric đại diện | `time()-timestamp(metric)` | p99 age dưới 120s |
| Completeness | Expected targets/series có data | External inventory vs actual | Không mất cluster trên 5m |
| Rule availability | Evaluations success/scheduled | Failure/missed iteration metrics | >=99,9% mỗi ngày |
| Alert delivery | Synthetic alert → delivery acknowledgment | End-to-end canary | Dưới 5m |
| Remote freshness | Tuổi sample nhận ở remote | Sender timestamp + receiver query | p99 dưới 180s |
| Query latency | HTTP/PromQL latency | Server/query proxy histograms | p95 dưới 2s cho query class |

**Ngưỡng chỉ là ví dụ.** Trước khi làm panel, ghi rõ tập targets/mẫu số, chiều thời gian, vùng địa lý, lịch bảo trì, cách tính **No Data** và trách nhiệm on-call.

### Vì sao có ba SLI data riêng?

1. **Liveness:** đường đo có phản hồi.
2. **Freshness:** sample được cập nhật gần đây.
3. **Completeness:** những targets/series **đáng ra có** đều hiện diện.

Chỉ đo freshness trên series còn sống sẽ bỏ sót cluster mất tất cả series. Chỉ đo `up` không phát hiện một custom metric đã biến mất. Chỉ đo query HTTP 200 không phát hiện data thiếu.

## 5. Ai là người xem dashboard và họ cần hành động gì?

| Nhóm | Câu hỏi đầu tiên | Kết quả cần nhìn |
| --- | --- | --- |
| On-call L1 | Monitoring có sự cố nghiêm trọng không? | Status có ngữ cảnh, data missing và runbook |
| Prometheus platform SRE | Bottleneck ở scrape, TSDB, rules hay query? | Drilldown từng instance/job, logs và node/PVC |
| Service owner | SLI ứng dụng được đo đúng và đủ không? | Coverage/freshness service/namespace |
| Data platform | Remote write/long-term có lag/drop? | End-to-end delivery và retention |
| Incident commander | Dữ liệu nào đáng tin lúc này? | Data validity banner, degraded capabilities |

**Dashboard tốt giúp ra quyết định nhanh**, không chỉ trưng 40 biểu đồ. Tín hiệu cần hành động nhất đặt phía trên, chi tiết drilldown bên dưới.

## 6. Layout tổng thể: bốn tầng hiển thị

```text
+------------------------------------------------------------------+
| ROW 1 — TRUST: Probe | Data age | Coverage | Alert delivery     |
+------------------------------------------------------------------+
| ROW 2 — COLLECTION: Up heatmap | Missing | SD | Scrape duration  |
+------------------------------------------------------------------+
| ROW 3 — PROM CORE: Ingest | Series | WAL | Rules | Query latency  |
+------------------------------------------------------------------+
| ROW 4 — DEPENDENCIES: Remote queue | AM | Grafana | PVC/CPU/DNS   |
+------------------------------------------------------------------+
```

### Quy tắc thị giác

- **Top row:** vừa một trang, hiển thị trạng thái **Unknown/No Data**, không tự tô xanh query rỗng.
- **Trend:** dùng time-series khi tốc độ/dung lượng tăng quan trọng.
- **Bottleneck:** top-k table/heatmap có labels để truy target/instance.
- **Missing:** bảng actual vs expected, không hiển thị 0 khi thiếu measurement.
- **Incidents:** annotation deploy/restart/config reload/retention changes.
- **Navigation:** mỗi panel có link tới drilldown, logs, targets/rules pages hoặc runbook.

## 7. Quy ước nhãn cho dashboard nhiều Prometheus

Giả sử có labels:

```text
environment="prod" | "staging"
cluster="hcm-a" | "hcm-b"
replica="0" | "1"
job="prometheus" | "alertmanager" | "node-exporter"
instance="prometheus-0.monitoring:9090"
namespace="monitoring"
```

Đây là **ví dụ**, không mặc định chúng tồn tại ở mọi deployment. `cluster`/`environment` có thể được thêm bằng `external_labels`, remote write hoặc query aggregator, và không nhất thiết có khi query cục bộ.

| Label | Mục đích | Lưu ý |
| --- | --- | --- |
| `cluster` | Xác định vùng lỗi | Không đánh mất khi global aggregate |
| `replica` | Nhận biết HA copy | Không trộn hai TSDB khi debug |
| `job` | Nhóm target scrape | Không mặc định là service business |
| `instance` | Một target endpoint | Pod/IP có thể đổi sau reschedule |
| `namespace` | Kubernetes scope | Có thể vắng khi chạy bare metal |
| `remote_name`/`url` | Remote write queue | Labels theo version; kiểm self-metrics |

**Không gọi `sum(up)` là availability**: đó là số target up hiện có, không có mẫu số expected và có thể cộng duplicate HA copies.

## 8. Grafana variables: từ cluster đến instance

Trong Grafana tạo variables kiểu **Query** từ Prometheus datasource:

| Variable | Query type | Data source/label | Tùy chọn |
| --- | --- | --- | --- |
| `datasource` | Datasource | Prometheus-compatible | Chọn đúng backend |
| `cluster` | Label values | Label `cluster` trên `up`/inventory | Multi-value + All |
| `job` | Label values | `job` theo cluster | Multi-value |
| `instance` | Label values | `instance` theo job | Multi-value |
| `namespace` | Label values | `namespace` trên service metrics | Có thể không dùng ngoài K8s |

```promql
up{cluster=~"$cluster",job=~"$job",instance=~"$instance"}
```

Grafana biến multi-value/All thành regex nên dùng `=~`, không dùng `=`. Kiểm variables không cho truy tenant khác qua datasource. Nếu metric nguồn không có `cluster`, lọc `cluster=~"$cluster"` sẽ trả rỗng; chuẩn hóa labels hoặc thiết kế panel datasource riêng thay vì coi rỗng là 0.

Nguồn: [Grafana Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).

## 9. Thời gian hiển thị, step và `$__rate_interval`

Trong dashboard panel Grafana:

```promql
rate(prometheus_tsdb_head_samples_appended_total[$__rate_interval])
```

`$__rate_interval` được thiết kế cho `rate()/increase()` và tính theo step/scrape interval: về ý tưởng `max($__interval + scrape_interval, 4*scrape_interval)`. Cần cấu hình đúng **scrape interval của datasource hoặc Min step**; nếu quá ngắn, rate có thể rỗng do chỉ một sample.

### Không dùng biến Grafana trong rule files

```promql
# Panel Grafana:
rate(prometheus_tsdb_head_samples_appended_total[$__rate_interval])

# Recording/alerting rule trong Prometheus:
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Rule evaluation **không có Grafana macro** `$__rate_interval`. Refresh Grafana 5s trong khi scrape self-metrics 30s không tạo thêm sáu sample thực, chỉ làm nhiều query trên dữ liệu cũ.

Nguồn: [Grafana — Use rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).

## 10. Tín hiệu mức 0: kiểm tra ngoài Prometheus

Một dashboard dùng chính Prometheus làm datasource **không tự chứng minh** Prometheus khỏe nếu Grafana hoàn toàn không query được. Cần monitor độc lập:

```text
External Probe A:
  GET https://prometheus.example.invalid/-/ready
  TLS valid + HTTP 200

External Probe B:
  GET https://grafana.example.invalid/login
  TLS valid + expected HTTP response

External Probe C:
  POST/GET PromQL API query metric canary được chủ động tạo
  sample age và expected identity đạt SLO
```

### So sánh endpoints

| Endpoint | Kiểm tra | Không chứng minh |
| --- | --- | --- |
| `/-/healthy` | Process web handler sống | TSDB đầy đủ, tất cả targets scrape tốt |
| `/-/ready` | Server sẵn sàng phục vụ | Alerts đến on-call và dữ liệu đủ |
| `/api/v1/query` | Query API trả lời | Expected series tồn tại |
| `/metrics` | Self-metrics được expose | App data mới đến |
| Synthetic canary SLI | Đường đo đã kiểm end-to-end | Mọi series ứng dụng đều đúng |

Monitor ngoài nên kiểm **đường mà người dùng thực sự đi qua** (DNS, ingress, TLS, auth, query), cùng một đường nội bộ khác để phân biệt lỗi gateway với lỗi Prometheus.

## 11. Panel trạng thái: Healthy, Degraded, Unavailable, Unknown

| Trạng thái | Tiêu chí ví dụ | Hành động |
| --- | --- | --- |
| **Healthy** | Probe/query OK, freshness và coverage đạt SLO, alert delivery ổn | Theo dõi |
| **Degraded** | Một replica/queue lỗi nhưng phục vụ còn; scrape failures vượt warning | Triage |
| **Unavailable** | Query path/alert delivery critical fail | Page on-call |
| **Unknown** | Thiếu dữ liệu để ra quyết định, datasource lỗi, missing inventory | Kiểm watchdog |

**Unknown không phải Healthy.** Không value-map mọi null thành 0 rồi tô xanh. Với hệ thống có 100 targets, một target business-critical down nhưng 99 targets phụ vẫn up không được che đi bằng tỷ lệ 99%.

## 12. Hợp đồng từng panel: câu hỏi, dữ liệu, ngưỡng và hành động

| Thuộc tính | Ví dụ |
| --- | --- |
| Câu hỏi | “Cluster nào mất hơn 10% expected targets?” |
| Owner | Observability platform |
| Nguồn | `up` và independent inventory metric |
| Window | 5m + inventory hiện tại |
| Đơn vị | %, count |
| Missing data | Show Unknown và independent alert |
| Threshold | Warning 2%, Critical 10% (minh họa) |
| Drilldown | Prometheus targets, CNI/DNS logs, runbook |

Nếu thấy panel đỏ mà người trực không biết **kiểm gì đầu tiên**, panel chưa nên đặt trên top row.

## 13. Từ target discovery đến coverage: đếm đúng mẫu số

### Bảng target health hiện tại

```promql
up{job=~"$job",instance=~"$instance"}
```

`up=1`: scrape target thành công ở lần gần nhất có series. `up=0`: scrape thất bại nhưng target vẫn được scrape/thử scrape. **Target biến mất khỏi discovery sẽ không nhất thiết thành `up=0`**; series có thể stale/không còn trong instant vector.

### Đếm chỉ những targets hiện diện

```promql
count by (job) (up)

sum by (job) (up == bool 1)

100 * sum by (job) (up)
  / clamp_min(count by (job) (up), 1)
```

Query thứ ba là **tỷ lệ trong những targets hiện đang được discovery**, không phải coverage so với inventory. Nếu một service có 10 targets nhưng 9 biến mất khỏi SD và 1 còn `up=1`, panel này có thể nói **100%**!

### Cần một mẫu số độc lập

Giả sử platform tạo metric inventory riêng:

```text
monitoring_expected_target{
  cluster="hcm-a",
  job="checkout",
  instance="checkout-1.apps:8080"
} 1
```

Nguồn metric có thể là một controller đọc desired state ở kênh **độc lập với Prometheus discovery đang kiểm**. Đừng sinh expected inventory bằng `count(up)` từ chính series đã mất.

```promql
# Expected targets không xuất hiện trong up hiện tại.
monitoring_expected_target
  unless on (cluster, job, instance) up
```

Đây là ví dụ **chỉ đúng khi inventory và up có cùng identity labels** và không có duplicate replicas gây collision. Nếu `instance` đổi theo PodIP, nên match bằng stable `service`/`workload`/`target_id` contract khác; tránh so identity không nhất quán.

## 14. Coverage có thể chia thành discovery, scrape và metric presence

Một dashboard nên có ba con số:

| Coverage | Mẫu số | Trả lời |
| --- | --- | --- |
| **Discovery** | Expected entities | Có tìm được tất cả services/nodes không? |
| **Scrape** | Discovered targets/scrape attempts | Có gọi HTTP/parse metrics thành công không? |
| **Metric presence** | Expected SLI metric families | Dịch vụ có thật sự expose metrics cần không? |

### Ví dụ expected vs discovered

```promql
sum by (cluster, job) (monitoring_expected_target)

count by (cluster, job) (up)
```

Hai metric phải có cùng `cluster`, `job` và **không bị nhân đôi qua HA scrapers**. Nếu global query tập hợp hai replicas, cần dedup hoặc chọn một copy trước khi đếm.

### Missing family khác missing target

Target `up=1` có thể đổi instrumentation, khiến `http_requests_total` biến mất. Muốn kiểm **một family trên một job đã biết**:

```promql
absent(http_requests_total{job="checkout"})
```

Khi cả family trong selector không tồn tại, `absent` trả một series với giá trị 1. **Nó không trả một alert riêng cho từng instance bị mất** nếu vẫn còn instance khác có metric. Muốn kiểm per-instance cần inventory/vector matching hoặc rules được sinh cho từng identity.

## 15. Panel scrape UP: bảng down trước, tỷ lệ sau

### Danh sách targets đang down

```promql
up == 0
```

Panel **Table** với `cluster,job,instance,namespace`, sort theo duration của outage (nếu có recording rule lịch sử), data link tới `/targets` và logs exporter. Thêm một panel **State timeline** cho status.

### Success ratio theo job

```promql
100 * avg by (cluster, job) (up)
```

Vì `up` là 0/1, `avg` trên instant series hiện diện cho tỷ lệ đang UP trong danh sách discovered. Nó không tính targets biến mất và **không phải availability SLO theo thời gian**.

### Tỷ lệ lịch sử một target

```promql
100 * avg_over_time(up{job="node-exporter"}[1h])
```

Đây là tỷ lệ **sampled scrape outcomes** trong cửa sổ 1h cho mỗi target, với điều kiện series còn xuất hiện. Khi series mất toàn bộ, query có thể rỗng; không được gán rỗng = 100%.

## 16. Panel freshness: tuổi sample không phải tuổi sự kiện

### Tuổi của samples còn hiện tại

```promql
time() - timestamp(up{job="prometheus"})

time() - timestamp(http_requests_total{job="checkout"})
```

`timestamp(v)` trả **timestamp của sample mà instant selector đang đọc**, không phải timestamp của business event gốc.

### Hai trường hợp dễ nhầm

1. Prometheus scrape exporter bình thường nhưng exporter trả **giá trị cũ** của gauge business. Sample timestamp vẫn mới; freshness vận chuyển khỏe nhưng **sự kiện business không mới**.
2. Series biến mất hoàn toàn sau lookback/staleness; `time()-timestamp(metric)` **không trả gì**, không tự báo tuổi vô hạn.

Nếu app có gauge `app_last_processed_event_timestamp_seconds` giữ Unix event time:

```promql
# Đây mới là age của sự kiện nghiệp vụ theo timestamp value.
time() - app_last_processed_event_timestamp_seconds
```

Không dùng `time()-timestamp(up)` để khẳng định job logic đang xử lý dữ liệu mới.

## 17. Dashboard cần phân biệt No Data, Stale và Zero

| Trạng thái | Ví dụ | Hiển thị |
| --- | --- | --- |
| Value = 0 | `up=0` do scrape fail, metric tồn tại | Đỏ hoặc failed |
| No Data | Target biến mất khỏi SD, query rỗng | Unknown/Missing |
| Stale | Sample không cập nhật trong threshold nhưng còn được query | Warning/Critical theo age |
| Valid 0 | `queue_depth=0` và metric được scrape thành công | Xanh, có timestamp chứng minh |
| Evaluation error | PromQL HTTP lỗi/timeout | Query error riêng |
| Maintenance | Được duyệt trước, theo thời gian | Gray/Suppressed nhưng vẫn đếm coverage |

Prometheus có **lookback delta mặc định khoảng 5 phút** cho instant vector khi chưa có stale markers phù hợp, nhưng không phải mọi lúc metric còn xuất hiện đủ 5 phút. Staleness markers, explicit timestamps và subquery semantics có ảnh hưởng; không hiển thị đường liên tục để che gap.

### Tự kiểm với known labelset

```promql
absent(up{job="prometheus",instance="prometheus-0:9090"})
```

Query này phù hợp cho **một identity được biết chắc**. Nó không thể tự phát hiện mọi member mới/thiếu của fleet nếu không có inventory bên ngoài.

## 18. Scrape duration: quá sát timeout là rủi ro data gaps

```promql
scrape_duration_seconds{job=~"$job"}

scrape_timeout_seconds{job=~"$job"}

100 * scrape_duration_seconds{job=~"$job"}
  / clamp_min(scrape_timeout_seconds{job=~"$job"}, 0.001)
```

Hiển thị **p95/p99 theo target/job** hoặc top-k ratios, không chỉ tổng trung bình. `scrape_duration_seconds` phản ánh lần scrape quan sát, không nhất thiết là phân phối histogram nhiều lần; muốn p95 trên thời gian cho từng target:

```promql
quantile_over_time(
  0.95,
  scrape_duration_seconds{job="node-exporter"}[1h]
)
```

### Headroom

Nếu scrape timeout 10s mà scrape duration p95 là 9,7s, exporter có thể chuyển sang failure ngay khi tăng tải/latency. Không tăng timeout quá sát `scrape_interval` để chữa lỗi; kiểm endpoint payload, CPU, network, TLS handshake, DNS và scrape scheduling.

## 19. Scrape samples: payload và chất lượng nguồn

```promql
# Số samples trong lần scrape, trước metric relabel.
scrape_samples_scraped{job=~"$job"}

# Số samples sau metric relabel.
scrape_samples_post_metric_relabeling{job=~"$job"}

# Mức chênh samples được lọc, cùng labelset của scrape target.
scrape_samples_scraped - scrape_samples_post_metric_relabeling
```

### Cách hiển thị

- **Top 10 targets samples scraped:** tìm exporter phát hàng triệu series.
- **Samples after relabel trend:** phát hiện config drop rules đổi bất ngờ.
- **Scrape errors table:** đối chiếu `up` và HTTP/relabel logs.
- **Request duration vs payload size:** xem correlation, không mặc định payload lớn là nguyên nhân duy nhất.

Số samples trước/sau relabel **không phải bytes network**, không phản ánh chính xác cardinals do series churn và cũng không chứng minh metrics nghiệp vụ đầy đủ. Nếu metric drop sau relabel, `up=1` vẫn có thể xảy ra.

## 20. Service discovery: đếm nguồn thay đổi, không chỉ kiểm `up`

Khi Kubernetes API watch lỗi, Prometheus có thể không nhìn thấy targets mới hoặc vẫn giữ danh sách cũ. Dashboard cần các tín hiệu khác `up`:

```promql
# Ví dụ self-metric: kiểm metric và labels trong /metrics thực tế.
prometheus_sd_discovered_targets

# Một số versions expose refresh failure counters:
increase(prometheus_sd_refresh_failures_total[10m])
```

**Không phải mọi discovery mechanism có cùng self-metrics.** Với Kubernetes, xem list/watch failures hoặc logs và external inventory; một số refresh counters không bao quát toàn bộ streaming watch errors.

### Panel đề nghị

| Panel | Đơn vị | Vấn đề |
| --- | --- | --- |
| Discovered targets theo `config`/mechanism | count | SD có đang mất cả nhóm? |
| SD refresh errors và K8s watch failures | errors/10m | API/RBAC/network/timeout |
| Active vs expected targets | count/% | Một namespace/cluster biến mất |
| Target churn | new/removed targets | Deploy bình thường hay discovery flapping? |

Khi `up` không đổi nhưng `prometheus_sd_discovered_targets` giảm, kiểm ngay selector, relabel, RBAC, DNS, node rescheduling và Kubernetes API events.

## 21. Config reload: “Prometheus còn chạy” không có nghĩa config mới đã nạp

Prometheus tự xuất các metrics kiểu:

```promql
prometheus_config_last_reload_successful

time() - prometheus_config_last_reload_success_timestamp_seconds
```

`prometheus_config_last_reload_successful` bằng 1 cho lần load thành công gần nhất, bằng 0 khi reload thất bại. Timestamp gauge thể hiện **thời điểm reload thành công**, không phải timestamp source GitOps commit.

### Không đặt alert chỉ vì lâu không reload

Một server ổn định không có thay đổi cấu hình trong nhiều tuần là **bình thường**; `time() - last_reload_success` lớn không tự là lỗi. Cần so sánh **desired config version/time** với runtime loaded config thông qua ConfigMap hash/deployment annotation hoặc external inventory.

### Panel hợp lý

1. Last reload success theo `instance`.
2. Desired release/version và observed process version.
3. Time of last successful reload vs last GitOps change.
4. Số targets/rules active trước và sau reload.
5. Cảnh báo khi `prometheus_config_last_reload_successful == 0` tồn tại hơn vài phút.

## 22. TSDB ingestion: samples/s thực sự được ghi

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])

increase(prometheus_tsdb_head_samples_appended_total[1h])
```

Nếu một server thường ghi 40.000 samples/s mà giảm còn 4.000/s, có thể:

- Mất nhiều targets do discovery/network lỗi.
- Metric relabel thay đổi và drop 90% metrics.
- Exporter chuyển sang sampling thấp hoặc dừng phát.
- Receiver/ingest pipeline mất dữ liệu.
- Tải thực sự giảm vì autoscaling/maintenance.

**Không đặt alert “ingest rate giảm 90%” mà không xét expected workload.** Một cluster dev chạy ít vào cuối tuần có baseline khác production. Gắn deployment/change annotations, nhóm theo cluster/jobs và so expected target count.

### Head append rate không bằng business events/s

Một HTTP Counter có thể ghi một sample sau mỗi 15 giây đại diện cho hàng nghìn requests; `prometheus_tsdb_head_samples_appended_total` đếm **TSDB samples**, không phải số request nghiệp vụ.

## 23. Active series, cardinality và memory pressure

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_series_removed_total[5m])

process_resident_memory_bytes
```

### Panel hữu ích

- **Current active series:** Gauge/Stat theo Prometheus instance.
- **Series created/removed per second:** phát hiện churn Pod hash/URL/request ID.
- **Memory vs active series:** hai time series chung timeline để tìm correlation, không quy định tuyến tính tuyệt đối.
- **Series count vs ingestion rate:** số samples/s ổn nhưng series count tăng có thể là label explosion.
- **Top metrics by cardinality:** xem `/api/v1/status/tsdb` hoặc TSDB status/self metrics khi quyền và version cho phép.

**Một series bị loại khỏi head không tự chứng minh mất lịch sử**; head có vòng đời và compaction. Không suy data loss chỉ từ `head_series_removed_total` tăng.

## 24. Bộ nhớ: RSS, head chunks và query peaks

Prometheus dùng RAM cho head/index, các query và remote write cache/buffers.

```promql
process_resident_memory_bytes
process_virtual_memory_bytes
go_goroutines
```

Với Kubernetes, kết hợp:

```promql
# Cần cAdvisor/container metrics được scrape và labels tương ứng.
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

### Không nhầm các loại memory

- RSS process khác container memory working set.
- OS page cache/TSDB mmapped chunks làm hai metric chênh nhau.
- Memory limit là **khoảng cắt OOM**, không phải desired usage.
- Queries rộng/aggregation lớn có thể tạo **peaks** không được biểu diễn bằng 1m downsample.
- High cardinality có thể làm OOM dù disk chưa đầy.

Panel nên có **RSS, container working set, memory limit, OOM/restarts** và annotation deploy/new scrape job. Không đặt ngưỡng 2Gi cho mọi Prometheus.

## 25. WAL, head chunks và TSDB blocks: ba nguồn disk khác nhau

```promql
prometheus_tsdb_wal_storage_size_bytes

prometheus_tsdb_head_chunks_storage_size_bytes

prometheus_tsdb_storage_blocks_bytes
```

### Vì sao cần ba panel?

| Thành phần | Vấn đề cần phát hiện |
| --- | --- |
| WAL | Ghi mẫu và crash recovery; tăng do ingest/retention dynamics |
| Head chunks | Độ lớn head data và memory mapped chunks |
| Blocks | Lịch sử đã compact, chịu retention và compaction |

Dung lượng filesystem thực còn gồm **metadata, snapshots local, compaction temporary và overhead**. Không lấy tổng ba self-metrics làm con số chính xác thay `df`/PVC stats.

**WAL/head không tự bị xóa toàn bộ chỉ vì chạm retention size**; cleanup theo TSDB lifecycle. Khi disk gần đầy, cần runbook xử lý tăng volume/giảm cardinality/retention đúng cách, không xóa thư mục `wal` thủ công.

## 26. PVC / filesystem: giám sát disk free với khả năng mở rộng

Khi Prometheus chạy trên Kubernetes và kubelet volume stats được expose:

```promql
kubelet_volume_stats_available_bytes{namespace="monitoring"}

kubelet_volume_stats_capacity_bytes{namespace="monitoring"}

100 * (
  1 -
  kubelet_volume_stats_available_bytes{namespace="monitoring"}
  /
  kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
)
```

### Chỉ chọn PVC Prometheus

Nếu namespace monitoring có nhiều PVC (Grafana, Alertmanager, Loki), filter `persistentvolumeclaim` bằng **tên claim thật**, không hardcode regex `prometheus.*` mà không kiểm:

```promql
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim=~"prometheus-.*"
}
```

**Một số CSI drivers không expose kubelet volume stats**; panel No Data phải có fallback từ storage provider/host exporter, không coi missing volume telemetry bằng 0 bytes used.

## 27. Disk growth, capacity và time-to-full

```promql
# Bytes thay đổi trên mỗi giây trong 6h, có thể âm khi cleanup.
deriv(kubelet_volume_stats_used_bytes{
  namespace="monitoring"
}[6h])

# Bytes available (dùng cho alert disk-low).
kubelet_volume_stats_available_bytes{
  namespace="monitoring"
}
```

### Không dự báo máy móc

TSDB usage dao động khi compaction và retention cleanup; một linear `predict_linear` trên 1h có thể rất sai. Dự báo tốt hơn cần vài chu kỳ compaction, workload seasonality và dữ liệu growth thực.

Một dashboard nên đánh dấu các sự kiện **retention changed, new scrape job, release changed, new label**, để giải thích bước nhảy disk/series.

### Ngưỡng

Ngưỡng 80–85% PVC usage có thể là warning cho một workload, nhưng 70% đã nguy hiểm nếu tốc độ tăng 200Gi/ngày và chỉ còn vài giờ để resize. Ưu tiên **absolute headroom + growth trend + thời gian phản ứng** hơn một con số % cứng.

## 28. Compaction / WAL recovery: metric và hành vi cần nhớ

Một vài self-metrics theo phiên bản:

```promql
increase(prometheus_tsdb_compactions_failed_total[30m])

increase(prometheus_tsdb_wal_corruptions_total[24h])

process_start_time_seconds
```

**Kiểm tên metric trên version thực.** Một số lỗi compaction/WAL chỉ xuất hiện trong logs hoặc metrics khác; không có metric không đồng nghĩa TSDB khỏe.

### Panel quan trọng khi restart

1. Last process start time.
2. Pod/container restart count và `OOMKilled`.
3. Thời gian từ Pod bắt đầu tới `/-/ready`.
4. WAL replay logs/duration nếu metric có.
5. Gap ingest và query tại thời điểm restart.

**Restart không tự là data loss** vì WAL hỗ trợ recovery; nhưng crash/restart liên tục do disk/permissions/memory có thể làm ngừng scrape và tạo data gaps.

## 29. Query API: latency, errors và khả năng trả lời đúng

### Các tầng latency

```text
Grafana -> Ingress/TLS/Auth -> Query frontend (nếu có)
         -> Prometheus HTTP handler -> PromQL engine
         -> TSDB blocks/head -> response
```

**Một latency p95 tổng** không nói bottleneck ở proxy, engine hay backend. Có thể đặt:

| Panel | Nguồn | Vấn đề |
| --- | --- | --- |
| Query HTTP 2xx/4xx/5xx rates | Gateway/server HTTP instrumentation | Auth, timeouts, overload |
| API p95 latency | HTTP handler histogram/summary nếu có | Query service SLO |
| Engine query duration | `prometheus_engine_query_duration_seconds` nếu version expose | Slow PromQL |
| Concurrent queries | Prometheus engine self-metrics | Saturation |
| Synthetic fixed query | Independent watchdog | E2E latency và correctness |

```promql
# Query throughput chỉ khi handler label name đúng trên phiên bản.
sum by (code) (
  rate(prometheus_http_requests_total{
    handler=~".*/api/v1/query.*"
  }[5m])
)
```

Không dùng query trên làm detector duy nhất; `handler` có thể khác hoặc proxy không expose per-path labels. Query HTTP 200 chỉ nói HTTP thành công, **không chứng minh dữ liệu expected còn đủ**.

## 30. Query load: panel dashboard cũng có thể làm hỏng hệ thống

Một dashboard tự giám sát dùng 50 panels, mỗi panel chạy query regex toàn series mỗi 5 giây, có thể góp phần tạo query saturation. Điều này phản tác dụng.

### Guardrails

- Giữ top row khoảng 4–6 panels với **queries rẻ, có labels/aggregation hợp lý**.
- Dùng refresh 30–60s cho đa số health metrics nếu SLO cho phép.
- Với trend 24h/7d, dùng resolution/step phù hợp, không ép 1s.
- Đặt query limits/timeouts/rate limits trong data source, proxy hoặc server theo version.
- Không dùng regex `{__name__=~".*"}` để đếm tất cả series cho từng dashboard load.
- Tạo recording rules cho các aggregates tính lặp lại nhiều lần (đo cost trước).
- Review Grafana Query Inspector và Prometheus query logs khi panel chậm.
- Hạn chế biến `All` làm selector mở quá nhiều targets trong fleet khổng lồ.

**Refresh interval phải phục vụ SLO, không phải mức “realtime” trang trí.** Một số alerts nhanh cần đánh giá ở Prometheus/Alertmanager, không phụ thuộc việc ai đó đang mở dashboard.

## 31. Recording/alerting rules: số rule loaded và failures

Trong Prometheus, recording và alerting rules được đánh giá theo rule groups; một group có `interval` riêng hoặc dùng `evaluation_interval` chung.

```promql
# Tốc độ rule evaluation failures.
rate(prometheus_rule_evaluation_failures_total[5m])

# Những group có lỗi trong 15m.
increase(prometheus_rule_evaluation_failures_total[15m]) > 0

# Số lần bỏ lỡ lịch đánh giá do evaluation chậm.
increase(prometheus_rule_group_iterations_missed_total[15m])
```

**Đừng nhìn chỉ tổng count `ALERTS` rồi tuyên bố rules khỏe.** Rule có thể không được load, mất input series hoặc evaluate trễ khiến alert không firing như mong đợi.

### Hai nhóm lỗi cần phân biệt

| Lỗi | Tác động | Điểm kiểm |
| --- | --- | --- |
| Rule parse/load/reload failure | Rule set mới không được áp dụng | Config reload status, `/rules` API và GitOps state |
| Runtime evaluation failure/timeout | Recording points thiếu, alerts có thể bỏ lỡ | Evaluation failures, missed iterations và duration |

Nguồn: [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).

## 32. Rule evaluation duration so với interval

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

100 *
prometheus_rule_group_last_duration_seconds
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)
```

Đặt **Table top-10 groups** sorted theo tỷ lệ duration/interval. Một group có thời gian chạy 28s với interval 30s là tín hiệu rủi ro dù chưa lỗi. Nếu group tiếp tục chạy qua lần evaluation tiếp theo, Prometheus có thể **miss iterations**, tạo gaps trong recording data.

### Lưu ý

- `last_duration` của mỗi group là một **gauge thời gian lần gần nhất**, không phải histogram p95.
- Nếu muốn p95 trong 1h cho mỗi group, dùng `quantile_over_time(0.95,prometheus_rule_group_last_duration_seconds[1h])`.
- Tách `rule_group` và `instance`; sum các ratios của nhiều groups không có ý nghĩa.
- Không tăng `evaluation_interval` chỉ để che query nặng; có thể làm alert detection chậm và recording resolution thưa.

## 33. Rule last evaluation time: rules còn được chạy?

Một metric có ích trên nhiều phiên bản:

```promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds
```

Nó phản ánh **tuổi lần đánh giá cuối của rule group**, khác với `last_duration`. Nếu một group dự kiến chạy mỗi 30s nhưng age nhiều phút, có thể rule engine đang chậm, group disabled, Prometheus unavailable hoặc self-metric stale.

### So sánh đúng

```promql
(
  time() - prometheus_rule_group_last_evaluation_timestamp_seconds
)
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)
```

Hợp lệ nếu các metrics có **cùng labels/identity để vector match one-to-one**; kiểm query trên dữ liệu thực trước khi tạo alert. Labelsets có thể khác giữa versions/remote backends; nếu thiếu/khác, phải dùng `on(rule_group,instance,...)` phù hợp hoặc recording rule chuẩn hóa.

**No Data từ một rule group bị xóa có thể làm metric mất hoàn toàn**. Đối chiếu expected rule group inventory và `/api/v1/rules` để phân biệt deploy intentionally removed với runtime failure.

## 34. Recording rule outputs có thực sự mới?

Rule engine success vẫn chưa chắc output của recording rule có data: biểu thức có thể trả **empty vector** vì upstream metrics mất.

Giả sử rule:

```yaml
groups:
  - name: service-sli
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
```

Một panel:

```promql
job:http_requests:rate5m

time() - timestamp(job:http_requests:rate5m)
```

**Khi output biến mất, age query cũng rỗng.** Cần expected job/recording series inventory và rule evaluation status. Không mặc định recording rule với giá trị 0 sau khi không còn input, trừ khi semantics của metric thật sự cho phép 0.

### Tránh truy vấn vòng lặp quá đắt

Nếu dashboard có 30 panels cùng tính `sum(rate(...[5m]))` trên hàng triệu series, recording rule ở nguồn có thể giảm query cost. Nhưng recording cũng chiếm rule evaluation CPU và TSDB samples — cần budget và đo thực.

## 35. Alerting rules: pending/firing không phải delivery

Prometheus có synthetic series:

```promql
ALERTS{alertstate="pending"}

ALERTS{alertstate="firing"}

count by (alertname, severity) (ALERTS{alertstate="firing"})
```

**Giới hạn:** `ALERTS` chỉ có những alerts đang pending/firing, không có nghĩa **không xuất hiện alert = không có vấn đề**. Rule có thể không load, query rỗng, Prometheus chết hoặc alert bị dedup ở backend.

### Panel đề nghị

| Panel | Hiển thị | Điều tra |
| --- | --- | --- |
| Firing alerts count | Stat theo severity | Mức độ sự cố hiện tại |
| Pending alerts | State timeline | Alert sắp đủ `for`? |
| Expected heartbeats | Inventory/last-seen | Rules có hoạt động? |
| Rule evaluator failures | Counter increase | PromQL lỗi/timeouts |
| Alertmanager notification failures | Counter increase | Delivery bị lỗi |

**Firing alert từ Prometheus chưa chắc đã gửi notification tới người trực**, cần xem Alertmanager và external delivery path.

## 36. Prometheus → Alertmanager: kiểm liên kết giao nhận

Prometheus gửi alerts tới Alertmanager qua HTTP API. Một số versions expose self-metrics về discovered Alertmanager targets và notification requests.

```promql
# Tên và labels có thể khác theo Prometheus version.
prometheus_notifications_alertmanagers_discovered

rate(prometheus_notifications_errors_total[5m])
```

**Cần xác minh bằng `/metrics` phiên bản cụ thể.** Một số deployments sử dụng Operator/service discovery hoặc backend Ruler có self-metrics khác; đừng copy query trên vào alert mà không kiểm.

### Tách bốn lỗi

1. Prometheus rule chưa firing.
2. Rule firing nhưng Prometheus không gọi được Alertmanager (DNS/network/TLS).
3. Alertmanager nhận nhưng route/silence/inhibition khiến không gửi.
4. Alertmanager gửi nhưng receiver external thất bại hoặc không có acknowledgment thực.

Vì vậy panel `ALERTS` và `alertmanager_notifications_total` **không thể thay cho nhau**.

## 37. Alertmanager: active alerts và notification delivery

Một bộ metrics thường gặp:

```promql
alertmanager_alerts

rate(alertmanager_notifications_total[5m])

increase(alertmanager_notifications_failed_total[15m])

increase(alertmanager_alerts_invalid_total[15m])
```

**Kiểm label `integration`** để phân biệt Slack/webhook/PagerDuty/email, nếu implementation có.

### Điều gì không được suy từ counter?

`alertmanager_notifications_total` tăng chứng tỏ Alertmanager đã thực hiện các lần gửi notification được metrics ghi nhận, **không chứng minh on-call đã đọc được hoặc integration cuối cùng đã xử lý**. Số active alerts bằng 0 có thể vì **không có sự cố hoặc toàn bộ alert pipeline đã hỏng**.

Nguồn: [Grafana — Meta monitoring for Alertmanager](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/).

## 38. Alertmanager HA: cluster health, failed peers và silence integrity

Nếu dùng Alertmanager cluster HA:

```promql
alertmanager_cluster_members

alertmanager_cluster_failed_peers

alertmanager_cluster_health_score
```

Một dashboard nên hiển thị **mỗi Alertmanager instance** thay vì chỉ `max(...)`. Nếu ba members kỳ vọng nhưng một node chỉ nhìn thấy một peer, có thể có network partition/gossip issues.

### Failure modes

- HTTP port `9093` còn hoạt động nhưng gossip port `9094` bị firewall.
- Một replica có silences/inhibition khác do cluster không converge.
- Notification routing bị cấu hình sai trên một replica.
- Một integration down, các integrations khác vẫn thành công.

Phải kết hợp Grafana/Alertmanager UI (nếu khả dụng), cluster self-metrics, config reload và **synthetic notification test** theo policy để nghiệm thu đúng.

## 39. Alert delivery canary: end-to-end, tránh tự kiểm chính mình

Một cách kiểm pipeline là định kỳ sinh **alert canary** có tên riêng, route tới một receiver thử có acknowledgment:

```text
Canary generator (independent)
  -> synthetic metric/alert rule
  -> Prometheus evaluator
  -> Alertmanager
  -> webhook receiver test
  -> confirmation signal independent
```

### Contract của canary

| Thuộc tính | Ví dụ |
| --- | --- |
| Frequency | Mỗi 10 phút |
| Expected delivery | Dưới 2 phút |
| Alert label | `alertname="MonitoringDeliveryCanary"` |
| Route | Integration riêng, không page người trực mỗi lần |
| Completion | Receiver xác nhận có ID/timestamp mới |
| Failure | Watchdog độc lập page on-call sau N lần fail |

**Canary không nên spam on-call thật.** Phải có isolation, giới hạn tần suất và được phép với hệ thống notification. Trong production, không “fire thử” alerts thật từ SLO services và không suy chỉ vì Alertmanager HTTP 200 đã có delivery.

## 40. Remote Write: backlog, shards và receiver lag

Prometheus Remote Write chuyển samples từ WAL qua queues/shards để gửi tới remote backend. Dashboard cần ít nhất:

```promql
prometheus_remote_storage_samples_pending

prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_max
```

### Một panel gửi dữ liệu bị kẹt

```promql
# Tuổi sample gần nhất đã được gửi thành công bởi queue.
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Lưu ý:** tên metric/labels khác tùy Prometheus/Agent version và một số trường hợp remote write ngừng gửi nên series metadata cũng stale. Queue pending nhỏ **không tự chứng minh receiver đã ingest/query được dữ liệu**.

Nguồn: [Prometheus Remote Write tuning](https://prometheus.io/docs/practices/remote_write/).

## 41. Remote Write: đừng cộng sai queues hoặc HA copies

Nếu có hai destinations `remote_name="long-term"` và `remote_name="archive"`, mỗi queue có backlog/timestamp riêng. Nếu hai Prometheus HA replicas cùng gửi tới backend, có thể có các queue khác nhau theo `replica`.

### Bảng tốt

| Replica | Remote destination | Pending samples | Latest-sent age | Errors/retries |
| --- | --- | ---: | ---: | --- |
| prometheus-0 | long-term | 1000 | 30s | 0/5m |
| prometheus-1 | long-term | 4000 | 120s | 5/5m |
| prometheus-0 | archive | 800 | 45s | 0/5m |

**Số liệu giả định**. Một panel `sum(samples_pending)` toàn hệ thống có thể hữu ích cho capacity, nhưng **che queue nào đang sắp mất data**. Top-level status nên dùng worst destination lag và list by replica/destination.

### Remote backlog nguy hiểm thế nào?

Theo tài liệu Prometheus Remote Write, nếu receiver tiếp tục không nhận lâu hơn cửa sổ WAL mà sender có thể giữ, samples chưa gửi có thể **bị mất**. Không hứa queue/retry bảo vệ vô hạn và không coi remote write ACK = remote query visibility SLO.

## 42. Freshness ở remote backend khác sender highest-sent timestamp

Sender metric:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

cho biết tuổi sample thành công gửi gần nhất theo sender. Nhưng:

- Remote backend có thể **ACK nhưng vẫn chậm index/query**.
- Gateway có thể queue/buffer data.
- Query frontend/cache có thể trả data stale.
- Không phải mọi metric đều đến remote nếu write relabel lọc.
- Một queue heartbeat không chứng minh tất cả service metrics đầy đủ.

### Test end-to-end

Instrument một metric canary có identity/timestamp rõ, **query trực tiếp từ remote datasource** rồi so latest sample/value với sender. Trên dashboard toàn cục cần hai panels:

1. **Sender delivery lag** (local Prometheus).
2. **Receiver visibility lag** (remote query API).

Khi chỉ có một trong hai, chẩn đoán remote failures sẽ thiếu một nửa chuỗi.

## 43. Grafana: UI reachable khác datasource healthy

Grafana có thể render shell/UI bình thường nhưng datasource Prometheus trả timeout hoặc HTTP 502. Dashboard sức khỏe cần tách:

| Thành phần | Probe | Diễn giải |
| --- | --- | --- |
| Grafana web/login | External HTTP/TLS probe | Ingress/UI sống |
| Grafana process `/metrics` | Self-scrape metrics nếu bật | Backend Go process/requests |
| Datasource query | Synthetic PromQL qua Grafana proxy | Auth, data source, network |
| Direct Prometheus query | Probe ngoài Grafana | Khoanh lỗi Grafana vs Prometheus |
| Dashboard render | Synthetic check cho panel quan trọng | Variables/queries/permissions đúng |

### Một tình huống

Grafana UI HTTP 200, Prometheus query trực tiếp HTTP 200, nhưng query **qua Grafana** HTTP 403: khả năng đến từ datasource credentials, tenant ACL hoặc Grafana proxy. Không tăng CPU Prometheus khi vấn đề là auth.

### Chống rủi ro tự giám sát vòng kín

Đừng dùng một Grafana alert rule query chính Grafana-owned datasource làm **cách duy nhất** page khi Grafana backend outage. Cần independent alert evaluator/notification path.

Nguồn: [Grafana — Meta monitoring](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/).

## 44. Grafana self-metrics, datasource errors và dashboard provision

Tùy Grafana version, metrics có thể được expose ở `/metrics` khi bật tương ứng. Các nhóm đáng quan sát:

- HTTP requests/status/latency.
- Datasource query requests/failures.
- Alerting evaluations và notification failures (nếu Grafana Alerting được sử dụng).
- Plugin/backend performance.
- Process CPU/RSS/goroutines và container restarts.
- Grafana provisioning/reload errors từ logs và API.

**Không copy một metric name không có trên bản cài**. Tự xem `/metrics`, version và plugin instrumentation để chọn panel; metric rỗng nên biểu diễn “unsupported/unavailable” khi exporter không cung cấp.

### Một dashboard cẩn trọng

Đừng để Grafana self-metrics được scrape vào một Prometheus mà Grafana không thể query khi Prometheus chết, rồi coi đó là độc lập. Cho watchdog đi đường riêng tới Grafana và nguồn dữ liệu health độc lập.

## 45. OpenTelemetry Collector: nhận điểm, gửi điểm và queue

Nếu hệ thống dùng OTel Collector/Agent:

```promql
# Các tên phổ biến; xác minh theo version.
rate(otelcol_receiver_accepted_metric_points[5m])

rate(otelcol_receiver_refused_metric_points[5m])

rate(otelcol_exporter_sent_metric_points[5m])

rate(otelcol_exporter_send_failed_metric_points[5m])

otelcol_exporter_queue_size
```

### Cần nhìn ba khoảng

1. **Accepted:** Collector nhận metric points từ SDK/receiver.
2. **Sent:** Exporter gửi thành công tới backend.
3. **Visible:** Backend query thấy series mới và đúng timestamps.

Accepted rate tăng nhưng sent rate về 0 → điều tra exporter/queue/receiver. Sent tăng nhưng backend query không có series → kiểm tenant, timestamps, pipeline transforms/filters, index/query lag.

**Không đòi accepted = sent đúng từng giây** khi có batching, filtering, retry, histogram translation hoặc sampling. So sánh trên cửa sổ đủ dài và cùng signal/unit.

## 46. Agent mode và edge clusters: không có local PromQL để tự xem toàn bộ

Prometheus Agent dùng cơ chế scrape/forward qua WAL nhưng **không cung cấp local TSDB queryable/recording và alerting rules như server mode**. Do đó dashboard vùng trung tâm không thể giả định agent có PromQL `/query` đầy đủ.

### Thiết kế

- Dùng **independent scraper/monitor** lấy health metrics từ agent.
- Theo dõi scrape/remote write self-metrics của agent nếu được expose.
- Đánh dấu receiver visibility lag và expected cluster coverage.
- Nếu WAN mất, đánh giá khả năng Agent WAL buffer với RPO thực; không hứa giữ data vô hạn.
- Nếu cần page tại edge khi WAN down, dùng evaluator độc lập gần source.

**Sức khỏe trung tâm không thể hiện hết outage khi link WAN hỏng**; một edge agent có thể hoạt động bình thường nhưng remote backend không nhìn thấy data cho đến lúc link phục hồi.

## 47. Prometheus HA: hai replicas không tự là một nguồn duy nhất

```mermaid
flowchart TD
    T["Targets"] --> P0["Prometheus replica 0"]
    T --> P1["Prometheus replica 1"]
    P0 --> D0["TSDB / PVC 0"]
    P1 --> D1["TSDB / PVC 1"]
    D0 --> Q["HA-aware query / dedup"]
    D1 --> Q
    Q --> G["Global dashboard"]
```

### Panel bắt buộc theo replica

| Mục tiêu | Query/metric | Vì sao |
| --- | --- | --- |
| Số replicas hiện diện | Inventory vs `up{job="prometheus"}` | Một replica mất có thể bị che |
| Scrape success mỗi replica | `avg by (replica)(up)` sau lọc source | Độ lệch giữa replicas |
| Head series mỗi replica | `prometheus_tsdb_head_series` | Tránh aggregate sai |
| Rule errors mỗi replica | Evaluation failures/missed | Ruler có bị suy giảm |
| Remote queue mỗi replica | Pending/lag | Một HA writer đang tụt lại |
| Readiness mỗi replica | Independent probe | Load balancer có thể che instance down |

**Không `sum` toàn bộ `up` của hai HA replicas rồi hiểu là số targets duy nhất.** Cần dedup hoặc giữ label replica khi so sánh.

### Một rủi ro khác

Kubernetes Service round-robin đưa Grafana query mỗi lần tới một replica TSDB khác nhau, có thể khiến đường biểu đồ đổi nhẹ ở thời gian gần nhất. Query HA nên có backend aware dedup hoặc chọn source có chủ đích.

## 48. Federation: xem data freshness xuyên tầng

Khi có leaf → regional → global Federation:

```text
App/exporter --15s--> Leaf --60s--> Regional --120s--> Global
```

`/federate` trả instant-vector samples tại lúc scrape, **không copy toàn bộ lịch sử raw**. Global có thể chỉ thấy data đã lấy mẫu thưa với độ trễ nhiều tầng.

### Panel mỗi hop

```promql
# Federation link scrape có up không?
up{job=~"federate-.*"}

# Metric đã được federate đến tầng này còn mới bao nhiêu?
time() - timestamp(job:http_requests:rate5m)
```

**Cần kiểm timestamps/honor_timestamps và labels**. Nếu tầng parent restamp mỗi scrape, `time()-timestamp` có thể trông rất mới dù sample gốc cũ; có thể cần event/source timestamp metric riêng để kiểm.

### Completeness

Global phải biết **expected clusters/regions** độc lập. Nếu cluster B mất toàn bộ samples, `absent(metric)` không firing khi cluster A vẫn có metric đó; so actual vs expected inventory.

## 49. Kubernetes/Infrastructure health: nơi bắt đầu khi Prometheus chậm

Một số nền tảng:

| Thành phần | Chỉ số | Vấn đề |
| --- | --- | --- |
| Prometheus Pod | Restarts/OOM, Ready, CPU/RSS | Process crash, slow startup |
| Node | CPU pressure, disk IO, memory pressure | Scrape/query latency tăng |
| PVC | Available/capacity, mount/attach errors | TSDB không ghi/restore được |
| DNS | Resolve failures/latency | Targets/API/remote write không resolve |
| Kubernetes API | List/watch errors, auth 401/403 | SD mất targets |
| CNI/NetworkPolicy | Denied flows, latency/loss | Prometheus không scrape được |
| TLS/certs | Expiry/handshake failures | Scrape/remote/auth gián đoạn |

### Tránh chọn nguyên nhân bằng biểu đồ

Disk usage tăng cùng query latency không chứng minh disk là nguyên nhân duy nhất. Đối chiếu timestamps với WAL/compaction/query concurrency/node I/O và logs trước khi đổi cấu hình.

## 50. Bảo mật của chính dashboard meta-monitoring

Dashboard hệ thống có thể hiển thị:

- Labels chứa hostname/IP/node names, service/tenant IDs.
- Remote write URLs, queue names, namespaces và routing topology.
- Error logs, alert annotations hoặc links có tokens/query strings.
- Data source selectors cho toàn fleet.

### Cần bảo vệ

1. Grafana folders/permissions theo team và datasource ACL.
2. Query API qua authentication/authorization, không public.
3. Không in credentials vào titles/tooltips/variables/data links.
4. Không để URL links nhúng bearer tokens; ưu tiên gateway auth session.
5. Không dùng metric labels chứa PII/secrets.
6. Giới hạn cardinality của variables như `pod`/`instance` và không cung cấp All cho tenant không được phép.
7. Quy định ai được chỉnh panels, alert rules, annotations và data sources.

**Dashboard health là sản phẩm vận hành có thể làm lộ topology**, không phải trang public status mặc định.

## 51. Bảng thiết kế panel chính — từ symptom đến drilldown

| Hàng | Panel | PromQL/nguồn | Loại panel | Action |
| --- | --- | --- | --- | --- |
| Trust | External API probe | Watchdog `probe_success` | Stat | Kiểm ingress/DNS/TLS |
| Trust | Last sample age | `time()-timestamp(metric)` | Stat/heatmap | Kiểm stale/drop |
| Trust | Expected vs actual targets | Inventory `unless` `up` | Table | Kiểm SD |
| Trust | Synthetic alert delivery age | Ack metric từ receiver độc lập | Stat | Kiểm Alertmanager |
| Collection | `up==0` top targets | `up` | Table | `/targets`/logs |
| Collection | Scrape p95/timeout | `scrape_duration_seconds` | Heatmap/table | Exporter/network |
| Collection | Samples scraped vs post relabel | Scrape self-metrics | Trend | Relabel/cardinality |
| Core | Samples appended/s | TSDB head append counter | Trend | SD/ingest |
| Core | Active series/churn | TSDB head metrics | Trend | Labels/pods |
| Core | WAL/blocks & PVC free | TSDB + kubelet | Trend/stat | Storage |
| Core | Rule duration/interval | Rule group gauges | Table | Slow queries |
| Core | Rule evaluation failures/missed | Rule counters | Stat/table | Ruler |
| Core | Query HTTP errors/p95 | Proxy & engine | Trend | Query optimization |
| Delivery | Remote samples pending/sent age | Remote self-metrics | Trend | Receiver/network |
| Delivery | Alertmanager delivery failures | AM metrics | Table | Routes/integrations |
| Delivery | Grafana datasource synthetic | Independent checks | Stat | Datasource/ACL |

### Đừng tạo 16 panels trên một hàng

Hàng Trust chỉ cần 4–6 panels có thể xem trong một màn hình. Các panel còn lại chia rows có thể thu gọn; dùng annotations và **data links** để chuyển nhanh theo target, cluster và time range.

## 52. Grafana provisioning: dashboard phải review được như mã nguồn

Một dashboard sức khỏe nên được lưu từ GitOps/Provisioning/API có version để tránh thay đổi tay không audit.

### Dạng schema tối thiểu của provisioned datasource (minh họa)

```yaml
apiVersion: 1
datasources:
  - name: Prometheus-Platform
    type: prometheus
    access: proxy
    url: http://prometheus-query.monitoring.svc.cluster.local:9090
    isDefault: false
    jsonData:
      timeInterval: 30s
```

**Không apply trực tiếp mẫu lên Grafana production**: cần tenant/credentials/TLS và đúng version Grafana. `timeInterval`/scrape interval phải phù hợp workload để `$__rate_interval` không tính sai window.

### Source of truth

- Dashboard UID ổn định và tên có version/owner.
- Datasource UID mapping rõ theo cluster/environment.
- Provisioned dashboards có JSON và review diffs như code.
- Alert policies và panel thresholds có rationale/SLO.
- Folder access được tách khỏi public/share links.
- Labels/variables thống nhất giữa environments.
- Có “last verified” và runbook links.

## 53. Recording rules cho aggregate nhẹ trên dashboard

Ví dụ rules dựa trên **các targets hiện diện** của Prometheus, không giả là full inventory:

```yaml
groups:
  - name: monitoring-dashboard
    interval: 1m
    rules:
      - record: monitoring:scrape_targets_seen:count
        expr: count by (cluster, job) (up)
      - record: monitoring:scrape_targets_up:count
        expr: sum by (cluster, job) (up)
      - record: monitoring:scrape_discovered_success:ratio
        expr: |
          sum by (cluster, job) (up)
          /
          clamp_min(count by (cluster, job) (up), 1)
      - record: monitoring:tsdb_samples_appended:rate5m
        expr: |
          sum by (cluster, instance) (
            rate(prometheus_tsdb_head_samples_appended_total[5m])
          )
```

### Hai điều kiện

1. Tất cả source series phải **có `cluster`**. Nếu Prometheus local không thêm label đó, `by(cluster)` sẽ gom vào nhóm thiếu label; nên chuẩn hóa labels trước.
2. `monitoring:scrape_discovered_success:ratio` là **tỷ lệ among discovered**, không phải completeness so với desired inventory. Đặt tên/description thật rõ để không gây hiểu nhầm.

### Kiểm rule files

```bash
promtool check rules ./monitoring-dashboard.rules.yml
```

Đây chỉ là kiểm syntax, không xác thực dữ liệu thực tồn tại hoặc kết quả biểu thức có ý nghĩa với labels triển khai.

## 54. Alerting rules: những alert không nên thiếu

Ví dụ dưới đây dùng **metrics phổ biến** của Prometheus, với ngưỡng lab minh họa:

```yaml
groups:
  - name: prometheus-platform-critical
    interval: 1m
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không nạp cấu hình mới thành công"

      - alert: PrometheusRuleEvaluationFailures
        expr: increase(prometheus_rule_evaluation_failures_total[5m]) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus có rule evaluations thất bại"

      - alert: PrometheusRuleIterationsMissed
        expr: increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Rule group đã bỏ lỡ các lần evaluation"

      - alert: PrometheusTSDBSeriesTooHigh
        expr: prometheus_tsdb_head_series > 1000000
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Số active series vượt capacity đã hoạch định"
```

**Đây không phải production thresholds**. `1,000,000` series là ví dụ, phải benchmark theo memory/CPU/PVC. Nếu metric mất hoàn toàn, biểu thức comparison có thể trả **empty vector** và không firing; thêm independent availability/expected inventory checks.

## 55. Alerting for missing sources: tránh bẫy `absent`

Một cách đơn giản cho một Prometheus identity **đã biết**:

```yaml
groups:
  - name: independent-prometheus-watch
    rules:
      - alert: PrometheusMainMissing
        expr: absent(up{job="prometheus-main",instance="prometheus-main:9090"})
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Không còn series up của Prometheus chính"
```

**Đặt rule ở Prometheus/alert evaluator độc lập**, không chỉ trong Prometheus chính. Nó phát hiện một series identity cố định không xuất hiện, nhưng:

- Nếu đổi `instance` khi reschedule, phải cập nhật inventory hoặc dùng label identity ổn định.
- Nếu còn một series khác match selector rộng, `absent` không báo thiếu từng replica/cluster.
- Nếu cả independent Prometheus chết, rule không có ai đánh giá; cần external watchdog khác cho failure domain nghiêm trọng.
- Chỉ số `up=0` vẫn cần alert riêng khi target được scrape nhưng thất bại:

```promql
up{job="prometheus-main"} == 0
```

**Missing và down phải là hai điều kiện riêng**: một target vắng khỏi discovery không tự thành `up=0`.

## 56. Rollout dashboard meta-monitoring: thứ tự an toàn

Không triển khai một dashboard 50 panels cùng lúc rồi lập tức page theo tất cả thresholds mới. Chọn quy trình từng bước:

```mermaid
flowchart TD
    A["Inventory stack, identities, SLA/SLO"] --> B["Chuẩn hóa metric contract"]
    B --> C["External probe + expected inventory"]
    C --> D["Grafana top row với No Data rõ"]
    D --> E["Collection / TSDB / rules panels"]
    E --> F["Delivery: remote + Alertmanager"]
    F --> G["Test missing/down/stale/data gaps"]
    G --> H{"Có false-green / false-page?"}
    H -->|Có| I["Sửa query/thresholds và thử lại"]
    H -->|Không| J["Canary, GitOps và bàn giao on-call"]
```

### Trước rollout

1. Ghi Prometheus, Operator, Grafana, Alertmanager, Collector versions và topology hiện tại.
2. Ghi owner, on-call, retention, scrape interval, evaluation interval, expected targets và Alertmanager routes.
3. Lấy inventory các self-metrics **từ nguồn thực**; loại khỏi thiết kế những queries dựa trên metric không tồn tại.
4. Ghi data source, external labels, HA replica identity và remote backend differences.
5. Định nghĩa **ngưỡng + khoảng thời gian + behavior No Data** cho từng SLI.
6. Provision dashboard qua source-of-truth, đọc review của team sở hữu.

### Trong canary

1. Chạy health dashboard ở staging/cluster nhỏ trước.
2. So trạng thái top-level với `/targets`, `/rules`, Alertmanager UI và logs.
3. Thực hiện positive/negative tests cho một instance/metric **lab**, không tự làm chết production.
4. Xác minh một biến `All` không gây query fanout quá lớn.
5. Kiểm memory/query cost phát sinh do dashboard refresh.
6. Ghi runbook links và owner escalation.

### Sau rollout

Theo dõi trong nhiều chu kỳ scrape/rule evaluation, qua ít nhất một lần deploy có kiểm soát. Dashboard chỉ được nghiệm thu khi **vừa phát hiện lỗi giả lập, vừa không tạo false-positive nghiêm trọng khi hệ thống bình thường**.

## 57. Lab A — Lập inventory và panel health cho ba Prometheus instances

**Môi trường lab giả định:**

```text
prometheus-0 (cluster=lab-a, replica=0) :9090
prometheus-1 (cluster=lab-a, replica=1) :9090
prometheus-2 (cluster=lab-b, replica=0) :9090

Expected instances từ controller độc lập: 3
```

### Bước 1 — Query hiện diện

```promql
up{job="prometheus"}

count by (cluster) (up{job="prometheus"})
```

### Bước 2 — Tạo independent inventory (minh họa)

```text
monitoring_expected_target{cluster="lab-a",job="prometheus",instance="prometheus-0:9090"} 1
monitoring_expected_target{cluster="lab-a",job="prometheus",instance="prometheus-1:9090"} 1
monitoring_expected_target{cluster="lab-b",job="prometheus",instance="prometheus-2:9090"} 1
```

### Bước 3 — Tìm những identities vắng khỏi query

```promql
monitoring_expected_target
  unless on (cluster, job, instance) up
```

### Nghiệm thu

- Khi cả ba `up` series hiện diện, missing list rỗng.
- Nếu `prometheus-1` không còn được discovery, missing list chứa đúng instance 1.
- Nếu `prometheus-1` vẫn được scrape nhưng `up=0`, **missing list rỗng** và down panel sẽ có instance 1.
- Nếu inventory generator chết, phải có monitor **inventory freshness**; nếu không, danh sách expected cũ có thể stale rồi biến mất.

**Câu hỏi:** có thể lấy expected count bằng `count(up)`? **Không**, vì mục đích inventory là phát hiện những targets mất khỏi `up`.

## 58. Lab B — Một target down, một target mất discovery

**Kịch bản:** ban đầu có 4 targets của `job="checkout"`, tất cả `up=1`.

| Target | Tình huống mới | Series `up` |
| --- | --- | --- |
| checkout-1 | Healthy | 1 |
| checkout-2 | HTTP 500/timeout | 0 |
| checkout-3 | Không còn được SD phát hiện | Không hiện ở instant vector |
| checkout-4 | Healthy | 1 |

### Tính ngây thơ

```promql
100 * avg(up{job="checkout"})
```

Nó thấy **2/3 = 66,7%** trong 3 discovered targets, không phải tỷ lệ trên 4 expected instances.

### Tính đúng theo contract

Expected = 4, available scrape = 2, một target down, một target missing.

```text
Discovered coverage = 3/4 = 75%
Scrape success among discovered = 2/3 ≈ 66,7%
End-to-end expected scrape availability = 2/4 = 50%
```

Ba con số khác nhau và **cùng cần nhìn**. Khi query `avg(up)` về 100% do mọi target down biến mất khỏi SD, independent inventory vẫn báo thiếu.

### Đáp án chính

Không dùng một panel success percentage để thay cả discovery completeness và scrape quality. Chọn panel theo **đúng mẫu số**.

## 59. Lab C — Tạo panel No Data thay vì gán thành Zero

Giả sử cần giám sát recording metric `job:http_requests:rate5m{job="checkout"}`.

### Trường hợp 1 — Metric có giá trị 0

```text
Timestamp hiện tại: 10:00
Value: 0 requests/s
Source scrape: Healthy
Expected: checkout đang không có traffic
```

Đây là **zero hợp lệ** nếu business expectations cho phép.

### Trường hợp 2 — Metric không có series

```text
Query response: empty vector
Lý do có thể: rule không evaluate, service mất, labels đổi, no traffic + missing instrumentation
```

Không chuyển trường hợp 2 thành zero bằng:

```promql
# Không dùng mù quáng cho alert quan trọng.
job:http_requests:rate5m or vector(0)
```

`or vector(0)` chỉ tạo một series không có labels khi left rỗng, và có thể **giấu lỗi mất data**; không đảm bảo zero per-job/per-instance.

### Cách làm

1. Panel giá trị metric hiển thị No Data rõ.
2. Panel kiểm **presence** với `absent(job:http_requests:rate5m{job="checkout"})` cho một job biết trước.
3. Panel inventory theo expected service list.
4. Alert evaluator độc lập khi Prometheus/source mất.

**Yêu cầu nghiệm thu:** tháo nguồn metric lab theo cách đã phê duyệt thì panel phải chuyển sang **Unknown/Missing**, không xanh.

## 60. Lab D — Tuổi sample vs tuổi sự kiện nghiệp vụ

Ứng dụng expose hai metrics:

```text
app_heartbeat{service="payments"} 1
app_last_processed_event_timestamp_seconds{service="payments"} 1790000000
```

### Query

```promql
time() - timestamp(app_heartbeat{service="payments"})

time() - app_last_processed_event_timestamp_seconds{
  service="payments"
}
```

### Tình huống giả định

Prometheus scrape mới mỗi 15s, nhưng lần cuối ứng dụng xử lý dữ liệu cách 1 giờ:

- Sample freshness của `app_heartbeat` khoảng 0–15s.
- Event age của `app_last_processed_event_timestamp_seconds` khoảng 3600s.

**Kết luận:** pipeline metrics đang mới, nhưng business processing có thể bị kẹt. Không dùng `time()-timestamp(metric)` thay luôn `time()-metric_value` khi giá trị metric chính là Unix timestamp của sự kiện.

### Trường hợp mất metric

Nếu heartbeat biến mất khỏi instant vector, age query rỗng. Cần expected series presence/inventory check độc lập; không gán tuổi = 0s.

## 61. Lab E — Rule group chậm so với evaluation interval

Giả sử:

```text
group A: interval 30s, last duration 12s
group B: interval 30s, last duration 28s
group C: interval 60s, last duration 8s
```

### Tính tỷ lệ

```text
group A = 12/30 = 40%
group B = 28/30 ≈ 93,3%
group C =  8/60 ≈ 13,3%
```

### Panel

```promql
100 *
prometheus_rule_group_last_duration_seconds
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)
```

**Group B cần ưu tiên điều tra** dù chưa báo lỗi. Nếu duration vượt 30s, evaluation kế tiếp có thể bị skipped; xem `prometheus_rule_group_iterations_missed_total`.

### Câu hỏi

Có thể dùng `sum(group last durations) / sum(intervals)` để đánh giá toàn bộ groups? **Không** nếu chúng chạy theo thời gian và lịch riêng. Cần xem distribution và top offending groups.

### Hướng tối ưu

Inspect rule expressions, input cardinality, query lookback/ranges, regex matcher và recording dependencies. Không chỉ tăng evaluation interval khiến detection chậm hơn.

## 62. Lab F — Remote Write queue backlog và visibility

Giả sử hai remote destinations:

| Destination | Pending samples | Last sent sample age | Remote query canary age |
| --- | ---: | ---: | ---: |
| long-term | 2.000 | 30s | 45s |
| archive | 500.000 | 20m | 25m |

### Câu hỏi

1. Destination nào đang có rủi ro mất data?
2. Có thể kết luận tất cả remote healthy từ `sum(samples_pending)` không?
3. Last-sent age nhỏ có luôn chứng minh data visible không?

### Đáp án

1. **archive**: backlog lớn và last-sent lag 20m.
2. Không, cần split by destination/replica; sum che đường lỗi.
3. Không, backend có thể ACK trước khi data queryable, hoặc có filtering.

### PromQL mẫu

```promql
prometheus_remote_storage_samples_pending

time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Nghiệm thu:** query **trên backend remote** canary metric thay vì chỉ xem sender `sent` counters.

## 63. Lab G — Alert delivery: bốn tình huống khác nhau

Một synthetic alert của môi trường lab có thể được thiết kế đi qua:

```text
Prometheus rule
    -> Alertmanager API
    -> Route/group/inhibit/silence
    -> Webhook test receiver
    -> Acknowledgment event
```

### Phân biệt

| Tình huống | `ALERTS` | Alertmanager có nhận | Ack receiver |
| --- | --- | --- | --- |
| Rule không đánh giá | Không / missing | Không | Không |
| Rule firing, đường HTTP đến AM lỗi | Firing | Không | Không |
| AM nhận nhưng bị silence có chủ đích | Firing | Có | Không (expected nếu silence) |
| AM gửi thành công và receiver ack | Firing | Có | Có |

**Không làm mọi trường hợp “Ack không có” thành page**: silence/maintenance là một trạng thái hợp lệ nhưng cần annotate và có owner.

### Quy trình lab

1. Tạo một alert canary có route tới receiver thử được phép.
2. Đảm bảo không gọi on-call thật.
3. Kiểm `ALERTS`, AM API/status và receiver ack.
4. Dùng synthetic missing ack để kiểm watchdog **độc lập** báo fail.
5. Ghi delay từ firing đến ack; đó là dữ liệu cho SLO delivery, không phải chỉ count.

## 64. Lab H — Drill khôi phục khi Prometheus chính mất hoàn toàn

**Chỉ thực hiện trong sandbox/staging** với một Prometheus test riêng và một independent monitor. Không ngừng Prometheus production để kiểm bài học.

### Trước giả lập

- Ghi `prometheus-main` instance identity và external labels.
- Đảm bảo independent monitor vẫn scrape/probe được route chính.
- Có một notification route thử độc lập.
- Xác định expected targets/metric series và threshold delay.
- Ghi dashboard “healthy” lúc bắt đầu.

### Trong giả lập

Với phương án mô phỏng lỗi network/process **đã được phê duyệt trong lab**, theo dõi:

1. Independent `up{job="prometheus-main"}` chuyển 0 hoặc mất series.
2. Probe `/-/ready` fail.
3. Grafana datasource query báo error/No Data.
4. Local Prometheus không còn gửi rules/alerts; independent monitor page qua route riêng.
5. Alertmanager test receiver nhận synthetic monitor alert khi timeout vượt threshold.

### Sau phục hồi

1. Prometheus server Ready; WAL replay xong và targets scrape mới.
2. Đối chiếu gaps và series coverage từ outage window.
3. Các recording rules bắt đầu xuất samples, alert delivery hồi phục.
4. Query từ Grafana trở lại, nhưng dashboard lịch sử có thể còn **gaps thật**.
5. Ghi RTO/RPO, nguyên nhân và cải tiến; không “nối đường” qua gaps để làm đẹp.

**Điểm nghiệm thu:** watchdog tiếp tục hoạt động khi cả Prometheus chính và Grafana không có data, không tạo circular dependency.

## 65. Runbook A — Dashboard toàn bộ No Data hoặc Grafana trả 502

**Triệu chứng:** nhiều panels đồng loạt trống, banner datasource error hoặc Grafana login không tải.

### Chẩn đoán theo ba điểm

1. **Grafana frontend** có trả expected HTTP/TLS response từ external probe không?
2. **Grafana datasource proxy** có kết nối/ủy quyền query được không?
3. **Prometheus API** có trả lời một query read-only đơn giản từ đường nội bộ được phép không?

```bash
# Chỉ trên lab hoặc endpoint được cấp quyền, không ghi tokens vào logs.
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
```

### Diễn giải

| Dấu hiệu | Khả năng | Bước kế |
| --- | --- | --- |
| Grafana UI fail, Prometheus API healthy | Grafana/Ingress/TLS | Grafana logs, gateway, restart/OOM |
| Grafana UI OK, datasource HTTP 401/403 | Token/RBAC/tenant | Datasource credentials/ACL |
| Grafana UI OK, datasource 502/504 | Network/proxy/upstream | Service DNS, Pods, endpoints |
| Prometheus `/-/ready` fail | Process/TSDB startup | WAL replay, disk, memory |
| Prometheus vector(1) OK, metric panel rỗng | Metric selector/SD/labels/rules | Xem `/targets`, `/rules` |

**Không value-map toàn bộ query errors thành 0**: đó là “Unknown”, không phải không có incidents.

## 66. Runbook B — `up` cao nhưng một cluster/service đã biến mất

**Triệu chứng:** overall scrape success 99–100%, đội ứng dụng phản hồi service mất metrics.

### Quy trình

1. Lấy expected target/cluster/service inventory **ngoài `up`**.
2. Kiểm actual targets/series theo `cluster,job,instance` từ Prometheus.
3. Query `monitoring_expected_target unless on(...) up` với stable identity.
4. Kiểm API service discovery errors và `/service-discovery`/`/targets`.
5. So Pod/Service labels, namespace selectors, annotations, port names, target relabel rules.
6. Kiểm Kubernetes API list/watch 401/403 và network egress/DNS.
7. Với Federation/global, lặp lại ở **leaf → regional → global** để khoanh nơi mất.
8. Sau khắc phục, query lại metric family thiết yếu, không chỉ `up=1`.

### Bẫy

Nếu inventory được sinh từ cùng Prometheus đang lỗi, cả expected và actual có thể cùng mất → dashboard vẫn “green”. Đưa inventory/expected cluster list ra failure domain khác hoặc đối chiếu controller/API đáng tin cậy.

## 67. Runbook C — Samples còn nhưng freshness vượt ngưỡng

**Triệu chứng:** `up=1`, Grafana có data, nhưng panel `time()-timestamp(metric)` tăng hoặc canary heartbeat stale.

### Phân lớp

1. **Scrape source:** last scrape success timestamp/duration; exporter có trả sample mới không?
2. **Timestamp:** exporter có cung cấp explicit timestamps cũ không? `honor_timestamps` có thay đổi không?
3. **Application value:** metric là gauge của business event timestamp hay chỉ sample timestamp?
4. **Rule output:** recording group có evaluate, input có series và output có samples mới?
5. **Federation:** tầng parent có scrape thưa, restamp hoặc missing source không?
6. **Remote write:** queue lag và receiver query visibility age có tăng không?
7. **Grafana:** query time range, step, caching và refresh interval có đúng không?

**Không tăng query lookback để “mang sample cũ trở lại”** rồi coi là khỏe. Nó có thể kéo dài thời gian dữ liệu cũ trông hiện diện. Hiển thị banner stale và sửa nguồn.

## 68. Runbook D — Ingestion/scrape rate giảm bất thường

**Triệu chứng:** `rate(prometheus_tsdb_head_samples_appended_total[5m])` giảm 80%, nhưng Prometheus process vẫn Ready.

### Thứ tự kiểm

1. Inventory target counts: expected vs discovered.
2. `up` down list và scrape error reasons.
3. Samples scraped vs after metric relabel để phát hiện filter.
4. Service discovery changes/deploy events.
5. Exporter instrumentation changes (metric rename/removal).
6. Scrape interval/relabel/sample limit/target limit config change.
7. CPU/network constraints, scrape timeout và process restarts.
8. Nếu ingest từ OTLP/Agent, Collector accepted/sent/failed points và receiver errors.

### Phân biệt tải thực giảm

Một service tạm scale từ 100 Pods xuống 10 Pods theo lịch có thể làm samples/s giảm hợp lệ. Dashboard cần expected inventory/maintenance annotations để tránh false-positive và không bỏ qua giảm bất thường.

## 69. Runbook E — TSDB cardinality và memory tăng nhanh

**Triệu chứng:** active head series tăng gấp đôi, RSS tăng, query chậm, Pod OOM.

### Khoanh nguồn

1. So thời điểm metrics mới/Operator config changes/SDK deploys.
2. Đo `prometheus_tsdb_head_series` và created/removed series/s.
3. Xem top metric names/label pairs bằng TSDB status API có quyền và version phù hợp.
4. Tìm `request_id`, raw URL path, IP/tenant/pod UID, histogram bucket explosion.
5. Kiểm `scrape_samples_post_metric_relabeling` và sample rate theo job.
6. Kiểm recording rules tạo thêm high-cardinality outputs.
7. Nếu OTLP, xem `promote_all_resource_attributes` và dynamic resource labels.
8. So RSS, filesystem WAL/head và query concurrency.

### Xử lý

Sửa instrumentation/allowlist label contract, giảm không cần thiết trước khi chỉ tăng memory. Nếu dùng metric relabel để drop, hiểu rằng body vẫn được tải qua network và metrics cần cho SLI không được drop mù quáng.

**Không xóa TSDB/WAL trên live server để giảm memory tức thì**. Có thể làm mất dữ liệu và phá phục hồi.

## 70. Runbook F — Disk gần đầy, TSDB compaction hoặc WAL lỗi

**Triệu chứng:** PVC usage cao, logs `no space left on device` hoặc compaction failures.

### Checklist

1. Kiểm filesystem free trên **đúng PVC**; panel kubelet metrics có hoạt động không?
2. Phân rã blocks, WAL, head chunks và local snapshots.
3. Kiểm retention time/size, growth trend và compaction schedules.
4. So active series/churn/samples appended sau deploy.
5. Kiểm source of truth của `--storage.tsdb.path` và volume mount.
6. Đánh giá online/offline PVC expansion theo CSI/Operator workflow.
7. Kiểm availability của HA replica/remote backend trước thao tác thay đổi.
8. Sau xử lý, query historical range và đo compaction errors/WAL replay.

**Không xóa các thư mục WAL hoặc block files thủ công khi Prometheus đang chạy.** Retention cleanup cần thời gian và có temporary amplification; giảm retention một mình không bảo đảm giải phóng disk ngay.

## 71. Runbook G — Rule groups chậm hoặc missed evaluations

**Triệu chứng:** `prometheus_rule_group_last_duration_seconds` gần interval, missing recording points, alerts đến chậm.

### Thứ tự điều tra

1. Xem bảng top groups theo duration/interval và labels.
2. Kiểm missed iterations/failures counters; so thời điểm với query spikes.
3. Mở `/rules`/`/api/v1/rules` để xem group evaluations/health.
4. Inspect PromQL của offending rule; lookback/window/joins/cardinality có quá lớn?
5. Kiểm TSDB head series, CPU/RAM/disk IO và query concurrency.
6. Nếu rule dùng remote query backend, kiểm remote latency/cache.
7. Cân nhắc pre-aggregation recording tại source và điều chỉnh logic.
8. Kiểm rule output freshness và alert behavior sau sửa.

### Không nên

Chỉ tăng `evaluation_interval` hoặc `for` của alert để không còn missed; cách đó kéo dài thời gian phát hiện outage và có thể che lỗi dữ liệu.

## 72. Runbook H — Alert firing nhưng on-call không nhận notification

**Triệu chứng:** `ALERTS{alertstate="firing"}` tồn tại, người trực không thấy page.

### Kiểm chứng pipeline

1. Rule firing ở **Prometheus nào** và external labels đúng không?
2. `Prometheus → Alertmanager` HTTP/TLS/DNS có errors không?
3. Alertmanager đã nhận alert identity này chưa?
4. Routing tree có match receiver, silence hoặc inhibition theo thiết kế không?
5. Notification counters/failed counters theo integration tăng như thế nào?
6. HA Alertmanager gossip peers khỏe và config đồng nhất không?
7. Receiver external trả code gì và có acknowledgment end-to-end không?
8. Canary test route có thành công không?

### Cạm bẫy

`alertmanager_notifications_total` tăng không có nghĩa user đã đọc page. Cần response/ack policy, tránh spam người thật khi thử nghiệm. Nếu Prometheus/Alertmanager cùng outage, watchdog phải đi qua notification channel độc lập.

## 73. Runbook I — Remote Write backlog tăng hoặc global dashboard trễ

**Triệu chứng:** local query có data mới, remote backend/Federation global cho dữ liệu cũ.

### Phân nhánh

**Nếu dùng Remote Write:**

1. Kiểm `samples_pending` và latest-sent timestamp age theo `replica/remote_name`.
2. Kiểm HTTP codes, remote receiver quotas/429, TLS/auth, network egress.
3. Kiểm queue shards desired vs max và memory pressure.
4. Kiểm WAL retention/reader lag và có mất samples lâu ngày không.
5. Query test canary từ remote backend để phân biệt ACK vs visibility.

**Nếu dùng Federation:**

1. Kiểm `up` federation link và `scrape_duration_seconds`.
2. So metric tại leaf, regional, global; labelset và timestamps.
3. Kiểm scrape intervals qua nhiều tầng, `honor_timestamps`, restamping.
4. Kiểm match selectors/recording rules, expected clusters inventory.

**Không tăng retries/queues vô hạn hoặc đổi dashboard step** để che thiếu data; phải tìm nơi sample dừng.

## 74. Runbook J — Dashboard tự giám sát gây query load và No Data

**Triệu chứng:** Grafana meta-dashboard mở ra làm Prometheus query CPU tăng mạnh, HTTP 503/504, nhiều panels rỗng.

### Kiểm tra

1. Query Inspector: panel nào gửi query tốn CPU, step/range quá nhỏ?
2. Có regex `{__name__=~".*"}` hoặc `count by` trên toàn bộ labelsets không?
3. Refresh interval quá nhanh so scrape/evaluation interval?
4. Variables All/regex quá rộng hay multi-value hàng nghìn instances?
5. Có query cố tình join `target_info` nhiều-to-many không?
6. Query duration/engine concurrency và container memory/CPU có spike?
7. Đã có recording rule cho aggregate lặp lại chưa?
8. Có datasource/query gateway rate limit/timeout phù hợp không?
9. Sau tối ưu, so SLO query API và tính chính xác của các panels.

### Giảm tải

Đặt refresh phù hợp, dùng variables scoped, recording rules cho aggregates cần thiết, giới hạn panels ở top row và tách drilldowns. **Không giảm mức giám sát an toàn bằng cách bỏ luôn independent probes/alerts.**

## 75. Bài tập tự đánh giá (30 câu có đáp án)

### Bài 1 — Prometheus tự scrape và có `up=1` thì giám sát đã bền vững?

**Đáp án:** Chưa. Nếu Prometheus chết, nó không tự đánh giá/gửi alert; cần independent watcher, data freshness/completeness và notification E2E.

### Bài 2 — `/-/healthy` và `/-/ready` đo điều gì?

**Đáp án:** Process/web health và readiness tương ứng; không chứng minh targets scrape đầy đủ, recording rules đúng hoặc alerts đến on-call.

### Bài 3 — Có 10 targets expected, chỉ 1 discovered và `up=1`. `avg(up)` bằng mấy?

**Đáp án:** **100% trong tập discovered** (1/1). Coverage expected chỉ **10%** (1/10). Muốn phát hiện 9 targets mất cần inventory độc lập.

### Bài 4 — `up=0` và series `up` biến mất khác nhau?

**Đáp án:** `up=0` cho target được scrape nhưng thất bại; series biến mất có thể do SD mất, stale marker, metric filtering hoặc query/label change. Phải dùng expected inventory để so.

### Bài 5 — `absent(metric)` có báo mỗi instance thiếu khi instance khác còn metric?

**Đáp án:** Không. `absent(metric)` trả series khi **toàn bộ selector trống**, không phát hiện các phần tử cụ thể vắng trong một group nếu không có identity inventory.

### Bài 6 — `time()-timestamp(up)` thấp chứng minh app đang xử lý events mới?

**Đáp án:** Không. Nó đo tuổi sample scrape, không đo tuổi sự kiện nghiệp vụ. Với app event-time gauge dùng `time()-app_last_processed_event_timestamp_seconds`.

### Bài 7 — Metric có value 0 và metric No Data có giống nhau?

**Đáp án:** Không. 0 có thể là số đo hợp lệ; No Data là thiếu observation. Không dùng `or vector(0)` mù quáng để làm dashboard xanh.

### Bài 8 — Vì sao Grafana refresh 5s không làm scrape 5s?

**Đáp án:** Dashboard refresh chỉ gửi query thêm, không đổi Prometheus `scrape_interval` hoặc recording rule interval, có thể làm tốn query CPU.

### Bài 9 — `$__rate_interval` dùng ở đâu?

**Đáp án:** Trong Grafana Prometheus panels cho `rate/increase`; **không** dùng biến Grafana trong recording/alerting rules. Rules cần range cố định.

### Bài 10 — Multi-select job variable dùng `=` hay `=~`?

**Đáp án:** Dùng `=~"$job"` vì Grafana biến các selections thành regex; cần kiểm injection/permissions theo data source.

### Bài 11 — Tốc độ `prometheus_tsdb_head_samples_appended_total` đếm gì?

**Đáp án:** TSDB samples appended per second; không phải số HTTP requests business hoặc số target scrape.

### Bài 12 — `prometheus_tsdb_head_series` tăng cùng memory cho biết gì?

**Đáp án:** Có thể tăng active cardinality/label churn. So series created/removed, sample rate, label changes và deploys; không mặc định đó là data loss.

### Bài 13 — Vì sao không cộng WAL/head/blocks metrics rồi coi bằng dung lượng PVC?

**Đáp án:** PVC usage còn metadata, compaction temporary, local snapshots, filesystem overhead; metrics thành phần có thể overlap theo version. Dùng volume stats thực.

### Bài 14 — `prometheus_config_last_reload_successful=1` và last reload từ 30 ngày trước là lỗi?

**Đáp án:** Không mặc định. Nếu không có config changes, 30 ngày có thể bình thường. So desired release/config hash với runtime.

### Bài 15 — Rule evaluation duration=29s, interval=30s, có nguy cơ không?

**Đáp án:** Có, tỷ lệ 96,7% và rất ít headroom; theo dõi missed iterations/slow queries. Không chỉ tăng interval để che.

### Bài 16 — Rule group không lỗi nhưng recording metric biến mất?

**Đáp án:** Có thể xảy ra nếu expression trả **empty vector** do upstream thiếu series. Kiểm recording output freshness, expected inventory, rule status và inputs.

### Bài 17 — `ALERTS{alertstate="firing"}` có nghĩa đã page on-call?

**Đáp án:** Không. Nó chỉ chỉ ra alert firing trong Prometheus; cần kiểm Prometheus → Alertmanager → route/integration → receiver acknowledgment.

### Bài 18 — Alertmanager `notifications_total` tăng là delivery SLO đã đạt?

**Đáp án:** Chưa chắc. Nó phản ánh notification attempts/shipments theo instrumentation, không đảm bảo nhận/đọc cuối cùng; cần synthetic ack.

### Bài 19 — Alertmanager HA HTTP khỏe nhưng cluster partition?

**Đáp án:** Có thể. Cần theo dõi `alertmanager_cluster_members`/failed peers/gossip, silences/configs; API 9093 khỏe không bảo đảm gossip 9094 khỏe.

### Bài 20 — Remote write `samples_pending=0` chứng minh data ở remote đúng và đủ?

**Đáp án:** Không. Queue có thể không hoạt động, metric missing, data filtered hoặc receiver ACK trước khi queryable. Kiểm latest sent timestamp và query canary trên remote.

### Bài 21 — Sender highest-sent age và remote visibility age khác nhau?

**Đáp án:** Có. Timestamp gửi thành công phản ánh sender progress; remote backend có thể có ingestion/index/query/cache lag riêng.

### Bài 22 — Mỗi Prometheus HA replica đều có 100.000 active series. `sum(head_series)` là 200.000; đó có phải unique logical series?

**Đáp án:** Không. Đó là footprint hai TSDB copies, không phải distinct logical series sau dedup.

### Bài 23 — Federation 15s→60s→120s có tái tạo samples 15s ở global?

**Đáp án:** Không. `/federate` lấy instant vector mỗi lần parent scrape, không copy raw history; có thể mất spikes/counter reset details.

### Bài 24 — Dashboard vẫn xanh vì metric `up` không có series?

**Đáp án:** Có thể nếu panel map No Data thành 0/healthy. Phải dùng state Unknown/Missing và external watchdog/inventory.

### Bài 25 — Một Collector reports accepted=100k, sent=80k. Có ngay 20k samples mất?

**Đáp án:** Chưa đủ cơ sở; batching/queue/filter/temporality có thể làm chênh tại thời điểm đo. Xem window dài, queue growth, retries/drops và remote query.

### Bài 26 — Grafana UI mở được nhưng datasource query 403; sửa Prometheus CPU?

**Đáp án:** Không. HTTP 403 thường là auth/authorization layer; kiểm Grafana datasource credentials, reverse proxy/tenant ACL.

### Bài 27 — Rule `absent(up{job="prometheus"})` đặt ngay ở chính Prometheus có đảm bảo page khi process chết?

**Đáp án:** Không. Khi process chết không có evaluator. Đặt availability alert ở independent monitoring stack/on-call route.

### Bài 28 — Có nên tạo 40 panels query tất cả series mỗi 5s?

**Đáp án:** Không. Nó tạo query cost lớn, có thể gây tự DoS. Dùng trọng tâm + drilldown, refresh theo scrape interval, recording rules và query limits.

### Bài 29 — Một probe `/-/ready` thành công nhưng metrics app stale 1 giờ. Đánh giá sức khỏe?

**Đáp án:** Monitoring process có thể Ready nhưng **data freshness không đạt**. Dashboard phải Degraded/Unknown theo SLO, không Healthy.

### Bài 30 — Nghiệm thu dashboard meta-monitoring phải chứng minh gì?

**Đáp án:** Đo được availability **và** freshness/completeness; phân biệt missing/down/zero; drilldown được scrape/TSDB/rules/remote/Alertmanager; phát hiện lỗi khi Prometheus/Grafana chết bằng độc lập; false positives và query overhead ở mức chấp nhận được.

## 76. Checklist nghiệm thu dashboard sức khỏe cho hệ thống giám sát

### Kiến trúc và trách nhiệm

1. Đã mô tả chính xác topology Prometheus/Agent/Collector/Alertmanager/Grafana/remote backend?
2. Đã biết dashboard dùng datasource nào ở từng môi trường?
3. Có một independent watchdog cho outage của Prometheus chính?
4. Independent watchdog có notification path không chung failure domain critical?
5. Có chủ sở hữu/on-call/runbook cho từng nhóm health panels?
6. SLO availability của query API được định nghĩa rõ theo synthetic checks?
7. SLO freshness có định nghĩa sample age vs event age đúng?
8. SLO completeness có mẫu số expected inventory độc lập?
9. SLO alert delivery có test end-to-end, không chỉ Alertmanager HTTP API?
10. Có chính sách Maintenance/Unknown/Degraded/Unavailable rõ ràng?

### Labels, variables và interval

11. `cluster`, `replica`, `job`, `instance` có ý nghĩa nhất quán qua data sources?
12. Có tránh sum/avg làm trộn hai HA replicas khi debug?
13. Variables multi-value/All dùng `=~` thay `=` khi cần?
14. Có tránh ép filter `cluster` lên metrics vốn không có label này?
15. Có chuẩn hóa data source/query permissions theo tenant?
16. Grafana datasource scrape interval/Min step đúng với config Prometheus?
17. Các panel `rate/increase` dùng `$__rate_interval` phù hợp?
18. Recording/alerting rules dùng range cố định, không dùng biến Grafana?
19. Panel refresh không quá nhanh so scrape/evaluation interval nếu không cần?
20. Time range/query step có phù hợp data resolution và retention?

### Target discovery, scrape và missing

21. Có bảng expected vs discovered targets per cluster/job?
22. `up=0` được phân biệt với một `up` series biến mất?
23. Có state Unknown cho mất toàn bộ source/inventory?
24. Có kiểm `absent` chỉ phát hiện selector trống, không tự biết từng missing member?
25. Có panel target scrape error table với label identity và link `/targets`?
26. Có panel scrape duration vs timeout và p95 trên range thời gian?
27. Có panel samples scraped trước/sau metric relabel?
28. Có theo dõi service discovery refresh/list-watch errors?
29. Có phân biệt success among discovered với expected coverage?
30. Critical service targets không bị che bởi average success rate của fleet lớn?
31. Có kiểm expected SLI metric family presence, không chỉ target `up`?
32. Có thể truy root cause từ service mất data đến labels/SD/relabel/port?

### Freshness và data correctness

33. Panel `time()-timestamp(metric)` hiển thị tuổi sample và trường hợp series missing?
34. Với business event timestamp gauge, dùng `time()-metric_value` khi phù hợp?
35. Không auto-convert No Data thành 0/Healthy bằng `or vector(0)` mù quáng?
36. Có annotation deploy/config/restart thay đổi labels/scrape resolution?
37. Có nhận diện staleness/lookback và gaps khi target biến mất?
38. Có canary metric test đưa sample qua full collection/query path?
39. Với Federation, có freshness/completeness theo leaf → regional → global?
40. Với Remote Write, có phân biệt sender progress và remote visibility?

### Prometheus core/TSDB và query

41. Có panel samples appended/s và capacity baseline theo cluster?
42. Có panel active series và series created/removed rate?
43. Có panel RSS/container memory và OOM/restart events?
44. Có panel WAL/head/blocks cùng filesystem/PVC free thực?
45. Có disk growth/headroom/runbook resize/retention policy?
46. Có monitor TSDB compaction/WAL errors theo metrics và logs thực?
47. Có kiểm health process startup/WAL replay/`/-/ready`, không chỉ Pod Ready?
48. Có panel Prometheus query HTTP 4xx/5xx/p95 từ đúng route/labels?
49. Có synthetic PromQL API query độc lập với Grafana?
50. Có giới hạn query concurrency, expensive regex và datasource load?

### Rules và alert delivery

51. Có panel config reload success và desired-vs-runtime config version?
52. Có panel rule evaluation failures và missed iterations?
53. Có panel group last duration/interval và top expensive groups?
54. Có panel rule group last evaluation time và expected groups inventory?
55. Recording rule outputs có được kiểm freshness/presence độc lập?
56. Có phân biệt `ALERTS` firing với Alertmanager notification delivery?
57. Có monitor Alertmanager notifications failed, invalid alerts, route/silences?
58. Khi dùng Alertmanager HA, có peer count/failed peers/gossip health?
59. Có synthetic alert delivery canary và receiver acknowledgment?
60. Alertmanager/Prometheus chết cùng lúc vẫn có external page path?

### Remote, Grafana và rollout

61. Có theo dõi remote write samples pending, shards và last-sent age theo destination?
62. Có query remote backend canary để đo visibility lag?
63. Có monitor Collector/Agent accepted/sent/failed và queue nếu dùng OTel?
64. Có phân biệt Grafana UI HTTP 200 với datasource query healthy?
65. Có source-of-truth/provisioning, dashboard UID và owner?
66. Panel labels/thresholds có link tới runbooks và drilldowns theo target không?
67. Đã chạy các lab test missing/down/stale/alert delivery an toàn trong staging?
68. Đã thử outage giả lập Prometheus/Grafana ở staging và watchdog độc lập vẫn page được?
69. Đã kiểm query load/false positives/No Data trước khi bật alert thresholds production?
70. Chỉ nghiệm thu khi **healthy là có dữ liệu đúng/đủ/mới**, Unknown không bị coi Healthy và lỗi monitoring không thể im lặng?

## 77. Kết luận: chỉ gọi là “khỏe” khi đo được và tin được dữ liệu

Dashboard sức khỏe của hệ thống giám sát không nên chỉ có biểu đồ CPU, RAM, một ô `up` hay thông báo Prometheus Ready. Sự sống còn của nền tảng observability gồm:

1. **Tồn tại:** Prometheus/Grafana/Alertmanager/Collector/query path hoạt động, được watchdog độc lập kiểm tra.
2. **Thu thập:** Expected targets được discovery, scrape thành công, metric families thiết yếu hiện diện.
3. **Chất lượng số liệu:** Samples mới, đúng timestamps/labels, data gaps/No Data được phát hiện chứ không tô xanh.
4. **Xử lý:** TSDB/WAL/compaction, cardinality, rule evaluations và PromQL không quá tải hay bỏ lỡ dữ liệu.
5. **Giao nhận:** Alerts đến receiver/on-call, remote backend truy vấn được dữ liệu kịp thời, Grafana phản ánh đúng trạng thái.

Một mẫu điều hành tốt:

```text
Independent watchdog  --> Health, alert delivery và data trust
         |
         v
TOP ROW: Probe | Freshness | Coverage | Notification
         |
         v
Scrape/Discovery --> TSDB/Rules/Queries --> Remote Write/Alertmanager
         |
         v
Actionable drilldowns + runbooks + SLO/owner
```

**Quy tắc quyết định:** Khi một panel rỗng, hỏi “thiếu nguồn hay không có sự cố?” trước khi cho nó màu xanh. Khi một alert firing, hỏi “đã có delivery acknowledgment chưa?”. Khi Prometheus chết, hỏi “watchdog nào còn sống để báo?”. Khi remote sender báo gửi xong, hỏi “remote query đã nhìn thấy sample mới chưa?”.

Chỉ nghiệm thu dashboard khi đã có **khả năng phát hiện lỗi, định vị nguyên nhân, kiểm chứng end-to-end và không che thiếu dữ liệu**. Các SLO/thresholds phải được đo và hiệu chỉnh theo chính topology và tài nguyên thực tế.

### Tài liệu chính thức và nguồn đối chiếu

- [Prometheus — Monitoring basics and concepts](https://prometheus.io/docs/introduction/overview/)
- [Prometheus — Data model and metric labels](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Querying basics: lookback and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Querying functions: rate, increase, absent, timestamp, quantile_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Recording rules: evaluations, missed iterations and validation](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules and synthetic ALERTS series](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Configuration and self-scrape](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Storage: TSDB, WAL, head chunks, compaction and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write tuning: queues, shards, pending samples](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Management API: healthy and ready](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus — HTTP API: query, rules, targets, TSDB status](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Federation: hierarchy, timestamp and sample density](https://prometheus.io/docs/prometheus/latest/federation/)
- [Prometheus — Security model: Prometheus and exporters](https://prometheus.io/docs/operating/security/)
- [Grafana — Prometheus template variables and rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/)
- [Grafana — Prometheus data source troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Grafana — Meta monitoring for alerting and Alertmanager](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/)
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [OpenTelemetry — Collector observability and configuration](https://opentelemetry.io/docs/collector/configuration/)
- [Kubernetes — Volume monitoring and Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Configure startup, readiness and liveness probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Prometheus Operator — Monitoring Prometheus, runbooks and mixins](https://prometheus-operator.dev/)
- [Prometheus — Official Prometheus mixin alerts and recording rules](https://github.com/prometheus/prometheus/tree/main/documentation/prometheus-mixin)
