# Kiểm thử histogram, mức sai số và kết quả giữa nhiều instance

## 1. Bài toán: một p95 trông hợp lý có thể sai đáng kể

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta vận hành Prometheus từ scrape, service discovery, relabeling và thiết kế nhãn đến PromQL, recording/alerting rules, TSDB, Grafana, xử lý hiệu năng và cardinality. Khi có nhiều replica của một service, một chỉ số đặc biệt dễ bị hiểu sai là **p95/p99 độ trễ**.

Một dashboard có thể hiển thị `p95=950ms`, trong khi dữ liệu request gốc cho thấy p95 đúng là `800ms`. Đồng thời hai instance có p95 lần lượt khoảng `100ms` và `963ms`; phép lấy trung bình hai số này **không** cho p95 của tất cả requests. Đây không nhất thiết là lỗi của Prometheus: **histogram ghi thông tin theo các khoảng bucket; phép nội suy và cách tổng hợp quyết định độ chính xác**.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích classic Histogram `_bucket`, `_sum`, `_count`, labels `le` và đặc điểm **cumulative**.
2. Viết PromQL đúng: **`rate` trên Counter theo từng instance trước, `sum by (...,le)` rồi `histogram_quantile`**.
3. Chứng minh `avg(instance_p95)` và kể cả weighted average p95 **không** phải global p95.
4. Tính quantile ước lượng bằng tay với **linear interpolation** và đánh giá absolute/relative error trên ground truth.
5. Thiết kế bucket boundaries quanh SLO, phân biệt sai số theo **đơn vị đo** và sai số theo **quantile rank**.
6. Xác minh threshold fraction/Apdex từ buckets, không chỉ dựa vào percentile.
7. Thử Histogram của 2 replicas có tải không đều, thay bucket thưa/dày và so kết quả.
8. Viết **`promtool test rules`** với dữ liệu deterministic, assertions và negative cases.
9. Phân biệt classic/native histograms, schema/resolution, Summary, reset, data missing và relabel lỗi.
10. Dựng lab Compose, kiểm tra Query API, thiết kế runbook/alerts và checklist production.

### Nguyên tắc quan trọng

**Một biểu thức PromQL hợp lệ không bảo đảm percentile chính xác.** Cần biết nguồn events, bucket schema, thời gian đánh giá, mức tải từng instance, hiện trạng missing-data và những quy tắc nội suy của Prometheus.

## 2. Histogram là bản tóm lược phân phối, không phải danh sách request

Giả sử trong một cửa sổ có các request durations tính bằng giây:

```text
0.08, 0.08, 0.08, 0.80, 0.80
```

Classic Histogram với buckets `le="0.1"`, `le="0.3"`, `le="1.0"` và `le="+Inf"` có cumulative counts:

| Cận trên inclusive | Số observations ≤ cận | Số mới trong khoảng |
| --- | ---: | ---: |
| 0.1 | 3 | 3 |
| 0.3 | 3 | 0 |
| 1.0 | 5 | 2 |
| +Inf | 5 | 0 |

Nội dung exposition của một histogram thường gồm:

```text
# HELP http_request_duration_seconds HTTP request duration.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 3
http_request_duration_seconds_bucket{service="checkout",le="0.3"} 3
http_request_duration_seconds_bucket{service="checkout",le="1.0"} 5
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 5
http_request_duration_seconds_sum{service="checkout"} 1.84
http_request_duration_seconds_count{service="checkout"} 5
```

Ở ví dụ này, `_sum=3×0.08+2×0.80=1.84` và `_count=5`. Các buckets **không phải số lượng riêng của từng khoảng**: `le="1.0"` đã bao gồm ba requests của `le="0.1"`.

### Những bất biến phải kiểm tra

- Buckets cùng histogram identity tăng **không giảm** khi `le` tăng.
- `+Inf` bucket đếm toàn bộ observations và thường bằng `_count` (với classic histogram đúng và các series tương ứng).
- `_sum` có cùng đơn vị với metric; `duration_seconds_sum` tính bằng giây cộng dồn.
- `_bucket` và `_count` là **Counters** đối với Histogram quan sát durations bình thường: có thể reset khi process restart.
- Giá trị của `_sum` của duration không âm cũng thường tăng; nếu cho quan sát âm, không được áp dụng mù quáng những nhận xét như `rate` trên Counter sum.
- Với mỗi metric+labels, không được có **hai bucket cùng `le`** trong một scrape hoặc lẫn bucket layouts tạo collisions.

## 3. Percentile và phân vị là gì?

Với `N` observations đã sắp xếp tăng dần, một định nghĩa thực dụng của **nearest-rank p95** là quan sát ở vị trí `ceil(0.95×N)` (đếm từ 1). Các thư viện thống kê có nhiều quy tắc quantile khác, nên khi làm test phải **công bố rõ quy ước ground truth**.

Ví dụ 1.000 requests, p95 nearest-rank nằm ở vị trí 950. Nếu có 140 requests nhanh `0.08s` và 860 requests chậm `0.80s`, vị trí 950 là một request `0.80s`:

\[
p95_{\mathrm{exact}}=0.80\ \mathrm{s}.
\]

Một histogram chỉ biết số requests ở các khoảng, không lưu chính xác thời gian từng request. `histogram_quantile(0.95, ...)` vì vậy **ước lượng** dựa vào bucket counts. Nếu mọi observations trong một khoảng rộng có cùng độ trễ 0.80s, nội suy tuyến tính vẫn có thể trả 0.95s.

### Percentile không phải tỷ lệ đạt SLO

`p95 < 300ms` có nghĩa ước lượng phân vị 95 nhỏ hơn threshold, không trả trực tiếp chính xác số requests trong vùng ≤300ms. Nếu cần kiểm tra **SLO 99% requests ≤300ms**, hãy đo **tỷ lệ good/total** tại bucket boundary 0.3s khi có thể. Đây là kiểm chứng **riêng**, không thay thế bởi biểu đồ p95.

## 4. Các loại Histogram cần phân biệt

| Kiểu | Hình thức query thường thấy | Tính chất |
| --- | --- | --- |
| **Classic histogram** | `http_request_duration_seconds_bucket` với `le` | Mỗi bucket là float Counter series riêng |
| **Native histogram** | `http_request_duration_seconds` chứa native histogram samples | Một sample có cấu trúc buckets/count/sum, schema/resolution |
| **Native histogram custom buckets** | Sample native với custom boundaries | Nội suy theo custom bucket boundaries |
| **Summary** | `http_request_duration_seconds{quantile="0.95"}` và `_sum/_count` | Quantile thường tính phía client, **không được average để ra fleet p95** |

PromQL classic:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

PromQL native histogram:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Không áp dụng một cách máy móc `by(le)` cho native histogram**: native samples không có một float series cho từng `le` như classic histogram. Đầu vào có thể gồm native histogram samples và classic float bucket samples theo semantics của hàm, nhưng phải kiểm tra metric names, type compatibility và những thay đổi trên đường ingest.

## 5. Đúng thứ tự: `rate` từng instance → `sum` buckets → quantile

Histogram bucket Counters reset sau restart. Muốn p95 toàn bộ checkout service trong 5 phút:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Ý nghĩa:

1. `rate(...[5m])` tính tốc độ tăng bucket Counter theo **từng input series** để xử lý resets.
2. `sum by(service,le)` cộng số observations/giây thuộc mỗi bucket từ các replicas của service.
3. `histogram_quantile(0.95, ...)` tìm bucket chứa rank 95% và nội suy ước lượng thời gian.

### Một biểu thức sai phổ biến

```promql
histogram_quantile(
  0.95,
  rate(
    sum by (service, le) (
      lab_http_request_duration_seconds_bucket
    )[5m]
  )
)
```

Đây còn **không phải cú pháp subquery thông thường hợp lệ**: muốn áp `rate` lên kết quả tổng hợp cần subquery `[5m:]` thích hợp; nhưng kể cả sửa syntax, cách tổng hợp Counter **trước `rate`** có thể che individual resets. Trong bài này luôn dùng **`sum(rate(...))`**, không đổi thứ tự chỉ để viết ngắn.

