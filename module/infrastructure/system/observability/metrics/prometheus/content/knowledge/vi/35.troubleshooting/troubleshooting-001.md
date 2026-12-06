# Đích không xuất hiện do khám phá dịch vụ hoặc bị relabel loại bỏ

## 1. Tình huống: ứng dụng hoạt động nhưng Prometheus không có target

Nhóm vận hành triển khai `checkout` vào namespace `payments`. Ứng dụng đang trả HTTP 200 cho `/metrics` khi truy cập từ Pod giám sát, nhưng bảng **Status → Targets** của Prometheus không có `checkout`. Dashboard báo “No data”; truy vấn:

```promql
up{job="checkout"}
```

trả **vector rỗng**, không phải `0`.

Có ít nhất hai hướng điều tra hoàn toàn khác nhau:

1. **Service discovery (SD) không phát hiện đối tượng**: job không cấu hình đúng, namespace/selector/RBAC không cho phép tìm Pod/Service/EndpointSlice, file SD không chứa target, hoặc đối tượng chưa có endpoint.
2. **Service discovery đã phát hiện nhưng target relabeling loại bỏ đối tượng**: một quy tắc `keep`, `drop`, `keepequal`, `dropequal` hoặc `hashmod` kết hợp `keep` đã cho kết quả loại target. Target đó không được scrape nên Prometheus **không sinh series `up` cho nó**.

Còn một nhóm thứ ba cần tách biệt: **target vẫn hiện ở Targets nhưng ở trạng thái DOWN** vì HTTP/TLS/auth/network/exporter error. Nhóm thứ ba không phải trọng tâm chính của bài “đích không xuất hiện”; sửa scrape timeout không thể tạo lại một target đã bị loại từ trước.

### Phạm vi và mục tiêu

Bài thuộc chương **Xử lý sự cố**, tiêu đề **“Đích không xuất hiện do khám phá dịch vụ hoặc bị relabel loại bỏ”**, của module `OBSERVABILITY_METRICS_PROMETHEUS` về mô hình scrape, discovery, relabeling, PromQL, rules, TSDB, Grafana, cardinality và vận hành Prometheus. `SPECIAL_NOTE` được giao rỗng, không bổ sung ràng buộc học thuật riêng.

Sau bài học, người học có thể:

1. Vẽ luồng **SD → discovered target → target relabeling → active target → scrape → metric relabeling → TSDB**.
2. Tách các trạng thái **không được phát hiện**, **bị drop**, **active nhưng DOWN**, **UP nhưng metric không có** và **PromQL chọn sai labels**.
3. Dùng **Status → Service Discovery**, **Status → Targets**, API `/api/v1/targets` và **Status → Configuration** để xác định giai đoạn xảy ra lỗi.
4. Đọc `discoveredLabels`, `labels`, `scrapePool`, `scrapeUrl`, `health`, `lastError` trong API.
5. Giải thích vì sao `keep` khi regex không match sẽ loại target; `drop` khi regex match sẽ loại target.
6. Tính tay các bước relabel theo thứ tự, bao gồm nối `source_labels`, regex match, `replace`, `labelmap` và `__address__`.
7. Biết sự khác nhau giữa `relabel_configs`, `metric_relabel_configs` và `write_relabel_configs`.
8. Điều tra Kubernetes SD/ServiceMonitor/PodMonitor qua namespace, labels, named ports, EndpointSlices, RBAC và Operator selectors.
9. Triển khai lab an toàn bằng `file_sd_configs`, cho một target được giữ và một target bị drop, rồi khôi phục.
10. Thiết kế diagnostic queries và cảnh báo không dựa duy nhất vào `up == 0`.
11. Kiểm soát sửa cấu hình theo một thay đổi nhỏ, test `promtool check config`, theo dõi trước/sau và rollback.
12. Biết những sai lầm làm mất toàn bộ targets hoặc tạo double scrape/cardinality khi “chữa nhanh”.

## 2. Luồng xử lý target trong Prometheus

```mermaid
flowchart TD
    CONFIG["scrape_config<br/>job + SD configuration"]
    SD["Discovery provider<br/>Kubernetes / file / DNS / static / Consul"]
    RAW["Discovered targets<br/>__address__ + __meta_* + user labels"]
    RELABEL["relabel_configs<br/>target-level: keep/drop/replace"]
    DROP["Dropped target<br/>No scrape, no up series"]
    ACTIVE["Active target<br/>final labels + scrape URL"]
    SCRAPE["HTTP GET /metrics"]
    DOWN["Scrape failed<br/>up=0 if scheduler operates"]
    OK["Scrape succeeded<br/>up=1"]
    METRIC["metric_relabel_configs<br/>filter/modify samples"]
    TSDB["TSDB / PromQL / Grafana"]

    CONFIG --> SD --> RAW --> RELABEL
    RELABEL -->|"relabel rejects"| DROP
    RELABEL -->|"target kept"| ACTIVE
    ACTIVE --> SCRAPE
    SCRAPE -->|"failure"| DOWN
    SCRAPE -->|"success"| OK --> METRIC --> TSDB
```

Đây là cây quyết định **theo thứ tự nhân quả**, không nên nhảy thẳng từ “Grafana không thấy metric” sang tăng `scrape_timeout`.

### 2.1. Discovery không tạo ra target

Ví dụ: `kubernetes_sd_configs` chỉ xem namespace `monitoring` nhưng ứng dụng ở `payments`. Dù app Pod ready và exporter hoạt động, Prometheus chưa từng nhận metadata của Pod để đánh giá relabel.

**Vị trí lỗi:** provider/scope/configuration/RBAC hoặc đối tượng chưa tồn tại như kỳ vọng.

### 2.2. Discovery tạo target, relabel drop

Ví dụ Prometheus khám phá:

```text
__address__="10.42.5.11:8080"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_annotation_prometheus_io_scrape="false"
```

nhưng quy tắc:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
    action: keep
    regex: "true"
```

sẽ **drop** đối tượng vì giá trị là `false`. Target bị drop trước HTTP GET nên **không có `up=0` của target đó**.

**Vị trí lỗi:** target relabeling, chênh lệch metadata/regex hoặc policy chọn mục tiêu đã thay đổi.

### 2.3. Target tồn tại, scrape thất bại

Ví dụ target vẫn active với `scrapeUrl="http://10.42.5.11:8080/metrics"` nhưng app nghe port 9090; target thể hiện DOWN, `lastError` có thể là `connection refused`, và:

```promql
up{job="checkout",instance="10.42.5.11:8080"}
```

thường là `0` nếu scrape scheduler vẫn chạy. Đây là **scrape failure**, không phải relabel drop.

### 2.4. Target UP nhưng metric biến mất

Một target `up=1` chứng minh scrape thành công ở cấp endpoint. Nó không chứng minh exporter có metric `http_requests_total`; metric có thể không được expose, bị `metric_relabel_configs` drop, đổi tên hoặc không có samples vì hoạt động chưa phát sinh.

### 2.5. Metric có dữ liệu nhưng PromQL lọc sai

Một job relabel có thể đổi `job="checkout"` thành `job="kubernetes-pods"` hoặc `namespace="payments"` thành nhãn khác. Query cũ `up{job="checkout"}` trả rỗng trong khi `up` thực sự vẫn có series. Trước khi kết luận target không tồn tại, hãy query rộng hơn và kiểm tra labels cuối.

## 3. Ma trận phân loại sự cố trong 60 giây

| Hiện tượng | SD nhìn thấy? | Target active? | `up` | Hướng kiểm tra |
| --- | --- | --- | --- | --- |
| Job không có trong cấu hình đã nạp | Không | Không | Rỗng | `Status → Configuration`, reload |
| SD trả 0 đối tượng | Không | Không | Rỗng | Namespace, selector, file contents, API/RBAC |
| Đối tượng xuất hiện nhưng bị `keep` loại | Có | Không | Rỗng | `Service Discovery`, dropped targets, relabel |
| Target active nhưng exporter lỗi | Có | Có, DOWN | 0 | `lastError`, URL, DNS/TLS/auth |
| Target active, endpoint 200, metric bị filter | Có | Có, UP | 1 | `metric_relabel_configs`, exposition |
| Target UP, query sai `job`/`instance` | Có | Có, UP | Có dưới nhãn khác | Inspect target labels |
| `up` rỗng vì metric chưa có target nào của job | Không hoặc bị drop | Không | Rỗng | Phân biệt SD và relabel |
| Prometheus server chết hoàn toàn | Không query được | Không query được | Không có sample mới | Observer độc lập/blackbox |
| Remote backend không có data, local có | Có | Có | Local có | Remote write/tenant/datasource, không phải SD |

**Quy tắc thực dụng:** trước khi kiểm tra port và TLS, hãy trả lời câu hỏi “Prometheus đã **định thử** scrape endpoint này chưa?” bằng Targets/Service Discovery.

## 4. Hai màn hình quan trọng: Service Discovery và Targets

### 4.1. Service Discovery

Trong giao diện Prometheus, mở **Status → Service Discovery** (tên menu có thể khác theo phiên bản UI). Xem mỗi nhóm discovered targets và các labels nhận từ provider trước relabel:

- `__address__`: địa chỉ target dự kiến.
- `__meta_*`: metadata do SD provider sinh ra.
- Labels người dùng đặt trong static/file SD.
- Trạng thái cuối **được giữ** hay **bị loại** sau relabel.

Từ Prometheus **3.8.0**, giao diện có công cụ **relabeling visualizer** cho phép xem từng bước áp dụng quy tắc và labels trước/sau, hỗ trợ tìm quy tắc làm target bị drop. Giao diện/version cũ có thể chỉ hiển thị labels trước/sau hoặc danh sách mà không có bộ trực quan hóa. Không nên dựa vào tên nút giống hệt giữa mọi versions.

### 4.2. Targets

Mở **Status → Targets** để xem:

- **Active targets**: những targets được giữ sau target relabeling.
- `health`: up/down/unknown.
- `lastScrape`, `lastError`, `lastScrapeDuration`.
- `scrapeUrl`: endpoint Prometheus thực sự gọi.
- Labels cuối như `job`, `instance`, `namespace`, `service`.

Nếu target **không active** vì bị `keep/drop` loại, nó không có last scrape error. Không thể yêu cầu `lastError` cho một target chưa từng được scrape.

### 4.3. Khi dropped targets không được hiển thị đầy đủ

Prometheus có `keep_dropped_targets` trong `scrape_config`:

```yaml
scrape_configs:
  - job_name: example
    keep_dropped_targets: 100
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Theo tài liệu cấu hình hiện hành, giá trị `0` mặc định là **không giới hạn số dropped targets được giữ trong bộ nhớ**, không phải “không hiển thị dropped targets”. Đặt một giới hạn hữu hạn, chẳng hạn 100 hoặc 1.000, là cách giảm memory pressure khi SD churn cao. Khi dùng limit, `droppedTargets` có thể chỉ là **một tập con**; việc một target không nằm trong danh sách dropped không chứng minh provider chưa từng khám phá nó.

**Đừng tăng `keep_dropped_targets` vô hạn trên một cluster có hàng chục nghìn targets chỉ để debug.** Chọn giới hạn có kiểm soát, ghi nhận thời gian quan sát và áp dụng lại chính sách lưu giữ phù hợp.

## 5. API chính thức: phân biệt discovered và relabeled targets

Prometheus có HTTP API `GET /api/v1/targets`. Ví dụ:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Truy vấn chỉ active/dropped:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=dropped'
```

Có thể chọn scrape pool:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'scrapePool=checkout'
```

### 5.1. Các trường cần đọc

| JSON field | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| `data.activeTargets` | Targets được giữ sau relabel | Thường luôn là array |
| `data.droppedTargets` | Targets bị loại và còn được giữ để quan sát | Có thể bị giới hạn |
| `discoveredLabels` | Labels được SD cung cấp **trước relabel** | Active và dropped |
| `labels` | Labels **sau relabel** | Chủ yếu active target |
| `scrapePool` | Job/scrape pool tương ứng | Có cho target |
| `scrapeUrl` | URL cuối dùng cho scrape | Active target |
| `health` | Trạng thái scrape | Active target |
| `lastError` | Lỗi scrape gần nhất | Active target |
| `lastScrape` | Thời điểm HTTP scrape gần nhất | Active target |

