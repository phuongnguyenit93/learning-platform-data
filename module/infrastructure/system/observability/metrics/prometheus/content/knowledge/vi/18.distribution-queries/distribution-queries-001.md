# Đọc _bucket, le, _count và _sum của histogram cổ điển

## 1. Histogram cổ điển trả lời câu hỏi nào?

Một dịch vụ checkout có độ trễ HTTP trung bình 284 ms. Liệu người dùng có thực sự được phục vụ nhanh? Có thể 95% request hoàn thành dưới 500 ms, hoặc chỉ 85% request đạt ngưỡng đó. **Giá trị trung bình không thể mô tả toàn bộ phân phối độ trễ.**

Prometheus **classic histogram** cho phép đếm số quan sát thuộc các ngưỡng, từ đó ước lượng phân vị (p50, p95, p99), tính tỷ lệ quan sát đạt SLO, tổng số quan sát và giá trị trung bình. Một metric histogram thường được xuất thành nhiều **float time series** với những hậu tố:

- `_bucket`: số quan sát **tích lũy** không lớn hơn giới hạn trên `le`.
- `_count`: tổng số quan sát.
- `_sum`: tổng giá trị của tất cả quan sát.

Điểm dễ nhầm nhất là: **bucket không phải một cột rời rạc độc lập**. Bucket `le="0.5"` bao gồm *cả* các quan sát trong `le="0.1"` và `le="0.25"`. Nếu cộng tất cả bucket counts với nhau, bạn sẽ **đếm một request nhiều lần**.

Bài thuộc chương **Truy vấn phân phối** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Kiến thức liên hệ từ instrumentation, thiết kế nhãn, scrape/relabeling và TSDB đến hàm PromQL, recording/alerting rules, Grafana, giới hạn cardinality và hiệu năng.

Sau bài, bạn có thể:

1. Đọc đúng ý nghĩa `_bucket`, nhãn `le`, `_count` và `_sum` trong exposition.
2. Tính số quan sát ở một khoảng, tổng requests, tốc độ và mean từ một histogram cổ điển.
3. Tính p95 với `histogram_quantile()`, hiểu vai trò của `le="+Inf"` và tính chất **ước lượng**.
4. Tính SLI “phần trăm request hoàn thành không quá 500 ms” từ bucket và count.
5. Gộp histogram từ nhiều instances **trước khi** tính phân vị.
6. Phân biệt histogram cổ điển với native histogram và Summary.
7. Điều tra những lỗi thường gặp: mất buckets, sai bucket boundary, không đủ samples, thiếu `le`, lỗi vector matching và time series cardinality.

## 2. Hình dạng dữ liệu: histogram biến thành nhiều time series

Giả sử ứng dụng định nghĩa metric `http_request_duration_seconds`, đơn vị **giây** và các giới hạn bucket `0.1`, `0.25`, `0.5`, `1`, `2`. Endpoint `/metrics` có thể công bố:

~~~text
# HELP http_request_duration_seconds Duration of HTTP requests in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="0.1"} 20
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="0.25"} 55
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="0.5"} 85
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="1.0"} 97
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="2.0"} 100
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="+Inf"} 100
http_request_duration_seconds_count{service="checkout",route="/checkout"} 100
http_request_duration_seconds_sum{service="checkout",route="/checkout"} 28.4
~~~

Đây là **dữ liệu minh họa** tại một thời điểm, không phải kết quả của một exporter đang chạy. Khi dùng Python client hoặc thư viện khác, chuỗi giới hạn có thể được chuẩn hóa trong output (ví dụ `le="1.0"` thay vì `le="1"`). **Dùng chính xác chuỗi `le` được exporter phát ra** khi viết selector.

### 2.1. Tách từng hậu tố

| Series | Từ dữ liệu ví dụ | Đọc đúng |
| --- | ---: | --- |
| `_bucket{le="0.1"}` | 20 | 20 quan sát có duration **≤ 0,1 giây** |
| `_bucket{le="0.25"}` | 55 | 55 quan sát có duration **≤ 0,25 giây**, đã bao gồm 20 trước đó |
| `_bucket{le="0.5"}` | 85 | 85 quan sát có duration **≤ 0,5 giây** |
| `_bucket{le="1.0"}` | 97 | 97 quan sát có duration **≤ 1 giây** |
| `_bucket{le="2.0"}` | 100 | 100 quan sát có duration **≤ 2 giây** |
| `_bucket{le="+Inf"}` | 100 | 100 quan sát có duration nhỏ hơn hoặc bằng vô cực dương |
| `_count` | 100 | Có **100 quan sát** |
| `_sum` | 28,4 | Tổng duration của 100 quan sát là **28,4 giây** |

Vì trong ví dụ mọi duration đều không âm, các bucket counts phải **không giảm khi `le` tăng**. Với các quan sát đã được ghi đúng:

\[
B(0{,}1)\le B(0{,}25)\le B(0{,}5)\le B(1)\le B(2)\le B(+\infty)=C.
\]

Ở đây `B(x)` là giá trị cumulative bucket tại ngưỡng `x` và `C` là `_count`. Nhãn `le` là viết tắt của **less than or equal** (≤).

### 2.2. Sơ đồ luồng đo lường

~~~mermaid
flowchart LR
    REQ["Request hoàn thành: duration 0.34 s"] --> OBS["Histogram.observe(0.34)"]
    OBS --> B05["bucket le=0.5: +1"]
    OBS --> B1["bucket le=1.0: +1"]
    OBS --> B2["bucket le=2.0: +1"]
    OBS --> BINF["bucket le=+Inf: +1"]
    OBS --> COUNT["_count: +1"]
    OBS --> SUM["_sum: +0.34 s"]
    B05 --> P["Prometheus scrape"]
    B1 --> P
    B2 --> P
    BINF --> P
    COUNT --> P
    SUM --> P
    P --> TSDB[("TSDB")]
~~~

Với duration 0,34 giây, bucket 0,1 và 0,25 **không tăng**; tất cả bucket có upper bound **≥ 0,34** đều tăng. Hình trên bỏ bớt các labels để tập trung vào cơ chế.

### 2.3. Một bucket là một series riêng

Prometheus phân biệt:

~~~text
http_request_duration_seconds_bucket{service="checkout",le="0.25"}
http_request_duration_seconds_bucket{service="checkout",le="0.5"}
~~~

vì bộ labels khác nhau ở `le`. Trong classic histogram, một tổ hợp labels thông thường của metric có **một series cho mỗi giá trị `le`**, cộng thêm `_sum` và `_count`. Đây là nguồn tăng số series khi bật histogram trên nhiều route, status hoặc instance.

## 3. Bucket tích lũy khác bucket rời rạc

### 3.1. Chuyển counts tích lũy thành các khoảng không chồng lấp

Từ dữ liệu `_bucket` ở phần 2:

| Khoảng duration | Công thức | Số quan sát trong khoảng |
| --- | --- | ---: |
| `≤ 0,1s` | `B(0.1)` | 20 |
| `(0,1s, 0,25s]` | `B(0.25) - B(0.1)` | 55 − 20 = 35 |
| `(0,25s, 0,5s]` | `B(0.5) - B(0.25)` | 85 − 55 = 30 |
| `(0,5s, 1s]` | `B(1) - B(0.5)` | 97 − 85 = 12 |
| `(1s, 2s]` | `B(2) - B(1)` | 100 − 97 = 3 |
| `> 2s` | `B(+Inf) - B(2)` | 100 − 100 = 0 |
| **Tổng các khoảng** | | **100** |

