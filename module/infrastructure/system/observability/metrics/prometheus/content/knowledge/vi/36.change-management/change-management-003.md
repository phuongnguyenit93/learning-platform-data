# Đánh giá tác động khi đổi tên metric, nhãn hoặc chu kỳ thu thập

## 1. Một thay đổi nhỏ ở exporter có thể làm hỏng cả hệ thống giám sát

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, người học vận hành chuỗi dữ liệu từ instrumentation, metrics dạng chuỗi thời gian, scrape, service discovery, relabeling, PromQL, recording/alerting rules và TSDB đến Grafana, remote storage và xử lý hiệu năng/cardinality. Ở chương **Quản lý thay đổi**, bài này giải quyết một câu hỏi khó hơn việc “cấu hình đúng cú pháp”: **điều gì sẽ xảy ra nếu metric, tên nhãn, giá trị nhãn hoặc nhịp thu thập thay đổi khi hệ thống đã có người dùng, biểu đồ và cảnh báo?**

Giả sử ứng dụng Checkout đang phát:

```text
checkout_http_requests_total{service="checkout",route="/pay",code="500"} 1420
```

Sau một bản nâng cấp SDK, nhóm phát triển đổi thành:

```text
checkout_requests_total{service="checkout",route="/pay",status="500"} 1420
```

Đồng thời team Platform đổi scrape job từ 15 giây lên 60 giây:

```yaml
scrape_interval: 60s
```

Các thay đổi trông giống refactor nhỏ nhưng có thể khiến:

- Dashboard Grafana truy vấn tên metric cũ trả **No data**.
- Alert lỗi 5xx không còn match label `code`, dù traffic lỗi vẫn xảy ra.
- Recording rule không ghi series mới, làm SLO queries và alert downstream trở nên rỗng/stale.
- Một cửa sổ `rate(...[1m])` không đủ hai mẫu khi scrape mỗi 60 giây.
- Historical charts có một **đoạn dữ liệu tên cũ**, một **đoạn tên mới**, không phải một chuỗi được tự động đổi tên.
- Cardinality, ingest rate, TSDB Head, WAL và remote write traffic thay đổi; nếu dual-publish cả hai phiên bản metric, chi phí còn có thể tăng.
- Autoscaler/alert router/runbook hoặc một hệ thống thứ ba vẫn dựa trên label cũ bị ảnh hưởng mà team exporter không biết.

**Trọng tâm của change management:** xem tên metric, bộ nhãn, đơn vị đo và nhịp thu thập là **giao diện dữ liệu (data contract)** có người tiêu thụ, tương thích phiên bản, chi phí và yêu cầu rollback. Đổi tên chỉ an toàn khi đã đánh giá **phạm vi ảnh hưởng, phương án chuyển đổi, kiểm thử và hậu kiểm**.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Giải thích metric name + label set xác định một Prometheus time series như thế nào.
2. Phân biệt **metric rename**, **label-key rename**, **label-value normalization**, **label addition/removal**, **unit/type change** và **scrape interval change**.
3. Đánh giá ảnh hưởng tới PromQL selectors, joins, aggregations, `rate/increase`, `absent`, lookback/staleness và lịch sử TSDB.
4. Lập inventory các consumers: dashboards, variables, recording rules, alerts, SLOs, federation, remote write, API clients và autoscaling.
5. Dự tính thay đổi sample ingestion rate, TSDB storage, cardinality, query cost và các giới hạn per-target.
6. Thiết kế tương thích hai chiều bằng dual-publish, compatibility layer, canary và versioned recording rules **mà không cộng trùng dữ liệu**.
7. Phân biệt việc đổi `scrape_interval` với `evaluation_interval`, `scrape_timeout`, Grafana query step và alert `for`.
8. Viết kiểm thử `promtool`, đối chứng old/new series, kiểm tra alert không bị mất trong giai đoạn chuyển tiếp.
9. Xây rollout/rollback plan có người chịu trách nhiệm, số đo baseline, canary gate và hậu kiểm.
10. Áp dụng quy trình với Prometheus native, Prometheus Operator/ServiceMonitor và OpenTelemetry/Micrometer.

**Giới hạn bài:** các giá trị, nhãn và hệ thống trong ví dụ đều giả định. Lệnh đọc dữ liệu không tự chứng minh một hệ thống thực đã được kiểm thử. Không thay đổi Prometheus production, cấu hình Operator, exporter hay remote storage khi chưa có quyền sở hữu và quy trình phê duyệt.

## 2. Contract của một time series: điều gì thay đổi khi đổi tên hoặc nhãn?

### 2.1. Time series identity không phải tên một biểu đồ

Prometheus coi mỗi time series là **metric name cộng với tập label-key/value**.

Ví dụ ba chuỗi khác nhau:

```text
checkout_requests_total{service="checkout",route="/pay",status="200"}
checkout_requests_total{service="checkout",route="/pay",status="500"}
checkout_requests_total{service="checkout",route="/refund",status="200"}
```

Ngay cả khi tên giống nhau, thay `status` hoặc `route` cũng tạo một series khác. Khi đổi:

```text
checkout_http_requests_total{code="500"}
          ↓ tên metric đổi
checkout_requests_total{code="500"}
```

Prometheus không có cơ chế “liên kết định danh cũ và mới” tự động. Cùng một hiện tượng nghiệp vụ có thể tạo **hai lịch sử series** trong TSDB.

### 2.2. Metric name rename tạo lịch sử độc lập

Mô hình:

```text
Thời gian:  ─────────────┬─────────────────>
                        T_cutover
Old name:   ● ● ● ● ● ●  │ (stale / không còn sample)
New name:               │ ● ● ● ● ● ● ● ●
```

Tại một query instant sau cutover:

```promql
checkout_http_requests_total
```

có thể trả rỗng do series cũ đã stale, còn:

```promql
checkout_requests_total
```

trả series mới. Truy vấn lịch sử theo tên cũ vẫn có thể tìm thấy block cũ **cho đến khi dữ liệu đó hết retention hoặc bị xóa**, nhưng query tên mới không tự đọc quá khứ của tên cũ.

**Không nhầm:** rename một series không giống Counter reset trên **cùng một series**. Hàm `rate()` xử lý Counter reset trong một chuỗi phù hợp, không tự hợp nhất hai metric names.

### 2.3. Label-key rename cũng tạo series mới

```text
Old: checkout_requests_total{service="checkout",code="500"}
New: checkout_requests_total{service="checkout",status="500"}
```

Dù cùng tên metric và cùng giá trị đếm, toàn bộ label set thay đổi. Vì thế:

- `{code="500"}` không còn match.
- `sum by(code)` và `sum by(status)` có shape khác nhau.
- `on(service,code)` của binary vector matching có thể không ghép được với bên mới.
- Series cũ và mới được lưu theo identity khác.
- Alert labels/routing hoặc Grafana variables dựa vào `code` có thể bị ảnh hưởng.

### 2.4. Đổi giá trị nhãn cũng làm split lịch sử

```text
Old: status="HTTP_500"
New: status="500"
```

Nhãn key `status` không đổi, nhưng key-value pair đã khác. Query `status=~"5.."` trước đây không match `HTTP_500`, giờ match `500`; query `status="HTTP_500"` giờ có thể rỗng. Do đó migration nên xem xét **cả tên label và tập giá trị hợp lệ**.

Đặc biệt tránh thay đổi conventions `GET`/`get`, `success`/`ok`, `prod`/`production` mà không chuẩn hóa queries, dashboards và grouping.

### 2.5. Thêm một label không phải luôn “chỉ thêm metadata”

Ví dụ:

```text
Before: checkout_requests_total{service="checkout",instance="a"}
After:  checkout_requests_total{service="checkout",instance="a",tenant="gold"}
```

Prometheus coi chúng là hai chuỗi khác nhau. Nếu label `tenant` có 20 giá trị/instance thì số series có thể tăng tương ứng với số tổ hợp thực tế.

Ngoài dữ liệu TSDB, `sum by(instance)` có thể vẫn ra tổng tương tự, nhưng `sum by(instance,tenant)` hoặc joins với `on(tenant)` thay đổi shape. Không coi việc thêm label là backwards compatible hoàn toàn.

### 2.6. Xóa một label có thể gộp đụng độ danh tính

Giả sử hai Pods:

```text
checkout_requests_total{service="checkout",instance="pod-a"} 100
checkout_requests_total{service="checkout",instance="pod-b"} 250
```

Nếu xóa `instance` khi ingest ở cả hai nguồn:

```text
checkout_requests_total{service="checkout"} ...
checkout_requests_total{service="checkout"} ...
```

chúng có thể trở thành **cùng một output identity**. Nếu đến từ nhiều targets, có nguy cơ duplicate samples/out-of-order hoặc số liệu bị gộp sai. Đừng xóa label định danh chỉ để tiết kiệm series; thay vào đó sử dụng aggregation có chủ đích:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
```

Tính `rate()` **trước khi sum** để counter resets được xử lý theo từng instance.

### 2.7. Unit, type và histogram schema cũng thuộc contract

Không chỉ tên và labels: cùng tên `checkout_request_duration_seconds` nhưng đổi giá trị từ **seconds** sang **milliseconds** mà không đổi tên sẽ khiến biểu đồ và alert sai gấp 1.000 lần.

| Phần contract | Ví dụ | Nếu đổi cần xem |
| --- | --- | --- |
| Metric name | `checkout_requests_total` | Mọi selector và history continuity |
| Metric type | Counter ↔ Gauge | `rate/increase`, reset semantics |
| Unit | milliseconds → seconds | Ngưỡng, trục Grafana, phép đổi đơn vị |
| Label key | `code` → `status` | Selector, aggregation, joins, template |
| Label values | `HTTP_500` → `500` | Regex/allowlist, dashboard variables |
| Bucket boundaries | 0.1/0.5/1s → 0.2/0.8/2s | Quantile accuracy và `le` series |
| Histogram type | Classic → native | Functions/query engine/backend compatibility |
| Scrape interval | 15s → 60s | Samples per window, freshness, rule/alert timeliness |

**Kết luận:** metric name, labels, unit, type và cadence phải có versioned change record và kế hoạch migration.

## 3. Phân loại thay đổi theo mức rủi ro

Một matrix ban đầu:

| Change | Rủi ro kỹ thuật | Trường hợp đặc biệt cần chú ý |
| --- | --- | --- |
| Đổi tên một Gauge dùng riêng nội bộ | Trung bình | Dashboard/rules/history có consumers? |
| Đổi tên Counter đang dùng cho SLO | **Cao** | Rate queries, recording rules, alert windows |
| Đổi `status` → `code` | **Cao** | Selector, `sum by`, vector matching, alert routing |
| Thêm label low-cardinality ổn định | Trung bình | Split series identity và output label shape |
| Thêm `request_id` hoặc raw URL | **Rất cao** | Cardinality/TSDB/chi phí và privacy |
| Xóa `instance`, `cluster` | **Rất cao** | Collisions, HA/remote write/dedup, missing identity |
| Đổi numeric unit mà giữ metric name | **Rất cao** | Silent wrong values, thresholds/financial impact |
| Đổi scrape 15s → 30s | Trung bình–cao | Độ phân giải/rate windows/alert lag |
| Đổi scrape 15s → 60s cho SLO-critical job | **Cao** | `rate[1m]`, lookback, `for`, dashboards |
| Đổi evaluation interval 30s → 2m | **Cao** | Alert pending/firing latency, missed iterations |
| Đổi label ở target relabeling | **Cao** | `job/instance` identity, discovery/drop/authorization |
| Thêm dual-publish quá lâu | **Cao** | Đếm trùng, sample_limit, TSDB/remote-write chi phí |

Mức độ chỉ là **heuristic**; phải điều chỉnh theo độ ưu tiên SLO, số consumer, hậu quả nếu alert im lặng, khả năng rollback và size thực tế của dataset.

### 3.1. Câu hỏi phân loại bắt buộc

1. Đây là **rename không đổi ý nghĩa**, hay là **semantic change** (unit/type/buckets/label values) được giấu dưới tên cũ?
2. Ai phát dữ liệu? App instrumentation, Node/JMX exporter, OTel Collector, relabeling, federation hay recording rule?
3. Có bao nhiêu target/instance và label combinations?
4. Thay đổi có khiến **hai schema cùng tồn tại** trong một rollout canary không?
5. Phần nào không thể rollback đơn giản vì dữ liệu quá khứ đã lưu theo identity khác?
6. Consumer nào có thể không do nhóm exporter sở hữu?
7. Nếu metrics mất 15 phút, cảnh báo P0 nào có thể không chạy?
8. Có dải versions cũ/mới hỗ trợ dual schema song song không?

### 3.2. Không tin rằng “PromQL không báo syntax error” là an toàn

```promql
sum by (service) (
  rate(checkout_http_requests_total{code=~"5.."}[5m])
)
```

Expression có thể **hợp lệ cú pháp nhưng trả vector rỗng** sau rename. Điều đó nguy hiểm hơn parser error vì dashboard có thể coi No Data là 0 và alert không firing.

Phải kiểm tra **kết quả dữ liệu thực, shape labels và non-empty expectations**, không chỉ `promtool check rules`.

### 3.3. Change management không đồng nghĩa chỉ sửa exporter

Một thay đổi nhãn có thể xuất phát từ:

- Java Micrometer/Spring Boot version hoặc meter filters.
- OpenTelemetry SDK/Collector transformation/semantic conventions.
- Kubernetes ServiceMonitor/PodMonitor relabeling.
- Prometheus `relabel_configs`/`metric_relabel_configs`.
- Recording rule output `record: ...` hoặc `sum by/without`.
- Remote write receiver, federation source, multi-tenant query backend.

Cùng một rename xuất phát từ các lớp khác nhau có **điểm kiểm soát rollback khác nhau**. Cần xác định ai là **owner của contract cuối cùng được lưu trong TSDB**.

## 4. Lập bản đồ phụ thuộc trước khi sửa một tên metric

Một đổi tên an toàn bắt đầu bằng **consumer inventory** chứ không phải search-and-replace vô điều kiện.

### 4.1. Sơ đồ đường lan truyền

```mermaid
flowchart TD
  SDK["Application SDK / exporter<br/>metric name + labels + unit"] --> SCR["Prometheus scrape<br/>discovery + relabeling + cadence"]
  SCR --> STORE["Local TSDB / WAL"]
  SCR --> REMOTE["Remote write backend"]
  STORE --> RULE["Recording rules / alerting rules"]
  STORE --> DASH["Grafana queries / variables"]
  STORE --> API["Prometheus HTTP API clients"]
  RULE --> SLO["SLO / error budgets / burn rates"]
  RULE --> ALERT["Alertmanager routing / silences"]
  RULE --> DASH
  STORE --> FED["Federation / query gateways"]
  REMOTE --> LONG["Historical reports / long-term queries"]
  API --> AUTO["Autoscaler / CI / runbook / data pipelines"]
```

**Không phải mọi mũi tên đều tồn tại ở mọi deployment.** Mục tiêu của sơ đồ là nhắc các nhóm có nhiều consumers gián tiếp, đặc biệt những nhóm không sửa cùng repository với exporter.

### 4.2. Ma trận consumer bắt buộc

| Consumer | Nơi tìm tham chiếu | Dấu hiệu bị vỡ | Đơn vị chịu trách nhiệm |
| --- | --- | --- | --- |
| Raw dashboard panel | Grafana JSON/provisioning, query editor | No Data, query alias/units sai | Dashboard owner |
| Dashboard variable | Label-values/metric-name query | Dropdown rỗng, default sai | Dashboard owner |
| Recording rule | `rule_files`, `PrometheusRule.spec.groups` | Output series stale/absent | Monitoring owner |
| Alerting rule | Prometheus/Grafana-managed alerts | P0 không firing, pending reset | SRE/Service owner |
| SLO/burn-rate | Numerator/denominator rules | Error budget sai, burn-rate rỗng | Reliability owner |
| Alertmanager | Routing/grouping/inhibit/silence labels | Alert đi sai team, silence mất hiệu lực | On-call platform |
| Ad-hoc PromQL | Saved queries, notebooks, scripts | Selector rỗng hoặc group shape khác | API consumer |
| Federation | `match[]`, federated recording | Downstream metrics biến mất | Federation owner |
| Remote write/query backend | Write relabel, metric indexes, tenant labels | Duplicate series, query mismatch | Backend owner |
| Autoscaling | HPA external metrics/KEDA adapter, custom metric API | Không scale hoặc scale sai | Platform/app owner |
| Instrumentation tests | Unit/integration test fixtures | Test contract không match | SDK owner |
| Runbooks/docs | Commands, screenshots, examples | On-call chẩn đoán sai metric | Documentation owner |
| Reporting/cost allocation | ETL, historical queries | Số liệu lịch sử không nối được | Data owner |

Không có một `promtool` flag nào tự phát hiện tất cả consumers này. Cần kết hợp **code search trên repo được phép, Grafana export/API khi được quyền, rule inventory, owner survey và audit/query logs theo privacy policy**.

### 4.3. Metadata của mỗi metric contract

Một entry:

```yaml
contract_id: checkout-http-requests-v2
owner: checkout-platform
metric_old: checkout_http_requests_total
metric_new: checkout_requests_total
type: counter
unit: requests
labels_old: [service, instance, route, code]
labels_new: [service, instance, route, status]
allowed_status: ["200", "400", "404", "500", "503"]
scrape_old: 15s
scrape_new: 60s
critical_consumers:
  - checkout-5xx-rate-alert
  - checkout-slo-burn-rate
  - checkout-grafana-main
