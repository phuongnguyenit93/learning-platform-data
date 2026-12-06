# Kiểm tra sau triển khai bằng truy vấn chuẩn, đích thử nghiệm và hồ sơ vận hành

## Mục tiêu bài học và phạm vi thay đổi

Trong chương **Quản lý thay đổi** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nhiệm vụ quan trọng sau khi triển khai không chỉ là chứng minh Prometheus khởi động được. Một thay đổi có thể vượt qua kiểm tra YAML nhưng vẫn làm mất targets qua relabeling, đổi nhãn series, phát sinh duplicate time series, làm recording rules không còn dữ liệu, khiến Grafana hiển thị sai hoặc làm remote write chậm trễ. Vì vậy cần một **quy trình xác minh có thể lặp lại** với **truy vấn PromQL chuẩn**, **đích thử nghiệm có đầu ra dự đoán được** và **hồ sơ vận hành lưu đủ bằng chứng** để quyết định tiếp tục hay rollback.

Bài học giúp người học:

1. Xác định phạm vi, giả thuyết, rủi ro và tiêu chí chấp nhận của một thay đổi Prometheus.
2. Phân biệt **kiểm tra trước triển khai**, **xác minh cấu hình đã nạp**, **đích được scrape**, **series đã lưu**, **truy vấn/rules hoạt động** và **dịch vụ giám sát còn đáp ứng SLO**.
3. Xây một bộ **canonical queries** có nhãn, units, time window, đối chứng, expected results và điều kiện No data.
4. Thiết kế **canary/test target** không chứa dữ liệu nhạy cảm và không gây cardinality cao.
5. So sánh kết quả trước/sau triển khai với cùng time range, cùng datasource, cùng label identity và mô hình traffic hợp lệ.
6. Xác nhận relabeling, service discovery, scrape metrics, limits, recording/alerting rules, TSDB và đường remote write.
7. Kiểm Prometheus lifecycle/ready/config/rules endpoints đúng mục đích, không nhầm HTTP 200 với chất lượng dữ liệu.
8. Hiểu khác biệt giữa target `UP`, Counter mới chưa đủ samples cho `rate` và lỗi tự mất dữ liệu.
9. Lập hồ sơ thay đổi có phiên bản, commit/hash, thời điểm, người phê duyệt, câu lệnh/truy vấn đã chạy, kết quả, ảnh hưởng, quyết định và rollback.
10. Thiết kế go/no-go theo các gates có pass/fail/insufficient data và biện pháp xử lý không che mất tín hiệu lỗi.
11. Thực hành kiểm thử trong staging/canary với PromQL, API, `promtool`, rule fixtures, Grafana và các trường hợp hỏng giả định.
12. Áp dụng runbook, checklist và bài tập để vận hành thay đổi có kiểm chứng trên hệ Prometheus lớn/HA.

**Ngữ cảnh:** Dịch vụ học `OBSERVABILITY_METRICS_PROMETHEUS` bao phủ scrape, service discovery, relabeling, time series labels, PromQL, recording/alerting rules, TSDB, Grafana, performance và cardinality. Nội dung áp dụng chủ yếu cho **Prometheus Server mode**; Prometheus Agent không chạy local query/recording-rule engine và cần xác minh các truy vấn tại **backend nhận dữ liệu**. Nếu dùng Thanos, Mimir, Cortex, VictoriaMetrics hay một query frontend khác, phải xác định rõ nơi thực sự thực thi truy vấn và trạng thái HA dedup/downsampling.

Tất cả tên service, hostnames, địa chỉ, ngưỡng và metrics ứng dụng trong ví dụ là **minh họa**. Các kết quả PASS trong bài là **kỳ vọng để người học kiểm chứng**, không phải kết quả chạy test trên hệ thật. Không tự mở endpoint quản trị public, không tạo traffic gây tải và không thay đổi production ngoài quy trình được phê duyệt.

## 1. Tại sao “deployment xanh” vẫn có thể là monitoring outage?

### 1.1. Một thay đổi thường ảnh hưởng nhiều tầng

Một pull request có thể thay đổi:
- `prometheus.yml`, `scrape_configs`, `job_name`, scrape interval và timeout.
- `kubernetes_sd_configs`/`file_sd_configs`/`http_sd_configs` và service discovery.
- `relabel_configs` (quyết định target có được scrape và nhãn target) hoặc `metric_relabel_configs` (lọc/đổi **samples trước khi ghi vào TSDB**).
- `external_labels`/HA replica labels, remote write config/queues.
- Rule files với PromQL recording/alerting expressions.
- Grafana datasource, dashboard variables/queries, alert routing.
- Exporter/App instrumentation, label set, metric type và histogram buckets.
- Resource/capacity, TSDB retention, wal compression, remote storage.

Các tầng này không dùng chung một điều kiện thành công. Ví dụ `/-/ready` trả HTTP 200 nhưng một job bị `keep` nhầm và không còn target nào; hoặc targets hiện `UP` nhưng metric relabeling loại Counter mà dashboard cần.

### 1.2. Bản đồ chuỗi bằng chứng

```mermaid
flowchart TD
    G["PR/commit/config + plan"] --> V["Static validation / promtool"]
    V --> D["Deploy canary / reload"]
    D --> A["Effective config/flags/rule state"]
    A --> SD["Service discovery + target identity"]
    SD --> S["Scrape success + samples"]
    S --> TS["TSDB series freshness + cardinality"]
    TS --> Q["Canonical PromQL results"]
    Q --> R["Recording/alerting rules + Alertmanager"]
    R --> DB["Grafana + remote backend"]
    DB --> E["Evidence ledger + GO / ROLLBACK"]
    S --> E
    A --> E
```

**Quy tắc:** “Config valid”, “ready”, “up”, “query success”, “rule healthy” và “user dashboard correct” là các **phép kiểm khác nhau**, không được dùng một cột `PASS` duy nhất thay thế nhau.

### 1.3. Những false positives thường gặp

| Dấu hiệu xanh | Tại sao chưa đủ? | Bằng chứng cần thêm |
| --- | --- | --- |
| Pod Running | Process có thể chưa sẵn sàng hoặc cấu hình cũ | `/-/ready`, loaded config/version |
| `/-/healthy` HTTP 200 | Endpoint health cho biết process sống, **không kiểm đầy đủ scrape/query semantics** | Ready, targets, query probes |
| `/-/ready` HTTP 200 | Server sẵn sàng trả query, không khẳng định job mới được scrape | `/api/v1/targets` + `up` + test series |
| `promtool check config` pass | YAML hợp lệ không bảo đảm target discovered, network auth, metric relabel hay remote write | Actual target/result/counters |
| `up=1` trên canary | Scrape thành công, nhưng sample quan trọng có thể bị drop | Query canary metric + sample count |
| Query `up` trả series | Chưa chứng minh recording rule và Grafana metrics còn đúng | Rule/API/Grafana checks |
| `rate(...[1m])` có No data | Counter mới có thể mới chỉ một sample | `count_over_time`/scrape interval |
| Recording rule query có dữ liệu | Có thể là sample cũ còn trong lookback | `timestamp`/freshness; rule health |
| Remote write configured | Queue có thể lag hoặc endpoint sai | Send failures/pending/lag + downstream query |
| Alertmanager API reachable | Routing/inhibition/notification có thể sai | Test alert end-to-end được kiểm soát |

### 1.4. Điều kiện thất bại phải được dự báo trước

Trước deploy, tạo một **bảng hợp đồng**: “Khi đổi `relabel_configs`, `job=api` phải có đúng expected targets, mọi target có `cluster/service/instance`, Counter `http_requests_total` vẫn có mặt và các recording/alerting rules vẫn evaluate.” Nếu không định nghĩa kỳ vọng trước, sau deploy không thể biết một giá trị tăng/giảm có chấp nhận được.

## 2. Thiết lập change contract và baseline trước khi triển khai

### 2.1. Mẫu change contract

| Trường | Ví dụ minh họa |
| --- | --- |
| Change ID | `CHG-PROM-2026-1206-09` |
| Phạm vi | `job=checkout-api` chuyển discovery từ static sang Kubernetes |
| Mục tiêu | Không mất target và giữ nhãn `cluster/namespace/service/instance` |
| Người triển khai / reviewer | SRE on-call và reviewer theo phân quyền |
| Git commit / image digest | Hash của cấu hình và Prometheus image đã phê duyệt |
| Failure domain | Prometheus replica A trước, replica B sau |
| Canary | `job=prometheus-canary`, một exporter test riêng |
| Khoảng baseline | 30 phút trước deploy, ngoại trừ outage/traffic bất thường |
| Observation | Ít nhất vài scrape intervals và evaluation intervals, có buffer theo SLO |
| Bắt buộc phải đúng | Config loaded, expected target inventory, no series loss, rule health |
| Ngưỡng rollback | Canary mất, target missing, lỗi evaluation, remote queue bùng phát |
| Data owner | Đội ứng dụng cho metric contract; SRE cho scrape/query |
| Evidence store | Ticket/PR/incident link, queries, timestamps và nhận xét |
| Rollback plan | Restore commit/version cũ, validate, reload/rollout theo operator |

**Không dùng ngưỡng minh họa nguyên xi.** Ví dụ `target up >= 99%` có thể không hợp lệ với một canary bắt buộc luôn `UP`; với target canary đơn lẻ, ngay một lần `up=0` sau thời gian ổn định có thể là blocker tùy SLO.

### 2.2. Phân loại loại thay đổi

| Change class | Rủi ro chính | Canonical query bổ sung |
| --- | --- | --- |
| Scrape/discovery | Missing/duplicate targets, timeout | `up`, target counts, `scrape_duration_seconds` |
| Target relabel | Label identity, cluster misrouting | `count by(job,instance,cluster)`, API discovered labels |
| Metric relabel | Drop/rename metrics, cardinality change | Canary metric presence, `scrape_samples_post_metric_relabeling` |
| Instrumentation | Type/name/labels, counter reset | Raw Counter, HELP/TYPE, `rate`, `resets` |
| Recording rules | Query errors, output labels, late evaluation | `/api/v1/rules`, output values, rule failures |
| Alerting rules | No firing, false firing, routing | Rule state, Alertmanager test path |
| TSDB/retention | Head series, storage pressure, missing history | `prometheus_tsdb_head_series`, WAL/disk metrics |
| Remote write | Pending samples, loss/lag | Remote storage counters + downstream probe |
| Grafana datasource | Wrong backend, wrong step/range, auth errors | Query Inspector + same PromQL both paths |
| HA/scale | Replica imbalance, double counts | Per-replica data, dedup contract, readiness |

### 2.3. Đóng băng baseline cùng nhãn và thời gian

Cho mỗi test query, ghi:
- **Expression chính xác**, không chỉ ảnh panel.
- Datasource URL/identity hoặc nguồn backend, cùng tenant/cluster.
- UTC timestamp hoặc window start/end/step.
- `job`/`cluster`/`namespace`/`service`/`instance` selectors.
- Query result type, số series, units, giá trị và tình trạng No data.
- Phiên bản Prometheus, config hash, rule version, HA replica.
- Nếu so số trước/sau trên data có traffic biến động, cần **đối chứng** với source như ingress logs hoặc canary steady workload; không đòi raw QPS trước/sau bằng nhau bất chấp traffic thật.

### 2.4. Baseline phải chống việc che một replica lỗi

Nếu Prometheus A và B là HA pair:
- Đọc `up`/rule failure/TSDB health **theo từng replica**.
- Đối chiếu external labels và query-backend dedup config.
- Không dùng mỗi `sum(rate(...))` toàn cụm để quyết định “không mất scrape”.
- Không coi query qua load balancer/Thanos là bằng chứng cả A và B đã nạp config cùng version.

### 2.5. “Before/after” không phải thí nghiệm có kiểm soát nếu traffic đổi

Ví dụ:
- Trước deploy, checkout traffic 100 req/s.
- Sau deploy, một chiến dịch marketing làm traffic 180 req/s.
- `rate` tăng 80% không chứng minh config gây lỗi.

Cần canary với output **dự đoán được** hoặc so tỉ lệ lỗi/scrape health/sample presence, kết hợp external load/traffic logs. Baseline nên giữ **biên độ/tiêu chí kỹ thuật có thể kiểm chứng**, không chỉ một số QPS cố định.

## 3. Chuỗi kiểm tra từ static validation đến đường dữ liệu

### 3.1. Kiểm trước triển khai

```bash
prometheus --version
promtool --version
promtool check config prometheus.yml
promtool check rules rules/*.yml
```

Ví dụ giả định cấu trúc file cục bộ. Với `promtool check config`, cần có quyền đọc các paths được tham chiếu; tùy version cờ `--syntax-only` chỉ kiểm syntax và bỏ qua nội dung các file được include. **Không** coi `check config --syntax-only` là kiểm rule/business semantics.

Nếu thay đổi service discovery:
```bash
promtool check service-discovery prometheus.yml checkout-api
```

Công cụ `service-discovery` giúp quan sát kết quả discovery/relabel cho job, nhưng vẫn cần đánh giá **actual deployed** network/labels và scrape. Nên dùng version `promtool` tương thích với Prometheus binary đích.

### 3.2. Xác minh config thực sự được nạp

Sau rollout/reload, với API được cấp quyền:

```text
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/rules
GET /api/v1/targets
```

`/api/v1/status/config` trả YAML config đang nạp (không giữ YAML comments); `/api/v1/status/flags` trả các CLI flags thực thi, nhiều flag không thể đổi bằng config reload. So **effective config** với commit mong đợi, không chỉ kiểm file repo.

Chú ý quyền truy cập: API config có thể chứa những chi tiết nhạy cảm về scrape/remote endpoints. Chỉ dùng nội bộ có auth/transport phù hợp, lưu **diff đã redact** thay vì dump nguyên secrets lên ticket.

