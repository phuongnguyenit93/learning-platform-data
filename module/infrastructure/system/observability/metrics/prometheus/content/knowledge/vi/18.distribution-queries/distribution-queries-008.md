# Truy vấn native histogram bằng các hàm và toán tử tương thích

## Mục tiêu bài học

Khi theo dõi độ trễ HTTP, thời gian xử lý hàng đợi, kích thước response hoặc phân phối thời gian truy vấn, ta cần biết **phân phối của các lần quan sát**, không chỉ một giá trị trung bình. Một dịch vụ có thời gian đáp ứng trung bình 100 ms vẫn có thể có 5% request mất hơn 2 giây. Histogram hỗ trợ đặt câu hỏi về **p95/p99**, tỷ lệ request đạt ngưỡng SLO, tốc độ quan sát và mức phân tán của dữ liệu.

Trong Prometheus, **native histogram** lưu một **mẫu histogram có cấu trúc** tại một timestamp, gồm số quan sát, tổng giá trị quan sát và các bucket; khác với **classic histogram** được biểu diễn bằng nhiều time series float như `*_bucket{le="..."}`, `*_sum` và `*_count`. Vì input không còn luôn là float, **không phải mọi hàm và toán tử PromQL đều sử dụng được với native histogram**.

Bài thuộc chương **Truy vấn phân phối** trong module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức phục vụ việc vận hành Prometheus từ scrape, discovery/relabeling, thiết kế nhãn và truy vấn PromQL đến recording/alerting rules, TSDB, Grafana, cardinality và hiệu năng.

Sau khi học, bạn có thể:

1. Phân biệt mẫu float, classic histogram và **native histogram** trong instant/range vector.
2. Viết `rate`, `increase` và `irate` cho **counter native histograms**, tránh dùng nhầm trên gauge histograms.
3. Tính `histogram_count`, `histogram_sum`, `histogram_avg`, `histogram_quantile`, `histogram_fraction`, `histogram_stddev` và `histogram_stdvar`, biết đơn vị và độ chính xác.
4. Tổng hợp các histogram từ nhiều replica với `sum by (...) (rate(...))`, không nhầm `avg` histogram với trung bình thời gian request.
5. Nhận biết các phép toán histogram–scalar, histogram–histogram và phép so sánh nào hợp lệ; hiểu `on(...)`/`group_left` ảnh hưởng đến ghép vector ra sao.
6. Giải thích vì sao một số truy vấn trả vector rỗng hoặc thiếu series khi lẫn float/native histogram, bucket layout không tương thích hay dùng toán tử chỉ hỗ trợ float.
7. Viết dashboard và alert cho p95, throughput và fraction đạt ngưỡng; chẩn đoán kết quả qua API và PromQL.

> **Phạm vi phiên bản:** Các quy tắc trong bài dựa trên tài liệu PromQL **Prometheus hiện hành** được liên kết cuối bài. Một số tính năng native histogram, các toán tử mới hoặc cờ kích hoạt phụ thuộc **phiên bản Prometheus/backend thực tế**. Khi vận hành một hệ thống cố định, hãy kiểm tra tài liệu, cấu hình và `promtool` đúng phiên bản triển khai thay vì mặc định mọi hệ thống PromQL-compatible có cùng chức năng.

## 1. Tại sao native histogram thay đổi cách viết PromQL?

### 1.1. Histogram cổ điển: các bucket là time series float

Một classic histogram đo thời gian response `http_request_duration_seconds` có thể xuất:

```text
# DỮ LIỆU MINH HỌA, KHÔNG PHẢI BẢN GHI THỰC
http_request_duration_seconds_bucket{job="api",le="0.1"} 500
http_request_duration_seconds_bucket{job="api",le="0.3"} 900
http_request_duration_seconds_bucket{job="api",le="1"} 990
http_request_duration_seconds_bucket{job="api",le="+Inf"} 1000
http_request_duration_seconds_sum{job="api"} 180
http_request_duration_seconds_count{job="api"} 1000
```

Các bucket của classic histogram là **tích lũy**: `le="0.3"` đếm cả những quan sát không quá 0.1 giây, không chỉ khoảng 0.1–0.3. Thường có một time series cho mỗi bucket và bộ nhãn `job/instance/route/...`; đây là một nguồn cardinality đáng kể.

Để tính p95 theo `job` từ classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Phải giữ nhãn `le` ở bước tổng hợp, vì đó là **biên trên bucket** mà `histogram_quantile` cần để khôi phục phân phối classic. Mất `le` sẽ làm mất cấu trúc cần thiết.

### 1.2. Native histogram: một sample chứa cấu trúc phân phối

Một native histogram có thể được mô tả về mặt logic như:

```text
http_request_duration_seconds{job="api",instance="api-1"}:
  count:   1000 quan sát
  sum:     180 giây
  buckets: dữ liệu các khoảng thời gian theo bucket layout
  flavor:  counter histogram
```

Đây **không phải cú pháp Prometheus text exposition** để copy vào file `.prom`. Đây là **mô hình tư duy**: một sample native histogram có cấu trúc, không phải giá trị float được viết thành một chuỗi số như `180`. Thông tin phân phối còn có schema/bucket layout, zero bucket và có thể có bucket âm.

Native histogram thường có một **chuỗi histogram cho mỗi bộ nhãn** thay vì nhiều series `_bucket{le=...}`, và có khả năng dùng bucket layout động hoặc dạng sparse. Điều này **có thể giảm số time series** so với classic histogram khi số bucket classic lớn, nhưng không có nghĩa không mất chi phí TSDB hay không còn vấn đề cardinality từ `route`, `user_id` hoặc `instance`.

### 1.3. Đối chiếu hai cách truy vấn cùng mục tiêu

| Câu hỏi | Classic histogram | Native histogram |
|---|---|---|
| Tên metric dùng để tính quantile | `http_request_duration_seconds_bucket` | `http_request_duration_seconds` |
| Sample được đọc | Float Counter từng `le` | Mẫu histogram có count/sum/buckets |
| Tính p95 theo `job` | `histogram_quantile(0.95, sum by(job,le)(rate(..._bucket[5m])))` | `histogram_quantile(0.95, sum by(job)(rate(...[5m])))` |
| Cần giữ `le` khi tổng hợp? | **Có** | **Không**, vì native buckets nằm trong sample |
| Tính số quan sát/giây | `sum by(job)(rate(..._count[5m]))` | `histogram_count(sum by(job)(rate(...[5m])))` |
| Tính trung bình quan sát | `sum(rate(..._sum)) / sum(rate(..._count))` | `histogram_avg(sum by(job)(rate(...[5m])))` |

Các tên metric trong bảng là minh họa một ứng dụng **đang instrument đúng kiểu tương ứng**. Không giả định cùng một tên metric ở hai môi trường luôn có cùng sample type.

## 2. Hai tầng kiểu dữ liệu: vector và sample

PromQL phân biệt:

1. **Instant vector:** nhiều series, mỗi series tối đa một sample tại thời điểm đánh giá.
2. **Range vector:** nhiều series, mỗi series có các sample trong một khoảng thời gian.
3. **Float sample:** giá trị số đơn, ví dụ `up=1` hoặc `http_requests_total=500`.
4. **Histogram sample:** một cấu trúc chứa count, sum và các bucket.

Một instant vector có thể chứa **float samples và histogram samples ở các series khác nhau**. Một range vector cũng có thể chứa **cả hai kiểu trong cùng một series theo thời gian**, ví dụ lúc ứng dụng đổi từ phát float sang native histograms trong quá trình migration.

```mermaid
flowchart LR
    A["Exporter / OTel metrics"] --> B["Scrape / ingest"]
    B --> C[("Prometheus TSDB")]
    C --> D["Instant vector: float hoặc histogram sample"]
    C --> E["Range vector: lịch sử float/histogram"]
    E --> F["rate() và các hàm theo cửa sổ"]
    F --> G["sum by(job): histogram hợp nhất"]
    G --> H["histogram_quantile / avg / fraction → float"]
    H --> I["Grafana / Alerting"]
```

**Điểm mấu chốt:** một biểu thức có thể đúng **loại vector** nhưng sai **loại sample**. Chẳng hạn:

```promql
# Cú pháp trông bình thường nhưng topk chỉ xử lý float samples.
topk(5, http_request_duration_seconds)

# Đúng: chuyển native histograms thành float có ý nghĩa trước khi xếp hạng.
topk(
  5,
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds[5m])
  )
)
```

Trong ví dụ thứ hai, xếp hạng **p95 theo mỗi series**, chưa tổng hợp qua nhiều replica. Nếu muốn p95 theo service, phải tổng hợp histogram **trước khi** tính quantile.

### 2.1. Counter histogram và Gauge histogram

Native histogram có hai ngữ nghĩa phổ biến:

- **Counter histogram:** count, sum và bucket populations theo dõi số quan sát tích lũy; có thể reset khi tiến trình restart. Thường dùng đo latency/request-size/response-size tích lũy.
- **Gauge histogram:** histogram mô tả **phân phối tại thời điểm hiện tại**, có thể tăng giảm từng bucket; dùng khi cần một snapshot phân phối đang tồn tại.

Với **counter histogram**, hãy dùng `rate`/`increase` trước khi tính thống kê cho **khoảng thời gian gần đây**. Với **gauge histogram**, có thể dùng histogram sample trực tiếp hoặc `delta`/`idelta` nếu mục tiêu là thay đổi giữa các snapshot.

Không suy luận histogram là Counter/Gauge chỉ từ tên metric. Cần kiểm tra instrumentation, loại sample thực và ý nghĩa dữ liệu mà exporter phát ra.

### 2.2. Range query không phải range-vector selector

HTTP `/api/v1/query_range` đánh giá một biểu thức tại nhiều mốc `start + n × step`. Selector `metric[5m]` lại xác định **cửa sổ raw samples nhìn ngược 5 phút** tại **mỗi** mốc đó.

Ví dụ:

```promql
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
```

Khi dashboard dùng `step=1m`, biểu thức trên được đánh giá lại mỗi phút, mỗi lần sử dụng cửa sổ dữ liệu 5 phút. Việc giảm step xuống 10 giây **không khiến target scrape thêm raw histogram samples**, cũng không làm kết quả quantile chính xác hơn độ phân giải bucket vốn có.

## 3. Quy trình chuẩn: **rate → sum → truy vấn phân phối**

Với histogram Counter được scrape từ nhiều instance của cùng service, chuỗi biến đổi nên được thực hiện theo thứ tự:

```text
native counter histograms từ các instance
        ↓
rate(histogram[5m])       → histogram tốc độ quan sát/giây mỗi instance
        ↓
sum by (job)(...)         → cộng phân phối cùng job qua các instance
        ↓
histogram_quantile(...)   → float p95 theo job
histogram_avg(...)        → float mean theo job
histogram_fraction(...)   → float tỷ lệ dưới ngưỡng theo job
histogram_count(...)      → float request/giây theo job
```

Điều quan trọng là **`rate` phải chạy trước khi cộng**: từng Counter histogram có thể reset độc lập sau restart. Nếu cộng hai Counter thô trước rồi tính `rate`, reset của một replica có thể bị che bởi giá trị tăng ở replica khác.

