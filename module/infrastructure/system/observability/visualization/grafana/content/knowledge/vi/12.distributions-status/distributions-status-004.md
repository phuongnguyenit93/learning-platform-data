# Phân biệt dữ liệu quan sát thô với dữ liệu histogram đã gom bucket

## 1. Vì sao phân biệt hai loại dữ liệu này quan trọng?

Trong chương **Phân bố và trạng thái** thuộc module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học sử dụng Grafana để thiết kế dashboard, truy vấn và trực quan hóa **metrics** từ Prometheus, **logs** từ Loki, **traces** từ Tempo hoặc những nguồn tương thích. Để phân tích sự cố độ trễ, kỹ sư thường hỏi: “Bao nhiêu request chậm hơn 300 ms?”, “Độ trễ p95 đang tăng?”, “Đuôi phân bố có thay đổi sau khi triển khai không?”. Những câu hỏi này có thể được trả lời từ **các quan sát riêng lẻ** hoặc từ **histogram đã gom bucket**, nhưng thông tin và giới hạn của hai cách lưu trữ khác nhau.

Ví dụ, một request mất **450 ms** là một quan sát độ trễ. Nếu hệ thống chỉ lưu counter `le="1"` cho biết bao nhiêu request hoàn thành trong **tối đa một giây**, ta biết request này góp một đơn vị vào những bucket có cận trên phù hợp nhưng **không thể khôi phục chính xác 450 ms** từ các counter. Một biểu đồ đẹp không làm thông tin đã mất xuất hiện trở lại.

**Mục tiêu học tập:**

1. Giải thích sự khác nhau giữa **raw observations (quan sát thô)**, **binned histogram (histogram theo khoảng rời nhau)** và **cumulative buckets (bucket cộng dồn)**.
2. Đọc đúng bộ metric histogram kiểu classic của Prometheus: `_bucket`, `_count` và `_sum`; phân biệt với **native histograms** và **summaries**.
3. Tính tỷ trọng request dưới/trên một ngưỡng, tốc độ quan sát, trung bình và phân vị ước lượng mà không đếm trùng.
4. Hiểu sai số của `histogram_quantile()` và vì sao không thể khôi phục thứ tự sự kiện, từng giá trị hoặc mọi phân vị chính xác từ buckets.
5. Chọn đúng visualization Grafana — Histogram, Heatmap, Time series, Table, Logs hoặc Traces — theo **hình dạng dữ liệu đầu vào** và mục đích.
6. Đối chiếu metrics đã gom bucket với logs/traces, biết khi nào có thể truy hồi request gốc và khi nào không.
7. Thiết kế bước kiểm chứng, điều tra lỗi No data, nhầm đơn vị, sai bucket và sai phép gộp.

**Thông điệp chính:** histogram là **bản tóm tắt phân bố**, không phải một danh sách các request. Để dùng histogram an toàn, luôn biết **đơn vị đo, cận bucket, quy tắc đếm, khoảng thời gian và population**.

## 2. Quan sát thô là gì?

Một **quan sát thô** là một giá trị hoặc sự kiện riêng biệt mà hệ thống đã đo/ghi nhận. Ví dụ ứng dụng checkout theo dõi thời lượng mỗi request:

| Event ID | Time (UTC) | Service | Duration (giây) | Kết quả |
| --- | --- | --- | ---: | --- |
| R01 | 10:00:01.100 | checkout | 0.04 | OK |
| R02 | 10:00:02.220 | checkout | 0.07 | OK |
| R03 | 10:00:04.110 | checkout | 0.09 | OK |
| R04 | 10:00:05.900 | checkout | 0.15 | OK |
| R05 | 10:00:07.100 | checkout | 0.19 | OK |
| R06 | 10:00:08.700 | checkout | 0.24 | OK |
| R07 | 10:00:10.100 | checkout | 0.29 | OK |
| R08 | 10:00:12.230 | checkout | 0.45 | OK |
| R09 | 10:00:14.300 | checkout | 0.81 | ERROR |
| R10 | 10:00:15.500 | checkout | 1.40 | ERROR |

Đây là **bảng minh họa**, không phải dữ liệu có sẵn trong một Grafana/Prometheus cụ thể. Mỗi hàng chứa một giá trị độ trễ, timestamp và ID sự kiện. Khi đã có các hàng như vậy, ta có thể:

- Tìm đúng request chậm nhất: R10 = `1.40 s`.
- Liên kết R09, R10 với logs/traces nếu ID phù hợp và nguồn đã thu thập.
- Tính số request, trung bình, phân vị theo một định nghĩa, cực trị và tỷ lệ vượt ngưỡng.
- Chia population theo kết quả HTTP, service, endpoint hoặc các trường còn được giữ.
- Quan sát **thứ tự** sự kiện; nhận biết lúc nào request chậm xảy ra.

### 2.1. Quan sát thô không đồng nghĩa “mọi telemetry đều giữ từng request”

Một log entry Loki hoặc trace/span Tempo có thể giữ thông tin cho một request, nhưng có thể bị sampling, thiếu field hoặc được ghi ở thời điểm khác với thời điểm metric đo. Ngược lại, một **sample** `http_request_duration_seconds_bucket{le="0.3"} = 1870` của Prometheus **không phải** 1.870 quan sát thô: nó là **một sample tại một mốc scrape** mang giá trị counter đã tổng hợp nhiều quan sát trước đó.

| Loại bản ghi | Ví dụ | Hạt dữ liệu (granularity) |
| --- | --- | --- |
| Application event / raw SQL row | Request R08 mất 0.45 s | Một request/sự kiện |
| Log entry | “R08 finished after 450 ms” | Một dòng log; không mặc định mỗi request đúng một dòng |
| Trace span | Span R08 có start/end và duration | Một span; một request có thể gồm nhiều span |
| Prometheus gauge sample | `queue_depth = 12` tại 10:00:15 | Một giá trị được lấy mẫu ở một thời điểm |
| Prometheus classic histogram sample | `..._bucket{le="1"} = 1900` | Một counter cộng dồn tại một mốc scrape |
| Histogram bin count | `(0.3, 1] = 2` | Số quan sát thuộc một khoảng giá trị |

### 2.2. Cùng một tập thô có nhiều dạng biểu diễn

~~~mermaid
flowchart TD
    A[10 quan sát duration riêng lẻ] --> B[Giữ bảng raw: từng giá trị + timestamp + ID]
    A --> C[Phân nhóm thành các khoảng không giao nhau]
    C --> D[Binned histogram: số lần trong mỗi khoảng]
    A --> E[Đếm cộng dồn theo từng cận trên]
    E --> F[Prometheus classic histogram buckets]
    D --> G[Histogram bar chart]
    F --> H[PromQL rate/increase + histogram_quantile]
    F --> I[Heatmap theo thời gian khi dữ liệu/bộ đổi phù hợp]
~~~

Mũi tên biểu thị quá trình **tổng hợp từ raw**. Chiều ngược từ bucket về từng request nói chung **không thực hiện được**, vì nhiều tập raw khác nhau cho cùng một bộ đếm.

## 3. Histogram: khoảng giá trị và số lần xuất hiện

Histogram chia miền giá trị thành **bins/buckets**, sau đó đếm bao nhiêu quan sát nằm trong mỗi khoảng. Nếu độ trễ tính bằng **giây**, chọn các cận trên:

~~~text
0.1 s    0.3 s    1.0 s    +Inf
~~~

Có hai cách trình bày cần đặc biệt phân biệt:

- **Không cộng dồn (disjoint/non-cumulative):** mỗi quan sát thuộc **đúng một** khoảng, chẳng hạn `(0.1, 0.3]`. Số đếm các khoảng cộng lại bằng số quan sát nếu bao phủ toàn miền, không có bỏ lọc.
- **Cộng dồn (cumulative):** bucket có cận `le="0.3"` đếm **tất cả** quan sát `duration ≤ 0.3`, bao gồm cả những quan sát đã thuộc `le="0.1"`. Một quan sát có thể xuất hiện trong **nhiều counter cộng dồn**.

### 3.1. Binned histogram của mười quan sát

Với bảng R01–R10 ở trên:

