# Counter đặt lại, cửa sổ rate quá ngắn và đỉnh dữ liệu khó giải thích

## Mục tiêu, phạm vi và tình huống mở đầu

Trong chương **Xử lý sự cố** của module **OBSERVABILITY_METRICS_PROMETHEUS**, người vận hành dùng Counter, scrape và PromQL để xác định tốc độ request, lỗi ứng dụng, bytes truyền, số lần retry, độ trễ và tình trạng hạ tầng. Một biểu đồ Prometheus/Grafana đột nhiên nhảy vọt hoặc biến mất có thể bắt nguồn từ **lưu lượng thật**, **counter reset khi tiến trình khởi động lại**, **cửa sổ `rate()` quá ngắn**, **scrape bị thiếu**, **nhãn series bị thay đổi**, **HA scrape trùng**, hoặc **cách tính sai thứ tự aggregation**.

Bài học trả lời ba câu hỏi: **giá trị Counter có thực sự bị đặt lại không; dữ liệu trong mỗi cửa sổ đủ để tính tốc độ chưa; và đỉnh trên biểu đồ là bằng chứng về sự kiện thật hay hiện tượng của phép lấy mẫu/truy vấn?**

Sau bài, người học có thể:

1. Phân biệt Counter và Gauge; hiểu restart, reset, wrap, instrumentation bug và nhãn thay đổi.
2. Giải thích `rate`, `increase`, `irate` và `resets` trên một Counter **theo từng series**.
3. Đọc đúng sự khác biệt giữa **số liệu tích lũy**, **tốc độ trung bình**, **tốc độ tức thời ước lượng** và **số sự kiện trong khoảng**.
4. Biết rằng `rate/increase` cần tối thiểu hai samples và có ngoại suy đến biên cửa sổ.
5. Chọn range selector có nhiều scrape samples; tránh nhầm `scrape_interval`, `evaluation_interval`, Grafana step và `$__rate_interval`.
6. Sử dụng `up`, `count_over_time`, `resets`, `process_start_time_seconds` và API/target data để phân loại bất thường.
7. Phát hiện phép `rate(sum(counter))` sai và lý giải vì sao phải `sum(rate(counter))`.
8. Phân biệt một đỉnh do burst thật với scrape jitter, missing scrape, target restart, false reset, HA overlap, TSDB/downsampling và dashboard aliasing.
9. Kiểm tra Counter đơn lẻ trước khi kết luận tổng request rate của một service.
10. Tính tỷ lệ lỗi, histogram latency và throughput mà không nhân đôi traffic hay cộng các quantiles sai cách.
11. Viết recording/alerting rules có cửa sổ hợp lý và guard chất lượng dữ liệu.
12. Dùng `promtool test rules` với fixture steady, reset và scrape gap để kiểm tra kỳ vọng.
13. So sánh raw samples với PromQL instant/range queries tại cùng timestamp.
14. Thực hiện runbook có thứ tự, lab staging chỉ đọc, bài tập có đáp án và checklist nghiệm thu.

**Phạm vi:** Tập trung vào Prometheus Server, time-series model, scrape, discovery/relabeling, PromQL, TSDB, Grafana và recording/alerting rules. Agent mode không có local PromQL query engine; nếu metrics đến backend Thanos/Mimir/Cortex hay remote store, phải xác định **query owner** và khả năng dedup/downsample của backend. Các ví dụ là dữ liệu **giả định**, không phải quan sát đã chạy trong production. `SPECIAL_NOTE` của nhiệm vụ rỗng; bài không tự bổ sung ràng buộc ngoài đề bài.

## 1. Bốn loại triệu chứng cần phân loại ngay

### 1.1. Cùng là “spike” nhưng khác nguyên nhân

| Triệu chứng | Hiện tượng nhìn thấy | Nghi vấn đầu tiên | Kiểm chứng |
| --- | --- | --- | --- |
| Raw Counter sụt đột ngột | 90.000 → 700 | Restart/reset hoặc target switch | `resets`, `process_start_time_seconds`, pod restarts |
| `rate` biến mất | Panel No data ở zoom gần | Window có 0–1 samples, stale/scrape gap | `count_over_time`, `up`, scrape interval |
| `irate` nhọn trong vài step | 0 → 120/s → 0 | Burst thật, jitter hoặc chỉ hai mẫu cuối | Raw timestamps/values, `rate[5m]` so sánh |
| `rate` rất lớn bất thường | Jump hàng trăm lần khi rollout | Scrape đụng hai exporters, reset giả, label collision | `instance`, `pod`, `job`, SD/relabel |
| Tổng dịch vụ giảm rồi tăng | Một instance mất/đổi nhãn | Target churn, restart, missing series | Per-instance rates, `up`, `present_over_time` |
| `increase` không nguyên | 12.7 events | Extrapolation, không phải Counter lưu số lẻ | `rate * window_seconds`, raw samples |
| Histogram p99 tăng không tương xứng QPS | Latency tail thay đổi hoặc buckets lỗi | Bucket reset, low traffic, quantile error | `rate(_bucket)`, `_count`, histogram config |
| Panel khác nhau theo zoom | Bật/tắt peak khi kéo thời gian | Query step, $__rate_interval, resolution/downsample | Grafana Query Inspector, API step |

**Đừng sửa ngay bằng cách tăng tất cả timeouts, đặt `clamp_min` hoặc làm mượt dữ liệu.** Trước tiên phải xác định metric type, raw samples, thời điểm và đường thực thi query.

### 1.2. Sơ đồ điều tra

```mermaid
flowchart TD
    A["Grafana thấy spike / No data"] --> B{"Raw Counter còn series?"}
    B -->|Không| C["up / target / stale / relabel / retention"]
    B -->|Có| D{"Counter có giảm?"}
    D -->|Có| E["resets + process_start_time + restart / false reset"]
    D -->|Không| F{"Window có >=2 mẫu?"}
    F -->|Không| G["scrape interval / missed scrape / rate window"]
    F -->|Có| H{"Rate có tính từng series trước sum?"}
    H -->|Không| I["Đổi sang sum(rate(...)) / xem HA dedup"]
    H -->|Có| J["So rate/irate, timestamps, step, traffic / deployment"]
    E --> J
    G --> J
    J --> K["Phân loại burst thật, dữ liệu thiếu, reset hay artifact"]
```

### 1.3. Incident evidence tối thiểu

Ghi lại:
- UTC time, panel/datasource, query expression, query range và step đã thực gửi.
- Metric type `counter`/`gauge`/`histogram`/`summary` qua `/metrics` và instrumentation.
- `job`, `instance`, `cluster`, `namespace`, `pod`, `replica` nếu có.
- Scrape interval/timeout thực, target `up` và sample timestamps.
- Raw values **trước và sau spike**, không chỉ ảnh chụp đường đã tổng hợp.
- Process/Pod restart và config/relabel/deployment events.
- Prometheus version, backend và liệu có HA dedup/downsampling không.

Một ảnh PNG chỉ có đường `rate`, thiếu labels và thời gian, thường **không đủ bằng chứng** để kết luận.

## 2. Counter là gì và reset khác giảm thật thế nào?

### 2.1. Contract của Counter

Counter đo **tổng tích lũy** của các sự kiện hoặc lượng đã xử lý: `http_requests_total`, `bytes_sent_total`, `retries_total`. Với **một time series được định danh bởi cùng tập nhãn**, Counter:
- Tăng hoặc đứng yên khi tiến trình tiếp tục hoạt động.
- Có thể trở về giá trị nhỏ khi process/exporter restart hoặc logic reset.
- Không đại diện lượng “đang có” như số kết nối mở, RAM còn trống hay số hàng đợi.

Ví dụ:

```text
# job="api", instance="pod-a:8080"
UTC       http_requests_total
10:00:00  1000
10:00:15  1015
10:00:30  1030
10:00:45    20  <-- process restart/reset đã xảy ra giữa hai scrapes
10:01:00    35
```

Ở 10:00:45 Counter giảm 1030 → 20. `rate()` nhận ra **một lần giảm giữa hai float samples** và bù reset theo thuật toán. Đây không phải một “request âm”.

### 2.2. Một Counter reset không chứng minh process restart

Giá trị Counter có thể giảm do:
- Ứng dụng hoặc exporter được restart.
- Một stateful exporter gắn nhãn cũ nhưng bắt đầu đọc lại database/log position mới.
- Thư viện instrumentation thay instance/đặt lại bộ đếm khi deploy.
- Source A/B cùng dùng một labelset Prometheus (target identity collision), ghi xen kẽ values không thuộc cùng Counter logic.
- Dữ liệu bị ghi sai: Counter thực tế không monotonic.
- Counter wrap-around của hệ thống/thiết bị hoặc thay đổi cách lấy mẫu (tùy instrumentation).

**`resets(metric[...]) > 0` chỉ chứng minh có sự sụt mà PromQL xem là reset**, không tự suy nguyên nhân là Kubernetes restart. Đối chiếu process start time, Pod status, exporter logs và labels/targets.

### 2.3. Một raw Counter giảm theo nhãn mới không phải reset của series cũ

Hai series:

```text
http_requests_total{instance="pod-a",version="v1"}  1030
http_requests_total{instance="pod-a",version="v2"}    20
```

là **hai series khác nhãn**, không phải một chuỗi duy nhất có giá trị giảm. Query `sum(...)` có thể nhìn như tổng sụt nếu v1 stale/v2 xuất hiện; `resets` trên từng series có thể bằng 0. Phải so **series identity và label churn** trước khi kết luận “Counter reset nhưng resets() không phát hiện”.

### 2.4. Không dùng `delta`/`deriv` như bản sửa cho Counter

- `delta(v[...])` và `idelta(v[...])` dành cho **Gauge**, không phải Counter.
- `deriv(v[...])` (linear regression slope) cũng phù hợp Gauge, không tự hiệu chỉnh Counter resets.
- `rate`, `irate`, `increase` và `resets` mới là các hàm dành cho Counter.
- Một Gauge thật sự có thể giảm 1030 → 20, lúc đó `rate(gauge)` sẽ **hiểu nhầm sự giảm như Counter reset** và tạo số sai.

Nếu metric vốn có thể giảm một cách hợp lệ, sửa **metric type/instrumentation** trước khi chọn PromQL.

### 2.5. Reset và mất sự kiện giữa hai scrapes

Tại t0 sample = 1000, giữa t0 và t1 tiến trình phục vụ thêm 80 requests rồi restart, trước scrape t1 tiến trình mới phục vụ 20 requests:
- Sample ở t1 = 20.
- Prometheus quan sát được **1000 → 20** nhưng không thể biết 80 requests **trước restart** đã tồn tại.
- Thuật toán counter reset bù phần trước và thêm giá trị sau reset theo những gì có thể quan sát.
- Không có phép tính chỉ dùng hai samples đó có thể **khôi phục chính xác mọi sự kiện không được scrape**.

Đây là giới hạn đo lường, không phải bug của `rate()`. Nếu cần totals chính xác để billing/audit, phải dùng event logs/durable counters/transactional storage phù hợp; metrics scrape là hệ quan sát, không phải sổ cái giao dịch.

## 3. `rate`, `increase`, `irate` và `resets`: đúng câu hỏi, đúng hàm

### 3.1. `rate(counter[W])` là tốc độ trung bình trên cửa sổ

```promql
rate(http_requests_total{job="api"}[5m])
```

Đơn vị: **requests/second theo từng series**. Prometheus:
1. Chọn các samples trong range vector cho mỗi series.
2. Tính phần tăng có hiệu chỉnh những lần giảm được coi là reset.
3. Ngoại suy đến ranh giới thời gian cửa sổ khi phù hợp, xét scrape không đều/miss.
4. Chia theo thời lượng cửa sổ để trả **tốc độ bình quân**, không phải tốc độ chính xác tại một thời điểm.

`rate` cần **ít nhất hai samples** trong cửa sổ để tính. Nếu cửa sổ có 0 hoặc 1 sample, series đó không tạo output `rate` (không phải tốc độ 0).

### 3.2. `increase(counter[W])` là số tăng ước lượng trong cửa sổ

```promql
increase(http_requests_total{job="api"}[5m])
```

Nó tương đương về ngữ nghĩa với `rate(counter[5m]) * 300`, sử dụng thời lượng 5 phút tính bằng giây, có hiệu chỉnh resets và extrapolation. **Kết quả có thể là 12.7**, dù Counter chỉ tăng theo số nguyên. Không `round()` rồi gọi đó là số requests chính xác trong billing log.

Dùng `increase` khi cần diễn giải “ước lượng requests/errors trong 5 phút”; dùng `rate` cho recording rules/alerts và throughput biểu diễn bằng per-second rate.

### 3.3. `irate(counter[W])` nhạy với hai samples cuối

```promql
irate(http_requests_total{job="api"}[5m])
```

`irate` lấy **hai mẫu cuối cùng trong range vector** để ước lượng tốc độ ngắn hạn. `[5m]` là khoảng **tìm hai samples gần nhất**, không có nghĩa `irate` lấy trung bình toàn 5 phút.

Ưu điểm: thể hiện nhanh một burst ngắn nếu nằm giữa hai lần scrape cuối. Hạn chế:
- Nhạy với scrape jitter/missed scrape.
- Dễ tạo đỉnh nhọn không ổn định.
- Khi rule `for` cần điều kiện liên tục, `irate` dễ reset điều kiện vì nhiễu.
- Một burst đã qua có thể biến mất ngay sau hai samples cuối mới.

