# Subquery: cửa sổ bên ngoài, bước đánh giá bên trong và chi phí thực hiện

Trong PromQL, nhiều bài toán cần nhìn **diễn biến của kết quả một phép tính**, không chỉ các samples gốc. Chẳng hạn, muốn biết **tốc độ request cao nhất trong một giờ**, ta có thể tính `rate(http_requests_total[5m])` nhiều lần trong một giờ rồi lấy giá trị lớn nhất. Nếu chỉ viết `rate(http_requests_total[1h])`, kết quả lại là **tốc độ trung bình của cả giờ**, không phải đỉnh lưu lượng. **Subquery** cho phép nhúng chuỗi lần đánh giá đó vào một biểu thức PromQL duy nhất.

Bài thuộc chương **Thời gian truy vấn** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Khi vận hành Prometheus từ scrape/discovery/relabeling đến PromQL, recording/alerting rules, TSDB và Grafana, subquery rất hữu ích nhưng dễ gây hiểu nhầm về **cửa sổ thời gian, độ phân giải và chi phí thực thi**. Một subquery viết đúng cú pháp vẫn có thể làm dashboard rất chậm, vượt giới hạn truy vấn hoặc cho ra số liệu khác với ý định nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện cú pháp `<instant_query>[<range>:<resolution>]` và vì sao subquery trả về **range vector**.
2. Phân biệt **cửa sổ hàm bên trong** (ví dụ `[5m]` của `rate`), **cửa sổ subquery bên ngoài** (`[1h:1m]`) và **step của truy vấn đồ thị** (`query_range`).
3. Mô tả các mốc đánh giá của biểu thức con, cơ chế **căn chỉnh bước độc lập**, cách tính resolution mặc định và ảnh hưởng của dữ liệu thiếu/staleness.
4. Viết query tìm **maximum/average/p95 của một chuỗi rate**, không nhầm với rate trung bình một giờ hay p95 độ trễ request.
5. Sử dụng `offset`, `@` và subquery lồng nhau khi thực sự cần; xác định phạm vi dữ liệu quá khứ phải đọc.
6. Ước lượng chi phí theo số series, range, resolution và số lần đánh giá bên ngoài; hiểu tác dụng của recording rules và nhãn lọc trước aggregate.
7. Kiểm chứng kết quả bằng Prometheus Expression Browser/HTTP API, dùng Grafana hợp lý và chẩn đoán lỗi “no data”, query timeout hoặc `too many samples`.

## 2. Ôn lại instant vector, range vector và thời điểm đánh giá

Prometheus lưu các samples của cùng một time series theo timestamp. Với một thời điểm đánh giá `T`, các dạng biểu thức cho ra loại dữ liệu khác nhau:

| Biểu thức | Kiểu kết quả | Ý nghĩa tại `T` |
|---|---|---|
| `http_requests_total{job="api"}` | Instant vector | Một sample phù hợp gần `T` cho mỗi series còn hiện hành, trong giới hạn lookback/staleness |
| `http_requests_total{job="api"}[5m]` | Range vector | Các samples gốc của mỗi series trong cửa sổ từ `T−5m` đến `T` |
| `rate(http_requests_total{job="api"}[5m])` | Instant vector | Một tốc độ tăng Counter/giây **ước lượng trên 5 phút** cho mỗi series tại `T` |
| `rate(http_requests_total{job="api"}[5m])[1h:1m]` | Range vector | **Một chuỗi các giá trị rate** được tính tại nhiều mốc trong giờ vừa qua, cách nhau 1 phút |
| `max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m])` | Instant vector | Giá trị rate lớn nhất trong các mốc subquery có kết quả |

**Phân biệt ngay:** range selector `metric[5m]` lấy các **samples được lưu sẵn**, còn subquery `expression[1h:1m]` phải **thực thi expression nhiều lần** trên các mốc thời gian nội bộ. Chúng đều tạo range vector, nhưng nguồn dữ liệu và chi phí có thể khác nhau rất lớn.

Một query instant tại `T` tạo kết quả ở một thời điểm. Một query_range bên ngoài yêu cầu tính một biểu thức tại nhiều thời điểm `T₀, T₀+step, ..., T₁`. Nếu biểu thức chứa subquery, mỗi thời điểm ngoài có thể cần cả một **cửa sổ lịch sử của kết quả bên trong**.

## 3. Cú pháp chính xác của subquery

Mẫu tổng quát:

```text
<instant_query>[<range>:<resolution>]
```

Các modifier thời gian có thể đi sau subquery:

```text
<instant_query>[<range>:<resolution>] [@ <timestamp>] [offset <duration>]
```

Ví dụ phổ biến trong tài liệu chính thức:

```promql
rate(http_requests_total[5m])[30m:1m]
```

Đọc từ **trong ra ngoài**:

1. `http_requests_total[5m]`: tại mỗi mốc nội bộ, lấy **samples Counter năm phút gần đó**.
2. `rate(...)`: tính **rate/giây** của từng series tại mốc nội bộ; đầu ra mỗi lần là **instant vector**.
3. `[30m:1m]`: đánh giá `rate(...)` ở các thời điểm được căn chỉnh **cách nhau 1 phút** trong cửa sổ **30 phút quá khứ**, tạo **range vector** của các giá trị rate.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `<instant_query>` | Biểu thức hợp lệ trả instant vector; có thể là `rate`, `sum`, toán tử hoặc nhiều hàm kết hợp | `sum by(job)(rate(...[5m]))` |
| `<range>` | Độ dài lịch sử của **đầu ra biểu thức con** cần lấy | `30m`, `1h`, `7d` |
| `<resolution>` | Bước đánh giá **biểu thức con** qua lịch sử | `15s`, `1m`, `5m` |
| `@ <timestamp>` | Neo thời gian đánh giá subquery tại một mốc cụ thể | `@ 1700000000` |
| `offset <duration>` | Dịch cửa sổ subquery về quá khứ (hoặc dùng offset âm nếu phù hợp) | `offset 1d` |

**Chú ý dấu hai chấm `:`:** `rate(metric[5m])[1h]` **không** phải cú pháp subquery hợp lệ. Với subquery phải có dấu `:`:

```promql
# Hợp lệ, chỉ định rõ bước 1 phút.
rate(http_requests_total[5m])[1h:1m]
```

```promql
# Hợp lệ, không chỉ định resolution.
rate(http_requests_total[5m])[1h:]
```

Nếu `<resolution>` bỏ trống, Prometheus sử dụng **global evaluation interval** được cấu hình cho hệ thống, **không lấy mặc định từ `scrape_interval` và không tự dùng step của Grafana panel**. Thông thường `global.evaluation_interval` có mặc định 1 phút trong cấu hình Prometheus, nhưng luôn kiểm tra cấu hình thực tế.

### 3.1. Vì sao đôi khi cần thêm ngoặc tròn?

Khi biểu thức bên trong là phép tổng hợp hoặc tổ hợp nhiều toán tử, dùng ngoặc để chỉ rõ **toàn biểu thức** được đánh giá qua subquery:

```promql
(
  sum by (job) (
    rate(http_requests_total[5m])
  )
)[1h:1m]
```

Đây là range vector của **request rate tổng hợp theo job theo từng phút**, không phải các Counter gốc. Thường sẽ đưa range vector này vào `max_over_time`, `avg_over_time` hoặc `quantile_over_time`.

## 4. Ba loại “cửa sổ/bước” không được nhầm

Xét biểu thức:

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
```

| Yếu tố | Vị trí | Đang kiểm soát gì? |
|---|---|---|
| **Cửa sổ tính rate** | `[5m]` trong `rate` | Mỗi giá trị rate dùng **samples Counter của năm phút trước mốc nội bộ** |
| **Cửa sổ subquery** | `[1h:1m]`, phần `1h` | Lấy **chuỗi giá trị rate trong một giờ** trước thời điểm đánh giá bên ngoài |
| **Bước nội bộ** | `[1h:1m]`, phần `1m` | Tính một giá trị rate theo lưới thời gian khoảng một phút |
| **Bước đồ thị ngoài** | `step` của `/api/v1/query_range` hoặc Grafana | Tính **toàn bộ biểu thức max_over_time(...)** bao nhiêu lần trong khoảng đồ thị |

Không có công thức `1h / 5m` để suy ra bước subquery. `5m` là cửa sổ tính rate, còn `1m` là nhịp đánh giá rate. Với một instant query, `max_over_time` nhìn vào kết quả các lần rate được thực thi trong giờ qua, rồi chọn giá trị lớn nhất.

```mermaid
flowchart TB
    A["Thời điểm query ngoài T"] --> B["Subquery: [1h:1m]<br/>các mốc tau trong 1 giờ"]
    B --> C["Mỗi tau: rate(counter[5m])<br/>đọc raw samples ở tau-5m..tau"]
    C --> D["Range vector<br/>các rate values"]
    D --> E["max_over_time<br/>một kết quả tại T"]
```

## 5. Dòng thời gian minh họa: rate 5 phút trong một giờ

Giả sử instant query được đánh giá tại **12:00 UTC**, interval nội bộ 1 phút và các mốc phút được căn chỉnh đúng lưới:

```text
Counter gốc được scrape theo thời gian: 11:25 ... 11:40 ... 11:55 ... 12:00

Subquery  [1h:1m]                 11:00 ─────────────────────── 12:00
Giá trị rate tại 11:01                [10:56 ...... 11:01]
Giá trị rate tại 11:02                 [10:57 ...... 11:02]
 ...
Giá trị rate tại 11:58                                       [11:53 .. 11:58]
Giá trị rate tại 11:59                                        [11:54 .. 11:59]
Giá trị rate tại 12:00                                         [11:55 .. 12:00]

max_over_time → lấy MAX của các giá trị rate có mặt trong range vector.
```

Cửa sổ subquery khoảng `(11:00,12:00]` trong tình huống minh họa. Vì range selector PromQL có biên trái **mở** và biên phải **đóng**, mốc đúng bằng 11:00 sẽ không nằm trong range vector cuối khi ranh giới khớp chính xác. Với lưới 1 phút, ví dụ có khoảng **60 điểm** `11:01 ... 12:00` mỗi series nếu mọi lần đều trả dữ liệu; không nhất thiết là 61.

**Phần lịch sử đọc sâu hơn:** rate tính tại 11:01 cần mẫu Counter trong 5 phút trước, tức từ khoảng 10:56. Vì vậy dù subquery chỉ hỏi **một giờ giá trị rate**, dữ liệu **gốc** cần sẵn từ trước ranh giới một giờ khoảng **thêm năm phút** (tùy căn chỉnh và sự có mặt của mẫu).

Các mốc nội bộ **không nhất thiết trùng chính xác** với các mốc scrape. Ví dụ target scrape mỗi 15 giây nhưng subquery step 1 phút: một giá trị rate dùng **nhiều mẫu scrape**, còn subquery chỉ lưu **một kết quả rate mỗi phút**. Nếu thiếu mẫu trong một cửa sổ, `rate()` có thể không trả giá trị tại mốc ấy.

### 5.1. Lưới subquery được căn chỉnh độc lập

Tài liệu Prometheus nói rõ step của subquery được **căn chỉnh độc lập với thời điểm đánh giá query cha**. Nếu query ngoài chạy lúc **12:00:17**, các mốc nội bộ 1 phút không nhất thiết là 11:01:17, 11:02:17...; chúng theo lưới phút độc lập. Có thể **không có sample nội bộ chính xác tại 12:00:17**, mà điểm mới nhất gần đó là 12:00:00 nếu đúng lưới.

Vì thế thay `resolution` từ `1m` sang `37s` hoặc dịch thời điểm truy vấn vài giây có thể đổi tập mốc được xét và đổi kết quả `max_over_time`/`quantile_over_time`, nhất là khi có spikes ngắn. **Độ phân giải cao hơn không tự tạo dữ liệu thô mới**; nó chỉ đánh giá lại expression dày hơn.

## 6. Bốn câu hỏi nghiệp vụ dễ bị nhầm

Giả sử metric `http_requests_total` là Counter số request và một số khoảng lưu lượng tăng đột biến.

### 6.1. “Tốc độ request trung bình của một giờ”

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[1h])
)
```

