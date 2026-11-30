# Counter, gauge, histogram và cách đọc tốc độ thay đổi

Hệ thống quan sát thường thu thập các chỉ số (metrics) để trả lời những câu hỏi như: dịch vụ đang xử lý bao nhiêu yêu cầu mỗi giây, có bao nhiêu kết nối đang mở, hàng đợi đang dài đến mức nào và 95% yêu cầu hoàn tất trong bao lâu. Muốn đọc đúng các chỉ số này, cần hiểu loại dữ liệu mà metric biểu diễn.

Ba loại metric phổ biến là **counter**, **gauge** và **histogram**. Counter ghi nhận tổng tích lũy của sự kiện; gauge biểu diễn một giá trị có thể tăng hoặc giảm; histogram mô tả phân bố của nhiều lần đo. Chọn sai loại metric hoặc dùng sai phép tính có thể tạo ra biểu đồ gây hiểu nhầm, cảnh báo sai và quyết định vận hành không chính xác.

## 1. Metric và time series

Metric là một phép đo có tên, đơn vị và ý nghĩa xác định. Hệ thống thu thập metric theo thời gian, tạo thành một **time series** (chuỗi thời gian). Một chuỗi thường được nhận diện bởi tên metric cùng tập nhãn (labels) của nó.

Ví dụ, metric `http_requests_total` có thể được chia theo dịch vụ và mã trạng thái:

```text
http_requests_total{service="checkout", status="200"}  1250
http_requests_total{service="checkout", status="500"}    12
http_requests_total{service="catalog",  status="200"}  4870
```

Mỗi tổ hợp nhãn là một chuỗi riêng. Các điểm dữ liệu được ghi nhận tại những thời điểm khác nhau, chẳng hạn mỗi 15 giây. Nhìn một điểm đơn lẻ thường chưa đủ để hiểu tình trạng hệ thống; ta cần xem cách giá trị thay đổi theo thời gian và kết hợp với loại metric.

Các ví dụ truy vấn trong bài dùng cú pháp Prometheus/PromQL. Tên hàm hoặc cách lưu trữ có thể khác ở nền tảng quan sát khác, nhưng ý nghĩa của counter, gauge và histogram vẫn là nền tảng chung.

## 2. Counter: đếm tổng tích lũy

**Counter** là metric biểu diễn một tổng tích lũy chỉ tăng trong suốt vòng đời của nó, hoặc được đặt lại khi ứng dụng khởi động lại hay khi bộ đếm được khởi tạo lại. Counter phù hợp để đếm những sự kiện xảy ra theo thời gian.

Ví dụ:

- Tổng số yêu cầu HTTP đã nhận.
- Tổng số lỗi đã phát sinh.
- Tổng số byte đã gửi hoặc nhận.
- Tổng số tác vụ đã hoàn thành.
- Tổng số lần thử kết nối tới dịch vụ khác.

Tên counter thường có hậu tố `_total` trong quy ước Prometheus, ví dụ `http_requests_total` hoặc `jobs_completed_total`.

Giả sử một tiến trình ghi nhận số yêu cầu như sau:

| Thời điểm | Giá trị counter |
| --- | ---: |
| 10:00:00 | 1.000 |
| 10:00:15 | 1.075 |
| 10:00:30 | 1.160 |
| 10:00:45 | 1.240 |

Trong 45 giây, counter tăng từ 1.000 lên 1.240, tức có thêm 240 yêu cầu. Tuy nhiên, giá trị 1.240 tự nó không cho biết hệ thống đang xử lý nhanh hay chậm. Để biết tốc độ, cần tính mức tăng theo thời gian.

### Counter reset khi tiến trình khởi động lại

Counter trong bộ nhớ của một tiến trình thường bắt đầu lại từ 0 khi tiến trình khởi động lại. Ví dụ:

| Thời điểm | Giá trị counter | Diễn giải |
| --- | ---: | --- |
| 10:00:00 | 1.000 | Tiến trình đang chạy. |
| 10:00:15 | 1.075 | Có thêm 75 sự kiện. |
| 10:00:30 | 0 | Tiến trình vừa khởi động lại, counter reset. |
| 10:00:45 | 40 | Có thêm 40 sự kiện sau khi khởi động. |