Theo [tài liệu hàm PromQL](https://prometheus.io/docs/prometheus/latest/querying/functions/), nên dùng `rate` cho alerting và counter chậm; `irate` cho đồ thị Counter biến động nhanh khi người xem hiểu đặc tính noise.

### 3.4. `resets(counter[W])` đếm lần giảm được nhìn thấy

```promql
resets(http_requests_total{job="api"}[1h])
```

Nếu một float Counter trong cửa sổ có:
- 100 → 120 → 5 → 25 → 7,
- `resets` thường cho **2** tại timestamp đánh giá đủ bao gồm các samples đó.

`resets` đếm **các lần giảm giữa hai samples liên tiếp được quan sát**, không đọc Kubernetes events và không biết process thật đã restart bao nhiêu lần giữa hai scrapes. Nếu process restart rồi giá trị mới cao hơn giá trị cũ trước lần scrape tiếp theo, sự giảm có thể **không nhìn thấy**.

Native histogram có quy tắc reset phức tạp hơn so với chỉ nhìn một float bucket ([PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)).

### 3.5. Bảng lựa chọn nhanh

| Hàm | Câu hỏi | Đơn vị | Cần sample | Dùng điển hình |
| --- | --- | --- | --- | --- |
| `rate(x[5m])` | Bình quân mỗi giây tăng bao nhiêu? | events/s | ≥2 | Dashboard, recording/alert |
| `increase(x[5m])` | Tổng sự kiện ước lượng trong 5 phút? | events | ≥2 | Báo cáo quan sát |
| `irate(x[5m])` | Hai samples gần nhất tăng nhanh cỡ nào? | events/s | ≥2 | Debug burst/volatile panel |
| `resets(x[1h])` | Có mấy lần giảm Counter được thấy? | count | ≥2 | Phát hiện reset/false reset |
| `count_over_time(x[5m])` | Có bao nhiêu samples trong cửa sổ? | samples | ≥1 | Chẩn đoán coverage |
| `changes(x[1h])` | Giá trị thay đổi bao nhiêu lần? | count | ≥2 | Khác `resets`; không chỉ Counter |
| `max_over_time(x[1h])` | Raw sample lớn nhất trong khoảng? | raw Counter value | ≥1 | **Không** là peak request rate |

### 3.6. Tại sao `max_over_time(raw_counter[1h])` không cho “peak QPS”?

Raw Counter là tổng tích lũy, nên sample lớn nhất thường xuất hiện ở cuối giờ trước reset. Nó **không** đo tốc độ. Muốn tìm peak của **rate theo cửa sổ** đã được định nghĩa, cần subquery hoặc recording series:

```promql
max_over_time(
  (rate(http_requests_total{job="api"}[1m]))[1h:30s]
)
```

Kết quả là **max của những rate estimates được đánh giá mỗi 30s**, không phải peak thực của mọi request trong một giây. Với sparse traffic và scrape 1m, `[1m]` có thể quá ngắn và trả No data; chọn cửa sổ phù hợp trước khi dùng subquery.

### 3.7. Quan hệ giữa số mẫu và độ chính xác

Từ hai samples có thể tính một độ dốc, nhưng **không biết các thay đổi trong khoảng**. Một cửa sổ có 20 samples dễ nhận thấy reset và giảm nhiễu hơn cửa sổ chỉ hai samples, nhưng làm phẳng burst ngắn hơn. Việc chọn cửa sổ luôn là đánh đổi giữa **độ nhạy**, **độ ổn định**, **độ trễ phát hiện** và **đủ dữ liệu**.

## 4. Biên cửa sổ và ngoại suy: hiểu số thập phân, mất một điểm và lệch pha

### 4.1. Range vector bỏ điểm đúng ở ranh giới trái

Theo tài liệu querying basics, cửa sổ `metric[W]` là khoảng **mở bên trái, đóng bên phải**. Tại thời điểm đánh giá T:

\[
(T-W,\;T]
\]

Mẫu có timestamp đúng `T-W` bị loại, mẫu đúng `T` được chọn ([PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)).

Ví dụ scrape mỗi 60s, query đúng 12:05:00 với `[1m]`:
- Sample 12:04:00 **bị loại** vì nằm đúng biên trái.
- Sample 12:05:00 được chọn.
- Chỉ **một** sample → `rate(metric[1m])` không có output.

Đây là lý do cửa sổ bằng đúng `scrape_interval` rất dễ rỗng dù target vẫn `UP`.

### 4.2. Một ví dụ steady không reset

Giả sử scrape mỗi 60s, mỗi phút Counter tăng 60 requests:

```text
12:00  0
12:01  60
12:02  120
12:03  180
12:04  240
12:05  300
```

Tại 12:05 với `rate(x[5m])`, selector bao gồm samples 12:01–12:05 (không gồm đúng 12:00). Độ dốc giữa các samples là **60 requests / 60 seconds = 1 req/s**; extrapolation ra biên 5 phút cho phép ước lượng ổn định **~1 req/s**, tương ứng `increase(x[5m]) ~300`.

Đây là **tình huống đều đặn đơn giản**; khi samples bị trễ/bỏ, số tính từ thuật toán có thể khác các phép trừ trực giác.

### 4.3. Ngoại suy không phải “tạo event thật”

Prometheus extrapolate ra biên cửa sổ để tránh bị phụ thuộc quá mức vào việc scrapes không trùng với thời điểm đánh giá. Vì thế:
- `increase()` không nhất thiết bằng `last_sample - first_sample`.
- Counter tăng số nguyên nhưng `increase` ra giá trị thập phân là bình thường.
- Một vài mẫu ở đầu/cuối bị thiếu có thể thay đổi estimate.
- Cửa sổ rộng hơn có thể giảm noise nhưng che burst.
- Counter reset được phát hiện từ samples; không thể suy những sự kiện chưa từng xuất hiện trong bất kỳ sample nào.

Không coi một con số `increase=37.4` là lỗi instrumentation chỉ vì nó không nguyên ([PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)).

### 4.4. Khoảng lấy mẫu và query step không giống nhau

- `scrape_interval`: Prometheus hỏi exporter định kỳ, ví dụ 15s.
- `evaluation_interval`: rule group đánh giá theo lịch, ví dụ 30s.
- `query_range step`: khoảng cách giữa các **evaluation timestamps** khi vẽ đồ thị, ví dụ 1m.
- `range selector [5m]`: cửa sổ dữ liệu quá khứ cho mỗi lần evaluate `rate`.
- Grafana `$__interval`: tính từ thời gian hiển thị/panel resolution.
- Grafana `$__rate_interval`: tính theo step và **scrape interval được Grafana cấu hình**, dành cho `rate`.

Một dashboard vẽ điểm mỗi 1 phút với `rate(x[5m])` **không có nghĩa exporter scrape mỗi 1 phút**. Nó chạy một instant `rate` tại mỗi điểm cách nhau 1 phút, mỗi lần đọc 5 phút dữ liệu.

### 4.5. Không suy reset từ bước đồ thị

Một đồ thị có điểm tại 12:00 và 12:05 chỉ hiển thị samples/estimates ở hai evaluation timestamps. Nó có thể bỏ lỡ những biến động trong 5 phút giữa. Muốn nghiên cứu spike, xem **raw scraped samples với timestamps thật** và giảm query step có kiểm soát; giảm step **không tạo ra raw scrape samples** đã không được thu.

### 4.6. Công thức thủ công chỉ là sanity check

Có thể ước lượng thô:

\[
r_{\mathrm{observed}} =
\frac{\text{counter increase đã hiệu chỉnh reset giữa hai mẫu}}
{\text{số giây giữa hai mẫu}}.
\]

Nhưng đây **không đồng nhất hoàn toàn** với thuật toán `rate` của Prometheus khi dùng nhiều samples và extrapolation đến biên. Dùng phép tính tay để kiểm quy mô và dấu hiệu, sau đó xác nhận với PromQL engine/version thay vì assert sai lệch vài phần trăm là bug.

## 5. Cửa sổ `rate` quá ngắn: nguyên nhân, bằng chứng và cách sửa

### 5.1. Hai samples là điều kiện tối thiểu, không phải đủ tốt về độ tin cậy

`rate(counter[W])` phải nhận **tối thiểu hai samples cùng series**. Một cửa sổ chỉ có hai samples đã có thể tạo estimate, nhưng rất nhạy:
- Mất một scrape làm nó thành một sample → output biến mất.
- Một event burst giữa hai scrapes làm tốc độ trông như spike lớn.
- Jitter trong timestamps thay đổi khoảng giữa các samples.
- Restart ngay giữa hai samples khiến không thể biết phần traffic trước reset.
- Tần suất scrape của một target khác với Grafana datasource “Scrape interval” đang cấu hình.

Vì vậy thực tế thường chọn cửa sổ đủ chứa **vài mẫu**, không chỉ đúng hai mẫu trên giấy.

### 5.2. Quy tắc khởi đầu với cửa sổ 4× scrape interval

Với scrape ổn định, quy tắc thực dụng ban đầu:

\[
W \geq 4 \times S
\]

trong đó `S` là **scrape interval thật** của target. Đây là **heuristic** để chịu được jitter/missed scrape ở mức thông thường, **không** bảo đảm luôn đủ mẫu nếu exporter down kéo dài hoặc scrape time lệch lớn.

| Scrape interval thật | Cửa sổ rất ngắn dễ lỗi | Cửa sổ thử ban đầu | Cửa sổ dài hơn khi traffic thưa |
| --- | --- | --- | --- |
| 5s | `[5s]` hoặc `[10s]` | `[20s]` | `[1m]` |
| 15s | `[15s]` hoặc `[30s]` | `[1m]` | `[5m]` |
| 30s | `[30s]` hoặc `[1m]` | `[2m]` | `[5m]`–`[10m]` |
| 60s | `[1m]` hoặc `[2m]` | `[4m]` | `[10m]`–`[15m]` |
| 120s | `[2m]` hoặc `[4m]` | `[8m]` | `[15m]`–`[30m]` |

Tùy metric và SLO, một cửa sổ nhỏ hơn hoặc lớn hơn cũng có thể đúng, nhưng phải dựa trên **đủ mẫu, độ nhạy và noise budget**. Không đặt tất cả recording rules `[1m]` chỉ vì dashboards đang hiển thị trong 1 giờ.

### 5.3. Kiểm số mẫu thực có trong cửa sổ

```promql
count_over_time(
  http_requests_total{job="api"}[1m]
)

count_over_time(
  http_requests_total{job="api"}[5m]
)
```

`count_over_time` trả số **samples quan sát được của từng series**, không phải số HTTP requests. Nếu `count_over_time(...[1m]) = 1`, `rate(...[1m])` cho series đó sẽ **không trả sample**. Nếu 5m có 10–20 samples thì estimate thường ổn định hơn, nhưng vẫn cần xét reset/trùng label/scrape failures.

Để tìm series có dưới hai samples nhưng **có ít nhất một sample**:

```promql
count_over_time(
  http_requests_total{job="api"}[2m]
) < 2
```

Câu này **không phát hiện series hoàn toàn không có trong query range**, vì series đó không trả output. Kết hợp expected target inventory/`up`/`absent_over_time` và kiểm dynamic label churn.

### 5.4. Ví dụ scrape 1 phút nhưng Grafana tưởng 15 giây

- Target Prometheus: `scrape_interval=1m`.
- Grafana datasource: `Scrape interval=15s`.
- Panel: `rate(http_requests_total[$__rate_interval])`.
- Panel step: 15s.

Grafana theo công thức sẽ tính:

\[
\max(15s+15s,\;4\times15s)=60s.
\]

Nhưng **cửa sổ thực 60s chỉ bằng scrape interval**, thường có tối đa một sample khi hai endpoints nằm đúng biên và có thể trả No data. Vấn đề không nằm ở `rate` mà ở **cấu hình scrape interval trong Grafana sai**. Sửa thành 60s thì khoảng ít nhất 4 phút theo chính sách Grafana.

Tài liệu [Grafana `$__rate_interval`](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) xác định:
\[
\text{\$__rate_interval} = \max(\text{\$__interval}+S,\;4S).
\]

Ở đây `S` là scrape interval cấu hình trên datasource hoặc Min step per-query; **không** phải thông số tự dò chính xác từ tất cả targets.

### 5.5. `$__rate_interval` chỉ được Grafana thay vào query

Ví dụ trong Grafana:

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Macro `$__rate_interval` là cú pháp **Grafana query layer**. Prometheus server/`promtool test rules` không tự hiểu nó nếu gửi nguyên dạng. Trong recording/alerting rules, dùng **cửa sổ cố định** phù hợp, ví dụ `[5m]`, và bảo đảm mọi instance cùng contract.

### 5.6. `$__interval` khác `$__rate_interval`

`$__interval` chủ yếu được tính theo time range và panel width/Min step; khi zoom sâu có thể nhỏ hơn scrape interval. Nếu dùng:

```promql
rate(http_requests_total[$__interval])
```

query có thể làm mất dữ liệu khi zoom gần. Dùng `$__rate_interval` cho `rate/increase` trên dashboard, sau khi cấu hình S thật. Với recording rules không có Grafana, dùng `[5m]` hoặc cửa sổ thích hợp đã benchmark.

### 5.7. Khi targets có scrape intervals khác nhau

Một datasource Grafana phục vụ job A scrape 15s, job B scrape 60s. Nếu đặt datasource `Scrape interval=15s`:
- Job A có `$__rate_interval` khởi điểm ~60s, thường phù hợp.
- Job B cần tối thiểu ~4m, nên Job B có thể No data/nhọn.

Cách xử lý:
1. Kiểm file `scrape_configs` và job-level overrides theo authority/config thực.
2. Nếu nhiều targets khác S, đặt datasource S phù hợp nhất với nhóm chính hoặc per-query **Min step** cho job chậm.
3. Khi query qua remote backend, xác định có downsampling/retention thay đổi khả năng quan sát không.
4. Xem Grafana Query Inspector để biết biểu thức **sau khi macro được thay** thực sự là `[1m]` hay `[4m]`.

### 5.8. Đừng chữa cửa sổ ngắn bằng cách giảm scrape interval bừa bãi

Từ 60s sang 5s sẽ tăng:
- Số lần scrape, network/CPU exporter và Prometheus ingestion.
- Số raw samples, TSDB/WAL/remote write workload.
- Chi phí trên hàng nghìn targets và cardinality cao.

Trước tiên sửa **query window/datasource configuration**. Chỉ giảm scrape interval khi SLO thực sự cần phân giải tốt hơn, hạ tầng đáp ứng và đã có capacity plan.

## 6. `rate` báo No data: điều tra scrape, staleness và nhãn

### 6.1. Kiểm `up` trước nhưng đừng dừng ở đó

```promql
up{job="api"}

min_over_time(up{job="api"}[15m])

count_over_time(up{job="api"}[5m])
```

- `up=1`: lần scrape target theo job/instance thành công, **không có nghĩa metric cụ thể có dữ liệu đủ cho `rate`**.
- `up=0`: target có nhưng scrape thất bại.
- **Không có series `up`**: target không được discovery hoặc đã stale/không có scrape, không có nghĩa `up=0`.
- `min_over_time(up[15m])` trả 0 nếu có ít nhất một lần thất bại được ghi trong range (khi series có dữ liệu).
- `count_over_time(up[5m])` đếm samples của `up`, **không phải số samples của `http_requests_total`**.

Cũng kiểm raw metric:

```promql
http_requests_total{job="api"}

count_over_time(
  http_requests_total{job="api"}[5m]
)
```

### 6.2. Kiểm scrape duration/timeout

```promql
scrape_duration_seconds{job="api"}

scrape_samples_scraped{job="api"}

scrape_samples_post_metric_relabeling{job="api"}
```

Đây là metrics thường do Prometheus tạo cho scrape targets; sự hiện diện/names cần được xác minh theo version và scrape path. Chúng giúp thấy:
- Scrape request mất thời gian gần timeout.
- Samples scraped giảm đột ngột.
- Một cấu hình `metric_relabel_configs` mới loại phần lớn samples.
- Discovery/target bị đổi endpoint.

Nếu exporter từng phát Counter mà sau relabel series biến mất, tăng cửa sổ `rate` không giải quyết được root cause.

### 6.3. Kiểm tính mới của sample

```promql
time() - timestamp(
  http_requests_total{job="api"}
)

present_over_time(
  http_requests_total{job="api"}[5m]
)

absent_over_time(
  http_requests_total{job="api",instance="api-0:8080"}[10m]
)
```

- `timestamp()` đọc timestamp của sample đang chọn trong instant selector.
- `time() - timestamp(...)` là độ tuổi theo seconds tại query evaluation timestamp, hữu ích để phát hiện dữ liệu cũ.
- `present_over_time` trả 1 khi có mẫu trong range, **không bảo đảm ≥2 mẫu để `rate` chạy**.
- `absent_over_time` tốt cho selector cụ thể; nếu chỉ còn một trong nhiều instances, selector quá rộng không giúp phát hiện instance thiếu.

Lưu ý lookback delta và stale semantics có thể khiến instant vector **không còn output**, nên `time()-timestamp(...)` cũng biến mất khi source stale. Đó là lý do cần expected inventory/`up` độc lập.

### 6.4. Staleness và lookback

Prometheus thường dùng lookback mặc định 5 phút cho **instant selector**, có thể thay bằng `--query.lookback-delta`. Khi series được đánh dấu stale, instant vector sẽ loại nó ở/ sau stale marker; target biến mất/rule không còn xuất metrics có thể tạo staleness. Một số exporters cung cấp timestamps tự chọn có behavior khác.

Điều này **khác** range selector:
- `counter[5m]` trực tiếp chọn samples nằm trong cửa sổ 5m, cần ít nhất hai để `rate` chạy.
- Một instant selector có thể vẫn thấy mẫu vài phút trước khi chưa stale.
- Một `rate()` query có thể biến mất dù instant raw Counter vẫn hiển thị last value (nếu chỉ có một sample mới trong cửa sổ).
- Một series stale không tương đương sample float 0.

Tài liệu: [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).

### 6.5. Một scrape bị miss, một scrape bị stale khác nhau

Fixture:

```text
12:00  counter = 100
12:01  counter = 110
12:02  _ (missing scrape)
12:03  counter = 130
```

Với window `[5m]` tại 12:03, vẫn có ba samples → `rate` tính được và ngoại suy tương ứng. Nếu vì restart/target discovery nó chuyển thành stale marker hoặc labelset đổi, series có thể xuất hiện/mất khác. `_` trong `promtool` chỉ đánh dấu **missing sample tại bước đó**, không đồng nghĩa target đã phát stale marker.

### 6.6. Nhãn thay đổi làm mỗi series “mới”

Một exporter trước deploy:
```text
http_requests_total{job="api",pod="api-0",version="v1"}  10000
```

Sau deploy:
```text
http_requests_total{job="api",pod="api-0",version="v2"}     30
```

Nếu query giữ `version`, mỗi series có thể chỉ có 1 sample trong cửa sổ ngắn → `rate` rỗng. Nếu aggregate bỏ `version` **sau `rate`**, vẫn cần từng series có đủ samples. Nếu data source phải duy trì series identity qua deploy, xem lại labels cố định/động theo instrumentation contract; không hủy identity của các workloads thực khác chỉ để giữ đường graph liên tục.

### 6.7. Không dùng `or vector(0)` để che mất series

```promql
rate(http_requests_total[5m])
or vector(0)
```

`vector(0)` tạo **một unlabeled zero series**, không sinh 0 theo từng `job/instance/service` còn thiếu. Có thể khiến Grafana hiện “healthy 0” khi scrapes thất bại. Chỉ fallback zero khi **data contract** cho phép, có inventory nhãn đầy đủ và alert riêng cho missing data.

## 7. Đỉnh dữ liệu: burst thật, interpolation artifact hay false reset?

### 7.1. Một đỉnh trong `irate` có thể hoàn toàn thật

Giả sử scrape mỗi 15s:

```text
time      counter    tăng từ mẫu trước    tốc độ giữa hai mẫu
12:00:00  1000       -                     -
12:00:15  1000        0                    0/s
12:00:30  1060       60                    4/s
12:00:45  1060        0                    0/s
12:01:00  1060        0                    0/s
```

`irate` tại 12:00:30 tính gần **4 req/s** từ hai samples cuối. `rate(x[1m])` trải các 60 requests ra khoảng gần một phút nên hiển thị **trung bình thấp hơn nhiều** (con số chính xác còn tùy extrapolation và sample placement). Không có mâu thuẫn: hai hàm trả hai câu hỏi.

**Không biết** 60 requests xảy ra trong 1 giây hay rải đều 15 giây vì Prometheus chỉ scrape Counter theo từng 15s.

### 7.2. Scrape jitter có thể làm tốc độ biến động

Ví dụ hai scrapes cuối cách nhau **8 giây** thay vì 15 giây, Counter tăng 24; `irate` ước lượng **3/s**. Khi lần sau khoảng cách 22 giây mà Counter tăng 44, `irate` ước lượng **2/s**. Đây có thể là traffic thay đổi hoặc do event distribution trong khoảng lấy mẫu — không thể suy tất cả từ hai samples.

Kiểm timestamps thật, `scrape_duration_seconds`, exporter latency, missed scrapes và raw increments trước khi gọi graph “ảo”.

### 7.3. Missed scrape tạo răng cưa

Nếu exporter scrape thành công tại t0/t15, fail tại t30, rồi thành công tại t45:
- `irate` tại t45 dùng hai samples gần nhất (t15, t45).
- Nó chia phần tăng qua 30s thay vì 15s.
- Một burst 15s có thể được làm phẳng hoặc chuyển thời điểm.
- `rate[5m]` có thể ổn định hơn nhưng che đỉnh ngắn.

Không cố dời điểm bằng `offset 15s` chỉ để hai graph trông khớp mà không có diễn giải timing.

### 7.4. False reset vì hai writers chung labelset

Điển hình ở cấu hình scrape/relabeling sai:

```text
time      writer/target    Counter dùng nhãn kết quả giống nhau
12:00:00  exporter A       10000
12:00:15  exporter B          30
12:00:30  exporter A       10050
12:00:45  exporter B          80
```

Nếu hệ nhập dữ liệu như **cùng một time series** do nhãn `job,instance,...` bị ép trùng (hoặc backend dedup/source misconfiguration), PromQL thấy:
- 10000 → 30: reset.
- 30 → 10050: tăng 10020.
- 10050 → 80: reset.

Kết quả `rate` có thể cực lớn, dù không phải traffic tăng đột biến. **Sửa identity** của mỗi writer (không dùng relabel khiến hai sources va chạm) và thiết kế HA dedup/partition đúng. Không dùng `clamp_max(rate,100)` để che artifact ở dữ liệu.

### 7.5. Restart thật cũng có thể trùng với burst thật

Một ứng dụng restart sau deployment, load balancer dồn traffic vào ít replicas còn lại; lúc này:
- Counter của Pod restart giảm thật.
- Các Pods sống sót có request rate tăng thật.
- Grafana tổng cluster có thể spike do traffic shift, hay dip do Pod mới chưa có đủ samples cho `rate`.
- Có thể đồng thời có autoscaling, retries do 5xx, client retry storm.

Phải kiểm **per-pod Counters**, restart events, `up` và tổng load balancer/ingress requests. Đừng chọn một nguyên nhân duy nhất chỉ vì trùng thời điểm.

### 7.6. Thang thời gian khác nhau tạo cảm nhận khác nhau

| Phép tính/đồ thị | Tính chất | Có thể làm gì với burst 15s? |
| --- | --- | --- |
| `irate(x[5m])` với step15s | Hai mẫu cuối | Thấy nhọn nếu burst nằm giữa cặp mẫu |
| `rate(x[1m])` | Trung bình 1 phút | Làm phẳng burst |
| `rate(x[5m])` | Trung bình 5 phút | Che phần lớn peak ngắn |
| `increase(x[5m])` | Số tăng ước lượng/5 phút | Cho biết lượng, không thời điểm chính xác |
| `max_over_time((rate(x[1m]))[1h:15s])` | Max của estimates theo subquery | Chỉ max của các bước được evaluate |
| Dashboard zoom 24h với step5m | Few evaluation points | Có thể không hiện một spike vài giây |

**Không có phép nội suy PromQL nào tái tạo được peak 1s thật từ raw Counter scrape mỗi 60s** nếu burst xảy ra và kết thúc giữa hai scrapes.

### 7.7. Đỉnh có thể đến từ query sai chứ không phải dữ liệu

Những anti-pattern:
- `rate(sum(counter)[5m:])`: aggregation trước rồi mới tính reset, làm sai khi một Pod restart.
- `sum(irate(...))` dùng cho page alerts không có `for`/noise budget.
- Ghép raw Counter từ hai versions/HA sources với label collision.
- Dùng `delta(counter[5m])` rồi thấy spikes âm/khó hiểu.
- Dùng `max_over_time(raw_counter[1h])` làm peak QPS.
- Dùng `rate(counter[30s])` khi scrape60s.
- Tính error ratio bằng `sum(rate(errors))/avg(rate(total))` mà không có cùng population.

Sửa query/data model trước rồi mới tăng resources hoặc điều chỉnh alert thresholds.

## 8. Chẩn đoán nhanh với PromQL: bộ truy vấn 12 câu

### 8.1. Xem raw Counter hiện tại

```promql
http_requests_total{job="api"}
```

Chọn cụ thể `cluster/namespace/instance`. Một tổng Counter 1.5 triệu không nói server hiện đang xử lý bao nhiêu requests/second.

### 8.2. Kiểm số mẫu ở hai cửa sổ

```promql
count_over_time(http_requests_total{job="api"}[1m])

count_over_time(http_requests_total{job="api"}[5m])
```

So output với scrape interval thật; mất series hoàn toàn cần `up`/inventory, không chỉ `count_over_time`.

### 8.3. Kiểm resets từng instance

```promql
resets(http_requests_total{job="api"}[1h])

sum by (job, instance) (
  resets(http_requests_total{job="api"}[1h])
)
```

Nếu metric có nhiều `method/status` per instance, aggregation sẽ **cộng reset count của từng series**, không phải số lần process restart. Một restart có thể khiến hàng trăm Counters reset, nên `sum(resets(...))=100` **không có nghĩa 100 lần Pod restart**.

### 8.4. So tốc độ trung bình 5m và 1m

```promql
rate(http_requests_total{job="api"}[5m])

rate(http_requests_total{job="api"}[1m])
```

Nếu scrape1m, `[1m]` rất dễ No data; không lấy chênh lệch của hai expressions làm số đo error.

### 8.5. So rate với irate

```promql
irate(http_requests_total{job="api"}[5m])

rate(http_requests_total{job="api"}[5m])
```

Nhấn mạnh `irate[5m]` dùng **hai samples cuối**, còn `rate[5m]` dùng các samples trong cửa sổ.

### 8.6. Kiểm total đúng thứ tự aggregation

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Không đổi thành `rate(sum by(cluster,service)(http_requests_total)[5m:])`.

### 8.7. Kiểm số samples bị scrape

```promql
up{job="api"}

scrape_duration_seconds{job="api"}

scrape_samples_scraped{job="api"}
```

Một target `up=1` nhưng `scrape_samples_scraped=1` có thể không có Counter cần xem.

### 8.8. Kiểm process restart bằng gauge khởi động

```promql
process_start_time_seconds{job="api"}

changes(process_start_time_seconds{job="api"}[1h])

time() - process_start_time_seconds{job="api"}
```

`process_start_time_seconds` là gauge Unix timestamp do client libraries/exporters thường cung cấp; không phải mọi target đều expose. `changes` đếm lần đổi **giá trị gauge trong series** khi có dữ liệu, không đảm bảo đếm mọi lần container restart (label churn/new series, missed scrapes). `time()-start_time` cho uptime ước lượng của process, không phải Pod age.

### 8.9. Kiểm sample freshness và missing coverage

```promql
time() - timestamp(http_requests_total{job="api"})

present_over_time(http_requests_total{job="api"}[5m])
```

### 8.10. Kiểm raw Counter theo từng label group

```promql
count by (cluster, service, job, instance, pod) (
  http_requests_total{job="api"}
)
```

Nhìn sự bùng nổ series, label identity và việc nhiều HTTP methods/status là điều bình thường; đừng coi count >1 trên instance là duplicate nếu Counter có nhiều legitimate label combinations.

### 8.11. Kiểm ingested series/cardinality

```promql
prometheus_tsdb_head_series
```

Đây là self-metric của **Prometheus Server**, không phải Counter app. Một cú đổi label động, cardinality tăng mạnh, metric churn có thể làm query chậm/no-data; nhưng nó không tự chứng minh Counter reset.

### 8.12. Kiểm synthetic metric độc lập

Nếu có ingress/load balancer Counter `ingress_requests_total` hoặc source logs phù hợp:

```promql
sum by (service) (
  rate(ingress_requests_total[5m])
)
```

So xu hướng với application `http_requests_total`. Hai counters có thể đo **khác boundary** (retries, internal calls, healthchecks, downstream fanout), nên không kỳ vọng values bằng tuyệt đối; đối chiếu contract trước khi kết luận một bên sai.

## 9. Vì sao phải `rate` theo từng series rồi mới tổng hợp?

### 9.1. Quy tắc quan trọng nhất

Với nhiều target/instance, dùng:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Không** tính tốc độ của tổng raw Counter bằng subquery:

```promql
# Không dùng làm tổng request rate đáng tin khi instances có resets riêng
rate(
  (
    sum by (cluster, service) (
      http_requests_total{job="api"}
    )
  )[5m:15s]
)
```

Lý do: `rate` điều chỉnh resets ở **từng time series**; nếu đã cộng raw Counters, thông tin instance nào reset bị mất. Đây là khuyến nghị trực tiếp trong tài liệu [PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).

### 9.2. Ví dụ số: một Pod reset, Pod còn lại tăng đều

Hai series cùng service checkout:

| Timestamp | Pod A Counter | Pod B Counter | Tổng raw Counter |
| --- | ---: | ---: | ---: |
| T0 | 100 | 1000 | 1100 |
| T1 | 120 | 1020 | 1140 |
| T2 | 5 (reset) | 1040 | 1045 |
| T3 | 25 | 1060 | 1085 |

Đối với A, có đoạn 120 → 5 là reset; B tăng đều 20 mỗi bước. `rate(A)` và `rate(B)` biết rõ nguồn reset và còn giữ được ý nghĩa của hai counters.

Nếu tính `rate(sum(A+B))` thì tổng raw 1140 → 1045 giảm 95: Prometheus có thể coi **toàn bộ tổng service vừa reset**, tạo ước lượng tăng sai. Tổng raw không phải Counter chuẩn khi các thành phần có thể restart độc lập.

Vì vậy:
- **Đúng:** `sum(rate(A)) + sum(rate(B))` tương ứng tập series đúng.
- **Sai:** `rate(sum(A+B))`.
- Đối với HA replicas đo **cùng traffic**, lại cần **dedup** trước aggregation theo kiến trúc; phép `sum(rate(...))` đúng thứ tự nhưng vẫn có thể **đếm đôi logical traffic** nếu duplicate inputs.

### 9.3. Lỗi còn xuất hiện khi dùng `increase` hoặc `irate`

```promql
sum by (cluster, service) (
  increase(http_requests_total[5m])
)

sum by (cluster, service) (
  irate(http_requests_total[5m])
)
```

Cả hai đều phải được **tính theo từng Counter trước** khi aggregate. Với `increase`, số tăng ước lượng của từng series có thể được cộng khi các series đo các phần traffic độc lập. Với `irate`, tổng vẫn rất nhạy noise và không lý tưởng cho page alerts.

### 9.4. Aggregation có thể che target thiếu

Giả sử service có 3 Pods, Pod C `UP=0` và không còn sample:
- `sum(rate(...))` chỉ cộng những series còn có `rate` output.
- Nó **không tự đưa Pod C = 0** hoặc báo lỗi.
- Tổng QPS giảm có thể là traffic thực được chuyển đi, hoặc thiếu một nguồn đo lường.

Đối chiếu expected Pod count, `up` và target discovery. Một tổng rate mượt không chứng minh đầy đủ các nguồn.

### 9.5. Định danh cluster/tenant/region phải giữ trong key

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Không dùng `sum without(instance,pod)(...)` rồi mặc định các labels khác đã đầy đủ nếu nguồn thiếu `cluster`/`tenant`. Mục đích:
- Không cộng requests của hai clusters nếu báo cáo chỉ một cluster.
- Không ghép error numerator của production với denominator staging.
- Không che một region mất scrape bằng tổng toàn fleet.

Labels cần phản ánh failure domain và business identity; high-cardinality nhãn động như `request_id` không nên được instrument trên mỗi request.

### 9.6. HA dedup và lỗi “hai nguồn cùng logic”

Hai Prometheus replicas cùng scrape exporter có thể remote-write hai copies của cùng series vào backend; nếu query backend không dedup hợp lệ, `sum(rate(http_requests_total[5m]))` có thể nhân đôi QPS. Đừng “sửa” bằng:
- `rate(sum(counter))`.
- `avg(rate(counter))` khi các series là traffic partitions thật.
- Cắt một nguồn tùy tiện nếu cần khả năng chịu lỗi.
- Bỏ nhãn `cluster` rồi coi series chung.

Cần xác định **HA replica labels**, query backend/dedup policy, scrape/shard architecture, và chỉ aggregate sau khi hiểu uniqueness. Có thể so một instance canonical với hai replicas trong cùng timestamp. Đây là lỗi identity/architecture, không phải lỗi thuật toán reset của `rate`.

## 10. Histogram: reset ở các buckets và đỉnh latency dễ gây hiểu nhầm

### 10.1. Classic histogram có nhiều Counters

Một classic histogram như:

```text
http_request_duration_seconds_bucket{le="0.1",service="checkout"} 1000
http_request_duration_seconds_bucket{le="0.5",service="checkout"} 1600
http_request_duration_seconds_bucket{le="1",service="checkout"}   1750
http_request_duration_seconds_bucket{le="+Inf",service="checkout"} 1800
http_request_duration_seconds_count{service="checkout"} 1800
http_request_duration_seconds_sum{service="checkout"} 490
```

Các `_bucket` và `_count` là **Counter-like**; `_sum` cũng tăng nếu duration observations không âm. Trong histogram `_bucket` values là **cumulative counts theo `le`**, không phải số requests riêng trong mỗi bucket. Khi process restart, tất cả các series Counter thành phần có thể reset.

### 10.2. Tính p95 đúng với classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, cluster, service) (
    rate(
      http_request_duration_seconds_bucket{
        job="api"
      }[5m]
    )
  )
)
```

Ý nghĩa:
1. `rate(..._bucket[5m])` trên **từng series nguồn** để nhận diện resets.
2. `sum by(le,cluster,service)` để cộng đúng các instances **không trùng traffic**.
3. `histogram_quantile(0.95, ...)` ước lượng p95 từ các bucket rates.

Đây là **ước lượng nội suy theo bucket boundaries**, không phải percentile chính xác từ raw request traces. Với ít requests hoặc buckets quá rộng, p95/p99 có thể nhảy bậc. Không gọi mọi “latency spike” là lỗi Counter reset khi throughput thấp.

### 10.3. Tính mean duration từ sum/count

```promql
sum by (cluster, service) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (cluster, service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

Nếu denominator không có series hoặc bằng 0, expression có thể rỗng/NaN/+Inf. Cần kiểm traffic và data presence trước khi vẽ mean latency. Dùng `rate` trên `_sum` chỉ khi sum observations monotonic (duration không âm). Nếu instrumentation ghi negative observations, `_sum` của classic histogram/summary có thể giảm **không do reset**, gây sai `rate`. Tài liệu: [Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

### 10.4. Dấu hiệu bucket reset không đồng đều

Khi thấy p99 tăng bất thường:
- So `resets(http_request_duration_seconds_bucket[1h])` theo `le,instance`.
- So `rate(http_request_duration_seconds_count[5m])` để biết **số observations**.
- So `up` và target restarts.
- Kiểm `le` cardinality và bucket config có thay đổi sau deploy không.
- Kiểm lỗi `NaN`/missing histogram buckets, duplicated scrape sources.
- So traces/exemplars khi instrumentation có và cùng thời gian.

Không cộng p99 của các instances: `avg(p99_instance)` **không** cho p99 toàn service. Aggregate bucket rates trước khi quantile.

### 10.5. Native histogram là một histogram sample, không phải `_bucket` series

Với native histograms (Prometheus/backend có hỗ trợ) ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Điểm cần biết:
- `rate` được áp lên **native histogram Counter samples** theo từng series; histogram components được xử lý cùng một sample object.
- `resets` native histogram có logic reset phức tạp: bucket counts, zero bucket, schema/resolution compatibility v.v.
- Một range chứa **trộn float samples và native histogram samples** có thể bị loại khỏi `rate` output, với warning annotation theo version.
- `histogram_quantile` với native histograms không dùng nhãn `le` như classic `_bucket`.
- Không đoán dữ liệu là classic hay native chỉ từ tên “duration_seconds”; kiểm metric exposition/metadata và response type.

### 10.6. Low-QPS và tail percentile

Một service chỉ có **6 requests trong 5 phút**:
- `rate(_count[5m])` ≈ 0.02 requests/s, giả định không missed scrapes và extrapolation nhỏ.
- p99 được ước lượng dựa trên vài observations và bucket boundaries; một request chậm có thể làm p99 thay đổi rất mạnh.
- Bộ lọc `rate(...[1m])` có thể hoàn toàn mất sample khi scrape thưa.
- Tail percentile chỉ có ý nghĩa thống kê khi traffic/observation count đủ.

Trong incident, vẽ **request count/QPS cùng p95/p99**, kiểm boundaries và window, không chỉ screenshot p99 spike để kết luận 99% requests bị chậm.

## 11. Tỷ lệ lỗi: sai mẫu số cũng tạo đỉnh

### 11.1. Ratio là phép chia hai tốc độ có cùng population

Ví dụ metric `http_requests_total` có nhãn `code`:

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      job="api",
      code=~"5.."
    }[5m]
  )
)
/
sum by (cluster, service) (
  rate(
    http_requests_total{
      job="api"
    }[5m]
  )
)
```

Khi metric có nhãn `status` thay vì `code`, sửa selector theo schema thật. Hai phía phải dùng:
- Cùng counter family/measurement boundary.
- Cùng `[5m]`/timestamp.
- Cùng cluster, service, scrape coverage.
- Mẫu số gồm **tất cả requests**, tử số chỉ 5xx hoặc lỗi đúng định nghĩa.
- Dedup HA phù hợp; tránh dùng mẫu số rate trung bình/instance mà tử số rate tổng.

### 11.2. Tử số mất series không đồng nghĩa không có lỗi

Một exporter chỉ tạo series `code="500"` **sau lần đầu có lỗi**. Trước đó không có Counter error-code series. Phép chia có thể cho **empty** chứ không tự 0%; cần data contract:
- Có thể preinitialize labeled Counter series cho status groups biết trước.
- Hoặc fallback zero dựa trên **mẫu số tồn tại và instrumentation khỏe**.
- Nếu exporter/target down, **không được** zero-fill như “error rate = 0”.

Ví dụ fallback theo key chỉ khi được thiết kế:

```promql
(
  sum by (cluster, service) (
    rate(http_requests_total{job="api",code=~"5.."}[5m])
  )
  or on (cluster, service)
  (
    0 *
    sum by (cluster, service) (
      rate(http_requests_total{job="api"}[5m])
    )
  )
)
/
(
  sum by (cluster, service) (
    rate(http_requests_total{job="api"}[5m])
  ) > 0
)
```

`>0` (không `bool`) là **filter giữ nguyên giá trị mẫu số**, loại denominator ≤0. Khi numerator thiếu nhưng denominator có, `0 * denom` sinh zero có cùng key; còn khi cả hai bên thiếu, query vẫn **không tạo series giả**.

### 11.3. Khi traffic gần 0, tỷ lệ lỗi có thể nhảy cực mạnh

Trong 5 phút:
- Tổng 2 requests, có 1 lỗi → tỷ lệ **50%**.
- Tổng 10.000 requests, có 1 lỗi → **0.01%**.
- Cùng “1 lỗi” nhưng ý nghĩa vận hành rất khác.

Vì vậy alert error-rate thường cần **ngưỡng tối thiểu traffic hoặc số lỗi**, không chỉ so percentage. Đừng đặt `for` dài và làm mất incident có throughput lớn; chọn phù hợp SLO và burn-rate patterns.

### 11.4. So sánh với absolute error rate

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
)

sum by (cluster, service) (
  increase(http_requests_total{job="api",code=~"5.."}[5m])
)
```