### 3.1. Mẫu truy vấn chuẩn

```promql
# p95 latency (đơn vị giây) của cả service theo job
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)

# Average latency (đơn vị giây) của service
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)

# Lưu lượng observations/giây của service
histogram_count(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Các mẫu này giả định `http_request_duration_seconds` chứa **native counter histogram samples** và labels gồm `job`. Không áp dụng nguyên xi cho classic histogram `*_bucket`.

### 3.2. Vì sao không lấy trung bình của những p95 riêng lẻ?

```promql
# Không dùng khi cần p95 tổng thể của service:
avg by (job) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds[5m])
  )
)
```

Trung bình p95 của từng instance **không bằng** p95 của **toàn bộ phân phối**. Ví dụ một instance xử lý 10 request và một instance xử lý 10.000 request; “trung bình hai p95” cho mỗi instance trọng số như nhau, trong khi p95 của service phải dựa trên phân phối tất cả quan sát.

Đúng hơn là cộng các **histogram đã rate** rồi mới tính p95:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Tương tự, `avg by(job)(histogram_avg(rate(...)))` là **trung bình của các mean per-instance**, không phải mean được cân bởi số observations. `histogram_avg(sum by(job)(rate(...)))` thường phù hợp hơn khi muốn mean chung của toàn bộ request.

### 3.3. Không gộp dữ liệu không cùng loại đo

Chỉ tổng hợp những histogram cùng:

- **Đơn vị đo**, ví dụ giây chứ không lẫn giây với mili-giây.
- **Ý nghĩa và đối tượng quan sát**, ví dụ cùng đo duration từ cùng thời điểm bắt đầu/hoàn thành.
- **Khóa label mong muốn**, ví dụ theo service, cluster, endpoint hoặc response class.
- **Bucket layouts tương thích** hoặc được Prometheus hòa giải hợp lệ.

Không cộng thời gian latency với kích thước payload chỉ vì cả hai là histogram. Nếu hai histogram đo hai đối tượng khác nhau nhưng có cùng tên metric do instrumentation sai, sửa metric naming ở nguồn.

## 4. `rate()`, `increase()` và `irate()` trên counter native histogram

### 4.1. `rate(histogram[5m])` trả ra **histogram**, không phải một float

```promql
rate(http_request_duration_seconds{job="api"}[5m])
```

Với native counter histograms, `rate` tính **tốc độ tăng trên giây** cho count, sum và các bucket. Kết quả vẫn là **histogram sample**, nhưng các thành phần của nó đã mang đơn vị tốc độ (count/s, sum-of-seconds/s, bucket-population/s).

Ví dụ khái niệm:

| Thành phần | Trước / sau một cửa sổ (minh họa) | Sau `rate()` |
|---|---|---|
| Count | Tăng 300 quan sát trong khoảng 5 phút | Xấp xỉ 1 quan sát/s |
| Sum | Tăng 45 giây quan sát | Xấp xỉ 0,15 giây duration cộng dồn/s |
| Bucket phù hợp ngưỡng ≤0,2 s | Tăng 240 quan sát | Xấp xỉ 0,8 quan sát/s |

Các giá trị là **minh họa tư duy**; `rate` thực tế có xử lý reset và ngoại suy biên khoảng, không nhất thiết bằng phép lấy tăng thô chia 300 giây.

`rate` xem toàn histogram là một Counter và có thể phát hiện reset khi các thành phần giảm hay schema thay đổi theo các quy tắc histogram. Với **Gauge histogram**, không dùng `rate` để đo thay đổi phân phối vì giảm là hành vi hợp lệ, không phải Counter reset.

### 4.2. `increase()` trên native Counter

```promql
increase(http_request_duration_seconds[1h])
```

Trả histogram biểu diễn mức tăng được ngoại suy trong một giờ. Nếu muốn biết **số quan sát tăng trong một giờ**:

```promql
histogram_count(
  increase(http_request_duration_seconds{job="api"}[1h])
)
```

Kết quả là **float** có ý nghĩa ước lượng số request/observations trong một giờ (có thể không nguyên do ngoại suy). Để biết **tốc độ request/giây**, dùng `histogram_count(rate(...))`. Không nhầm tổng số quan sát/giờ với request/giây.

### 4.3. `irate()` sử dụng hai sample cuối

```promql
histogram_count(
  irate(http_request_duration_seconds[5m])
)
```

`irate` tính tốc độ của Counter từ hai sample gần nhất trong range; tương tự `rate`, đối với native histogram nó áp dụng trên từng thành phần và xử lý reset. Nó thường **nhạy nhiễu và biến động ngắn** hơn `rate`, thích hợp thăm dò các spike trên đồ thị, nhưng thường không phải lựa chọn chính cho alert ổn định.

Cửa sổ `[5m]` ở đây **chỉ giới hạn nơi tìm hai sample cuối**, không phải `irate` lấy trung bình toàn năm phút. Nếu thiếu ít nhất hai sample phù hợp, query có thể không có kết quả cho series đó.

### 4.4. Gauge histogram: `delta()` và `idelta()` thay vì `rate()`

Giả sử `active_session_duration_seconds` là một **gauge native histogram** mô tả phân phối thời gian sống của những session **đang còn mở** tại từng mốc. Bucket populations có thể tăng giảm khi session mở/đóng.

```promql
# Histogram thay đổi trong toàn cửa sổ (được ngoại suy)
delta(active_session_duration_seconds[10m])

# Histogram thay đổi giữa hai sample cuối
idelta(active_session_duration_seconds[10m])
```

Kết quả vẫn là histogram biểu diễn chênh lệch count/sum/buckets; trong các phép trừ, một số thành phần có thể âm và **chỉ nên dùng làm kết quả trung gian**, không coi là histogram phân phối quan sát thực có bucket counts âm.

Không dùng `delta()` cho **counter native histogram** để đếm request, vì nó không sửa reset Counter. Không dùng `deriv()` cho histogram-only series: `deriv` là hàm hồi quy dành cho **float samples**, các histogram samples bị bỏ qua theo quy tắc hàm.

### 4.5. Bảng hàm theo ngữ nghĩa sample

| Hàm | Đầu vào | Ý nghĩa | Kết quả và lưu ý |
|---|---|---|---|
| `rate(H[5m])` | Counter histogram, range vector | Tốc độ increase của count/sum/buckets theo giây, xử lý reset | **Histogram**, có thể bị omit nếu range chứa cả float và histogram. |
| `increase(H[1h])` | Counter histogram | Mức increase được ngoại suy trên cửa sổ | **Histogram**, count có thể không nguyên. |
| `irate(H[5m])` | Counter histogram | Tốc độ theo hai histogram samples cuối | **Histogram**, nhạy nhiễu/scrape gap. |
| `delta(H[5m])` | Gauge histogram | Chênh lệch có ngoại suy giữa sample đầu/cuối | **Histogram**, không xử lý counter reset. |
| `idelta(H[5m])` | Gauge histogram | Chênh lệch hai histogram samples cuối | **Histogram**, có thể có bucket count âm trung gian. |
| `deriv(H[5m])` | Chỉ float samples hợp lệ | Hồi quy tuyến tính/giây | **Không tính** trực tiếp độ dốc cho histogram-only series. |

## 5. Từ histogram sang số: `histogram_count`, `histogram_sum`, `histogram_avg`

Ba hàm này nhận **instant vector có các native histogram samples** và trả về **float samples** cho những histogram phù hợp. Chúng **bỏ qua các float samples** trong input.

### 5.1. `histogram_count(H)`: số observations

```promql
# Count tích lũy của counter histogram (nếu H là Counter)
histogram_count(http_request_duration_seconds{job="api"})

# Count rate/giây của những quan sát mới
histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
```

Nếu Count Counter tăng đều 600 observations trong năm phút, tốc độ có thể xấp xỉ **2 requests/giây**. `histogram_count(H)` **không phải** số buckets, số series hoặc số target Prometheus đang scrape. Nó là **số lần đo/quan sát trong phân phối**.

### 5.2. `histogram_sum(H)`: tổng giá trị quan sát

```promql
# Mức tăng tổng thời gian request qua cửa sổ, tính theo giây đo được
histogram_sum(increase(http_request_duration_seconds[1h]))

