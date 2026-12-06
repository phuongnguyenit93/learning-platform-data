# Giới hạn tổng hợp phân vị đã được Summary tính sẵn

Một hệ thống có hai replica cùng phục vụ HTTP request. Replica A công bố p95 latency bằng **100 ms**, replica B công bố p95 bằng **900 ms**. Dashboard lấy `avg by (job) (...)` và hiển thị **500 ms** cho cả service. Con số này **không phải p95 của tất cả request**: nó chỉ là trung bình của **hai kết quả p95 riêng lẻ**. Khi số request và phân phối độ trễ của mỗi replica khác nhau, kết quả này có thể sai lệch nghiêm trọng so với SLO mà người vận hành muốn đánh giá.

Bài thuộc chương **Truy vấn phân phối** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Trong hành trình vận hành Prometheus — từ scrape, nhãn, discovery và relabeling đến PromQL, recording/alerting rules, TSDB, Grafana và cardinality — chúng ta cần phân biệt dữ liệu phân phối đã được **Summary tính phân vị tại client** với dữ liệu **Histogram** có thể gộp giữa nhiều replica. Đây là một trong những khác biệt quan trọng nhất khi thiết kế hệ thống đo latency.

**Kết luận nền tảng:** **phân vị đã tính sẵn của Summary không thể tổng hợp thành phân vị toàn dịch vụ bằng `sum`, `avg`, trung bình có trọng số, `quantile` hoặc `histogram_quantile`**. Ngược lại, các series `_sum` và `_count` của Summary **có thể cộng** để tính trung bình trên các observations, nếu dữ liệu đo cùng một đại lượng và không bị đếm trùng. Muốn p95 toàn service, cần dữ liệu biểu diễn **phân phối có thể gộp**, chẳng hạn classic hoặc native histogram.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện Summary trong exposition Prometheus qua `# TYPE ... summary`, nhãn `quantile` và các series `_sum`/`_count`.
2. Giải thích định nghĩa p50/p95/p99 theo phân phối observations, khác với trung bình, max và percentile **giữa các series**.
3. Chứng minh bằng ví dụ số vì sao `avg(...{quantile="0.95"})` và trung bình có trọng số các p95 địa phương không cho p95 toàn cục.
4. Viết đúng PromQL để tính **trung bình latency toàn service** và **tốc độ observations** từ `_sum`/`_count`.
5. Hiểu phạm vi **sliding window**, tập quantile cấu hình trước ở client, sự khác nhau giữa cửa sổ của Summary và cửa sổ PromQL.
6. Phân biệt ý nghĩa của `max by(job)(summary{quantile="0.95"})` với p95 của một service; áp dụng thận trọng cho cảnh báo replica xấu.
7. Chuyển yêu cầu tổng hợp p95/SLO sang classic hoặc native histogram, với PromQL phù hợp và đánh giá sai số, chi phí và khả năng tương thích.
8. Chẩn đoán biểu đồ rỗng, Summary không có quantile, lỗi thống kê, cảnh báo sai và migration Micrometer/Spring Boot.

## 2. Quantile là gì và cần tập dữ liệu nào để tính?

Một `φ`-quantile là giá trị tại vị trí phân vị `φ` trong **phân phối observations**. Ví dụ:

| Giá trị `φ` | Tên thường gọi | Câu hỏi |
|---|---|---|
| 0.50 | Median / p50 | Khoảng một nửa observations không vượt quá mức nào? |
| 0.90 | p90 | Khoảng 90% observations không vượt quá mức nào? |
| 0.95 | p95 | Khoảng 95% observations không vượt quá mức nào? |
| 0.99 | p99 | Khoảng 99% observations không vượt quá mức nào? |

Giá trị quantile phụ thuộc **thứ tự và phân bố toàn bộ observations**, không chỉ tổng hoặc số lượng. Trong một tập hữu hạn, cách nội suy của các thuật toán phân vị có thể khác nhau; ví dụ thực hành trong bài dùng quy ước **nearest-rank** để dễ tính tay, còn Prometheus Summary/Histogram có thuật toán và sai số riêng.

Giả sử một service xử lý các duration:

```text
Tập A: [0.10, 0.10, 0.10, 0.10, 0.10] giây
Tập B: [0.90, 0.90, 0.90, 0.90, 0.90] giây
```

Nếu gộp A và B, median/p95 của tập gộp được quyết định bởi **thứ tự của 10 durations**. Chỉ biết median/p95 của A và B, **không đủ** để khôi phục thứ tự của tất cả observations. Đó chính là lý do precomputed quantiles không phải một cấu trúc có thể cộng.

### Mean, quantile và max không thay thế nhau

| Đại lượng | Cần thông tin gì? | Có thể gộp qua nhiều replica thế nào? |
|---|---|---|
| Tổng observations | Số lần đo của mỗi replica | **Cộng counts** nếu tập observations không chồng nhau |
| Tổng durations | Tổng duration của mỗi replica | **Cộng sums** nếu cùng đơn vị, dữ liệu không trùng |
| Mean duration | Tổng durations và tổng counts | **Tổng sums / tổng counts** |
| p95 duration | Thông tin về **phân bố/rank** của các durations | Cần raw observations hoặc cấu trúc phân phối có thể hợp nhất như histogram |
| Giá trị lớn nhất | Max thật của từng tập | Có thể lấy max của các **max thật** cùng phạm vi; không áp quy tắc này cho p95 |

Một p95 bằng 900 ms không nói có bao nhiêu request, những request còn lại nhanh hay chậm, cũng không cho biết các giá trị ở quanh ranh giới 95%. Khi gộp nhiều tập request, thông tin bị mất ấy lại chính là điều cần thiết.

## 3. Summary xuất gì trên endpoint Prometheus?

Một Summary client-side có thể công bố fragment exposition:

```text
# HELP http_request_duration_seconds Duration of HTTP requests.
# TYPE http_request_duration_seconds summary
http_request_duration_seconds{job="api",instance="api-a",quantile="0.5"} 0.11
http_request_duration_seconds{job="api",instance="api-a",quantile="0.95"} 0.28
http_request_duration_seconds{job="api",instance="api-a",quantile="0.99"} 0.53
http_request_duration_seconds_sum{job="api",instance="api-a"} 132.5
http_request_duration_seconds_count{job="api",instance="api-a"} 850
```

Đây là ví dụ minh họa với tên metric `http_request_duration_seconds`; trên ứng dụng thực tế, tên và labels phải lấy từ `/metrics` hoặc `/actuator/prometheus` sau naming convention, không suy đoán từ tên meter Java.

| Series | Nguồn thông tin | Tính chất |
|---|---|---|
| `...{quantile="0.5"}` | Median ước lượng tính tại client | Gauge-like, giá trị có thể lên hoặc xuống |
| `...{quantile="0.95"}` | p95 ước lượng tính tại client | Gauge-like, **không cộng/gộp được để thành p95 global** |
| `...{quantile="0.99"}` | p99 ước lượng tính tại client | Gauge-like, cùng hạn chế tổng hợp |
| `..._sum` | Tổng giá trị tất cả observations | Counter-like nếu observations **không âm** |
| `..._count` | Số observations tích lũy | Counter-like, có thể dùng `rate`/`increase` |

**Không phải Summary nào cũng xuất quantile.** Theo quy ước client library, Summary chỉ có `_sum` và `_count` vẫn là Summary hợp lệ. Một registry có thể xuất Summary **không có nhãn `quantile`** nếu chưa cấu hình tính quantiles ở client.

### 3.1. Khác nhau giữa quantile và label

`quantile="0.95"` là nhãn dùng để **đánh dấu phân vị được tính trước**; nó **không phải nhãn nghiệp vụ thông thường** và không được ứng dụng dùng tùy tiện để tạo một chiều metric khác. Nếu Summary có ba quantiles p50, p95, p99, chúng được export thành **ba time series float riêng** cho mỗi bộ labels `job`/`instance`/`route`/... .