Một spike ratio có thể là **mẫu số giảm** chứ tử số không tăng. Cần vẽ cả:
- Errors/s.
- All requests/s.
- Error ratio.
- Raw sample coverage/`up`.

Một đồ thị ratio đơn lẻ không trả lời được “dịch vụ lỗi nhiều hơn hay lượng traffic tụt?”.

### 11.5. Không lấy trung bình ratios per Pod để tính cluster ratio

Sai:

```promql
avg by (cluster, service) (
  rate(errors_total[5m])
  /
  rate(requests_total[5m])
)
```

Giả sử Pod A 1/2 lỗi (50%), Pod B 1/998 lỗi (~0.1%). Average hai Pod ratios ~25% là sai nếu muốn **request-weighted service error ratio**. Đúng là tổng errors / tổng requests: 2/1000 = **0.2%**. Cộng tử và mẫu riêng sau khi rate từng series. Nếu labels của errors/requests không match, `on/ignoring` cần matching theo semantics; không làm phép chia per Pod thiếu RHS rồi avg.

## 12. Grafana: zoom, step, resolution và giới hạn “thấy peak”

### 12.1. Một panel là tập phép đánh giá ở những timestamps

Khi Grafana gửi `/api/v1/query_range` với:
- Start 10:00.
- End 11:00.
- `step=60s`.
- Query `rate(http_requests_total[5m])`.