Đây mới là các **khoảng không chồng lấp** để trình bày dưới dạng bar chart thông thường. Không cộng các cumulative buckets:

\[
20+55+85+97+100+100=457.
\]

`457` ở đây là **tổng nhiều lần đếm chồng lấp**, hoàn toàn không phải 457 requests.

### 3.2. Truy vấn số quan sát giữa hai ngưỡng

Khi quan tâm số requests với `0,25s < latency ≤ 0,5s` trong **5 phút gần đây**:

~~~promql
sum by (service) (
  increase(
    http_request_duration_seconds_bucket{
      le="0.5",job="api"
    }[5m]
  )
)
-
sum by (service) (
  increase(
    http_request_duration_seconds_bucket{
      le="0.25",job="api"
    }[5m]
  )
)
~~~

Biểu thức lấy **số quan sát tăng trong từng bucket** rồi trừ. `increase()` có thể ngoại suy đến biên cửa sổ và trả số không nguyên; đây là hành vi bình thường khi tính Counter từ các samples scrape.

Tương tự, tốc độ requests/giây trong khoảng ấy:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.5"}[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.25"}[5m])
)
~~~

**Điều kiện:** cả hai bucket bounds phải hiện hữu trên tất cả các instances được gộp; hai vế phải giữ cùng bộ labels sau aggregation, cùng cửa sổ `[5m]` và cùng quần thể observations.

### 3.3. Cách đọc bucket từ SLI đến mô hình phân phối

| Câu hỏi | Dữ liệu cần |
| --- | --- |
| Bao nhiêu requests hoàn thành ≤500 ms? | Cumulative `_bucket{le="0.5"}` |
| Bao nhiêu requests mất 250–500 ms? | Hiệu giữa bucket 0.5 và bucket 0.25 |
| Tổng requests? | `_count`, hoặc bucket `+Inf` |
| Tổng thời gian phục vụ? | `_sum` |
| Độ trễ trung bình? | `_sum / _count` trên cùng khoảng quan sát |
| p95 latency? | Toàn bộ các bucket series + hàm `histogram_quantile()` |

**Bucket counts không mô tả vị trí chính xác của từng quan sát bên trong khoảng.** Nếu 30 requests nằm trong `(0.25,0.5]`, không thể biết request nào là 0,26 s hay 0,49 s chỉ từ classic histogram.

## 4. `_count` và `le="+Inf"`: hai cách đếm toàn bộ quan sát

Ở một histogram cổ điển hợp lệ, giá trị cumulative `_bucket{le="+Inf"}` thường tương ứng với `_count` của **cùng bộ labels và cùng thời điểm**. Ý nghĩa:

\[
B(+\infty)=C.
\]

Một số điều cần chú ý:

- `_count` là Counter tổng số quan sát; **không phải** số series, số bucket hay số lần Prometheus scrape.
- `_bucket{le="+Inf"}` cũng là Counter cumulative theo observations; nó **không phải giá trị duration lớn nhất**.
- Mỗi lần quan sát chỉ làm tăng `_count` **một đơn vị**, dù quan sát đó làm tăng nhiều cumulative buckets.
- Khi ứng dụng restart, các Counters có thể reset về 0; Prometheus phải dùng `rate()/increase()` để xử lý reset trong một cửa sổ.
- Nếu metric chưa từng được khởi tạo hoặc series bị relabel/drop, có thể không có `_count` dù ứng dụng vẫn UP.

### 4.1. PromQL đọc tổng quan sát và tốc độ

~~~promql
# Giá trị Counter tích lũy tại thời điểm hiện tại.
http_request_duration_seconds_count{job="api"}

# Số request/giây theo service, với Counter reset handling.
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)

# Ước lượng số quan sát phát sinh trong 1 giờ.
sum by (service) (
  increase(http_request_duration_seconds_count{job="api"}[1h])
)

# Kiểm tra tốc độ của bucket +Inf.
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="api",le="+Inf"
  }[5m])
)
~~~

Trong điều kiện histogram được công bố đầy đủ và cùng bộ labels, tốc độ của `+Inf` bucket **gần** tốc độ `_count`. Khi kiểm thử, so sánh hai query riêng thay vì mặc định output luôn giống nhau đến mọi chữ số — scrape timing, series availability hoặc sai cấu hình có thể tạo chênh lệch quan sát.

### 4.2. Không nhầm count() với _count

~~~promql
# Đếm số time series _count có mặt ở instant query.
count(http_request_duration_seconds_count{job="api"})

# Đọc tổng số observations trong các Counter _count.
sum(http_request_duration_seconds_count{job="api"})
~~~

Giả sử có 3 instances và mỗi instance đã xử lý 10.000 requests:

~~~text
count(_count) = 3 time series
sum(_count)   = 30.000 observations tích lũy (chưa xử lý reset)
~~~

Để hỏi “30.000 requests trong 5 phút vừa rồi?”, phải dùng `increase(_count[5m])` theo từng instance rồi `sum()`. **Không trừ hai giá trị `sum(_count)` lấy từ hai thời điểm rồi mặc định đó là số requests**: reset và target churn có thể làm sai.

## 5. `_sum`: tổng giá trị quan sát, không phải trung bình

Với histogram latency có:

~~~text
http_request_duration_seconds_count{service="checkout"} 100
http_request_duration_seconds_sum{service="checkout"} 28.4
~~~

Ta có:

\[
\bar{x}=\frac{\sum_{i=1}^{100}x_i}{100}
=\frac{28{,}4}{100}
=0{,}284\text{ giây}=284\text{ ms}.
\]

**`_sum` là tổng duration trong đơn vị giây**, không phải p50, p95 hoặc tổng số requests. Nếu đo response bytes, `_sum` có đơn vị byte; nếu đo thời gian, `_sum` có đơn vị giây.

### 5.1. Trung bình trong một cửa sổ với PromQL

Đối với observations **không âm** như HTTP duration:

~~~promql
# Độ trễ trung bình toàn service trong 5 phút (seconds/request).
sum by (service) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Vì `_sum` và `_count` đều tích lũy trong tiến trình, `rate()` xử lý reset của **từng Counter series** trước khi các replicas được cộng. Sau đó chia **tổng duration/giây** cho **tổng observations/giây** để có seconds/request.

### 5.2. Không trung bình độ trễ trung bình từng instance

Giả sử:

| Instance | Requests | Tổng duration | Mean riêng |
| --- | ---: | ---: | ---: |
| `api-a` | 10 | 8s | 0,8s |
| `api-b` | 1.000 | 200s | 0,2s |

Trung bình hai mean riêng bằng `(0.8+0.2)/2 = 0.5s`, nhưng **trung bình tất cả requests** là:

\[
\frac{8+200}{10+1000}
=\frac{208}{1010}
\approx0{,}206\text{ giây}.
\]

