# Federation là gì và kiểu dữ liệu được lấy từ máy Prometheus nguồn

## 1. Bài toán: nhiều Prometheus thu thập riêng, muốn có góc nhìn chung

Một công ty vận hành ba cụm Kubernetes: `prod-east`, `prod-west` và `staging`. Mỗi cụm có Prometheus riêng vì lưu lượng scrape, số targets, quyền truy cập và nhu cầu cảnh báo khác nhau. Nhóm SRE cần một dashboard tổng quan tỷ lệ lỗi, số requests/giây, mức dùng CPU của hai cụm production mà **không** muốn biến một Prometheus trung tâm thành máy scrape mọi exporter trên toàn hệ thống.

Một phương án là **Prometheus Federation**:

- Prometheus ở từng cụm tiếp tục scrape exporters, tính recording rules, quản lý TSDB local.
- Một Prometheus tổng hợp ở tầng trên **scrape endpoint `/federate`** của từng Prometheus nguồn.
- Mỗi lần scrape, máy tổng hợp chỉ lấy **giá trị hiện tại của các time series được lựa chọn bằng bộ lọc `match[]`**.
- Máy tổng hợp lưu những mẫu đã lấy như những samples mới trong TSDB của mình và có thể query PromQL, vẽ Grafana dashboards, tính thêm rules.

**Định nghĩa cốt lõi:** Federation cho phép một Prometheus **scrape các time series đã được Prometheus khác thu thập/lưu**, thay vì trực tiếp scrape lại toàn bộ exporters.

### Mục tiêu của bài

Bài thuộc chương **Federation**, chủ đề **“Federation là gì và kiểu dữ liệu được lấy từ máy Prometheus nguồn”**, nằm trong module `OBSERVABILITY_METRICS_PROMETHEUS` — vận hành Prometheus từ thu thập time-series metrics, scrape, service discovery, relabeling, thiết kế nhãn, PromQL, recording/alerting rules đến TSDB, Grafana, hiệu năng và cardinality. `SPECIAL_NOTE` được prime cung cấp rỗng nên bài không giả định thêm ràng buộc.

Sau bài, bạn sẽ:

1. Diễn giải Federation bằng mô hình **source → `/federate` → downstream scraper**.
2. Phân biệt kiểu dữ liệu được lấy: **giá trị mẫu hiện tại của instant-vector-selected time series**, không phải lịch sử TSDB hoặc kết quả PromQL aggregate tùy ý.
3. Phân biệt gauge, counter, classic histogram, summary, recording-rule samples và native histogram trong đường Federation.
4. Viết `match[]` đúng cú pháp instant vector selector và hiểu **union** khi có nhiều matchers.
5. Cấu hình `metrics_path: /federate`, `params.match[]`, `honor_labels: true` và các labels cần thiết.
6. Giải thích external labels, xung đột `job`/`instance`, `exported_job` và `exported_instance`.
7. Hiểu `honor_timestamps`, sample timestamps và khác biệt giữa tốc độ scrape source/downstream.
8. Chọn hierarchical federation hoặc cross-service federation phù hợp.
9. Thiết kế recording rules upstream để giảm cardinality và băng thông federate.
10. Chứng minh bằng lab hai Prometheus ở localhost và truy vấn `up` ở hai tầng.
11. Theo dõi `up`, scrape duration, sample count, series duplication, staleness và mạng.
12. Nhận diện giới hạn bảo mật, native histogram protobuf và các sai lầm kiến trúc phổ biến.

## 2. Sơ đồ: Federation không phải exporter, cũng không phải database replication

```mermaid
flowchart LR
    E1["Exporter /metrics<br/>node, app, kube-state-metrics"] -->|"scrape"| P1["Prometheus nguồn A<br/>TSDB + recording rules"]
    E2["Exporter /metrics<br/>service B"] -->|"scrape"| P2["Prometheus nguồn B<br/>TSDB + recording rules"]
    P1 -->|"/federate?match[]=..."| G["Prometheus tổng hợp<br/>scrape + TSDB"]
    P2 -->|"/federate?match[]=..."| G
    G -->|"PromQL /api/v1/query"| GR["Grafana"]
```

**Vai trò phân biệt rõ:**

| Thành phần | Làm gì? | Không tự làm gì? |
| --- | --- | --- |
| Exporter/ứng dụng | Expose metrics tại `/metrics` | Không biết Federation topology |
| Prometheus nguồn | Scrape exporters, đánh giá rules, lưu TSDB | Không tự gửi toàn bộ database sang tầng trên |
| Endpoint `/federate` | Expose current values của các series được chọn | Không phải `query_range` hoặc snapshot TSDB |
| Prometheus downstream | Scrape `/federate`, ingest samples, lưu vào TSDB riêng | Không tự truy cập toàn bộ quá khứ của nguồn |
| Grafana | Gửi PromQL tới datasource đã chọn | Không tự hiểu các `match[]` đang cấu hình |
| Remote storage (nếu có) | Nhận/đọc dữ liệu qua giao thức riêng | Không đồng nghĩa Federation |

### 2.1. Tại sao gọi là “scrape Prometheus khác”?

Đối với downstream, source Prometheus chỉ là một **target HTTP** đặc biệt có endpoint `/federate`. Downstream dùng cơ chế scrape định kỳ giống khi scrape exporter: target discovery, timeout, scrape interval, authentication/TLS, metric relabeling, TSDB ingestion và target health.

Nhưng nội dung endpoint khác `/metrics`:

- `/metrics` của Prometheus thường phát **metrics của chính tiến trình Prometheus**, ví dụ `prometheus_tsdb_head_series`.
- `/federate` phát **một tập series mà TSDB/querier của nguồn đang có**, ví dụ `http_requests_total{job="checkout",...}`.
- `/api/v1/query` đánh giá toàn biểu thức PromQL và trả JSON API result, **không** phải endpoint mà một `scrape_config` Federation thường dùng.

### 2.2. Federation vẫn là pull

Downstream khởi phát HTTP request theo `scrape_interval`. Source không tự động push data sang downstream khi có sample mới. Đây là điểm khác Remote Write, vốn đẩy samples từ WAL qua một pipeline sender.

### 2.3. TSDB downstream độc lập

Sau khi ingest, các federated samples trở thành time series của TSDB downstream. Downstream có retention, rules, query API và storage capacity của riêng nó.

Điều đó **không** có nghĩa:

- Source block files đã được copy byte-for-byte.
- WAL của source đã được replicate.
- Mọi mẫu lịch sử ở source có mặt ở downstream.
- Dữ liệu bị bỏ lỡ khi downstream ngừng hoạt động sẽ tự được đồng bộ bù sau khi khởi động lại.

Federation là **scraping các giá trị chọn lọc theo thời điểm**, không phải database backup.

## 3. /federate trả những dữ liệu gì?

Theo tài liệu chính thức Prometheus, endpoint `/federate` cho phép đọc **giá trị hiện tại của một tập time series được chọn**. Ít nhất một URL parameter `match[]` phải được chỉ định.

Ví dụ nguồn chứa những series:

```text
up{job="node",instance="node-a:9100"} 1
up{job="node",instance="node-b:9100"} 1
up{job="api",instance="api-1:8080"} 1
http_requests_total{job="api",instance="api-1:8080",code="200"} 18342
node_memory_MemAvailable_bytes{job="node",instance="node-a:9100"} 7340032000
```

Nếu downstream yêu cầu:

```text
/federate?match[]={job="node"}
```

thì nó được chọn từ **tập series có `job="node"`**, không phải những series của `job="api"`.

Kết quả trên wire có thể là dạng exposition như sau, nếu server/content negotiation chọn text:

```text
up{job="node",instance="node-a:9100"} 1 1796520000000
up{job="node",instance="node-b:9100"} 1 1796520000000
node_memory_MemAvailable_bytes{job="node",instance="node-a:9100"} 7340032000 1796520000000
```

**Đây là mẫu minh họa**, không phải kết quả đã chạy. Các timestamps millisecond và giá trị là ví dụ. Response thực có thể chứa HELP/TYPE metadata và encoding Protobuf tùy phiên bản/protocol negotiation.

### 3.1. Một sample “hiện tại” nghĩa là gì?

Prometheus truy vấn các series ở thời điểm hiện tại theo semantics instant vector: lấy sample gần nhất đủ điều kiện trong lookback/staleness logic, chứ **không** lấy tất cả samples của series từ lúc bắt đầu ingest.

Ví dụ source có 1.000 samples cho `http_requests_total` trong hơn 4 giờ. Một lần gọi `/federate` thông thường cung cấp **giá trị hiện tại phù hợp** của series đó, không stream 1.000 samples lịch sử.

Trong điều kiện bình thường với 1.000 series match, một lần Federation scrape lấy xấp xỉ một điểm giá trị hiện hành cho từng series được chọn (và metadata/encoding liên quan), **không** phải toàn bộ quá khứ của 1.000 series.

### 3.2. Nếu metric từng tồn tại nhưng không còn hiện diện?

Nếu series đã trở nên stale hoặc không có sample đủ gần theo instant-vector semantics, nó có thể **không xuất hiện trong `/federate`** dù TSDB source vẫn giữ các samples lịch sử.

Không nên dùng `/federate` để truy vấn “tất cả series từng có trong 30 ngày” hoặc “mọi metric của service đã xóa từ hôm qua”.

### 3.3. Nếu đích cần data cũ từ hôm qua?

Dùng PromQL/HTTP Query API với mốc thời gian lịch sử hoặc một giải pháp remote storage/query phù hợp; không yêu cầu `/federate` “trả lại hôm qua” bằng một `match[]`.

Để duy trì lịch sử trên downstream, nó phải **scrape định kỳ từ trước** và lưu những samples nhận được. Lịch sử downstream hình thành từ các lần scrape của downstream, không được backfill toàn bộ từ TSDB source khi mới bật Federation.

### 3.4. Endpoint không nhận tùy ý biểu thức PromQL

Đúng:

```promql
up
{job="api"}
http_requests_total{service="checkout"}
{__name__=~"job:.*"}
```

Sai khi đặt vào `match[]` với kỳ vọng endpoint tính trước:

```promql
sum(rate(http_requests_total[5m]))
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
avg_over_time(node_cpu_seconds_total[1h])
```

Những biểu thức thứ hai là phép tính PromQL, **không phải instant vector selectors** hợp lệ cho tham số `match[]` của Federation.

## 4. match[]: chọn các series, không tính toàn PromQL

### 4.1. Một matcher

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]={job="prometheus-source-lab"}'
```

`curl -G --data-urlencode` giúp URL-encode dấu ngoặc nhọn, dấu ngoặc kép, khoảng trắng và ký tự regex đúng cách.

### 4.2. Selector theo tên metric

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]=up'
```

Một `match[]=up` chọn các series có metric name `up` tại thời điểm xét.

### 4.3. Selector theo regex tên metric

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]={__name__=~"job:.*"}'
```

Cách này thường phù hợp khi recording rules sử dụng quy ước tên như `job:http_requests:rate5m`. Regex phải được kiểm tra theo metric names thực, tránh vô tình chọn nhiều series hơn dự tính.

### 4.4. Nhiều match[] là phép hợp (union)

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]={job="prometheus-source-lab"}' \
  --data-urlencode 'match[]={__name__=~"job:.*"}'
```

Kết quả là **hợp** của hai tập series match, không phải giao (intersection). Một series match cả hai bộ lọc được chọn như một series, không cần cố tình ghi hai lần.

Nếu muốn **giao** các điều kiện, hãy viết **một selector gồm nhiều label matchers**:

```promql
http_requests_total{job="api",environment="production"}
```