Mỗi instance được tính rate trên cả giờ, rồi cộng theo job. Đầu ra đơn vị **request/giây**, được làm mượt ở cửa sổ một giờ. Đây không phải đỉnh.

### 6.2. “Đỉnh request rate 5 phút trong một giờ”

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

Tại mỗi mốc nội bộ, `rate(...[5m])` tính request/s từng instance, `sum by(job)` cộng request/s của toàn job, sau đó `max_over_time` tìm giá trị lớn nhất trong khoảng một giờ. **Đơn vị cuối vẫn là request/giây**, không phải tổng request.

**Quan trọng:** không dùng `sum by(job)(max_over_time(rate(metric[5m])[1h:1m]))` nếu yêu cầu là **đỉnh tổng lưu lượng toàn job**. Trong cách đó, bạn lấy max **riêng từng instance tại các thời điểm có thể khác nhau** rồi mới cộng, nên có thể lớn hơn đỉnh thực của tổng lưu lượng đồng thời.

### 6.3. “Trung bình các giá trị rate 5 phút trong một giờ”

```promql
avg_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

Đây là trung bình **theo các mốc nội bộ** của tổng rate 5 phút. Nó **không nhất thiết bằng** `sum(rate(metric[1h]))` do phương pháp extrapolation trong `rate`, cửa sổ chồng lấp, dữ liệu thiếu và cách căn chỉnh. Nếu mục tiêu chỉ là tổng/average requests trong một giờ, query rate/increase trực tiếp thường rõ nghĩa hơn.

### 6.4. “Số request tăng trong một giờ”

```promql
sum by (job) (
  increase(http_requests_total{job="api"}[1h])
)
```

Kết quả có **đơn vị request**, không phải request/giây. **Không** dùng `sum_over_time(rate(metric[5m])[1h:1m])` để “đếm số request”: cộng các giá trị rate được lấy mẫu theo phút vẫn có đơn vị **request/giây** và phụ thuộc step, chưa phải phép tích phân theo thời gian.

| Câu hỏi | Biểu thức khái niệm | Đơn vị |
|---|---|---|
| Rate trung bình dài hạn | `rate(counter[1h])` | request/s |
| Đỉnh rate ngắn hạn trong 1h | `max_over_time(rate(counter[5m])[1h:1m])` | request/s |
| Trung bình các rate ngắn hạn | `avg_over_time(rate(counter[5m])[1h:1m])` | request/s |
| Số request tăng trong 1h | `increase(counter[1h])` | request |

## 7. Vì sao phải rate trước khi sum Counter?

Counter có thể **reset** khi một instance restart. `rate` và `increase` nhận biết reset trên **từng series Counter**. Nếu cộng Counter trước rồi mới tính rate, một instance reset có thể bị che khuất bởi các instance còn lại, làm tốc độ tăng sai.

**Mẫu đúng:**

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

**Mẫu nên tránh về mặt ngữ nghĩa:**

```promql
rate(
  (
    sum by (job) (http_requests_total{job="api"})
  )[5m:1m]
)
```

Mẫu thứ hai **có thể hợp lệ về cú pháp** vì subquery tạo range vector của một biểu thức tổng hợp, nhưng `rate` lúc này chỉ thấy **Counter tổng đã trộn resets giữa instances**. Cấu trúc dữ liệu đủ để chạy không có nghĩa phép tính đúng.

Với histogram classic, tính `rate` cho từng series `_bucket` trước rồi mới `sum by(le,job)` và `histogram_quantile()`; nếu muốn theo dõi p95 biến động trong một giờ, có thể bọc **toàn bộ biểu thức p95 instant vector** trong subquery để lấy `max_over_time` hoặc `quantile_over_time`, nhưng cần hiểu các khái niệm thống kê khác nhau.

## 8. Subquery với histogram, quantile và SLO

Giả sử metric classic histogram `http_request_duration_seconds_bucket` được xuất với nhãn `le`, `job` và `route`. Muốn biết **p95 độ trễ lớn nhất (ước lượng) trong một giờ** của route checkout:

```promql
max_over_time(
  (
    histogram_quantile(
      0.95,
      sum by (le, route) (
        rate(
          http_request_duration_seconds_bucket{
            job="api",
            route="/checkout"
          }[5m]
        )
      )
    )
  )[1h:1m]
)
```

Ý nghĩa: tại mỗi mốc 1 phút, ước lượng p95 độ trễ từ các bucket rate 5 phút; sau đó lấy p95 **cao nhất trong các mốc đánh giá** trong một giờ. Kết quả đơn vị là **giây**, nếu histogram nguồn được đo bằng seconds.

**Không nhầm với p95 trên toàn bộ requests của một giờ**. Mẫu sau là một khái niệm khác:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_request_duration_seconds_bucket{
        job="api",
        route="/checkout"
      }[1h]
    )
  )
)
```

Biểu thức thứ hai ước lượng **một p95** từ phân phối request trong cửa sổ một giờ; nó có thể rất khác với “giá trị p95 cao nhất của các cửa sổ năm phút trong một giờ”. Cả hai đều hữu ích nhưng trả lời **hai câu hỏi riêng**.

### 8.1. P95 của chuỗi rate không phải p95 của request latency

```promql
quantile_over_time(
  0.95,
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
```

Biểu thức này cho **phân vị 95% của các giá trị rate đã lấy mẫu theo step** trong một giờ, theo từng Counter series. Nó **không** cho p95 độ trễ từng HTTP request; để lấy phân phối độ trễ phải dùng histogram/summary được instrument tương ứng.

### 8.2. Native histograms

Ở Prometheus có hỗ trợ native histograms, subquery có thể mang **histogram samples**, không chỉ floats. Tuy nhiên các hàm `*_over_time` có mức hỗ trợ khác nhau cho histogram samples: ví dụ `avg_over_time` và `sum_over_time` xử lý histogram theo quy tắc riêng, trong khi nhiều hàm như `quantile_over_time` chủ yếu xử lý float samples và có thể bỏ qua histogram samples kèm annotation.

Trong migration classic → native, hãy kiểm tra **kiểu sample** và query warnings thay vì giả định mọi phép `*_over_time` làm việc giống nhau. Với phân vị độ trễ native, thường lấy `histogram_quantile(0.95, sum by (...)(rate(native_histogram[5m])))` để biến histogram thành **float p95** tại từng mốc, rồi mới đưa vào subquery nếu cần theo dõi biến động p95.