Muốn mean ở cấp service, phải **tổng các `_sum` và tổng các `_count` rồi mới chia**, không `avg(mean_per_instance)` khi traffic lệch nhau. Đó là nguyên tắc tổng tử số/tổng mẫu số trong aggregation.

### 5.3. Lưu ý với quan sát âm

Bucket counters và `_count` luôn tăng cho mỗi observation. Nhưng nếu histogram ghi nhận **giá trị âm** (ví dụ nhiệt độ chênh lệch, độ lệch clock), `_sum` có thể **giảm** khi thêm một quan sát âm. Trong trường hợp ấy `_sum` không còn có ngữ nghĩa Counter đơn điệu, nên **không dùng `rate(_sum[W])` như đối với HTTP latency**; reset detection có thể diễn giải sai biến động âm.

Đối với các số đo có thể âm, hãy thiết kế instrumentation/phân loại positive-negative hoặc dùng phép đo phù hợp, cân nhắc resets và hàm truy vấn theo ngữ nghĩa thực tế. Ví dụ trong bài sử dụng **duration không âm**, nên công thức mean theo `rate(_sum)/rate(_count)` là phù hợp.

## 6. Đọc phân vị với histogram_quantile()

### 6.1. p50, p95, p99 là gì?

`p95` (95th percentile) là một giá trị sao cho xấp xỉ 95% quan sát có giá trị **không lớn hơn** nó. Một histogram chỉ biết số quan sát tích lũy ở các bucket bounds; nó không chứa từng observation riêng, nên Prometheus phải **ước lượng quantile**.

Đối với classic histogram, công thức PromQL:

~~~promql
# p95 latency cho từng service.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

**Thứ tự có ý nghĩa:**

1. `rate(_bucket[5m])` trên mỗi Counter bucket/instance.
2. `sum by (service, le)` cộng các bucket rates ở **cùng upper bound** trên mọi replicas.
3. `histogram_quantile(0.95, ...)` nội suy trên các cumulative bucket rates để ước lượng p95.

**Giữ `le` trong aggregation trước khi gọi `histogram_quantile()`.** Nếu `sum by (service)` bỏ `le` từ sớm, hàm không còn đủ thông tin về boundaries để dựng phân phối.

### 6.2. Tính thử p95 bằng tay với bảng số liệu

Nhắc lại histogram:

| Ngưỡng | Cumulative count |
| --- | ---: |
| ≤0,1s | 20 |
| ≤0,25s | 55 |
| ≤0,5s | 85 |
| ≤1s | 97 |
| ≤2s | 100 |
| ≤+Inf | 100 |

Vị trí p95 xấp xỉ quan sát thứ 95 trong 100 quan sát. Vì:

\[
B(0{,}5)=85 < 95 \le B(1)=97,
\]

p95 nằm trong khoảng **(0,5s, 1s]**. Classic histogram nội suy tuyến tính trong bucket:

\[
\widehat{p95}
=0{,}5
 + \frac{95-85}{97-85}\times(1-0{,}5)
\approx0{,}917\text{ giây}.
\]

Điều này **không chứng minh p95 thực sự là 0,917s**. Nếu tất cả 12 observations ở bucket cuối này gần 0,51s, p95 thật có thể khác đáng kể. Hàm giả định phân bố đều bên trong bucket để ước lượng.

### 6.3. p50 từ cùng bucket table

Vị trí p50 thuộc bucket `(0.1,0.25]`, vì `20 < 50 ≤ 55`:

\[
\widehat{p50}
=0{,}1
 + \frac{50-20}{55-20}\times(0{,}25-0{,}1)
\approx0{,}229\text{ giây}.
\]

Từ bảng minh họa có:

| Đại lượng | Kết quả minh họa |
| --- | ---: |
| Mean | 0,284s |
| p50 ước lượng | 0,229s |
| p95 ước lượng | 0,917s |
| Phần quan sát ≤0,5s | 85% |

Mean, median và p95 **không phải ba tên gọi cho cùng một giá trị**. Độ trễ trung bình thấp có thể cùng tồn tại với đuôi p95 cao.

### 6.4. Bucket +Inf và các trường hợp đặc biệt

Đối với classic histogram:

- Nhóm cần **bucket `le="+Inf"`** để xác định tổng quan sát và tính quantile hợp lệ.
- Nếu không có bucket phù hợp, không đủ cấu trúc hoặc không có observations, `histogram_quantile()` có thể trả `NaN` hoặc vector rỗng tùy tình huống.
- Nếu quantile thuộc bucket cao nhất `+Inf`, hàm dùng **upper bound hữu hạn của bucket ngay trước đó** làm kết quả ước lượng trong trường hợp quy tắc classic histogram yêu cầu.
- Quantile trong **bucket thấp nhất** cũng cần giả định về cận dưới; với độ trễ dương, Prometheus giả định cận dưới bằng 0 nếu upper bound đầu tiên dương.
- Dữ liệu bucket không đơn điệu có thể được Prometheus hiệu chỉnh trong một số trường hợp và phát thông báo `infos`/annotations; hãy kiểm tra nguồn dữ liệu, không mặc định quan sát này là vô hại.

Không đặt bucket boundaries quá thưa nếu cần một p95 chính xác gần SLO. Ngược lại, không đặt hàng trăm bucket mà không đo chi phí TSDB.

### 6.5. Tại sao không trung bình các p95 theo instance?

~~~promql
# KHÔNG phải p95 của toàn bộ requests nếu traffic giữa instances khác nhau.
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
~~~

Quantile **không có tính chất cộng tuyến tính**. Trung bình các p95 từng replica không cho p95 của phân phối hợp nhất — kể cả khi lấy trọng số theo requests, kết quả đó vẫn thường sai.

Truy vấn đúng cho p95 của toàn service là **hợp nhất buckets trước rồi tính quantile**:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

## 7. SLI: tỷ lệ request nằm dưới một ngưỡng

### 7.1. Phần trăm request ≤500ms

Nếu mục tiêu là “ít nhất 95% requests hoàn thành trong tối đa 0,5 giây”, classic histogram có bucket `le="0.5"`:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="api",le="0.5"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Kết quả là **fraction 0–1**. Với bảng ví dụ: `85/100=0.85`, tức **85%**. Như vậy dịch vụ **chưa đạt** SLO 95% requests ≤500ms.

Tương đương có thể dùng `le="+Inf"` ở mẫu số khi histogram phù hợp:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

Sự khác biệt giữa hai phiên bản chủ yếu là dùng `_count` hay bucket `+Inf` làm tổng. Cần đảm bảo cả hai vế lấy **cùng job, cùng môi trường, cùng service và cùng window**. Không gộp vô ý staging vào production.

### 7.2. Tỷ lệ request chậm hơn 500ms

~~~promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
~~~

Với bảng ví dụ: `1−0.85=0.15`, tức 15% requests mất **hơn 500ms**. Đây là phép tính dựa trên Counter buckets, **không phải phép lấy p95**. Hai cách đánh giá SLO có thể liên quan nhưng không đồng nhất trong chi tiết sai số.

### 7.3. Khi ngưỡng SLO không trùng bucket boundary

Nếu SLO là **300ms**, nhưng exporter chỉ có buckets `le="0.25"` và `le="0.5"`:

- Bucket 0.25 cho biết tỷ lệ requests **≤250ms**.
- Bucket 0.5 cho biết tỷ lệ requests **≤500ms**.
- Không thể biết chính xác tỷ lệ **≤300ms** từ hai counts đó.

Không đổi selector thành `le="0.3"` rồi coi vector rỗng là 0%, và cũng không tự nội suy phần trăm quan sát như một số chính xác. Hãy **thiết kế bucket bound ở 0,3s** trước khi đo nếu SLO yêu cầu kiểm chứng ngưỡng 300ms.

### 7.4. Tính burn rate cho latency-based SLO

Giả sử SLO cho phép tối đa **5%** requests trên 500ms. Bad-request ratio là:

\[
R_\text{bad}=1-\frac{\text{rate(bucket}_{\le0.5s}\text{)}}{\text{rate(count)}}.
\]

Burn rate so với error budget `0.05`:

\[
\text{burn rate}=\frac{R_\text{bad}}{0{,}05}.
\]

Nếu 15% requests chậm thì burn rate = **3**. Alert production cần cửa sổ, lưu lượng tối thiểu, dữ liệu hiện diện và định nghĩa good/bad/valid requests rõ ràng; không chỉ nhìn một giá trị burn rate từ cửa sổ rất nhỏ.

## 8. Gộp histogram nhiều instances, routes và environments

### 8.1. Tổng các bucket cùng le trước khi tính phân vị

Mỗi instance công bố bộ buckets riêng. Để tính p95 latency toàn service:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="api",
      environment="prod"
    }[5m])
  )
)
~~~

Trong quá trình `sum by(service,le)`, Prometheus cộng tốc độ bucket có **cùng `le`** của nhiều instances. Việc này hợp lệ khi mọi nguồn đo **cùng loại observation, cùng đơn vị và cùng bucket boundaries**.

Tính p95 theo route template:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{
      job="api",
      environment="prod"
    }[5m])
  )
)
~~~

Nhớ rằng giữ thêm `route` sẽ tạo nhiều series kết quả hơn. `route` nên là **route template** có tập giá trị hữu hạn, không phải raw URL chứa user/order IDs.

### 8.2. Bộ labels trong hai vế của một tỷ lệ phải khớp

Ví dụ sai:

~~~promql
# Vế tử giữ instance, vế mẫu không giữ instance.
sum by (service, instance) (
  rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Arithmetic giữa vectors match theo bộ labels. Hai vế thường **không khớp** nên có thể trả vector rỗng, không phải tỷ lệ 0. Nếu muốn tỷ lệ theo service, giữ `by(service)` ở cả hai vế. Nếu muốn theo instance, giữ `by(service,instance)` ở cả hai vế.

### 8.3. Không trộn histogram boundaries khác nhau một cách vô thức

Giả sử replica A có buckets:

~~~text
0.1, 0.25, 0.5, 1, +Inf
~~~

Replica B chỉ có:

~~~text
0.2, 0.5, 1, +Inf
~~~

Khi thực hiện `sum by(service,le)`, bucket `le="0.1"` chỉ có A đóng góp, `le="0.2"` chỉ có B đóng góp, nhưng các bucket `0.5`/`1` có cả A và B. Bộ counts tổng **không còn là một histogram thống nhất trên cùng quần thể** ở mọi ngưỡng, và p95 có thể sai hoặc cần sửa monotonicity.

**Điều kiện trước khi aggregate:** chuẩn hóa bucket configuration giữa instances của một metric/service. Nếu không thể, phải lựa chọn một tập boundaries thống nhất hoặc điều chỉnh instrumentation/reprocessing có kiểm soát; đừng coi `histogram_quantile()` sẽ tự khắc phục mọi bất tương thích.

### 8.4. Đừng gộp những quần thể không cùng ý nghĩa

Một histogram từ HTTP server đo latency end-to-end còn một histogram từ database client đo thời gian SQL query **không cùng đơn vị quan sát**. Dù cả hai có hậu tố `_bucket` và đơn vị giây, không được cộng để tính “p95 tổng” một cách cơ học.

Tương tự, histogram của ingress và application có thể đo **cùng request ở hai vị trí**, làm số quan sát bị đếm hai lần. Chọn một source-of-truth cho SLI hoặc xây chỉ số rõ ý nghĩa của từng tầng.

## 9. Counter semantics: rate(), increase() và thời gian

### 9.1. Bucket và count là Counters

Classic `_bucket` và `_count` tăng theo quan sát. Khi application restart, chúng có thể reset. Do đó, để tính rate trên nhiều replicas:

~~~promql
# ĐÚNG: rate từng bucket Counter series rồi mới sum.
sum by (service, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
~~~

Không tính `rate()` trên một tổng thô các buckets/instances nếu điều đó khiến reset bị trộn:

~~~promql
# KHÔNG KHUYẾN NGHỊ: gom Counter trước khi xử lý reset.
rate(
  (sum by (service, le) (
    http_request_duration_seconds_bucket
  ))[5m:]
)
~~~

Khi một instance reset và instance khác vẫn tăng, aggregate Counter thô có thể che reset, dẫn đến tốc độ sai. Hãy giữ thứ tự **rate → sum**.

### 9.2. rate, increase và dữ liệu tích lũy

| Biểu thức | Ý nghĩa | Đơn vị |
| --- | --- | --- |
| `metric_bucket{le="0.5"}` | Cumulative observations tại thời điểm query, có thể reset | observations (tích lũy từ lần restart) |
| `rate(metric_bucket{le="0.5"}[5m])` | Tốc độ observations ≤500ms | observations/giây |
| `increase(metric_bucket{le="0.5"}[5m])` | Ước lượng số observations ≤500ms trong 5 phút | observations |
| `rate(metric_sum[5m])` | Tốc độ tăng tổng durations | giây duration/giây thời gian |
| `rate(metric_count[5m])` | Tốc độ requests | requests/giây |
| `rate(metric_sum[5m])/rate(metric_count[5m])` | Mean duration | giây/request |

`increase()` được ngoại suy dựa trên samples trong cửa sổ; kết quả có thể là **số thập phân**, dù tổng events thực tế là số nguyên. Đây không nhất thiết là lỗi exporter.

### 9.3. Vì sao cửa sổ quá ngắn gây rỗng?

Nếu Prometheus scrape mỗi `15s`:

~~~promql
# Thường chỉ có 1 sample trong cửa sổ 15s: rate rỗng.
rate(http_request_duration_seconds_bucket[15s])

# Có nhiều samples hơn, thích hợp làm điểm bắt đầu.
rate(http_request_duration_seconds_bucket[1m])

# Mượt hơn, xem xu hướng 5 phút.
rate(http_request_duration_seconds_bucket[5m])
~~~

Range selector `[W]` lấy samples trong khoảng `(t-W,t]`. `rate()` cần tối thiểu hai samples phù hợp; scrape jitter và missed scrapes làm cửa sổ ngắn dễ không đủ dữ liệu. Quy tắc bắt đầu thực tế là khoảng **4× scrape interval**, rồi điều chỉnh theo traffic, SLO và yêu cầu phản ứng.

### 9.4. Đừng nhầm Graph step với range window

Trong Grafana:

- **Scrape interval:** tần suất source samples được lưu.
- **`[5m]`:** lịch sử hàm `rate()` nhìn lại tại mỗi thời điểm đánh giá.
- **Query range step:** khoảng giữa các điểm **kết quả** trên đồ thị.
- **`$__rate_interval`:** biến Grafana chọn cửa sổ rate theo độ phân giải và scrape interval mà Grafana được cấu hình.

Trong panel Grafana có thể dùng:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

**Biến `$__rate_interval` chỉ được Grafana thay thế.** Trong Prometheus UI và recording/alerting rules, dùng cửa sổ cụ thể như `[5m]`, không để nguyên biến đó.

## 10. Lab Docker Compose: tự tạo classic histogram và quan sát buckets

Lab dùng hai synthetic metric exporters, một sinh observations nhanh và một sinh observations chậm. Chúng công bố **histogram từ số liệu tổng hợp nhân tạo**, không đo HTTP business requests thật. Prometheus scrape hai exporters qua Docker Compose network và hiển thị histogram results.

Người học có thể tạo các file dưới đây **trong thư mục lab riêng**. Không cần thêm bất kỳ file nào vào cây module bài học.

### 10.1. File app.py

~~~python
import os
import time
from prometheus_client import Histogram, start_http_server

profile = os.environ.get("PROFILE", "fast")

if profile == "fast":
    # 20 observations/giây, nhiều latency thấp.
    durations = [0.05] * 12 + [0.15] * 6 + [0.35] * 2
elif profile == "slow":
    # 2 observations/giây, latency cao hơn.
    durations = [0.40, 1.40]
else:
    raise ValueError("PROFILE must be fast or slow")

request_duration = Histogram(
    "demo_request_duration_seconds",
    "Synthetic duration observations in seconds.",
    ["route"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.0),
)

route_metric = request_duration.labels(route="/checkout")
start_http_server(8000, addr="0.0.0.0")

while True:
    for value in durations:
        route_metric.observe(value)
    time.sleep(1)
~~~

Ở đây Python client công bố các series:

~~~text
demo_request_duration_seconds_bucket{route="/checkout",le="0.1"}
demo_request_duration_seconds_bucket{route="/checkout",le="0.25"}
demo_request_duration_seconds_bucket{route="/checkout",le="0.5"}
demo_request_duration_seconds_bucket{route="/checkout",le="1.0"}
demo_request_duration_seconds_bucket{route="/checkout",le="2.0"}
demo_request_duration_seconds_bucket{route="/checkout",le="+Inf"}
demo_request_duration_seconds_count{route="/checkout"}
demo_request_duration_seconds_sum{route="/checkout"}
~~~

Hàm `observe` thực sự tăng các Counter components của histogram. `start_http_server` chỉ công bố endpoint `/metrics`, còn observations do vòng lặp Python sinh ra. Dữ liệu được cố định để dễ so sánh phân phối sau vài chu kỳ scrape.

### 10.2. File prometheus.yml

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: classic-histogram-demo
    static_configs:
      - targets: ["fast-app:8000", "slow-app:8000"]
        labels:
          service: checkout
          environment: lab
~~~

Nhãn `instance` phân biệt hai exporters. `service="checkout"` giúp chúng được aggregate thành một service trong các query.

### 10.3. File compose.yaml

~~~yaml
services:
  fast-app:
    image: python:3.12-slim
    environment:
      PROFILE: fast
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  slow-app:
    image: python:3.12-slim
    environment:
      PROFILE: slow
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - fast-app
      - slow-app

volumes:
  prometheus-data:
~~~

Exporter ports không được publish trên host. Chỉ Prometheus UI/API được bind ở `127.0.0.1` để thực hành local. Lab cần network để tải images và thư viện lần đầu; production nên pin image digests/dependencies và dùng policy mạng, TLS/auth, security contexts phù hợp.

### 10.4. Chạy lab và kiểm tra scrape

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 fast-app
docker compose logs --tail=30 slow-app

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Mở:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Hai targets `fast-app:8000` và `slow-app:8000` cần hiện UP. Lần khởi động đầu, các exporters có thể chưa sẵn sàng do tải `prometheus-client`; hãy xem logs và kiểm tra lại targets sau các chu kỳ scrape.

### 10.5. Bước A — Quan sát raw bucket values

~~~promql
demo_request_duration_seconds_bucket{job="classic-histogram-demo"}

demo_request_duration_seconds_count{job="classic-histogram-demo"}

demo_request_duration_seconds_sum{job="classic-histogram-demo"}
~~~

Trong Prometheus **Table**, so sánh `le` và value của từng instance. Khi quan sát một instance ổn định, bucket counts phải không giảm theo thứ tự upper bound và `le="+Inf"` tương ứng `_count`.

Đừng lấy tổng tất cả bucket counts để tính tổng requests: chúng là cumulative buckets.

### 10.6. Bước B — Rate từ từng bucket

~~~promql
rate(demo_request_duration_seconds_bucket{
  job="classic-histogram-demo"
}[1m])

sum by (service, le) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo"
  }[1m])
)
~~~