### 5.2. Ví dụ JSON rút gọn

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.7:8080",
          "__meta_kubernetes_namespace": "payments",
          "__meta_kubernetes_pod_label_app": "checkout",
          "job": "checkout"
        },
        "labels": {
          "job": "checkout",
          "instance": "10.0.0.7:8080",
          "namespace": "payments"
        },
        "scrapePool": "checkout",
        "scrapeUrl": "http://10.0.0.7:8080/metrics",
        "lastError": "",
        "health": "up"
      }
    ],
    "droppedTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.8:8080",
          "__meta_kubernetes_namespace": "staging",
          "__meta_kubernetes_pod_label_app": "checkout"
        },
        "scrapePool": "checkout"
      }
    ]
  }
}
```

Đây là ví dụ đơn giản hóa để minh họa fields; JSON thực còn có thêm fields/timestamps và có thể thay đổi theo phiên bản.

### 5.3. Diễn giải quan trọng

- Nếu `discoveredLabels` chứa Pod cần tìm nhưng target ở `droppedTargets` → **đã SD thành công**, lỗi/policy nằm ở target relabel.
- Nếu `activeTargets` có target, `health=down` → **không phải bị drop**.
- Nếu `activeTargets` có target với `labels.job` không như expected → kiểm tra job/relabel labels, PromQL selectors.
- Nếu không thấy ở cả active lẫn dropped → có thể SD không phát hiện, target đã rời discovery, dropped cache bị giới hạn hoặc đang xem sai server/scrape pool.

## 6. Kiểm tra Prometheus đang dùng cấu hình nào

File trong Git hoặc local disk **không nhất thiết** là cấu hình runtime đã được Prometheus nạp.

### 6.1. Static validation

```bash
promtool check config prometheus.yml
```

Lệnh giúp xác minh YAML/schema/Prometheus config hợp lệ; nó **không** chứng minh SD chạy thành công hay relabel đã giữ target.

### 6.2. Configuration đã nạp

Trong UI mở **Status → Configuration**, hoặc API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Tìm `scrape_configs` chứa `job_name` mong đợi, `file_sd_configs`/`kubernetes_sd_configs` và `relabel_configs` đang hoạt động.

Nếu Prometheus sử dụng một config khác từ file bạn vừa sửa, hãy điều tra `--config.file`, ConfigMap/Secret mount, Operator-generated config, deployment controller hoặc reload.

### 6.3. Reload success

```promql
prometheus_config_last_reload_successful
```

`1` thường cho biết lần reload gần nhất thành công; `0` thường là thất bại. Nếu reload hỏng, server có thể tiếp tục chạy cấu hình cũ. Đừng tự kết luận job mới đã được nạp chỉ vì repository đã được merge.

### 6.4. Tránh mở admin APIs để debug

GET `/api/v1/status/config` thường chỉ cần quyền đọc API; quyền reload/admin là chuyện khác. Không bật `--web.enable-admin-api` hoặc `--web.enable-lifecycle` chỉ để xem targets. Bảo vệ quyền đọc config vì nội dung có thể tiết lộ topology.

## 7. Cây quyết định triage tối thiểu

```text
PromQL trả rỗng cho up{job="checkout"}
          |
          v
[A] Prometheus HTTP API có trả lời?
  +-- Không: kiểm tra process/web/network/observer bên ngoài.
  +-- Có
       |
       v
[B] Job checkout có trong Status > Configuration?
  +-- Không: deployment/config/reload/Operator selection.
  +-- Có
       |
       v
[C] Target có trong activeTargets?
  +-- Có:
  |    +-- health=down → Scrape URL/TLS/auth/network/exporter error.
  |    +-- health=up → Inspect labels + metric_relabel + query scope.
  +-- Không
       |
       v
[D] Có trong droppedTargets hoặc SD UI?
  +-- Có: Inspect discoveredLabels, từng relabel rule và keep/drop.
  +-- Không: SD source/scope/permissions, cache cap hoặc sai scrapePool.
       |
       v
[E] Xác minh bằng config+provider object+logs, sửa tối thiểu.
       |
       v
[F] Reload, quan sát active target, up, sample count và rollback plan.
```

**Không dựa vào một tín hiệu duy nhất.** Có trường hợp kết hợp: một ServiceMonitor bị Operator bỏ qua, trong khi một job cũ cùng tên scrape một target khác; hoặc một target được khám phá nhưng regex drop, sau đó query sai job khiến chẩn đoán vòng vo.

## 8. Phân biệt “không có series” với “series có giá trị 0”

### 8.1. Target DOWN có `up=0`

Nếu target được giữ và scrape scheduler chạy nhưng HTTP scrape thất bại, Prometheus thường tạo:

```text
up{job="checkout",instance="10.0.0.7:8080"} 0
```

Trường hợp này `up == 0` có thể làm alert firing.

### 8.2. Target bị drop không có `up`

Nếu `relabel_configs` đã loại target, scrape scheduler không gửi HTTP request tới nó, vì thế không tạo `up=0` **cho chính target đó**. Nếu một target từng active rồi bị drop, time series cũ có thể còn trong lịch sử và hết hạn qua staleness/lookback.

### 8.3. `absent` kiểm tra tập target expected

```promql
absent(up{job="checkout"})
```

Nếu toàn bộ job không còn active series tại thời điểm query, kết quả có thể là một sample giá trị 1. Nhưng nó không phát hiện một Pod trong **10 Pods** bị mất nếu chín Pod còn tạo `up`. Với alert per-target cần một inventory/expected target series hoặc exact instance identity.

### 8.4. `up` còn nhưng metric nghiệp vụ mất

```promql
up{job="checkout"} == 1
```

vẫn có thể đúng trong khi:

```promql
http_requests_total{job="checkout"}
```

rỗng do exporter không còn expose family, metric relabel drop, chưa có event, tên metric đổi hoặc query labels sai. Không phân loại trường hợp này là “target không xuất hiện” trước khi xác minh Targets.

### 8.5. Query trên backend khác không phản ánh local target inventory

Grafana có thể query Mimir/Thanos/VictoriaMetrics hoặc một Prometheus khác với labels đã qua remote write/federation. Một target active trong Prometheus A không nhất thiết có `up` trong backend B nếu remote write lỗi, tenant khác hoặc labels remote khác. Khi debug SD, **trước hết xem API của Prometheus thực sự chạy SD/scrape**.

## 9. Target relabeling: tìm đúng quy tắc loại mục tiêu

`relabel_configs` chạy **theo thứ tự** trên mỗi target đã khám phá. Một rule có thể sửa nhãn hoặc loại đối tượng. Khi một rule loại target, các rule tiếp theo không còn chạy cho target ấy.

### 9.1. Trường cấu hình cần hiểu

```yaml
relabel_configs:
  - source_labels: [label_a, label_b]
    separator: ";"
    regex: "(.*)"
    target_label: output_label
    replacement: "$1"
    action: replace
```

- `source_labels`: danh sách nhãn nguồn; nếu nhiều nhãn, nối bằng `separator` mặc định `;`.
- `regex`: biểu thức RE2 **neo vào đầu và cuối chuỗi** theo semantics relabel.
- `action`: hành động như `replace`, `keep`, `drop`, `labelmap`.
- `target_label`: nhãn kết quả được ghi khi action phù hợp.
- `replacement`: mẫu thay thế, có thể tham chiếu capture groups `$1`, `$2`.

### 9.2. `keep`: không match thì drop

```yaml
- source_labels: [__meta_kubernetes_namespace]
  action: keep
  regex: payments
```

| Namespace | Match `payments`? | Kết quả |
| --- | --- | --- |
| `payments` | Có | Keep |
| `monitoring` | Không | Drop |
| `payments-v2` | Không | Drop |
| Không có nhãn | Không | Drop |

### 9.3. `drop`: match thì drop

```yaml
- source_labels: [__meta_kubernetes_pod_phase]
  action: drop
  regex: "Succeeded|Failed"
```

Một target `Running` được giữ; target `Succeeded` hoặc `Failed` bị loại. Đây là phép chọn theo **giá trị nhãn**, không kiểm tra HTTP readiness.

### 9.4. Quy tắc annotation có thể loại mọi Pod

```yaml
- source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
  action: keep
  regex: "true"
```

Nếu ứng dụng không có annotation `prometheus.io/scrape=true`, hoặc annotation là `True`/`false`/trống, regex không match → target bị drop. Prometheus không tự báo lỗi: đó có thể là **chính sách opt-in hợp lệ**. Trước khi sửa cần biết ai sở hữu metadata contract.

### 9.5. Nối nhiều `source_labels`

```yaml
- source_labels:
    - __meta_kubernetes_namespace
    - __meta_kubernetes_pod_label_app
  separator: ";"
  regex: "payments;checkout"
  action: keep
```

Giá trị thực là `payments;checkout`. Một regex `checkout` **không** match toàn chuỗi; việc thiếu dấu `payments;` sẽ làm mất target.

### 9.6. Regex được neo toàn bộ

- `regex: checkout` không match `checkout-v2`.
- `regex: "checkout.*"` match `checkout` và `checkout-v2`.
- `regex: ".*"` match cả **chuỗi rỗng**; một `drop` với regex này có thể loại toàn bộ targets.
- `regex: ".+"` cần ít nhất một ký tự.
- `regex: "true"` không match `True` vì phân biệt hoa thường.

Các biểu thức RE2 không hỗ trợ mọi PCRE features. Khi regex có backslash như `\d+`, YAML single quotes giảm rủi ro xử lý escape.

### 9.7. `replace` không tự quyết định giữ/drop

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace
  action: replace
```

Mục đích là sao chép metadata ra nhãn cuối. Muốn lọc namespace, cần `keep/drop` riêng. Một nhãn rỗng có thể bị bỏ khi lưu labelset, nhưng đó không đồng nghĩa một rule `replace` mặc định đã drop target.

## 10. Các nhãn đặc biệt và lỗi do tên nhãn bị hiểu sai

### 10.1. `__address__`, `__scheme__` và `__metrics_path__`

- `__address__`: host:port của target, ví dụ `10.42.0.8:8080`.
- `__scheme__`: `http` hoặc `https`.
- `__metrics_path__`: `/metrics`, `/actuator/prometheus`, v.v.
- `__param_x`: query parameter `x` nếu dùng trong scrape.

Muốn chuyển metrics path:

```yaml
- target_label: __metrics_path__
  replacement: /actuator/prometheus
  action: replace
```

Một lỗi path thường khiến target **active nhưng DOWN với 404**, không làm nó biến mất khỏi Targets.

### 10.2. Rewrite address theo Pod IP và annotation port

```yaml
- source_labels:
    - __meta_kubernetes_pod_ip
    - __meta_kubernetes_pod_annotation_prometheus_io_port
  separator: ";"
  regex: "(.+);([0-9]+)"
  target_label: __address__
  replacement: "$1:$2"
  action: replace
```

Pod IP `10.42.0.8` + annotation port `9090` → `10.42.0.8:9090`. Nếu annotation không có thì regex không match và địa chỉ cũ được giữ; điều này có thể là **sai port nhưng vẫn active**. Để bắt buộc annotation port, cần kiểm tra có giá trị hợp lệ ở rule `keep` riêng.

### 10.3. `__meta_*` chỉ tồn tại trong giai đoạn SD/relabel

Các meta labels như `__meta_kubernetes_namespace`, `__meta_kubernetes_pod_label_app` và `__meta_kubernetes_pod_container_port_name` là internal. Sau relabel, nhãn `__*` thường được loại khỏi labels cuối. Muốn giữ namespace:

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace
```

Không thấy `__meta_kubernetes_namespace` ở `up` **không chứng minh SD thiếu metadata**; hãy xem `discoveredLabels`.

### 10.4. `job` và `instance`

`job` ban đầu dựa vào `job_name`, còn `instance` mặc định lấy từ `__address__` cuối nếu không được gán rõ. Sau relabel, job/instance có thể khác giá trị cũ trên dashboard. Trước khi tìm ở PromQL hãy xem **labels đã relabel**.

### 10.5. Nhãn tạm `__tmp_*`

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: __tmp_namespace
  action: replace
- source_labels: [__tmp_namespace]
  regex: payments
  action: keep
```