Ví dụ:

```promql
# p95 đã được client tính cho TỪNG series Summary đang có.
http_request_duration_seconds{job="api",quantile="0.95"}
```

Selector trên chỉ lấy những p95 client-side đã xuất. Nó **không** yêu cầu Prometheus tự tính p95 mới từ `_sum`/`_count`.

## 4. Summary tính quantile ở đâu và theo cửa sổ nào?

```mermaid
flowchart LR
  OBS["Request durations<br/>ở từng replica"] --> SA["Summary A<br/>p95 local, sum, count"]
  OBS --> SB["Summary B<br/>p95 local, sum, count"]
  SA --> SCR["Prometheus scrape"]
  SB --> SCR
  SCR --> TSDB["TSDB: samples theo thời gian"]
  TSDB --> Q["PromQL / Grafana"]
  Q --> LOC["Xem p95 từng replica"]
  Q --> AVG["Gộp sum/count thành mean"]
  Q -. "Không đủ thông tin" .-> GLOBAL["p95 từ mọi requests"]
```

Summary truyền thống thường tính quantile bằng cấu trúc dữ liệu **trong tiến trình ứng dụng**, trên **cửa sổ trượt/cơ chế decay** được cấu hình trước. Ví dụ một implementation có thể tính trên các observations của 10 phút gần đây, trong khi `_sum` và `_count` lại tích lũy từ khi tiến trình chạy. Thuật toán, tuổi dữ liệu, số buckets thời gian và tình huống không có observations phụ thuộc thư viện client.

Hệ quả:

- **Phiên bản ứng dụng/cấu hình quyết định quantile được công bố**: nếu chỉ cấu hình p95, không thể suy chính xác p99 sau này từ riêng p95.
- **Cửa sổ quantile do client quyết định**: query `summary{quantile="0.95"}[1h]` chỉ lấy **những lần scrape của p95 đã tính trước**, không khiến client tính lại một p95 trên 1 giờ raw requests.
- **Scrape interval khác quantile window**: scrape mỗi 15 giây là lấy một ảnh chụp của estimator, không có nghĩa cửa sổ tính p95 dài 15 giây.
- **Không có observations mới**: cách estimator reset/expire/report zero/NaN phụ thuộc implementation; không coi một sample p95 hiện còn là bằng chứng vừa có request.
- **Khác tuổi dữ liệu giữa replicas**: nếu mỗi replica khởi động/rotate window khác thời điểm, cùng nhãn `quantile="0.95"` chưa chắc mô tả đúng cùng tập thời gian request.

### 4.1. Không nhầm thời gian đánh giá PromQL với cửa sổ của client

```promql
avg_over_time(
  http_request_duration_seconds{
    job="api",
    instance="api-a",
    quantile="0.95"
  }[1h]
)
```

Đây là **trung bình các giá trị p95 client-side được Prometheus scrape trong 1 giờ**. Nó **không** phải “p95 của mọi HTTP requests trong một giờ”. Các sample p95 có thể được tính trên các **cửa sổ trượt chồng lấp**, số observations mỗi cửa sổ khác nhau, rồi được trung bình theo số lần scrape (không phải theo số requests).

Tương tự:

```promql
max_over_time(
  http_request_duration_seconds{quantile="0.95"}[1h]
)
```

là **giá trị p95 đã xuất lớn nhất trong 1 giờ** cho từng time series, không phải p95 của tất cả durations trong 1 giờ. Đây vẫn có thể là một tín hiệu hữu ích khi điều tra **worst client-side p95 observed**, miễn dashboard đặt tên chính xác.

## 5. Chứng minh bằng số: trung bình hai p95 có thể sai xa

### 5.1. Hai replica có số requests bằng nhau

Giả sử mỗi replica xử lý 100 requests trong cùng một cửa sổ:

| Replica | 100 durations | p95 địa phương |
|---|---|---:|
| A | Cả 100 requests đều 0.10 giây | 0.10 giây |
| B | Cả 100 requests đều 0.90 giây | 0.90 giây |

Một dashboard viết:

```promql
# SAI nếu đặt tên panel "p95 của toàn service".
avg by (job) (
  http_request_duration_seconds{job="api",quantile="0.95"}
)
```

Kết quả:

\[
\frac{0.10+0.90}{2}=0.50\ \mathrm{giây}
\]

Nhưng tập **200 requests gộp lại** chứa 100 giá trị 0.10 và 100 giá trị 0.90. Theo nearest-rank, observation vị trí `ceil(0.95 × 200) = 190` là **0.90 giây**. **p95 thực của tập gộp là 0.90 giây, không phải 0.50 giây**.

Sai lệch 400 ms trong ví dụ này đủ để dashboard tuyên bố đạt một SLO 600 ms, mặc dù 50% requests thực sự mất 900 ms và p95 toàn cục không đạt.

### 5.2. Hai replica có số requests chênh lệch lớn

Giả sử:

| Replica | Số requests | Durations trong ví dụ | p95 local |
|---|---:|---|---:|
| A | 100 | 100 requests đều 0.10 giây | 0.10 giây |
| B | 1 | 1 request mất 5.00 giây | 5.00 giây |

Trong ví dụ nearest-rank, p95 tập 101 requests nằm ở vị trí `ceil(0.95 × 101)=96`, vẫn là **0.10 giây** vì 100 requests đầu đều 0.10.

Nếu trung bình các p95 local:

\[
(0.10+5.00)/2=2.55\ \mathrm{giây}
\]

Nếu tìm cách “sửa” bằng trung bình có trọng số số requests:

\[
\frac{100\times0.10+1\times5.00}{101}
=\frac{15}{101}\approx0.1485\ \mathrm{giây}
\]

Kết quả có trọng số **vẫn không bằng p95 toàn cục** 0.10 giây. Đáng chú ý, 0.1485 giây lại chính là **mean duration** của bộ dữ liệu này, bởi mỗi replica ở đây có tất cả durations bằng nhau. Trong dữ liệu thật, **trung bình có trọng số các p95 local cũng không đảm bảo bằng mean**; công thức đúng cho mean phải dùng `_sum` và `_count`, không dùng p95.

### 5.3. Bảng các cách tổng hợp sai

| Cách làm | Tính được gì? | Có phải p95 requests toàn service? |
|---|---|---|
| `avg(local_p95)` | Trung bình p95 giữa các replica, mỗi replica trọng số bằng nhau | **Không** |
| `sum(local_p95)` | Tổng các số p95, thường vô nghĩa về latency | **Không** |
| `max(local_p95)` | P95 local **cao nhất trong các replica đang có** | **Không**, nhưng có thể hữu ích để quan sát replica xấu |
| `min(local_p95)` | P95 local **thấp nhất** | **Không** |
| `quantile(0.95, local_p95)` | P95 **của các giá trị p95 theo replica** | **Không** |
| `sum(p95_i × count_i) / sum(count_i)` | Trung bình có trọng số của local p95 values | **Không** |
| `sum(_sum) / sum(_count)` (đúng theo rate) | Mean duration toàn service | **Không phải p95**, nhưng là mean có ý nghĩa |
| Histogram gộp buckets rồi `histogram_quantile` | P95 ước lượng từ **phân phối gộp** | **Có**, với sai số theo cấu trúc histogram |

**Tổng quan toán học:** phép cộng/mean của một phân phối chỉ cần **sum và count**; quantile là phép toán **phi tuyến trên thứ hạng**, nên một vài điểm quantile riêng lẻ không đủ thông tin để gộp các phân phối.

## 6. Sai lầm PromQL thường gặp khi làm p95 toàn dịch vụ

### 6.1. Lấy trung bình các p95 local

```promql
# SAI về ý nghĩa: đây không phải service-wide p95.
avg by (job) (
  http_request_duration_seconds{quantile="0.95"}
)
```