## 9. Resolution mặc định, scrape interval và Grafana step

Ba thông số đều có chữ “interval/step”, nhưng **thuộc ba tầng khác nhau**:

| Thông số | Ví dụ | Tác dụng thực sự |
|---|---|---|
| `global.scrape_interval` | `15s` | Chu kỳ lấy samples gốc từ targets |
| `global.evaluation_interval` | `1m` | Chu kỳ mặc định của rule evaluation và **resolution mặc định của subquery khi bỏ phần sau dấu `:`** |
| `[1h:1m]` | `1m` | **Resolution nội bộ được chỉ định rõ** cho một subquery cụ thể |
| `query_range.step` | `5m` | Bước đánh giá **biểu thức toàn bộ** trong truy vấn range API |
| Grafana panel Min step/interval | `1m`, `5m` | Ảnh hưởng step query_range hoặc biến thời gian do Grafana xây dựng; không tự thay một `:1m` đã viết cố định |

Ví dụ cấu hình:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
```

Với:

```promql
max_over_time(rate(http_requests_total[5m])[1h:])
```

thì resolution subquery lấy **1m từ evaluation interval** ở ví dụ, không phải 15s. Nhưng với:

```promql
max_over_time(rate(http_requests_total[5m])[1h:15s])
```

resolution **15s** đã được quy định trực tiếp và **không phụ thuộc vào default 1m**. Điều này làm số lần tính rate nội bộ tăng khoảng bốn lần, ngay cả khi scrape interval không thay đổi.

**Khi dùng Grafana:** biến `$__interval` hoặc `$__rate_interval` có thể thay đổi cùng độ rộng khung thời gian và pixel panel, nhưng chúng là **biến nội suy ở Grafana**. Nếu bạn chủ động đưa biến vào query subquery, resolution thực tế có thể thay đổi sau nội suy; nếu biểu thức có `[1h:1m]` cố định, Grafana không tự biến 1m thành 5m chỉ vì giảm số điểm ngoài.

## 10. Query instant khác query_range có subquery

### 10.1. Một instant query

```promql
max_over_time(rate(http_requests_total[5m])[1h:1m])
```

Được đánh giá **một lần** tại thời điểm yêu cầu (ví dụ `T=12:00`). Bên trong nó vẫn có nhiều lần đánh giá `rate` theo các mốc 1m của giờ trước đó.

### 10.2. Một query_range trên dashboard

Grafana hoặc HTTP API có thể yêu cầu toàn bộ biểu thức trên từ 00:00 tới 12:00, step 5m:

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=max_over_time(rate(http_requests_total[5m])[1h:1m])' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:00:00Z' \
  --data-urlencode 'step=300s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Với step ngoài 5 phút, có khoảng **145 thời điểm đánh giá ngoài** trong 12 giờ (kể cả hai đầu nếu đúng lưới). Tại mỗi thời điểm, kết quả cần một cửa sổ **1h** của rate với resolution nội bộ **1m**. Prometheus có thể tối ưu và tái sử dụng dữ liệu trung gian trong một lần query; không nên lấy `145 × 60` rồi khẳng định đó chính xác là số lần backend đọc dữ liệu, nhưng **hai tầng thời gian** vẫn làm truy vấn nặng hơn một rate đơn giản.

Phạm vi lịch sử thô mà query có thể cần không chỉ là 12 giờ trên trục đồ thị: điểm ngoài đầu tiên ở 00:00 vẫn cần các rate của **một giờ trước đó**, và những rate sớm nhất còn cần **5 phút dữ liệu Counter** trước mốc nội bộ. Vì vậy để vẽ đủ đồ thị 00:00–12:00 có thể phải đọc dữ liệu từ khoảng **22:55 của ngày hôm trước**.

### Phân biệt bốn kiểu kết quả

| Gọi query | Biểu thức | Hình dạng kết quả chính |
|---|---|---|
| `/api/v1/query` | `rate(metric[5m])` | Instant vector |
| `/api/v1/query` | `rate(metric[5m])[1h:1m]` | Range vector (matrix) của các giá trị rate |
| `/api/v1/query` | `max_over_time(rate(metric[5m])[1h:1m])` | Instant vector |
| `/api/v1/query_range` | `max_over_time(rate(metric[5m])[1h:1m])` | Matrix các kết quả của toàn biểu thức ở nhiều step ngoài |

Trong Prometheus Expression Browser, một **range vector tự thân** có thể xem ở dạng bảng/console hoặc HTTP API, nhưng không phải lúc nào cũng đồ thị trực tiếp được như instant vector. Hãy dùng `*_over_time` để biến range vector của subquery thành instant vector khi cần một giá trị tại mỗi bước đồ thị.

## 11. `offset` và `@` trên subquery: dịch hoặc neo thời gian

### 11.1. Dịch cả cửa sổ subquery về quá khứ

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m] offset 1d
)
```

Nếu đánh giá bên ngoài tại `T`, subquery hỏi **giờ tương ứng của ngày hôm trước** (`T−1d−1h` đến `T−1d`) thay vì giờ ngay trước `T`. Mỗi lần rate trong quá khứ vẫn lấy **5 phút Counter trước mốc nội bộ của nó**.

So sánh “đỉnh rate trong giờ vừa qua” với “đỉnh rate cùng giờ hôm trước”:

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m])
/
max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m] offset 1d)
```

Đây là **tỷ lệ hai đỉnh** ở hai khoảng, không phải tỷ lệ tổng request hoặc trung bình traffic. Khi mẫu số bằng 0 hay không có series, cần xử lý theo yêu cầu dashboard.

### 11.2. Neo thời điểm bằng `@`

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m] @ 1700000000
)
```

`1700000000` là Unix timestamp **minh họa**, không phải “thời điểm hiện tại”. Khi neo subquery bằng `@`, mọi lần đánh giá query ngoài sẽ nhìn về **cùng khoảng thời gian được neo** ở mốc đó. Điều này giúp so một baseline lịch sử cố định, nhưng cũng dễ gây hiểu lầm trên dashboard vì đồ thị có thể xuất hiện một đường không đổi theo `T`.