Thay đổi thứ tự làm rule `keep` nhìn nhãn tạm chưa được tạo; target bị loại.

## 11. Ví dụ tính tay: bốn targets, ba bộ lọc

Provider Pod SD tạo bốn discovered targets:

| Target | Namespace | App | Container port name |
| --- | --- | --- | --- |
| A | payments | checkout | metrics |
| B | payments | billing | metrics |
| C | monitoring | checkout | metrics |
| D | payments | checkout | http |

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: payments
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: checkout
  - source_labels: [__meta_kubernetes_pod_container_port_name]
    action: keep
    regex: metrics
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
```

| Target | Rule 1 | Rule 2 | Rule 3 | Kết quả |
| --- | --- | --- | --- | --- |
| A | Keep | Keep | Keep | Active |
| B | Keep | **Drop** | Không chạy | Bị loại do app |
| C | **Drop** | Không chạy | Không chạy | Bị loại do namespace |
| D | Keep | Keep | **Drop** | Bị loại do port name |

Với A, sau cleanup:

```text
job="kubernetes-pods"
instance="10.42.0.8:8080"
namespace="payments"
app="checkout"
```

`job` và address chỉ mang tính minh họa; khi áp dụng phải đọc config và Pod IP/port thực. Rule thứ tư và thứ năm không chạy cho B/C/D vì chúng đã bị loại trước đó.

### 11.1. Một thay đổi tên port đủ làm mất target

Nếu nhóm ứng dụng đổi port name `metrics` thành `http-metrics`, filter `regex: metrics` drop target dù port số vẫn là 8080 và exporter HTTP hoạt động tốt. Kiểm tra **tên declared container port** và role SD đang dùng.

### 11.2. Đừng “chữa” bằng `regex: ".*"` toàn bộ rules

Làm vậy có thể scrape cả billing, monitoring hoặc các ports không liên quan, gây tăng series/cardinality và vượt phạm vi quyền dữ liệu. Thay đổi đúng duy nhất selector/metadata contract bị lệch.

## 12. `labelmap`, `labeldrop`, `labelkeep` không tương đương `keep/drop`

### 12.1. `labelmap`

```yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(.+)"
  replacement: "$1"
```

Copy nhãn metadata sang nhãn không có tiền tố internal. Ví dụ Pod label `app=checkout` sẽ thành target label `app=checkout`. Nó không tự drop target; nếu copy **mọi** Pod labels (UID/revision/hash), có thể làm tăng cardinality.

### 12.2. `labeldrop`

```yaml
- action: labeldrop
  regex: "pod_template_hash|controller_revision_hash"
```

Xóa các **nhãn có tên** phù hợp, không xóa targets có giá trị hash. Nếu vô tình xóa `job`/`instance`, các workloads khác nhau có thể bị đồng nhất và gây sample collisions.

### 12.3. `labelkeep`

```yaml
- action: labelkeep
  regex: "job|instance|namespace|app"
```

Giữ những **tên nhãn**, xóa nhãn khác. Nếu chạy trước `keep` đọc `__meta_kubernetes_pod_label_app`, rule sau có thể chỉ nhận chuỗi trống và drop toàn bộ. Thứ tự action quyết định kết quả.

### 12.4. `hashmod` và sharding

```yaml
- source_labels: [__address__]
  modulus: 2
  target_label: __tmp_hash
  action: hashmod
- source_labels: [__tmp_hash]
  regex: "0"
  action: keep
```

Prometheus shard 0 chỉ giữ một phần targets. Một target biến mất trên shard 0 **có thể nằm đúng trên shard 1**, không phải lỗi SD. Kiểm tra cả hai shard/target allocation trước khi vô hiệu sharding.

### 12.5. `keepequal`/`dropequal`

So sánh giá trị nối `source_labels` với giá trị của `target_label`; không tương đương regex `keep/drop`. Một `target_label` vắng, đặt sai tên hoặc bị sửa bởi rule trước có thể làm toàn bộ decisions lệch.

## 13. Phân biệt target relabel, metric relabel và remote-write relabel

| Cấu hình | Khi nào chạy? | Có làm target biến mất? |
| --- | --- | --- |
| `relabel_configs` | **Trước scrape** | **Có** qua `keep/drop` |
| `metric_relabel_configs` | **Sau scrape**, trước local ingest | Không; chỉ ảnh hưởng metrics/samples |
| `write_relabel_configs` | Trước khi gửi remote_write | Không làm mất local target |
| `alert_relabel_configs` | Trước Alertmanager | Không liên quan scrape targets |

### 13.1. Target relabel drop

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: checkout
```

Nếu app khác, không scrape → không có `up` riêng cho target bị drop.

### 13.2. Metric relabel drop

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "http_requests_total"
    action: drop
```

Target có thể **UP**, nhưng metric `http_requests_total` biến mất trong local TSDB. Metric relabeling **không áp dụng** cho auto-generated series như `up`.

### 13.3. Remote-write relabel drop

```yaml
remote_write:
  - url: "https://metrics.example.net/api/v1/push"
    write_relabel_configs:
      - source_labels: [job]
        regex: checkout
        action: drop
```

Chỉ samples đi remote bị lọc; Prometheus local vẫn có target và local `up`. URL là minh họa, không phải endpoint production.

### 13.4. Luồng phân loại khi Grafana remote không thấy metric

1. Target có active trong Prometheus scrape owner không?
2. `up=1` nhưng metric không có ở local → exporter/metric relabel/naming.
3. Local có metric nhưng remote không → remote_write queue, write relabel, tenant và query datasource.
4. Target không active → SD hoặc target relabel.

## 14. Bảng giá trị cụ thể để debug regex

| Source value | Regex | Action | Target có giữ? |
| --- | --- | --- | --- |
| `checkout` | `checkout` | keep | Có |
| `checkout-v2` | `checkout` | keep | Không |
| `checkout-v2` | `checkout.*` | keep | Có |
| `checkout` | `.*checkout.*` | drop | Không |
| Chuỗi rỗng | `.*` | keep | Có |
| Chuỗi rỗng | `.+` | keep | Không |
| `payments;checkout` | `checkout` | keep | Không |
| `payments;checkout` | `payments;checkout` | keep | Có |
| `True` | `true` | keep | Không |
| `true` | `true` | keep | Có |

### 14.1. Chính tả key quan trọng như value

`__meta_kubernetes_pod_label_app` (Pod) khác `__meta_kubernetes_service_label_app` (Service/EndpointSlice). Một rule `keep` đọc sai meta label sẽ lấy giá trị rỗng và có thể loại mọi targets sau khi đổi SD role.

### 14.2. Chuẩn hóa trước khi so sánh

```yaml
- source_labels: [__meta_kubernetes_pod_label_environment]
  target_label: __tmp_env
  action: lowercase
- source_labels: [__tmp_env]
  action: keep
  regex: prod
```

Một Pod có nhãn `environment=Prod` được lowercase thành `prod` rồi giữ. Nếu đảo hai rules, `__tmp_env` chưa tồn tại và target bị loại.

### 14.3. Không cho phép regex wildcard mở rộng phạm vi vô ý

Chỉ thay regex từ `prod` sang `.*prod.*` sau khi review những giá trị như `nonprod`, `preprod`, `production`. Một match vô tình rộng hơn có thể tăng ingest và tạo chi phí hoặc vi phạm phân tách environments.

## 15. Service discovery nguồn nào, kiểm tra đối tượng nào?

“Discovery không thấy mục tiêu” có nhiều nguyên nhân phụ thuộc provider. Hãy xác định **provider mà job thực sự sử dụng** trước khi chạy các lệnh kiểm tra.

| Provider | Đối tượng đầu vào | Nguyên nhân phổ biến của 0 targets |
| --- | --- | --- |
| `static_configs` | `targets` trong config | Sai job, config chưa reload, target không nằm trong job |
| `file_sd_configs` | JSON/YAML files chứa target groups | Đường dẫn sai, file chưa mount, JSON invalid, group rỗng |
| `http_sd_configs` | HTTP endpoint trả JSON target groups | DNS/HTTP auth/status khác 200, JSON sai, endpoint trả `[]` |
| `dns_sd_configs` | DNS A/AAAA/SRV records | Record không tồn tại, tên miền sai, DNS resolver lỗi |
| `kubernetes_sd_configs` | Kubernetes Pod/Service/EndpointSlice/Ingress/Node | Sai role/namespace/selector, thiếu RBAC, endpoint chưa sinh |
| `consul_sd_configs` | Consul services | Registry/service tag filter, token ACL, health/namespace scope |
| `ec2_sd_configs` | Cloud instance inventory | Credential/region/filter, thiếu IAM read, chưa có instance |
| Other cloud SD | Provider-specific APIs | API permissions, scope, stale tags, response errors |

Một `keep/drop` không thể loại đối tượng mà SD **chưa từng tạo ra**. Ngược lại, bạn có thể chỉnh SD hoàn toàn chính xác nhưng target vẫn biến mất do relabel.

### 15.1. Static target không có SD provider bên ngoài

```yaml
scrape_configs:
  - job_name: checkout-static
    static_configs:
      - targets: ["checkout.internal:8080"]
```

Nếu job có trong runtime config và không có `relabel_configs` loại target, nó phải có active target — dù scrape HTTP có thể thất bại. Nếu không có, kiểm tra server đang xem, scrape pool, config reload và xem có relabel khác từ cấu hình generator hay không.

### 15.2. File SD: nội dung file, không chỉ tên file

```yaml
file_sd_configs:
  - files:
      - /etc/prometheus/targets/checkout.json
    refresh_interval: 30s