deprecation_owner: checkout-platform
rollback_owner: observability-platform
```

Đây là **mẫu hồ sơ thay đổi**, không phải file cấu hình Prometheus có thể nạp trực tiếp. Các fields cần được quản lý trong change request/architecture registry của tổ chức, không copy vào `prometheus.yml`.

### 4.4. Quét tham chiếu không có nghĩa search text sẽ bắt tất cả

Giả sử source có:

```promql
rate(checkout_http_requests_total[5m])
```

Nhưng một dashboard sinh query từ biến:

```text
$metric_name
```

hay client script gọi API bằng tên lấy từ config bên ngoài. Search literal `checkout_http_requests_total` trong một repo sẽ **không thấy** dynamic consumers ấy.

Cần kiểm tra:

- Danh sách dashboards và folders đang sử dụng datasource.
- Grafana alerting rules và variables, kể cả query variables dựa vào metric/label.
- SLO engines/custom alerts được cấu hình bên ngoài.
- Remote query frontends và các tenant không thuộc nhóm exporter.
- API logs/query audit theo quyền và thời gian lưu phù hợp.
- Autoscaling adapters hoặc consumers do platform khác quản lý.

### 4.5. Điểm đo baseline trước cutover

Ghi ít nhất:

```text
Metric count và series count theo job/namespace
Ingest samples/second và scrape duration
Head series / WAL/remote write throughput
Rule eval errors và missed iterations
SLO numerator/denominator và error ratio
Alert pending/firing states, labels/routing
Dashboard no-data/errors/latency
Scrape interval/timeout effective
Grafana data source scrape interval / Min step
Expected target count và metric last-sample age
```

Các số này cho phép nói “sau migration tăng 42% series” hoặc “P0 alert mất 8 phút” bằng bằng chứng. Không có baseline thì quyết định rollback thường dựa cảm tính.

### 4.6. Xác định mức độ không thể chấp nhận mất tín hiệu

Phân loại:

- **P0 / không chấp nhận gián đoạn:** các alerts về mất traffic, lỗi người dùng, bảo vệ dữ liệu, SLA nghiêm trọng.
- **P1 / cần continuity:** dashboard on-call, SLO burn-rate, capacity/queue metrics.
- **P2 / có thể gián đoạn được thông báo:** research metrics, dashboard ít dùng, debug counters.

Với P0/P1, một biểu thức đổi tên nhưng trả vector rỗng là **failure gate**, không phải thành công vì Prometheus HTTP API trả 200.

## 5. Đổi tên metric: vì sao phải quản lý khoảng chồng lấp và lịch sử?

### 5.1. Mô hình cutover không dual-publish

```text
                 T0                    T1
Old metric:  ● ● ● ● ● ● ● ● ─ stale
New metric:                   ● ● ● ● ● ● ● ●
Dashboard old selector: ██████████ → No data
Dashboard new selector: No data → ███████████
```

Nếu deploy exporter và dashboard cùng một lúc mà không có backward compatibility, có thể xuất hiện “khoảng trống quan sát” trong lúc các Pods rolling update theo tốc độ khác nhau.

### 5.2. Dual-publish cho migration metric name

Ứng dụng hỗ trợ cả tên cũ và mới trong một **giai đoạn giới hạn**:

```text
Old: checkout_http_requests_total{service="checkout",instance="a",code="500"} 1420
New: checkout_requests_total{service="checkout",instance="a",status="500"} 1420
```

Nên dùng **cùng một giá trị đo nguồn** (cùng Counter semantics) khi có thể, không duy trì hai bộ đếm độc lập có cơ chế cập nhật khác nhau. Ví dụ: instrument một lần rồi expose compatibility aliases nếu thư viện hỗ trợ; vẫn cần kiểm tra hệ quả exporter registry và duplicate metric name.

Giai đoạn này giúp:

- Dashboard/rules cũ còn có data.
- Consumers mới có thể chuyển trước khi old schema bị dừng.
- So sánh output cùng một khoảng thời gian.
- Rollback app/dashboard mà không gây ngay No Data.

Nhưng dual-publish **không miễn phí** và không nhất thiết đơn giản khi chuyển type/histogram.

### 5.3. Nguy cơ đếm đôi trong dual-publish

Biểu thức nguy hiểm:

```promql
sum(
  rate(checkout_http_requests_total[5m])
)
+
sum(
  rate(checkout_requests_total[5m])
)
```

Nếu cả hai metric biểu diễn cùng một lượng requests, kết quả ≈ **gấp đôi** ở thời kỳ dual-publish.

Trong query hiện hành, có thể chọn **một phiên bản làm nguồn dữ liệu chính** thay vì cộng cả hai:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
```

và cho dashboards cũ tiếp tục dùng phiên bản cũ đến khi được migrate. Nếu cần một biểu thức compatibility có khả năng lấy old/new theo từng instance, phải kiểm soát **khóa match** như phần 5.4.

### 5.4. Compatibility query ở mức series cho rolling update

Giả sử old và new Counter đều có labels đồng nhất `service,instance,route,status` (sau chuẩn hóa) và không có thêm chiều phân biệt bị mất:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
  or on (service, instance, route, status)
  rate(checkout_http_requests_total[5m])
)
```

Ý tưởng: ưu tiên new rate cho mỗi bộ khóa; chỉ lấy old rate ở những instances/routes/status **chưa có new rate**.

**Ràng buộc quan trọng:**

- Nếu old vẫn dùng `code` và new dùng `status`, hai bên chưa tương thích label shape. Phải normalize trước, không giả vờ match.
- Bộ `on(...)` phải là **khóa duy nhất đúng granularity** trên cả hai bên. Thiếu `cluster/namespace/pod/handler` có thể gom nhầm series; thêm labels chỉ ở một bên có thể làm match fail.
- `rate()` cần đủ samples trong cửa sổ; trong khoảng đầu new metric có thể chưa có hai samples, nên fallback old có thể tiếp tục tới lúc new rate xuất hiện.
- Nếu old và new Counter khác semantics, compatibility sẽ tạo bước nhảy khó giải thích.
- Không để query compatibility vô thời hạn mà không có owner/deprecation date.

**Thứ tự đúng:** `rate()` trên từng raw Counter trước rồi mới `or`/aggregate; không cộng raw counters rồi `rate`, vì counter resets của instances khác nhau có thể bị che.

### 5.5. Compatibility ở mức aggregate có một bẫy quan trọng

Biểu thức:

```promql
sum by (service) (rate(checkout_requests_total[5m]))
or
sum by (service) (rate(checkout_http_requests_total[5m]))
```

tránh cộng trùng ở **mức service output** nếu cả hai có cùng label key, nhưng khi canary chỉ 10% Pods phát new metric, nhánh new có kết quả cho service, khiến nhánh old aggregate bị bỏ. Kết quả có thể **chỉ đại diện 10% traffic**, một undercount nghiêm trọng.

Vì vậy không coi aggregate-level `or` là migration recipe an toàn trong mọi rolling upgrade. Dùng per-identity coalescing với chuẩn hóa labels, hoặc tách rõ thời kỳ old-only/new-only theo rollout gate.

### 5.6. Rename không tự ghi lại dữ liệu lịch sử

Sau khi dừng old metric:

- Raw TSDB blocks cũ vẫn chứa old metric name cho tới retention.
- Remote write backend cũng có thể còn history dưới old identity.
- New name không có dữ liệu trước thời điểm sinh mẫu mới.
- Recording rule mới bắt đầu ghi từ lúc được đánh giá; không mặc định có history.

Để hiển thị lịch sử xuyên cutover, có thể có query/mapping layer, panels chú thích migration hoặc backend hỗ trợ transformation/backfill có kiểm soát. **Không tự sửa các TSDB block files đang hoạt động** để đổi tên metric.

### 5.7. Backfill không phải bước mặc định

Prometheus có công cụ `promtool tsdb create-blocks-from rules` để tạo blocks từ recording rules trong các trường hợp đặc biệt. Tuy nhiên:

- Đây là **hoạt động ghi dữ liệu lịch sử**, có rủi ro overlapping data/duplicate blocks, cần quy trình dừng/merge/backup và version tương thích.
- Backfill không tự đổi nhãn cho mọi raw series theo một phép rename tùy ý.
- Không nên thực hiện trên live data path hoặc remote storage không được owner phê duyệt.
- Có những hạn chế với nhóm rules phụ thuộc nhau, alerts không được backfill như recording rules.

Đối với đa số rename, **dual-publish có thời hạn + update consumers + ghi chú ranh giới lịch sử** là hướng đơn giản và dễ kiểm soát hơn.

### 5.8. Không bỏ quên metric family phụ thuộc

Nếu đổi classic histogram:

```text
checkout_request_duration_seconds_bucket
checkout_request_duration_seconds_sum
checkout_request_duration_seconds_count
```

thì cần chuyển **đủ cả family**. Không rename chỉ `_bucket` rồi giữ `_sum/_count` cũ trong khi dashboard và SLO đang dùng cả ba. Tương tự Summary có `_sum/_count` và quantile samples; native histogram có representation khác và cần version support.

### 5.9. Timeline migration tên metric mẫu

```text
D-14  Inventory / baseline / owner sign-off
D-10  SDK exposes both old and new in staging
D-7   Canary instances dual-publish; compare values and cardinality
D-5   Update recording rules and alerts with compatibility guardrails
D-3   Update Grafana panels, variables, API clients, SLO reports
D-1   Verify all P0/P1 consumers and rollback
D0    Enable new metric broadly, retain old compatibility
D+7   Audit old selector usage and rule health
D+21  Remove old alias only after explicit consumer sign-off
```

Ngày là **mốc minh họa**, không phải thời gian bắt buộc. Một tổ chức có retention 90 ngày/consumers downstream chậm có thể cần thời hạn deprecation khác.

## 6. Đổi nhãn: semantic breaking change, cardinality và vector matching

### 6.1. Phân loại thay đổi nhãn trước khi triển khai

| Loại thay đổi | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| Rename key | `code` → `status` | Selector/aggregation/join/routing cũ fail |
| Rename value | `ERROR` → `error` | Regex, grouping, SLO numerator đổi |
| Thêm key | `tenant`/`region` | Series split, cardinality tăng |
| Bỏ key | Bỏ `instance`/`cluster` | Collision/mất identity, HA dedup sai |
| Đổi cardinality | `route="/orders/{id}"` → raw path | Explosive time series, chi phí/PII |
| Thay label source | `service` do exporter → target relabeling | `honor_labels`, `exported_service`, identity shift |
| Đổi scope | `namespace` chỉ kube namespace → business domain | SLO/queries trộn nhầm các miền |

Một nhãn chứa **ý nghĩa** chứ không chỉ văn bản. Đổi `status` từ raw HTTP code sang nhóm `2xx/5xx` là semantic migration, không thể xem như rename thuần túy.

### 6.2. Rename key cần thống nhất ở các tầng

Trước:

```text
checkout_requests_total{service="checkout",instance="a",code="503"} 20
```

Sau:

```text
checkout_requests_total{service="checkout",instance="a",status="503"} 20
```

Các consumer cần rà:

```promql
# Old filter
rate(checkout_requests_total{code=~"5.."}[5m])
```

```promql
# New filter
rate(checkout_requests_total{status=~"5.."}[5m])
```

```promql
# Old aggregation
sum by (service, code) (rate(checkout_requests_total[5m]))
```

```promql
# New aggregation
sum by (service, status) (rate(checkout_requests_total[5m]))
```

Thêm `status` nhưng vẫn giữ `code` tạm thời có thể gây tăng số labels trên sample và làm các consumers sử dụng `without(code)` hoặc vector matching có hành vi khác. Cần kiểm tra **toàn bộ label set**, không chỉ selector filter.

### 6.3. Rủi ro đặc biệt của joins

Giả sử latency metric có label `code` còn info metric dùng `status`:

```promql
rate(checkout_requests_total[5m])
* on (service, code) group_left(owner)
checkout_route_info
```

Sau rename, vế trái không còn `code` trong khi vế phải giữ `code`. Tham số `on(service,code)` không match các nhãn mong đợi; thậm chí trong dữ liệu có nhiều series thiếu code, matching có thể trở nên many-to-many, dẫn tới lỗi execution chứ không chỉ No Data.

Với bất kỳ join/`group_left`, cần viết bảng **khóa ghép trước/sau**, kiểm tra uniqueness của phía “one”, và thử bằng series từ hai phiên bản schema.

### 6.4. `metric_relabel_configs` làm lớp chuyển tiếp có điều kiện

Nếu exporter cũ chưa thể nâng cấp, có thể tạm **copy** label `code` sang `status` trước ingest:

```yaml
scrape_configs:
  - job_name: checkout-legacy
    metrics_path: /metrics
    static_configs:
      - targets:
          - legacy-checkout.example.invalid:8080
    metric_relabel_configs:
      - source_labels: [code]
        regex: '(.+)'
        target_label: status
        replacement: '$1'
        action: replace
      - regex: 'code'
        action: labeldrop
```

**Chỉ dùng ví dụ trong job chọn riêng exporter legacy**, sau khi kiểm tra những metrics khác của job không cần giữ `code`. Quy tắc trên áp lên **tất cả samples của job**, không riêng `checkout_requests_total`. Có thể thêm điều kiện `__name__` hoặc tách scrape job để thu hẹp. Khi exporter mới đã có `status`, rule `replace` có thể ghi đè status bằng giá trị code cũ; không dùng chung mù quáng trong rolling rollout.

**Rủi ro collision:** nếu hai series chỉ khác `code`, sau khi drop code mà không bảo đảm status giữ phân biệt thì có thể thành cùng output identity. Nếu exporter phát **cả old + new series**, việc map cả hai về một identity cũng có thể gây duplicate/out-of-order ingestion. Hãy test output label uniqueness trước khi bật.

### 6.5. Không tự xem `labeldrop` là migration an toàn

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: '(instance|pod|cluster)'
```

Đây là ví dụ **không nên áp dụng** chỉ để giảm cardinality. Bỏ các nhãn định danh có thể làm nhiều targets trùng series; hơn nữa Prometheus-generated `up` không chịu `metric_relabel_configs` theo cùng cách samples exporter. Cần dùng aggregate recording rules hoặc thiết kế attribution khác thay vì làm mất identity raw.

### 6.6. `honor_labels` và exported labels

Khi exporter có label `job` hoặc `instance` trùng với nhãn mà Prometheus gắn:

- `honor_labels: false` (thường mặc định): nhãn exporter xung đột có thể được đổi thành `exported_job`/`exported_instance`, nhãn target giữ nguyên.
- `honor_labels: true`: giữ nhãn exporter trong trường hợp xung đột và bỏ nhãn target tương ứng.

Thay `honor_labels` có thể thay đổi **series identity của toàn bộ target**, không chỉ một metric. Đặc biệt quan trọng với federation/Pushgateway và joins dựa `job/instance`. Cần kiểm tra labels trước/sau bằng Targets API và sample query, không giả định metric name giữ nguyên nghĩa là lịch sử nối liền.

### 6.7. Phân biệt `external_labels` với local query labels

`global.external_labels` thường được gắn khi Prometheus giao tiếp với hệ thống bên ngoài (remote write, federation, Alertmanager). Chúng **không đồng nghĩa nhãn tự động tồn tại trên mọi local stored series trong instant PromQL**. Khi đổi `external_labels.cluster`/`replica`, có thể ảnh hưởng:

- HA dedup/grouping ở remote backend.
- Cross-cluster federation identity.
- Routing và grouping của alert.
- Tenant chargeback hoặc cluster selectors downstream.

Ngược lại, dashboard query tại local Prometheus có thể không thay đổi như kỳ vọng. Cần kiểm tra **đúng query/backend vantage**, không chỉ nhìn `external_labels` trong YAML.

### 6.8. Cardinality là tích các chiều độc lập

Giả sử Checkout có:

```text
50 instances
10 route templates
5 HTTP status values
4 methods
```

Nếu các tổ hợp đều được dùng, số series cho một Counter:

```text
50 × 10 × 5 × 4 = 10.000 series
```

Thêm `tenant` với 20 giá trị có thể nâng upper bound lên:

```text
10.000 × 20 = 200.000 series
```

Không nhất thiết tất cả tổ hợp đều xuất hiện; đây là **upper bound khi các nhãn độc lập và mọi combinations có dữ liệu**. Nhưng chỉ một label có cardinality lớn đã có thể nhân chi phí ingestion/storage/remote write.

### 6.9. Classic histogram làm bội số càng lớn

Nếu mỗi tổ hợp labels có classic histogram với **10 finite bucket boundaries**, metric family có:

```text
10 finite bucket series
1 bucket +Inf
1 _sum
1 _count
= 13 series per combination
```

Với 10.000 tổ hợp, khoảng **130.000 series**; thêm 20 tenant values có thể lên 2,6 triệu series. Còn tùy metric/label set thực. Mỗi exemplar không được coi là một nhãn series thông thường, nhưng có yêu cầu lưu trữ/tracing riêng.

**Thay đổi route từ route template sang raw URL/order ID là sự cố chất lượng dữ liệu**, không phải cải tiến chi tiết metrics.

### 6.10. Privacy và nhãn động

Không thêm các giá trị sau vào metric labels:

```text
user_id
email
session_id
request_id
raw_url_path_with_order_id
access_token
```

Chúng tăng cardinality và có thể rò rỉ dữ liệu qua Prometheus HTTP API, dashboard, remote write, snapshot/backup. Thông tin định danh request nên đi qua logs/traces theo privacy/security policy, không qua Prometheus label có tính lặp thời gian.

### 6.11. Checklist cho một label migration

1. Key và value set cũ/mới đã được ghi thành contract?
2. Có series nào trùng sau drop/rename không?
3. Tất cả selectors, `sum by/without`, joins và templates đã được test?
4. Có làm tăng số labels/series/samples per scrape không?
5. `instance/job/cluster/namespace` có còn phân biệt đúng targets?
6. Alertmanager grouping/routing/silences có bị đổi label?
7. Federation/remote write HA dedup identity có đổi không?
8. Có đẩy user PII vào nhãn không?
9. Có thể rollback producer trong lúc schema cũ/mới cùng tồn tại không?

## 7. Unit, type và histogram migration: đừng ngụy trang thành đổi tên

### 7.1. Ví dụ chuyển milliseconds sang seconds

Metric cũ:

```text
checkout_request_duration_milliseconds_sum 250000
checkout_request_duration_milliseconds_count 1000
```

Average latency:

```text
250000 ms / 1000 requests = 250 ms = 0.25 seconds
```

Metric mới:

```text
checkout_request_duration_seconds_sum 250
checkout_request_duration_seconds_count 1000
```

**Không** chỉ rename name từ milliseconds sang seconds mà giữ numeric value 250000. Số liệu sẽ sai 1000 lần, có thể làm alert p95 kích hoạt hoặc mất ý nghĩa SLO.

### 7.2. Khi nào có thể chuyển đơn vị bằng recording rule?

Với sum/count:

```promql
rate(checkout_request_duration_milliseconds_sum[5m]) / 1000
```

đưa về seconds/second; denominator:

```promql
rate(checkout_request_duration_milliseconds_count[5m])
```

giữ đơn vị requests/second. Tỷ số:

```promql
(
  rate(checkout_request_duration_milliseconds_sum[5m]) / 1000
)
/
rate(checkout_request_duration_milliseconds_count[5m])
```

trả **seconds/request** nếu input đúng semantics. Nhưng không đặt tên như một metric Counter raw với suffix `_seconds_sum` cho **rate**; recording rule phải thể hiện operation/level rõ ràng.

### 7.3. Classic histogram buckets không thể đổi unit bằng rename đơn giản

```text
Old: checkout_duration_milliseconds_bucket{le="100"} 500
New expected: checkout_duration_seconds_bucket{le="0.1"} 500
```

`le` là **string label** của numeric upper bound; đổi tên metric không đổi các giá trị label. Nếu query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_duration_milliseconds_bucket[5m])
  )
)
```

thì output đang ở **milliseconds**. Có thể chia kết quả quantile cuối cho 1000 để hiển thị seconds:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_duration_milliseconds_bucket[5m])
  )
) / 1000
```

Không thể chỉ đổi name mà coi `le="100"` nghĩa là 100 **seconds**. Chuyển histogram raw sang seconds cần SDK/exporter phát đúng bucket boundaries và metadata.

### 7.4. Thay bucket boundaries làm đổi độ chính xác

Ví dụ SLA ở 300ms. Schema cũ buckets `0.1s, 0.3s, 0.5s`, schema mới chỉ `0.2s, 0.8s, 2.0s`. Ngay khi total request count tương tự, `histogram_quantile` p95 có thể thay đổi do **linear interpolation** trên buckets rộng hơn.

Một so sánh “p95 cũ = 290ms, p95 mới = 410ms” không tự kết luận latency thực tăng nếu histogram schema đổi. Cần:

- Giữ một khoảng dual-publish nếu khả thi mà không quá tải.
- So benchmark với raw latency distribution trong môi trường test.
- Ước lượng sai số do buckets, không coi old/new p95 là cùng instrument.
- Kiểm tra aggregation có giữ nhãn `le` của classic histogram.

### 7.5. Native histogram migration

Chuyển classic → native histogram là thay đổi **kiểu mẫu và khả năng query**, không chỉ suffix names:

- Backend/Prometheus/Grafana/remote write cần hỗ trợ native histograms đúng phiên bản.
- Functions như `histogram_quantile`, `rate` có các semantics khác khi input là native histogram và có mix float/histogram trong cùng range.
- Một số queries hỗn hợp có thể bỏ samples/series với warning annotations.
- Data retention/schema migration có thể dẫn đến đoạn đồ thị không liền nhau.

Nên làm compatibility test với dataset đại diện, kiểm tra query API warnings, Grafana panel và remote backend trước khi bỏ classic histogram. Không mặc định native histogram làm mọi dashboard cũ tiếp tục hoạt động.

### 7.6. Counter ↔ Gauge không tương thích chỉ bằng tên

`rate()` dành cho Counter và có reset correction. Nếu SDK đổi một Counter tích lũy thành Gauge “requests trong 1 phút vừa qua” nhưng vẫn giữ tên `_total`:

```promql
rate(checkout_requests_total[5m])
```

sẽ cho kết quả không có ý nghĩa; PromQL không biết metadata thật trong mọi đường query. Cần đặt metric name/type mới và update calculations/alerts có test nguồn.

### 7.7. Một quy tắc an toàn

**Dữ liệu mới có cùng ý nghĩa, cùng đơn vị và cùng nhịp phát mẫu không?**

- Nếu có: có thể là rename và compatible alias trong giai đoạn chuyển tiếp.
- Nếu không: cần **semantic version change**, test số học và hiển thị khoảng chuyển đổi; không lừa người dùng bằng một tên metric mới nhưng raw numbers cũ.

## 8. Đổi `scrape_interval`: đánh giá độ phân giải, dữ liệu, `rate()` và độ trễ

### 8.1. Scrape cadence là một phần của data contract

`scrape_interval` xác định Prometheus lên lịch thu thập mỗi target bao lâu một lần. Trong cấu hình:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    scrape_interval: 60s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-api-metrics.example.invalid:8080
```

Job-level `scrape_interval=60s` ghi đè global 15s. `evaluation_interval=30s` vẫn điều khiển mặc định việc đánh giá rules, **không tự đổi** thành 60s. Đồng thời `scrape_timeout` phải ≤ interval hiệu lực.

Trong Prometheus Operator, `Prometheus.spec.scrapeInterval` có thể đặt default, còn `ServiceMonitor.spec.endpoints[].interval`/`PodMonitor.spec.podMetricsEndpoints[].interval` có thể ghi đè; xem generated config/runtime thay vì chỉ Helm values.

### 8.2. Số lần thu thập lý thuyết theo ngày

Một target ổn định trong ngày:

```text
15s scrape:  86.400 / 15 = 5.760 lần/ngày
30s scrape:  86.400 / 30 = 2.880 lần/ngày
60s scrape:  86.400 / 60 = 1.440 lần/ngày
120s scrape: 86.400 /120 =   720 lần/ngày
```

Khi đổi 15s → 60s, **số lần scrape giảm còn 1/4**. Đây là tính toán lý thuyết với target tồn tại cả ngày, không tính scrape failures/restarts/clock jitter/SD changes.

Nếu mỗi scrape trả 5.000 samples, từ một target:

```text
15s: 5.000 / 15  ≈ 333,33 samples/s
60s: 5.000 / 60  ≈  83,33 samples/s
```

Giảm ingest khoảng **75%** nếu số samples mỗi scrape giữ nguyên. Nhưng người dùng phải chấp nhận mẫu thưa hơn và một số window-based queries/alerts thay đổi.

### 8.3. Dữ liệu thiếu giữa các lần scrape không phải “0”

```text
Time (s):     0   15  30  45  60  75  90  105 120
Before 15s:   ●    ●   ●   ●   ●   ●   ●   ●   ●
After 60s:    ●            ●               ●
```

Prometheus không tự điền tất cả timestamps 15/30/45 khi chuyển sang scrape 60s. Một instant query ở giữa các scrape có thể lấy latest non-stale sample trong lookback, nên đường Gauge nhìn **flat** giữa các lần lấy mẫu; đó không chứng minh giá trị trong thực tế không thay đổi.

Nên phân biệt:

- **Sampling cadence:** số mẫu thực được ingest.
- **PromQL evaluation step:** mốc query_range/Grafana tính output.
- **Range window:** số mẫu được gom vào `rate/avg_over_time`.
- **Rule evaluation cadence:** bao lâu đánh giá expression.

Đổi một trong bốn không tự thay các mục khác.

### 8.4. `rate()` cần ít nhất hai samples trong range

Hàm `rate(v[window])` sử dụng các samples Counter trong range vector để ước lượng per-second increase và điều chỉnh resets/extrapolation. Nếu chỉ có một sample hợp lệ, **không tính được rate** cho series ấy.

Giả sử scrape đều 60 giây:

| Range window | Số samples thường thấy (nếu không lỗi) | Hệ quả |
| --- | --- | --- |
| `[1m]` | Khoảng 1 sample với cửa sổ mở đầu, đóng cuối | `rate` thường rỗng |
| `[2m]` | Khoảng 2 samples | Có thể tính nhưng dễ thiếu khi scrape jitter/miss |
| `[4m]` | Khoảng 4 samples | Ổn định hơn so với 1m, tùy use case |
| `[5m]` | Khoảng 5 samples | Nhiều headroom hơn cho ngắt quãng ngắn |
| `[15m]` | Khoảng 15 samples | Smooth hơn nhưng phản ứng chậm với spikes |

Đây là **xấp xỉ ở dữ liệu đều**, không phải bảo đảm số mẫu cho mọi query timestamp. Đặc biệt cửa sổ PromQL range thường **loại mẫu ở đúng biên trái**; scrape jitter, missed scrapes và exporter timestamps có thể thay số điểm.

### 8.5. Cửa sổ `[1m]` sau đổi scrape 60s: lỗi No Data điển hình

Trước thay đổi:

```promql
rate(checkout_requests_total[1m])
```

Với scrape 15s, một phút có khoảng 4 samples → đủ cho `rate()`. Sau đổi lên 60s, mỗi cửa sổ 1 phút thường chỉ chứa **một sample** → `rate()` có thể trả vector rỗng dù exporter và scrape `up=1`.

Hướng sửa:

```promql
rate(checkout_requests_total[5m])
```

Nhưng cần **review độ nhạy alert**: cửa sổ 5m làm mượt spikes và có thể bỏ qua một spike ngắn của tỷ lệ lỗi. Đừng chỉ thay text `[1m]`→`[5m]` khắp nơi mà không đánh giá lại SLO/latency.

### 8.6. Quy tắc 4× là heuristic, không là định luật

Với scrape interval S, chọn range window thường ít nhất khoảng **4× S** cho dashboard `rate()` để tránh trường hợp có quá ít mẫu và cửa sổ lệch alignment. Tuy nhiên:

- Nếu exporter miss nhiều scrapes, 4× S vẫn có thể chỉ còn 1 sample.
- Alert muốn bắt spikes ngắn có thể cần scrape interval **nhanh hơn**, không phải tăng window mãi.
- Với low-traffic Counter, rate window dài hơn có thể cho số liệu ít nhiễu nhưng phản ứng chậm.
- Với recording rule evaluation hay target có latency cao, cần thêm headroom.

Sử dụng **baseline scrape success, jitter, rule evaluation timing và SLO requirements** để chọn window, không cố một công thức cho mọi service.

### 8.7. `irate` và `increase` cũng bị ảnh hưởng

`irate(v[5m])` dùng hai sample gần nhất, thích hợp xem biến động nhanh trên đồ thị nhưng **nhạy jitter**; khi scrape từ 15s lên 60s, khoảng cách giữa hai điểm tăng, và “instantaneous rate” thực tế trở thành giá trị trung bình qua khoảng dài hơn.

`increase(v[5m])` tính tăng Counter trong 5 phút theo cách có extrapolation; đổi cadence và số missing samples có thể làm độ không chắc chắn tăng. Không coi `increase` đơn thuần là phép trừ raw cuối - raw đầu khi cần phân tích reset/edge extrapolation.

Với Counter per instance, luôn thực hiện rate trước aggregation:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
```

### 8.8. Gauge có thể bỏ lỡ spikes

Ví dụ CPU spike kéo dài 20 giây giữa hai lần scrape:

```text
t=0s:   CPU 15%
t=20s:  CPU 95% (spike starts)
t=40s:  CPU 15% (spike ends)
t=60s:  CPU 15%
```

Với scrape interval 60s và các mốc 0s/60s, Prometheus **không nhìn thấy spike**. `max_over_time(cpu_usage[5m])` chỉ tính trên những samples **đã thu**, không khôi phục đỉnh bị bỏ qua. Nếu cần phát hiện spikes 20 giây, không thể “sửa bằng PromQL” sau khi đã lấy mẫu thưa.

### 8.9. Thời gian phát hiện có thể tăng

Một sự cố xảy ra ngay sau lần scrape thành công có thể chỉ được phản ánh sau gần một chu kỳ scrape tiếp theo. Khi đổi 15s→60s, **worst-case scrape detection delay theo nhịp thu thập** có thể tăng xấp xỉ 45 giây, chưa kể exporter, rule evaluation, `for` và alert delivery.

Đây không phải SLA cứng hoặc upper bound duy nhất của E2E latency vì có jitter, scrape failures, rule scheduling, query window và Alertmanager grouping.

### 8.10. `scrape_timeout` không được vượt interval

Trước:

```yaml
scrape_interval: 30s
scrape_timeout: 10s
```

Nếu hạ interval xuống 5s nhưng giữ timeout 10s:

```yaml
scrape_interval: 5s
scrape_timeout: 10s
```

cấu hình không hợp lệ và Prometheus/promtool sẽ từ chối. Khi đổi scrape cadence phải review cả timeout, exporter latency, API rate limits và overload nguy cơ mới.

### 8.11. Tăng tần suất không chỉ tăng dữ liệu TSDB

Đổi scrape 60s→15s:

- HTTP requests/exporter CPU tăng khoảng 4× nếu mỗi lần giống nhau.
- Số samples/s, WAL writes và remote write volume tăng gần 4×.
- Scrape samples limit **per scrape** không nhất thiết đổi, nhưng tổng throughput và TSDB head churn có thể tăng.
- Rule/query engine có thể thấy nhiều samples trong range và cần thêm CPU/memory.
- Network/Service Mesh/Gateway bị tăng requests, đôi khi rate-limited.

Một endpoint metrics vốn mất 8 giây có thể không chịu scrape mỗi 5 giây; giảm interval không đồng nghĩa tăng chất lượng khi exporter bị queue/timeout.

## 9. Grafana: `$__rate_interval`, step, min interval và dashboard sau đổi cadence

### 9.1. Hai khái niệm Grafana khác nhau

| Cấu hình | Nơi áp dụng | Vai trò |
| --- | --- | --- |
| Data source **Scrape interval** | Grafana Prometheus data source | Đầu vào để ước lượng window cho `$__rate_interval` |
| Per-query **Min step** | Query editor/panel | Có thể override nguồn scrape interval của biến rate |
| Dashboard **Min interval** | Panel/time-series query | Ràng buộc độ phân giải query step, không nhất thiết là scrape interval |
| `$__interval` | Grafana variable | Step/độ phân giải theo time range, max data points và panel width |
| `$__rate_interval` | Grafana variable | Range window thích hợp cho `rate/increase` |
| Prometheus `scrape_interval` | Prometheus/Operator | Thời gian thực sự scrape target |

Đổi Prometheus job scrape lên 60s nhưng Grafana vẫn nghĩ 15s là lỗi **metadata cấu hình datasource**, không phải TSDB hỏng.

### 9.2. Công thức Grafana hiện hành

Theo tài liệu Grafana, biến:

```text
$__rate_interval = max($__interval + scrape_interval, 4 × scrape_interval)
```

Ví dụ:

```text
Prometheus actual scrape interval = 60s
Grafana $__interval              = 30s
Candidate 1                      = 30 + 60 = 90s
Candidate 2                      = 4 × 60 = 240s
Result $__rate_interval          = 240s = 4m
```

Nếu datasource vẫn cấu hình 15s:

```text
max(30 + 15, 4 × 15) = max(45, 60) = 60s
```

Grafana sẽ query:

```promql
rate(checkout_requests_total[1m])
```

và có thể trả No Data, dù scrape mỗi 60 giây vẫn healthy.

### 9.3. Khuyến nghị thực hành

Trong Grafana panel:

```promql
sum by (service) (
  rate(checkout_requests_total{service="checkout"}[$__rate_interval])
)
```

Khi dùng Grafana data source có các jobs với cadence khác nhau, chọn scrape interval phù hợp với job của panel bằng **per-query Min step** hoặc config datasource theo đặc tính dataset. Không mặc định một `$__rate_interval` tính từ datasource 15s có thể xử lý mọi exporter 60s.

### 9.4. `$__rate_interval` không dùng trong Prometheus recording rules

Đây là **biến do Grafana nội suy**, Prometheus rule engine không tự hiểu:

```promql
rate(checkout_requests_total[$__rate_interval])
```

trong standalone Prometheus rule YAML. Dùng một **literal duration** có lựa chọn/kiểm thử:

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
```

Nếu scrape 60s, window 5m có khoảng 5 samples với nhịp đều; vẫn cần nghiệm thu missing/jitter/trễ mẫu, đặc biệt alert P0.

### 9.5. Panel “No Data” sau đổi cadence cần kiểm tra gì?

1. Prometheus `up=1` và có raw samples `checkout_requests_total` không?
2. Grafana panel có query old metric name không?
3. Panel có hard-coded `[1m]` trong `rate()` không?
4. `$__rate_interval` đã được mở rộng thành duration gì ở Query Inspector?
5. Data source Scrape interval/Min step có theo job thực không?
6. Range/step/max data points và dashboard refresh có làm đánh giá trễ không?
7. Một panel có datasource remote backend với scrape semantics khác local không?

Không vội thêm `or vector(0)` để che lỗi vì No Data có thể phản ánh migration contract bị vỡ.

### 9.6. Alerting trong Grafana không luôn giống Prometheus alert rules

Grafana-managed alerting có query model, evaluation interval, pending period, no-data handling và notification routing riêng; không giả định đổi Prometheus scrape interval tự sửa hết Grafana rule config.

Kiểm tra:

- Rule scheduler/evaluation group trong Grafana.
- No Data / Error policy của alert.
- Query labels/scope và data source.
- `rate` window, reducer logic, thresholds và sustain duration.
- Contact points/policies không bị đổi label grouping.

Không tự coi `No Data = OK` hoặc `No Data = ALERTING` là mặc định đúng cho mọi loại metric; quyết định theo SLO và risk profile.

## 10. `evaluation_interval`, alert `for` và rule dependency khác gì scrape cadence?

### 10.1. Một timeline có bốn đồng hồ

```text
Application metric update:       continuous or event-driven
Prometheus scrape every:         60s
Recording rule evaluation every: 30s (or group override)
Alert for-duration:              5m
Alertmanager group_wait:         independent configuration
```

Điều quan trọng: đổi scrape interval không tự đổi evaluation interval, `for` hoặc Alertmanager routing timers.

### 10.2. Ví dụ phát hiện scrape failure

Alert:

```yaml
groups:
  - name: checkout-targets
    interval: 30s
    rules:
      - alert: CheckoutMetricsDown
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
```

Khi scrape mỗi 15s, condition `up=0` có thể được ghi sau ~15s từ một lỗi mới. Khi scrape 60s, lần `up=0` đầu có thể đến trễ thêm. Alert vẫn cần **2 phút condition liên tục theo lần đánh giá** trước firing; tổng latency có thể tăng, nhưng không đơn giản bằng 2m + đúng 60s trong mọi trường hợp.

### 10.3. Pending có thể reset khi biểu thức rỗng

Nếu alert dùng:

```promql
rate(checkout_requests_total[1m]) == 0
```

và đổi scrape 15s→60s, `rate` có thể rỗng vì thiếu hai samples. Alert **không chuyển thành firing sau đủ `for`** vì condition không xuất hiện liên tục. Nó không “tự chờ thêm”.

Không hiểu “alert không firing” là dịch vụ khỏe nếu rule input vắng. Cần separate monitoring cho scrape health, rule evaluation errors và metric freshness.

### 10.4. Recording rule có thể ghi output thưa hơn/không có kết quả

Rule:

```yaml
- record: service:checkout_requests:rate1m
  expr: sum by (service) (rate(checkout_requests_total[1m]))