Theo tài liệu PromQL, `@` và `offset` có thể dùng trên selector hoặc subquery theo cú pháp hỗ trợ; cần đặt chúng **ngay sau selector/subquery liên quan**, không gắn bừa lên kết quả `max_over_time(...)`. Kiểm tra thứ tự modifier và version Prometheus bằng `promtool`/Expression Browser.

## 12. Staleness, lookback và dữ liệu thiếu khi đánh giá bên trong

Subquery **không tự điền tất cả các mốc lưới bằng dữ liệu hợp lệ**. Mỗi lần đánh giá biểu thức con tuân theo ngữ nghĩa PromQL tại timestamp nội bộ:

- Instant vector selector lấy mẫu gần nhất trong **lookback delta** (thường mặc định 5 phút), nhưng **stale markers** có thể khiến series biến mất sớm hơn.
- Range selector như `counter[5m]` lấy các samples thực sự trong range, với quy tắc biên trái mở/phải đóng; `rate()` cần có đủ mẫu để tính.
- Khi scrape bị lỗi, target bị relabel drop hoặc exporter không xuất metric, một số mốc nội bộ có thể **không tạo giá trị**.
- Các hàm `max_over_time` và `avg_over_time` chỉ tính trên **những samples có mặt trong range vector** của chúng. Chúng không tự coi mốc thiếu là 0 hay outage.
- Nếu tên metric biến mất rồi xuất hiện lại, thay labels hoặc chuyển type từ float sang native histogram, một số mốc có thể vắng kết quả hoặc phát annotation/warning.

### Minh họa sai lệch do missing data

Giả sử subquery `rate(counter[5m])[1h:1m]` kỳ vọng có khoảng 60 lần tính, nhưng exporter ngừng scrape 20 phút. Có thể chỉ còn một phần các điểm được tính thành công. Khi đó:

```promql
avg_over_time(rate(http_requests_total[5m])[1h:1m])
```

cho **trung bình các giá trị còn có mặt**, không phải “đại diện trung bình toàn giờ kể cả 20 phút mất dữ liệu”. Nếu các mốc thiếu tập trung trong thời điểm tải cao, trung bình có thể thấp giả. `max_over_time` cũng có thể bỏ lỡ spike nếu giữa hai mốc đánh giá hoặc nếu thiếu samples.

**Không chữa mọi trường hợp bằng `or vector(0)`:** phép bù zero có thể xóa ranh giới giữa “dịch vụ thực sự không có request” và “không thể quan sát”. Với SLO quan trọng, theo dõi riêng `up`, coverage, độ mới samples và số target kỳ vọng.

### 12.1. Mốc đánh giá và độ chính xác

Nếu scrape interval 15s nhưng subquery resolution 5m, một spike request rate trong khoảng ngắn có thể **không được lấy đúng tại mốc**. Ngược lại, giảm resolution xuống 1s **không tăng tần suất scrape**; nhiều lần tính `rate` sẽ dùng gần như cùng tập raw samples, làm query nặng hơn nhưng không hẳn thêm thông tin hữu ích.

Chọn resolution dựa trên hiện tượng muốn phát hiện, scrape cadence, cửa sổ của hàm bên trong, rủi ro aliasing và ngân sách truy vấn. Resolution quá thưa làm mất đỉnh; quá dày gây trùng lặp phép tính.

## 13. Chi phí thực hiện: khoảng thời gian × số mốc × số series

Subquery thường tốn hơn một instant expression vì đánh giá lại biểu thức ở nhiều timestamp.

### 13.1. Ước lượng bậc lớn

Với subquery `expr[R:S]`:

```text
R = độ dài cửa sổ subquery, ví dụ 2h
S = resolution nội bộ, ví dụ 10s
N = số time series mà expr trả ra, ví dụ 5.000

Số mốc nội bộ mỗi lần nhìn cửa sổ ≈ R / S
Số điểm kết quả trung gian ≈ N × R / S
```

Ví dụ:

```text
R = 2 giờ = 7.200 giây
S = 10 giây
N = 5.000 series

R / S ≈ 720 mốc/series
N × R / S ≈ 3.600.000 điểm trung gian
```

Con số **3,6 triệu** chỉ là **ước lượng kích thước chuỗi kết quả**, không phải số raw samples đọc từ TSDB, số bytes chính xác hay tổng số phép tính của engine. Một điểm float chứa giá trị và timestamp, ngoài ra còn có nhãn, cấu trúc bộ nhớ, samples gốc và overhead; chi phí thực tế có thể cao hơn đáng kể. Nếu expr có `rate(metric[5m])`, mỗi mốc nội bộ còn cần xem **các mẫu trong 5 phút trước đó**.

| Thay đổi | Ảnh hưởng định tính |
|---|---|
| Tăng `R` từ 1h lên 24h | Nhiều mốc nội bộ và phải đọc xa hơn trong lịch sử |
| Giảm `S` từ 1m xuống 5s | Tăng số mốc lên khoảng **12 lần** |
| Tăng `N` từ 100 lên 10.000 series | Tăng số chuỗi kết quả trung gian khoảng **100 lần** |
| Truy vấn nhiều lần ngoài `query_range` | Thêm tầng đánh giá; cửa sổ lịch sử có thể chồng lấp và engine có thể tái sử dụng |
| Lồng subquery vào subquery | Thêm tầng mốc và phép tính; cần kiểm soát từng tầng |
| Inner expr nhiều `join`, `label_replace`, `histogram_quantile` | Tăng CPU và các series/phép so khớp phải xử lý |

**Lưu ý về query_range:** không luôn nhân đơn giản `số bước ngoài × số bước trong` để suy ra chính xác số lần đọc TSDB, vì Prometheus có thể thực thi một phần dữ liệu con theo **khoảng hợp** và dùng lại. Nhưng với một dashboard dài ngày, **mỗi kết quả ngoài cần đủ lịch sử cho subquery**, tổng lượng điểm và chi phí đánh giá vẫn có thể rất lớn.

### 13.2. Một ví dụ cost không cân xứng

```promql
max_over_time(
  rate(container_cpu_usage_seconds_total{namespace=~".+"}[5m])[7d:1s]
)
```