Query thứ nhất giữ `instance,route,le`; query thứ hai cộng hai instances thành một service. Với chương trình synthetic:

~~~text
fast-app: khoảng 20 observations/s
slow-app: khoảng 2 observations/s
toàn service: khoảng 22 observations/s
~~~

Các tốc độ thực tế có thể dao động vì nhịp vòng lặp Python, scrape timing, thời gian startup và ngoại suy của `rate()`.

### 10.7. Bước C — Bucket phần trăm dưới 500ms

~~~promql
sum by (service) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo",le="0.5"
  }[1m])
)
/
sum by (service) (
  rate(demo_request_duration_seconds_count{
    job="classic-histogram-demo"
  }[1m])
)
~~~

Từ profile synthetic:

~~~text
fast-app: 20/20 observations ≤0.5s
slow-app:  1/2 observations ≤0.5s
toàn service: (20 + 1) / (20 + 2) = 21/22 ≈ 0.9545 = 95.45%
~~~

Đây là **tỷ lệ theo observations** trên toàn service, khác trung bình hai tỷ lệ instances:

~~~text
average((20/20), (1/2)) = (100% + 50%)/2 = 75%
~~~

Lab cho thấy histogram bucket ratios cũng tuân theo nguyên tắc **tổng tử số / tổng mẫu số**, không phải trung bình các tỷ lệ riêng nếu muốn SLI toàn service.

### 10.8. Bước D — Tính mean latency

~~~promql
sum by (service) (
  rate(demo_request_duration_seconds_sum{
    job="classic-histogram-demo"
  }[1m])
)
/
sum by (service) (
  rate(demo_request_duration_seconds_count{
    job="classic-histogram-demo"
  }[1m])
)
~~~

Tính tay số liệu synthetic cho mỗi tick:

~~~text
fast-app:
  12×0.05 + 6×0.15 + 2×0.35 = 2.20 seconds
  count = 20
  mean = 2.20/20 = 0.11 s

slow-app:
  0.40 + 1.40 = 1.80 seconds
  count = 2
  mean = 1.80/2 = 0.90 s

total:
  (2.20 + 1.80) / (20 + 2) = 4.00/22 ≈ 0.1818 s
~~~