### 3.3. Health và readiness không đồng nghĩa

Theo management API chính thức:
- `GET /-/healthy` trả HTTP 200 để chỉ ra process health theo endpoint; bản thân endpoint này **không chứng minh** các targets khỏe.
- `GET /-/ready` trả 200 khi Prometheus sẵn sàng phục vụ requests/queries.
- `POST /-/reload` hoặc `PUT /-/reload` có thể trigger config/rules reload **chỉ nếu đã bật `--web.enable-lifecycle`**; cũng có thể dùng `SIGHUP` theo deployment.
- `/-/quit` là endpoint quản trị kết thúc process; không dùng trong bước verification.

`/-/reload` là **thao tác thay đổi trạng thái**, không phải read-only check. Không gọi nó chỉ để “kiểm tra deployment”, và không mở lifecycle API ra Internet.

### 3.4. Xác minh reload được áp dụng

Kết hợp:
1. Kết quả reload từ deployment/controller (Operator, Config Reloader, SIGHUP/signal handling).
2. `prometheus_config_last_reload_successful` và `prometheus_config_last_reload_success_timestamp_seconds` nếu binary/version expose.
3. `/api/v1/status/config` cho effective YAML.
4. `/api/v1/rules` cho rule expression/health.
5. `/api/v1/targets` cho discovery/health sau config.
6. Canonical PromQL queries trên dữ liệu **mới thu**.

`prometheus_config_last_reload_successful=1` **không tự chứng minh** đó là bản config mong muốn; nếu việc reload chưa xảy ra, giá trị thành công từ lần trước vẫn có thể là 1. So timestamp, commit/version và effective config.

### 3.5. Một HTTP 200 ở API không đồng nghĩa “series có mặt”

HTTP API có thể trả:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Đây là query **thành công nhưng không có sample**. Nếu expected target/canary bắt buộc có dữ liệu, đây là **FAIL ở data gate**, không phải PASS chỉ vì HTTP 200.

Ngược lại, `up=0` vẫn là một **series có mặt và value 0** khi scrape failed; nó không giống trường hợp **target không được discovery và không có `up`**.

### 3.6. Chờ đủ điều kiện quan sát, không chỉ chờ một khoảng thời gian cố định

Sau khi thêm target scrape mỗi 30s:
- T0: config/reload successful.
- T1: target được discovered, scrape có thể chưa hoàn thành.
- T2: `up=1` và metric gauge có sample.
- T3: Counter có **ít nhất hai samples** để `rate(counter[2m])` có output.
- T4: recording/alerting rule đã qua ít nhất một chu kỳ evaluation và query output được cập nhật.
- T5: nếu remote write, sample đã được gửi và thấy ở backend phụ thuộc queue/network/ingest latency.

**Không ghi “đợi đúng 30 giây là PASS”** khi scrape/job/rule intervals khác nhau; dùng số samples, lastScrape/evaluation timestamp và dữ liệu downstream làm readiness condition của từng gate.

## 4. Bộ truy vấn chuẩn: cấu trúc, đơn vị và cách ghi bằng chứng

### 4.1. Canonical query là gì?

Một truy vấn chuẩn phải có **mục tiêu, phạm vi, biểu thức, điều kiện tiên quyết, expected labels/values, cửa sổ, ngưỡng và cách xử lý No data**. Không chỉ lưu một đoạn PromQL trần.

Ví dụ template:

```yaml
id: CANARY_SCRAPE_UP
owner: observability
purpose: canary target được scrape thành công
promql: 'up{job="prometheus-canary",instance="canary-1:9105"}'
evaluation: instant
expected_series: 1
expected_value: 1
required_labels:
  - job
  - instance
data_absent_result: FAIL
value_zero_result: FAIL
observation: after target discovery and at least one scrape
evidence:
  - utc_eval_time
  - prometheus_version
  - cluster
  - replica
  - query_response_redacted
```

Đây là **metadata mô tả bài kiểm**, không phải cú pháp native của `promtool`/Prometheus; người học có thể lưu trong ticket/CI template, nhưng không đưa nguyên block này vào `prometheus.yml`.

### 4.2. Các loại test khác nhau

| Nhóm | Query/probe | Expected | Không được suy |
| --- | --- | --- | --- |
| Availability | `up{job="prometheus-canary"}` | Đúng expected targets, value 1 | Exporter có mọi metric |
| Sample presence | `prom_canary_build_info` | Nhãn/value đúng | Counter có đủ hai samples |
| Rate readiness | `count_over_time(counter[W])` | Ít nhất 2 | Không có reset/duplicate |
| Counter rate | `rate(counter[W])` | Unit/s và interval hợp lệ | Traffic chính xác từng request |
| Relabel identity | `count by(job,instance,cluster)(up)` | Keys theo contract | Không có duplicate logical sources ở backend |
| Rule health | Rule failure counter/rule API | Không tăng lỗi sau deploy | Alertmanager đã gửi notification |
| Remote write | Pending/failed samples | Không tích lũy bất thường | Mọi downstream query đã nhìn thấy |
| Storage health | Head series/WAL/disk | Trong budget | Không có missing samples |
| Dashboard | Same query/time/step on datasource | Kết quả và nhãn nhất quán | Mỗi Grafana user có quyền đúng |
| Security | Endpoint access/probe | Không public sensitive config | Một HTTP 401 bất kỳ nghĩa mọi bảo vệ đủ |

### 4.3. Năm lỗi khi viết canonical query

1. Không cố định `job/cluster/instance` nên query trả series của hệ khác và tưởng canary PASS.
2. Dùng `sum(up) > 0`: một target UP che nhiều expected targets mất.
3. Dùng `absent(up)` rồi nghĩ phát hiện từng target missing trong danh sách động.
4. Dùng `rate(counter[30s])` với scrape 60s rồi kết luận Counter bị mất.
5. Dùng `or vector(0)` để biến No data thành 0 và làm mất sự khác biệt giữa scrape failed, target disappeared và traffic=0.

Bài sẽ xây một **bộ truy vấn chuẩn cụ thể** để áp dụng xuyên suốt các bước sau.

## 5. Danh mục canonical PromQL queries để kiểm tra sau triển khai

Mọi selector và ngưỡng dưới đây phải được điều chỉnh cho **label schema thực**. Cần chạy trong cùng Prometheus/backend chứa target đang kiểm thử, ghi **kết quả thực và timestamp**, không chỉ lưu expression. Sử dụng Table mode để so các labelsets, không sum fleet ngay từ đầu.

### 5.1. C01 — Xác nhận số targets và trạng thái

```promql
up{job="prometheus-canary"}

count by (job) (
  up{job="prometheus-canary"}
)

sum by (job) (
  up{job="prometheus-canary"}
)
```

**Kỳ vọng với một canary target:**
- Selector `up` trả **đúng một series**.
- `count by(job)` = **1** (số series hiện có cho job).
- `sum by(job)` = **1** (số series có value 1 nếu tất cả scrapes thành công).

Nếu **count=1 nhưng sum=0**, target có nhưng scrape failed. Nếu **không có output**, target có thể không được discovery hoặc stale; đó **không phải** tương đương zero.

**Lưu ý:** `sum(up)=1` vẫn có thể che một target down nếu thực tế cần 2 targets. Phải so với **expected target inventory** và count theo đúng cluster/job/instance.

### 5.2. C02 — Xem từng target, đừng chỉ tổng

```promql
up{job="checkout-api"}

count by (job, cluster, namespace, instance) (
  up{job="checkout-api"}
)
```

**Kỳ vọng:** Tập targets/nhãn trùng hợp đồng triển khai. `up` thông thường có `job`/`instance`; `cluster`/`namespace` chỉ có khi scrape/relabel/labels thực đã bổ sung. Không giả định cluster label tự xuất hiện trong local TSDB chỉ vì cấu hình `external_labels` dùng cho remote write.

Nếu mong 3 instances nhưng chỉ thấy 2, không giải thích “100% targets UP” chỉ vì cả 2 đang có value 1.

### 5.3. C03 — Phát hiện target trong inventory nhưng không có `up`

Giả định hệ có metric độc lập:

```text
prom_expected_scrape_target{cluster="stage",job="checkout-api",instance="checkout-a:8080"} 1
prom_expected_scrape_target{cluster="stage",job="checkout-api",instance="checkout-b:8080"} 1
```

Query:

```promql
prom_expected_scrape_target
unless on (cluster, job, instance)
up{job="checkout-api"}
```

**Kỳ vọng:** vector **rỗng** khi mọi expected keys có `up`, hoặc trả các expected targets đang **không có series `up`**. Lưu ý `up=0` vẫn có series, nên phép `unless` này **không báo scrape failed**; kết hợp query `up == 0`. Nếu inventory không độc lập và cũng biến mất cùng target, không thể dùng nó làm bảo đảm availability.

Nếu không có inventory, đọc `/api/v1/targets` và so với **manifest/service discovery expected list** do người vận hành cung cấp.

### 5.4. C04 — Scrape failures và tính liên tục

```promql
up{job="checkout-api"} == 0

min_over_time(
  up{job="checkout-api"}[10m]
)

count_over_time(
  up{job="checkout-api"}[10m]
)
```

`up==0` trả những series scrape failed **tại timestamp đánh giá**. `min_over_time` trả 0 nếu có một lần fail trong window của target còn series; `count_over_time` đếm samples của metric `up` chứ không phải số HTTP requests. Không coi `No data` là “up=1”; nếu target removed khỏi discovery, phải kiểm inventory.

### 5.5. C05 — Thời gian scrape và số samples

```promql
scrape_duration_seconds{job="prometheus-canary"}

scrape_samples_scraped{job="prometheus-canary"}

scrape_samples_post_metric_relabeling{job="prometheus-canary"}
```

Theo instrumentation Prometheus:
- `scrape_duration_seconds` là thời lượng scrape.
- `scrape_samples_scraped` là số samples scrape được từ target.
- `scrape_samples_post_metric_relabeling` là số samples sau metric relabeling trước ingestion theo cách đo của Prometheus.

Nếu số sau relabel giảm mạnh trong khi số scraped ổn định, nghi ngờ `metric_relabel_configs` đã loại metrics. Không kết luận hoàn toàn từ phép trừ vì một số samples tự sinh/phiên bản có thể khác, và cần xem chính series canary.

### 5.6. C06 — Canary gauge phải hiện với nhãn đúng

```promql
prom_canary_info{
  job="prometheus-canary",
  scenario="post_deploy",
  contract="v1"
}
```

**Kỳ vọng:** đúng một sample **value 1** với `job,instance,cluster` và `scenario/contract` như hợp đồng. Đây là dấu hiệu **metric đi từ exporter qua relabel tới TSDB**. `up=1` nhưng `prom_canary_info` rỗng nghĩa target scrape thành công nhưng metric có thể bị drop/đổi tên/không được xuất.

**Đừng tự coi `prom_canary_info` là metric mặc định của Prometheus:** nó chỉ tồn tại nếu canary exporter của bài lab thực sự phát nó.

### 5.7. C07 — Kiểm đủ Counter samples trước khi xem rate

```promql
count_over_time(
  prom_canary_events_total{
    job="prometheus-canary"
  }[5m]
)

rate(
  prom_canary_events_total{
    job="prometheus-canary"
  }[5m]
)
```

Một Counter mới thêm vào cần **ít nhất hai samples cùng labelset** để `rate` có kết quả. Nếu chỉ có một sample, `rate` **không trả series**; đừng đánh fail ở phút đầu nếu observation gate chưa đến. Nhưng sau nhiều scrape intervals, nếu vẫn dưới 2 samples, đó là **FAIL ở data freshness/rate readiness**.

Không khẳng định rate phải đúng một số cụ thể nếu canary không điều khiển nhịp tăng Counter. Với canary tick generator, ghi tốc độ đặt trước và tolerance.

### 5.8. C08 — Freshness của gauge/Counter

```promql
time() - timestamp(
  prom_canary_info{
    job="prometheus-canary"
  }
)
```

Đơn vị **giây tuổi mẫu** so với query evaluation timestamp. Freshness threshold phải dựa trên scrape interval, jitter, lookback và target behavior. Một value rất nhỏ/0 phù hợp với scrape mới; No data có thể do stale/absent. Nếu metric dùng explicit exporter timestamps, kiểm cấu hình `honor_timestamps` và sự khác biệt timestamp nguồn.

### 5.9. C09 — Sự duy nhất của target identity

```promql
count by (job, instance, cluster) (
  up{job="prometheus-canary"}
)
```

Nếu hai targets có cùng `job,instance,cluster` ở cùng backend do relabel collision, có thể gặp duplicate/out-of-order ingestion, target duplication hoặc silent loss tùy đường dữ liệu. **Không** giả định `count by(...)=1` tự chứng minh không có duplicate scrape; nếu hai writers tạo cùng toàn bộ labelset, lỗi ingestion có thể xảy ra trước khi biểu thức này đếm được. Phải đối chiếu **active targets và discovered labels** trong API cùng logs.

### 5.10. C10 — Đếm series theo service/metric để kiểm cardinality

```promql
count by (job, cluster, service) (
  http_requests_total{job="checkout-api"}
)

prometheus_tsdb_head_series
```

`count` giúp kiểm sự xuất hiện labelset của một metric family, nhưng **không** cho số tất cả active series nếu chỉ chọn `http_requests_total`. `prometheus_tsdb_head_series` là self-metric local server cho toàn TSDB head; thay đổi vì unrelated workloads/compaction cũng có thể ảnh hưởng. So trước/sau theo nguồn canary và cardinality budget, không chỉ nhìn một con số cluster.

### 5.11. C11 — Phát hiện Counter resets bất thường

```promql
resets(
  prom_canary_events_total{
    job="prometheus-canary"
  }[15m]
)

resets(
  http_requests_total{
    job="checkout-api"
  }[15m]
)
```