Một tuần có `604.800` giây. Resolution 1 giây tạo khoảng **604.800 mốc cho mỗi series**. Với 2.000 container series, ước lượng có thể vượt **1,2 tỷ điểm nội bộ** cho phạm vi tuần, trước khi tính các overhead khác. Đây là ví dụ **tránh dùng**, không phải cách đề xuất để giám sát CPU.

Thay bằng khoảng thời gian/resolution phù hợp với yêu cầu:

```promql
max_over_time(
  (
    sum by (namespace) (
      rate(container_cpu_usage_seconds_total{namespace="payments"}[5m])
    )
  )[1h:1m]
)
```

Việc **lọc namespace**, **rate từng Counter trước**, rồi **aggregate theo chiều cần thiết trước subquery** có thể giảm số series trung gian và thu hẹp lịch sử. Nó không loại bỏ mọi chi phí phải đọc raw samples từ nhiều containers, nhưng giúp giảm đáng kể dữ liệu được đưa qua cửa sổ subquery.

## 14. Tối ưu truy vấn: giải đúng bài toán trước khi tăng tài nguyên

### 14.1. Chọn cửa sổ và bước hợp lý

- Chỉ dùng subquery khi cần **phân tích lịch sử của một biểu thức đã tính** (ví dụ đỉnh 5m rate trong giờ).
- Nếu cần **tổng request trong giờ**, dùng `increase(counter[1h])`, không dùng một subquery nhiều tầng.
- Bắt đầu bằng resolution vừa đủ cho mục tiêu: ví dụ 1m với scrape 15s/30s; đánh giá xem spike 1m có cần phát hiện hay không trước khi giảm xuống 5s.
- Không đặt resolution nhỏ hơn scrape interval theo phản xạ: thêm lần tính rate không tự có thêm raw measurements.
- Dùng cửa sổ trong `rate` lớn vừa đủ để có samples khi scrape bị jitter/missing; quá nhỏ dễ cho kết quả trống hoặc nhiễu.

### 14.2. Giảm số series sớm mà vẫn giữ ngữ nghĩa

```promql
# Lọc target trước bằng job/namespace, rate trước, aggregate trước subquery.
max_over_time(
  (
    sum by (service) (
      rate(
        http_requests_total{
          namespace="payments",
          job=~"api|worker"
        }[5m]
      )
    )
  )[1h:1m]
)
```

Tập series đưa vào `max_over_time` chỉ còn một chuỗi mỗi `service` thay vì từng `instance`/`pod`/`status`. Nhưng bạn phải quyết định **có nên mất nhãn status/method** không: nếu muốn tìm đỉnh riêng theo method, giữ `method` trong `sum by(service,method)`.

Không nên làm `sum(counter)` trước `rate`; giảm series bằng cách sai thứ tự có thể làm sai reset Counter. Tối ưu chỉ có ý nghĩa khi **không thay đổi câu hỏi nghiệp vụ**.

### 14.3. Recording rules cho biểu thức tái sử dụng

Nếu nhiều dashboards và alerts lặp lại một biểu thức rate tổng hợp, dùng recording rule tính sẵn theo một cadence:

```yaml
groups:
  - name: api-request-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job=~"api|worker"}[5m])
          )
```

Sau khi rule chạy và đã có đủ lịch sử, query:

```promql
max_over_time(job:http_requests:rate5m{job="api"}[1h])
```

So với subquery:

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

Recording rule giúp **trả chi phí tính rate theo chu kỳ** một lần, tái sử dụng kết quả ở các dashboard. Nó tạo thêm series được lưu trong TSDB, nên cần quản lý tên/labels, retention, rule evaluation interval và tải rule manager. Hai biểu thức có thể khác chút ít do **mốc rule evaluation, sample availability, reset và căn chỉnh thời gian**; không hứa rằng chúng luôn bằng nhau bit-for-bit.

**Đừng thay mọi subquery bằng recording rule:** với phân tích ad hoc trên dữ liệu cũ, subquery giúp truy vấn ngay mà không phải đợi rule tích lũy lịch sử. Recording rule phù hợp cho biểu thức ổn định, được truy vấn thường xuyên và đòi hỏi tính hiệu quả.

## 15. Subquery lồng nhau và chi phí nhiều tầng

PromQL cho phép một subquery xuất hiện **bên trong một subquery khác** khi biểu thức ngoài cùng cần theo dõi lịch sử của kết quả trung gian.

```promql
max_over_time(
  (
    avg_over_time(
      rate(http_requests_total{job="api"}[5m])[10m:1m]
    )
  )[1h:5m]
)
```

Đọc từ trong ra ngoài:

1. Tính `rate` theo cửa sổ 5m ở các mốc 1m thuộc 10m.
2. `avg_over_time` lấy trung bình các rate trong 10m — tạo **instant vector** tại mỗi thời điểm của lớp sau.
3. Subquery `[1h:5m]` đánh giá instant vector đó tại nhiều mốc cách 5m trong một giờ.
4. `max_over_time` tìm mức cao nhất của các trung bình 10m trong một giờ.

Kết quả này khác với `max_over_time(rate(counter[5m])[1h:1m])`: lấy **đỉnh trung bình 10m** có tác dụng làm mượt mạnh hơn, có thể không phản ánh spike ngắn. Nested subquery còn yêu cầu lịch sử sâu hơn: lớp ngoài 1h, lớp trong 10m, cửa sổ rate 5m, cùng các hiệu ứng căn chỉnh/lack of samples.

Với một bài toán đơn giản, sử dụng **một subquery hoặc range selector trực tiếp** thường dễ kiểm soát hơn. Khi bắt buộc lồng nhiều tầng, hãy ghi lại **đơn vị, số series, windows, resolutions và mục đích của mỗi tầng**, rồi ước lượng cost.