| Khoảng duration (giây) | Request trong khoảng | Số lượng (disjoint) |
| --- | --- | ---: |
| `(-Inf, 0.1]` | R01, R02, R03 | 3 |
| `(0.1, 0.3]` | R04, R05, R06, R07 | 4 |
| `(0.3, 1.0]` | R08, R09 | 2 |
| `(1.0, +Inf)` | R10 | 1 |
| **Tổng** | R01–R10 | **10** |

Các khoảng là mô hình binned với cận được xác định; mọi giá trị mẫu đều dương nên việc chọn cận dưới `-Inf` trong bảng chỉ là cách mô tả vùng thấp nhất. Có thể chọn cận từ `0` khi đo duration vì duration không âm.

Histogram không cộng dồn được nhìn như sau:

~~~text
Số request
4 |              ████
3 |  ████        ████
2 |  ████        ████        ████
1 |  ████        ████        ████        ████
  +-------------------------------------------
     ≤0.1       (0.1,0.3]  (0.3,1.0]    >1.0
                 Duration seconds
~~~

Ở đây **chiều cao mỗi cột là số lượng quan sát trong khoảng**, không phải giá trị độ trễ của một request; không có cột nào nói rằng một request có duration bằng chính cận bucket.

### 3.2. Cumulative buckets với đúng dữ liệu đó

| Cận trên `le` | Các request duration ≤ cận | Counter cộng dồn |
| --- | --- | ---: |
| `0.1` | R01–R03 | 3 |
| `0.3` | R01–R07 | 7 |
| `1.0` | R01–R09 | 9 |
| `+Inf` | R01–R10 | 10 |

Với classic histogram Prometheus, label `le` nghĩa là **less than or equal**: cận trên **bao gồm** giá trị bằng cận. Bucket `le="+Inf"` chứa mọi quan sát được ghi vào histogram (với mẫu duration hợp lệ) nên về nguyên tắc bằng counter `_count` tương ứng.

Số lần trong khoảng rời nhau được suy ra từ **hiệu hai counter cộng dồn của cùng population và thời điểm**:

~~~text
≤0.1 s          = bucket(0.1)                  = 3
(0.1,0.3]       = bucket(0.3) - bucket(0.1)     = 7 - 3 = 4
(0.3,1.0]       = bucket(1.0) - bucket(0.3)     = 9 - 7 = 2
>1.0 s          = bucket(+Inf) - bucket(1.0)    = 10 - 9 = 1
Tổng                                            = 10
~~~

**Không cộng trực tiếp** `3 + 7 + 9 + 10 = 29` rồi nói có 29 request. Đó là **đếm trùng** vì các classic buckets là cộng dồn.

### 3.3. Đơn vị và ý nghĩa biên bucket

Metric thường tên `http_request_duration_seconds` cho biết đơn vị duration là **seconds**, vì vậy `le="0.3"` có nghĩa **300 ms**. Nếu metric đo milliseconds, cùng `le="0.3"` sẽ có nghĩa **0.3 ms**. Tên và mô tả instrument phải được xác minh; không tự đoán đơn vị từ hình biểu đồ.

Khi cận bucket được thiết kế, cân nhắc:

- Ranh giới SLO như 100 ms, 300 ms, 1 s.
- Khoảng phân bố điển hình và tail latency thực tế.
- Độ chi tiết cần ở vùng p95/p99.
- Chi phí cardinality: mỗi combination của labels có thêm **một series cho mỗi cận `le`** ở classic histogram.
- Khả năng ghép nhiều instances: cần bộ cận bucket tương thích khi aggregate và tính phân vị.

## 4. Dữ liệu đã mất và sai số không thể sửa bằng Grafana

Khi chỉ giữ các bucket `3, 7, 9, 10`, ta **không còn biết** từng giá trị cụ thể trong mỗi khoảng. Ví dụ các giá trị `0.31` và `0.99` đều thuộc khoảng `(0.3,1.0]`; thay hai giá trị này mà không vượt ranh giới sẽ giữ nguyên bucket counts.

| Câu hỏi | Raw observations | Chỉ có buckets |
| --- | --- | --- |
| Request R08 mất chính xác bao lâu? | Biết 0.45 s | Không biết, chỉ có thể biết các khoảng đã đếm |
| Bao nhiêu request ≤ 0.3 s? | Đếm chính xác trên raw | Biết chính xác khi có bucket le=0.3 và dữ liệu đầy đủ |
| Bao nhiêu request ở (0.3,1.0]? | Đếm từ raw | Lấy hiệu 9 − 7 = 2 |
| Giá trị lớn nhất thực sự là bao nhiêu? | Biết 1.40 s | Chỉ biết có 1 request >1.0 s |
| Thứ tự các request chậm? | Biết nếu có timestamp/ID | Không thể khôi phục |
| p80/p95 chính xác của raw? | Tính theo định nghĩa phân vị đã chọn | Thường chỉ ước lượng và phụ thuộc cận bucket |
| Phân rã theo một field đã bị bỏ | Có thể nếu raw lưu field | Không thể nếu field không nằm trong nhãn/chiều tổng hợp |
| Liên kết request cụ thể với trace ID | Có thể nếu raw giữ ID | Không suy ra từ histogram buckets |

### 4.1. Minh họa sai số của phân vị

Trong tập 10 duration đã sắp tăng ở mục 2:

~~~text
0.04, 0.07, 0.09, 0.15, 0.19, 0.24, 0.29, 0.45, 0.81, 1.40 (seconds)
~~~

Theo quy tắc **nearest-rank** cho p80 với 10 quan sát, vị trí `ceil(0.80 × 10) = 8` là **0.45 s**. Một histogram chỉ biết:

~~~text
≤0.1 : 3
≤0.3 : 7
≤1.0 : 9
+Inf : 10
~~~

Để ước lượng p80, cách nội suy tuyến tính **giả định phân bố đều bên trong bucket** `(0.3,1.0]`:

\[
0.3 + \frac{8-7}{9-7}(1.0-0.3) = 0.65\ \text{s}
\]

Vậy raw nearest-rank p80 = **0.45 s**, còn ước lượng theo bucket = **0.65 s**. Hai số không khớp vì histogram không biết vị trí thật của R08, R09 trong bucket. Ngoài ra, các hệ thống có **định nghĩa phân vị trên raw khác nearest-rank** cũng có thể cho kết quả khác; không dùng ví dụ này để khẳng định mọi phương pháp percentile “raw” đều bằng 0.45 s.

**Prometheus `histogram_quantile()`** ước lượng từ các bucket đang biểu diễn **quan sát trong một cửa sổ** (thường lấy `rate()` từ counter trước), không phải tự tìm các request gốc. Mô hình nội suy ở trên giúp hiểu bản chất sai số; nó không thay thế query PromQL theo thời gian.

### 4.2. p95/p99 nhạy với đuôi phân bố

Nếu độ trễ p99 cần kiểm soát trong 300 ms nhưng bucket chỉ có cận 0.1, 1, 10 giây, đoạn chứa 300 ms quá rộng để ước lượng p99 chính xác. Không thể cứu bằng cách đặt decimals nhiều hơn trong Stat hoặc đổi Heatmap thành Histogram.

Để cải thiện, cần **thiết kế lại instrumentation/bucket layout**, sử dụng native histograms với độ phân giải phù hợp hoặc giữ dữ liệu thô/sampled traces để drilldown. Thay đổi layout ảnh hưởng thời điểm xuất hiện series mới, khả năng so sánh trước/sau và chi phí storage; không giả định có thể chuyển đổi ngược toàn bộ lịch sử đã tổng hợp.

## 5. Classic histogram của Prometheus: _bucket, _count, _sum

Một **classic histogram** được export dưới các time series liên quan theo cùng tên cơ sở. Ví dụ metric cơ sở `http_request_duration_seconds`:

~~~text
# Một snapshot minh họa đã quan sát 10 request; không phải raw request events.
http_request_duration_seconds_bucket{service="checkout",le="0.1"}   3
http_request_duration_seconds_bucket{service="checkout",le="0.3"}   7
http_request_duration_seconds_bucket{service="checkout",le="1.0"}   9
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 10
http_request_duration_seconds_count{service="checkout"}           10
http_request_duration_seconds_sum{service="checkout"}            3.73
~~~