### Cần giữ label `le`

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket[5m])
)
```

Khi làm vậy, tất cả cumulative bucket counts bị cộng vào **một số** rồi mất `le`; `histogram_quantile` không còn đủ thông tin phân phối classic histogram, có thể trả rỗng. `le` là một phần **cần thiết** của phép tính classic.

## 6. Vì sao không được trung bình p95 giữa replicas?

Giả sử hai instances có tải khác nhau:

- Replica **A** xử lý 100 requests trong cùng khoảng.
- Replica **B** xử lý 900 requests.
- A có 95 requests ở `0.08s` và 5 ở `0.80s`.
- B có 45 requests ở `0.08s` và 855 ở `0.80s`.

Tổng cộng **1.000 requests**: 140 nhanh và 860 chậm, nên `p95_nearest_rank=0.80s`.

Từ Histogram coarse buckets, Prometheus có thể ước lượng **A p95≈0.10s**, **B p95≈0.963s**. Trung bình hai số:

\[
\frac{0.10+0.963}{2}\approx0.532\ \mathrm{s}.
\]

Nó **không** phải p95 của 1.000 requests. Ngay cả một trung bình có trọng số:

\[
0.1\times0.10+0.9\times0.963\approx0.877\ \mathrm{s}
\]

cũng **không** bằng p95 thật và không bằng p95 histogram đã gộp. **Phân vị là thống kê phi tuyến, không thể cộng/trung bình các phân vị của các nhóm để suy phân vị toàn bộ**.

### Biểu thức sai nhưng dễ tạo dashboard đẹp

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Đây là **trung bình estimated per-instance p95**, không phải fleet p95. Thậm chí nếu instances có traffic như nhau, averaging p95 vẫn không phải phép tổng hợp phân phối đúng.

### Biểu thức đúng

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Khi cùng bucket schema và cùng cửa sổ đánh giá, phép `sum` trên bucket rates xây lại **phân phối cộng gộp theo request volume**, không theo số replicas.

## 7. Bộ dữ liệu chuẩn để đo sai số bằng tay

Trong lab sau, A/B dùng cùng cấu trúc dữ liệu lặp lại theo chu kỳ (đây là **fixture giả lập**, không phải production traffic):

| Replica | Requests/chu kỳ | Durations `0.08s` | Durations `0.80s` | p95 nearest-rank thật |
| --- | ---: | ---: | ---: | ---: |
| A | 100 | 95 | 5 | 0.08s |
| B | 900 | 45 | 855 | 0.80s |
| **Toàn hệ** | **1.000** | **140** | **860** | **0.80s** |

Số phần tử tại `0.80s` của B là **855**, không phải tổng lượng request của B. Tất cả events đều có duration **không âm**, cố tình giữ hai mức dễ tính để kiểm chứng interpolation.

### Cumulative bucket counts trong một chu kỳ

| Bucket `le` | Replica A | Replica B | Gộp A+B |
| --- | ---: | ---: | ---: |
| 0.1 | 95 | 45 | 140 |
| 0.3 | 95 | 45 | 140 |
| 1.0 | 100 | 900 | 1.000 |
| +Inf | 100 | 900 | 1.000 |

Đây là **histogram coarse**. Dữ liệu không có request nào trong khoảng `(0.1,0.3]`, nên hai hàng cumulative có counts bằng nhau. Bucket `(0.3,1.0]` chứa 860 requests và rất rộng so với SLO 0.3s.

## 8. Tính p95 coarse bằng nội suy

Quantile target rank:

\[
r=0.95\times1000=950.
\]

Cumulative count ngay dưới bucket `(0.3,1.0]` là 140; ở cận trên 1.0 là 1.000. Với giả định uniform trong bucket, Prometheus dùng **linear interpolation**:

\[
\hat q_{0.95}
= L+\frac{r-C_{\mathrm{before}}}{C_{\mathrm{after}}-C_{\mathrm{before}}}(U-L).
\]

Thay số:

\[
\hat q_{0.95}
=0.3+\frac{950-140}{1000-140}(1.0-0.3)
\approx0.959302\ \mathrm{s}.
\]

So với ground truth `0.800000s`:

\[
\text{absolute error}
=\left|0.959302-0.8\right|
\approx0.159302\ \mathrm{s}.
\]

\[
\text{relative error}
=\frac{0.159302}{0.8}\times100\%
\approx19.9\%.
\]

**Không kết luận Prometheus sai công thức**: từ buckets thưa không biết events thực tế tập trung ở `0.80s`. Với input giống nhau về cumulative counts nhưng events phân bố khác trong khoảng `(0.3,1.0]`, p95 thật có thể là một giá trị khác. Cần cải thiện bucket resolution hoặc dùng raw event fixture/trace có quyền truy cập để đối chiếu.

## 9. Thêm bucket `le="0.85"`: độ chính xác thay đổi thế nào?

Giả sử ta instrument một histogram khác (**fine**) trên **chính cùng các observations**, thêm bucket `le="0.85"` giữa `0.3` và `1.0`:

| Bucket `le` | A | B | A+B |
| --- | ---: | ---: | ---: |
| 0.1 | 95 | 45 | 140 |
| 0.3 | 95 | 45 | 140 |
| 0.85 | 100 | 900 | 1.000 |
| 1.0 | 100 | 900 | 1.000 |
| +Inf | 100 | 900 | 1.000 |

Giờ rank 950 nằm trong bucket `(0.3,0.85]`:

\[
\hat q_{0.95,\mathrm{fine}}
=0.3+\frac{950-140}{1000-140}(0.85-0.3)
\approx0.818023\ \mathrm{s}.
\]

Sai số tuyệt đối chỉ còn:

\[
|0.818023-0.8|\approx0.018023\ \mathrm{s}
\]

hay khoảng **18ms**, so với khoảng **159ms** ở histogram coarse. Relative error là `0.018023/0.8≈2.25%`. Đây là một **case có hiệu quả rõ** của việc thêm bucket sát vùng p95 thực.

### Không suy “cứ thêm một bucket là sai số luôn nhỏ”

- Nếu bucket mới không nằm trong khoảng có quantile, p95 estimate có thể **không thay đổi**.
- Nếu p95 nằm trong khoảng `(0.3,0.85]` nhưng observations thật phân bố khác, estimator vẫn dựa trên nội suy uniform.
- Nhóm metrics có cardinality cao sẽ phải trả giá lưu thêm bucket series, WAL, TSDB head, remote write và query CPU.
- Threshold SLO nên là **bucket boundary được chọn có chủ đích**, thay vì điều chỉnh bucket liên tục theo một bản đo ngắn hạn.
- Nếu mỗi instance dùng bucket schema khác, phép gộp classic phải được thiết kế lại; không thêm bucket chỉ cho một Pod rồi tuyên bố global p95 chính xác hơn.

## 10. Sai số theo giá trị khác sai số theo percentile rank

Với histogram, người đọc cần biết **hai trục sai số**:

**Sai số theo giá trị quan sát:** `|estimated_duration - exact_duration|`, đo bằng giây/millisecond. Nó bị giới hạn về độ phân giải bởi khoảng bucket chứa quantile, khi cấu trúc và giả định hợp lệ.

**Sai số theo thứ hạng phân vị:** một sự dịch chuyển nhỏ về rank ở phân phối có đuôi dài có thể làm **duration p99 thay đổi rất lớn**. Cùng một khoảng duration có thể chứa nhiều observations và rank range lớn, hoặc rất ít observations.

### Công thức không được lạm dụng

Trong bài lab có rank 950 nằm trong `(0.3,1.0]`, cả `0.8` và `0.9593` đều nằm trong khoảng này. Đó là một **bound theo giá trị đo** cho trường hợp histogram cumulative đầy đủ, đúng bucket. Nhưng không khẳng định một công thức kiểu:

```text
Histogram p95 luôn sai <= 5%    # SAI
```

Error margin không được mặc định đo bằng **% relative duration** hay **±5 percentile points**. Với bucket `(0.3,1.0]`, độ rộng là `0.7s`, quá lớn cho latency SLO 0.3s.

### Một test có ý nghĩa

```text
SLO mục tiêu: 95% request < 300ms
Ground truth: 0.800s
Coarse p95 estimate: ~0.959s
Fine p95 estimate: ~0.818s
```

Cả hai ước lượng vẫn cho kết luận **p95 vượt 300ms** trong fixture, nhưng chỉ fine histogram đủ gần ground truth để tránh diễn giải khoảng cách vượt ngưỡng sai lệch quá nhiều.

## 11. Tỷ lệ đạt threshold có thể chính xác hơn p95 nội suy

Trong fixture, có đúng `140/1000=14%` requests có duration ≤0.3s. Vì `0.3` là **bucket boundary**, classic histogram trực tiếp đếm được số requests đạt:

```promql
sum by (service) (
  rate(
    lab_http_request_duration_seconds_bucket{le="0.3"}[5m]
  )
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Kỳ vọng gần **0.14** (14%) ở cả coarse/fine, khi data window đầy đủ và dùng **cùng traffic**. Đó là phép đếm đúng theo instrumented buckets và observation threshold.

### Vì sao kết quả này không cần suy p95?

Bucket `le="0.3"` đếm **mọi request ≤300ms**; không nội suy bên trong khoảng. Đây là chỉ số thích hợp để đo **tỷ lệ requests đạt latency SLO** khi boundary chính xác là mục tiêu cần đánh giá.

Nếu SLO là 350ms nhưng instrumentation chỉ có `le="0.3"` và `le="1.0"`, histogram **không thể đếm chính xác** số requests ≤350ms. Phải thêm bucket 0.35 hoặc thay metric schema có kiểm soát. Không dùng `histogram_quantile` để suy ra tỷ lệ chính xác ≤350ms.

### Thử cả hai mặt của boundary

- Test `≤0.3s` với observations `0.3s` phải được **tính vào** bucket (upper inclusive).
- Test `>0.3s` không được vào bucket `le="0.3"`.
- Test duration bằng **chính boundary `0.85s`** phải nằm trong bucket `le="0.85"`.
- Test các giá trị rất gần boundary nếu source SDK dùng floating-point; chú ý conversion đơn vị millis→seconds.

## 12. `_sum` / `_count` để tính mean và kiểm tra tính hợp lệ

Histogram classic lưu `_sum` và `_count` để tính **mean** duration:

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Trong fixture:

\[
\overline{x}
=\frac{140\times0.08+860\times0.80}{1000}
=\frac{699.2}{1000}
=0.6992\ \mathrm{s}.
\]

Đây là **mean**, không phải p95. Một mean `0.6992s` và p95 `0.8s` có thể cùng đúng đối với dữ liệu hai mức như bài.

### Kiểm tra `_count` và `+Inf`

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
-
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Với Histogram đúng, kỳ vọng gần **0**. Nếu khác nhiều, kiểm tra missing series, label matching, exporter format, partial drops, scrape timing và counter resets.

### Vì sao không tính mean bằng `sum(bucket rates)`?

Classic buckets **cumulative**; cộng mọi `le` sẽ đếm lại nhiều observations. Mean = `rate(_sum)/rate(_count)`, không phải tổng tất cả `_bucket` chia `_count`.

## 13. Kiểm thử tính nhất quán buckets trước khi tin percentile

Cùng một series Histogram được xem là hợp lệ khi bucket counts không giảm theo `le` và có `+Inf` bucket. Đây là bất biến **theo trục le**, khác với Counter monotonic **theo thời gian**.

### Trường hợp lỗi 1 — bucket nhỏ nhiều hơn bucket lớn

```text
le="0.1"  100
le="0.3"   95   # SAI: cumulative decreased
le="1.0"  200
le="+Inf" 200
```

Nguyên nhân có thể là exporter bug, metric relabeling vô tình xử lý khác nhau theo `le`, rounding/rate precision hoặc metrics đã được stitch từ các nguồn khác schema.

### Trường hợp lỗi 2 — thiếu `+Inf`

```text
le="0.1"  30
le="0.3"  80
le="1.0"  90
```

Với classic Histogram thiếu top `+Inf`, `histogram_quantile` có thể trả `NaN`. Nếu có ít hơn hai buckets thì cũng không đủ đầu vào hợp lệ. Luôn có `+Inf` cho classic histogram, giữ tất cả cận trên trong query selector.

### Trường hợp lỗi 3 — đổi schema trong một deployment

Replica A có `le=0.1,0.3,1.0,+Inf` nhưng replica B có `le=0.1,0.5,1.0,+Inf`. `sum by(service,le)` sẽ có buckets **không cùng coverage giữa replicas**. `histogram_quantile` có thể nội suy một phân phối ghép không đúng.

**Test đúng:** kiểm tra bucket boundary set của từng instance/service; migrate bucket layout đồng bộ hoặc coi traffic trước/sau rollout là hai phân phối cần so sánh riêng. Không chỉ check tên metric giống nhau.

## 14. Trường hợp `+Inf`: quantile nằm ở bucket cao nhất

Xét Histogram có buckets `le=0.1,0.3,1.0,+Inf` nhưng 10% requests có duration >1s. Nếu p95 nằm trong **bucket `+Inf`**, Prometheus classic `histogram_quantile` không nội suy tới vô cùng: **trả cận trên của bucket hữu hạn cao nhất trước `+Inf`**, ở đây là `1.0s`.

### Đây là tín hiệu rất đáng cảnh giác

Một dashboard hiển thị `p99=1.0s` mặc dù nhiều requests mất 8 giây có thể là **saturation/under-resolution** của histogram, không phải hệ thực sự p99 chỉ 1 giây. Cần:

- Thêm các buckets hữu hạn ở tail nếu SLO/độ trễ cần phân tích vùng đó.
- Theo dõi fraction vào `+Inf` nhưng **không** nằm trong highest finite bucket.
- Đặt metric count/rate và tail fractions bên cạnh p95/p99, không chỉ một percentile.

Ví dụ tail fraction:

```promql
(
  sum by (service) (
    rate(lab_http_request_duration_seconds_count[5m])
  )
  -
  sum by (service) (
    rate(lab_http_request_duration_seconds_bucket{le="1.0"}[5m])
  )
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Nếu >0, có requests >1.0s mà dashboard p95 ở `1.0s` có thể đang làm người đọc đánh giá thấp đuôi distribution.

## 15. Reset, sample gaps và thời gian truy vấn gây sai khác thế nào?

Các bucket series là Counters. Khi instance restart, tất cả `_bucket`, `_count` và `_sum` của Histogram từ source có thể reset. Nếu tính `sum(bucket)` trước rồi mới lấy rate, reset một replica dễ bị che bởi tăng trưởng replica khác.

### Query đúng

```promql
sum by (service, le) (
  rate(lab_http_request_duration_seconds_bucket[5m])
)
```

```promql
sum by (service, le) (
  increase(lab_http_request_duration_seconds_bucket[5m])
)
```

`increase` là số lượng tăng ước lượng trong range (có extrapolation), thích hợp cho report counts trên một window. `rate` dùng per-second normalization để aggregate và hỗ trợ alerts/recording rules. Khi thiếu mẫu, both functions có thể không có output hoặc khó suy distribution chính xác.

### Các nguồn sai lệch

- **Scrape interval:** mẫu cứ 15s sẽ không chứng minh phân phối ở khoảng 1s khi event bursts nhanh.
- **PromQL lookback/range:** `[5m]` và `[1m]` có thể cho quantile khác nhau do traffic time-varying.
- **Sample extrapolation:** `rate` extrapolate quanh range boundaries, không nhất thiết trả đúng ratio số events trong fixture ở vài giây đầu.
- **Staleness:** instance mất tích có thể khiến global query chỉ dựa trên replicas còn hoạt động, tạo p95 “đẹp giả”.
- **Clock/timestamps:** source explicit timestamp, scrape jitter, query evaluation time và remote write reordering có thể làm series coverage khác nhau.
- **Counter resets:** cần test service restart và `resets`, đồng thời điều tra reset không đồng bộ giữa `_bucket` và `_count`.

### Một test no-data tối thiểu

```promql
count by (service) (
  up{job="demo-hist"}
)
```

Chỉ đếm **series up hiện diện**, không khẳng định số replicas expected nếu một target bị xóa khỏi discovery. Tốt hơn là so số replicas kỳ vọng từ một inventory độc lập với số replicas quan sát được/UP, thay vì coi một quantile trên subset là p95 toàn hệ thống.

## 16. Native Histogram: lỗi/resolution khác classic ra sao?

Với native histogram, Prometheus lưu histogram sample có buckets/count/sum trong **một series**, không dùng những float bucket series `_bucket{le=...}` cho mỗi cận. Query:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

### Interpolation khác nhau

- Classic Histogram và native histogram **custom buckets** sử dụng **linear interpolation** trong bucket.
- Native Histogram **standard exponential buckets** dùng giả định phân bố theo exponential/sub-buckets; không tự áp công thức classic `L+(r-Cprev)/(Cafter-Cprev)*(U-L)` cho mọi native sample.
- Native histogram có **zero bucket**, và các trường hợp NaN observations/schemas đặc biệt cần xem warnings/annotations.
- Với schema/resolution thay đổi, downscaling hoặc conversion, errors và compatibility phụ thuộc exporter/Prometheus/backend version.

### Test matrix cho native histogram

1. Cùng input observations và cùng range, so quantile native với ground truth từ fixture.
2. So native schema/resolution cao và thấp; ghi numeric error chứ không chỉ nhìn hai đường gần nhau.
3. Kiểm tra `histogram_count(rate(...))` và `histogram_sum(rate(...))` so với expected rate/mean.
4. Test reset detection, partial data, buckets âm/zero nếu metric cho phép giá trị âm.
5. Đọc API warnings/info annotations và xác minh receiver/remote-write/native histogram feature support.
6. Không gộp float classic bucket metrics và native samples với semantics khác nhau thành một query mà không hiểu type handling.

**Không tự suy native histogram luôn chính xác hơn:** độ chính xác phụ thuộc bucket resolution/schema và dữ liệu; chi phí cũng cần đo. Nếu backend không hỗ trợ native hoặc schema bị chuyển đổi, kết quả có thể khác query trực tiếp tại source.

## 17. Những special cases của `histogram_quantile` cần đưa vào tests

Hàm `histogram_quantile(φ,b)` trả kết quả đặc biệt trong nhiều trường hợp; các tests “chỉ so >0” không đủ để phát hiện.

| Đầu vào | Hành vi cần biết |
| --- | --- |
| `φ=0.95`, histogram hợp lệ | Ước lượng 95th percentile theo bucket structure |
| `φ=0` hoặc `φ=1` | Ước lượng min/max theo histogram, **không nhất thiết bằng min/max event thật** |
| `φ<0` | `-Inf` |
| `φ>1` | `+Inf` |
| `φ=NaN` | `NaN` |
| Histogram có 0 observations | `NaN` đối với histogram được cung cấp hợp lệ nhưng rỗng |
| Classic thiếu `+Inf` | `NaN` |
| Classic có ít hơn 2 buckets | `NaN` |
| Quantile nằm ở top bucket `+Inf` | Upper bound hữu hạn đứng trước `+Inf` |
| Classic lowest bucket upper >0 và rank ở đó | Giả định lower bound 0 để linear interpolation |
| Classic lowest bucket upper ≤0 và rank ở đó | Trả upper bound của lowest bucket |
| Buckets giảm nhẹ do precision | Hàm có cơ chế tolerance và chỉnh monotonic |
| Buckets giảm đáng kể | Hàm có thể chỉnh monotonic, kèm **info annotation** cho dấu hiệu input sai |

Nguồn chi tiết: https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile

### Vì sao không “tự tin” khi kết quả là NaN?

NaN có thể biểu diễn histogram không hợp lệ/rỗng, không phải độ trễ “không có” hoặc 0ms. Cũng cần phân biệt **không có matching series** (empty vector), **metric không đủ samples cho `rate`** và **histogram sample có tổng count bằng 0**. Dashboard cần trạng thái no-data/unknown rõ ràng.

### Monotonicity fix không phải sửa được nguồn dữ liệu

Prometheus có tolerance cho giảm rất nhỏ giữa adjacent cumulative buckets và có thể ép counts tăng không giảm để tính quantile. Một cảnh báo dạng `input to histogram_quantile needed to be fixed for monotonicity` là tín hiệu **dữ liệu không nhất quán**: kiểm tra exporters, relabeling, reset và bucket schemas, không coi hàm tự sửa là không có vấn đề.

## 18. Thiết kế test matrix: fixture, expected truth và tolerance

Một bộ kiểm thử histogram có chất lượng phải tách **kết quả tính toán của PromQL** và **độ chính xác với phân phối thực**:

| Test | Input | Assertion chính |
| --- | --- | --- |
| Bucket cumulative | 0.08s và 0.80s events | `le` counts tăng không giảm |
| Count coverage | Same events | `+Inf` == `_count` |
| Sum/mean | Durations biết trước | Mean = 0.6992s global |
| Exact nearest-rank | Raw events | Global p95 = 0.80s |
| Coarse histogram estimate | Buckets 0.1,0.3,1.0 | ≈0.9593s |
| Fine histogram estimate | Thêm bucket 0.85 | ≈0.8180s |
| Error budget | Estimated vs exact | Coarse error ≈159ms; fine ≈18ms |
| Per-instance quantile | A/B riêng | A≈0.10s; B≈0.963s |
| Weighted/unweighted averaging | Local quantiles | **Không bằng** global quantile |
| Threshold fraction | `le=0.3` | 14% requests ≤0.3s |
| Reset | Counter restart | `rate` per series xử lý resets |
| Missing instance | One target down/removed | Global query chỉ phản ánh subset; phải detect coverage |
| Boundary migration | A/B dùng schema khác | Không khẳng định quantile đúng khi gộp |
| `+Inf` saturation | Tail > top finite bound | p99 estimate có thể bị cắt tại top finite bound |
| Empty histogram | count 0 | No-data/NaN behavior được xử lý |
| Native high vs low resolution | Cùng synthetic observations | So error theo schema và backend |

### Một quy ước so sánh

Đừng so float chính xác bit-for-bit với output từ `rate` trên scrape thực vì scrape jitter, sampling và extrapolation. Có thể quy định:

```text
Golden fixture exact p95: 0.800000 s
Expected coarse model estimate: 0.959302 s
Expected fine model estimate:   0.818023 s
Live lab tolerance (demo only): +/- 0.05 s sau warm-up
Promtool fixture tolerance: round(millis) chính xác (959/818)
```

**Tolerance 50ms** chỉ là lựa chọn minh họa cho lab có timing đơn giản; không phải SLO mặc định cho mọi ứng dụng. CI deterministic với `promtool test rules` có thể dùng bounds chặt hơn, còn staging/live tests nên ghi rõ scrape timing, số samples và expected intervals.

## 19. Lab tổng thể: 2 instances, 2 bucket layouts, 1 Prometheus

Chúng ta sẽ tạo **hai demo exporters** chạy cùng script Python với profiles A và B, cùng một Prometheus scrape cả hai.

```mermaid
flowchart LR
  A["demo-a :8000\n100 requests/burst"] -->|"scrape"| P["Prometheus :9090"]
  B["demo-b :8000\n900 requests/burst"] -->|"scrape"| P
  P --> T[("TSDB\ncoarse + fine buckets")]
  T --> Q["PromQL / histogram_quantile"]
  Q --> M["Compare: ground truth\n0.80s"]
```

### Sơ đồ dữ liệu trong mỗi exporter

```text
Source: demo-a (REPLICA=a)
  mỗi burst 5s: 95 observations 0.08s + 5 observations 0.80s

Source: demo-b (REPLICA=b)
  mỗi burst 5s: 45 observations 0.08s + 855 observations 0.80s

Hai histogram families ghi CÙNG observations:
  lab_http_request_duration_seconds       (coarse)
  lab_http_request_duration_fine_seconds  (fine)
```

### Các điểm cần trung thực

- Đây là **synthetic fixtures**, không phải HTTP requests thật; script mô phỏng Counter snapshots dựa trên uptime.
- Hai metric families **coarse và fine** biểu diễn cùng observations để so sai số; **không cộng cả hai families với nhau** để tính request volume.
- Mỗi exporter có instance/replica identity khác nhau; Prometheus gắn `instance` theo target.
- Sau một khoảng warm-up, rates A:B xấp xỉ 100:900 vì mỗi chu kỳ thêm đúng mẫu đã định; scrape jitter có thể khiến số instant query lệch nhẹ.
- Ground truth `0.8s` được suy từ **bộ events đã biết trước**, không phải đo bằng Prometheus Histogram.
- Lab không có native histogram thực từ SDK; phần native được kiểm thử riêng bằng lý thuyết/fixtures có version support.

### Những kiểm chứng chính

1. `up{job="demo-hist"}` có **hai target instances UP**.
2. Classic bucket monotonic, `+Inf` và `_count` gần khớp.
3. `histogram_quantile` đúng công thức coarse và fine.
4. `avg(instance_p95)` khác fleet p95.
5. Threshold ratio tại `le=0.3` gần `0.14`.
6. `_sum/_count` mean gần `0.6992s`.
7. Recording rules/alert demo thể hiện một **false positive** do bucket quá rộng với threshold `0.9s`.

## 20. Chuẩn bị thư mục lab và môi trường

Yêu cầu Docker Engine/Desktop, **Docker Compose V2**, `curl` và terminal Bash/zsh (hoặc điều chỉnh cho PowerShell). Host port **9090** phải chưa được sử dụng bởi project khác.

```bash
mkdir -p prometheus-histogram-testing-lab/app
mkdir -p prometheus-histogram-testing-lab/config
cd prometheus-histogram-testing-lab
```

```text
prometheus-histogram-testing-lab/
├── compose.yaml
├── app/
│   └── exporter.py
└── config/
    ├── prometheus.yml
    ├── rules.yml
    └── histogram.test.yml
```

### Image và phạm vi

| Image | Vai trò | Lưu ý |
| --- | --- | --- |
| `python:3.12-alpine` | Chạy exporter Python standard library | Không cần pip package |
| `prom/prometheus:v3.5.0` | Prometheus server + promtool | Tag ví dụ, pin digest trong production |

Host chỉ publish `127.0.0.1:9090` cho Prometheus. Exporters `demo-a:8000` và `demo-b:8000` hoạt động **chỉ trong Compose network**, không public. Không có credentials, dữ liệu khách hàng, hệ thống bên ngoài hoặc destructive TSDB operations.

## 21. Python exporter tự chứa với dữ liệu deterministic

Tạo `app/exporter.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

REPLICA = os.getenv("REPLICA", "a")
PROFILE = {
    "a": (95, 5),    # 100 observations / 5s
    "b": (45, 855),  # 900 observations / 5s
}
if REPLICA not in PROFILE:
    raise ValueError("REPLICA must be a or b")

FAST, SLOW = PROFILE[REPLICA]
START = monotonic()
BURST_SECONDS = 5.0
SERVICE = "checkout"
FAST_DURATION = 0.08
SLOW_DURATION = 0.80

BUCKET_LAYOUTS = {
    "lab_http_request_duration_seconds": [0.1, 0.3, 1.0],
    "lab_http_request_duration_fine_seconds": [0.1, 0.3, 0.85, 1.0],
}


def histogram_lines(name, bounds, bursts):
    attrs = f'service="{SERVICE}",replica="{REPLICA}"'
    total_per_burst = FAST + SLOW
    result = [
        f"# HELP {name} Synthetic request duration (seconds).",
        f"# TYPE {name} histogram",
    ]
    for limit in bounds:
        observations = (
            (FAST if FAST_DURATION <= limit else 0)
            + (SLOW if SLOW_DURATION <= limit else 0)
        )
        # Classic buckets cumulative, not disjoint!
        result.append(
            f'{name}_bucket{{{attrs},le="{limit}"}} '
            f"{bursts * observations}"
        )
    result.append(
        f'{name}_bucket{{{attrs},le="+Inf"}} '
        f"{bursts * total_per_burst}"
    )
    result.append(
        f"{name}_sum{{{attrs}}} "
        f"{bursts * (FAST * FAST_DURATION + SLOW * SLOW_DURATION):.6f}"
    )
    result.append(
        f"{name}_count{{{attrs}}} {bursts * total_per_burst}"
    )
    return result


def metrics():
    # Cùng một process giữ các Counter tăng theo từng burst 5 giây.
    bursts = max(0, int((monotonic() - START) // BURST_SECONDS))
    lines = []
    for name, boundaries in BUCKET_LAYOUTS.items():
        lines.extend(histogram_lines(name, boundaries, bursts))
    lines.extend([
        "# HELP lab_fixture_requests_per_burst Expected burst size.",
        "# TYPE lab_fixture_requests_per_burst gauge",
        (
            'lab_fixture_requests_per_burst{'
            f'service="{SERVICE}",replica="{REPLICA}"'
            f"}} {FAST + SLOW}"
        ),
    ])
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        payload = metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Kiểm tra nhanh bằng mắt trước khi chạy

Với `REPLICA=a`, mỗi burst:

- `_bucket{le="0.1"}` thêm 95.
- `_bucket{le="0.3"}` thêm 95.
- `_bucket{le="1.0"}` và `_bucket{le="+Inf"}` thêm 100.
- `_sum` thêm `95×0.08 + 5×0.80 = 11.6s`.
- `_count` thêm 100.

Với `REPLICA=b`:

- Buckets `le="0.1"`/`0.3` thêm 45.
- Bucket `le="1.0"`/`+Inf` thêm 900.
- `_sum` thêm `45×0.08 + 855×0.80 = 687.6s`.
- `_count` thêm 900.

Mỗi chu kỳ tổng `_sum=11.6+687.6=699.2s` và `_count=1000`, mean `0.6992s`. Hai metric families coarse/fine dùng cùng các biến nguồn nên kết quả mean/threshold phải nhất quán.

### Giới hạn của fixture

Exporter mô phỏng counters bằng số chu kỳ kể từ process startup; nó **không phát riêng từng event** và không tự ghi lịch sử khi Prometheus không scrape. Sau restart, các counters reset về 0. Vì hai exporters có thời gian start và scrape jitter riêng, một window ngắn có thể cho rates không đúng tỷ lệ lý tưởng 100:900. Dùng `promtool` unit test fixture ở phần sau để có **đầu vào deterministic hơn runtime**.

## 22. Recording rules và alert để minh họa sai số ảnh hưởng SLO

Tạo `config/rules.yml`:

```yaml
groups:
  - name: histogram-lab
    interval: 30s
    rules:
      - record: service:lab_duration:p95_coarse_seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(lab_http_request_duration_seconds_bucket[5m])
            )
          )

      - record: service:lab_duration:p95_fine_seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(lab_http_request_duration_fine_seconds_bucket[5m])
            )
          )

      - record: service:lab_duration:good_ratio
        expr: |
          sum by (service) (
            rate(
              lab_http_request_duration_seconds_bucket{
                le="0.3"
              }[5m]
            )
          )
          /
          sum by (service) (
            rate(lab_http_request_duration_seconds_count[5m])
          )

      - alert: LabCoarseP95Exceeds900ms
        expr: service:lab_duration:p95_coarse_seconds > 0.9
        for: 2m
        labels:
          severity: warning
          scenario: coarse-interpolation
        annotations:
          summary: "Coarse histogram estimated p95 above 900ms"
          description: "Synthetic fixture has true p95 = 800ms"

      - alert: LabFineP95Exceeds900ms
        expr: service:lab_duration:p95_fine_seconds > 0.9
        for: 2m
        labels:
          severity: warning
          scenario: fine-interpolation
        annotations:
          summary: "Fine histogram estimated p95 above 900ms"
```

### Tại sao cố ý đặt threshold 900ms?

Đối với fixture, **p95 exact=800ms**, thấp hơn 900ms. Nhưng coarse histogram ước lượng gần **959ms**, có thể khiến alert **LabCoarseP95Exceeds900ms** firing sau warm-up; fine histogram gần **818ms**, nên alert fine **không** firing. Đây là **thử nghiệm false positive do bucket resolution**, không phải khuyến nghị sản xuất dùng 900ms như SLO hoặc dùng raw histogram quantile với bucket quá thưa.

Nếu cần một SLO nghiêm ngặt tại 900ms, phải thiết kế bucket có cận `le="0.9"` hoặc độ phân giải đủ để đánh giá; với fixture có events ở 0.8s, bucket `le="0.9"` sẽ đếm đầy đủ requests thỏa threshold. Ngược lại p95 ước lượng chỉ là một cách diễn giải phân phối.

### Phân biệt rules file và lab

Quy tắc chạy trong **Prometheus** sau khi cấu hình `rule_files` trỏ tới `rules.yml`; code được liệt kê trong bài chưa có nghĩa đã chạy trên máy thật. Unit test promtool ở mục sau có test expectations deterministic, nhưng **STEP 4 không chạy Docker hoặc promtool trong workspace của Worker**.

## 23. Cấu hình scrape cho hai exporters

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-hist
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets:
          - demo-a:8000
          - demo-b:8000
```

Mỗi exporter xuất labels `service="checkout"` và `replica="a/b"`, còn Prometheus bổ sung target labels `job="demo-hist"`, `instance="demo-a:8000"`/`demo-b:8000`. Các labels đủ để xác định riêng per-replica histograms.

### Những việc không nên làm

- Không `metric_relabel_configs` xóa `le` khỏi `_bucket`.
- Không drop `instance` và `replica` một cách tùy tiện khiến hai target series va chạm.
- Không cộng `coarse + fine` vì đó là **hai representations của cùng events**.
- Không cố chạy Summary p95 và average chúng để thay Histogram.
- Không dùng `scrape_interval` dài hơn hẳn observation cadence khi muốn so request burst chi tiết mà không kiểm tra impact.

## 24. Docker Compose và cách kiểm tra config trước khi startup

Tạo `compose.yaml`:

```yaml
services:
  demo-a:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    environment:
      REPLICA: a
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    environment:
      REPLICA: b
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --storage.tsdb.retention.time=24h
    depends_on:
      - demo-a
      - demo-b

volumes:
  prometheus-data:
```

### Bảo vệ và lifecycle

`127.0.0.1:9090` chỉ publish local host port; exporters không có host port. Đây là lab **không có auth/TLS, không có HA hoặc backup**. Đừng công khai Prometheus Query API hoặc reused lab config trong production. Container Prometheus có named volume riêng nên data tồn tại qua stop/start trong phạm vi volume.

`depends_on` không đảm bảo exporters ready trước scrape đầu; `up` có thể là 0 lúc mới start. Vì data được tạo theo process uptime, cần đủ scrape samples trước khi đánh giá `rate(...[5m])`.

### Xác minh cú pháp

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

Kiểm tra config pass chỉ chứng minh Prometheus hiểu YAML/rules. **Chưa chứng minh** Python exporter chạy, histograms valid hoặc p95 sát ground truth.

### Khởi động

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
docker compose logs --tail=40 demo-a
docker compose logs --tail=40 demo-b
```

Mở `http://127.0.0.1:9090/targets`, xác nhận hai target `demo-hist` đều UP. Nếu một target DOWN, không đo fleet p95 rồi gọi đó là kết quả của toàn bộ 1.000 requests.

## 25. Xác minh trực tiếp Histogram exposition từng instance

Vì exporters chỉ có port nội bộ Compose, dùng Python stdlib trong container:

```bash
docker compose exec demo-a python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'

docker compose exec demo-b python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

### Tìm các dòng sau

```text
# TYPE lab_http_request_duration_seconds histogram
lab_http_request_duration_seconds_bucket{...,le="0.1"} ...
lab_http_request_duration_seconds_bucket{...,le="0.3"} ...
lab_http_request_duration_seconds_bucket{...,le="1.0"} ...
lab_http_request_duration_seconds_bucket{...,le="+Inf"} ...
lab_http_request_duration_seconds_sum{...} ...
lab_http_request_duration_seconds_count{...} ...

# TYPE lab_http_request_duration_fine_seconds histogram
lab_http_request_duration_fine_seconds_bucket{...,le="0.85"} ...
```

Đây là **sơ đồ text đã rút gọn**, dấu `...` không phải syntax exposition hợp lệ nếu copy nguyên. Output thật có labels đầy đủ; kiểm tra `_count`/`+Inf` bằng số.

### Kiểm tra bằng Prometheus query ngay khi targets UP

```promql
up{job="demo-hist"}
```

```promql
lab_fixture_requests_per_burst{job="demo-hist"}
```

Kỳ vọng hai samples `100` (replica A) và `900` (replica B). Gauge này **không phải số requests đã chạy thật trong TSDB window**, chỉ là hằng số fixture để giải thích tỷ lệ tải.

## 26. Truy vấn kiểm chứng p95 coarse, fine và ground truth

### Coarse fleet p95

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Kỳ vọng tiến gần **0.9593s** trong steady-state khi rates đúng tỷ lệ 100:900.

### Fine fleet p95

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_fine_seconds_bucket[5m])
  )
)
```

Kỳ vọng gần **0.8180s**. So với exact `0.8000s`, fine error nhỏ hơn coarse error.

### Chỉ một instance p95

```promql
histogram_quantile(
  0.95,
  sum by (service, instance, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Kỳ vọng khoảng:

| Series instance | Coarse estimate | Actual p95 |
| --- | ---: | ---: |
| demo-a:8000 | 0.1000s | 0.0800s |
| demo-b:8000 | 0.9632s | 0.8000s |
| **Fleet** | **0.9593s** | **0.8000s** |

Con số từ **giải tích fixture**, không phải lời cam kết Query API trả đúng 4 chữ số trong vài phút đầu. Với `rate` từ các scrapes khác nhịp, tỷ lệ A/B có thể hơi lệch, nhất là ở cửa sổ ngắn.

### Tránh phép lấy average sai

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(lab_http_request_duration_seconds_bucket[5m])
    )
  )
)
```

Số này khoảng **0.532s** trong fixture, khác **0.959s** của gộp buckets trước quantile. Không chọn cái đẹp hơn; chọn phép toán có **ngữ nghĩa thống kê đúng**.

## 27. Kiểm tra mean, good ratio và tính đầy đủ của bucket

### Mean từ `_sum/_count`

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Kỳ vọng gần **0.6992s**.

### Good ratio đúng tại threshold

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Kỳ vọng **0.14**. Nếu result 0.95 chỉ vì dashboard thấy p95=950ms, đó là sự nhầm lẫn: percentile là một thời gian ở rank 95%, còn good ratio là tỷ lệ count ≤ một thời gian cố định.

### Tính nhất quán giữa `+Inf` và `_count`

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
-
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Kỳ vọng gần **0**. Nếu mất `+Inf` bucket do metric relabel/drop, query count coverage có thể trả empty vector (do không match) chứ không nhất thiết âm/dương; dùng thêm `absent`/inventory để biết dữ liệu không đầy đủ.

### Kiểm tra cả fine family

```promql
sum by (service) (
  rate(lab_http_request_duration_fine_seconds_count[5m])
)
-
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Kỳ vọng gần **0**, vì hai families biểu diễn cùng observation stream. Không cộng hai counts này rồi ghi “2.000 requests”: đó là **đếm đôi**.

## 28. Test alerts: bucket quá rộng dẫn đến cảnh báo sai

Sau khi exporters đã có đủ data trong cửa sổ và rules chạy:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Query recording rules:

```promql
service:lab_duration:p95_coarse_seconds
```

```promql
service:lab_duration:p95_fine_seconds
```

```promql
service:lab_duration:good_ratio
```

Đối với fixture, coarse estimate **>0.9s**, fine estimate **<0.9s**, exact nearest-rank p95=0.8s. Vì vậy alert `LabCoarseP95Exceeds900ms` có thể ở Pending rồi Firing sau `for: 2m` trong khi alert fine không firing. **Đây là false positive do sai số xấp xỉ**, không phải request latency thật thay đổi.

### Vì sao vẫn có thể không firing?

- Chưa đủ samples cho `rate` (ít nhất hai per series).
- Sau startup/rule reload, `for` chưa đủ thời gian.
- Một instance DOWN, lượng requests thực trong query chỉ còn subset.
- Rates dao động do synthetic exporter increments/burst timing.
- Recording rule chưa được nạp; kiểm tra `/api/v1/rules`.
- Prometheus chưa có Alertmanager receiver, nên không gửi notification ngoài lab dù alert firing nội bộ.

**Bài học:** SLO alerts cần được thiết kế theo **bucket layout/threshold đủ chính xác**, không lựa chọn quy tắc dựa trên một p95 model quá thô rồi tự tin ngưỡng tuyệt đối là đúng.

## 29. Thí nghiệm hỏng một instance và thay bucket schema

### A. Dừng replica B trong lab

Sau khi ghi baseline ở cả hai targets:

```bash
docker compose stop demo-b
```

Tại Prometheus:

```promql
up{job="demo-hist"}
```

Kỳ vọng `demo-b` trở thành `up=0` khi target vẫn trong config và scrape fail. Tuy nhiên Prometheus có thể giữ các samples cũ trong **các range windows** `[5m]`. Ngay lúc mới dừng, fleet p95 có thể bị ảnh hưởng theo cách không trực giác; sau khi cửa sổ trượt hết sample B, query dần chỉ phản ánh traffic A, không còn 1.000 requests/chu kỳ.

### B. Không ghi nhận p95 subset như p95 toàn fleet

Khi chỉ còn A:

- `p95_nearest_rank` của A là `0.08s`.
- Coarse estimate p95 A gần `0.1s`.
- A có 100 requests/burst thay vì 1.000 requests/burst của fleet.

Nếu dashboard p95 chuyển từ `~0.96s` xuống `~0.1s` khi B down, **hệ thống không nhất thiết đã nhanh hơn**. Có thể chỉ là **replica chậm và nhiều request nhất không còn được quan sát**.

Một điều kiện monitoring đúng hơn cần expected targets/replicas, ví dụ:

```promql
sum(up{job="demo-hist"})
```

Kỳ vọng 2 trong lab. Nhưng nếu target B bị xóa khỏi scrape config/discovery, `sum(up)` có thể bằng 1 mà không có dấu hiệu B từng tồn tại. Production phải có **desired replica count từ inventory** hoặc independent target check.

Khôi phục:

```bash
docker compose start demo-b
```

### C. Thay layout trên chỉ một exporter (không khuyến nghị production)

Trong một môi trường thử nghiệm khác, nếu A có bucket `0.85` nhưng B không có, aggregate `sum by(service,le)` của **fine family** sẽ không phản ánh đủ số observations ở le0.85. Histogram global có thể bị distorted, ngay cả khi `+Inf` vẫn có. Cần test **bucket schema đồng nhất** trước khi so global p95.

Không đổi script giữa bài chỉ để cố tạo sai số; ví dụ này giải thích failure mode, đủ để viết **một regression test ở CI** cho deployment policy.

## 30. `promtool test rules`: tái lập con số không phụ thuộc Docker timing

`promtool test rules` cho phép tạo input time series theo từng mốc thời gian giả lập, thực thi recording/alerting rules và so expected expressions. Đây là phần quan trọng vì **live scrapes có jitter và extrapolation**, còn bộ input synthetic cố định giúp kiểm chứng phép nội suy và logic aggregation.

### A. Quy ước input

- `evaluation_interval: 1m`.
- Trong mỗi series, `values: '0+95x10'` nghĩa là 11 samples, bắt đầu 0 rồi tăng 95 mỗi 1 phút.
- A tạo 95 fast requests và 100 total mỗi phút; B tạo 45 fast và 900 total mỗi phút.
- `eval_time: 10m` bảo đảm có đủ samples trong `[5m]`.
- `round(1000*...)` biến seconds thành **integer milliseconds**, tránh test phụ thuộc sai biệt floating-point rất nhỏ.
- Metric names và `le` của fixture trùng với rules đã viết trong `rules.yml`.

### B. Tạo `config/histogram.test.yml`

```yaml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 1m

tests:
  - name: two-replicas-coarse-vs-fine
    interval: 1m
    input_series:
      # Coarse histogram, replica A: 95 fast, 5 slow
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'

      # Coarse histogram, replica B: 45 fast, 855 slow
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'

      # Fine histogram A: +0.85 bucket, same observations
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="0.85"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'

      # Fine histogram B: +0.85 bucket, same observations
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="0.85"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'

    promql_expr_test:
      - expr: 'round(1000 * service:lab_duration:p95_coarse_seconds)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 959

      - expr: 'round(1000 * service:lab_duration:p95_fine_seconds)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 818

      - expr: 'round(100 * service:lab_duration:good_ratio)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 14

    alert_rule_test:
      - eval_time: 10m
        alertname: LabCoarseP95Exceeds900ms
        exp_alerts:
          - exp_labels:
              service: checkout
              scenario: coarse-interpolation
              severity: warning
            exp_annotations:
              summary: "Coarse histogram estimated p95 above 900ms"
              description: "Synthetic fixture has true p95 = 800ms"

      - eval_time: 10m
        alertname: LabFineP95Exceeds900ms
        exp_alerts: []
```

### C. Chạy unit test bằng promtool cùng image

Nhờ Compose mount nguyên thư mục `./config:/etc/prometheus:ro`, file `histogram.test.yml` có thể truy cập trong test container:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/histogram.test.yml
```

Nếu test PASS, điều đó xác nhận **rules và các expected outputs theo những fixtures đã khai báo**; không chứng minh performance hoặc data quality của production. Nếu FAIL, đọc expected/actual samples do promtool trả, kiểm tra metric name, `le`, interval, value notation, expr/rule dependencies, unit tests và version. **Không đổi số expected chỉ để biến test xanh** mà chưa giải thích lỗi.

### D. Vì sao tests dùng integer milliseconds?

Giá trị `0.959302...` có nhiều chữ số nhị phân floating-point, và Prometheus `rate` trên dữ liệu kiểm thử có thể tạo sai khác cực nhỏ do cách biểu diễn. `round(1000*x)` kiểm tra kết luận định lượng quan trọng **959ms vs 818ms** mà không buộc exact bit pattern. Nếu muốn test numerical bounds, có thể dùng PromQL comparisons rồi kiểm tra kết quả 0/1, nhưng phải định nghĩa tolerance trước.

### E. Cảnh giác với phiên bản syntax và group evaluation

Promtool unit-test YAML và hỗ trợ native-histogram fixtures có thể thay đổi theo release. `promtool test rules` cần chạy với **cùng Prometheus version đang triển khai**. Trong test này, `rules.yml` khai báo recording rules trước alerts cùng group; nếu đổi rule evaluation order hoặc rule names, phải cập nhật tests tương ứng. Một test không có input series cũng có thể PASS một điều kiện `exp_alerts: []` vì toàn bộ metric đã vắng mặt—do đó bắt buộc kiểm tra **các positive assertions** coarse/fine/ratio cùng lúc.

## 31. Negative tests nâng cao cho histogram

Ngoài positive fixture, hãy bổ sung các nhóm test riêng với một thay đổi mỗi lần:

| Case | Thay đổi input so với fixture | Hành vi cần kiểm tra |
| --- | --- | --- |
| No observations | Các counters giữ 0 | `histogram_quantile` NaN hoặc empty tùy input/query range |
| Missing bucket | Xóa `le="+Inf"` | Classic quantile NaN, không im lặng nhận sai |
| Duplicate le | Hai series cùng histogram identity và `le` | Exposition/TSDB cần reject hoặc reveal collision |
| Non-monotonic le | `le=0.3` count nhỏ hơn `le=0.1` | Info annotation hoặc failure; fix producer |
| Counter reset | Các values giảm rồi tăng lại | Rate từng series trước sum; kết quả finite/meaningful |
| Stale instance | Dùng `stale`/`_` trong `input_series.values` | Phát hiện mất coverage |
| A-only | Không khai báo B series | p95 A không được trình bày như fleet p95 |
| Unequal bucket schemas | B thiếu 0.85 bucket | Không tin global fine quantile |
| Changed request mix | Tăng FAST/giảm SLOW | p95 và SLO good-ratio đổi theo contract |
| Threshold equality | Duration đúng 0.3s | Bucket le0.3 đếm request đó |
| Top bucket exceeded | Durations > highest finite le | Detect `+Inf` saturation, không tin p99 clipped |
| Multiple services | Thêm service `payments` | `sum by(service,le)` không trộn services |
| Histogram units | Một exporter ms, một exporter seconds | Không aggregate; enforce unit/schema |

### Ký hiệu missing/stale trong promtool fixture

Theo tài liệu unit-testing:

```yaml
input_series:
  - series: 'test_counter_total{instance="a"}'
    values: '0+10x4 _x2 stale'
```

Đây là **fragment minh họa trong một test group**, không phải file hoàn chỉnh dùng trực tiếp. `_` mô tả missing sample; `stale` mô tả stale marker. Với range query, một số samples cũ trong window có thể còn được dùng trước khi trượt ra; tests phải kiểm tra cả **instant query** và window behavior.

### Test binary-compatible native histogram

Promtool hỗ trợ native histogram fixture notation kiểu:

```text
{{schema:1 sum:... count:... z_bucket:... buckets:[...] offset:...}}
```

Các giá trị `...` ở đây **là mô tả định dạng**, không phải fixture sẵn chạy. Native schemas có quy tắc buckets, positive/negative/zero bucket, counter reset hints, custom boundaries và cách tính khác classic. Muốn test native histogram thật phải tạo **một fixture hợp lệ theo docs đúng version**; không đem `le` floats của classic giả làm native sample.

## 32. Test đa khoảng thời gian và so quantile của nhiều versions

### PromQL tại 1m, 5m và 30m

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[1m])
  )
)
```

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[30m])
  )
)
```