## 16. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách kiểm tra/sửa |
|---|---|---|
| Parser báo lỗi ở `rate(metric[5m])[1h]` | Thiếu dấu `:` của subquery | Viết `rate(metric[5m])[1h:1m]` hoặc `[1h:]` |
| Query trực tiếp `rate(metric[5m])[1h:1m]` khó vẽ Graph | Kết quả là **range vector**, không phải instant vector | Bọc trong `max_over_time`, `avg_over_time`, `quantile_over_time` tùy mục tiêu |
| Kết quả lệch khi đổi `:1m` thành `:10s` | Lưới đánh giá nội bộ dày hơn, bắt được biến động khác | So các mốc, scrape interval, spike và metric gap |
| `[1h:]` có số điểm không như scrape mỗi 15s | Step mặc định là **global evaluation interval** | Kiểm tra `global.evaluation_interval`; chỉ định `:15s` nếu thật sự cần |
| Query với `rate(...[1m])` trả rỗng | Không đủ mẫu trong cửa sổ, scrape jitter/gap | Xem `up`, `scrape_interval`, timestamps và tăng cửa sổ hợp lý |
| `avg_over_time` vẫn có kết quả dù exporter bị down | Hàm chỉ tính trên những điểm có mặt, không tự chèn 0 | Theo dõi coverage và `up` riêng |
| `max_over_time` không bắt được spike trong 1 phút | Inner resolution quá thưa hoặc rate window làm mượt | Cân nhắc step/window phù hợp với hiện tượng cần thấy |
| `max_over_time` chạy rất chậm | Range quá dài, resolution quá nhỏ, quá nhiều series | Thu hẹp labels, aggregate đúng thứ tự, tăng step hoặc dùng recording rule |
| `query_range` tốn hơn instant query nhiều | Có nhiều lần đánh giá ngoài cộng với lịch sử subquery | Giảm time span, outer step; kiểm tra union history, recording rules |
| Query báo `too many samples` hoặc timeout | Vượt limits/tài nguyên query engine | Giảm dimensions/range/resolution, đo query, không tăng limit mù quáng |
| Đỉnh tổng job lớn hơn kỳ vọng | Đã tính `sum(max(instance rate))` thay vì `max(sum(rate))` | Aggregate các instance **theo cùng mốc** trước khi lấy max |
| Counter rate sai sau restart | `sum(counter)` trước `rate` che reset | `rate` từng series trước rồi `sum` |
| p95 quá cao/thấp khi bọc subquery | Đang lấy max p95 từng cửa sổ thay vì p95 trên cả giờ | Xác định lại câu hỏi và thứ tự `histogram_quantile`/`*_over_time` |
| Grafana kết quả khác Expression Browser | `query_range.step`, thời điểm đánh giá, biến nội suy hoặc backend khác | So query sau nội suy, start/end/step, datasource và subquery resolution |
| Phần đầu đồ thị rỗng | Thiếu lịch sử raw data trước `start` đủ cho cả hai cửa sổ | Kiểm tra thời điểm bắt đầu ingest và retention |

### Quy trình debug có thứ tự

1. **Kiểm tra metric gốc:** `http_requests_total{job="api"}` có tồn tại, Counter có giá trị và labels đúng?
2. **Kiểm tra rate đơn:** `rate(http_requests_total{job="api"}[5m])` có kết quả ổn định không, scrape có đủ samples?
3. **Kiểm tra subquery trần:** `rate(http_requests_total{job="api"}[5m])[1h:1m]` có chuỗi điểm và timestamps đúng không?
4. **Bọc hàm cần thiết:** `max_over_time(...)`, `avg_over_time(...)` hoặc `quantile_over_time(...)` tùy câu hỏi nghiệp vụ.
5. **Tách query_range ngoài:** thử một instant query trước, rồi chọn một khoảng đồ thị nhỏ và step rõ ràng.
6. **Đo chi phí:** thời gian query, query engine logs, số series và raw samples; thử tăng resolution hoặc giới hạn label mà không đổi ý nghĩa.
7. **Xem phạm vi dữ liệu:** dự trù lịch sử `range ngoài + cửa sổ rate + các lớp nested`, kiểm tra gaps và staleness.
8. **Kiểm tra rules/Grafana:** recording rule và query gốc có cùng windows, cadence, metric labels và datasource?

## 17. Thực hành: đo đỉnh rate và chi phí khi thay resolution

**Điều kiện:** một Prometheus Server với ít nhất một Counter có dữ liệu tăng theo thời gian, ví dụ `http_requests_total`; quyền chạy instant/query_range và xem `/targets`. Nếu không có metric mẫu, thay bằng Counter có thật như `prometheus_http_requests_total` (với labels phù hợp). Chỉ thực hiện thử nghiệm cost ở **môi trường lab hoặc phạm vi truy vấn nhỏ**, tránh query nhiều ngày bước 1 giây trên production.

### Phần A — Kiểm tra từng tầng thời gian

1. Truy vấn `http_requests_total{job="api"}` để xem labels và giá trị tại thời điểm hiện tại.
2. Chạy `rate(http_requests_total{job="api"}[5m])`.
3. Chạy `rate(http_requests_total{job="api"}[5m])[30m:1m]` trong console/API instant query. Quan sát các timestamps của kết quả.
4. Chạy `max_over_time(rate(http_requests_total{job="api"}[5m])[30m:1m])`.
5. So với `rate(http_requests_total{job="api"}[30m])` và giải thích vì sao một bên là **đỉnh rate 5m**, bên kia là **rate trung bình 30m**.

### Phần B — Tính toán trên một bộ số liệu giả

Giả sử subquery `rate(counter[5m])[15m:5m]` cho ra ba rate samples đã được căn chỉnh trong cửa sổ:

| Mốc subquery | Rate (requests/s) |
|---|---:|
| 11:50 | 10 |
| 11:55 | 25 |
| 12:00 | 15 |

Với đúng ba điểm đó, `max_over_time(...)` = **25 requests/s**, `avg_over_time(...)` = **(10 + 25 + 15)/3 ≈ 16,67 requests/s**, còn `quantile_over_time(0.95, ...)` là một **phân vị của ba rate values**. Không kết luận tổng request trong 15 phút là `10+25+15=50`, vì giá trị là rates, không phải counts.

Tập ba điểm là **giả định để luyện phép tính**; số mốc thực tế phụ thuộc biên cửa sổ, căn chỉnh resolution và thời điểm đánh giá. Nếu tại `T=12:00` và range là 15m với biên trái mở, lưới 5m có thể lấy 11:50, 11:55, 12:00 nhưng không lấy 11:45.