Bảng raw ví dụ có tổng `3.73 s`, vì vậy trung bình tính từ sum/count là `0.373 s`. Đây là **giá trị đúng theo mười quan sát mô phỏng**. Trong thực tế, các metric này thường là **counter tích lũy qua vòng đời tiến trình**, tăng thêm mỗi khi có một quan sát mới; chúng không tự reset ở mỗi khoảng thời gian bạn chọn trên dashboard.

### 5.1. Ý nghĩa từng metric

| Series | Giá trị đại diện | Điều không nên hiểu nhầm |
| --- | --- | --- |
| `_bucket{le="0.3"}` | Số quan sát tích lũy có value ≤ 0.3 giây | Không phải số request riêng ở khoảng 0.1–0.3 giây |
| `_bucket{le="+Inf"}` | Số quan sát tích lũy của mọi cận | Không phải một bucket có độ dài hữu hạn |
| `_count` | Tổng số quan sát tích lũy | Không có timestamp/ID cho từng request |
| `_sum` | Tổng giá trị duration của các quan sát | Không phải trung bình, cũng không phải duration tối đa |

Trong instrument đo duration không âm, `_sum` thường tăng theo thời gian và có thể dùng `rate()` trên cửa sổ. Với histogram quan sát giá trị **có thể âm**, `_sum` có thể giảm nên không được mặc định đối xử như counter đơn điệu.

### 5.2. Một quan sát tác động lên nhiều bucket

Khi một request duration `0.24 s` xuất hiện:

- `_count` tăng **1**.
- `_sum` tăng **0.24** (giây).
- `_bucket{le="0.1"}` **không đổi**.
- `_bucket{le="0.3"}`, `_bucket{le="1.0"}` và `_bucket{le="+Inf"}` **đều tăng 1**.

Đó là lý do bucket counters không cộng lại theo kiểu disjoint.

### 5.3. Sample time không phải event time của từng request

Prometheus thường scrape counter tại các mốc định kỳ; một sample ở **10:00:15** ghi `_count=10` không chứa timestamps riêng của mười request. Khi xem Time series của `rate(_bucket[5m])`, mỗi điểm là **kết quả tính từ các mẫu counter ở cửa sổ 5 phút gần mốc đánh giá**. Đừng suy ngược rằng tất cả request thuộc bucket đó xảy ra vào mốc của điểm biểu đồ.

## 6. PromQL: tỷ lệ bucket, phân vị và trung bình đúng ngữ nghĩa

### 6.1. Số quan sát mỗi giây trong một bucket cộng dồn

Ví dụ tốc độ request có duration ≤ 300 ms của checkout:

~~~promql
sum(
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      le="0.3"
    }[5m]
  )
)
~~~

Kết quả có đơn vị **observations/second** thỏa điều kiện duration ≤0.3 s, không phải **giây** và cũng không phải tổng quan sát tích lũy.

Tốc độ tổng request được quan sát:

~~~promql
sum(
  rate(
    http_request_duration_seconds_count{
      service="checkout"
    }[5m]
  )
)
~~~

Tỷ lệ request hoàn thành ≤ 300 ms, nếu cùng tập quan sát:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout",
  le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  service="checkout"
}[5m]))
~~~

Nếu numerator = `70 req/s`, denominator = `100 req/s`, kết quả ratio `0.70` = 70%. Chọn Unit **Percent (0.0–1.0)** trong Grafana. Nếu nhân `100` vào query, chọn Unit **Percent (0–100)**. Với denominator = 0, tỷ lệ không được xác định; không tự hiển thị 0% hay 100% khi thiếu traffic.

**Điều kiện:** SLO threshold `300 ms` tính chính xác bằng một bucket `le="0.3"` nếu đúng cận này tồn tại, instrumentation ghi mọi quan sát đúng nguồn, và labels/tập đo thống nhất. Nếu chỉ có `le="0.25"` và `le="0.5"`, **không thể đếm chính xác** ≤ 0.3 s từ histogram đó.

### 6.2. Phân vị p95 với classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

Giải thích:

1. `rate(...[5m])` ước lượng tốc độ tăng counter bucket trong cửa sổ 5 phút, có xử lý counter reset.
2. `sum by (le, service)` gộp các instances cùng service **nhưng giữ nhãn `le`**, vì `histogram_quantile()` cần toàn bộ cận bucket.
3. `histogram_quantile(0.95, ...)` ước lượng p95 từ phân bố bucket cộng dồn. Kết quả có **đơn vị gốc của observation**, ở đây là **seconds**.
4. Grafana dùng Unit **Seconds** hoặc nhân `1000` để chuyển giá trị sang milliseconds rồi chọn unit **Milliseconds**. Không gắn dấu `%` vì p95 **không phải tỷ lệ 95%**, mà là **một giá trị độ trễ ở phân vị 95**.

Nếu muốn một p95 cho tất cả dịch vụ, có thể gộp theo `le` sau khi xác nhận rằng các population có thể gộp và bucket layouts tương thích:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Cảnh báo: query thứ hai có thể trộn production và staging, nhiều endpoints và nhiều nhóm người dùng nếu không thêm bộ lọc. Một phân vị aggregate đúng cú pháp không tự là một KPI có ý nghĩa nghiệp vụ.

### 6.3. Trung bình từ _sum và _count

~~~promql
sum(rate(http_request_duration_seconds_sum{
  service="checkout"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  service="checkout"
}[5m]))
~~~

Đây là **mean duration** trên cửa sổ nếu `_sum` và `_count` được thu thập đúng; nó không phải p50/p95. Trong ví dụ mười request, mean = `3.73 / 10 = 0.373 s`, mặc dù thời lượng lớn nhất 1.40 s.

### 6.4. Hai giá trị bucket cộng dồn không phải hai tập riêng

Muốn tính tốc độ các request trong khoảng `(0.3,1.0]`:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout",le="1.0"
}[5m]))
-
sum(rate(http_request_duration_seconds_bucket{
  service="checkout",le="0.3"
}[5m]))
~~~

Hai vế cần có **cùng phạm vi labels, cùng window và được đánh giá ở cùng thời điểm**. Kết quả có đơn vị observations/s thuộc khoảng `(0.3,1.0]`.

Có thể có sai số nhỏ do extrapolation, sampling, reset hoặc thay đổi series/labels. Nếu bị âm đáng kể, cần điều tra dữ liệu/truy vấn thay vì tự `clamp_min(...,0)` mà không xem nguyên nhân. Với tập các bucket counters đầy đủ tại cùng mốc, cumulative counts đúng phải **không giảm khi `le` tăng**.

### 6.5. Những lỗi PromQL thường gặp

| Cách làm sai | Tại sao sai | Hướng đúng |
| --- | --- | --- |
| `sum(rate(_bucket[5m]))` không giữ `le` rồi gọi `histogram_quantile` | Mất chiều bucket boundary | Giữ `le` bằng `sum by (le, ...)` |
| Tính trung bình p95 các instances | Percentiles không cộng/gộp bằng trung bình thông thường | Gộp bucket counts/rates trước, rồi tính quantile |
| Dùng `rate(_count[5m])` và gọi đó là latency | Count rate có đơn vị req/s, không phải seconds | Mean = rate(sum)/rate(count); quantile từ buckets |
| Cộng mọi series `le` để lấy request count | Đếm trùng quan sát nhiều lần | Dùng `_count` hoặc bucket `+Inf` |
| Dùng `_bucket{le="0.3"}` thô làm “lỗi 5 phút” | Counter là tích lũy lâu dài | Dùng `increase()`/`rate()` với window phù hợp |
| Lấy p99 từ cận thưa và hiển thị 5 chữ số thập phân | Độ chính xác hiển thị không bù sai số bucket | Dùng layout chi tiết hơn hoặc raw observations |
| Coi No data của histogram là “không có request” | Metric có thể thiếu, bị filter sai hoặc scrape lỗi | Kiểm tra `_count`, target, labels và status data source |

## 7. Classic, native histogram và summary không phải một định dạng

### 7.1. Classic histogram