```

YAML/JSON valid phải đúng format target groups. Ví dụ JSON:

```json
[
  {
    "targets": ["checkout-1.internal:8080"],
    "labels": {
      "env": "prod",
      "team": "payments"
    }
  }
]
```

Nếu file chứa `[]`, không có discovered targets. Nếu volume mount chưa có file hoặc đường dẫn đổi, kiểm tra process filesystem namespace và logs provider. `promtool check config` có thể kiểm tra cú pháp nhưng **không tự bảo đảm toàn bộ targets sẽ xuất hiện đúng trong runtime khi provider thay đổi**.

### 15.3. HTTP SD yêu cầu HTTP 200 và JSON đúng schema

Ví dụ provider trả:

```json
[
  {
    "targets": ["10.20.0.9:8080"],
    "labels": {"env": "prod"}
  }
]
```

Nếu trả HTML login page HTTP 200, schema parser vẫn lỗi; nếu trả `[]` thành công, không có target nhưng không nhất thiết là lỗi mạng. Xem provider endpoint từ chính network namespace của Prometheus, HTTP auth, content-type và logs. Không log access tokens ở terminal/chat.

### 15.4. DNS discovery

Với `dns_sd_configs`, names/record types/ports phải phù hợp. Một record không có kết quả hoặc DNS resolver outage có thể khiến discovered set rỗng. `curl /metrics` tới một hostname thủ công không chứng minh Prometheus DNS SD đang dùng cùng record type/resolver.

### 15.5. Metadata source lỗi hoặc filtered ở phía provider

Một Kubernetes `selectors`, Consul tag filter hoặc cloud `filters` **lọc đối tượng tại API/discovery stage**. Khi target không được provider trả về, bạn sẽ không thấy nó là “dropped by relabel”. Phân biệt provider filtering với `relabel_configs`.

## 16. Kubernetes SD: kiểm tra theo đúng role và namespace

Ví dụ một job Pod SD:

```yaml
scrape_configs:
  - job_name: kubernetes-pods-checkout
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["payments"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: checkout
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Giả định Pod có label `app=checkout` và khai báo container port **có tên** `metrics`. Nếu Pod không có declared/named port phù hợp, filter cổng `metrics` sẽ drop targets do Pod role tạo ra.

### 16.1. Pod có tồn tại ở đúng namespace?

```bash
kubectl -n payments get pods -l app=checkout -o wide
kubectl -n payments get pod checkout-example -o yaml
```

`checkout-example` là tên minh họa, thay bằng Pod thực tế. Kiểm tra:

- Pod tồn tại và đúng namespace.
- `metadata.labels.app` chính xác là `checkout`.
- `spec.containers[].ports[].name` là `metrics`.
- Container có thực sự listen port đó hay không — **thao tác này quan trọng sau khi target active**.
- Pod annotations phù hợp nếu job còn `keep` dựa trên annotations.
- Pod `Ready` và endpoint metadata nếu dùng Service/EndpointSlice roles.

### 16.2. Namespace discovery scope và relabel là hai lớp khác

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["monitoring"]
```

Một Pod checkout ở `payments` sẽ **không đi vào quá trình relabel**, dù rule `keep namespace=payments` được viết đúng. Sửa scope `namespaces.names` hoặc kiến trúc namespace selection trước.

### 16.3. Server-side selectors

Ví dụ:

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments"]
    selectors:
      - role: pod
        label: "app=checkout"
```

Nếu Pod label là `app=checkout-v2`, Kubernetes API selector không chọn nó → **không xuất hiện ở droppedTargets**. Khác với một `relabel_configs keep regex checkout` được chạy **sau** khi Pod đã được provider trả về.

Server-side selectors có ích để giảm API load khi đúng scope, nhưng không thay Kubernetes RBAC. Đừng mở rộng all-namespaces watch chỉ để nhìn thêm dropped targets nếu không có nhu cầu.

### 16.4. RBAC có thực sự cho phép list/watch?

Prometheus trong cluster thường chạy bằng ServiceAccount. Dùng **đúng identity** để kiểm tra quyền:

```bash
kubectl auth can-i list pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i watch pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus
```

SA `monitoring/prometheus` chỉ là ví dụ. Nếu tài khoản đang kiểm tra không được impersonate, lệnh có thể báo lỗi **quyền của người kiểm tra**; đừng cấp `impersonate` toàn cluster bừa bãi. Nhờ admin kiểm tra theo policy hoặc sử dụng identity có quyền phù hợp.

### 16.5. `401` và `403` không giống filter relabel

- HTTP `401 Unauthorized` khi gọi Kubernetes API: xác minh ServiceAccount token/authentication, CA, expiration, mounted credentials.
- HTTP `403 Forbidden` với `pods list/watch`: xác minh Role/RoleBinding/ClusterRole và namespace scope.
- API trả đúng Pods, nhưng target bị drop: đọc discovered metadata và relabel.
- Target active nhưng HTTP scrape `401/403` trên ứng dụng: **target HTTP auth** khác Kubernetes API discovery auth.

### 16.6. Không “sửa” bằng cluster-admin

Để Pod SD trong `payments`, thông thường chỉ cần read-only Pod API resources ở namespace phù hợp. Cấp `cluster-admin` cho Prometheus runtime làm tăng blast radius mà không khắc phục annotation/port regex sai.

## 17. EndpointSlice, Endpoints và Service: kiểm tra đúng metadata

Pod SD không giống các role `service`, `endpoints`, `endpointslice`.

| Kubernetes role | Đọc objects chính | Meta label port điển hình |
| --- | --- | --- |
| `pod` | Pod/container ports | `__meta_kubernetes_pod_container_port_name` |
| `service` | Service | `__meta_kubernetes_service_port_name` |
| `endpoints` | Endpoints, thêm Pod/Service metadata khi liên quan | `__meta_kubernetes_endpoint_port_name` |
| `endpointslice` | EndpointSlices (group `discovery.k8s.io`) | `__meta_kubernetes_endpointslice_port_name` |

### 17.1. Kiểm tra Service selector

```bash
kubectl -n payments get services -l app=checkout
kubectl -n payments get service checkout -o yaml
kubectl -n payments get pods -l app=checkout -o wide
```

Phải khớp:

- Service metadata labels để ServiceMonitor chọn **Service object**.
- Service `spec.selector` để chọn **Pods thực tế**.
- Port name và targetPort trong Service/Pods.

Một Service tồn tại nhưng `spec.selector` không match Pods có thể tạo EndpointSlices không có địa chỉ endpoint phục vụ.

### 17.2. Kiểm tra EndpointSlices

```bash
kubectl -n payments get endpointslices \
  -l kubernetes.io/service-name=checkout

kubectl -n payments describe service checkout
```

Nếu không có EndpointSlice/ready endpoint, kiểm tra Service selector, Pod readiness, EndpointSlice controller và thông tin port. Một EndpointSlice có metadata nhưng endpoint conditions là not-ready có thể bị rules loại tùy job config; không đồng nhất “EndpointSlice tồn tại” với “target active”.

### 17.3. Quyền Endpoints khác quyền EndpointSlice

`endpoints` thuộc core API group `""`; `endpointslices` thuộc `discovery.k8s.io`. Một SA có quyền `list endpoints` **không tự** được `list endpointslices`.

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus
```

Nếu job đổi role Endpoints → EndpointSlice, cần kiểm tra RBAC và meta label names đồng thời.

### 17.4. Sai loại meta label sau migration

Quy tắc:

```yaml
- source_labels: [__meta_kubernetes_endpoint_port_name]
  action: keep
  regex: metrics
```

phù hợp với Endpoint **role**, nhưng khi đổi sang EndpointSlice role, phải xác minh meta label thực được cung cấp. Thông thường cần `__meta_kubernetes_endpointslice_port_name`. Nếu vẫn đọc meta label cũ bị thiếu, regex `metrics` không match → mọi targets bị drop.

### 17.5. Lỗi `__address__` sau port rewrite

Nếu Service container expose cổng 9090 nhưng Service port là 8080, đừng trộn nhầm Service port, targetPort và container port. Xem `scrapeUrl` của active target để biết Prometheus thực gọi host:port nào; nếu endpoint được giữ nhưng DOWN, đó là lỗi scrape endpoint, không phải discovery drop.

## 18. Prometheus Operator: ServiceMonitor có nhưng không thấy job

Với Prometheus Operator, có **thêm một tầng selection/reconciliation** trước Kubernetes SD và target relabeling.

```mermaid
flowchart TD
    CR["Prometheus CR"]
    NS["serviceMonitorNamespaceSelector<br/>namespace chứa ServiceMonitor"]
    SEL["serviceMonitorSelector<br/>labels trên ServiceMonitor"]
    SM["ServiceMonitor CR"]
    SNS["ServiceMonitor.spec.namespaceSelector<br/>namespace chứa Services"]
    SSEL["ServiceMonitor.spec.selector<br/>labels trên Services"]
    SVC["Kubernetes Service"]
    EP["Endpoints / EndpointSlices"]
    SD["Generated scrape config / SD"]
    REL["target relabel_configs"]

    CR --> NS --> SEL --> SM
    SM --> SNS --> SSEL --> SVC --> EP --> SD --> REL
```

### 18.1. Bốn selectors phải phân biệt

1. **Prometheus `spec.serviceMonitorNamespaceSelector`:** chọn namespace **chứa ServiceMonitor objects**.
2. **Prometheus `spec.serviceMonitorSelector`:** chọn **ServiceMonitor objects** theo metadata labels.
3. **ServiceMonitor `spec.namespaceSelector`:** chọn namespaces **chứa Services cần giám sát**.
4. **ServiceMonitor `spec.selector`:** chọn **Kubernetes Service objects** theo labels.

Sau đó `Service.spec.selector` mới chọn Pod endpoints. Đây là một chuỗi nhiều lớp, không thể sửa hết bằng `metric_relabel_configs`.

### 18.2. Ví dụ Service/ServiceMonitor khớp nhau

Kubernetes Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: payments
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 8080
      targetPort: metrics
```

ServiceMonitor:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: payments
  labels:
    team: observability
spec:
  namespaceSelector:
    matchNames:
      - payments
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

Điều kiện ở Prometheus CR để chọn Monitor trên (trích đoạn, không phải CR hoàn chỉnh):

```yaml
spec:
  serviceMonitorNamespaceSelector:
    matchNames:
      - payments
  serviceMonitorSelector:
    matchLabels:
      team: observability
```

**Đây là ví dụ hợp đồng labels.** Chart Helm thực tế có thể gắn selectors theo release labels hoặc quản lý default khác nhau. Không suy rằng tất cả ServiceMonitors được chọn chỉ vì chúng tồn tại.

### 18.3. Lỗi port name: ServiceMonitor nhìn Service port, không phải con số

`endpoints.port: metrics` tham chiếu **tên port trong Kubernetes Service spec.ports[].name**. Nếu Service port tên `http` nhưng Pod container port tên `metrics`, phải đặt `endpoints.port: http` theo Service port. Không điền `"8080"` chỉ vì số cổng là 8080.

### 18.4. Tầng điều tra Operator

Dùng các lệnh đọc được phép (trong môi trường có quyền):

```bash
kubectl -n payments get servicemonitors
kubectl -n payments get servicemonitor checkout -o yaml
kubectl -n payments get service checkout -o yaml
kubectl -n monitoring get prometheus
```

Sau đó kiểm tra `Status → Configuration` trên **đúng Prometheus server được Operator quản lý**. Nếu không có generated job của Monitor, cần sửa **selectors/reconciliation/namespace**; chưa đến bước `relabel_configs`.

### 18.5. Khi job có nhưng SD không thấy Service

Kiểm tra `ServiceMonitor.spec.selector` có match labels của **Service** không, và `spec.namespaceSelector` có bao gồm namespace chứa Service không. Các annotations/labels của Pod không tự làm ServiceMonitor chọn Service nếu Service metadata labels không tương ứng.

### 18.6. Khi Service có nhưng không có endpoint

Kiểm tra `Service.spec.selector` match Pods, Pod readiness và EndpointSlices. Nếu Service không có endpoint đúng, discovery không có candidate thực để scrape, hoặc job có candidates không hoạt động tùy role/config.

### 18.7. Operator SA và runtime Prometheus SA là hai identities

Operator controller có quyền quản lý CRDs/generate config; **Prometheus runtime SA** cần quyền list/watch Pod/Service/EndpointSlice để chạy Kubernetes SD. Một ServiceMonitor được chọn bởi Operator **không** chứng minh runtime SA có quyền discover targets.

### 18.8. PodMonitor khác ServiceMonitor

`PodMonitor` chọn Pods trực tiếp bằng Pod labels và `podMetricsEndpoints`, không cần đi qua Kubernetes Service selector. Nếu PodMonitor dùng port name, đó là **named container port của Pod**. Không mang nguyên quy tắc ServiceMonitor `endpoints.port` sang PodMonitor mà không hiểu đối tượng port.

## 19. Prometheus relabeling visualizer: tìm bước rơi chính xác

Prometheus 3.8+ bổ sung một công cụ trong **Service Discovery** để xem kết quả của từng relabel rule.

Thao tác gợi ý:

1. Mở Prometheus UI của **đúng** scrape owner.
2. Đi tới **Service Discovery**.
3. Tìm discovered target với Pod/Service/namespace hoặc `__address__` mong đợi.
4. Mở tính năng **show relabeling** (nếu version hỗ trợ).
5. Đọc theo thứ tự: discovered labels → rule/action/source labels → label changes → **kept/dropped**.
6. Ghi lại **rule đầu tiên làm target bị loại** hoặc biến đổi nhãn sai.
7. So rule đó với metadata nguồn thật, không chỉ regex nhìn “có vẻ đúng”.
8. Thay đổi tối thiểu và kiểm tra lại active target.

Nếu bản Prometheus cũ không có visualizer, sử dụng bảng tính tay như mục 11, cùng `/api/v1/targets` và `promtool check service-discovery` ở mục tiếp theo.

## 20. Công cụ CLI: promtool check service-discovery

Bên cạnh `promtool check config`, Prometheus cung cấp lệnh:

```bash
promtool check service-discovery prometheus.yml kubernetes-pods-checkout
```

Tham số thứ nhất là file Prometheus config; tham số thứ hai là **job_name** cần thực hiện SD. Lệnh thực hiện discovery và **báo kết quả, bao gồm relabeling**, giúp tách vấn đề selector/metadata khỏi scrape HTTP.

### 20.1. Khi nào lệnh giúp ích?

- Job trong config nhưng Prometheus runtime chưa có target như kỳ vọng.
- Cần thử relabel và xem discovered targets mà không đợi production reload.
- File SD hoặc Kubernetes SD có nhiều selectors và khó dự đoán labels.
- Muốn đối chiếu ở môi trường lab trước khi deploy thay đổi.

### 20.2. Lưu ý về môi trường thực thi

Lệnh cần quyền truy cập config/SD inputs, Kubernetes API credentials và network thích hợp. Chạy trên laptop không có kubeconfig hoặc không được truy cập Kubernetes API có thể cho kết quả khác Prometheus Pod, không có nghĩa Prometheus runtime sai.

### 20.3. Tùy chọn timeout

```bash
promtool check service-discovery \
  --timeout=30s \
  prometheus.yml \
  kubernetes-pods-checkout
```

Nếu SD yêu cầu thời gian đồng bộ, timeout quá ngắn có thể khiến kết quả chưa đầy đủ. Không dùng timeout rất dài để che lỗi RBAC hoặc watch không hợp lệ.

### 20.4. Giới hạn

`promtool check service-discovery` không chứng minh exporter `/metrics` HTTP 200, không kiểm tra TSDB ingest/recording rules và không bảo đảm runtime Prometheus đang dùng **chính config/credentials** như command trên máy kiểm thử.

## 21. Lab cô lập: file SD tạo target, relabel giữ một và loại hai

Lab này được thiết kế để **không cần Kubernetes, exporters bên ngoài hoặc sửa môi trường production**. Prometheus tự expose `/metrics` trên loopback, nên target `127.0.0.1:19090` có thể được scrape nếu process chạy đúng cấu hình. Hai targets còn lại cố ý đặt địa chỉ khác và bị relabel drop **trước scrape**, vì thế không cần chạy services tại những cổng đó.

**Worker không thực thi lab** và không tạo các file lab ngoài repository; đoạn bên dưới hướng dẫn người học chạy trên máy thử nghiệm có binary `prometheus` và `promtool`.

### 21.1. Mục tiêu đo được

1. File SD trả **ba discovered targets**.
2. Hai quy tắc `keep` giữ đúng một target `env=prod,app=checkout`.
3. `/api/v1/targets` thấy **một active target**, **hai dropped targets**.
4. `up{job="lab-file-sd"}=1` với target retained nếu self-scrape thành công.
5. Sửa label `prod→Prod` khiến target biến mất khỏi active set và không sinh `up=0`.
6. Khôi phục metadata, target active trở lại.
7. Sửa địa chỉ target active thành port không có listener khiến target **active DOWN/up=0**, đối lập với relabel drop.
8. Kiểm thử `promtool check service-discovery` và đối chiếu với API/UI.
9. Đảm bảo không chạm vào TSDB production và rollback bằng cách phục hồi file lab ban đầu.

### 21.2. Chuẩn bị thư mục riêng

Người học chạy trên môi trường Linux/WSL/macOS có `prometheus`/`promtool` trong PATH:

```bash
LAB="/tmp/prom-sd-target-debug"

test ! -e "$LAB" || {
  echo "Lab folder already exists; choose a fresh lab path" >&2
  exit 1
}
mkdir -p "$LAB/data"
```

Nếu folder tồn tại, **chọn path khác**; không xóa một thư mục TSDB đang được tiến trình khác sử dụng. Cổng `19090` phải chưa có process khác listen, và toàn bộ lệnh được chạy trên cùng máy/network namespace.

### 21.3. Tạo file discovery JSON

Lưu `/tmp/prom-sd-target-debug/targets.json`:

```json
[
  {
    "targets": ["127.0.0.1:19090"],
    "labels": {
      "env": "prod",
      "app": "checkout",
      "team": "payments"
    }
  },
  {
    "targets": ["127.0.0.1:19999"],
    "labels": {
      "env": "staging",
      "app": "checkout",
      "team": "payments"
    }
  },
  {
    "targets": ["127.0.0.1:19998"],
    "labels": {
      "env": "prod",
      "app": "billing",
      "team": "payments"
    }
  }
]
```

Ở đây:

- Target A: `env=prod` và `app=checkout` → phải được giữ.
- Target B: `env=staging` → bị loại ở rule 1.
- Target C: `env=prod` nhưng `app=billing` → bị loại ở rule 2.

Dùng JSON không có comments để parser hoạt động theo chuẩn. Không đặt endpoint credential/PII vào `labels`.

### 21.4. Tạo Prometheus config

Lưu `/tmp/prom-sd-target-debug/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: lab-file-sd
    metrics_path: /metrics
    keep_dropped_targets: 10
    file_sd_configs:
      - files:
          - /tmp/prom-sd-target-debug/targets.json
        refresh_interval: 10s

    relabel_configs:
      - source_labels: [env]
        action: keep
        regex: "prod"

      - source_labels: [app]
        action: keep
        regex: "checkout"
```

`keep_dropped_targets: 10` là giới hạn memory cho dropped targets lab. Lúc mới chạy chỉ có 2 dropped targets, nhỏ hơn giới hạn nên dự kiến đều được hiển thị. Config dùng đường dẫn tuyệt đối lab cố định; nếu bạn chọn thư mục khác, sửa cả `file_sd_configs.files` trong YAML.

### 21.5. Xác minh config trước khi khởi động

```bash
promtool check config "$LAB/prometheus.yml"
promtool check service-discovery "$LAB/prometheus.yml" lab-file-sd
```

Lệnh service-discovery sẽ thực hiện việc đọc file SD và xử lý relabel cho job; kết quả có thể được trình bày khác giữa các versions. Không cần exporter tại 19999/19998 vì hai targets này bị loại trước HTTP scrape.

### 21.6. Chạy Prometheus lab

```bash
prometheus \
  --config.file="$LAB/prometheus.yml" \
  --storage.tsdb.path="$LAB/data" \
  --web.listen-address="127.0.0.1:19090"
```

Để process chạy trong terminal A. Không bật admin API, lifecycle endpoints hoặc các remote-write/OTLP write receivers chỉ để thực hành discovery.

### 21.7. Quan sát qua API

Terminal B:

```bash
curl -fsS \
  'http://127.0.0.1:19090/api/v1/targets?state=any'
```

Expected:

| Target | Trong `activeTargets`? | Trong `droppedTargets`? |
| --- | --- | --- |
| `127.0.0.1:19090` | Có | Không |
| `127.0.0.1:19999` | Không | Có |
| `127.0.0.1:19998` | Không | Có |

Nếu có `jq`:

```bash
curl -fsS 'http://127.0.0.1:19090/api/v1/targets' \
  | jq '.data | {
      active: [.activeTargets[] |
        {url: .scrapeUrl, labels: .labels, health: .health, error: .lastError}],
      dropped: [.droppedTargets[] |
        {pool: .scrapePool, discovered: .discoveredLabels}]
    }'
```

Đây là query **đọc API**; không thay config. Nếu phiên bản Prometheus hoặc JSON field khác, inspect response trực tiếp.

### 21.8. Kiểm tra `up`

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="lab-file-sd"}'
```

Sau vài `scrape_interval`, target active tự scrape Prometheus lab nên expected `up=1`. Có thể có thêm labels `env=prod,app=checkout,team=payments,instance=127.0.0.1:19090`. Không có `up` cho B/C vì chưa từng được scrape.

### 21.9. Đánh giá quy tắc bằng tay

Bảng dự kiến:

| Target | Rule 1 `keep env=prod` | Rule 2 `keep app=checkout` | Kết quả |
| --- | --- | --- | --- |
| A | Match | Match | Active |
| B | **Không match** | Không chạy | Dropped |
| C | Match | **Không match** | Dropped |

Khi kết quả khác bảng, kiểm tra **thực tế JSON đang được Prometheus đọc**, không chỉ file trong editor. Nếu lệnh promtool dùng path khác với server process, hai nguồn có thể không trùng.

## 22. Lab negative A: thay metadata khiến target biến mất trước scrape

Trong **file targets.json của lab**, tạm đổi Target A:

```json
{
  "targets": ["127.0.0.1:19090"],
  "labels": {
    "env": "Prod",
    "app": "checkout",
    "team": "payments"
  }
}
```

Đây là **phần tử JSON thứ nhất** sau khi sửa; giữ hai phần tử còn lại. Đừng copy object đơn lẻ này thay cả mảng nếu không chủ ý.

### 22.1. Expected sau refresh

File SD refresh/thông báo thay đổi, target A có `env=Prod`. Regex `prod` phân biệt hoa thường → A bị drop ở rule 1. B vẫn bị drop ở rule 1; C bị drop ở rule 2.

**Expected:** zero active targets cho `lab-file-sd`, ba discovered nhưng đều bị drop.

### 22.2. Query `up`

```promql
up{job="lab-file-sd"}
```

Sau khi target trước đó chuyển stale/lookback, instant query có thể rỗng. **Không kỳ vọng `up=0`** chỉ vì target A bị relabel drop. Lịch sử `up=1` trước thay đổi vẫn còn trong TSDB cho các query time range.

### 22.3. Điều tra đúng cách

- Service Discovery: A vẫn được provider phát hiện với `env=Prod`.
- Dropped list: có thể thấy A và lý do sau khi xem visualizer/rules.
- Relabel rule 1: `regex: prod` không match `Prod`.
- Sửa ở contract metadata hoặc chuẩn hóa `lowercase` **trước** `keep` nếu chính sách cho phép.

### 22.4. Khôi phục

Đổi lại `env: "prod"` cho A trong JSON. Đợi file SD refresh; expected trở lại một active và hai dropped. Không cần nới regex trên tất cả environments.

## 23. Lab negative B: target active nhưng HTTP scrape thất bại

Giữ nhãn A đúng `env=prod,app=checkout`, nhưng tạm đổi địa chỉ A:

```json
{
  "targets": ["127.0.0.1:19997"],
  "labels": {
    "env": "prod",
    "app": "checkout",
    "team": "payments"
  }
}
```

Giả định port `19997` không có listener trên máy lab.

### 23.1. Expected

- Target A vẫn **pass cả hai keep rules**.
- Nó nằm trong `activeTargets` với `scrapeUrl=http://127.0.0.1:19997/metrics`.
- HTTP scrape thất bại `connection refused` hoặc timeout.
- `up{job="lab-file-sd",instance="127.0.0.1:19997"}` thường là `0` khi scheduler còn chạy.
- Không vì nó DOWN mà chuyển sang `droppedTargets`.