### 4.5. Điều kiện matcher không được quá rộng

Những selector rỗng/không thực sự ràng buộc metric có thể bị PromQL validator từ chối, hoặc nếu hợp lệ theo một biến thể có thể chọn hàng trăm nghìn series. Hãy dùng metric name hay một nhãn đủ hẹp.

Ví dụ quá rộng:

```yaml
params:
  'match[]':
    - '{__name__=~".*"}'
```

Dù một selector có thể hợp lệ theo ngữ nghĩa matcher, nó dễ làm Federation scrape khổng lồ. Thậm chí các label matchers khớp chuỗi rỗng trong selector không có matcher hữu hạn có thể bị PromQL parser từ chối. Tốt nhất chọn **những series cần thiết** thay vì mọi metrics.

### 4.6. match[] không phải regex tự do

`match[]` nhận một **PromQL instant vector selector**; không chỉ nhận `"http_*"` như shell glob. Cú pháp đúng để lọc tên metric là:

```promql
{__name__=~"http_.*"}
```

nhưng một glob shell thông thường:

```text
http_*
```

không phải bộ lọc tương đương.

## 5. Cấu hình federation ở downstream Prometheus

Một cấu hình gần với tài liệu chính thức:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: federation-summary
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{job="api"}'
        - '{__name__=~"job:.*"}'
    static_configs:
      - targets:
          - 'prom-east.internal:9090'
          - 'prom-west.internal:9090'
```

**Quan trọng:** `prom-east.internal` và `prom-west.internal` là ví dụ DNS, không phải targets có thể truy cập tự động. Production cần DNS, TLS/auth và network route phù hợp.

### 5.1. Ý nghĩa các trường

| Trường | Tác dụng | Cần nhớ |
| --- | --- | --- |
| `job_name` | Đặt tên scrape job của downstream | Không tự thay thế `job` nguồn nếu `honor_labels:true` |
| `metrics_path` | Sử dụng `/federate` thay vì mặc định `/metrics` | Bắt buộc cho Federation |
| `params['match[]']` | Các selectors từ nguồn | Ít nhất một selector, nhiều selectors là union |
| `honor_labels: true` | Giữ labels do nguồn trả khi trùng nhãn scrape | Quy tắc chính thức được khuyến nghị |
| `scrape_interval` | Tần suất downstream gọi source | Ảnh hưởng số mẫu/s và delay |
| `scrape_timeout` | Giới hạn thời gian scrape | Không lớn hơn scrape interval |
| `static_configs.targets` | Danh sách máy Prometheus nguồn | Có thể thay bằng SD phù hợp |
| `scheme`/`tls_config` | HTTPS và certificate verification | Bảo vệ mạng nội bộ và public |
| `basic_auth`/`authorization` | Credential cho endpoint source | Không để token inline trong Git |
| `honor_timestamps` | Có dùng timestamp do source expose hay không | Mặc định true; cần hiểu duplicate/staleness |

### 5.2. Vì sao `honor_labels: true` quan trọng?

Nguồn đã lưu các labels như:

```text
up{job="api",instance="api-1:8080"} 1
```

Downstream scrape source tại target `prom-east.internal:9090`. Nếu không honor labels, downstream có thể gắn `job="federation-summary"` và `instance="prom-east.internal:9090"` lên sample, đổi ý nghĩa của series.

Federation được dùng để giữ ngữ cảnh **job và instance gốc**. Vì vậy tài liệu Prometheus chỉ rõ nên bật `honor_labels: true`.

### 5.3. Kiểm tra cấu hình đúng phiên bản

```bash
promtool check config ./prometheus.yml
```

Lệnh xác minh cú pháp/schema, nhưng **không** bảo đảm DNS/authorization kết nối được, các `match[]` có series match thực hoặc cardinality nằm trong budget.

### 5.4. Reload khi đã được cho phép

Prometheus hỗ trợ reload bằng SIGHUP hoặc HTTP POST `/-/reload` khi đã bật flag lifecycle. Không bật endpoint reload công khai chỉ để tiện vận hành. Trong lab, có thể restart server có kiểm soát thay vì dùng API không bảo vệ.

## 6. Các kiểu metric có thể đi qua Federation

Đề bài hỏi trực tiếp **“kiểu dữ liệu được lấy từ máy Prometheus nguồn”**. Cần phân biệt hai nghĩa của “kiểu”:

1. **Cấp truy vấn:** Federation lấy **instant-vector-selected series**, mỗi series được đại diện bởi giá trị hiện tại, không phải range vector/chuỗi lịch sử đầy đủ.
2. **Cấp mẫu:** series được chọn có thể mang **float samples** (của counter, gauge, classic histogram components, summary quantiles, recording rules) hoặc **native histogram samples** nếu server và scrape protocol hỗ trợ.

| Nguồn có gì? | Federation có thể expose gì? | Điều không được tự suy ra |
| --- | --- | --- |
| Gauge | Giá trị float hiện tại | Không có chuỗi biến động đầy đủ trước đó |
| Counter | Giá trị counter lũy kế hiện tại | Không phải rate/increase đã tính |
| Classic histogram | Nhiều series `_bucket`, `_sum`, `_count` tại thời điểm hiện tại | Không phải p95 sẵn hoặc một sample phân phối đơn lẻ |
| Summary | Các `quantile` gauge series cùng `_sum`/`_count` | Không thể tổng hợp quantiles giữa instances một cách đúng chỉ bằng `avg` |
| Recording rule | Giá trị float/histogram của series rule đã được đánh giá trước đó | Không gửi biểu thức rule hoặc tự tính lại lịch sử |
| Native histogram | Histogram sample nếu scrape downstream hỗ trợ Protobuf/native histogram | Text exposition không bảo đảm giữ native type |
| `up`/scrape health | Giá trị instant của series do source Prometheus tạo | `up` của downstream federation job là một series khác |
| Alerting state metric | Có thể được chọn nếu metric tồn tại và filter cho phép | Không tự khôi phục Alertmanager silences/notifications |
| Exemplars | Không nên giả định toàn bộ exemplar store được federate | Không phải đường truyền traces/exemplars đầy đủ |

### 6.1. Counter

Ví dụ nguồn:

```text
http_requests_total{service="checkout",code="200"} 912433
```

Downstream nhận giá trị count tại những thời điểm federation scrape. Nó có thể tính:

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

**Nhưng** độ chính xác của `rate` trên downstream phụ thuộc sampling interval mới, những gaps, counter resets, timestamp handling và số samples. Nó không thể phục hồi các spike/ngắt quãng ngắn mà downstream đã bỏ lỡ giữa hai lần Federation scrape.

### 6.2. Gauge

Ví dụ:

```text
node_memory_MemAvailable_bytes{instance="node-a:9100"} 7152144384
```

Downstream lấy mẫu hiện tại mỗi 30 giây, rồi có thể vẽ gauge theo thời gian từ những lần scrape của chính downstream. Nếu cần chi tiết 5 giây lịch sử trước khi bật Federation, upstream TSDB có thể có nhưng downstream **không** có từ việc scrape hiện tại.

### 6.3. Classic histogram

Nguồn có:

```text
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 1400
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 1900
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 2000
http_request_duration_seconds_sum{service="checkout"} 451.7
http_request_duration_seconds_count{service="checkout"} 2000
```

Mỗi dòng classic histogram component là một **time series float riêng**. Để Federate đầy đủ classic histogram, chọn metric names `_bucket`, `_sum`, `_count`, đủ labels và `le`, hoặc một selector có tên metric regex hợp lệ.

Một downstream có thể tính `histogram_quantile` bằng các bucket counter series đã federate, nhưng phải bảo đảm toàn bộ bucket series phù hợp đã được nhận.

### 6.4. Summary

Nguồn:

```text
rpc_duration_seconds{service="checkout",quantile="0.5"} 0.04
rpc_duration_seconds{service="checkout",quantile="0.99"} 0.32
rpc_duration_seconds_sum{service="checkout"} 25.7
rpc_duration_seconds_count{service="checkout"} 240
```

Các quantile samples là các gauge values đã ước lượng trên nguồn. **Không** được tính `avg` các p99 của nhiều instances rồi coi đó là p99 tổng. Muốn aggregate latency trên nhiều instances, ưu tiên histogram phù hợp và chọn đúng buckets hoặc ghi sẵn aggregate metric từ upstream recording rule.

### 6.5. Recording rules

Giả sử nguồn tạo:

```yaml
groups:
  - name: service-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

Nguồn có series `job:http_requests:rate5m` tại mỗi lần rule được evaluate. Federation chọn:

```promql
{__name__=~"job:.*"}
```

Downstream lấy **giá trị đã được recording rule upstream ghi vào TSDB**. Đây là cách hierarchical federation thường được thiết kế để giảm chi phí so với federate toàn bộ request counters.

Lưu ý `job:http_requests:rate5m` là metric name theo quy ước Prometheus recording rules, dấu `:` hợp lệ ở tên metric truyền thống; không phải một phép tính động ngay tại `/federate`.

### 6.6. Native histogram

Prometheus có native histogram như sample type riêng. Tài liệu Federation hiện hành nêu: để scrape native histograms qua Federation, **downstream cần `scrape_native_histograms: true`**, đồng thời sử dụng **Protobuf scrape format**. Nếu scrape qua classic text không hỗ trợ native histogram, có thể bỏ native phần và chỉ thấy classic components nếu nguồn có expose.

Khi cùng metric name tồn tại nhiều sample types (float, counter histogram hoặc gauge histogram), payload federation Protobuf có thể chứa nhiều metric families cùng tên nhưng khác type; điều này không hoàn toàn tuân theo quy tắc Protobuf exposition, tuy nhiên Prometheus có cơ chế ingest chúng. Cần thử trên chính version được vận hành.

Không mặc định bật một feature flag cũ để đạt hỗ trợ native histogram; Prometheus mới chuyển sang các cấu hình scrape/negotiation phù hợp và hành vi theo phiên bản khác nhau.

## 7. Giá trị sample hiện tại, timestamp và “không có lịch sử đầy đủ”

### 7.1. Ví dụ một nguồn có 6 samples

Nguồn đã scrape `http_requests_total`:

| Thời gian | Sample counter |
| --- | ---: |
| 10:00:00 | 100 |
| 10:00:15 | 140 |
| 10:00:30 | 200 |
| 10:00:45 | 270 |
| 10:01:00 | 310 |
| 10:01:15 | 380 |

Downstream lần đầu gọi `/federate` vào 10:01:20. Nó có thể nhận sample hiện tại của series có value gần **380** cùng timestamp từ nguồn tùy exposition/protocol, **không nhận lại danh sách sáu samples** này.

Nếu downstream scrape mỗi phút, nó có thể thu rất ít mẫu hơn số samples upstream, ảnh hưởng cách dùng `rate` hoặc quan sát spikes.

### 7.2. Timestamps nguồn thường được expose

Trong Federation, source thường expose sample kèm timestamp gốc của TSDB. `honor_timestamps` trong downstream scrape config quyết định có giữ timestamp do endpoint cung cấp hay đóng dấu thời điểm scrape downstream.

```yaml
scrape_configs:
  - job_name: federate
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      'match[]':
        - 'up{job="api"}'
    static_configs:
      - targets: ["prom-east.internal:9090"]
```

`honor_timestamps: true` là default trong Prometheus, nhưng hiển thị rõ giúp người học hiểu lựa chọn. Với nguồn scrape 30 giây và downstream scrape 15 giây, có thể thấy **cùng source sample timestamp ở hai lần downstream scrape**. Mẫu trùng timestamp/value không tạo thêm điểm thời gian hữu ích; nếu các samples trùng timestamp mang giá trị khác hoặc nhiều nguồn ghi cùng series, có thể gây ingest duplicate/out-of-order errors.