Khi fixtures ổn định lâu, chúng có thể tiệm cận cùng estimate. Khi workload thay đổi hoặc có một replica down/restart, windows dài/ngắn sẽ **trộn các giai đoạn ở tỷ lệ khác nhau**. Không mặc định một cửa sổ “đúng tuyệt đối”; chọn theo alert latency, SLO compliance evaluation và lượng traffic đủ để ước lượng tail quantiles có ý nghĩa.

### Đọc Query API thay vì chỉ nhìn chart

```bash
curl -fsSG \
  --data-urlencode 'query=service:lab_duration:p95_coarse_seconds' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=service:lab_duration:p95_fine_seconds' \
  'http://127.0.0.1:9090/api/v1/query'
```

API thành công với `result=[]` chỉ nghĩa là expression hợp lệ **không có matching instant series**, không có bằng chứng p95=0. Việc Prometheus tồn tại trên `/-/ready` hay `up{job="prometheus-self"}=1` cũng không chứng minh hai histogram sources A/B đang đủ dữ liệu.

### So trước/sau upgrade

Nếu SDK/exporter/Prometheus nâng version hoặc chuyển classic→native:

1. Giữ raw input fixtures và cùng evaluation times.
2. Xác định metric names, units, labelsets, bucket boundaries/schema.
3. Chạy `promtool test rules` với phiên bản mục tiêu.
4. So p95/p99/mean/threshold ratio, ghi absolute & relative errors.
5. Test HA aggregation, missing instance, counter resets, native histogram sample compatibility.
6. Không quy mọi chênh lệch là regression nếu implementation/resolution thay đổi có chủ đích; nhưng phải **giải thích được**.