### 23.2. Bảng so với negative A

| Dấu hiệu | A bị relabel drop | A active nhưng port sai |
| --- | --- | --- |
| Discovery có A? | Có | Có |
| Active target? | Không | **Có** |
| Dropped target? | Có | Không |
| `lastError` | Không có scrape error | Có, từ HTTP scrape |
| `up` mới | Không có series cho target bị drop | `0` trên active target |
| Hướng sửa | Metadata/regex/policy | Address/port/network/exporter |

### 23.3. Khôi phục

Đổi địa chỉ A về `127.0.0.1:19090`. Sau refresh/scrape, expected `up=1`. Không mở cổng 19997 hoặc tắt TLS/auth chỉ để né lỗi; sửa target address đúng.

## 24. Lab negative C: target UP nhưng metric bị loại sau scrape

Để phân biệt target relabel với metric relabel, trong **bản sao config lab**, thêm vào job:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "process_cpu_seconds_total"
    action: drop
```

Đây là **trích đoạn nằm trong scrape_configs item của lab**, không phải một file config hoàn chỉnh.

### 24.1. Expected

- A vẫn active vì không thay `relabel_configs`.
- Self-scrape thành công, `up{job="lab-file-sd"}=1`.
- `process_cpu_seconds_total{job="lab-file-sd"}` không còn samples mới sau khi relabel.
- Lịch sử trước khi sửa vẫn có thể còn, cần xem timestamp/time window.
- `scrape_samples_scraped` có thể cao hơn `scrape_samples_post_metric_relabeling`.

### 24.2. Reload và rollback

Xác minh config bằng `promtool check config`, sau đó reload bằng cơ chế được tổ chức cho phép (SIGHUP/Operator reconciliation hoặc lifecycle endpoint đã bảo vệ nếu được bật). Không tự mở public lifecycle endpoint. Sau khi thấy kết quả, **bỏ rule drop demo** khỏi lab và reload lại.

### 24.3. Bài học

Dùng `metric_relabel_configs` để drop một family làm metric vắng dù target UP. Nó **không phải nguyên nhân khiến target biến mất khỏi Targets**, nên không nên sửa Kubernetes discovery vì triệu chứng này.

## 25. Lab negative D: thiếu target do file SD rỗng

Trong **bản sao file lab**, thay toàn bộ JSON bằng:

```json
[]
```

### 25.1. Expected

- Không còn discovered targets từ file SD.
- Không còn active/dropped candidates của file mới sau refresh.
- Job `lab-file-sd` vẫn tồn tại trong runtime config.
- `up{job="lab-file-sd"}` mất các series mới sau staleness; **không** có `up=0` của từng target do không có target để scrape.
- `promtool check config` vẫn có thể PASS vì config hợp lệ và `[]` là JSON hợp lệ cho HTTP/file SD.

### 25.2. So với relabel drop

| Trường hợp | Provider discovery | Relabel | Active |
| --- | --- | --- | --- |
| File `[]` | 0 candidates | Không chạy trên target nào | 0 |
| File 3 targets, tất cả drop | 3 candidates | Ba target bị drop | 0 |
| File 3 targets, một kept | 3 candidates | Một pass | 1 |

Đây là cách thực hành phân biệt **lỗi provider/input** với **lỗi relabel** mà không cần Kubernetes.

### 25.3. Khôi phục

Phục hồi mảng ba targets như mục 21.3, xác minh một active và hai dropped. Không xóa TSDB hoặc restart máy để “chữa” file SD rỗng.

## 26. Lab checklist và bảng nghiệm thu

| Bài thử | Discovered | Active | Dropped | Kỳ vọng `up` |
| --- | ---: | ---: | ---: | --- |
| Baseline `prod/checkout` | 3 | 1 | 2 | `1` ở A |
| Đổi A `prod→Prod` | 3 | 0 | 3 | Rỗng sau staleness |
| Đổi A address sang port dead | 3 | 1 | 2 | `0` cho A active |
| Metric relabel drop CPU family | 3 | 1 | 2 | `1` nhưng CPU metric vắng |
| File `[]` | 0 | 0 | 0 | Rỗng sau staleness |

**Các giá trị này giả định không có quá trình khác chỉnh file/config hoặc scrape cùng job**, và dropped cache đủ lớn. Kết quả thực tế cần được xác nhận trong lab; STEP 4 chỉ viết nội dung, không chạy các lệnh.

## 27. Runbook production: target biến mất sau khi đổi labels/annotations

**Triệu chứng:** trước rollout có 24 Pods checkout, sau rollout chỉ 18 targets active. Exporters vẫn trả HTTP 200 nếu người vận hành truy cập trực tiếp.

### Bước 1 — Xác định affected scope

Ghi lại:

- Prometheus server/replica/shard nào đang thiếu target.
- Job/scrape pool nào; Pod/Service/namespace nào.
- Thời điểm thay đổi và deploy version.
- Target count trước/sau, labels thay đổi.
- Sự cố xảy ra tại một namespace hay tất cả namespaces.

Không lấy kết quả từ Grafana remote rồi suy ngay là target drop ở một Prometheus cụ thể.

### Bước 2 — Xác minh runtime config

Mở `Status → Configuration` hoặc `GET /api/v1/status/config`; kiểm tra job và `relabel_configs` thực tế. Nếu deploy qua Operator, kiểm tra generated job có xuất hiện không.

### Bước 3 — Đối chiếu active/dropped

```bash
curl -G -fsS 'http://prometheus.example.net/api/v1/targets' \
  --data-urlencode 'scrapePool=kubernetes-pods-checkout' \
  --data-urlencode 'state=any'