Biểu thức hợp lệ về cú pháp, nhưng **phân vị thống kê bị đổi nghĩa**. Grafana có thể vẽ một đường trông mượt và rất hợp lý, nên lỗi này dễ tồn tại lâu.

### 6.2. Dùng hàm `quantile()` lên quantile đã tính sẵn

```promql
# SAI nếu muốn p95 của mọi requests.
quantile by (job) (
  0.95,
  http_request_duration_seconds{quantile="0.95"}
)
```

`quantile(0.95, v)` tính phân vị **giữa những giá trị float có trong instant vector v**. Ở đây mỗi phần tử là **p95 của một replica** — một tầng phân vị của các phân vị, không phải quantile của các observations gốc.

Việc viết đúng ký hiệu `0.95` ở cả tên label và hàm **không làm phép toán trở nên đúng**. Số quantiles mà client công bố cũng không đủ để nội suy ra quantile mới của tập hợp nhiều replicas.

### 6.3. Dùng `rate()` lên series quantile

```promql
# SAI ý nghĩa: summary quantile là gauge-like, không phải Counter.
rate(http_request_duration_seconds{quantile="0.95"}[5m])
```

`rate()` dùng cho Counter hoặc counter histogram. Giá trị p95 client-side có thể **tăng hoặc giảm bình thường**, nên `rate` hiểu sự giảm như reset có thể cho kết quả vô nghĩa. Query đúng để **xem p95 local hiện hành** là selector trực tiếp:

```promql
http_request_duration_seconds{quantile="0.95"}
```

### 6.4. Gọi histogram_quantile trên Summary quantile

```promql
# SAI: input là các float summary quantile, không phải buckets/histograms.
histogram_quantile(
  0.95,
  http_request_duration_seconds{quantile="0.95"}
)
```

`histogram_quantile` cần **classic histogram bucket series mang nhãn `le`** hoặc **native histogram samples**. Summary p95 chỉ là float kèm `quantile`, không có thông tin bucket để thuật toán histogram dùng. Query có thể không trả kết quả/annotation tùy dữ liệu, nhưng chắc chắn không khôi phục phân phối request đã bị mất.

## 7. Cái gì của Summary vẫn tổng hợp được?

Hai series `_sum` và `_count` chứa **sufficient statistics cho mean**. Chúng có tính cộng được nếu các instances đo cùng đại lượng, cùng đơn vị và mỗi observation không bị đếm trùng.

### 7.1. Mean latency trên từng replica

```promql
rate(
  http_request_duration_seconds_sum{job="api"}[5m]
)
/
rate(
  http_request_duration_seconds_count{job="api"}[5m]
)
```

Hai series `_sum`/`_count` có cùng các nhãn nghiệp vụ theo từng Summary family; `rate` trước khi chia để xử lý reset Counter và đo mean trên cửa sổ **PromQL 5 phút**. Kết quả có đơn vị **giây/request** khi duration nguồn tính giây.

Nếu count rate bằng 0, kết quả có thể `NaN` hoặc vô hạn và không đại diện mean; cần xử lý **no traffic** riêng, không mặc định kết quả bằng 0.

### 7.2. Mean latency toàn service: aggregate trước khi chia