Nếu lấy trung bình mean từng instance, kết quả là `(0.11+0.90)/2=0.505s`, **không phải trung bình theo requests của service**. `_sum` có tác dụng ở đây vì giữ lại thông tin tổng durations và cho phép trọng số chính xác khi gộp.

### 10.9. Bước E — Tính p50/p95 trên service

~~~promql
histogram_quantile(
  0.50,
  sum by (service, le) (
    rate(demo_request_duration_seconds_bucket{
      job="classic-histogram-demo"
    }[1m])
  )
)

histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_request_duration_seconds_bucket{
      job="classic-histogram-demo"
    }[1m])
  )
)
~~~

So sánh p95 khi cộng bucket rates trước với việc tính p95 riêng từng instance. **Đừng kỳ vọng trung bình hai p95 riêng bằng p95 service.** Cũng đừng đòi p95 được nội suy đúng bằng một trong các duration synthetic: classic histogram chỉ biết bucket boundaries chứ không giữ từng giá trị observation.

### 10.10. Bước F — Tính số quan sát nằm trong một khoảng

~~~promql
# Số observations/giây nằm trong (0.25s, 0.5s].
sum by (service) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo",le="0.5"
  }[1m])
)
-
sum by (service) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo",le="0.25"
  }[1m])
)
~~~

Với profile synthetic, mỗi tick có 2 observations `0.35s` từ fast-app và 1 observation `0.40s` từ slow-app, nên xấp xỉ **3 observations/giây** nằm trong khoảng `(0.25,0.5]`.

### 10.11. Bước G — Kiểm tra dữ liệu qua API

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=demo_request_duration_seconds_bucket{job="classic-histogram-demo"}'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(demo_request_duration_seconds_count[1m]))'
~~~

HTTP API trả `data.resultType="vector"` và các phần tử với labels như `service`, `instance`, `le` tùy biểu thức. Nếu kết quả rỗng, xác minh target UP, raw series, đúng label `le` và đã có đủ samples cho `rate()`.

### 10.12. Kết thúc lab

~~~bash
docker compose down
~~~

`docker compose down` không mặc định xóa named volume `prometheus-data`, vì vậy lần sau vẫn có thể thấy lịch sử trong TSDB. Không sử dụng tùy chọn xóa volume trên môi trường cần giữ dữ liệu.

## 11. Recording và alerting rules cho classic histogram

### 11.1. Recording rule: requests/s, dưới ngưỡng và p95

~~~yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: service:http_duration_observations:rate5m
        expr: |
          sum by (service) (
            rate(http_request_duration_seconds_count[5m])
          )

      - record: service:http_duration_le_500ms:rate5m
        expr: |
          sum by (service) (
            rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
          )

      - record: service:http_duration:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_request_duration_seconds_bucket[5m])
            )
          )
~~~

Các recording rules tạo series mới ở mỗi lần evaluation. Cửa sổ `[5m]` là khoảng samples được đọc, còn `interval:30s` là nhịp ghi kết quả; chúng không thay đổi scrape interval.

Để tính SLI ratio từ hai recording series:

~~~promql
service:http_duration_le_500ms:rate5m
/
service:http_duration_observations:rate5m
~~~

Không chỉ lưu mỗi p95: có thêm numerator/denominator giúp giải thích liệu cảnh báo xuất phát từ traffic tăng, mất data hay tỷ lệ slow requests thật sự cao.

### 11.2. Alert latency SLO vi phạm