```

URL là ví dụ, cần dùng endpoint có xác thực của môi trường. Xem `discoveredLabels` của affected Pod, so với Pod labels/annotations trong Kubernetes. Không copy tokens hoặc JSON chứa nhãn nhạy cảm ra chỗ công khai.

### Bước 4 — Xác định rule gây drop

Dùng Prometheus 3.8+ relabel visualizer khi có. Với UI cũ, lần lượt tính:

1. `source_labels` có tồn tại không?
2. Giá trị nối bằng `separator` là gì?
3. Regex có match **toàn chuỗi** không?
4. Action là keep hay drop?
5. Các rules trước có sửa/xóa metadata cần dùng không?

Ghi “target bị drop ở rule số N vì input=... regex=...”, không chỉ “có vẻ selector sai”.

### Bước 5 — Sửa hợp đồng metadata

Ví dụ application deployment đổi:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
```

nhưng job vẫn đọc `__meta_kubernetes_pod_label_app`. Cần thống nhất team app và monitoring về label authoritative, cập nhật source label thành meta label phù hợp hoặc duy trì nhãn cũ theo kế hoạch migration.

Không “sửa nhanh” bằng regex `.*` chỉ để tất cả Pods xuất hiện lại.

### Bước 6 — Validate và rollout có kiểm soát

```bash
promtool check config prometheus.yml
promtool check service-discovery prometheus.yml kubernetes-pods-checkout
```

Sau đó deploy/reload theo GitOps/Operator change-control. Không bật Admin API hoặc chọc trực tiếp vào generated Secrets trong production nếu quy trình quản lý không cho phép.

### Bước 7 — Nghiệm thu

- Đúng Pod được khám phá và giữ.
- Target count trở lại mức expected.
- Không phát sinh targets ngoài scope.
- `up=1` trên targets vừa phục hồi.
- Exported metric families có samples mới.
- TSDB cardinality/samples appended không tăng đột biến ngoài dự kiến.
- Grafana/alert recording rules query đúng labels sau relabel.

### Bước 8 — Ghi postmortem

Lưu nguyên nhân tại lớp nào, query/API evidence trước-sau, vì sao CI/unit tests không phát hiện, và bổ sung test case label contract cho lần deploy kế tiếp.

## 28. Runbook production: ServiceMonitor có nhưng không có target

### Bước 1 — Xác minh Prometheus CR có chọn ServiceMonitor

```bash
kubectl -n monitoring get prometheus
kubectl -n payments get servicemonitor checkout -o yaml
```

Kiểm tra `serviceMonitorNamespaceSelector` và `serviceMonitorSelector` trong **Prometheus CR đúng**. Một ServiceMonitor có thể tồn tại hợp lệ nhưng không được instance Prometheus nào lựa chọn.

### Bước 2 — Tìm generated job

Trong **Status → Configuration** của Prometheus, tìm job/namespace/ServiceMonitor name tương ứng. Nếu không có, điều tra Operator selectors, reconciliation errors, namespace hoặc CR object; **chưa phải target relabel**.

### Bước 3 — ServiceMonitor chọn Service nào?

Xem `ServiceMonitor.spec.selector.matchLabels` và `spec.namespaceSelector`, sau đó:

```bash
kubectl -n payments get services -l app=checkout
kubectl -n payments get service checkout -o yaml
```

`spec.selector` của ServiceMonitor chọn **Service.metadata.labels**. Nếu Pod có `app=checkout` nhưng Service.metadata.labels không có, ServiceMonitor sẽ không chọn Service.

### Bước 4 — Service chọn Pod nào?

```bash
kubectl -n payments get pods -l app=checkout -o wide
kubectl -n payments get endpointslices \
  -l kubernetes.io/service-name=checkout
```

Service `spec.selector` phải match Pods. Kiểm tra readiness/targetPort; Service tồn tại không bảo đảm có ready endpoints.

### Bước 5 — Named port

`ServiceMonitor.spec.endpoints[].port` phải tham chiếu **name của Service port**. Nếu Service port name là `web` mà ServiceMonitor ghi `metrics`, sửa đúng contract ở Service hoặc Monitor; không dùng port number với tư cách port name.

### Bước 6 — RBAC và role

Generated scrape config dùng `role: endpoints` hay `endpointslice`? Runtime Prometheus SA có quyền list/watch resources đó trong namespace target không? Dùng `kubectl auth can-i` theo identity phù hợp.

### Bước 7 — Target relabel

Nếu SD đã phát hiện Service/EndpointSlice mà target vẫn dropped, đọc relabel rules được Operator generate. Những rules này có thể kiểm tra Service labels, EndpointSlice ports, namespace và endpoint readiness.

### Bước 8 — Nghiệm thu

Đúng ServiceMonitor được chọn → generated job xuất hiện → discovered targets tồn tại → relabel giữ đúng target → target UP → metrics thực có dữ liệu. Không dừng ở bước “đã tạo ServiceMonitor YAML”.

## 29. Runbook production: Kubernetes API báo Forbidden

Một Prometheus có thể biết job, nhưng không thể list/watch Pods hoặc EndpointSlices.

### 29.1. Đầu tiên nhận diện API resource

Ví dụ log:

```text
endpointslices.discovery.k8s.io is forbidden:
User "system:serviceaccount:monitoring:prometheus"
cannot list resource "endpointslices"
in API group "discovery.k8s.io"
in the namespace "payments"
```

Đây là log minh họa. Thông tin trọng tâm:

- **Identity:** `monitoring/prometheus`.
- **Verb:** `list`.
- **Resource:** `endpointslices`.
- **API group:** `discovery.k8s.io`.
- **Namespace:** `payments`.

### 29.2. Kiểm tra đúng identity

```bash
kubectl -n monitoring get pods -l app=prometheus
kubectl -n payments get rolebindings
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus
```

Nhãn `app=prometheus` chỉ là ví dụ; workload do Operator quản lý có thể dùng nhãn khác. Muốn xác nhận ServiceAccount, inspect `spec.serviceAccountName` của Pod chạy Prometheus thực, đừng suy từ tên Service.

### 29.3. Chỉ bổ sung quyền cần thiết

Nếu job cần EndpointSlice SD trong `payments`, cấp read-only `get/list/watch` trên `endpointslices.discovery.k8s.io` theo scope; đồng thời xem nhu cầu Service/Pod metadata. Không cấp `cluster-admin` hoặc `list secrets` để sửa discovery.

### 29.4. Không nhầm 403 của target HTTP

Một 403 khi GET `http://app:8080/metrics` là **lỗi scrape target**, không có nghĩa Kubernetes API `list/watch` bị cấm. Xem `lastError`, address và logs, không sửa Kubernetes RBAC nếu SD đã tạo target active.

## 30. Khi nào cần quan sát thông số self-monitoring?

Prometheus self-metrics có thể giúp phát hiện SD failures hoặc số targets thay đổi. Tuy nhiên tên metric families/labels phụ thuộc provider và phiên bản.

### 30.1. Ưu tiên evidence trực tiếp từ target API

- Tổng số `activeTargets` theo `scrapePool`.
- Tổng số `droppedTargets` còn được giữ.
- `discoveredLabels` và labels sau relabel.
- `health` và `lastError`.

Một `droppedTargets` count không phải số tuyệt đối khi bị `keep_dropped_targets` giới hạn. Nếu cần inventory chính xác, kết hợp provider API/source of truth.

### 30.2. Đếm targets còn được scrape

```promql
count by(job) (up)
```

Cho biết số `up` series đang hiện diện, thường phản ánh số targets retained gần đây. Không đo **tổng discovered trước relabel**; không tự phát hiện một target mất khỏi discovery nếu không biết expected count.

### 30.3. Đếm targets DOWN

```promql
sum by(job) (up == 0)
```

Đếm targets hiện diện có giá trị 0 trong vector; không tính targets bị drop hoặc không được discovery tạo. Khi không có series, kết quả có thể rỗng, không nhất thiết có `0`.

### 30.4. Cảnh báo inventory tối thiểu