```promql
sum by (job) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

Trình tự rất quan trọng:

1. `rate(_sum[5m])` cho tốc độ cộng duration (giây/giây) **mỗi series**.
2. `rate(_count[5m])` cho request/giây **mỗi series**.
3. `sum by(job)` **trên mỗi vế** cộng observations từ các replica cùng job.
4. Chia hai tổng để có **mean duration được cân theo số observations**.

Trong ví dụ 100 requests 0.10 giây và 1 request 5 giây (cùng cửa sổ lý tưởng), mean:

\[
\frac{100\times0.10+1\times5.00}{100+1}
=\frac{15}{101}\approx0.1485\ \mathrm{giây}
\]

Đây là **mean hợp lệ của 101 requests**, nhưng **không phải p95** (p95 nearest-rank là 0.10 giây).

### 7.3. Sai: trung bình mean của từng instance

```promql
# SAI cho mean toàn service nếu các instance có request counts khác nhau.
avg by (job) (
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
```

Biểu thức này cân trọng số **các replica bằng nhau**, không cân **mỗi request bằng nhau**. Khi một replica xử lý 1000 requests và replica khác chỉ một request, average of averages thường làm lệch mean. Hãy dùng **sum(rate(_sum)) / sum(rate(_count))**.

### 7.4. Count và throughput cũng dùng được

```promql
# Tổng observations/giây cho service.
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

```promql
# Số observations tăng ước lượng trong 30 phút.
sum by (job) (
  increase(http_request_duration_seconds_count[30m])
)
```

`increase`/`rate` xử lý reset trên từng Counter series nếu được tính **trước** phép `sum`. Không dùng `rate(sum(_count))` thông qua subquery để “tiết kiệm series”: cộng counters trước có thể che reset của từng replica.

### 7.5. Lưu ý dữ liệu âm

Với duration request, observations không âm nên `_sum` thường tăng như Counter. Nhưng Summary cũng có thể quan sát một đại lượng **âm** như nhiệt độ thay đổi hay signed deltas. Nếu tổng observations có thể giảm vì giá trị âm, `rate(_sum[5m])` sẽ hiểu mức giảm như Counter reset và có thể sai. Đây là **giới hạn của cách tính rate trên `_sum`** đối với những quan sát âm, không phải riêng lỗi Summary quantile. Cần thiết kế metric phù hợp (ví dụ tách dòng quan sát dương/âm) thay vì coi mọi `_sum` là Counter tăng.

## 8. Summary có thể trả lời gì trong vận hành?

| Câu hỏi | Dùng Summary quantile được? | Cách hiểu đúng |
|---|---|---|
| P95 hiện tại của **một instance** | Có, nếu client xuất p95 | Ước lượng p95 trong cửa sổ client định nghĩa |
| Instance nào có p95 local cao nhất? | Có | Dùng `topk` hoặc `max` trên các p95 local |
| P95 toàn bộ requests qua 50 replicas? | **Không** | Không gộp precomputed quantiles |
| Mean latency toàn service trong 5 phút? | Có, nhờ `_sum`/`_count` | `sum(rate(_sum)) / sum(rate(_count))` |
| Tổng request rate toàn service? | Có, nhờ `_count` | `sum(rate(_count))` |
| P99 toàn service nếu client chỉ xuất p95? | **Không** | Phải có dữ liệu histogram hoặc raw observations |
| P95 của requests trong bất kỳ cửa sổ 2 giờ tùy chọn? | **Không** | `[2h]` trên local p95 không khôi phục raw distribution |
| Phần trăm requests dưới SLO 300 ms? | Không từ chỉ p95/sum/count | Cần bucket/phân phối theo ngưỡng hoặc Counter riêng |
| Có một replica bị chậm bất thường? | Có thể | So p95 local theo replica, xem traffic count và coverage |

### 8.1. Alert về p95 **local** là hợp lệ nếu đặt tên đúng

```promql
# Tìm các replica có local p95 vượt 300 ms.
http_request_duration_seconds{
  job="api",
  quantile="0.95"
} > 0.3
```

Hoặc tính **p95 local cao nhất** trong nhóm:

```promql
max by (job) (
  http_request_duration_seconds{quantile="0.95"}
)
```

Đây là `worst-replica local p95`, không phải `service-wide p95`. Nó có thể phù hợp để phát hiện replica tail latency xấu trong một vùng, nhưng một replica ít traffic có p95 thiếu ổn định vẫn có thể làm alert nhiễu.

Một kiểm tra hỗ trợ:

```promql
count by (job) (
  http_request_duration_seconds{quantile="0.95"}
)
```

Đếm **số series p95 local hiện có** trong nhóm, không tự động bằng số replica kỳ vọng; mỗi instance có thể có nhiều nhãn `route`/`method`/`status`, hoặc một replica không có metric. Muốn đếm replicas thực sự, cần đảm bảo một series p95 trên mỗi instance sau khi chọn các dimension phù hợp.

### 8.2. Topk có thể hữu ích hơn average

```promql
topk(
  5,
  http_request_duration_seconds{
    job="api",
    quantile="0.95"
  }
)
```

Truy vấn cho thấy **năm time series có p95 local cao nhất**. Nếu Summary phân theo `route`/`method`, các phần tử có thể cùng instance nhưng khác route — đọc labels trước khi gọi đây là top 5 replicas.

### 8.3. So p95 local phải cùng phạm vi và đơn vị

Đừng so p95 của instance A đo `route="/checkout"` trong cửa sổ 1 phút với instance B đo mọi request trong cửa sổ 10 phút. Cũng đừng gộp duration seconds với duration milliseconds, hay histogram route khác. Thống nhất **định nghĩa observations, labels, time window, registry version và units** trước khi so.

## 9. Classic Histogram: giữ thông tin buckets để tổng hợp

Nếu cần **p95 của mọi requests qua nhiều instances**, classic Histogram cho Prometheus các **bucket counters** tích lũy. Ví dụ một service có bucket boundaries `0.1s`, `0.3s`, `1.0s` và `+Inf`:

```text
# HELP http_request_duration_seconds Request durations.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{job="api",instance="api-a",le="0.1"} 80
http_request_duration_seconds_bucket{job="api",instance="api-a",le="0.3"} 96
http_request_duration_seconds_bucket{job="api",instance="api-a",le="1.0"} 100
http_request_duration_seconds_bucket{job="api",instance="api-a",le="+Inf"} 100
http_request_duration_seconds_sum{job="api",instance="api-a"} 13.8
http_request_duration_seconds_count{job="api",instance="api-a"} 100
```

Các số là dữ liệu minh họa. Mỗi `_bucket{le="X"}` đếm **tổng observations ≤ X** từ khi tiến trình ghi nhận (đối với classic counter histogram), nên buckets **tích lũy**, không phải các khoảng rời nhau. `le="+Inf"` chứa toàn bộ observations và cùng kỳ có thể đối chiếu với `_count`.

### 9.1. P95 toàn service bằng histogram_quantile

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(
      http_request_duration_seconds_bucket{job="api"}[5m]
    )
  )
)
```

Thứ tự:

1. Tính `rate(_bucket[5m])` **trên từng Counter bucket series** để xử lý reset của từng instance.
2. `sum by(job,le)` cộng các bucket rates **cùng ngưỡng `le`** từ mọi replica.
3. `histogram_quantile(0.95, ...)` ước lượng p95 **từ histogram đã gộp**.

**Không bỏ `le` khi tổng hợp classic histogram.** Hàm cần biết từng ngưỡng bucket để nội suy. Nếu muốn p95 theo route:

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Đây là p95 **trên mỗi route của cả service**, không phải trung bình p95 theo instance. Nhưng tên nhãn route có thể là `uri` ở framework khác; kiểm tra nhãn thực tế.

### 9.2. Điều kiện: buckets tương thích

Muốn cộng classic histograms đúng nghĩa, các replicas cần dùng **cùng tập ranh giới bucket** cho cùng metric và nhóm được tổng hợp. Nếu replica A xuất `le="0.1","0.3","1.0"` còn replica B chỉ xuất `le="0.2","0.5","1.0"`, `sum by(le)` cộng những ranh giới khác nhau và không cho một histogram gộp đáng tin cậy.

Khi rollout version thay đổi buckets, không mặc định kết quả `histogram_quantile` vẫn chính xác. Hãy chuẩn hóa bucket configs, kiểm tra labels `le`, đối chiếu `+Inf`/`_count`, hoặc cân nhắc loại histogram có khả năng hòa giải schema phù hợp.

### 9.3. Sai số ước lượng histogram

Classic histogram **không giữ mọi duration**, nên `histogram_quantile` nội suy trong bucket nơi quantile rơi vào. Khi buckets thưa (ví dụ từ 300 ms thẳng lên 2 giây), p95 ước lượng có thể sai đáng kể theo **giá trị latency**. Muốn đo sát SLO 300 ms, cần bucket boundaries gần ngưỡng.

**Quantile có thể tổng hợp ≠ quantile chính xác tuyệt đối.** Histogram giải quyết khả năng gộp, nhưng độ chính xác phụ thuộc bucket design và algorithm.

## 10. Native Histogram: mẫu phân phối có thể gộp

Prometheus còn hỗ trợ **native histogram samples**: một mẫu chứa cấu trúc count/sum/buckets, thay vì một series float cho mỗi classic bucket. Nếu exporter, ingestion, remote storage và phiên bản Prometheus của bạn hỗ trợ đúng native histogram:

```promql
# P95 toàn service từ native histogram counter.
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Khác biệt với classic:

- Không dùng suffix `_bucket`/label `le` để chọn từng bucket float; input là **native histogram samples**.
- `rate()` xử lý các counter histogram samples, rồi `sum by(job)` gộp phân phối.
- `histogram_quantile()` đọc cấu trúc histogram gộp để ước lượng p95.
- Nếu các native histogram schemas có độ phân giải khác nhau, Prometheus có cơ chế hòa giải các schema tương thích, thường hạ về độ phân giải chung; với custom bucket layouts (NHCB), cần đặc biệt kiểm tra tương thích.
- Không phải cứ có tên `http_request_duration_seconds` là native histogram; metric Summary cũng có thể dùng tên đó nhưng mẫu là float quantile. Kiểm tra loại sample/exposition/API thực tế.

### 10.1. Average và throughput với native histogram

```promql
# Mean duration toàn service; chỉ áp dụng nếu nguồn là native histogram.
sum by (job) (
  histogram_sum(rate(http_request_duration_seconds{job="api"}[5m]))
)
/
sum by (job) (
  histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
)
```

```promql
# Observations/s cho mỗi job.
sum by (job) (
  histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
)
```

`histogram_avg(rate(...))` cũng trả average theo từng histogram; **không lấy `avg by(job)(histogram_avg(...))`** làm mean toàn service nếu volumes khác nhau — vẫn phải gộp tổng sums/counts trước khi chia.

### 10.2. Chọn giữa Summary, classic và native

| Tiêu chí | Summary có precomputed quantile | Classic Histogram | Native Histogram |
|---|---|---|---|
| Tính p95 từng instance | Có, tính ở client | Có, PromQL ước lượng từ buckets | Có, PromQL ước lượng từ histogram |
| P95 tổng hợp nhiều replicas | **Không** | **Có**, khi cùng bucket boundaries | **Có**, khi data/schema tương thích |
| Thay p95 thành p99 sau triển khai | Không nếu không xuất sẵn p99 | Có | Có |
| Đổi cửa sổ từ 5m sang 1h ngay trong PromQL | Không thể tính lại quantile raw từ Summary | Có | Có |
| Mean từ sum/count | Có | Có | Có |
| Phân tích tỷ lệ dưới SLO threshold | Không chỉ từ quantile/sum/count | Có nếu bucket ở ngưỡng hoặc dùng xấp xỉ thích hợp | Có qua `histogram_fraction`/tính trên phân phối |
| Chi phí client lúc quan sát | Tính quantile tại client có thể tốn tài nguyên | Tăng bucket counters | Tùy implementation, thường efficient cho observations |
| Chi phí TSDB | Quantile series + sum/count mỗi labelset | Một series mỗi bucket + sum/count | Một histogram sample dạng phức hợp mỗi labelset |
| Chi phí query | Query local p95 đơn giản | Nhiều bucket series + nội suy | Xử lý native samples + nội suy |
| Tính linh hoạt | Bị giới hạn bởi quantiles và client window cấu hình trước | Giới hạn sai số bởi buckets | Giới hạn sai số bởi resolution/schema |