~~~yaml
groups:
  - name: latency-alerts
    rules:
      - alert: CheckoutLatencySLOBreached
        expr: |
          (
            (
              sum by (service) (
                rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
              )
              /
              sum by (service) (
                rate(http_request_duration_seconds_count[5m])
              )
            ) < 0.95
          )
          and on (service)
          (
            sum by (service) (
              rate(http_request_duration_seconds_count[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ requests dưới 500ms của {{ $labels.service }} thấp hơn 95%"
          description: "Xem bucket le=0.5, count, throughput và p95."
~~~

Ngưỡng 95% và traffic lớn hơn 1 observation/s chỉ là **ví dụ thực hành**. Trong production cần dùng SLO đã thỏa thuận, tách môi trường/regions và điều chỉnh `for` theo mục tiêu phát hiện.

### 11.3. Nếu metric biến mất, alert ratio có thể im lặng

Khi numerator hoặc denominator không có series, phép chia instant vectors có thể trả **vector rỗng**. Alert ở trên có thể không firing, dù source metrics đã hỏng. Nên bổ sung:

~~~yaml
groups:
  - name: scrape-presence
    rules:
      - alert: ApiScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: ApiJobMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
~~~

`up=0` là target được quản lý nhưng scrape thất bại, còn `absent(up{job="api"})` phát hiện **không còn bất kỳ series `up`** cho job ấy. Nếu một trong năm replicas biến mất, `absent` trên toàn job vẫn không firing; cần expected target count/inventory nếu đó là yêu cầu. Nếu Prometheus chết hẳn, nó không thể tự chạy rules; cần external monitoring/HA.

## 12. Cardinality: các bucket cũng nhân số series

### 12.1. Một tổ hợp nhãn sinh bao nhiêu series?

Giả sử bạn định nghĩa **5 upper bounds hữu hạn** và client thêm bucket `+Inf`. Histogram có:

~~~text
6 bucket series (_bucket, mỗi le một series)
1 _count series
1 _sum series
-----------------------------------------
8 time series mỗi tổ hợp labels
~~~

Nếu có 10 instances × 20 route templates × 4 HTTP methods × 5 status classes:

\[
10 \times 20 \times 4 \times 5 = 4.000
\quad\text{tổ hợp labels}.
\]

Tổng số series lý thuyết:

\[
4.000 \times 8 = 32.000\ \text{series}.
\]

Với scrape mỗi 15 giây và mọi series có mặt liên tục:

\[
32.000 \times \frac{60}{15}
=128.000\ \text{samples/phút}.
\]

Đây là **ước lượng lý thuyết** cho một histogram metric, chưa tính `_created` nếu client công bố, metadata khác, missing combinations hay nén TSDB. Bật thêm buckets, routes hoặc nhãn động làm số series tăng rất nhanh.

### 12.2. Không gắn metadata động vào histogram labels

Tránh đưa:

- `user_id`, email, session ID, request ID.
- Raw URL chứa ID như `/orders/123456` thay vì template `/orders/{id}`.
- Access token, SQL query text, customer identifier hoặc secret.
- Pod UID/transaction ID không cần cho phân tích lâu dài.
- Exception message với rất nhiều giá trị khác nhau.

Histogram có **nhiều series trên mỗi bộ labels**, nên cardinality cao từ một nhãn động càng tốn kém. Chỉ giữ những chiều cần thiết như `service`, `route` template, `method`, `status_class` và `environment` khi phù hợp.

### 12.3. Chọn bucket boundaries theo mục tiêu

Ví dụ nếu SLO yêu cầu 95% requests ≤300ms, nên có bucket `le="0.3"`. Nếu quan tâm đuôi 1–3 giây, thêm boundaries trong vùng ấy có thể tăng độ chính xác ước lượng p95/p99.

Tránh đặt quá nhiều buckets chỉ để “đẹp hơn”; cân nhắc:

1. Ngưỡng SLO và độ chính xác cần gần ngưỡng.
2. Phân bố latency thường gặp của dịch vụ.
3. Lượng traffic và độ tin cậy thống kê của quantile trong cửa sổ.
4. Chi phí số series, samples, network/remote write và query latency.
5. Khả năng giữ **cùng cấu hình bucket giữa mọi replicas**.

Thêm bucket mới khi rollout tạo series mới, không **tự viết lại lịch sử** trong TSDB. Các queries lịch sử có thể có giai đoạn số bucket khác nhau; cần thận trọng khi tổng hợp qua trước/sau thay đổi.

## 13. Classic histogram, Summary và native histogram khác nhau thế nào?

| Đặc điểm | Classic histogram | Summary với quantiles | Native histogram |
| --- | --- | --- | --- |
| Exposition/TSDB | Nhiều float series `_bucket`, `_sum`, `_count` | `_sum`, `_count` và có thể quantile samples | Native histogram samples chứa phân bố |
| Cách thể hiện boundaries | Label `le` | Thường không dùng `le` cho quantiles | Bucket layout bên trong sample |
| Có thể gộp phân phối nhiều replicas? | **Có**, cộng cùng bucket boundaries trước quantile | Không gộp quantiles trực tiếp thành quantile toàn hệ thống | **Có**, khi schema/layout tương thích |
| p95 ở Prometheus | `histogram_quantile` trên bucket rates | Quantile được tính ở client, không nên avg/sum để thành global p95 | `histogram_quantile` trên histogram rates |
| Mean | Tổng `_sum` / tổng `_count` theo rates | `_sum/_count` theo rates nếu có | `histogram_avg(rate(...))` hoặc `histogram_sum/histogram_count` |
| Cardinality | Tăng theo số `le` buckets × labels | Tăng theo quantile labels và tổng/count | Có thể ít time series hơn nhưng histogram sample phức tạp hơn |

Các biểu thức trong bài cho `_bucket`/`le` là cho **classic histograms**. Không cố truy vấn native histogram bằng cách thêm `le` giả, cũng không lấy mean của các quantiles Summary để tính p95 toàn service.

### 13.1. Classic và native có thể cùng được xuất

Trong giai đoạn chuyển đổi instrumentation, có thể tồn tại cả classic `_bucket` và native histogram metric gốc. Đừng cộng classic `_count` với `histogram_count(native)` một cách mù quáng nếu chúng cùng đếm một request — nguy cơ **double count**.

Native histograms còn có semantics về loại sample histogram, tương thích schemas và các chú giải khi trộn float/native samples; đây là chủ đề kế tiếp ở mức nâng cao, không nên lẫn với các classic float bucket series của bài này.

## 14. Troubleshooting: khi biểu đồ p95, bucket hoặc count bất thường

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| `_bucket` không có | Chưa bật histogram instrumentation, sai metric name, bị relabel | `/metrics`, `/targets`, client/SDK config |
| Chỉ có `_count`/`_sum` | Timer không bật bucket output hoặc Summary thay vì histogram | Kiểm tra metric type và distribution settings |
| Bucket selector `le="0.3"` rỗng | Exporter không định nghĩa bound 0.3 | Query `_bucket` không lọc `le` để xem boundaries |
| Bucket counts giảm từ ngưỡng nhỏ sang lớn | Collector bất nhất, query gộp sai boundaries, source bug | So từng `instance`/`le`, kiểm tra labels và scrape |
| `_bucket{le="+Inf"}` khác `_count` | Sai nhãn, khác nhóm/nguồn, metric scrape không đồng bộ | So cùng label set, time window, metric name |
| `histogram_quantile` rỗng | Thiếu series, quên `le`, data stale hoặc window thiếu samples | Raw buckets, `rate`, labels, `up` |
| `histogram_quantile` trả NaN | Không có observations, thiếu `+Inf` hoặc bucket structure không hợp lệ | Kiểm tra `_count`, buckets, annotations |
| P95 quá cao hoặc không ổn định | Buckets quá thưa hoặc traffic quá ít | So mean/count/buckets, chọn window và bounds |
| P95 toàn service khác p95 từng instance | Do phép hợp nhất phân phối, không phải lỗi tự động | Kiểm tra `sum by(service,le)` |
| Global p95 bất thường sau rollout | Một số replicas đổi bucket layout | So danh sách `le` theo `instance`, release configs |
| Mean khác p95 | Đây là hai thống kê khác nhau | Dùng `_sum/_count` cho mean, bucket quantile cho p95 |
| Rate rỗng nhưng raw count có | W quá ngắn, chưa đủ hai samples | `count_over_time`, scrape interval, timestamps |
| Counter rate có spike sau restart | Aggregate trước `rate()`, scrape gaps | Đổi thành `sum(rate(...))`, kiểm tra resets |
| Query bucket interval trả âm | Nguồn không đồng nhất, thiếu bucket hay time series | So labels, cùng window, monotonicity và resets |
| Grafana “No data” nhưng metrics endpoint có dòng | Data source URL, scrape path, permissions, filters, query step | Prometheus Table, `up`, Targets, Grafana Query inspector |
| TSDB head series tăng mạnh | Thêm buckets, routes/status/instance labels | `prometheus_tsdb_head_series`, series cardinality |
| Alert SLO im lặng khi target hỏng | Vector mất hoặc mẫu số rỗng, rule không có phần tử | `up`, inventory, numerator/denominator, rules |

### 14.1. Runbook tám bước

1. **Xác minh source:** ứng dụng có công bố `# TYPE ... histogram` và các series `_bucket/_count/_sum` không?
2. **Kiểm tra scrape:** target `up`, scrape URL/path, lỗi HTTP, discovery/relabeling.
3. **Đọc một instance trước:** raw `_bucket`, `le`, `_count`, `_sum` có logic cumulative không?
4. **Kiểm tra bộ boundaries:** mọi replicas có cùng `le` và cùng đơn vị metric không?
5. **Kiểm tra thời gian:** `[W]` đủ samples cho `rate()` chưa, có Counter reset không?
6. **Kiểm tra aggregation:** `rate` từng series trước `sum by(service,le)`; các selectors có gộp nhầm môi trường/route không?
7. **Kiểm tra công thức:** mean cần `_sum/_count`, SLI threshold cần bucket/count, quantile cần `histogram_quantile`.
8. **Kiểm tra downstream:** recording/alerting rules, Grafana query inspector, bucket schema rollout, cardinality và API annotations.

Điều tra **chặng đầu tiên có dữ liệu khác kỳ vọng**, không sửa bằng `or vector(0)` hoặc tăng `scrape_interval` trước khi biết vì sao.

## 15. Câu hỏi và bài tập tự kiểm tra

1. `le` viết tắt của điều gì? `_bucket{le="0.5"}` đếm những observations nào?
2. Vì sao `B(0.5)` đã chứa observations thuộc `B(0.1)` và `B(0.25)`?
3. Với bảng B(0.1)=20, B(0.25)=55, B(0.5)=85, B(1)=97, B(+Inf)=100, có bao nhiêu observations trong khoảng `(0.25,0.5]`?
4. Vì sao cộng tất cả cumulative buckets không thể cho tổng requests?
5. `_count` khác hàm PromQL `count(metric)` thế nào?
6. Ý nghĩa `_bucket{le="+Inf"}` là gì và vì sao nó thường bằng `_count`?
7. Khi `_sum=28.4s` và `_count=100`, mean latency là bao nhiêu?
8. Tại sao `rate(_sum[5m])/rate(_count[5m])` phù hợp cho duration không âm, nhưng phải cẩn trọng nếu observations âm?
9. Viết truy vấn requests/s từ `_count` theo `service`, với hai replicas có thể restart.
10. Tại sao `sum by(service,le)(rate(_bucket[5m]))` đúng hơn `rate(sum by(service,le)(_bucket))`?
11. Tính p95 ước lượng từ ví dụ khi 85 observations ≤0,5s và 97 observations ≤1s trong tổng 100 observations.
12. Vì sao p95 ước lượng không nhất thiết trùng với một observation thực?
13. Tại sao phải giữ label `le` trước khi gọi `histogram_quantile(0.95, ...)`?
14. Tại sao trung bình các p95 per-instance không phải p95 toàn service?
15. Viết SLI “≥95% requests ≤500ms” bằng `_bucket{le="0.5"}` và `_count`.
16. Với SLO 300ms nhưng chỉ có buckets 250ms và 500ms, có biết chính xác tỷ lệ ≤300ms không?
17. Lab có 20 observations/s từ fast-app, 2 observations/s từ slow-app; trong đó 21 observations/s ≤500ms. Tính ratio toàn service và so với trung bình hai ratios riêng.
18. Vì sao nếu replicas dùng bộ `le` khác nhau thì `sum by(service,le)` có thể cho phân phối sai?
19. Một service có 4.000 tổ hợp labels và 6 bucket series cộng `_sum`, `_count`. Tổng số time series là bao nhiêu?
20. Vì sao `_sum/_count` khác p95 và khác tỷ lệ dưới một ngưỡng?
21. `_bucket` là Counter hay Gauge về ngữ nghĩa? Nếu bị reset thì nên dùng hàm nào?
22. Sự khác nhau căn bản giữa classic histogram, Summary quantiles và native histogram là gì?
23. Trong trường hợp target biến mất khỏi discovery, alert kiểm tra tỷ lệ từ bucket/count có phát hiện chắc chắn không? Cần thêm gì?
24. Vẽ một dashboard gồm ít nhất sáu panels để chẩn đoán latency: throughput, mean, p50, p95, SLI threshold, scrape health, và per-instance breakdown.

**Đáp án định hướng:**

- (1) `less than or equal`, cumulative observations ≤bound. (2) Bucket lớn bao gồm tất cả các bucket nhỏ. (3) `85−55=30`.
- (4) Một observation xuất hiện trong nhiều cumulative buckets. (5) `_count` là số observations; `count()` đếm vector elements/time series.
- (6) Bound +Inf bao gồm tất cả, thường bằng tổng observations. (7) `0.284s=284ms`.
- (8) Với duration không âm sum tăng; quan sát âm làm `_sum` có thể giảm. (9) `sum by(service)(rate(metric_count[5m]))`.
- (10) Rate per-series xử lý resets trước. (11) `0.5 + (95−85)/(97−85)×0.5 ≈ 0.917s`. (12) Nội suy trong bucket, không có từng duration.
- (13) Classic `le` chứa upper-bound dimension. (14) Quantile không tuyến tính; phải gộp distribution trước. (15) `sum(rate(bucket{le="0.5"}))/sum(rate(count))` với labels phù hợp.
- (16) Không, chỉ có hai ngưỡng bao quanh. (17) `21/22≈95.45%`; trung bình `(100%+50%)/2=75%`.
- (18) Mỗi bound có thể chứa số instances khác nhau, làm phân phối tổng không còn nhất quán. (19) `4.000×8=32.000` series.
- (20) Mean từ sum/count, quantile từ buckets, SLI từ bucket/count. (21) Counter, dùng `rate/increase` rồi aggregate.
- (22) Classic là float bucket series; Summary quantiles tính phía client; native histogram là sample chứa phân bố.
- (23) Không; cần `up`, `absent` và expected-target inventory/external monitoring. (24) Giữ ít nhất panels đã nêu cùng labels thống nhất.

## 16. Checklist vận hành và nguồn tham khảo

Trước khi triển khai classic histogram dashboard hoặc SLO alert:

- [ ] Xác minh metric đúng **histogram cổ điển**, gồm `_bucket`, `_count`, `_sum` và bucket `+Inf`.
- [ ] Hiểu `le` là **upper bound tích lũy**, không phải bucket rời.
- [ ] Có bucket bound đúng ngưỡng SLO; không suy đoán threshold không tồn tại.
- [ ] `_sum` có đơn vị và ý nghĩa đúng; không giả định mọi histogram sums đều đơn điệu khi observations có thể âm.
- [ ] Dùng `rate()/increase()` trên Counter series trước khi aggregate, tránh sai do reset.
- [ ] Mean lấy từ tổng duration `_sum` / tổng observations `_count`, không trung bình per-instance means.
- [ ] Quantile dùng `histogram_quantile` sau `sum by(service,le)`; không trung bình p95 per-instance.
- [ ] Tử/mẫu của SLI cùng time window, labels và quần thể quan sát.
- [ ] Không coi mẫu số 0, missing series hay NaN là 0% lỗi.
- [ ] Mọi replicas dùng cùng bucket boundaries nếu hợp nhất phân phối.
- [ ] Grafana và Alertmanager hiển thị đúng units, percent 0–1 và tình trạng dữ liệu.
- [ ] Giữ panel `up`/target inventory vì ratio và quantile có thể mất series khi scrape lỗi.
- [ ] Review số buckets × instances × routes × statuses, cardinality và TSDB performance.
- [ ] Không đưa raw URL, user ID, email, token hoặc secrets vào histogram labels.
- [ ] Kiểm tra metric names và labels thực tế theo đúng client/exporter version khi tích hợp.

Nguồn chính thức để đối chiếu cú pháp và ngữ nghĩa:

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — cumulative buckets, `_sum`, `_count`, SLO và quantiles.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile` và các trường hợp đặc biệt.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, vector matching và aggregation.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter/Gauge/Histogram/Summary.
- [Prometheus — Naming best practices](https://prometheus.io/docs/practices/naming/) — đơn vị, nhãn và thiết kế metric.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/) — so sánh thêm với native histogram.
- [Prometheus Python client](https://github.com/prometheus/client_python) — ví dụ tự instrument histogram và xuất exposition.

**Kết luận:** Classic histogram là bộ Counter time series mô tả phân phối bằng các **bucket counts tích lũy**. Đọc `le` để hiểu ngưỡng, dùng `_count` cho tổng observations, `_sum` cho tổng giá trị, `_bucket` cho SLI/quantiles. Khi tính trên nhiều replicas, hãy dùng **`rate → sum giữ le → histogram_quantile`** cho p95, **`sum(rate(_sum))/sum(rate(_count))`** cho mean và **`sum(rate(bucket_threshold))/sum(rate(_count))`** cho tỷ lệ dưới ngưỡng. Không xem histogram là dữ liệu chính xác từng observation, và không để một dashboard có p95 đẹp che mất target hoặc series quan trọng.
