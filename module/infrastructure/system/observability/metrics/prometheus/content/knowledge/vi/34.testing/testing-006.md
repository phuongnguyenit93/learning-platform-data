# Kiểm thử counter đặt lại, mẫu thiếu và dữ liệu không còn hiện hành

Một dịch vụ xử lý thanh toán báo khoảng 10 request/giây. Sau khi Pod khởi động lại, dashboard hiển thị một đỉnh request rate khó giải thích. Một lúc sau, exporter bị lỗi mạng trong hai lần scrape; một cảnh báo biến mất mặc dù ứng dụng chưa phục hồi. Khi Pod bị xóa khỏi Kubernetes discovery, query vẫn trả dữ liệu cũ trong một khoảng rồi bỗng dưng không còn series. Nếu chỉ thử PromQL trên dữ liệu tăng đều và target luôn hiện diện, các lỗi này dễ lọt qua review.

**Counter reset**, **missing sample** và **stale series** là ba tình huống khác nhau:

- **Reset:** một Counter bắt đầu lại từ giá trị nhỏ khi process restart hoặc metric được tái tạo; PromQL cần tính tốc độ tăng qua lần reset đúng cách.
- **Missing sample:** một hoặc vài lần scrape không cung cấp một observation, vì timeout, thất bại exporter, gián đoạn mạng hoặc nguồn chỉ gửi theo đợt.
- **Stale series:** nguồn không còn xuất chuỗi hoặc target biến mất; Prometheus có thể đặt dấu mốc **stale** để instant query ngừng dùng giá trị cũ, thay vì chờ nó tự hết hạn bởi lookback.

Đây là bài trong chương **Kiểm thử** của `OBSERVABILITY_METRICS_PROMETHEUS`, một module về mô hình chuỗi thời gian, scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana và hiệu năng/cardinality. Trọng tâm trực tiếp là **kiểm thử ba hiện tượng trên** bằng `promtool test rules`, PromQL và các phép xác minh trên Prometheus chạy thật; không phải chỉ giải thích cách tạo Counter.

**Nguyên tắc:** **0 không phải missing; missing không nhất thiết là stale; stale không chứng minh target down; Counter reset không đồng nghĩa traffic âm.** Kiểm thử đúng phải nói rõ **đầu vào**, **mốc thời gian**, **biểu thức**, **kết quả kỳ vọng** và **giới hạn điều test đó không chứng minh**.

## 1. Mục tiêu học tập

Sau bài này bạn có thể:

1. Mô tả vòng đời của **Counter**, **sample** và **series** trong Prometheus TSDB.
2. Phân biệt Counter reset thật, Counter giảm do instrumentation sai và Counter reset không quan sát được vì có khoảng thiếu mẫu.
3. Dùng `rate`, `increase` và `resets` đúng thứ tự trước khi aggregate nhiều series.
4. Phân biệt một scrape thất bại, một lần thiếu mẫu đơn lẻ, target biến khỏi discovery và một stale marker.
5. Giải thích **instant selector lookback**, range selector, khoảng thời gian trái mở/phải đóng và staleness.
6. Dùng cú pháp fixtures của `promtool test rules`: `a+bxn`, `_`, `_xN` và `stale`.
7. Viết unit tests cho **recording rules** và **alerting rules** ở các thời điểm trước/sau reset/missing/stale.
8. Test alert `for` và `keep_firing_for` khi dữ liệu trở thành empty, không nhầm `ALERTS` với notification delivery.
9. Thiết kế No Data policy dựa trên expected target inventory, tránh biến missing thành 0 theo mặc định.
10. Phân biệt unit test thuần PromQL với integration test scrape/TSDB/remote storage và xác minh bằng Prometheus HTTP API.
11. Xây bảng kiểm CI, canary, rollback và runbook khi dashboard hoặc alert xuất hiện kết quả sai.

## 2. Mô hình tư duy: tên metric, labelset, timestamp, value

```text
http_requests_total{job="checkout", instance="pod-a", code="200"}
  (t=00s, v=100)
  (t=15s, v=130)
  (t=30s, v=155)
  (t=45s, v=6)    ← process restart, Counter reset
  (t=60s, v=20)
```

Một time series được định danh bởi **metric name và toàn bộ labels**. Từng sample có **timestamp** và **value** (float hoặc native histogram). Với Counter float, value được kỳ vọng **không giảm** trong một incarnation của process, trừ reset. Series labelset vẫn có thể giữ nguyên qua restart.

### 2.1. Quan hệ giữa sample và một lần scrape

Một lần scrape thành công có thể nhận hàng trăm/hàng triệu metric samples. Một lần scrape thất bại thường khiến Prometheus ghi `up=0` cho target còn trong scrape pool, nhưng **không có observation mới hợp lệ cho các metric ứng dụng**; những series cũ có thể được đánh dấu stale theo ingestion semantics.

**Không suy ngược** “vắng một sample tại t=30s” thành “có chính xác một HTTP scrape lỗi”. Nguồn OTLP/remote-write có thể tạo dữ liệu bất thường dù không dùng scrape; một series cũng có thể biến mất vì instrumentation ngừng xuất metric trong khi endpoint vẫn trả HTTP 200.

### 2.2. Bốn cấp kiểm thử

| Cấp | Kiểm gì | Công cụ | Không chứng minh |
|---|---|---|---|
| Instrumentation | Counter tăng, reset lifecycle, labels | Unit test ứng dụng, test exporter | Prometheus ingest đúng |
| PromQL/rules | Hàm xử lý reset/missing/stale | `promtool test rules` | Scrape network/TSDB hoạt động |
| Integration | Exporter→scrape→TSDB/query | Prometheus lab, `/api/v1/query` | HA/remote backend bền vững |
| End-to-end | Grafana/alerts, remote data, failover | Dashboard, Rule API, Alertmanager logs | Không tự chứng minh đúng nếu chỉ HTTP 200 |

## 3. Phân biệt sáu tình huống dữ liệu

| Tình huống | Có sample số mới? | Dấu hiệu | Ý nghĩa |
|---|---|---|---|
| Counter giữ nguyên 100→100 | Có | Sample value lặp | **0 sự kiện mới** hoặc measurement không đổi |
| Counter reset 100→5 | Có | Value giảm | Có reset hoặc lỗi instrumentation |
| Thiếu một sample giữa hai lần có dữ liệu | Không ở slot đó | `_` trong promtool fixture | Gap, chưa chắc stale ngay |
| Stale marker sau series | Không phải sample số mới | `stale` trong fixture | Instant selector không chọn giá trị cũ sau dấu mốc |
| Series chưa từng xuất hiện | Không | `absent(...)` có thể phát 1 | Không có series phù hợp với selector |
| Label thay đổi (Pod/instance mới) | Có nhưng **series mới** | Old series biến mất, new labelset xuất hiện | Churn; không tự là reset cùng một series |

**Bảng này không thay các kiểm tra riêng về nhịp scrape và target discovery.** Trong thực tế, missing và stale marker là **sự kiện/quan sát khác nhau** dù UI có thể cùng thể hiện khoảng trống.

## 4. Counter reset và ví dụ tính tay

Một Counter:

```text
Thời điểm:  00s   15s   30s   45s   60s
Giá trị:   100   130   155     6    20
Delta:       -    +30   +25   reset +14
```

Vì Counter giảm 155→6, PromQL xem đây là **một reset**. Tổng mức tăng có thể quan sát được giữa các điểm là:

```text
100→130: 30
130→155: 25
reset→6:  6   (giả định bắt đầu lại từ 0)
6→20:   14
Tổng:    75 sự kiện quan sát được/ước tính qua reset
```

Nếu tính `20-100=-80` thì sai cho Counter. Nhưng **75 không phải bằng chứng chính xác số event thật**: sau lần sample 155 trước restart, có thể có thêm events trước khi process chết; sau restart, có thể phát sinh events trước lần sample 6. Những phần không được scrape có thể không được quan sát.

### 4.1. Các hàm cốt lõi

```promql
rate(http_requests_total{job="checkout"}[5m])
```

```promql
increase(http_requests_total{job="checkout"}[5m])
```

```promql
resets(http_requests_total{job="checkout"}[1h])
```

| Hàm | Đơn vị/đầu ra | Dùng làm gì |
|---|---|---|
| `rate` | tăng trung bình **mỗi giây**, float | Traffic, error ratio, alerting |
| `increase` | tăng ước tính trong **cửa sổ**, float | Đếm mức tăng theo cửa sổ |
| `resets` | số lần giảm Counter được phát hiện | Phát hiện restart/instrumentation problem |
| `irate` | rate từ hai samples cuối | Biểu đồ traffic biến động, ít phù hợp alert ổn định |

`rate`/`increase` có **extrapolation theo biên cửa sổ**. Do đó kết quả `increase(...)` có thể là số thập phân, không đúng bằng phép cộng Delta thủ công khi samples không nằm sát hai đầu cửa sổ. Test số cụ thể cần cố định input timestamps và evaluation time.

## 5. Vì sao phải `rate` trước `sum`?

Hai process cùng job:

```text
Time       A Counter       B Counter       Sum(A+B)
t0             100             800             900
t1             130             850             980
t2               2             910             912   ← A reset
t3              30             950             980
```

Đúng:

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

**Sai theo semantics Counter resets**:

```promql
# Ví dụ minh họa sai: tổng Counter trước rồi tính rate.
rate((sum by (job)(http_requests_total))[5m:])
```

Sau khi cộng A+B, số tổng có thể giảm hoặc vẫn tăng tùy mức tăng của B; bộ phát hiện reset không còn nhận diện riêng A. Đặc biệt nếu A reset 1000→0 mà B tăng >1000, **tổng không hề giảm**, reset của A bị che hoàn toàn.

**Quy tắc trong review:** áp `rate`, `increase` hoặc `resets` **trên từng Counter series** trước khi aggregate theo service/cluster. Với reset diagnostics, giữ `instance`/`pod` để biết nguồn nào reset, đừng xóa nhãn quá sớm.

## 6. Reset không nhất thiết là restart

Counter có thể giảm vì:

1. Process thực sự restart.
2. Collector/exporter tái khởi tạo Counter trong cùng process.
3. Ứng dụng reset thủ công một Counter (sai thiết kế đối với Prometheus Counter).
4. Metric được ghi từ hai nguồn khác nhau nhưng **cùng labelset** (HA/ingest dedup sai).
5. Instrumentation chuyển temporality từ delta sang cumulative sai.
6. Chỉ số vốn là Gauge nhưng bị đặt tên `*_total` và dùng `rate`.

Do đó `resets(...) > 0` chỉ chứng minh **PromQL thấy sự suy giảm phù hợp reset giữa các samples**, không tự chứng minh nguyên nhân là process restart. Đối chiếu với `process_start_time_seconds`, container restart count, deploy events và logs.

### 6.1. Reset không quan sát được vì khoảng thiếu mẫu

```text
t0 Counter = 100
t1 Counter = _       (không scrape)
t2 process reset và chạy tới Counter = 130
```

Quan sát thấy 100→130, **không giảm**. `resets` có thể trả 0 dù process đã restart. Tương tự, `rate` có thể **ước lượng sai** tổng events nếu có nhiều giai đoạn counter ngắt quãng giữa hai samples. Test phải thừa nhận **giới hạn thông tin của samples**, không kỳ vọng PromQL suy ra events bị mất từ không khí.

### 6.2. Counter reset và nhãn instance

Kubernetes Pod cũ tên `checkout-abc` bị thay bởi `checkout-def` có thể tạo **series labelset mới**. `resets` trên mỗi series riêng có thể bằng 0 vì chuỗi mới không có sample trước reset. Chỉ query `sum without(instance)(...)` có thể che biến cố lifecycle. Khi muốn phát hiện restarts, quan sát cả pod/container lifecycle và `process_start_time_seconds`.

## 7. Missing sample: không có điểm số tại đúng một mốc

```text
scrape_interval = 15s

Time:      00   15   30   45   60   75
Counter:  100  115    _  145  160  175
Target:     ✓    ✓    ?    ✓    ✓    ✓
```

Ký hiệu `_` ở đây là **sample không xuất hiện** trong dữ liệu test. Nó **không phải** 0, không phải `NaN` và **không tự chèn stale marker**. Trong hệ thật, một scrape thất bại có thể dẫn tới `up=0` và các series ứng dụng bị đánh dấu stale; còn trường hợp một metric đơn lẻ không xuất hiện cũng có lifecycle riêng.

### 7.1. Instant query có thể vẫn thấy điểm cũ