**Lựa chọn thực dụng:** nếu nền tảng hỗ trợ native histograms end-to-end và nhu cầu cho phép, thường ưu tiên chúng cho phân phối cần tổng hợp. Nếu chưa thể dùng native, classic histogram có buckets tương thích là lựa chọn phổ biến. Summary phù hợp khi **chỉ cần phân vị địa phương** và chấp nhận không thể tái tính/gộp, cùng giới hạn quantile window.

## 11. SLO: điều quan trọng không phải chỉ có một p95

Giả sử SLO là “95% requests hoàn thành trong **300 ms**”. Có hai cách kiểm tra gần nhau nhưng khác nhau:

1. `p95 latency < 0.3s` là phép đánh giá trên một **ước lượng phân vị**.
2. `fraction requests ≤ 0.3s >= 0.95` là phép đếm **số requests đạt ngưỡng**.

Với classic histogram có bucket đúng `le="0.3"`, cách thứ hai đo trực tiếp tỷ lệ đạt ngưỡng theo bucket:

```promql
sum by (job) (
  rate(
    http_request_duration_seconds_bucket{
      job="api",
      le="0.3"
    }[5m]
  )
)
/
sum by (job) (
  rate(
    http_request_duration_seconds_count{job="api"}[5m]
  )
)
```

Ở đây numerator đếm số observations ≤300ms mỗi giây và denominator đếm mọi observations mỗi giây. **Chỉ dùng selector `le="0.3"` nếu exporter thực sự có ranh giới này**. Nếu bucket gần nhất là `0.25` hoặc `0.5`, bạn không thể lấy nó rồi khẳng định đó là tỷ lệ ≤300 ms.

Với native histogram có hỗ trợ:

```promql
histogram_fraction(
  0,
  0.3,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Tỷ lệ ở đây **ước lượng từ histogram**, độ chính xác phụ thuộc schema/buckets; ngưỡng đầu `0` phù hợp cho durations không âm, nhưng với đại lượng có giá trị âm phải điều chỉnh ngưỡng cho đúng. Đối với latency SLO quan trọng, cần kiểm tra sai số gần boundary và lựa chọn cấu trúc histogram thích hợp.

**Không thể viết một truy vấn tương đương chính xác chỉ dựa trên Summary `quantile="0.95"` và `_sum`/`_count`**. Nếu client chỉ xuất một p95 và mean, nó không cung cấp số requests dưới 300 ms.

## 12. Micrometer và Spring Boot: percentiles vs histogram

Trong Micrometer, `Timer` và `DistributionSummary` hỗ trợ hai họ cấu hình:

- `publishPercentiles(...)`: **tính percentiles tại client** cho từng Meter.Id (tên + tags), rồi xuất những giá trị được cấu hình; không thể gộp qua các tagsets.
- `publishPercentileHistogram()`: **xuất phân phối thành buckets** phù hợp backend; Prometheus có thể tính percentile từ histogram đã gộp.
- `serviceLevelObjectives(...)`: thêm các ranh giới đặc biệt quan trọng cho ngưỡng SLO; cần kiểm tra loại output thực sự của Prometheus registry.
- `minimumExpectedValue(...)`/`maximumExpectedValue(...)`: tùy implementation có thể giảm số bucket/định phạm vi độ chính xác, tránh quá nhiều series.

### 12.1. Client-side p95 (không gộp được)

```java
Timer localTimer = Timer.builder("checkout.payment.duration")
    .description("Time spent processing payments.")
    .tag("operation", "charge")
    .publishPercentiles(0.50, 0.95, 0.99)
    .register(meterRegistry);

localTimer.record(Duration.ofMillis(120));
```

Với Prometheus registry tương thích, Timer có thể được xuất dạng Summary với quantile label cho mỗi bộ tags (tên metric và hành vi cụ thể phụ thuộc Micrometer/Prometheus Java Client version). Ví dụ:

```text
checkout_payment_duration_seconds{operation="charge",quantile="0.95"} 0.18
checkout_payment_duration_seconds_sum{operation="charge"} 51.2
checkout_payment_duration_seconds_count{operation="charge"} 310
```

**Không suy** rằng `p95=0.18` được tính từ `51.2/310`: thương số đó là mean, không phải p95.

### 12.2. Histogram phục vụ aggregate p95

```java
Timer histogramTimer = Timer.builder("checkout.payment.duration")
    .description("Time spent processing payments.")
    .tag("operation", "charge")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(meterRegistry);

histogramTimer.record(Duration.ofMillis(120));
```

Với classic histogram được xuất:

```promql
histogram_quantile(
  0.95,
  sum by (operation, le) (
    rate(
      checkout_payment_duration_seconds_bucket{
        operation="charge"
      }[5m]
    )
  )
)
```

Trong code ứng dụng thật, **không đăng ký hai Timer cùng tên + tags với các cấu hình phân phối khác nhau rồi kỳ vọng có cả Summary và Histogram**. Đặc biệt, Prometheus Java Client 1.x dùng với registry Micrometer hiện hành có giới hạn **không thể vừa xuất client-side quantiles và histogram dưới cùng một metric name** theo cùng kiểu như các thư viện cũ. Chọn chiến lược phù hợp và kiểm tra output của version đang dùng.

### 12.3. Cấu hình qua Spring Boot

Spring Boot Actuator với Micrometer thường cho phép đặt phân phối theo **tên meter gốc**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus,metrics
  metrics:
    distribution:
      percentiles-histogram:
        checkout.payment.duration: true
      slo:
        checkout.payment.duration:
          - 100ms
          - 300ms
          - 1s
```

Cấu hình là **ví dụ cho Spring Boot có hỗ trợ các properties tương ứng**. Cần kiểm tra binding property `management.metrics.distribution.*`, Micrometer version và tên meter chính xác; không chép nguyên từ version này sang version khác mà không kiểm chứng. Khi dùng YAML với key có dấu chấm, các chi tiết binding và đơn vị duration phải tuân theo phiên bản Spring Boot.

Sau khi chạy ứng dụng, **không đoán** nó đã xuất Summary hay Histogram; kiểm tra thật:

```bash
curl -fsS http://localhost:8080/actuator/prometheus
```

Tìm `# TYPE` và các suffix `_bucket`/`_count`/`_sum`, hoặc native histogram samples thông qua định dạng exposition tương ứng. `/actuator/metrics/checkout.payment.duration` hiển thị dữ liệu Micrometer dưới tên meter gốc, còn `/actuator/prometheus` hiển thị **tên/nhãn Prometheus thực tế**.

### 12.4. Tránh nhầm metric name và unit

Micrometer Timer thường đo thời gian bằng giây khi xuất sang Prometheus, do đó có thể tạo `checkout_payment_duration_seconds`; Counter/Timer internals có suffix đặc biệt, thay đổi có thể phụ thuộc client version. Nếu exporter xuất `_seconds`, ngưỡng 300ms phải viết **0.3** trong PromQL.

Với DistributionSummary đo bytes, metric có thể dùng suffix `_bytes`; quantile 0.95 khi đó mang đơn vị **bytes**, không phải duration. Nguyên lý **không gộp được client-side quantile** vẫn giống nhau, nhưng ví dụ latency thresholds không áp dụng nguyên xi.

## 13. Chuyển Summary sang Histogram không hồi phục được dữ liệu quá khứ

Một sai lầm đáng chú ý khi cải tiến hệ thống:

> “Chúng ta đã lưu p95, _sum và _count của Summary suốt một năm. Chỉ cần thêm `histogram_quantile` vào dashboard là có thể tính p95 global một năm qua.”

**Không đúng.** Các samples Summary lịch sử đã mất thông tin phân bố cần thiết, nên:

- **Không thể dựng lại bucket counts** cho thời gian quá khứ chỉ từ p95/mean/count.
- Thêm `publishPercentileHistogram()` hôm nay chỉ tạo dữ liệu phân phối **từ thời điểm instrumentation mới hoạt động**.
- Dashboard phân tích thời gian trước migration không thể sử dụng histogram data chưa từng được ingest.
- Việc thay đổi output có thể ảnh hưởng tên metric, `# TYPE`, labels, số series, alerts, recording rules và remote storage.
- Trong rollout dần, một số replicas có thể đang xuất Summary, số khác xuất Histogram. Không gộp trực tiếp hai kiểu cùng tên nếu dẫn tới metric families không nhất quán; nên quản lý version, tên hoặc cutover strategy rõ ràng.

### 13.1. Kế hoạch migration an toàn

1. **Kiểm kê nhu cầu:** cần p95 toàn service, theo route, theo region hay chỉ phát hiện replica xấu? Xác định ngưỡng SLO và các nhóm labels.
2. **Chọn hình thức phân phối:** ưu tiên native histogram khi stack hỗ trợ; nếu classic, đặt buckets gần ngưỡng nghiệp vụ và thống nhất giữa replicas.
3. **Dự trù cardinality:** classic histograms tạo series cho mỗi `le` trên mỗi labelset; giới hạn `route`, `method`, `status`, region và các tags khác.
4. **Triển khai thử:** một environment/canary có test scrape; kiểm tra `# TYPE`, units, bucket layout và số series.
5. **Bảo vệ dashboard cũ:** nếu cần song song, dùng tên metric mới có kiểm soát, không pha Summary/Histogram cùng tên khi exporter không hỗ trợ.
6. **Cập nhật rules:** chuyển p95 local sang query histogram gộp đúng `le`/job hoặc native; sửa alert annotations để nêu p95 global.
7. **So kết quả:** so histogram-derived local p95 với Summary local p95 ở cùng phạm vi, hiểu sai số buckets/client estimator.
8. **Quản lý lịch sử:** đánh dấu cutover trên Grafana, giải thích khoảng trước migration thiếu global p95; đừng điền bằng average of p95.
9. **Theo dõi tải:** scrape payload size, `scrape_samples_post_metric_relabeling`, `prometheus_tsdb_head_series`, query latency, remote write.

## 14. Chi phí và cardinality: quan hệ giữa precision và series

Giả sử mỗi target đo latency theo:

```text
6 routes × 4 methods × 3 status groups = 72 tag combinations
```

Nếu thêm `20` bucket boundaries (đã tính cả `+Inf`) cho classic histogram, số series histogram dạng lý thuyết mỗi target xấp xỉ:

```text
72 combinations × (20 bucket series + _sum + _count)
= 72 × 22 = 1,584 series
```

Nhân 50 replicas có thể lên tới **79.200 series** cho một instrumentation family, **nếu mọi tổ hợp đều được đăng ký/phát sinh**. Đây là ước lượng để lập ngân sách, không phải khẳng định Prometheus luôn ingest đủ mọi tổ hợp; các labels thừa và bucket count thực tế phải đo ở exporter.

Ngược lại, một Summary xuất p50/p95/p99 cùng `_sum`/`_count` có thể tốn khoảng:

```text
72 combinations × (3 quantile series + _sum + _count)
= 72 × 5 = 360 series/target
```

Nhưng **ít series hơn không đồng nghĩa phù hợp cho SLO global**. Cần chọn loại metric theo mục tiêu thống kê trước, rồi tối ưu chi phí.

**Giảm chi phí đúng cách:** giới hạn số route theo route template, không dùng raw user ID/request ID, loại tags không cần thiết, cấu hình buckets/resolution theo SLO, và cân nhắc recording rules cho các query histogram tốn tài nguyên, thay vì dùng công thức p95 sai chỉ để dashboard chạy nhanh.

## 15. Recording rules: lưu p95 đã gộp đúng cách

Với classic histogram đã được kiểm chứng có cùng buckets trên replicas:

```yaml
groups:
  - name: api-latency
    interval: 1m
    rules:
      - record: job:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, le) (
              rate(
                http_request_duration_seconds_bucket{
                  job="api"
                }[5m]
              )
            )
          )

      - record: job:http_request_duration_seconds:mean_5m
        expr: |
          sum by (job) (
            rate(
              http_request_duration_seconds_sum{
                job="api"
              }[5m]
            )
          )
          /
          sum by (job) (
            rate(
              http_request_duration_seconds_count{
                job="api"
              }[5m]
            )
          )
```

**Chú ý thiết kế:** rule `p95_5m` chỉ có ý nghĩa nếu nguồn là **classic histogram**, không phải Summary. Mean rule có thể dùng cả Summary lẫn classic histogram (khi có `_sum`/`_count`). Đối với một dòng native histogram thuần túy, mean dùng `histogram_sum`/`histogram_count` thay vì mặc định có các suffix dạng float.

```promql
# Dùng trong Grafana sau khi recording rule đã hoạt động.
job:http_request_duration_seconds:p95_5m{job="api"}
```

Recording rule không thể **chữa dữ liệu Summary lịch sử đã mất phân phối**. Nó chỉ ghi **kết quả từ biểu thức tại các thời điểm rule evaluation**. Nếu chọn sai biểu thức `avg(local_p95)`, ghi vào rule chỉ làm **lưu lâu dài một phép tính sai nghĩa**, không khiến nó thành p95 toàn service.

### 15.1. Alerting phải biết đang dùng loại p95 nào

**Alert local worst-replica p95:**

```yaml
groups:
  - name: replica-latency
    rules:
      - alert: ApiReplicaLocalP95High
        expr: |
          http_request_duration_seconds{
            job="api",
            quantile="0.95"
          } > 0.3
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 địa phương cao tại {{ $labels.instance }}"
```

**Alert p95 toàn service dựa trên histogram:**

```yaml
groups:
  - name: service-latency
    rules:
      - alert: ApiServiceP95High
        expr: |
          job:http_request_duration_seconds:p95_5m{
            job="api"
          } > 0.3
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 toàn dịch vụ API vượt 300 ms"
```

Hai alerts trả lời hai câu hỏi khác nhau. Dù có `for: 10m`, ngưỡng 300 ms và thời lượng 10 phút chỉ là ví dụ; cần xác định SLO, cửa sổ đo, traffic tối thiểu và missing data. Một job mất toàn bộ metric p95 có thể không fire alert so sánh ngưỡng vì vector rỗng; phải có cảnh báo scrape/inventory riêng.

## 16. Grafana: đặt nhãn panel để không đánh lừa người xem

Một dashboard có thể có cả local quantiles và service-wide histogram quantiles, miễn các panel ghi đúng:

| Panel | Query khái niệm | Tên nên dùng |
|---|---|---|
| Local Summary p95 theo instance | `summary{quantile="0.95"}` | “P95 ước lượng mỗi replica” |
| P95 local lớn nhất | `max by(job)(summary{quantile="0.95"})` | “Worst-replica local p95” |
| Trung bình các local p95 | `avg by(job)(summary{quantile="0.95"})` | “Mean of replica-local p95s” — **không dùng làm SLO global** |
| Mean toàn service | `sum(rate(_sum))/sum(rate(_count))` | “Mean latency, toàn service” |
| P95 toàn service classic | `histogram_quantile(0.95, sum by(le,job)(rate(_bucket)))` | “P95 ước lượng toàn service” |
| P95 toàn service native | `histogram_quantile(0.95, sum by(job)(rate(native)))` | “P95 ước lượng toàn service (native)” |

**Grafana unit:** nếu duration ở seconds, dùng unit hiển thị `seconds (s)` và có thể format thành ms. Không nhân 1000 hai lần hoặc lấy nhãn p95 đã có đơn vị ms nhưng đặt threshold 0.3 (s) theo thói quen.