Canary Counter do test controller tăng đều không nên reset ngoài restart được phép. Với ứng dụng thật, reset thường là hành vi hợp lệ khi rolling restart; kết hợp `process_start_time_seconds`/Pod restart events. Một `resets=0` không chứng minh chắc chắn tiến trình chưa restart giữa scrapes.

### 5.12. C12 — Kiểm traffic/error-rate đã được chuẩn hóa

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      job="checkout-api"
    }[5m]
  )
)

sum by (cluster, service) (
  rate(
    http_requests_total{
      job="checkout-api",
      code=~"5.."
    }[5m]
  )
)
```

**Phải `rate` từng Counter series trước khi `sum`**, để resets của các instances được xử lý đúng. Hai truy vấn dùng cùng cửa sổ; nếu traffic không kiểm soát, so với ingress và baseline hợp lý, không đòi trước/sau bằng tuyệt đối.

### 5.13. C13 — Tỷ lệ lỗi có mẫu số hợp lệ

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Khi numerator hoàn toàn không có series do no errors, expression có thể **rỗng**, không tự 0. Khi denominator 0, ratio có thể NaN/+Inf. Test availability/traffic floor riêng và xác nhận label contract: source có thể dùng `status` thay vì `code`.

### 5.14. C14 — Histogram kiểm latency sau đổi bucket config

Với classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, cluster, service) (
    rate(
      http_request_duration_seconds_bucket{
        job="checkout-api"
      }[5m]
    )
  )
)

sum by (cluster, service) (
  rate(
    http_request_duration_seconds_count{
      job="checkout-api"
    }[5m]
  )
)
```

Kết hợp p95 và request observations/s; không coi p95 thấp trong cửa sổ không có traffic là thành công. Nếu instrumentation chuyển sang native histograms, cú pháp `_bucket` có thể không còn phù hợp; dùng schema native tương thích thay vì ép kết quả rỗng thành số 0.

### 5.15. C15 — Recording rule có output và nhãn mong đợi

Giả định rule tạo:

```promql
service:http_requests:rate5m{
  cluster="stage",
  service="checkout"
}
```

**Kỳ vọng:** series có mặt, nhãn đúng, value phù hợp với expression nguồn đã tính. Một recording rule đánh giá thành công nhưng kết quả rỗng có thể **không tạo series**, do thiếu input/selector sai. Tránh dùng sample cũ làm chứng cứ “rule vừa evaluate”; kiểm rule API `health, lastEvaluation, evaluationTime, lastError` theo version và freshness của output.

### 5.16. C16 — Rule evaluation failures và missed iterations

```promql
increase(
  prometheus_rule_evaluation_failures_total[15m]
)

increase(
  prometheus_rule_group_iterations_missed_total[15m]
)

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Metric availability/labels tùy version và query scope. `increase(...[15m])` cần đủ samples và nên xem per-replica/group; không kết luận `0` trong một metric absent. Ratio duration/interval là tín hiệu group gần không đủ thời gian để evaluate, **không phải tỷ lệ CPU utilization**.

### 5.17. C17 — Reload state và config source

```promql
prometheus_config_last_reload_successful

prometheus_config_last_reload_success_timestamp_seconds
```

**Kỳ vọng:** success=1, timestamp đổi tới lần reload mong muốn và `/api/v1/status/config` phù hợp config version. Nếu deploy yêu cầu restart thay vì reload, ghi bằng chứng restart/image digest và effective config; không bắt buộc metric “reload timestamp” tăng theo giả định không đúng deployment mechanism.

### 5.18. C18 — WAL/TSDB và remote write health

```promql
prometheus_tsdb_head_series

prometheus_tsdb_head_samples_appended_total

prometheus_remote_storage_samples_pending

rate(
  prometheus_remote_storage_failed_samples_total[5m]
)
```

Các names/labels có thể thay đổi theo phiên bản/protocol/remote write mode và deployment (Agent vs Server). Chỉ dùng metrics thực đang expose. `samples_pending` tăng nhẹ nhất thời không chứng minh data loss; tăng **liên tục kèm failed/retried/lag** và downstream query missing mới là tín hiệu cần xử lý.

### 5.19. Một bảng canonical query dùng ngay trong ticket

| ID | Mục tiêu | Điều kiện PASS | Điều kiện FAIL |
| --- | --- | --- | --- |
| C01 | Canary target UP | Đúng 1 series value=1 | 0 hoặc missing hoặc nhiều series bất ngờ |
| C02 | Target inventory | Tập nhãn đúng expected | Target mất/nhãn sai |
| C03 | Expected targets presence | `unless` rỗng với inventory còn healthy | Có expected key không có `up` |
| C04 | Scrape failures | Không có `up==0` trong observation theo SLA | Target scrape failed |
| C05 | Scrape samples | Duration/samples trong budget | Timeout hoặc metric relabel drop |
| C06 | Canary metric | `prom_canary_info` đúng labels/value=1 | No data/wrong labels |
| C07 | Counter sample readiness | ≥2 samples, rate phù hợp tick generator | Đủ observation nhưng thiếu samples |
| C08 | Freshness | Sample age trong budget | Stale/old/absent |
| C09 | Target identity | Stable unique labels qua API | Collision/duplicate target |
| C10 | Cardinality | Series trong budget, schema ổn | Series explosion hoặc required series mất |
| C11 | Counter reset | Không có reset bất thường | Reset trái hợp đồng hoặc uncorrelated |
| C12 | QPS/error throughput | Population/units đúng, không double count | Sai aggregation/HA dedup |
| C13 | Error ratio | Numeric hợp lệ, sample floor | Inf/NaN/missing denominator |
| C14 | Histogram latency | Buckets/volume/quantile hợp lệ | Bucket loss/type mismatch |
| C15 | Recording output | Fresh output và đúng labels | Missing/stale/rule error |
| C16 | Rule health | No new failures/missed relative baseline | Failures/missed rise |
| C17 | Effective config | Loaded version đúng | Old/stale/wrong config |
| C18 | TSDB/remote write | No sustained backlog/error/data loss | Downstream missing/queue grows |

**PASS, FAIL, INSUFFICIENT_DATA** phải là ba giá trị khác nhau. Không dùng `PASS` khi query không có series do vì “không phát hiện lỗi”.

## 6. Thiết kế một canary target có giá trị kiểm chứng

### 6.1. Canary không nên giả làm ứng dụng production

Một đích thử nghiệm tốt:
- Dành riêng cho QA/observability, quyền tối thiểu, không chứa PII/secrets.
- Có endpoint `/metrics` với metrics đơn giản và đúng kiểu.
- Có labels ổn định, cardinality cố định, không chứa `request_id`/timestamps ngẫu nhiên trong labels.
- Được scrape qua cùng SD/relabeling path muốn kiểm, hoặc có một path dành riêng chứng minh đường mới.
- Có metric Gauge cố định để kiểm **presence và label preservation**.
- Có Counter tăng trong test mode để kiểm rate/resets nếu cần; test controller có thể điều khiển increments nhỏ.
- Có life-cycle/namespace riêng, dễ tắt sau rollout, không nhận traffic thật.

### 6.2. Exposition mẫu (minh họa, chưa deploy)

```text
# HELP prom_canary_info Post-deployment canary identity probe.
# TYPE prom_canary_info gauge
prom_canary_info{scenario="post_deploy",contract="v1"} 1

# HELP prom_canary_events_total Number of synthetic canary ticks.
# TYPE prom_canary_events_total counter
prom_canary_events_total{scenario="post_deploy"} 40

# HELP prom_canary_heartbeat_timestamp_seconds Last generated tick Unix time.
# TYPE prom_canary_heartbeat_timestamp_seconds gauge
prom_canary_heartbeat_timestamp_seconds{scenario="post_deploy"} 1796529600
```

`prom_canary_info` có giá trị 1 cố định. `prom_canary_events_total` cần được một test process **tăng đơn điệu** nếu muốn kiểm rate; một snapshot có giá trị 40 không tự định nghĩa tốc độ. Heartbeat gauge hữu ích khi source cập nhật nội dung test theo tick; cần so clock skew với `time()` và không hardcode timestamp từ bài học trong vận hành thật.

### 6.3. Một cấu hình scrape canary tách biệt

```yaml
scrape_configs:
  - job_name: prometheus-canary
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets:
          - 'canary-1:9105'
        labels:
          cluster: stage
          team: observability
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'prom_canary_.*'
        action: keep
```

Đây là cấu hình **chỉ để minh họa path và dữ liệu**, không copy nguyên sang production:
- `metric_relabel_configs.keep` trên job **chỉ giữ** canary metrics matching regex; các application metrics khác sẽ bị drop nếu đặt nhầm vào job thật.
- `up` và một số scrape-generated series không bị metric relabeling giống ordinary samples; vì vậy `up=1` không chứng minh các ứng dụng metrics vẫn còn.
- Địa chỉ `canary-1:9105` là hostname ví dụ, không có bảo đảm DNS thực.
- Nếu dùng Kubernetes SD, thay static discovery bằng cơ chế tương ứng và đảm bảo namespace/labels/port/annotation constraints.

### 6.4. Canary path phải giống thay đổi đang kiểm

Nếu thay đổi là:
- **Kubernetes discovery**: static canary ở job khác **không chứng minh** Kubernetes SD path mới hoạt động. Phải có một canary Pod/Service được discover bởi cùng selectors và relabel rules.
- **Metric relabel**: test metric phải đi qua cùng `metric_relabel_configs` đang đổi.
- **Authentication/mTLS**: canary phải kiểm path TLS/auth đã cấu hình, không bypass qua HTTP localhost.
- **Remote write**: probe bằng cùng route/tenant/labels và query downstream backend, không chỉ local TSDB.
- **Grafana datasource**: cần xác minh datasource thực và ACL, không chỉ curl local Prometheus.

**Thiết kế bài test phải tạo điều kiện để nó có thể thất bại nếu change sai.** Một canary nằm ngoài đường thay đổi chỉ chứng minh path cũ còn hoạt động, không đánh giá change mới.

### 6.5. Canary dynamic tick: expected không nhất thiết là 1/s

Giả định tick controller tăng Counter **5 events mỗi 15 giây**, scrape cứ 15 giây và không bỏ mẫu:
- Tốc độ kỳ vọng khoảng `5/15 = 0.3333 events/s` theo sample timestamps.
- Một `rate(...[2m])` sau khi đủ samples thường gần con số đó.
- Nếu tick và scrape không đồng pha, estimate có thể dao động; không đặt exact equality 0.333333333 làm gate.
- Nếu Counter không tăng (canary idle hợp lệ), `rate=0` không phải lỗi; kiểm presence/freshness bằng Gauge và sample counts trước.
- Nếu một tick bị miss, cần phân biệt test controller issue với Prometheus scrape issue.

### 6.6. Thử độ bền của cả metric presence và freshness

```promql
prom_canary_info{job="prometheus-canary"} == 1

time() - timestamp(
  prom_canary_info{job="prometheus-canary"}
)

count_over_time(
  prom_canary_events_total{
    job="prometheus-canary"
  }[2m]
)
```

Không dùng một query `up` thay thế cả ba. Với canary mới, cho phép window thích hợp và đánh giá nhiều snapshots, không coi phút đầu No data ở rate là thất bại vĩnh viễn.

### 6.7. Canaries trong HA

Với hai replicas Prometheus scrape cùng canary:
- Mỗi replica cần `up=1` và metric canary present.
- Lưu `prometheus_replica` hoặc key định danh ở **nguồn quan sát phù hợp** (external labels có thể chỉ được thêm ở remote boundary).
- Nếu query downstream dedup hai copies, kiểm cả remote path **và** từng local replica.
- Không `sum(rate(canary_events_total))` toàn HA chưa dedup rồi kết luận tick rate gấp đôi.
- Nếu một replica lỗi và backend trả sample của replica còn lại, target canary “xanh” trên backend **chưa chứng minh** hai Prometheus replicas đều healthy.

## 7. Service discovery và relabeling: kiểm “đích thử nghiệm” thực

### 7.1. Ba lớp labels cần phân biệt

- **Discovered labels:** Nhãn từ SD trước relabel, thường gồm các nhãn nội bộ `__meta_*`.
- **Target labels sau `relabel_configs`:** Job/instance/cluster/namespace/... dùng cho việc scrape; các nhãn nội bộ không giữ lại sau giai đoạn tương ứng.
- **Sample labels sau `metric_relabel_configs`:** Các nhãn của series trước ingestion, có thể bị đổi/xóa; rule/dashboard thấy **sample labels**, không nhất thiết thấy mọi discovered label.

Một thay đổi `relabel_configs` có thể loại **cả target**, còn `metric_relabel_configs` thường loại **một phần metrics** dù target vẫn `up=1`. Đây là hai loại FAIL cần phân biệt.

### 7.2. API target discovery và state

Endpoint:

```text
GET /api/v1/targets?state=active
GET /api/v1/targets?state=dropped
GET /api/v1/targets?state=any
```

Các targets có thể chứa `discoveredLabels`, `labels`, `scrapeUrl`, `health`, `lastScrape`, `lastError`, `scrapeInterval`, `scrapeTimeout` và fields khác theo version.

**Nhiệm vụ kiểm:**
1. Expected canary target có nằm trong `activeTargets`?
2. Nếu missing, có bị drop vì relabel?
3. `discoveredLabels` có Pod/Service/port đúng nguồn?
4. `labels` sau relabel có `job/instance/cluster/namespace` đúng?
5. `scrapeUrl` đúng scheme/host/path, không rò credentials khi đưa vào hồ sơ?
6. `health` có phản ánh scrape thành công, `lastScrape` đủ mới?
7. `lastError` có lỗi TLS/auth/timeout/format?
8. Có targets trùng logical identity ở hai jobs?

### 7.3. Lỗi target path và dấu hiệu

| Lỗi | Targets API | PromQL | Hành động |
| --- | --- | --- | --- |
| `keep` filter sai | Target trong dropped (nếu retained) | Không có `up` target | Kiểm discovered labels/regex |
| Address/path sai | Target active nhưng health down | `up=0` | Kiểm DNS, `__address__`/`__metrics_path__` |
| TLS/auth sai | Active + lastError | `up=0` | Kiểm CA, client credentials, policy |
| `metric_relabel` drop metric | Active/UP | `up=1` nhưng canary metric rỗng | Kiểm post-relabel sample counts/rules |
| Duplicate target | Multiple active logical endpoints | Có thể duplicate/labels clash | So identity, target labels và logs |
| Label đổi | Active/UP | Query selector cũ rỗng | So before/after label diff |
| New Counter chưa đủ samples | Active/UP | `rate` rỗng, raw Counter present | Kiểm `count_over_time` và chờ observation |

### 7.4. Query kiểm nhãn sau relabel

```promql
count by (job, instance, cluster, namespace, service) (
  up{job="checkout-api"}
)