### 7.3. Nếu honor_timestamps=false thì sao?

```yaml
honor_timestamps: false
```

Downstream bỏ timestamps nguồn và sử dụng thời gian scrape của mình. Điều này có thể giúp giảm vấn đề duplicate timestamps trong một số kịch bản nhưng làm thay đổi **ngữ nghĩa thời điểm**: sample cũ từ nguồn có thể bị gắn thời gian mới, khiến người đọc tưởng dữ liệu mới hơn thực tế. Không đổi sang false chỉ để che lỗi timestamp mà chưa hiểu tính đúng đắn.

### 7.4. Staleness

Federation chọn current values ở một thời điểm. Nếu exporter source ngừng, Prometheus source có thể đánh dấu stale; series không còn trong instant selection nên downstream scrape có thể không thấy chúng. Downstream có quy tắc staleness của chính nó khi target hoặc series biến mất.

Một ô Grafana No data không luôn là lỗi mạng Federation; có thể metric không còn trong current instant vector, bị thiếu sample theo lookback hoặc bị lọc bởi `match[]`/`metric_relabel_configs`.

## 8. Federation khác Remote Write, Remote Read và PromQL query API

| Đặc điểm | Federation | Remote Write | Remote Read | Query HTTP API |
| --- | --- | --- | --- | --- |
| Hướng | Downstream **pull** từ source Prometheus | Sender **push** từ WAL/queues | Querying Prometheus **pull raw series/chunks** | Client gửi **expression** |
| Endpoint thường gặp | `GET /federate` với `match[]` | `POST /api/v1/write` | `POST /api/v1/read` | `GET/POST /api/v1/query(_range)` |
| Dữ liệu qua mạng | Current values của selected time series | Dòng samples mới, batches | Raw samples/chunks cho time bounds | PromQL result vector/matrix/scalar |
| Lịch sử | Downstream xây từ các lần scrape | Có thể lưu dài hạn ở receiver | Có thể fetch historical raw data | Backend/query engine tính theo thời gian yêu cầu |
| Tính PromQL ở đâu? | Source có thể tính recording rules *trước*, downstream query engine dùng samples đã ingest | Sender không gửi expression | Querying Prometheus tính expression | Server được gọi tính expression |
| Công dụng | Aggregate/cross-service view, chọn lọc metrics | Streaming tới remote storage | Query historical datasets | Dashboard/API queries |
| Phụ thuộc | `match[]`, scrape interval, labels | WAL/queue, receiver protocol | Remote read protocol | Backend query API |
| Backup TSDB? | Không | Không tự bảo đảm | Không | Không |

### 8.1. Một câu tóm tắt dễ nhớ

- **Federation:** “Mỗi 30 giây, xin **giá trị mới nhất** của những series tôi quan tâm”.
- **Remote Write:** “Đẩy các samples đã ingest vào một hệ thống nhận ở xa”.
- **Remote Read:** “Cần samples/chunks trong khoảng thời gian này để query engine của tôi tính”.
- **Query API:** “Hãy tính nguyên biểu thức PromQL này và trả kết quả”.

### 8.2. Federation không phải `query_range`

Một người có thể muốn data 15 ngày bằng cách thêm tham số `start`/`end` vào `/federate`. Đó **không phải giao diện Federation tiêu chuẩn**. Nếu cần truy vấn lịch sử, dùng `/api/v1/query_range` hoặc remote-read backend thích hợp theo kiến trúc.

### 8.3. Không coi Federation là HA dedup

Hai nguồn Prometheus cùng scrape một exporter có thể sinh hai bộ samples tương tự. Federation không tự suy biết hai nguồn là replicas để deduplicate các time series trước hoặc sau ingest. Cần external labels/HA query layer/thiết kế topology rõ ràng.

## 9. Hai kiểu Federation được Prometheus tài liệu hóa

### 9.1. Hierarchical Federation — tầng dưới giữ chi tiết, tầng trên giữ tổng hợp

```mermaid
flowchart TD
    E["Exporters hàng nghìn nodes"] --> A["Prometheus DC-A<br/>raw metrics + rules"]
    F["Exporters hàng nghìn nodes"] --> B["Prometheus DC-B<br/>raw metrics + rules"]
    G["Exporters hàng nghìn nodes"] --> C["Prometheus DC-C<br/>raw metrics + rules"]
    A -->|"recording series"| TOP["Prometheus global<br/>summary metrics"]
    B -->|"recording series"| TOP
    C -->|"recording series"| TOP
    TOP --> DASH["Grafana global / SLO overview"]
```

Nguồn ở mỗi data center giữ raw series chi tiết và local alerts. Các recording rules nguồn tạo `job:requests:rate5m`, `job:errors:rate5m` hoặc `service:cpu_usage:rate5m`. Tầng global chỉ federate những series tổng hợp.

**Lợi ích:** global TSDB có ít series hơn, giảm băng thông và cardinality, dashboard toàn công ty đơn giản hơn. Khi phải drill down tới một pod/instance, người vận hành query Prometheus local tương ứng thay vì cố sao chép mọi sample vào global.

### 9.2. Cross-service Federation — lấy vài metrics hữu ích từ hệ thống khác

Một Prometheus của service `checkout` đã có request/latency metrics, còn Prometheus hạ tầng có CPU/memory metrics của nodes chạy service đó.

Downstream service Prometheus có thể federate phần CPU/memory chọn lọc từ cluster Prometheus để so request latency với resource pressure tại cùng một query endpoint.

Ví dụ:

```yaml
scrape_configs:
  - job_name: cross-service-resource
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'node_memory_MemAvailable_bytes{cluster="prod-east"}'
        - 'node_cpu_seconds_total{cluster="prod-east",mode="idle"}'
    static_configs:
      - targets: ["cluster-prom.internal:9090"]
```

Điều kiện: **nguồn thực sự có label `cluster`** trên series tại Federation endpoint; nếu label chỉ nằm trong external labels, endpoint có thể bổ sung theo rules giao tiếp ngoài. Kiểm tra response thực và semantics trước khi triển khai.

### 9.3. Trường hợp nào phù hợp?

| Tiêu chí | Hierarchical | Cross-service |
| --- | --- | --- |
| Mục tiêu | View tổng nhiều clusters/DCs | Kết hợp metrics hạ tầng và ứng dụng |
| Quy mô | Nhiều sources | Thường vài sources có liên hệ |
| Series nên chọn | Recording rules/SLIs đã tổng hợp | Một tập metrics hẹp theo service/cluster |
| Query chủ yếu | Global dashboard, business/service SLO | Troubleshooting phối hợp |
| Nguy cơ | Cardinality global và mất chi tiết | Labels không tương thích giữa domains |
| Thiết kế quan trọng | Phân tầng rõ, tránh duplicate | Scope cụ thể, quyền truy cập |

## 10. Federation có tự tính aggregation không?

**Không.** `/federate` chọn những time series đã có và trả current values, không tự biến `http_requests_total{instance=...}` thành `sum by(job)`.

Muốn federate aggregate series, cần tạo bằng **recording rules trên Prometheus nguồn**:

```yaml
groups:
  - name: federation-global-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
```

Sau đó downstream chọn:

```yaml
params:
  'match[]':
    - '{__name__=~"service:http_.*:rate5m"}'
```

### 10.1. Vì sao đặt recording rules tại nguồn?

Giả sử nguồn có 200.000 time series HTTP counters từ nhiều instances/routes/status. Nếu global chỉ cần **100 service-level SLIs**, tổng số series federate có thể giảm mạnh.

Nguồn làm compute dựa trên dữ liệu raw đầy đủ và giữ chi tiết local, downstream chỉ nhận output đã được ghi lại. Không cần chuyển mọi counter raw tới global mỗi lần scrape.

### 10.2. Không được tính rate của rate bừa bãi

Recording series `service:http_requests:rate5m` đã có đơn vị requests/giây. Downstream không dùng:

```promql
rate(service:http_requests:rate5m[5m])
```

rồi gọi đó là requests/giây — đây là “rate của tốc độ”, đổi ý nghĩa đơn vị. Để lấy tổng RPS:

```promql
sum(service:http_requests:rate5m)
```

Nếu series đã có label `cluster` và `service` đúng, sum theo scope phù hợp.

### 10.3. Cần giữ những labels nào?

Với global view, giữ `cluster`, `service`, `environment` và có thể `region`; thường không giữ `pod_uid`, `request_id`, raw URL hoặc labels có cardinality cao. Đừng giữ `instance` nếu mục tiêu là chỉ service-level SLIs, nhưng nếu cần drilldown theo instance, để series đó tại nguồn/local query.

### 10.4. Không double-aggregate percentiles

Không lấy average của p95 các pods để thành p95 toàn service. Với histogram, tính quantile ở tầng cần đủ bucket distributions, hoặc chọn recording rule giá trị p95 được tính từ các raw buckets của cùng service **ở nguồn** (kèm giới hạn scope). Tùy nhu cầu cross-cluster p95, có thể cần giữ aggregated bucket rates thay vì chỉ numeric p95.

## 11. honor_labels: giữ job và instance từ nguồn

Tài liệu Prometheus coi `honor_labels: true` là cấu hình quan trọng khi scrape Federation vì nguồn đã có labels đầy đủ của target gốc.

Nguồn expose:

```text
up{job="api",instance="api-1:8080",cluster="prod-east"} 1
```

Downstream có:

```yaml
- job_name: federation-global
  metrics_path: /federate
  honor_labels: true
  static_configs:
    - targets: ["prom-east.internal:9090"]
  params:
    'match[]':
      - 'up{job="api"}'
```

Kết quả mong đợi giữ labels từ nguồn như `job="api"` và `instance="api-1:8080"`.

### 11.1. Nếu honor_labels=false (mặc định của scrape thông thường)

Các labels xung đột giữa sample từ nguồn và labels downstream tự gắn sẽ được đổi tên, ví dụ:

```text
up{
  job="federation-global",
  instance="prom-east.internal:9090",
  exported_job="api",
  exported_instance="api-1:8080",
  cluster="prod-east"
}
```

Đây là **minh họa behavior xung đột**, không phải lúc nào cũng đúng đủ mọi labels; Prometheus rename conflicting labels bằng tiền tố `exported_` theo quy tắc scrape config, rồi gắn labels phía server.

Hậu quả: query `up{job="api"}` ở downstream có thể rỗng, còn `up{job="federation-global"}` chỉ là những series đã bị đổi ngữ nghĩa.

### 11.2. honor_labels không thay đổi external_labels

`global.external_labels` của Prometheus là labels bổ sung trong **giao tiếp với external systems**, và chỉ thêm khi series chưa có label cùng tên; nó không tự ghi đè labels hiện hữu trong local TSDB. Prometheus docs chỉ rõ `honor_labels` không đổi quy tắc external labels ấy.

Nếu source có:

```yaml
global:
  external_labels:
    cluster: prod-east
    replica: prometheus-a
```

Endpoint Federation có thể bổ sung hai labels này vào series gửi ra khi series raw thiếu key tương ứng. Điều này rất hữu ích để phân biệt sources, nhưng phải thiết kế `replica`/dedup ở global view để tránh double count.

### 11.3. Không dùng honor_labels để giải quyết mọi xung đột

Nếu hai nguồn cùng expose **cùng metric name và labelset**, việc giữ tất cả labels không tự làm chúng khác nhau. Cần một label nguồn ổn định như `cluster`/`replica` hoặc chọn chỉ một nguồn có trách nhiệm cho series ấy.