**Grafana step:** một query_range trên panel gọi cùng biểu thức tại nhiều timestamps; nó **không thay đổi quantile window đã cấu hình trong Summary client**. Một grafana transformation “Reduce → mean” trên các local p95 lines cũng chỉ tạo mean của **các p95 đã xuất**, không phải pooled p95.

## 17. Dữ liệu vắng, ít requests và sai lệch khi đánh giá quantile

P95 là phép thống kê trên một tập observations. Khi một instance có rất ít requests, các vấn đề sau thường nổi bật:

- **Kích thước mẫu nhỏ:** nếu chỉ có một hoặc vài requests trong cửa sổ, p95 local có thể gần bằng max và biến động mạnh theo mỗi request; không đại diện tail latency dài hạn.
- **Sliding-window khác nhịp scrape:** client có thể cập nhật theo cửa sổ, còn Prometheus chỉ lấy snapshot theo scrape interval; một spike ngắn có thể xuất hiện hoặc biến mất tùy thời điểm.
- **Replica mới restart:** `_count` reset, estimator quantile có thể chưa đủ observations; không nên so ngang với replica chạy nhiều giờ mà không kiểm tra traffic.
- **Series vắng:** nếu một Summary chỉ được đăng ký khi có request đầu tiên, job không có traffic hoặc chưa được instrument có thể không có quantile series; `avg by(job)` vẫn tính trên những series **còn lại**, không phát tín hiệu cho replica bị mất.
- **Staleness:** khi target ngừng scrape, quantile series có thể rời instant vector; `max by(job)` có thể giảm vì replica chậm nhất đã biến mất, không phải latency được cải thiện.
- **Tập labels khác nhau:** Summary theo route, method, status có thể tạo nhiều p95 local trên **cùng replica**; `avg by(job)` vô tình cân ngang mọi tổ hợp, gồm các route rất ít traffic.

### 17.1. Không có mẫu không có nghĩa p95 bằng zero

Với một job không có observations trong cửa sổ cần đo, không có một p95 latency hợp nghĩa. Đừng lấp mọi missing quantile bằng 0 bằng `or vector(0)` hoặc biến “No data → zero” trong Grafana: dashboard có thể chuyển từ “không có dữ liệu” sang “p95 tuyệt vời bằng 0 ms”.

Hãy theo dõi riêng:

```promql
# Requests/s theo Summary _count.
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

```promql
# Các target còn active nhưng scrape lỗi.
up{job="api"} == 0
```

```promql
# Số local p95 series đang thấy.
count by (job) (
  http_request_duration_seconds{job="api",quantile="0.95"}
)
```

**Không đủ:** `count by(job)` ở trên không chứng minh mọi expected replicas đều có dữ liệu — cần đối chiếu với inventory hoặc Service Discovery và hiểu một replica có thể tạo nhiều labelsets.

## 18. Chẩn đoán nhanh các lỗi thực tế

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `avg(summary p95)` thấp nhưng người dùng phàn nàn chậm | Trung bình các local p95 che tail của nhóm requests | Bỏ “global p95” sai; dùng histogram gộp hoặc xem worst-replica p95 rõ tên |
| `sum(summary p95)` tăng khi scale replicas | Đang cộng các quantile values | Không dùng `sum` để gộp quantile |
| `quantile(0.95, summary p95)` ra giá trị nhưng lạ | P95 **giữa các local p95**, không phải p95 request | Dùng histogram nếu cần percentile của observations |
| `histogram_quantile` trên Summary rỗng | Không có `le` buckets/native samples | Kiểm tra `# TYPE`/`_bucket` trước |
| `rate(summary{quantile="0.95"}[5m])` nhảy bất thường | Quantile là gauge-like, không phải Counter | Dùng selector trực tiếp hoặc hàm phù hợp cho gauge, không gọi đây là p95 global |
| `_sum / _count` cho average sai khi restart | Cộng counters trước rate hoặc nhầm timestamp labels | `rate` từng series trước, sau đó `sum` hai vế |
| Mean của các replica khác mean toàn service | Replica có request counts khác nhau | Tổng sums chia tổng counts |
| Local p95 tồn tại nhưng `_bucket` không có | Instrumentation chỉ bật client percentiles / summary | Bật histogram ở nguồn nếu cần p95 gộp, không tự suy buckets |
| Query histogram p95 rất nhảy | Buckets thưa gần quantile, ít samples, sai `le` hoặc mixed layouts | Kiểm tra bucket boundaries, sample volume và rollout |
| Histogram query thiếu kết quả một số replicas | Metric chưa được xuất, relabel drop, chưa có đủ rate samples | Kiểm tra `up`, exposition, scrape history, labels |
| Summary p95 biến mất khi scale down | Series stale hoặc bị drop theo target inventory | Không coi p95 mất là độ trễ 0, theo dõi expected replicas |
| Micrometer không thể xuất cả quantiles và histogram | Giới hạn client registry/version hoặc trùng metric family | Chọn một chiến lược, đối chiếu docs và output thực |
| Grafana vẫn vẽ p95 “toàn cụm” dù chỉ có Summary | Dashboard aggregation đổi nghĩa thống kê | Đổi tên panel và lập kế hoạch histogram migration |
| Thêm histogram làm TSDB phình nhanh | Buckets × routes × methods × replicas | Giảm label cardinality, buckets phù hợp SLO, dùng recording rules |

### Quy trình debug theo thứ tự

1. **Xác định loại metric thật:** xem `# TYPE` của exporter, suffix `_bucket`/`_sum`/`_count` và nhãn `quantile`.
2. **Xem query đang hỏi điều gì:** p95 local, max local p95, mean request latency hay p95 pooled?
3. **Kiểm tra đơn vị và labels:** seconds/ms/bytes, instance, route, job, environment và window của client.
4. **Nếu metric là Summary:** đừng thử “sửa” `avg(p95)` bằng trọng số; chỉ dùng `_sum`/`_count` cho mean/count và local quantile cho quan sát local.
5. **Nếu metric là Histogram:** kiểm tra bucket compatibility/native schema, gọi `rate` trước `sum`, giữ `le` cho classic.
6. **Kiểm tra coverage:** scrape, rate samples, restart, missing replicas/quantile series và no traffic.
7. **Theo dõi tải:** số series, scrape size và query duration; đừng nâng bucket count thiếu kiểm soát.
8. **So báo cáo SLO:** bảo đảm dashboard/rules gọi đúng kiểu phân vị, ngưỡng, cửa sổ và đối tượng.

## 19. Bài thực hành A — chứng minh p95 local không thể cộng

### Dữ liệu

Một service có 200 requests trong cùng kỳ:

```text
Replica A: 100 requests, mỗi request 100 ms
Replica B: 100 requests, mỗi request 900 ms
```

**Yêu cầu:** tính p95 local theo nearest-rank, sau đó tính trung bình local p95 và p95 global.

### Đáp án tham chiếu

1. `p95_A = 0.1s`, `p95_B = 0.9s`.
2. Mean of local p95s `= (0.1+0.9)/2 = 0.5s`.
3. Sắp xếp mọi observations gộp: 100 giá trị 0.1s, rồi 100 giá trị 0.9s.
4. Vị trí p95 global `ceil(0.95×200)=190`; duration vị trí 190 = **0.9s**.
5. Giải thích vì sao `0.5s` **không** nằm tại rank 190 dù là mean của hai local p95s.

Thử tiếp với 100 requests 100 ms trên A, **một** request 5 giây trên B. So p95 global 100 ms với average local p95 2.55s và weighted average local p95 148.5ms. Việc thêm request chậm đơn lẻ đã làm local p95 B tăng rất cao, nhưng **không đổi p95 của tập 101 observations** theo nearest-rank.

### Câu hỏi mở rộng