## 33. Thiết kế dashboard Grafana để phát hiện quantile sai

Một dashboard chỉ có một panel “p95 latency” sẽ bỏ qua rất nhiều vấn đề. Nên có ít nhất:

| Panel | Biểu thức / dữ liệu | Mục đích |
| --- | --- | --- |
| p50/p95/p99 theo service | `histogram_quantile` với `sum(rate(bucket))` | Xu hướng quantile tổng |
| p95 theo instance | `histogram_quantile` giữ `instance,le` | Phát hiện replica bất thường |
| Good-ratio tại SLO | Bucket boundary / `_count` | Tỷ lệ requests thật sự đạt threshold |
| Mean latency | `rate(_sum)/rate(_count)` | Đối chiếu mức trung bình |
| Total request rate | `sum(rate(_count))` | Biết số requests hỗ trợ quantile |
| Instances UP/expected | `up` và inventory | Phát hiện thiếu nguồn |
| High-tail fraction | `_count - bucket{le="highest finite"}` | Phát hiện quan sát ngoài vùng buckets |
| Histogram schema info | Version/bucket inventory từ canary/audit | Phát hiện lệch bucket layout |
| Counter reset/gap signals | `resets(_count[5m])`, source monitoring | Quan sát process restart/data gaps |
| Query info annotations | Query API warnings/info | Phát hiện histogram input bị chỉnh monotonicity |