```

sẽ trở nên rỗng nếu scrape 60s không cung cấp đủ samples trong cửa sổ. Các alerts downstream:

```promql
service:checkout_requests:rate1m > 500
```

có thể ngừng hoạt động mà không có syntax error. Khi migration, thay/cung cấp **recording rule mới có operation naming đúng window**, thay vì âm thầm đổi expression của một rule tên `rate1m` thành `rate5m`.

### 10.5. Đổi evaluation interval làm thay đổi độ trễ và số samples của recording rule

Nếu một recording rule đánh giá mỗi 30s, nó có ~2.880 output samples/day/series; đổi thành 2m còn ~720 samples/day/series. Query:

```promql
rate(service:checkout_requests:rate5m[2m])
```

vốn không có ý nghĩa khi dùng `rate()` trên metric dạng Gauge của “request rate” và càng rủi ro hơn sau evaluation interval change. Đừng nhầm **rate of a rate** với request throughput. Các consumers cần nhận đúng metric type của recording rule và range alignment.

### 10.6. Rules trong group và cross-group dependency

Các rules trong **cùng một group** được chạy tuần tự theo thứ tự, có chung evaluation timestamp. Những groups khác có thể chạy song song và **không có bảo đảm tương tự về dependency order**.

Ví dụ:

```yaml
groups:
  - name: checkout-base
    interval: 1m
    rules:
      - record: service:checkout_requests:rate5m
        expr: sum by (service) (rate(checkout_requests_total[5m]))
  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutHighTraffic
        expr: service:checkout_requests:rate5m > 500
        for: 5m
```

Không giả định group thứ hai luôn nhìn thấy output **cùng tick** của group thứ nhất. Nếu migration đổi evaluation cadence/offset, hãy kiểm tra staleness và order, cân nhắc đặt rules phụ thuộc vào cùng group hoặc chấp nhận độ trễ đã đo.

### 10.7. Remote ingest delay và rule query offset

Nếu metrics tới TSDB với độ trễ (remote write receiver, long-term query backend), rule có thể đánh giá trước khi samples mới sẵn. Prometheus hỗ trợ `rule_query_offset`/group `query_offset` theo phiên bản để đánh giá ở mốc lùi trong quá khứ.

Không thêm query offset như “thần dược”: nó đổi timeliness và cách alert xem dữ liệu; cần định nghĩa SLA data freshness, đo ingest delay và test các query windows.

### 10.8. Alerts và silences cũng có identity

Thêm/bỏ label trên alert output (ví dụ `team`, `cluster`, `service`) có thể làm thay đổi grouping, fingerprint và điều kiện match của silences/inhibition trong Alertmanager. Dù `expr` vẫn đúng:

- Một silence dựa `team="checkout"` có thể không còn áp dụng.
- Notification policy có thể route sang default receiver.
- Các alerts cùng root cause có thể bị tách thành nhiều groups.
- Một alert pending có thể được xem là instance alert mới khi label set đổi, ảnh hưởng state transition.

Do đó alert label migrations cần review cùng on-call/Alertmanager owner, **không chỉ data pipeline owner**.

## 11. Dự toán series, sample ingestion, WAL và remote write trước thay đổi

### 11.1. Tính tổng samples/giây trên một job

Đặt:

```text
N = số target instances
S = số samples sau metric relabeling trên mỗi target mỗi scrape
I = scrape interval tính theo giây

samples_per_second ≈ N × S / I
samples_per_day    ≈ N × S × 86.400 / I
```

Giả định targets ổn định và samples/scrape không đổi. Trong thực tế có histogram bucket counts, metric relabeling drops, scrape failures, series churn, exemplars/native histogram và nhiều jobs có cấu hình khác nhau.

### 11.2. Ví dụ tính toán chi phí thay đổi 15s → 60s

Giả sử:

```text
N = 500 targets
S = 2.000 samples/target/scrape
I_old = 15s
I_new = 60s
```

Trước:

```text
500 × 2.000 / 15 ≈ 66.666,7 samples/s
66.666,7 × 86.400 ≈ 5,76 tỷ samples/ngày
```

Sau:

```text
500 × 2.000 / 60 ≈ 16.666,7 samples/s
16.666,7 × 86.400 ≈ 1,44 tỷ samples/ngày
```

Giảm 75% **sample ingestion rate** nếu các giả định giữ nguyên. Nhưng:

- Số **active series trong Head** có thể vẫn gần như 500 × 2.000 = 1 triệu, không giảm 75%.
- Query `rate[1m]` có thể không còn dữ liệu.
- Scrape thành công nhưng kết quả của Grafana/SLO trễ hơn.
- WAL/block compression và remote write payload không biến đổi tuyến tính theo mỗi sample trong mọi tình huống.
- Series churn và metadata ảnh hưởng kích thước/chi phí thực.

**Không đồng nhất samples/s với active series hoặc disk bytes.**

### 11.3. Dual-publish có thể đảo ngược lợi ích giảm cadence

Nếu mỗi target từ 2.000 lên 4.000 samples vì phát cả old/new, trong thời gian dual-publish:

```text
500 × 4.000 / 60 ≈ 33.333,3 samples/s
```

Vẫn thấp hơn 66.667 samples/s trước đổi cadence nhưng **cao gấp đôi mức 16.667** dự kiến của new-only. Nếu chỉ đổi tên mà giữ interval 15s:

```text
500 × 4.000 / 15 ≈ 133.333,3 samples/s
```

tăng gấp đôi ingestion và có thể vượt CPU/WAL/remote write budget.

### 11.4. Per-target sample limit không giống total ingest budget

Nếu mỗi target sau dual-publish có 12.000 samples nhưng job đặt:

```yaml
sample_limit: 10000
```

thì **toàn bộ lần scrape của target có thể bị đánh fail**, không phải 10.000 samples đầu được ingest. Đây là hậu quả đặc biệt nguy hiểm: cố duy trì compatibility bằng dual-publish nhưng lại **mất cả metrics cũ và mới** do vượt guardrail.

Cần đo:

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

và xét `body_size_limit`, label count/length limits, exporter render time/CPU. Những limits có schema/version applicability; không mặc định mọi backend hỗ trợ giống nhau.

### 11.5. Active series và churn

Các metrics quan sát:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Trong migration, có thể xuất hiện:

1. Active old series.
2. Active new series.
3. Old series dừng phát nhưng vẫn nằm trong Head/storage trong một khoảng.
4. New series với label cardinality khác.

Vì vậy peak RAM trong rollout có thể tăng **trước** khi dữ liệu cũ hết tuổi/staleness/Head lifecycle. Không lấy việc tính toán `samples/s giảm` làm bảo đảm RAM sẽ giảm ngay.

### 11.6. WAL/remote write queue và backend

Khi metrics đổi tên/labels:

- WAL ghi identities mới.
- Remote write gửi sample series mới xuống receiver.
- Backend index phải nhận label sets mới; churn và compaction có thể tăng.
- Các queue/shards/retries có thể bị backlog trong dual-publish.
- Long-term queries cần hiểu cả old/new schema; query frontend cache keys/labels có thể bị ảnh hưởng.
- HA replicas có thể tiếp tục phát cả hai schema trong thời gian khác nhau.

Nếu môi trường có remote write receivers/OTLP, còn phải đánh giá **ngữ nghĩa temporality, resource attributes, tenant/cluster labels**, không coi local scrape metrics là toàn bộ ingestion.

### 11.7. Lập ngân sách thay đổi

| Budget | Baseline | Canaries | Peak dual-publish | After cleanup |
| --- | --- | --- | --- | --- |
| Targets | 500 | 500 | 500 | 500 |
| Samples/target | 2.000 | 2.000–4.000 | 4.000 | 2.000 |
| Scrape interval | 15s | 15s/60s | 60s | 60s |
| Samples/s | 66.667 | Đo | 33.333 | 16.667 |
| Head series | Đo | Đo | Có thể cao | Đo |
| Exporter scrape duration | Đo p95 | Đo p95 | Đo p99 | Đo p95 |
| Rule evaluation time | Đo | Đo | Đo | Đo |
| Remote write pending/lag | Đo | Đo | Đo | Đo |
| Data freshness | Đo | Đo | Đo | Đo |

Số liệu là **mẫu hoạch định**; muốn nghiệm thu cần dữ liệu thật với cùng Prometheus shard, cùng traffic profile, thời điểm deploy và cùng sampling window.

### 11.8. Tại sao giảm cadence không giải quyết label explosion?

Một label `user_id` mới có thể tạo hàng triệu series cho một target. Dù scrape thưa hơn 4×, Prometheus vẫn phải giữ/đánh chỉ mục nhiều series và exporter có thể mất thời gian render response. Giải pháp gốc là **bỏ nhãn có cardinality vô hạn**, không chỉ tăng scrape interval để đỡ samples/s.

## 12. Đo trước–sau và gate bằng dữ liệu thực

### 12.1. Một phép đo cần đối chiếu cùng phạm vi

Nếu trước rollout truy vấn từ Prometheus replica A và sau rollout từ replica B khác jobs/tenants, số liệu không so được. Ghi cùng:

```text
cluster / namespace / job / service / instance
Prometheus replica/shard
query backend và datasource
time range, step, window
traffic profile/deploy versions
scrape interval và evaluation interval
```

### 12.2. Đếm raw metric series trong từng schema

```promql
count(
  checkout_http_requests_total{service="checkout"}
)
```

```promql
count(
  checkout_requests_total{service="checkout"}
)
```

**Quan trọng:** `count()` chỉ đếm **active instant vector series phù hợp tại thời điểm query**, không phải tất cả series lịch sử trong TSDB, không phải số raw HTTP requests.

Theo stage:

- Old-only: old count > 0, new count = 0.
- Dual: cả hai count > 0, nhưng phải so **label identity/value equivalence**.
- New-only: new count > 0, old count có thể giảm/rỗng sau staleness.

Không tự lấy `count() = 0` làm bằng chứng “số series lịch sử đã bị xóa”.

### 12.3. So request rates mà không cộng trùng

Chạy **hai biểu thức riêng**:

```promql
sum by (service) (
  rate(checkout_http_requests_total{service="checkout"}[5m])
)
```

```promql
sum by (service) (
  rate(checkout_requests_total{service="checkout"}[5m])
)
```

Với rollout đã dual-publish đầy đủ ở cùng target set, tỷ lệ sai khác tương đối:

```text
relative_diff = |new_rate - old_rate| / max(|old_rate|, ε)
```

Chọn `ε` theo traffic/unit policy, không dùng một epsilon quá nhỏ khiến traffic ≈0 tạo phần trăm vô hạn. Ở traffic zero, nên so **absolute difference** và xác nhận cả hai series còn tồn tại.

Trong canary chỉ một phần Pods có new metric, so toàn-service rates sẽ không công bằng; phải **scope cùng canary instances** hoặc coalesce per identity.

### 12.4. Compare labels và identity coverage

Để nhận ra missing instances:

```promql
count by (service, instance) (
  checkout_http_requests_total{service="checkout"}
)
```

```promql
count by (service, instance) (
  checkout_requests_total{service="checkout"}
)
```

Nếu old có 20 instances nhưng new chỉ 3, đó có thể là canary bình thường. Tuy nhiên nếu release giai đoạn fully migrated mà new vẫn chỉ 3, gate phải FAIL.

Các label keys `code/status` khác cần normalization/query logic có kiểm chứng; không so chỉ counts mà bỏ qua raw label values.

### 12.5. Phát hiện vắng metric

```promql
absent(checkout_requests_total{service="checkout"})
```

có thể báo không có **bất kỳ** new metric series cho selector ấy, nhưng không phát hiện một instance cụ thể mất khi instances khác vẫn có. Cần expected-target inventory/source labels hoặc so match keys với old-schema sources.

### 12.6. So dashboard outputs với guardrail

Một panel trước và sau migration nên được đánh giá:

- Non-empty?
- Label shape (service/route/status/cluster) đúng?
- Unit/trục/legend chính xác?
- Data freshness phù hợp scrape?
- Sai số numeric nằm trong tolerance do owner quyết định?
- Peak p95/99, error ratio, burn rate có biến đổi do semantic change không?
- Query cost/latency và cardinality có dưới budget không?

Snapshot một chart đẹp không đủ; xem **raw query result và datasource**.

### 12.7. Query stats và performance gate

Prometheus HTTP API:

```http
GET /api/v1/query
GET /api/v1/query_range
GET /api/v1/targets
GET /api/v1/status/config
```

Với server hỗ trợ, `stats=true` trên query giúp đánh giá query duration/samples. Không chạy queries quét toàn bộ TSDB lịch sử chỉ để “đếm đủ”: scope theo service/cluster và thời gian hữu hạn, trên staging/read-only có quyền.

### 12.8. Không trộn metric rename với thay đổi traffic thật

Nếu request rate đồng thời tăng từ 100/s lên 300/s vì flash sale, old/new rates không bằng nhau chỉ khi so **khác thời điểm**. Tốt nhất dual-publish và so **cùng instance, cùng thời điểm**; nếu không dual-publish, dùng synthetic traffic có đo độc lập trong staging và ghi giới hạn của phép so.

### 12.9. Quy tắc PASS/FAIL/NOT TESTED

Một migration cần **bằng chứng**:

```text
P0 alerts match new labels:        PASS/FAIL/NOT TESTED
SLO numerator/denominator:         PASS/FAIL/NOT TESTED
Grafana dashboards/variables:      PASS/FAIL/NOT TESTED
Target scrape health:              PASS/FAIL/NOT TESTED
New series coverage:               PASS/FAIL/NOT TESTED
Old/new value comparison:          PASS/FAIL/N/A/NOT TESTED
TSDB Head/remote write budget:     PASS/FAIL/NOT TESTED
Security/privacy label review:     PASS/FAIL/NOT TESTED
Rollback rehearsal:                PASS/FAIL/NOT TESTED
```

Không coi “không có người báo lỗi” là PASS; rất nhiều lỗi giám sát là **silent data loss**.

## 13. Federation, remote storage, OTel và autoscaling: consumers ngoài Grafana

### 13.1. Federation `match[]` có thể ngừng nhận series

Một federating Prometheus:

```yaml
scrape_configs:
  - job_name: checkout-federate
    metrics_path: /federate
    params:
      'match[]':
        - '{__name__="service:checkout_requests:rate5m",cluster="east"}'
    static_configs:
      - targets:
          - source-prometheus.monitoring.svc:9090
```

Nếu source đổi recording rule name hoặc output label `cluster`, federation selector có thể trở nên rỗng dù `/federate` endpoint vẫn HTTP 200. Không chỉ sửa panel upstream; phải kiểm tra **downstream federation job/config**.

### 13.2. Remote write labels ảnh hưởng multi-tenant identity

Khi đổi `cluster`, `tenant`, `job` hoặc `external_labels` trên sender:

- Receiver có thể coi đó là **time series khác**.
- Query frontend filtering/tenant ACLs có thể cần update.
- HA dedup labels (ví dụ replica/cluster) có thể không còn match chính sách.
- Historical reporting cần mapping old/new cluster labels.
- Không thể tự mong receiver sửa toàn bộ history khi source đổi nhãn.

Trong môi trường remote write, **query backend có thể khác Prometheus local** về retention, lookback, dedup và cache; phải nghiệm thu cả hai nơi.

### 13.3. OTLP/OpenTelemetry semantic convention changes

Một thay đổi SDK/Collector có thể chuyển tên metric từ một semantic convention cũ sang tên mới, ví dụ:

```text
http.server.duration
http.server.request.duration
```

Các tên trên minh họa một migration thường gặp trong OTel, nhưng **tên metric cuối ở Prometheus** còn phụ thuộc exporter/Collector name translation, units, temporality, resource-to-label mapping và target system.

Để đánh giá:

1. Ghi raw OTLP metric name/unit/attributes/temporality.
2. Ghi final Prometheus metric name/type/label set sau translation.
3. Kiểm tra mapping configuration và version SDK/Collector.
4. Đối chiếu classic/native histogram representation.
5. Kiểm tra PromQL/Grafana/SLO contract trên samples đã ingest.

Không suy từ một semantic convention trong OTel rằng raw Prometheus metric name chắc chắn giống y hệt.

### 13.4. Micrometer và Spring Boot upgrades

Một bản Spring Boot/Micrometer mới có thể đổi:

- Timer naming và base units.
- Tags/label conventions (ví dụ route/status/exception).
- Histogram bucket publishing.
- MeterFilters hoặc registry behavior.
- Path `/actuator/prometheus`, management port/security.

Ngay cả khi Prometheus vẫn `up=1`, metric set/labels có thể đổi. Chuẩn bị **contract tests** tại exporter exposition và downstream PromQL; pin dependency BOM/SDK release theo policy. Không lấy `up=1` làm bằng chứng compatibility.

### 13.5. Autoscaler có thể phụ thuộc recording metric

Một HPA custom/external metrics adapter hoặc KEDA scaler có thể truy vấn:

```promql
service:checkout_queue_depth:sum{service="checkout"}
```

Đổi recording rule name/label `service` có thể làm autoscaler không nhận số liệu hoặc sử dụng fallback behavior khác. Đây có thể là **rủi ro hiệu năng/availability**, không chỉ mất dashboard.

Vì vậy inventory phải bao gồm **machine consumers** (autoscaling, reporting, deployment gates, security automations) chứ không chỉ người dùng Grafana.

### 13.6. API clients, runbook và schema registry

Nếu một API client dùng:

```http
GET /api/v1/query?query=checkout_requests_total
```

thì rename làm consumer bị ảnh hưởng giống PromQL UI. Cần có:

- API/query contract owner.
- Thông báo deprecation có ngày và mapping old→new.
- Test đối chứng có cùng datasource/tenant.
- Version compatibility document (metric type/unit/labels/status values).
- Các ví dụ chuẩn trong runbooks và dashboards provisioning.

**Không có tiêu chuẩn Prometheus bắt mọi query consumers tự nhận thông báo khi tên metric đổi.** Contract governance phải do tổ chức thiết kế.

## 14. Prometheus Operator, ServiceMonitor và GitOps: sửa đúng nguồn cấu hình

### 14.1. Một thay đổi cadence có thể nằm ở hai cấp

Trong Prometheus native config:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-api
    scrape_interval: 60s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-metrics.example.invalid:8080
```

