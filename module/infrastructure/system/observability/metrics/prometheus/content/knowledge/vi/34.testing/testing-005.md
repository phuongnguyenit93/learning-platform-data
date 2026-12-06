# Kiểm thử biểu thức PromQL cùng nhãn và giá trị đầu ra kỳ vọng

Một nhóm vận hành sửa PromQL để rút ngắn dashboard latency. Biểu đồ vẫn hiển thị **0,375 giây** như trước, nhưng nhãn `service="checkout"` biến mất. Recording rule tiếp tục xuất samples hợp lệ; tuy nhiên alert routing dựa vào `service` không còn khớp và Alertmanager gửi cảnh báo đến sai đội. Một nhóm khác phát hiện query tỷ lệ lỗi hiển thị `25%` trong fixture nhưng production lại đếm đôi vì có hai scrape jobs thu cùng series. Hai câu chuyện cùng chỉ ra một điều: **kiểm tra một con số là chưa đủ để kiểm thử PromQL**.

Trong chương **Kiểm thử** của module **OBSERVABILITY_METRICS_PROMETHEUS**, ta xây dựng một bộ kiểm thử tự động cho biểu thức PromQL. Đối tượng được kiểm chứng là **toàn bộ output contract**: đúng vector type, giá trị, nhãn, số lượng series, metric name, thời điểm đánh giá, và việc series **phải xuất hiện hay phải vắng mặt**. Các ví dụ gắn với vận hành Prometheus thực tế: scrape và label design, Counter reset, rate, recording/alerting rules, aggregation, histogram, Grafana và kiểm soát cardinality.

> **Ranh giới:** bài dùng YAML fixtures minh họa cho `promtool test rules`; mọi đường dẫn, service names và values đều giả lập. Tên trường và tính năng có thể thay đổi theo phiên bản Prometheus; chạy `promtool` **cùng release với Prometheus phục vụ production**, không mặc định mọi bản hỗ trợ cùng test features. Không cần truy cập hoặc sửa TSDB production để thực hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nêu vì sao kết quả PromQL gồm **giá trị + labelset + timestamp + sample type**, không chỉ một số.
2. Phân biệt instant vector, range vector, scalar và output của instant/range query.
3. Chuyển yêu cầu nghiệp vụ thành **expected samples**, **expected labels** và **expected empty result**.
4. Tạo dữ liệu tổng hợp với `input_series`, khoảng thời gian `interval` và ký hiệu `a+bxn`.
5. Dùng `promql_expr_test` trong `promtool test rules` để kiểm biểu thức thuần PromQL.
6. Dùng `rule_files`, `alert_rule_test` để kiểm recording rules, `for`, labels và annotations của alert.
7. Đo đúng `rate()`, `increase()`, `sum by()`, `sum without()` và ratios theo weighted totals.
8. Viết expected result cho vector comparisons, `bool`, `on()`, `ignoring()` và `group_left()`.
9. Phát hiện lỗi one-to-many/many-to-many, duplicate scrape và thiếu nhãn phân vùng.
10. Phân biệt `No data`, value `0`, missing sample, stale marker và metric chưa được thu.
11. Kiểm yêu cầu giữ nhãn khi kết hợp cAdvisor/KSM, histogram buckets và recording rules.
12. Tích hợp unit tests vào CI, xử lý diff/float tolerance và quản lý fixture khi Prometheus nâng cấp.

## 2. Kiểm thử PromQL không chỉ có một lớp

~~~mermaid
flowchart TD
  REQ["Yêu cầu nghiệp vụ / SLI / SLO"] --> SPEC["Hợp đồng đầu ra\nĐơn vị + nhãn + số series + window"]
  SPEC --> UNIT["Unit tests PromQL\nfixtures + expected samples"]
  UNIT --> RULES["Recording/alerting rules\nfor, group labels, annotations"]
  RULES --> INTEG["Kiểm thử integration\nreal scrape paths + runtime labels"]
  INTEG --> OBS["Canary dashboard/alert\ncoverage + No data + dedup"]
  OBS --> PROD["Production rollout + monitoring"]
~~~

| Lớp | Kiểm được gì? | Không kiểm được gì? |
|---|---|---|
| `promtool test rules` | Ngữ nghĩa PromQL trên fixtures, labels và values, rule evaluation | TLS, relabeling thật, exporter thực đang xuất nhãn nào |
| `promtool check rules` | Cấu trúc rule file, parse và một số kiểm tra hợp lệ | Quy tắc trả đúng giá trị theo dữ liệu thực chưa |
| Prometheus HTTP API | Kết quả truy vấn ở một thời điểm từ TSDB đang chạy | Kết quả luôn đúng khi nhãn/scrape thay đổi trong tương lai |
| Canary scrape/dashboard | Selector và metadata runtime, duplicate jobs, permissions, rule loading | Toàn bộ corner cases chưa từng xảy ra |
| Alertmanager integration | Routing, silence, inhibition, notification formatting | Toán học PromQL của rule nếu không có unit tests |

Thực hành tối thiểu phải có **unit tests** và **runtime label inventory**: một bài test cố định không biết chart/Exporter đã đổi `status` thành `code` hoặc job đã scrape endpoint hai lần.

## 3. Output contract của một biểu thức PromQL

Giả sử:

~~~promql
sum by (service, method) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Hợp đồng kỳ vọng có thể viết:

~~~text
Input: Counter http_requests_total{job,instance,service,method,code}
Thời gian đánh giá: 10m tính từ điểm bắt đầu fixture
Đơn vị đầu ra: requests/second
Kiểu: instant vector, float samples
Nhãn GIỮ LẠI: service, method
Nhãn BỊ LOẠI: job, instance, code
Metric name: không có __name__ sau aggregation
Output expected:
  {service="checkout",method="GET"} => 4.0
Số series: chính xác 1
~~~

**Ba biến thể đều có thể nguy hiểm:**

- `4.0` nhưng mất `service`: số đúng, routing sai.
- `4.0` nhưng còn `instance`: thay vì service-level aggregate có per-pod series.
- `{service="checkout",method="GET"}` nhưng value `8.0`: có thể double scrape hoặc duplicate HA replicas.

Lập bảng oracle trước khi viết query sẽ giúp đánh giá bản thay đổi mà không bị thiên kiến “query nhìn hợp lý”.

## 4. Nắm đúng instant vector, range vector và query_range

| Biểu thức / API | Loại | Diễn giải |
|---|---|---|
| `http_requests_total` | Instant vector | Giá trị Counter gần thời điểm evaluate |
| `http_requests_total[5m]` | Range vector | Mẫu của từng series trong cửa sổ 5 phút |
| `rate(http_requests_total[5m])` | Instant vector | Tốc độ trung bình mỗi giây trên cửa sổ |
| `sum(rate(...[5m]))` | Instant vector | Tổng tốc độ trên series đang match |
| `/api/v1/query` | Instant query endpoint | Đánh giá biểu thức tại **một** timestamp |
| `/api/v1/query_range` | Range query endpoint | Đánh giá **nhiều lần** tại start..end theo step |

`query_range` không có nghĩa phần bên trong PromQL nhất thiết là **range vector**. Ví dụ `rate(metric[5m])` được đánh giá tại 61 mốc với step=1m, tạo một ma trận kết quả theo thời gian. Trong `promql_expr_test`, `eval_time: 10m` kiểm **một** mốc đánh giá, không tự kiểm toàn bộ 10 phút.

## 5. Ba nhóm thuộc tính phải assert

| Thuộc tính | Bài test tốt | Lỗi thường lọt qua |
|---|---|---|
| **Value** | `4`, `0.25`, `0.375`, đúng đơn vị | Trung bình của ratios, quên `rate` |
| **Labelset** | `{service="checkout",method="GET"}` | Còn `instance`, mất `service`, thừa `replica` |
| **Cardinality/absence** | Chính xác 1 series hoặc không có series | Duplicate KSM, thiếu match, `No data` bị ép về 0 |

Ngoài ra, phải chú ý thời gian `eval_time`, data types float/native histogram, và `__name__` sau phép toán. Với PromQL hiện hành, arithmetic binary operators và aggregations thường loại metric name; recording rule **gán tên mới** cho chuỗi đã ghi.

## 6. Tạo bộ fixtures dễ tính bằng tay

Giả sử service `checkout`, method `GET`, hai instances `a` và `b`, một phút có:

| Instance | HTTP 200/min | HTTP 500/min | Tất cả requests/min | Error rate/s |
|---|---:|---:|---:|---:|
| a | 60 | 30 | 90 | 0,5 |
| b | 120 | 30 | 150 | 0,5 |
| **Tổng** | **180** | **60** | **240** | **1,0** |

Expected:

~~~text
success requests/s = 180 / 60 = 3
error requests/s   =  60 / 60 = 1
all requests/s     = 240 / 60 = 4
error ratio        = 1 / 4 = 0,25 = 25%

instance a requests/s = 90 / 60  = 1,5
instance b requests/s = 150 / 60 = 2,5
~~~

Chọn Counter tăng tuyến tính và `interval: 1m` để có thể tính `rate(...[5m])` **đúng 1, 2, 0,5...** trong cửa sổ đã đủ mẫu; không dùng random traffic trong test của phép toán cơ bản.

## 7. Dữ liệu giả lập cho latency và weighted mean

Hai metric families được instrumentation đúng nghĩa:

~~~text
http_request_duration_seconds_count: Counter số observations
http_request_duration_seconds_sum:   Counter tổng thời gian (đơn vị seconds)
~~~

| Instance | Count/min | Duration sum mỗi phút | Mean tại instance |
|---|---:|---:|---:|
| a | 90 | 18 s | 18/90 = 0,2 s |
| b | 150 | 72 s | 72/150 = 0,48 s |
| **Tổng** | **240** | **90 s** | **90/240 = 0,375 s** |

Sai:

~~~promql
# KHÔNG ĐÚNG cho global weighted mean khi traffic khác nhau:
avg(
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

Kết quả tính sai = `(0,2 + 0,48) / 2 = 0,34s`. Đúng:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Expected `{service="checkout"} => 0.375`. Test phải assert **đúng nhãn service**, không chỉ đúng scalar 0,375.

## 8. Cú pháp chính thức của `promtool test rules`

Theo tài liệu Prometheus Unit testing for rules, test YAML hỗ trợ:

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
group_eval_order:
  - checkout-slis
tests:
  - name: checkout-happy-path
    interval: 1m
    input_series: []
    promql_expr_test: []
    alert_rule_test: []
~~~

Ý nghĩa các trường:

- `rule_files`: các rule files được nạp trong bài test, có thể dùng glob theo phiên bản.
- `evaluation_interval`: nhịp evaluate rules; không phải scrape interval production.
- `interval`: khoảng thời gian giữa samples trong `input_series`.
- `group_eval_order`: thứ tự tính những rule groups có phụ thuộc nhau; tránh dựa vào thứ tự ngầm.
- `fuzzy_compare`: nới rất nhẹ kiểm tra float (bỏ khác biệt ở bit cuối mantissa), **không** biến sai số lớn thành pass.
- `promql_expr_test`: mỗi expression, một `eval_time`, danh sách `exp_samples`.
- `alert_rule_test`: xác nhận những alerts đang **firing**, full labels và annotations.

Chạy:

~~~bash
# Khi đã tạo hai file từ ví dụ và có promtool cùng release.
promtool check rules rules.yml
promtool test rules test.yml
~~~

Các YAML hiển thị trong bài là **code samples**, không được tạo tự động vào workspace. Nếu muốn chạy lab, hãy copy chúng vào **thư mục sandbox riêng do người học sở hữu**, không chỉnh rule files đang được Prometheus production nạp.

## 9. Ký hiệu samples `a+bxn` trong `input_series`

Ví dụ từ cú pháp chính thức:

~~~yaml
input_series:
  - series: 'demo_counter_total{service="checkout"}'
    values: '0+60x10'
  - series: 'demo_gauge{service="checkout"}'
    values: '5x10'
  - series: 'demo_with_gap{service="checkout"}'
    values: '1 2 _ 4 stale 6'
~~~

Với `interval: 1m`:

| Ký hiệu | Các mốc sample |
|---|---|
| `0+60x3` | 0, 60, 120, 180 (4 samples tại phút 0–3) |
| `5x3` | 5, 5, 5, 5 |
| `10-2x2` | 10, 8, 6 |
| `_` | Không có sample tại slot đó |
| `stale` | Chèn stale marker theo semantics Prometheus |

**`x10` nghĩa là thêm 10 bước sau giá trị đầu**, nên có **11 samples**. Đây là bẫy thường làm cửa sổ kiểm thử thiếu hoặc dư một sample. `_` và `stale` khác nhau: gap đơn thuần có thể vẫn lấy mẫu cũ theo lookback, còn stale marker đánh dấu series đã kết thúc tại thời điểm ấy.

## 10. `eval_time`, `interval` và `start_timestamp`

Mặc định test bắt đầu tại Unix epoch `0` (1970-01-01 00:00:00 UTC) theo tài liệu hiện hành. Với:

~~~yaml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '1x10'
    promql_expr_test:
      - expr: 'up{job="api",instance="a"}'
        eval_time: 5m
        exp_samples:
          - labels: 'up{job="api",instance="a"}'
            value: 1
~~~

Test ở `5m` đọc dữ liệu giả lập đến phút 5. Nếu biểu thức có `time()`, nó trả số giây của thời điểm đánh giá, ví dụ `300` tại phút 5 của Unix epoch mặc định.

Một số release mới hỗ trợ `start_timestamp: "2025-01-01T00:00:00Z"` trong test group; khi đó `eval_time` vẫn **tương đối với start timestamp**, không phải timestamp tuyệt đối. Đặc biệt cần kiểm khi test sử dụng `day_of_week()`, `hour()`, `time()` hoặc thời gian Alertmanager templates.

## 11. Bộ `input_series` nhất quán dùng xuyên suốt bài

Ta tạo một dataset đủ nhỏ để kiểm cả traffic, error ratio, mean latency, availability và joins:

~~~yaml
# Phần tử thuộc tests[0], KHÔNG phải một YAML file hoàn chỉnh đứng riêng.
interval: 1m
input_series:
  # HTTP request Counter: success + failure, a và b.
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="200"}'
    values: '0+60x10'
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="500"}'
    values: '0+30x10'
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="200"}'
    values: '0+120x10'
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="500"}'
    values: '0+30x10'

  # Thời gian quan sát tích lũy (seconds) và count hoàn thành.
  - series: 'http_request_duration_seconds_sum{service="checkout",instance="a"}'
    values: '0+18x10'
  - series: 'http_request_duration_seconds_count{service="checkout",instance="a"}'
    values: '0+90x10'
  - series: 'http_request_duration_seconds_sum{service="checkout",instance="b"}'
    values: '0+72x10'
  - series: 'http_request_duration_seconds_count{service="checkout",instance="b"}'
    values: '0+150x10'

  # Scrape health, khác với request Counter ở trên.
  - series: 'up{job="scrape",instance="a"}'
    values: '1x10'
  - series: 'up{job="scrape",instance="b"}'
    values: '0x10'

  # Kubernetes one-hot object state, minh họa các giá trị 0 và 1.
  - series: 'kube_pod_status_phase{namespace="prod",pod="worker-a",phase="Running"}'
    values: '1x10'
  - series: 'kube_pod_status_phase{namespace="prod",pod="worker-b",phase="Running"}'
    values: '0x10'
  - series: 'kube_pod_status_phase{namespace="prod",pod="worker-b",phase="Pending"}'
    values: '1x10'

  # Usage Gauge và KSM Pod-label Gauge để thử many-to-one join.
  - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="api",instance="node-a"}'
    values: '0.5x10'
  - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a"}'
    values: '0.1x10'
  - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-b",container="api",instance="node-b"}'
    values: '0.25x10'
  - series: 'kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments"}'
    values: '1x10'
  - series: 'kube_pod_labels{namespace="prod",pod="checkout-b",label_team="payments"}'
    values: '1x10'
~~~

**Đặt tên `container_cpu_usage_cores` là deliberate synthetic Gauge:** nó không phải tên metric kubelet/cAdvisor chuẩn. Với real container CPU Counter `container_cpu_usage_seconds_total`, cần `rate()` theo từng series trước khi tính cores; ở đây Gauge giả lập 0,5/0,1/0,25 core chỉ để tập trung vào **vector matching và nhãn**.

## 12. Bảng oracle từ fixtures tại `eval_time: 10m`

Các Counters tăng đều theo phút từ 0 đến 10. Khi query `rate(...[5m])` tại phút 10, expected:

| Chuỗi input | `rate([5m])` kỳ vọng | Loại |
|---|---:|---|
| HTTP 200, instance a | 1,0 req/s | Counter |
| HTTP 500, instance a | 0,5 req/s | Counter |
| HTTP 200, instance b | 2,0 req/s | Counter |
| HTTP 500, instance b | 0,5 req/s | Counter |
| Duration sum, instance a | 0,3 s-duration/s | Counter |
| Duration count, instance a | 1,5 observations/s | Counter |
| Duration sum, instance b | 1,2 s-duration/s | Counter |
| Duration count, instance b | 2,5 observations/s | Counter |

Gốc oracle:

~~~text
Total request rate: 1 + 0,5 + 2 + 0,5 = 4 requests/s
5xx request rate:   0,5 + 0,5         = 1 requests/s
Error ratio:        1 / 4             = 0,25
Mean latency:       (0,3+1,2)/(1,5+2,5) = 0,375 seconds
~~~

Nếu expected không khớp với bảng này, trước tiên kiểm **bộ dữ liệu đã nhập**, bước `interval` và `eval_time`, không vội sửa PromQL cho vừa output.

## 13. Test `rate` trước khi `sum` khi Counter có nhiều instance

~~~promql
sum by (service, method) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Tại `10m`:

~~~text
{service="checkout",method="GET"} 4
~~~

Ví dụ assert đầy đủ:

~~~yaml
promql_expr_test:
  - expr: 'sum by (service, method) (rate(http_requests_total{job="api"}[5m]))'
    eval_time: 10m
    exp_samples:
      - labels: '{service="checkout",method="GET"}'
        value: 4
~~~

**Không mong đợi** `instance`, `job`, `code` hay `http_requests_total` trong nhãn output. Aggregation `by(service,method)` giữ chính xác hai labels đó (cộng các labels nếu biểu thức/engine có ngoại lệ đặc biệt cần xét).

Mẫu anti-pattern:

~~~promql
# Dễ sai quanh counter resets vì cộng raw Counter trước khi rate:
rate(sum by (service) (http_requests_total)[5m])
~~~

Biểu thức trên còn gặp vấn đề **PromQL grammar**: `[5m]` là range selector trực tiếp lên vector selector, không phải tùy ý lên aggregation expression; có thể cần subquery `[5m:]` nếu thực sự có lý do, nhưng **thứ tự nghiệp vụ vẫn sai** khi reset theo từng series. Trước aggregation, áp dụng `rate` trực tiếp trên Counter từng instance.

## 14. Test `by` với `without`: giống số chưa chắc giống nhãn

Giả sử input có đúng các labels `job,instance,service,method,code`, hai biểu thức sau có thể cùng cho một output:

~~~promql
sum by (service, method) (
  rate(http_requests_total[5m])
)
~~~

~~~promql
sum without (job, instance, code) (
  rate(http_requests_total[5m])
)
~~~

Khi dữ liệu **thêm label `region`**, biểu thức thứ nhất vẫn giữ `service,method` còn biểu thức thứ hai **giữ thêm `region`**, vì `without` chỉ loại labels được liệt kê.

| Input xuất hiện label mới | `by(service,method)` | `without(job,instance,code)` |
|---|---|---|
| Chưa có `region` | 1 series: 4 | 1 series: 4 |
| Có region=`vn` và `sg` | Có thể 1 series: 4 | 2 series theo `region`, mỗi series partial traffic |

Muốn output contract ổn định cho **global SLI**, thường chọn `by` với các labels bạn có chủ đích muốn giữ. Nếu cần regional reporting, đưa `region` vào `by` và assert đủ hai regions; không vô tình dựa vào `without` như một shortcut.

## 15. Test tỷ lệ lỗi: tổng tử số chia tổng mẫu số

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Expected:

~~~yaml
- expr: |
    sum by (service) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total[5m])
    )
  eval_time: 10m
  exp_samples:
    - labels: '{service="checkout"}'
      value: 0.25
~~~

**Đây là một `promql_expr_test` item**, phải được đặt dưới key `promql_expr_test:` trong file hoàn chỉnh. Có hai kỳ vọng tách biệt: `value=0.25` và output **mang nhãn `service="checkout"`**.

### Vì sao không nên lấy trung bình error ratio theo pod?

~~~text
instance a: errors=0,5 / total=1,5 ≈ 33,33%
instance b: errors=0,5 / total=2,5 = 20,00%
avg hai ratios                       ≈ 26,67% (SAI)
global total: errors=1 / total=4    = 25,00% (ĐÚNG)
~~~

Một test chỉ có **hai instances với tải bằng nhau** sẽ không bắt được lỗi avg-of-ratios. Dataset 1,5 và 2,5 req/s được thiết kế có chủ đích để phơi bày lỗi.

## 16. Test weighted mean latency và nhãn kết quả

~~~yaml
- expr: |
    sum by (service) (
      rate(http_request_duration_seconds_sum[5m])
    )
    /
    sum by (service) (
      rate(http_request_duration_seconds_count[5m])
    )
  eval_time: 10m
  exp_samples:
    - labels: '{service="checkout"}'
      value: 0.375
~~~

Những regression tests cần thêm:

- **Đổi `sum by(service)` thành `sum by(instance)`**: expected service label biến mất → FAIL.
- **Dùng `avg(rate(sum)/rate(count))`**: expected 0.375 nhưng nhận 0.34 → FAIL.
- **Chỉ lấy traffic từ instance a**: expected 0.375 nhưng nhận 0.2 → FAIL.
- **Có hai job scrape cùng raw series**: có thể kết quả mean không đổi nếu cả tử/mẫu bị nhân đôi, nhưng **request counts và totals bị sai**; kiểm riêng các counters/sources, không chỉ test average.

Nhớ đơn vị: `_sum` của duration dùng **seconds**, `_count` là số observations; tỷ lệ của rates là **seconds per observation**, không phải seconds/second.

## 17. So sánh không có `bool` là phép LỌC series

Với hai series:

~~~text
up{job="scrape",instance="a"} 1
up{job="scrape",instance="b"} 0
~~~

Biểu thức:

~~~promql
up{job="scrape"} == 1
~~~

Expected:

~~~yaml
- expr: 'up{job="scrape"} == 1'
  eval_time: 10m
  exp_samples:
    - labels: 'up{job="scrape",instance="a"}'
      value: 1
~~~

Series instance b **không xuất hiện**, vì giá trị 0 không thỏa điều kiện. Phép so sánh không `bool` với scalar thường giữ metric name và giá trị gốc của series được giữ lại; đừng chờ output b có `value: 0`.

## 18. Với `bool`: nhận giá trị 0/1 nhưng không biến missing thành zero

~~~promql
up{job="scrape"} == bool 1
~~~

Expected:

~~~yaml
- expr: 'up{job="scrape"} == bool 1'
  eval_time: 10m
  exp_samples:
    - labels: '{job="scrape",instance="a"}'
      value: 1
    - labels: '{job="scrape",instance="b"}'
      value: 0
~~~

So sánh `bool` tạo 0/1 cho **series đã có ở vế trái**; metric name thường bị loại. Một selector không match gì:

~~~promql
up{job="nonexistent"} == bool 1
~~~

vẫn cho **empty vector**, không phải `{job="nonexistent"} 0`. Đây là trường hợp test quan trọng vì dashboard/alert không được lẫn **Không có dữ liệu** với **Dữ liệu có giá trị 0**.

## 19. KSM one-hot state: `count` rất dễ tính sai

Fixtures:

~~~text
kube_pod_status_phase{pod="worker-a",phase="Running"} 1
kube_pod_status_phase{pod="worker-b",phase="Running"} 0
kube_pod_status_phase{pod="worker-b",phase="Pending"} 1
~~~

Sai:

~~~promql
count by (namespace) (
  kube_pod_status_phase{phase="Running"}
)
~~~

Output = **2 series tồn tại**, không phải 2 Pod Running. Đúng:

~~~promql
sum by (namespace) (
  kube_pod_status_phase{phase="Running"} == 1
)
~~~

Expected:

~~~yaml
- expr: 'sum by (namespace) (kube_pod_status_phase{phase="Running"} == 1)'
  eval_time: 10m
  exp_samples:
    - labels: '{namespace="prod"}'
      value: 1
~~~

Ở đây assert cả nhãn `namespace` và value `1`; nếu lập trình viên thay `sum by(namespace)` bằng `sum`, con số vẫn 1 nhưng mất nhãn namespace, nên test sẽ FAIL.

## 20. Vector matching: chọn nhãn có ý nghĩa chung, không match theo `instance`

KSM Pod labels:

~~~text
kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments"} 1
kube_pod_labels{namespace="prod",pod="checkout-b",label_team="payments"} 1
~~~

Container CPU Gauge giả lập có các nhãn `namespace,pod,container,instance`. Muốn thêm `label_team` vào mỗi container:

~~~promql
container_cpu_usage_cores
  * on (namespace, pod) group_left(label_team)
kube_pod_labels
~~~

Output kỳ vọng:

~~~text
{namespace="prod",pod="checkout-a",container="api",instance="node-a",label_team="payments"}     0.5
{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a",label_team="payments"} 0.1
{namespace="prod",pod="checkout-b",container="api",instance="node-b",label_team="payments"}     0.25
~~~

Lý do dùng `group_left(label_team)`: có thể **nhiều containers ở vế trái** cho **một Pod ở vế phải**. `on(namespace,pod)` là join key, còn `label_team` được copy từ RHS. `instance` của cAdvisor và KSM thường là scrape endpoint khác nhau; không join bằng nó.

## 21. Assert toàn bộ labelsets sau `group_left`

Từ bộ fixtures ở mục 11, expected test case:

~~~yaml
- expr: |
    container_cpu_usage_cores
      * on (namespace, pod) group_left(label_team)
    kube_pod_labels
  eval_time: 10m
  exp_samples:
    - labels: '{namespace="prod",pod="checkout-a",container="api",instance="node-a",label_team="payments"}'
      value: 0.5
    - labels: '{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a",label_team="payments"}'
      value: 0.1
    - labels: '{namespace="prod",pod="checkout-b",container="api",instance="node-b",label_team="payments"}'
      value: 0.25
~~~

Đây là **ba distinct outputs**, không chỉ một `sum=0.85`. Nhờ thế bài test phát hiện các regression sau:

- Mất `label_team`: dashboards phân ownership/routing lỗi.
- Lẫn `instance` của KSM sang container instance.
- Làm mất `container="sidecar"` khi join.
- Vô tình `sum by(namespace,pod)` trước join, gây biến mất nhãn `container`.
- Thêm RHS mà không có uniqueness làm matching error.

Nếu nhu cầu chỉ cần CPU tổng theo Pod, hãy tạo **biểu thức khác có output contract khác**, thay vì sửa expected samples để chấp nhận mọi dạng nhãn.

## 22. Kiểm trùng RHS: `group_left` không chữa được many-to-many

Một lỗi phổ biến: hai KSM replicas cùng xuất:

~~~text
kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments",instance="ksm-a"} 1
kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments",instance="ksm-b"} 1
~~~

Với join key `on(namespace,pod)`, cả hai RHS có **cùng identity**, nên:

~~~promql
container_cpu_usage_cores
  * on(namespace,pod) group_left(label_team)
kube_pod_labels
~~~

có thể trả lỗi **many-to-many matching not allowed** hoặc “multiple matches for labels”, thay vì nhân đôi một cách im lặng. **Thêm `group_left` không cho phép nhiều RHS cho một join key**. Một cách chuẩn hóa cần chọn một logical KSM series per Pod:

~~~promql
container_cpu_usage_cores
  * on(namespace,pod) group_left(label_team)
max by (namespace, pod, label_team) (
  kube_pod_labels
)
~~~

**Caveat:** `max` có thể giảm duplicates nhưng cũng có thể **che xung đột** nếu hai nguồn đưa nhãn `label_team` khác nhau: sẽ còn hai RHS cho một Pod. Phải kiểm upstream duplicate scraping/HA topology và đảm bảo uniqueness bằng assertion riêng:

~~~promql
# Các Pods đang có hơn một RHS series trước khi dedup.
count by (namespace, pod) (kube_pod_labels) > 1
~~~

Một test quan trọng cần mong đợi **query bị lỗi** khi RHS không unique; `promql_expr_test` chuẩn được thiết kế để kiểm expected samples, không phải framework chuyên test lỗi query. Đối với failure-case yêu cầu engine báo lỗi, dùng integration test/Prometheus query API hoặc runner có assert error riêng.

## 23. Test nhãn `cluster`, `region`, `replica` cho global SLI

Trong hệ thống có sharding/HA:

~~~text
region=vn, replica=a: 100 req/s
region=vn, replica=b: 100 req/s  (HA copy của cùng data)
region=sg, replica=a:  40 req/s
region=sg, replica=b:  40 req/s  (HA copy)
~~~

Nếu không dedup, `sum` có thể ra 280 thay vì 140 requests/s. Dùng `sum without(replica)` trên các **rate series thô** không đương nhiên khử trùng; nó vẫn cộng cả hai copies. Một test fixture được nạp sẵn **sau HA dedup** kiểm công thức global aggregation; một test integration riêng kiểm query layer đã dedup đúng `replica` và không bỏ `region` khác nhau.

Tài liệu contract nên nêu:

~~~text
Expected global total after HA dedup: 140 req/s
Expected labels: {service="checkout"} (nếu global per service)
Expected region table:
  {service="checkout",region="vn"} => 100 req/s
  {service="checkout",region="sg"} => 40 req/s
~~~

**Không dùng `max` giữa mọi shards như một cách sửa double counting:** nó cũng có thể bỏ mất các shards hợp lệ. Cần tách các trục **shard** và **replica** trong test design.

## 24. `No data` không giống một series có value `0`

Đọc hai trường hợp:

~~~promql
up{job="scrape",instance="b"}
# Kết quả: 1 series, value = 0.

up{job="nonexistent"}
# Kết quả: empty instant vector.
~~~

Trong `promql_expr_test`:

~~~yaml
# Có một sample với giá trị 0.
- expr: 'up{job="scrape",instance="b"}'
  eval_time: 10m
  exp_samples:
    - labels: 'up{job="scrape",instance="b"}'
      value: 0

# Không có sample nào.
- expr: 'up{job="nonexistent"}'
  eval_time: 10m
  exp_samples: []
~~~

Khi cần test “không có output”, **để `exp_samples: []`**, không sáng tạo sample value=0. Với alert `up == 0`, một target **tồn tại và DOWN** mới match; target bị xóa hoàn toàn khỏi service discovery có thể cần `absent()`/inventory theo target.

## 25. `absent()`, `absent_over_time()` và nghĩa của missing

~~~promql
absent(up{job="nonexistent"})
~~~

Với fixture không có series này, output có thể được suy từ exact matchers:

~~~yaml
- expr: 'absent(up{job="nonexistent"})'
  eval_time: 10m
  exp_samples:
    - labels: '{job="nonexistent"}'
      value: 1
~~~

`absent()` cho kết quả khi **không có bất kỳ sample nào trong input instant vector**. `absent_over_time(metric[5m])` chỉ khẳng định không có samples trong một cửa sổ; nó không tự biết rằng **một replica cụ thể** bị mất nếu cùng selector vẫn có replica khác.

Trường hợp một metric được scrape với value=0 sẽ **không** kích hoạt `absent` vì series có mặt. Đừng dùng `or vector(0)` như “mẹo xóa No data” cho mọi dashboard: nó có thể khiến lỗi thiếu telemetry bị hiểu nhầm thành traffic 0 hoặc success 100%.

## 26. Missing sample `_` và stale marker khác nhau

Fixture riêng:

~~~yaml
input_series:
  - series: 'gauge_demo{instance="a"}'
    values: '5 5 _ _ 5 5'
  - series: 'gauge_demo{instance="b"}'
    values: '5 5 stale _ _ _'
~~~

Với `interval: 1m`:

- `_` nghĩa là không ghi sample ở slot, nhưng một instant query **có thể** nhìn thấy mẫu gần nhất trong lookback window (thường 5m mặc định trong các phiên bản thông dụng).
- `stale` đánh dấu series kết thúc; instant selector sau stale marker thường **không** dùng lại điểm trước đó.
- `metric[5m]` và các range functions tương ứng phải được kiểm trong phiên bản đang chạy, vì hành vi staleness/range window có chi tiết theo engine.
- `max_over_time(gauge_demo[5m])` có thể vẫn dùng các mẫu cũ dù instant query tại cùng mốc trống; đây là một khác biệt cần test rõ khi dùng dashboard/alert.

**Tránh một expected value duy nhất cho toàn bộ mọi version/lookback flags** nếu test dựa sát biên thời gian. Đặt `eval_time` và fixture rõ, ghi rõ chính sách lookback.

## 27. Phân biệt range selector trái mở/phải đóng (Prometheus v3)

Prometheus v3 thay đổi semantics của range selection/lookback sang **left-open, right-closed**. Tức tại `eval_time: 5m`:

~~~text
metric[5m]  →  lấy samples với timestamp > 0m và <= 5m
~~~

Nếu fixtures có sample mỗi phút, đúng biên trái ở 0m bị loại. Với các releases cũ, hành vi biên thời gian có thể khác; **không viết unit tests phụ thuộc ngầm** vào việc sample ở đầu cửa sổ được tính hay không.

Để kiểm `rate` và `increase`:

- Dùng fixture nhiều samples trên cửa sổ đủ dài.
- Tính Counter reset/extrapolation theo đúng PromQL semantics, không lấy raw last-first một cách máy móc.
- Pin Prometheus/promtool release trong CI.
- Có regression test riêng khi nâng cấp Prometheus v2 → v3 với các biểu thức sát timestamp boundary.

## 28. Counter resets và cách kỳ vọng `rate()`/ `increase()`

Ví dụ theo phút:

~~~text
Counter samples:
t=0m: 0
t=1m: 60
t=2m: 120
t=3m: 180
t=4m: 10      (process restart, Counter reset)
t=5m: 70
~~~

Nếu lấy `(70 - 0) / 300` ta ra **0,233/s**, sai vì Counter reset ở phút 4. Prometheus điều chỉnh Counter resets trong `rate()`/ `increase()`, có extrapolation ở biên cửa sổ; không nên tự ghi expected `rate=0.2333` chỉ bằng last-first.

Fixture:

~~~yaml
input_series:
  - series: 'demo_requests_total{instance="resetting"}'
    values: '0 60 120 180 10 70 130 190'
~~~

Viết các tests tại nhiều `eval_time`:

~~~text
2m: trước reset
4m: ngay sau reset
5m: có cả trước và sau reset
7m: cửa sổ mới sau reset
~~~

Ở đây cần dùng `promtool` theo đúng release để xác lập numeric oracle về extrapolation; bài không tự tuyên bố một expected rate chính xác nếu chưa chạy engine. Điều quan trọng là **test phải nhận diện reset**, không biến reset thành negative rate hoặc “traffic âm”.

## 29. `increase()` có thể trả số không nguyên

~~~promql
increase(http_requests_total[5m])
~~~

Mặc dù Counter requests là số nguyên, `increase` là kết quả `rate * window` có extrapolation nên **có thể là số thập phân**. Đừng viết unit test `value: 300` chỉ vì dữ liệu raw tăng 300 giữa hai mốc; nếu samples ở biên không đủ, PromQL có thể ngoại suy và trả kết quả khác.

Với dữ liệu tuyến tính đều ở mục 11, `rate` được thiết kế ổn định; nếu muốn test `increase` với expected 300, hãy xác định chính xác `interval`, `eval_time`, range-selector semantics và số mẫu thực trong cửa sổ, sau đó kiểm bằng engine theo release. Có thể dùng `fuzzy_compare` cho sai khác last-bit của float, **không** dùng nó thay cho hiểu đúng cách extrapolate.

## 30. Recording rule vừa tạo metric mới, vừa cố định labels

Ví dụ `rules.yml`:

~~~yaml
groups:
  - name: checkout-slis
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors:ratio5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Expected:

~~~text
service:http_requests:rate5m{service="checkout"} 4
service:http_errors:ratio5m{service="checkout"} 0.25
~~~

Khác query `sum by(service)(rate(...))` thuần (thường **không có metric name**), recording rule tạo series với **metric name là `record:`**. Test cần kiểm cả `__name__` lẫn labelset. Nếu sửa rule thành `sum without(instance)`, một label mới từ exporter có thể lọt vào recorded metric và đổi cardinality.

## 31. Alert expression cần kiểm cả ngưỡng lẫn nhãn

Mở rộng cùng `checkout-slis` group của `rules.yml`:

~~~yaml
# Rule này được đặt SAU hai recording rules trong group checkout-slis.
- alert: CheckoutErrorRatioHigh
  expr: |
    (
      service:http_errors:ratio5m > 0.20
    )
    and on(service)
    (
      service:http_requests:rate5m > 1
    )
  for: 2m
  labels:
    severity: warning
    team: checkout
  annotations:
    summary: 'High 5xx ratio for {{ $labels.service }}'
~~~

Kết quả cần kiểm:

- `service="checkout"` được giữ để Alertmanager route đúng.
- `severity="warning"` và `team="checkout"` được thêm bởi alert rule.
- `summary` template được render từ `$labels.service`.
- `for: 2m` phải duy trì điều kiện đủ thời gian; alert **pending** khác **firing**.
- Nhánh `and on(service)` tránh fire khi ratio cao do traffic quá ít; `> 1` ở đây là requests/s, không phải 1 request trong 5 phút.

`promql_expr_test` kiểm biểu thức điều kiện và nhãn; `alert_rule_test` kiểm **trạng thái firing** cùng expanded labels/annotations. Cả hai đều cần thiết khi rule vừa tính toán vừa routing.

## 32. Ví dụ hoàn chỉnh: file `rules.yml`

Để các bước sau có thể chạy trong một **sandbox**, nội dung `rules.yml` đầy đủ như sau. **Không nối đoạn này vào rule file production**; đặt nó cạnh `test.yml` trong thư mục thí nghiệm riêng:

~~~yaml
groups:
  - name: checkout-slis
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors:ratio5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            service:http_errors:ratio5m > 0.20
          )
          and on(service)
          (
            service:http_requests:rate5m > 1
          )
        for: 2m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: 'High 5xx ratio for {{ $labels.service }}'