### P95 coarse vs fine trên cùng thời trục

Trong lab, cho hai recording rules vào cùng một panel:

```promql
service:lab_duration:p95_coarse_seconds
```

```promql
service:lab_duration:p95_fine_seconds
```

Đặt threshold `0.9s`. Coarse sẽ có xu hướng nằm **trên** threshold, fine nằm **dưới**; ground truth của fixture cũng nằm dưới. Nếu người xem chỉ thấy coarse line thì có thể mở incident nhầm.

### Kết quả không được mặc định ép NaN/no-data về zero

Grafana có thể cho phép transform nulls thành 0 hoặc nối gaps. Làm vậy với latency SLO có thể tạo một đồ thị p95 “hoàn hảo” khi nguồn metrics ngừng gửi. Cần hiển thị **No data / source missing**, quan sát coverage và đánh dấu deployment/restart events.

### Độ phân giải truy vấn và panel step

Nếu recording rules đánh giá mỗi 30s nhưng panel query với step 5m, không thể diễn giải từng dao động 5s. Ngược lại step 1s không làm các Counters vốn scrape mỗi 15s trở nên chi tiết hơn. Khi báo cáo một sự thay đổi p95, ghi rõ **scrape interval, rule interval, query window, panel step và evaluation timestamp**.

## 34. Thiết kế SLO alerts từ Histogram một cách thực dụng

### Không dùng chỉ p95 interpolation nếu SLO dựa trên threshold

SLO: **99% HTTP requests của checkout phải ≤300ms trong cửa sổ xác định**.

Với bucket có `le="0.3"`, đo error ratio:

```promql
1 -
(
  sum by (service) (
    rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(lab_http_request_duration_seconds_count[5m])
  )
)
```

Trong lab, good-ratio `0.14` nên error-ratio `0.86`. Nếu đây là traffic production với cùng contract, một SLO 99% sẽ bị vi phạm rất nghiêm trọng. Không trộn ngữ nghĩa với bài alert **p95>900ms** nhằm minh họa nội suy sai.

### Cẩn thận với phép nhân và ngưỡng