# Tốc độ tăng tổng thời gian request, đơn vị giây quan sát trên giây tường
histogram_sum(rate(http_request_duration_seconds[5m]))
```

Nếu histogram đo duration đơn vị **seconds**, `histogram_sum(rate(H[5m]))` mang đơn vị **seconds/second**, ví dụ `0.4` nghĩa là tổng thời lượng các request tích lũy với tốc độ 0,4 giây duration trên mỗi giây tường trong khoảng đó. Nó **không phải thời gian đáp ứng trung bình 0,4 giây** nếu không chia cho tốc độ count.

### 5.3. `histogram_avg(H)`: trung bình có trọng số theo số quan sát

```promql
histogram_avg(rate(http_request_duration_seconds[5m]))
```

Tương đương:

```promql
histogram_sum(rate(http_request_duration_seconds[5m]))
/
histogram_count(rate(http_request_duration_seconds[5m]))
```

Vì `histogram_avg` tính **sum/count**, kết quả có **đơn vị của quan sát gốc**: giây nếu đo request latency, bytes nếu đo kích thước response.

Ví dụ một cửa sổ có:

```text
Số observations mới ≈ 1000
Tổng duration mới ≈ 180 giây
Mean duration ≈ 180/1000 = 0,18 giây = 180 ms
```

**Không** suy ra `p95 = 180 ms` từ số trung bình 180 ms. Phần đuôi phân phối có thể rất lớn.

### 5.4. Khi count bằng 0

Nếu trong cửa sổ không có observations mới, `histogram_count(rate(H[5m]))` có thể bằng **0**, và biểu thức mean `sum/count` có thể không hữu hạn (`NaN` hoặc một giá trị đặc biệt tùy dữ liệu). **Không diễn giải NaN là latency bằng 0**.

Khi làm alert về độ trễ, nên kết hợp điều kiện có đủ lưu lượng:

```promql
(
  histogram_avg(
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 0.5
)
and on (job)
(
  histogram_count(
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 1
)
```

Rule trên là **minh họa về lọc điều kiện**, không phải ngưỡng production chuẩn: `>1` tương ứng hơn một observation/giây, không phải hơn một observation trong năm phút. Với hệ thống lưu lượng rất thấp, cần chính sách SLO và window riêng.

### 5.5. Cộng histogram trước khi lấy mean

Cho service gồm hai replica:

| Replica | Observations mới | Tổng duration mới | Mean riêng |
|---|---:|---:|---:|
| A | 10 | 1 giây | 0,1 giây |
| B | 990 | 495 giây | 0,5 giây |

Mean chung là:

```text
(1 + 495) / (10 + 990) = 0,496 giây
```

Trong khi trung bình hai mean đơn giản là:

```text
(0,1 + 0,5) / 2 = 0,3 giây
```

Nhận thấy `0,3` **sai** khi muốn mean của toàn bộ 1.000 requests. Dùng:

```promql
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Đừng dùng `avg by(job)(histogram_avg(rate(H[5m])))` khi hai replica có lưu lượng khác nhau và mục tiêu là mean chung.

## 6. `histogram_quantile()`: p50/p90/p95/p99

### 6.1. Cú pháp

```promql
histogram_quantile(0.50, rate(http_request_duration_seconds[5m]))
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
histogram_quantile(0.99, rate(http_request_duration_seconds[5m]))
```

Tham số đầu là **φ từ 0 đến 1**, ví dụ `0.95` cho **ước lượng bách phân vị 95** (*p95*). Kết quả là **float** với **đơn vị của giá trị quan sát**, không phải phần trăm: p95 `0.42` từ histogram seconds là **0,42 giây**.

Một p95 khoảng 0,42 s nghĩa là **ước lượng ngưỡng mà 95% observations không vượt qua**, theo phân phối và quy tắc interpolation của histogram. Không có nghĩa “95% request đều đúng 0,42 s” hay “trung bình request 0,42 s”.

### 6.2. p95 theo service trên nhiều instance

```promql
# Native histogram: KHÔNG có le trong by
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{environment="production"}[5m])
  )
)

# Classic histogram: BẮT BUỘC giữ le
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
```

**Không tráo hai mẫu này cho nhau.** Với native histograms, nhãn `le` không phải chiều bucket ở TSDB mà PromQL phải giữ: dữ liệu bucket nằm trong sample. Với classic, bỏ `le` sẽ làm `histogram_quantile` mất các biên bucket.

### 6.3. Vì sao quantile chỉ là ước lượng?

Native histogram lưu **bucket populations**, không giữ danh sách chính xác từng giá trị quan sát. Khi p95 nằm **giữa hai bucket boundaries**, PromQL dùng **interpolation** để ước lượng giá trị.

- Với classic histograms và native histogram có custom boundaries (*NHCB*), thường dùng **linear interpolation** trong bucket.
- Với native histogram theo **standard exponential schema**, các bucket khác zero bucket thường dùng **exponential interpolation** theo giả định phân bố chi tiết hơn.
- Với zero bucket hoặc một số bucket đặc biệt, quy tắc ước lượng có thể khác.

Do đó:

1. Hai histogram đo cùng dữ liệu nhưng có **bucket resolution khác** có thể trả p95 khác nhau.
2. Tăng `step` hay đổi độ phân giải Grafana **không thể** phục hồi độ chính xác đã mất do bucket thô.
3. Không diễn giải thay đổi p95 nhỏ hơn sai số bucket như bằng chứng chắc chắn rằng latency thực đã cải thiện.
4. Khi cần SLO gần ngưỡng chính xác, cân nhắc bucket layout phù hợp hoặc phối hợp với phép tính fraction tại threshold.

### 6.4. Trường hợp đặc biệt và giới hạn

Theo ngữ nghĩa PromQL:

- Nếu histogram không có observations phù hợp, p95 có thể là `NaN`.
- `φ < 0` trả `-Inf`; `φ > 1` trả `+Inf`; `φ = NaN` trả `NaN`.
- Native histogram có các quan sát `NaN` cần quy tắc đặc biệt; một số quantiles có thể bị lệch hoặc trả NaN và kèm info annotation.
- Incompatible bucket layouts có thể khiến phép tổng hợp không trả series cho nhóm đó kèm warning.
- `histogram_quantile(0, H)` hoặc `histogram_quantile(1, H)` là **ước lượng** min/max từ bucket distribution, không phải đòi hỏi lưu nguyên giá trị min/max của từng request.

Khi có classic bucket counts không tăng đơn điệu do dữ liệu sai, `histogram_quantile` có cơ chế hiệu chỉnh trong những tình huống nhất định và có thể phát info annotation. Đây là tín hiệu cần kiểm tra instrumentation, không phải bằng chứng có thể bỏ qua lỗi.

## 7. `histogram_fraction()`: tỷ lệ observations trong một khoảng

### 7.1. Cú pháp và ý nghĩa

```promql
histogram_fraction(
  -Inf,
  0.3,
  rate(http_request_duration_seconds[5m])
)
```

Trả một **float fraction** ước lượng nằm giữa 0 và 1 cho tỷ lệ observations có giá trị trong phạm vi ngưỡng, ở đây là request mất không quá khoảng **300 ms**. Dùng `-Inf` ở biên trái khi muốn bao gồm **tất cả giá trị thấp hơn ngưỡng**, kể cả trường hợp histogram có quan sát âm bất thường.

Nếu công cụ/phiên bản PromQL không cho phép cú pháp các giá trị đặc biệt như trên ở vị trí scalar, cần dùng biểu thức số vô hạn theo cú pháp thực tế của backend; trong Prometheus hiện hành, `-Inf` và `+Inf` là các scalar special values hợp lệ trong PromQL.

Ví dụ đổi sang phần trăm:

```promql
100 *
histogram_fraction(
  -Inf,
  0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

Nếu kết quả là 99,2 thì ước lượng **99,2% requests đạt ngưỡng 300 ms** trong cửa sổ ấy. Đây là **tỷ lệ observations**, không phải p99 và không phải số lượng request tuyệt đối.

### 7.2. Tính tỷ lệ không đạt ngưỡng (slow request ratio)

```promql
1 -
histogram_fraction(
  -Inf,
  0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

Đây là **fraction** request chậm hơn 300 ms (theo ước lượng histogram và quy tắc biên), thường dùng trong tỷ lệ vi phạm latency SLO. Nhân 100 nếu dashboard cần hiển thị %.

Trong công thức SLO chính thức, nên đảm bảo ranh giới ngưỡng và đơn vị đo phù hợp instrumentation, có đủ lưu lượng, và hiểu sai số interpolation của histogram.

### 7.3. `histogram_fraction` so với quantile

| Câu hỏi | Hàm | Ví dụ kết quả |
|---|---|---|
| “95% requests nằm dưới ngưỡng bao nhiêu giây?” | `histogram_quantile(0.95, H)` | `0.42` giây |
| “Có bao nhiêu % requests không quá 300 ms?” | `histogram_fraction(-Inf,0.3,H) * 100` | `99.2`% |
| “Có bao nhiêu requests/s?” | `histogram_count(H)` nếu H là histogram rate | `125` req/s |
| “Mean latency bao nhiêu?” | `histogram_avg(H)` | `0.13` giây |

**Quantile** đặt **fraction cố định** và tìm ngưỡng; **fraction** đặt **ngưỡng cố định** và tìm tỷ lệ.

### 7.4. Những lưu ý về bucket boundaries

Nếu ngưỡng `0.3` không trùng bucket boundary, `histogram_fraction` dùng interpolation. Sai số phụ thuộc schema và độ phân giải bucket. Với **classic histograms**, tính trực tiếp từ `_bucket{le="0.3"}` có thể đáng tin cậy hơn nếu ngưỡng đúng một bucket đã instrument, thay vì nội suy một ngưỡng tùy ý.

Với native histograms theo standard exponential buckets, observations `NaN` không nằm trong bucket bình thường; thậm chí `histogram_fraction(-Inf,+Inf,H)` có thể nhỏ hơn 1 nếu có NaN observations.

Nếu count bằng 0, fraction có thể là `NaN`; tránh biến nó thành “100% request thành công” mà không xét thiếu lưu lượng.

## 8. Độ phân tán: `histogram_stddev()` và `histogram_stdvar()`

Native histograms có các hàm:

```promql
# Ước lượng độ lệch chuẩn latency (giây)
histogram_stddev(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)

# Ước lượng phương sai latency (giây bình phương)
histogram_stdvar(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

`histogram_stddev` trả độ lệch chuẩn **ước lượng** dựa trên các bucket; `histogram_stdvar` trả phương sai. Các hàm giả định observations trong mỗi bucket có giá trị đại diện gần trung bình biên bucket (với exponential buckets dùng cách đại diện thích hợp như trung bình hình học).

| Hàm | Đơn vị với histogram đo seconds | Diễn giải |
|---|---|---|
| `histogram_avg(H)` | seconds | Trung bình latency |
| `histogram_stddev(H)` | seconds | Mức phân tán ước lượng quanh trung bình |
| `histogram_stdvar(H)` | seconds² | Phương sai ước lượng |
| `histogram_quantile(0.95,H)` | seconds | Ngưỡng p95 ước lượng |

Không dùng `stddev_over_time(H[5m])` để thay cho `histogram_stddev(H)`: `stddev_over_time` xử lý float samples theo thời gian, và **không tính trực tiếp độ lệch chuẩn của observations bên trong native histogram**.

`histogram_stddev` không thay thế quantile khi cần SLO p95/p99. Hai service có cùng mean và stddev vẫn có thể có tail distributions khác nhau.

## 9. Phép tổng hợp trên native histogram: `sum`, `avg` và các giới hạn

### 9.1. `sum by(...)`: hợp nhất phân phối

```promql
sum by (job) (
  rate(http_request_duration_seconds{environment="production"}[5m])
)
```

Đối với các histogram samples tương thích, `sum` cộng count, sum và bucket populations tương ứng. Khi các histogram có bucket layouts khác nhau nhưng **có thể chuyển đổi**, Prometheus có thể tự hòa giải chúng về một layout tương thích để tổng hợp.

Kết quả là **một histogram cho mỗi `job`**, đại diện phân phối gộp của các series trong nhóm. `sum by(job)` **không tự trả số float** mà vẫn trả histogram. Để lấy mean hoặc quantile, bọc hàm phù hợp:

```promql
histogram_quantile(
  0.99,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Quan trọng:** nếu một group chứa lẫn **float samples và histogram samples**, `sum` không thể cộng chúng như cùng một loại đo; group kết quả bị loại và có **warn-level annotation**. Không được xem việc thiếu series trên dashboard là bằng chứng job không có latency.

### 9.2. `avg by(...)`: trung bình các **histograms** theo số phần tử

```promql
avg by (job) (
  rate(http_request_duration_seconds[5m])
)
```

`avg` chia tổng histogram theo **số histogram samples trong nhóm**, tạo histogram trung bình theo các source/replica. Nó **không tương đương** “latency trung bình của tất cả requests trong job”.

Ví dụ replica A có 10 request và replica B có 990 request, lấy `avg` hai histograms coi hai replica có trọng số bằng nhau; muốn mean theo tất cả 1.000 requests, dùng `sum` histograms rồi `histogram_avg`:

```promql
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

`avg` histograms có thể phù hợp trong một số bài toán có chủ đích **lấy trung bình trên các phân phối có cùng trọng số**, nhưng thường không phải bước đúng để tính p95/mean chung từ mọi request.

### 9.3. `count`, `group`, `count_values` và sample type

```promql
# Số SERIES thuộc mỗi job tại thời điểm đánh giá.
count by (job) (http_request_duration_seconds)

# Presence của ít nhất một series trong mỗi job.
group by (job) (http_request_duration_seconds)
```

`count` và `group` dựa vào **sự tồn tại của phần tử trong vector**, không phải giá trị float/histogram của sample. Vì vậy chúng có thể dùng với histogram samples.

**Không nhầm**:

- `count by(job)(H)`: số **time series/histogram samples** trong nhóm tại một instant evaluation.
- `histogram_count(sum by(job)(H))`: tổng **số observations được chứa trong histogram** của nhóm.

Ví dụ một job có ba replicas, mỗi replica quan sát 1.000 requests:

```text
count by(job)(H) = 3
histogram_count(sum by(job)(H)) = 3000
```

Nếu `H = rate(counter_histogram[5m])` thì `histogram_count(sum by(job)(H))` mang đơn vị **observations/giây** thay vì số tích lũy.

`count_values` có thể hoạt động với histogram samples thông qua biểu diễn giá trị histogram thành nhãn chuỗi, nhưng việc gắn nguyên nội dung histogram vào label thường **không thích hợp cho dashboards quy mô lớn** vì tạo giá trị nhãn đa dạng và có thể tăng cardinality/chi phí query.

### 9.4. Những aggregators chỉ xử lý float

Theo các quy tắc PromQL native histogram hiện hành:

| Aggregator | Native histogram input? | Hành vi cần nhớ |
|---|---|---|
| `sum(v)` | **Có** | Cộng histograms tương thích; mixed float+hist trong cùng nhóm bị loại kèm warning. |
| `avg(v)` | **Có** | Trung bình histogram samples; không phải mean của mọi observations. |
| `count(v)` | **Có** | Đếm phần tử/series trong vector, không phải histogram count. |
| `group(v)` | **Có** | Trả tín hiệu hiện diện nhóm. |
| `min(v)`, `max(v)` | **Không trực tiếp** | Bỏ qua histogram samples với info annotation. |
| `topk(k,v)`, `bottomk(k,v)` | **Không trực tiếp** | Chỉ xếp hạng float samples, histogram bị bỏ qua. |
| `stddev(v)`, `stdvar(v)` | **Không trực tiếp** | Chỉ xử lý float samples. |
| `quantile(φ,v)` | **Không trực tiếp** | Quantile **giữa các phần tử float** của vector, khác quantile **bên trong histogram**. |
| `limitk`, `limit_ratio` | Có ở những phiên bản bật hàm experimental tương ứng | Lấy mẫu phần tử không phụ thuộc loại sample; **không phải** xếp hạng theo latency. |

Do đó:

```promql
# SAI MỤC ĐÍCH: topk không so sánh trực tiếp các histogram samples.
topk(5, rate(http_request_duration_seconds[5m]))

# ĐÚNG: xếp hạng các instance theo float p99.
topk(
  5,
  histogram_quantile(
    0.99,
    rate(http_request_duration_seconds[5m])
  )
)
```

Khi query có nhiều replicas, nên quyết định **xếp hạng instance hay service** trước khi thêm `sum by(...)`. Xếp hạng instance dựa p99 riêng khác xếp hạng service dựa p99 gộp.

## 10. Các phép toán số trên histogram samples

PromQL phân biệt ba tổ hợp:

1. Histogram và **scalar**.
2. Histogram sample và **float sample** thông qua vector matching.
3. Histogram sample với **histogram sample**.

### 10.1. Histogram với scalar: phép nhân và chia có chiều

Với `H` là một native histogram sample:

| Biểu thức | Hợp lệ? | Ý nghĩa |
|---|---|---|
| `H * 2` | Có | Nhân count, sum và buckets với 2. |
| `2 * H` | Có | Tương tự, nhân histogram với scalar. |
| `H / 2` | Có | Chia count, sum và buckets cho 2. |
| `2 / H` | **Không** | Histogram không thể làm mẫu số theo phép toán này. |
| `H + 2` | **Không** | Không hỗ trợ cộng một histogram với một scalar. |
| `H - 2` | **Không** | Không hỗ trợ phép trừ histogram và scalar. |
| `H % 2`, `H ^ 2` | **Không** | Modulo/lũy thừa không áp dụng trực tiếp lên histogram sample. |

Ví dụ:

```promql
# Có thể giữ histogram sample, bucket populations được chia cho 2.
rate(http_request_duration_seconds[5m]) / 2

# Tạo histogram trung gian có count/sum/buckets nhân 2.
2 * rate(http_request_duration_seconds[5m])
```

**Cảnh báo ngữ nghĩa:** nhân hoặc chia histogram với số thường **không biến đổi đơn vị giá trị quan sát**. Ví dụ nhân histogram đo giây với 1.000 **không đổi** bucket boundaries từ seconds sang milliseconds; nó nhân **số quan sát trong các bucket**, không phải kéo giãn trục giá trị latency. Muốn hiển thị p95 bằng ms, nên tính **float p95 trước** rồi nhân 1.000:

```promql
1000 *
histogram_quantile(
  0.95,
  rate(http_request_duration_seconds[5m])
)
```

Nếu nhân histogram với số âm, kết quả được xem là **gauge histogram** và có thể có bucket populations/count âm. Chỉ dùng những histograms âm ở bước trung gian có ngữ nghĩa phù hợp; đừng coi chúng là phân phối số request thực có số lần quan sát âm.

### 10.2. Histogram với histogram: chỉ cộng và trừ trực tiếp

Hai histogram samples được bắt cặp theo labels có thể:

```promql
# Hợp lệ về loại sample nếu bucket layout tương thích.
histogram_a + on (job, instance) histogram_b

histogram_a - on (job, instance) histogram_b
```

`+` cộng và `-` trừ từng bucket population, count và sum. Phép cộng hai counter histograms có thể trả counter histogram (cần chú ý thông tin reset); phép trừ luôn tạo **gauge histogram** vì giá trị thành phần có thể âm.

Những phép sau không hợp lệ khi **hai vế là histogram samples**:

```promql
# Không hỗ trợ trực tiếp giữa hai native histograms:
histogram_a * on (job, instance) histogram_b
histogram_a / on (job, instance) histogram_b
histogram_a % on (job, instance) histogram_b
histogram_a ^ on (job, instance) histogram_b
```

Với phần tử không hỗ trợ, PromQL thường **loại phần tử kết quả** và trả **info-level annotation** chứ không tự chuyển histogram sang float. Khi có nhiều series, có thể chỉ **một số phần tử bị loại**, nên rất cần xem warnings/infos và so số series trước–sau.

### 10.3. Float sample với histogram sample trong vector matching

Trong một phép toán hai instant vectors:

- `histogram * float` và `float * histogram` hợp lệ nếu match labels phù hợp.
- `histogram / float` hợp lệ, **histogram phải ở bên trái**.
- `float / histogram` và các phép số khác không được hỗ trợ trực tiếp.

Ví dụ:

```promql
# Giả sử service_weight là float Gauge, match duy nhất theo job.
rate(http_request_duration_seconds[5m])
  * on (job) group_left
service_weight
```

**Điều kiện:** bên phải `service_weight` phải có **một series cho mỗi job**, không phải nhiều record metadata trùng khóa. Đây là một phép **scale bucket populations**, không phải phép tính weighted mean latency trực tiếp. Nếu muốn áp trọng số vào observations, cần xác định công thức phân phối rõ ràng.

### 10.4. Không dùng toán tử số để “chia hai histograms” lấy ratio

```promql
# SAI: phép / giữa hai histogram samples không hỗ trợ.
successful_request_duration_seconds
/
total_request_duration_seconds
```

Nếu mục tiêu là tỷ lệ số request thành công:

```promql
histogram_count(
  sum by (job) (
    rate(successful_request_duration_seconds[5m])
  )
)
/
histogram_count(
  sum by (job) (
    rate(total_request_duration_seconds[5m])
  )
)
```

Ở đây phép chia diễn ra giữa **hai float vectors** sau `histogram_count`, vì thế có ý nghĩa tỷ lệ observations nếu hai histogram được instrument có quan hệ tập con/tập tổng, cùng đơn vị, nhãn và cửa sổ. Nếu hai metrics không có quan hệ đó, ratio dù đúng cú pháp vẫn sai nghiệp vụ.

## 11. So sánh, logic/set và các toán tử khác

### 11.1. So sánh histogram với scalar trực tiếp

```promql
# SAI: histogram samples không so sánh trực tiếp với 0.5 theo nghĩa latency.
http_request_duration_seconds > 0.5
```

Một histogram **không có giá trị scalar “0,5 giây”** để đem so sánh. PromQL không tự lấy mean/p95 của histogram khi gặp `> 0.5`; histogram sample bị loại khỏi kết quả theo ngữ nghĩa của comparison không hỗ trợ.

Đúng:

```promql
histogram_quantile(
  0.95,
  sum by (job) (rate(http_request_duration_seconds[5m]))
) > 0.5
```

### 11.2. So sánh hai histogram samples

Giữa **hai native histograms**, PromQL hỗ trợ `==` và `!=`, để kiểm tra **bằng/khác cấu trúc và nội dung histogram** (đã match theo labels). Ví dụ:

```promql
histogram_a == on (job, instance) histogram_b
```

Các toán tử `>`, `<`, `>=`, `<=` **không có thứ tự tự nhiên được PromQL định nghĩa cho hai histogram samples**; do đó không được hỗ trợ trực tiếp. Nếu cần so sánh “latency service A cao hơn service B”, hãy chuyển từng histogram thành **float statistic cùng ý nghĩa** rồi so sánh.

So sánh **float với histogram** cũng không hợp lệ; dù thêm `bool` thì mẫu không hỗ trợ vẫn bị loại. `bool` chỉ đổi cách trả 1/0 cho những **cặp đã match và hỗ trợ phép so sánh**, không tự chuyển kiểu.

### 11.3. Phép tập hợp `and`, `or`, `unless`

```promql
# Lọc histogram series theo sự tồn tại của một target đang scrape tốt:
http_request_duration_seconds
  and on (job, instance)
  (up{job="api"} == 1)
```

`and`, `or` và `unless` thao tác dựa trên **nhãn/sự tồn tại của phần tử trong vector**, không tính giá trị sample. Vì vậy các phép tập hợp hoạt động với **float và histogram samples**, với điều kiện label matching hợp lệ.

Ví dụ `and` giữ histogram sample phía trái nếu có ít nhất một phần tử phía phải match. Nó **không biến histogram thành float** và **không tự gắn các bucket thành time series riêng**.

Chú ý: `up{job="api"}` có thể đang phản ánh scrape job với labels khác với histogram metric; hãy xem thực tế nhãn `job`, `instance`, `cluster`, `namespace` trước khi đặt `on(...)`.

### 11.4. Toán tử đơn ngôi dấu trừ

```promql
-rate(http_request_duration_seconds[5m])
```

Phép trừ đơn ngôi đổi dấu mọi bucket population, count và sum, tạo **gauge histogram**. Cấu trúc này có thể hữu ích cho các phép biến đổi trung gian, nhưng histogram count âm không mô tả số request thực. Không dùng nó để “đổi chiều thời gian request” hoặc chuyển đơn vị seconds sang milliseconds.

### 11.5. Toán tử trim histogram (chủ đề nâng cao, phụ thuộc phiên bản)

Tài liệu PromQL hiện hành còn mô tả các **histogram trim operators** cho native histograms:

| Toán tử | Ý nghĩa |
|---|---|
| `H </ threshold` | Trim upper: loại các quan sát **trên** ngưỡng khỏi histogram. |
| `H >/ threshold` | Trim lower: loại các quan sát **dưới** ngưỡng khỏi histogram. |

Ví dụ minh họa:

```promql
# Giữ phần phân phối với observations ở không quá 0.3 giây.
rate(http_request_duration_seconds[5m]) </ 0.3

# Giữ phần phân phối observations từ ngưỡng 0.3 giây trở lên.
rate(http_request_duration_seconds[5m]) >/ 0.3
```

Toán tử nhận **histogram ở trái**, ngưỡng **float ở phải**; nếu ngưỡng nằm trong một bucket, việc trim có thể phải **ước lượng bằng interpolation** và cập nhật sum một cách xấp xỉ. Không nhầm trim histogram với `histogram_fraction`: trim **trả histogram**, còn fraction **trả một tỷ lệ float**.

Vì đây là tính năng nâng cao và phiên bản/backend có thể khác, trước khi dùng trên production hãy xác minh `promtool` và query engine thực tế có hỗ trợ hai token `</` và `>/`.

## 12. Hàm theo thời gian trên histogram và những trường hợp bị bỏ qua

Không phải mọi hàm `*_over_time` đều biết diễn giải một mẫu histogram có cấu trúc. Cần phân biệt **lấy histogram snapshot** với **thống kê các float values trong thời gian**.

| Hàm | Dữ liệu histogram? | Kết quả |
|---|---|---|
| `count_over_time(H[5m])` | Có | Float: **số samples** trong cửa sổ (không phải observations). |
| `present_over_time(H[5m])` | Có | Float 1 nếu series có sample trong cửa sổ. |
| `first_over_time(H[5m])` | Có | Sample đầu tiên (có thể là histogram). |
| `last_over_time(H[5m])` | Có | Sample cuối cùng (có thể là histogram). |
| `sum_over_time(H[5m])` | Có khi các samples cùng loại tương thích | Histogram là **tổng các histogram snapshots**; không phải number of requests mới. |
| `avg_over_time(H[5m])` | Có khi các samples cùng loại tương thích | Histogram trung bình qua **các sample timestamps**. |
| `min_over_time(H[5m])`, `max_over_time(H[5m])` | Không trực tiếp | Histogram samples bị bỏ qua; không tìm “histogram nhỏ nhất/lớn nhất” tự động. |
| `quantile_over_time(0.95,H[5m])` | Không trực tiếp | Chỉ xử lý **float samples theo thời gian**, không lấy p95 observations trong histogram. |
| `stddev_over_time(H[5m])` | Không trực tiếp | Không tương đương `histogram_stddev(H)`. |

Ví dụ:

```promql
# Số lần Prometheus có sample histogram trong 5 phút:
count_over_time(http_request_duration_seconds[5m])

# Số observations/s từ histogram Counter:
histogram_count(rate(http_request_duration_seconds[5m]))

# SAI MỤC ĐÍCH: không dùng quantile_over_time trên histogram-only range:
quantile_over_time(0.95, http_request_duration_seconds[5m])

# ĐÚNG: p95 của observed request durations trong cửa sổ:
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
```

`sum_over_time(H[5m])` trên các **counter histogram snapshots tích lũy** thường cộng lặp các số đếm đã tích lũy, nên **không tương đương** tổng số request mới trong năm phút. Khi mục tiêu là số observations mới, chọn `histogram_count(increase(H[5m]))`.

### 12.1. Trộn float/histogram **trong cùng một range**

Giả sử một time series thay đổi sample type khi migrate:

```text
12:00:00 → float sample
12:00:15 → float sample
12:00:30 → native histogram sample
12:00:45 → native histogram sample
```

Khi biểu thức `rate(metric[1m])` nhìn thấy **cả float và histogram** trong cửa sổ, Prometheus không thể coi chúng là cùng một kiểu Counter để tính; phần tử range đó **bị bỏ khỏi kết quả**, kèm **warn-level annotation**. Tương tự với `increase` và `delta`.

`irate`/`idelta` chú trọng **hai mẫu cuối**, nên nếu hai mẫu cuối đều là histogram, chúng có thể tính kết quả dù bên trong range có mẫu float cũ hơn. Nhưng nếu hai mẫu cuối gồm một float và một histogram, series bị loại với warning.

**Hành động:** xác định thời điểm chuyển đổi loại sample; so sánh những cửa sổ đủ ngắn chỉ chứa một kiểu; đồng thời đảm bảo dashboard theo dõi rõ series classic và native qua giai đoạn migration. Không sử dụng phép `or` một cách tùy tiện để che sự thay đổi sample type mà chưa quyết định nguồn nào là chuẩn.

### 12.2. Trộn float/histogram **trong cùng một aggregation group**

```promql
sum by (job) (
  rate(http_request_duration_seconds[5m])
)
```

Nếu group `job="api"` có một replica trả **float** và replica khác trả **histogram** tại cùng mốc đánh giá, `sum` không thể cộng hai kiểu sample. **Nhóm kết quả bị loại**, kèm warning, trong khi nhóm job khác vẫn có thể trả kết quả.

`avg by(job)` có giới hạn tương tự. Đây không phải cùng trường hợp với `histogram_avg`: hàm `histogram_avg` lấy mean **bên trong histogram sample**, còn `avg` aggregator tính trung bình các phần tử vector.

### 12.3. Các hàm bỏ qua float hoặc histogram không giống nhau

| Trường hợp | Hành vi cần nhớ |
|---|---|
| `histogram_count/sum/avg` nhận float sample | Bỏ qua float sample, không đưa vào output. |
| `min/max/topk/bottomk` nhận histogram sample | Bỏ qua histogram; có thể kèm **info annotation**. |
| `rate` trên range có mixed float và histogram | Bỏ series range đó, **warn annotation**. |
| `avg_over_time/sum_over_time` trên range mixed float/hist | Bỏ series range đó, **warn annotation**. |
| `count_over_time` trên range hỗn hợp | Đếm số sample bất kể kiểu dữ liệu. |
| `deriv` trên histogram-only range | Không trả kết quả từ histogram; chỉ tính slope trên float samples hợp lệ. |

Một truy vấn “thành công” ở HTTP/API có thể vẫn trả **warnings/infos** và một result vector thiếu nhiều phần tử. Khi giám sát production, **phải xem cả các annotation**, không chỉ kiểm tra `status="success"`.

## 13. Bucket schema và tính tương thích của phép toán

Native histogram có thể dùng **standard exponential buckets** hoặc các dạng **custom bucket boundaries (NHCB)**. Không phải mọi bucket layout đều có thể hợp nhất.

### 13.1. Khi nào Prometheus tự hòa giải buckets?

Ví dụ hai replicas cùng đo request duration nhưng có độ phân giải exponential buckets khác nhau:

```text
Replica A: exponential schema độ phân giải cao
Replica B: exponential schema độ phân giải thấp
```

Prometheus có thể chuyển chúng về một layout tương thích bằng cách **gộp bucket** để thực hiện `sum` hoặc phép toán phù hợp. Đó là lý do ta có thể viết:

```promql
sum by (job) (rate(http_request_duration_seconds[5m]))
```

mà không cần cắt thủ công từng bucket bằng `le` như classic histogram.

Tuy nhiên khi các layouts **không tương thích** (ví dụ một số tổ hợp custom boundaries khác nhau không hòa giải được), series/nhóm liên quan có thể **bị loại** và PromQL phát **warn-level annotation**.

### 13.2. Hai vấn đề riêng biệt: schema và ngữ nghĩa

**Schema tương thích** chỉ có nghĩa dữ liệu có thể được tính toán trên một bucket layout chung. Nó không đảm bảo:

- Hai histogram đo cùng loại quan sát hay cùng đơn vị.
- Hai nguồn không cùng đếm trùng một request.
- Nhãn `job` đủ phân biệt các môi trường staging/production.
- p99 sau nội suy đủ chính xác cho một ngưỡng SLO rất sát biên bucket.

Vì thế khi gộp histogram, kiểm tra **cả nội dung nghiệp vụ** và **khả năng hòa giải cấu trúc**.

### 13.3. Không cố tự xử lý bằng cách tính quantile trước rồi `sum`

Một anti-pattern:

```promql
# SAI MỤC TIÊU: cộng những p95 riêng lẻ, đơn vị vẫn là giây nhưng vô nghĩa.
sum by (job) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds[5m])
  )
)
```

Đây không phải cách tránh incompatible bucket layouts. Việc cộng các quantiles **không** khôi phục phân phối tổng. Khi cần p95 chung, phải sửa instrumentation/bucket layout hoặc giữ các phân phối riêng, chứ không thay bằng sum of quantiles.

## 14. API: nhận biết native histogram và kiểm tra warnings/infos

### 14.1. Instant query

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=http_request_duration_seconds{job="api"}'
```

Nếu datasource có native histograms và engine trả histogram sample, response `data.resultType="vector"` sẽ dùng trường **`histogram`** cho phần tử đó, thay vì `value` của float sample.

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "http_request_duration_seconds",
          "job": "api",
          "instance": "api-1:8080"
        },
        "histogram": [
          1764590400,
          {
            "count": "1000",
            "sum": "180",
            "buckets": [
              [0, "0", "0.1", "500"],
              [0, "0.1", "0.3", "400"],
              [0, "0.3", "1", "100"]
            ]
          }
        ]
      }
    ]
  }
}
```

**JSON minh họa cấu trúc**, không phải sample thực từ server. Bucket layout, biên, giá trị và timestamp chỉ giúp hình dung response; trong kết quả thực, bucket boundaries/zero bucket và dữ liệu sẽ tuân theo schema cụ thể.

Các ý quan trọng:

- `count` = số observations.
- `sum` = tổng giá trị observations.
- `buckets` = các bucket với biên và count **trong từng bucket**, khác với classic histogram `_bucket` tích lũy.
- Phần tử có sample histogram dùng trường `histogram` thay vì `value`.

### 14.2. Range query

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_request_duration_seconds{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

Kết quả `resultType="matrix"` có thể chứa `histograms` (mảng cặp timestamp/histogram) thay vì `values` (float samples). Nếu một series đổi kiểu theo thời gian, response matrix có thể có **cả hai trường** `values` và `histograms`, nhưng **mỗi timestamp chỉ có một loại sample**.

Vì vậy khi debug migration, đừng parse response chỉ bằng `.data.result[].values[]` rồi kết luận metric không có dữ liệu. Phải kiểm tra cả `histograms`.

### 14.3. Đọc `warnings` và `infos` trong API response

```bash
curl -fsSG 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_request_duration_seconds[5m]))'
```

Prometheus API có thể trả các trường cấp response như:

```json
{
  "status": "success",
  "warnings": ["Ví dụ: series bị loại do sample types/bucket layouts không tương thích"],
  "infos": ["Ví dụ: histogram samples bị bỏ qua bởi toán tử chỉ xử lý float"],
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Đây là **mô hình minh họa**, không phải nội dung thông báo nguyên văn. Trong production, hãy xem thông điệp **thực tế** của API/datasource để phân biệt:

- **Warn-level:** chẳng hạn mixed float/hist trong `rate` hoặc `sum`; incompatible histogram layouts.
- **Info-level:** một số phép toán không hỗ trợ histogram sample nên bỏ qua phần tử; một số chú thích về tính chính xác/điều chỉnh quantile.
- **Không có annotation:** vẫn có thể là vector rỗng do selector sai, target không có metric, window thiếu sample hoặc dữ liệu nằm ngoài retention.

Trong Grafana, xem **Query Inspector** hoặc truy vấn API trực tiếp khi panel không hiện kết quả. Một số frontend/backend có thể diễn giải/hiển thị warnings khác nhau.

### 14.4. Tách từng bước khi debug

```promql
# 1. Metric native gốc có tồn tại không?
http_request_duration_seconds{job="api"}

# 2. Cửa sổ có đủ samples không?
count_over_time(http_request_duration_seconds{job="api"}[5m])

# 3. Counter rate đã tạo histogram hợp lệ?
rate(http_request_duration_seconds{job="api"}[5m])

# 4. Tốc độ observations/giây có ý nghĩa?
histogram_count(
  rate(http_request_duration_seconds{job="api"}[5m])
)

# 5. Grouping có làm rơi series?
sum by (job) (
  rate(http_request_duration_seconds{job="api"}[5m])
)

# 6. Quantile/mean có giá trị float?
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Nếu bước 1 có dữ liệu mà bước 3 rỗng, hãy xem sample type transition, Counter/Gauge flavor, scrape gaps và warnings. Nếu bước 3 có dữ liệu mà bước 5 rỗng cho một job, kiểm tra bucket layouts và lẫn float/hist trong group; nếu bước 5 vẫn có histogram mà bước 6 `NaN`, có thể histogram không có observations hoặc đầu vào quantile bất thường.

## 15. Migration classic → native và NHCB

### 15.1. Đừng tự coi `_bucket` là native histogram

Metric classic thường có:

```text
http_request_duration_seconds_bucket{le="0.3",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

Native histogram được truy vấn theo **base metric name**:

```promql
http_request_duration_seconds
```

Thấy `_bucket` là dấu hiệu có **classic float bucket series**; không suy ra rằng histogram dạng native cũng đã được ingest. Khi một exporter đồng thời phát classic và native, Prometheus có thể có **hai kiểu biểu diễn** tương ứng; cần tránh **double count** nếu query kết hợp nhầm.

### 15.2. Native Histogram with Custom Boundaries (NHCB)

Một số pipeline có thể chuyển classic histogram thành **Native Histogram with Custom Bucket boundaries (NHCB)**. Sau khi ingest thành **native histogram sample**, có thể dùng:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

thay cho cách xử lý `_bucket{le=...}`. Tuy nhiên NHCB dùng custom boundaries, nên cần xem bucket layouts của những nguồn khác nhau có tương thích khi gộp không. Không phải mọi histogram có custom boundaries khác nhau đều hòa giải được.

### 15.3. Chuyển đổi theo phiên bản và storage

Khi nâng cấp, kiểm tra:

1. Instrumentation/client library phát native histogram hay chỉ classic?
2. Scrape protocol/Content-Type có được Prometheus chấp nhận?
3. Prometheus version/feature flags/storage backend có hỗ trợ ingest native histograms không?
4. Remote write, federation hoặc query frontend có truyền được histogram samples đầy đủ không?
5. PromQL queries có đang dùng `_bucket` và `le` theo schema classic?
6. Recording rules có được cập nhật để không vừa đếm classic vừa đếm native?
7. Những time windows tại thời điểm migration có trộn float/native không?
8. Bucket layout giữa các services/replicas có thể tổng hợp được không?

Với OTel, cần phân biệt conversion giữa **explicit bucket histograms** và **exponential histograms**. Việc map sang classic, NHCB hay native exponential histogram phụ thuộc exporter/collector và backend.

Không khẳng định mọi phiên bản Prometheus đều đòi một feature flag giống nhau; tài liệu và cơ chế hỗ trợ đã tiến hóa theo phiên bản. Hãy dùng checklist trên để kiểm chứng cấu hình triển khai thực tế.

## 16. Dashboard, recording rules và alerting rules với native histogram

### 16.1. Bốn panel có ý nghĩa nghiệp vụ khác nhau

Giả sử hệ thống đã instrument `http_request_duration_seconds` native counter histogram, với labels `job`, `instance`, `environment` và mỗi request được tính đúng một lần.

| Panel | Câu hỏi | PromQL lõi |
|---|---|---|
| Throughput | Bao nhiêu request/giây? | `histogram_count(sum by(job)(rate(H[5m])))` |
| Average latency | Request trung bình bao nhiêu giây? | `histogram_avg(sum by(job)(rate(H[5m])))` |
| p95 latency | 95% requests nằm dưới ngưỡng nào? | `histogram_quantile(0.95,sum by(job)(rate(H[5m])))` |
| Good fraction | Bao nhiêu fraction requests ≤300 ms? | `histogram_fraction(-Inf,0.3,sum by(job)(rate(H[5m])))` |

Trong bảng, `H` chỉ là ký hiệu thay cho tên metric thật; **không có PromQL macro `H` tự động**. Khi copy vào dashboard, phải thay `H` bằng biểu thức hoặc recording rule có thật.

### 16.2. Recording rule cho histogram tốc độ theo job

Nếu nhiều dashboard liên tục chạy cùng biểu thức `sum by(job)(rate(H[5m]))`, có thể tạo recording rule để lưu **histogram tốc độ đã tổng hợp**:

```yaml
groups:
  - name: native-histogram-distribution.rules
    interval: 1m
    rules:
      - record: job:http_request_duration_seconds:rate5m
        expr: |
          sum by (job) (
            rate(http_request_duration_seconds{
              environment="production"
            }[5m])
          )

      - record: job:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            job:http_request_duration_seconds:rate5m
          )

      - record: job:http_request_duration_seconds:good_fraction_5m
        expr: |
          histogram_fraction(
            -Inf, 0.3,
            job:http_request_duration_seconds:rate5m
          )
```

**Ý nghĩa từng rule:**

- Rule đầu có thể lưu **native histogram sample** (không phải chỉ float) nếu query engine và storage hỗ trợ recording histogram.
- Rule p95 lưu **float seconds** sau khi `histogram_quantile`.
- Rule good_fraction lưu **float fraction 0–1** sau khi `histogram_fraction`.

Việc ghi lại histogram có thể giảm tính toán của các query downstream nhưng cũng có chi phí TSDB. Nếu ghi histogram aggregate và đồng thời giữ dữ liệu gốc, chi phí lưu trữ tăng; cân bằng với nhu cầu query dài hạn và chính sách retention.

Nếu cần phân tách các môi trường, không bỏ `environment` khỏi output một cách vô ý. Rule trên lọc cố định production; vì vậy tên rule hoặc label naming phải phản ánh rõ phạm vi của nó khi tồn tại nhiều source dữ liệu. Khi cần toàn bộ environments, dùng `sum by(job,environment)` phù hợp thay vì cộng lẫn chúng.

### 16.3. Alert p95 latency vượt 500 ms

```yaml
groups:
  - name: api-latency.rules
    rules:
      - alert: ApiP95LatencyHigh
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (job) (
                rate(http_request_duration_seconds{
                  environment="production"
                }[5m])
              )
            ) > 0.5
          )
          and on (job)
          (
            histogram_count(
              sum by (job) (
                rate(http_request_duration_seconds{
                  environment="production"
                }[5m])
              )
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "p95 latency cao trên job {{ $labels.job }}"
          description: "p95 > 500 ms với lưu lượng > 1 request/giây."
```

Vế thứ nhất kiểm tra p95 (đơn vị **seconds**); vế thứ hai là điều kiện có lưu lượng tối thiểu để tránh đánh giá nhiễu khi gần như không có requests. Ngưỡng `1` đơn vị requests/giây chỉ là ví dụ: cần thay theo hệ thống và SLO thực tế. `for: 10m` yêu cầu điều kiện duy trì liên tục qua các lần đánh giá rule.

**Không** dùng:

```promql
# Sai: histogram không phải float latency để so với 0.5.
http_request_duration_seconds > 0.5
```

Một cảnh báo SLO chuẩn thường xét thêm burn rate, cửa sổ dài/ngắn và error budget; ví dụ trên chỉ minh họa **cách chuyển histogram thành float rồi so ngưỡng**.

### 16.4. Alert tỷ lệ request chậm theo threshold

```promql
1 -
histogram_fraction(
  -Inf,
  0.3,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
> 0.01
```

Điều kiện ước lượng **hơn 1% requests chậm hơn ngưỡng 300 ms**; khác với “p99 > 300 ms” trong một vài trường hợp biên, và vẫn chịu sai số bucket interpolation. Cần kết hợp điều kiện lưu lượng tối thiểu và thời gian `for` thích hợp.

### 16.5. Top 5 service p99 cao nhất

```promql
topk(
  5,
  histogram_quantile(
    0.99,
    sum by (job) (
      rate(http_request_duration_seconds{
        environment="production"
      }[5m])
    )
  )
)
```

`topk` nhận **float p99 values**, nên hợp lệ. Đối với **range query**, nhóm Top 5 **được chọn lại ở mỗi evaluation timestamp**, do đó toàn biểu đồ có thể có **hơn năm đường** khi các service thay đổi thứ hạng. Dùng bảng **instant query** nếu mục tiêu là xếp hạng hiện tại, hoặc thiết kế cách cố định membership riêng nếu muốn chỉ vẽ năm service.

### 16.6. Kiểm tra rules file

```bash
promtool check rules /etc/prometheus/rules/native-histogram.yml
```

Sau khi file rules được khai báo qua `rule_files`, nạp lại Prometheus và kiểm tra trang Rules/Alerts, dữ liệu recording metric, thời gian evaluation, warnings/infos và số series tạo ra. **Ví dụ không có nghĩa rule đã được chạy hoặc xác minh trên server của người học.**

## 17. Chi phí truy vấn, bucket resolution và cardinality

### 17.1. Native histogram tiết kiệm series không có nghĩa miễn phí

So sánh khái niệm:

- **Classic:** mỗi bộ nhãn có nhiều series float `_bucket{le}` cộng thêm `_sum` và `_count`.
- **Native:** mỗi bộ nhãn có một series histogram, nhưng mỗi sample chứa **nhiều bucket populations** và metadata schema.

Native histogram có thể giảm cardinality so với classic vì không cần một series cho mỗi `le`, nhưng chi phí **bytes/sample, compression, CPU, remote write và query** vẫn phụ thuộc schema/bucket resolution, số buckets thực và lượng series.

Nếu metric có nhãn `user_id` hoặc `request_id` thay đổi trên mỗi request, native histogram **không sửa** vấn đề cardinality theo bộ nhãn. Vẫn nên dùng những chiều nhãn hữu hạn, ví dụ `route="/orders/{id}"` thay vì một URL chứa ID thật.

### 17.2. Độ phân giải bucket ảnh hưởng precision

Bucket resolution cao hơn có thể mang nhiều thông tin chi tiết hơn về phân phối, đồng thời tăng storage và CPU. Bucket layout thô hơn thường rẻ hơn nhưng có thể khiến p95/fraction quanh threshold SLO sai số lớn.

Điều cần quản lý:

1. Chọn bucket resolution hợp lý theo đơn vị quan sát và SLO.
2. Cân nhắc chi phí ingest/remote write của native histogram trên nhiều series.
3. Khi gộp nhiều replicas, xác minh bucket layouts tương thích.
4. Kiểm tra p95/p99 và fraction với kiểm thử latency có phân phối biết trước khi cần độ chính xác cao.
5. Khi giảm query step để lấy thêm điểm Grafana, đừng kỳ vọng nó làm tăng bucket resolution.

### 17.3. Các truy vấn đắt thường gặp

```promql
histogram_quantile(
  0.99,
  sum by (job, route) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Nếu `route` có hàng nghìn giá trị, query phải rate/merge rất nhiều histogram samples và xuất nhiều p99 series. `topk(5,...)` ở ngoài có thể giảm số series **đầu ra**, nhưng không làm engine bỏ qua việc tính tất cả ứng viên phù hợp. Dùng route templates, selectors hẹp, recording rules và step phù hợp khi truy vấn lịch sử dài.

### 17.4. Khi nào nên giữ classic và native song song?

Trong thời gian migration, có thể duy trì hai biểu diễn nếu có mục tiêu chuyển đổi rõ ràng và kiểm tra kết quả:

- Kiểm tra quantile và fraction giữa hai biểu diễn trong cùng khoảng.
- Đối chiếu volume, CPU/bytes và query latency.
- Không cộng đồng thời classic buckets và native samples như thể đó là hai nhóm request khác nhau.
- Có thời điểm cắt chuyển dashboards/recording rules và kế hoạch rollback.
- Xác nhận mọi thành phần trong pipeline hỗ trợ lưu trữ/vận chuyển histogram.

Việc để hai biểu diễn chạy vĩnh viễn có thể tăng đáng kể chi phí ingest và gây khó hiểu cho người vận hành.

## 18. Các lỗi thường gặp và trình tự chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| `histogram_quantile` trả rỗng với metric base name | Base metric không có native histogram; chỉ có classic `_bucket` | Kiểm tra response API, metric exposition và ingestion. Dùng query classic có `le` nếu cần. |
| Query classic dùng `sum by(job)` trả p95 `NaN` | Đã bỏ `le` trước `histogram_quantile` | Dùng `sum by(job,le)(rate(..._bucket[5m]))`. |
| Query native dùng `sum by(job,le)` tạo kết quả lạ | Native histogram không sử dụng `le` để biểu diễn bucket | Dùng `sum by(job)(rate(base_metric[5m]))`. |
| `topk(5, rate(H[5m]))` thiếu các histogram | `topk` chỉ xếp hạng float samples | Chuyển `H` thành float p95/mean/count/fraction trước. |
| `H > 0.5` không xuất histogram series | So sánh histogram với scalar không hợp lệ | Dùng `histogram_quantile`/`histogram_avg` trước khi so ngưỡng. |
| `H / H` không có kết quả | Chia trực tiếp hai histogram samples không hỗ trợ | Chuyển thành float `histogram_count`/`histogram_sum` theo câu hỏi. |
| `2 / H` không có kết quả | Phép chia histogram chỉ hợp lệ khi histogram ở vế trái | Dùng `H / 2` nếu đúng nghĩa scale populations. |
| `sum by(job)(rate(H[5m]))` mất một nhóm job | Mixed float/hist trong nhóm hoặc bucket layouts không tương thích | Kiểm tra API warnings, sample type, replicas, schema. |
| `rate(H[5m])` mất một series sau deploy | Cùng range có float và histogram samples khi migration, hoặc thiếu mẫu | Query tại timestamp cụ thể, thu hẹp window, xem warnings. |
| `histogram_avg` trả `NaN` hoặc không hữu hạn | Có thể không có observations mới hoặc dữ liệu bất thường | Xem `histogram_count(rate(H[5m]))` và raw samples. |
| p95 từng replica khác p95 chung | Các phân phối/volumes khác nhau | `sum by(job)(rate(H[5m]))` trước `histogram_quantile`. |
| p95 thay đổi khi đổi schema | Nội suy phụ thuộc bucket resolution/layout | Kiểm tra thay đổi bucket schema và yêu cầu độ chính xác SLO. |
| Fraction bất ngờ không bằng 100% khi dùng ±Inf | Có thể có NaN observations theo schema | Xem histogram spec và warnings/infos. |
| `count(H)` và `histogram_count(H)` rất khác | Một hàm đếm series, hàm kia đếm observations | Chọn đúng khái niệm và đơn vị. |
| `sum_over_time(H[5m])` trả count rất lớn | Cộng nhiều snapshots Counter đã tích lũy | Dùng `histogram_count(increase(H[5m]))` để đếm observations mới. |
| Grafana không vẽ trực tiếp histogram native | Visualization hoặc datasource chưa hỗ trợ mẫu có cấu trúc | Truy vấn `histogram_count/avg/quantile/fraction` thành float rồi vẽ. |
| Query chạy được nhưng không thấy warning trên panel | Frontend ẩn hoặc tóm tắt infos/warnings | Dùng HTTP API, kiểm tra payload và version. |
| Query quá chậm dù giảm số output bằng Top 5 | Engine vẫn tính rất nhiều histogram đầu vào | Hạn chế nhãn, tổng hợp đúng, recording rules và step hợp lý. |

### 18.1. Quy trình gỡ lỗi bảy bước

1. **Xác định tên và loại metric:** base metric native hay `*_bucket` classic? Sample là Counter hay Gauge?
2. **Kiểm tra raw samples:** instant query có trả `histogram` hay float `value`? Range có `histograms`/`values` nào?
3. **Kiểm tra cửa sổ:** `count_over_time(H[window])` có đủ ít nhất hai samples để `rate`/`increase` hoạt động không?
4. **Rate trước:** tính `rate(H[5m])` riêng từng series; xem reset behavior, mixed sample warnings và scrape gaps.
5. **Aggregate sau:** dùng `sum by(job)` trên rate histogram, xác nhận bucket layouts và sample types tương thích.
6. **Chuyển sang float:** kiểm tra `histogram_count`, `histogram_avg`, `histogram_quantile`, `histogram_fraction`; so đơn vị, sample count và NaN.
7. **Đối chiếu dashboard/rules:** selectors, step, env/cluster/instance, recording rules và API warnings/infos; không bỏ qua series đã biến mất.

### 18.2. Mẫu query để tự kiểm tra từng kết quả

```promql
# Có bao nhiêu native histogram series trong từng job?
count by (job) (http_request_duration_seconds)

# Số raw samples của từng histogram series trong 5 phút?
count_over_time(http_request_duration_seconds[5m])

# Tốc độ observations mới tính trên từng series?
histogram_count(rate(http_request_duration_seconds[5m]))

# Tốc độ observations/s tính cả job?
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)

# Mean latency giây (của cả job)?
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)