Ở classic histogram, mỗi cận trên có một chuỗi `_bucket{le=...}`, cộng thêm `_sum` và `_count`. Việc thêm nhiều cận làm tăng số series theo cardinality các labels. Người dùng chủ động chọn ranh giới bucket trong instrumentation theo thư viện/SDK.

### 7.2. Native histogram của Prometheus

Prometheus có **native histogram samples** — một kiểu mẫu histogram với count, sum và dữ liệu bucket được biểu diễn trong một sample thay vì một chuỗi float riêng cho từng bucket như classic. Cấu trúc bucket/schema và khả năng tương thích phụ thuộc phiên bản Prometheus, remote storage, exporter và Grafana plugin. Native histogram có thể có độ phân giải thích ứng/những layout khác classic và **không tự biến thành raw observations**.

Query minh họa khi metric `http_request_duration_seconds` thực sự được export và lưu ở dạng native histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="production"
      }[5m]
    )
  )
)
~~~

Lưu ý khác biệt:

- **Không có `_bucket` và label `le`** ở biểu thức native histogram mẫu trên.
- `rate()` tính biến thiên của histogram samples trong cửa sổ, rồi `sum by(service)` gộp histogram tương thích.
- `histogram_quantile()` hiểu đối tượng histogram và ước lượng p95.
- Metric có thể vừa có classic vừa có native samples hoặc hỗ trợ khác nhau qua thời gian; kiểm tra kết quả thực tế và tài liệu phiên bản, không suy chỉ từ tên metric.
- Để kiểm tra **count/mean** từ native histograms, các PromQL functions như `histogram_count()`, `histogram_sum()` và `histogram_avg()` có thể hữu ích khi phiên bản hỗ trợ.

Ví dụ tốc độ số quan sát từ native histogram:

~~~promql
histogram_count(
  rate(http_request_duration_seconds{service="checkout"}[5m])
)
~~~

Ví dụ mean duration từ native histogram rates:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds{service="checkout"}[5m])
)
~~~

**Không trộn** biểu thức classic `_bucket` với native histogram như thể chúng là những cột của cùng một dạng dữ liệu. Cần biết thực sự có kiểu sample nào trong datasource và trường hợp gộp những histogram layouts nào được hỗ trợ.

### 7.3. Summary và trực tiếp quantile series

Prometheus **summary** thường expose `_count`, `_sum` và có thể có các quantile đã tính ở **phía client** qua label `quantile`. Giá trị quantile của hai instances không thể được gộp bằng cách lấy trung bình để tạo p95 toàn hệ thống đúng nghĩa. Classic/native histograms thường phù hợp hơn khi cần tổng hợp distribution qua instances, với điều kiện bucket/schema tương thích.

| Kiểu dữ liệu | Có quan sát riêng lẻ? | Có thể aggregate distribution qua instances? | Cách ước lượng quantile |
| --- | --- | --- | --- |
| Raw events | Có, khi giữ đầy đủ | Có, nếu thu thập đủ và cùng population | Tính từ raw theo định nghĩa |
| Classic histogram | Không | Có, từ bucket counters cùng boundaries/labels phù hợp | `histogram_quantile` từ rates by `le` |
| Native histogram | Không | Có, khi samples/schema tương thích và functions hỗ trợ | `histogram_quantile` trên histogram samples |
| Summary quantiles | Không | Quantiles **không cộng/gộp trực tiếp** | Client xác định quantile trước khi export |

## 8. Grafana Histogram visualization: đôi khi bucket được tạo ngay lúc vẽ

Tên **Histogram** trong Grafana là **một loại visualization**, không mặc định chỉ dành cho metric tên `_bucket`. Nó có thể tính phân bố bằng cách chia các **giá trị số đầu vào** thành khoảng theo cấu hình. Ví dụ nếu query SQL trả mười raw durations thì Grafana Histogram có thể dựng các khoảng và đếm số giá trị trong từng khoảng.

~~~text
Query SQL/API -> 10 values: 0.04, 0.07, ..., 1.40
Grafana Histogram -> tự chia bins theo bin width/bucket size và bounds
Hình cột -> mỗi cột biểu diễn tần suất trong khoảng
~~~

**Cần phân biệt ba tầng:**

1. **Raw input:** các giá trị duration từ SQL, CSV hoặc API (mỗi row là một observation).
2. **Pre-bucketed input:** các cặp boundary/count do query hoặc backend trả về. Nếu đưa count vào plugin như thể đó là duration raw, Grafana có thể tạo **histogram của các số đếm** (sai ý nghĩa).
3. **Prometheus cumulative histogram:** nhiều series `le` cộng dồn theo **thời gian**. Để vẽ phân bố tại một khoảng, cần chuyển sang dạng số đếm/tốc độ của **khoảng bucket không giao nhau** hoặc dùng một visualization/workflow hỗ trợ xử lý cumulative histograms đúng cách.

| Dữ liệu cung cấp cho panel | Biểu diễn thường phù hợp | Cảnh báo |
| --- | --- | --- |
| Một giá trị duration cho mỗi request | Grafana **Histogram** | Xác minh bin width, filters, mẫu dữ liệu và giới hạn số row |
| Counts theo khoảng rời nhau | Bar chart/Table hoặc Histogram có chế độ dữ liệu đã bucket nếu phiên bản hỗ trợ | Không lấy mỗi count làm một raw duration |
| Classic `_bucket{le}` qua nhiều timestamps | PromQL + Time series/Heatmap hoặc Bar chart sau chuyển đổi đúng | `_bucket` cộng dồn, không phải disjoint bin count |
| p95 theo thời gian | Time series sau `histogram_quantile()` | p95 là đường **thời gian của thống kê**, không phải toàn bộ histogram |
| Một trace với nhiều span durations | Trace view/Table hoặc Histogram chỉ khi chọn rõ population spans | Span durations không tự bằng request durations |

### 8.1. Chọn bucket size có ý nghĩa

Nếu Grafana chia mỗi 10 ms, một mẫu chỉ có mười request có thể tạo hàng chục bins rỗng; nếu chia mỗi 1 giây, p95 300 ms bị mất thông tin phân bố. Chọn width dựa trên số lượng quan sát, phân bố và câu hỏi nghiệp vụ. Không so hai histogram có **bin edges khác nhau** rồi đọc sự khác biệt chiều cao cột như sự thay đổi rõ rệt của cùng miền giá trị.

### 8.2. Binned không cộng dồn và cumulative là hai trục khác nhau

Một histogram vẽ tần suất theo khoảng thường có **trục X là giá trị duration** và **trục Y là count**. Một chart vẽ `rate(_bucket{le="0.3"}[5m])` có **trục X là thời gian**, trục Y là số quan sát/s không vượt 300 ms. Hai biểu đồ trả lời hai câu hỏi khác nhau:

- **Histogram:** “Phân bố của các duration trong tập đang chọn như thế nào?”
- **Time series bucket:** “Theo thời gian, tốc độ các quan sát ≤ 300 ms biến động như thế nào?”

Đặt tên panel và unit phù hợp, ví dụ “Checkout latency distribution (last 15m)” thay vì “Latency trend”, nếu X không phải thời gian.

## 9. Heatmap: phân bố theo giá trị *và* thời gian

Heatmap có thể biểu diễn nhiều histogram liên tiếp theo thời gian. Trục X thường là **thời gian**, trục Y là **các khoảng duration**, màu cho thấy **số/tốc độ quan sát** trong mỗi time bucket và value bucket. Nó trả lời câu hỏi: “Phân bố dịch lên theo thời gian, hay chỉ một số request đuôi tăng?”.

~~~text
Duration
>1.0 s       .   .   ░   ░   ▓
(0.3,1.0]    ░   ░   ▒   ▓   ▓
(0.1,0.3]    ▓   ▓   ▓   ▒   ░
≤0.1 s       ▒   ▒   ░   ░   .
             t1  t2  t3  t4  t5 -> Time
Màu đậm hơn: có nhiều quan sát hơn trong ô theo thang màu đã chọn.
~~~

**Ví dụ mô phỏng:** những ô ở các mức latency cao đậm dần từ t3–t5 có thể gợi ý đuôi latency xấu đi. Nhưng cần xem **tổng request/s**, vì traffic tăng cũng làm mọi bucket dày màu hơn. Có thể chuẩn hóa thành tỷ lệ theo từng time bucket nếu cần so sánh hình dạng phân bố thay vì số lượng tuyệt đối.