Prometheus đánh giá `rate(...[5m])` ở 61 timestamps cách nhau 60s (biên tùy request alignment) và trả **các estimates**. Nếu cùng query nhưng `step=10s`, số points nhiều hơn; cửa sổ vẫn 5m nhưng các ước lượng bị trượt 10s.

**Giảm step chỉ tăng số lần query evaluate, không tăng số raw scrape samples đã lưu.** Với step nhỏ có thể tạo nhiều points gần như giống nhau nhưng tăng CPU/query cost.

### 12.2. Vì sao zoom-out làm mất spike?

Một burst dài 20s xuất hiện trong raw Counter scrape 15s. Nếu dashboard 24 giờ dùng query step 5m, một vài evaluation points có thể:
- Trải burst qua cửa sổ `rate[5m]` thành đỉnh thấp hơn.
- Bỏ điểm `irate` đạt cực đại nếu thời điểm đó không trùng evaluation timestamps.
- Khi backend dùng downsampling, dữ liệu thô có thể không được trả ở độ phân giải mong muốn.

Muốn điều tra, zoom vào 10–20 phút quanh incident và so **raw Counter**, `rate[1m]`, `rate[5m]`, `irate[5m]` với step phù hợp. Không tự giả “spike chắc chắn không thật” vì mất khi zoom-out.

### 12.3. Check Query Inspector, không chỉ panel editor

Trong Grafana:
1. Mở panel > Inspect > Query (tên UI thay đổi theo version).
2. Xem **expression sau macro expansion** (`$__rate_interval` thành thời lượng bao nhiêu?).
3. Ghi `step`, time range, datasource, maxDataPoints/Min step, HTTP response.
4. So với Prometheus API query_range trên cùng datasource và timestamps.
5. Kiểm datasource có remote read/downsampling/HA dedup hay chỉ local Prometheus.
6. Thử một panel mới giữ nguyên query mà thay `[1m]`/`[5m]`, không chỉnh tất cả panels production trước khi biết nguyên nhân.