Việc giá trị giảm từ 1.075 xuống 0 không có nghĩa đã xảy ra sự kiện âm. Đó là dấu hiệu reset. Các hàm như `rate()` và `increase()` trong Prometheus được thiết kế để nhận diện counter reset trong chuỗi mẫu và ước lượng mức tăng tương ứng.

Không nên tự lấy giá trị hiện tại trừ giá trị trước đó rồi coi kết quả âm là tốc độ âm. Cũng không nên cộng các giá trị counter thô từ nhiều tiến trình nếu muốn đo tổng sự kiện trong một khoảng thời gian; trước hết cần tính tốc độ hoặc mức tăng trên từng chuỗi, rồi mới tổng hợp.

## 3. Rate: đọc tốc độ thay đổi của counter

**Rate** biểu diễn mức tăng trung bình trên một đơn vị thời gian. Với counter, cách đọc thường gặp là số sự kiện mỗi giây.

Nếu counter tăng từ 1.000 lên 1.240 trong 45 giây, tốc độ trung bình đơn giản là:

\[
\text{rate} = \frac{1240 - 1000}{45}
= \frac{240}{45}
\approx 5.33\ \text{yêu cầu/giây}
\]

Trong PromQL:

```promql
rate(http_requests_total[5m])
```

Truy vấn này ước lượng số yêu cầu mỗi giây dựa trên các mẫu counter trong 5 phút gần nhất. `rate()` có xử lý counter reset và điều chỉnh theo ranh giới cửa sổ dựa trên các mẫu có sẵn; vì vậy kết quả có thể khác phép trừ hai điểm đầu-cuối đơn giản.

### `rate()`, `increase()` và `irate()`

| Hàm | Ý nghĩa | Khi nào hữu ích |
| --- | --- | --- |
| `rate(counter[5m])` | Tốc độ tăng trung bình mỗi giây trong cửa sổ | Dashboard và cảnh báo cần xu hướng tương đối ổn định. |
| `increase(counter[5m])` | Mức tăng ước lượng trong toàn bộ cửa sổ | Trả lời có bao nhiêu sự kiện xảy ra trong khoảng thời gian. |
| `irate(counter[5m])` | Tốc độ dựa trên hai mẫu mới nhất trong cửa sổ | Quan sát biến động rất gần hiện tại; dễ dao động hơn. |

Ví dụ, nếu `rate(http_requests_total[5m])` bằng 20, có thể đọc là hệ thống nhận trung bình khoảng 20 yêu cầu mỗi giây trong cửa sổ 5 phút. Nếu `increase(http_requests_total[5m])` bằng 6.000, có thể đọc là counter tăng khoảng 6.000 yêu cầu trong 5 phút.

`rate()` thường phù hợp hơn cho cảnh báo vì làm mượt biến động ngắn. `irate()` phản ứng nhanh với thay đổi gần nhất nhưng dễ tạo biểu đồ gập ghềnh nếu tải không đều. `increase()` hữu ích khi muốn diễn giải theo tổng sự kiện trong một khoảng, nhưng kết quả là ước lượng dựa trên mẫu và có thể là số thập phân.

### Chọn cửa sổ thời gian

Cửa sổ `[5m]` không phải con số bắt buộc. Cửa sổ quá ngắn có thể có quá ít mẫu, tạo kết quả nhiễu hoặc không đủ dữ liệu. Cửa sổ quá dài làm đường biểu diễn mượt hơn nhưng phản ứng chậm với sự cố mới.

Hãy xét chu kỳ scrape, độ biến động của tải và mục tiêu sử dụng. Với hệ thống scrape mỗi 15 giây, cửa sổ 5 phút chứa nhiều mẫu để ước lượng xu hướng. Nếu cần phát hiện thay đổi nhanh, có thể chọn cửa sổ ngắn hơn nhưng phải chấp nhận độ nhiễu và bảo đảm đủ mẫu.

## 4. Tổng hợp counter từ nhiều instance

Một dịch vụ có thể chạy nhiều bản sao. Mỗi instance có chuỗi counter riêng, ví dụ:

```text
http_requests_total{instance="app-1"}  1200
http_requests_total{instance="app-2"}   900
http_requests_total{instance="app-3"}  1500
```