Khi thiếu một điểm nhưng **chưa có stale marker**, instant selector có thể chọn **sample mới nhất trước timestamp query** nếu nằm trong lookback delta (mặc định thường là 5 phút). Do đó:

```promql
http_requests_total{job="checkout"}
```

có thể trả `115` ở thời điểm t=30s (nếu mẫu mới nhất là t=15s), mặc dù không có sample mới tại t=30s. Query result time có thể là **evaluation timestamp**, không nên nhầm với timestamp gốc sample để khẳng định exporter vừa xuất dữ liệu.

### 7.2. Missing không đương nhiên làm `rate` thành 0

`rate(http_requests_total[5m])` dùng samples thực **trong range**. Khi còn đủ ít nhất hai samples, nó có thể ước tính rate dựa trên timestamps quan sát được và extrapolation. Khi chỉ còn một sample hoặc không có sample phù hợp, biểu thức có thể **trả empty** chứ không phải 0.

### 7.3. Chỉ số kiểm sample coverage

```promql
count_over_time(http_requests_total{job="checkout"}[5m])
```

Đây là **số sample trong cửa sổ 5 phút** của mỗi series, không phải số request. Nếu scrape interval 15s và dữ liệu ổn định, khoảng 5 phút thường có xấp xỉ 20 samples, tùy ranh giới, jitter, staleness và hệ thống. Không cứng hóa chính xác 20 với mọi vị trí cửa sổ.

### 7.4. Đếm samples khác đo freshness

```promql
time() - timestamp(http_requests_total{job="checkout"})
```

Trong instant selector, `timestamp` trả **thời điểm sample được chọn**, cho phép nhìn tuổi dữ liệu. Khi series stale hoặc hết lookback, **không có kết quả** để cho tuổi tăng mãi. Do đó cần cả absent/expected inventory.

## 8. Staleness: chuỗi không còn hiện hành

Prometheus sử dụng **stale markers** để thông báo một time series không còn được xuất/thu thập theo lifecycle phù hợp. Tại thời điểm query **sau stale marker**, instant selector không tiếp tục lấy sample số cũ từ trước marker, ngay cả khi sample cũ vẫn nằm trong lookback delta.

```text
Sample stream:
t=00s    100
t=15s    115
t=30s    stale  ← dấu mốc, không phải Counter value
t=45s    _      ← không có sample số
t=60s    4      ← nếu nguồn mới trở lại với labelset đó

Instant query:
t=20s  → có thể thấy 115
t=35s  → empty (stale marker đã xảy ra)
t=65s  → có thể thấy 4
```

**Lưu ý:** một stale marker không phải Counter reset có value NaN thường; nó là một **NaN marker đặc biệt mang semantics staleness**. Không được biến marker thành `0` rồi chạy `rate`.

### 8.1. Range selector thường bỏ qua stale markers

```promql
count_over_time(http_requests_total[5m])
```

```promql
last_over_time(http_requests_total[5m])
```

Các hàm trên đọc **các samples thực trong range**; stale markers được bỏ qua. Vì vậy **sau stale marker**, instant selector có thể trả empty, nhưng `last_over_time(metric[5m])` vẫn có thể trả **giá trị số gần nhất trước stale marker** nếu nó còn nằm trong range.

Đây là điểm phải kiểm thử: **range query không đồng nghĩa “series đang sống”**. `last_over_time` có ích trong nhiều nghiệp vụ nhưng không nên dùng làm heartbeat health nếu không có điều kiện freshness riêng.

### 8.2. Trường hợp exporter ngừng xuất một metric

Exporter vẫn trả HTTP 200, `up=1`, nhưng metric `cache_evictions_total` không còn xuất hiện. Prometheus có thể đánh dấu chuỗi đó stale, trong khi các metrics khác của target tiếp tục cập nhật. Nguyên nhân có thể do code change, conditional instrumentation, metric label lifecycle hoặc bug.

**Không báo “target down” dựa trên một series mất** nếu `up=1` và nhiều metrics khác vẫn khỏe. Cần phân biệt **missing metric** với **missing target** và **missing application heartbeat**.

### 8.3. Target biến khỏi service discovery

Khi một Pod/target bị xóa khỏi discovery, Prometheus không còn scrape nó. Các series của target được đánh dấu stale theo quy trình xử lý target removal, có thể có độ trễ; **không suy rằng luôn có ngay một `up=0`**. Nếu chính Prometheus restart trước khi ghi các marker trì hoãn, query có thể phải dựa vào **lookback timeout** để loại giá trị cũ.

Một hệ giám sát đầy đủ phải so **expected target inventory** với actual discovered targets; chỉ nhìn `up==0` có thể bỏ sót việc target bị loại khỏi danh sách.

## 9. Lookback delta và phạm vi của instant selector

Prometheus instant vector selector tìm sample gần nhất tại hoặc trước evaluation time, thường trong **lookback delta mặc định 5 phút** (có thể đổi bằng flag/config query tương ứng).

```promql
http_requests_total{job="checkout"}
```

Nếu sample mới nhất ở t=0, không có stale marker, query tại t=1m **có thể vẫn thấy** sample đó; query tại t=6m có thể trả empty do vượt lookback. Nếu marker stale xuất hiện ở t=30s, query tại t=1m thường **trả empty ngay**, bất chấp sample t=0 còn trong khoảng 5m.

### 9.1. Nhìn thấy dữ liệu cũ không có nghĩa scrape vẫn chạy

Một biểu đồ line chart của `http_requests_total` có thể hiển thị line “phẳng” do instant query chọn lại sample cũ trong lookback. Cần kiểm:

```promql
up{job="checkout"}
```

```promql
time() - timestamp(http_requests_total{job="checkout"})
```

```promql
count_over_time(http_requests_total{job="checkout"}[5m])
```

Các biểu thức giải đáp **ba câu hỏi khác nhau**: target scrape có thành công không, sample cuối bao nhiêu tuổi, có bao nhiêu samples thực trong range.

### 9.2. Range selector khác instant lookback

```promql
http_requests_total[5m]
```

Range selector dùng cửa sổ thời gian rõ ràng; ranh giới **trái mở, phải đóng**: tại evaluation timestamp T, chọn samples trong **(T−5m, T]**. Nó không dùng cơ chế instant lookback để thêm một sample cũ nằm ngoài cửa sổ. Trong bài test, nếu sample đúng tại T−5m thì nó **bị loại** khỏi range; sample tại T thì **được tính**.

### 9.3. `query_range` không làm phát sinh sample mới

Khi gọi:

```text
GET /api/v1/query_range?query=...&start=...&end=...&step=15s
```

Prometheus chạy instant query nhiều lần tại các evaluation timestamps cách nhau 15s. `step=15s` **không yêu cầu** exporter scrape mỗi 15s và **không nội suy counter events chưa được quan sát**. Nếu underlying samples thưa/stale, graph sẽ phản ánh tương tác giữa query step, lookback và marker semantics.

## 10. Dấu hiệu `_` và `stale` trong `promtool test rules`

Prometheus `promtool` hỗ trợ fixtures với notation:

| Chuỗi `values` | Ý nghĩa |
|---|---|
| `'1 2 3 4'` | Bốn samples số ở bốn slots |
| `'0+5x3'` | `0,5,10,15` (một giá trị đầu + ba increments) |
| `'100 120 _ 150'` | Slot thứ ba **không có sample** |
| `'1 _x3 stale'` | `1,_,_,_,stale` |
| `'7 8 stale _ 2'` | Series stale ở slot thứ ba, số mới ở slot thứ năm |
| `'10x4'` | Năm samples đều bằng 10 |
| `'50 0+10x2'` | `50,0,10,20`; có reset quan sát được |

**Mỗi slot cách nhau bằng `tests[].interval`**. `_` không tự được tính thành zero hay stale; `stale` là marker riêng. Khi test Counter reset, đặt sample giảm **trong cùng một `series`**; khi test label churn, dùng **hai input_series với labelsets khác nhau**.

### 10.1. Tác dụng của `evaluation_interval` và `tests[].interval`

```yaml
rule_files:
  - /lab/rules.yml

evaluation_interval: 1m

tests:
  - interval: 30s
    input_series:
      - series: 'demo_counter_total{job="demo"}'
        values: '0 5 10 15 20'
```

`evaluation_interval` quyết định lịch mặc định cho rules được test; `tests[].interval` là khoảng cách **các samples đầu vào**. Chúng có thể khác nhau. Khi một group tự có `interval`, group override interval chung. Không viết test rồi đoán t=3m tương ứng slot thứ ba nếu `tests[].interval=30s`.

### 10.2. `eval_time` là thời điểm test, không phải ngày hệ thống

```yaml
promql_expr_test:
  - expr: 'time()'
    eval_time: 2m
    exp_samples:
      - labels: '{}'
        value: 120
```

Ở test mặc định `start_timestamp=0`, `time()` tại 2m là 120 giây. Tài liệu hiện hành còn hỗ trợ `start_timestamp` để đặt thời gian gốc Unix/RFC3339, và `eval_time` được hiểu tương đối với gốc đó. **Không dựa vào đồng hồ local của máy chạy CI** để đặt expected values.

### 10.3. Float và histogram

`promtool` cho phép test native histogram input qua notation đặc biệt, nhưng bài này tập trung trước vào **float Counter samples** để cô lập reset/missing/stale semantics. Với native histograms, reset có thể xảy ra cả khi bucket populations/schema thay đổi, không chỉ giảm một giá trị số; sẽ trình bày giới hạn riêng ở phần sau.

## 11. Kịch bản TDD: viết assertions trước rồi triển khai rule

**Đầu vào**

```text
Series job=checkout:
  t0=100 t1=130 t2=155 t3=5 t4=25

Yêu cầu:
  A. Phát hiện đúng một Counter reset trong cửa sổ.
  B. Rate không bị âm vì reset.
  C. Một slot missing không bị diễn giải thành 0.
  D. Sau stale marker, instant query biến mất.
  E. Alert không firing nếu điều kiện không còn có series.
```

**Kiểm bằng test riêng cho từng behavior**

1. Dùng `resets()` assertion chính xác, vì số reset **không cần extrapolation** như `increase()`.
2. Dùng `rate() >= 0` và kiểm units để bảo đảm reset không tạo giá trị âm.
3. Dùng `count_over_time` để kiểm số samples thật, không phải số events.
4. Dùng `absent`, instant selector và `last_over_time` để chỉ ra hai semantics khác nhau khi stale.
5. Dùng `alert_rule_test` với `exp_alerts: []` để xác minh alert không còn firing đúng thời điểm.

**Không gộp năm hành vi vào một assertion lớn** khiến test thất bại khó xác định nguyên nhân. Đặt tên tests theo behavior và ghi lý do mỗi expected result.

## 12. Kịch bản unit test reset: một Counter giảm rõ ràng

Hai files minh họa **trong cùng thư mục lab giả định**; bài viết không tự tạo files này trong workspace. File rule:

```yaml
# /lab/reset.rules.yml
groups:
  - name: reset-contract
    interval: 1m
    rules:
      - record: job:demo_ops:resets5m
        expr: |
          sum by (job) (
            resets(demo_ops_total[5m])
          )
```

File test:

```yaml
# /lab/reset.test.yml
rule_files:
  - /lab/reset.rules.yml

evaluation_interval: 1m

tests:
  - name: one-visible-reset
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="a"}'
        values: '100 120 5 15 25 35'

    promql_expr_test:
      - expr: 'sum(resets(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 1

      - expr: 'sum(count_over_time(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 6
```

Trong cửa sổ 6m kết thúc ở 5m, sáu samples t=0,1,2,3,4,5 phút đều thuộc range (−1m, 5m]; giảm duy nhất 120→5, nên `resets` bằng 1 và `count_over_time` bằng 6.

### 12.1. Test không nên tính `increase` bằng phép trừ cuối-đầu

`increase(demo_ops_total[6m])` có xử lý reset và **extrapolation**; đừng assert `35−100=-65` hoặc `35−100+120=55` mà không xét cửa sổ/time coverage. `resets` và `count_over_time` là lựa chọn tốt để minh họa các behavior có expected exact integers.

### 12.2. Nếu Counter giảm nhiều lần

```text
100 → 10 → 30 → 2 → 15
```

Có **hai** transitions giảm (100→10 và 30→2); `resets` trong range bao trùm đủ các samples phải đếm 2. Nếu đổi nhãn `instance` giữa hai lần thì đó có thể là **hai series khác nhau**, không nên ép đếm resets xuyên chuỗi bằng cách gộp.