## 12. target labels, external labels và nhãn định danh nguồn

### 12.1. Labels thường được nhìn thấy trong Federation

| Nhãn | Nguồn gốc khả dĩ | Cách sử dụng |
| --- | --- | --- |
| `job` | Scrape job nguồn | Phân loại exporter/service |
| `instance` | Target nguồn, thường `host:port` | Drill down đến instance |
| `cluster` | Metric label upstream hoặc external label | Phân biệt cluster/DC |
| `environment` | Upstream/SD/relabel/external | Prod/staging |
| `replica` | External label của HA Prometheus | Phân biệt nguồn gửi |
| `prometheus` | External label theo convention | Nhận dạng deployment |
| `exported_job` | Phát sinh khi honor_labels=false và xung đột | Dấu hiệu cấu hình có thể sai |

### 12.2. Nếu nguồn scrape nhiều clusters

Một `external_labels.cluster` duy nhất mô tả toàn bộ Prometheus server, **không** phù hợp khi cùng một source Prometheus thu thập metrics nhiều clusters. Khi đó cần labels tại từng target/series, có thể từ service discovery hoặc relabeling, để không gán sai `cluster` cho metrics.

### 12.3. Source và destination có cùng external label name

Nguồn đã expose `cluster="prod-east"`; đích có `global.external_labels.cluster="global"`. Khi downstream scrape, `honor_labels` điều khiển xung đột với **target labels**, không biến toàn bộ raw series thành `cluster=global`.

Nếu global Prometheus sau đó remote write hoặc federation ra hệ thống khác, own external labels của global chỉ được thêm khi series thiếu label tương ứng. Không nên dùng `cluster="global"` như cách ghi đè mọi cluster nguồn.

### 12.4. Nhãn động gây series churn

Không dùng:

```yaml
global:
  external_labels:
    backup_id: "run-2026-12-06-0315"
    request_id: "abc-123"
```

Các giá trị thay đổi theo request/backup/restart tạo series identity khác nhau ở downstream. Dùng labels ổn định cấp deployment; metadata động thuộc log/trace/backup manifest.

## 13. Kiểm soát timestamps: honor_timestamps và chu kỳ scrape hai tầng

Federation thường expose **sample timestamps nguồn**. Downstream mặc định `honor_timestamps: true`, nghĩa là nếu target expose timestamps, downstream cố gắng ingest theo timestamps đó.

### 13.1. Bảng mô phỏng

Nguồn scrape exporter mỗi 30 giây, downstream federation scrape mỗi 15 giây:

| Đồng hồ | Sample mới nhất ở nguồn | Federation response | Rủi ro ở downstream |
| --- | --- | --- | --- |
| 10:00:00 | value 100, timestamp 10:00:00 | 100 @ 10:00:00 | Mẫu đầu |
| 10:00:15 | chưa có scrape nguồn mới | 100 @ 10:00:00 | Cùng timestamp/value |
| 10:00:30 | value 125, timestamp 10:00:30 | 125 @ 10:00:30 | Mẫu mới |
| 10:00:45 | chưa có scrape nguồn mới | 125 @ 10:00:30 | Cùng timestamp/value |
| 10:01:00 | value 180, timestamp 10:01:00 | 180 @ 10:01:00 | Mẫu mới |

Trình ingest có thể bỏ qua một duplicate cùng timestamp/value, và lỗi nếu cùng timestamp lại có giá trị khác. Đừng suy ra tốc độ sample hữu ích tăng lên chỉ vì downstream scrape nhanh hơn nguồn.

### 13.2. Chọn interval hợp lý

Nếu nguồn scrape 15 giây, Federation của recording rules được evaluate 30 giây, downstream scrape 15 giây có thể đọc lại cùng một sample hai lần.

Lựa chọn thường phù hợp:

- Upstream recording group: 30 giây.
- Downstream scrape recording series: 30 hoặc 60 giây tùy SLO.
- Không đặt downstream interval quá nhanh chỉ để kỳ vọng nhiều hơn những sample thật ở source.
- Chấp nhận độ trễ tổng của: scrape nguồn + evaluation rule + scrape downstream + Grafana refresh.

### 13.3. Nếu nguồn quá chậm

Counter rate yêu cầu ít nhất hai samples trong cửa sổ. Nếu downstream chỉ nhận một sample mỗi 2 phút mà query dùng `rate(metric[1m])`, kết quả có thể rỗng. Dùng cửa sổ đủ lớn và làm việc với recording rules upstream nếu cần RPS nhanh/ổn định.

### 13.4. Không dùng false như cách sửa chung

`honor_timestamps: false` có thể gán timestamp của downstream scrape cho một sample dữ liệu nguồn cũ, tạo cảm giác data luôn fresh. Nó có thể phù hợp trong bài toán đặc biệt nhưng phải được xem xét theo semantics và dữ liệu thực, không là default của Federation tutorial.

### 13.5. Kiểm tra mất mẫu vì timestamp

Nếu Prometheus downstream log `out-of-order sample`, `duplicate sample for timestamp` hoặc target metrics tăng:

- Xem source có emit timestamp gốc không.
- Kiểm tra clock skew của máy nguồn/đích.
- Kiểm tra hai nguồn có đưa **cùng metric+labels** tới một TSDB không.
- Xem `honor_timestamps` có đúng như thiết kế.
- Xem sample data đã được re-labeled/merged gây collision chưa.
- Không xóa WAL hoặc data directory để “khắc phục” lỗi labeling.

## 14. Trường hợp thực tế: federate raw counters hay recording rules?

### 14.1. Hai phương án

**Phương án A: federate raw counters.**

Nguồn có:

```text
http_requests_total{cluster="prod-east",service="checkout",pod="checkout-1",code="200"}
http_requests_total{cluster="prod-east",service="checkout",pod="checkout-1",code="500"}
http_requests_total{cluster="prod-east",service="checkout",pod="checkout-2",code="200"}
...
```

Downstream lấy toàn bộ counters và tự tính rate/ratios.

**Phương án B: federate recording series.**

Nguồn tạo:

```promql
sum by(cluster,service) (
  rate(http_requests_total[5m])
)
```

và:

```promql
sum by(cluster,service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
```

để ghi ra `service:http_requests:rate5m` và `service:http_5xx:rate5m`. Downstream chỉ federate hai series groups.

### 14.2. Ưu/nhược

| Yếu tố | Raw counters | Recording series đã aggregate |
| --- | --- | --- |
| Chi tiết theo pod/code | Còn | Có thể không còn |
| Cardinality downstream | Cao nếu nhiều targets | Thấp hơn |
| Băng thông Federation | Cao | Thấp |
| Tính rate sau downstream scrape | Có, nhưng độ phân giải giảm | Đã tính upstream |
| Tốc độ query tổng quan | Có thể nặng | Thường nhẹ |
| Drill down khi có sự cố | Dùng ngay global nếu đã federate | Quay về Prometheus source |
| Thay đổi SLO definition | Có raw để tính lại các phép khác | Phụ thuộc series rule đã chọn |
| Triển khai phù hợp | Tập nhỏ/cross-service | Global/hierarchical |

### 14.3. Lưu ý về p95, bucket và histogram

Một numeric p95 được tính upstream theo service có thể phù hợp để hiển thị từng service, **nhưng không được lấy trung bình p95 từ nhiều clusters để tạo global p95**.

Muốn global p95 từ classic histograms, cần giữ thông tin buckets đã được aggregate đúng level, thường là các recording series như rate của histogram buckets theo `cluster,service,le`. Sau đó có thể cộng bucket rates qua clusters và tính `histogram_quantile`, miễn giữ đúng `le` và không làm sai semantics.

### 14.4. Tổng hợp counter rate đúng thứ tự

Đúng với counter có reset:

```promql
sum by(service) (
  rate(http_requests_total[5m])
)
```

Không nên aggregate raw counter trước rồi lấy rate:

```promql
rate(
  sum by(service) (http_requests_total)[5m]
)
```

Ví dụ trên còn sai kiểu cú pháp PromQL nếu không dùng subquery; ngay cả khi viết thành subquery hợp lệ, aggregate trước khi xử lý counter reset có thể làm mất thông tin reset của từng instance. **Rate trước, sum sau**.

## 15. Native histograms và Protobuf trong Federation

Tài liệu Prometheus Federation hiện hành ghi:

> Downstream muốn scrape native histograms qua Federation cần bật `scrape_native_histograms: true`, qua đó dùng Protobuf exposition.

Một cấu hình ví dụ (chỉ sử dụng khi source thực có native histograms):

```yaml
scrape_configs:
  - job_name: federate-native-hist
    metrics_path: /federate
    honor_labels: true
    scrape_native_histograms: true
    params:
      'match[]':
        - 'http_request_duration_seconds{service="checkout"}'
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

### 15.1. Vì sao cần Protobuf?

Native histogram chứa thông tin phân phối/buckets ở cấu trúc sample riêng. Classic Prometheus text exposition không biểu diễn native histogram theo cách native, trong khi Protobuf exposition hỗ trợ truyền các trường histogram. Cần chọn protocol phù hợp để **không âm thầm bỏ native part**.

### 15.2. Có cần ghi scrape_protocols?

Khi `scrape_native_histograms: true` và chưa tự override, Prometheus hiện hành ưu tiên `PrometheusProto`. Trong các hệ thống có cấu hình negotiation custom, bảo đảm `PrometheusProto` thực sự nằm trong danh sách được đàm phán và source hỗ trợ. Không ép text-only rồi mong native histogram đi qua nguyên vẹn.

### 15.3. Mixed float/histogram cùng metric name

Nguồn có thể chứa float samples và native histogram samples dưới cùng một metric name (ví dụ khi migrate instrumentation). Federation Protobuf có thể xuất nhiều metric families cùng tên nhưng type khác nhau; Prometheus nhận được theo implementation đặc thù dù cách trình bày đó không tuân chặt quy tắc exposition chuẩn.

Hãy thử với source/destination version thực, kiểm tra ingest warnings, bucket/schema và các PromQL queries phù hợp sau Federation.

### 15.4. Native histogram không giống classic histogram

| Kiểu | Mẫu ở source | Dữ liệu downstream cần |
| --- | --- | --- |
| Classic | Các float series `_bucket`, `_sum`, `_count` | Chọn đủ các tên/labels cần thiết |
| Native | Một native histogram sample trên một time series | Native sample support, Protobuf |
| NHCB (native histogram with custom buckets) | Histogram native custom-bucket | Federation có thể render thành classic float histograms trong những trường hợp theo spec |
| Summary | Float `quantile` + `_sum`/`_count` | Không tổng hợp quantiles như bucket distributions |

Đừng tự khẳng định native histograms luôn giảm cardinality của mọi pipeline, vì cách chuyển đổi classic/native trong scrape, dual exposition và backend handling có thể tạo khác biệt đáng kể.

### 15.5. Cách xác minh

1. Nguồn đang ingest native histogram thật không?
2. `/federate` có expose Protobuf native response cho selector đó không?
3. Downstream có `scrape_native_histograms: true` trên Federation job không?
4. Binary/config version có hỗ trợ field và scrape protocol không?
5. Source/dest có cùng naming conventions và sample types phù hợp không?
6. Query `histogram_count`, `histogram_sum` hoặc `histogram_quantile` tương ứng có hoạt động và số liệu hợp lý không?

## 16. Bảo mật endpoint /federate và giới hạn phạm vi dữ liệu

`/federate` đọc dữ liệu TSDB nguồn. Dù nó không là Admin API, nó có thể làm lộ:

- Topology của services/instances.
- Labels chứa tên host, namespace, IP, cluster và environment.
- Số liệu hoạt động, capacity và load.
- Những nhãn vô tình chứa dữ liệu nhạy cảm.
- Recording metrics về dịch vụ hoặc business KPIs.
- Internal deployment metadata.

Một người có quyền truy cập endpoint có thể tự gửi các selector `match[]` khác nhau; **chỉ có matcher mà downstream hợp lệ sử dụng không phải là policy bảo mật của server**.

### 16.1. Chính sách tối thiểu

- Không expose `/federate` ra Internet công khai.
- Chỉ cho phép những IP/service accounts cần thiết truy cập.
- Dùng TLS xác minh certificate và authentication ở Prometheus web config/reverse proxy.
- Phân quyền theo namespace/tenant nếu có, bằng gateway/backend policy thật.
- Hạn chế rate, request size/response size và egress network.
- Review metric/labels không được phép rời nguồn.
- Không nhúng tokens vào YAML có thể commit Git.
- Giám sát request volume, scrape failures và source CPU/RAM tăng bất thường.

### 16.2. Ví dụ downstream HTTPS Basic Auth

```yaml
scrape_configs:
  - job_name: secure-federation
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    basic_auth:
      username: federation-reader
      password_file: /etc/prometheus/secrets/federation-password
    tls_config:
      ca_file: /etc/prometheus/pki/internal-ca.pem
      server_name: prom-source.internal
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