# p95 latency giây của cả job?
histogram_quantile(
  0.95,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)

# Good fraction không quá 300 ms?
histogram_fraction(
  -Inf, 0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

## 19. Bài thực hành có lời giải

**Bối cảnh:** một service được instrument native counter histogram tên `http_request_duration_seconds`. Metric có các nhãn `job`, `instance` và `route`; mọi duration đều tính bằng **giây**. Trừ khi được ghi khác đi, giả định dữ liệu được scrape đầy đủ, histogram layouts tương thích và không có mixed sample types.

### 19.1. Bài 1 — biết count và sum, tính mean

Trong cửa sổ đo có 1.000 observations với tổng duration là 180 giây. Mean latency bằng bao nhiêu?

**Đáp án:** `180 / 1000 = 0.18` giây = **180 ms**. Trong PromQL:

```promql
histogram_avg(rate(http_request_duration_seconds[5m]))
```

hoặc `histogram_sum(rate(H[5m])) / histogram_count(rate(H[5m]))` với `H` thay bằng metric thật. **Không** kết luận p95 cũng bằng 180 ms.

### 19.2. Bài 2 — throughput đúng từ native Counter

Số observations mới trong năm phút là 600 và tốc độ tương đối đều. Giá trị `histogram_count(rate(H[5m]))` xấp xỉ bao nhiêu?

**Đáp án:** **2 observations/giây** (`600 / 300`), ngoài ra `rate` thực tế xử lý reset và ngoại suy theo timestamp samples. Với count của **toàn job**:

```promql
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

### 19.3. Bài 3 — native p95 theo service

Viết p95 duration cho mỗi `job`, từ nhiều `instance`.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Không cần nhãn `le` vì đây là native histogram.

### 19.4. Bài 4 — classic p95 có gì khác?

Giả sử metric gốc là **classic histogram**. Hãy viết lại bài 3.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`le` là biên trên của classic bucket và **phải được giữ** trong aggregation.

### 19.5. Bài 5 — mean chung từ hai replicas

Replica A ghi 10 observations với tổng duration 1 giây; replica B ghi 990 observations với tổng duration 495 giây. Trung bình mọi request của service là bao nhiêu?

**Đáp án:** `(1+495)/(10+990) = 0.496` giây. Không lấy trung bình đơn giản `(0.1+0.5)/2 = 0.3`, vì số quan sát khác nhau.

Viết PromQL:

```promql
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

### 19.6. Bài 6 — fraction và số request vi phạm SLO

`histogram_fraction(-Inf,0.3,H)` trả `0.992`, với `H` đã là histogram rate gộp theo service. Có thể kết luận gì?

**Đáp án:** ước lượng **99,2% observations có duration không quá 300 ms**; tỷ lệ vượt ngưỡng khoảng **0,8%** (`1 − 0.992 = 0.008`). Để biết số request chậm **mỗi giây**, nhân fraction xấu với `histogram_count(H)`:

```promql
(
  1 - histogram_fraction(
    -Inf, 0.3,
    sum by (job) (rate(http_request_duration_seconds[5m]))
  )
)
*
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

Kết quả vẫn là ước lượng, do nội suy ở boundary nếu threshold không khớp bucket.

### 19.7. Bài 7 — nhận diện phép toán histogram–scalar

Chọn các phép toán hợp lệ trên histogram sample `H` và scalar `2`:

```text
H * 2
2 * H
H / 2
2 / H
H + 2
H ^ 2
```

**Đáp án:** **ba phép đầu tiên** hợp lệ (`H*2`, `2*H`, `H/2`). Những phép còn lại không hỗ trợ histogram với scalar. Nhân bucket populations **không đổi biên bucket seconds sang milliseconds**.

### 19.8. Bài 8 — histogram–histogram

Khi hai histogram samples có nhãn match và bucket layouts tương thích, những phép nào hỗ trợ trực tiếp: `+`, `-`, `*`, `/`?

**Đáp án:** chỉ **`+` và `-`**. `-` trả gauge histogram; `+` trên counter histograms yêu cầu chú ý resets/counter flavor, đặc biệt khi gộp các replica. Nếu mục tiêu là gộp phân phối Counter theo job, thường **rate trước rồi sum**.

### 19.9. Bài 9 — tại sao `topk(5,H)` rỗng?

`H` là instant vector chỉ chứa native histogram samples. Tại sao `topk(5,H)` không trả những histograms có p99 cao nhất?

**Đáp án:** `topk` chỉ xử lý **float samples**. Cần trích xuất giá trị so sánh, ví dụ:

```promql
topk(
  5,
  histogram_quantile(
    0.99,
    rate(http_request_duration_seconds[5m])
  )
)
```

Đây là Top 5 **series theo p99**, không nhất thiết Top 5 **service** nếu chưa tổng hợp replica.

### 19.10. Bài 10 — sự khác nhau giữa count và histogram_count

Job api có 3 histogram series, mỗi series có 1.000 observations tích lũy. `count by(job)(H)` và `histogram_count(sum by(job)(H))` lần lượt bằng bao nhiêu?

**Đáp án:** `3` time series và `3000` observations. Hai phép đo hoàn toàn khác nhau. Nếu `H=rate(counter_hist[5m])` thì `histogram_count(H)` đo observations **mỗi giây**, không phải số observations tích lũy.

### 19.11. Bài 11 — mix float/histogram trong cùng cửa sổ

Một series có raw samples `float, float, native histogram, native histogram` trong 1 phút do migration. Khi chạy `rate(metric[1m])`, điều gì có thể xảy ra?

**Đáp án:** range chứa **hai kiểu sample**; `rate` không trả phần tử cho series đó và có **warn-level annotation**. Khi chỉ hai mẫu cuối đều native histogram, `irate` có thể hoạt động theo quy tắc hai mẫu cuối, nhưng vẫn cần đảm bảo đó là Counter histogram và có dữ liệu đủ tươi.

### 19.12. Bài 12 — mix float/histogram trong aggregation

Trong một `job`, hai replica của cùng metric lần lượt trả float và histogram samples. Điều gì xảy ra với:

```promql
sum by (job) (some_metric)
```

**Đáp án:** nhóm `job` đó **không thể cộng hai kiểu sample**, nên phần tử output bị loại và phát **warn-level annotation**. Kiểm tra các series thành viên, sample type và migration. Không sửa bằng cách dùng `max` tùy tiện vì `max` chỉ xử lý float và sẽ loại histograms.

### 19.13. Bài 13 — hàm `quantile_over_time` có tính p95 histogram không?

```promql
quantile_over_time(0.95, http_request_duration_seconds[5m])
```

**Đáp án:** không. Hàm này xử lý các **float samples theo thời gian**, không tự đọc buckets của native histogram để tính p95 observations. Dùng:

```promql
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
```

### 19.14. Bài 14 — histogram count rate hay histogram sum rate?

Một native counter histogram đo thời gian request theo giây. Trong hai truy vấn:

```promql
histogram_count(rate(http_request_duration_seconds[5m]))

histogram_sum(rate(http_request_duration_seconds[5m]))
```

Truy vấn nào trả **requests/s**?

**Đáp án:** `histogram_count(rate(...))` trả observations/giây. `histogram_sum(rate(...))` trả **tổng giây latency tích lũy trên mỗi giây tường**, không phải mean latency và cũng không phải requests/s.

### 19.15. Bài 15 — phiên bản và toán tử trim

Một backend PromQL-compatible báo parse error khi dùng `H </ 0.3`, nhưng các hàm `histogram_count` và `histogram_quantile` vẫn chạy. Có thể kết luận native histogram không được hỗ trợ không?

**Đáp án:** không. Các **toán tử histogram trim** có mức hỗ trợ khác tùy phiên bản/backend. Có thể engine hỗ trợ native histograms và các hàm phổ biến nhưng chưa hỗ trợ `</`/`>/`. Kiểm tra version và tính năng của backend; dùng `histogram_fraction`/`histogram_quantile` khi chúng đáp ứng đúng câu hỏi nghiệp vụ.

### 19.16. Bài 16 — đánh giá độ chính xác p95

Hai replica cùng đo request latency nhưng bucket layouts khác độ phân giải. Kết quả p95 sau khi gộp khác p95 trước khi migrate. Có thể khẳng định hiệu năng ứng dụng đã thay đổi đúng bằng mức lệch đó không?

**Đáp án:** không. p95 là **ước lượng từ buckets**, có thể đổi khi schema, độ phân giải hoặc cách interpolation đổi. Cần so raw/ground truth nếu có, kiểm tra bucket layouts và khoảng thời gian so sánh trước khi quy kết sự thay đổi là do ứng dụng.

### 19.17. Bài 17 — raw native histogram response không có `values`

Một script API chỉ đọc `.data.result[].values[]`. Sau khi instrument native histogram, script ghi “không có dữ liệu”. Lỗi có thể nằm ở đâu?

**Đáp án:** native histogram range responses có thể dùng **`histograms`**, còn float responses dùng `values`. Cần parse cả hai trường và kiểm tra `warnings`, `infos`; không kết luận ngay là scrape/ingest thất bại.

### 19.18. Bài 18 — viết alert đúng sample type

Viết PromQL kiểm tra **p95 latency theo job > 0.5 giây**, đồng thời chỉ xét job có **trên 1 request/giây**.

**Lời giải:**

```promql
(
  histogram_quantile(
    0.95,
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 0.5
)
and on (job)
(
  histogram_count(
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 1
)
```

Vế trái và phải đều là float instant vectors theo `job`, nên có thể lọc bằng phép tập hợp `and on(job)`. Đây chỉ là biểu thức điều kiện; cần rule `for`, severity, action, SLO và dữ liệu thực tế để xây cảnh báo vận hành.

### 19.19. Lab tự thực hiện trên Prometheus

1. Xác nhận có một native histogram thật trong TSDB hoặc môi trường lab; không thử trên classic `*_bucket` rồi kết luận các hàm native hỏng.
2. Chạy instant query trực tiếp với base metric và xem response có trường `histogram`.
3. Chạy `count_over_time(H[5m])` để xác nhận số samples; đối chiếu `up` và scrape interval.
4. Chạy `rate(H[5m])`; sau đó thử `histogram_count(rate(H[5m]))` và `histogram_sum(rate(H[5m]))`.
5. Tính `histogram_avg(rate(H[5m]))` rồi kiểm tra bằng phép chia `histogram_sum / histogram_count`.
6. So sánh `histogram_quantile(0.50,...)`, `histogram_quantile(0.95,...)` và `histogram_quantile(0.99,...)`; hiểu đây là **các quantiles ước lượng**.
7. Đổi ngưỡng `histogram_fraction(-Inf,0.2,...)` thành `0.3`, giải thích vì sao good fraction thay đổi.
8. Gộp nhiều instances bằng `sum by(job)(rate(H[5m]))` rồi kiểm tra p95/mean/service-level throughput.
9. Thử một toán tử **hợp lệ** như `H / 2` và một toán tử **không hợp lệ** như `H + 2` trong lab; xem infos/warnings.
10. So sánh đúng cùng khoảng dữ liệu giữa classic và native nếu hệ thống đang migration; kiểm tra schema/bucket resolution.
11. Thử làm một panel Grafana hiển thị p95, good fraction, mean và throughput; xác nhận đơn vị hiển thị (s, ms, %, req/s) đúng.
12. Với alert thử nghiệm, dùng dữ liệu giả lập/nhánh lab, kiểm tra khi count gần 0, p95 NaN và không có raw samples.

**Tiêu chí hoàn thành:** giải thích được kiểu **histogram sample** so với float, thao tác **rate → sum → histogram function**, phân biệt count/sum/avg/quantile/fraction, nhận biết toán tử không hỗ trợ, theo dõi warnings/infos và giải thích được những giới hạn của p95/fraction khi bucket layout thay đổi.

## 20. Checklist ghi nhớ

- [ ] Biết metric đang là **classic float buckets** hay **native histogram sample**; không viết `le` cho native `sum by(job)`.
- [ ] Với **counter histogram**, `rate` trước `sum` để xử lý Counter reset của từng series.
- [ ] `histogram_count` đo **số observations**, khác `count` đo **số series**.
- [ ] `histogram_sum` đo tổng giá trị observations; `histogram_avg` trả **sum/count** với đơn vị của quan sát gốc.
- [ ] `histogram_quantile(φ,H)` trả **quantile ước lượng** theo bucket interpolation; không cộng/trung bình p95 của các replicas để tìm p95 service.
- [ ] `histogram_fraction(lower,upper,H)` trả **fraction**, cần nhân 100 để thành %; ngưỡng nằm giữa buckets có sai số interpolation.
- [ ] `histogram_stddev` và `histogram_stdvar` là thống kê phân phối bên trong histogram, khác các hàm `*_over_time` chỉ tính từ float samples.
- [ ] `sum` và `avg` aggregator có thể làm việc với native histograms tương thích; nhưng **mixed float/hist trong một group** dẫn đến phần tử bị loại kèm warning.
- [ ] `topk`, `bottomk`, `min`, `max` và `quantile` aggregator **không so sánh histogram samples trực tiếp**; chuyển thành float statistic đúng nghĩa trước.
- [ ] Với histogram–scalar: `H * c`, `c * H` và `H / c` là các phép chính; **`c / H` không được hỗ trợ**.
- [ ] Với histogram–histogram: `+` và `-` hợp lệ khi layouts tương thích; `==`/`!=` hỗ trợ so sánh, các phép so sánh thứ tự không hỗ trợ.
- [ ] Phép tập hợp `and`/`or`/`unless` theo label matching có thể dùng với histogram samples mà không cần chuyển thành float.
- [ ] Toán tử histogram trim `</`/`>/` và một số tính năng khác cần kiểm tra hỗ trợ theo phiên bản/backend trước khi dùng.
- [ ] Nếu query mất series, kiểm tra **cả `warnings`/`infos`**, sample types, dữ liệu mixed trong cửa sổ và bucket schema compatibility.
- [ ] Khi đọc API: `value`/`values` cho float; `histogram`/`histograms` cho native histogram.
- [ ] Native histograms có thể giảm số series so với classic nhiều buckets, nhưng không tự giải quyết label cardinality và chi phí ingest/remote write.
- [ ] Dashboard/alert phải nêu rõ **đơn vị**, **cửa sổ**, **mức lưu lượng tối thiểu**, **SLO threshold**, **schema resolution** và **phạm vi nhóm/cluster**.

## 21. Tài liệu tham khảo chính thức

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `delta`, `idelta`, `histogram_avg`, `histogram_count`, `histogram_sum`, `histogram_fraction`, `histogram_quantile`, `histogram_stddev`, `histogram_stdvar` và các hàm theo thời gian.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic/comparison/set operators trên histogram, aggregators `sum`/`avg`, `topk`, scalar direction và histogram trim operators.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types, counter/gauge histograms, bucket layout reconciliation và ngữ nghĩa thời gian.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): dạng response `histogram`/`histograms`, `warnings`/`infos`, instant/range queries và cách đọc sample native.
- [Prometheus — Native Histogram specification](https://prometheus.io/docs/specs/native_histograms/): cấu trúc sample, bucket schema, khả năng chuyển đổi layouts, counter/gauge flavor, và những điều kiện tương thích.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): độ chính xác của bucket interpolation, tính trung bình/quantile, classic/native/NHCB và sự khác nhau giữa các mục tiêu phân phối.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): ghi trước biểu thức histogram/float đã tổng hợp và tần suất đánh giá.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, annotations và cách đánh giá cảnh báo.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): quy ước units/labels và kiểm soát cardinality.