Nếu một job phải có **ít nhất 3 targets**:

```promql
(
  count(up{job="checkout"})
  or vector(0)
) < 3
```

Biểu thức cần được chạy bởi một rule evaluator còn sống, và giả định job hiện diện ở đúng datasource. Nó phát hiện thiếu target sau relabel, **không tự chẩn đoán nguyên nhân** là provider hay relabel. Nếu sharding/replicas thay đổi, mức 3 cần áp theo cluster/zone/scope phù hợp, không hardcode một con số chung.

### 30.5. Trường hợp `up == 0` và target count cùng giảm

Ví dụ có 10 expected targets, hiện 7 active; trong 7 có 2 DOWN. Đây là **hai sự cố có thể đồng thời**: 3 bị mất do SD/relabel/discovery, 2 bị scrape lỗi. Chỉ đếm `up == 0` sẽ bỏ sót 3 targets đầu.

### 30.6. SD provider failures

Metrics có thể theo pattern `prometheus_sd_*` hoặc provider-specific, nhưng không nên suy tên cụ thể từ đầu bài. Kiểm tra `/metrics` của Prometheus đang chạy và logs cho Kubernetes watches, file/http SD refresh failures, DNS resolver errors, throttling và target sync delays. Chọn metric thực có trên binary/version trước khi thêm alerts.

## 31. Kiểm thử cấu hình và relabel trước khi triển khai

### 31.1. Unit-test logic relabel với bảng quyết định

Lập bảng cho mỗi candidate:

| Input | Giá trị kỳ vọng | Rule khiến drop? |
| --- | --- | --- |
| payments / checkout / metrics | Keep | Không |
| payments / billing / metrics | Drop | Rule app |
| monitoring / checkout / metrics | Drop | Rule namespace |
| payments / checkout / http | Drop | Rule port name |
| payments / checkout / empty port | Drop | Rule port name |

So thủ công với visualizer hoặc kết quả `promtool check service-discovery`. Tối thiểu phải có **positive case và negative cases**, tránh một regex sai tạo 0 targets mà không ai nhận ra.

### 31.2. Static validation không chứng minh runtime selection

```bash
promtool check config prometheus.yml
```

PASS nghĩa config có thể parse/validate, **không** chứng minh Kubernetes API có quyền list hoặc một target khớp selectors.

### 31.3. Discovery test

```bash
promtool check service-discovery prometheus.yml checkout
```

Dùng job name có trong config. Với Kubernetes role, lệnh cần network/API identity phù hợp; chạy trên laptop không có credentials có thể cho kết quả khác runtime Prometheus Pod.

### 31.4. Integration test sau rollout

Kiểm tra theo thứ tự:

1. Job đã nạp.
2. SD source có objects.
3. Target relabel giữ những objects mong đợi.
4. Scrape URL final đúng.
5. Target UP.
6. Metrics quan trọng mới được ingest.
7. Alert/recording rules/query Grafana dùng đúng labels.

Một integration test chỉ `curl /metrics` từ một máy khác không xác minh toàn bộ pipeline này.

## 32. Checklist an toàn khi sửa incident

- Không chỉnh trực tiếp production generated configs nếu Operator/GitOps là owner.
- Không gỡ toàn bộ `keep/drop` rules chỉ để target count tăng.
- Không dùng `regex: ".*"` bừa bãi, có thể chọn tất cả workloads/namespaces.
- Không mở wildcard Kubernetes RBAC hoặc cấp `cluster-admin` để sửa sai source label.
- Không đổi `scrape_timeout` khi target chưa được discovery hoặc đã bị drop.
- Không sửa `metric_relabel_configs` để tạo lại target trước scrape.
- Không xóa `job`, `instance` hoặc nhãn định danh để che trùng targets.
- Không đánh đồng `ServiceMonitor.spec.selector` với Pod selector.
- Không thay port name bằng port number nếu ServiceMonitor đòi Service port name.
- Không mở Prometheus admin/lifecycle APIs chỉ để chạy triage.
- Không chia sẻ API dumps chứa nội bộ targets, tokens, annotations nhạy cảm.
- Không khởi động lại Prometheus liên tục thay cho xác minh config/SD.
- Không tự xóa TSDB/WAL chỉ vì target không hiển thị.
- Luôn lưu config trước/sau, có rollback, owner và canary targets.
- Xác minh cardinality/ingest load sau khi mở rộng target filters.
- Nếu chạy nhiều shards, xem đủ shards trước khi kết luận target mất.

## 33. Bài tập suy luận có đáp án

Dùng kiến thức và ví dụ trong bài; không cần cluster thật để trả lời.

### Bài 1 — `up` rỗng

PromQL:

```promql
up{job="checkout"}
```

trả vector rỗng. Có chắc exporter checkout down không?

*Đáp án:* Không. Job/target có thể không được discovery tạo, bị target relabel drop, mang `job` khác, hoặc query backend khác. Nếu active target down và scheduler chạy, thường có `up=0`.

### Bài 2 — Target active nhưng health DOWN

`/api/v1/targets` trả một active target với `health="down"`, `lastError="connection refused"`. Nên kiểm tra lớp nào trước?

*Đáp án:* Scrape URL/port/network/exporter, không phải `keep/drop`; target đã qua relabel.

### Bài 3 — Kubernetes Pod thiếu annotation

Rule `keep regex="true"` đọc `__meta_kubernetes_pod_annotation_prometheus_io_scrape`, Pod không có annotation. Kết quả?

*Đáp án:* Source value rỗng, không match `true`, target bị drop.

### Bài 4 — Regex anchored

`regex: checkout` có match `checkout-v2` trong target relabel không?

*Đáp án:* Không. Regex được neo toàn chuỗi; có thể dùng `checkout(-v2)?` nếu hợp đồng cho phép.

### Bài 5 — Nhiều source labels

Hai source values lần lượt `payments` và `checkout`, separator mặc định `;`. Regex `checkout` có match không?

*Đáp án:* Không. Chuỗi thực để so là `payments;checkout`.

### Bài 6 — `keep` vs `drop`

Rule `action: drop,regex: "prod"` với source value `prod` có giữ target không?

*Đáp án:* Không; match thì drop.

### Bài 7 — Regex wildcard

`drop regex: ".*"` khi source label hoàn toàn không tồn tại có loại target không?

*Đáp án:* Có, vì `.*` match chuỗi rỗng; có thể gây mất toàn bộ targets.

### Bài 8 — Metadata cleanup

`__meta_kubernetes_namespace` không xuất hiện trong nhãn `up` sau scrape. Có chứng minh Kubernetes SD không cấp nhãn namespace không?

*Đáp án:* Không. `__meta_*` là internal labels; muốn giữ cần copy sang `namespace` bằng `replace`.

### Bài 9 — Nhãn `instance`

Target address cuối là `10.42.2.8:9090`, không có explicit instance relabel. `instance` thường là gì?

*Đáp án:* `10.42.2.8:9090`, theo `__address__` cuối sau relabel.

### Bài 10 — Rule thứ ba có được chạy?

Một target bị rule thứ hai `keep` drop. Rule thứ ba gắn `namespace` có chạy không?

*Đáp án:* Không. Target bị loại ngay tại quy tắc quyết định drop.

### Bài 11 — `labelmap`

`action: labelmap` trên Pod labels có tự drop các Pods app=billing không?

*Đáp án:* Không, nó copy/đổi tên nhãn. Cần `keep/drop` riêng để lọc targets.

### Bài 12 — `labeldrop`

`action: labeldrop,regex: "pod"` sẽ drop target có `pod` label?

*Đáp án:* Không; nó xóa **label name `pod`**, có thể gây mất identity và collision.

### Bài 13 — Target vs metric relabel

Target UP nhưng `process_cpu_seconds_total` không có sau khi bật `metric_relabel_configs` drop tên metric. Có nên sửa Kubernetes SD?

*Đáp án:* Không. Target tồn tại và scrape thành công; cần xem metric relabel/filter hoặc exporter.

### Bài 14 — Generated `up`

`metric_relabel_configs` drop một metric family có tự drop `up` của target không?

*Đáp án:* Không; metric relabeling không áp dụng cho generated `up`.

### Bài 15 — Remote write

Local Prometheus có `up` và `http_requests_total`, Grafana remote trống. Điều tra tầng nào?

*Đáp án:* Remote write pipeline, `write_relabel_configs`, tenant/permissions, queue/backlog và datasource, không tự quy cho SD.

### Bài 16 — File SD lab

Trong lab có ba discovered targets: A=prod/checkout, B=staging/checkout, C=prod/billing. Hai `keep` env=prod và app=checkout giữ bao nhiêu?

*Đáp án:* Một active (A), hai dropped (B/C).

### Bài 17 — Đổi chữ hoa

Đổi A `env=prod` thành `Prod` trong lab, regex `prod`. Expected?

*Đáp án:* A bị drop, còn B/C cũng bị drop; zero active targets và không có `up=0` mới cho các targets bị drop.

### Bài 18 — Đổi port sai

Giữ A đúng labels nhưng đổi address thành port không có listener. Expected?

*Đáp án:* A **active nhưng health down**, có `lastError` và thường `up=0`.

### Bài 19 — File SD `[]`

Provider file trả mảng `[]`. Đây có phải target relabel drop không?

*Đáp án:* Không. Provider tạo 0 candidates; relabel không chạy trên target nào.

### Bài 20 — Dropped cache

`keep_dropped_targets: 10` nhưng có 100 targets bị drop. API chỉ thấy 10. Có thể kết luận 90 targets kia chưa được SD tìm thấy không?

*Đáp án:* Không. Cache dropped bị giới hạn nên không đủ làm inventory tất cả candidates.

### Bài 21 — Giá trị 0 của `keep_dropped_targets`

`keep_dropped_targets: 0` trong cấu hình Prometheus hiện hành có nghĩa không lưu dropped targets?

*Đáp án:* Không. Theo docs, `0` nghĩa **không giới hạn** số dropped targets giữ trong memory; cần cân nhắc memory nếu churn cao.

### Bài 22 — Prometheus Operator selectors

Một ServiceMonitor tồn tại ở `payments` nhưng Prometheus CR không chọn namespace chứa Monitor. Có thể sửa `relabel_configs` của job để phát hiện ServiceMonitor không?

*Đáp án:* Không, vì generated scrape job có thể chưa tồn tại. Sửa Prometheus CR selectors/Operator reconciliation ở tầng trước.

### Bài 23 — ServiceMonitor port

Service port tên `web`, số port `8080`; ServiceMonitor `endpoints.port: metrics`. Nên thay bằng gì?

*Đáp án:* Tên `web` nếu đó là Service port phục vụ metrics, hoặc đổi Service port name theo hợp đồng. Không điền port number vào trường tên port.

### Bài 24 — Nhãn Service vs Pod

Pod có `app=checkout` nhưng `Service.metadata.labels` không có `app=checkout`; ServiceMonitor chọn `selector.matchLabels.app=checkout`. Có chọn Service không?

*Đáp án:* Không. ServiceMonitor chọn Service objects theo **Service metadata labels**, không theo Pod label trực tiếp.

### Bài 25 — EndpointSlice migration

Đổi `role: endpoints` sang `role: endpointslice`; Pod/Service vẫn tồn tại nhưng job không có targets. Hai việc cần xem?

*Đáp án:* RBAC `endpointslices.discovery.k8s.io` và meta label names trong relabel, ví dụ `__meta_kubernetes_endpointslice_port_name` thay vì `__meta_kubernetes_endpoint_port_name`.

### Bài 26 — API RBAC 403

Kubernetes API báo `cannot list endpointslices`. Tăng `scrape_timeout` có giúp không?

*Đáp án:* Không. Cần cấp read-only list/watch đúng resource/API group/namespace cho runtime Prometheus ServiceAccount.

### Bài 27 — Server-side selectors

Một Kubernetes SD `selectors.role=pod,label=app=checkout` không thấy Pod app=billing. Pod billing có phải bị `relabel_configs` drop không?

*Đáp án:* Không. Nó đã bị lọc ở API discovery request trước relabel; không thành discovered target để hiện trong dropped list.

