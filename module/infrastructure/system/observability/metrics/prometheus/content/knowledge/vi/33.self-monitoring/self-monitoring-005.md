# Theo dõi thời gian, lỗi và lần bỏ lỡ đánh giá quy tắc

Giả sử Prometheus chạy hai nhóm quy tắc: một nhóm tính request rate mỗi 30 giây và một nhóm cảnh báo HTTP 5xx mỗi phút. Dashboard vẫn nhận samples mới, `up{job="prometheus"}` vẫn bằng 1, nhưng cảnh báo đến trễ và một recording rule có những khoảng trống bất thường. Khi mở trang Rules, một nhóm mất gần 45 giây để đánh giá dù được cấu hình chạy mỗi 30 giây; counter lỗi cũng tăng trong một số khoảng. **Đây là sự cố của bộ máy đánh giá quy tắc (rule engine), không nhất thiết là lỗi scrape hay TSDB**.

Prometheus tự xuất các metrics như `prometheus_rule_group_last_duration_seconds`, `prometheus_rule_group_interval_seconds`, `prometheus_rule_evaluation_failures_total` và `prometheus_rule_group_iterations_missed_total`. Nhờ những metrics này, ta có thể đánh giá: **rule group mất bao lâu**, **đã có bao nhiêu lần thực thi lỗi**, **có kỳ đánh giá nào bị bỏ lỡ do nhóm chạy quá chậm**, và **liệu thời điểm đánh giá gần nhất đã quá cũ**. Tuy nhiên, chỉ nhìn một giá trị Gauge hoặc chỉ thấy alert đang `firing` chưa đủ để kết luận rule engine khỏe. Cần hiểu cơ chế scheduling, Counter semantics, staleness và quan hệ phụ thuộc với query, ingest, Alertmanager.

Bài thuộc chương **Giám sát nội bộ** của module `OBSERVABILITY_METRICS_PROMETHEUS`, tập trung vào vận hành Prometheus từ chuỗi thời gian, scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB tới hiệu năng và cardinality. Trọng tâm là **theo dõi thời gian, lỗi và những lần bỏ lỡ đánh giá quy tắc**, không chỉ hướng dẫn tạo thêm business alerts. Các ví dụ dùng tên metrics chính thức có trong những phiên bản Prometheus hiện đại; khi vận hành thực phải kiểm tra `/metrics`, `/api/v1/rules` và `prometheus --version` vì bản phân phối và phiên bản có thể khác.

**Nguyên tắc quan trọng:** một alert `up=1` có thể đồng thời tồn tại với một rule engine đang bỏ lỡ lịch; một rule evaluation chạy `SUCCESS` có thể vẫn tạo **empty vector** đúng cú pháp; một evaluation failure có thể làm **recording series không được cập nhật**, nhưng **không đồng nghĩa alert được gửi hoặc không gửi**. Hãy quan sát độc lập từng tầng và thiết kế một hệ **giám sát Prometheus từ bên ngoài** cho trường hợp chính Prometheus ngừng hoạt động.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **scrape interval**, **global evaluation interval**, **group interval**, **query range window** và **alert `for` duration**.
2. Giải thích cách Prometheus đánh giá **recording rules** và **alerting rules** trong các rule groups; một nhóm bị chậm có thể bỏ lỡ lịch như thế nào.
3. Đọc đúng Gauge `prometheus_rule_group_last_duration_seconds` và `prometheus_rule_group_interval_seconds`.
4. Theo dõi Counter `prometheus_rule_evaluation_failures_total` và `prometheus_rule_group_iterations_missed_total` bằng `increase`/`rate`, không lấy trực tiếp Counter làm “lỗi hiện tại”.
5. Diễn giải timestamp `prometheus_rule_group_last_evaluation_timestamp_seconds`, sự vắng mặt của series và vấn đề lookback.
6. Sử dụng `/api/v1/rules`, `/rules`, `/api/v1/alerts` và logs để tìm lỗi tại group/rule cụ thể.
7. Phân biệt **evaluation failure**, **missed iteration**, **no-data expression** và **alert notification failure**.
8. Xây dashboard/alerting rules tự giám sát với ngưỡng `duration/interval`, error delta, missed delta và freshness phù hợp.
9. Đánh giá nguyên nhân do PromQL đắt, high cardinality, query timeout, TSDB/CPU/I/O, config reload hoặc remote data lag.
10. Thực hành với `promtool check rules`, `promtool test rules`, canary groups, safe load tests và runbook xử lý.

## 2. Quy tắc được đánh giá ở đâu trong kiến trúc?

```mermaid
flowchart LR
    EXP["Targets /metrics"] -->|scrape| P["Prometheus Server + TSDB"]
    P -->|"PromQL evaluated at interval"| R["Rule manager: groups"]
    R -->|"Recording results"| P
    R -->|"Alerts pending/firing"| A["Alertmanager"]
    P -->|"Self-metrics /metrics"| M["Self-scrape hoặc external Prometheus"]
    M --> G["Grafana / Rule-health alerts"]
```

**Prometheus Server** đánh giá rule groups theo scheduler. Recording rule tính biểu thức và append output vào TSDB; alerting rule duy trì trạng thái của các alert instances theo kết quả truy vấn, rồi chuyển active alerts tới Alertmanager theo cấu hình. **Alertmanager không đánh giá PromQL** và không đảm nhận việc lên lịch rule groups.

| Thành phần | Trách nhiệm | Dấu hiệu lỗi đặc trưng |
|---|---|---|
| Scrape manager | GET exporters và append raw samples | `up=0`, scrape errors/duration |
| PromQL engine | Đọc time series và thực thi expression | Query timeout, sample limit, memory/cardinality |
| Rule manager | Lên lịch và thực thi recording/alerting rules | Evaluation duration, failures, missed iterations |
| TSDB append | Ghi recording series và trạng thái dữ liệu | Append failures, disk/WAL/Head pressure |
| Alertmanager | Group, dedup, route và gửi notifications | Notification failure, peer/receiver issues |
| External monitor | Phát hiện Prometheus/rules mất tín hiệu | `up=0` hoặc absence trên Prometheus process |

### 2.1. Rule manager không phải một cron hoàn toàn độc lập

Prometheus chứa các rule groups và một lịch đánh giá cho từng nhóm. Trong cùng một nhóm, các rules được xử lý theo trình tự/semantics của Prometheus; chúng có **cùng evaluation time** của lần chạy nhóm. Do đó **một biểu thức đắt** có thể kéo dài thời gian cả nhóm, ảnh hưởng các rules còn lại và tiến trình alert `for`.

### 2.2. Prometheus Agent mode không phải một rule-evaluating Server

Prometheus **Agent mode** tối ưu scrape và remote_write, không có đầy đủ local TSDB/query/rule evaluation như Server mode. Các metrics/self-alerts được mô tả cho **Prometheus Server rule manager** không nên copy vào Agent-only deployment rồi giải thích metric absent là rule engine lỗi. Với một hệ remote Ruler như Thanos Ruler/Cortex/Mimir, tên và labels self-metrics có thể khác (ví dụ có prefix riêng); phải xem tài liệu của ruler đó.

## 3. Năm loại “thời gian” rất dễ nhầm

```yaml
# Ví dụ cấu hình Prometheus Server.
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/observability.yml
```

```yaml
# /etc/prometheus/rules/observability.yml
groups:
  - name: service-traffic
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )

  - name: service-availability
    rules:
      - alert: ServiceDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
```

| Đại lượng | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `scrape_interval` | 15s | Khoảng cách các lần lấy samples từ targets |
| `global.evaluation_interval` | 30s | Lịch rule groups **không tự khai báo `interval`** |
| `groups[].interval` | 1m | Override lịch của riêng group `service-traffic` |
| Range selector `rate(...[5m])` | 5m | Cửa sổ dữ liệu được đưa vào một phép tính rate |
| Alert `for` | 2m | Điều kiện phải tiếp diễn đủ khoảng này trước khi firing |

**Không thể thay thế nhau:** giảm `scrape_interval` không tự làm rule group đánh giá thường xuyên hơn; đổi `rate[5m]` thành `rate[1m]` không giảm evaluation duration theo một tỷ lệ cố định; tăng `for` không sửa tình trạng rule group bỏ lỡ kỳ.

### 3.1. Ví dụ timeline bình thường

```text
scrape mỗi 15s:     00   15   30   45   60   75   90
group eval 30s:     E         E         E         E
range rate[5m]:   [------------------------------] dữ liệu nhiều scrape
alert for:2m:      pending ... pending ... firing sau đủ điều kiện
```

Trong một hệ có scheduling jitter và delay dữ liệu, timestamps không nhất thiết trùng tuyệt đối; timeline chỉ minh họa các **nhịp logic**.

## 4. Rule evaluation có ba kết quả khác nhau cần phân biệt

Một rule được scheduled có thể:

1. **Hoàn tất thành công, trả một hoặc nhiều series**: recording rule ghi output; alerting rule có thể pending/firing.
2. **Hoàn tất thành công nhưng expression trả empty vector**: không có series phù hợp tại thời điểm đánh giá, **chưa chắc lỗi**.
3. **Đánh giá thất bại**: query timeout, expression evaluation error, append error, vượt rule output limit hoặc lỗi nội bộ. Counter failure được cập nhật tùy chặng.

Ngoài ra, một **group iteration bị bỏ lỡ** không phải một rule evaluation thành công hay thất bại: scheduler **không bắt đầu** kỳ đó vì lần trước chưa kết thúc. Đó là **missed iteration**.

| Trạng thái | Có khởi chạy kỳ? | Có thành công? | Metrics quan trọng |
|---|---|---|---|
| Rule chạy 0,4s rồi trả series | Có | Có | Duration, evaluations total |
| Rule trả empty vector | Có | Có theo execution | Không tự tăng failures |
| Query timeout 30s | Có | Không | Failures, duration; group có thể missed |
| Group quá 60s so với interval 30s | Có kỳ trước; kỳ sau bỏ | Kỳ bỏ không chạy | Group missed iterations |
| Prometheus process chết | Không | Không có rule manager | Self-metrics stale/missing ở monitor ngoài |

### 4.1. Lỗi nguồn dữ liệu và lỗi rule engine có thể đồng thời

Nếu exporter ngừng trả metric, `rate(http_requests_total[5m])` có thể thành empty vector **mà không phát sinh evaluation failure**. Nhưng nếu TSDB/PromQL hết memory làm query fail, có thể có `prometheus_rule_evaluation_failures_total` tăng. Phải giám sát **data availability và rule engine** riêng.

## 5. Cơ chế bỏ lỡ một kỳ đánh giá rule group

Theo tài liệu Prometheus: nếu **một rule group chưa hoàn tất** khi tới thời điểm đánh giá kế tiếp, lần kế tiếp bị **skip**. Các kỳ sau cũng có thể tiếp tục bị skip cho tới khi lần đang chạy kết thúc hoặc hết timeout. `prometheus_rule_group_iterations_missed_total` tăng theo các lần bị lỡ đó.

```text
Rule group:
  evaluation_interval = 30s
  lần E0 bắt đầu t=00s
  E0 thực tế mất 75s

t=00s: E0 bắt đầu
t=30s: lẽ ra E1, nhưng E0 đang chạy → missed
t=60s: lẽ ra E2, nhưng E0 đang chạy → missed
t=75s: E0 kết thúc
t=90s: lịch kế tiếp có thể chạy E3

Kỳ vọng: missed ≈ 2 với timeline lý tưởng.
```

**Đây là sơ đồ thời gian lý tưởng, không phải cam kết chính xác cách align timestamps trong mọi phiên bản.** Điều chắc chắn cần theo dõi là Counter missed tăng, duration so với interval và timestamp evaluation. Không tự coi số missed là **số rule failures**: một lần đánh giá chậm vẫn có thể hoàn thành thành công, nhưng gây gaps.

### 5.1. Vùng rủi ro của duration/interval

Nếu `interval=30s` và lần gần nhất mất `duration=24s`:

```text
Utilization theo lịch = 24 / 30 = 0,80 = 80%
Headroom lý thuyết trước kỳ tiếp = 30 - 24 = 6s
```

Nếu duration tăng tới 35s, ratio `35/30≈1,167` > 1: nhóm **không đáp ứng lịch một cách bền vững** nếu tình trạng tiếp diễn, tăng nguy cơ missed iterations. Tuy vậy một **Gauge lần cuối** không phải ước lượng phân vị/biên xấu nhất của mọi lần đánh giá; cần quan sát lịch sử và Counter missed thực.

### 5.2. Vì sao missing output nguy hiểm?

Recording rule chỉ append output khi kỳ thực tế được đánh giá và có kết quả cần ghi. Kỳ bị skip **không sinh samples mới**; nếu skip kéo dài, các series output có thể stale sau lookback/explicit staleness handling. Các dashboard/alert phụ thuộc recording rules có thể không còn dữ liệu hoặc trông tươi sai nếu fallback không phù hợp.