### 9.1. Khi dựng Heatmap từ Prometheus

Prometheus classic histogram counters chứa cumulative counts theo cận `le`, không phải ngay các ô độc lập. Một phương pháp là dùng truy vấn `rate(_bucket[5m])` theo `le` rồi để chế độ Heatmap/transformations hỗ trợ cumulative histogram của phiên bản/datasource chuyển đổi. Nếu cần tạo bins thủ công, phải **lấy hiệu giữa các cận liền nhau** theo cùng service/time và giữ đúng boundaries. Không dùng trực tiếp các cumulative rates làm tần suất disjoint rồi kết luận cột nào chứa nhiều request hơn.

Các tùy chọn **Calculate from data**, chế độ data format, bucket/heatmap options và khả năng xử lý histogram của Grafana có thể khác theo version. Hãy kiểm tra **Data frame sau query**, labels `le`, time range, query step và số ô trong Heatmap. Nếu không chắc plugin tự tính bins hay đã nhận pre-bucketed input, hãy dựng một tập nhỏ có kết quả đã biết để xác nhận.

### 9.2. Màu sắc không phải latency của một request

Một ô đậm tại `(0.3, 1.0]` nghĩa là có **nhiều quan sát** rơi vào ô đó theo quy tắc đếm/tốc độ, **không phải** tất cả request trong ô đều có duration `1 s`. Color scale có thể là linear/log hoặc normalized; so sánh hai Heatmap cần thống nhất miền màu hoặc ghi rõ khác biệt, tránh đánh lừa bằng thang tự động.

## 10. Chọn đúng population khi so sánh phân bố và HTTP status

### 10.1. Distribution không tự bao gồm cùng tập quan sát

Khi một histogram duration chỉ đo **HTTP requests đã hoàn thành**, nó có thể không bao gồm:

- Request bị hủy trước khi middleware instrument ghi nhận duration.
- Request đến một instance không phát metrics.
- Request không được đo do cấu hình instrument hoặc sampling.
- Request từ service/namespace không khớp labels đang filter.
- Request lỗi timeout tại client nhưng backend đã hoàn thành sau đó.
- Những sự kiện đến sau scrape hoặc chưa nằm trong range được chọn.

Vì vậy việc báo “p95 checkout = 450 ms” phải kèm ít nhất **service, environment, query window và population**. Nếu metric instrument được đặt ở phía server, nó không nhất thiết đo thời gian end-to-end của người dùng hay thời lượng truy vấn database.

### 10.2. Histogram chia theo status khác biểu đồ đếm status

Một số hệ thống instrument duration với label `status_code`. Có thể truy vấn p95 cho từng status group nếu histogram thật chứa label đó và số lượng mẫu đủ lớn:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, status_code) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
~~~

Đây là **phân vị duration của các request thuộc mỗi status_code**, không phải **phân bố số lượng status codes**.

Nếu mục tiêu là đếm response 2xx/4xx/5xx, một **Bar chart hoặc Time series theo status_code** thường phù hợp hơn Histogram trên giá trị số 200, 404, 500:

~~~promql
sum by (status_code) (
  rate(
    http_requests_total{
      service="checkout"
    }[5m]
  )
)
~~~

Kết quả biểu thức trên là **requests/second theo mã trạng thái**. Nó không phải duration histogram và không nên đặt tên “Latency histogram”. Nếu muốn nhóm 2xx/4xx/5xx, cần một quy tắc nhóm mã nhất quán từ instrumentation hoặc phép tính/query có thể kiểm chứng; tránh dùng quy tắc “chia bin độ rộng 100” một cách mù quáng khi có các mã đặc biệt.

### 10.3. Phân bố theo labels và giới hạn cardinality

Ví dụ metric histogram có labels `service`, `route`, `status_code` và `pod`. Một service có 10 routes, 5 status codes, 20 pods và 12 cận `le` có thể tạo rất nhiều chuỗi bucket, chưa kể những giá trị label khác. Không đưa **request ID** hay **trace ID** vào nhãn của histogram để giữ từng request: điều đó phá mục tiêu tổng hợp và có thể khiến số lượng time series tăng quá lớn.

Khi cần truy hồi request cụ thể:

- Dùng logs/traces có ID thích hợp, với chính sách sampling/retention rõ ràng.
- Sử dụng **exemplars** nếu metric và hệ thống hỗ trợ liên kết điểm đo với trace ID.
- Không coi exemplars là bản đầy đủ của mọi request, vì chúng chỉ đại diện những ví dụ được thu thập.

## 11. SQL: từ raw rows sang các bins có thể kiểm chứng

Giả sử có bảng SQL lưu **mỗi request đúng một hàng**:

~~~sql
-- Lược đồ minh họa PostgreSQL
CREATE TABLE request_events (
  event_id         BIGINT PRIMARY KEY,
  occurred_at      TIMESTAMPTZ NOT NULL,
  service          TEXT NOT NULL,
  status_code      INTEGER NOT NULL,
  duration_seconds DOUBLE PRECISION NOT NULL
);
~~~

Đoạn SQL là ví dụ lược đồ, không yêu cầu học viên tự tạo bảng trong production. Trong Grafana, chọn PostgreSQL data source và đúng table hiện có của môi trường luyện tập.

### 11.1. Truy vấn raw observations

~~~sql
SELECT
  event_id,
  occurred_at,
  service,
  status_code,
  duration_seconds
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
ORDER BY occurred_at ASC, event_id ASC
LIMIT 1000;
~~~

Chọn **Table** làm kiểu dữ liệu truy vấn nếu muốn xem từng row. Giới hạn 1.000 dòng giúp kiểm tra nhỏ gọn, nhưng dữ liệu trả về sau `LIMIT 1000` **không đại diện toàn bộ population** nếu có nhiều hơn 1.000 request. Không dùng tập bị cắt theo thời gian để khẳng định phân bố tổng thể nếu chưa đánh giá thiên lệch chọn mẫu.

### 11.2. SQL cho binned histogram không cộng dồn

~~~sql
WITH classified AS (
  SELECT
    CASE
      WHEN duration_seconds <= 0.1 THEN 1
      WHEN duration_seconds <= 0.3 THEN 2
      WHEN duration_seconds <= 1.0 THEN 3
      ELSE 4
    END AS bucket_id
  FROM request_events
  WHERE $__timeFilter(occurred_at)
    AND service = 'checkout'
    AND duration_seconds IS NOT NULL
    AND duration_seconds >= 0
)
SELECT
  bucket_id,
  COUNT(*) AS observations
FROM classified
GROUP BY bucket_id
ORDER BY bucket_id ASC;
~~~

Ý nghĩa các giá trị `bucket_id`:

| `bucket_id` | Khoảng duration (s) |
| ---: | --- |
| 1 | `[0, 0.1]` |
| 2 | `(0.1, 0.3]` |
| 3 | `(0.3, 1.0]` |
| 4 | `(1.0, +Inf)` |

Với dữ liệu R01–R10 đã nêu, query cho `observations` lần lượt **3, 4, 2, 1**. Biểu diễn phù hợp là **Bar chart theo bucket_id** với nhãn cận hiển thị được định nghĩa rõ. Đây là **counts của các khoảng không giao nhau**, không phải cumulative buckets.

### 11.3. SQL cho cumulative buckets tương ứng

~~~sql
SELECT
  COUNT(*) FILTER (
    WHERE duration_seconds <= 0.1
  ) AS le_0_1,
  COUNT(*) FILTER (
    WHERE duration_seconds <= 0.3
  ) AS le_0_3,
  COUNT(*) FILTER (
    WHERE duration_seconds <= 1.0
  ) AS le_1_0,
  COUNT(*) AS all_observations,
  SUM(duration_seconds) AS sum_duration_seconds
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
  AND duration_seconds IS NOT NULL
  AND duration_seconds >= 0;
~~~