Job override `global.scrape_interval`. Với Prometheus Operator, source-of-truth có thể nằm ở Prometheus CR (global default) và ServiceMonitor/PodMonitor endpoint (per-job override).

### 14.2. ServiceMonitor ví dụ khi chuyển sang 60 giây

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: monitoring
  labels:
    release: observability
spec:
  namespaceSelector:
    matchNames:
      - shop
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 60s
      scrapeTimeout: 10s
```

Đây là **manifest minh họa**. `endpoints[].port` là **tên Service port** tương ứng với Kubernetes Service, không phải arbitrary raw container port. Việc ServiceMonitor được tạo không chứng minh Prometheus CR chọn nó: cần kiểm tra `serviceMonitorSelector`, `serviceMonitorNamespaceSelector`, namespaces/labels và Operator RBAC/watch scope.

### 14.3. Thay đổi một label ở target relabeling khác với instrumentation rename

Prometheus có:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace
```

Đoạn trên chỉ hoạt động khi job có Kubernetes SD tạo nhãn `__meta_kubernetes_namespace`; không nên copy vào `static_configs` rồi mong label có dữ liệu.

Nếu đổi:

```yaml
target_label: k8s_namespace
```

thì có thể đổi **toàn bộ target labels**, ảnh hưởng `up`, mọi metrics scraped, recording rules, Alertmanager labels và remote write. Vì vậy một `target relabeling change` thường có **blast radius rộng hơn** việc đổi một label của riêng metric Checkout trong SDK.

### 14.4. Metric relabeling là lớp compatibility có ràng buộc

`metric_relabel_configs` áp trên samples exporter **trước ingestion**; có thể rename `__name__` để đưa data vào một tên mới:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: checkout_http_requests_total
    target_label: __name__
    replacement: checkout_requests_total
    action: replace
```

Nó **thay tên sample được ingest**, không tự phát **hai bản old/new** vào TSDB. Nếu consumers cũ còn dùng old name, quy tắc này có thể làm chúng mất data ngay sau deploy, dù exporter vẫn export old name raw.

Nếu exporter đồng thời xuất old và new, một rule rename old sang new có thể tạo **duplicate series/collision** khi label sets trùng nhau. Hãy kiểm tra dữ liệu đối chứng và chỉ áp vào job/version riêng khi có chủ đích.

### 14.5. `honor_labels` và `external_labels` phải được review độc lập

Thay `honor_labels` ảnh hưởng conflict resolution giữa labels exporter và target, có thể thay `job/instance` identity. Thay `external_labels` có thể ảnh hưởng remote write/federation/alerts, không nhất thiết local PromQL selector có thấy nhãn đó. Không gộp tất cả thành “rename một label”.

### 14.6. Helm values không phải Prometheus runtime config

Một chart có thể cấu hình:

```yaml
prometheus:
  prometheusSpec:
    scrapeInterval: 30s
```

nhưng một ServiceMonitor endpoint ghi `interval: 60s`. Trên runtime job, value hiệu lực thường là **60s**.

Vì thế quy trình phải:

1. Review/render Helm templates hoặc manifests do GitOps quản lý.
2. Validate CRD/schema bằng công cụ phù hợp.
3. Đối chiếu selectors/namespace/Service port và labels.
4. Kiểm tra generated Prometheus config, không chỉ values input.
5. Xác nhận runtime qua Targets API `scrapeInterval/scrapeTimeout`.

### 14.7. Kiểm tra runtime sau reconciliation

Read-only khi được cấp quyền:

```http
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/targets?state=active
GET /api/v1/rules
```

PromQL:

```promql
prometheus_config_last_reload_successful
```

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

Một PR merge đã đổi `interval: 60s` nhưng runtime vẫn `scrapeInterval: 15s` có thể do chưa sync/reconcile, selector không match, chart values bị override hoặc job không đúng. Không tự tuyên bố thành công vì file YAML trên Git “đúng”.

### 14.8. Không sửa generated Secrets/StatefulSets trực tiếp để chữa migration

Operator/Config Reloader có thể tái tạo config từ CRs/Helm; patch trực tiếp vào generated object dễ bị ghi đè và khó rollback. Với GitOps, nên version control nguồn, có canary/approval và kiểm tra diff trước áp dụng.

### 14.9. Không quên monitoring của chính Prometheus

Trong thời gian thay đổi:

- Kiểm tra `up` của Prometheus self-scrape.
- Theo dõi Head series, samples appended, rule evaluation duration/errors.
- Theo dõi WAL/storage/remote write queue/failed samples phù hợp version.
- Theo dõi target count, scrape durations, sample/body limits.
- Đối chiếu ít nhất một nguồn synthetic monitoring độc lập cho critical services.

Một migration làm hệ thống monitoring chính thất bại có thể khiến dashboard mất khả năng quan sát rollback; cần có nguồn telemetry/incident notification độc lập khi mức độ quan trọng cao.

## 15. Quy trình chuyển đổi nhiều giai đoạn: prepare → dual → migrate → retire

### 15.1. Sơ đồ workflow

```mermaid
flowchart TD
  CR["Change request<br/>name/labels/cadence contract"] --> INV["Inventory consumers<br/>baseline + risk score"]
  INV --> TEST["Contract tests + staging<br/>old/new value and label shapes"]
  TEST --> CAN["Canary 1-5% targets<br/>no P0 gaps; capacity gate"]
  CAN --> DEC{"Gates PASS?"}
  DEC -->|Không| RB["Rollback to approved configuration<br/>investigate with evidence"]
  DEC -->|Có| DUAL["Dual-publish or compatibility bridge<br/>time-limited"]
  DUAL --> MIG["Migrate rules, dashboards,<br/>SLO, API consumers"]
  MIG --> VALID["Runtime verify<br/>data, alerts, backend, cost"]
  VALID --> CUT{"All owners sign off?"}
  CUT -->|Không| MIG
  CUT -->|Có| DROP["Remove old schema<br/>after deprecation window"]
  DROP --> AUDIT["Observe, document,<br/>monitor old usage and rollback"]
```

Con số canary 1–5% chỉ là **ví dụ**; quy mô thật cần đủ đại diện cho labels/routes/traffic/regions, nhưng nhỏ để hạn chế blast radius.

### 15.2. Phase 0 — Change request và ownership

Hồ sơ:

```text
Change ID:
Metric/source owner:
Prometheus/Operator owner:
New/old names:
Old/new unit & type:
Label key/value mapping:
Scrape/evaluation interval old/new:
Critical alerts/SLO/dashboard consumers:
Remote/federation/autoscaler consumers:
Baseline query and cardinality metrics:
Canary plan:
Dual-publish duration:
Cutover and deprecation owner/date:
Rollback trigger and exact source revision:
Validation evidence:
```

Với critical alerts, phải có người phê duyệt từ **người vận hành cảnh báo**, không chỉ team code instrumentation.

### 15.3. Phase 1 — Preflight test và staging

- Xác minh source metric naming/type/units/label contract.
- Test exporter exposition của old/new versions.
- `promtool check config` và `check rules`.
- `promtool test rules` với datasets old-only, dual-publish, new-only và missing/stale.
- Kiểm tra Grafana queries/panels/variables trong staging.
- Kiểm tra SLO numerator/denominator và error budget semantics.
- Đo samples/s, Head series, sample/body limits, scrape durations.
- Test Alertmanager routing/silence label changes và autoscaler consumers theo quyền.

Một unit test chỉ chứng minh parser đúng không đủ: cần cases **giữ đúng semantics** và **không mất dữ liệu**.

### 15.4. Phase 2 — Canary có khả năng quay về

Chỉ một phần targets/instances phát schema mới. Bắt buộc:

- Có nhãn **rollout cohort/version** ổn định để so các canary instances; tránh label gây cardinality vô hạn.
- Compare raw old/new values **trên cùng instances** khi dual-publish.
- Ghi sự khác biệt do scrape timestamp alignment, counter resets hoặc type conversion.
- Theo dõi P0 alerts từ **non-canary** và canary, tránh silent gaps.
- Theo dõi exporter render time, Prometheus scrape health, samples/target, Head/remote write.
- Chuẩn bị rollback source revision và thời điểm chạy lệnh rõ ràng.

Một canary có ít traffic không chứng minh schema đúng cho các routes/status codes hiếm. Có thể bổ sung synthetic test traffic trong staging theo quy trình cho phép.

### 15.5. Phase 3 — Compatibility bridge có giới hạn

Có thể chọn:

1. **Dual-publish tại SDK/exporter:** cùng giá trị/semantics, hai names; tăng samples/cost.
2. **Metric relabeling:** chuẩn hóa **một** schema trước ingest, không tự duplicate.
3. **Recording rule compatibility:** tính old/new thành một metric trung gian với scope/keys có test.
4. **Query migration ở consumers:** update queries từng consumer khi có new data.
5. **Gateway/query frontend translation** nếu backend hỗ trợ, nhưng phải quản lý history/semantics.

Chọn **một nguồn chân lý ở mỗi granularity** và có ngày ngừng bridge. Không cộng raw old+new khi chúng phản ánh cùng requests.

### 15.6. Phase 4 — Chuyển từng consumer có bằng chứng

Một cách phân chia:

| Thứ tự ưu tiên | Consumer | Kiểm tra bắt buộc |
| --- | --- | --- |
| 1 | P0 alerts và alert routing | Non-empty + firing tests + silence/routing |
| 2 | SLO/burn-rate recording rules | Units, numerator/denominator, no double counting |
| 3 | Autoscaling/critical automation | Metrics API continuity, fallback |
| 4 | On-call dashboards | Variables/legends/time range/freshness |
| 5 | Historical reports/remote consumers | Old/new mapping và retention |
| 6 | Ad-hoc queries/docs | Deprecation notice và examples |

Thứ tự là **gợi ý quản trị**, không bắt buộc cho mọi service; một autoscaler kiểm soát production availability có thể cần đi trước SLO dashboard.

### 15.7. Phase 5 — Go/no-go gate

Ví dụ một change được phép cutover khi:

```text
P0/P1 alerts:       all validated / no missing series
SLO rates:          within agreed numerical tolerance
Canary coverage:    expected target/route/status combinations present
Scrape health:      no new persistent DOWN targets
Samples per scrape: within sample_limit with headroom
TSDB Head/remote:   within memory/lag budgets
Grafana:            no new No Data on critical panels
Security:           no new PII/high-cardinality labels
Rollback:           approved revision and owner available
```

Không biến ví dụ thành điều kiện máy tự động “<2% mọi thứ” nếu không có SLO và baseline cụ thể. Đối với Counter traffic, phải so cùng cohort/time interval; đối với latency histogram, còn phải tính sai số bucket/units.

### 15.8. Phase 6 — Deprecate và remove legacy

Chỉ ngừng old metric khi:

- Owner của mọi critical consumer xác nhận đã migrate.
- Query/audit logs nếu có cho thấy usage cũ đã giảm/không còn (có privacy safeguards).
- CI/staging fixtures new-only pass.
- Historical dashboards đã có phương án thể hiện giai đoạn old schema hoặc chú thích khoảng chuyển đổi.
- P0 alert và backup observability đủ.
- Rollback window và khả năng phục hồi compatibility được ghi.

Không dựa duy nhất vào việc không thấy dashboard dùng metric cũ: một cron report theo tháng hoặc autoscaler ít hoạt động vẫn có thể phụ thuộc.

### 15.9. Phase 7 — Post-change review

Sau cleanup, đo lại:

- Samples/s và active series có giảm như dự đoán không?
- Old metric có ngừng active nhưng history vẫn theo retention không?
- Recording rules có errors hoặc gaps không?
- Grafana/dashboard variables và SLO queries có đúng labels/units không?
- Remote write/HA backend có duplicate series hoặc increased costs không?
- Có incidents hay manual rollback nào cần test coverage thêm?

Ghi mapping old/new, deprecation date và link change record trong runbook để người trực xử lý historical queries.

## 16. Rollback và phục hồi tín hiệu: đảo cấu hình không đảo ngược lịch sử TSDB

### 16.1. Bốn tình huống rollback khác nhau

| Thay đổi gây lỗi | Phục hồi trước mắt | Điều không được khôi phục tự động |
| --- | --- | --- |
| Exporter dừng metric cũ quá sớm | Bật lại old metric/dual-publish | Old metric samples đã không được ingest trong gap |
| Relabel rename làm collide series | Rollback metric relabel và cô lập job | Dữ liệu lỗi đã ghi/duplicate errors trong quá khứ |
| Scrape 15s→60s làm `rate[1m]` rỗng | Trả interval về 15s hoặc sửa queries có review | Những điểm đã bỏ lấy mẫu ở interval 60s |
| Đổi label `team/cluster` làm routing sai | Restore contract/rules và Alertmanager route | Notifications đã lỡ hoặc silences đã match sai |

**Rollback khôi phục đường thu thập tương lai, không phải một phép “undo” toàn bộ lịch sử dữ liệu.**

### 16.2. Vì sao rollback exporter trước có thể gây No Data?

Giả sử:

```text
T0: exporter old-only; dashboards dùng old
T1: exporter dual; dashboards đã đổi sang new
T2: exporter new-only
T3: new exporter lỗi; rollback thẳng về old-only
```

Nếu dashboard đã chuyển hoàn toàn sang new, sau rollback T3 chúng có thể trả rỗng. Phải tính **version compatibility matrix**:

| Exporter | Consumer old-only | Consumer compatibility | Consumer new-only |
| --- | --- | --- | --- |
| Old-only | PASS | PASS nếu fallback cũ đúng | **FAIL** |
| Dual-publish | PASS | PASS nếu không đếm đôi | PASS |
| New-only | **FAIL** | PASS nếu new branch đúng | PASS |

Do đó **rollback exporter về một version dual-publish đã kiểm chứng** có thể an toàn hơn rollback trực tiếp tới old-only, tùy môi trường. Cần xác định đúng release artifact còn được hỗ trợ và mức chi phí của bridge.

### 16.3. Rollback cadence cũng cần xem rules

Nếu đã đổi Prometheus scrape lên 60s và sửa recording rule `rate[1m]` thành `rate[5m]`, sau đó rollback interval về 15s:

- `rate[5m]` vẫn có thể hoạt động nhưng phản ứng chậm hơn so với rule cũ.
- Nếu đổi tên record từ `rate1m` sang `rate5m`, consumers có thể phải quay lại hoặc tiếp tục dùng new name.
- TSDB vẫn có khoảng 60s sampling trong giai đoạn trước rollback.
- Grafana datasource Scrape interval/Min step có thể đang 60s, cần review lại.

Không coi một bước rollback interval là đủ để trả về **toàn bộ semantics đã có trước migration**.

### 16.4. Không xóa TSDB/PVC để “reset rename”

Việc thay schema có thể làm rất nhiều series mới nhưng **không phải nguyên nhân để xóa local TSDB**. Xóa PVC/block files có thể mất dữ liệu lịch sử, ảnh hưởng retention, backup và remote-write replay. Việc backfill/rewrite history yêu cầu quy trình data engineering riêng, không phải thao tác vận hành tức thời trên server đang chạy.

### 16.5. Rollback trigger dựa trên các tiêu chí rõ

Ví dụ:

```text
ROLLBACK IMMEDIATELY when:
  - P0 alert/critical SLO rule returns no data
  - target scrape DOWN due to sample/body limit after dual-publish
  - new schema silently undercounts by > agreed tolerance
  - unexpected cluster/tenant label collision or PII exposure
  - rule evaluation failures/missed iterations increase beyond policy
  - remote write lag/TSDB memory threatens availability
  - autoscaler custom metrics cannot be queried reliably