Để đo tổng tốc độ yêu cầu của dịch vụ, trong PromQL nên tính `rate()` trên từng chuỗi trước, sau đó cộng các tốc độ:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Thứ tự này quan trọng vì từng instance có thể reset độc lập. Nếu cộng counter thô trước rồi mới tính chênh lệch, reset của một instance có thể che khuất mức tăng của instance khác hoặc tạo ra mức tăng sai.

Có thể giữ lại nhãn `status` để xem tốc độ theo mã trạng thái:

```promql
sum by (service, status) (
  rate(http_requests_total[5m])
)
```

Để tính tỷ lệ lỗi 5xx trên tổng yêu cầu:

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Kết quả là tỷ lệ từ 0 đến 1; nhân với 100 nếu muốn hiển thị phần trăm. Cần bảo đảm cả tử số và mẫu số cùng phạm vi dịch vụ, thời gian và định nghĩa yêu cầu.

## 5. Gauge: giá trị có thể tăng hoặc giảm

**Gauge** biểu diễn giá trị hiện tại có thể tăng, giảm hoặc giữ nguyên. Gauge phù hợp với trạng thái tại một thời điểm, không phải tổng sự kiện tích lũy.

Ví dụ:

- Số kết nối đang mở.
- Số tác vụ hiện nằm trong hàng đợi.
- Mức sử dụng bộ nhớ hiện tại.
- Nhiệt độ CPU.
- Số worker đang hoạt động.
- Dung lượng đĩa còn trống.

Ví dụ về số kết nối đang mở:

| Thời điểm | Gauge `active_connections` |
| --- | ---: |
| 10:00:00 | 120 |
| 10:00:15 | 145 |
| 10:00:30 | 98 |
| 10:00:45 | 110 |

Gauge có thể tăng từ 120 lên 145 rồi giảm xuống 98. Đây là hành vi bình thường của giá trị trạng thái.

### Đọc gauge đúng cách

Gauge thường được hiển thị trực tiếp để biết giá trị hiện tại. Có thể dùng các phép tổng hợp theo thời gian như:

```promql
avg_over_time(active_connections[5m])
max_over_time(queue_depth[15m])
min_over_time(free_disk_bytes[1h])
```

- `avg_over_time()` cho biết giá trị trung bình của các mẫu trong cửa sổ.
- `max_over_time()` cho biết mức cao nhất đã quan sát trong cửa sổ.
- `min_over_time()` cho biết mức thấp nhất đã quan sát trong cửa sổ.

Nếu cần xem xu hướng tăng/giảm của gauge, có thể dùng phép đạo hàm như `deriv()` với chuỗi gauge phù hợp. Tuy nhiên, không nên áp dụng `rate()` cho gauge chỉ vì muốn có một con số “mỗi giây”; `rate()` được thiết kế cho counter và giả định giá trị không giảm trừ khi reset.

Ví dụ, số kết nối đang mở giảm từ 200 xuống 100 là trạng thái giảm 100 kết nối, không phải counter reset. Nếu dùng `rate()` cho gauge này, hệ thống có thể diễn giải sai phần giảm như một lần reset và tạo kết quả không phản ánh ý nghĩa của gauge.

## 6. Histogram: mô tả phân bố của nhiều lần đo

**Histogram** gom nhiều giá trị đo thành các khoảng (buckets), đồng thời theo dõi tổng số quan sát và tổng giá trị. Histogram hữu ích khi cần hiểu phân bố độ trễ, kích thước phản hồi, thời gian xử lý hoặc kích thước tác vụ.

Ví dụ, dịch vụ đo thời gian xử lý yêu cầu bằng giây. Một histogram có thể định nghĩa các ngưỡng bucket:

```text
0.1 giây
0.25 giây
0.5 giây
1 giây
+Inf
```

Với histogram cổ điển của Prometheus, mỗi quan sát được cộng vào mọi bucket có giới hạn trên lớn hơn hoặc bằng giá trị quan sát. Vì vậy, bucket là **tích lũy**: bucket `le="0.5"` đếm số quan sát nhỏ hơn hoặc bằng 0,5 giây, bao gồm cả những quan sát đã nằm trong bucket 0,1 và 0,25 giây.