**Giả định:** nguồn/gateway đã được cấu hình HTTPS và BasicAuth tương thích, CA và server SAN hợp lệ, user có quyền đọc. Cấu hình này không tự kích hoạt TLS/auth ở source; đó là cấu hình riêng của server/gateway.

### 16.3. Bearer token

```yaml
scrape_configs:
  - job_name: secure-federation-token
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'up{job="api"}'
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federation-read-token
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

Token phải có quyền **đọc đúng nguồn/scope**, không dùng token admin có khả năng xóa dữ liệu. Không cấu hình nhiều HTTP auth methods loại trừ nhau cho cùng một job.

### 16.4. Tuyệt đối không dùng query parameters chứa secret

`params.match[]` là selectors và có thể bị ghi vào access logs; không chứa token/password/PII. Nếu metric label đã chứa PII, phương án tốt nhất là **sửa instrumentation và loại dữ liệu nhạy cảm tại nguồn**; đừng xem Federation filter như một công cụ redaction tuyệt đối.

## 17. Lab có kiểm soát: hai Prometheus trên localhost

Mục tiêu lab: dùng hai instances Prometheus, một nguồn tự scrape metrics, một đích scrape `/federate`. Người học chứng minh bằng các queries: nguồn có `up` gốc; đích có cả **upstream metric `up` đã federate** và **target-health `up` riêng của Federation job**.

Tất cả các lệnh là **hướng dẫn chạy trong lab Linux/WSL**, không phải thao tác Worker đang thực hiện. Không dùng production data directory hoặc cổng public.

### 17.1. Sơ đồ

```mermaid
flowchart TD
    A["Prometheus source A<br/>127.0.0.1:19090"] -->|"scrape chính mình /metrics"| ATS["TSDB A: up + self metrics"]
    B["Prometheus downstream B<br/>127.0.0.1:19091"] -->|"GET /federate?match[]=..."| A
    A -->|"current series values"| B
    B --> BTS["TSDB B: federated metrics<br/>+ scrape-health riêng"]
    CURL["curl/Grafana"] -->|"PromQL HTTP API"| B
```

### 17.2. Điều kiện lab

- Có binary `prometheus` và `promtool` tương thích.
- Có `curl`; `jq` tùy chọn.
- Cổng `127.0.0.1:19090` và `127.0.0.1:19091` chưa được dùng.
- Có quyền tạo folder riêng, dung lượng đủ cho hai TSDBs.
- Không sử dụng hệ thống production, không có remote write/alert routing thật.
- Cả hai instances chạy trên **cùng network namespace**; nếu container riêng, `127.0.0.1` không phải IP container còn lại, phải dùng DNS mạng container.

### 17.3. Chuẩn bị folder mới

```bash
LAB="/tmp/prometheus-federation-lab"

test ! -e "$LAB" || {
  echo "Lab path exists; choose a fresh path" >&2
  exit 1
}

mkdir -p "$LAB/source-data" "$LAB/downstream-data"
```

Không thêm `rm -rf` để xóa thư mục đang có: nếu đường dẫn đã được sử dụng, chọn đường dẫn mới.

### 17.4. Cấu hình Prometheus nguồn A

Tạo file `$LAB/source.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-east
    prometheus_replica: source-a

scrape_configs:
  - job_name: federation-source-self
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

Ý nghĩa:

- Source scrape chính `/metrics` của nó sau mỗi 15 giây.
- Tạo series `up{job="federation-source-self",instance="127.0.0.1:19090"}`.
- Thêm external labels khi giao tiếp ngoài, trong đó có `/federate` nếu raw series thiếu labels.
- Không có scrape targets thật/credentials hay alert receiver production.

### 17.5. Kiểm tra và khởi động nguồn

```bash
promtool check config "$LAB/source.yml"

prometheus \
  --config.file="$LAB/source.yml" \
  --storage.tsdb.path="$LAB/source-data" \
  --web.listen-address=127.0.0.1:19090
```

Chạy server ở terminal A. Nếu port đang bận, đổi port **và** sửa target cùng mọi URLs trong cấu hình đích.

### 17.6. Kiểm tra source đã có dữ liệu

Trong terminal khác:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="federation-source-self"}'
```

Sau vài lần scrape, query thường có sample `1`. Nếu `up=0`, source không scrape được chính nó; sửa target/port trước khi Federation.

### 17.7. Gọi /federate trực tiếp ở source

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=up{job="federation-source-self"}'
```

Bạn có thể thấy dữ liệu dạng exposition:

```text
up{cluster="lab-east",instance="127.0.0.1:19090",job="federation-source-self",prometheus_replica="source-a"} 1 1796520000000
```

Đây là **output minh họa**; timestamp thực khác. Dùng `curl -G --data-urlencode` thay vì tự đặt dấu ngoặc nhọn/nháy trong URL chưa encode.

### 17.8. Tạo cấu hình downstream B

File `$LAB/downstream.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: federate-source
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'up{job="federation-source-self"}'
        - 'prometheus_tsdb_head_series{job="federation-source-self"}'
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

Hai selectors được union: các `up` từ source self-scrape và gauge `prometheus_tsdb_head_series` (nếu source self metric tồn tại trong version đó). Chúng đã được ingest vào source TSDB trước khi source federation endpoint expose.

### 17.9. Kiểm tra và khởi động downstream

```bash
promtool check config "$LAB/downstream.yml"

prometheus \
  --config.file="$LAB/downstream.yml" \
  --storage.tsdb.path="$LAB/downstream-data" \
  --web.listen-address=127.0.0.1:19091
```

Chạy ở terminal B. **Không dùng cùng data directory cho hai Prometheus writers.** Chỉ bind loopback, không bật Admin API không cần thiết.

### 17.10. Kiểm tra chính Federation target

Downstream sẽ tạo series health riêng:

```promql
up{job="federate-source",instance="127.0.0.1:19090"}
```

Query:

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="federate-source"}'
```

Kỳ vọng `1` khi **scrape request `/federate` thành công**.

### 17.11. Kiểm tra series được lấy từ nguồn

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="federation-source-self",cluster="lab-east"}'
```

Kỳ vọng có sample của source self-scrape. Khác với `up{job="federate-source"}`, đây là **một series do nguồn sinh rồi downstream scrape về**.

### 17.12. Đối chiếu hai loại up

| PromQL trên downstream | Đo điều gì? |
| --- | --- |
| `up{job="federate-source"}` | Downstream có scrape source `/federate` thành công không? |
| `up{job="federation-source-self"}` | Source từng scrape chính nó thành công không? |
| `scrape_duration_seconds{job="federate-source"}` | Thời gian downstream scrape Federation endpoint |
| `scrape_samples_scraped{job="federate-source"}` | Số samples nhận từ Federation response |
| `scrape_samples_post_metric_relabeling{job="federate-source"}` | Số samples còn sau metric relabeling |

Nếu Federation scrape thành công nhưng source exporter `up=0`, downstream target `up=1` **không có nghĩa toàn bộ exporter source khỏe**. Hai cấp health phải được giám sát riêng.

### 17.13. Thử histogram/counter nếu source có

Source self-scrape expose nhiều self-metrics, trong đó có thể có counters như `prometheus_http_requests_total`. Nếu muốn federate, thêm selector (sau khi xác nhận metric name thực):

```yaml
params:
  'match[]':
    - 'up{job="federation-source-self"}'
    - 'prometheus_http_requests_total{job="federation-source-self"}'
```

Sau một số scrape, downstream có thể chạy `rate(prometheus_http_requests_total[5m])` nếu số samples/interval đủ và target phát metric. Không suy rằng metric phải có trong mọi version; kiểm tra source trước.

### 17.14. Dừng lab an toàn

Dừng từng server bằng terminal tương ứng. Không xóa `$LAB` trong khi server còn chạy. Nếu muốn dọn lab, kiểm tra chính xác path và không nhầm production TSDB; trong hướng dẫn không cung cấp lệnh xóa tự động.

## 18. Lab nâng cao: chứng minh union của hai match[]

Nguồn đang có:

```text
up{job="federation-source-self"}
prometheus_tsdb_head_series{job="federation-source-self"}
prometheus_http_requests_total{job="federation-source-self",handler="/api/v1/query"}
```

Gọi:

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=up{job="federation-source-self"}' \
  --data-urlencode 'match[]=prometheus_tsdb_head_series{job="federation-source-self"}'
```

Nhận hai tập series. Nếu đặt **cùng selector hai lần**:

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=up{job="federation-source-self"}' \
  --data-urlencode 'match[]=up{job="federation-source-self"}'
```

theo semantics union, một series đáp ứng cả hai matchers không cần trở thành hai identity độc lập. Tuy nhiên đối với ingestion thực, hãy kiểm tra số series nhận và logs nếu có warning; không tự dùng nhiều selectors trùng nhau như cách tăng lượng dữ liệu.

### 18.1. Kiểm tra matcher sai

Một request:

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=sum(rate(up[5m]))'
```

sẽ không là instant vector selector hợp lệ cho Federation. Đừng dùng nó để kết luận PromQL `sum(rate(...))` sai; đây chỉ là **sai loại biểu thức đối với `match[]`**.

### 18.2. Kiểm tra endpoint trống

```bash
curl -fsS 'http://127.0.0.1:19090/federate'
```

Thiếu tham số `match[]` không phải request thành công của Federation; docs yêu cầu **ít nhất một `match[]`**.

## 19. Lab nâng cao: honor_labels true/false

### 19.1. Baseline true

Với `honor_labels: true`, một source metric:

```text
up{job="federation-source-self",instance="127.0.0.1:19090"}
```

được giữ `job` và `instance` của source khi downstream ingest.

### 19.2. Đổi false trong môi trường thử nghiệm

```yaml
honor_labels: false
```

Sau khi validate/restart **server lab B**, query:

```promql
up{job="federate-source"}
```

sẽ có **target-health** của B và có thể có thêm data được federate nhưng bị rename labels sang `exported_job` và `exported_instance`.

Để phân biệt:

```promql
up{exported_job="federation-source-self"}
```

Đây là một cách thực nghiệm thấy rõ vì sao docs khuyến nghị `honor_labels: true`.

### 19.3. Không lẫn lộn state của các lần thử