Tài liệu [Grafana Prometheus datasource troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/) có hướng dẫn cụ thể về `$__rate_interval` và scrape-interval mismatch.

### 12.4. Grafana Stat/Reduce có thể làm đỉnh nhìn khác

Panel hiển thị:
- **Last**: điểm rate cuối.
- **Max**: max trong các điểm query đã trả.
- **Mean**: average của các điểm query, không nhất thiết time-weighted theo raw events.
- **Total**: cộng các rate points **không phải số requests** trừ khi thực hiện tích phân đúng theo step/units.

Nếu người dùng hỏi “bao nhiêu requests trong một giờ”, không lấy `sum_over_time(rate[1h])` rồi gọi luôn là requests. Dùng `increase(counter[1h])` cho count estimate hoặc toán phù hợp với sampled rates/resolution đã định nghĩa.

### 12.5. Remote backend và downsampling không tự đồng nghĩa Prometheus lỗi

Với Thanos/Mimir/Cortex/remote-read store:
- Có thể có query frontend, caching, compaction, downsampled blocks, HA dedup.
- Query result/step/retention có thể khác local Prometheus cùng expression.
- Một cluster có hai remote-writers có thể tạo duplicate logical series nếu backend dedup cấu hình sai.
- Một spike chỉ xuất hiện ở long-term store cần đối chiếu raw local samples/ingest paths và read consistency.

Không chỉnh `--query.lookback-delta` hoặc scrape interval local chỉ vì một datasource backend khác downsample ở zoom-out. Tìm **query owner và data source** trước.

### 12.6. Khi nào cần độ phân giải cao hơn?

Nếu SLO yêu cầu phát hiện **đỉnh 1s** nhưng scrape Counter mỗi 1 phút:
- Không có đủ raw information để biết peak 1s thực.
- Tăng scrape frequency/thiết kế event histogram hoặc tracing/sampling có chi phí.
- Có thể instrument một **Gauge đo peak/rolling rate trong ứng dụng** với semantics rõ ràng, nhưng phải có logic xử lý đáng tin và nhãn/cardinality phù hợp.
- Có thể dùng logs, spans hoặc per-request audit events khi cần điều tra peak chính xác hơn.

Đừng nói “PromQL tính sai” khi dữ liệu cần có **chưa bao giờ được thu thập**.

## 13. Recording rules và alerting rules: không khuếch đại reset hoặc bỏ sót missing data

### 13.1. Dùng cửa sổ cố định cho rules

Trong `prometheus.yml`, `evaluation_interval` quyết định lịch đánh giá groups (trừ override). Rule expression không được dùng trực tiếp macro `$__rate_interval` của Grafana; chọn `[5m]` hoặc cửa sổ cố định theo `scrape_interval` và SLO.

Ví dụ một rule file:

```yaml
groups:
  - name: api-request-rate
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{
                job="api"
              }[5m]
            )
          )
      - record: service:http_errors:rate5m
        expr: |
          sum by (cluster, service) (
            rate(
              http_requests_total{
                job="api",
                code=~"5.."
              }[5m]
            )
          )
```

Nhãn `cluster`/`service` là ví dụ; nếu labels thực khác, sửa theo data contract, không làm biến mất failure domain. Đặt tên recording rules theo quy ước của đội, tránh overwrite với metric thật; ở đây `service:http_requests:rate5m` là metric **do rule tạo**, không tự xuất hiện trước khi deploy.

### 13.2. Alert phát hiện reset trong một Counter family

```yaml
groups:
  - name: api-counter-quality
    interval: 1m
    rules:
      - alert: APIObservedCounterReset
        expr: |
          max by (job, instance) (
            resets(http_requests_total{job="api"}[30m])
          ) > 0
        for: 2m
        labels:
          severity: info
          team: observability
        annotations:
          summary: "Counter có lần giảm quan sát được: {{ $labels.instance }}"
          description: >-
            Đây là số liệu phát hiện reset trên ít nhất một
            Counter series; KHÔNG là tổng Pod restarts.
            Kiểm tra process_start_time_seconds, kube restarts,
            relabeling và writer collisions.
```

**Đây là cảnh báo minh họa, không page mặc định.** Process deploy/rolling restarts có thể reset Counter bình thường; nếu `max(resets(...))` firing liên tục nên đối chiếu deployment timeline. `max by` ở đây lấy max resets trong Counter family, tránh cộng nhiều status/method series thành “số lần restart”.

### 13.3. Alert “có target nhưng không đủ Counter samples”

Giả định `http_requests_total` là Counter **phải xuất hiện sẵn** cho mỗi target (không chỉ phát sau request đầu tiên):

```yaml
groups:
  - name: api-counter-coverage
    interval: 1m
    rules:
      - alert: APICounterRateMissingWhileTargetUp
        expr: |
          (
            up{job="api"} == 1
          )
          unless on (job, instance)
          rate(http_requests_total{job="api"}[5m])
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Target UP nhưng Counter rate thiếu: {{ $labels.instance }}"
          description: >-
            Kiểm exporter metric family, relabeling,
            thời gian scrape, staleness, label churn và 0-1 sample.
```

**Giới hạn:** Nếu một target có nhiều Counter families/status labels và ít nhất một series `rate` tồn tại, `unless` xem target đó là “có rate”; đây là **coverage tối thiểu**, không chứng minh mọi labels có mặt. Nếu target hoàn toàn biến mất (không có `up`), alert này **không firing**; cần expected target inventory alert riêng.

### 13.4. Cảnh báo rate tăng nhanh nhưng phải đủ samples

```yaml
groups:
  - name: api-traffic-anomaly
    interval: 1m
    rules:
      - alert: APIRequestRateSuddenIncrease
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[2m])
            )
          )
          >
          3 * sum by (cluster, service) (
            rate(http_requests_total{job="api"}[15m])
          )
          and on (cluster, service)
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[15m])
            ) > 10
          )
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Request rate có thể tăng bất thường"
          description: >-
            So baseline 15m với cửa sổ 2m và traffic floor.
            Kiểm restarts, scrape data và rate per instance
            trước khi kết luận có burst thật.
```

**Lưu ý:** Ngưỡng **3×**, **10 req/s**, `for:5m` chỉ minh họa, có thể không phù hợp dịch vụ thưa traffic hoặc batch jobs. Đối với rules production, dùng `promtool check rules` và unit tests với sample labels thực, không copy trực tiếp từ bài học khi chưa xác minh.

### 13.5. Alert phải có đường bảo vệ “No data”

Một Counter mất từ tất cả targets không tạo `rate`; nhiều alert `rate > threshold` chỉ **biến mất** chứ không firing. Bộ alert production nên tách:
1. **Inventory/availability:** target được kỳ vọng có còn không; `up`.
2. **Sample coverage:** Counter có đủ số samples cho `rate` không.
3. **Data integrity:** resets bất thường, duplicates hoặc labels sai.
4. **Business SLI:** QPS, error ratio, latency SLO.
5. **Rule health:** `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total`.

Với hệ quan trọng, Prometheus độc lập hoặc HA pair cần giám sát các nguồn này; nếu Prometheus tự chết, rules nội bộ có thể không evaluate.

### 13.6. Cẩn trọng với `for` khi dùng `irate`

Một alert:

```promql
irate(http_requests_total[5m]) > 100
```

có thể đúng tại một evaluation, sai lần sau do hai samples cuối mới, làm `for:5m` liên tục reset trạng thái pending. Nếu cần alert theo sustained throughput, dùng `rate[5m]` hoặc cửa sổ phù hợp; nếu muốn burst detection, chọn detector riêng với traffic counts/short window và noise budget.

### 13.7. Syntax pass chưa bảo đảm correct

Các checks:

```bash
promtool check rules api-counter.rules.yml
promtool test rules api-counter.test.yml
```

Không tự coi các file tên trên đã tồn tại; người học cần tạo từ ví dụ đã chỉnh phù hợp. `promtool check rules` chỉ kiểm cú pháp/structure, không chứng minh business semantics, duplicate samples, missing targets, hay restart behavior.

## 14. Thiết kế unit tests: steady, reset, thiếu sample và cửa sổ quá ngắn

### 14.1. Test bằng `promtool` trước khi chỉnh production

Tài liệu chính thức hỗ trợ `promtool test rules` với:
- `rule_files`: rule YAML được nạp.
- `evaluation_interval`: thời gian evaluate rules.
- `tests[]`: một hoặc nhiều nhóm fixture độc lập.
- `input_series[].series`: tên metric/nhãn.
- `input_series[].values`: samples theo `interval`, có `_` là missing và `stale` là stale marker.
- `promql_expr_test[].expr`, `eval_time`, `exp_samples`: kiểm output samples, nhãn và giá trị.
- `alert_rule_test`: kiểm trạng thái alert output theo schema.

Chỉ dùng **positive tests có deterministic expected values** trong suite xanh; negative behavior (No data/không đủ mẫu) kiểm qua `exp_samples: []`. Không tự bịa field `exp_error` để mong lỗi PromQL được tính như PASS.

### 14.2. Tách rules test khỏi production rules

Ví dụ file `rate.rules.yml`:

```yaml
groups:
  - name: rate-fixtures
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

File này minh họa **cách viết recording rule test**, không phải file người tạo bài đã ghi ngoài filesystem. Với production, giữ labels `cluster/service/instance` theo contract thay vì chỉ `job`.

### 14.3. Bộ `rate.test.yml` với ba cases

```yaml
rule_files:
  - rate.rules.yml
evaluation_interval: 1m
tests:
  - name: steady-two-independent-instances
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a"}'
        values: '0+60x10'
      - series: 'http_requests_total{job="api",instance="b"}'
        values: '100+120x10'
    promql_expr_test:
      - expr: 'job:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 3
      - expr: 'increase(http_requests_total{instance="a"}[5m])'
        eval_time: 10m
        exp_samples:
          - labels: '{job="api",instance="a"}'
            value: 300

  - name: observed-reset-not-a-process-restart-counter
    interval: 1m
    input_series:
      - series: 'ops_total{job="api",instance="restart"}'
        values: '10 20 30 40 5 15 25'
    promql_expr_test:
      - expr: 'sum(resets(ops_total[6m]))'
        eval_time: 6m
        exp_samples:
          - labels: '{}'
            value: 1
      - expr: 'sum(rate(ops_total[6m]) >= bool 0)'
        eval_time: 6m
        exp_samples:
          - labels: '{}'
            value: 1

  - name: one-sample-is-not-a-rate
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="gap"}'
        values: '0 10 _ 30 _ _ 60'
    promql_expr_test:
      - expr: 'rate(http_requests_total{instance="gap"}[1m])'
        eval_time: 3m
        exp_samples: []
      - expr: 'sum(count_over_time(http_requests_total{instance="gap"}[1m]))'
        eval_time: 3m
        exp_samples:
          - labels: '{}'
            value: 1
```

**Ý nghĩa:**
- Test đầu tại 10 phút: Counter a tăng đều 60/phút (1/s), b tăng 120/phút (2/s), tổng bằng 3/s. `increase(a[5m])` gần/đúng 300 với fixture đều và extrapolation ổn định; PromQL engine thật là nguồn chốt.
- Test reset: `ops_total` có một lần giảm giữa t3 và t4; `resets=1`. Phép so sánh `rate>=bool 0` khẳng định estimate không âm; không cố assert một giá trị số học phức tạp của reset extrapolation.
- Test thiếu sample: ở t=3m, `[1m]` chứa đúng sample t=3m (sample t=2m thiếu; điểm t=2m nếu có cũng nằm ở biên trái), nên `rate` trả empty còn `count_over_time=1`.

**Tất cả là expected outcomes để học viên chạy với Prometheus/promtool version phù hợp**; ở đây không thực hiện lệnh hay xác nhận test đã PASS. Bất kỳ floating-point tolerance khác biệt cần được xem cùng version, không đổi expected tùy tiện để che metric behavior.

### 14.4. Chạy test (nếu được phép)

```bash
promtool --version
promtool check rules rate.rules.yml
promtool test rules rate.test.yml
```

Đặt hai file cùng thư mục hoặc sửa `rule_files` path. `promtool test rules` không cần server production và không nạp fixture vào Prometheus đang chạy.

### 14.5. Test missing scrape khác stale marker

```yaml
- name: gap-versus-stale
  interval: 1m
  input_series:
    - series: 'counter_total{instance="a"}'
      values: '1 2 _ 4 stale _ 7'
  promql_expr_test:
    - expr: 'sum(count_over_time(counter_total[2m]))'
      eval_time: 3m
      exp_samples:
        - labels: '{}'
          value: 1