~~~

**Định danh group** `checkout-slis` được dùng trong `group_eval_order` khi có nhiều groups phụ thuộc nhau. Trong một group, recording rules được đánh giá theo thứ tự khai báo, nên alert ở cuối dùng được hai recorded series đứng trước; không nên biến dependency này thành vòng lặp hoặc implicit cross-group ordering.

## 33. Ví dụ hoàn chỉnh: file `test.yml` với đầy đủ `exp_samples`

Nội dung dưới đây có thể đặt vào `test.yml` cùng thư mục `rules.yml` từ mục 32. Nó kết hợp nhiều loại assertions trong **một test group**, dùng dữ liệu giả lập 10 phút và evaluation mỗi phút.

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
group_eval_order:
  - checkout-slis

tests:
  - name: checkout-promql-labels-values-and-alert
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="200"}'
        values: '0+60x10'
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="500"}'
        values: '0+30x10'
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="200"}'
        values: '0+120x10'
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="500"}'
        values: '0+30x10'

      - series: 'http_request_duration_seconds_sum{service="checkout",instance="a"}'
        values: '0+18x10'
      - series: 'http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+90x10'
      - series: 'http_request_duration_seconds_sum{service="checkout",instance="b"}'
        values: '0+72x10'
      - series: 'http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+150x10'

      - series: 'up{job="scrape",instance="a"}'
        values: '1x10'
      - series: 'up{job="scrape",instance="b"}'
        values: '0x10'

      - series: 'kube_pod_status_phase{namespace="prod",pod="worker-a",phase="Running"}'
        values: '1x10'
      - series: 'kube_pod_status_phase{namespace="prod",pod="worker-b",phase="Running"}'
        values: '0x10'

      - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="api",instance="node-a"}'
        values: '0.5x10'
      - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a"}'
        values: '0.1x10'
      - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-b",container="api",instance="node-b"}'
        values: '0.25x10'
      - series: 'kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments"}'
        values: '1x10'
      - series: 'kube_pod_labels{namespace="prod",pod="checkout-b",label_team="payments"}'
        values: '1x10'

    promql_expr_test:
      - expr: 'sum by (service, method) (rate(http_requests_total{job="api"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout",method="GET"}'
            value: 4

      - expr: 'service:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 4

      - expr: 'service:http_errors:ratio5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.25

      - expr: |
          sum by (service) (
            rate(http_request_duration_seconds_sum[5m])
          )
          /
          sum by (service) (
            rate(http_request_duration_seconds_count[5m])
          )
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0.375

      - expr: 'up{job="scrape"} == bool 1'
        eval_time: 10m
        exp_samples:
          - labels: '{job="scrape",instance="a"}'
            value: 1
          - labels: '{job="scrape",instance="b"}'
            value: 0

      - expr: 'sum by(namespace)(kube_pod_status_phase{phase="Running"} == 1)'
        eval_time: 10m
        exp_samples:
          - labels: '{namespace="prod"}'
            value: 1

      - expr: |
          container_cpu_usage_cores
            * on(namespace,pod) group_left(label_team)
          kube_pod_labels
        eval_time: 10m
        exp_samples:
          - labels: '{namespace="prod",pod="checkout-a",container="api",instance="node-a",label_team="payments"}'
            value: 0.5
          - labels: '{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a",label_team="payments"}'
            value: 0.1
          - labels: '{namespace="prod",pod="checkout-b",container="api",instance="node-b",label_team="payments"}'
            value: 0.25

      - expr: 'up{job="nonexistent"}'
        eval_time: 10m
        exp_samples: []

    alert_rule_test:
      # Alert ratio cao nhưng chưa đủ 2m để firing.
      - eval_time: 2m
        alertname: CheckoutErrorRatioHigh
        exp_alerts: []

      # Sau nhiều evaluation intervals, for: 2m đã đạt.
      - eval_time: 10m
        alertname: CheckoutErrorRatioHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
              team: checkout
            exp_annotations:
              summary: "High 5xx ratio for checkout"
~~~

**Kỳ vọng thiết kế**: `promtool test rules test.yml` PASS với phiên bản hỗ trợ schema này, miễn hai YAML được sao chép chính xác và không thêm các test/rules khác. Mô tả là **ví dụ để người học chạy**, không phải tuyên bố đã thực thi trên Prometheus của người dùng. Nếu engine báo chênh lệch do version, hãy giữ diff và kiểm release/semantics thay vì sửa expected cho “xanh” khi chưa hiểu nguyên nhân.

## 34. Cách chạy ví dụ và đọc kết quả

~~~bash
# Trong THƯ MỤC SANDBOX chứa rules.yml và test.yml:
promtool --version
promtool check rules rules.yml
promtool test rules test.yml

# Các flags dưới đây có ở những release mới, kiểm với --help trước:
promtool test rules --help
promtool test rules --debug test.yml
~~~

Ví dụ đầu ra mong muốn:

~~~text
Unit Testing:  test.yml
  SUCCESS
~~~

Khi failed, đọc đủ phần:

~~~text
exp: expected samples / alerts (nhãn + giá trị)
got: actual samples / alerts
~~~

**Đừng chỉ tìm lỗi numeric.** Nếu `got` thiếu nhãn `service` hoặc thừa `instance`, đó là một regression ngay cả khi `value` đúng. Với `--diff` (có thể experimental ở một số release), tập trung vào các thay đổi về labelsets, number of series và time; lưu artifacts vào CI.

## 35. Vì sao alert test cần một mốc pending và một mốc firing?

`CheckoutErrorRatioHigh` có:

~~~yaml
expr: '(service:http_errors:ratio5m > 0.20) and on(service) (service:http_requests:rate5m > 1)'
for: 2m
~~~

Ở fixtures, ratio là `0.25` và traffic là `4 req/s`, nên điều kiện đúng sau khi `rate[5m]` có đủ samples. Nhưng **Prometheus không firing ngay**: nó giữ trạng thái pending trong khoảng `for: 2m`.

| Eval time | Ý nghĩa | `alert_rule_test` cần kỳ vọng |
|---|---|---|
| `0m` | Counter chỉ có một sample, `rate` chưa tạo kết quả hợp lệ | Không firing |
| `2m` | Điều kiện đã đúng nhưng chưa đủ thời gian pending | `exp_alerts: []` |
| `5m` | Đã vượt `for` qua các evaluation intervals | Firing |
| `10m` | Điều kiện vẫn đúng và alert vẫn firing | Đúng expanded labels/annotations |

Trong `alert_rule_test`, `exp_alerts` mô tả **alerts đang firing**, không phải pending; một pending alert sẽ không có mặt trong danh sách kỳ vọng. Cần ít nhất một test khi điều kiện là **false**, một test pending và một test firing để kiểm semantics theo thời gian.

## 36. Dùng `external_labels` và `external_url` trong alert template tests

Một số templates sử dụng các variables của Prometheus:

~~~text
{{ $labels.service }}
{{ $externalLabels.cluster }}
{{ $externalURL }}
~~~

Theo tài liệu unit testing, test group có thể khai báo:

~~~yaml
tests:
  - name: alert-template-environment
    interval: 1m
    external_labels:
      cluster: staging
    external_url: "https://prometheus.example.internal"
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '0x10'
    alert_rule_test: []
~~~

Nếu alert annotation dùng các fields này, `exp_annotations` phải match **chuỗi render thực**. Tránh dựa vào externalLabels như thể chúng tự được thêm vào raw local TSDB series; external labels là một phần của ngữ cảnh trao đổi ra ngoài/alert templating. `external_labels` trong test group chủ yếu giúp mô phỏng template context, còn test labelset của PromQL cần được assert riêng.

## 37. Test zero traffic và mẫu số rỗng

Một SLI error ratio:

~~~promql
sum by(service) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by(service) (rate(http_requests_total[5m]))
~~~

Khi traffic bằng 0 có thể xuất hiện:

- Không có **bất kỳ series** nào (chưa có exporter/object, no data).
- Có Counter series nhưng **không tăng**; denominator = 0, dẫn tới `0/0` dạng `NaN`, không phải một tỷ lệ 0%.
- Có samples trong quá khứ nhưng hiện đã stale/missing.
- Chỉ có denominator từ một job nhưng numerator absent, phép chia vector matching trả empty.

Một thiết kế SLO nên có **volume gate** và kiểm availability riêng, ví dụ:

~~~promql
(
  sum by(service) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by(service) (rate(http_requests_total[5m]))
)
and on(service)
(
  sum by(service) (rate(http_requests_total[5m])) > 1
)
~~~

**Không mặc định biến `No data` hoặc `NaN` thành 0% lỗi**, vì một service không phục vụ request do down có thể bị dashboard báo hoàn toàn khỏe. Bổ sung fixture với traffic zero và expectation phù hợp với **business policy** của hệ thống.

## 38. Float tolerance: `fuzzy_compare` không phải “bỏ kiểm giá trị”

Với `value: 0.375`, số có thể được biểu diễn chính xác trong nhị phân; các ratios khác như `1/3` không thể. `fuzzy_compare: true` được tài liệu mô tả là bỏ qua sai khác rất nhỏ ở bit cuối của mantissa.

Nó **không** nên cho phép các lỗi:

~~~text
Expected 0.25 ; Got 0.2666667   → FAILURE nghiệp vụ
Expected 4.00 ; Got 8.00        → FAILURE duplicate
Expected labels service ; Got instance → FAILURE label contract
~~~

Nếu expected numeric khác đáng kể do `rate()` extrapolation hoặc histogram interpolation, sửa fixture/công thức theo engine thật; không nới tolerance một cách tùy tiện để che lỗi logic.

## 39. Kiểm `histogram_quantile` bằng cumulative buckets

Tách một fixture histogram **độc lập** khỏi fixture duration sum/count ở phần trước. Hai instances `a` và `b` có classic histogram buckets giống hệt boundaries `0.1`, `0.5`, `1` và `+Inf`:

~~~yaml
input_series:
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="0.1"}'
    values: '0x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="0.5"}'
    values: '0+90x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="1"}'
    values: '0+90x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
    values: '0+90x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="0.1"}'
    values: '0x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="0.5"}'
    values: '0x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="1"}'
    values: '0+150x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
    values: '0+150x10'
~~~

Kết quả `rate(...[5m])` tại `10m`:

| `le` | a buckets/s (cumulative) | b buckets/s (cumulative) | Global buckets/s |
|---|---:|---:|---:|
| 0.1 | 0 | 0 | 0 |
| 0.5 | 1.5 | 0 | 1.5 |
| 1 | 1.5 | 2.5 | 4 |
| +Inf | 1.5 | 2.5 | 4 |

Global p95:

~~~text
quantile rank = 0.95 × 4 = 3.8 observations/s
previous cumulative bucket (le=0.5) = 1.5
current cumulative bucket  (le=1.0) = 4.0

p95 ≈ 0.5 + ((3.8 - 1.5) / (4.0 - 1.5)) × (1.0 - 0.5)
    = 0.5 + (2.3/2.5) × 0.5
    = 0.96 seconds
~~~

PromQL:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(rpc_latency_seconds_bucket[5m])
  )
)
~~~

Expected:

~~~yaml
- expr: |
    histogram_quantile(
      0.95,
      sum by (service, le) (
        rate(rpc_latency_seconds_bucket[5m])
      )
    )
  eval_time: 10m
  exp_samples:
    - labels: '{service="checkout"}'
      value: 0.96
~~~

Điểm quan trọng: **`le` phải tồn tại trong input cho classic histogram quantile và được giữ trong `sum by(service,le)`**, nhưng sẽ **không có `le` ở output** của `histogram_quantile`.

## 40. Vì sao không được trung bình các p95 theo instance?

Với cùng dataset histogram ở mục 39:

~~~text
Instance a p95 ≈ 0.48 s
Instance b p95 ≈ 0.975 s
Avg(per-instance p95) ≈ 0.7275 s   (SAI cho global p95)

Global p95 từ tổng cumulative buckets = 0.96 s
~~~

Hai phép tính khác nhau rất xa dù **không có bug syntax**. Khi test chỉ có một instance, `avg(p95)` và global p95 có thể trùng nhau khiến lỗi không lộ ra. Vì vậy phải có ít nhất **hai phân phối khác nhau với tần suất khác nhau**.

Sai:

~~~promql
avg by(service) (
  histogram_quantile(
    0.95,
    sum by(service,instance,le)(rate(rpc_latency_seconds_bucket[5m]))
  )
)
~~~

Đúng:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(rpc_latency_seconds_bucket[5m])
  )
)
~~~

**Caveat:** dữ liệu histogram có buckets là ước lượng quantile từ phân phối tích lũy, không là exact p95 của raw observations. Fixture phải có monotonically nondecreasing cumulative bucket counts và `+Inf`. Khi series từ exporters có **khác bucket boundaries**, phải chuẩn hóa cấu hình histogram trước khi kỳ vọng global aggregation phản ánh một phân phối nhất quán.

## 41. Native histogram test: float và histogram không thể xem như nhau

Prometheus phiên bản mới hỗ trợ **native histogram samples**. Trong unit-test format hiện hành, một native histogram có thể mô tả bằng notation đặc biệt (schema, count, sum, zero bucket, buckets). Đây là cú pháp **phụ thuộc version** và cần đối chiếu phần native histogram trong tài liệu unit testing.

Với native histogram, biểu thức có thể là:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(rpc_latency_seconds[5m])
  )
)
~~~

Khác classic histogram:

- Không cần `le` trong `by` của native histogram, vì buckets được mã hóa bên trong histogram sample.
- `sum` phải xử lý tương thích histogram schemas; hỗn hợp floats/native histogram có thể tạo annotations hoặc loại kết quả không mong muốn.
- Một test chỉ assert `value: 0.96` cho classic histogram **không** đồng nghĩa native histogram cũng có cùng p95; sai khác interpolation/schema/bucket layout là bình thường.
- Nếu cần kiểm chính native histogram output, tham khảo fields `exp_histograms` và native sample syntax ở bản `promtool` đang chạy, không ép histogram thành một float đơn giản.

Thiết kế regression: một test kiểm số lượng observations bằng `histogram_count(rate(...))`, một test mean qua `histogram_avg(rate(...))`, một test quantile và một test khi metrics gồm mixed float/native histogram segments. Không bật experimental features production chỉ để test một bài học.

## 42. Test labels khi recording rules được sửa

Cho recording rule ban đầu:

~~~yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (service) (
      rate(http_requests_total[5m])
    )
~~~

Một người sửa thành:

~~~yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (instance) (
      rate(http_requests_total[5m])
    )
~~~

Kết quả numeric vẫn có thể xuất hiện, nhưng nhãn `service` biến mất. Oracle cũ:

~~~yaml
- expr: 'service:http_requests:rate5m'
  eval_time: 10m
  exp_samples:
    - labels: 'service:http_requests:rate5m{service="checkout"}'
      value: 4
~~~

sẽ **FAIL** vì query mới tạo các series theo `instance`, ví dụ 1.5 và 2.5. Đó là hành vi mong muốn của test: phát hiện thay đổi contract mà PromQL parser không thể bắt.

Đặt tên rule chứa `:rate5m` là quy ước tổ chức, không phải lời hứa tự động của Prometheus. Khi dùng recorded `rate5m`, **không áp thêm `rate(...[5m])`** vì đó đã là Gauge rates, không còn Counter raw.

## 43. Test ma trận theo labels và cases thay vì chỉ happy path