Với dữ liệu mười hàng ví dụ, kết quả là `3, 7, 9, 10, 3.73`. Query này mô phỏng ý nghĩa các cận classic histogram **trên khoảng thời gian lọc**; nó không phải counter tích lũy xuyên suốt vòng đời tiến trình như series `_bucket` của Prometheus. Cần phân biệt **scope của SQL query hiện tại** với **counter đã được scrape nhiều lần**.

### 11.4. Tính phân vị từ raw trong PostgreSQL

~~~sql
SELECT
  COUNT(*) AS observations,
  AVG(duration_seconds) AS mean_seconds,
  percentile_cont(0.80) WITHIN GROUP (
    ORDER BY duration_seconds
  ) AS p80_continuous_seconds
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout';
~~~

Ở ví dụ 10 request, `percentile_cont(0.80)` theo nội suy liên tục của PostgreSQL trả **0.522 s** (nằm giữa quan sát thứ 8: `0.45` và thứ 9: `0.81`), trong khi **nearest-rank p80 = 0.45 s** và **bucket estimate = 0.65 s**. Ba giá trị khác nhau vì **hai nguyên nhân độc lập**: cách định nghĩa percentile của raw và sự mất thông tin khi bucket hóa. Phải nói rõ đang dùng phương pháp nào thay vì chỉ viết “p80 chính xác”.

### 11.5. Tự tạo histogram theo thời gian bằng SQL

Để có heatmap theo time windows, SQL có thể group theo **time bucket** và **value bucket**. PostgreSQL phiên bản phù hợp hỗ trợ `date_bin()`; ví dụ logic:

~~~sql
SELECT
  date_bin(
    '5 minutes',
    occurred_at,
    TIMESTAMPTZ '1970-01-01 00:00:00+00'
  ) AS "time",
  CASE
    WHEN duration_seconds <= 0.1 THEN 1
    WHEN duration_seconds <= 0.3 THEN 2
    WHEN duration_seconds <= 1.0 THEN 3
    ELSE 4
  END AS duration_bucket,
  COUNT(*)::DOUBLE PRECISION AS observations
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
  AND duration_seconds IS NOT NULL
  AND duration_seconds >= 0
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
~~~

Kết quả có dạng `time, duration_bucket, observations`. Tùy phiên bản và plugin, Heatmap có thể cần **transform hoặc đổi dạng frame** để nhận các ô; không mặc định ba cột trên tự được render đúng. Quan trọng hơn, kiểm tra **mốc bucket thời gian, timezone, độ rộng 5 phút và cận duration** trước khi đánh giá thay đổi phân bố.

## 12. Loki, Tempo và mối liên hệ với raw events

### 12.1. Logs có thể giữ duration riêng nhưng không tự bảo đảm đầy đủ

Giả sử ứng dụng ghi một log JSON cho từng request:

~~~json
{
  "ts": "2026-12-08T03:00:01.100Z",
  "service_name": "checkout",
  "status_code": 200,
  "duration_seconds": 0.45,
  "trace_id": "c9e0a6028b8442dab4de84995b3ad1f2"
}
~~~

Trong Loki, xem log thô theo stream label phù hợp:

~~~logql
{service_name="checkout"} | json
~~~

Nếu LogQL và phiên bản Loki hỗ trợ unwrapped range aggregations, có thể ước lượng phân vị **trên những dòng log có giá trị số được parse**:

~~~logql
quantile_over_time(
  0.95,
  {service_name="checkout"}
  | json
  | unwrap duration_seconds
  | __error__="" [5m]
)
~~~

Cần kiểm tra cú pháp với plugin/version, schema log và lỗi parse. Query này **khác** `histogram_quantile()` trên Prometheus buckets: nó xử lý **giá trị số tách từ log entries** trong khoảng đang xét, không phải metric classic histogram `_bucket`. Tuy nhiên, nếu logger sampling/bỏ log hoặc một request ghi nhiều dòng, population của Loki không trùng số request thực tế.

**Không gọi** `count_over_time({service_name="checkout"}[5m])` là latency histogram; đó là số **dòng log** trong cửa sổ.

### 12.2. Traces giữ cấu trúc request nhưng thường bị sampling

Tempo lưu traces/spans được ứng dụng hoặc collector gửi tới. Một trace có thể cho thấy:

~~~text
HTTP POST /checkout     duration 450 ms, trace_id = c9e0...
  ├─ SQL query          duration 120 ms
  └─ Payment API        duration 260 ms
~~~

Khi xem trace, người học có thể điều tra **một request cụ thể**: spans, start/end, status, attributes và mối quan hệ parent-child. Nhưng nếu hệ thống chỉ giữ **1% traces**, tính histogram bằng cách đếm spans của những traces đã lưu **không tự đại diện** phân bố toàn bộ requests. Tail sampling còn có thể chọn những traces chậm/lỗi theo chủ ý, khiến mẫu càng thiên lệch.

### 12.3. Histogram → trace là một đường drilldown, không phải phép khôi phục raw

Một điều tra thực tế có thể đi:

~~~mermaid
flowchart LR
    A[Prometheus: p95 latency tăng] --> B[Heatmap: tail latency theo thời gian]
    B --> C[Khoanh khoảng 5 phút và service/route]
    C --> D[Loki: logs có request/trace ID]
    C --> E[Tempo: tìm trace hoặc exemplar khi hỗ trợ]
    D --> E
    E --> F[Kiểm tra span, dependency và bằng chứng nguyên nhân]
~~~

- Histogram cho biết **tần suất/phân vị ước lượng** trong một population.
- Logs cung cấp **bản ghi ngữ cảnh**, nếu có và đúng scope.
- Traces cung cấp **chi tiết một giao dịch**, nếu được instrument/retained.
- Exemplars có thể liên kết một số mẫu metric với trace ID nếu backend, datasource và panel hỗ trợ; **không phải tất cả** observations đều có exemplar.

Không suy từ “p99 = 1 s” rằng có một request duration **chính xác 1 s** trong Tempo. Quan sát có thể nằm trong bucket có upper bound 1 s, và quantile được nội suy.

## 13. Quy trình thiết kế panel Grafana không nhầm raw và binned

### 13.1. Bước 1 — Xác định câu hỏi và loại đầu vào

| Câu hỏi nghiệp vụ | Input phù hợp | Biểu đồ phù hợp |
| --- | --- | --- |
| Bao nhiêu request nằm trong các khoảng độ trễ? | Raw durations hoặc **disjoint** counts có ranh giới rõ | Histogram, Bar chart |
| p95 thay đổi theo thời gian như thế nào? | Classic/native histogram qua time windows hoặc raw window quantiles | Time series |
| Phân bố latency có dịch chuyển theo thời gian? | Counts/rates per value bucket per time window | Heatmap |
| Request cụ thể nào chậm 1.4 s? | Raw event/log/trace có ID và duration | Table, Logs, Trace view |
| Bao nhiêu request đạt mục tiêu ≤300 ms? | Bucket le=0.3 / count trên cùng scope | Stat/Gauge/Time series |
| Có bao nhiêu request HTTP 500? | Counter request theo status hoặc raw events | Bar chart/Time series |
| Span payment chiếm bao lâu trong request? | Trace cụ thể | Tempo trace view |

### 13.2. Bước 2 — Kiểm tra Query Inspector và dữ liệu gốc

Khi chọn data source:

1. Xác nhận **query** và cùng môi trường, cluster, service, tenant, route, status scope.
2. Xác nhận **field types, labels** và đơn vị duration: seconds hay milliseconds.
3. Với classic histogram, xem **le labels**, `_count`, `_sum`, `+Inf` và trạng thái có mẫu trong cửa sổ.
4. Với SQL/CSV raw, xem số row có bị `LIMIT`/sampling không.
5. Với native histograms, xác minh plugin/backend đang trả histogram samples được visualization hỗ trợ; nếu hiện No data, không vội kết luận traffic bằng 0.
6. Với Loki/Tempo, xem retention, sampling, field parser và correlation IDs.

### 13.3. Bước 3 — Chọn đúng cách bucket hóa