```

Đây là **fragment một case** minh họa, không phải test file độc lập. Tại eval3m, `[2m]` gồm khoảng (1m,3m], sample ở t1 (2) bị loại đúng biên trái, sample t2 missing, sample t3=4: **count=1**. Tại t4 có stale marker, instant-selector có thể biến mất; nhưng range selector xét các samples trong cửa sổ theo semantics riêng. Không sửa assertion theo cảm giác; xem chính xác timestamps và Prometheus range rules.

### 14.6. Trường hợp reset không quan sát được

Nếu dữ liệu có `100 → 120` giữa hai scrapes, process thực đã restart nhưng Counter sau restart đã lên `120` trước lần scrape mới:
- `resets(counter[...])` không thấy lần giảm nào.
- `process_start_time_seconds` có thể cho dấu hiệu restart nếu được scrape sau restart và không thay nhãn.
- Event logs/Kubelet status giúp xác nhận.
- **Không thể tạo test chỉ từ hai raw Counter samples để phục hồi một reset chưa từng được ghi nhận**.

Đây là giới hạn của mô hình sampling, cần ghi trong acceptance criteria.

### 14.7. Test behavior khi một HA replica chết

Bộ test bổ sung nên có:
- Hai writers đo cùng logical source vs hai independent shards.
- Một writer mất samples rồi xuất trở lại.
- `sum(rate(...))` trước/sau HA dedup đúng policy.
- Cùng labels trên hai nguồn (xung đột) vs labels độc lập.
- Một service có target UP nhưng Counter không present, cảnh báo coverage.

Không coi một test QPS tổng đúng ở steady state là chứng minh đã chống double counting lúc failover.

## 15. Case studies: từ đường biểu đồ khó hiểu đến nguyên nhân có bằng chứng

### 15.1. Case A — Grafana zoom gần thì QPS biến mất

**Bối cảnh giả định:**
- Prometheus scrape exporter `job=api` mỗi 60s.
- Grafana datasource còn để Scrape interval 15s.
- Panel dùng `rate(http_requests_total[$__rate_interval])`.
- Khi zoom 15 phút, `$__interval` nhỏ, macro expand thành khoảng 60s.

**Triệu chứng:** Panel chuyển sang No data, nhưng raw `http_requests_total` và `up=1` vẫn có.

**Bằng chứng cần thu:**
1. Query Inspector cho thấy `rate(...[1m])`.
2. `count_over_time(http_requests_total[1m])` phần lớn =1 hoặc không có series.
3. `count_over_time(http_requests_total[4m])` có 3–4 samples khi scrape đều.
4. `rate(...[4m])` xuất hiện trở lại; `resets(...[1h])` có thể =0.

**Kết luận:** Không đủ samples trong cửa sổ, **không phải traffic=0**. Sửa Grafana datasource scrape interval thành 60s hoặc per-query Min step phù hợp. Không giảm Prometheus scrape interval xuống 5s chỉ để panel có dữ liệu khi chưa có resource plan.

### 15.2. Case B — Sau restart, “tổng request rate” nhảy gấp 100 lần

**Bối cảnh:** Pod A có Counter lớn và restart; Pod B hoạt động bình thường. Recording rule đang dùng `rate((sum by(service)(http_requests_total))[5m:])`.

**Triệu chứng:** Graph QPS tổng tăng đột biến ngay sau deploy. Raw Counter Pod A giảm, Pod B tăng đều.

**Chẩn đoán:**
- `resets(http_requests_total[30m])` cho Pod A thấy giảm được quan sát.
- `sum(raw Counter)` cũng giảm dù service tổng không nên là một Counter duy nhất.
- `rate(sum(raw))` coi tổng là một Counter bị reset, gây tốc độ ước lượng không đúng.
- `sum(rate(http_requests_total[5m]))` xử lý reset theo từng Pod.

**Sửa:** Đổi recording rule sang `sum by(service)(rate(http_requests_total[5m]))` với per-target labels bảo tồn trước aggregation. Test cùng fixture restart và đảm bảo không cộng HA duplicates. Không xóa WAL/TSDB hay `clamp_max` để che sai số.

### 15.3. Case C — Một `irate` spike là burst thật

**Bối cảnh:** Một batch producer đẩy 900 requests vào service trong 15 giây, đúng giữa hai scrapes. Không có restart, `up=1`.

**Biểu hiện:**
- Counter tăng 900 trong một khoảng 15s.
- `irate` dựa hai mẫu đó ≈ **60 req/s**.
- `rate[5m]` trung bình chậm hơn nhiều (mức trung bình khoảng 900/300 ≈ **3 req/s**, trước các điều chỉnh ngoại suy/range position).
- Một panel 24h step5m có thể không thể hiện một đỉnh nhọn giống panel 15 phút.

**Chẩn đoán:** So raw sample delta/timestamps, logs/ingress, job schedule, queue length và error ratios. Nếu cùng chứng minh một batch đã xảy ra, không nên gọi `irate` spike là bug; chọn cửa sổ dashboard phù hợp với câu hỏi vận hành.

### 15.4. Case D — False reset do hai exporters có cùng nhãn

**Bối cảnh:** Hai targets thực tế khác nhau nhưng relabeling ép về cùng `instance="api"` và cùng các nhãn còn lại, làm backend nhận samples của hai Counter objects khác nhau dưới một identity.

**Triệu chứng:** Raw Counter lúc lớn lúc nhỏ, `resets` liên tiếp, `rate` cao vô lý, ứng dụng không có tăng traffic tương ứng.

**Chẩn đoán:** So target discovery, scrape jobs, external labels, cluster/replica, remote-write ingestion. Một backend có thể thay vì nối xen kẽ lại **reject duplicate/out-of-order samples**; lỗi cụ thể tùy ingest path. Không suy một trường hợp luôn được chấp nhận và tính rate.

**Sửa:** Giữ source identity duy nhất; dùng HA dedup đúng thiết kế nếu đó là redundant scrapes, hoặc giữ nhãn phân biệt nếu nguồn độc lập. Sửa tại SD/relabeling/backend, không chỉ thay graph smoothing.

### 15.5. Case E — Histogram p99 có spike khi chỉ vài request

**Bối cảnh:** Một service ban đêm có 5–10 requests mỗi cửa sổ 5 phút; histogram buckets rộng. Một request chậm đẩy p99 vào bucket lớn.

**Chẩn đoán:** `rate(_count[5m])` cho thấy traffic thưa; `histogram_quantile` chỉ là quantile **ước lượng**; count/rates có thể bị reset nếu process restart; bucket boundaries/NaN cần kiểm.

**Sửa:** Hiển thị request volume cạnh p99, chọn window đủ samples cho use case, có SLO phù hợp traffic thưa, dùng traces/exemplars nếu cần nguyên nhân request riêng. Không chỉ dùng `avg(p99)` qua Pods để làm êm vì sai thống kê.

### 15.6. Case F — Label mới làm QPS tụt thành 0 rồi tăng

**Bối cảnh:** Deploy thêm label `build_sha` lên `http_requests_total`. Mỗi bản build là series khác. Bản cũ stale, bản mới mới có một sample.

**Chẩn đoán:** `up=1` nhưng `rate(new_series[1m])` không đủ samples, `rate(old_series[1m])` mất. `sum(rate(...))` chỉ thấy output từ những series đã đủ 2 samples. Nếu app traffic vẫn đều, đây có thể là **metric series churn**.

**Sửa:** Đưa labels động/không cần thiết ra khỏi Counter series khi data model cho phép; hoặc chọn rate window phù hợp để quan sát qua deploy. Không gộp hai applications khác nhau thành một series để giả liên tục.

### 15.7. Case G — `increase` trả 31.6 requests

**Bối cảnh:** `increase(http_requests_total[5m])` trả 31.6, dù events nguyên. Không có restart; scrapes không trùng rìa query và có một scrape miss.

**Giải thích:** `increase` ngoại suy ra biên cửa sổ, vì vậy là **ước lượng**. Kết quả thập phân hợp lệ. Nếu cần billing/audit chính xác, dùng durable event counters/logs; không `ceil` rồi báo “đã có 32 requests” như fact.

### 15.8. Case H — Dashboard dài ngày trông mượt, incident real-time có spike

**Bối cảnh:** Datasource dài hạn có downsampled data, panel `Last 30 days` step 10m; on-call nhớ lúc 12:01 QPS vọt trong 30s nhưng graph tháng không thấy.

**Chẩn đoán:** Query step quá thưa và data resolution có thể giảm. Query cùng backend/local raw ở cửa sổ 11:55–12:10 với step gần scrape interval và thích hợp. Nếu local raw retention không còn, thừa nhận giới hạn dữ liệu, không tự suy spike đã/không xảy ra.

### 15.9. Bảng chọn nguyên nhân từ bằng chứng

| Bằng chứng | Khả năng nổi bật | Chưa thể kết luận |
| --- | --- | --- |
| Counter giảm, process start time đổi | Process restart/reset | Tất cả spike là giả |
| Counter giảm, source identity thay đổi/xen kẽ | False reset/label collision | Đã bị mất bao nhiêu events |
| `rate[1m]` rỗng, `count_over_time[1m]=1` | Window thiếu mẫu | `up=0` |
| `rate[5m]` thấp, `irate` cao tại burst | Burst ngắn hoặc sampling noise | Peak 1s thật |
| `rate(sum(raw))` spike sau restart | Sai thứ tự aggregation | Ingress traffic tăng |
| `sum(rate)` gấp đôi sau remote HA | Duplicate input có thể chưa dedup | Cứ `avg` là đúng |
| p99 tăng, QPS chỉ vài events | Low-sample histogram quantile | 99% requests chậm |
| Panel chỉ khác khi zoom | Step/macro/downsampling | Raw Counter chắc chắn sai |
| `increase` không nguyên | Extrapolation | Counter ghi số lẻ |
| `up=1` nhưng Counter rỗng | Metric absent/relabel/churn/ít samples | Target hoàn toàn khỏe |

## 16. Runbook 18 bước cho sự cố Counter/reset/rate/spike

### 16.1. Chuỗi xử lý chuẩn

1. **Chốt thời gian UTC:** Lấy incident window, query, datasource, panel ID, người nhận cảnh báo.
2. **Chọn đúng nguồn:** Local Prometheus, Grafana datasource, Thanos/Mimir/query frontend hay remote backend.
3. **Kiểm metric type:** Counter/Gauge, classic/native histogram hay Summary; đọc naming/type từ exporter.
4. **Ghi số liệu thô:** Raw Counter values và **sample timestamps** trước–trong–sau biến cố.
5. **So series labels:** `job`, `instance`, `pod`, `cluster`, `replica`, `service`, version labels.
6. **Kiểm scrape job:** `scrape_interval`, `scrape_timeout`, SD/relabeling, expected target inventory.
7. **Kiểm target health:** `up`, `scrape_duration_seconds`, scrape sample counts/metric relabel results.
8. **Kiểm số mẫu:** `count_over_time(metric[W])` với các cửa sổ 1m/5m/15m theo S thực.
9. **Phát hiện Counter reset:** `resets(metric[1h])` từng series, không gọi số resets là số Pod restarts.
10. **Đối chiếu process restart:** `process_start_time_seconds`/Pod restarts/logs/deploy events và relabel identity.
11. **So hàm:** `rate[1m]`, `rate[5m]`, `irate[5m]`, `increase[5m]` theo cùng timestamp.
12. **Kiểm thứ tự aggregation:** `rate` trên từng source trước `sum` và kiểm HA dedup.
13. **Kiểm Step/Grafana:** `$__rate_interval` expand, `query_range step`, zoom, MaxDataPoints/Min step.
14. **Kiểm ratio/histogram:** denominator zero/missing, bucket schema, `_count` traffic floor.
15. **Correlate traffic:** ingress/load balancer logs, retry storm, job schedules, autoscaling, traces.
16. **Sửa nguyên nhân nhỏ nhất:** datasource S, query window, relabel collision, exporter instrumentation, HA dedup, rule expressions.
17. **Canary và đo lại:** Raw samples, rates, counts, alerts, TSDB/ingestion, Grafana SLO, rule evaluation.
18. **Bàn giao:** Root cause/uncertainties, test evidence, rollback/owner, capacity follow-up.

### 16.2. Nhánh 1 — Counter reset thật

**Tín hiệu:** Raw same-label Counter giảm, `resets>0`, process start time thay đổi/restart events trùng thời điểm.

**Xử lý:** Đây có thể là behavior bình thường. Kiểm vấn đề root cause của restart (OOM, rollout, crash) và continuity của metrics; không đổi Counter thành Gauge để tránh reset. Nếu restart quá thường xuyên gây thiếu rate samples, xử lý stability của process và chọn window có ý nghĩa.

### 16.3. Nhánh 2 — Spike giả do identity

**Tín hiệu:** Nhiều values xen kẽ giống hai exporters, Counter liên tục reset nhưng process không restart; target endpoints/relabel bị trùng labels.

**Xử lý:** Sửa labels/target identity, cấu hình scrape/remote write; kiểm out-of-order/duplicate warnings và dữ liệu backend. Không xóa TSDB để “chữa” nhãn sai mà không có kế hoạch dữ liệu.

### 16.4. Nhánh 3 — No data vì window quá ngắn

**Tín hiệu:** `count_over_time(metric[1m])≤1`, `rate[1m]` empty, `up=1`, scrape interval 1m.

**Xử lý:** Sửa Grafana scrape interval/Min step và `$__rate_interval`, hoặc dùng cửa sổ ≥4×S, sau đó đối chiếu step. Không tuyên bố traffic=0.

### 16.5. Nhánh 4 — Missing scrape/Exporter down

**Tín hiệu:** `up=0`, scrape timeout hoặc samples giảm; raw metric stale/missing, `rate` không còn output.

**Xử lý:** Kiểm network/TLS/auth/exporter health/service discovery và label filters. Cần alert riêng cho unavailable targets; không tăng cửa sổ rate vô hạn để che missing.

### 16.6. Nhánh 5 — Bursts thật nhưng `rate` quá mượt

**Tín hiệu:** Raw Counter jumps lớn, ingress/logs cùng thời gian xác nhận batch/retry, `irate` nhọn hơn `rate[5m]`.

**Xử lý:** Định nghĩa use case: alert sustained load dùng `rate` vừa đủ, debug burst dùng `irate` và raw traffic; nếu cần peak 1s thì phải instrument/scrape đủ resolution. Không coi smoothing là phục hồi dịch vụ.

### 16.7. Nhánh 6 — Histogram p99 bất thường

**Tín hiệu:** p99 tăng đột ngột, `_count` QPS thấp hoặc histogram buckets reset/changing.

**Xử lý:** So count/rates, bucket boundaries, reset by le, native histogram versions, exemplars/traces nếu có. Đừng average quantiles across Pods.

### 16.8. Nhánh 7 — “QPS tổng tăng” do query sai

**Tín hiệu:** `rate(sum(raw))` cho spike ngay sau Pod restart; `sum(rate(raw))` không có spike tương ứng.

**Xử lý:** Thay recording rule, kiểm đúng per-instance labels và test independent restarts. Không chuyển sang `avg(rate(...))` nếu cần tổng traffic thật.

### 16.9. Nhánh 8 — Empty rate ở một Pod sau deploy

**Tín hiệu:** Pod mới có `up=1` nhưng chỉ có một sample, label `version` đổi, raw Counter mới từ 0.

**Xử lý:** Chọn window đủ mẫu, xác minh label churn, không zero-fill khiến toàn service trông khỏe nếu còn thiếu source.

### 16.10. Nhánh 9 — Tỷ lệ lỗi nhảy vì mẫu số thấp

**Tín hiệu:** Error ratio 50% với 2 requests, absolute errors không tăng lớn.

**Xử lý:** Vẽ numerator/denominator/ratio, thêm traffic floor phù hợp và cân nhắc SLO burn-rate. Nếu denominator mất hoàn toàn, báo data quality chứ không coi error rate=0.

### 16.11. Nhánh 10 — Dữ liệu khác giữa local và remote backend

**Tín hiệu:** Local raw Counter ổn định, remote queried series có duplicate/dedup hoặc downsampling khác.

**Xử lý:** Xác định query owner, HA replica labels, remote-write ingestion errors, downsample/resolution/compaction policies. Không chỉ tăng local scrape interval vì khác biệt ở backend đọc.

### 16.12. Những thao tác nên tránh

- Xóa WAL/TSDB/PVC hoặc reset Counter thủ công để làm biểu đồ “hết spike”.
- `clamp_max(rate(...), N)` làm biến mất spike mà không phân loại.
- Điền No data = 0 khi chưa biết exporter/target có sống không.
- `sum` raw counters trước `rate` khi instances có thể reset độc lập.
- Gộp HA replicas một cách ngẫu nhiên, làm double-count hoặc mất traffic.
- Chuyển `rate` thành `delta` cho một Counter thật.
- Dùng `irate` cho mọi alerts chỉ vì trông phản ứng nhanh.
- Tăng scrape tần suất cực cao khi không có capacity plan.
- Cho rằng `resets>0` luôn là OOM/restart hoặc `resets=0` luôn chứng minh không có restart.
- Coi `increase` không nguyên là lỗi cần làm tròn.
- Nói “đã có 1000 req/s” từ một Counter scrape 60s khi chỉ biết 1000 requests xảy ra trong 60s.
- Lấy một screenshot Grafana mà không thu raw labels/timestamps/query step.

## 17. Lab staging chỉ đọc và ma trận kiểm thử

### 17.1. Môi trường và nguyên tắc an toàn

Bài lab dành cho Prometheus **staging** hoặc namespace test được phép. Không cần làm sập exporter, xóa TSDB, kill Pod, tạo hàng nghìn time series hay tạo burst hàng triệu requests để thấy đồ thị. Từ bài viết này **không có lệnh nào được chạy trên môi trường thật**; người học/đội vận hành chịu trách nhiệm cung cấp bằng chứng thực tế.

Chuẩn bị:
- Prometheus/promtool version, URL và datasource identity.
- Một Counter test `http_requests_total` hoặc `ops_total` có nhãn rõ, tần suất scrape đã biết.
- Grafana dashboard/Explore quyền đọc.
- Quyền xem targets/scrape config/Pod restarts nếu chạy trong Kubernetes.
- Nguồn independent logs/ingress/traces để đối chiếu nếu có.
- Đường kết nối HTTPS/auth đúng chính sách; không dùng `-k` bỏ TLS verification hoặc dán credentials vào command line.

### 17.2. Bước 1 — Ghi cấu hình và phiên bản

```bash
prometheus --version
promtool --version
```

Trong UI/API có quyền, ghi:
- `scrape_interval` và `scrape_timeout` tại **job cụ thể** (không chỉ global).
- `evaluation_interval` và rule group interval.
- Grafana datasource **Scrape interval**, per-query Min step và query type.
- Query step/time range; local vs remote backend, retention/downsampling.
- Labels dùng phân biệt instances/replicas/shards.

Nếu không có quyền đọc config, đánh dấu `INSUFFICIENT_DATA`; đừng tự kết luận tất cả jobs scrape 15s theo default.

### 17.3. Bước 2 — Raw Counter và timestamps

```promql
http_requests_total{job="api"}