| Nhóm case | Input variation | Điều phải assert |
|---|---|---|
| Happy path | Một service, hai instances, cả 200/500 | Global rate4, error ratio0.25, mean0.375 |
| Multi-service | Checkout + search | **Hai** output series, không gộp service |
| Multi-region | Checkout VN + SG | Regional/global labels đúng hợp đồng |
| Multi-container | Một Pod có api và sidecar | `group_left` trả đủ 2 containers |
| KSM duplicate | Hai KSM copies cùng Pod | Nhận diện RHS duplicate hoặc normalize có kiểm chứng |
| Missing numerator | Không có 5xx Counter | Trả empty/0 theo policy, không tự giả định |
| Zero denominator | Counter không tăng | Kiểm NaN/No data và volume gate |
| Counter reset | Series reset giữa cửa sổ | `rate` reset-aware, không âm |
| Scrape gap | `_` giữa samples | Cửa sổ và extrapolation đúng |
| Stale metric | `stale` sau một mốc | Instant query không giữ sample không hợp lệ |
| Partial HA | Mất một replica | Dedup/coverage vẫn đúng, cảnh báo replica độc lập |
| Metric type | Native histogram hoặc float | Query xử lý đúng sample type |
| Label churn | Thêm `region`, `revision`, `uid` | Aggregation không vô tình giữ nhãn dynamic |
| Time boundary | Eval sát mốc đầu/cuối range | Pin PromQL version semantics |
| Alert `for` | Condition true nhưng chưa đủ thời gian | Pending không bị xem là firing |
| Alert template | Service name/cluster labels | Expanded labels/annotations chính xác |

Một suite mạnh phải có **bài test thất bại có chủ đích** trước khi fix regression; nếu mọi test vẫn xanh khi đổi `service` thành `instance`, suite đang kiểm sai chỗ.

## 44. CI: chạy lint, PromQL tests và bảo vệ hợp đồng trước khi merge

Ví dụ một CI job chạy trên sandbox/build agent đã có `promtool`:

~~~bash
# Không kết nối production; chỉ đọc files được checkout trong CI.
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Pipeline logic:

~~~mermaid
flowchart LR
  PR["PR đổi rules / PromQL"] --> LINT["promtool check rules"]
  LINT --> TEST["promtool test rules"]
  TEST --> CONTRACT["Review exp_samples: nhãn + giá trị + absence"]
  CONTRACT --> CANARY["Staging canary: runtime labels/targets"]
  CANARY --> APPROVE["Review & merge"]
~~~

**Gợi ý điều kiện bắt buộc:**

1. Pin version `promtool` tương thích production, lưu version trong CI artifacts.
2. Khi rule files được sửa, suite unit tests cho rule liên quan phải chạy.
3. Không cho phép sửa `exp_samples` chỉ để khớp output mới nếu **output contract không được người sở hữu SLO phê duyệt**.
4. Khi thay đổi `rate` window, traffic gate, alert `for` hay annotations, cập nhật tests cho tất cả relevant time points.
5. Test output nên có diff và JUnit artifacts khi runner hỗ trợ, nhưng không để secret tokens/labels nhạy cảm vào CI logs.
6. Kiểm staging/canary riêng để bắt job/instance/cluster labels thật, double scrape và rule loading, vì fixtures không tự kiểm nguồn runtime.

`promtool test rules` chạy trên **fixture TSDB in-memory của test process**; nó không thay thế load test Prometheus dưới hàng triệu series, query timing, TSDB storage pressure hoặc HA dedup integration.

## 45. Failing test có chủ đích: kiểm suite có bắt lỗi không

Trong một **bản sao sandbox** của `rules.yml`, thử một trong các mutations:

~~~text
A. Đổi by(service) thành by(instance)
B. Đổi code=~"5.." thành code="200"
C. Đổi error threshold 0.20 thành 0.30
D. Đổi alert for: 2m thành for: 0m
E. Bỏ group_left(label_team) hoặc đổi join key
F. Dùng avg(rate(_sum)/rate(_count)) thay weighted mean
~~~

Expected regression behavior:

- A → recorded labels/value test FAIL.
- B → ratio dự kiến 0.25 bị thay bằng 0.75 (success/total) → FAIL.
- C → alert vốn firing sẽ không firing → FAIL.
- D → test tại mốc pending `2m` có thể chuyển thành firing → FAIL.
- E → Join thiếu labels hoặc matching error → FAIL trong test phù hợp.
- F → Weighted mean 0.375 biến thành 0.34 → FAIL.

Nếu suite không bắt được mutation, bổ sung **fixture và expected assertions**, không chỉ bổ sung các query có happy-path values tình cờ giống nhau.

## 46. Case study A — Chỉ số đúng nhưng nhãn `team` mất

Một recording rule:

~~~promql
sum without(instance, pod) (rate(http_requests_total[5m]))
~~~

trước đây giữ `team` vì instrumentation đã gắn nhãn này. Sau refactor, một layer relabeling loại `team` tại scrape, nhưng rule vẫn trả tổng traffic đúng. Alertmanager route theo `team`, nên mọi alert rơi vào default receiver.

**Điều test phải bắt:** expected labels chứa `team="payments"` khi hợp đồng yêu cầu. Nếu `team` là nhãn nghiệp vụ được lấy từ KSM metadata, cần một join/recording pipeline chính xác và test uniqueness của mapping.

**Điểm mù:** một unit test chỉ với input có `team` sẽ không phát hiện relabel production đã xóa nhãn đó. Kết hợp **integration test kiểm raw labels** và unit test để bảo vệ từ đầu đến cuối.

## 47. Case study B — Trùng job scrape khiến 5xx totals gấp đôi

Một team thêm scrape job `api-v2` bên cạnh `api-v1`, cùng thu một endpoint chứa `http_requests_total`. Dashboard:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

đột ngột tăng từ 4 lên 8 req/s, nhưng ứng dụng không có thay đổi traffic. Error ratio `sum(errors)/sum(all)` vẫn là 25%, nên một test **chỉ check ratio** có thể báo PASS.

### Kế hoạch kiểm

1. Assert cả total request rate và error rate, không chỉ ratio.
2. Trong runtime, kiểm `count by(job)` và target URLs/metrics paths.
3. Định nghĩa một authoritative source selector hoặc giải quyết duplicate scraping ở cấu hình.
4. Test có đủ `job` và `replica` labels để phân biệt hai nguồn; không cố `sum without(job)` để xóa hậu quả vì phép sum vẫn đếm cả hai.

**Bài học:** con số tỷ lệ đúng chưa đủ đảm bảo mọi thành phần của tử/mẫu là đúng.

## 48. Case study C — `bool` khiến dashboard đếm “healthy” cả Pod không Ready

Một query:

~~~promql
count by(namespace) (kube_pod_status_ready{condition="true"} == bool 1)
~~~

khi gauge có cả 0 và 1, `== bool 1` **giữ cả hai series** với values lần lượt 1/0. `count` tiếp tục đếm tất cả **series hiện diện**, không chỉ samples bằng 1, nên báo nhiều Pod Ready hơn thực tế.

Đúng cho số lượng Ready:

~~~promql
sum by(namespace) (
  kube_pod_status_ready{condition="true"} == 1
)
~~~

Test phải đưa vào ít nhất một Pod `Ready=0`, rồi assert output. Một test chỉ có Pods đều Ready không thể bắt lỗi này.

## 49. Case study D — Stale series bị ngụy trang thành traffic 0

Một hệ thống dashboard dùng `sum(rate(http_requests_total[5m])) or vector(0)` để luôn hiển thị một số. Khi Prometheus mất kết nối exporter, Counter biến mất và panel vẫn vẽ `0` — đội vận hành tưởng không có khách hàng gọi service.

**Test cần có hai trường hợp riêng biệt**:

1. Exporter còn UP, Counter có series nhưng tốc độ thật bằng 0.
2. Exporter mất, metric absent/stale, expected **No data hoặc một signal lỗi độc lập**.

Không dùng một oracle `value: 0` cho cả hai. Có thể tạo alert `up == 0` và `absent_over_time` theo expected targets, nhưng đừng biến quy trình xử lý thiếu monitoring thành một phép `or vector(0)` đơn giản.

## 50. Lab A — Tạo hai file và chạy một test suite trong sandbox

**Mục tiêu:** kiểm thử biểu thức PromQL không cần chạy Prometheus Server hoặc đọc TSDB production. Yêu cầu môi trường học tập có `promtool` và quyền tạo files riêng **của người học**.

1. Tạo thư mục sandbox riêng, ví dụ `promql-tests/`. Không sao chép secrets hoặc production TSDB.
2. Sao chép nguyên khối `rules.yml` ở mục 32 vào file `rules.yml`.
3. Sao chép nguyên khối `test.yml` ở mục 33 vào file `test.yml`.
4. Chạy lần lượt:

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

5. Kiểm `promtool` in SUCCESS; nếu FAILED, phân loại lỗi YAML/schema, expression parser, expected labels hoặc expected values.
6. So bảng oracle ở các mục 6–7 với kết quả chạy.

**Kết quả cần nộp:**

~~~text
promtool version: ...
check rules: PASS/FAIL
test rules: PASS/FAIL
Matched expected samples:
  service:http_requests:rate5m{service="checkout"} = 4
  service:http_errors:ratio5m{service="checkout"} = 0.25
  weighted mean{service="checkout"} = 0.375
Alert:
  at 2m = not firing
  at 10m = firing with service=checkout, severity=warning, team=checkout
~~~

**PASS lab A:** giải thích được từng expected sample **theo công thức và nhãn**, không chỉ chụp ảnh terminal “SUCCESS”.

## 51. Lab B — Kiểm `group_left` và duplicate KSM

### Phần 1 — Một RHS per Pod

Dùng fixture 3 container CPU series + 2 `kube_pod_labels` series như mục 11. Chạy expression:

~~~promql
container_cpu_usage_cores
  * on(namespace,pod) group_left(label_team)
kube_pod_labels
~~~

Expected đúng ba outputs:

~~~text
checkout-a/api:     0.5 core, label_team="payments"
checkout-a/sidecar: 0.1 core, label_team="payments"
checkout-b/api:     0.25 core, label_team="payments"
~~~

### Phần 2 — Tạo bản sao dữ liệu KSM trên sandbox

Thêm một input series có **cùng namespace/pod** nhưng khác `instance="ksm-b"`, rồi thêm `instance="ksm-a"` vào RHS cũ. Query có thể bị lỗi duplicate matching key.

Không lạm dụng `group_left` để giải quyết; kiểm:

~~~promql
count by(namespace,pod) (kube_pod_labels) > 1
~~~

Sau đó xây policy lựa chọn một source authoritative hoặc dedup logical KSM per Pod, rồi kiểm labels sau join không bị thay đổi. Với trường hợp mong đợi lỗi query, thực hiện integration assertion qua query API hoặc test runner chuyên assert errors; không ghi `exp_samples: []` để đánh lừa rằng query lỗi là kết quả empty vector hợp lệ.

**PASS lab B:** phân biệt nhiều containers bên trái với nhiều KSM copies bên phải, và hiểu uniqueness requirement của `group_left`.

## 52. Lab C — Thiết kế test classic histogram p95

Trong một test group **riêng** với `interval: 1m`, dùng tám `rpc_latency_seconds_bucket` series ở mục 39. Thêm:

~~~yaml
promql_expr_test:
  - expr: |
      histogram_quantile(
        0.95,
        sum by(service,le)(rate(rpc_latency_seconds_bucket[5m]))
      )
    eval_time: 10m
    exp_samples:
      - labels: '{service="checkout"}'
        value: 0.96
~~~

**Yêu cầu giải thích bằng tay:**

1. Vì sao classic histogram buckets là **cumulative**?
2. Tại sao `sum by(service,le)` phải giữ `le`?
3. Vì sao output quantile không có nhãn `le`?
4. Tại sao p95 global là khoảng 0.96 s, còn trung bình p95 riêng lẻ chỉ 0.7275 s?
5. Nếu instance b dùng buckets khác a, điều gì phải kiểm trước aggregation?
6. Nếu có một duplicate HA series, làm sao p95/counts có thể bị ảnh hưởng?

**PASS lab C:** tính đúng bucket aggregation, thấy quantile interpolation chỉ là ước lượng và không trộn histogram với scalar averages.

## 53. Lab D — Mutation testing đối với recording/alerting rule

Trong bản sao sandbox của hai file ở mục 32–33:

1. Chạy suite nguyên bản để lấy baseline.
2. **Chỉ trong sandbox**, đổi `sum by(service)` của `service:http_requests:rate5m` thành `sum by(instance)`.
3. Chạy lại `promtool test rules test.yml`.
4. Ghi diff expected/actual về **nhãn** và values.
5. Khôi phục rule, xác nhận PASS.
6. Đổi alert threshold `0.20` thành `0.30` và chạy test. Lúc này tỷ lệ lỗi fixture 0.25 không còn vượt threshold, `alert_rule_test` mốc 10m phải FAIL vì expected firing.
7. Khôi phục rule một lần nữa.

### Báo cáo

| Mutation | Test phát hiện gì? |
|---|---|
| `by(service)` → `by(instance)` | Lost service label, wrong cardinality/value |
| Alert `>0.20` → `>0.30` | No expected firing alert |
| Thêm scrape duplicate vào fixture | Total request rate không còn 4 |

**PASS lab D:** chứng minh tests bắt được ít nhất một thay đổi nhãn và một thay đổi hành vi alert, không chỉnh oracle cho xanh.

## 54. Lab E — Test regression khi nhãn `region` được thêm vào

Tạo một test group khác, hai nguồn có:

~~~yaml
input_series:
  - series: 'http_requests_total{service="checkout",method="GET",region="vn",instance="a"}'
    values: '0+60x10'
  - series: 'http_requests_total{service="checkout",method="GET",region="sg",instance="b"}'
    values: '0+120x10'
~~~

Hai hợp đồng khác nhau:

**Global per service:**

~~~promql
sum by(service,method) (rate(http_requests_total[5m]))
~~~

Expected:

~~~text
{service="checkout",method="GET"} = 3 req/s
~~~

**Regional per service:**

~~~promql
sum by(service,method,region) (rate(http_requests_total[5m]))
~~~

Expected:

~~~text
{service="checkout",method="GET",region="vn"} = 1 req/s
{service="checkout",method="GET",region="sg"} = 2 req/s
~~~

Nếu chọn `sum without(instance)`, region được giữ lại và **global contract FAIL**. Nếu cần regional contract, `region` phải được cố ý ghi vào tên/metadata/consumer expectations chứ không xuất hiện bất ngờ.

**PASS lab E:** test xác nhận đúng số lượng series, labels và values cho cả global và regional aggregations.

## 55. Câu hỏi tự đánh giá có đáp án

**1. Vì sao chỉ kiểm value của một query PromQL là chưa đủ?**

**Đáp án:** output còn có **nhãn, số lượng series, metric name, thời gian và sample type**. Một value đúng nhưng mất `service` có thể làm alert routing sai.

**2. Công cụ chính thức nào kiểm PromQL với fixture samples và expected outputs?**

**Đáp án:** `promtool test rules test.yml`, với `promql_expr_test` và `exp_samples`.

**3. `promtool check rules` có tương đương `promtool test rules` không?**

**Đáp án:** không. `check rules` kiểm tính hợp lệ cấu trúc/parser, còn `test rules` thực thi trên fixtures và so expected outputs.

**4. `0+60x10` có bao nhiêu samples?**

**Đáp án:** **11**: 0,60,120,...,600. `x10` là mười bước **sau sample đầu**.

**5. Với `interval: 1m`, Counter tăng 60 mỗi phút có `rate` khoảng bao nhiêu?**

**Đáp án:** **1/giây** khi cửa sổ đủ samples, không có reset và được đánh giá theo semantics thời gian phù hợp.

**6. Fixture hai instances ở mục 11 cho tổng traffic bao nhiêu?**

**Đáp án:** **4 requests/s** = 1 + 0,5 + 2 + 0,5.

**7. Cùng fixture có 5xx rate bao nhiêu?**

**Đáp án:** **1 request/s** = 0,5 + 0,5.

**8. Global 5xx ratio của fixture là gì?**

**Đáp án:** **0,25 (25%)** vì 1 error/s chia 4 requests/s.

**9. Trung bình đơn giản hai per-instance error ratios có đúng global ratio không?**

**Đáp án:** không; trong fixture ra khoảng **26,67%**, còn đúng là **25%** vì phải weighted theo traffic.

**10. Global mean latency của fixture duration sum/count là gì?**

**Đáp án:** **0,375 giây** = (18+72)/(90+150) = 90/240.

**11. Vì sao `avg(0.2,0.48)=0.34` không phải mean latency toàn service?**

**Đáp án:** hai instances có **90 và 150 observations/min** khác nhau; phải dùng tổng duration sum chia tổng count.

**12. `sum by(service,method)` giữ những nhãn nào?**

**Đáp án:** giữ `service` và `method`, loại các nhãn khác khỏi output aggregate.

**13. `sum without(instance,job,code)` có luôn tương đương `sum by(service,method)` không?**

**Đáp án:** không. Khi input có nhãn mới như `region`, `without` **giữ region**, dẫn tới output contract khác.

**14. `up == 1` trả series có value=0 không?**

**Đáp án:** không; đó là phép lọc, không có `bool`, nên series value0 bị loại.

**15. `up == bool 1` trả gì cho series đã hiện diện nhưng value0?**

**Đáp án:** một output sample **value=0**, các nhãn vẫn tồn tại (metric name được loại theo semantics `bool`).

**16. `up{job="missing"} == bool 1` có tự sinh 0 không?**

**Đáp án:** không. Input empty → output **empty vector**, không xuất sample value0.

**17. Trong test YAML, kiểm expected output rỗng bằng cách nào?**

**Đáp án:** dùng `exp_samples: []`.

**18. `absent(up{job="missing"})` có thể tạo output gì?**

**Đáp án:** một sample giá trị 1, labels được suy từ equality matcher, chẳng hạn `{job="missing"}`.

**19. `_` và `stale` trong input_series khác nhau thế nào?**

**Đáp án:** `_` là thiếu sample tại một slot; `stale` là staleness marker, khiến instant selector sau mốc đó không dùng lại sample cũ như bình thường.

**20. Vì sao cần pin PromQL version khi test sát biên cửa sổ?**

**Đáp án:** Prometheus v3 dùng range/lookback **trái mở, phải đóng**, ảnh hưởng samples tại đúng boundary so với phiên bản cũ.

**21. Tại sao phải `rate` Counter trước `sum`?**

**Đáp án:** Counter resets xảy ra theo từng series; nếu sum raw Counter trước, reset một instance có thể gây kết quả tổng sai.

**22. `increase` của Counter integer có luôn là integer không?**

**Đáp án:** không. Extrapolation của `increase` có thể tạo số thập phân.

**23. `group_left(label_team)` ở ví dụ join là để làm gì?**

**Đáp án:** cho phép nhiều container series phía trái match một Pod series phía phải, đồng thời copy `label_team` từ RHS.

**24. Có thể dùng `instance` mặc định để join KSM với container metrics không?**

**Đáp án:** không. `instance` thường là scrape endpoint riêng, không phải shared Pod identity.

**25. Hai KSM replicas cùng có namespace/pod key trên RHS thì sao?**

**Đáp án:** có thể gây **many-to-many/multiple matches error**. Phải đảm bảo RHS unique theo join key, không dùng `group_left` như cách lách.

**26. `max by(namespace,pod,label_team)` có luôn là cách dedup KSM chính xác không?**

**Đáp án:** không; nó có thể che duplicate hoặc giữ nhiều RHS nếu `label_team` xung đột. Cần xác minh nguồn và logical uniqueness.

**27. Sau aggregation `sum by(service)`, metric name còn là `http_requests_total` không?**

**Đáp án:** không. Aggregate output thông thường không giữ `__name__`.

**28. Recording rule `record: service:http_requests:rate5m` khác expression tổng hợp thuần ở đâu?**

**Đáp án:** nó tạo **metric name mới** `service:http_requests:rate5m` cho series được lưu, với labels từ expression.

**29. Có nên áp `rate()` lần nữa trên recorded `:rate5m` không?**

**Đáp án:** không, vì recorded rate đã là rate/gauge, không còn Counter thô.

**30. `alert_rule_test` dùng `exp_alerts` để kiểm pending hay firing?**

**Đáp án:** **firing**. Pending alert chưa xuất trong danh sách kỳ vọng.

**31. Với `for: 2m`, vì sao test tại `2m` có thể mong `exp_alerts: []`?**

**Đáp án:** điều kiện mới đúng sau khi Counter có đủ mẫu, chưa pending đủ hai phút; test ở `10m` cho firing.

**32. Cần assert gì trong alert test ngoài alertname?**

**Đáp án:** full `exp_labels` như `service,severity,team` và `exp_annotations` sau template expansion.

**33. `group_eval_order` giúp gì?**

**Đáp án:** xác định thứ tự evaluate các groups có phụ thuộc; không nên dựa vào lịch ngầm của nhiều groups.

**34. Classic histogram p95 toàn service phải tổng hợp gì trước?**

**Đáp án:** `sum by(service,le)(rate(metric_bucket[W]))`, rồi `histogram_quantile`, giữ `le` khi aggregate buckets.

**35. Global p95 trong fixture histogram ở bài khoảng bao nhiêu?**

**Đáp án:** **0,96 giây**, nội suy từ global cumulative buckets; không phải trung bình per-instance p95.

**36. Native histogram luôn có `le` label như classic histogram không?**

**Đáp án:** không. Native histogram giữ phân phối trong sample; PromQL aggregation/quantile có semantics và feature support riêng.

**37. `fuzzy_compare: true` có thể chấp nhận ratio 0.2667 thay vì 0.25 không?**

**Đáp án:** không nên; nó chỉ nới khác biệt float rất nhỏ ở bit cuối, không sửa logic.

**38. Vì sao test ratio có thể PASS dù toàn bộ request counts bị nhân đôi?**

**Đáp án:** nếu tử và mẫu cùng bị nhân đôi do duplicate scrape, tỷ lệ vẫn giữ nguyên; cần assert counts và nguồn data.