Alert `for` không phải đồng hồ tự chạy độc lập: nó phụ thuộc những lần evaluation liên tiếp và trạng thái rule engine. Kỳ lỡ có thể làm chuyển trạng thái **pending/firing** trễ hoặc gián đoạn đường thông báo. Không khẳng định chính xác độ trễ chỉ bằng số missed.

## 6. Self-metrics quan trọng của bộ máy quy tắc

Trên Prometheus Server, metrics phổ biến:

| Metric | Kiểu | Ý nghĩa và đơn vị |
|---|---|---|
| `prometheus_rule_group_interval_seconds` | Gauge | Lịch đánh giá của một group, giây |
| `prometheus_rule_group_last_duration_seconds` | Gauge | Thời gian **lần đánh giá group gần nhất**, giây |
| `prometheus_rule_group_last_evaluation_timestamp_seconds` | Gauge | Unix timestamp giây của lần đánh giá group gần nhất |
| `prometheus_rule_group_iterations_total` | Counter | Tổng số **kỳ scheduled** của group (kể cả missed) |
| `prometheus_rule_group_iterations_missed_total` | Counter | Tổng kỳ bỏ lỡ vì lần trước còn chậm |
| `prometheus_rule_evaluations_total` | Counter | Tổng lần **rule evaluations** đã thực hiện |
| `prometheus_rule_evaluation_failures_total` | Counter | Tổng rule evaluations thất bại |
| `prometheus_rule_group_rules` | Gauge | Số rules trong group |
| `prometheus_rule_group_last_evaluation_samples` hoặc các biến thể | Gauge | Số samples/kết quả ở evaluation gần nhất, theo phiên bản |
| `prometheus_rule_evaluation_duration_seconds` | Summary | Duration distribution của các rule evaluations |
| `prometheus_rule_group_duration_seconds` | Summary | Duration distribution của các group iterations |

**Chú ý phiên bản:** một số metrics/gauges có thể đổi tên hoặc bổ sung histogram trong các bản mới (ví dụ `prometheus_rule_group_last_rule_duration_sum_seconds` hoặc duration histogram). **Luôn kiểm tra `# HELP`/`# TYPE` và labels ở `/metrics`**. Đừng giả định một metric chưa xuất hiện khi không có rules đã cấu hình là lỗi.

### 6.1. Nhãn `rule_group` thực tế

Nhiều group-level metrics dùng label `rule_group`, với giá trị nội bộ kết hợp **file path và group name**:

```text
prometheus_rule_group_last_duration_seconds{
  job="prometheus",
  instance="prometheus-a:9090",
  rule_group="/etc/prometheus/rules/observability.yml;service-traffic"
} 0.81
```

Đây là ví dụ. **Không tách chuỗi `file;group` bằng regex làm điều kiện bảo mật/định danh lâu dài** nếu filenames có thể đổi khi deploy. Khi cần dashboard filter, xác nhận labelsets thật, job/instance/prometheus replica identity và cấu hình file path.

### 6.2. Self-metrics có thể đến từ Prometheus khác

Nếu Prometheus B scrape A ở job `prometheus-internal`, labels `job/instance` phản ánh **A được B scrape**, không phải Ruler khác. Nếu Prometheus A tự scrape `localhost:9090`, samples nằm trong TSDB A — khi A chết, cả process đánh giá local alerts và HTTP endpoint đều mất. Hệ giám sát ngoài giúp phát hiện mất toàn bộ engine.

## 7. Cấu hình Prometheus tự scrape rule-engine metrics

Một Prometheus Server có thể scrape endpoint `/metrics` của **chính nó**:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/application.rules.yml
  - /etc/prometheus/rules/self-monitoring.rules.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets:
          - 127.0.0.1:9090
```

Endpoint `/metrics` cung cấp cả metrics về rule engine, TSDB, HTTP API, scrape và memory. Prometheus không cần exporter bổ sung để xuất `prometheus_rule_*`. Nếu endpoint chỉ nghe HTTPS với auth, tự scrape phải khai báo `scheme`/`authorization`/`tls_config` tương ứng; đây là một HTTP scrape target như các targets khác.

### 7.1. Vì sao tự scrape chưa đủ cho production?

Khi Prometheus chết, chính Prometheus đó **không thể chạy alerting rules để báo “tôi đã chết”**. Ngoài ra, nếu rule engine bị tắc nặng, alert dựa trên self-metrics có thể **không được đánh giá đúng hạn**.

Với hệ giám sát quan trọng, có ít nhất **một quan sát từ bên ngoài**:

```mermaid
flowchart LR
    A["Prometheus A: có recording/alerting rules"] -->|"self /metrics"| A
    M["External Prometheus / blackbox monitor"] -->|"scrape A /metrics"| A
    M -->|"alert khi A không reachable hoặc rules stale"| AM["Alertmanager"]
```

Sơ đồ nhấn mạnh rằng giám sát bên ngoài phải có đường **ingest/query/alert delivery độc lập vừa đủ**. Nếu cả hai nằm cùng một node/zone và dùng cùng hạ tầng bị lỗi, đường dự phòng chưa đáp ứng failure-domain mong muốn.

### 7.2. External monitor nên scrape gì?

```yaml
# Trích đoạn cấu hình trên monitor bên ngoài.
scrape_configs:
  - job_name: monitored-prometheus
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - prometheus-a.internal:9090
          - prometheus-b.internal:9090