### 12.3. Kiểm bằng Promtool

```bash
promtool check rules /lab/reset.rules.yml
promtool test rules /lab/reset.test.yml
```

Đây là lệnh **học viên thực thi trong môi trường lab** đã có đúng files, không phải tuyên bố bài viết đã chạy chúng. Dùng cùng phiên bản `promtool` với Prometheus target khi xác minh semantics có thay đổi.

## 13. Test một slot thiếu nhưng Counter vẫn tăng

```yaml
# /lab/missing.test.yml (khi đã có rule file hợp lệ ở /lab/reset.rules.yml).
rule_files:
  - /lab/reset.rules.yml
evaluation_interval: 1m

tests:
  - name: one-missing-observation
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="a"}'
        values: '0 60 _ 180 240 300'

    promql_expr_test:
      - expr: 'sum(count_over_time(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 5

      - expr: 'sum(resets(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 0
```

Khi `tests[].interval=1m`, sáu slots từ t=0 đến t=5m chỉ có **năm samples thực**, do t=2m là `_`. Counter không giảm giữa các mẫu quan sát được, nên `resets=0`. Kết quả không nói được exporter có phát giá trị nào ở t=2m hay không.

### 13.1. Một mẫu thiếu không có nghĩa `rate=0`

```promql
rate(demo_ops_total[5m])
```

Khi samples vẫn nằm đều hai bên gap, Prometheus có thể ước lượng rate dương nhờ slope và extrapolation. **Không đặt expected chính xác `rate=1`** nếu chưa tính kỹ khoảng cửa sổ và thuật toán extrapolation theo version. Test `rate > 0` có thể phù hợp cho contract “missing không làm traffic thành zero”.

### 13.2. Cửa sổ chỉ còn một sample

```yaml
# Mẫu thiếu gần hết range:
input_series:
  - series: 'demo_ops_total{job="api",instance="b"}'
    values: '10 _ _ _ _'
```

Nếu query tại 4m với `rate(demo_ops_total[2m])` cho riêng `instance="b"`, cửa sổ (2m,4m] không chứa đủ hai samples nên `rate` **không trả một rate hợp lệ**; kết quả là empty vector cho series đó, **không phải 0**. Cần có test về No Data thay vì chỉ test Counter reset.

## 14. Test stale marker khác missing sample

```yaml
# /lab/stale.test.yml
rule_files:
  - /lab/reset.rules.yml
evaluation_interval: 1m

tests:
  - name: stale-disables-instant-selector
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="a"}'
        values: '10 20 stale _ _'

    promql_expr_test:
      - expr: 'sum(demo_ops_total{job="api"})'
        eval_time: 1m
        exp_samples:
          - labels: '{}'
            value: 20

      - expr: 'demo_ops_total{job="api"}'
        eval_time: 3m
        exp_samples: []

      - expr: 'sum(count_over_time(demo_ops_total{job="api"}[5m]))'
        eval_time: 3m
        exp_samples:
          - labels: '{}'
            value: 2

      - expr: 'sum(last_over_time(demo_ops_total{job="api"}[5m]))'
        eval_time: 3m
        exp_samples:
          - labels: '{}'
            value: 20
```

Giải thích:

- t=0m có 10, t=1m có 20, t=2m là `stale`, t=3m và t=4m không có sample số.
- Tại t=1m, instant selector chọn 20.
- Tại t=3m, instant selector **không chọn** giá trị 20 vì stale marker.
- Trong range (−2m,3m], hai samples số 10 và 20 **vẫn còn**, nên `count_over_time=2` và `last_over_time=20`.

**Đây là khác biệt bắt buộc phải nhớ khi kiểm thử staleness:** một range function nhìn thấy historical samples không phải bằng chứng series vẫn hiện hành tại thời điểm query.

## 15. Test `absent` trước và sau stale marker

Với input:

```text
t=0m   10
t=1m   20
t=2m   stale
t=3m   _
t=4m   _
```

Sự khác biệt:

```promql
absent(demo_ops_total{job="api",instance="a"})
```

và:

```promql
absent_over_time(demo_ops_total{job="api",instance="a"}[5m])
```

Tại t=3m, `absent(...)` trả một series giá trị 1 vì instant selector không còn sample hiện hành. **Nhưng** `absent_over_time(...[5m])` thường **trả empty** tại t=3m, vì range (−2m,3m] vẫn chứa hai samples số t=0,1m. Tại một thời điểm đủ xa sau đó, khi cửa sổ 5m không còn bất kỳ sample số nào, `absent_over_time` mới có thể trả 1.

### 15.1. Hai cách phát hiện khác nhau

| Biểu thức | Câu hỏi đang hỏi |
|---|---|
| `absent(metric{...})` | Hiện tại có series được instant selector chọn không? |
| `absent_over_time(metric{...}[5m])` | Trong 5m gần đây có **bất kỳ** sample số nào không? |
| `count_over_time(metric{...}[5m])` | Có bao nhiêu samples trong cửa sổ? |
| `present_over_time(metric{...}[5m])` | Có ít nhất một sample trong 5m? |
| `time()-timestamp(metric{...})` | Sample hiện tại được chọn cách bao lâu? |

### 15.2. Test không có series từ đầu

Nếu một metric **chưa từng xuất hiện**, cả `absent` và `absent_over_time` có thể phát 1 ở các selector cố định tương ứng. Đó không hẳn là outage: có thể service không được dự kiến phát metric trong tình huống đó. Cần **expected inventory** để phân biệt No Data hợp lệ và mất giám sát.

## 16. No Data không phải giá trị zero

Xét ba dịch vụ:

```text
Service A: Counter samples 10,10,10   → rate = 0 (không tăng)
Service B: Counter samples 10,_,_      → sample cũ/gap/stale tùy ingestion
Service C: Chưa từng có series          → instant selector trả empty
```

Nếu truy vấn:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

có thể cho 0 khi Counter tồn tại ổn định, nhưng **không tương đương** với empty khi không có series. Dùng:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
  or vector(0)
```

chỉ khi nghiệp vụ đã **chứng minh missing numerator thực sự có nghĩa 0 events** và các nguồn dữ liệu/targets còn healthy. Nếu không, fallback sẽ che lỗi exporter/collector và làm error ratio hoặc SLO trông tốt giả.

### 16.1. Toán học của zero và absent

| Tình huống | Query trả | Hậu quả |
|---|---|---|
| `rate` đủ mẫu, Counter không tăng | 0 | Đo được 0 sự kiện/s |
| `rate` chỉ còn một mẫu | Empty | Không đủ quan sát để tính slope |
| Metric stale tại time T | Empty với instant selector | Không còn value hợp lệ hiện tại |
| `sum(empty)` | Empty theo PromQL vector semantics | Không tự về 0 |
| `or vector(0)` sau empty | Zero synthetic | Có thể xóa mất sự khác biệt No Data/zero |

### 16.2. Error ratio khi denominator rỗng

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Nếu denominator rỗng hoặc bằng 0, không diễn giải ratio là 0%. Với phép chia, có thể cho empty/NaN/+Inf tùy vector matching và giá trị. **Phải kiểm test cases**: không có HTTP traffic nhưng target healthy; mất toàn bộ metric; chỉ mất 5xx; một Pod restart; đủ data trên một Pod nhưng Pod khác stale.

### 16.3. Phân biệt expected service với metric hiện có

Một biểu thức:

```promql
up{job="checkout"} == 0
```

chỉ bao phủ **các targets mà Prometheus đang biết và scrape**. Nếu một target biến khỏi service discovery, nó có thể không tạo `up=0`. Muốn alert theo expected fleet, cần một nguồn inventory riêng (ví dụ `kube_pod_info` hoặc metric deployment desired/current replicas theo môi trường), kết hợp vector matching có chủ đích. Không tạo inventory bằng cách đếm chính các series có thể biến mất rồi gọi coverage là 100%.

## 17. Alert `for` khi giá trị trở nên stale

`for` yêu cầu điều kiện **tiếp tục có các result vector elements phù hợp** tại các lần đánh giá trong một khoảng thời gian. Nếu expression không còn trả series, alert instance có thể rời trạng thái pending/firing theo semantics rule và `keep_firing_for`.

Ví dụ:

```yaml
groups:
  - name: lab-target-alerts
    interval: 1m
    rules:
      - alert: LabTargetDown
        expr: up{job="demo",instance="a"} == 0
        for: 2m
        labels:
          severity: warning
```

### 17.1. Unit test positive và resolution

```yaml
# /lab/target-down.test.yml
rule_files:
  - /lab/target-down.rules.yml
evaluation_interval: 1m
tests:
  - name: down-then-recovers
    interval: 1m
    input_series:
      - series: 'up{job="demo",instance="a"}'
        values: '1 0 0 0 1'

    alert_rule_test:
      - eval_time: 2m
        alertname: LabTargetDown
        exp_alerts: []

      - eval_time: 3m
        alertname: LabTargetDown
        exp_alerts:
          - exp_labels:
              job: demo
              instance: a
              severity: warning

      - eval_time: 4m
        alertname: LabTargetDown
        exp_alerts: []
```

**Lý do:** t=1m phát hiện down đầu tiên → pending; t=2m mới 1m → chưa firing; t=3m đủ 2m → firing; t=4m `up=1` → biểu thức `up==0` không trả series → inactive nếu không có `keep_firing_for`.

### 17.2. Nếu `up` bị stale thay vì trở thành 1

Thay sequence bằng:

```text
values: '1 0 0 stale _'
```

Tại t=3m, vì stale marker xuất hiện, `up==0` không còn element. Alert đang pending trước đó **không tự biến thành firing** chỉ vì target vẫn “có vẻ không hoạt động”. Một điều kiện `absent(up{...})` riêng có thể phát hiện mất series theo inventory.

**Quan trọng:** trong hệ scrape thực, thất bại scrape khi target còn discovered thường tạo `up=0`; marker `stale` trong fixture mô phỏng **series biến khỏi kết quả**, không phải cách Prometheus luôn biểu diễn một lần scrape failed.

## 18. Alert `keep_firing_for` khi No Data đột ngột

`keep_firing_for` giữ alert đã firing thêm một khoảng sau khi điều kiện cuối cùng còn đúng, để tránh alert resolve giả do mất dữ liệu ngắn hạn. Ví dụ:

```yaml
groups:
  - name: lab-firing-hold
    interval: 1m
    rules:
      - alert: LabTargetDownWithHold
        expr: up{job="demo",instance="a"} == 0
        for: 1m
        keep_firing_for: 2m
        labels:
          severity: warning
```

### 18.1. Timeline minh họa

```text
t0: up=0 → pending
t1: up=0 → firing (for=1m)
t2: up=1 → condition false, alert có thể còn firing do hold
t3: up=1 → có thể còn trong khoảng hold tùy biên evaluation
t4: up=1 → đã vượt hold, alert không còn firing
```

**Test chính xác biên `t3`/`t4` bằng `promtool` ở phiên bản đang chạy**, không hardcode assumptions về trùng đúng mốc timeout mà chưa test. Điểm chắc chắn: `keep_firing_for` **không tự làm data xuất hiện**, cũng không giữ một alert pending thành firing nếu điều kiện chưa từng vượt `for`.

### 18.2. Rủi ro khi đặt hold quá dài

Nếu pipeline metrics thực sự chết, `keep_firing_for:30m` có thể duy trì alert “HighErrorRate” dù không có evidence mới, làm on-call không phân biệt dữ liệu hiện tại với trạng thái giữ lại. Ghép với **No Data alert**, và dùng hold thời lượng phù hợp SLA, thay vì biến mất dữ liệu thành một biểu tượng xanh/đỏ sai ý nghĩa.

## 19. Test alert “metric biến mất” không thay “target down”

Một alert kiểm riêng inventory dữ liệu:

```yaml
groups:
  - name: lab-data-integrity
    interval: 1m
    rules:
      - alert: LabExpectedMetricMissing
        expr: absent(demo_ops_total{job="api",instance="a"})
        for: 1m
        labels:
          severity: warning