- Nếu **raw values**, có thể đặt bin size/cận trong Grafana Histogram để tính distribution tại thời gian đã lọc.
- Nếu **disjoint counts đã tính ở SQL**, không đưa cột count vào histogram như thể count là raw duration; dùng Bar chart/Table hoặc workflow hỗ trợ pre-bucketed histogram.
- Nếu **classic cumulative buckets**, cần phân biệt `le` với mỗi bin: dùng chức năng/transform phù hợp để đổi sang disjoint khi cần.
- Nếu **native histogram**, kiểm tra datasource và phiên bản visualization có hiểu trực tiếp kiểu sample đó không; cách dự phòng là query quantile/mean/count theo các functions tương thích.
- Nếu muốn **tương quan theo thời gian**, thống nhất cả **time bucket** và **duration bucket**; ví dụ 5 phút và `≤0.1, (0.1,0.3], (0.3,1], >1` giây.

### 13.4. Bước 4 — Đặt unit và tên chính xác

| Trường | Unit | Tên tốt |
| --- | --- | --- |
| `histogram_quantile(0.95, ...)` trên duration seconds | Seconds hoặc quy đổi ms có chủ ý | “Checkout p95 latency (5m), seconds” |
| `rate(_count[5m])` | Requests/s | “Checkout observed requests/s” |
| `increase(_count[5m])` | Requests trong 5 phút (ước lượng) | “Requests observed / 5m” |
| `_sum / _count` theo window | Seconds | “Mean request duration (5m)” |
| `rate(_bucket{le="0.3"}) / rate(_count)` | Percent (0.0–1.0) cho ratio raw | “Requests ≤300ms (%)” |
| `COUNT(*) GROUP BY bin` | Observations | “Request duration distribution — count per bin” |
| Heatmap bin counts per minute | Observations/minute hoặc count/window | “Duration distribution over time — 5m buckets” |

Nếu query kết quả `0.7` là ratio, chọn Grafana **Percent (0.0–1.0)** để hiện 70%. Nếu nhân 100 trong query, chọn **Percent (0–100)**. Một lỗi đơn vị ngay tại SLO fraction có thể làm dashboard hiện **0.7%** thay vì **70%**.

### 13.5. Bước 5 — Đối chiếu kết quả với một tập nhỏ

Để xác minh transformation/Heatmap xử lý cumulative buckets đúng, dùng một tập có tổng **10** như R01–R10. Kết quả phải cho disjoint bins **3, 4, 2, 1**, không phải **3, 7, 9, 10**. Nếu heatmap/cột đếm ra 29 request, lỗi là **đếm trùng cumulative buckets**, không phải chỉ do màu hoặc legend.

### 13.6. Bước 6 — Lưu bối cảnh để tái hiện

~~~text
Grafana version / panel type:
Dashboard UID / panel / query refId:
Data source và UID:
Time range UTC / timezone / query step:
Scope service, route, environment, status:
Population: raw request / log entries / spans / histogram observations:
Metric family / units / le boundaries hoặc bin width:
Query/expressions/transformations:
Classic / native / summary / raw events:
Output: counts disjoint hay cumulative?:
Có sampling, retention, LIMIT, missing data?:
Tổng quan sát / count / +Inf đã đối chiếu?:
Quantile definition hoặc phương pháp ước lượng:
Kết luận và giới hạn của phép đo:
~~~

## 14. Một tình huống điều tra: p95 tăng sau rollout

Giả sử dashboard checkout báo p95 tăng từ **200 ms** lên **900 ms** sau khi triển khai. Người vận hành mở Grafana Explore và thấy nhiều request lỗi.

**Giả thuyết A:** dependency payment trở nên chậm.

**Giả thuyết B:** traffic thay đổi khiến tỷ trọng request từ endpoint nặng tăng, mặc dù độ trễ từng endpoint không đổi.

Cách kiểm chứng:

1. **Xác minh metric:** p95 được tính từ classic/native histogram của request duration nào, scope có giữ nguyên trước/sau rollout không? Dữ liệu còn đủ buckets và samples không?
2. **So sánh phân bố:** xem Heatmap theo thời gian và tổng request rate. Nếu chỉ số lượng request tăng nhưng hình dạng normalized distribution không đổi, đừng nhầm heatmap màu đậm hơn với latency tăng.
3. **Phân rã theo route:** dùng PromQL gộp by `(le,route)` nếu metric có label route và số lượng đủ:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
~~~

4. **Đối chiếu count theo route:** tăng tỷ trọng route chậm có thể khiến p95 tổng tăng dù p95 từng route gần như không đổi. Không “trung bình p95” của các routes để làm p95 chung; gộp histogram observations rồi mới tính quantile chung.
5. **Drilldown logs/traces:** chọn cùng time range, lấy trace ID hoặc một request chậm thực, xem span payment. Phải có định danh phù hợp và kiểm tra sampling để tránh suy rộng từ một trace.
6. **Đánh giá bằng chứng:** nếu nhiều traces chậm cho thấy span payment chiếm phần lớn thời lượng, H A được ủng hộ. Nếu histogram theo route ổn định nhưng traffic mix chuyển sang route nặng, H B được ủng hộ. Cả hai có thể cùng xảy ra.

**Lưu ý:** một quantile từ histogram không cho biết request nào đạt đúng con số p95. Đó là một thống kê phân bố theo cửa sổ, không phải ID của một quan sát.

## 15. Các lỗi diễn giải và truy vấn thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng/sửa |
| --- | --- | --- |
| Tổng số request từ buckets lớn hơn `_count` | Cộng các cumulative buckets | Dùng `_count` hoặc `+Inf`; chuyển sang disjoint bằng hiệu cận kề |
| Histogram trên SQL counts có hình dạng lạ | Đang tính histogram **của các số đếm**, không phải duration | Dùng raw durations, hoặc Bar chart trên pre-binned counts |
| Heatmap mọi bucket đều sáng lên khi traffic tăng | Màu biểu diễn số/tốc độ tuyệt đối | Xem total rate và cân nhắc tỷ lệ theo time window |
| p95 nhiều instances khác p95 gộp | Lấy trung bình của các p95 riêng | Gộp buckets/rates rồi tính histogram_quantile |
| p99 có số thập phân rất đẹp nhưng không đáng tin | Bucket boundaries quá thưa ở tail | Chỉnh instrumentation hoặc so với raw sampled events |
| p95 không thay đổi dù có request rất chậm | Quan sát mới không đủ làm thay đổi quantile, sampling, bucket layout | Xem distribution, count, max raw samples nếu có |
| Bucket `le="0.3"` không tồn tại | Instrument chưa có cận 300ms | Không suy được số ≤300ms chính xác chỉ từ cận khác |
| Tính threshold 300 ms thành 0.3 ms | Nhầm đơn vị seconds/milliseconds | Đọc tên metric và unit của exporter |
| Dashboard thấy No data nhưng logs vẫn có request | Scrape target lỗi, label khác, metric không instrument hoặc retention | Kiểm tra `_count`, targets, labels, datasource |
| Native histogram query không trả kết quả | Metric không phải native sample, plugin/version chưa hỗ trợ | Kiểm tra kiểu sample/metric; thử classic family nếu có |
| SQL p80 khác PromQL p80 | Khác percentile definition, window/population và approximation | Khóa cùng population/time rồi xét định nghĩa & bucket error |
| Một pod có cực nhiều request bị chìm | Trung bình percentiles theo pod hoặc histogram không weighted | Aggregate bucket counts để được trọng số quan sát |
| Log count không khớp `_count` | Mỗi request có số log khác nhau, sampling hoặc missing ingestion | So metric instrumentation với log policy, không ép bằng nhau |
| Histogram có bins âm cho duration | Raw data sai/đơn vị lỗi hoặc dùng cả quan sát giá trị âm | Kiểm tra parser, instrumentation và filters |

## 16. Bài thực hành: một tập raw, hai cách bucket và ba phân vị

### 16.1. Đề bài

Dùng **10 duration** (đơn vị giây):

~~~text
0.04, 0.07, 0.09, 0.15, 0.19, 0.24, 0.29, 0.45, 0.81, 1.40
~~~

Cận bucket: `0.1, 0.3, 1.0, +Inf`. Mười giá trị tạo thành một population hoàn chỉnh, không cần chạy Prometheus để tính trên giấy.

Thực hiện:

1. Tính số quan sát ở **mỗi khoảng rời nhau** và tổng.
2. Tính bốn **cumulative counts** ở bốn cận trên.
3. Tính số lượng và tỷ lệ request có duration **≤300 ms**.
4. Tính trung bình (mean) từ tổng duration và count.
5. Tính **p80 nearest-rank** từ raw data và một **ước lượng p80 theo buckets** dựa trên giả định đều trong khoảng chứa p80; giải thích vì sao hai con số có thể khác nhau.
6. Cho biết có thể tìm ra chính xác duration lớn nhất từ các cumulative counts hay không.
7. Nếu muốn vẽ histogram trong Grafana, chọn input gì và tránh đếm trùng như thế nào?
8. Nếu biến dashboard `service` chuyển từ checkout sang tất cả services, hãy nêu những thông tin cần kiểm tra để bảo đảm distribution vẫn có ý nghĩa.

### 16.2. Gợi ý đáp án

| Chỉ số | Kết quả |
| --- | --- |
| Bins không cộng dồn | **3, 4, 2, 1** |
| Buckets cộng dồn | **3, 7, 9, 10** |
| Tổng quan sát | **10** |
| `duration ≤ 0.3 s` | **7 request = 70%** |
| Tổng duration | **3.73 s** |
| Mean | **3.73 / 10 = 0.373 s** |
| p80 nearest-rank raw | **0.45 s** (quan sát thứ 8) |
| p80 ước lượng bằng nội suy trong `(0.3,1]` | **0.65 s** |
| Max raw duration | **1.40 s** |
| Có khôi phục max từ histogram? | **Không**; chỉ biết có một request >1.0 s |

Nếu được chạy PostgreSQL trên bảng phù hợp, đối chiếu cả `percentile_cont(0.8)` (sẽ là **0.522 s** trên tập 10 giá trị này). Phân biệt **thay đổi định nghĩa percentile** với **mất thông tin do bucketing**.

### 16.3. Thử nghiệm trên Grafana đang kết nối

Nếu có Grafana/Prometheus với histogram metrics:

1. Dùng Explore kiểm tra tên metric và labels, xác nhận có `_bucket`, `_sum`, `_count` hoặc native histogram samples. Không giả định mọi Prometheus đã có metric tên `http_request_duration_seconds`.
2. Chạy query `rate(_count[5m])` và `rate(_bucket{le="+Inf"}[5m])` với cùng scope; kiểm tra hai tốc độ gần tương đương theo semantics khi dữ liệu đầy đủ.
3. Chạy ratio `le="0.3" / _count` **chỉ khi cận 0.3 có thật**. Đặt panel Unit Percent (0.0–1.0) cho tỷ lệ raw.
4. Chạy `histogram_quantile(0.95, sum by (le,service)(rate(_bucket[5m])))` sau khi điều chỉnh metric/labels; xem đơn vị kết quả là **duration**, không phải %.
5. Dựng phân bố/heatmap với data source đã chọn, rồi xác minh có đang dùng cumulative hay disjoint bins. Nếu không có cách chuyển đổi phù hợp, dùng bảng disjoint counts từ bài giấy thay cho việc tạo một biểu đồ có ý nghĩa sai.
6. Mở logs/traces gần khoảng latency tăng để tìm request chậm; ghi rõ những tín hiệu bị sampling hoặc thiếu ID, không tuyên bố histogram xác định được request nào.

**Tiêu chí đạt:** người học giải thích được vì sao tổng cumulative counts bằng 29 nhưng tổng request chỉ bằng 10; tính đúng 70%, mean 0.373 s và p80 ví dụ; đồng thời chọn visualization phù hợp cho raw hoặc bucketed input.

## 17. Checklist trước khi lưu dashboard phân bố

- [ ] Đã định nghĩa **một observation** là gì: request, RPC, log entry, span hay giá trị đo khác.
- [ ] Đã biết input là raw values, non-cumulative counts, cumulative classic histogram hay native histogram.
- [ ] Cận bucket `le`, tính bao gồm của biên và đơn vị seconds/ms được xác nhận.
- [ ] Có bucket `+Inf`, `_count` và các nhãn/tập dữ liệu nhất quán khi dùng classic histogram.
- [ ] Không cộng cumulative bucket counts để lấy tổng quan sát.
- [ ] Query `rate()`/`increase()` có window và scrape interval đủ mẫu, không nhầm counter tích lũy với số lượng trong cửa sổ.
- [ ] `sum by (le,...)` giữ nhãn `le` khi tính classic `histogram_quantile()`.
- [ ] Không lấy trung bình p95/p99 giữa services/pods để suy phân vị chung.
- [ ] Unit của quantile/mean là duration; unit của count/rate/fraction là đơn vị tương ứng.
- [ ] SQL raw query có bị `LIMIT`/sampling không, dữ liệu row có thật mỗi request một hàng không.
- [ ] Histogram panel không đang chia bins cho chính các giá trị `_bucket`/count đã tổng hợp.
- [ ] Heatmap phân biệt time buckets, value buckets và màu là count/rate hay normalized fraction.
- [ ] Population và labels của trước/sau rollout thực sự tương thích.
- [ ] Đã xét sự thiếu dữ liệu do sampling/retention/tracing instrumentation.
- [ ] Drilldown tới log/trace cần ID hoặc exemplar thích hợp, không suy từ quantile ra ID request.
- [ ] Quy trình và kết luận có ghi **giới hạn độ chính xác** của quantiles từ bucket.

## 18. Tóm tắt các khái niệm dễ nhầm

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Raw observation** | Một giá trị/sự kiện riêng lẻ | Request R08 = 0.45 s |
| **Binned (disjoint) histogram** | Mỗi observation rơi đúng một khoảng | `(0.3,1] = 2` |
| **Cumulative bucket** | Đếm observations ≤ cận trên | `le="1" = 9` |
| **`+Inf` bucket** | Bucket bao trùm tất cả observations | `le="+Inf" = 10` |
| **`_count`** | Tổng số quan sát tích lũy của classic histogram | 10 sau một batch |
| **`_sum`** | Tổng giá trị quan sát tích lũy | 3.73 s |
| **Histogram quantile** | Ước lượng phân vị từ buckets | p80 ≈ 0.65 s trong ví dụ |
| **Raw percentile** | Phân vị tính trên từng giá trị thô theo quy tắc cụ thể | Nearest-rank p80 = 0.45 s |
| **Grafana Histogram** | Visualization tạo/hiển thị phân bố theo bins | Tần suất duration trong khoảng |
| **Grafana Heatmap** | Visualization của phân bố theo thời gian và khoảng giá trị | Latency buckets theo mỗi 5 phút |
| **Tempo trace** | Quan sát một giao dịch/spans được thu thập | Duration và nguyên nhân của một request |
| **Exemplar** | Một ví dụ được liên kết với metric, thường tới trace ID nếu hỗ trợ | Dẫn từ điểm metric tới trace |

**Kết luận:** raw observations trả lời “giá trị nào đã xảy ra với **sự kiện cụ thể**?”, còn histogram đã gom bucket trả lời “**bao nhiêu quan sát** thuộc một khoảng hoặc nằm dưới một cận”. Cumulative buckets không phải các khoảng rời nhau; quantile từ histogram là **ước lượng**; và bản thân Grafana không thể khôi phục chi tiết đã bị loại bỏ trong quá trình tổng hợp. Một dashboard phân bố tốt cần nêu rõ nguồn, bin edges, đơn vị, population, time window và giới hạn suy luận.

## 19. Tài liệu tham khảo chính thức

- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Prometheus — Query functions (`histogram_quantile`, `histogram_count`, `histogram_sum`, `histogram_avg`): https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Native histograms (concepts/specification and compatibility): https://prometheus.io/docs/specs/native_histograms/
- Grafana — Histogram visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/histogram/
- Grafana — Heatmap visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/
- Grafana — Time series visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source and LogQL: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source and traces: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — PostgreSQL query editor: https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/

Các liên kết `latest` có thể mô tả tính năng mới hơn bản đang chạy. Khi sử dụng native histograms, Heatmap pre-bucketed data, SQL macros hoặc LogQL unwrapped metrics, hãy kiểm chứng **version, schema và query result thật** trước khi áp dụng cho dashboard sản xuất.