```

Khi query trên **monitor bên ngoài**, `job="monitored-prometheus"` đúng với job được tạo ở đây. Nếu query trên Prometheus A self-scrape, phải dùng `job="prometheus-self"`; không copy nguyên selector vào hai môi trường rồi diễn giải empty vector thành 0.

### 7.3. Endpoint discovery biến mất cũng cần báo

`up{job="monitored-prometheus"}==0` báo một target **còn trong danh sách scrape** nhưng scrape thất bại. Nếu một Prometheus biến khỏi service discovery, series `up` có thể trở thành **absent**. Với cặp A/B quan trọng, dùng static inventory/expected replica count hoặc probe ngoài phù hợp để phát hiện **không còn series**.

## 8. Tìm những rule groups đang có trong process

Khi truy vấn dữ liệu tự giám sát:

```promql
prometheus_rule_group_interval_seconds{job="prometheus-self"}
```

Một nhóm rule ghi trong `/etc/prometheus/rules/application.rules.yml` có thể được hiển thị:

```text
rule_group="/etc/prometheus/rules/application.rules.yml;service-traffic"
value=30
```

Đó là **30 giây mỗi group evaluation**. Nếu nhóm cấu hình `interval:1m`, value là 60. Không lấy `scrape_interval` của Prometheus self metrics làm lịch group; hai lịch tách biệt.

### 8.1. Đếm group/rules

```promql
count by (job, instance) (
  prometheus_rule_group_interval_seconds
)
```

```promql
sum by (job, instance) (
  prometheus_rule_group_rules
)
```

Query đầu đếm **series group được monitor**, query sau cộng **số rules** trong các groups. Chúng không phải số pending alerts, không phải số timeseries của recording outputs. Nếu không có group, vector có thể rỗng; nếu config reload lỗi và group list giữ bản cũ, các metrics vẫn có thể hiện diện.

### 8.2. Sau deploy nên so group inventory

Nếu expected là 12 groups nhưng Prometheus chỉ báo 8, xem `rule_files`, config reload, disabled groups hoặc path mount. Một group có `0 rules` và một group không tồn tại là hai trường hợp khác. Không so **số rules** làm đại diện **số groups**.

## 9. Dashboard quan trọng nhất: duration so với interval

Chỉ số trực quan:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Hai metrics có cùng group identity `job,instance,rule_group` nên chia tương ứng theo vector matching mặc định khi labelsets phù hợp.

| Kết quả | Diễn giải sơ bộ |
|---:|---|
| 0,05 | Lần cuối dùng khoảng 5% khoảng thời gian lịch |
| 0,40 | Lần cuối dùng khoảng 40% |
| 0,75 | Lần cuối dùng khoảng 75%; xem xu hướng |
| 0,95 | Gần chạm interval; ít headroom |
| 1,20 | Lần cuối vượt interval; nguy cơ missed cao |

**Đây là tỷ số của một lần group evaluation**, không phải tỷ lệ CPU, không phải tỷ lệ lỗi hay 95th percentile. Nếu group interval 30s nhưng duration 29s, tỷ lệ 0,967 có thể nghiêm trọng dù CPU tổng máy chưa cao.

### 9.1. Xếp hạng mười groups tiêu tốn nhiều khoảng thời gian nhất

```promql
topk(
  10,
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
```

Query nên hiển thị `job,instance,rule_group` để tìm đúng process và file/group; đừng gộp các HA replicas thành một series trừ khi thật sự muốn xem cluster-wide. Một replica bận và một replica khỏe có thể bị che nếu dùng `avg by(cluster)`.

### 9.2. Ước lượng worst observed trong 15 phút

```promql
max_over_time(
  prometheus_rule_group_last_duration_seconds[15m]
)
/
prometheus_rule_group_interval_seconds
```

Đây là giá trị lớn nhất **của Gauge last_duration được scrape trong 15 phút**, không nhất thiết là duration lớn nhất thực của mọi group evaluation: khi `scrape_interval` lớn hơn `evaluation_interval`, một vài lần chạy chậm có thể bị ghi đè giữa hai scrapes. Muốn thống kê distribution thực chính xác hơn, dùng summary/histogram rule durations được instrument trong phiên bản đang chạy.

### 9.3. Đánh giá trễ kéo dài, không báo động một spike vô nghĩa

```promql
min_over_time(
  (
    prometheus_rule_group_last_duration_seconds
    /
    prometheus_rule_group_interval_seconds
  )[10m:30s]
)
> 0.8
```

Đây là **subquery** với resolution 30s của tỷ lệ duration/interval; `min_over_time > 0.8` báo rằng **mọi lần đánh giá của subquery trong cửa sổ** có tỷ lệ cao (theo samples Prometheus đã quan sát). Query có thể đắt nếu áp trên hàng nghìn groups, nên khi production hãy cân nhắc recording rule/Grafana sampling và kiểm tài nguyên. Để phát hiện chỉ **một spike**, dùng `max_over_time` thay vì `min_over_time`.

### 9.4. Hai nhầm lẫn về thời gian

`prometheus_rule_group_last_duration_seconds` là **duration lần group gần nhất**, không phải `time() - timestamp(...)`. Còn `prometheus_rule_group_last_evaluation_timestamp_seconds` là **thời điểm lịch đã được đánh giá** dưới dạng Unix timestamp; nó không phải số giây chạy. Dùng sai đơn vị trong alert sẽ gây nhiều false positives.

## 10. Duration distribution khác last-duration Gauge

Ngoài Gauge theo nhóm, Prometheus có:

```promql
prometheus_rule_group_duration_seconds
```

Và Counter của Summary:

```promql
rate(prometheus_rule_group_duration_seconds_sum[5m])
/
rate(prometheus_rule_group_duration_seconds_count[5m])
```

Kết quả là **mean wall-clock duration của group iterations trên process** theo khoảng 5 phút, nếu summary exposed như tên trên. Nó **không nhất thiết nhóm theo `rule_group`**: summary có thể được instrument ở cấp toàn process. Muốn tìm group cụ thể, dùng Gauge group-level hoặc API Rules.

### 10.1. Summary quantiles không thể gộp trung bình

Ví dụ:

```promql
prometheus_rule_group_duration_seconds{quantile="0.99"}
```

Đây là **p99 estimation của Summary** trong process, không phải Gauge “duration lần cuối”. Không nên làm:

```promql
avg(
  prometheus_rule_group_duration_seconds{quantile="0.99"}
)
```

rồi gọi đó là p99 toàn cluster, vì **quantiles không kết hợp tuyến tính**. Nếu dùng histogram thật (theo bản Prometheus hỗ trợ), hãy xem `_bucket` hoặc native histogram type và gộp đúng histogram trước khi tính phân vị.

### 10.2. Các group duration histogram mới

Một số bản Prometheus phát thêm `prometheus_rule_group_duration_histogram_seconds` và `prometheus_rule_evaluation_duration_histogram_seconds` với các classic/native histogram samples. Không mặc định mọi bản có các tên này và **không** viết `histogram_quantile(0.99, rate(metric[5m]))` trên một Summary vector. Xác minh `HELP/TYPE` và sample types thực trước khi dựng histogram dashboard.

### 10.3. Wall-clock group duration và tổng thời gian từng rule

Nếu bản Prometheus dùng execution concurrency, tổng duration của các rule **có thể lớn hơn** wall-clock duration của group. Dù không dùng concurrency, tổng durations và wall-clock còn khác vì scheduling, append, lock và overhead. Không lấy tổng từng-rule duration để thay `last_duration_seconds` khi so với group interval; dùng **đo wall-clock group**.

## 11. Lỗi đánh giá: dùng Counter chứ không dùng Gauges

Tổng lỗi:

```promql
prometheus_rule_evaluation_failures_total
```

Metric này là Counter; một lần tăng từ 17 lên 18 nghĩa là **có thêm một rule evaluation thất bại**, không nghĩa hiện có 18 quy tắc đang lỗi. Sau restart Counter có thể reset về 0; do đó so hiệu số thủ công giữa hai timestamps không đáng tin.

### 11.1. Số lỗi trong 5 phút

```promql
increase(
  prometheus_rule_evaluation_failures_total[5m]
)
```

Nếu đang giám sát nhiều instances:

```promql
sum by (job, instance) (
  increase(
    prometheus_rule_evaluation_failures_total[5m]
  )
)
```

`increase` tính delta Counter với xử lý resets/extrapolation. Kết quả **có thể là số thập phân** do extrapolation ở biên range; không được coi là số lần đếm nguyên tuyệt đối khi window cắt giữa các samples.

### 11.2. Tốc độ lỗi

```promql
sum by (job, instance) (
  rate(
    prometheus_rule_evaluation_failures_total[10m]
  )
)
```

Đơn vị là **rule failures/second**, không phải phần trăm lỗi. Đối chiếu với scheduled evaluations và nhóm rule bị ảnh hưởng để đánh giá blast radius.

### 11.3. Tỷ lệ rule evaluations thất bại

```promql
sum by (job, instance) (
  increase(
    prometheus_rule_evaluation_failures_total[15m]
  )
)
/
sum by (job, instance) (
  increase(
    prometheus_rule_evaluations_total[15m]
  )
)
```

**Chỉ diễn giải khi denominator thực sự lớn hơn 0.** Nếu một process không chạy rules hoặc đã ngừng eval, mẫu số có thể 0/absent; `0/0=NaN` không nghĩa “0% failures”. Nếu cần phân biệt, giám sát **evaluation progress/freshness** riêng và dùng `> 0` denominator filter có chủ đích.

### 11.4. Không cộng Counter trước rồi mới `rate`

```promql
# Đúng: xử lý reset từng series trước khi tổng.
sum by (job) (
  rate(prometheus_rule_evaluation_failures_total[5m])
)
```

```promql
# Sai khi các replica reset độc lập:
rate(
  (sum by(job)(prometheus_rule_evaluation_failures_total))[5m:]
)
```

Một replica restart/reset không nên làm tính sai rate lỗi của replicas khác. Tách HA identities khi điều tra: tổng errors trên hai replicas là tổng work failures, **không phải số alert instances/metric series duy nhất**.

## 12. Đếm missed iterations từ lịch của group

```promql
increase(
  prometheus_rule_group_iterations_missed_total[5m]
)
```

Metric là **Counter số kỳ đánh giá nhóm bị bỏ lỡ do chạy chậm**, không phải số alerts missed, không phải số PromQL timeouts, và không có nghĩa từng rule trong nhóm đều báo lỗi. Một group có 10 recording rules nhưng missed một kỳ thì Counter group tăng **1**, không tăng 10.

### 12.1. Tìm group bị miss gần nhất

```promql
topk(
  10,
  increase(prometheus_rule_group_iterations_missed_total[30m])
)
```

Giữ `rule_group` trong kết quả để biết file/group cụ thể. Nếu không có missed trong window, Counter có thể vẫn là 0, nhưng kết quả đôi khi rỗng nếu group mới tạo hoặc chưa đủ samples; không mặc định empty bằng 0.

### 12.2. Missed ratio theo scheduled iterations

```promql
increase(
  prometheus_rule_group_iterations_missed_total[30m]
)
/
increase(
  prometheus_rule_group_iterations_total[30m]
)
```

Hai Counter theo `job,instance,rule_group` có thể chia tương ứng. `iterations_total` **đếm lịch đã lên**, bao gồm skipped; `iterations_missed_total` là phần bỏ lỡ. Ví dụ:

```text
Scheduled iterations trong 30m: 60
Missed iterations:               3
Missed ratio:                    3/60 = 5%.
```

Đây là **tỷ lệ theo lịch**, không phải error rate của individual rules. Mẫu số bằng 0 hoặc thiếu do process restart/group mới tạo thì kết quả không đủ cơ sở; thêm kiểm tra `increase(iterations_total)>0` khi đưa vào SLO.

### 12.3. Missed ≠ failure

Một group có thể có **một evaluation thành công nhưng quá chậm**, khiến hai kỳ tiếp theo bị missed. Khi đó Counter missed tăng 2 nhưng Counter rule failures có thể **không tăng**. Ngược lại, một rule có expression error được đánh giá mỗi 30s và fail nhanh 0,05s có thể tăng failures liên tục mà **không missed kỳ nào**.

### 12.4. Nhịp missed không đồng đều

Nếu mỗi 30s scheduled, rule running 75s, scheduler có thể bỏ lỡ nhiều lần trước khi hoàn tất. Khi group evaluation đang chạy dài hơn 5m, self-metrics có thể không cập nhật một số Gauge cho tới khi nó kết thúc, dù Counter scheduled/missed có thể cập nhật theo scheduler. Đừng chỉ nhìn Gauge last-duration đã cũ để kết luận không có hang.

## 13. Rule group gần nhất đánh giá lúc nào?

```promql
time()
-
prometheus_rule_group_last_evaluation_timestamp_seconds
```

Kết quả **đơn vị giây**, biểu diễn tuổi từ wall-clock query hiện tại tới timestamp **last evaluation** ghi nhận cho group. Nếu interval 30s, tuổi thường dao động quanh các chu kỳ chứ không cố định bằng 0.

### 13.1. So tuổi với interval cấu hình

```promql
(
  time()
  -
  prometheus_rule_group_last_evaluation_timestamp_seconds
)
/
prometheus_rule_group_interval_seconds
```

Ví dụ tuổi 120s và interval 30s → ratio 4, đáng điều tra vì đã đi qua khoảng bốn nhịp group. **Cẩn thận khi triển khai:** query từ remote storage chứa metrics được gửi trễ, samples stale hoặc sync clock sai có thể làm ratio không đại diện tình trạng live. Quan sát luôn `timestamp(...)` của *series gauge đang được scrape* và self-scrape health.

### 13.2. Gauge timestamp gần nhất không chứng minh rule thành công

`prometheus_rule_group_last_evaluation_timestamp_seconds` nói group **đã được đánh giá/gọi**, không nói mọi rules trong group thành công hoặc có output. Cần xem failures, missed, API health từng rule và output freshness.

### 13.3. Rỗng series không có nghĩa tuổi bằng 0

```promql
absent(
  prometheus_rule_group_last_evaluation_timestamp_seconds{
    rule_group="/etc/prometheus/rules/application.rules.yml;service-traffic"
  }
)
```

`absent` phát 1 khi không tìm được series phù hợp; nhưng group có thể đã bị đổi tên/path, hoặc job self-scrape không tồn tại. Trong production, dùng **expected group inventory** và external monitor để phân biệt chưa có group với lỗi process/rules. Không dùng `or vector(0)` để ép mọi missing rule timestamp về 0 (có thể che mất chính tín hiệu lỗi).

## 14. Từ counter/Gauge tới chính rule gây lỗi: `/api/v1/rules`

Trang `/rules` hữu ích để kiểm tra nhanh rule groups nhưng **có thể được nhìn bằng mắt mà không có lịch sử**. API:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/rules
```

Trả JSON với các groups/rules và thông tin trạng thái theo Prometheus version. Để truy xuất loại rule cụ thể:

```bash
curl --fail --silent --show-error --get \
  http://127.0.0.1:9090/api/v1/rules \
  --data-urlencode 'type=record'
```

```bash
curl --fail --silent --show-error --get \
  http://127.0.0.1:9090/api/v1/rules \
  --data-urlencode 'type=alert'
```

**Không nhầm HTTP API của Prometheus với Alertmanager API**. `/api/v1/rules` cung cấp metadata về rule engine; `/api/v1/alerts` cung cấp trạng thái alerts theo Prometheus, còn Alertmanager quản lý routing/silences/notifications.

### 14.1. Những trường nên tìm

| Trường JSON thường gặp | Ý nghĩa |
|---|---|
| Group `name`/`file` | Xác định group đúng file cấu hình |
| Group `interval` | Nhịp group được cấu hình |
| Group `evaluationTime` | Thời gian đánh giá gần nhất theo dữ liệu API |
| Group `lastEvaluation` | Thời điểm đánh giá gần nhất |
| Rule `health` | `ok`/`err`/`unknown` theo implementation |
| Rule `lastError` | Lỗi lần đánh giá gần nhất nếu có |
| Rule `lastEvaluation` | Thời điểm đánh giá rule gần nhất |
| Rule `evaluationTime` | Duration gần nhất của rule |
| Alert `state` | `inactive`, `pending` hoặc `firing` |

Các trường có thể đổi/được bổ sung theo phiên bản. **Rule `health=ok` không có nghĩa output luôn đủ series**; biểu thức PromQL có thể hợp lệ nhưng trả empty vector. `lastError` thường phản ánh lỗi gần nhất ở thời điểm API, **không phải toàn bộ lịch sử failures**.

### 14.2. Định vị lỗi theo group labels

Nếu self-metric là:

```text
prometheus_rule_evaluation_failures_total{
  rule_group="/etc/prometheus/rules/checkout.yml;checkout-slo"
} 7
```

thì mở API Rules, tìm `file=/etc/prometheus/rules/checkout.yml`, `name=checkout-slo` rồi xem **từng rule** để biết expression nào lỗi. Counter chỉ cho biết số lỗi nhóm/quy tắc theo instrumentation, không nhất thiết cho biết PromQL source line trực tiếp.

### 14.3. HTTP 200 với JSON status success chưa chứng minh tất cả rules khỏe

`GET /api/v1/rules` trả JSON thành công có thể chứa rule `health=err`. Ngược lại, nếu Prometheus API down, API không trả dữ liệu; phải phát hiện bằng external scrape/probe. Muốn kết luận rule engine khỏe cần ghép **API rule health, evaluations, missed, freshness và expected groups**.

## 15. Config reload và hậu quả với rule inventory

Prometheus nạp danh sách rule files qua `rule_files`. Khi thay rule groups, cần kiểm tra:

```bash
promtool check rules /etc/prometheus/rules/checkout.yml
promtool check config /etc/prometheus/prometheus.yml
```

Một rule file sai cú pháp có thể làm Prometheus **không áp dụng cấu hình reload mới**; một rule file syntax đúng nhưng query đắt vẫn có thể gây **runtime missed/failed**.

### 15.1. Metric về reload

```promql
prometheus_config_last_reload_successful
```

```promql
time() - prometheus_config_last_reload_success_timestamp_seconds
```

Kiểm `HELP/TYPE` trên phiên bản thực; metric về successful reload và timestamp có thể tên khác hoặc dùng timestamp **last successful** chứ không phải last attempt. `last_reload_successful=1` chứng minh **reload vừa áp dụng** thành công, không chứng minh rules tại runtime còn chạy tốt.

### 15.2. Metric cardinality thay đổi khi đổi path/name

Group self-metrics thường có `rule_group="file;group"`. Nếu Helm deployment đổi mount path nhưng group name giữ nguyên, **labelset mới được tạo**; group cũ có thể stale, biểu đồ có khoảng đứt và Counter bị chia series. Với dashboard/alerts cần quyết định giữ file path ổn định, hoặc normalize group name một cách an toàn ở recording layer sau khi xác minh không xung đột.

### 15.3. Không tự động reset Counter vì rule rename

Khi group bị rename, nhóm mới có Counter bắt đầu từ 0, nhóm cũ biến mất. Một dashboard cộng raw Counter xuyên cả hai labelsets rồi tính hiệu số có thể tạo spike. **Dùng `increase` từng series trước khi cộng**, xem changes trong release timeline.

## 16. Ba alert tự giám sát tối thiểu

Khi đưa vào production, quan trọng là **không chạy tất cả guardrails trong cùng một group đang chậm**. Tốt nhất dùng external Prometheus/monitor scrape các Prometheus Servers và **đánh giá rules cảnh báo về rule health từ bên ngoài**.

Ví dụ file rule trên **monitor độc lập** có `job="monitored-prometheus"`:

```yaml
groups:
  - name: prometheus-rule-engine-health
    interval: 30s
    rules:
      - alert: PrometheusRuleEvaluationFailure
        expr: |
          increase(
            prometheus_rule_evaluation_failures_total{
              job="monitored-prometheus"
            }[5m]
          ) > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus rule evaluations thất bại"
          description: "Kiểm tra {{$labels.instance}} và group {{$labels.rule_group}}."

      - alert: PrometheusRuleGroupMissedIteration
        expr: |
          increase(
            prometheus_rule_group_iterations_missed_total{
              job="monitored-prometheus"
            }[10m]
          ) > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus rule group đã bỏ lỡ lịch"
          description: "Xem group {{$labels.rule_group}} trên {{$labels.instance}}."

      - alert: PrometheusRuleGroupSlow
        expr: |
          (
            prometheus_rule_group_last_duration_seconds{
              job="monitored-prometheus"
            }
            /
            prometheus_rule_group_interval_seconds{
              job="monitored-prometheus"
            }
          ) > 0.8
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Rule group gần chạm evaluation interval"
          description: "Tỷ lệ last duration / interval của {{$labels.rule_group}} > 0,8."
```

**Lưu ý:** ngưỡng 0,8, cửa sổ 5/10 phút, `for` và mức severity là **ví dụ học tập**, không phải tiêu chuẩn bắt buộc của Prometheus. Với nhóm chạy 5 giây mỗi 10 giây và ít series, ngưỡng có thể khác nhóm nặng chạy mỗi 5 phút. Bảo đảm rule monitor **không tự gọi lại metrics của chính nó** nếu không cần, và không tạo alert loop.

### 16.1. Alert failures có thể tự hết khi Counter không tăng nữa

Nếu chỉ một lỗi xảy ra tại 09:00, `increase(failures[5m])>0` chỉ đúng trong khoảng cửa sổ tương ứng. Với `for:15m`, **lỗi đơn lẻ có thể không bao giờ firing** vì điều kiện không duy trì đủ 15m. Vì thế trong ví dụ dùng `for:1m` để alert có thời gian quan sát phù hợp. Với lỗi quan trọng cần page ngay, có thể bỏ `for`, nhưng phải tránh noise và đánh giá chính sách nghiệp vụ.

### 16.2. Alert missed có thể không firing nếu engine tự giám sát đang chết

Nếu các alert trên được chạy **trong chính Prometheus đang quá tải**, rule group cảnh báo có thể cũng bị skip; Counter missed tăng nhưng **không ai đánh giá biểu thức báo động**. External monitor hoặc ít nhất một failure domain độc lập là cách xử lý failure mode này.

## 17. Alert freshness: group quá lâu chưa đánh giá

Một group có thể **không tạo missed Counter mới** khi process chết hẳn, hoặc khi group bị bỏ khỏi config. Bổ sung cảnh báo đánh giá quá cũ:

```yaml
groups:
  - name: prometheus-rule-engine-freshness
    rules:
      - alert: PrometheusRuleGroupStale
        expr: |
          (
            time()
            -
            prometheus_rule_group_last_evaluation_timestamp_seconds{
              job="monitored-prometheus"
            }
          )
          >
          3 *
          prometheus_rule_group_interval_seconds{
            job="monitored-prometheus"
          }
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Rule group đã quá hạn đánh giá"
          description: "Kiểm tra {{$labels.rule_group}} trên {{$labels.instance}}."
```

**Điều kiện cần:** group metrics còn hiện diện. Nếu một group bị xóa hoặc Prometheus mất `/metrics` hoàn toàn, biểu thức này có thể **không trả series**, không fire. Cần một alert riêng dựa trên **external monitor `up` + expected group inventory**.

### 17.1. Vì sao dùng nhân `interval`?

Nếu group A chạy mỗi 15s và group B chạy mỗi 10m, cảnh báo tuổi mẫu cố định `> 2m` sẽ tạo false positive cho B. Tỷ lệ `age/interval` cho phép dùng **một rule tương đối**; có thể thêm giới hạn tuyệt đối hoặc exceptions cho các nhóm đặc biệt.

### 17.2. Group chưa từng evaluate

Trong vài khoảnh khắc đầu khi Prometheus vừa start, last-evaluation metric có thể bằng 0 hoặc chưa tồn tại. `time()-0` rất lớn và có thể gây false alarm. Dùng `for`, startup grace period/alert inhibition, và xem uptime/version/reload; **không** xóa cảnh báo freshness vĩnh viễn để tránh những false positives ban đầu.

### 17.3. Nhóm bị xóa sau config reload

Không còn group A thì self-metric A có thể stale; alert `GroupStale` không nhận series. Nếu A là nhóm bắt buộc, phải có **out-of-band inventory** hoặc API rule list reconciliation. Có thể dùng `absent` cho một group cố định hoặc so expected list với observed. Không dùng `count(groups)>0` để khẳng định từng group bắt buộc tồn tại.

## 18. Alert “không có rule engine” từ monitor ngoài

Một Prometheus độc lập scrape đúng hai endpoints A/B:

```yaml
groups:
  - name: prometheus-external-availability
    rules:
      - alert: PrometheusInstanceUnreachable
        expr: |
          up{job="monitored-prometheus"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus API/metrics endpoint unreachable"
          description: "Instance {{$labels.instance}} không được scrape thành công."
```

Nếu target bị **xóa khỏi discovery**, `up==0` có thể không còn series. Với danh sách có **hai endpoints cố định**, alert số replica thấp hơn expected:

```promql
(
  sum(up{job="monitored-prometheus"} == bool 1)
  or vector(0)
)
< 2
```

**Giới hạn:** query ví dụ áp cho **chính xác một HA pair với expected=2**; nếu job chứa nhiều clusters/shards, phải phân nhóm theo logical `cluster` và expected count. `sum(up)==2` chỉ chứng minh **hai self-metrics scrape thành công**, không chứng minh toàn bộ rules khỏe. Có thể cần thêm synthetic probe, target inventory và rule evaluation checks.

### 18.1. Quy tắc kiểm tra chính monitor ngoài

Monitor ngoài cũng là một process có thể chết. Khi yêu cầu critical, dùng watchdog/deadman's switch/heartbeat độc lập với chính hệ đó. Không xây một vòng monitor A→B→A rồi suy rằng hệ miễn nhiễm lỗi tương quan; tách failure domains và tuyến notification.

## 19. Chẩn đoán nhanh từ ma trận ba chỉ số

| Last duration / interval | Failures tăng? | Missed tăng? | Diễn giải ưu tiên |
|---|---|---|---|
| Thấp, ổn định | Không | Không | Rule engine có vẻ khỏe; kiểm data completeness riêng |
| Cao sát 1 | Không | Chưa | Near saturation; nguy cơ missed về sau |
| Cao hơn 1 | Không | Có | Group đánh giá quá chậm, lịch bị bỏ |
| Thấp | Có | Không | Lỗi nhanh: PromQL, limit, append, config hoặc query validation |
| Cao | Có | Có | Evaluation timeout/overload và skipping |
| Last duration không đổi | Không tăng | Không tăng | Có thể group ngừng hoặc self-metrics stale; kiểm lastEvaluation và `up` |
| Metrics absent | Không thấy | Không thấy | Không có group, target không scrape, process down hoặc labels đổi |
| Cả ba bình thường nhưng app alerts không đến | Không | Không | Kiểm expression empty/no-data, alert `for` và Alertmanager notification |

**Không dùng một cột duy nhất để quyết định root cause.** Last-duration Gauge có thể bị scrape thưa, Counter failures reset sau restart, group có thể bị xóa khi config reload và self-monitoring có thể chết cùng Prometheus.

## 20. Phân loại nguyên nhân một rule group chậm

| Nguyên nhân | Quan sát bổ trợ | Điều tra |
|---|---|---|
| Regex selector rất rộng | Query returns hàng triệu series | Query explain/profile, giảm scope labels |
| Cardinality tăng | `prometheus_tsdb_head_series` tăng, memory/RSS cao | Label explosion/series churn |
| Query range quá dài | `[30d]`, subqueries resolution nhỏ | Giảm ranges/resolution, recording rules |
| Histogram quantile trên quá nhiều buckets | `le` × route × pod lớn | Tổng sớm, chọn labels cần giữ |
| Vector join many-to-many | API `lastError`/query error | Sửa `on/ignoring/group_left` theo uniqueness |
| Query timeout/max samples | Failure Counter và query logs | Tối ưu expressions, budgets/timeouts |
| Recording rule output series vượt `limit` | Rule health err, output biến mất | Sửa output cardinality/limit |
| TSDB append/storage pressure | Disk/WAL/compaction/Head errors | I/O, disk, WAL, retention |
| CPU saturation/GC | CPU/RSS/Go GC tăng | Resource sizing, scheduling, query concurrency |
| Remote data lag | Query dữ liệu chưa kịp ingest | Xem `query_offset` và backlog |
| Group quá nhiều rules | `prometheus_rule_group_rules` lớn | Tách groups theo SLA/dependencies |

### 20.1. “PromQL chạy được trên UI” chưa có nghĩa chạy kịp lịch

Một expression có thể được chạy thủ công ở thời điểm ít traffic và hoàn tất 8s, nhưng group interval là 10s và lúc peak query hết 15s. Query UI pass là **functional evidence**, chưa phải **performance/SLO evidence**. Cần đo distribution trong nhiều chu kỳ, kiểm missed Counter và resource contention.

### 20.2. Đừng tối ưu bằng cách che metrics

Nếu CPU tăng vì rule expression có cardinality lớn, **drop self-metrics hoặc tắt alerts về missed** không làm engine chạy nhanh hơn. Tối ưu query/series trước, sau đó thay interval theo yêu cầu freshness; không dùng “im lặng cảnh báo” làm phương án vận hành.

## 21. Tối ưu PromQL trước khi tăng evaluation interval

Nhóm chạy chậm thường do một hoặc vài expressions dùng quá nhiều samples hoặc tạo quá nhiều labelsets. Ưu tiên đo **expression nào** chiếm duration và **series population** của nó trước khi tăng interval.

### 21.1. Bad pattern: `rate` trên từng series rồi giữ quá nhiều nhãn

```promql
# Query có thể giữ hàng triệu chuỗi nếu mỗi Pod/route/code đều tồn tại.
rate(
  http_requests_total{
    namespace=~".+",
    route=~".*"
  }[30m]
)
```

Nếu mục tiêu là tổng request rate theo service, nên tập trung:

```promql
sum by (namespace, service) (
  rate(
    http_requests_total{
      namespace="checkout"
    }[5m]
  )
)
```

**Không thay mọi regex bằng exact match mà bỏ nhu cầu business**: chỉ giữ scope và dimensions thật sự cần. Ngoài ra, khi cần Counter rate phải tính `rate` **trước** `sum` để xử lý resets từng source series.

### 21.2. Bad pattern: subquery lồng quá sâu

```promql
max_over_time(
  (
    sum by (service) (
      rate(http_requests_total[5m])
    )
  )[30d:10s]
)
```

Đây là ví dụ **rủi ro hiệu năng**: range 30 ngày với resolution 10s có rất nhiều evaluation steps dù query syntax hợp lệ. Không nên copy chạy trên production. Tính toán minh họa:

```text
30 ngày = 2.592.000 giây.
Resolution 10 giây → khoảng 259.200 bước subquery.
Mỗi bước còn chạy rate[5m] trên raw source data.
```

Nếu business cần cực đại của **service request rate theo ngày**, có thể tạo recording rule theo service đã aggregate, chọn resolution hợp lý hoặc query history trong backend có capacity phù hợp; không ép rule 30s phải quét dữ liệu 30 ngày liên tục.

### 21.3. Recording rule không tự miễn phí

```yaml
groups:
  - name: service-traffic-aggregates
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )
```

Recording rule giúp dashboards truy vấn nhanh hơn **sau khi output được tính**, nhưng mỗi evaluation vẫn gây CPU/memory/TSDB writes. Nếu tạo một recording rule theo `pod,route,method,code,user_id`, nó còn có thể làm TSDB cardinality tăng. Giảm **chiều không cần thiết** và xem output samples/churn.

## 22. Chia nhóm theo SLA và phụ thuộc, không chia tùy tiện

Giả sử trong một group có:

```text
Rule 1: tính HTTP request rate   0,5s
Rule 2: tính latency p95        18s
Rule 3: tính error ratio        0,2s
Rule 4: alert SLO              0,4s
Group interval: 10s
```

Nhóm này khó đáp ứng lịch nếu phải chạy tuần tự: riêng `p95` đã tốn 18s. Một hướng cải tiến:

- **Group `slo-fast`**, interval 30s: traffic, error rate, SLO alert cần kịp thời.
- **Group `latency-aggregates`**, interval 1m hoặc 2m: p95 nặng với business SLO cho phép.
- **Giữ rule dependencies rõ ràng**: nếu alert dùng output của recording rule, đặt trong cùng group theo thứ tự khi cần semantics “cùng evaluation time”; nếu tách groups phải chấp nhận độ trễ/đồng bộ không chắc chắn.

**Không hứa tách nhóm sẽ giảm tổng CPU:** tổng số query và output vẫn có thể tương tự. Nhưng nó có thể cô lập nhóm chậm và tạo lịch riêng phù hợp độ tươi của mỗi tín hiệu.

### 22.1. Groups có thể thực thi song song

Theo tài liệu Prometheus, **các groups có thể chạy đồng thời**, còn rules **trong một group** chạy tuần tự theo mặc định. Tính năng thử nghiệm `--enable-feature=concurrent-rule-eval` cho phép chạy **các rules độc lập** trong cùng group song song khi được hệ thống nhận diện là không phụ thuộc nhau; giới hạn concurrency theo cờ `--rules.max-concurrent-evals` ở các phiên bản hỗ trợ.

```text
Mặc định:
  group A: rule 1 → rule 2 → rule 3
  group B: rule X → rule Y  (có thể song song với group A)

Feature concurrent-rule-eval:
  rule 1 ──┐
  rule 2 ──┼─ song song NẾU độc lập theo analyzer
  rule 3 ──┘
```

**Cẩn thận:** tăng concurrency có thể giảm duration của một group nhưng tăng **áp lực PromQL engine, TSDB query concurrency, CPU và memory**. Không bật tính năng thử nghiệm hoặc tăng `--query.max-concurrency` trên production chỉ vì một dashboard có tỷ lệ duration/interval cao; cần benchmark và rollback.

### 22.2. Những rules có dependency

```yaml
groups:
  - name: checkout-slo
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
      - alert: CheckoutTrafficTooLow
        expr: checkout:http_requests:rate5m{service="checkout"} < 1
        for: 5m
```

Rule sau phụ thuộc output của rule trước; Prometheus duy trì thứ tự đúng theo semantics group. Nếu chia chúng sang hai groups khác nhau, **không có guarantee cùng slot/group evaluation**; alert có thể đọc output cũ hoặc stale. Chỉ tách khi business chấp nhận độ trễ và có kiểm chứng.

## 23. `query_offset` dùng cho dữ liệu đến muộn, không giảm thời gian query

Một nhóm rule đánh giá lúc 12:00 nhưng dữ liệu scrape/remote ingest của 11:59:55 chưa tới đầy đủ, khiến expression rỗng hoặc đánh giá trên samples thiếu. `query_offset` cho phép đánh giá biểu thức ở **mốc thời gian lùi lại**:

```yaml
groups:
  - name: delayed-ingest-slo
    interval: 1m
    query_offset: 2m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

Với `query_offset:2m`, scheduler vẫn đánh giá theo interval 1m, nhưng query evaluation time được dịch lùi 2 phút (theo semantics hiện hành). Điều này có thể tăng khả năng có đủ samples khi nguồn ingest có latency, **đổi lại output trễ theo thời gian**.

### 23.1. Cạm bẫy về freshness

Nếu team đo:

```promql
time() - timestamp(job:http_requests:rate5m)
```

thì kết quả có thể lớn hơn trong mô hình `query_offset` dù rule manager **đang chạy đúng nhịp**, vì timestamp evaluation của output có thể bị lùi theo offset. Để kiểm **lịch chạy rule engine**, xem `prometheus_rule_group_last_evaluation_timestamp_seconds` và missed Counter; để kiểm **độ tươi business series**, so timestamp output và data arrival policy.

### 23.2. Không dùng offset để che timeout

`query_offset` có thể giúp đúng thời điểm dữ liệu, nhưng không trực tiếp làm một biểu thức `histogram_quantile` có cardinality cực cao chạy nhanh hơn. Nếu duration vượt interval vì CPU/TSDB pressure, sửa query, giảm series và xử lý capacity thay vì tăng offset.

### 23.3. Chỉ áp offset đúng nhu cầu

Không đặt `global.rule_query_offset: 10m` cho toàn bộ rules chỉ vì một remote ingestion pipeline chậm, vì alerting critical sẽ dựa trên dữ liệu cũ. Nhóm thường cần chậm và nhóm SLO realtime nên có **policy độc lập**.

## 24. Rule output `limit` có thể tạo failure dù query hợp lệ

Prometheus rule group hỗ trợ `limit` cho **số series do recording rule xuất** hoặc **số alert instances do alerting rule tạo**, khi version hỗ trợ:

```yaml
groups:
  - name: checkout-high-cardinality
    interval: 1m
    limit: 1500
    rules:
      - record: checkout:requests_by_route:rate5m
        expr: |
          sum by (service, route, code) (
            rate(http_requests_total{service="checkout"}[5m])
          )
```

Nếu evaluation cố tạo 2.000 series trong khi limit là 1.500, theo Prometheus docs **toàn bộ output của rule ở evaluation đó bị loại**, evaluation được ghi lỗi; đây **không phải** thao tác lấy top 1.500 series. Với alerting rule vượt limit, các alert states của rule còn có thể bị cleared theo semantics tài liệu.

### 24.1. Vì sao limit không phải cách cắt cardinality chủ động?

- Output có thể rỗng đột ngột khi số series vượt ngưỡng.
- Rule evaluation failures tăng, nhưng không nhất thiết duration vượt interval.
- Nếu group chứa critical alerts, việc đặt limit không đúng có thể làm mất alert state.
- Không có stale markers như một evaluation bình thường khi gặp limit error, dễ gây hiểu nhầm với data stale/no-data.

**Guardrail có ích khi được thiết kế**, nhưng phải kèm alert on rule failures, cardinality inventory và policy on-call. Không tăng limit vô hạn khi nguồn đột nhiên tăng `route=user-defined URL`.

### 24.2. Tối ưu thiết kế labels

Thay vì:

```promql
sum by (service, pod, instance, route, method, code) (
  rate(http_requests_total[5m])
)
```

nếu chỉ cần tỷ lệ lỗi cấp service:

```promql
sum by (service, code) (
  rate(http_requests_total[5m])
)
```

Tuy nhiên việc bỏ Pod dimension khiến không thể drill-down ở output đó; giữ raw metrics local retention đủ cho điều tra. Cần quyết định theo SLO, không làm mất dữ liệu cần thiết chỉ để dashboard rule group duration đẹp hơn.

## 25. Query timeout, max samples và OOM: ba nguyên nhân khác nhau

Prometheus có những flags ở Server mode, ví dụ:

```text
--query.timeout
--query.max-samples
--query.max-concurrency
--rules.max-concurrent-evals (khi dùng concurrent-rule-eval)
```

**Kiểm tra `prometheus --help` theo version**, không dùng những giá trị default trong bài như SLA. Cả ba áp lực có dấu hiệu khác nhau:

| Vấn đề | Biểu hiện | Quyết định |
|---|---|---|
| Query mất nhiều thời gian | Duration tăng, timeout errors | Tối ưu expression, giảm data scanned |
| Query cần quá nhiều samples | PromQL error vượt `max-samples` | Giảm cardinality/window/subquery steps |
| Quá nhiều concurrent queries | Queue/timeout, CPU/RSS cao | Cân bằng concurrency, budget, tách workloads |
| Process OOM/restart | Self-metrics mất/reset Counter | External monitor + heap/memory investigation |
| TSDB append/storage errors | Query có thể thành công nhưng ghi recording output fail | WAL/disk/TSDB error logs, quyền filesystem |

### 25.1. Không tăng timeout làm giải pháp đầu tiên

Nếu group interval 30s nhưng rule cần 40s, tăng `--query.timeout` từ 2m lên 5m chỉ cho phép nó chạy **lâu hơn**, có thể còn missed nhiều kỳ hơn. Muốn đảm bảo freshness, phải giảm chi phí query hoặc thay chính sách interval với đánh giá tác động.

### 25.2. Đo áp lực hạ tầng

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
process_resident_memory_bytes
```

```promql
rate(process_cpu_seconds_total[5m])
```

Đây là **các dấu hiệu hỗ trợ**, không xác định duy nhất nguyên nhân rule duration. `process_cpu_seconds_total` là tổng CPU time của process; `rate` có thể lớn hơn 1 core. RSS không tách riêng chi phí rules vs scrape/TSDB; phải so lịch workload/Query logs/profile.

## 26. Alert path và notification path cần dashboard khác nhau

Một alerting rule có thể:

1. Được đánh giá thành công và chuyển sang `firing`.
2. Prometheus gửi alert qua notification queue tới Alertmanager.
3. Alertmanager group/dedup/route tới PagerDuty/email/webhook.

Nếu alert `firing` trên `/api/v1/alerts` nhưng người trực không nhận được notification, **đừng kết luận rule evaluation failure** trước khi kiểm notification path.

### 26.1. So sánh tình huống

| Tình huống | Rule engine | Alert state | Alertmanager |
|---|---|---|---|
| PromQL timeout | Failure có thể tăng | State chậm/không cập nhật | Có thể không nhận alert mới |
| Group missed vì chậm | Missed tăng | Có thể pending/firing trễ | Đến muộn do upstream |
| Expression thành công trả empty | Không tăng failure | Có thể inactive | Không có alert để gửi |
| Alert đã firing, notification HTTP 500 | Rule health có thể OK | Vẫn firing | Send failed/retry |
| Alertmanager cluster split-brain | Rule health có thể OK | Vẫn firing | Có thể duplicate notifications |
| Prometheus chết hoàn toàn | Không có evaluation mới | Local state không được cập nhật | Không có alerts mới từ process |

### 26.2. Mẫu query về trạng thái firing

```promql
ALERTS{alertstate="firing"}
```

`ALERTS` là synthetic series mà Prometheus tạo từ alerting rules (trong các điều kiện tương ứng), không phải metric tự chứng minh notification đã tới người nhận. Khi alert bị giải quyết hoặc rule không đánh giá, nó có thể stale/biến mất tùy lifecycle. Để kiểm nhận thông báo, xem **Alertmanager metrics/logs, receiver delivery và downstream acknowledgement**.

### 26.3. Không nhầm `for` với evaluation interval

`for:5m` là khoảng thời gian điều kiện phải duy trì để alert firing; nó không yêu cầu rule group chạy mỗi 5m. Group chạy 30s có thể quan sát điều kiện nhiều lần trong 5m. Khi group đánh giá bị bỏ lỡ, tiến trình alert state/notification timing có thể bị ảnh hưởng; không giải quyết bằng cách giảm `for` tùy tiện nếu còn false positives.

## 27. Recording output freshness và hiệu ứng dây chuyền

Một recording rule:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (service) (
      rate(http_requests_total[5m])
    )
```

được đánh giá mỗi 30s. Nếu group bỏ lỡ các kỳ 12:00:30, 12:01:00, 12:01:30 thì **không có output mới ở các kỳ đó**. Consumer query:

```promql
time() - timestamp(service:http_requests:rate5m)
```

giúp nhìn tuổi **series sample được chọn**, nhưng không chứng minh tất cả services vẫn đầy đủ; một service biến mất có thể hoàn toàn không xuất hiện trong vector. Kết hợp expected inventory và group rules health.

### 27.1. Freshness từ raw source và từ recording output

| Điểm đo | Nếu stale | Gợi ý nguyên nhân |
|---|---|---|
| Raw `http_requests_total` | Scrape/target/ingest bị lỗi | Điều tra exporter/scrape manager |
| Rule self-metrics last evaluation | Group quá chậm/hang/ngừng | Điều tra rule manager |
| `service:http_requests:rate5m` | Rule missed/empty/error | Điều tra rule expression/scheduler |
| Global Grafana datasource | Backend remote write/query lag | Điều tra remote queue/tenant/read path |

Nếu raw healthy, group missed tăng và recording output stale, ưu tiên rule engine; nếu raw đã stale từ trước, group vẫn có thể evaluate đúng lịch nhưng trả empty.

### 27.2. Tránh false zero

Không dùng:

```promql
service:http_requests:rate5m or vector(0)
```

để “sửa No data” một cách chung chung. Khi missing một service, fallback zero **có thể che mất hệ giám sát**, khiến SLO lỗi trông tốt giả. Chỉ zero-fill khi semantics thật sự là **0 sự kiện** và có tín hiệu xác nhận nguồn vẫn healthy.

## 28. Phân biệt local TSDB, remote write và rule evaluation

Prometheus Server có thể scrape và ghi samples local dù `remote_write` thất bại, vì sender queue đi riêng. Một rule group đọc local TSDB vẫn có thể evaluate đúng lịch khi remote backend lỗi. Ngược lại, nếu rule chạy trên hệ remote Ruler truy vấn backend có ingest lag, lỗi remote backend có thể ảnh hưởng trực tiếp query evaluation.

```text
Local Prometheus Server:
  scrape → local TSDB → rule manager → recording outputs / alerts
                  └→ remote_write queue → long-term backend

Remote ruler/backend:
  remote query / storage → ruler manager → alerts/recordings
```

Vì vậy, khi thấy `prometheus_rule_evaluation_failures_total` tăng trên Prometheus Server local, **không tự đổ lỗi remote write 5xx** nếu rules không đọc remote data. Với remote ruler, lấy metrics/labels và logs đúng thành phần thực hiện rule evaluation.

### 28.1. Quy tắc ưu tiên nguồn sự thật

1. Xác định **rule engine nào** đánh giá rule (local Server hay remote Ruler).
2. Xác định **nguồn series** mà expression đọc tại timestamp evaluation.
3. Xác định **self-metrics của đúng process** đó.
4. Đối chiếu errors/missed/duration với TSDB/query/backend health.
5. Kết luận dựa trên causal evidence, không dựa trên việc các thành phần dùng chung chữ “Prometheus”.

## 29. Bài thực hành A — tính headroom và cảnh báo chậm

Một Prometheus có ba rule groups:

| Group | Interval | Duration lần cuối | Duration/interval |
|---|---:|---:|---:|
| `traffic-fast` | 30s | 8s | 0,267 |
| `latency-slo` | 30s | 28s | 0,933 |
| `capacity-long` | 5m | 95s | 0,317 |

### 29.1. Câu hỏi

1. Nhóm nào có **tỷ số duration/interval cao nhất**?
2. Nhóm nào có **wall-clock duration lớn nhất**?
3. Nếu đặt cảnh báo `duration/interval > 0.8` trong 10 phút, có thể báo group nào?
4. Nếu `latency-slo` thỉnh thoảng mất 40s, điều gì có thể xảy ra?
5. Có thể tăng interval của tất cả groups lên 5m để mọi cảnh báo “xanh” không?

### 29.2. Đáp án

1. `latency-slo`: `28/30≈0,933`, nguy cơ cao dù chưa chắc đã missed.
2. `capacity-long`: 95s là duration tuyệt đối cao nhất, nhưng `95/300≈0,317`; nó còn headroom theo lịch.
3. `latency-slo` **nếu** tỷ lệ quan sát vẫn >0,8 trong đủ 10 phút. Một mẫu đơn lẻ >0,8 không đủ nếu `for:10m`.
4. 40s > 30s có thể chồng lên slot kế tiếp, làm `prometheus_rule_group_iterations_missed_total` tăng và output có gap.
5. Không nên, vì các SLO alerts cần chạy gần realtime; đổi interval phải cân nhắc detection latency và alert `for`.

### 29.3. Query lab

```promql
topk(
  3,
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
```

**Tiêu chí đạt:** học viên giải thích vì sao **95s duration chưa chắc xấu hơn 28s** nếu interval khác nhau; đánh giá cả relative headroom và absolute user-facing freshness.

## 30. Bài thực hành B — phân biệt failure counter và missed counter

Cho bốn tình huống:

```text
A. Một rule query lỗi "many-to-many matching not allowed" sau 0,01s.
B. Một rule group chạy 65s với interval 30s và kết thúc thành công.
C. Một rule evaluate thành công nhưng trả empty vector.
D. Prometheus process A chết trong 10 phút.
```

| Tình huống | Rule evaluation failures? | Rule group missed? | Cần thêm gì? |
|---|---|---|---|
| A | Có thể tăng (rule error) | Không bắt buộc | API `health/lastError`, query semantics |
| B | Có thể **không** tăng | Có thể tăng khoảng 1–2 kỳ | Group duration, missed delta, output freshness |
| C | Thường không tăng | Không bắt buộc | Kiểm raw series/expected output |
| D | Không có process để tăng counters | Không có self-metrics live | External `up`/absence/heartbeat |

**Không dùng riêng “failures_total không tăng” làm chứng cứ rules đang chạy khỏe**, vì B và D có thể xảy ra.

### 30.1. Bảng số giả định

```text
Trong 30 phút:
  scheduled group iterations = 60
  missed group iterations = 6
  rules trong group         = 4
  rule evaluations thực     = (60 - 6) × 4 = 216
  failed rule evaluations   = 3
```

**Giả định:** mỗi kỳ được thực thi đều đánh giá đủ bốn rules đúng một lần; trong đời thực, một số rules có thể bị skip/abort hoặc group có thay đổi, nên `216` là phép tính minh họa.

Tính:

```text
Missed ratio = 6/60 = 10%
Failure ratio (trên evaluations thực) = 3/216 ≈ 1,389%
```

Hai tỷ lệ này **không cộng** thành “11,389% lỗi” vì **denominators khác nhau**. Một hệ có missing schedule 10% và failure 1,389% cần điều tra cả hiệu năng và correctness.

## 31. Bài thực hành C — unit test biểu thức, không giả nhận test scheduler

Một recording rule tối thiểu:

```yaml
# /lab/service.rules.yml
groups:
  - name: test-service
    interval: 1m
    rules:
      - record: service:lab_requests:rate5m
        expr: |
          sum by (service) (
            rate(lab_requests_total[5m])
          )
```

Promtool test file:

```yaml
# /lab/service.rules.test.yml
rule_files:
  - /lab/service.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'lab_requests_total{service="checkout",pod="a"}'
        values: '0+60x6'
      - series: 'lab_requests_total{service="checkout",pod="b"}'
        values: '0+30x6'

    promql_expr_test:
      - expr: 'service:lab_requests:rate5m{service="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'service:lab_requests:rate5m{service="checkout"}'
            value: 1.5
```

**Cách tính:** Pod A tăng 60 requests/phút = 1 req/s; Pod B tăng 30/phút = 0,5 req/s; tổng là **1,5 req/s**.

Kiểm tra trong lab có `promtool`:

```bash
promtool check rules /lab/service.rules.yml
promtool test rules /lab/service.rules.test.yml
```

### 31.1. Điều mà bài test chứng minh

- YAML rule syntax hợp lệ.
- Biểu thức `sum by(service)(rate(...[5m]))` tạo output và labels mong đợi với synthetic samples.
- Không cần chạy production exporter/TSDB để kiểm một số lỗi logic phổ biến.

### 31.2. Điều mà bài test **không** chứng minh

`promtool test rules` không chạy **rule manager runtime** trên hạ tầng production, không đo CPU saturation, deadline scheduling, mạng Alertmanager hay missed group iterations khi concurrent load. Vì vậy **test PASS không thay** canary runbook với self-metrics thực.

### 31.3. Ca test bổ sung nên thiết kế

1. Counter reset ở Pod A → `rate` trước `sum` vẫn có tốc độ hợp lý.
2. Target biến khỏi input → expression trả empty hay zero theo đúng policy.
3. Two services khác nhau → output giữ đúng `service` label.
4. Một route high cardinality → expression tổng hợp không giữ `route` nếu không cần.
5. Ratio 5xx nên tổng numerator/denominator, không trung bình ratios.
6. Histogram p95 phải gộp classic buckets theo `le` trước khi dùng `histogram_quantile`.

## 32. Bài thực hành D — kiểm tra rule-engine metrics thật qua API

Trong **lab đã có Prometheus và ít nhất một rule group**, đọc:

```bash
curl -sS http://127.0.0.1:9090/metrics
```

Tìm các families:

```text
prometheus_rule_group_interval_seconds
prometheus_rule_group_last_duration_seconds
prometheus_rule_group_last_evaluation_timestamp_seconds
prometheus_rule_group_iterations_missed_total
prometheus_rule_evaluation_failures_total
```

Sau đó:

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_rule_group_last_duration_seconds / prometheus_rule_group_interval_seconds'

curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=increase(prometheus_rule_group_iterations_missed_total[15m])'

curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=increase(prometheus_rule_evaluation_failures_total[15m])'
```

Nếu self-scrape chưa tạo đủ samples, `increase` trên 15 phút **có thể rỗng**; không kết luận không có lỗi. Để test tổng quát, để rule manager chạy đủ vài chu kỳ, kiểm Counter raw và `HELP/TYPE`.

### 32.1. Chứng minh một lần thành công nhưng output empty

Trong lab, tạo một expression hợp lệ chọn metric cố ý không tồn tại:

```promql
sum(rate(lab_nonexistent_counter_total[5m]))
```

Nó có thể trả empty vector mà **không tăng rule evaluation failure**. Khi muốn cảnh báo data absence, cần biểu thức/expected inventory thích hợp:

```promql
absent(lab_nonexistent_counter_total)
```

**Không chạy trên production để “tạo failure”**: bài này chỉ kiểm logic của no-data. Nếu tạo alert `absent` trong lab, dùng Alertmanager sandbox hoặc nhãn test để không page người trực thật.

## 33. Bài thực hành E — quan sát đổi interval không phải tối ưu CPU

Ban đầu:

```text
Rule group interval: 30s
Average duration: 12s
Estimated schedule occupancy: 12/30 = 40%
```

Thay thành:

```text
Rule group interval: 60s
Average duration vẫn ~12s
Estimated occupancy: 12/60 = 20%
```

### 33.1. Câu hỏi

1. Occupancy theo **lịch group** có giảm không? Có, từ 40% xuống 20% trong giả định duration tương tự.
2. Một query riêng có chạy nhanh hơn không? **Không**, duration vẫn 12s.
3. Tần suất cập nhật recording outputs thế nào? **Giảm một nửa**, từ ~2/phút xuống ~1/phút.
4. Alert có thể phát hiện sự kiện muộn hơn không? Có, tùy `for`/evaluation scheduling.
5. Rule CPU average trên process có giảm không? **Có thể** vì giảm số lần chạy query, nhưng phải đo; nếu query kết quả/cache/cardinality thay đổi, không suy tuyến tính.

**Kết luận:** tăng interval là **trade-off giữa chi phí và freshness**, không phải tối ưu biểu thức. Ưu tiên đo và sửa query trước, đồng thời phân loại rules critical/low-priority.

## 34. Bài thực hành F — cảnh báo self-monitoring không phát khi engine chết

**Tình huống:** Prometheus A tự scrape chính nó và có alert:

```yaml
- alert: RuleEngineStale
  expr: |
    time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 180
  for: 1m
```

Sau đó process A bị dừng. Điều gì xảy ra?

**Đáp án:**

1. A không còn evaluate rule trên; **không có alert mới** từ A.
2. Self-metrics endpoint cũng không reachable; A không thể gửi `up=0` cho chính nó.
3. External Prometheus B (nếu đang scrape A và còn hoạt động) thấy `up{job="monitored-prometheus",instance="prometheus-a:9090"}=0`.
4. B có thể phát `PrometheusInstanceUnreachable` qua Alertmanager độc lập.
5. Nếu A biến khỏi service discovery, cần expected inventory/absence thay vì chỉ `up==0`.

**Không thực hiện shutdown process production để thử** khi chưa có phê duyệt/rollback và cơ chế dự phòng. Trong lab có thể dừng process A đã khởi chạy thủ công, ghi T_fail/T_detect/T_recover, rồi phục hồi an toàn.

### 34.1. Giới hạn một HA pair

Hai Prometheus A/B scrape cùng targets nhưng tự giám sát chéo nhau giúp chịu lỗi một process. Tuy nhiên nếu cả A/B cùng bị lỗi config hoặc mất cả AZ, không còn rule engine để phát cảnh báo. Một **monitor ở failure domain khác** hoặc dead-man-switch mới giúp phát hiện shared failure.

## 35. Bài thực hành G — phát hiện một group mất vì reload

Giả sử deployment có ba expected groups:

```text
service-traffic
service-latency
service-alerts
```

Sau change, group `service-alerts` vô tình bị xóa khỏi rule file nhưng config reload vẫn thành công. Query:

```promql
sum(
  increase(prometheus_rule_evaluation_failures_total[10m])
)
```

có thể vẫn = 0. Query:

```promql
sum(
  increase(prometheus_rule_group_iterations_missed_total[10m])
)
```

cũng có thể = 0. Nhưng **group quan trọng không còn tồn tại**, vì vậy cả hai counters không đủ phát hiện.

### 35.1. Biện pháp đúng

- Kiểm `/api/v1/rules` và so group inventory expected/observed.
- Với một group cố định, có thể dùng `absent` selector theo `rule_group`:

```promql
absent(
  prometheus_rule_group_interval_seconds{
    job="monitored-prometheus",
    rule_group="/etc/prometheus/rules/alerts.yml;service-alerts"
  }
)
```

- Kiểm `prometheus_config_last_reload_successful`, nhưng **reload PASS không bảo đảm danh sách groups đúng**.
- Quản lý rule inventory bằng GitOps/review và quy tắc rollout, để group “disappear” được ghi nhận.

**Chú ý:** khi đổi file path/group name hợp lệ, `absent` cũ sẽ fire. Cập nhật inventory cùng deployment để tránh cảnh báo sai, nhưng không tắt coverage alerts mà không thay thế.

## 36. Runbook A — `prometheus_rule_evaluation_failures_total` tăng

**Triệu chứng:** `increase(prometheus_rule_evaluation_failures_total[5m]) > 0` cho instance/group.

### 36.1. Quy trình chẩn đoán

1. **Xác định instance**: selector `job/instance/prometheus_replica` đúng, không phải metrics từ remote Ruler khác.
2. **Xác định group**: đọc `rule_group` label (file/group), mở `/api/v1/rules` tại chính instance đó.
3. **Xem `health` và `lastError`** của individual rules; lưu message đã che thông tin nhạy cảm.
4. **Phân loại lỗi**: syntax/query runtime, many-to-many matching, max samples, timeout, TSDB append, rule output limit.
5. **Tái hiện PromQL an toàn**: query trong lab/canary hoặc chọn range/time nhỏ phù hợp, không vô ý tạo thêm overload production.
6. **Kiểm dữ liệu nguồn**: raw metric có labels/timestamps đúng không? Đổi metric type/bucket schema gần đây không?
7. **Kiểm CPU/RSS/TSDB** nếu rule timeout hay append error; so failed tăng với latency và query logs.
8. **Sửa nguyên nhân gốc**: selector/cardinality, vector matching, units/rules limit hoặc storage.
9. **Kiểm phục hồi**: failures Counter **không phải quay về 0** (nó là Counter); chỉ cần `increase(failures[5m])` ngừng tăng và rule API `health=ok` trở lại.
10. **Xác nhận output**: recording series mới có timestamp đúng, alerts/notifications hoạt động theo SLO.

### 36.2. Ví dụ many-to-many matching

Nếu rule:

```promql
rate(requests_total[5m])
  * on (service) group_left (team)
  service_info
```

và `service_info` có nhiều series cùng `service` (ví dụ mỗi instance một series), phép join có thể gây **many-to-many matching error**, dù dữ liệu thô vẫn khỏe. Phải xác định **uniqueness của join keys** hoặc aggregate/deduplicate `service_info` theo contract, không giải bằng việc tăng `evaluation_interval`.

### 36.3. Lỗi rule output limit

Khi group limit bị vượt, giảm cardinality của output hoặc điều chỉnh limit **có kiểm soát** với capacity estimate. Đừng gỡ `limit` mà không điều tra vì có thể chuyển từ mất output sang OOM toàn Prometheus.

### 36.4. Điều kiện đóng incident

```text
Rule API lastError đã hết hoặc thay bằng trạng thái OK.
Failures rate trở về 0 trong cửa sổ giám sát phù hợp.
Không còn missed iterations mới.
Duration headroom chấp nhận được.
Recording output/alert states có sample/notification đúng.
Root cause và remediation được ghi lại.
```

Nếu rule vẫn không output nhưng failures=0, chuyển sang **Runbook C**; đừng kết luận incident đã hết chỉ vì Counter failure ngừng tăng.

## 37. Runbook B — missed iterations hoặc duration/interval cao

**Triệu chứng:** group `missed_total` tăng; hoặc tỷ lệ `last_duration_seconds / interval_seconds` duy trì >0,8.

### 37.1. Theo dõi thay đổi

```promql
increase(
  prometheus_rule_group_iterations_missed_total[30m]
)
```

```promql
topk(
  5,
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
```

Đặt cùng timeline với CPU usage, Head series, TSDB samples appended, query API load và config changes. Nếu `rule_group` là `file;name`, xem group đúng tại Rules API để tìm **expression có duration lâu**.

### 37.2. Ưu tiên điều tra

1. Có một rule mới/đổi expression gần thời điểm duration tăng không?
2. Cardinality metrics/labels có tăng không? Một Pod/route tạo bao nhiêu series?
3. Có regex match rộng, long range, subquery resolution quá nhỏ, many-to-many join không?
4. Rule group có quá nhiều independent rules làm tăng wall-clock không?
5. Query CPU/RSS/GC/WAL/I/O có contention với scrape/compaction không?
6. Query timeout và max-samples có thường xuyên đạt ngưỡng không?
7. Bản Prometheus nào đang chạy; có experimental concurrency feature enabled không?
8. Group interval có phù hợp nhu cầu SLO thực tế không?

### 37.3. Thứ tự remediation ưu tiên

1. **Rollback một rule mới gây sự cố** nếu có bằng chứng, không restart liên tục.
2. Giảm query cost: filter đúng labels, aggregate sớm, tránh subquery quá dài.
3. Loại labels quá chi tiết khỏi recording outputs khi use case không cần.
4. Tách nhóm low-priority/chậm để critical alerts không phụ thuộc chung scheduler.
5. Benchmark với dữ liệu tương đương sản xuất và quan sát duration distribution.
6. Chỉ tăng group interval nếu độ trễ alerts/recording data cho phép.
7. Cân nhắc thêm CPU/memory và query concurrency với đo lường/rollback.

**Không dùng `for:30m` của self-alert để che missed kéo dài**, vì nhóm có thể đã bỏ hàng chục kỳ quan trọng trước khi cảnh báo được gửi.

### 37.4. Đánh giá hiệu quả

```text
Trước: group interval 30s, last duration 29s, missed +6/30m.
Sau:   group interval 30s, last duration 8s, missed +0/30m.
```

Đây là **mục tiêu ví dụ**; không tuyên bố đạt nếu chỉ đo một lần sau deploy. Kiểm output freshness, CPU/memory và các alert SLO consumers, vì giảm duration bằng cách bỏ quan trọng labels/rules cũng là một thay đổi nghiệp vụ.

## 38. Runbook C — output rỗng nhưng không có evaluation failures

**Triệu chứng:** `prometheus_rule_evaluation_failures_total` không tăng; group duration thấp; recording metric hoặc alert không xuất hiện.

### 38.1. Cây chẩn đoán

```text
Group có còn trong /api/v1/rules không?
  ├─ Không → rule_files/reload/inventory/path/group name
  └─ Có
      ├─ Rule health err? → Runbook A
      └─ Rule health ok
          ├─ Query expression trả empty? → raw series/labels/time range
          ├─ Query trả 0 nhưng alert có "> 0"? → điều kiện sai theo nghiệp vụ
          ├─ Query có data, recording output stale? → append/group timing
          └─ Output có ở local nhưng Grafana không? → datasource/remote lag
```

### 38.2. Dữ liệu thiếu ≠ giá trị bằng 0

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Nếu metric nguồn absent, biểu thức có thể trả empty vector. Trong một service không có HTTP requests thật, Counter samples có thể vẫn tồn tại với giá trị không đổi và `rate` trả 0. Chỉ alert khi điều kiện **no traffic** đúng policy/expected inventory; không dùng `or vector(0)` cho mọi nguồn để làm dashboard đẹp.

### 38.3. Điều tra recording dependency

Nếu alert rule dùng `service:http_requests:rate5m`, hãy query trực tiếp recorded output và raw expression tại cùng timestamp (có xét `query_offset`) để xác định chuỗi nào mất. Nếu raw healthy, output stale và group missed tăng thì lỗi scheduler; nếu group success nhưng expression empty, lỗi là input/selector/semantics.

## 39. Runbook D — rules khỏe nhưng alerts không tới người nhận

**Triệu chứng:** Rules API hiển thị alert `firing`, evaluations/missed Counters khỏe, nhưng PagerDuty/email/webhook không nhận.

1. Xác nhận alert có trong `/api/v1/alerts` của **đúng Prometheus Server**.
2. Xác nhận Alertmanager targets được cấu hình, reachable, không bị auth/TLS lỗi.
3. Kiểm notification queue, `prometheus_notifications_*` metrics và logs ở Prometheus theo version.
4. Kiểm Alertmanager API/peering, silences, inhibition, grouping và route matching.
5. Kiểm receiver integration credentials/quota/status và logs gửi.
6. Với Prometheus HA replicas, kiểm alert identity (có khác replica external label ngoài ý định không?).
7. Kiểm alert test có `for`/`keep_firing_for` và evaluation offset đúng semantics.
8. Ghi detection/notification delay, xác định SLA và owner component lỗi.

### 39.1. Vì sao nhóm quy tắc khỏe không chứng minh delivery?

`prometheus_rule_evaluation_failures_total=0` chỉ đo **lỗi đánh giá rules**, không đo **HTTP/webhook delivery failures** tới Alertmanager hay downstream. Cũng vậy, `ALERTS{alertstate="firing"}` là chỉ dấu rule state trong Prometheus, không phải acknowledgement người trực đã nhận alert.

### 39.2. Alertmanager HA không chữa Prometheus rule group missed

Một Alertmanager cluster có thể dự phòng notification routing nhưng nó **không đánh giá PromQL hộ** Prometheus bị tắc. Cần Prometheus HA/evaluator độc lập, rule health monitoring và alert delivery monitoring đúng từng lớp.

## 40. Kiểm chứng thay đổi theo quy trình canary và rollback

### 40.1. Baseline trước thay đổi

| Chỉ số | Thời gian đo | Ý nghĩa |
|---|---|---|
| `last_duration / interval` theo top groups | Ít nhất một chu kỳ tải đại diện | Headroom nhóm |
| `increase(missed_total[30m])` | 30m hoặc lâu hơn | Số kỳ đã bỏ lỡ |
| `increase(failures_total[30m])` | 30m hoặc lâu hơn | Lỗi đánh giá |
| Group `last_evaluation_timestamp` | Gần hiện tại | Độ tươi scheduler |
| Recording output sample age | Theo SLO | Độ tươi dữ liệu dẫn xuất |
| Alert `pending/firing` latency | Ca thử có kiểm soát | Detection delay |
| CPU/RSS/Head series | Cùng cửa sổ | Tài nguyên tổng |
| Rule files/reload status | Đúng release | Inventory và config |

### 40.2. Thay đổi có kiểm soát

1. Review mục tiêu: giảm duration, giảm misses, chữa lỗi query hay đổi deadline?
2. Chạy `promtool check rules`/`check config` với binary phù hợp.
3. Dùng `promtool test rules` để đảm bảo logic expressions không đổi ngoài ý định.
4. Deploy canary **một Prometheus replica hoặc môi trường staging**, không đồng thời thay tất cả HA replicas.
5. Theo dõi rule duration/error/missed và data output sau nhiều group intervals.
6. Nếu tối ưu labels, so output contract/consumers của recording rules.
7. Nếu đổi interval/`for`/`query_offset`, xác nhận detection latency và data freshness mới.
8. Chỉ rollout rộng khi rule accuracy, alerts, resources và missed rate đều đạt mục tiêu.

### 40.3. Rollback khi nào?

- Rule evaluation failures tăng bất thường sau deploy.
- Missed iterations liên tục hoặc độ tươi recording outputs vượt budget.
- Critical alerts không còn được đánh giá/gửi đúng.
- Cardinality/CPU/RSS tăng mạnh, có nguy cơ OOM.
- Kết quả SLO/ratio/latency không còn tương đương baseline do aggregation sai.

**Rollback config không tự khôi phục mọi samples thuộc các kỳ đã missed**. Với recording metrics, một số khoảng trống lịch sử có thể vẫn tồn tại; phải báo cáo **data completeness** và dùng raw source/backend nếu cần phân tích.

## 41. Dashboard tổng hợp cho on-call

Đề xuất một trang dashboard chia thành **bốn cụm tín hiệu**:

| Cụm | Panel | PromQL/kênh |
|---|---|---|
| Availability | External monitor `up` từng Prometheus | `up{job="monitored-prometheus"}` |
| Availability | Số expected groups vs observed | Inventory / Rules API / count group metrics |
| Scheduling | Top 10 duration/interval | `topk(10,last_duration/interval)` |
| Scheduling | Missed iterations 30m theo `rule_group` | `increase(missed_total[30m])` |
| Correctness | Failed rule evaluations 30m | `increase(failures_total[30m])` |
| Correctness | Failure ratio | Errors / attempted rule evaluations |
| Freshness | `time()-lastEvaluation` theo nhóm | Gauge timestamp |
| Freshness | Tuổi recording outputs quan trọng | `time()-timestamp(recorded_metric)` |
| Diagnostics | CPU/RSS/Head series | Process/TSDB self metrics |
| Diagnostics | Config reload, version, rules inventory | `/api/v1/status/config`, `/api/v1/rules` |
| Delivery | Alert firing vs sent/failed notifications | Prometheus/Alertmanager metrics và APIs |

### 41.1. Kiểu dashboard nên tránh

- Chỉ vẽ `prometheus_rule_evaluation_failures_total` **raw Counter** mà không vẽ delta.
- Chỉ vẽ `avg(duration/interval)` trên nhiều Prometheus replicas, che một replica lỗi nặng.
- Dùng một màu xanh khi `count(rule_groups)==0`.
- Chỉ ghi “no data” thành 0 và phát alert `< 1` mà không xét expected inventory.
- Dùng một kỳ đánh giá duy nhất để kết luận tối ưu đã thành công.
- Gộp `prometheus_rule_group_duration_seconds{quantile="0.99"}` thành p99 toàn cluster bằng `avg`.

### 41.2. Chi tiết vận hành cần hiển thị ngay

Trên panel/tooltip nên có **job, instance, rule_group, interval, last duration, time of last evaluation, failure count in window, missed count in window**. On-call cần biết **file/group nào**, **Prometheus replica nào** và **bắt đầu lỗi sau release nào**, thay vì chỉ biết “Rule engine slow”.

## 42. Những ngộ nhận dễ gây lỗi vận hành

| Ngộ nhận | Hiểu đúng |
|---|---|
| “`up=1` nghĩa mọi rules khỏe.” | `up` chỉ kiểm scrape target; rule engine có thể chậm/lỗi |
| “Rule chạy một lần thành công nghĩa không missed.” | Có thể một evaluation thành công nhưng dài hơn interval, làm missed kỳ sau |
| “Missed iteration = failed rule evaluation.” | Missed là kỳ không được chạy; failure là lỗi khi rule đã được thực thi |
| “Rule expression trả empty vector thì Counter failure tăng.” | Empty vector có thể là kết quả hợp lệ |
| “Counter `failures_total=30` nghĩa 30 rules hiện đang lỗi.” | Đó là tổng sự kiện kể từ reset, dùng `increase/rate` |
| “Counter `missed_total=0` nghĩa cả process khỏe.” | Process down/group bị xóa có thể không còn Counter |
| “`last_duration_seconds` là p99 của rule group.” | Là Gauge duration **lần cuối**, không phải distribution |
| “`rule_group_duration_seconds` Summary quantile có thể cộng/avg.” | Quantiles client-side không gộp chính xác |
| “`rate(sum(counter)[5m])` luôn đúng.” | Counter resets phải xử lý trước khi aggregate |
| “Duration 90s luôn xấu hơn 20s.” | Phải so **với interval và SLO freshness** của từng group |
| “Tăng evaluation interval làm query chạy nhanh hơn.” | Nó giảm tần suất, không giảm duration của từng query |
| “Giảm `for` là giải pháp cho missed alert.” | Phải sửa scheduling/query cost trước |
| “Tăng query timeout sẽ ngăn missed.” | Có thể làm group chạy lâu hơn và missed nhiều hơn |
| “`query_offset` làm query chạy nhanh hơn.” | Dịch mốc query về quá khứ để chịu ingest lag; không trực tiếp tối ưu CPU |
| “`limit: 1000` lấy 1000 output series đầu.” | Vượt limit khiến evaluation lỗi và output bị loại |
| “`promtool test rules` chứng minh scheduler runtime không miss.” | Chỉ kiểm logic expressions trên test inputs |
| “`promtool check rules` chứng minh rules runtime khỏe.” | Chỉ kiểm syntax/validation, không đo CPU/TSDB/query cost |
| “`prometheus_config_last_reload_successful=1` nghĩa expected groups đủ.” | Reload thành công vẫn có thể thiếu group do thay danh sách |
| “Một group bị xóa sẽ làm `missed_total` tăng.” | Group không còn scheduled nên Counter có thể biến mất |
| “Self-scrape đủ để báo khi Prometheus chết.” | Process chết không thể tự đánh giá alerts |
| “Alert firing chứng minh notification đã gửi.” | Cần kiểm Alertmanager/send failures/receiver |
| “Rules của Prometheus Agent giống Server.” | Agent mode không cung cấp rule engine local như Server |
| “HA replicas có thể cộng Counter missed trực tiếp.” | Cần `increase` mỗi series rồi tổng, tránh reset/identity confusion |
| “Dashboard no-data phải thay bằng 0.” | Missing monitoring data khác 0 business events |
| “Một nhóm chậm là do CPU luôn.” | Có thể do cardinality, query timeout, TSDB/WAL, remote data lag |
| “Dùng nhiều group luôn giảm tổng chi phí.” | Có thể cải thiện cô lập/timing nhưng tổng query work vẫn tương tự |
| “Bật concurrent-rule-eval luôn tốt.” | Thử nghiệm/tùy version; tăng contention và query concurrency |
| “Remote write 503 chắc làm rule local fail.” | Local rule engine thường đọc local TSDB; remote write sender tách riêng |
| “Không thấy failures trong 5m là đủ chắc khỏe.” | Phải kiểm evaluation progress/missed/freshness và process availability |
| “Group duration ratio >1 tự xác định chính xác mọi missed.” | Metric đo lần cuối; hãy xem Counter missed thực |

## 43. Câu hỏi tự kiểm tra

1. **Prometheus có hai loại rules nào?** Recording và alerting rules.
2. **Rules được tổ chức thành đơn vị scheduling nào?** Rule groups.
3. **Group không khai báo `interval` dùng gì?** `global.evaluation_interval`.
4. **`scrape_interval` có điều khiển lịch rule groups không?** Không, đó là lịch scrape.
5. **`rate(foo[5m])` sử dụng cửa sổ nào?** Năm phút dữ liệu, không phải 5 phút group interval.
6. **Alert `for:2m` có nghĩa group chạy mỗi 2 phút không?** Không.
7. **Khi group chưa xong trước slot sau, điều gì xảy ra?** Slot có thể bị bỏ lỡ; Counter missed tăng.
8. **Metric đếm skipped iterations?** `prometheus_rule_group_iterations_missed_total`.
9. **Metric đếm scheduled iterations kể cả missed?** `prometheus_rule_group_iterations_total`.
10. **Metric đếm lỗi rule evaluations?** `prometheus_rule_evaluation_failures_total`.
11. **Metric đếm attempts/total rule evaluations?** `prometheus_rule_evaluations_total`.
12. **Metric đo duration của group lần cuối?** `prometheus_rule_group_last_duration_seconds`.
13. **Metric thể hiện interval của group?** `prometheus_rule_group_interval_seconds`.
14. **Metric timestamp lần đánh giá gần nhất?** `prometheus_rule_group_last_evaluation_timestamp_seconds`.
15. **Duration 20s/interval 30s cho tỷ lệ?** 66,7%.
16. **Duration 40s/interval 30s có nguy cơ gì?** Missed subsequent group iterations.
17. **Counter `missed_total=100` có nghĩa 100 lần missed trong 5m?** Không, cần `increase(...[5m])`.
18. **Tại sao không lấy tổng raw Counter rồi mới `rate`?** Mỗi Counter có thể reset độc lập.
19. **`increase` có thể ra số thập phân không?** Có, vì extrapolation.
20. **`last_duration_seconds` có phải p95 không?** Không.
21. **Summary quantile p99 có cộng giữa replicas được không?** Không.
22. **Mean duration từ Summary dùng gì?** `rate(_sum)/rate(_count)` khi phù hợp.
23. **Rule trả empty vector có bắt buộc là lỗi không?** Không.
24. **Nếu group bị xóa, failure/missed counters có tăng không?** Không nhất thiết; metrics có thể absent.
25. **Rule inventory xem ở API nào?** `/api/v1/rules`.
26. **Alert trạng thái pending/firing xem API nào?** `/api/v1/alerts` hoặc Rules API phù hợp.
27. **Rule API health ok chứng minh luôn có output không?** Không.
28. **`promtool check rules` kiểm gì?** Syntax/validation file rules.
29. **`promtool test rules` kiểm gì?** Logic rules với synthetic inputs/expected samples.
30. **Hai công cụ trên có đo missed iterations runtime không?** Không.
31. **Rule group vượt `limit` có tạo top-N output không?** Không, evaluation error/output bị loại.
32. **`query_offset:2m` có nghĩa gì?** Đánh giá query tại mốc thời gian lùi 2 phút.
33. **Offset làm duration tự giảm không?** Không.
34. **Các rule groups có thể chạy song song không?** Có, theo scheduling.
35. **Rules trong cùng group có mặc định chạy song song không?** Không, chạy tuần tự theo mặc định.
36. **Feature thử nghiệm cho independent rule concurrency?** `concurrent-rule-eval`.
37. **Vì sao cần canary khi bật concurrency?** Có thể tăng PromQL/TSDB resource contention.
38. **`up=1` có đủ kiểm rule engine khỏe không?** Không.
39. **Prometheus tự alert được khi nó đã chết không?** Không.
40. **Khi process chết, alert quan trọng phải chạy ở đâu?** External monitor/failure domain độc lập.
41. **`time()-last_evaluation_timestamp` đo đơn vị gì?** Giây tuổi của last group evaluation.
42. **Nếu metric đó absent thì tuổi bằng 0?** Không; không có series để tính.
43. **Nếu group interval dài 10m, cảnh báo age >2m có hợp lý không?** Không, cần ngưỡng theo interval/SLO.
44. **Tại sao cần kiểm `prometheus_config_last_reload_successful`?** Biết reload failure, nhưng vẫn cần inventory.
45. **Recording rule có output bị missed có tự được backfill sau restart không?** Không mặc định.
46. **Alert `firing` nhưng không notification phải kiểm gì?** Alertmanager route/send failures/downstream.
47. **Một Counter error reset sau restart nên so sao?** `increase`/`rate` xử lý reset theo từng series.
48. **Muốn biết top group saturation dùng query gì?** `topk(10,last_duration/interval)`.
49. **Muốn biết missed ratio dùng gì?** `increase(missed_total)/increase(iterations_total)` khi mẫu số >0.
50. **Điều kiện nghiệm thu cuối?** Duration/headroom, errors, missed, freshness, rule correctness và notification path đều đạt.

## 44. Checklist production trước khi đánh dấu rule engine khỏe

| Hạng mục | Tiêu chí đạt |
|---|---|
| Xác định process | Đúng Prometheus Server/Ruler instance, không nhầm Agent |
| Rule config | `rule_files` và groups được load đúng |
| Version/flags | Kiểm Prometheus binary, concurrent eval/query limits |
| Syntax | `promtool check rules`, `promtool check config` PASS |
| Logic | `promtool test rules` có test input/reset/no-data |
| Scheduling | Group interval phù hợp freshness SLO |
| Dependencies | Recording outputs và alert rules đặt/tách groups có chủ đích |
| Duration | Theo dõi `last_duration_seconds` và interval |
| Headroom | `duration/interval` không kéo dài gần 1 |
| Missed | `increase(missed_total[window])` ở mức chấp nhận |
| Scheduled | `iterations_total` có tiến độ, mẫu số không absent |
| Failures | `increase(rule_evaluation_failures_total[window])` bình thường |
| Evaluations | `rule_evaluations_total` vẫn tăng khi có rules |
| API health | `/api/v1/rules` có expected groups và không errors |
| Freshness | `last_evaluation_timestamp` phù hợp lịch |
| Raw input | Scrape availability và input series đầy đủ |
| Recorded output | Samples mới/correct labels và timestamps |
| Alert state | Pending/firing đúng test cases |
| Alert delivery | Alertmanager và downstream nhận notifications |
| Missing groups | Có expected inventory và absence checks |
| Self-scrape | `/metrics` của rule engine được scrape |
| External monitor | Có nơi phát hiện khi process/rules tự giám sát chết |
| Query performance | Giới hạn regex/subquery/cardinality, CPU/TSDB budget |
| Rule output limit | Giới hạn có policy và monitor failure |
| Query offset | Dùng vì ingest lag thật, có freshness trade-off rõ |
| Summary histogram | Không tính sai quantiles từ Summary |
| HA replicas | Không che một replica lỗi bằng average |
| Dashboard | Có top groups, failures, missed, freshness, inventory |
| Alert threshold | `for`/windows không che single-event failures |
| Runbook | Biết đi theo lỗi failure/missed/no-data/delivery |
| Canary | Thay đổi được test trên staging/replica nhỏ |
| Rollback | Có quy trình khôi phục config/rules và người chịu trách nhiệm |
| Post-change | Đo nhiều chu kỳ có tải đại diện, không chỉ một điểm |
| Evidence | Ghi thời gian, rule_group, commit/release, before/after |

## 45. Tài liệu tham khảo chính thức

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, `interval`, `limit`, `query_offset`, cảnh báo nhóm đánh giá quá chậm và `rule_group_iterations_missed_total`.
- [Prometheus — Defining alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, annotations, pending/firing.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, `/api/v1/alerts`, `/api/v1/query` và thông tin lỗi/metadata.
- [Prometheus — PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `timestamp`, `absent`, `max_over_time`, `min_over_time`.
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, range selectors, staleness, lookback, query evaluation times.
- [Prometheus — PromQL Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, `sum by`, binary operators và histogram cases.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): test rule expressions qua `promtool test rules`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `check config` và test command-line.
- [Prometheus — Server command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-samples`, `--query.max-concurrency`, `--rules.max-concurrent-evals`.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): `concurrent-rule-eval` và giới hạn an toàn của evaluation song song.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `evaluation_interval`, `rule_files`, `rule_query_offset`.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): metric naming, aggregation, Counters and ratios.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB Head/WAL/blocks và chi phí ingest/retention.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, grouping, dedup, notification delivery tách biệt với rule engine.
- [Prometheus Mixin — Rule Failures và Missing Rule Evaluations](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet): ví dụ production alerts dùng `increase(failures_total)` và `increase(missed_total)`.

**Ghi nhớ:** theo dõi rule engine phải có đủ **ba trục tín hiệu**: **thời gian** (`last_duration/interval`), **lỗi thực thi** (`increase(rule_evaluation_failures_total)`) và **lịch bỏ lỡ** (`increase(rule_group_iterations_missed_total)`). Bổ sung **độ tươi** (`time()-last_evaluation_timestamp_seconds`), **expected group inventory**, trạng thái recording/alert outputs và đường thông báo Alertmanager. `up=1` hay một rule `health=ok` không đủ; một group chậm có thể missed mà không fail, một expression empty có thể hợp lệ, và một Prometheus đã chết không thể tự phát cảnh báo. Chỉ đánh dấu ổn định khi đã đo **đúng engine, đúng labels, đúng thời gian, đúng nguồn dữ liệu và đúng kênh thông báo**, đồng thời có monitor ở failure domain độc lập.