```

Nếu metric input:

```text
t0: 10
t1: 20
t2: stale
t3: _
t4: _
```

thì `absent` bắt đầu có output khi instant selector hết data hiện hành; alert chỉ firing sau khi tình trạng đó duy trì đủ `for`. Nhưng **không thể tự kết luận target chết**: có thể job labels đổi, app ngừng xuất metric hoặc pipeline relabeling đã drop metric.

### 19.1. Một series absent không thay toàn bộ service inventory

`absent(demo_ops_total{job="api",instance="a"})` kiểm **một identity cố định**. Nếu workload autoscale và Pod A bị thay bởi Pod B hợp lệ, alert này có thể false positive. Trong Kubernetes, dùng expected Deployment/Service identities theo policies của hệ hoặc test Pod-lifecycle riêng, thay vì pin pod names vĩnh viễn.

### 19.2. Test không nên phụ thuộc thứ tự label tự động

`promtool` so sánh tập labels theo ngữ nghĩa labels chứ không theo thứ tự trình bày chuỗi, nhưng khi khai báo `exp_labels` của alert cần có **đúng labels hiệu lực** (từ expression, rule labels và annotations nếu rule có). Không invent một `instance` nếu `absent(metric{job=~"..."} )` không thể suy ra instance.

## 20. Đọc fixtures như một timeline thực

```yaml
tests:
  - name: example
    interval: 30s
    input_series:
      - series: 'demo_total{instance="a"}'
        values: '0 10 _ 12 stale 1 4'
```

Bảy slots tương ứng:

| Slot | Timestamp từ start | Value | Ý nghĩa |
|---:|---:|---|---|
| 0 | 0s | 0 | Có sample số 0 |
| 1 | 30s | 10 | Tăng 10 |
| 2 | 60s | `_` | Không có sample |
| 3 | 90s | 12 | Có sample số 12 |
| 4 | 120s | `stale` | Marker hết hiệu lực |
| 5 | 150s | 1 | Series labelset cũ quay lại có sample 1 |
| 6 | 180s | 4 | Tăng 3 |

**Không coi “1 sau stale” tự là reset Counter được phát hiện**: `resets` trên một range có samples 12 trước stale và 1 sau stale có thể nhận diện một bước giảm, nhưng thực tế đó có thể là process mới/series lifecycle đã ngắt. Khi đánh giá business count, kiểm metadata nguồn và lifetime chứ không chỉ thuật toán phát hiện giảm.

### 20.1. Kiểm đúng đơn vị thời gian

Nếu `tests[].interval=30s` thì 4 slots = 2 phút, không phải 4 phút. `eval_time:2m` nằm tại slot 4, chính là `stale`; `eval_time:2m30s` nằm tại slot 5. Các test staleness/`for` thường sai vì chọn nhầm mốc.

## 21. Cửa sổ trái mở/phải đóng tạo kết quả khác ở biên

```text
input interval = 1m
values at times:
  t=0m:   10
  t=1m:   20
  t=2m:   30
  t=3m:   40
  t=4m:   50
  t=5m:   60
```

Tại `eval_time=5m`:

- `demo_total[5m]` chọn **t=1m đến t=5m**; t=0m nằm ở **trái mở** nên loại.
- `demo_total[6m]` chọn **t=0m đến t=5m** (cả sáu).
- `count_over_time(demo_total[5m])` = 5.
- `count_over_time(demo_total[6m])` = 6.

### 21.1. Test riêng biên để tránh assertion sai

```yaml
promql_expr_test:
  - expr: 'sum(count_over_time(demo_total[5m]))'
    eval_time: 5m
    exp_samples:
      - labels: '{}'
        value: 5

  - expr: 'sum(count_over_time(demo_total[6m]))'
    eval_time: 5m
    exp_samples:
      - labels: '{}'
        value: 6
```

**Dữ liệu input** phải được khai báo cùng test group; các assertions này không phải hai file YAML độc lập. Điều này là lý do phải mô tả **fixtures và expected values** trong cùng bài test, không chỉ đăng một câu PromQL rời rạc.

## 22. Ma trận test cho Counter: sáu hành vi cần bảo đảm

| Case | Samples | Expected `resets` | Hành vi kiểm |
|---|---|---:|---|
| Increase bình thường | `10 20 30 40` | 0 | Rate dương |
| Counter không đổi | `10 10 10 10` | 0 | Rate bằng 0 khi đủ samples |
| Một reset rõ | `10 20 2 7` | 1 | Không tạo rate âm |
| Hai resets rõ | `10 1 9 0 4` | 2 | Đếm hai transitions giảm |
| Một slot missing | `10 _ 20 30` | 0 | Count mẫu giảm, rate có thể vẫn dương |
| Restart bị che | `10 _ 25 35` | 0 có thể | Không claim phát hiện restart khi không thấy giảm |

**Quy tắc kiểm:** `resets` đếm những lần suy giảm quan sát được trong **một Counter series**; không kiểm process lifecycle. Đối với `rate`/`increase`, cần chú ý khoảng thời gian thực, reset adjustment và extrapolation.

### 22.1. Test process restart ngoài Prometheus

Trong integration lab, một nguồn có `process_start_time_seconds` có thể dùng:

```promql
changes(process_start_time_seconds{job="checkout"}[30m])
```

Đây là cách quan sát **đổi thời điểm start process** nếu exporter vẫn phát metric và labelset giữ nguyên. Khi Pod labelset mới hoặc source missing, `changes` không đếm “restart” xuyên series cũ/mới. Không coi nó là thay thế logs/Kubernetes restart count.

### 22.2. Reset và Counter được xuất sai kiểu

Nếu exporter cho `queue_length_total` nhưng số đó có thể giảm khi queue được xử lý, metric là **Gauge về queue depth**, không phải Counter. `rate(queue_length_total[5m])` sẽ diễn giải mọi lần queue giảm thành reset, tạo traffic giả. Test nên bao gồm **semantic review**: Counter phải là số tăng theo lifecycle, Gauge cho đại lượng tăng/giảm.

## 23. Ma trận test cho missing samples

| Case | `values` ở interval 1m | `count_over_time(...[5m])` tại t=4m | Ý nghĩa |
|---|---|---:|---|
| Đủ dữ liệu | `1 2 3 4 5` | 5 | Năm sample số |
| Thiếu một | `1 2 _ 4 5` | 4 | Một gap |
| Thiếu hai liên tiếp | `1 _ _ 4 5` | 3 | Hai gaps |
| Chỉ một | `1 _ _ _ _` | 1 | Không đủ tính rate |
| Không có số nào | `_ _ _ _ _` | Không có range series | Không phải Count=0 mặc định |
| Stale ở giữa | `1 2 stale _ _` | 2 | Stale marker không là sample số |

**Điều kiện:** cửa sổ 5m tại t=4m là (−1m,4m] nên bao gồm cả slot t=0m; `count_over_time` chỉ đếm samples số. Với range không có sample, kết quả có thể **empty** chứ không phải value 0.

### 23.1. Missing sample từ scrape timeout không nhất thiết giữ series sống

Trong test fixture, `_` chỉ bỏ mẫu tại slot, không tự sinh stale marker. Nhưng trong scraping thật, khi một scrape thất bại, Prometheus có thể ghi `up=0` và làm các metric series không được cập nhật/stale theo quy trình. Để mô phỏng **scrape failure đầy đủ**, phải thử cả `up` và stale lifecycle, không chỉ thêm `_` vào Counter test.

### 23.2. Chọn window theo cadence thật

Nếu export/scrape cách nhau 60s, dùng `rate(metric[30s])` thường thiếu hai samples. Nếu scrape interval 15s, `rate(metric[5m])` thường đủ mẫu hơn và ít bị noise do một scrape thất bại. **Window càng dài** có thể ổn định hơn nhưng **phản ứng chậm hơn**, nhất là khi traffic thay đổi đột ngột.

### 23.3. Không nhầm `count_over_time` với counter value

`count_over_time(http_requests_total[5m])=20` nghĩa có khoảng 20 **lần quan sát Counter**, không phải có 20 HTTP requests. Để ước lượng request events trong range, dùng `increase` với caveat extrapolation/reset, không dùng số sample.

## 24. Ma trận test staleness và lookback

Giả sử sample số cuối là t=1m, sau đó:

| Case | t=2m | Query instant tại t=3m | Query range `[5m]` tại t=3m |
|---|---|---|---|
| Chỉ thiếu mẫu, không stale marker | `_` | Có thể chọn sample t=1m | Vẫn có historical samples |
| Có stale marker | `stale` | Empty | Vẫn có historical samples |
| Target bị xóa, marker chưa ghi | Không có sample mới | Có thể chọn sample t=1m tới lookback limit | Vẫn có historical samples |
| Sample mới trở lại t=3m | Value số | Chọn sample mới | Gồm samples cũ/mới phù hợp cửa sổ |
| Không có sample nào từng tồn tại | `_` | Empty | Empty |

### 24.1. Vì sao test cả “marker có” và “marker không có”?

Prometheus có lifecycle ghi stale marker khi target/series không còn xuất hiện, nhưng trong một số tình huống process restart hoặc remote ingestion, marker có thể không được ghi/không đến backend. Khi đó kết quả phụ thuộc lookback thay vì staleness marker. Unit test không cần biết nguyên nhân đến từ đâu: chỉ cần mô phỏng **hai dạng input** để bảo đảm rule behavior mong muốn trong mỗi trường hợp.

### 24.2. Stale marker được giữ khi query remote không?

Không nên mặc định mọi backend/remote-write path giữ nguyên stale semantics trong mọi phiên bản/protocol. Một số hệ có dedup hoặc gap filling riêng, có thể có khác biệt về timestamp/marker. Để nghiệm thu, query **cùng mốc** trên local Prometheus và global/remote datasource, so:

```promql
demo_ops_total{job="api"}
```

```promql
last_over_time(demo_ops_total{job="api"}[5m])
```

Nếu có khác biệt, xem receiver/storage/query-layer semantics, không lập tức thay PromQL.

## 25. Counter reset của native histogram

Prometheus native histogram là **một sample cấu trúc nhiều buckets/count/sum**, khác với classic histogram thể hiện các `_bucket` Counters. Counter reset cho native histogram có thể được phát hiện khi:

- Bucket populations giảm.
- Count giảm.
- Một số thay đổi schema/zero bucket phù hợp reset semantics.
- Counter reset hints báo reset theo định dạng.

Vì vậy:

```promql
resets(http_request_duration_seconds[1h])
```

có thể hoạt động trên **native histogram series** theo PromQL version hỗ trợ, nhưng không chỉ dựa vào việc một scalar Float giảm. Một native histogram trộn với float samples trong cùng range cũng có thể dẫn tới warnings/element omissions ở các hàm tương ứng.

### 25.1. Classic histogram phải kiểm bucket consistency

```promql
rate(http_request_duration_seconds_bucket[5m])
```

Mỗi `_bucket{le=...}` là Counter series; nếu Pod restart, tất cả buckets có thể reset nhưng **không nhất thiết cùng một sample timestamp quan sát đầy đủ**. Khi tính p95:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Phải `rate` trước `sum` và giữ `le`. Nếu một bucket stale còn bucket khác hiện diện, histogram aggregation có thể bị thiếu/không đơn điệu; query có warnings hoặc kết quả khó tin. Unit tests nên kiểm **bucket sets đủ, đồng nhất labels, resets cùng lifecycle và có `+Inf` bucket**.

### 25.2. Exponential Histogram và temporality

OTel `Sum/Histogram` có thể xuất **delta** thay vì cumulative. Nếu converter đưa delta values vào Prometheus Counter series như raw cumulative values, `resets` và `rate` sẽ có ý nghĩa sai. Không dùng test “Counter giảm → resets=1” để chứng minh nguồn OTLP được cấu hình đúng; xác minh **monotonicity, cumulative temporality, start timestamps và converter state**.

### 25.3. Không cần tạo native histogram fixture nếu bản promtool không hỗ trợ

Promtool hiện hành hỗ trợ notation native histogram trong `input_series.values`, nhưng bản binary cũ có thể thiếu. Khi dùng, pin version và test giản lược riêng cho schema/buckets/hints. Không copy một cấu trúc Histogram rất dài vào tất cả tests Counter float khi mục tiêu chỉ là phát hiện reset một giá trị số.

## 26. Counter không giảm nhưng tốc độ tăng vẫn có thể sai

Không có reset quan sát được không đồng nghĩa số đếm chính xác. Ví dụ:

```text
t0 Counter = 100
t1 (missing)
t2 Counter = 120
```

Trong khoảng t0→t2, ứng dụng có thể:

1. Thật sự xử lý thêm 20 sự kiện không restart.
2. Xử lý 500 sự kiện, restart, rồi Counter mới tăng tới 120.
3. Có một exporter cache dữ liệu bị lag rồi phát value 120.
4. Gửi hai nguồn cùng labelset khiến backend giữ một số mẫu không theo thứ tự.

**PromQL không suy ra được case nào từ chỉ hai samples 100 và 120.** Một test tốt chỉ kiểm behavior dựa trên quan sát hiện có, còn integration tests kiểm **causal evidence** từ process lifecycle, input traffic synthetic và logs.

### 26.1. Synthetic traffic để kiểm ingestion

Trong lab:

```text
Tạo 100 requests biết chắc đã được service xử lý.
Đọc Counter trước và sau khi nguồn đã scrape thành công.
Nếu không restart, expected delta ≈ 100.
Nếu restart giữa test, số raw Counter có thể giảm.
Nếu scrape thưa, chờ ít nhất vài chu kỳ để có samples.
```

**Đừng assert `increase(...[1m]) == 100` tuyệt đối** nếu query window bị lệch lịch: `increase` extrapolate. Để kiểm tính đúng chính xác hơn, có thể kiểm raw counter observations ở hai mốc data-aligned trong lab và xác minh không reset; trong production cần tolerance và timestamp alignment.

## 27. Hai kiểu mất dữ liệu dễ bị nhầm: mất scrape và mất series

Giả sử `checkout` exporter có `http_requests_total` và `process_resident_memory_bytes`. Ba tình huống:

| Tình huống | `up` | HTTP Counter | Process Gauge |
|---|---|---|---|
| Scrape thất bại nhưng target còn discovered | `0` | Không có sample mới / stale | Không có sample mới / stale |
| Scrape thành công nhưng Counter ngừng được xuất | `1` | Stale/absent | Vẫn cập nhật |
| Target bị xóa khỏi discovery | Có thể biến mất | Có thể stale | Có thể stale |

Do đó, khi một Counter missing, kiểm `up` và các metrics khác của **cùng target** trước khi nói exporter chết. Với OTLP push path, `up` không tự tồn tại cho từng SDK sender, cần heartbeat/inventory và metrics của receiver.

### 27.1. Rule kiểm một target cố định

```promql
up{job="checkout",instance="checkout-1:8080"} == 0
```

và:

```promql
absent(up{job="checkout",instance="checkout-1:8080"})
```

là **hai điều kiện độc lập**: thứ nhất target có và scrape failed, thứ hai không có `up` phù hợp với identity đó. Kết quả của `absent` có thể cho labels suy ra từ exact matchers; không giả định label keys giống đầy đủ target inventory ở mọi selector.

### 27.2. Nhãn thay đổi tạo series mới

Nếu target `instance=checkout-1:8080` chuyển thành `instance=checkout-2:8080`, query pin instance 1 sẽ absent dù service khỏe. Trong lab kiểm **service identity ổn định** và **pod instance identities động** riêng. Không dùng `absent` pin Pod tên cũ làm alert production khi auto-scaling là hành vi bình thường.

## 28. Recording rules có thể ngừng sinh sample hợp lệ mà không lỗi

Một recording rule:

```yaml
groups:
  - name: checkout-requests
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
```

Nếu không còn đủ raw samples để tính `rate`, expression có thể trả **empty vector**. Evaluation có thể **thành công về mặt thực thi** nhưng không tạo recording output mới; các output series trước đó có thể được đánh dấu stale theo lifecycle recording rules.

### 28.1. Test recorded output mất theo No Data

Với `promtool`, dùng `promql_expr_test` để assert trực tiếp:

```yaml
promql_expr_test:
  - expr: 'service:http_requests:rate5m{service="checkout"}'
    eval_time: 10m
    exp_samples: []