```

Ngưỡng số học cụ thể phải do SLO/on-call owner xác định **trước khi deploy**; không tự quyết ngưỡng trong lúc sự cố khi chưa đo baseline.

### 16.6. Mẫu rollback runbook

1. Ghi change ID, thời điểm, affected shards/targets.
2. Xác định fail gate và raw evidence (không lộ secret).
3. Dừng rollout/cleanup, giữ nguyên các artifacts điều tra.
4. Chọn **producer + consumer combination** đã kiểm chứng (ưu tiên dual bridge nếu cần).
5. Rollback qua GitOps/Operator source-of-truth theo quyền.
6. Xác minh generated config/reload, Targets và data samples.
7. Xác minh các P0/P1 rules và notification path.
8. Đo lại TSDB/remote write/cardinality, quan sát nhiều scrape cycles.
9. Ghi các đoạn historical gaps không thể khôi phục, liên hệ chủ sở hữu báo cáo/SLO.
10. Viết regression test để thất bại không lặp lại.

### 16.7. Khi nào không nên rollback ngay?

Nếu producer và consumers đã hoàn toàn new-only nhiều tuần, việc quay về old-only có thể phá nhiều consumers hơn lỗi hiện tại. Có thể cần một **forward fix** hoặc tạm bật compatibility alias tại nguồn. Quyết định dựa trên **version compatibility matrix và blast radius**, không phải mặc định “revert git commit gần nhất” luôn an toàn.

## 17. Kiểm thử thay đổi bằng promtool: một bộ fixture cũ → canary → mới

### 17.1. Mục tiêu kiểm thử

Chúng ta muốn chứng minh:

- Một producer old-only vẫn được consumer **compatibility** tính đúng.
- Khi một Pod đã new-only còn một Pod old-only, không **undercount**.
- Khi cả hai Pods chuyển sang new-only, kết quả đúng.
- Trong khoảng dual-publish, không cộng cùng dữ liệu hai lần.
- Alert “new metric chưa xuất hiện” chỉ hữu ích trong giai đoạn kiểm tra onboarding, không được coi là lỗi production mãi mãi trước migration.

### 17.2. Sơ đồ ba file trong lab

```text
monitoring/
├── prometheus.yml
├── rules/
│   └── checkout-compat.rules.yml
└── tests/
    └── checkout-compat.test.yml
```

Đây là **cấu trúc minh họa** cho người học tự tạo trong sandbox được phép, không phải files bài học này đã tạo trong workspace.

### 17.3. Standalone rule file

Giả sử metric cũ và mới đều là **Gauge “inflight requests”**, với đúng **một series cho mỗi service+instance**, không có `route/status/tenant` labels khác:

```yaml
groups:
  - name: checkout-metric-compat
    interval: 1m
    rules:
      - record: service:checkout_active_requests:sum
        expr: |
          sum by (service) (
            checkout_active_requests{service="checkout"}
            or on (service, instance)
            checkout_inflight_requests{service="checkout"}
          )

      # Chỉ dùng ở giai đoạn cần kiểm chứng onboarding metric mới.
      - alert: CheckoutNewMetricAbsent
        expr: absent(checkout_active_requests{service="checkout"})
        for: 2m
        labels:
          severity: warning
          team: observability
```

Giải thích:

- `checkout_active_requests` là **name mới**; `checkout_inflight_requests` là name cũ.
- Toán tử `or on(service,instance)` ưu tiên left/new theo khóa định danh mỗi instance, chỉ lấy old nếu new chưa có **ở instance đó**.
- `sum by(service)` sau khi đã coalesce giúp service total không đếm đôi.
- Cách này **không an toàn** nếu một phía có nhiều series cùng service+instance (ví dụ route/status khác nhau) hoặc semantics khác; phải mở rộng matching keys và unit tests.
- Alert `CheckoutNewMetricAbsent` sẽ firing khi **toàn bộ** new metric vắng, không phát hiện một instance duy nhất thiếu new metric khi instance khác còn. Nó phải được **tắt/điều chỉnh phù hợp từng rollout stage**.

### 17.4. Unit-test fixture đầy đủ

Giả định các lần đánh giá và input cách nhau 1 phút. Hai instances `a` và `b` lần lượt chuyển sang new metric tại t=3m và t=5m.

```yaml
rule_files:
  - ../rules/checkout-compat.rules.yml

evaluation_interval: 1m

tests:
  - name: mixed-schema-rolling-upgrade
    interval: 1m
    input_series:
      - series: 'checkout_inflight_requests{service="checkout",instance="a"}'
        values: '2x8'
      - series: 'checkout_inflight_requests{service="checkout",instance="b"}'
        values: '5x8'
      - series: 'checkout_active_requests{service="checkout",instance="a"}'
        values: '_ _ _ 3x5'
      - series: 'checkout_active_requests{service="checkout",instance="b"}'
        values: '_ _ _ _ _ 6x3'

    promql_expr_test:
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 0m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 7
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 3m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 8
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 5m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 9
      - expr: 'service:checkout_active_requests:sum{service="checkout"}'
        eval_time: 8m
        exp_samples:
          - labels: 'service:checkout_active_requests:sum{service="checkout"}'
            value: 9

    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutNewMetricAbsent
        exp_alerts: []
      - eval_time: 2m
        alertname: CheckoutNewMetricAbsent
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
              team: observability
      - eval_time: 3m
        alertname: CheckoutNewMetricAbsent
        exp_alerts: []
```

**Đây là fixture được viết dựa trên Prometheus rule unit test syntax**, chưa được chạy bằng promtool ở nhiệm vụ biên soạn tài liệu này. Khi dùng trong repo thật, kiểm tra với binary tương thích Prometheus server target, không tự tuyên bố PASS nếu chưa chạy.

### 17.5. Tính tay từng mốc

| Time | Old a | Old b | New a | New b | Rule output | Giải thích |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 0m | 2 | 5 | – | – | 7 | Old a + old b |
| 1m | 2 | 5 | – | – | 7 | Alert new absent pending |
| 2m | 2 | 5 | – | – | 7 | Alert new absent firing |
| 3m | 2 | 5 | 3 | – | 8 | New a + old b |
| 4m | 2 | 5 | 3 | – | 8 | Không cộng old a |
| 5m | 2 | 5 | 3 | 6 | 9 | New a + new b |
| 8m | 2 | 5 | 3 | 6 | 9 | Dual schema coexist, không double |

Trong fixture có old data tiếp tục đến t=8m để mô phỏng dual-publish. Series mới chỉ đến dần, và phép `or on(service,instance)` bỏ old phiên bản của instance đã có new. Đây là **một mẫu coalescing trên Gauge**; với Counter phải `rate()` trước rồi mới coalesce.

### 17.6. Một anti-pattern mà unit test phải bắt

Nếu sửa rule thành:

```promql
sum by (service) (checkout_active_requests)
or
sum by (service) (checkout_inflight_requests)
```

tại t=3m, nhánh new có value 3 cho service và khiến aggregate old (7) bị bỏ. Kết quả chỉ 3 thay vì **8**, nên test expected 8 phải FAIL. Đây là bằng chứng rằng thử **mixed rollout** phát hiện lỗi mà test old-only/new-only riêng rẽ không phát hiện.

Nếu dùng:

```promql
sum by (service) (
  checkout_active_requests
  or checkout_inflight_requests
)
```

không có matching keys rõ, tùy label sets và metric names sẽ có rủi ro lặp/under-count; vẫn cần canonical identity và test cụ thể.

### 17.7. Chạy bộ kiểm thử trong lab

```bash
cd monitoring

promtool --version
promtool check rules rules/checkout-compat.rules.yml
promtool test rules tests/checkout-compat.test.yml
```

Với `prometheus.yml` đã tham chiếu rules:

```bash
promtool check config prometheus.yml
```

Khi CI dùng `--lint=all --lint-fatal`, lint errors phải chặn deploy. Tránh chạy test trên production TSDB: `promtool test rules` dùng fixture offline.

### 17.8. Bộ test cho Counter rename nên làm gì thêm?

Trong migration Counter:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
  or on (cluster, namespace, service, instance, route, status)
  rate(checkout_http_requests_total[5m])
)
```

Chỉ đúng khi **old/new labels đã chuẩn hóa**, các matching keys unique ở từng series và metric meanings bằng nhau. Các fixtures cần:

- Counter tăng đều, Counter reset, restart đúng lúc cutover.
- New series ban đầu chỉ có 1 sample → `rate` chưa xuất hiện; fallback old hoạt động.
- Partial rollout theo instance/route/status.
- Một target scrape fail/stale, new series hết mẫu.
- Remote write lag hoặc timing gap.
- Labels `cluster/namespace` khác nhau nhưng instance name trùng.
- Unit conversion nếu metric không đơn thuần rename.

**Không dùng một Gauge fixture pass làm bằng chứng tất cả Counter/histogram migrations đều an toàn**.

### 17.9. Negative tests cho alert/silence routing

Viết fixture cho:

- Nhãn `team="checkout"` còn trong output hay bị bỏ?
- Alert `for: 5m` có reset vì no data sau rename không?
- `absent(new_metric)` có hết firing khi ít nhất một target bắt đầu xuất new metric không?
- Route `severity=page` có giữ nguyên khi recording rule label set đổi?
- Alert label `cluster/region` có bị mất khiến grouping sai không?

Prometheus rule test chỉ đánh giá rule logic/labels/annotations; delivery/silences phải kiểm tra bằng Alertmanager tests riêng trong staging.

## 18. Lab read-only: lập impact report cho thay đổi metric, nhãn và scrape cadence

**Mục tiêu:** người học lập một **hồ sơ đánh giá ảnh hưởng**, sử dụng các API/PromQL read-only có scope hẹp và fixture offline cho những điều chưa được phép thay đổi. Trong bài soạn này không có kết nối tới Prometheus thật và không sửa cấu hình hoặc tạo tải trên production.

### 18.1. Bước 1 — Xác định phạm vi thay đổi

Fixture:

```text
Service:              checkout
Namespace:            shop
Cluster:              lab-east
Old metric:           checkout_http_requests_total
New metric:           checkout_requests_total
Label mapping:        code -> status
Old scrape interval:  15s
New scrape interval:  60s
Type/unit:            Counter / requests
Targets:              20
Consumers:            SLO, on-call dashboard, 5xx alert, remote write
```

Ghi file/revision/owner của producer, Prometheus, Grafana, rules và remote backend. Không giả định metric thực đã tồn tại ở bất kỳ endpoint nào.

### 18.2. Bước 2 — Kiểm tra version và quyền

Trong lab được phép:

```http
GET /api/v1/status/buildinfo
```

Xác nhận Prometheus/Operator/Grafana versions để biết schema config, labels và native histogram support. Nếu không có API quyền đọc, đánh dấu `NOT TESTED`, không suy từ Helm values cũ.

### 18.3. Bước 3 — Đọc scrape interval hiệu lực

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] |
      select(.labels.job == "checkout-api") |
      {scrapePool, scrapeUrl, scrapeInterval, scrapeTimeout,
       health, lastError, labels}'
```

Host localhost chỉ là endpoint lab giả định. Kiểm tra `scrapeInterval` từ **target đang chạy**, không mặc định job dùng `global.scrape_interval`.

### 18.4. Bước 4 — Đọc cấu hình runtime

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml'
```

**Chỉ lưu phần cần thiết đã redact**: job intervals, rule_files, relabeling, selectors. Config output có thể chứa metadata/đường dẫn nhạy cảm, không đưa nguyên file vào ticket/public logs.

### 18.5. Bước 5 — Lấy baseline old/new series counts

```promql
count(checkout_http_requests_total{service="checkout"})
```

```promql
count(checkout_requests_total{service="checkout"})
```

Ghi thời điểm query, cluster/job/instance scope. Trước change, new có thể rỗng; sau canary, counts phải phù hợp rollout coverage. Không coi zero result là history đã mất.

### 18.6. Bước 6 — So key/value labels

```promql
count by (service, instance, code) (
  checkout_http_requests_total{service="checkout"}
)
```

```promql
count by (service, instance, status) (
  checkout_requests_total{service="checkout"}
)
```

Đối chiếu mapping `code→status`, số routes/methods/status values, các instances có source mới, và có label không giới hạn như request ID/raw URL không. Hai series cùng tên và cùng labels nhưng từ các targets khác nhau có thể collision — kiểm tra target identity.

### 18.7. Bước 7 — So rates trên cùng cohort

Trong staging đã dual-publish:

```promql
sum by (service) (
  rate(checkout_http_requests_total{
    service="checkout",
    instance=~"canary-.*"
  }[5m])
)
```

```promql
sum by (service) (
  rate(checkout_requests_total{
    service="checkout",
    instance=~"canary-.*"
  }[5m])
)
```

Chỉ dùng regex `instance=~"canary-.*"` nếu **thật sự có naming convention đó**. Nếu labels có Pod/replica ID khác, chọn cohort thông qua label ổn định và đã được review. Không so canary new với total old toàn cluster.

### 18.8. Bước 8 — Tính mẫu cho cửa sổ 1 phút và 5 phút

Với scrape 15s:

```text
Khoảng 1m thường có ~4 samples
Khoảng 5m thường có ~20 samples
```

Với scrape 60s:

```text
Khoảng 1m thường có ~1 sample
Khoảng 5m thường có ~5 samples
```

**Trả lời trên giấy:** `rate(...[1m])` ở 60s scrape thường rỗng vì cần ít nhất hai samples; `rate(...[5m])` có khả năng đủ hơn nhưng thay đổi độ nhạy với spikes. Không cần cố tạo missed scrapes trên production để chứng minh.

### 18.9. Bước 9 — Kiểm tra Grafana Query Inspector

Với panel có:

```promql
rate(checkout_requests_total[$__rate_interval])
```

xem Query Inspector để biết Grafana đã thay biến thành `[1m]` hay `[4m]`/giá trị khác. Đối chiếu datasource Scrape interval, per-query Min step, panel width/step và actual Prometheus interval. Nếu không có quyền Grafana, ghi `NOT TESTED`.

### 18.10. Bước 10 — Kiểm tra rules và alerts

```http
GET /api/v1/rules
GET /api/v1/alerts
```

Đo:

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Kiểm tra các recording rules output còn có dữ liệu, labels và units đúng. Nếu một rule lỗi do missing metrics, không coi danh sách alerts rỗng là service healthy.

### 18.11. Bước 11 — Đo samples và Head series

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Ghi trước/sau trên **cùng shard/replica** và tương tự traffic profile. Không cộng hai HA replicas rồi gọi đó là unique series count.

### 18.12. Bước 12 — Tính chi phí canary/dual-publish trên giấy

Fixture:

```text
20 targets
Old 2.000 samples/target
Dual 4.000 samples/target
Scrape 15s before, 60s after
```

Tính:

```text
Old ingest = 20 × 2.000 / 15 ≈ 2.666,7 samples/s
Dual at 60s = 20 × 4.000 / 60 ≈ 1.333,3 samples/s
New-only at 60s = 20 × 2.000 / 60 ≈ 666,7 samples/s
```

Dù dual vẫn giảm average samples/s so với old 15s, active series trong overlap có thể cao hơn. Nếu `sample_limit=3000`, mỗi dual target với 4.000 samples có thể **scrape fail hoàn toàn**. Không thay limits trong production để test giả thuyết.

### 18.13. Bước 13 — Unit test offline cho partial rollout

Trong **sandbox riêng được phép**, tạo fixture theo mục 17.3–17.4 và chạy:

```bash
promtool --version
promtool check rules rules/checkout-compat.rules.yml
promtool test rules tests/checkout-compat.test.yml
```

Kỳ vọng lý thuyết output `7,8,9,9` tại 0m/3m/5m/8m. Đây là kiểm thử **Gauge migration**: không áp cùng expression cho Counter mà chưa thêm `rate()` và kiểm tra labels/keys. Trong nhiệm vụ biên soạn này, chưa thực thi promtool.

### 18.14. Bước 14 — Kiểm tra rollback compatibility

Trên giấy, điền ma trận:

| Producer release | Old-only consumer | Compatibility | New-only consumer |
| --- | --- | --- | --- |
| Old-only | PASS | PASS nếu fallback | FAIL |
| Dual | PASS | PASS nếu no double | PASS |
| New-only | FAIL | PASS nếu new branch | PASS |

Chọn rollback target có khả năng chạy cùng **phiên bản consumers thực sự đang deploy**. Ghi Git SHA/image/chart revision và quyền người chịu trách nhiệm. Không thử rollback một hệ thống không thuộc phạm vi được cấp phép.

### 18.15. Bước 15 — Báo cáo nghiệm thu

```text
CHANGE_ID: CHG-CHECKOUT-METRIC-2026
SERVICE: checkout
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LANG: vi
OLD_METRIC:
NEW_METRIC:
OLD_LABELS:
NEW_LABELS:
OLD_SCRAPE:
NEW_SCRAPE:

SOURCE_OWNER:
PROMETHEUS_OWNER:
SLO_ALERT_OWNER:
GRAFANA_OWNER:
REMOTE_CONSUMER_OWNER:

CONFIG_EFFECTIVE: PASS/FAIL/NOT TESTED
SERIES_COVERAGE: PASS/FAIL/NOT TESTED
OLD_NEW_NUMERIC_DIFF: PASS/FAIL/N/A/NOT TESTED
RULE_UNIT_TESTS: PASS/FAIL/NOT TESTED
CRITICAL_ALERTS: PASS/FAIL/NOT TESTED
GRAFANA_RATE_INTERVAL: PASS/FAIL/NOT TESTED
TSDB_CARDINALITY_BUDGET: PASS/FAIL/NOT TESTED
REMOTE_BACKEND: PASS/FAIL/N/A/NOT TESTED
ROLLBACK_MATRIX: PASS/FAIL/NOT TESTED
SECURITY_PRIVACY: PASS/FAIL/NOT TESTED

EVIDENCE:
ROLLBACK_REVISION:
DEPRECATION_OWNER_DATE:
APPROVER:
```

**Không điền PASS cho bước chưa thực sự kiểm chứng.** Lab này chứng minh cách **đánh giá ảnh hưởng**, không có mục đích làm một Prometheus thật DOWN hoặc thử nghiệm tăng cardinality không kiểm soát.

## 19. Case study: sáu thay đổi đúng cú pháp nhưng sai tác động


### 19.1. Case A — Partial rollout làm SLO chỉ nhìn 10% traffic

**Bối cảnh giả định:** Checkout có 20 instances. Hai instances đã phát `checkout_requests_total`, 18 instances vẫn phát `checkout_http_requests_total`. Consumer sửa thành:

```promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
or
sum by (service) (
  rate(checkout_http_requests_total[5m])
)
```

**Quan sát:**

```text
Old total rate (all 20): ≈ 1.000 req/s
New rate (2 canaries):   ≈   100 req/s
Query with aggregate OR: ≈ 100 req/s
```