prom_canary_info{job="prometheus-canary"}
```

Nếu selector `up{job="checkout-api"}` rỗng, **đừng** chỉ tăng `count_over_time` window; phải xem target discovery. Nếu có up nhưng nhãn `cluster` thiếu, có thể rule recording aggregate across clusters nhầm. Xem actual series labels, không copy giả định từ config.

### 7.5. Phân biệt duplicate targets với duplicate logical sources

Hai targets `instance="a"`/`"b"` đều `UP` có thể hợp lệ nếu là **hai instances độc lập**. Nếu cả hai scrape **cùng logical exporter** do discovery overlap, aggregate `sum(rate(...))` sẽ đếm đôi. Đồng thời, hai targets có **labelset hoàn toàn giống nhau** có thể gây ingestion collision/out-of-order warnings thay vì xuất hiện thành hai `up` series đếm được.

Do đó kiểm cả:
- Targets API: URL, discovered labels, scrapePool/job, target identity.
- Labels ở TSDB sau relabel.
- Các series `up` và metric ứng dụng với per-source values.
- Ingestion warnings/out-of-order/duplicate samples metrics khi có.
- Architecture HA dedup để phân biệt redundant writers và shards độc lập.

### 7.6. Một thử nghiệm relabel bị drop có chủ đích trong staging

Trong lab được phê duyệt, có thể tạo **fixture discovery** với một target được cố tình loại bằng `keep` hoặc `drop`, rồi kiểm:
- Target bị drop trong SD output.
- Không có `up` series cho target đó.
- Không có metric canary từ target đó.
- Các targets khác không bị ảnh hưởng.

**Không làm fault injection trên job production.** Nếu không có staging fixture, báo NOT_RUN và đánh giá ít nhất với target list/current config/diff.

### 7.7. Không lấy `external_labels` làm điều kiện cho local selector một cách mù quáng

`external_labels` dùng trong nhiều đường gửi/federation/remote write; thường không được thêm trực tiếp vào local TSDB series. Nếu Grafana local query `up{cluster="stage"}` rỗng trong khi remote query cùng selector có dữ liệu, nguyên nhân có thể là **cluster label chỉ tồn tại ở downstream boundary**. Kiểm target labels thực trước khi kết luận relabel thất bại.

## 8. Reload/config đã đổi: xác minh đúng commit và đúng đường

### 8.1. Ba kiểu triển khai điển hình

| Hình thức | Cơ chế | Bằng chứng sau deploy |
| --- | --- | --- |
| `SIGHUP` | Process reload config và rule files | Reload log/metric, effective config, targets/rules |
| `/-/reload` (chỉ khi enabled) | HTTP lifecycle state-changing request | Response + reload metric/timestamp + effective config |
| Rolling restart/Operator | New Pod/binary/config Secret/ConfigMap | Image/config digests, readiness, effective config mỗi replica |

Không giả định tất cả CLI flags có thể đổi khi reload. Nhiều flags như TSDB path/retention/query limits được cấu hình lúc process start và cần restart khi đổi theo deployment. Kiểm `/api/v1/status/flags` và binary CLI; `/api/v1/status/config` chủ yếu phản ánh YAML config.

### 8.2. Một reload report thành công không có nghĩa rule output đúng

- Một rule file hợp lệ có thể chứa selector không có series.
- `/api/v1/rules` có thể cho health và lastError, nhưng rule expression trả empty không nhất thiết được xem là lỗi.
- `prometheus_config_last_reload_successful=1` có thể phản ánh thành công **lần reload trước**.
- Canary target được discover nhưng metric family bị metric relabel drop.
- Grafana query frontend có thể cache kết quả cũ.

**Do đó cần nối reload evidence với thời điểm scrape/rule/remote-write mới.**

### 8.3. Sơ đồ reload gate

```mermaid
flowchart TD
    A["Approved config commit"] --> B["promtool check config/rules"]
    B --> C["Controller reload / rollout"]
    C --> D{"Reload success + effective config đúng?"}
    D -->|Không| RB["ROLLBACK / fix config"]
    D -->|Có| E{"Canary target và metric UP/present?"}
    E -->|Không| RB
    E -->|Có| F{"Rule/remote write/Grafana data đúng?"}
    F -->|Không| RB
    F -->|Có| G["GO + lưu evidence"]
```

Nếu observation chưa đủ sample/rule cycles, trạng thái **WAIT_FOR_OBSERVATION** hoặc **INSUFFICIENT_DATA** tốt hơn gắn nhãn PASS/FAIL bừa bãi. Khi rollback threshold nghiêm trọng xuất hiện, không kéo dài thêm chỉ để có đủ dữ liệu.

### 8.4. An toàn với lifecycle API

`/-/reload` và `/-/quit` là endpoints quản trị, phải bị giới hạn network/auth/quyền. Không:
- Bật `--web.enable-lifecycle` ngoài Internet chỉ để QA.
- Gọi `/-/reload` lặp nhiều lần nhằm thử xem metrics thay đổi.
- Dùng `/-/quit` như health check.
- Đưa token/credential/config nội bộ chưa redact lên ticket/public chat.
- Giả định `/-/healthy` = hệ thống monitoring cuối-đường hoạt động.





## 9. Recording và alerting rules: kiểm kết quả sau reload

### 9.1. Syntax pass không có nghĩa dữ liệu đúng

- `promtool check rules` xác minh cú pháp, không chứng minh expression có data.
- `promtool test rules` kiểm fixtures đã định nghĩa, không kiểm service discovery thực ngoài môi trường test.
- `GET /api/v1/rules` cho rule health, lastEvaluation, lastError và rule expression tùy version.
- `GET /api/v1/alerts` cho pending/firing hiện tại.
- Query output của recording metric để kiểm nhãn, timestamp, giá trị và cardinality.

Một recording rule mới có thể evaluate **thành công với vector rỗng** khi input bị drop bởi metric relabeling. Khi đó `prometheus_rule_evaluation_failures_total` có thể không tăng. **Phải có gate kiểm data presence riêng.**

### 9.2. Recording rules mẫu và phép đối chiếu

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{job="checkout-api"}[5m]
            )
          )
      - record: service:http_errors:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[5m]
            )
          )
```

Sau deploy:

```promql
service:http_requests:rate5m{
  cluster="stage",service="checkout"
}

sum by (cluster, service) (
  rate(
    http_requests_total{
      job="checkout-api",cluster="stage",service="checkout"
    }[5m]
  )
)
```

Các nguồn phải có cùng population/labels. Đặt `rate` trước `sum` để xử lý resets từng Counter. Hai queries có thể chênh lệch khi recording rule đánh giá theo `interval` còn raw expression đánh giá lúc khác; ghi timestamp/output freshness và chấp nhận tolerance hợp lý thay vì đòi exact equality với traffic biến động.

### 9.3. Rule health, missed iterations và error budget

```promql
increase(
  prometheus_rule_evaluation_failures_total[15m]
)

increase(
  prometheus_rule_group_iterations_missed_total[15m]
)

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Xem labels `instance`, `rule_group` hoặc labels thực, không chỉ tổng fleet. Ratio duration/interval >1 báo nguy cơ group không kịp chu kỳ, **không phải CPU utilization**. `increase` trên Counter cần đủ samples; No data không tự là zero.

### 9.4. Alert routing là gate khác với PromQL evaluation

Một alert có thể **firing trong Prometheus** nhưng bị Alertmanager silence/inhibit; cũng có thể route nhầm receiver do thay `team,cluster,severity`. Kiểm theo tầng:
1. `promtool test rules` với input fixtures, `for` pending→firing và expected labels/annotations.
2. `/api/v1/rules` + `/api/v1/alerts` ở runtime.
3. Alertmanager route tree/receivers/silences/inhibitions đúng policy.
4. Nếu cần xác minh delivery, dùng **test receiver không paging production** được phê duyệt.
5. Lưu evidence timestamp/route/test message ID (đã redact) và cleanup.

**Không gửi synthetic critical alert vào kênh trực thật** chỉ để hoàn thành checklist.

### 9.5. Guard độc lập với rule bị ảnh hưởng

Nếu change làm mất `http_requests_total`, alert SLO dựa vào recording ratio có thể **biến mất**. Cần đặt guard cho `up==0`, expected targets `unless`, metric presence và sample counts độc lập với recording rule. Nếu chính Prometheus chết, cần observer/HA replica độc lập.

## 10. TSDB, remote write và query backend: kiểm cả đường dữ liệu

### 10.1. Đường lưu trữ

```mermaid
flowchart LR
    A["Canary exporter"] --> B["Prometheus scrape"]
    B --> C["TSDB head / WAL"]
    C --> Q["Local PromQL / rules"]
    C --> D["Remote write queues"]
    D --> E["Remote backend"]
    E --> F["Grafana / frontend"]
```

`up=1` chỉ chứng minh scrape target thành công, **không** chứng minh backend remote nhận sample hoặc Grafana truy vấn đúng tenant.

### 10.2. Self-metrics TSDB

```promql
prometheus_tsdb_head_series

rate(
  prometheus_tsdb_head_samples_appended_total[5m]
)

prometheus_tsdb_storage_blocks_bytes
```

Metrics/labels có thể thay đổi theo version. `head_series` phản ánh series trong TSDB head và có thể biến động do lifecycle/compaction. `samples_appended_total` đếm samples của metrics, **không** đếm HTTP requests ứng dụng. Cần so baseline theo metric family/job và overall capacity, không coi head-series giảm ngay sau drop target là yêu cầu bắt buộc.

### 10.3. Remote write metrics theo version

```promql
prometheus_remote_storage_samples_pending

rate(
  prometheus_remote_storage_failed_samples_total[5m]
)