```

Assertion này chỉ hợp lệ nếu **fixtures đầu vào thật sự không tạo output** tại t=10m theo rules đã load và evaluation schedule. Không đặt nó vào một test file vẫn có samples nguồn tại t=9m–10m rồi nói “expected empty”; phải tính đúng cửa sổ `[5m]` và staleness behavior.

### 28.2. Phụ thuộc vào recorded metric

Nếu alert:

```promql
service:http_requests:rate5m{service="checkout"} < 1
```

và recording output biến mất, biểu thức `< 1` **trả empty**, không tự fire “TrafficTooLow”. Muốn cảnh báo mất telemetry, cần một alert riêng về **expected service metric absence/freshness**. Tương tự, một dashboard có đồ thị trống không phải bằng chứng service traffic bằng zero.

### 28.3. Kỳ rule group bị bỏ lỡ khác input stale

Một recording rule có thể không append sample tại slot dự kiến vì **rule group evaluation bị skip** ngay cả khi raw data khỏe. Kiểm:

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

và:

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

để phân biệt scheduling/performance với data missing; `promtool test rules` **không giả lập CPU overload hay missed runtime iterations**.

## 29. Dashboard và alert có thể khác nhau khi gặp gap

Một Grafana time-series panel có thể nối các điểm trước/sau gap hoặc hiển thị null tùy panel settings. Một alert evaluator dùng PromQL theo nhịp có thể gặp:

- Một instant vector sample cũ vẫn nằm trong lookback.
- Một stale marker làm instant vector empty ngay.
- Một `rate` thiếu đủ samples và trả empty.
- Một rolling window vẫn chứa lịch sử và tính rate.

**Đừng coi hình vẽ đường liên tục là bằng chứng không mất mẫu.** Kiểm API instant query, range query, số samples thực, timestamp và trạng thái alert tại cùng evaluation time.

### 29.1. Một lựa chọn hiển thị không thay semantics

Grafana có các tùy chọn như connect null values, null as zero hoặc display threshold theo panel. Đây là **presentation layer**; nếu chọn “connect” thì raw Prometheus vẫn có thể thiếu samples/stale. Cần mô tả rõ trong dashboard legend và SLO queries rằng missing không được tự động coi zero.

### 29.2. Đơn vị để tránh đánh giá sai

```promql
increase(http_requests_total[5m])
```

ước lượng **events/5m**, còn:

```promql
rate(http_requests_total[5m])
```

là **events/second**. Khi test expected threshold, không dùng chung giá trị 100 cho hai biểu thức nếu chưa quy đổi đơn vị. Với Counter không tăng, rate 0 hợp lệ nếu đủ samples; với series missing, empty cần alert riêng.

## 30. Quy tắc kiểm thử error ratio khi mất numerator

Giả sử mỗi request có label `status` và một recording rule:

```yaml
groups:
  - name: api-slo
    interval: 1m
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total[5m])
          )
```

Kiểm các ca:

| Case | Counter tổng | Counter 5xx | Kỳ vọng |
|---|---|---|---|
| Đủ samples, có 5xx | Tăng | Tăng | Ratio dương hợp lý |
| Đủ samples, không có 5xx series nào | Tăng | Empty | Ratio có thể empty, không tự 0 |
| Đủ samples, 5xx Counter đứng yên | Tăng | Có sample không tăng | Numerator rate 0 → ratio 0 |
| Tất cả Counter missing | Empty | Empty | Không có data để đánh giá SLO |
| Tổng Counter hiện diện nhưng rate=0 | Đứng yên | Đứng yên/empty | Mẫu số bằng 0 → không có ratio hữu hạn có ý nghĩa |
| Một Pod reset | Các series reset riêng | Các series reset riêng | `rate` trước `sum` giữ semantics |

### 30.1. Zero-fill có điều kiện mới có ý nghĩa

Nếu **xác nhận** mọi request có Counter tổng và chỉ xuất series 5xx sau lỗi đầu tiên, có thể lựa chọn fallback 0 cho numerator **theo service có request data**. Nhưng không dùng global `or vector(0)` vô điều kiện vì có thể xóa nhãn service và che missing.

Một mẫu thao tác nhãn có chủ đích (chỉ minh họa):

```promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_requests_total[5m])
    )
  )
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

**Giới hạn:** mẫu trên chỉ có mẫu số khi total Counter được quan sát đủ; nếu total absent, không tạo service series zero giả. Nó vẫn cần thêm check mẫu số `>0`, expected inventory, semantics từng exporter và Prometheus version. Không coi việc tạo ratio 0 khi không có request là một kết luận SLO luôn đúng.

### 30.2. Tránh division by zero

Một cách lọc thêm:

```promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (service)
  (0 * sum by (service) (rate(http_requests_total[5m])))
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
and on (service)
sum by (service) (
  rate(http_requests_total[5m])
) > 0
```

Với operator precedence thông thường, expression cần được review như một đơn vị sau khi ghép, và unit test phải cover **service có requests bằng 0, service absent, service có 5xx Counter absent**. Không dùng `NaN == 0` hoặc so sánh mặc định trong Grafana để “sửa” denominator.

## 31. Full test: khác biệt giữa thiếu mẫu và stale khi phát alert

Rule file cho test:

```yaml
# /lab/absence.rules.yml
groups:
  - name: data-integrity
    interval: 1m
    rules:
      - alert: LabTargetSeriesMissing
        expr: absent(up{job="api",instance="a"})
        for: 1m
        labels:
          severity: warning
```

Test case A có explicit stale marker:

```yaml
# /lab/absence.test.yml
rule_files:
  - /lab/absence.rules.yml

evaluation_interval: 1m

tests:
  - name: explicitly-stale
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '1 1 stale _ _'

    alert_rule_test:
      - eval_time: 2m
        alertname: LabTargetSeriesMissing
        exp_alerts: []

      - eval_time: 3m
        alertname: LabTargetSeriesMissing
        exp_alerts:
          - exp_labels:
              job: api
              instance: a
              severity: warning
```

Giải thích: tại t=2m, stale marker khiến `absent(up{...})` bắt đầu đúng, nhưng mới **pending**. Đến t=3m, điều kiện duy trì 1m nên **firing**.

### 31.1. Test case B chỉ thiếu các samples, không stale marker

```yaml
tests:
  - name: missing-but-no-stale-marker
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '1 1 _ _ _ _ _ _'

    alert_rule_test:
      - eval_time: 3m
        alertname: LabTargetSeriesMissing
        exp_alerts: []

      - eval_time: 5m
        alertname: LabTargetSeriesMissing
        exp_alerts: []
```

Đây là **test group thứ hai** thêm vào cùng test file (không tạo file rule khác). Ở t=5m, sample t=1m mới 4 phút, nằm trong lookback mặc định 5 phút; instant selector vẫn có thể chọn `up=1` nên `absent` chưa firing.

**Không ấn định bài test tại đúng biên lookback 5m** khi chưa kiểm implementation và evaluation timestamp. Để chứng minh alert có thể bắt đầu trở thành pending khi lookback hết, thêm một khoảng rõ ràng xa hơn, chẳng hạn mở rộng chuỗi tới t=8m và assert các mốc sau đó.

### 31.2. Test không thay default lookback trong môi trường thực

Nếu Prometheus chạy với `--query.lookback-delta` khác 5 phút hoặc backend query engine có lookback policy riêng, expected results khác. Ghi **lookback config và binary version** trong test report. Đối với behavior có marker, stale được xử lý theo semantics marker thay vì chờ timeout.

### 31.3. Không dùng test absent để khẳng định nguồn đã chết

`absent(up{job="api",instance="a"})` có thể đúng vì target biến khỏi discovery hoặc relabeling đổi `job`/`instance`, không nhất thiết process chết. Thực hành production cần expected identity từ inventory và external monitor để kết luận nguyên nhân.

## 32. Kết hợp `group_eval_order` khi rules phụ thuộc nhau

Hai recording rule groups có thể cùng đánh giá trong một timestamp, và không nên phụ thuộc vào thứ tự thực thi ngẫu nhiên. Promtool test file hỗ trợ `group_eval_order` để cố định thứ tự **các groups được liệt kê** tại cùng evaluation time.

```yaml
# Ví dụ một test file cho các rule groups có dependency.
rule_files:
  - /lab/aggregations.rules.yml

evaluation_interval: 1m

group_eval_order:
  - raw-to-service
  - service-to-slo

tests:
  - name: ordered-dependent-recordings
    interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout"}'
        values: '0+60x6'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 1
```

Ví dụ chỉ có **một expression assertion**, cần tồn tại một file `/lab/aggregations.rules.yml` định nghĩa các groups và recording metric tương ứng. Với Counter +60/phút liên tục, expected rate ≈1 event/s khi chọn lịch/cửa sổ đều. Nếu thực thi `promtool` khác phiên bản cho kết quả rounding, cân nhắc `fuzzy_compare: true` hoặc tolerance strategy được công cụ hỗ trợ; **không tăng tolerance để che lỗi logic**.

### 32.1. Group order trong unit test khác production scheduling

`group_eval_order` áp đặt thứ tự deterministic **trong test**, không bảo đảm production sẽ chạy các groups cùng thứ tự/synchronized mỗi lần. Nếu hai recording rules có dependency chặt về cùng timestamp, nên thiết kế chúng trong **cùng group** theo thứ tự phù hợp; nếu tách groups, ghi nhận khả năng lag/stale.