Giải thích: nhánh left/new có một series cho service Checkout; nhánh old aggregate có cùng label set nên bị loại. **Nhánh old vẫn chứa 18 instances chưa migrate nhưng kết quả bị mất toàn bộ** ở mức aggregate.

**Hệ quả:** SLO request denominator giảm, error ratio bị bóp méo, Grafana tưởng traffic giảm 90%, autoscaler có thể giảm replicas.

**Cách sửa:**

1. Kiểm tra old/new coverage theo instance và route/status.
2. Nếu metric names chỉ khác nhau, canonical labels/units đúng, coalesce **trước aggregation** bằng `or on(keys)`.
3. Nếu label key `code→status` đã đổi, normalize có kiểm soát, rồi mới coalesce.
4. Không cộng old+new trực tiếp khi một instance dual-publish.
5. Thêm unit test cho **mixed rollout**, không chỉ old-only/new-only.

**Gate:** trong canary, compare một tập identical target keys và kết quả service total; nếu lỗi vượt mức chấp nhận, rollback consumers trước khi ảnh hưởng SLO.

### 19.2. Case B — Đổi scrape 15s → 60s khiến alert P0 im lặng

**Bối cảnh:** Prometheus Operator thay ServiceMonitor:

```yaml
endpoints:
  - port: metrics
    interval: 60s
    scrapeTimeout: 10s
```

Alert cũ:

```promql
sum by (service) (
  rate(checkout_requests_total{status=~"5.."}[1m])
) > 20
```

**Quan sát:**

```text
Target up=1
ScrapeInterval=60s
Raw checkout_requests_total exists
Alert result: empty vector
No firing notifications
```

Lý do: `rate(...[1m])` thường không có hai samples với scrape 60s. Alert condition không true cũng không false với value 0, mà **series có thể không xuất hiện**.

**Sai cách:** thêm `or vector(0)` và coi No Data là 0 errors; hoặc tăng alert `for` từ 5m lên 30m mà không sửa rate window.

**Cách sửa:**

1. Đo sample spacing và chọn range window phù hợp (ví dụ `[5m]` khi scrape 60s).
2. Review lại detection latency và khả năng bắt spike, chấp nhận giảm độ nhạy hay trả về scrape 15s nếu SLO yêu cầu.
3. Cập nhật Grafana datasource Scrape interval/Min step và test Query Inspector.
4. Cập nhật recording rules nếu tên chứa `rate1m` và expression được đổi semantic window.
5. Kiểm tra P0 alert firing fixture và rule evaluation health trước/đến sau cutover.

**Gate:** không được triển khai cadence mới nếu P0 alert input trở thành vector rỗng hoặc không đạt detection SLO.

### 19.3. Case C — Thêm label `order_id` làm sample limit phá toàn bộ scrape

**Bối cảnh:** SDK thêm:

```text
checkout_requests_total{service="checkout",route="/orders",order_id="10392"}
checkout_requests_total{service="checkout",route="/orders",order_id="10393"}
...
```

Samples per target tăng từ 7.000 lên 30.000. Job có:

```yaml
sample_limit: 10000
```

**Quan sát:** exporter vẫn trả HTTP 200, nhưng Targets `lastError` báo vượt sample limit và `up=0`, làm **cả metrics quan trọng** không được ingest ở lần scrape lỗi.

**Nguyên nhân gốc:** unbounded label cardinality. Giới hạn mẫu chỉ là fail-safe, không giải quyết exporter generate quá nhiều series.

**Cách sửa:** bỏ `order_id` khỏi metric labels, dùng route template và tracing/logs theo privacy policy; đo lại sample count/Head series/response bytes, không tự nâng sample limit lên vài triệu. Với dual-publish trong giai đoạn đổi tên, phải cộng chi phí của cả hai schema.

**Gate:** không cho phép new dynamic labels chứa PII/request IDs; cardinality và sample limit có headroom dựa baseline.


### 19.4. Case D — Đổi histogram milliseconds sang seconds làm p95 “tăng 1000×”

**Bối cảnh:** exporter đổi tên:

```text
checkout_duration_milliseconds_bucket{le="500"} ...
            ↓
checkout_duration_seconds_bucket{le="500"} ...
```

Nhưng `le="500"` vẫn là giá trị **500 milliseconds** cũ, trong khi dashboard ghi “seconds”. Một panel:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
```

trả con số có thể quanh 500 theo **numeric bucket boundaries**, bị diễn giải thành 500 giây.

**Cách sửa:** đổi boundaries tại instrumentation/exporter theo seconds (ví dụ `le="0.5"` thay vì `500`), đồng bộ `_sum/_count`, version schema và test histogram quantile với dữ liệu đối chứng. Nếu cần workaround để vẽ lịch sử cũ, lấy quantile tính trên bucket ms rồi chia **kết quả cuối** cho 1000.

**Gate:** không chỉ kiểm tra metric name; phải xác minh unit/type/bucket definitions và SLO threshold.

### 19.5. Case E — Đổi `external_labels.cluster` ảnh hưởng HA remote query

**Bối cảnh:** hai Prometheus replicas gửi dữ liệu về backend, trước dùng `cluster="east"`, sau chỉ một replica đổi thành `cluster="prod-east"`:

```text
prometheus-A: cluster="prod-east", replica="a"
prometheus-B: cluster="east",      replica="b"
```

**Quan sát:** local dashboards trên Prometheus A và B có vẻ bình thường; remote query backend có thể thấy dữ liệu của **hai cluster identities** và không còn dedup theo policy đã cấu hình.

**Hệ quả:**

- Query `cluster="east"` không thấy data A mới.
- Query không lọc cluster có thể double-count hai replicas.
- HA dedup/grouping hoặc alert routing khác nhau.
- Historical reports chia thành hai nhãn cluster trước/sau.

**Cách xử lý:** quản lý `external_labels` như identity schema riêng; test trên actual remote backend, đảm bảo **hai replicas thay đổi đồng bộ** theo chiến lược canary/HA được phê duyệt; tránh gom nhầm cluster thật khác nhau trong query normalization.

**Gate:** remote dedup/tenant routing, alert labels và query results PASS ở cả nguồn local và backend.

### 19.6. Case F — Đổi recording rule name nhưng bỏ quên autoscaler

**Bối cảnh:** nhóm Platform thay:

```text
service:checkout_queue_depth:sum
            ↓
service:checkout_pending_jobs:sum
```

Dashboard đã được cập nhật; Prometheus `/rules` không báo lỗi. Nhưng một KEDA scaler/adapter vẫn query metric cũ.

**Hệ quả:** autoscaler có thể nhận No Data, ngừng scaling theo queue depth hoặc chuyển sang fallback policy; hành vi thực phụ thuộc adapter/scaler.

**Cách sửa:** đưa autoscalers vào dependency inventory, dùng versioned rule alias có chủ đích, chạy canary custom/external metric query và phân loại fallback. Không coi việc dashboard xanh là đủ để loại recording rule cũ.

### 19.7. Bảng phân biệt các case

| Case | Thay đổi | Trục hỏng chính | Bằng chứng cần |
| --- | --- | --- | --- |
| A | Old/new metric cùng tồn tại một phần | Aggregation undercount | Per-instance coverage và numeric test |
| B | Scrape 15s → 60s | Rate window thiếu mẫu/alert rỗng | Effective scrape interval, rate window, alert test |
| C | Nhãn `order_id` | Cardinality, sample limit, PII | Scrape count, Head series, label values |
| D | ms → seconds histogram | Sai đơn vị và bucket schema | Numeric conversion/unit test |
| E | External cluster label | Remote identity/dedup/HA | Downstream query và replica labels |
| F | Recording rule rename | Consumer máy chưa migrate | Autoscaler/adapter query evidence |

**Kết luận:** một biểu thức PromQL có thể parse hợp lệ và target có thể `up=1` nhưng một thay đổi schema/cadence vẫn gây lỗi nghiêm trọng. Vì vậy luôn kiểm thử **tác động đến người sử dụng dữ liệu**, không chỉ kiểm tra dữ liệu thô có tồn tại.


## 20. Bài tập vận dụng có đáp án

### Bài 1 — Metric name có phải chỉ là tên hiển thị?

Hai samples giống labels nhưng metric names là `checkout_http_requests_total` và `checkout_requests_total`.

**Đáp án:** Là **hai series identities khác nhau**. Prometheus không tự nối lịch sử của tên cũ và tên mới. Dashboards/rules phải dùng đúng names hoặc compatibility logic có kiểm chứng.

### Bài 2 — Rename metric có xóa dữ liệu cũ?

Sau đổi tên, instant query old metric trả rỗng, người dùng cho rằng old history đã mất.

**Đáp án:** Không nhất thiết. Historical TSDB blocks vẫn có thể chứa samples old metric trong thời gian retention. Instant query sau staleness không trả value hiện tại, nhưng range query về thời kỳ cũ vẫn có thể tìm history. New name không tự có samples trước cutover.

### Bài 3 — Đổi `code` sang `status`

Query cũ:

```promql
rate(checkout_requests_total{code=~"5.."}[5m])
```

Exporter mới chỉ có `status`.

**Đáp án:** Query có thể rỗng dù metric vẫn được ingest. Sửa selector thành `status=~"5.."` và kiểm tra các aggregations, joins, alert templates và Grafana variables dùng `code`.

### Bài 4 — Rename giá trị nhãn

Label `status="HTTP_503"` chuyển thành `status="503"`, nhưng rule dùng `status="HTTP_503"`.

**Đáp án:** Rule có thể im lặng vì selector không match. Phải ghi mapping label values trong contract và update consumers, không chỉ key names.

### Bài 5 — Thêm nhãn `tenant` với 20 giá trị

Một Counter có 50 instances, 10 routes, 5 status codes, 4 methods. Giả định mọi tổ hợp xuất hiện.

**Đáp án:** Trước: `50×10×5×4 = 10.000 series`. Sau thêm 20 tenant values: upper bound `200.000 series`, gấp 20 lần. Đây là upper bound, không bảo đảm mọi series tồn tại.

### Bài 6 — Classic histogram bội số

Một histogram có 10 finite bucket boundaries cho 10.000 label combinations. Bao nhiêu series tối đa nếu mọi tổ hợp được phát?

**Đáp án:** 10 finite buckets + bucket `+Inf` + `_sum` + `_count` = 13 series/tổ hợp → `130.000 series`. Thêm 20 tenant values làm upper bound ≈ 2,6 triệu.

### Bài 7 — Bỏ `instance` trước ingest

Hai Pods phát cùng Counter tên và labels, chỉ khác `instance`. Team dùng `labeldrop(instance)`.

**Đáp án:** Hai sources có thể đụng output identity, tạo duplicate/out-of-order samples hoặc số liệu sai. Giữ nhãn định danh ở nguồn; tổng hợp sau khi tính `rate()` theo từng series.

### Bài 8 — `honor_labels` đổi từ false sang true

Exporter và Prometheus đều cung cấp label `job`.

**Đáp án:** Conflict resolution đổi; với false exporter job có thể thành `exported_job`, còn true giữ giá trị exporter. Có thể đổi series identity, PromQL filters và routing. Phải đo effective labelsets trước/sau.

### Bài 9 — `external_labels.cluster` ảnh hưởng gì?

Local dashboards vẫn bình thường nhưng remote backend thấy hai cluster values sau change.

**Đáp án:** External labels dùng khi giao tiếp bên ngoài như remote write/federation/alerts; đổi cluster value có thể split identity/HA dedup. Local TSDB queries không tự có cùng behavior. Kiểm tra đúng backend/replica scope.

### Bài 10 — Dual-publish nhưng không tính cost

Mỗi target có 2.000 samples trước, 4.000 trong dual-publish. Scrape interval không đổi.

**Đáp án:** Average sample ingestion của job có thể gần gấp đôi nếu targets/traffic như nhau; exporter CPU/body, Head series/remote write cũng có thể tăng. Không mặc định khả năng tương thích là miễn phí.

### Bài 11 — Old và new Counter cùng dữ liệu được cộng

```promql
sum(rate(old_requests_total[5m]))
+
sum(rate(new_requests_total[5m]))
```

**Đáp án:** Trong dual-publish, hai metrics có thể đếm cùng requests, gây double counting gần 2×. Phải chọn source duy nhất ở mỗi identity hoặc coalesce trước aggregation.

### Bài 12 — Aggregate `or` trong canary 10%

Old service total = 1.000 req/s trên toàn bộ instances, new = 100 req/s từ 10% canary instances.

**Đáp án:** `sum(rate(new[5m])) or sum(rate(old[5m]))` có thể trả khoảng **100 req/s**, bỏ hoàn toàn old aggregate vì left tồn tại. Coalesce theo identity trước aggregation hoặc dùng rollout gate old-only/new-only rõ ràng.

### Bài 13 — `or on(service,instance)` có luôn an toàn?

Metric có thêm `route` và `status`; nhiều series trong cùng service+instance.

**Đáp án:** Không. Khóa chỉ service+instance không còn đủ phân biệt route/status; có thể suppress các old series chưa được new thay thế. Cần keys đúng granularity và uniqueness, có labels đã normalize và test mixed rollout.

### Bài 14 — Counter reset và thứ tự aggregation

Nên dùng `rate(sum by(service)(requests_total)[5m])` hay `sum by(service)(rate(requests_total[5m]))`?

**Đáp án:** Dùng **rate per raw Counter series trước, rồi sum**. Aggregation Counter trước có thể che resets của từng instance; hơn nữa `rate` cần range vector và biểu thức sum instant phải dùng subquery nếu viết khác.

### Bài 15 — Metric đổi milliseconds sang seconds

Old `checkout_duration_milliseconds_sum=250000` với `count=1000`. New cần giá trị `_seconds_sum` bao nhiêu?

**Đáp án:** `250000/1000=250 seconds`, average `0.25 seconds/request`. Không chỉ rename metric name mà giữ numeric 250000.

### Bài 16 — Histogram bucket label `le`

Old bucket `le="500"` tính bằng milliseconds. New metric suffix `_seconds_bucket` nhưng vẫn giữ `le="500"`.

**Đáp án:** Schema sai đơn vị; `histogram_quantile` sẽ nội suy theo boundary numeric 500 và có thể bị hiểu là 500 giây. Cần exporter phát le=0.5 seconds hoặc tính quantile trên old ms rồi chia kết quả sau cùng cho 1000 như bridge.

### Bài 17 — Chuyển Counter thành Gauge

SDK đổi metric tích lũy thành “requests trong phút vừa qua” nhưng giữ tên `_total` và rule `rate()`.

**Đáp án:** Sai semantics; `rate()` chỉ đúng cho Counter cumulative. Cần tên/type/unit mới, thay đổi consumer calculation và test dữ liệu.

### Bài 18 — Số scrapes/ngày

Tính số scrapes lý thuyết một target mỗi 15s và mỗi 60s.

**Đáp án:** 86.400/15 = **5.760**; 86.400/60 = **1.440**. Nhịp mới chỉ bằng 1/4, bỏ qua failures/jitter.

### Bài 19 — Samples per second

500 targets, 2.000 samples/target/scrape, interval 15s và sau đổi 60s.

**Đáp án:** Trước ≈ **66.667 samples/s**; sau ≈ **16.667 samples/s**, giảm khoảng 75% nếu volume per scrape không đổi.

### Bài 20 — Active series có giảm 75% vì scrape chậm hơn không?

**Đáp án:** Không. 500 targets × 2.000 series/target vẫn có thể xấp xỉ **1 triệu active series**. Samples/s giảm nhưng Head series, label cardinality và per-series memory không tự giảm tương ứng ngay.



### Bài 21 — Vì sao `rate(counter[1m])` rỗng sau đổi scrape 60s?

**Đáp án:** Window 1 phút thường chỉ chứa khoảng **một sample** khi scrape mỗi 60 giây, trong khi `rate` cần ít nhất hai samples. Không coi vector rỗng là rate=0 hoặc chứng cứ service khỏe.

### Bài 22 — Tính `$__rate_interval` của Grafana

Scrape thực 60s, Grafana `$__interval=30s`, Grafana đã cấu hình đúng scrape interval 60s.

**Đáp án:** `max(30+60,4×60)=max(90,240)=240s=4m`. Nếu Grafana vẫn dùng scrape interval 15s, biến có thể thành 60s và thiếu samples.

### Bài 23 — Dùng `$__rate_interval` trong recording rule

Một rule YAML chứa `rate(checkout_requests_total[$__rate_interval])`.

**Đáp án:** Không phù hợp: `$__rate_interval` là biến **Grafana** nội suy; Prometheus rules dùng literal duration được review, ví dụ `[5m]`.

### Bài 24 — Scrape timeout hợp lệ?

Đổi scrape interval thành 5s nhưng giữ `scrape_timeout=10s`.

**Đáp án:** Không hợp lệ vì timeout lớn hơn scrape interval. `promtool check config`/Operator validation nên chặn; cần điều chỉnh timeout và exporter resource budget.

### Bài 25 — Đổi scrape interval và evaluation interval có giống nhau?

Global evaluation 30s, ServiceMonitor override scrape 60s.

**Đáp án:** Không. Targets scrape mỗi 60s, rule groups đánh giá theo group/global evaluation interval của chúng (ở ví dụ 30s), trừ khi được override. Đổi scrape không tự đổi rule evaluation cadence.

### Bài 26 — Alert `for` có tự đếm thêm khi metric biến mất không?

Alert cần condition đúng 5m, nhưng sau rename input query trở thành vector rỗng.

**Đáp án:** Không. Khi expression không còn trả series, alert pending có thể bị reset/biến mất theo rule semantics; không tự coi missing là true hoặc zero. Phải kiểm tra target/metric freshness và alert unit tests.

### Bài 27 — Recording rule tên `rate1m` nhưng expr đổi `[5m]`

**Đáp án:** Đó là semantic change bị giấu trong tên; consumers có thể hiểu sai độ phân giải. Nên dùng record name mới hoặc versioning contract có review, cập nhật SLO/dashboard/alert consumers và mô tả khoảng chuyển đổi.

### Bài 28 — Remote HA dedup bị ảnh hưởng bởi label rename

Hai replicas dùng `cluster="east"` và `cluster="prod-east"` sau deploy không đồng bộ.

**Đáp án:** Backend có thể coi chúng là hai cluster identities và không dedup đúng, gây double-count/query filter mất series. Đổi external labels phải có kế hoạch HA/cross-backend, không chỉ kiểm tra local Prometheus.

### Bài 29 — Autoscaler phụ thuộc metric cũ

Dashboard đã đổi tên recording rule, nhưng KEDA scaler chưa đổi.

**Đáp án:** Đó là **machine consumer** phải có trong dependency inventory. Kiểm tra adapter/KEDA query và fallback, duy trì alias có giới hạn hoặc đồng bộ release; không kết luận thành công chỉ vì Grafana xanh.

### Bài 30 — Dual-publish vượt `sample_limit`

Một target cũ phát 7.000 samples, dual lên 12.000; `sample_limit=10000`.

**Đáp án:** Toàn bộ scrape có thể fail sau metric relabeling, không phải 10.000 mẫu đầu vẫn được ghi. Sửa source/cardinality hoặc budget được quản trị trước khi triển khai dual-publish.

### Bài 31 — Cách so old/new rates trong canary

Old query lấy 20 instances, new query lấy 2 canary instances.

**Đáp án:** Không thể yêu cầu total rates bằng nhau khi cohort khác. So **cùng canary instance set, cùng thời gian, cùng unit/labels**, hoặc dùng coalescing per identity có test.

### Bài 32 — Kết quả fixture migration theo t=0m/3m/5m

Old gauges: a=2, b=5; new a=3 từ 3m, new b=6 từ 5m. Recording rule ưu tiên new theo `or on(service,instance)` trước `sum by(service)`.

**Đáp án:** 0m → **7**; 3m → **8** (new a + old b); 5m → **9** (new a + new b). Tại 8m vẫn **9**, không cộng cả old và new.

### Bài 33 — `absent(new_metric)` phát hiện mọi Pod thiếu metric mới không?

New metric bắt đầu có series ở canary instance a; instance b vẫn old-only.

**Đáp án:** Không. `absent(new_metric)` thường rỗng khi **ít nhất một** matching series đã xuất hiện. Cần per-expected-instance inventory hoặc so set of identities để phát hiện b chưa migrate.

### Bài 34 — Rollback exporter về old-only trong khi dashboard new-only

**Đáp án:** Dẫn tới No Data. Trước rollback phải chọn **producer–consumer compatibility pair**; có thể rollback về phiên bản dual-publish đã kiểm chứng hoặc quay lại query compatibility cùng lúc. Rollback không tự khôi phục các samples lịch sử đã bỏ qua.

### Bài 35 — Trình bày đầy đủ quy trình đánh giá một thay đổi

Một đề xuất đổi tên Counter, đổi `code→status` và đổi scrape 15s→60s.

**Đáp án:**

1. Lập contract old/new về name/type/unit/labels/values/cadence.
2. Inventory tất cả consumers: critical alerts/SLO, Grafana, remote/federation, autoscaling, scripts/runbooks.
3. Đo baseline: series/samples/s, scrape duration, rules, target health, dashboard freshness.
4. Tính cadence 15→60 giảm samples/s nhưng gây nguy cơ `rate[1m]` rỗng/alert trễ.
5. Test labels `code/status` và matching/aggregation theo identity, kiểm tra không có PII/cardinality explosion.
6. Thiết kế dual-publish/compatibility có hạn; tránh duplicate và partial rollout undercount.
7. Test PromQL, rules, negative scenarios và alerts trong staging bằng fixture.
8. Canary có comparability/rollback, đánh giá TSDB/remote write budget và SLO.
9. Migrate consumers theo ownership, review Grafana interval và alert routes.
10. Cutover theo gates; ngừng old schema chỉ sau deprecation sign-off.
11. Hậu kiểm runtime, dữ liệu lịch sử và báo cáo khoảng gap; ghi regression tests và rollback plan.

**Tiêu chí đạt:** không mất critical observability, không sai unit/rate/labels, không vượt cost/security limits và có bằng chứng cho từng giai đoạn.


## 21. Checklist production: Go/No-go cho metric, label và cadence migration

Một change request chỉ được xem là đủ điều kiện khi có owner và bằng chứng, không chỉ một dòng “Prometheus config valid”.

### 21.1. Checklist chi tiết

| Hạng mục | Câu hỏi cần trả lời | Evidence/Owner |
| --- | --- | --- |
| Change ID | Có versioned change ticket/PR và diff? | Change manager |
| Metric contract | Old/new name, type, unit, labels, values đã ghi rõ? | Instrumentation owner |
| Semantic change | Đây có thật chỉ là rename không? | SDK/SRE reviewer |
| Counter behavior | Cumulative semantics, reset, timestamps có đổi? | Exporter test |
| Histogram buckets | `le`/`_sum/_count`, units và native support đúng? | Histogram test |
| Series identity | Rename/add/drop labels tạo identity mới nào? | Raw metrics comparison |
| Old history | Có plan query quá khứ/retention không? | TSDB owner |
| Critical consumers | Có danh sách P0/P1 rules/SLOs? | On-call/SLO owner |
| Recording rule names | Output name/aggregation labels đã version phù hợp? | Monitoring owner |
| Alert labels | Team/severity/cluster/route có giữ routing không? | Alertmanager owner |
| Silences/inhibit | Migrate matcher/grouping nếu label đổi? | Alertmanager owner |
| Dashboard panels | Queries/legends/units/No Data đúng? | Grafana owner |
| Grafana variables | Metric/label value selectors có được đổi? | Dashboard owner |
| Data source scrape | Grafana Scrape interval và Min step phù hợp? | Grafana owner |
| `$__rate_interval` | Query Inspector mở rộng thành duration đủ mẫu? | Panel test |
| PromQL rate windows | `[1m]` có còn ít nhất hai samples? | Query tests |
| Binary matching | `on/ignoring/group_left` keys đủ unique? | PromQL reviewer |
| Aggregation | Có đếm đôi/đếm thiếu khi dual-publish? | Mixed rollout fixture |
| Missing/stale | No Data có bị ngụy trang thành 0? | Negative test |
| `for`/evaluation | Detection latency/alert pending có còn đạt? | Alert unit test |
| Scrape interval | Job override và global default có được phân biệt? | Targets API |
| Scrape timeout | Effective timeout ≤ interval và có headroom? | Config validation |
| Rule evaluation | Group interval/query offset/dependencies hợp lý? | Rule config/runtime |
| Target discovery | ServiceMonitor/PodMonitor/Service ports vẫn match? | Operator/Targets |
| Target relabeling | `job/instance/cluster/namespace` identity không đổi ngoài chủ đích? | Target labels |
| Metric relabeling | Có duplicate/collision hoặc dừng old name sớm? | Raw/post-scrape samples |
| Sample limit | Dual-publish có vượt per-target limit? | `scrape_samples_*` |
| Body/label limits | Response bytes/number of labels có headroom? | Scrape lastError |
| Cardinality | Thêm label đã có upper bound/value set? | Count/TSDB metrics |
| Privacy | Không thêm ID/email/token/raw URL vào labels? | Security review |
| Total ingest | Samples/s trước/canary/dual/new-only đã dự toán? | Capacity model |
| Head series | Active/churn/peak memory được đo? | Self-monitoring |
| WAL/disk | Throughput/retention/PVC budget đủ? | Platform owner |
| Remote write | Queue/backlog/receiver quotas trong budget? | Remote backend owner |
| Federation | `match[]`/output labels không mất? | Federating query |
| HA labels | Replica/cluster dedup identity ổn? | Remote query verification |
| OTel translation | Semantic conventions, units, temporality đã xác nhận? | OTel owner |
| Micrometer/Spring | SDK/BOM/registry behavior hợp version? | App owner |
| Autoscaling | KEDA/HPA metrics adapter tiếp tục nhận schema? | Platform owner |
| CI coverage | `promtool check config/rules/test rules` thực sự chạy? | CI artifacts |
| Fixture old-only | Rule/consumer giữ giá trị đúng trên schema cũ? | Unit test |
| Fixture mixed | Mixed canary không double/undercount? | Unit test |
| Fixture new-only | Rule/consumer đúng sau retire old? | Unit test |
| Fixture absent/stale | P0 alert không im lặng khi series vắng? | Negative test |
| Unit conversion | Số liệu cũ/mới đối chiếu trên cùng samples/traffic? | Numerical test |
| Canary cohort | Scope đại diện và có label ổn định không tăng cardinality? | Rollout plan |
| Baseline | Có timeseries/traffic/rule alert metrics trước change? | Recorded dashboard |
| Data compare | Old/new same identity/time và tolerance hợp lý? | Query report |
| Go/no-go gates | Có FAIL trigger và quyền quyết định? | Change approval |
| Rollback | Revision/producer–consumer compatibility đã kiểm thử? | Rollback rehearsal |
| Deprecation | Có owner/date cho old schema và consumers sign-off? | Deprecation notice |
| Runtime effective | GitOps/Operator reconcile và config reload thành công? | Status API |
| Target health | `up`, lastError và scrape duration ổn định? | Targets API |
| Critical rules | Rule evaluation failures/missed iterations không tăng? | Rules/API/metrics |
| End-to-end alerts | Alertmanager routing/receiver đã kiểm tra? | Staging notification test |
| Post-change window | Có theo dõi qua nhiều scrape/eval cycles? | Monitoring evidence |
| Historical note | Những gaps/cutover boundaries được ghi lại? | Report/runbook |
| Final report | PASS/FAIL/NOT TESTED phản ánh bằng chứng thật? | Change manager |

### 21.2. Ma trận chọn phương án

| Loại thay đổi | Cách chuyển tiếp gợi ý | Điều phải tránh |
| --- | --- | --- |
| Đổi metric name, semantics giữ nguyên | Dual-publish time-limited hoặc coalescing per identity | Cộng hai Counter cùng requests |
| Đổi label key | Normalize tại nguồn/bridge có scope, update consumers | Xóa label định danh gây collision |
| Đổi label values | Explicit mapping, test selectors/regex | Coi `ERROR` và `error` giống nhau |
| Thêm low-cardinality label | Canary + head/series budget + label contract | Tưởng active history không split |
| Thêm high-cardinality ID | Không chấp nhận; sửa instrumentation | Chỉ tăng scrape interval/sample limit |
| Đổi units/type | Semantic version + numeric tests, new metric name | Rename số liệu mà không convert |
| Đổi histogram buckets | So quantile accuracy và labels `le` | So p95 như cùng phép đo không đổi |
| Scrape chậm hơn | Review `rate` window/Grafana/alert lag | Giữ `rate[1m]` khi scrape 60s |
| Scrape nhanh hơn | Benchmark exporter/network/ingest cost | Scrape 5s exporter cần 8s |
| Đổi evaluation interval | Test rule dependencies/for/freshness | Coi tự động bằng scrape interval |
| Đổi external labels | Remote backend/HA/tenant verification | Chỉ test local dashboard |
| Đổi recording rule name | Dual rule/consumer compatibility với budget | Bỏ autoscaler/remote consumers |

### 21.3. Mẫu quyết định Go/No-go

```text
CHANGE_ID:
CHANGE_OWNER:
TARGET_SERVICE:
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
CHAPTER: Quản lý thay đổi
LESSON: Đánh giá tác động khi đổi tên metric, nhãn hoặc chu kỳ thu thập