```yaml
groups:
  - name: checkout-latency-slo
    rules:
      - alert: CheckoutSlowRequestsExcessive
        expr: |
          (
            1 -
            (
              sum by (service) (
                rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
              )
              /
              sum by (service) (
                rate(lab_http_request_duration_seconds_count[5m])
              )
            )
          ) > 0.01
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout latency SLO exceeded for {{ $labels.service }}"
```

Đây là **ví dụ giáo dục**, chưa có minimum request-rate guard, burn-rate windows hay hệ thống alert routing. Trên workload ít traffic, một request chậm có thể tạo ratio biến động mạnh; muốn production SLO alerts cần thêm traffic floor, multi-window burn-rate design và xác minh coverage.

### Gắn minimum traffic floor một cách rõ ràng

Ví dụ biến điều kiện bằng logical `and`:

```promql
(
  1 -
  sum by (service) (
    rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(lab_http_request_duration_seconds_count[5m])
  )
) > 0.01
and on (service)
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
) > 1
```

Threshold `1 request/s` chỉ minh họa; chọn bằng dữ liệu thật và **không dùng traffic guard để ẩn tình trạng mất metric**. Khi zero traffic/no-data, alert “SLO exceeded” có thể không firing, nhưng alert source freshness/target absence phải hoạt động độc lập.

### Những lỗi làm SLO alert đánh giá sai

- Dùng bucket `le="0.3"` ở instance A, nhưng B không có bucket này.
- Lọc chỉ 2xx/không nhất quán giữa numerator và denominator.
- Trộn durations milliseconds và seconds.
- Mất replica volume lớn khiến error-ratio “cải thiện”.
- Dùng `sum(_bucket)` trước `rate`, bỏ lỡ resets.
- Chuyển raw `_bucket` sang native histogram rồi giữ query cũ.
- Dùng `avg(p95)` hoặc p95 summary per instance để mô tả toàn fleet.
- Gộp time windows khác nhau giữa numerator và denominator.

## 35. Chi phí bucket resolution và giới hạn cardinality

Một classic Histogram family gồm **mỗi finite bucket + bucket `+Inf` + `_sum` + `_count`**. Nếu có `B` finite boundaries thì thường có `B+3` time series trên **một tổ hợp labels**, không tính `_created`/metadata bổ sung của một số exporters.

Trong lab:

| Metric family | Finite buckets | +Inf | _sum | _count | Series/replica |
| --- | ---: | ---: | ---: | ---: | ---: |
| Coarse | 3 | 1 | 1 | 1 | 6 |
| Fine | 4 | 1 | 1 | 1 | 7 |
| **Hai families** | | | | | **13** |

Hai replicas có **26 series histogram** nếu mỗi metric identity chỉ có một tổ hợp `service,replica,job,instance`, chưa kể fixture Gauge và self metrics.

### Scaling đến production

Giả sử có 200 replicas × 20 routes × 5 status classes × 12 finite buckets:

\[
200\times20\times5\times(12+3)=300{,}000\ \text{series}
\]

cho **một histogram family** (theo giả định label combinations đều tồn tại). Mỗi bucket thêm trên các dimensions đó tăng thêm:

\[
200\times20\times5=20{,}000\ \text{series}.
\]

Nếu thêm `user_id` hoặc raw path làm label, cardinality còn tăng nhanh hơn và có rủi ro riêng tư. Tăng độ phân giải phải đi cùng **label budget và nhu cầu SLO**, không chỉ chỉnh số buckets mà bỏ qua chi phí.

### Chọn buckets quanh SLO và tail

Ví dụ với latency SLO 300ms, có thể chọn:

```text
0.05, 0.10, 0.20, 0.30, 0.35, 0.50, 0.85, 1.0, 2.0, +Inf
```

Đây chỉ là layout minh họa. Bucket 0.30 rất có ích để tính **fraction ≤300ms**; 0.35/0.50 giúp phân biệt nhỏ quanh threshold; các buckets lớn hơn hỗ trợ tail. Nếu p99 thực thường 20s, cần đo tail xa hơn để tránh `+Inf` saturation.

### Một tiêu chí lựa chọn resolution

Đặt **absolute error budget** theo nhu cầu: chẳng hạn dashboard cần p95 đúng trong ±25ms quanh 0.8s, thì bucket coarse rộng `0.7s` không phù hợp với mục tiêu. Thêm bucket như `0.85` giúp fixture, nhưng muốn tin ±25ms trên **mọi phân phối** phải đặt buckets đủ dày quanh vùng mục tiêu, kiểm chứng dữ liệu và cân nhắc native histogram resolution.

## 36. Runbook khi p95 giữa instances hoặc giữa hai dashboards không khớp

### Bảng triệu chứng

| Triệu chứng | Lớp nghi ngờ | Kiểm tra đầu tiên |
| --- | --- | --- |
| Fleet p95 thấp bất thường khi replica B down | Thiếu source coverage | `up` + expected inventory, count rate |
| Per-instance p95 cao/thấp lệch fleet | Traffic proportions, normal difference | Global bucket aggregation đúng chưa |
| Dashboard dùng `avg(p95)` | Aggregation sai | `histogram_quantile(sum(rate(bucket)))` |
| p95 dao động mạnh dù traffic ổn định | Bucket resolution gần quantile/tail, low samples | Bucket layout, request count |
| Coarse p95 >900ms, fine p95 <900ms | Interpolation error | Ground truth fixture, boundaries |
| `histogram_quantile` result rỗng | Missing `le`, no series hoặc chưa đủ `rate` samples | Raw bucket series, target health |
| Kết quả `NaN` | Zero count, thiếu `+Inf`, invalid histogram | Count/coverage, query info |
| Quantile bị capped ở top finite bucket | Mass trong `+Inf` | Tail fraction, highest finite bound |
| Cumulative bucket giảm theo `le` | Exporter/relabel/bucket schema bug | Raw exposition, `le` inventory |
| `_count` khác `+Inf` | Dropped bucket/count hoặc source inconsistent | Compare per-instance before aggregate |
| `_sum/_count` sai mean | Unit mismatch, double count, bad data | Source events, labels, Counter behavior |
| P95 A/B khác sau rollout | Bucket schema/library versions khác | Compare `le` sets per instance |
| Rule test pass nhưng live query khác | Scrape jitter/staleness/traffic mix | Query time, rates, target inventory |
| Native query không ra Histogram | Feature/storage/remote support | Input sample type, version, API warnings |
| p95 tốt sau khi backend mất một vùng | Partial responses/Store Gateway failure | Backend partial-warning/coverage |
| Recording rule đổi mà dashboard cũ | Rule path/source mismatch | `/api/v1/rules`, data source |
| p95 có gaps sau restart | Counter reset, insufficient range samples | `resets`, `up`, time windows |
| SLO good ratio sai ở threshold | Không có boundary chính xác | `le` layout và units |
| Mỗi service có nhiều label variants | Label identity drift | Metric name/labels/versions |
| Native p95 khác classic nhiều | Resolution/interpolation/model semantics | Ground truth + schema comparison |

### Bước 1 — Xác định histogram family và kiểu dữ liệu

Tìm name, unit, labels, classic `_bucket` hay native sample. Xác minh cả hai dashboards đang query **cùng source/backend/timeframe**. Với remote backends, kiểm tra warnings/partial responses.

### Bước 2 — Kiểm tra source availability

```promql
up{job="demo-hist"}
```

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

So instance coverage và request volume với expected inventory. Không kết luận p95 là “tốt” khi traffic chính biến mất.

### Bước 3 — Kiểm tra bucket monotonicity và boundary schema

Đọc raw `/metrics` từng instance, so `le` sets, `_count`/`+Inf`, số samples/s và units. Nếu schema khác giữa deployments, dừng sử dụng global p95 như một KPI authoritative cho tới khi xác định migration policy.

### Bước 4 — Kiểm tra PromQL đúng

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Tránh `avg` instance p95, tránh `sum` counter trước `rate`, tránh xóa `le`. Khi có native histograms, dùng biểu thức đúng loại sample.

### Bước 5 — So ground truth có kiểm soát

Dùng **synthetic fixtures** hoặc raw request durations hợp pháp từ một hệ test/tracing được phép truy cập. Công bố quantile definition (nearest rank, NumPy percentile hoặc cách khác), số observations, window, percentiles và estimate errors.

### Bước 6 — Phân biệt bucket error với data quality error

Nếu fine histogram cải thiện từ 959ms xuống 818ms khi truth 800ms, đó là **bucket resolution**. Nếu p95 thay đổi vì instance B missing, đó là **coverage error**. Hai loại cần biện pháp khác nhau; đừng chỉ “thêm buckets” cho vấn đề mất nguồn.

### Bước 7 — Kiểm tra rules/alerts và regression fixtures

Chạy `promtool test rules` cho expected values, test missing/stale/schema drift, xem `/rules` và trạng thái alerts. Nếu CI pass nhưng production sai, kiểm tra distribution, labels, query time và backend differences.

### Bước 8 — Đóng vấn đề với quyết định đo lường

Ghi expected truth, observed quantile, bounds, source inventory, bucket layout/version, time window và ảnh hưởng tới SLO alert. Chọn bucket resolution/traffic-floor/source monitoring hợp lý rồi cập nhật dashboards/rules **có versioning**, không sửa query tùy tiện chỉ để biểu đồ đẹp.

## 37. Test trước khi nâng SDK, chuyển native hoặc đổi histogram layout

### Phase A — Inventory và contract

1. Liệt kê metrics, labels, units, classic/native histogram family names.
2. Kiểm kê histogram buckets tại **từng instance**, không chỉ một sample exporter.
3. Ghi số series, source rate, SLO thresholds và backend/Prometheus versions.
4. Ghi expected query windows, recording/alerting rules, Grafana panels.
5. Lập fixture raw events đại diện phân phối thường, tail và trường hợp xấu.

### Phase B — Controlled regression tests

1. Chạy `promtool check config`/`check rules` và `test rules`.
2. Kiểm tra bucket monotonicity, `+Inf`/`_count`, `_sum`/`_count`.
3. Đối chiếu p50/p95/p99 với exact fixture quantiles; tính absolute/relative error.
4. Test threshold fraction ở boundary SLO.
5. Test aggregation A/B lệch traffic, không dùng average of percentiles.
6. Inject Counter resets, missing/stale samples và schema mismatch.

### Phase C — Staging/rolling rollout

Chạy old/new instrumentation song song nhưng **đặt metric names/tenants tách rõ** khi phải so parity, tránh double counting trên cùng stream. Canaries dùng bucket layout đồng nhất trong nhóm được query, hoặc routing tách metrics theo version. Theo dõi head series, WAL/remote-write throughput và query latency.

### Phase D — Production verification

- Dashboard toàn fleet và per-instance có source coverage.
- SLO good fraction/alert outputs vẫn đúng semantics.
- Histogram unit names, sample types và query language support được xác minh.
- Không có mixed bucket layouts bị gộp sai trong rolling window.
- Query APIs không phát warnings/info annotations bất thường do input non-monotonicity.
- Có rollback plan nếu SDK export hoặc backend ingest không tương thích.

### Phase E — Kết luận bằng chứng

Ghi rõ **mục tiêu đo, độ chính xác chấp nhận được, dữ liệu thử, kết quả số, nguồn sai số còn lại và thay đổi chi phí**. Một migration “pass” khi queries không lỗi nhưng p95 bị bias 150ms gần SLO threshold vẫn chưa đạt yêu cầu chất lượng đo.

## 38. Bài tập kiểm thử Histogram có đáp án

Tất cả số liệu bên dưới dựa trên **fixture giả lập** trong bài, không phải kết quả đã chạy trên máy người học. Với câu hỏi PromQL, giả sử các metrics đã được Prometheus scrape và query window có đủ data trừ khi câu hỏi nêu khác.

### Bài 1 — Bucket cumulative hay independent?

Một histogram có counts `le=0.1: 30`, `le=0.3: 70`, `le=1.0: 100`. Có bao nhiêu observations thuộc khoảng `(0.1,0.3]`?

**Đáp án:** `70-30=40`. Các buckets cumulative; không cộng 30+70 để tìm tổng observations.

### Bài 2 — `+Inf` và `_count`

Histogram hợp lệ đếm 250 requests. Bucket `le="+Inf"` kỳ vọng bằng bao nhiêu, với cùng histogram identity?

**Đáp án:** **250**, khớp `_count=250`. Khác biệt đáng kể gợi ý exporter bug, partial drops, schema/labels không khớp hoặc query window không đồng nhất.

### Bài 3 — p95 ground truth của fixture

A có 95 requests `0.08s` và 5 requests `0.80s`; B có 45 requests `0.08s` và 855 requests `0.80s`. p95 nearest-rank toàn hệ?