## 33. Test `rate` khi chỉ còn một sample

`rate` cần ít nhất hai samples float phù hợp trong cửa sổ để ước lượng slope. Test case:

```yaml
rule_files:
  - /lab/reset.rules.yml

evaluation_interval: 1m
tests:
  - name: insufficient-samples
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="single"}'
        values: '100 _ _ _ _ _'

    promql_expr_test:
      - expr: 'rate(demo_ops_total{instance="single"}[3m])'
        eval_time: 2m
        exp_samples: []

      - expr: 'rate(demo_ops_total{instance="single"}[3m])'
        eval_time: 5m
        exp_samples: []
```

Ở t=2m, range (−1m,2m] có **một** sample t=0; ở t=5m, range (2m,5m] **không có** sample. Cả hai tình huống không trả một rate float hợp lệ.

### 33.1. Test một sample so với Counter không đổi

Đối chứng:

```yaml
input_series:
  - series: 'demo_ops_total{job="api",instance="steady"}'
    values: '100 100 100 100 100 100'
```

Với nhiều samples và Counter không tăng, `rate` hợp lệ bằng 0. **Empty và 0 là hai expected outputs khác nhau**, phải có cả hai bài kiểm. Nếu business coi “0 traffic” là outage, alert cần biết data còn đủ mẫu; nếu không, mất giám sát có thể bị hiểu là lưu lượng bình thường.

## 34. Kịch bản kết hợp Counter reset + stale + hồi phục

```text
T=0m    100
T=1m    120
T=2m    3       ← reset được quan sát
T=3m    _       ← thiếu sample
T=4m    stale   ← series hết hiệu lực
T=5m    _       ← không có sample
T=6m    10      ← labelset cũ có sample trở lại
T=7m    25
```

### 34.1. Các câu hỏi cần có trong test suite

| Time | Biểu thức | Điều cần xác minh |
|---|---|---|
| t=2m | `resets(counter[3m])` | Có một bước giảm 120→3 |
| t=3m | `count_over_time(counter[4m])` | Thiếu t=3m không được đếm thành 4 samples |
| t=5m | `counter` | Empty do stale marker t=4m |
| t=5m | `last_over_time(counter[5m])` | Có thể vẫn lấy mẫu số trước stale |
| t=6m | `counter` | Có sample hiện hành trở lại |
| t=7m | `resets(counter[8m])` | Việc thấy 3→10 sau stale **không tạo reset số mới**; reset trước đó vẫn được nhìn thấy nếu còn trong range |

**Đề bài nâng cao:** khi dòng dữ liệu lại có giá trị 2 tại t=6m thay vì 10, `resets` có thể phát hiện thêm một bước giảm so với mẫu 3 trước stale, tùy range samples, nhưng không tự chỉ ra đó là restart process thứ hai. Test reset/lifecycle cần kết hợp metadata của Pod/process.

### 34.2. Phân biệt stale và reset khi nhận lại source

Một stale marker không làm Counter tự trở về 0. Nó chỉ thông báo **series không còn hiện hành** ở một thời điểm. Khi source mới gửi sample, nếu labelset giữ nguyên, range function có thể nhìn thấy samples số ở cả hai phía stale marker; ngữ nghĩa reset detection dựa trên các samples quan sát được và hints.

### 34.3. Không mong đợi Prometheus backfill những slots không được scrape

Sau khi exporter/Prometheus hồi phục, thông thường Prometheus không tự phát minh lại samples đã không được thu ở t=3m hoặc t=5m. Một backend có ingestion replay/remote queue có thể gửi **những samples đã được lưu/buffer từ trước**, nhưng không phải dữ liệu chưa từng đo.

## 35. Thực hành Prometheus HTTP API tại thời điểm xác định

`promtool test rules` là deterministic unit test; khi cần xác minh **Prometheus đang chạy**, có thể query một evaluation timestamp cố định:

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=resets(http_requests_total{job="checkout"}[30m])' \
  --data-urlencode 'time=1765000000'
```

Giá trị `1765000000` là timestamp ví dụ, **không phản ánh thời điểm hiện tại**; phải chọn thời điểm có data trong TSDB lab. So với:

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(http_requests_total{job="checkout"}[30m])' \
  --data-urlencode 'time=1765000000'
```

### 35.1. `status=success` chưa chắc có data

Prometheus HTTP API có thể trả JSON `status:"success"` với `data.result:[]`. Điều này chỉ nói **truy vấn thực thi thành công**, không có series phù hợp ở evaluation time. Muốn phân loại, kiểm tên/labels, query timestamp, retention, target discovery, staleness, missing samples và HTTP response warnings/infos (nếu có).

### 35.2. Dùng `query_range` để nhìn timeline

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=1764999100' \
  --data-urlencode 'end=1765000000' \
  --data-urlencode 'step=15s'
```

**Chú ý:** query range trả các evaluation steps của instant vector, **không phải raw scrape timestamps**. Khi cần phân biệt một sample mới với sample cũ được lookback chọn, dùng thêm `timestamp(metric)` hoặc direct samples ở query windows đúng cách; không đếm số điểm trong `query_range` làm số scrapes thực.

### 35.3. HTTP APIs có auth và timeouts

Đường `/api/v1/query` và `query_range` có thể bị reverse proxy/TLS/auth; không đưa token trong query string/curl history. Unit test `promtool` không cần quyền truy cập production Prometheus. Khi kiểm production, chọn time ranges nhỏ, quy mô series hữu hạn và quyền đọc phù hợp; không kích hoạt query quá nặng.

## 36. Xây bộ kiểm thử trong CI cho thay đổi PromQL

Một bộ tests tốt tách **các ca logic** khỏi kiểm tra kết nối hoặc deployments. Pipeline CI giả định các files rules và tests được review cùng code:

```text
Git change
   ↓
Lint YAML/config
   ↓
promtool check rules
   ↓
promtool test rules (reset/missing/stale/for)
   ↓
Review metric naming/labels/cardinality
   ↓
Canary test Prometheus
   ↓