timestamp(http_requests_total{job="api"})

time() - timestamp(http_requests_total{job="api"})
```

Chọn một instance có sự cố, giữ nhãn cụ thể. `timestamp()` trên instant vector chỉ cho timestamp mẫu được chọn tại evaluation, không tự liệt kê **mọi sample gốc**. Để xem nhiều điểm, query một khoảng ngắn hoặc dùng công cụ TSDB inspection được cấp phép; query_range có step là các **evaluation timestamps**, có thể lặp last-known sample. Đừng nhầm query_range raw Counter với export raw scrape records hoàn hảo.

### 17.4. Bước 3 — Kiểm reset

```promql
resets(http_requests_total{job="api"}[1h])

process_start_time_seconds{job="api"}

changes(process_start_time_seconds{job="api"}[1h])
```

Kỳ vọng cách diễn giải:
- `resets>0` → có giảm được quan sát trong từng Counter series.
- `process_start_time_seconds` đổi → có tín hiệu restart process nếu gauge liên tục và đúng instrumentation.
- `resets=0` không loại trừ restart bị miss giữa scrapes.
- Giá trị `sum(resets())` theo nhiều status labels **không** là số Pod restarts.

### 17.5. Bước 4 — Coverage và scrape health

```promql
up{job="api"}

scrape_duration_seconds{job="api"}

scrape_samples_scraped{job="api"}

count_over_time(http_requests_total{job="api"}[1m])

count_over_time(http_requests_total{job="api"}[5m])
```

Nếu thiếu hết raw metric, chẩn đoán presence/expected inventory; không chỉ kiểm `count_over_time` vì nó cũng không có series. Nếu raw metric có nhưng window chỉ một sample, `rate` sẽ không xuất ra sample cho series đó.

### 17.6. Bước 5 — So ba phép tính cùng nguồn

```promql
rate(http_requests_total{job="api"}[1m])

rate(http_requests_total{job="api"}[5m])

irate(http_requests_total{job="api"}[5m])