Prometheus thường xuất ra các chuỗi:

- `http_request_duration_seconds_bucket{le="..."}`: số quan sát nằm dưới hoặc bằng ngưỡng bucket.
- `http_request_duration_seconds_count`: tổng số quan sát.
- `http_request_duration_seconds_sum`: tổng các giá trị đã quan sát.

Bucket `le="+Inf"` chứa tất cả quan sát và thường bằng `_count`.

### Ví dụ đọc bucket

Giả sử trong một khoảng có 100 yêu cầu với số liệu histogram:

| Bucket giới hạn trên | Số quan sát tích lũy |
| ---: | ---: |
| `le="0.1"` giây | 20 |
| `le="0.25"` giây | 55 |
| `le="0.5"` giây | 85 |
| `le="1"` giây | 98 |
| `le="+Inf"` | 100 |

Có thể diễn giải:

- 20 yêu cầu hoàn tất trong tối đa 0,1 giây.
- 55 yêu cầu hoàn tất trong tối đa 0,25 giây; con số này đã bao gồm 20 yêu cầu ở bucket trước.
- 85 yêu cầu hoàn tất trong tối đa 0,5 giây.
- 98 yêu cầu hoàn tất trong tối đa 1 giây.
- 2 yêu cầu mất hơn 1 giây.

Không cộng các bucket tích lũy với nhau để tính tổng, vì một quan sát được tính trong nhiều bucket. Tổng số quan sát là giá trị ở bucket `+Inf` hoặc `_count`.

## 7. Đọc trung bình và percentile từ histogram

Nếu histogram ghi nhận thời gian xử lý không âm, có thể ước lượng thời gian trung bình bằng tổng thời gian chia tổng số yêu cầu:

\[
\text{average} = \frac{\text{sum of observations}}{\text{count of observations}}
\]

Trong PromQL, tốc độ trung bình của thời gian xử lý trong 5 phút có thể tính như sau:

```promql
rate(http_request_duration_seconds_sum[5m])
/
rate(http_request_duration_seconds_count[5m])
```

Tử số có đơn vị giây mỗi giây; mẫu số có đơn vị yêu cầu mỗi giây. Tỷ số có đơn vị giây mỗi yêu cầu.

### Percentile và p95

**Percentile thứ p** là ngưỡng mà khoảng p phần trăm số quan sát nằm ở hoặc dưới ngưỡng đó. Ví dụ, p95 là giá trị mà khoảng 95% yêu cầu có thời gian xử lý không vượt quá.

Với histogram cổ điển trong Prometheus, có thể ước lượng p95 bằng:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`rate()` được tính trên từng chuỗi bucket trước, sau đó các bucket được cộng theo `service` và `le`. Giữ nhãn `le` là cần thiết để hàm phân vị biết các ranh giới bucket.

Giả sử 85% quan sát không quá 0,5 giây và 98% không quá 1 giây. p95 nằm trong khoảng trên 0,5 giây đến 1 giây. Histogram chỉ lưu số đếm theo bucket, nên p95 được nội suy theo giả định của thuật toán; nó không nhất thiết bằng thời gian của một yêu cầu thực tế.

Độ chính xác của percentile phụ thuộc cách chọn bucket. Nếu cần quan sát rõ vùng 0,5–1 giây, nên có thêm các ngưỡng phù hợp trong vùng đó. Bucket quá thưa khiến ước lượng percentile kém chính xác; quá nhiều bucket làm tăng số chuỗi và chi phí lưu trữ.

Histogram cổ điển và native histogram có cách biểu diễn khác nhau. Các ví dụ `_bucket`, `_count`, `_sum` và `le` trong bài mô tả histogram cổ điển; khi dùng native histogram hoặc nền tảng khác, cần theo cú pháp và ngữ nghĩa truy vấn tương ứng.

## 8. Chọn đúng loại metric cho câu hỏi