**Đáp án:** có `140` nhanh và `860` chậm, tổng `1000`. Rank `ceil(0.95×1000)=950` rơi vào nhóm chậm → **0.80s**.

### Bài 4 — Tính p95 từ histogram coarse

Global histogram có cumulative count 140 ở `le=0.3` và 1000 ở `le=1.0`. Tính p95 bằng linear interpolation.

**Đáp án:**

\[
0.3+\frac{950-140}{1000-140}(1.0-0.3)
\approx0.959302\ \mathrm{s}.
\]

Không phải `0.8s` do nguồn phân phối trong bucket bị mất độ phân giải.

### Bài 5 — Tính p95 khi thêm bucket 0.85

Nếu cumulative count ở `le=0.85` là 1000, p95 estimate thế nào?

**Đáp án:**

\[
0.3+\frac{950-140}{1000-140}(0.85-0.3)
\approx0.818023\ \mathrm{s}.
\]

### Bài 6 — Sai số tuyệt đối và tương đối

Coarse p95 estimate 0.959302s, true p95=0.8s. Sai số?

**Đáp án:** absolute error ≈`0.159302s=159.3ms`, relative error ≈`19.9%`. Đây là **error trong observed value**, không phải “p95 sai 19.9 percentile points”.

### Bài 7 — p95 riêng từng replica

Với coarse buckets, p95 A và B gần bao nhiêu?

**Đáp án:** A≈`0.1s`, B≈`0.96316s`. A có đúng 95% observations ≤0.1s; B rank855 nằm trong bucket `(0.3,1.0]`.

### Bài 8 — Average của per-instance p95

`avg(0.1,0.96316)≈0.53158s`. Có phải fleet p95 không?

**Đáp án:** **không**. Percentile là một thống kê phi tuyến; average per-instance quantiles không tái tạo phân phối toàn bộ requests. Fleet p95 estimate coarse≈`0.9593s`.

### Bài 9 — Weighted average của per-instance p95

Nếu A chiếm 10% request, B chiếm 90%, trung bình có trọng số của hai p95 coarse gần bao nhiêu? Nó có phải fleet p95 không?

**Đáp án:** `0.1×0.1+0.9×0.96316≈0.87684s`, vẫn **không** phải fleet p95. Cần gộp histogram observations/buckets theo volume trước khi gọi `histogram_quantile`.

### Bài 10 — PromQL đúng cho classic histogram toàn service

Viết expression cho fleet p95 của `lab_http_request_duration_seconds_bucket`.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

### Bài 11 — Vì sao `rate` trước `sum`?

Một replica restart làm bucket Counter reset, nhưng replica khác tiếp tục tăng. Vì sao không tổng hợp bucket Counters raw trước `rate`?

**Đáp án:** Reset của replica thứ nhất có thể bị che bởi tăng trưởng replica còn lại; `rate` trên từng Counter series trước aggregation giúp phát hiện reset cục bộ. Sau đó `sum` bucket rates.

### Bài 12 — Vì sao cần label `le`?

`sum by(service)(rate(metric_bucket[5m]))` rồi gọi `histogram_quantile` có ý nghĩa không?

**Đáp án:** **không đúng đối với classic histogram**, vì aggregation xóa `le`, không còn cận trên để dựng phân phối. Dùng `sum by(service,le)`.

### Bài 13 — SLO tỷ lệ ≤300ms

Fixture global có 140 requests ≤300ms trên 1000 requests. Tỷ lệ đạt?

**Đáp án:** `140/1000=0.14=14%`. Đo trực tiếp bằng `bucket{le="0.3"}` chia `_count` trên cùng query window.

### Bài 14 — SLO threshold 350ms với buckets thưa

Chỉ có bucket boundaries 0.1, 0.3, 1.0. Có tính chính xác phần trăm requests ≤350ms không?

**Đáp án:** **không** từ histogram hiện tại. Phải instrument boundary `le="0.35"` hoặc dùng nguồn có resolution/observations phù hợp; nội suy có thể cho estimate nhưng không phải số đếm chính xác.

### Bài 15 — Mean global latency

Trong fixture có 140 requests 0.08s và 860 requests 0.80s. Mean?

**Đáp án:** `(140×0.08+860×0.80)/1000=0.6992s`. PromQL dùng `sum(rate(_sum))/sum(rate(_count))`; không dùng average của p95.

### Bài 16 — Top finite bucket và `+Inf`

Histogram hữu hạn cao nhất `le=1`, nhưng p99 nằm trong `+Inf` bucket. Classic `histogram_quantile` có thể trả gì?

**Đáp án:** **1.0s**, tức upper bound của highest finite bucket, dù actual p99 có thể nhiều giây. Cần monitor tail beyond highest finite bucket và tăng range bucket có kiểm soát.

### Bài 17 — Thiếu `+Inf`

Exporter chỉ phát `le=0.1,0.3,1.0`, không có `+Inf`. Một classic histogram hợp lệ để tính quantile không?

**Đáp án:** **không**; `histogram_quantile` với input classic thiếu `+Inf` trả `NaN`. Không tự bịa bucket `+Inf` bằng một phép `sum` mơ hồ.

### Bài 18 — Counts không monotonic theo `le`

Trong một histogram có `le=0.1:100`, `le=0.3:90`. Điều gì cần kiểm tra?

**Đáp án:** cumulative bucket counts **sai** vì decrease khi `le` tăng. Prometheus có tolerance/monotonicity fix và info annotation trong một số trường hợp, nhưng phải sửa exporter, relabeling hoặc dữ liệu gộp sai schema.

### Bài 19 — No-data với histogram quantile

`histogram_quantile` trả result rỗng trên query mới chạy, trong khi `/-/ready` HTTP 200. Có phải p95=0?

**Đáp án:** **không**. Có thể thiếu samples cho `rate`, thiếu metric/bucket `le`, target DOWN hoặc selector sai. Empty vector khác giá trị 0 hoặc NaN.

### Bài 20 — Cứ thêm bucket là giảm sai số?

Thêm một bucket `le=10.0` vào histogram mà p95 vẫn nằm trong `(0.3,1.0]`. P95 estimate có nhất thiết gần true hơn không?

**Đáp án:** **không**. Bucket mới không chia nhỏ khoảng chứa p95, nên interpolation gần như không thay đổi. Chọn buckets theo distribution/SLO mục tiêu.

### Bài 21 — Chi phí tăng bucket

Có 200 replicas × 20 routes × 5 status classes. Thêm một bucket mới vào một classic Histogram family làm tăng khoảng bao nhiêu series?

**Đáp án:** `200×20×5=20.000 series` nếu mọi label combinations tồn tại và không có filtering. Cần capacity budget trước khi mở rộng bucket layout.

### Bài 22 — Số series trong một Histogram family

Classic histogram có 12 finite bucket boundaries trên 20.000 label combinations. Số series dự kiến, chưa tính metadata đặc biệt?

**Đáp án:** mỗi combination có 12 finite buckets + 1 `+Inf` + `_sum` + `_count` = **15 series**, tổng `20.000×15=300.000 series`.

### Bài 23 — Restart một instance

Replica B restart, các bucket Counters giảm về 0. Query nào đáng dùng để quan sát reset?

**Đáp án:**

```promql
resets(lab_http_request_duration_seconds_count{replica="b"}[10m])
```

Kết hợp `rate` **trước `sum`**, target health và restart events. `resets` có thể không bắt được một reset xảy ra giữa những scrapes nếu dữ liệu không đủ; không coi zero resets là bằng chứng không restart.

### Bài 24 — Mất replica nặng tải

B xử lý 90% requests và biến mất khỏi discovery. Dashboard p95 toàn service giảm. Có thể kết luận performance cải thiện?

**Đáp án:** **không**. Global quantile lúc này phản ánh **subset** của requests còn được quan sát. Cần expected replica inventory/throughput check, không chỉ query p95.

### Bài 25 — Cửa sổ `[1m]` và `[30m]`

Tại sao cùng biểu thức p95 với hai windows khác nhau có thể trả hai giá trị khác nhau?

**Đáp án:** vì phân phối request mix/thời gian có thể biến đổi, các instances có resets/gaps và `rate` extrapolation khác. Chọn window theo alert/SLO semantics và dữ liệu cần thống kê, không mặc định `[1m]` “chính xác hơn”.

### Bài 26 — Native Histogram PromQL

Một native histogram metric tên `http_request_duration_seconds`. Viết query fleet p95 by service.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Không dùng `_bucket`/`le` như classic Histogram; xác minh sample type/schema/version support.

### Bài 27 — Summary quantiles giữa instances

Một Summary xuất `request_duration_seconds{quantile="0.95"}` cho A/B. Lấy trung bình hai samples có cho fleet p95 không?

**Đáp án:** **không**. Summary quantile phía client không thể tổng hợp thành global quantile bằng phép average; nếu cần fleet percentile nên dùng Histogram phù hợp.

### Bài 28 — `promtool` fixture notation

Với `interval: 1m`, chuỗi `values: '0+95x10'` nghĩa là gì?

**Đáp án:** 11 samples từ t=0 tới t=10 phút, giá trị lần lượt 0,95,190,...,950. Dùng cho một bucket Counter tăng 95 mỗi phút trong deterministic test.

### Bài 29 — Expected trong unit tests

Fixture coarse/fine ở `eval_time:10m` có assertions integer milliseconds thế nào?

**Đáp án:** `round(1000*coarse_p95)=959`, `round(1000*fine_p95)=818` và `round(100*good_ratio)=14`. Alert coarse p95>900ms có thể firing sau `for` trong fixture, còn fine alert không.

### Bài 30 — Kế hoạch chấp nhận Histogram production

Hãy liệt kê ít nhất 8 kiểm tra trước khi đổi instrumentation Histogram trên nhiều replicas.

**Đáp án:** (1) thống nhất metric type/name/unit, (2) test bucket layouts per replica, (3) kiểm tra cumulative monotonic + `+Inf`/`_count`, (4) có ground-truth fixtures và quantile definition, (5) test absolute/relative errors quanh SLO, (6) rate-before-sum và labels `le` đúng, (7) test traffic lệch A/B và missing replica, (8) test counter resets/no-data/native compatibility, (9) test alert/recording rules bằng `promtool`, (10) đo cardinality/CPU/WAL/query performance, (11) canary/rollback và bảo vệ khỏi mixed schemas, (12) dashboard hiển thị source coverage cùng p95.

## 39. Checklist kiểm thử Histogram trước khi tin kết quả

### A. Metric contract, schema và nguồn sự thật

- [ ] Đã xác định Histogram classic, native hay Summary; không nhầm quantile samples với bucket samples.
- [ ] Metric name, unit (`seconds` vs `milliseconds`), HELP/TYPE và label schema được thống nhất giữa instances.
- [ ] Có **bản raw ground-truth fixture** hoặc phương pháp đo độc lập được phép truy cập.
- [ ] Định nghĩa p95/p99 truth rõ: nearest rank, interpolation convention, time window và event population.
- [ ] Biết mỗi histogram metric thể hiện events nào; không cộng hai hist families của cùng events.
- [ ] Không dùng PII/user ID/request ID làm labels để lưu distribution theo từng request.
- [ ] Đã đo requests/series per instance; không giả định mỗi replica tạo cùng sample volume.
- [ ] Có expected instances/targets inventory riêng, không chỉ dựa vào `up` còn thấy.
- [ ] Có labels `service,cluster,instance/replica` đủ xác định source và phạm vi aggregate.
- [ ] Có metrics/counts để xác nhận raw traffic volume; p95 một mình không đủ xác nhận fleet coverage.

### B. Bất biến classic histogram

- [ ] Các `_bucket` counts **cumulative** theo `le`, không giảm khi cận trên tăng.
- [ ] `+Inf` bucket tồn tại và nhất quán với `_count`.
- [ ] `_sum` và `_count` cùng source identity và unit tương ứng.
- [ ] Không bị drop `le` bởi metric relabeling hay filter.
- [ ] Không tạo duplicate `__name__+labels` series khi xóa `instance`/`replica`.
- [ ] Bucket boundary sets **đồng nhất** giữa các replicas được gộp.
- [ ] Bucket 0.3s thực sự bao gồm mọi duration ≤0.3s, kể cả đúng boundary.
- [ ] Nếu highest finite bucket không chứa toàn bộ observations, có tail fraction monitoring.
- [ ] Không tin p99 cap ở highest finite bound khi mass nằm trong `+Inf`.
- [ ] Mọi mixed-schema rollout đều có canary/rollback hoặc query segmentation rõ ràng.

### C. PromQL tính quantile và các thống kê đối chiếu