### Bài 28 — Sharding

Một instance Prometheus có `hashmod modulus: 2` và `keep regex: "0"`. Target không thấy ở shard 0. Là bug không?

*Đáp án:* Chưa chắc. Nó có thể thuộc shard 1. Kiểm tra cả shards và dữ liệu target allocation.

### Bài 29 — `promtool check config`

Config YAML PASS nhưng Kubernetes SD không có target. Có bất thường không?

*Đáp án:* Không nhất thiết. `check config` không chứng minh namespace RBAC, ServiceMonitor selection, Pod metadata hoặc relabel runtime.

### Bài 30 — `promtool check service-discovery`

Lệnh này có thực hiện HTTP scrape metrics để chứng minh endpoint hoạt động không?

*Đáp án:* Không. Nó kiểm tra discovery và relabel results theo job; HTTP exporter/scrape cần test riêng.

### Bài 31 — Target count

`count(up{job="checkout"})` giảm 10→7 nhưng `sum(up == 0)` chỉ bằng 1. Có thể kết luận chỉ một target lỗi không?

*Đáp án:* Không. Có thể ba targets đã biến mất khỏi active set và một trong bảy còn lại DOWN; cần inventory/SD inspection.

### Bài 32 — Service Discovery visualizer

Một target bị drop ở rule thứ 4. Có cần debug toàn bộ rules sau rule 4 không?

*Đáp án:* Không để tìm **nguyên nhân drop trực tiếp**; rule 4 là điểm dừng. Vẫn nên review full rules sau khi sửa để tránh target được giữ nhưng nhãn/URL sai ở bước tiếp theo.

### Bài 33 — K8s annotation metadata

Container port name là `http`, rule giữ `__meta_kubernetes_pod_container_port_name=metrics`. Endpoint metrics thực vẫn trả 200 nếu curl tới port số. Có được SD giữ target không?

*Đáp án:* Không. Port name mismatch làm `keep` drop trước scrape; sửa contract named port hoặc selector.

### Bài 34 — Wrong backend

Prometheus local có target active và `up=1`, nhưng Grafana query Mimir remote không thấy. Có cần nới Kubernetes selectors không?

*Đáp án:* Không trước khi chứng minh local missing. Xem remote write/tenant/labels/datasource.

### Bài 35 — Target_limit

Một job có quá nhiều targets sau relabel và chạm `target_limit`, Prometheus có thể đánh dấu targets failed mà không scrape. Đó có giống `keep` drop không?

*Đáp án:* Không. `target_limit` là ngưỡng bảo vệ số targets được chấp nhận của scrape config, có thể khiến targets bị mark failed **sau** relabel; cần kiểm tra limit và nguyên nhân số targets tăng.

## 34. Câu hỏi phỏng vấn kỹ sư vận hành

**1.** Phân biệt service discovery, target relabeling và metric relabeling.

*Gợi ý:* Provider tạo candidates → relabel giữ/đổi target → scrape → metric relabel lọc samples.

**2.** Vì sao `up{job="checkout"}` rỗng không tự chứng minh exporter đã chết?

*Gợi ý:* Không có active target hoặc selector sai labels; `up=0` cần scheduler scrape active target bị lỗi.

**3.** Tại sao dropped target không có `lastError`?

*Gợi ý:* Không thực hiện HTTP scrape nên không có scrape error.

**4.** Trong `/api/v1/targets`, `discoveredLabels` khác `labels` ra sao?

*Gợi ý:* Trước và sau target relabeling.

**5.** Những lỗi `keep` thường gây mất target là gì?

*Gợi ý:* Nhãn không tồn tại, metadata role đổi, regex anchored, source concatenation, case sensitivity.

**6.** `keep_dropped_targets=0` nên hiểu thế nào ở phiên bản hiện hành?

*Gợi ý:* Không giới hạn số dropped targets giữ trong memory; cân nhắc memory/churn.

**7.** ServiceMonitor chọn Service hay Pod? Port name của nó ở đâu?

*Gợi ý:* Chọn Service objects theo metadata labels; `endpoints.port` là named Service port.

**8.** Vì sao Operator SA đủ quyền chưa chứng minh Prometheus Kubernetes SD chạy?

*Gợi ý:* Runtime Prometheus có ServiceAccount khác, cần list/watch resources.

**9.** EndpointSlice migration cần kiểm tra hai lớp nào?

*Gợi ý:* API group RBAC và meta label names/port readiness.

**10.** `promtool check service-discovery` khác `promtool check config` thế nào?

*Gợi ý:* Thực hiện SD/relabel cho job vs static schema/config check.

**11.** Làm sao phát hiện một target biến mất khỏi 20 targets nếu `absent(up{job="checkout"})` không firing?

*Gợi ý:* Expected inventory count/labels từ source of truth, per-instance monitoring và integration checks.

**12.** Sửa một incident “mất toàn bộ targets” mà không gây ingest/cardinality bùng nổ như thế nào?

*Gợi ý:* Tìm rule đầu tiên drop, thu metadata thật, thay selector tối thiểu, validate/test/canary và quan sát target cardinality.

## 35. Bốn case study ngắn để luyện quyết định

### 35.1. Case A — Pod label contract đổi sau rollout

Trước rollout, Pods có `app=checkout`. Sau rollout nhóm ứng dụng chuyển sang `app.kubernetes.io/name=checkout`; job vẫn `keep __meta_kubernetes_pod_label_app=checkout`.

**Đường chẩn đoán:** Pod tồn tại → SD thấy Pod → discoveredLabels có label mới và thiếu label cũ → `keep` đọc empty → drop.

**Khắc phục:** thống nhất contract, có thể chuyển source sang normalized metadata label mới tương ứng trong Kubernetes SD; cân nhắc giai đoạn chuyển tiếp chỉ cho phép cả hai dạng **nếu được review**, sau đó retire nhãn cũ và thêm test relabel.

### 35.2. Case B — ServiceMonitor được chọn nhưng sai port name

ServiceMonitor tồn tại, job generated có, Kubernetes Service có `ports[].name=http`, nhưng ServiceMonitor `endpoints.port=metrics`.

**Đường chẩn đoán:** Operator selection PASS → Service selector PASS → không match named Service port trong monitor-generated discovery/relabel → thiếu targets.

**Khắc phục:** sửa `endpoints.port` thành named Service port đúng, không dùng số cổng; verify target active sau Operator reconciliation.

### 35.3. Case C — Sharded Prometheus thiếu một target trong shard A

Team dùng `hashmod modulus 2` và keep 0/1 theo hai Prometheus shards. Target checkout biến mất khỏi shard 0 sau khi Pod IP thay đổi.

**Đường chẩn đoán:** SD ở shard 0 vẫn có candidate, hash key `__address__` đổi theo Pod IP nên shard assignment thay đổi; target thuộc shard 1.

**Khắc phục:** kiểm tra cả shards, đảm bảo mỗi logical target có đúng một owner và output metrics không bị duplicate. Không tắt sharding trên tất cả instances để lấy lại một target.

### 35.4. Case D — UI dropped list “biến mất” trong cluster lớn

Job có 50.000 targets discovery churn, `keep_dropped_targets: 1000`. Một Pod cần debug không nằm trong `droppedTargets` API.

**Đường chẩn đoán:** không thể suy từ cache limited rằng Pod chưa từng được khám phá. Check provider source API, runtime selectors, logs và kết quả promtool/visualizer khi có.

**Khắc phục:** dùng quan sát có thời hạn/có lọc, tránh nâng dropped cache vô hạn gây RAM pressure. Nếu cần điều tra chính xác một Pod, thu metadata và test policy với một tập dữ liệu nhỏ.

## 36. Tổng kết và tài liệu tham khảo

### 36.1. Những điều bắt buộc ghi nhớ

1. **Target không xuất hiện** có thể do SD provider chưa tạo candidate **hoặc** relabel đã drop trước scrape. Hai trường hợp cần cách sửa khác nhau.
2. Target active nhưng HTTP lỗi thường có `up=0`, `lastError` và `scrapeUrl`; target bị drop không có một lần scrape để sinh những trường này.
3. Dùng **Status → Service Discovery**, **Status → Targets**, **Status → Configuration** và API `/api/v1/targets`, kiểm tra server thực là scrape owner.
4. `discoveredLabels` thể hiện metadata **trước relabel**; `labels` là labels cuối của active target.
5. `keep` drop khi regex không match; `drop` drop khi match. Regex được neo, phân biệt hoa thường và nhiều source labels nối bằng `;`.
6. Nhãn `__meta_*` là internal; muốn xuất thành metrics labels cần copy sang nhãn thường. Sai meta label sau đổi discovery role thường làm `keep` đọc chuỗi rỗng.
7. `labelmap` copy tên nhãn, `labeldrop/labelkeep` lọc **label names**, không phải cách lọc targets theo nhãn app/namespace.
8. `metric_relabel_configs` không làm target biến mất khỏi Targets và không áp dụng lên auto-generated `up`; `write_relabel_configs` chỉ ảnh hưởng remote write.
9. Kubernetes SD có ba lớp quan trọng: **provider scope/selector/RBAC**, **đối tượng Pod/Service/EndpointSlice**, **target relabel**.
10. ServiceMonitor được chọn bởi Prometheus CR selectors, sau đó nó chọn **Service labels** và named **Service port**, không phải trực tiếp Pod.
11. EndpointSlice thuộc API group `discovery.k8s.io`; migration từ Endpoints đòi đối chiếu RBAC và meta label names.
12. Prometheus 3.8+ có relabeling visualizer; `promtool check service-discovery` hỗ trợ đánh giá discovery và relabel trước scrape.
13. `keep_dropped_targets=0` theo docs nghĩa không giới hạn số dropped targets cache; setting hữu hạn có thể khiến dropped list không đầy đủ.
14. `up == 0` không phát hiện targets đã hoàn toàn biến mất; cần inventory/count/`absent` phù hợp khi rule evaluator còn sống.
15. Lab file SD có ba candidates được thiết kế để người học tận mắt thấy **1 active/2 dropped**, **0 active/3 dropped**, **1 active DOWN**, và **0 discovered** là các tình huống khác nhau.
16. Sửa ít nhất một nhãn/rule làm mất target, validate rồi nghiệm thu từ provider đến PromQL; không mở wildcard selectors/RBAC hoặc xóa TSDB để chữa “No data”.
17. Bài học được ghi theo **STEP 4 NEW**, chưa chạy lab thật hoặc vòng Content QA chuyên môn STEP 6.

### 36.2. Nguồn chính thức và tài liệu tham khảo

- [Prometheus — Configuration / scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): `static_configs`, `file_sd_configs`, `kubernetes_sd_configs`, `relabel_configs`, `keep_dropped_targets`.
- [Prometheus — Configuration / relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `keep/drop/replace`, regex RE2, internal labels, action ordering.
- [Prometheus — Configuration / Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): Pod, Service, Endpoints, EndpointSlice roles và `__meta_*` labels.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): `/api/v1/targets`, `activeTargets`, `droppedTargets`, `discoveredLabels`, `labels`.
- [Prometheus — HTTP API / Configuration](https://prometheus.io/docs/prometheus/latest/querying/api/#config): `/api/v1/status/config`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config` và `check service-discovery`.
- [Prometheus — Visualizing Target Relabeling Rules in 3.8.0](https://prometheus.io/blog/2025/12/02/visualizing-target-relabeling-rules-in-the-prometheus-ui/): từng bước relabel, source/target labels và trạng thái drop trong UI.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): labels, target identity và time series.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): `up` selectors, staleness, absent lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time` và các hàm phân tích dữ liệu thiếu.
- [Prometheus — Target health](https://prometheus.io/docs/prometheus/latest/getting_started/): target status, `up` và scrape configuration.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): ServiceMonitor labels, Prometheus selectors, named Service port, generated configuration.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor`, `PodMonitor` và Prometheus CR selectors.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): Service selector, ports, targetPort.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): endpoint metadata/readiness và API group.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `Role`, `RoleBinding`, `get/list/watch` và namespaced scope.
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): xác minh quyền của ServiceAccount.