increase(http_requests_total{job="api"}[5m])
```

Đặt biểu thức trong **bốn panels/series riêng** với units rõ:
- `rate` và `irate`: requests/s.
- `increase`: estimated requests/5m.
- `1m` quá ngắn nếu target scrape 60s; không gọi No data là 0.
- Khi có reset, so `resets` cùng time window.
- So một instance trước khi cộng lên toàn service.

### 17.7. Bước 6 — Xem API ở timestamp cố định

Ví dụ query đọc (chỉ khi local HTTP được phép; thay HTTPS/auth theo deployment):

```bash
curl -sS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=count_over_time(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'
```

Timestamp là ví dụ; nó có thể nằm ngoài retention trong hệ khác. Lặp cùng timestamp với `rate`, `resets` và raw selector để tránh so hai thời điểm khác nhau.

### 17.8. Bước 7 — Query range và step

```bash
curl -sS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T04:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:10:00Z' \
  --data-urlencode 'step=15s'
```

Lặp với `step=1m`, cùng expression/time range và data source:
- Nếu short-lived maximum chỉ có ở step15s, đó là **sampling of estimates**.
- Không suy step15s tạo scrape sample mới.
- Nếu raw data không có, các hai queries vẫn không khôi phục được lost samples.
- Nếu backend remote sử dụng downsampled data, ghi lại source/mode trước khi so.

### 17.9. Bước 8 — Kiểm Grafana macros

Trong Query Inspector ghi biểu thức sau khi expand:
- `$__rate_interval` thành `[1m]` hay `[5m]`?
- `$__interval`/step bằng bao nhiêu?
- Panel Min step có override?
- Datasource Scrape interval có thật bằng target S?
- Datasource trỏ local Server hay backend central?
- Panel Reduce dùng Max/Last/Mean/Total trên những values nào?

Không gửi trực tiếp `$__rate_interval` vào Prometheus API mà kỳ vọng server tự expand.

### 17.10. Bước 9 — Kiểm thứ tự aggregation và HA

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)

sum by (cluster, service, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

So per-instance với total, kiểm pod restarts và duplicate HA sources. Nếu `sum` và per-instance rates khác như expected do traffic partitions, ổn; nếu tổng gấp đôi so ingress source, kiểm HA dedup và metric measurement boundary.

### 17.11. Bước 10 — Kiểm histogram hoặc tỷ lệ lỗi

Nếu bài lab có classic histogram:

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Ghi volume/requests để diễn giải p95. Nếu Counter lỗi/thành công có nhãn `code`, so error rate tuyệt đối với all request rate trước khi tính ratio.

### 17.12. Bước 11 — Dùng promtool fixtures độc lập

Người học tự tạo:
- `rate.rules.yml` và `rate.test.yml` theo ``14`.
- Không chép binary production secrets vào fixture.
- Test steady, reset và một-sample window.
- Dùng `promtool test rules`, lưu output/reason khi khác expected.
- Chỉ ghi PASS khi đã chạy bằng Prometheus/promtool version phù hợp.

Không chạy fault injection trên production để thử Counter reset.

### 17.13. Bước 12 — Đối chiếu traffic ngoài Prometheus

Đối chiếu logs/ingress/call traces cùng UTC:
- Có batch job, deploy, autoscaling, retry storm không?
- Có restart signal trùng raw Counter reset?
- Số requests từ ingress có cùng population với app Counter không?
- Có API 5xx/latency/queue change đồng thời spike?
- Nếu logs/traces không có, ghi uncertainty thay vì tự gọi spike “real” hoặc “fake”.

### 17.14. Ma trận test staging

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| T1 | Counter tăng đều 1/s | `rate[5m]` ổn định ~1/s |
| T2 | Một reset quan sát được | `resets` phát hiện giảm; rate không thành âm chỉ do reset |
| T3 | Restart không quan sát được | `resets` có thể 0; logs/start time là bằng chứng phụ |
| T4 | Cửa sổ có một sample | `rate` không có output |
| T5 | Missing scrape nhưng còn ≥2 samples | `rate` có thể vẫn có output, ngoại suy ảnh hưởng estimate |
| T6 | Stale/new label | Old/new series behavior được phân loại, không fill 0 |
| T7 | `sum(rate())` với hai independent instances | Tổng đúng theo workload |
| T8 | `rate(sum(raw))` khi một instance reset | So sánh để chứng minh anti-pattern |
| T9 | Hai HA writers trùng logical metric | Kiểm dedup, không double-count |
| T10 | Một batch burst | `irate` và `rate` có hình dạng khác, raw delta/logs tương quan |
| T11 | Grafana scrape S sai | Macro range quá ngắn; sửa S làm giảm No data |
| T12 | Histogram low traffic | p95/p99 cần quan sát cùng sample count |
| T13 | Error ratio, denominator gần 0 | Phân biệt error count tăng vs traffic giảm |
| T14 | Backend downsample/zoom | Ghi data source/step, không suy peak ngoài resolution |
| T15 | Target mất nhưng Counter absence | Alert health/expected inventory phát hiện, không zero-fill |

Các fault scenarios chưa có quyền/test harness phải được ghi `NOT_RUN`. Không ép giả lỗi mạng hay kill Pods trên môi trường đang phục vụ người dùng.

### 17.15. Mẫu biên bản nghiệm thu

```text
INCIDENT_OR_TEST_ID:
UTC_START/END:
PROMETHEUS_VERSION / MODE / DATASOURCE_BACKEND:
METRIC_NAME_AND_TYPE:
JOB / INSTANCE / POD / CLUSTER / SERVICE / REPLICA:
SCRAPE_INTERVAL / SCRAPE_TIMEOUT:
GRAFANA_INTERVAL / RATE_INTERVAL / STEP:
QUERY_EXPRESSION / UTC_EVAL_TIME:
RAW_COUNTER_VALUES_AND_SAMPLE_TIMESTAMPS:
COUNT_OVER_TIME_1M / 5M:
RESETS_1H / PROCESS_START_TIME:
RATE_1M / RATE_5M / IRATE / INCREASE:
UP / SCRAPE_DURATION / SAMPLES_SCRAPED:
RATE_BEFORE_SUM_VERIFIED:
HA_DEDUP_AND_IDENTITY:
INGRESS_LOGS / RETRIES / DEPLOY_EVENTS:
HISTOGRAM_BUCKET/COUNT_IF_RELEVANT:
MISSING_DATA_VS_ZERO:
PROMTOOL_TEST_OUTPUT (if executed):
UNCERTAINTIES / TESTS_NOT_RUN:
ROOT_CAUSE_CLASS:
REMEDIATION / ROLLBACK / OWNER:
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA | NOT_RUN
```

**PASS** chỉ dành cho dữ liệu/tests thực được quan sát trong phạm vi được phép. Việc soạn Markdown không phải chạy test hay xác nhận hệ thống khỏe.

## 18. Bài tập tình huống có đáp án

Mỗi tình huống sau là **dữ liệu giả định**. Câu trả lời nhấn mạnh cách chứng minh thay vì đoán nguyên nhân từ một hình đồ thị.

### Bài 1 — Counter có giảm được không?

Counter `http_requests_total` tăng từ 1000 lên 1200 rồi xuống 30. Dữ liệu này chứng minh application phục vụ “-1170 requests” không?

**Đáp án:** Không. Một Counter hợp lệ có thể reset; `rate` xử lý sự giảm đã quan sát được, còn `resets` giúp đếm các lần giảm. Kiểm process restart, exporter và source identity trước khi kết luận nguyên nhân.

### Bài 2 — `resets` bằng 1 là một Pod restart?

`sum(resets(http_requests_total[1h]))=50` khi một Pod chạy 50 status-code/method series. Có 50 lần restart không?

**Đáp án:** Không. `resets` được tính **theo từng Counter series**. Cộng reset counts của 50 series có thể cho 50 dù chỉ một process reset; dùng `process_start_time_seconds`/Kubernetes events để đối chứng.

### Bài 3 — `resets=0` nghĩa không restart?

Pod restart hai lần giữa hai scrapes nhưng lần scrape sau Counter đã cao hơn trước. `resets` có thể bằng 0?

**Đáp án:** Có. Reset không được **quan sát qua samples giảm** thì PromQL không thể suy chắc chắn từ Counter. Cần logs/process start time.

### Bài 4 — Gauge giảm có phải Counter reset?

Số kết nối đang mở giảm 100 xuống 20. Nên dùng `rate(open_connections[5m])` để bù reset?

**Đáp án:** Không. Đây là Gauge có thể giảm hợp lệ; `rate` dành cho Counter và sẽ diễn giải sai giảm. Dùng Gauge snapshots/`delta`/`deriv` tùy câu hỏi.

### Bài 5 — Cửa sổ đúng bằng scrape interval

Scrape mỗi 60s, query `rate(requests_total[1m])` tại timestamp trùng một scrape; vì sao No data?

**Đáp án:** Range `(T-1m,T]` **loại mẫu đúng ở biên trái**; có thể chỉ một sample, dưới mức hai samples để `rate` hoạt động. Tăng cửa sổ phù hợp.

### Bài 6 — Quy tắc 4× là bảo đảm tuyệt đối?

Scrape interval15s, dùng `[1m]`; nếu exporter down 3 phút, `rate` vẫn chắc chắn có dữ liệu?

**Đáp án:** Không. ≥4×S là heuristic chống jitter/miss ngắn, không tạo sample khi exporter/target down quá lâu. Cần `up`/inventory và absent-data alert.

### Bài 7 — `$__interval` thay cho `$__rate_interval`

Grafana zoom gần làm `$__interval=5s` nhưng target scrape30s, panel dùng `rate(x[$__interval])`. Kỳ vọng?

**Đáp án:** `rate(x[5s])` thường không có hai samples. Sửa datasource S và dùng `$__rate_interval`; không gửi macro Grafana nguyên dạng vào recording rules.

### Bài 8 — Datasource cấu hình sai

Job scrape1m, Grafana S=15s, step15s. Macro `$__rate_interval` khoảng bao nhiêu?

**Đáp án:** `max(15+15,4×15)=60s`, bằng scrape interval thật nên có thể quá ngắn. Sửa Grafana S thành1m hoặc per-query Min step phù hợp.

### Bài 9 — `rate` là QPS tức thời chính xác?

Có một Counter tăng 100 trong 60s; `rate(x[1m])` có phải chứng minh đúng 100 requests xảy ra đều trong cả phút?

**Đáp án:** Không. Nó là estimate dựa raw samples, window và extrapolation. Traffic có thể dồn trong vài giây; phải dùng timestamps/logs/traces để kết luận phân bố.

### Bài 10 — `irate[5m]` đọc bao nhiêu mẫu?

Trong `[5m]` có 20 samples. `irate` lấy trung bình 20 samples?

**Đáp án:** Không. `irate` dùng **hai samples cuối** trong cửa sổ tìm kiếm, khác `rate`.

### Bài 11 — Alert với `irate`

Alert `irate(x[5m]) > 100 for:5m` flapping dù có traffic bursts. Nên xem gì?

**Đáp án:** `irate` biến động theo hai samples cuối, có thể liên tục reset `for`. Dùng `rate` sustained-window thích hợp hoặc thiết kế detector burst riêng có noise budget.

### Bài 12 — `increase` ra số lẻ

`increase(requests_total[5m])=12.7` nhưng requests là số nguyên. Có phải metric hỏng?

**Đáp án:** Không. Đây là ước lượng được ngoại suy; không suy có “0.7 request” thật. Nếu cần totals chính xác tuyệt đối, dùng event log/durable source.

### Bài 13 — Có đủ một sample để tính rate không?

`count_over_time(x[2m])=1`. `rate(x[2m])` phải ra 0?

**Đáp án:** Không, nó không có output cho series đó vì cần ít nhất hai samples; zero là Counter đứng yên **khi đủ hai samples**.

### Bài 14 — Raw Counter hiển thị, rate không thấy

Instant selector `x` vẫn cho sample, `rate(x[1m])` empty. Mâu thuẫn?

**Đáp án:** Không. Instant selector có thể lấy sample gần nhất theo lookback; range selector 1m có thể chỉ có một sample.

### Bài 15 — Two-writer collision

Hai exporters luân phiên ghi giá trị Counter 10000,30,10050,80 với **cùng labelset**. `rate` cao vô lý. Sửa ở đâu?

**Đáp án:** Identity/SD/relabeling/ingestion HA dedup của nguồn. Không làm tròn/clamp rate để che false resets.

### Bài 16 — `sum(rate)` hay `rate(sum)`?

Pod A restart, Pod B tiếp tục tăng. Công thức tổng QPS?

**Đáp án:** `sum by(service)(rate(http_requests_total[5m]))` theo từng Counter trước aggregation. `rate(sum(raw))` không thấy resets riêng, có thể spike giả.

### Bài 17 — Hai HA replicas và hai shards

Hai series cùng logical traffic 100/s được remote-write hai lần; một script dùng `sum(rate(...))=200/s`. Hợp lý?

**Đáp án:** Không nếu chúng là HA duplicates. Cần dedup theo backend/canonical source. Nếu là hai shards **khác traffic**, phép sum mới có thể đúng.

### Bài 18 — Một Pod mất nhưng tổng vẫn có

Service có 3 Pods; một Pod `up=0` và `rate` của nó mất, hai Pod khác vẫn xử lý. Tổng `sum(rate)` trả số. Có chứng minh đủ coverage không?

**Đáp án:** Không. Aggregation chỉ cộng những outputs còn tồn tại. Giám sát expected target inventory, `up`, per-instance coverage riêng.

### Bài 19 — `or vector(0)` chữa missing per-service?

Khi request rate của billing biến mất, `rate(...) or vector(0)` tự sinh `service="billing" value=0`?

**Đáp án:** Không. `vector(0)` là unlabeled zero; phải có inventory/fallback với labels và contract. Missing data không mặc định bằng 0.

### Bài 20 — Zero numerator và missing denominator

Error Counter có sample 0, total requests Counter có đủ samples và rate >0. Tỷ lệ lỗi?

**Đáp án:** 0. Nhưng nếu denominator missing/zero thì tỷ lệ không được tự công bố bằng 0. Chẩn đoán presence và numeric validity riêng.

### Bài 21 — Spike tỷ lệ lỗi 50% có đáng page?

Service có 2 requests/5m và 1 failure. Error ratio=50%, tuyệt đối chỉ 1 failure.

**Đáp án:** Cần traffic floor, SLO/burn-rate và business impact. Một tỷ lệ lớn với denominator nhỏ có độ biến động cao, không tự suy hệ thống outage toàn diện.

### Bài 22 — Histogram p99 qua instances

Pod A p99 1s, Pod B p99 3s. Có thể nói p99 service = average(1,3)=2s?

**Đáp án:** Không. Với classic histogram aggregate `rate(_bucket)` theo `le,service` **trước** `histogram_quantile`. Với native histogram aggregate các histogram rates đúng type.

### Bài 23 — Latency sum có thể giảm

Một metric `_sum` lưu cả negative durations/observations rồi giảm. Dùng `rate(_sum)` có thể sai?

**Đáp án:** Có. Với classic histogram/summary, `_sum` chỉ có semantics Counter khi observations không âm; dữ liệu âm có thể bị xem nhầm reset. Xem instrumentation/types.

### Bài 24 — Dashboard zoom-out mất spike

Panel 15m step15s cho spike, panel 7d step10m không. Có chứng minh spike 15m là giả?

**Đáp án:** Không. Step/downsampling/aggregation window có thể làm mất peak. So cùng raw source/time range ở resolution đủ, không khôi phục được thông tin bị bỏ khi scrape thưa.

### Bài 25 — `max_over_time(raw_counter)` có đo peak QPS không?

Counter cuối ngày cao nhất 5 triệu. Có thể gọi 5 triệu req/s peak?

**Đáp án:** Không. Đó là cumulative count sample, không phải rate. Dùng max của **rate estimates** trong subquery/recording series, với giới hạn resolution rõ.

### Bài 26 — Một scrape bị thiếu khác stale

Test values `'100 110 _ 130'`, không có stale marker. Có chắc query `rate[5m]` mất ở t3?

**Đáp án:** Không. Trong 5m vẫn có ít nhất hai samples, rate có thể tính với extrapolation. `_` không đồng nghĩa `stale`/target removal.

### Bài 27 — `promtool` kiểm được kết quả nào?

Test fixture steady two instances 1/s và 2/s có recording rule `sum by(job)(rate(...[5m]))`. Expected rate tổng?

**Đáp án:** 3/s nếu mỗi series thực đo traffic độc lập và window chứa đủ samples. Test phải assert value và labels. Hai HA replicas đo cùng traffic thì phép cộng như vậy sai semantic dù unit test tính đúng.

### Bài 28 — Xác minh nguyên nhân trước khi kết luận PASS

Đã thấy `resets>0`, `rate[5m]` tăng và deployment cùng thời gian; chưa xem raw labels, scrape gaps, ingress traffic hay thứ tự aggregation. Có thể báo “request flood gây restart” không?

**Đáp án:** Không. Đó mới là tương quan. Cần kiểm raw values/timestamps, process restarts, HA identity, QPS ở boundary độc lập và Grafana query. Nếu chưa có bằng chứng, ghi **INSUFFICIENT_DATA**.

## 19. Checklist nghiệm thu Counter reset, rate window và spike

### 19.1. Metric semantics và nguồn dữ liệu

- [ ] Đã xác nhận metric là **Counter** thật; không dùng `rate` trên Gauge có thể giảm bình thường.
- [ ] Counter thuộc một logical source; labels xác định nguồn duy nhất, không bị target/writer collision.
- [ ] Đã phân biệt restart/reset thật, false reset do ingest, wrap/bug và label churn.
- [ ] `resets(counter[W])` được hiểu là **số lần giảm được quan sát**, không bằng số Pod restarts.
- [ ] Kiểm `process_start_time_seconds`/Pod events khi cần chứng minh process restart.
- [ ] Không coi `resets=0` là bằng chứng chắc chắn không có restart giữa scrapes.
- [ ] Đã kiểm raw values và **timestamps**, không chỉ nhìn aggregate Grafana.
- [ ] Khi yêu cầu đếm chính xác từng sự kiện, không lấy `increase` extrapolated làm billing ledger.

### 19.2. Cửa sổ, step và dữ liệu thiếu

- [ ] Đã biết `scrape_interval`/timeout thật của target, có thể khác global defaults.
- [ ] `rate/increase` có ít nhất **hai samples** trong window được query.
- [ ] `[W]` được hiểu là khoảng **(T-W,T]**, loại mẫu đúng biên trái.
- [ ] Heuristic `W≥4×S` đã được đánh giá theo workload; không coi là bảo đảm khi target down.
- [ ] Grafana datasource Scrape interval và per-query Min step không lệch với S thực.
- [ ] Đã phân biệt `$__interval` với `$__rate_interval`.
- [ ] Recording/alerting rules dùng cửa sổ cố định có thể được Prometheus parse, không dùng macro Grafana nguyên dạng.
- [ ] Có `count_over_time(metric[W])` và `up`/target inventory riêng để xác minh coverage.
- [ ] Một sample, zero và absent/stale **không** bị gộp thành một trạng thái.
- [ ] `present_over_time` và `absent_over_time` có scope nhãn cụ thể và expected inventory phù hợp.
- [ ] Query `rate` không còn output được ghi là data-quality condition, không tự fill 0.
- [ ] Có kiểm scrape duration/timeout/relabeling và series churn khi target vẫn UP.

### 19.3. Kết quả PromQL và tính đúng đắn

- [ ] Sử dụng **`sum(rate(counter[W]))`**, không `rate(sum(raw counter))` khi instances reset riêng.
- [ ] Đã phân biệt **shards cần cộng** với **HA replicas cần dedup**.
- [ ] Labels `cluster/service/namespace/tenant` được giữ khi cần phân vùng đúng.
- [ ] `increase` có thể không nguyên vì extrapolation; không làm tròn rồi gọi exact events.
- [ ] `irate` là ước lượng từ hai samples cuối, không là 5m mean.
- [ ] `irate` chủ yếu phục vụ volatile graphs/debug; alerts sustained dùng `rate` và noise budget.
- [ ] Không dùng `max_over_time(raw Counter)` làm peak QPS.
- [ ] Error ratio có tử/mẫu cùng population; low-traffic denominator không bị che.
- [ ] Histogram classic: `rate(_bucket)` theo từng source → `sum by(le,key)` → `histogram_quantile`.
- [ ] Histogram native: rate trên histogram samples đúng loại; không lẫn classic `le`.
- [ ] Tail latency đi cùng traffic count, không average các Pod p99 trực tiếp.
- [ ] Có kiểm native histogram/float mix, bucket schema và data warnings khi liên quan.

### 19.4. Vận hành, kiểm thử và bảo vệ dữ liệu

- [ ] Prometheus/Grafana datasource owner, query_range step, target labels và UTC incident window đã được ghi.
- [ ] Đã phân loại spike thật, artifact do jitter/missing scrape, restart, HA collision hoặc query expression.
- [ ] Có nguồn logs/ingress/traces để xác nhận traffic burst nếu kết luận là thật.
- [ ] Có canary, rollback và owner khi sửa scrape settings/relabeling/recording rules.
- [ ] Đã chuẩn bị promtool fixtures cho steady, reset, no-rate one sample, stale/missing và independent instances.
- [ ] Không chạy fault injection hoặc tăng scrape workload trên production để hoàn thành bài.
- [ ] Không xóa TSDB/WAL/PVC, không sửa Counter giá trị tùy tiện hoặc clamp spike để che data defect.
- [ ] Dashboards/alerts phân biệt unavailable source, ratio spike và SLO thật, không cho missing == healthy zero.
- [ ] Test chưa chạy/không đủ quyền được ghi `NOT_RUN` hoặc `INSUFFICIENT_DATA`.
- [ ] Kết luận **PASS / NEEDS_FIX / INSUFFICIENT_DATA** có bằng chứng, phiên bản và giới hạn xác nhận.
- [ ] Việc viết tài liệu không được coi là đã thực hiện unit/integration tests hoặc STEP 6 Content QA.

## 20. Tài liệu tham khảo chính thức

Các nguồn dưới đây giúp xác minh semantics và cấu hình với **Prometheus/Grafana version đang triển khai**. Khi sample types, native histograms, downsampling hoặc query backends khác nhau, phải kiểm chính binary/backend thay vì sao chép một biểu thức duy nhất.

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `irate`, `increase`, `resets`, `count_over_time`, `present_over_time`, `absent_over_time`, extrapolation và sample-type rules.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vector left-open/right-closed, lookback delta, stale markers, range query/subqueries, `offset`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, `start/end/step`, response/error schema và query parameters.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): phân biệt Counter/Gauge, raw Counter và tránh absent labeled series.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic buckets, rates, mean/quantiles, negative observation caution.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): counter histogram resets, bucket/schema compatibility và float/histogram mixed ranges.
- [Prometheus — Recording rule best practices](https://prometheus.io/docs/practices/rules/): rate before aggregation, numerator/denominator aggregation, naming.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): YAML rule groups, evaluation intervals và syntax checking.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for` và alert expression semantics.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, input_series, expanding notation, `_`, `stale`, exp_samples.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules`, test rules và version help.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, scrape interval/timeout, metric relabeling và rule_files.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric/labels tạo unique time-series identity.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval`, công thức max, Min step/Scrape interval.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): No data vì scrape interval mismatch, macro expansion và Query Inspector.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): step/resolution, time range alignment, debug counter spikes sau restart.