Sau khi đổi labels, time series identity sẽ thay đổi; TSDB downstream vẫn có thể chứa series cũ trong retention. Khi đối chiếu hãy query tại timestamps xác định, hoặc dùng **một data directory lab mới** để tránh kết quả từ cấu hình trước làm nhiễu.

## 20. Theo dõi hiệu năng và cardinality của Federation

Federation endpoint phải duyệt các series được chọn và encode response; downstream phải parse/ingest chúng. Nếu chọn quá rộng, cả source và downstream đều chịu tải.

### 20.1. Các metrics cần quan sát ở downstream

| Metric thông dụng | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| `up{job="federate-source"}` | Scrape Federation endpoint thành công? | Kiểm tra source, TLS, HTTP code |
| `scrape_duration_seconds` | Thời gian scrape | So với `scrape_timeout` |
| `scrape_samples_scraped` | Số raw samples nhận từ target | Bùng số series, selector quá rộng? |
| `scrape_samples_post_metric_relabeling` | Số samples sau metric relabel | Xem drop/keep policy |
| `scrape_series_added` | Series mới từ target trong scrape | Dò label churn |
| `prometheus_tsdb_head_series` | Head series của downstream | Sizing/cardinality |
| `prometheus_target_scrapes_exceeded_sample_limit_total` (nếu có) | Scrapes vượt sample limit | Xem version, giới hạn và request size |

Nên xem **metric names thực trong `/metrics` của bản đang dùng**; danh sách có thể thay đổi theo phiên bản.

### 20.2. Các truy vấn sức khỏe

Federation target up:

```promql
up{job="federate-source"}
```

Scrape duration so với timeout 10 giây:

```promql
scrape_duration_seconds{job="federate-source"} / 10
```

Nếu ratio gần 1 kéo dài, scrape đang sát giới hạn. Không thay ngay timeout bằng con số khổng lồ; xem cardinality, network và response size.

Sample count:

```promql
sum(
  scrape_samples_scraped{job="federate-source"}
)
```

### 20.3. Giới hạn sample_limit