**39. Mutation test có mục đích gì?**

**Đáp án:** thử thay đổi rule có chủ đích trong sandbox để chứng minh suite **thực sự phát hiện regression** về nhãn, giá trị hoặc alert behavior.

**40. Điều gì khiến một bộ PromQL tests sẵn sàng merge?**

**Đáp án:** có fixtures đa dạng, explicit expected labelsets/values/empty results, cả pending/firing alert tests, `promtool` version pin, CI PASS và canary kiểm runtime labels/duplicate sources/No data.

## 56. Runbook chẩn đoán khi `promtool test rules` FAIL

### Bước 1 — Phân biệt parser/schema với assertion failure

| Thông báo | Nhóm nguyên nhân | Việc cần làm |
|---|---|---|
| YAML unmarshal / field not found | Test file schema sai hoặc promtool release cũ | Kiểm indent/fields/version docs |
| Parse error trong expr | PromQL syntax sai | Kiểm ngoặc, range selectors, bool/on/group_left |
| Duplicate series input | Hai input series trùng metric + labelset trong cùng fixture | Kiểm labels và fixture definitions |
| Expected 1 sample, got 0 | No data, selector/matching/time window | Kiểm label matchers, eval_time, staleness |
| Expected 1, got 2 samples | Aggregation còn nhãn / duplicate | Kiểm by/without, job/replica/source |
| Values khác | Formula/unit/reset/extrapolation | Tính Counter tăng, rate, sum/count |
| Labels khác | Contract nhãn bị đổi | Đối chiếu metric name, group labels, on/ignoring |
| Many-to-many matching error | RHS hoặc join key không unique | Kiểm count by(join keys), source duplication |
| Alert không firing | Expression false hoặc chưa hết `for` | Kiểm rule evaluation timeline, traffic gate |
| Alert labels/annotations sai | Rule labels/templates khác expected | Kiểm expanded templates và external labels |
| CI PASS nhưng production khác | Dữ liệu/labels thực khác fixture | Canary Targets API, endpoint metrics, HA dedup |

### Bước 2 — In oracle trước khi sửa expression

~~~text
Business question:
Expected metric name:
Expected labelset (đúng các key/value):
Expected value and unit:
Expected series count:
Expected empty / zero behavior:
Expected evaluation time & window:
Engine/promtool version:
~~~

Nếu output thay đổi hợp lệ do yêu cầu mới, sửa **business contract trước**, rồi cập nhật fixture/expected result sau review. Nếu chỉ vì test đỏ, không đổi expected từ `0.25` thành `0.2667` mà bỏ qua lỗi weighted ratio.

### Bước 3 — Tính riêng từng đoạn con

Với error ratio, kiểm từng expression:

~~~promql
sum by(service)(rate(http_requests_total{code=~"5.."}[5m]))
sum by(service)(rate(http_requests_total[5m]))
~~~

Với latency, kiểm riêng `_sum` và `_count`; với histogram kiểm riêng các buckets theo `le`; với join, kiểm `count by(namespace,pod)` ở RHS. Khi các đoạn con đều đúng mới kiểm nhãn/logic của phép toán cuối.

### Bước 4 — Rà timestamp và staleness

Kiểm `input_series.values` có đủ samples, `interval` khớp assumptions, `eval_time` không ở bên ngoài fixture và Prometheus version có range-boundary semantics khác không. Với alert `for`, dựng timeline từng mốc rule evaluation để biết pending bắt đầu lúc nào.

### Bước 5 — Xác nhận bằng canary, không query production để sửa oracle

Nếu unit test PASS mà dashboard production sai, điều cần kiểm là **source truth**: exporter labels, jobs, scrape duplicate, KSM/cluster identities, metric relabeling, recording rule load order và remote query dedup. Không copy production credentials hoặc TSDB vào unit test log. Nếu bắt buộc phân tích dữ liệu thật, dùng dataset được kiểm soát/redact và đúng security policy.

## 57. Checklist nghiệm thu trước khi merge PromQL hoặc rules

| Nhóm | Điều kiện cần chứng minh |
|---|---|
| **Business** | Biểu thức phục vụ một câu hỏi rõ: error ratio, latency, availability, capacity...? |
| Business | Đơn vị output được ghi: requests/s, seconds, cores, bytes hoặc ratio? |
| Business | Có quyết định cho zero traffic và No data, không ngầm ép thành healthy 0? |
| **Test input** | Fixture có nhiều instances với traffic **khác nhau**? |
| Test input | Counters có samples đủ dài và đúng `interval`/`eval_time`? |
| Test input | Có Counter reset, scrape gap, stale và missing source khi relevant? |
| Test input | Có high/low traffic, false-positive và boundary conditions? |
| Test input | Có nhiều values/status buckets, Pod states 0/1 nếu relevant? |
| Test input | Có multi-service/region/shard/replica khi cần global SLI? |
| **Values** | Test đúng `rate` trước `sum`, không aggregate Counter raw trước reset handling? |
| Values | Error ratio tính tổng tử chia tổng mẫu, không avg per-instance ratios? |
| Values | Mean latency từ sum/count, không avg per-instance means? |
| Values | Histogram p95 từ tổng cumulative buckets và giữ `le`? |
| Values | Numeric assertions nằm trong tolerance đúng nghĩa, không nới tùy tiện? |
| **Labels** | Có expected `__name__` cho recorded metrics hoặc xác nhận tên bị drop? |
| Labels | `by` và `without` đã được chọn có chủ đích, không giữ nhãn phát sinh? |
| Labels | Expected labelset chỉ rõ `service,method,region,namespace,pod,...`? |
| Labels | Vector matching có đúng `on/ignoring` keys, `group_left/right` cardinality? |
| Labels | Không join bằng `instance` khi hai nguồn dùng instance theo endpoint khác nhau? |
| Labels | Nguồn KSM, HA replicas và scrape jobs không gây duplicate logic? |
| **Absence** | Có test output `exp_samples: []` khi query phải rỗng? |
| Absence | Có test value `0` **khác** empty vector? |
| Absence | `bool`, `and`, `or`, `absent` được hiểu đúng? |
| **Alert** | Rule `for` có pending và firing expected times? |
| Alert | Expected `exp_labels`/`exp_annotations` đầy đủ và khớp routing? |
| Alert | Volume gate không làm mất các service hợp lệ hoặc che No data? |
| **Engine** | `promtool` version được pin và tương thích Prometheus release? |
| Engine | Có regression tests cho v2/v3 range boundary và native histogram khi nâng cấp? |
| Engine | `group_eval_order`/evaluation interval rõ nếu rules phụ thuộc nhau? |
| **CI** | `promtool check rules` và `promtool test rules` PASS trong sandbox? |
| CI | Có mutation test bắt được ít nhất một lỗi nhãn và một lỗi toán học/alert? |
| CI | Reviewers không sửa expected values chỉ để test PASS? |
| **Runtime** | Canary xác minh labels thực từ Targets API/exporter/recording rules? |
| Runtime | Có kiểm trùng scrape, HA dedup, missing targets và permissions? |
| Runtime | Có rollback và monitoring sau rollout cho query latency/cardinality? |

**Nghiệm thu không chỉ là `SUCCESS` trong một file test.** Một suite cần bảo vệ đúng ý nghĩa đầu ra, và canary phải xác nhận fixture assumptions tương ứng với labels/metrics thực tế.

## 58. Tài liệu tham khảo chính thức và lưu ý phiên bản

Đọc theo **đúng phiên bản Prometheus/promtool** đang chạy:

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): schema `rule_files`, `evaluation_interval`, `fuzzy_compare`, `group_eval_order`, `input_series`, `promql_expr_test`, `exp_samples`, `alert_rule_test`, `exp_labels`, `exp_annotations`, ký hiệu `a+bxn`, missing/stale, time control và native histograms.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules`, `promtool test rules`, flags `--run`, `--debug`, `--diff` và JUnit output theo release.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): data types, instant/range vector, time selection, lookback, labels, sample types, query semantics.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregations `by/without`, comparison `bool`, vector matching `on/ignoring/group_left/group_right`, set operators và metric name behavior.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, `absent_over_time`, histogram functions, Counter resets và extrapolation.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording metric names, group interval, quy ước triển khai và thứ tự evaluate.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert state, `for`, `keep_firing_for`, labels/annotations, templates và ngữ nghĩa firing.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant `/api/v1/query`, range `/api/v1/query_range`, cảnh báo/warnings, series và labels.
- [Prometheus — v3 Migration Guide](https://prometheus.io/docs/prometheus/latest/migration/): range selectors/lookback left-open, regex handling khác v2 và các thay đổi liên quan kết quả test ở biên.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): cumulative buckets, tổng hợp quantiles và sự khác biệt của Summary.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): native histogram data model, schema, interpolation, mixed float/histogram caveats.
- [Prometheus — Testing alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): alert test fixtures, expanded labels/annotations, expected firing vs non-firing.

**Giới hạn chính xác:** ví dụ `rules.yml` và `test.yml` đã được soạn theo schema tài liệu chính thức, nhưng việc thực thi `promtool` trên một bản Prometheus cụ thể là bước **thực hành của người học trong sandbox**. Trong quá trình soạn bài, không có lệnh tạo file test ngoài hai tệp được giao, không chạy Prometheus production, không thay rules thật, không chạy vòng Content QA chuyên môn STEP 6.

## 59. Kết luận

Một biểu thức PromQL đúng không chỉ trả đúng số. Nó phải giữ **đúng labelset, metric name, số series, đơn vị, sample type và ngữ nghĩa khi dữ liệu vắng mặt**. `promtool test rules` cho phép đưa các input series tổng hợp vào engine và khai báo oracle bằng `promql_expr_test` / `exp_samples`, hoặc kiểm trạng thái firing cùng labels/annotations bằng `alert_rule_test`.

Các nguyên tắc toán học cần được viết thành regression tests: **`rate` Counter trước `sum`**, global error ratio bằng **tổng error rates chia tổng request rates**, mean latency từ **tổng duration sum/count**, p95 classic histogram từ **bucket rates tổng hợp giữ `le`**. Các phép toán `by/without`, `bool`, `on/ignoring` và `group_left` phải được kiểm cả nhãn lẫn cardinality: mất `service`, thừa `region` hoặc duplicate KSM có thể gây sai SLO/alert routing dù dashboard vẫn hiển thị các con số hợp lý.

Cuối cùng, **zero không phải No data**, pending không phải firing, và một test PASS trên fixture không đảm bảo production labels không đổi. Hãy giữ fixture đa dạng (traffic skew, reset, stale, duplicate, region, Pod states), test theo nhiều `eval_time`, pin phiên bản engine, chạy lint/tests trên CI, thử mutation có chủ đích và canary kiểm scrape/labels thật trước rollout. Một bộ kiểm thử PromQL đáng tin là **hợp đồng có thể chạy lại** giữa người thiết kế SLI, người vận hành Prometheus và người nhận cảnh báo.