- [ ] Dùng `rate(...[range])` hoặc `increase` **theo từng Counter series trước `sum`**.
- [ ] Với classic, `histogram_quantile(φ,sum by(service,le)(rate(..._bucket[5m])))`.
- [ ] Với native, dùng histogram samples/aggregation phù hợp, không buộc `le` floats.
- [ ] Không average hoặc weighted-average per-instance p95 rồi gọi là global p95.
- [ ] Có query per-instance p95 và fleet p95 để phân tích source mix.
- [ ] Có `rate(_sum)/rate(_count)` để kiểm tra mean (khi sum semantics phù hợp).
- [ ] Có ratio `bucket{le="SLO"} / _count` khi SLO threshold trùng bucket boundary.
- [ ] Không cộng cumulative bucket counts như independent bins.
- [ ] Không nhầm quantile value error với percentile-rank error hoặc request-percent error.
- [ ] Có error budget theo **giây/millisecond**, không chỉ lời hứa “p95 chính xác 95%”.
- [ ] Query windows, evaluation timestamps và Grafana step/rule intervals được ghi rõ.
- [ ] NaN, ±Inf, empty vector, zero traffic và stale series được diễn giải khác nhau.
- [ ] `histogram_quantile` info annotations được review khi phải sửa bucket monotonicity.

### D. Test fixtures và regression suite

- [ ] Fixture A=100 requests, B=900; 140 fast 0.08s và 860 slow 0.80s toàn hệ.
- [ ] Exact nearest-rank p95 global của fixture là **0.80s**.
- [ ] Coarse estimator ≈**0.959302s**, sai số ≈**159ms**.
- [ ] Fine estimator ≈**0.818023s**, sai số ≈**18ms**.
- [ ] Count threshold ≤0.3s là **140/1000=14%** ở cả hai families.
- [ ] Mean from `_sum/_count` là **0.6992s**.
- [ ] Per-instance estimated p95 A≈0.1s, B≈0.963s và unweighted avg≈0.532s.
- [ ] Có `promtool test rules` cho expected rounded milliseconds 959/818 và good ratio 14%.
- [ ] Có negative case thiếu `+Inf`, bucket non-monotonic, count0 và missing samples.
- [ ] Có test label collision, schema mismatch và Counter reset.
- [ ] Có test A-only/missing B, không coi giảm p95 là performance improvement.
- [ ] Có test native histogram schema/resolution khi pipeline thực sự hỗ trợ.
- [ ] Numeric acceptance tolerance được định nghĩa trước, không sửa để khớp output lỗi.
- [ ] CI chạy `promtool` **cùng version mục tiêu** và giữ regression fixtures khi nâng phiên bản.

### E. Lab Docker Compose

- [ ] `docker compose config` và `promtool check config/rules` hợp lệ.
- [ ] Python exporter script dùng standard library và chỉ sinh **synthetic data**.
- [ ] `demo-a` có `lab_fixture_requests_per_burst=100` và `demo-b=900`.
- [ ] Cả hai targets `up{job="demo-hist"}=1` sau startup.
- [ ] `_bucket/_count/_sum` đúng với các profiles A/B và tăng theo thời gian.
- [ ] `lab_http_request_duration_seconds` dùng coarse buckets.
- [ ] `lab_http_request_duration_fine_seconds` thêm cận `0.85`.
- [ ] Prometheus Query API có các series và recording rules expected.
- [ ] `service:lab_duration:p95_coarse_seconds` cao hơn 0.9 trong steady-state.
- [ ] `service:lab_duration:p95_fine_seconds` thấp hơn 0.9 trong steady-state.
- [ ] Alert coarse có thể firing sau `for`, alert fine không firing, trong fixture exact truth là 0.8.
- [ ] `promtool test rules /etc/prometheus/histogram.test.yml` được chạy trên môi trường người học khi cần kiểm chứng runtime.
- [ ] Khi dừng demo-b, `up`/coverage thay đổi và không gắn nhãn kết quả là full fleet.
- [ ] Lab chỉ publish Prometheus trên loopback, không có API public hoặc dữ liệu thật.
- [ ] Không dùng destructive commands với TSDB/volumes không thuộc demo.

### F. Production SLO và vận hành

- [ ] SLO thresholds được instrument thành buckets phù hợp khi cần fractions chính xác.
- [ ] Có request-rate floor/traffic coverage check bên cạnh alert latency ratio.
- [ ] Không gọi một p95 estimate từ bucket thưa là bằng chứng chính xác để quyết định SLA.
- [ ] Có dashboard/alerts về source missing và partial responses độc lập p95.
- [ ] Không lẫn latency units giữa exporters/SDK/Collector/backend.
- [ ] Native histogram ingest/query support được test trên toàn đường Prometheus → remote backend.
- [ ] Theo dõi metric names/types/histogram schemas qua deploy/rollout; tránh mixed invalid distributions.
- [ ] Đo TSDB head series/WAL/remote write overhead khi tăng buckets.
- [ ] Giới hạn label cardinality, không đánh đổi privacy chỉ để debug quantiles.
- [ ] Có baseline statistical error và count sample sizes cho p95/p99 tại low traffic.
- [ ] SLO rules có recording rule unit tests và alert tests, không chỉ config syntax tests.
- [ ] Có canary/rollback path với owner, release version và evidence.
- [ ] Production incident ghi root cause thuộc source, aggregation, bucket resolution, resets hay missing data.
- [ ] Không coi thiếu data là 0ms và không coi partial fleet quantile là global quantile.
- [ ] Dùng synthetic fixtures để regression test; không dump raw user data/traces vào CI logs.

## 40. Tài liệu chính thức, kết thúc lab và kết luận

### Nguồn Prometheus về Histogram và PromQL

- **Prometheus — Histograms and summaries:** https://prometheus.io/docs/practices/histograms/ — phân phối, aggregation, SLO/Apdex, quantile interpolation và trade-off accuracy; một số đoạn nói về native histograms theo phiên bản cụ thể.
- **Prometheus — `histogram_quantile` và các hàm Histogram:** https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile — classic/native samples, `le`, nội suy, đặc biệt `+Inf`, NaN, monotonicity và info annotations.
- **Prometheus — `histogram_fraction`:** https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_fraction — cách đo fractions trên native samples và lưu ý ước lượng khi boundaries không trùng.
- **Prometheus — Histogram metric type:** https://prometheus.io/docs/concepts/metric_types/#histogram — cấu trúc `_bucket/_sum/_count` và semantics.
- **Prometheus — Native Histograms specification:** https://prometheus.io/docs/specs/native_histograms/ — schemas, zero buckets, interoperability và serialization.
- **Prometheus — Querying Basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/ — range vectors, samples/staleness và native histogram semantics.
- **Prometheus — Instrumentation Best Practices:** https://prometheus.io/docs/practices/instrumentation/ — metric type/unit/label instrumentation guidance.
- **Prometheus — Metric and Label Naming:** https://prometheus.io/docs/practices/naming/ — đơn vị, cardinality và labels.

### Nguồn về kiểm thử rules và dữ liệu giả lập

- **Unit testing for rules — `promtool test rules`:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/ — `input_series`, `values`, `eval_time`, `promql_expr_test` và `alert_rule_test`.
- **Prometheus Configuration — `rule_files`, scrape jobs:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Recording Rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting Rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus HTTP API — Query/Query Range, warnings/info annotations:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus Storage/TSDB:** https://prometheus.io/docs/prometheus/latest/storage/
- **Remote Write Specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/ — cần kiểm chứng native histogram/metadata/receiver compatibility theo version.

### Nguồn về dashboard và kiểm soát kết quả

- **Grafana Prometheus Data Source:** https://grafana.com/docs/grafana/latest/datasources/prometheus/
- **Grafana Prometheus template variables:** https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- **Grafana Alerting fundamentals:** https://grafana.com/docs/grafana/latest/alerting/fundamentals/

### Version caveats và accuracy caveats

Prometheus docs `latest` có thể mô tả native histogram hoặc hàm mới chưa được binary/backend đang chạy hỗ trợ. Thực hành an toàn:

1. Xác nhận Prometheus, SDK, exporter, OpenTelemetry Collector và remote backend **versions/digests** trước khi so numeric outputs.
2. Dùng `promtool` cùng phiên bản với server, nhất là đối với unit test native histograms.
3. Với classic histogram, kiểm tra **bucket schema thống nhất trên từng instance** và giữ `le` trong aggregation.
4. Với native histogram, kiểm tra schema/interpolation/resolution và support trên đường ingest/remote write/query.
5. Với Summary quantiles, **không aggregate quantiles** như Counter buckets.
6. Với error bounds, ghi rõ **error theo đơn vị giây/ms** và quy ước quantile truth; tránh claim “p95 luôn chính xác ±5%”.
7. Với một expression `rate(...[5m])`, source sample cadence/scrape timing ảnh hưởng số liệu, khác unit test synthetic time series.
8. Với negative tests `stale`/missing/NaN, không biến no-data thành healthy zero bằng dashboard transformations.

### Kết thúc lab, giữ lại kết quả có chủ đích

Trong thư mục `prometheus-histogram-testing-lab`:

```bash
docker compose down
```

Lệnh dừng/xóa containers/network nhưng mặc định **giữ named volume** `prometheus-data`. Nếu cần chạy lại từ đầu, dùng Compose project mới hoặc cleanup **chỉ volumes thuộc lab đã xác minh ownership**. Không xóa TSDB/WAL của hệ production/shared project. Bản demo này chỉ có dữ liệu synthetic, không chạy external notification, không kiểm chứng năng lực HA hay durability production.

### 10 nguyên tắc ghi nhớ

1. **Classic Histogram buckets là cumulative**, mỗi bucket `le` bao gồm tất cả observations ≤ cận trên.
2. **`_bucket{le="+Inf"}` và `_count`** phải thống nhất; `_sum/_count` dùng để tính mean, không phải p95.
3. **`rate` Counter theo từng instance trước, `sum by(service,le)` rồi `histogram_quantile`** đối với classic.
4. **Không average per-instance p95/summary quantiles để suy global p95**; traffic volume quyết định phân phối toàn fleet.
5. **Histogram p95 là estimate do nội suy**, sai số phụ thuộc độ rộng bucket và distribution chứ không cố định bằng một phần trăm chung.
6. **Bucket boundary đúng SLO** giúp đếm tỷ lệ requests đạt threshold trực tiếp thay vì suy từ percentile.
7. **Histogram coarse có thể gây alert false positive hoặc false negative** khi estimated p95 gần ngưỡng.
8. **Missing replicas, Counter resets, mixed schemas, staleness và partial responses** có thể làm p95 đẹp giả hoặc sai ngữ nghĩa.
9. **`promtool test rules` kiểm tra deterministically rules/fixtures**, còn lab live cần xác minh source coverage và timing.
10. **Native histogram khác classic về sample type và interpolation**; chọn resolution/chi phí theo accuracy mục tiêu và backend support.

### Bảng kết quả fixture cuối

| Phép kiểm | Giá trị lý thuyết từ dữ liệu giả lập |
| --- | ---: |
| Tổng requests/chu kỳ | 1.000 |
| Requests ≤300ms | 140 |
| Good ratio (≤300ms) | 14% |
| Mean duration | 0.6992s |
| Exact nearest-rank p95 | **0.8000s** |
| Coarse estimated p95 | ≈**0.9593s** |
| Fine estimated p95 | ≈**0.8180s** |
| Coarse absolute error | ≈**159ms** |
| Fine absolute error | ≈**18ms** |
| Coarse A p95 estimate | ≈0.1000s |
| Coarse B p95 estimate | ≈0.9632s |
| Average A/B p95 estimates (sai nếu gọi global p95) | ≈0.5316s |

**Kết luận:** **Kiểm thử histogram, mức sai số và kết quả giữa nhiều instance** không chỉ là việc viết một biểu thức `histogram_quantile(0.95, ...)` chạy được. Một hệ metrics đáng tin cậy cần **đúng kiểu histogram và đơn vị, bucket cumulative hợp lệ, cùng schema giữa các replicas, `rate` trước `sum`, đủ traffic và đầy đủ source coverage**, sau đó kiểm chứng ước lượng bằng **ground-truth fixture và error budget đã định nghĩa**. Bộ dữ liệu A/B của bài cho thấy cùng một p95 thực **800ms**, histogram thưa ước lượng **959ms** còn histogram có bucket bổ sung ước lượng **818ms**; average p95 riêng từng replica thậm chí còn không có ý nghĩa như global percentile. Trong production, kết hợp **percentile với SLO threshold fractions, sample counts, source availability, native/classic compatibility, CI `promtool test rules`, canary và runbook** để bảo đảm một thay đổi instrumentation hay một replica bị mất không biến dashboard “xanh” thành kết luận vận hành sai.