Deploy production có rollback
```

Ví dụ shell lệnh chạy **trên repo lab/project đã có files thật**:

```bash
promtool --version
promtool check rules ./rules/*.yml
promtool test rules ./tests/*.test.yml
```

**Lưu ý:** cú pháp wildcard `./tests/*.test.yml` được shell mở rộng khi shell hỗ trợ, và binary `promtool` cũng có rules riêng về glob; trên Windows PowerShell, paths/wildcards có thể được xử lý khác Bash. Không đưa kết quả kiểm chứng “PASS” vào báo cáo khi lệnh chưa chạy.

### 36.1. Một thay đổi metric cần test gì?

| Thay đổi | Các tests phải chạy |
|---|---|
| Rename Counter | Metric name/labels mới + no-data old selector |
| Thay route labels | Label cardinality, uniqueness, absent old labels |
| Thay scrape interval | Range window đủ samples, alert `for`, rate stability |
| Thêm retries/remote write | Gaps, out-of-order, dedup, staleness |
| Thay recording expression | Reset/missing/stale + expected outputs |
| Thay alert expression | Pending/firing, missing data, `keep_firing_for` |
| Bật native histograms | Mixed sample types, reset/schema changes |
| Thay SD/relabeling | `up` targets và expected inventory/absence |

### 36.2. Pin version Prometheus/Promtool

`promtool` cùng release family với Prometheus production giúp test gần semantics runtime. Không lấy tests chạy trên binary quá cũ để chứng minh những features mới như native histogram hoặc current PromQL functions hoạt động. Khi nâng phiên bản, có thể cần xem warnings/annotations và rule-unit-test semantics thay đổi.

### 36.3. Đừng chỉ test syntax

```bash
promtool check rules ./rules/checkout.yml
```

chứng minh cấu trúc và expression được chấp nhận về cú pháp; **không** chứng minh Counter reset/No Data behavior. `promtool test rules` cần có `promql_expr_test` và `alert_rule_test` với fixtures thích hợp.

## 37. Tách unit tests khỏi integration tests

| Điều cần chứng minh | Promtool unit test | Prometheus lab cần thật |
|---|---|---|
| `resets` đếm một bước giảm số | Có | Không bắt buộc |
| `_` không được đếm làm sample | Có | Không bắt buộc |
| `stale` làm instant query empty | Có | Không bắt buộc |
| Alert `for` chuyển pending→firing | Có | Không bắt buộc |
| Scrape timeout làm `up=0` | Chỉ mô phỏng bằng fixtures | Có để kiểm HTTP scraper |
| K8s target bị xóa khỏi discovery | Chỉ mô phỏng output | Có với discovery thực |
| Exporter process restart và Counter reset | Chỉ mô phỏng input giảm | Có để kiểm instrumentation lifecycle |
| Remote receiver giữ stale marker | Không kiểm end-to-end | Có local/remote query comparison |
| Grafana panel nối nulls | Không | Có Grafana display test |
| Alertmanager gửi notification | Không | Có integration/e2e test |

**Nguyên tắc:** unit test xác nhận **logic trên dữ liệu giả lập**; integration test xác nhận **hệ thật sinh đúng loại dữ liệu và route đúng**; end-to-end test xác nhận người tiêu dùng dữ liệu được phục vụ đúng. Không gọi unit tests là load/failover tests.

### 37.1. Environment isolation cho integration lab

- Tách namespace/VM/container networks khỏi production.
- Dùng exporter/counter synthetic, không tắt các target critical.
- Nếu test scrape fail, chỉ thao tác với target lab và có phương án phục hồi.
- Không dùng Alertmanager production để thử một alert no-data cố ý.
- Không đổi global `--query.lookback-delta` trên production chỉ để làm test dễ pass.
- Ghi timestamps, labels, exporter version, scrape/evaluation interval và rule test result.

## 38. Lab A — chủ động reset một Counter synthetic

**Mục tiêu:** chứng minh reset được PromQL nhận biết và query rate không âm.

Giả định một ứng dụng lab phát `lab_events_total` tăng khi nhận traffic synthetic.

### 38.1. Kịch bản

1. Khởi chạy exporter lab, để Prometheus scrape đều 15s.
2. Gửi một số requests để Counter tăng từ 0 lên ≥100.
3. Ghi Counter value, `process_start_time_seconds` và timestamps.
4. Restart **chỉ exporter lab**, không restart Prometheus production.
5. Tạo thêm requests để Counter mới tăng tới ≥10.
6. Query:

```promql
resets(lab_events_total{job="lab-exporter"}[15m])
```

```promql
rate(lab_events_total{job="lab-exporter"}[5m])
```

```promql
count_over_time(lab_events_total{job="lab-exporter"}[5m])
```

### 38.2. Tiêu chí nghiệm thu

- Có ít nhất **hai samples số** nằm cả hai phía reset và một bước giảm quan sát được.
- `resets` tăng đúng số bước giảm được nhận trong cửa sổ, không tự đếm lifecycle Pod mới nhãn.
- `rate` không tạo negative rate từ reset.
- Nếu thiếu samples, kết quả `rate` có thể empty hoặc ước lượng khác expected exact traffic; không ép “pass” bằng cách tăng lookback.

### 38.3. Khi không thấy reset

Kiểm xem quá trình restart đã đổi `instance`/`pod` labelset hay chưa, và Counter mới có tăng vượt giá trị cũ **trước lần scrape tiếp theo** không. Không thấy `resets` không nhất thiết thất bại của Prometheus; có thể thiếu evidence trong samples.

## 39. Lab B — làm thiếu một hoặc nhiều mẫu ở target lab

**Mục tiêu:** đo gián đoạn mẫu và khác biệt giữa `count_over_time`, `up` và Counter value.

1. Baseline 10 phút scrape lab với interval 15s.
2. Chặn **riêng exporter lab** trong một thời gian được phép, hoặc mô phỏng lỗi tại HTTP endpoint lab.
3. Đọc `up{job="lab-exporter"}` và HTTP scrape logs; xem target vẫn thuộc discovery không.
4. Khôi phục endpoint lab.
5. So count samples và timestamps:

```promql
count_over_time(lab_events_total{job="lab-exporter"}[5m])
```

```promql
time() - timestamp(lab_events_total{job="lab-exporter"})
```

```promql
count_over_time(up{job="lab-exporter"}[5m])
```

### 39.1. Phép thử có thể làm lộ khác biệt

Trong thời gian target còn trong scrape pool nhưng request thất bại, Prometheus có thể tiếp tục ghi `up=0`, vì đó là **self-generated scrape metric**. Trong khi đó exporter Counter không có sample mới và có thể stale. Vì vậy `count_over_time(up[5m])` vẫn có nhiều samples hơn `count_over_time(lab_events_total[5m])` — đây là behavior hợp lệ.

### 39.2. Không hứa tất cả metrics missing đồng thời

Một exporter có thể HTTP 200 nhưng chỉ thiếu một metric family do instrumentation. Khi đó `up=1` vẫn đúng, `count_over_time(lab_events_total[5m])` giảm, còn other metrics vẫn có data. Test cả hai loại: **scrape failure** và **metric family absence**.

### 39.3. Post-test

Sau khi khôi phục, xác nhận dữ liệu mới vào TSDB và alert test resolves theo đúng policy. Ghi rõ gap thật có samples missing hay stale markers, không dùng đường liền trên Grafana làm bằng chứng không mất.

## 40. Lab C — target biến khỏi discovery

**Mục tiêu:** kiểm thử `up=0` khác với `up` absent khi target bị loại khỏi discovery.

Kịch bản an toàn trong staging:

1. Tạo một Pod lab được chọn bởi Prometheus Kubernetes SD.
2. Xác nhận target xuất hiện trong `/targets` và `up=1`.
3. Xóa hoặc thay đổi label selector **chỉ trên Pod lab**, để target không còn match discovery.
4. Xác nhận target biến khỏi target list sau SD refresh.
5. Query `up` instant tại các timestamps sau đó và xem stale/absence behavior.
6. Kiểm alert `up==0` và alert `absent(up{...})` trên **identity cố định của lab**.
7. Khôi phục Pod/labels và kiểm metric hiện hành trở lại.

### 40.1. Tiêu chí quan trọng

- `up==0` không được xem là bảo đảm phát hiện mọi target removal.
- Có một expected inventory/check riêng cho service quan trọng.
- Nếu marker bị trì hoãn/mất do Prometheus restart, lookback có thể giữ sample cũ một thời gian.
- Các queries ở **local Prometheus và global query layer** có thể có đường staleness/dedup khác nhau; kiểm đúng datasource.

### 40.2. Không thử trên production không có change window

Không xóa Pod hoặc sửa selector của ứng dụng critical chỉ để chứng minh `absent`. Dùng một đối tượng lab với owner/rollback rõ ràng, giữ đầy đủ audit changes.

## 41. Runbook A — Counter rate nhảy vọt hoặc âm sau deploy

**Triệu chứng:** Dashboard báo 100× request rate, âm bất thường, hoặc đột biến ngay sau Pod restart.

### 41.1. Xác nhận input

1. Query raw `http_requests_total` theo `instance, pod, job, code`, tránh aggregate ngay.
2. Kiểm labels có đổi giữa Pod cũ/mới hoặc hai replicas cùng ghi một labelset không.
3. Đọc `resets(Counter[30m])` trên từng series.
4. Xem `count_over_time` và số mẫu thực; một gap dài có thể che restart.
5. Xem `process_start_time_seconds`/container restarts và deployments.
6. Kiểm Counter instrumentation: có phải Gauge bị đặt tên `*_total` hoặc OTLP Delta bị convert sai không.

### 41.2. Kiểm expression

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

So với query sai:

```promql
rate(
  (sum by(service)(http_requests_total))[5m:]
)
```

Nếu query sai dùng aggregate trước reset handling, sửa rule/query trước khi tăng limits. Với biểu đồ `increase`, xác nhận đơn vị total events/window vs events/s.

### 41.3. Khi reset xảy ra nhưng `resets=0`

Có thể:

- Reset bị che bởi samples missing hoặc Counter mới tăng quá nhanh.
- Pod tạo labelset mới nên không cùng series.
- Query window không bao phủ hai samples cần so.
- Counter metrics bị drop/relabel trước khi đến TSDB.

**Không phát biểu “Prometheus mất reset detection” trước khi kiểm đủ bốn trường hợp này.**

### 41.4. Điều kiện đóng incident

Traffic estimate sau khi xử lý reset hợp lý với nguồn request logs/load test; không còn double ingestion/label collision; alerts/recording rules được update và có unit tests mới để tránh tái phát.

## 42. Runbook B — thiếu samples nhưng target vẫn có mặt

**Triệu chứng:** biểu đồ có gaps, `count_over_time(Counter[5m])` giảm, nhưng target chưa biến mất hoàn toàn khỏi `/targets`.

### 42.1. Cây phân loại nhanh

```text
Target còn discovered?
  ├── Không → Runbook C (SD/target removal)
  └── Có
       ├── up=0? → Scrape failure: timeout/network/auth/exporter
       └── up=1?
            ├── Chỉ thiếu metric family X? → instrumentation/relabeling/conditional metric
            ├── Các metrics đều thiếu? → kiểm scraper timestamps, TSDB ingest
            └── Một số samples bị trễ? → scrape duration/timeout/queue
```

### 42.2. Truy vấn khoanh vùng

```promql
up{job="checkout"}
```

```promql
count_over_time(http_requests_total{job="checkout"}[5m])
```

```promql
time() - timestamp(http_requests_total{job="checkout"})
```

```promql
scrape_duration_seconds{job="checkout"}
```

```promql
scrape_timeout_seconds{job="checkout"}
```

`scrape_duration_seconds` và `scrape_timeout_seconds` cho biết thời gian scrape và ngân sách timeout của target trong nhiều phiên bản Prometheus; xem `HELP/TYPE` thực tế. Duration sát timeout làm tăng nguy cơ scrape failure. Nếu `up=1` nhưng một metric mất, xem `metric_relabel_configs`, size/body limits, exporter output và instrumentation release.

### 42.3. Khi chỉ missing một lần

Nếu interval 15s có một slot missing nhưng Counter vẫn tăng đều trước/sau, `rate[5m]` có thể gần đúng traffic baseline do extrapolation. Không đánh dấu sự cố “không có vấn đề” chỉ vì ratio SLO trông ổn: số mẫu thiếu vẫn là một dấu hiệu về data coverage, cần theo dõi và quyết định threshold.

### 42.4. Điều kiện đóng incident

Source metrics xuất lại đầy đủ, sample count/freshness hồi phục, `up` ổn định, không còn scraping errors và downstream alerts không còn bị che bởi missing→zero fallback.

## 43. Runbook C — series stale, biến khỏi query hoặc đổi identity

**Triệu chứng:** raw series biến khỏi instant selector mặc dù historical range query còn thấy samples cũ.

1. Xác định metric selector/name/labels có đổi vì code release, relabeling hoặc metric rename.
2. Kiểm target có còn trong discovery không và `up` hiện hữu thế nào.
3. Nếu exporter chạy, kiểm `GET /metrics` của đúng target có còn metric family đó không.
4. Query một instant time trước stale và một instant time sau stale; dùng `time` parameter khi cần.
5. So `metric` với `last_over_time(metric[5m])` để nhận biết historical samples.
6. Xem local TSDB và remote/global query có khác staleness semantics hoặc data lag không.
7. Kiểm `query.lookback-delta` và khả năng marker bị trì hoãn/mất qua restart.
8. Ghi rõ expected inventory (deployment/instance/service) và kết luận source down/metric removed hay healthy replacement.

### 43.1. Không “phục hồi dữ liệu” bằng cách zero-fill

Nếu metric absent vì exporter ngừng xuất, `or vector(0)` chỉ tạo một số 0 tổng hợp trong query; nó **không sửa scrape, TSDB hoặc source instrumentation**. Điều này có thể khiến một “No Data” đáng báo động thành trạng thái bình thường giả.

### 43.2. Khi target tự động thay thế

Nếu instance cũ stale và instance mới healthy, có thể là Pod replacement bình thường. Khi tính traffic cấp service, aggregate trên các live instances; khi theo dõi restart/drop, dùng pod lifecycle inventory và metadata. Không coi biến mất của một tên Pod ephemeral là downtime toàn service.

## 44. Runbook D — alert chưa firing hoặc tự resolve do No Data

**Triệu chứng:** một cảnh báo `LowTraffic` hoặc `HighErrorRate` không firing dù vận hành thấy sự cố.

1. Xem Rules API `/api/v1/rules` để kiểm rule group có loaded và `health` còn OK không.
2. Xem `/api/v1/alerts` để phân biệt `inactive`/`pending`/`firing`.
3. Query chính expression tại các timestamps tương ứng alert evaluations.
4. Kiểm input Counter sample count, reset, staleness và denominator.
5. Kiểm `for`: nếu series empty một kỳ, pending có thể bị xóa/reset theo lifecycle.
6. Kiểm `keep_firing_for` nếu alert firing được giữ qua một outage ngắn.
7. Kiểm `prometheus_rule_group_iterations_missed_total` nếu scheduler bỏ lỡ kỳ.
8. Nếu alert firing trong Prometheus nhưng không notification, kiểm Alertmanager/downstream riêng.
9. Tạo test case `stale`/`_`/zero để đóng regressions.

### 44.1. Case false resolution

```text
T0 high error ratio → alert pending
T1 vẫn high → alert pending
T2 metric stale → expression empty
T3 metric quay lại high → alert pending lại từ đầu
```

Khi `for` dài, một gap dữ liệu ngắn có thể trì hoãn firing hoặc resolve giả. Cân nhắc `keep_firing_for` **cho alert đã firing** và No Data alert riêng, không giả định keep-firing giữ trạng thái pending liên tục.

### 44.2. Case false negative vì missing numerator

Nếu chỉ có series error Counter khi xuất hiện lỗi, không có error series không đương nhiên nghĩa service khỏe: phải xác minh total Counter vẫn có samples và app instrumentation không drop metric. Thiết kế numerator zero-fill **chỉ trên nhóm có denominator hợp lệ**, đồng thời có alert mất data.

## 45. Các ngộ nhận và anti-pattern trong kiểm thử

| Ngộ nhận | Vì sao sai |
|---|---|
| “Counter giảm là traffic âm.” | Có thể là reset; `rate` phải điều chỉnh reset |
| “`resets=0` chứng minh process chưa restart.” | Reset có thể bị che bởi gap hoặc labelset mới |
| “`increase` luôn bằng số events nguyên.” | Extrapolation tạo giá trị thập phân |
| “Có `rate=0` nghĩa metric mất.” | Counter đủ samples có thể đứng yên thật |
| “Missing sample `_` bằng zero.” | `_` là không có sample, không phải 0 |
| “Missing sample `_` luôn thành stale.” | Marker `stale` là tín hiệu riêng |
| “Marker stale là Counter value NaN thông thường.” | Đó là marker đặc biệt điều khiển staleness |
| “Sau stale, `last_over_time` phải empty.” | Range function có thể thấy historical samples trước stale |
| “Nếu API trả HTTP 200, query có series.” | `data.result` có thể là empty |
| “`query_range step=15s` nghĩa scrape 15s.” | Query resolution khác scrape interval |
| “`count_over_time=20` nghĩa có 20 requests.” | Đó là 20 samples, không phải events |
| “`sum(Counter)` rồi `rate` không khác `sum(rate(Counter))`.” | Reset trên từng series có thể bị che khi tổng |
| “`resets` đếm tất cả restarts.” | Nó đếm những decreases quan sát được trong một series |
| “Một stale marker làm mất luôn historical samples.” | Historical range vẫn chứa samples cũ trong cửa sổ |
| “Instant lookback là 5m vĩnh viễn ở mọi deployment.” | Default có thể được cấu hình khác/version khác |
| “Target bị xóa khỏi discovery luôn có `up=0`.” | `up` có thể stale/absent |
| “`up=1` nghĩa mọi metric families được xuất đầy đủ.” | Exporter HTTP 200 có thể thiếu một metric |
| “Alert `up==0` phát hiện mọi service biến mất.” | Cần expected target inventory/absence |
| “`absent` trên Pod name cũ là service outage.” | Pod name có thể thay do rollout bình thường |
| “Gắn `or vector(0)` luôn sửa No Data.” | Có thể che loss of telemetry |
| “`promtool check rules` test runtime staleness.” | Chỉ check rules syntax |
| “`promtool test rules` kiểm scrape network failover.” | Chỉ mô phỏng dữ liệu/rules |
| “Pass test với monotonic Counter đủ mọi edge cases.” | Cần resets, gaps, stale, churn, zero |
| “Alert `for` sẽ tiếp tục pending khi expression empty.” | Điều kiện cần duy trì theo rule semantics |
| “`keep_firing_for` giúp alert pending thành firing khi source mất.” | Chỉ giữ alert đã firing sau điều kiện clear |
| “Remote storage chắc giống local staleness.” | Cần kiểm semantics của backend/query layer |
| “Native histogram reset chỉ khi sum giảm.” | Buckets/count/schema/hints cũng có semantics reset |
| “Mẫu query lỗi vì kết quả empty.” | Empty có thể là query execution thành công |
| “Grafana nối null chứng minh đủ samples.” | Đó là lựa chọn presentation |
| “Một file test PASS nghĩa production alert delivery PASS.” | Alertmanager/delivery cần integration test |

## 46. Câu hỏi tự kiểm tra

1. **Counter có được giảm khi process còn chạy bình thường không?** Không theo semantics Counter, trừ reset/lỗi instrumentation.
2. **Công thức `last-first` có an toàn qua reset không?** Không.
3. **Hàm nào trả rate per second?** `rate`.
4. **Hàm nào ước tính mức tăng trong cửa sổ?** `increase`.
5. **Hàm nào đếm Counter decreases quan sát được?** `resets`.
6. **Tại sao `rate` phải tính trước `sum`?** Để xử lý resets từng Counter series.
7. **`increase` có thể ra số thập phân không?** Có, do extrapolation.
8. **`resets=0` chắc chắn không restart?** Không.
9. **Khi Pod đổi `instance` label có phải một series?** Không, là labelset mới.
10. **`process_start_time_seconds` có giúp bổ sung bằng chứng restart không?** Có nếu có samples và identity phù hợp.
11. **`_` trong promtool nghĩa gì?** Slot missing, không có sample.
12. **`stale` trong promtool nghĩa gì?** Marker đánh dấu series không còn hiện hành.
13. **`_` có tự tương đương stale marker không?** Không.
14. **Một scrape fail có thể vẫn có `up` sample không?** Có, `up=0` cho discovered target.
15. **Target bị xóa khỏi discovery luôn có `up=0` không?** Không.
16. **Instant selector chọn sample cũ khi nào?** Khi còn trong lookback và chưa bị stale marker chặn.
17. **Lookback default thường bao lâu?** 5 phút, có thể cấu hình.
18. **Range selector có lấy sample ở biên trái không?** Không, trái mở.
19. **Range selector có lấy sample ở biên phải không?** Có, phải đóng.
20. **`last_over_time` có thể thấy sample trước stale không?** Có, nếu còn trong cửa sổ.
21. **`count_over_time` đếm gì?** Các samples trong range, không phải Counter events.
22. **Có một sample trong window, `rate` trả zero không?** Không, thiếu dữ kiện tính rate.
23. **Counter không đổi nhưng có đủ samples, `rate` là gì?** Zero.
24. **`absent(metric)` hỏi điều gì?** Có instant vector element phù hợp tại evaluation time không.
25. **`absent_over_time(metric[5m])` hỏi gì?** Có sample nào trong range 5m không.
26. **Sau stale marker, `absent` và `absent_over_time` có thể khác nhau không?** Có.
27. **`query_range step` có phải scrape cadence?** Không.
28. **`promtool test rules` dùng `_x3` cho gì?** Ba missing slots liên tiếp.
29. **`'0+5x3'` tạo mấy samples?** Bốn.
30. **`tests[].interval` là gì?** Khoảng thời gian giữa các input samples.
31. **`evaluation_interval` là gì?** Lịch đánh giá rules trong test nếu group không override.
32. **`eval_time` tính từ đâu?** `start_timestamp` của test group (mặc định 0).
33. **`promtool check rules` chứng minh semantics reset đúng không?** Không.
34. **`promtool test rules` có mô phỏng scrape timeout thật không?** Không, chỉ mô phỏng input.
35. **Alert `for` có thể reset pending khi expression empty không?** Có.
36. **`keep_firing_for` áp cho alert đã firing?** Có.
37. **`keep_firing_for` có sinh samples bị missing không?** Không.
38. **No Data có nên ép bằng `or vector(0)` toàn bộ không?** Không nếu chưa chứng minh semantics.
39. **Có phải `up=1` đảm bảo một metric app tồn tại?** Không.
40. **Nếu 5xx Counter absent, ratio error mặc định 0?** Không, cần policy/denominator.
41. **Counter reset native histogram chỉ dựa vào count?** Không; bucket/schema/reset hints cũng quan trọng.
42. **Prometheus sẽ tự backfill khoảng chưa scrape sau restart?** Không mặc định.
43. **`sum(rate(...))` và `rate(sum(...))` giống nhau không?** Không qua independent resets.
44. **Một HTTP API response success với `result:[]` là query error?** Không.
45. **Grafana “connect null values” thay dữ liệu TSDB không?** Không.
46. **Alert firing trong Prometheus chứng minh notification đã gửi không?** Không.
47. **Unit test tốt nhất phải ghi gì?** Fixtures, eval time, expression và expected labels/values.
48. **SLO test nên cover gì ngoài Counter tăng đều?** Reset, missing, stale, zero, label churn, denominator zero.
49. **Tại sao cần external monitor?** Process tự giám sát chết không thể tự alert.
50. **Nghiệm thu bài test hoàn chỉnh cần gì?** Unit PASS + integration data readback + alert/datasource behavior đúng.

## 47. Checklist nghiệm thu test Counter, missing và staleness

| Hạng mục | Điều kiện đạt |
|---|---|
| Đề bài | Test suite có mục tiêu Counter reset, missing và stale riêng |
| Metric semantics | Đúng Counter/Gauge/Histogram, units, labelset identity |
| Test data timeline | Mỗi sample có vị trí thời gian rõ ràng |
| Counter basic | Có test Counter tăng đều |
| Counter steady | Có test Counter nhiều samples nhưng không tăng → rate 0 |
| Reset observed | Có test Counter giảm trong một series → `resets=1` |
| Multiple resets | Có test ít nhất hai lần giảm trong cùng range |
| Reset invisible | Có test thiếu mẫu che reset và mô tả giới hạn phát hiện |
| Aggregate order | `rate`/`increase` trước `sum`, giữ Counter reset per series |
| One missing sample | `_` không được đếm làm sample hoặc zero |
| Multiple missing | Có test hai hoặc nhiều slots liên tiếp thiếu |
| Insufficient rate | Test một/không sample trong window → empty |
| Stale marker | Test `stale` làm instant vector không chọn giá trị cũ |
| No stale marker | Test missing được lookback giữ sample cũ khi phù hợp |
| Range functions | Kiểm historical samples vẫn có thể xuất hiện sau stale |
| Lookback boundary | Mô tả default/flag và các case ở ngoài window |
| Range boundary | Trái mở/phải đóng được assert ở các eval times cụ thể |
| Absent | `absent` và `absent_over_time` có tests khác biệt |
| Expected inventory | Đối chiếu service/target identities từ nguồn tin cậy |
| `up` semantics | Scrape fail vs target removed được test riêng |
| Alert `for` | Chuyển pending→firing theo đánh giá liên tiếp |
| Alert No Data | Empty vector không tự biến thành 0 |
| `keep_firing_for` | Test giữ firing qua gap, không giữ pending sai |
| Recording rules | Missing input làm output empty/stale được đánh giá |
| Label churn | Pod/instance mới không bị nhầm reset cùng series |
| Histograms | Classic bucket/naming và native histogram reset nếu có |
| OTLP/Remote write | Kiểm temporality, out-of-order và stale propagation nếu dùng |
| CI version | `promtool` pin phù hợp với server version |
| Syntax | `promtool check rules` PASS trên files thật |
| Logic | `promtool test rules` PASS trên fixtures thực |
| Evidence | Ghi test name, eval_time, expected values và logs không lộ secrets |
| Integration | Exporter scrape/readback đúng, không chỉ unit test PASS |
| Data coverage | `count_over_time` và sample freshness đo theo cadence |
| Remote backend | So local/global query semantics và receiver lag nếu có |
| Alert delivery | Cấu hình Alertmanager và notification end-to-end nếu thuộc scope |
| Dashboard | Không nối gap/zero-fill làm che No Data |
| Performance | Test không chạy PromQL rất nặng trên production |
| Recovery | Lab cleanup và rollback target/config rõ ràng |
| Owner | Người chịu trách nhiệm test và kết luận còn rủi ro |
| Post-change | Chạy canary và xem data/rules sau đủ nhiều chu kỳ |

### 47.1. Mẫu biên bản kết quả test

```text
TEST ID: prometheus-counter-missing-stale
OWNER: Observability Team
PROMETHEUS VERSION: <đối chiếu môi trường thật>
PROMTOOL VERSION: <đối chiếu môi trường thật>
SCRAPE INTERVAL: 15s
EVALUATION INTERVAL: 1m
LOOKBACK DELTA: <giá trị được cấu hình hoặc mặc định đã xác nhận>

UNIT TEST
  Monotonic Counter:          PASS / FAIL / NOT_RUN
  Visible Counter reset:      PASS / FAIL / NOT_RUN
  Hidden reset due to gap:    PASS / FAIL / NOT_RUN
  Single missing sample:      PASS / FAIL / NOT_RUN
  Insufficient samples:       PASS / FAIL / NOT_RUN
  Explicit stale marker:      PASS / FAIL / NOT_RUN
  Instant/range divergence:   PASS / FAIL / NOT_RUN
  Alert for/hold behavior:    PASS / FAIL / NOT_RUN

INTEGRATION
  Exporter restart:           PASS / FAIL / NOT_RUN
  Scrape failure:             PASS / FAIL / NOT_RUN
  Target removal:             PASS / FAIL / NOT_RUN
  Local TSDB readback:        PASS / FAIL / NOT_RUN
  Remote query parity:        PASS / FAIL / NOT_APPLICABLE
  Alertmanager delivery:      PASS / FAIL / NOT_APPLICABLE

RESULT
  Overall: PASS / FAIL / INCOMPLETE
  Evidence: <query timestamps, redacted logs và artifacts>
  Known limitations: <stale markers, delta, label churn, sampling gaps>
  Blockers: <liệt kê hoặc NONE>
```

**Không ghi PASS cho những case chưa được chạy**. Bài Markdown này cung cấp **thiết kế và ví dụ test**, không tự thực thi `promtool` hoặc làm fault injection trên hệ thống thực.

## 48. Tài liệu tham khảo chính thức

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, expanding notation `a+bxn`, `_`, `stale`, `promql_expr_test`, `alert_rule_test`, `group_eval_order`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant selectors, range selectors trái mở/phải đóng, lookback, staleness, query steps và subqueries.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `irate`, `count_over_time`, `last_over_time`, `absent`, `absent_over_time`, `present_over_time`.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation/vector matching, `or`, `and`, arithmetic và vector filtering.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, alert pending/firing và synthetic `ALERTS` series.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, recording outputs, `promtool check rules` và evaluation intervals.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter/Gauge/Histogram/Summary semantics.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labels, series identity, sample value/timestamp.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, status/response warnings, query time.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, service discovery, relabeling và rule evaluation.
- [Prometheus — Configuration unit testing rules (3.7)](https://prometheus.io/docs/prometheus/3.7/configuration/unit_testing_rules/): phiên bản tài liệu tham chiếu khi test trên nhánh cũ.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histogram Counter buckets, `rate` trên `_sum`/`_count`, quantile aggregation.
- [Prometheus — Remote write](https://prometheus.io/docs/practices/remote_write/): WAL queue, receiver downtime và ranh giới dữ liệu đã thu vs chưa thu.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra rules/config, thực thi test rules và hành vi tools.
- [Prometheus — Staleness and lookback (Querying basics)](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): stale series, instant vector lookback, target removal.

**Ghi nhớ:** trong Prometheus, **Counter reset** là một lần giảm có thể được quan sát **giữa các samples của cùng series**; **mẫu thiếu `_`** là slot không có observation; **`stale`** là marker kết thúc tính hiện hành của series. `rate`/`increase` điều chỉnh resets và extrapolate nhưng không dựng lại events chưa đo; `count_over_time` đếm samples, không đếm requests; `absent`/`absent_over_time` và `last_over_time` trả lời những câu hỏi khác nhau về present/historical data. Hãy kiểm các trường hợp bằng **`promtool test rules` với timestamps, labels, expected values cụ thể**, sau đó xác minh pipeline thực với `up`, target discovery, sample timestamps, rule state và backend queries. Không biến missing thành zero theo mặc định, không cho rằng Grafana nối gaps là không mất data, và không dùng một unit test PASS để tuyên bố hệ thống scrape/alert end-to-end đã khỏe.