| Câu hỏi cần trả lời | Loại metric phù hợp | Ví dụ |
| --- | --- | --- |
| Đã nhận tổng cộng bao nhiêu yêu cầu? | Counter | `http_requests_total` |
| Hiện có bao nhiêu kết nối đang mở? | Gauge | `active_connections` |
| Tốc độ yêu cầu hiện tại là bao nhiêu? | Counter + `rate()` | `rate(http_requests_total[5m])` |
| Hàng đợi đã từng dài tối đa bao nhiêu? | Gauge + `max_over_time()` | `max_over_time(queue_depth[15m])` |
| p95 thời gian xử lý là bao nhiêu? | Histogram + quantile | `histogram_quantile(...)` |
| Tổng byte đã gửi trong 10 phút? | Counter + `increase()` | `increase(bytes_sent_total[10m])` |

Một lỗi phổ biến là dùng counter cho trạng thái hiện tại hoặc dùng gauge cho tổng sự kiện. Ví dụ, `active_connections_total` thường là tên gây nhầm nếu giá trị thực tế tăng khi mở kết nối và giảm khi đóng kết nối; đây là gauge và nên đặt tên như `active_connections`.

Ngược lại, số lượng yêu cầu đã xử lý từ khi tiến trình khởi động là counter, kể cả khi ứng dụng có thể xử lý nhiều yêu cầu cùng lúc. Tốc độ xử lý được suy ra bằng `rate()` chứ không cần biến bộ đếm thành gauge.

## 9. Đơn vị, tên và nhãn của metric

Metric cần có tên và đơn vị rõ ràng. Ví dụ:

- `process_resident_memory_bytes`: bộ nhớ resident, đơn vị byte.
- `http_request_duration_seconds`: thời gian xử lý, đơn vị giây.
- `network_transmit_bytes_total`: tổng byte đã truyền.
- `queue_depth`: số phần tử hiện có trong hàng đợi.

Trong Prometheus, tên metric thường thể hiện đơn vị ở hậu tố như `_seconds`, `_bytes` và `_total`. Không nên trộn nhiều đơn vị trong cùng một metric hoặc đặt tên mơ hồ như `duration` mà không cho biết đơn vị.

Nhãn giúp chia nhỏ dữ liệu theo các chiều hữu ích như `service`, `method`, `status` hoặc `region`. Tuy nhiên, mỗi tổ hợp nhãn tạo một time series riêng. Nếu nhãn có quá nhiều giá trị khác nhau, **cardinality** tăng cao và làm tăng chi phí RAM, CPU, lưu trữ và truy vấn.

Tránh dùng các giá trị có độ đa dạng gần như không giới hạn làm nhãn, chẳng hạn:

- `user_id` hoặc `session_id`.
- `request_id` hoặc trace ID.
- URL đầy đủ có ID tài nguyên hoặc query string tùy ý.
- Nội dung lỗi tự do hoặc tên tệp do người dùng cung cấp.

Thay vào đó, dùng nhãn có tập giá trị giới hạn như `route="/orders/{id}"`, `status="2xx"` hoặc `method="GET"`, tùy nhu cầu phân tích. Thông tin định danh từng request thường phù hợp với log hoặc trace hơn là metric có nhãn cardinality cao.

## 10. Chọn bucket cho histogram

Bucket nên phản ánh ngưỡng có ý nghĩa với người dùng và mục tiêu dịch vụ. Nếu mục tiêu là 95% yêu cầu hoàn tất trong 300 ms, các ngưỡng quanh 0,3 giây cần đủ chi tiết để nhận ra sự thay đổi.

Một tập bucket ví dụ cho thời gian phản hồi:

```text
0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2.5, 5, +Inf (giây)
```

Không nên sao chép máy móc tập bucket này cho mọi dịch vụ. API nội bộ, tác vụ nền và truy vấn cơ sở dữ liệu có phân bố thời gian khác nhau. Hãy chọn bucket theo dữ liệu thực tế và ngưỡng vận hành cần quan sát.

Bucket phải bao phủ cả vùng giá trị bình thường lẫn vùng chậm bất thường. Nếu hầu hết yêu cầu nằm dưới bucket nhỏ nhất hoặc trên bucket lớn nhất hữu hạn, histogram sẽ cung cấp ít thông tin ở vùng cần quan sát.

## 11. Đọc biểu đồ và cảnh báo một cách thận trọng

Một biểu đồ counter thô thường chỉ tăng theo thời gian nên ít hữu ích để nhìn tải tức thời. Biểu đồ `rate()` cho thấy tốc độ sự kiện, còn `increase()` cho thấy tổng mức tăng trong một cửa sổ.