PRE_CHANGE_BASELINE:
OLD_METRIC/LABEL/UNIT/TYPE/SCRAPE:
NEW_METRIC/LABEL/UNIT/TYPE/SCRAPE:
CANARY_COHORT:
DUAL_PUBLISH_WINDOW:
NEW_SERIES_COVERAGE:
NUMERICAL_TOLERANCE_AND_RESULT:
SCRAPE_SUCCESS_AND_SAMPLES:
QUERY_WINDOW_AND_ALERT_DELAY:
GRAFANA_QUERY_INSPECTOR_RESULT:
RECORDING/ALERT_EVAL_ERRORS:
REMOTE_WRITE/TSDB_HEAD_BUDGET:
AUTOSCALER/FEDERATION_CHECK:
SECURITY/PRIVACY_REVIEW:
ROLLBACK_SOURCE_REVISION:
PRODUCER_CONSUMER_COMPATIBILITY:
DEPRECATION_OWNER_DATE:

STATIC_VALIDATION: PASS/FAIL/NOT TESTED
RULE_UNIT_TESTS: PASS/FAIL/NOT TESTED
MIXED_ROLLOUT_TEST: PASS/FAIL/NOT TESTED
P0_ALERT_CONTINUITY: PASS/FAIL/NOT TESTED
SLO_NUMERIC_ACCURACY: PASS/FAIL/NOT TESTED
DATA_FRESHNESS: PASS/FAIL/NOT TESTED
CARDINALITY_BUDGET: PASS/FAIL/NOT TESTED
REMOTE_BACKEND: PASS/FAIL/N/A/NOT TESTED
GRAFANA: PASS/FAIL/NOT TESTED
SECURITY: PASS/FAIL/NOT TESTED
ROLLBACK_READINESS: PASS/FAIL/NOT TESTED

DECISION: GO/NO-GO
APPROVER:
EVIDENCE_LINKS:
POST_CHANGE_MONITORING_OWNER:
```

**Không ghi GO khi một kiểm tra bắt buộc cho P0 đang NOT TESTED**, trừ khi quy trình risk acceptance do owner có thẩm quyền phê duyệt rõ ràng; không biến giả định thành kết quả runtime.

## 22. Tổng kết và nguồn tài liệu tham khảo

### 22.1. Năm câu hỏi luôn phải trả lời

1. **Đổi identity nào?** Metric name, label key, label value, unit/type, bucket schema hay cadence?
2. **Ai bị ảnh hưởng?** PromQL/recording/alerts, Grafana variables, SLO, remote/federation, autoscaling và API clients?
3. **Dữ liệu sai bằng cách nào?** Series split/stale, double-count, undercount, No Data, sai unit, mất spikes, thiếu samples cho `rate`?
4. **Phát hiện trước deploy ra sao?** Baseline, canary theo same cohort, unit tests old/dual/new, quota/cardinality và consumer sign-off?
5. **Khôi phục khi lỗi ra sao?** Producer–consumer compatibility matrix, GitOps rollback, hậu kiểm data/alerts, lịch sử không thể undo tự động?

### 22.2. Mô hình kết luận

```text
                    METRIC CHANGE CONTRACT
                                |
                  +-------------+-------------+
                  |             |             |
             Metric name      Labels       Scrape cadence
                  |             |             |
             New series     New labelset     Sample spacing
                  |             |             |
                History       Matching       rate/irate/gauge
                  |             |             |
                  +-------------+-------------+
                                |
                       Consumers + costs
                     rules / alerts / SLO
                     Grafana / remote / HPA
                                |
                      Canary + regression
                                |
                     Go/No-go + rollback
                                |
                     Runtime verification
```

**Không có một lệnh Prometheus duy nhất chứng minh một schema change là an toàn.** Kiểm tra parser/schema chỉ là một tầng; chất lượng vận hành phụ thuộc tính đúng của data contract, người tiêu thụ, giới hạn tài nguyên và bằng chứng sau deploy.

### 22.3. Tài liệu tham khảo chính thức

- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric names, đơn vị base units, labels và series identity/cardinality.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): hạn chế high-cardinality labels, chọn metrics phản ánh nghiệp vụ.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series identity, metric name và label dimensions.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, scrape diagnostics và sampling.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, relabeling, `honor_labels`, `external_labels` và scrape limits.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range selectors, lookback, instant series, staleness và query costs.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `irate`, `increase`, `absent`, `histogram_quantile` và reset handling.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `or`, `on/ignoring`, aggregation, matching keys, label behavior.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation interval, rule groups, query offset và output series.
- [Prometheus — Recording rule naming best practices](https://prometheus.io/docs/practices/rules/): `level:metric:operations`, aggregate/ratio semantics.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels, annotations và alert states.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): fixture, input_series, expected outputs/alerts và timestamps.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check config/rules/test rules, TSDB-related tools.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB Head/WAL/blocks, retention, recording rule backfill limitations.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query, query_range, targets, rules, runtime config và stats.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `Prometheus`, `ServiceMonitor`, `PodMonitor`, `PrometheusRule`, intervals/limits/selectors.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): reconciliation và generated configuration.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` formula, min step, scrape interval.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): datasource interval, query/editor configuration.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): No Data, scrape interval mismatch và rate windows.
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/): metric/attribute names và migration conventions theo version.
- [OpenTelemetry — Prometheus exporter](https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/prometheus/): mapping metrics và exporter semantics.
- [Kubernetes — Service/Pod and NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/service/): service discovery/port mapping trong các deployments Operator.

### 22.4. Điều kiện hoàn thành bài học

Người học có thể xem mình đã nắm chủ đề khi:

- Giải thích được vì sao rename tạo time series mới mà không tự nối history.
- Tính được chi phí samples/s trước/sau khi đổi cadence và nhận biết cardinality là trục khác.
- Chỉ ra lỗi double-count và undercount trong dual-publish, đặc biệt partial rollout.
- Biết vì sao `rate[1m]` có thể rỗng sau scrape 60s và xác minh `$__rate_interval` ở Grafana.
- Thiết kế được old-only/dual/new-only fixtures với matching keys đúng.
- Lập danh sách critical consumers, canary gates, deprecation owner và rollback matrix.
- Xác minh thay đổi trên runtime, không chỉ trên PR/Helm values.

**Kết luận cuối:** thay đổi metric name, labels hoặc scrape cadence là **thay đổi giao diện dữ liệu quan sát**, không phải thao tác thay một chuỗi. Một migration chỉ hoàn thành khi tính đúng dữ liệu, cảnh báo và SLO liên tục, chi phí nằm trong budget, mọi consumer quan trọng tương thích và có bằng chứng khôi phục nếu cần.