Nếu cả hai replicas chỉ xuất `p50` và `p95` cùng `_sum`/`_count`, bạn có thể tính **p99 global chính xác** bằng bất kỳ công thức PromQL nào không? **Không** — dữ liệu cần thiết về thứ tự/phân phối đã không được giữ.

## 20. Bài thực hành B — truy vấn trên một Prometheus thật

**Điều kiện:** Prometheus đang scrape một ứng dụng có Summary hoặc Histogram. Nếu không có `http_request_duration_seconds`, thay bằng **tên metric có thật**; không cần và không nên sửa ứng dụng production chỉ để chạy lab. Có thể dùng bộ số liệu mục 19 để học khi chưa có cluster.

### Phần A: nhận diện Summary

1. Mở `/metrics` hoặc `/actuator/prometheus`, tìm `# TYPE ... summary`.
2. Ghi lại các quantiles hiện có, ví dụ `0.5`, `0.95`, `0.99`; nếu không có, xác nhận Summary chỉ công bố `_sum`/`_count`.
3. Trong Prometheus, query:

   ```promql
   http_request_duration_seconds{quantile="0.95"}
   ```

4. Quan sát labels `job`, `instance`, `route` và số series đang có.
5. Chạy `max by(job)(...)` và mô tả nó là **worst local p95**, không phải global p95.

### Phần B: mean và throughput từ Summary

```promql
sum by (job) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

```promql
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

Ghi lại đơn vị của hai kết quả: **giây/request** (mean) và **requests/s** (throughput). So với `avg by(job)(rate(_sum)/rate(_count))` và giải thích sự khác nhau khi mỗi replica phục vụ lượng request khác nhau.

### Phần C: histogram tổng hợp

Nếu exporter có classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Nếu exporter thực sự có native histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Không chạy cả hai công thức rồi cộng kết quả.** Chọn theo loại metric hiện có và xác nhận bucket/schema phù hợp.

### Phần D: Grafana và cảnh báo

1. Tạo panel “p95 mỗi replica” từ Summary nếu có, legend theo `instance`.
2. Tạo panel “mean latency service” bằng tổng `_sum`/`_count`.
3. Nếu có histogram, tạo panel riêng “p95 ước lượng toàn service” bằng `histogram_quantile`.
4. Thử `avg by(job)(summary{quantile="0.95"})` và **ghi rõ đây không phải global p95**; không dùng nó cho SLO.
5. Đặt mốc rollout/downtime; kiểm tra số series, Counter reset, scrape coverage và no-traffic.
6. Nếu một route có ít request, thử tách theo route và xem số observations, không vội kết luận p95 local là đại diện tin cậy.

### Câu hỏi tự kiểm tra

1. **Có thể lấy trung bình các p95 của 10 replicas để có p95 service không?** Không.
2. **Cân các p95 theo `_count` có khôi phục p95 global không?** Không.
3. **Summary `_sum` và `_count` có thể gộp để tính gì?** Mean và throughput/count khi cùng đơn vị, không đếm trùng.
4. **`quantile(0.95, summary{quantile="0.95"})` có nghĩa gì?** P95 giữa các giá trị local p95, không phải giữa requests.
5. **`rate(summary{quantile="0.95"}[5m])` có đúng để tính latency p95 không?** Không; local quantile không phải Counter.
6. **`avg_over_time(local_p95[1h])` có là p95 của tất cả requests trong giờ không?** Không; là mean của các p95 được scrape.
7. **Tại sao classic histogram phải `sum by(job,le)`?** Cần gộp cùng bucket boundary và giữ label `le` cho `histogram_quantile`.
8. **Native histogram có cần `le` trong query không?** Không; native sample chứa phân phối, `sum by(job)(rate(...))` trước `histogram_quantile`.
9. **Sau khi bật histogram hôm nay có dựng lại p95 global của tháng trước không?** Không nếu tháng trước chỉ lưu Summary precomputed quantiles/sum/count.
10. **Nếu p95 local series bị mất sau khi một replica down, p95 toàn cluster có tự bằng 0 không?** Không; cần kiểm tra `up`, inventory, missing data và định nghĩa panel.

## 21. Checklist trước khi đưa p95/SLO vào production

| Kiểm tra | Tiêu chí đạt |
|---|---|
| Câu hỏi thống kê | Rõ cần p95 **per-instance** hay **pooled observations** |
| Metric type | `# TYPE` thực tế đã xác minh: Summary, classic hoặc native histogram |
| Client quantile | Nếu dùng Summary, chỉ tuyên bố p95 **local**, cùng window và labels |
| Tổng hợp | Không `avg`/`sum`/weighted-average local p95 để đặt tên global p95 |
| Mean | `sum(rate(_sum)) / sum(rate(_count))` trên cùng tập quan sát |
| Count | `sum(rate(_count))`; đủ samples và xử lý Counter reset |
| Histogram classic | Tương thích bucket boundaries; giữ `le`; rate trước sum |
| Histogram native | Stack hỗ trợ đúng mẫu native/schema và PromQL tương ứng |
| Sai số | Bucket resolution/estimator quantile phù hợp ngưỡng SLO |
| SLO threshold | Có bucket đúng ngưỡng hoặc công thức ước lượng có sai số được hiểu |
| Units | Giây, milliseconds, bytes đúng giữa metrics và threshold |
| Phạm vi | Cùng job, route, method, environment, tránh trộn dữ liệu không tương đương |
| Missing data | Theo dõi `up`, inventory, no traffic và quantile series bị stale |
| Migration | Hiểu không hồi phục distribution lịch sử từ Summary |
| Cardinality | Tính ngân sách buckets × tagsets × instances, không dùng raw IDs |
| Alerting | Ghi rõ alert local/worst replica/global; không coi empty vector là 0 |
| Grafana | Tên panel và tooltip nói đúng đại lượng và cửa sổ |
| Validation | Đã so queries trên dữ liệu thật và thử bộ số liệu phản ví dụ |

## 22. Tài liệu tham khảo chính thức

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): giới hạn của precomputed Summary quantiles, so sánh classic/native histograms, phép tổng hợp `_sum`/`_count`, sai số quantile và ví dụ PromQL chính thức.
- [Prometheus — Query functions: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile): dùng `le` với classic buckets, gộp native histograms và nội suy phân vị.
- [Prometheus — Query functions: histogram_fraction](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_fraction): ước lượng fraction trong một khoảng từ native histogram.
- [Prometheus — Writing client libraries: Summary](https://prometheus.io/docs/instrumenting/writing_clientlibs/): Summary có thể chỉ xuất `_sum`/`_count`, client-side quantiles không gộp được.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): cách native samples lưu count/sum/buckets và khả năng query.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `avg`, `quantile` và phân nhóm `by`/`without`.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentiles` so với `publishPercentileHistogram`, SLO buckets và giới hạn không thể cộng client percentiles.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus Java Client, registry và dạng exposition thực tế.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): cấu hình Micrometer distribution, Actuator metrics và Prometheus endpoint.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tính sẵn mean hoặc quantile đúng từ histogram và lưu tên series mới.

**Ghi nhớ:** Summary đã tính p95 tại từng replica chỉ cho ta **một con số p95 của mỗi tập request địa phương**. Nó **không lưu đủ thông tin để gộp thành p95 của toàn bộ requests**, bất kể bạn dùng `avg`, `sum`, trọng số theo count hay `quantile` trong PromQL. `_sum` và `_count` vẫn cộng được để tính **mean**. Nếu mục tiêu là p95 hoặc tỷ lệ đạt SLO trên **toàn service và qua cửa sổ tùy chọn**, hãy đo dữ liệu bằng **Histogram có khả năng gộp**, query `rate → sum buckets/histograms → histogram_quantile`, và luôn kiểm tra sai số/coverage trước khi đưa vào dashboard hoặc alert.