Gauge cho biết trạng thái hiện tại, nhưng một giá trị trung bình có thể che khuất đỉnh ngắn. Ví dụ, hàng đợi trung bình 20 phần tử trong 5 phút vẫn có thể từng tăng lên 500. Với tài nguyên dễ cạn, nên xem thêm max, percentile hoặc thời gian duy trì trên ngưỡng.

Histogram giúp nhìn phân bố, nhưng p95 có thể che giấu 5% yêu cầu chậm nhất. Khi vận hành dịch vụ, nên kết hợp p50, p95, p99, throughput và tỷ lệ lỗi. Một dịch vụ có p95 ổn định nhưng số yêu cầu tăng đột biến vẫn có thể quá tải ở một thành phần khác.

Khi thiết kế cảnh báo:

- Dùng `rate()` trên counter để cảnh báo tốc độ lỗi hoặc lưu lượng.
- Dùng gauge để cảnh báo trạng thái như bộ nhớ còn trống hoặc hàng đợi vượt ngưỡng.
- Dùng histogram để cảnh báo phân vị độ trễ hoặc tỷ lệ quan sát vượt một ngưỡng bucket.
- Chọn cửa sổ đủ dài để giảm nhiễu nhưng đủ ngắn để phát hiện sự cố trong thời gian chấp nhận được.
- Kết hợp thời gian duy trì điều kiện (for duration) để tránh cảnh báo chỉ do một mẫu bất thường, nếu phù hợp với mục tiêu vận hành.

Không nên cảnh báo chỉ vì counter có giá trị lớn. Một counter lớn có thể chỉ cho biết dịch vụ đã chạy lâu; điều cần quan tâm thường là tốc độ tăng, tỷ lệ lỗi hoặc thay đổi so với mức nền.

## 12. Ví dụ tổng hợp: quan sát một API

Giả sử một API xuất ra ba metric:

```text
http_requests_total{service="orders", status="200"}
http_requests_total{service="orders", status="500"}
active_connections{service="orders"}
http_request_duration_seconds_bucket{service="orders", le="..."}
```

Ta có thể trả lời các câu hỏi vận hành như sau:

**API nhận bao nhiêu yêu cầu mỗi giây?**

```promql
sum by (service) (rate(http_requests_total[5m]))
```

**Tỷ lệ phản hồi 5xx là bao nhiêu?**

```promql
sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
/
sum by (service) (rate(http_requests_total[5m]))
```

**Hiện có bao nhiêu kết nối đang mở?**

```promql
active_connections
```

**p95 thời gian xử lý trong 5 phút là bao nhiêu?**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Ba loại metric bổ sung cho nhau: counter cho biết thông lượng và lỗi, gauge cho biết tải đang tồn tại, histogram cho biết phân bố thời gian xử lý. Kết hợp chúng giúp phân biệt tình huống lưu lượng tăng, kết nối bị dồn ứ hay một phần yêu cầu trở nên chậm.

## Ghi nhớ

- Counter là tổng tích lũy tăng theo thời gian và có thể reset khi tiến trình khởi động lại; dùng `rate()` hoặc `increase()` để đọc mức tăng trong một cửa sổ.
- Gauge biểu diễn trạng thái có thể tăng hoặc giảm; thường đọc trực tiếp hoặc dùng các phép tổng hợp theo thời gian như average, min và max.
- Histogram gom nhiều lần đo vào các bucket, đồng thời lưu count và sum; bucket cổ điển của Prometheus là bucket tích lũy.
- `rate()` tính trên từng chuỗi counter trước khi tổng hợp để xử lý reset độc lập giữa các instance.
- Percentile từ histogram là ước lượng phụ thuộc ranh giới bucket; chọn bucket quanh ngưỡng vận hành quan trọng.
- Tên metric, đơn vị và nhãn phải rõ ràng; tránh nhãn cardinality cao như user ID, request ID hoặc URL tùy ý.
- Hãy chọn loại metric theo câu hỏi cần trả lời và đọc biểu đồ trong ngữ cảnh tải, lỗi, thời gian và trạng thái hệ thống.