```yaml
scrape_configs:
  - job_name: federate-sli
    metrics_path: /federate
    honor_labels: true
    sample_limit: 20000
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

Nếu một scrape nhận **nhiều hơn giới hạn samples sau metric relabeling**, Prometheus coi cả scrape là **failed**, không phải chỉ giữ 20.000 samples đầu tiên rồi bỏ phần còn lại một cách yên lặng. Điều này bảo vệ capacity nhưng cũng có thể khiến target `up=0` nếu chọn quá nhiều series.

### 20.4. Tính sơ bộ số samples ingest tại tầng trên

Giả sử:

- 4 Prometheus sources.
- Mỗi source expose 5.000 series sau `match[]`.
- Federation scrape mỗi 30 giây.
- Không trùng identity/duplicate timestamps hoặc drop.

Tốc độ lý thuyết:

\[
\frac{4\times 5000}{30} \approx 667\ \text{samples/giây}
\]

Số sample trong một ngày:

\[
667\times 86400\approx 57,6\ \text{triệu samples}
\]

Số samples trong 30 ngày (ước tính đơn giản):

\[
57,6\ \text{triệu}\times 30\approx 1,728\ \text{tỷ samples}
\]

Đây là **upper-level order-of-magnitude estimate**, chưa tính sample stale, duplicate timestamps, compression, chunk overhead và series churn. Dung lượng TSDB cần tính trên bytes/sample đo thực, WAL/head và compaction headroom.

### 20.5. Chi phí không chỉ là số samples

- Source phải thực thi selectors current instant trên TSDB.
- Network transfer và TLS compression/serialization.
- Downstream parse/ingest series và WAL.
- Index cardinality bởi `cluster,job,instance,replica`.
- Query Grafana global dashboards.
- Recording/alerting rules thêm compute/storage.
- Out-of-order/duplicate processing khi data sources xung đột.

### 20.6. Lưu ý sample_limit vs metric_relabel_configs

Dùng `metric_relabel_configs` có thể drop metrics trước ingest ở downstream. Nhưng source vẫn đã tạo payload từ `match[]` và gửi qua mạng; muốn giảm source response size, **lọc đúng ngay ở `match[]`**, kết hợp recording rules upstream.

## 21. Các trường hợp Federation không giải quyết tốt

### 21.1. Sao lưu lịch sử TSDB

Federation không lấy toàn bộ historical samples, không bảo vệ WAL/blocks như snapshot. Nếu mất source TSDB, downstream chỉ có những current values đã scrape trước đó, thường thưa và/hoặc thiếu series không được chọn.

### 21.2. Long-term storage full fidelity

Nếu yêu cầu lưu mọi sample với timestamps đầy đủ 90 ngày, cân nhắc remote write đến backend dài hạn hoặc giải pháp storage federation/query phù hợp. Chỉ `/federate` mỗi 30 giây không sao chép các raw samples trong chu kỳ scrape 5 giây ở nguồn.

### 21.3. Query global p95 chuẩn xác từ các percentiles

Không federate numeric p95 của từng cluster rồi lấy average để gọi global p95. Muốn tổng hợp phân phối đúng phải giữ bucket distributions/native histograms đủ nghĩa hoặc thiết kế pre-aggregation từ sources.

### 21.4. Truy vấn tất cả labels ở hàng triệu targets

Một global Prometheus đơn lẻ scrape tất cả raw samples từ 100 cluster sources chỉ dịch chuyển bottleneck từ exporters sang global TSDB. Federation phù hợp hơn với **selected/aggregated** series và nhu cầu cross-service hẹp.

### 21.5. HA deduplication không có metadata

Hai Prometheus HA replicas có thể trả cùng series identity; không nên chỉ tăng số source targets và giả định global sẽ tự dedup. Chọn một source/thiết kế label replica và query dedup rõ ràng.

### 21.6. Quyền dữ liệu đa tenant

`match[]` chỉ là selectors do downstream đặt, không phải enforcement policy cho người khác truy cập source. Multi-tenant setup cần network/authz policy đúng ở source/gateway.

## 22. Hai lớp health: Federation target và exporter gốc

Đây là lỗi diễn giải rất phổ biến.

Source Prometheus A đang scrape target exporter X:

```promql
up{job="node",instance="node-a:9100"} = 0
```

Downstream B scrape `/federate` của A thành công:

```promql
up{job="federate-source",instance="prom-a:9090"} = 1
```

B có thể thấy **cả hai** sự kiện:

- Đường HTTP đến Prometheus A hoạt động.
- Exporter X vẫn down, vì `up` của X do A tạo đang bằng 0.

**Không** dùng `up{job="federate-source"}` để tuyên bố mọi exporter của A đang khỏe. Nó chỉ đo được kết nối tới source Federation endpoint.

### 22.1. Nếu /federate trả 200 nhưng matcher không chọn series?

Target `up=1` vì scrape HTTP thành công, nhưng `scrape_samples_scraped` có thể 0. Dữ liệu không được lấy vì filter sai/không match, chứ không nhất thiết vì source down.

### 22.2. Nếu scrape target down?

Downstream job `up=0`, remote sample values có thể tạm thiếu. Source đã có dữ liệu lịch sử vẫn nằm trong TSDB source; nhưng downstream không tự backfill những khoảng scrape failed sau khi kết nối hồi phục.

## 23. Troubleshooting theo triệu chứng và nguyên nhân

| Triệu chứng ở downstream | Nguyên nhân ưu tiên | Xử lý có kiểm chứng |
| --- | --- | --- |
| `up{job="federate-source"} = 0` | Source down, DNS/network, TLS/auth hoặc timeout | Kiểm tra `/-/ready` nguồn, URL `/federate`, logs, scrape duration |
| `up=1` nhưng không có series mong đợi | `match[]` không match, series nguồn stale, metric rename | Gọi `/federate` với selector qua `curl -G --data-urlencode` |
| HTTP 400 | Thiếu/invalid `match[]`; sai selector | Ít nhất một instant vector selector, không dùng aggregate expression |
| HTTP 401 | Thiếu/sai Basic/Bearer credentials | Mount secret, expiry, user/token policy |
| HTTP 403 | Không có quyền đọc hoặc gateway chặn | IAM, tenant scope, authz rule |
| HTTP 404 | Sai `metrics_path`/reverse-proxy path | `metrics_path: /federate` |
| HTTP 5xx | Source có lỗi truy vấn/TSDB hoặc gateway | Server logs, CPU/RAM/TSDB health |
| Scrape timeout | Quá nhiều series, mạng chậm, source overloaded | Giới hạn matchers, upstream recording rules |
| `exported_job`, `exported_instance` xuất hiện | `honor_labels=false` hoặc conflict | Bật `honor_labels:true`, đối chiếu labels |
| Mất nhãn `cluster` | Nguồn chưa có label đúng, external label không áp như dự kiến | Kiểm tra raw series, external labels và response thật |
| `cluster` bị gán giá trị sai | Nhãn source đã tồn tại nên external không ghi đè | Sửa instrumentation/relabel upstream |
| Nhiều series trùng | HA replicas hoặc labeldrop/target labels xung đột | Thiết kế cluster/replica ID, chọn nguồn/dedup đúng |
| Sample duplicate timestamp | Downstream scrape nhanh hơn upstream/nguồn giữ timestamp | Xem interval, honor_timestamps, logs |
| Out-of-order ingestion | Nhiều nguồn cùng labelset hoặc clock skew | Xem sample timestamps và data identity |
| Grafana nhìn thấy data nhưng tỷ lệ requests sai | Rate từ sparse samples/aggregate sai thứ tự | Dùng recording rates upstream, query đúng đơn vị |
| Series số lượng bùng | `match[]` quá rộng, label churn | Regex narrow, recording rules, sample limits |
| `sample_limit` bị vượt | Số samples sau relabel lớn hơn giới hạn | Giảm series ở nguồn, điều chỉnh budget có đo |
| Source `/metrics` có metrics nhưng `/federate` thiếu | Source chưa scrape/ingest metric đó hoặc matcher sai | Query source local TSDB và `match[]` |
| Native histogram thiếu | Text scrape, native flag/proto/version không phù hợp | `scrape_native_histograms:true`, test Protobuf |
| p95 global sai | Đang trung bình p95 từng cluster | Dùng buckets/native histogram đúng phép tổng hợp |
| Data quá khứ trước ngày bật Federation không có | Federation không backfill history | Sử dụng source Query API/remote read/long-term backend |
| Alert toàn cầu không kích hoạt khi nguồn rớt | Chỉ alert metric app mà không alert Federation target health | Giám sát cả Federation scrape và source health |
| Credential lộ trong logs | Đặt token vào URL/params | Dùng secret file/HTTPS/least privilege |

### 23.1. Thứ tự điều tra “No data”

1. **Nguồn có series không?** Query trực tiếp source `/api/v1/query` với exact metric/labels ở thời điểm hiện tại.
2. **Selector đúng không?** Dùng `curl -G` tới `/federate` và encoded `match[]`.
3. **Đích scrape thành công không?** Query `up{job="federate-source"}` và `scrape_samples_scraped`.
4. **Labels giữ đúng không?** Xem `honor_labels`, `exported_job`, source `external_labels`.
5. **Sample timestamps có hợp lệ không?** Xem duplicate/out-of-order, lookback/staleness.
6. **Data có bị filter sau scrape không?** Xem `metric_relabel_configs` và `scrape_samples_post_metric_relabeling`.
7. **TSDB/query có đọc đúng thời điểm không?** Query cùng timestamp và retention.
8. **Nếu source có nhiều replicas**, so series identity, cluster/replica và dedup.

### 23.2. Không sửa lỗi bằng cách thay endpoint ngẫu nhiên

Nếu `/federate` trả 400 vì `match[]` không hợp lệ, chuyển sang `/api/v1/query_range` trong `metrics_path` không phải giải pháp. Query API trả JSON, không phải exposition dành cho scrape trong Federation workflow.

### 23.3. Không copy các Prometheus blocks để chữa lỗi target scrape

Federation là HTTP scrape; nếu thiếu metric do matcher hoặc labels, sửa config/data contract. Sao chép trực tiếp TSDB blocks giữa nguồn/đích có nguy cơ overlap/corruption và không thuộc cơ chế Federation.

## 24. Data lifecycle, retention và giới hạn phục hồi

### 24.1. Federation không tái hiện lịch sử gốc

Giả sử source có 30 ngày dữ liệu và đích mới bật Federation lúc 09:00 hôm nay. Ngay sau khi bật, đích có các samples được scrape từ 09:00 trở đi; nó không tự có 30 ngày raw samples ở source.

Nếu upstream bị xóa TSDB ngày mai, downstream chỉ còn các samples nó đã lấy, với độ phân giải/labels do cấu hình Federation quyết định.

### 24.2. Retention của source/đích là hai cấu hình độc lập

Source có retention 15 ngày, downstream 90 ngày không tự tạo ra 90 ngày dữ liệu ngay lập tức. Downstream **có thể tích lũy 90 ngày** từ các samples được scrape kể từ khi nó hoạt động ổn định và policy cho phép.

Nếu downstream retention ngắn hơn source, các federated samples cũ cũng bị xóa theo policy riêng.

### 24.3. Đừng dùng Federation làm backup

Nếu yêu cầu khôi phục đầy đủ TSDB gồm raw historical samples và block structure, dùng snapshot/backup/restore. Nếu muốn dài hạn full-fidelity, cân nhắc remote write đến backend hỗ trợ và kiểm chứng durability/retention. Federation không cung cấp guarantee khôi phục mỗi sample đã được scrape ở source.

### 24.4. Nguồn down giữa hai lần scrape

Nếu source ngừng từ 12:00 đến 12:10, downstream không thể gọi lại `/federate` để lấy 10 phút mẫu nguồn đã bỏ lỡ. Ngay cả khi source TSDB có các samples đã ingest trước khi ngừng, /federate chỉ expose current values tại thời điểm nó phục vụ, không phải historical stream.

## 25. Những lỗi thiết kế dễ tạo sai số PromQL

### 25.1. Rate của counter quá thưa

Nguồn scrape `http_requests_total` mỗi 15 giây nhưng downstream Federation mỗi 2 phút. Query downstream:

```promql
rate(http_requests_total[1m])
```

thường thiếu ít nhất hai samples trong cửa sổ, trả rỗng. Để có requests/giây ổn định, source có thể ghi recording rule `service:http_requests:rate5m` mỗi 30 giây, và downstream federate series đó.

### 25.2. Lấy average của rates đã aggregate theo pod

Một series `service:http_requests:rate5m` đã là **tổng RPS** của service trên nguồn. Nếu downstream:

```promql
avg by(service) (service:http_requests:rate5m)
```

qua nhiều clusters, đó là **RPS trung bình mỗi cluster** (nếu datasets không chồng lấn), không phải tổng RPS. Muốn tổng:

```promql
sum by(service) (service:http_requests:rate5m)
```

Nhưng phải chắc chắn mỗi cluster được đại diện **một lần**, không có HA replicas duplicating series.

### 25.3. Đếm đôi hai HA replicas

Prometheus A và B cùng thu thập một service có 1.000 RPS. Nếu cả hai gửi recording metric vào global:

```text
service:http_requests:rate5m{cluster="prod-east",replica="a"} 1000
service:http_requests:rate5m{cluster="prod-east",replica="b"} 1000
```

Naive `sum` cho 2.000 RPS sai so với service thực. Cần chọn một nguồn đại diện hoặc query layer HA dedup có semantics và failure behavior được xác minh. Không giải bằng phép `sum(...)/2` cố định vì một replica có thể thiếu data.

### 25.4. Sai cluster do external labels

Nếu source `external_labels.cluster="prod-east"`, nhưng recording rule source dùng:

```promql
sum by(cluster,service)(rate(http_requests_total[5m]))
```

và raw series **không có `cluster` trong local TSDB**, grouping bởi `cluster` trong engine local không tự thêm external label. Output local có thể chỉ có `service`; khi federate output, `cluster` mới được bổ sung theo quy tắc external labels.

Vì vậy trong source Prometheus chỉ scrape một cluster, cách viết rõ ràng hơn có thể là:

```promql
sum by(service)(rate(http_requests_total[5m]))
```

và dựa vào `external_labels.cluster` ở **Federation output**, **nếu đã kiểm chứng**. Nếu source scrape nhiều clusters, bắt buộc lưu cluster label theo từng series upstream trước khi grouping.

### 25.5. Tính p95 từ các p95 khác

```promql
avg by(service) (service:latency_p95_seconds)
```

không là p95 toàn hệ thống. Với distributions dùng classic histogram buckets, giữ đủ bucket boundaries để cộng các bucket rates **trước** khi tính histogram quantile, hoặc tính p95 tại nguồn với scope chỉ một cluster/service và hiển thị riêng.

## 26. Quyết định chọn Federation, remote write hay query tập trung

Một bảng lựa chọn trước khi triển khai:

| Mục tiêu | Cách tiếp cận ưu tiên | Lý do |
| --- | --- | --- |
| Một Prometheus toàn cục chỉ cần RPS/error rate của 20 clusters | **Hierarchical federation với recording rules upstream** | Ít series, dễ query global |
| Một service cần thêm CPU/memory từ Prometheus hạ tầng | **Cross-service federation chọn hẹp** | Kết hợp selected metrics |
| Toàn bộ raw metrics cần lưu giữ 12 tháng | Remote write + durable long-term backend | Federation không giữ toàn historical samples |
| Query phức tạp trên 100 triệu series nhiều vùng | Query frontend/distributed query backend phù hợp | Không tạo một global Prometheus scrape mọi raw series |
| Backup TSDB sau mất đĩa | Snapshot/backup/restore | Federation không là snapshot |
| HA queries qua hai replicas | HA-aware dedup query layer hoặc chính sách nguồn | Federation không dedup mặc định |
| Muốn query historical raw chunks của remote | Remote Read hoặc query API | `/federate` chỉ current values |
| Muốn query trực tiếp expression PromQL trên backend | Backend Prometheus-compatible Query API | Khác protocol Federation |
| Muốn giảm labels cardinality global | Source recording rules và matcher narrow | Không chỉ dùng downstream metric relabel |
| Cần alerts raw low latency per instance | Source/local Prometheus alerts | Federation thêm hop và sampling delay |

### 26.1. Nên giữ local alerts quan trọng

Alerting rules dựa vào container crash, OOM, node down hoặc latency spikes 30 giây nên có thể được đánh giá gần nguồn scrape. Nếu đưa mọi alert sang global qua Federation, bạn thêm delay và nguy cơ network outage làm mất data. Global alerts nên phù hợp với SLIs aggregate và availability toàn hệ thống.

### 26.2. Lưu ý recording rules và consistency

Downstream chỉ thấy snapshot-in-time samples của recording series nguồn. Nếu recording rule upstream đang lỗi, metric có thể không cập nhật/federate. Cần theo dõi `prometheus_rule_evaluation_failures_total`, rule group health và age của sample ở nguồn, không chỉ downstream `up=1`.

## 27. Runbook vận hành: global RPS bỗng giảm 50%

Tình huống:

- Global Grafana trước đó có 2.000 RPS.
- Hiện chỉ còn 1.000 RPS.
- Hai clusters production có lượng traffic tương đương.
- Downstream Federation vẫn báo một số targets up.

### Bước 1 — Chia RPS theo nguồn

```promql
sum by(cluster) (
  service:http_requests:rate5m{
    environment="production"
  }
)
```

Nếu một cluster biến mất, chuyển sang kiểm tra source tương ứng.

### Bước 2 — Kiểm tra Federation target

```promql
up{job="federation-global"}
```

Nếu một source target `up=0`, xem endpoint, TLS/auth, network, `scrape_timeout`. Nếu tất cả target `up=1`, kiểm tra selectors/data.

### Bước 3 — Kiểm tra matcher/recording rule upstream

Gọi `/federate` ở nguồn bị thiếu bằng exact selector; kiểm tra recording rule source có tạo `service:http_requests:rate5m` với labels đúng không. Nếu global query đang yêu cầu `cluster="prod-east"` nhưng source output đổi thành `cluster="east"`, đó có thể là nguyên nhân No data.

### Bước 4 — Kiểm tra HA source duplicates

Một thay đổi topology có thể vừa bỏ/đưa thêm replica. Nếu RPS giảm từ 2.000 xuống 1.000 sau khi dedup đúng, có thể số trước kia đã đếm kép. Kiểm tra raw series labelsets và traffic baseline độc lập trước khi gọi “mất một nửa traffic”.

### Bước 5 — Kiểm tra thời gian và staleness

`timestamp(service:http_requests:rate5m)` giúp đánh giá freshness của samples đang hiện diện. Nếu source metric ngừng được cập nhật và bị stale, downstream query có thể không thấy nó. Đồng thời kiểm tra group interval, scrape interval và query lookback.

### Bước 6 — Kiểm tra sample counts

```promql
scrape_samples_scraped{job="federation-global"}
```

Số samples tụt mạnh nhưng target vẫn up gợi ý filter thay đổi hoặc metric series nguồn thiếu, không nhất thiết lỗi HTTP.

### Bước 7 — Khắc phục và xác nhận

- Khôi phục đúng source matcher hoặc source recording rule.
- Đảm bảo cluster/replica label identity không thay đổi không kiểm soát.
- Xác nhận query trên source và downstream theo timestamps cùng scope.
- Giám sát 5xx ratio/RPS và scrape health ổn định.
- Ghi gaps vì Federation không backfill samples bị bỏ lỡ.

## 28. Checklist production trước và sau Federation

### 28.1. Thiết kế trước

- [ ] Biết rõ mục tiêu hierarchical hay cross-service.
- [ ] Source server và target list được chủ sở hữu xác nhận.
- [ ] Phân biệt `/metrics`, `/federate`, `/api/v1/query` và `/api/v1/write`.
- [ ] Mỗi `match[]` là instant vector selector hợp lệ.
- [ ] Nhiều `match[]` dùng union, không nhầm là AND.
- [ ] Scope metric/series đủ hẹp; ưu tiên recording rules upstream cho global.
- [ ] Source labels `job,instance,cluster,environment,replica` được chuẩn hóa.
- [ ] Hai HA replicas không tạo double counting tại global.
- [ ] Dữ liệu nhạy cảm trong labels không bị gửi không kiểm soát.
- [ ] Source source-level alerts được giữ ở nơi phù hợp.
- [ ] Hiểu downstream không tự backfill history từ source.

### 28.2. Config và bảo mật

- [ ] `metrics_path: /federate` trên đúng scrape job.
- [ ] `params['match[]']` có tối thiểu một selector hợp lệ.
- [ ] `honor_labels: true` được bật, có lý do rõ nếu không.
- [ ] `honor_timestamps` được kiểm tra với cadence upstream/downstream.
- [ ] `scrape_interval` và `scrape_timeout` có budget.
- [ ] `sample_limit`/`body_size_limit` được cân nhắc theo capacity.
- [ ] Native histogram cần `scrape_native_histograms: true` và Protobuf.
- [ ] Basic/Bearer credentials qua secret mounts, HTTPS/TLS certificate verify.
- [ ] Source endpoint không expose công khai, có rate/access controls.
- [ ] `promtool check config` PASS trên binary đích.

### 28.3. Nghiệm thu

- [ ] Source `/api/v1/query` có expected metric.
- [ ] Source `/federate` với same `match[]` expose current value.
- [ ] Downstream `up{job="federation-job"}` cho mỗi source target bằng 1.
- [ ] Federated `up` gốc vẫn có source `job`, `instance`.
- [ ] `scrape_samples_scraped` và post metric relabel counts trong budget.
- [ ] Labels external/source không bị đổi thành `exported_job` ngoài ý muốn.
- [ ] Counter/gauge/recording-rule samples đúng đơn vị.
- [ ] Histogram components/native type đi qua như mong đợi.
- [ ] Không có duplicate/out-of-order warnings.
- [ ] Query global aggregate không đếm kép HA replicas.
- [ ] Metrics freshness, staleness, scrape durations có dashboard/alerts.
- [ ] Có rollback và owner khi một source unreachable.
- [ ] Có kiến trúc DR/long-term storage riêng nếu cần lịch sử đầy đủ.

## 29. Bài tập thực hành và câu hỏi suy luận

### Bài 1 — Xác định kiểu dữ liệu

Nguồn có 100 samples cho một counter trong 25 phút. Một lần `/federate` sẽ trả gì?

*Đáp án:* Current value của series (một sample giá trị hiện tại đủ điều kiện), không trả toàn 100 samples lịch sử.

### Bài 2 — Hợp hay giao?

`match[]=up` và `match[]={job="node"}` có quan hệ thế nào?

*Đáp án:* **Union** của các series khớp ít nhất một selector; không yêu cầu vừa là metric `up` vừa có `job="node"`.

### Bài 3 — Đúng selector không?

`match[]=sum(rate(http_requests_total[5m]))` có hợp lệ?

*Đáp án:* Không. Đây là biểu thức tính toán PromQL, không là instant vector selector cho `/federate`.

### Bài 4 — Vì sao exported_job xuất hiện?

Downstream có `job="federation-global"` nhưng source exposure có `job="api"`, sau scrape thấy `exported_job="api"`.

*Đáp án:* `honor_labels` có thể chưa bật; xung đột nhãn bị rename. Cấu hình Federation thường bật `honor_labels: true`.

### Bài 5 — Hai loại up

Downstream query `up{job="federation-global"}=1` và `up{job="api"}=0`. Có mâu thuẫn?

*Đáp án:* Không. Downstream gọi Prometheus source thành công, nhưng source exporter API down.

### Bài 6 — Source 15 giây, Federation 60 giây

Hỏi: downstream có đủ mọi sample của nguồn không?

*Đáp án:* Không; downstream chỉ lấy current value ở các lần scrape, không tự copy 4 samples 15s giữa hai lần 60s.

### Bài 7 — Counter rate

Downstream chỉ có một sample mỗi 2 phút, `rate(metric[1m])` thường rỗng. Vì sao?

*Đáp án:* Cửa sổ 1 phút không đủ mẫu. Dùng recording rate upstream hoặc chọn cadence/window phù hợp.

### Bài 8 — Lưu dữ liệu lịch sử

Nguồn giữ 15 ngày history, downstream vừa bật Federation hôm nay. Downstream có đủ 15 ngày dữ liệu từ source ngay không?

*Đáp án:* Không. Nó bắt đầu tích lũy từ các lần scrape mới.

### Bài 9 — Classic histogram

Nếu chỉ federate `http_request_duration_seconds_bucket` mà không có `le` được giữ đúng, có tính p95 chính xác?

*Đáp án:* Không; cần bucket series/labels đầy đủ theo đúng PromQL histogram_quantile semantics và tỷ lệ rate.

### Bài 10 — Native histogram

Muốn lấy native histogram qua Federation cần gì?

*Đáp án:* Downstream `scrape_native_histograms: true`, protobuf scrape negotiation và cả hai phiên bản hỗ trợ.

### Bài 11 — Hai HA replicas

Global nhận `service:rate5m{replica="a"}=1000` và `{replica="b"}=1000`. `sum` ra 2.000 đúng không?

*Đáp án:* Chưa chắc; nếu cả hai scrape cùng workloads, đó là double count. Cần HA dedup/source selection.

### Bài 12 — Mục đích recording rule

Tại sao chỉ federate `service:http_requests:rate5m` thay vì toàn bộ `http_requests_total`?

*Đáp án:* Giảm cardinality, network traffic và downstream processing cho global dashboard; chi tiết vẫn ở nguồn.

### Bài 13 — external label trùng

Raw series đã có `cluster="staging"`, source `external_labels.cluster="prod"`. Federation ra giá trị nào?

*Đáp án:* Label hiện hữu của series được giữ, external label không ghi đè.

### Bài 14 — Quá nhiều series

Federation scrape `match[]={__name__=~".+"}` tạo 500.000 samples, sample_limit chỉ 20.000. Prometheus có giữ 20.000 đầu không?

*Đáp án:* Không, khi vượt sample limit sau relabel, **cả scrape thất bại** thay vì giữ một tập con ngẫu nhiên.

### Bài 15 — Cần 90 ngày raw metrics

Có nên chỉ dựa Federation scrape mỗi phút không?

*Đáp án:* Không nếu yêu cầu đầy đủ mọi raw samples. Cần remote write/long-term backend/backup phù hợp.

### Bài 16 — Source down rồi hồi phục

Federation bị gián đoạn 10 phút. Sau khi hồi phục, `/federate` có trả tự động toàn bộ 10 phút lịch sử đã bỏ lỡ?

*Đáp án:* Không. Nó trả current values của selected series ở thời điểm phục vụ.

### Bài 17 — TSDB snapshot

Có thể dùng Federation thay cho backup/restore TSDB nguồn không?

*Đáp án:* Không. Không có block/WAL/độ trung thực lịch sử tương đương.

### Bài 18 — Vấn đề bảo mật

Một công ty để endpoint `/federate` công khai vì downstream chỉ request metrics SLI. Có an toàn?

*Đáp án:* Không. Người khác có thể chọn `match[]` khác để lấy dữ liệu hiện có nếu không có network/authz controls.

### Bài 19 — Biểu thức p95

Hai cluster có p95=100ms và 500ms. Average=300ms có là p95 toàn công ty?

*Đáp án:* Không. Cần dữ liệu phân phối (histogram buckets/native) và phép tổng hợp đúng.

### Bài 20 — Grafana query API

`/federate` có thay cho `/api/v1/query_range` để tính `sum(rate())` cho 30 ngày được không?

*Đáp án:* Không. `/federate` lấy selected current values; query API đánh giá expression và data lịch sử.

## 30. Câu hỏi phỏng vấn mở rộng

**Câu 1:** “Federation là pull hay push?”

*Gợi ý:* Downstream scrape source, sử dụng `/federate`; remote write mới là push từ WAL.

**Câu 2:** “Khi nào chọn hierarchical Federation?”

*Gợi ý:* Nhiều DC/clusters; global chỉ cần aggregated SLIs, local giữ raw drilldown.

**Câu 3:** “Một time series source có kiểu gì khi đi qua `/federate`?”

*Gợi ý:* Giá trị current instant-series; float sample của metric thường, có thể native histogram nếu protocol hỗ trợ. Không phải range vector đầy đủ.

**Câu 4:** “Cần ít nhất tham số nào?”

*Gợi ý:* Ít nhất một `match[]` là instant vector selector.

**Câu 5:** “Vì sao `honor_labels:true`?”

*Gợi ý:* Giữ `job` và `instance` do source cung cấp, tránh `exported_job` và downstream labels chiếm chỗ.

**Câu 6:** “Làm sao phân biệt lỗi Federation target với exporter nguồn down?”

*Gợi ý:* Hai `up` khác `job`; thêm sample count/target scrape duration.

**Câu 7:** “Tại sao Federation không backfill lịch sử?”

*Gợi ý:* Endpoint trả current values; downstream chỉ tích lũy qua các lần scrape.

**Câu 8:** “Có nên federate raw series của toàn bộ exporters không?”

*Gợi ý:* Chỉ nếu có nhu cầu và capacity phù hợp; global hierarchical thường chọn aggregated recording rules.

**Câu 9:** “Native histogram cần điều kiện gì?”

*Gợi ý:* Protobuf exposition và `scrape_native_histograms:true`.

**Câu 10:** “Có thể dùng external label để ghi đè một label raw sai không?”

*Gợi ý:* Không; nó chỉ được thêm nếu key chưa tồn tại trên series.

**Câu 11:** “Tại sao downstream `rate` có thể mất chính xác?”

*Gợi ý:* Resampling interval, timestamp, counter resets, missing intermediate samples.

**Câu 12:** “Làm sao giảm global query cost nhưng vẫn giữ cảnh báo per-instance?”

*Gợi ý:* Recording rules upstream, local alerts, chỉ federate service-level SLIs và dùng local queries khi drilldown.

## 31. Tổng kết

1. Federation là **một Prometheus scrape chọn lọc time series từ Prometheus khác**, sử dụng endpoint `/federate`.
2. Endpoint trả **giá trị hiện tại** của các series được chọn bằng **ít nhất một `match[]` instant vector selector**; nhiều `match[]` tạo **hợp các tập series**.
3. **Không** trả toàn bộ lịch sử TSDB, không gửi trực tiếp biểu thức aggregate PromQL để server tính, không sao chép WAL/blocks.
4. Dữ liệu có thể là **float samples** của gauge/counter/classic histogram/summary/recording rules và **native histogram samples** khi dùng Protobuf và cấu hình scrape thích hợp.
5. Downstream phải sử dụng **`metrics_path: /federate`** và thông thường **`honor_labels: true`** để bảo toàn `job/instance` gốc.
6. `honor_timestamps` và nhịp scrape nguồn/đích ảnh hưởng freshness, duplicate timestamp và độ phân giải samples.
7. **Hierarchical Federation** phù hợp với global dashboards dùng recording rules nguồn; **cross-service Federation** phục vụ kết hợp tập metrics hẹp.
8. Federation không tự dedup HA replicas và không tự làm global p95 từ các p95 địa phương; cần thiết kế labels và toán học metric đúng.
9. Giới hạn matchers, metric cardinality và scrape budgets. Giám sát `up` của Federation target, `scrape_duration_seconds`, `scrape_samples_scraped` và source health.
10. Bảo vệ endpoint `/federate` khỏi truy cập không được phép; `match[]` không phải lớp authorization.
11. Khi cần lịch sử raw đầy đủ/backup/query phân tán, đánh giá remote write, remote read, query frontend hoặc TSDB snapshot theo mục tiêu.
12. Lab hai Prometheus cho phép nhìn thấy **hai loại `up`** và phân biệt data source metrics với trạng thái HTTP scrape của federation job.

### Tài liệu tham khảo chính thức

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): định nghĩa, hierarchical/cross-service federation, `/federate`, `match[]`, `honor_labels`, native histograms.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `metrics_path`, `params`, `honor_labels`, `honor_timestamps`, sample limits, TLS/auth và external labels.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric labels, time series identity, float/native histogram samples.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): counter, gauge, histogram, summary.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selector, time range, staleness và lookback.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum/avg, vector matching và aggregation.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile và các phép tính mẫu.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precompute aggregate metrics trước Federation.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): data model, Protobuf exposition và yêu cầu Federation scrape.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): phân biệt `/api/v1/query`, `/api/v1/query_range` với `/federate`.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): historical raw retrieval qua protocol khác Federation.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL/retention, backup và remote storage.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): bảo vệ server endpoints và dữ liệu metrics.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra cấu hình trước khi deploy.