### Phần C — Đổi resolution và ước lượng cost

Chạy lần lượt với cùng một Counter và cùng cửa sổ 30m:

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[30m:5m])
```

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[30m:1m])
```

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[30m:15s])
```

Ghi lại số mốc ước lượng cho một series (khoảng **6, 30 và 120** tương ứng), thời gian query và giá trị max. Không kỳ vọng ba kết quả luôn khác nhau, nhưng hiểu vì sao **có thể** khác khi spike ngắn xuất hiện giữa các mốc thưa.

### Phần D — So outer query step và subquery resolution

Trên HTTP API hoặc Grafana, vẽ:

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m])
```

cho khoảng 6 giờ lần lượt với **outer step** 1m và 5m, nhưng giữ inner resolution `:1m`. So số điểm kết quả hiển thị và query duration. Mục tiêu: nhận ra **outer step đổi số lần toàn biểu thức được đánh giá**, còn nội bộ vẫn dùng resolution 1 phút. Không nhầm hai khái niệm.

### Phần E — Aggregate và recording rule

1. Với metric nhiều instances, thử `max_over_time(rate(metric[5m])[1h:1m])` và `max_over_time((sum by(job)(rate(metric[5m])))[1h:1m])`.
2. Tự mô tả chúng trả lời câu hỏi khác nhau: đỉnh **theo instance** hay đỉnh **tổng job**.
3. Trong lab, tạo recording rule `job:http_requests:rate5m` ở mục 14 nếu có quyền, để tích lũy dữ liệu một thời gian.
4. So query `max_over_time(job:http_requests:rate5m[1h])` với phiên bản subquery ở cùng khoảng/mốc; lý giải chênh lệch do cadence/căn chỉnh/samples.
5. Ghi lại số series của recording rule, lợi ích sử dụng lại và tác động lưu TSDB.

### Câu hỏi tự kiểm tra

1. **`[1h:1m]` trong subquery có nghĩa là scrape mỗi phút không?** Không; nó chỉ đặt nhịp **đánh giá biểu thức con**.
2. **`[1h:]` lấy step mặc định từ `scrape_interval` không?** Không; dùng **global evaluation interval**.
3. **`rate(counter[5m])[1h:1m]` trả instant vector hay range vector?** Range vector.
4. **`rate(counter[1h])` có bằng `max_over_time(rate(counter[5m])[1h:1m])` không?** Không; một bên là rate trên giờ, bên kia là đỉnh các rate 5m.
5. **Có nên `rate(sum(counter))` để giảm series không?** Không; reset của từng Counter có thể bị che.
6. **Nếu một phần subquery window thiếu dữ liệu, `avg_over_time` tự tính các mốc đó là 0 không?** Không.
7. **Giảm step từ 1m xuống 5s có tăng tần suất exporter gửi dữ liệu không?** Không.
8. **Khi nào cần recording rule?** Khi một biểu thức nặng được tái sử dụng thường xuyên, cần precompute và chấp nhận thêm series lưu trữ.

## 18. Checklist vận hành production

| Câu hỏi | Tiêu chí |
|---|---|
| Câu hỏi nghiệp vụ | Rõ đang tìm average, peak, percentiles của rate hay histogram quantile |
| Kiểu dữ liệu | `rate` chỉ áp vào Counter/histogram counter hợp lệ; biết output vector type |
| Cửa sổ trong | Chọn `[5m]`/`[10m]` theo scrape cadence, đủ samples, đúng mức smoothing |
| Cửa sổ ngoài | `[1h:...]` đúng phạm vi lịch sử cần phân tích |
| Resolution | Đã xác định rõ hoặc hiểu default `evaluation_interval`; không đặt quá dày |
| Outer step | Kiểm tra step của `query_range`/Grafana và lịch sử cần đọc |
| Căn chỉnh | Chấp nhận inner alignment độc lập và tính chất biên trái mở |
| Dữ liệu thiếu | Kiểm tra staleness, `up`, scrape gaps và missing values |
| Cardinality | Giới hạn label selectors và aggregate đúng thứ tự trước subquery |
| Chi phí | Ước lượng N series × range/step; không chạy cửa sổ tuần ở 1s trên prod |
| Rules | Biểu thức nặng lặp lại có cân nhắc recording rules và cadence hợp lý |
| Grafana | Không nhầm Grafana interval với subquery `:resolution` |
| Validation | Query được thử trên khoảng nhỏ, quan sát annotations/warnings và runtime |
| Rollback | Có query đơn giản hơn hoặc rule đã tính sẵn khi subquery vượt tài nguyên |

## 19. Tài liệu tham khảo chính thức

- [Prometheus — Querying basics / Subquery](https://prometheus.io/docs/prometheus/latest/querying/basics/#subquery): cú pháp `[range:resolution]`, result range vector, default resolution, `@` và `offset`.
- [Prometheus — Subquery Support (blog chính thức)](https://prometheus.io/blog/2019/01/28/subquery-support/): động cơ, ví dụ `min_over_time(rate(...)[30m:1m])`, căn chỉnh độc lập và tác động hiệu năng.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/#subquery): ví dụ subquery và nested subquery.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `max_over_time`, `avg_over_time`, `quantile_over_time`, `histogram_quantile`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `start`, `end`, `step` và tham số giới hạn.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): ghi sẵn biểu thức nhiều bước để tái sử dụng.
- [Prometheus — Query optimization guidance](https://prometheus.io/docs/prometheus/latest/querying/basics/#avoiding-slow-queries-and-overloads): giảm số series, thử table view trước và recording rules.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query range/step, biến panel và lời khuyên tối ưu high-cardinality queries.

**Ghi nhớ:** `rate(counter[5m])[1h:1m]` không scrape lại exporter; nó **đánh giá lại rate 5 phút** trên các mốc **1 phút** trong **cửa sổ một giờ**, rồi trả **range vector**. `max_over_time`, `avg_over_time` hoặc `quantile_over_time` quyết định cách tổng hợp chuỗi đó. Luôn phân biệt **inner window, subquery range/resolution và query_range outer step**, đồng thời giới hạn series/cửa sổ hợp lý để một biểu thức hữu ích không trở thành truy vấn quá tải TSDB.