rate(
  prometheus_remote_storage_retried_samples_total[5m]
)
```

Kiểm metric tồn tại trên `/metrics` của binary đang chạy. `samples_pending` tăng thoáng qua rồi drain chưa chứng minh data loss; **pending/failed/retried kéo dài**, remote sample freshness vượt SLO hoặc downstream query absent mới là tín hiệu nghiêm trọng.

### 10.4. Canary kiểm end-to-end remote

1. Ghi `prom_canary_info` sample/labels/timestamp tại Prometheus local.
2. Xác nhận scrape success và metric present sau relabel.
3. Ghi remote queue health, endpoint/status (không lộ secrets).
4. Query cùng logical canary tại remote backend đúng tenant/cluster.
5. Đo chênh lệch sample freshness, cân nhắc clock skew, caching, ingest delay.
6. Nếu có HA dedup, kiểm **cả A và B local** và representative remote result.
7. Chỉ ghi REMOTE_PATH PASS khi **có downstream evidence**; nếu thiếu quyền query downstream, đánh dấu `INSUFFICIENT_DATA`.

### 10.5. Cardinality và rollback storage

Một deployment thêm label `build_sha` hoặc `request_id` trên mọi samples có thể làm tăng series churn/cardinality; TSDB head có thể giữ series cũ trong một thời gian dù target đã bị drop. Remote backend có retention/downsampling riêng. **Không xóa TSDB/WAL/PVC** để “undo” thay đổi chưa được chẩn đoán; rollback instrumentation/relabel và kiểm lại samples/capacity trước.

## 11. Grafana: xác minh người dùng thực sự thấy đúng dữ liệu

### 11.1. Datasource có thể khác local Prometheus

Grafana có thể trỏ Prometheus local, load balancer trước HA pair, Thanos/Mimir/Cortex frontend hoặc backend theo tenant. Một `curl` local PASS không chứng minh dashboard đang truy vấn cùng nguồn. Lưu **datasource UID/name**, tenant/cluster, time range và query type.

### 11.2. Query Inspector làm bằng chứng

Với panel chịu ảnh hưởng:
- Ghi expression **sau macro expansion**.
- Ghi `start/end/step` UTC, Instant/Range, `maxDataPoints`/Min step.
- Ghi response type, labels/values, errors, datasource UID.
- So với canonical PromQL chạy cùng timestamp và backend.
- Xem panel transformations/Reduce (`Last,Mean,Max`) có che lỗi hay không.
- Kiểm TLS/auth/proxy/permissions nếu direct query PASS nhưng UI lỗi.

### 11.3. `$__rate_interval` sau thay đổi scrape

Grafana ước lượng:

\[
\$__rate\_interval = \max(\$__interval+S,\;4S).
\]

`S` dựa trên Grafana datasource/Min step, không tự đọc job-level scrape overrides. Nếu target scrape 60s nhưng datasource nghĩ 15s, macro có thể chọn `[1m]` khiến `rate` chỉ có một sample và No data dù `up=1`. Sửa scrape setting/Min step hoặc query window, không zero-fill.

### 11.4. Lỗi panel khác lỗi Prometheus

| Panel biểu hiện | Điều cần xác minh |
| --- | --- |
| No data | API success empty hay HTTP error; selector, variable, staleness? |
| Dữ liệu chậm | Remote queue, rule interval, backend cache/downsampling? |
| QPS spike | Counter reset, query step/window, HA dedup? |
| Histogram p95 lạ | Bucket schema/native-vs-classic, traffic count? |
| Mất một service | Relabel/job selector/cluster labels, rule output? |
| Last value vẫn xanh | Có bị reducer che khoảng dữ liệu thiếu? |

Dùng một dashboard canary gọn, refresh theo scrape/rule cadence; tránh tải 100 panels nặng mỗi 5 giây để kiểm một deploy.

## 12. Bảo mật, truy cập và kiểm toán hồ sơ thay đổi

### 12.1. Chỉ lưu chứng cứ được phép chia sẻ

`/api/v1/status/config`, logs và labels có thể chứa internal URLs, token references, tenant metadata hoặc PII. Hồ sơ chỉ nên có **commit/hash và diff đã redact**, URL nội bộ theo ACL, status/summary, sample keys đã ẩn danh. Không đưa bearer token/cookie/private key/kubeconfig vào ticket.

### 12.2. Canary không là nguồn rủi ro

- Dùng metrics synthetic không có dữ liệu khách hàng.
- Labels ổn định, low cardinality; không tự tạo `request_id`/random UUID labels.
- Không làm stress/load flood, không query high-cardinality history vô hạn.
- Có owner, TTL, cleanup và rollback plan.
- Không mở endpoints `/-/reload`/`/-/quit`/config public.
- Alert delivery test chỉ qua receiver sandbox đã phê duyệt.
- Đánh giá việc thay ConfigMap/Secret, reload và fault injection là **thao tác đổi trạng thái**, không read-only.

### 12.3. Vai trò

| Vai trò | Phạm vi |
| --- | --- |
| Change owner | Scope, risk, SLO, owner, rollback |
| Reviewer | Static check, test contract, security |
| Implementer | Deployment/rollback qua pipeline đã duyệt |
| Observer/SRE | PromQL, targets, rules, remote/Grafana evidence |
| App owner | Metric type, expected labels/presence/traffic |
| On-call/approver | GO/NO-GO và risk exception |
| Security | ACL, redaction, audit data retention |

Việc tài liệu học được viết xong không phải phê duyệt triển khai production.

## 13. Cổng quyết định GO / NO-GO / ROLLBACK

### 13.1. Sáu gates

| Gate | Mục tiêu | Evidence |
| --- | --- | --- |
| G0 Scope | Owner, risk, rollback, expected inventory | Approved ticket |
| G1 Preflight | Config/rules syntax, fixture test | `promtool` output/version |
| G2 Loaded | Correct config/flags/rule version | Status API, reload/restart |
| G3 Data | Target canary, samples, labels và freshness | Targets API, C01–C10 |
| G4 Behavior | Rules, remote write, Grafana, SLO | C11–C18 + downstream |
| G5 Handoff | Operational record, cleanup/owner | Ticket/evidence index |

Mỗi gate ghi `PASS`, `FAIL` hoặc `INSUFFICIENT_DATA`. Khi một Counter mới chưa có đủ hai samples, cho phép **observation window hữu hạn** theo scrape/evaluation intervals, không coi thiếu bằng chứng là tự PASS.

### 13.2. Flow và rollback

```mermaid
flowchart TD
    A["Approved change"] --> B{"Preflight PASS?"}
    B -->|Không| STOP["No deploy"]
    B -->|Có| C["Canary rollout / replica A"]
    C --> D{"Effective config đúng?"}
    D -->|Không| RB["Rollback / restore config"]
    D -->|Có| E{"Canary target+metric PASS?"}
    E -->|Không| RB
    E -->|Có| F{"Rules/remote/Grafana PASS?"}
    F -->|Không| RB
    F -->|Có| G["Expand rollout"]
    G --> H["Per-replica verify + evidence"]
    H --> I["GO + monitor"]
```

Rollback theo policy khi config sai, expected targets mất, rules critical failure, remote write lag/data-loss risk, cardinality/storage overload, hoặc dashboard/Alertmanager sai dữ liệu. Đừng rollback chỉ vì ứng dụng rolling restart làm Counter reset bình thường mà không vi phạm SLO.

### 13.3. HA A/B và rollback hoàn chỉnh

1. Lưu baseline riêng A/B, không chỉ query qua LB.
2. Deploy canary/change lên A theo compatibility strategy.
3. Kiểm G2–G4 trên A; xác nhận B không che lỗi của A ở remote.
4. Chỉ tiếp tục với B khi A PASS và approval cho phép.
5. Kiểm G2–G4 trên B và frontend/remote chung.
6. Nếu rollback, restore commit/image/config theo controller đúng; kiểm lại effective config và rule outputs.
7. Ghi việc đổi nhãn có thể tạo stale/series cũ+mới trong TSDB; rollback không tự xóa lịch sử.
8. Ghi owner, RCA, rollback validation, remote queue drain và follow-up.

Không ép mọi change vào chiến lược A-then-B nếu version compatibility hoặc Operator đòi migration đặc biệt; change plan phải ghi điều kiện đó.

## 14. Hồ sơ vận hành: biến kết quả truy vấn thành chứng cứ có thể kiểm toán

### 14.1. Một dòng chứng cứ phải trả lời sáu câu hỏi

Mỗi assertion nên có:
1. **What:** Câu truy vấn/hành động nào, test ID nào?
2. **Where:** Prometheus/backend, cluster, replica, job, tenant nào?
3. **When:** UTC timestamp/window, scrape/evaluation cycle nào?
4. **Expected:** Số series, labelset, value/threshold, trạng thái No data theo contract?
5. **Observed:** Thực tế trả gì và nguồn bằng chứng?
6. **Decision:** PASS/FAIL/INSUFFICIENT_DATA, ai xác nhận và hành động tiếp theo?

Khi chỉ có `value=1` không kèm query/labels/timestamp, không ai biết đó là `up` của canary mới hay một target cũ.

### 14.2. Mẫu change record đầy đủ (không phải cấu hình Prometheus)

```yaml
change_id: CHG-PROM-EXAMPLE-009
service: OBSERVABILITY_METRICS_PROMETHEUS
environment: staging
scope:
  summary: "Chuyển job checkout-api sang Kubernetes SD"
  change_type: [scrape, service_discovery, relabeling]
  expected_canary_job: prometheus-canary
  expected_production_job: checkout-api
release:
  git_commit: "<approved-commit-hash>"
  prometheus_version: "<captured-binary-version>"
  config_fingerprint: "<hash-of-approved-effective-config>"
  rule_fingerprint: "<hash-of-approved-rule-bundle>"
  deployment_ref: "<pipeline-run-or-operator-revision>"
ownership:
  implementer: "<assigned-role-or-team>"
  reviewer: "<reviewer-role>"
  rollback_owner: "<on-call-role>"
times:
  baseline_utc: "<YYYY-MM-DDTHH:mm:ssZ>"
  applied_utc: "<YYYY-MM-DDTHH:mm:ssZ>"
  verified_utc: "<YYYY-MM-DDTHH:mm:ssZ>"
baseline:
  target_count: "<measured-per-job-and-replica>"
  scrape_up: "<measured-per-target>"
  canary_metric_present: "<measured>"
  rule_failures: "<measured>"
  head_series: "<measured>"
verification:
  - test_id: C01
    datasource: "<prometheus-replica-a>"
    eval_time_utc: "<timestamp>"
    expression: 'up{job="prometheus-canary"}'
    expected: "exactly one sample, value 1"
    observed: "<redacted-response-summary>"
    evidence_ref: "<restricted-log-or-ticket-link>"
    verdict: INSUFFICIENT_DATA
  - test_id: C06
    datasource: "<prometheus-replica-a>"
    eval_time_utc: "<timestamp>"
    expression: 'prom_canary_info{job="prometheus-canary"}'
    expected: "one sample, correct labels and value 1"
    observed: "<redacted-response-summary>"
    evidence_ref: "<restricted-link>"
    verdict: INSUFFICIENT_DATA
decision:
  result: PENDING
  reason: "Await verified observations"
  approved_by: "<authorized-approver>"
rollback:
  trigger: "<preapproved-failure-condition>"
  revision: "<prior-good-version>"
  validation: "<verification-after-rollback>"
  owner: "<on-call-role>"
follow_up:
  actions: []
  canary_cleanup_due_utc: "<timestamp>"
```

Các dấu `<...>` là **placeholder trong ví dụ hồ sơ**, không được coi là một mẫu đã điền hoặc kết quả thực thi. Không đưa block này vào `prometheus.yml`. Trong bài học, chuỗi `INSUFFICIENT_DATA` là giá trị **minh họa ban đầu**, phải thay bằng quan sát thực sau khi chạy kiểm tra.

### 14.3. Đừng lưu “ngưỡng PASS” sau khi đã xem kết quả rồi mới chọn

Ví dụ một canary phải xuất **1 series value 1**:
- Nếu quan sát ra 0.9 hoặc 0.5, không chỉnh expected xuống 0.5 để biến bài kiểm xanh.
- Nếu phiên bản đổi semantics hợp lệ, mở PR thay contract và giải thích lý do.
- Với request QPS của app thật, expected có thể là “không giảm hơn X% khi đối chứng traffic stable” thay vì một absolute value.
- Ngưỡng phải định nghĩa **trước** change; ngoại lệ sau deploy cần approver và bằng chứng.

### 14.4. Có thể đính kèm evidence gì?

| Bằng chứng | Điểm mạnh | Điều cần redact |
| --- | --- | --- |
| `promtool` stdout/exit code | Syntax/unit fixtures | File paths hoặc config secrets |
| `/api/v1/status/config` diff | Effective YAML | Auth endpoints/secret refs |
| `/api/v1/status/flags` | Runtime immutable flags | Internal configuration values |
| Targets API | Discovery/health/labels | Internal IPs, credentials, URLs |
| PromQL JSON response | Expected labels/values/timestamp | Tenant/PII labels |
| Grafana Query Inspector | End-user path/step/data | Browser cookies, datasource tokens |
| Rule API/Alertmanager route | Rule state/delivery | Receiver endpoints/contact details |
| Remote write/TSDB metrics | Backend health and lag | Tenant/cluster internal labels |
| Deployment controller logs | Applied revision/rollback | Environment secrets |
| Change ticket review | Approval/owner/decision | Personal/account details theo policy |

### 14.5. Checksum không phải bằng chứng ứng dụng thành công

Một checksum của `prometheus.yml`:
- Chứng minh file/revision mà bạn đã hash.
- Không tự chứng minh process đã **load** file đó.
- Không chứng minh các referenced rule files đã đổi đúng.
- Không chứng minh labels sau SD/relabel và canary output.

Đối chiếu hash approved bundle với effective config/reload evidence, targets/rules API và canonical PromQL result. Ở Kubernetes, ConfigMap đã đổi nhưng Pod/config reloader chưa sync là failure mode có thật.

### 14.6. Hồ sơ phải ghi cả FAIL và NOT_RUN

Các test chưa được cấp quyền hoặc backend không expose metric không được điền zero. Dùng:
- `PASS`: Có observed evidence thỏa expectation.
- `FAIL`: Có observed evidence vi phạm expectation.
- `INSUFFICIENT_DATA`: Không đủ thời gian/mẫu/nguồn để kết luận.
- `NOT_RUN`: Không thực hiện (thiếu quyền, không có staging harness, không nằm scope).

Tách `NOT_RUN` khỏi `PASS` và ghi owner cho follow-up; không tuyên bố GO nếu một gate critical vẫn chưa được xác minh.

## 15. Thao tác kiểm tra read-only qua CLI/API

### 15.1. Chuẩn bị endpoint và quyền phù hợp

Các ví dụ dùng `http://127.0.0.1:9090` với giả định học viên có **môi trường local/staging được phép**. Trong production, thông thường cần HTTPS/mTLS/SSO và điều khiển quyền đọc; không dùng `curl -k` để bỏ xác minh TLS hoặc in bearer token vào terminal history.

Kiểm HTTP status khác với kiểm JSON `status` và `data.result`. Nếu không có quyền truy cập, đánh dấu NOT_RUN thay vì thay endpoint production bằng URL không được phép.

### 15.2. Health, readiness, config và flags

```bash
curl -sS -i 'http://127.0.0.1:9090/-/healthy'
curl -sS -i 'http://127.0.0.1:9090/-/ready'

curl -sS 'http://127.0.0.1:9090/api/v1/status/config'
curl -sS 'http://127.0.0.1:9090/api/v1/status/flags'
```

Hai endpoint đầu trả HTTP result về process/query readiness. Hai endpoint sau là dữ liệu cấu hình; không đính full response chưa redact lên ticket.

**Không gọi `POST /-/reload` chỉ để “check health”.** Nếu change đã được triển khai, chỉ đọc reload status/effective config.

### 15.3. Targets và rule state

```bash
curl -sS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'

curl -sS \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped'

curl -sS \
  'http://127.0.0.1:9090/api/v1/rules'
```

Lưu tóm tắt:
- Target count theo job/replica.
- Expected canary có active? `health, lastScrape, lastError`?
- Nhãn discovered vs nhãn sau relabel.
- Rule group health và evaluation timestamp.
- Các expected targets bị drop/disappeared có hợp lệ theo change không?

### 15.4. Instant query với timestamp xác định

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-canary"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'

curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prom_canary_info{job="prometheus-canary"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'
```

Ngày giờ chỉ là ví dụ; **không** giả định dataset hiện có samples lúc đó. Khi thực hiện, chọn UTC thời điểm sau reload và sau scrape đủ lâu. So cùng timestamp giữa replicas khi cần.

### 15.5. Query range để kiểm continuity

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus-canary"}' \
  --data-urlencode 'start=2026-12-06T04:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:10:00Z' \
  --data-urlencode 'step=30s'
```

Một `query_range` đánh giá biểu thức ở **các step timestamps**, không xuất trực tiếp từng raw scrape event hoàn hảo. Nếu cần kiểm chính xác timestamp raw samples, dùng tools/TSDB inspection phù hợp và phải hiểu lookback/staleness.

### 15.6. Kiểm metric post-relabel sau target UP

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=count_over_time(prom_canary_events_total{job="prometheus-canary"}[5m])'
```

Nếu count=1, `rate` chưa đủ mẫu. Nếu count rỗng dù target `up=1`, kiểm canary exporter exposition/metric relabel/schema. Không kết luận “PromQL hỏng” chỉ từ một cửa sổ ngắn.

### 15.7. `promtool` giúp chuẩn bị trước change

```bash
promtool --version
promtool check config prometheus.yml
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
promtool check service-discovery prometheus.yml checkout-api
```

Các filenames là minh họa; `promtool check service-discovery` có thể yêu cầu network/SD credentials ngay trong staging. Nếu không có fixture files, lệnh không chạy được; không tự tuyên bố PASS. `promtool` versions cần tương thích với Prometheus release của cụm.

## 16. Ma trận failure modes: từ “xanh” giả đến lỗi thật

| Triệu chứng | Lý do có thể | Truy vấn/chứng cứ giúp phân biệt | Hành động |
| --- | --- | --- | --- |
| Ready=200, canary mất | SD/relabel drop | Targets API, `up`, canary info | Chặn rollout, sửa selectors |
| Canary `up=1`, metric rỗng | Metric relabel drop hoặc exporter không phát | `scrape_samples_post_metric_relabeling`, exposition | Sửa source/relabel |
| Effective config vẫn bản cũ | Reloader/restart chưa áp dụng | Status config, reload timestamp | Check controller, rollback |
| `up=0` trên active target | TLS/auth/network/exporter error | `lastError`, scrape duration | Khắc phục endpoint/security |
| `up` không có series | Target không được discover/stale | Expected inventory, target API | Kiểm SD/namespace/keep/drop |
| Recording output vắng | Input selector rỗng/ít samples | `count_over_time`, rule API | Sửa input/cửa sổ |
| Rule error tăng | PromQL runtime lỗi/matching | Rule lastError + fixture test | Sửa expression/data contract |
| Remote backend No data | Queue/tenant/auth/lag | Pending/failed, downstream query | Kiểm remote path |
| Remote count gấp đôi | HA duplicate chưa dedup | Per-replica series/labels | Sửa HA dedup |
| Grafana No data, local PASS | Datasource khác hoặc variable sai | Query Inspector/UID/time | Đúng datasource/permissions |
| `rate` không có ngay | Counter mới một sample | `count_over_time` | Chờ observation có giới hạn |
| `head_series` tăng đột ngột | Label churn/high cardinality | Per-metric counts/labels | Chặn change/cleanup |
| Alert firing nhưng không gửi | Silence/inhibit/route | Alertmanager route/test receiver | Kiểm alert pipeline |
| HTTP 200, result=[] | Query hợp lệ nhưng không có matching series | JSON `data.result`, raw inputs | Data gate FAIL |
| All-green fleet nhưng A lỗi | B che A qua LB/dedup | Per-replica probes | Tách A/B |
| Rollback config xong, dashboard vẫn sai | Cache/series stale/rule window | Freshness/timestamp/datasource | Xác nhận từng tầng |

### 16.1. Không dùng một “health score” duy nhất

Một score `90/100` có thể che lỗi bắt buộc (ví dụ mất toàn bộ alerting critical nhưng 9/10 scrape checks pass). Phân loại:
- **Critical gates:** Config, expected data, rule health, security/data loss.
- **Supporting metrics:** QPS trends, CPU, head series within tolerances.
- **Informational:** Canary tick observed, screenshot, optional debugging.

Một critical FAIL dẫn tới NO-GO/ROLLBACK theo policy, không bị bù bởi nhiều điểm tốt không liên quan.

## 17. Lab staging: thực hiện từng gate mà không phá dịch vụ thật

### 17.1. Điều kiện bắt đầu

Chỉ dùng staging/test cluster có quyền. Cần:
- Một Prometheus Server hoặc query backend staging, quyền đọc relevant APIs.
- Canary exporter được quản lý với `prom_canary_info` và Counter synthetic.
- Git revision/config/rule bundle được phê duyệt.
- Expected target inventory và baseline per replica.
- Quyền thao tác rollout/reload **nếu** bài lab yêu cầu (do giảng viên/người triển khai, không tự mặc định).
- Có kênh lưu evidence đã redact và rollback plan.

**Trong nhiệm vụ viết bài này không thực hiện bất kỳ lệnh/test nào trên environment.** Người học phải cung cấp kết quả thực sau khi chạy.

### 17.2. Bước 1 — Khóa change ID và baseline

Ghi change ID, scope, owner, UTC start, config revision, current flags và target inventory. Chạy canonical C01–C18 trên baseline **trước** change, lưu outputs/labels/units và các metric vốn không có (NOT_APPLICABLE).

### 17.3. Bước 2 — Static checks

Dùng `promtool check config`, `check rules` và `test rules` trên đúng candidate revision. Lưu exit codes, version; nếu fail thì không deploy. Syntax-only lint không chứng minh job scrape được.

### 17.4. Bước 3 — Kiểm canary exporter độc lập

Đảm bảo endpoint `/metrics` xuất đúng `prom_canary_info=1` và Counter synthetics; labels ổn định, metric type HELP/TYPE hợp lý, không có sensitive data. Không bật canary load generator gây stress.

### 17.5. Bước 4 — Triển khai canary theo quyền

Implementer dùng pipeline/Operator chuẩn. Nếu có HA, chọn strategy canary/mixed-version tương thích. Observer đọc deployment revision và readiness, **không** tự gọi reload trái policy.

### 17.6. Bước 5 — Effective config/flags và reload

Đọc `/api/v1/status/config`, `/api/v1/status/flags`, config reload success/timestamp và controller logs. Xác minh commit/version đúng, không chỉ HTTP `/-/ready=200`.

### 17.7. Bước 6 — Discovery và scrape

Đọc active/dropped targets, xác nhận canary job/instance/address/labels/scheme/path. Sau đó chạy `up`, `scrape_duration_seconds`, `scrape_samples_scraped`. Thiếu target khác `up=0`; ghi đúng failure class.

### 17.8. Bước 7 — Canary series/freshness

Query `prom_canary_info` và `time()-timestamp(...)`. So exactly expected labelset/value, không bỏ qua nhãn cluster/namespace. Nếu metric không có dù `up=1`, kiểm exposition và metric relabeling.

### 17.9. Bước 8 — Counter readiness

Kiểm `count_over_time(prom_canary_events_total[W])`. Nếu chưa có hai samples, trạng thái WAIT_FOR_OBSERVATION trong budget; sau khi đủ samples mới so `rate`/`resets` với tick contract.

### 17.10. Bước 9 — Rules và alerting

So rule API với revision, query recording output, rule evaluation failures/missed, alert state và routing ở test receiver khi được phép. Không gửi page production chỉ để tạo bằng chứng.

### 17.11. Bước 10 — Remote write và storage

Kiểm pending/failed/retried, TSDB head/cardinality và downstream canary freshness. Nếu backend không accessible, gate remote là INSUFFICIENT_DATA chứ không PASS.

### 17.12. Bước 11 — Grafana user path

Mở canary dashboard/Explore, xác minh datasource UID, expanded query/time/step và user authorization. So C01/C06/C15 cùng UTC với direct API. Không dựa screenshot trống mà kết luận backend hỏng.

### 17.13. Bước 12 — Quyết định và cleanup

Tổng hợp các gates, owner/approver, evidence; nếu PASS và SLO ổn, mở rộng rollout theo kế hoạch. Nếu FAIL, kích hoạt rollback và chạy **lại các probes** để xác minh phục hồi. Canaries/test alerts được cleanup theo TTL/phê duyệt.

### 17.14. Ma trận 16 bài test

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Config syntax lỗi | Preflight dừng; không deploy |
| T02 | Ready=200 nhưng canary target absent | Data gate FAIL |
| T03 | Active target `up=0` | Báo scrape failure, không gọi absent |
| T04 | Active target UP, canary metric bị drop | Metric relabel/source FAIL |
| T05 | Canary Counter mới chỉ một sample | `rate` No data, WAIT_FOR_OBSERVATION |
| T06 | Canary sample đã đủ và tăng đều | Rate gần tick contract |
| T07 | Wrong namespace/cluster label | Label contract FAIL |
| T08 | Hai discovered targets cùng logical source | Detect duplicate/HA identity risk |
| T09 | Reload metric=1 nhưng config cũ | Effective config FAIL |
| T10 | Recording rule parse hợp lệ nhưng empty | Rule output/data gate FAIL |
| T11 | Alert firing nhưng route test không nhận | Alertmanager/routing FAIL |
| T12 | Remote pending kéo dài, downstream stale | Remote path FAIL |
| T13 | Grafana khác datasource local | Trace datasource/proxy/tenant, không false PASS |
| T14 | Head series tăng gấp nhiều lần ngoài budget | Cardinality gate FAIL |
| T15 | HA A hỏng, B vẫn query được | Per-replica check phát hiện A |
| T16 | Rollback xong nhưng data stale trong window | Cần post-rollback validation, không chỉ git revert |

Không cố tình phá hỏng production để chạy T02–T16; dùng isolated staging fixture hoặc mô phỏng. Nếu chưa có quyền/harness, ghi NOT_RUN.

## 18. Ví dụ `promtool test rules` cho change gate

### 18.1. Vì sao cần unit tests bên cạnh canary runtime?

Canary xác minh **đường thực tế** qua SD/scrape/TSDB, còn `promtool test rules` kiểm **ý nghĩa PromQL và state của rules** trên tập samples được xác định trước. Hai loại kiểm thử bổ sung nhau:
- Unit test có thể PASS dù production relabel drop input.
- Canary có thể UP dù rule expression sai nhãn hoặc đánh giá nhiều–nhiều.
- Bản deploy đúng cần cả syntax/runtime sample test và data path verification.

### 18.2. File rule minh họa `change-gate.rules.yml`

```yaml
groups:
  - name: change-gate
    interval: 1m
    rules:
      - record: canary:request_rate:by_service
        expr: |
          sum by (job, service) (
            rate(change_requests_total[5m])
          )

      - alert: CanaryTargetScrapeFailed
        expr: |
          up{job="prometheus-canary"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Canary scrape failed"
```

`change_requests_total` là synthetic Counter **chỉ có trong fixture**, không phải metric mặc định. Lưu ý alert trên chỉ phát hiện targets **có series `up=0`**, không phát hiện mục tiêu đã bị drop và không còn `up`; cần expected inventory/targets API cho phần đó.

### 18.3. File `change-gate.test.yml`

```yaml
rule_files:
  - change-gate.rules.yml

evaluation_interval: 1m

tests:
  - name: independent-counters-aggregate-after-rate
    interval: 1m
    input_series:
      - series: 'change_requests_total{job="canary-sim",service="checkout",instance="a"}'
        values: '0+60x10'
      - series: 'change_requests_total{job="canary-sim",service="checkout",instance="b"}'
        values: '100+120x10'
    promql_expr_test:
      - expr: 'canary:request_rate:by_service'
        eval_time: 10m
        exp_samples:
          - labels: 'canary:request_rate:by_service{job="canary-sim",service="checkout"}'
            value: 3
      - expr: 'sum(count_over_time(change_requests_total{instance="a"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: '{}'
            value: 5

  - name: canary-up-zero-triggers-alert-after-for
    interval: 1m
    input_series:
      - series: 'up{job="prometheus-canary",instance="canary-1:9105"}'
        values: '1 1 0 0 0 0'
    alert_rule_test:
      - eval_time: 1m
        alertname: CanaryTargetScrapeFailed
        exp_alerts: []
      - eval_time: 4m
        alertname: CanaryTargetScrapeFailed
        exp_alerts:
          - exp_labels:
              job: prometheus-canary
              instance: 'canary-1:9105'
              severity: warning
            exp_annotations:
              summary: "Canary scrape failed"

  - name: missing-target-is-not-up-zero
    interval: 1m
    input_series:
      - series: 'prom_expected_scrape_target{job="prometheus-canary",instance="canary-1:9105"}'
        values: '1 1 1'
    promql_expr_test:
      - expr: 'up{job="prometheus-canary"} == 0'
        eval_time: 1m
        exp_samples: []
      - expr: |
          prom_expected_scrape_target
          unless on (job, instance)
          up{job="prometheus-canary"}
        eval_time: 1m
        exp_samples:
          - labels: 'prom_expected_scrape_target{job="prometheus-canary",instance="canary-1:9105"}'
            value: 1
```

**Những điều cần tự xác minh bằng promtool:**
- Với hai independent instances tăng 60/phút và 120/phút, aggregate rate steady ≈ **3 events/s**.
- `count_over_time(...[5m])` tại t10m trên input mỗi 1m chọn các samples từ khoảng **(5m,10m]**, tức **5 samples**, không phải 6.
- Alert có `up=0` từ t2m, với `for:2m` dự kiến firing tại t4m khi rule evaluate liên tục.
- Case mất hẳn `up`: `up==0` rỗng, nhưng `expected unless up` phát hiện key mất.
- Expected labels của recording metric giữ `job,service`; metric name output là `canary:request_rate:by_service`.
- Không có dữ liệu canary app thật trong unit test fixture; đây là test logic, không phải end-to-end.

### 18.4. Lệnh thử (chỉ khi được phép ở môi trường test)

```bash
promtool check rules change-gate.rules.yml
promtool test rules change-gate.test.yml
```

Hai file trong ví dụ là **nội dung mô phỏng trong bài**; nhiệm vụ này không tạo file test ngoài thư mục được giao và chưa chạy `promtool`. Nếu kết quả thật khác kỳ vọng, xem version/semantics/timestamps, không sửa `exp_samples` vô lý chỉ để suite xanh.

### 18.5. Boundary cases cần bổ sung

Ngoài ba fixture chính, suite thực nên có:
- `up=1` nhưng `prom_canary_info` absent do metric relabel.
- `up` stale/target removed so với expected inventory.
- Counter mới chỉ một sample làm `rate` empty.
- Duplicate target identity làm tăng cardinality hoặc lỗi ingestion.
- Rule expression nhận nhãn `status` nhưng metric chỉ có `code`.
- Alert output mất `team/cluster` làm route sai.
- Native histogram schema khi instrumentation đổi.
- HA replicas gửi cùng logical series, cần dedup thay vì sum.

## 19. Case studies: thế nào là triển khai xanh giả?

### 19.1. Case A — Config reload success nhưng một job biến mất

Thay đổi `relabel_configs.keep` với regex nhận `app=checkout`, nhưng Pod canary thật có label `app=checkout-api`.

**Bằng chứng:**
- `promtool check config` PASS.
- `prometheus_config_last_reload_successful=1` và timestamp mới.
- `/-/ready` 200.
- `/api/v1/targets?state=dropped` có canary (nếu dropped retained).
- `up{job="checkout-api"}` không có canary series; `prom_canary_info` absent.

**Quyết định:** G2 PASS, G3 FAIL, **NO-GO/rollback theo policy**. Không chờ thêm nhiều scrape intervals vì target đã bị filtered hoàn toàn.

### 19.2. Case B — Target UP nhưng histogram biến mất

`metric_relabel_configs` mới chỉ giữ metrics khớp regex `http_requests_.*`, vô tình bỏ `http_request_duration_seconds_bucket`.

**Bằng chứng:** `up=1`, `scrape_samples_scraped` bình thường, `scrape_samples_post_metric_relabeling` giảm, histogram query rỗng, dashboard p95 mất. **Không** coi UP là data gate PASS. Kiểm actual regex và metric names, sửa keep/drop logic.

### 19.3. Case C — Remote write queue tăng, Grafana vẫn xanh

Grafana trỏ local Prometheus nên canary panel UP; remote-write endpoint bị lỗi auth, long-term backend không nhận data.

**Bằng chứng:** `prometheus_remote_storage_samples_pending` tăng, failed/retried tăng, remote canary metric stale/missing. **Quyết định:** Local data path PASS nhưng remote path FAIL; phải xử lý theo SLO remote trước GO cuối.

### 19.4. Case D — HA che một replica chưa nạp config

Prometheus A đã reload và canary UP. Prometheus B vẫn version cũ; query qua LB chỉ trả A, dashboard xanh.

**Bằng chứng:** Per-replica status/config hashes khác, B không có canary target, remote result dedup che vấn đề. **Quyết định:** G2/G3 của B FAIL, không xem fleet query xanh là đủ.

### 19.5. Case E — Rule health xanh nhưng recording output biến mất

Một rule `sum by(service)(rate(http_requests_total{code=~"5.."}[5m]))`; ứng dụng đổi label `code` thành `status`.

**Bằng chứng:** Rule parse/evaluate thành công với vector rỗng; `rule_evaluation_failures_total` không tăng; recording series stale; raw input metric với nhãn `status` vẫn có. **Quyết định:** Data/behavior gate FAIL; sửa expression/migration test. Không tạo zero để che missing metric family.

### 19.6. Case F — Thêm dynamic label làm cardinality tăng 10×

Canary metric ổn nhưng một exporter production thêm label `session_id`, khiến mỗi request tạo một series mới.

**Bằng chứng:** `prometheus_tsdb_head_series` tăng, per-metric series counts và memory/WAL tăng, query performance giảm. **Quyết định:** Fail capacity/cardinality gate dù `up=1` và rules hiện chưa báo lỗi. Sửa instrumentation/relabel, không xóa TSDB.

### 19.7. Case G — Grafana No data do datasource/step khác

Local canary `prom_canary_info` có sample; Grafana trỏ Mimir tenant khác, và rate panel dùng `[$__rate_interval]` với scrape interval sai.

**Bằng chứng:** Query Inspector cho UID/tenant khác; macro expand `[1m]` trong khi scrape 60s, `count_over_time=1`. **Quyết định:** Không quy lỗi ngay cho Prometheus local; sửa datasource/permissions/range rồi đối chiếu đúng owner.

### 19.8. Case H — Rollback config đúng nhưng dữ liệu chưa phục hồi

Sau lỗi metric relabel, team revert config. `/-/ready` xanh nhưng `rate(counter[5m])` chưa có vì Counter chỉ mới xuất trở lại một sample; recording rule output vẫn stale, remote write đang drain.

**Bằng chứng:** Effective config cũ đã nạp, target UP, metric raw present, `count_over_time[5m]=1`, rule output chưa fresh. **Quyết định:** G2 PASS, G3/G4 **WAIT_FOR_OBSERVATION** trong budget, chưa ghi “rollback complete” cho tới khi phục hồi đúng SLO hoặc cần escalation.

## 20. Runbook xử lý rollout sai: 20 bước

### 20.1. Trình tự on-call

1. **Khóa Change ID:** UTC time, approved commit/image digest, scope, owner/approver.
2. **Chọn đúng backend:** local Server, Agent→remote backend, HA LB hay query frontend.
3. **Ghi hiệu ứng người dùng:** Grafana/alerts/scrape/remote write/capacity SLO.
4. **Kiểm preflight evidence:** `promtool check config/rules/test` có chạy trên candidate version không?
5. **Kiểm deployment controller:** image/config revision thực, Pod readiness/restarts.
6. **Kiểm effective config:** `/api/v1/status/config` so expected đã redact.
7. **Kiểm flags:** `/api/v1/status/flags`, nhất là những flags không reload được.
8. **Kiểm reload state:** success/timestamp/log, so với change start.
9. **Kiểm active/dropped targets:** expected list, discovered vs target labels, URL/health/lastError.
10. **Kiểm `up` riêng từng target:** 0 vs absent, per-replica, không dựa `sum(up)`.
11. **Kiểm canary metric:** `prom_canary_info` labels/value, age/freshness.
12. **Kiểm Counter sample coverage:** `count_over_time` trước `rate`; nhận diện ít mẫu sau deploy.
13. **Kiểm metric relabel:** scraped/post-relabel sample counts, metric schema.
14. **Kiểm recording rules:** loaded names, lastError/lastEvaluation, output freshness/labels.
15. **Kiểm alerting route:** pending/firing, silence/inhibition, test receiver nếu được phép.
16. **Kiểm TSDB/remote write:** series budget, queues/failures, downstream canary.
17. **Kiểm Grafana:** datasource UID, expanded query/time/step và panel transformations.
18. **Phân loại root cause:** config stale, SD drop, scrape error, sample drop, rule error/empty, remote lag, cardinality hoặc UI mismatch.
19. **Quyết định GO/ROLLBACK:** theo critical gates và risk budget; rollback bằng pipeline hợp lệ, chạy lại checks.
20. **Bàn giao:** ticket/owner, evidence, UTC timeline, user impact, limitations, canary cleanup, follow-up.

### 20.2. Nhánh nhanh theo triệu chứng

| Triệu chứng | Kiểm đầu tiên | Không nên làm |
| --- | --- | --- |
| Target không xuất hiện | SD + relabel + expected inventory | Chỉ tăng `rate` window |
| Target `up=0` | LastError, DNS, TLS, auth, scrape timeout | Gọi là target absent |
| UP nhưng app metric mất | Exposition + metric relabel | Kết luận scrape OK toàn bộ |
| Recording rule stale | Raw input + rule API | Đổi alert threshold để khỏi No data |
| Remote stale | Queue + downstream query + tenant | Tuyên bố PASS vì local UP |
| Grafana sai | UID/tenant/query range/step | Sửa local Prometheus không đúng owner |
| Cardinality tăng | Per-family labels, deployment diff | Xóa WAL/blocks |
| HA A lỗi | Truy vấn riêng A, B | Gộp fleet để che A |
| Rollback chưa trả đủ data | Count samples/freshness/rule cycles | Đánh dấu rollback complete chỉ vì Pod ready |

### 20.3. Mẫu triage ngắn

```text
CHANGE_ID:
UTC_INCIDENT_WINDOW:
APPROVED_REVISION / EFFECTIVE_REVISION:
PROMETHEUS_VERSION / REPLICA / QUERY_BACKEND:
EXPECTED_TARGETS / ACTIVE_TARGETS / DROPPED_TARGETS:
UP_PER_TARGET / LAST_SCRAPE / LAST_ERROR:
CANARY_INFO / SAMPLE_AGE / COUNT_OVER_TIME:
SCRAPED_VS_POST_RELABEL_SAMPLE_COUNTS:
RULE_HEALTH / ERRORS / OUTPUT_FRESHNESS:
TSDB_SERIES / REMOTE_WRITE_QUEUE / DOWNSTREAM_RESULT:
GRAFANA_DATASOURCE_UID / EXPANDED_QUERY / STEP:
SLO_IMPACT / DATA_LOSS_RISK:
FAILED_GATE:
GO_NO_GO_ROLLBACK_DECISION:
ROLLBACK_VALIDATION:
OWNER / APPROVER / EVIDENCE_LINKS (redacted):
FOLLOW_UP / CANARY_CLEANUP:
```

**Không** điền một mục là PASS nếu nguồn dữ liệu thực không còn sẵn. Nếu một kiểm tra không thực hiện được, ghi `NOT_RUN` hoặc `INSUFFICIENT_DATA` và tác động tới GO decision.

## 21. Bài tập tình huống có đáp án

Các tình huống dưới đây đều là **giả định đào tạo**, không phải kết quả kiểm thử đã chạy. Đáp án nhấn mạnh dữ liệu và điều kiện ra quyết định.

### Bài 1 — Deployment xanh nhưng target mất

`promtool check config` PASS, `/-/ready` HTTP 200; canary không có trong `/api/v1/targets`. Kết luận GO?

**Đáp án:** Không. Static/ready gates có thể PASS, nhưng data gate FAIL: target không được discovery hoặc bị relabel drop. So expected inventory, SD discovered labels, keep/drop rules rồi rollback/sửa theo policy.

### Bài 2 — `up=0` khác không có `up` thế nào?

Target A có `up=0`, target B hoàn toàn không có series `up`. Có thể gom cả hai là “scrape timeout” không?

**Đáp án:** Không. A hiện được discover nhưng scrape failed; B có thể bị drop/không discover/stale. Cần `/api/v1/targets` và inventory độc lập; chỉ tăng timeout không giúp target không được discovery.

### Bài 3 — `up=1` nhưng metric canary absent

Canary target UP, `prom_canary_info` không xuất hiện sau nhiều scrapes. Điều này có chứng minh job healthy?

**Đáp án:** Chỉ chứng minh scrape endpoint trả thành công. Có thể exporter không phát metric, metric relabel loại series hoặc selector/labels đổi. C06 FAIL; kiểm exposition, post-relabel sample metrics và target labels.

### Bài 4 — Sau deploy, Counter mới có một sample

`prom_canary_events_total` xuất hiện, `count_over_time(...[2m])=1` và `rate(...[2m])` empty. Có rollback ngay không?

**Đáp án:** Chưa chắc. `rate` cần ≥2 samples cùng series. Nếu mới qua một scrape, ghi WAIT_FOR_OBSERVATION trong budget; nếu vẫn chỉ một sample sau nhiều chu kỳ và gate deadline, đánh FAIL.

### Bài 5 — Metric gauge và Counter làm hai việc gì?

Canary cần kiểm sample presence và rate. Nên chỉ dùng `prom_canary_events_total` không?

**Đáp án:** Không nên. Gauge ổn định `prom_canary_info=1` kiểm presence/labels, Counter tăng đơn điệu theo tick kiểm rate và resets sau khi có đủ samples. Cả hai bổ sung nhau.

### Bài 6 — `sum(up)` làm sai kết luận

Expected 3 targets, hiện có 2 targets, cả hai UP. `sum(up)=2`, team nói “100% targets healthy” vì cả hai hiện có UP. Đúng không?

**Đáp án:** Không. Expected 3 còn actual 2; missing target không có `up`. Dùng expected inventory và target API, không dùng chỉ mẫu số actual hiện có.

### Bài 7 — `absent(up)` có kiểm từng instance mất không?

Trong một job có 5 targets, một target missing. Query `absent(up{job="api"})` có báo không?

**Đáp án:** Không nếu ít nhất một series `up` của job còn. Dùng selector cụ thể hoặc expected inventory `unless on(job,instance) up` để phát hiện từng key thiếu.

### Bài 8 — Reload metric success=1 là đã nạp revision mới?

Sau deploy config mới, `prometheus_config_last_reload_successful=1` nhưng timestamp từ ngày hôm trước. Có thể ghi G2 PASS không?

**Đáp án:** Không. 1 có thể phản ánh lần reload cũ. So timestamp/controller logs và `/api/v1/status/config` với approved revision; nếu khác, G2 FAIL hoặc INSUFFICIENT_DATA.

### Bài 9 — `/-/healthy` và `/-/ready` khác nhau

Management `/-/healthy` trả 200, `/-/ready` không trả 200. Có nên xem Prometheus ready?

**Đáp án:** Không. Healthy là process health endpoint; ready phản ánh khả năng phục vụ requests/queries. Nhưng ngay cả ready=200 cũng chưa chứng minh targets/rules đúng.

### Bài 10 — Đổi CLI flags bằng config reload

Team sửa `--query.max-concurrency` trong một file YAML rồi trigger reload và nói flag đã thay. Phải kiểm gì?

**Đáp án:** Nhiều CLI flags là immutable lúc process start, không đổi qua reload YAML. Kiểm thực tế ở `/api/v1/status/flags`/binary startup args và deployment revision; có thể cần rolling restart theo policy.

### Bài 11 — Rule parse được nhưng output rỗng

Ứng dụng đổi nhãn `code` thành `status`; recording rule cũ vẫn query `code=~"5.."`, evaluation failures không tăng. Có PASS không?

**Đáp án:** Không. Rule có thể evaluate thành công với vector rỗng. G4 FAIL vì output/freshness và input contract không còn. Sửa/migrate selector và test fixtures.

### Bài 12 — Alert firing nhưng không gửi thông báo

`/api/v1/alerts` có firing; Alertmanager đang silence. Có thể kết luận notification path PASS?

**Đáp án:** Không. Phải kiểm routing/silences/inhibition, dùng test receiver được phê duyệt. Không gửi critical test alert tới production pager.

### Bài 13 — Config mới có remote write nhưng Grafana backend trống

`up=1` và local canary query PASS, remote backend không thấy series. Có GO không?

**Đáp án:** Nếu remote data path là critical, chưa GO. Kiểm queue pending/failed/retried, auth/tenant/latency và downstream freshness. Local scrape không chứng minh remote ingestion.

### Bài 14 — Remote pending thoáng qua

Sau rollout `prometheus_remote_storage_samples_pending` tăng 50 rồi về 0, downstream canary fresh. Có phải data loss?

**Đáp án:** Chưa. Queue có thể tăng tạm do burst; cần xu hướng pending/failed/retries, WAL retention và downstream query. Không page chỉ vì một giá trị pending >0.

### Bài 15 — Hai HA replicas và dữ liệu gấp đôi

Backend trả canary rate khoảng 0.67/s, trong khi một test controller tăng 5/15s (~0.33/s) và cả hai Prometheus replicas cùng scrape. Giả thuyết?

**Đáp án:** Có thể chưa dedup HA replicas, bị **double count**. So A/B local, remote labels/HA dedup config, query semantics; không dùng sum all replicas làm measurement độc lập.

### Bài 16 — Một replica lỗi bị LB che

A có canary target, B không có; LB/Grafana luôn route A. Ghi “HA cluster PASS” được không?

**Đáp án:** Không. G2/G3 cho B FAIL dù user query qua LB xanh. Check per-replica effective config/targets/metrics trước GO.

### Bài 17 — TSDB series tăng sau deploy

`prometheus_tsdb_head_series` tăng 2× sau thêm label `session_id`; canary UP và QPS đúng. Có nên bỏ qua?

**Đáp án:** Không. Rủi ro cardinality/TSDB/remote-write costs lớn, có thể thành incident. Kiểm per-family label churn/head samples, rollback instrumentation hoặc giới hạn theo policy; không xóa TSDB/WAL.

### Bài 18 — Metric relabel drop nhưng `up` vẫn khỏe

Một `metric_relabel_configs.keep` lọc nhầm histogram metrics. `up=1` vẫn xuất hiện. Có mâu thuẫn?

**Đáp án:** Không. `up` là scrape-generated status, metric relabel thường áp cho ordinary scraped series, không phải `up`. Kiểm actual histogram series và post-relabel counts.

### Bài 19 — `$__rate_interval` không đủ

Target scrape60s, Grafana datasource khai báo15s; macro ra `[1m]` và rate empty. Đó có phải Counter mất?

**Đáp án:** Chưa. Cửa sổ `[1m]` có thể chỉ một sample vì biên trái mở; kiểm raw Counter và `count_over_time`. Sửa datasource S/Min step/range.

### Bài 20 — Baseline QPS thay đổi do chiến dịch

Trước deploy QPS 100/s, sau deploy 160/s; ingress logs xác nhận marketing campaign. Có thể nói deploy làm QPS tăng 60%?

**Đáp án:** Không. Before/after không phải causal proof nếu workload khác. Dùng canary synthetic và đối chứng traffic/control group; đo integrity targets/rules/labels thay vì đặt exact QPS equality.

### Bài 21 — Có quyền local nhưng không quyền query remote

Local checks đều PASS; remote long-term backend bắt buộc cho SLA nhưng không thể query. Nên ghi gì?

**Đáp án:** `INSUFFICIENT_DATA` cho remote gate, owner/permission gap và next action. Không tự ghi PASS vì không phát hiện error ở local.

### Bài 22 — Query 200 nhưng `result=[]`

Canonical query trả HTTP 200 và `status="success"`, `data.result=[]` dù contract đòi đúng một canary gauge. PASS?

**Đáp án:** Không. HTTP API evaluate thành công nhưng **không có series cần thiết**: data gate FAIL. So raw metric/labels/time/retention/SD.

### Bài 23 — Static canary có kiểm Kubernetes SD không?

Thay Kubernetes SD/relabel của checkout-api, nhưng canary nằm ở job static độc lập và UP. Có đủ chứng cứ change path mới?

**Đáp án:** Không. Canary phải đi qua **đúng đường thay đổi** (Kubernetes SD selectors, relabel, auth). Canary ở đường cũ chỉ chứng minh đường cũ đang sống.

### Bài 24 — Rollback revision xong thì đóng incident ngay?

Sau revert, ready=200 và target UP; recording ratio vẫn stale vì Counter có một sample, remote queue chưa drain. Có thể đóng như “recovered”?

**Đáp án:** Chưa. Phải kiểm effective revision, samples đủ cho rate, recording output fresh, remote downstream và Grafana SLO. Trạng thái recovery có thể đang `WAIT_FOR_OBSERVATION` theo budget.

### Bài 25 — Truy vấn canonical mà không ghi UTC

Một người lưu `up{job="canary"}=1` mà không ghi datasource, timestamp và labels. Có đủ audit không?

**Đáp án:** Không. Không biết nguồn/replica nào được đo, khi nào hay selector có lấy nhầm target cũ. Cần ID, query, expected/observed, labels, UTC, source/commit, evidence ref và verdict.

### Bài 26 — Không có quyền fault injection

Staging không cho phép disable scrape/kill Pod để thử alert. Có nên chạy production để lấy bằng chứng?

**Đáp án:** Không. Dùng promtool fixtures/isolated test harness hoặc đánh dấu NOT_RUN cho fault scenario, ghi risk owner. Không phá production để hoàn thành checklist.

### Bài 27 — Alert guard chỉ dùng recording ratio

Team đặt alert “missing metrics” dựa `service:http_error_ratio:rate5m`; khi source bị drop, cả recording ratio lẫn guard không có series. Sửa thế nào?

**Đáp án:** Tách guard độc lập dựa expected inventory, `up`, source metric presence và rule failure metrics. Không để data-quality guard phụ thuộc output có nguy cơ biến mất.

### Bài 28 — Khi nào GO?

G0/G1/G2 PASS, G3 canary gauge PASS nhưng remote query chưa kiểm và change thuộc remote-write critical; G4 không đủ dữ liệu. Có thể GO vì “phần lớn test xanh” không?

**Đáp án:** Không theo critical gates. G4 là `INSUFFICIENT_DATA`, phải có evidence downstream hoặc risk exception có thẩm quyền theo quy trình trước khi GO. Không dùng trung bình số test PASS để bù gate bắt buộc.

## 22. Checklist nghiệm thu sau triển khai Prometheus

### 22.1. Trước triển khai

- [ ] Change ID, scope, owner, reviewer, approval, rollback revision được xác định.
- [ ] Có **expected targets/labels/metrics/rules** và SLO/budget trước khi xem kết quả.
- [ ] Đã phân loại thay đổi scrape/SD/relabel/rules/remote/Grafana/TSDB/security.
- [ ] Có baseline per-replica và backend/datasource identity chính xác.
- [ ] Đã chạy `promtool check config` trên candidate config có referenced rule files.
- [ ] Đã chạy `promtool check rules` và unit fixtures có liên quan.
- [ ] Đã có canary target đi qua **cùng đường thay đổi**; không nằm hoàn toàn ngoài phạm vi.
- [ ] Canary có metrics synthetic, labelsets ổn định, không gây PII/cardinality explosion.
- [ ] Critical gates/observation deadline/rollback triggers được phê duyệt.
- [ ] Không dựa vào `--syntax-only` như một sự thay thế kiểm tra data path.

### 22.2. Config, runtime và target discovery

- [ ] Kiểm `/-/healthy`, `/-/ready` theo đúng semantics; không dùng một check thay tất cả.
- [ ] `/api/v1/status/config` khớp effective config mong đợi.
- [ ] `/api/v1/status/flags` khớp runtime flags (không mặc định reload đổi flags).
- [ ] Reload/restart có timestamp/controller evidence của **lần thay đổi này**.
- [ ] Targets API active/dropped được đối chiếu expected inventory.
- [ ] Discovered labels, post-relabel labels, `scrapeUrl` và job/instance identity đúng.
- [ ] Không có unexpected target drop, duplicate logical source hoặc cross-cluster label collision.
- [ ] `up=0` được phân biệt với **up series absent**; có expected inventory độc lập.
- [ ] Scrape duration/timeout/error và `scrape_samples_scraped` trong budget.
- [ ] Metric relabeling được kiểm bằng canary metric presence và post-relabel sample count.

### 22.3. Canonical queries và kết quả

- [ ] C01–C18 có test IDs, expression, datasource, UTC evaluation time/window/step.
- [ ] `prom_canary_info` đúng **expected labels, number of series, value 1**.
- [ ] `time()-timestamp(canary)` xác minh sample mới, không dùng cached/stale series.
- [ ] Counter mới có ≥2 samples trước khi đánh giá `rate`; `count_over_time` được ghi.
- [ ] Query `status=success,result=[]` không được coi là metric presence PASS.
- [ ] Một metric không có series không bị `or vector(0)` biến thành healthy zero.
- [ ] `rate` trước `sum`, HA dedup vs independent shards đúng data contract.
- [ ] Error numerator/denominator cùng population, kiểm denominator=0/absent.
- [ ] Histogram classic/native và request count đi cùng latency p95/p99.
- [ ] Labels `cluster/namespace/service/team/instance` giữ đúng trong rules và dashboards.
- [ ] `resets`/process restart/label churn được xem khi Counter thay đổi sau rollout.

### 22.4. Rules, Alertmanager, storage và Grafana

- [ ] `/api/v1/rules` cho thấy đúng rule groups/version và health.
- [ ] Recording outputs mới, đúng labels/value/number/freshness.
- [ ] Rule failures/missed iterations không tăng bất thường per replica/group.
- [ ] Alerting `for`/labels/annotations/route đúng fixture và runtime.
- [ ] End-to-end notification test (nếu có) chỉ dùng test receiver được phê duyệt.
- [ ] `prometheus_tsdb_head_series`/ingestion/storage budget không có regression lớn.
- [ ] Remote write pending/failed/retried trends và downstream canary freshness được kiểm.
- [ ] HA A/B được kiểm độc lập, backend dedup không che replica lỗi.
- [ ] Grafana datasource UID, query Inspector, macro-expanded window và step đúng.
- [ ] Dashboard No data/error được phân loại, không làm tròn/zero-fill để che data loss.

### 22.5. Hồ sơ và quyết định cuối

- [ ] Có ticket/evidence index với commit/hash, image digest, time, owner và approver.
- [ ] Expected/observed/threshold, PASS/FAIL/INSUFFICIENT_DATA/NOT_RUN được ghi cho mỗi test.
- [ ] Sensitive config/labels/logs/credentials đã redact; ACL và retention phù hợp.
- [ ] Mọi critical gate PASS hoặc exception được phê duyệt theo policy (không tự miễn trừ).
- [ ] Nếu rollback, đã kiểm lại config, targets, samples, rules, remote và Grafana.
- [ ] Có canary cleanup/TTL, follow-up và post-deploy monitoring window.
- [ ] Không xóa TSDB/WAL hoặc làm fault injection production để hoàn tất bài.
- [ ] Bài Markdown hướng dẫn không được trình bày như **đã thực hiện staging tests hoặc STEP 6 Content QA**.

## 23. Tài liệu tham khảo chính thức

Đọc cùng **phiên bản binary Prometheus, Prometheus Operator và Grafana thực tế**. Các flags, API fields và self-metrics có thể thay đổi theo release.

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `rule_files`, reload semantics.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `/-/reload`, SIGHUP và lifecycle safety.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `targets`, `rules`, `alerts`, `status/config`, `status/flags`.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `check service-discovery`, `test rules`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `input_series`, `promql_expr_test`, `alert_rule_test`, expected labels and values.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation groups, recording output, syntax validation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, annotations và rule evaluation.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selector, lookback, staleness, range query step.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `timestamp`, `count_over_time`, `absent`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on`, `ignoring`, `unless`, aggregate cardinality.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention và storage considerations.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): remote write queues, resource budget, lag và restart/connection behavior.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metrics naming/type, canary instrumentation, avoid cardinality issues.
- [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource identity, query path, authentication và troubleshooting.
- [Grafana — Template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` và relationship với scrape interval/Min step.
- [Grafana — Query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): range/instant queries, panel step và Query Inspector.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): ServiceMonitor, PodMonitor, PrometheusRule, labels/selectors trong Kubernetes.

**Thông điệp kết thúc:** Sau một thay đổi Prometheus, **bằng chứng tốt nhất không phải chỉ là một nút triển khai màu xanh**, mà là chuỗi kiểm chứng “bản cấu hình đúng → target đúng → sample mới và đủ → PromQL/rules đúng → downstream/Grafana đúng → hồ sơ và người chịu trách nhiệm rõ ràng”. Khi một mắt xích còn thiếu, quyết định vận hành phải phản ánh đúng mức độ không chắc chắn thay vì tự động thông qua thay đổi.
