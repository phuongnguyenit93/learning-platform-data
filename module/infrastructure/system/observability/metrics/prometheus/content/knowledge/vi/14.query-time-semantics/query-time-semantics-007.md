# Dùng offset và toán tử @ để xem hoặc so sánh dữ liệu ở thời điểm khác

## 1. Vì sao thời điểm đánh giá quan trọng trong PromQL?

Khi mở dashboard Grafana và chọn “Last 6 hours”, bạn thường nghĩ Prometheus chỉ lấy dữ liệu của sáu giờ vừa qua. Nhưng trong PromQL có hai khái niệm khác nhau:

- **Thời điểm đánh giá biểu thức (*evaluation time*)**: thời điểm mà Prometheus tính một kết quả truy vấn, ví dụ 10:00 hoặc 10:05.
- **Thời điểm dữ liệu được truy xuất (*data selection time*)**: mốc thời gian hoặc khoảng thời gian của các mẫu được chọn để đưa vào phép tính.

Theo mặc định, hai khái niệm gắn với nhau: ở mỗi bước của biểu đồ, Prometheus chọn các mẫu gần thời điểm đánh giá đó. Tuy nhiên, khi cần xem giá trị của hôm qua, so sánh lưu lượng với một tuần trước hoặc cố định biểu đồ tại một mốc lịch sử, bạn cần chủ động thay **mốc chọn dữ liệu** bằng:

- Modifier `offset`: dịch mốc chọn mẫu về trước hoặc về sau một **khoảng thời gian tương đối**.
- Modifier `@`: neo mốc chọn mẫu tại một **thời điểm tuyệt đối** hoặc tại biên `start()`/`end()` của truy vấn.

Bài thuộc chương **Thời gian truy vấn** trong module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức này nối tiếp việc vận hành Prometheus từ scrape, service discovery, relabeling, thiết kế nhãn đến truy vấn PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Trong vận hành, so sánh sai mốc thời gian có thể khiến bạn đánh giá nhầm tác động của một bản triển khai hoặc viết cảnh báo lệch so với SLO.

### Sau bài học, bạn có thể

1. Giải thích cách Prometheus đọc mẫu ở thời điểm T và các cửa sổ dữ liệu của range selector.
2. Viết `offset 5m`, `offset 1d`, `offset 1w`, kể cả trường hợp `offset -5m` khi thực sự cần.
3. Dùng toán tử `@ <Unix timestamp>` để tái hiện dữ liệu ở một mốc đã biết.
4. Dùng `@ start()` và `@ end()` đúng trong range query, không lẫn với biến đổi trục X.
5. Hiểu khi kết hợp `offset` và `@`, cũng như giới hạn cú pháp của hai modifier.
6. So sánh request rate, tỷ lệ lỗi, độ trễ theo các cửa sổ hiện tại và lịch sử.
7. Phân biệt dữ liệu cũ, dữ liệu thiếu, lookback delta, staleness và chuỗi đã thay nhãn.
8. Kiểm thử truy vấn trên Prometheus/Grafana trước khi đưa vào dashboard hoặc alert.

## 2. Nền tảng: instant query, range query và cửa sổ dữ liệu

### 2.1. Instant query đánh giá ở một thời điểm

Giả sử bạn chạy:

~~~promql
up{job="checkout"}
~~~

trên giao diện Prometheus và thời điểm đánh giá là **10:00:00**. Prometheus tìm mẫu `up` gần nhất đủ điều kiện tại hoặc trước mốc 10:00:00 cho mỗi series.

Trong trường hợp mặc định, một *instant vector selector* tìm mẫu gần nhất trong **lookback delta** (thường 5 phút, có thể thay đổi bằng cấu hình), đồng thời tuân theo quy tắc staleness. Đây không phải phép nội suy giá trị giữa hai lần scrape.

Một chuỗi có các mẫu:

~~~text
09:59:20  up=1
09:59:35  up=1
09:59:50  up=1
10:00:05  up=0
~~~

Ở mốc 10:00:00, instant selector bình thường sẽ chọn mẫu **09:59:50**, giá trị **1**; mẫu lúc 10:00:05 nằm trong tương lai của thời điểm đánh giá nên chưa được dùng.

### 2.2. Range vector selector lấy một khoảng lịch sử

Ví dụ:

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

Khi đánh giá ở **10:00**, range selector `[5m]` lấy các mẫu trong **cửa sổ 5 phút kết thúc tại 10:00**. Hàm `rate()` dùng các mẫu này để ước tính tốc độ tăng counter trên giây, có xử lý reset và ngoại suy ở biên cửa sổ theo thuật toán của Prometheus.

Điều này khác với:

~~~promql
http_requests_total{job="checkout"}
~~~

vốn chỉ lấy một mẫu gần nhất theo lookback cho mỗi series.

### 2.3. Range query là nhiều lần đánh giá theo một trục thời gian

Một truy vấn dùng API `/api/v1/query_range` hoặc dashboard Grafana thường đánh giá **cùng một biểu thức ở nhiều mốc**:

~~~text
Thời gian của biểu đồ: 09:00 ---- 09:05 ---- 09:10 ---- ... ---- 10:00
                       eval T1    eval T2    eval T3             eval Tn
~~~

Tại mỗi bước, biểu thức lại được tính. Kết quả có timestamp theo **mốc đánh giá từng bước**, dù selector trong biểu thức có thể đọc dữ liệu ở thời điểm khác bằng `offset` hoặc `@`. Sự phân biệt này là chìa khóa để không hiểu nhầm đồ thị.

## 3. Modifier `offset`: dịch cửa sổ đọc dữ liệu tương đối

### 3.1. Cú pháp cơ bản

~~~promql
# Đọc giá trị hiện tại của từng series.
up{job="checkout"}

# Đọc giá trị của từng series tại mốc lùi 5 phút.
up{job="checkout"} offset 5m

# Đọc tốc độ của cửa sổ 5 phút kết thúc cách đây 1 giờ.
rate(http_requests_total{job="checkout"}[5m] offset 1h)

# Đọc tốc độ của cửa sổ tương ứng cách đây một tuần.
rate(http_requests_total{job="checkout"}[5m] offset 1w)
~~~

Đơn vị khoảng thời gian thường dùng trong PromQL gồm `ms`, `s`, `m`, `h`, `d`, `w`, `y`. `d` và `w` là **khoảng thời gian cố định**, không phải thuật toán chọn “ngày làm việc trước” hoặc “cùng giờ theo lịch địa phương” có xét DST.

### 3.2. Điều gì xảy ra với mốc T?

Nếu biểu thức được đánh giá lúc 10:00:

| Biểu thức | Mốc/khoảng dữ liệu được chọn |
| --- | --- |
| `up` | Gần 10:00, theo lookback |
| `up offset 5m` | Gần 09:55, theo lookback |
| `up offset 1h` | Gần 09:00, theo lookback |
| `rate(requests_total[5m])` | Cửa sổ kết thúc 10:00 |
| `rate(requests_total[5m] offset 1h)` | Cửa sổ kết thúc 09:00, xấp xỉ 08:55–09:00 |
| `rate(requests_total[1h] offset 1d)` | Cửa sổ một giờ kết thúc khoảng 10:00 hôm qua |

~~~mermaid
flowchart TB
    T["Evaluation time T = 10:00"]
    A["requests_total[5m]<br/>09:55 → 10:00"]
    B["requests_total[5m] offset 1h<br/>08:55 → 09:00"]
    C["requests_total[1h] offset 1d<br/>09:00 → 10:00 của hôm trước"]
    T --> A
    T --> B
    T --> C
~~~

Sơ đồ thể hiện **vị trí cửa sổ**. Khoảng selector có quy tắc biên riêng của Prometheus; không nên dựa vào việc nhất định có mẫu đúng ở hai thời điểm biên.

### 3.3. `offset` không kéo dữ liệu quá khứ về TSDB hiện tại

Prometheus **không sao chép hoặc ghi lại dữ liệu lịch sử** chỉ vì bạn chạy truy vấn có `offset`. Modifier chỉ đổi **mốc thời gian được đọc** trong quá trình tính truy vấn.

Hệ quả:

- Dữ liệu quá khứ phải còn trong TSDB hoặc remote backend mà datasource đang truy vấn.
- Nếu dữ liệu đã hết retention, `offset 30d` có thể trả kết quả trống.
- Nếu có thay đổi schema nhãn trong tuần trước, kết quả hiện tại và kết quả có `offset 1w` có thể thuộc các label sets khác nhau.
- Việc thêm `offset` không thay đổi thời gian thực của một sự kiện hay thời điểm scrape ban đầu.

### 3.4. Đặt `offset` đúng vị trí cú pháp

Modifier `offset` được gắn trực tiếp với **instant vector selector, range vector selector hoặc subquery**, không đặt tùy ý phía sau một lời gọi hàm đã hoàn chỉnh.

~~~promql
# Đúng:
http_requests_total{job="checkout"} offset 1h

# Đúng:
rate(http_requests_total{job="checkout"}[5m] offset 1h)

# Đúng: dịch cửa sổ của range vector, sau đó mới tính rate.
sum by (service) (
  rate(http_requests_total[5m] offset 1d)
)

# Sai (không phải vị trí offset hợp lệ của biểu thức hàm):
# rate(http_requests_total[5m]) offset 1h
# sum(rate(http_requests_total[5m])) offset 1d
~~~

Muốn dịch **toàn bộ kết quả một biểu thức tính toán**, bạn có thể cần **subquery** hoặc phải đặt modifier trên các selector đầu vào tương ứng; không thể chuyển `offset` ra sau một biểu thức tùy ý rồi kỳ vọng nó dịch mọi phần.

### 3.5. Offset âm: đọc dữ liệu sau mốc đánh giá

PromQL hỗ trợ `offset` âm:

~~~promql
up{job="checkout"} offset -5m
~~~

Nó đọc tại mốc **T + 5 phút** thay vì T − 5 phút. Điều này hữu ích khi **đánh giá một mốc trong quá khứ** và muốn xem dữ liệu ở một mốc muộn hơn để đối chiếu trước/sau.

Ví dụ: đánh giá tại 09:00 và `offset -5m` sẽ đọc gần 09:05, miễn là dữ liệu 09:05 đã tồn tại trong backend.

Nếu bạn truy vấn “ngay bây giờ” với `offset -5m`, mốc đọc sẽ ở **tương lai so với hiện tại**, nên thông thường không có sample. Đây không phải cách dự báo; Prometheus không sinh dữ liệu tương lai.

## 4. Toán tử `@`: neo truy vấn tại thời điểm tuyệt đối

### 4.1. Cú pháp mốc Unix timestamp

`@` cho phép chỉ định **thời điểm truy xuất dữ liệu**, tính theo **Unix timestamp bằng giây**. Ví dụ:

~~~promql
# Thời điểm 2024-01-01 00:00:00 UTC.
up{job="checkout"} @ 1704067200

# Tốc độ request trong 5 phút kết thúc ở mốc đó.
rate(http_requests_total{job="checkout"}[5m] @ 1704067200)
~~~

Timestamp có thể là số giây có phần thập phân. **Không đưa mili-giây** từ JavaScript `Date.now()` trực tiếp vào `@`: giá trị đó lớn hơn Unix seconds đúng **1.000 lần**.

Ví dụ chuyển từ epoch milliseconds trong JavaScript:

~~~javascript
const timestampSeconds = Math.floor(Date.now() / 1000);
~~~

Ở đây code là ví dụ tính timestamp; muốn tái hiện dữ liệu, bạn thường sử dụng một timestamp **cố định đã ghi lại** thay vì lấy `Date.now()` mỗi lần chạy.

### 4.2. Khác gì so với chọn Time trong giao diện?

Nếu bạn chạy instant query:

~~~promql
up{job="checkout"}
~~~

và cấu hình thời điểm đánh giá của API/UI thành 2024-01-01 00:00 UTC, toàn bộ biểu thức được tính ở mốc đó.

Ngược lại:

~~~promql
up{job="checkout"} @ 1704067200
~~~

chỉ **selector này** được neo về mốc timestamp đã chỉ định. Những selector khác trong cùng biểu thức vẫn có thể đọc dữ liệu theo thời điểm đánh giá hiện hành.

Ví dụ:

~~~promql
up{job="checkout"} - up{job="checkout"} @ 1704067200
~~~

Nếu chạy ở hiện tại, vế trái nhìn dữ liệu hiện tại, vế phải nhìn mẫu gần mốc 2024-01-01 theo lookback. Hai vế được vector matching theo labels; những series không tồn tại ở cả hai phía sẽ không đóng góp vào hiệu số.

**Cảnh báo:** `up` là gauge 0/1, nên hiệu số 1, 0 hoặc −1 có thể có ý nghĩa về trạng thái scrape; với counter tích lũy, **không trừ trực tiếp hai snapshot counter** để suy luận throughput dài hạn mà không xét reset.

### 4.3. `@` không đồng nghĩa “lấy đúng sample có timestamp này”

Instant selector tại mốc `@ 1704067200` tìm **mẫu gần nhất tại/trước mốc** theo lookback và quy tắc staleness, không đòi hỏi scraper phải sinh sample đúng giây đó.

Ví dụ:

~~~text
23:59:45  up=1
00:00:00  không có scrape đúng giây này
00:00:15  up=0
~~~

Ở mốc `@ 1704067200` (00:00:00 UTC), selector có thể trả giá trị **1** từ 23:59:45. Mẫu 00:00:15 nằm sau mốc nên không được xét.

Nếu series không có mẫu đủ gần mốc hoặc đã stale, kết quả có thể rỗng. Vì thế sự khác biệt giữa **giá trị 0** và **thiếu series** vẫn quan trọng khi phân tích lịch sử.

## 5. `@ start()` và `@ end()` trong range query

### 5.1. Hai mốc đặc biệt

Ngoài số Unix timestamp, modifier `@` hỗ trợ:

- `start()`: thời điểm **bắt đầu** của range query.
- `end()`: thời điểm **kết thúc** của range query.

Với **instant query**, cả `start()` và `end()` được quy về **thời điểm đánh giá instant query**.

Giả sử Grafana gọi range query từ 09:00 đến 10:00 với bước 5 phút. Xét ba biểu thức:

~~~promql
# Mỗi điểm đọc giá trị theo thời gian của điểm đó.
up{job="checkout"}

# Mọi điểm đọc giá trị tại mốc 09:00.
up{job="checkout"} @ start()

# Mọi điểm đọc giá trị tại mốc 10:00.
up{job="checkout"} @ end()
~~~

Trong biểu đồ:

| Mốc trên trục X | `up` | `up @ start()` | `up @ end()` |
| --- | --- | --- | --- |
| 09:00 | Giá trị tại 09:00 | Giá trị tại 09:00 | Giá trị tại 10:00 |
| 09:05 | Giá trị tại 09:05 | Giá trị tại 09:00 | Giá trị tại 10:00 |
| 09:10 | Giá trị tại 09:10 | Giá trị tại 09:00 | Giá trị tại 10:00 |
| … | … | Cùng dữ liệu neo 09:00 | Cùng dữ liệu neo 10:00 |
| 10:00 | Giá trị tại 10:00 | Giá trị tại 09:00 | Giá trị tại 10:00 |

**Quan trọng:** `@ start()` và `@ end()` không đổi thời điểm hiển thị của điểm trên trục X; chúng cố định **mốc đọc dữ liệu** của selector. Do đó cùng một giá trị có thể được lặp ở tất cả các bước trong biểu đồ, thường giống đường nằm ngang.

### 5.2. Một ứng dụng: so sánh mỗi điểm với giá trị đầu khoảng

Giả sử cần xem request rate hiện tại so với request rate ở đầu cửa sổ dashboard:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
-
sum by (service) (
  rate(http_requests_total[5m] @ start())
)
~~~

Ý nghĩa:

- Vế trái: ở mỗi bước range query, tính request rate bằng cửa sổ 5 phút kết thúc tại bước đó.
- Vế phải: tại mọi bước, tính request rate của **cùng một cửa sổ 5 phút kết thúc ở thời điểm bắt đầu range query**.
- Kết quả là mức thay đổi tuyệt đối theo request/giây so với baseline đầu biểu đồ, cho từng `service`.

Ở bước đầu tiên, hiệu số thường gần 0 khi hai bên có cùng tập sample. Những bước sau phản ánh chênh lệch so với baseline. Nếu một service thiếu dữ liệu ở đầu khoảng, chuỗi đó có thể **không match baseline** và biến mất khỏi kết quả.

### 5.3. Vì sao `@ end()` có thể gây hiểu nhầm?

Ví dụ:

~~~promql
rate(http_requests_total[5m] @ end())
~~~

Đối với range query, mọi điểm nhìn **cùng cửa sổ 5 phút kết thúc ở end**. Nó **không** phải đồ thị tốc độ thay đổi trong suốt khoảng đang chọn.

Dùng khi bạn thật sự muốn **mốc tham chiếu cố định ở cuối khoảng**, như so sánh từng thời điểm với “mức cuối kỳ”. Không dùng nó thay cho truy vấn lịch sử thông thường để vẽ trend.

### 5.4. Dịch chuyển cửa sổ biểu đồ trong Grafana khác với cố định `@`

Nếu bạn muốn chồng hai đường “hôm nay” và “hôm qua” trên cùng trục X, `offset 1d` thường diễn đạt tự nhiên hơn `@ end()`: tại **mỗi bước**, offset đọc một cửa sổ tương ứng của hôm trước, nên biểu diễn lịch sử theo dạng thay đổi theo thời gian. Trong khi đó `@ end()` chỉ neo vào một mốc.

## 6. Kết hợp `@` và `offset`

### 6.1. Dùng cùng lúc có được không?

Có. PromQL cho phép sử dụng cả hai modifier trên cùng selector hoặc subquery:

~~~promql
http_requests_total{job="checkout"} @ 1704067200 offset 5m
~~~

Và dạng đảo thứ tự:

~~~promql
http_requests_total{job="checkout"} offset 5m @ 1704067200
~~~

Hai cách trên có **cùng ý nghĩa**: đọc giá trị ở **5 phút trước mốc 1704067200**, tức mốc 1704066900.

Đây là điểm đặc biệt quan trọng: **thứ tự xuất hiện của `@` và `offset` không làm đổi phép tính mốc thời gian**. Không hiểu rằng “offset sau @ mới hợp lệ”, hoặc “@ phải thực hiện trên kết quả offset”; hai modifier kết hợp để xác định mốc đọc.

### 6.2. Mô hình tư duy bằng công thức

Gọi:

- `T`: thời điểm đánh giá truy vấn hiện tại.
- `A`: mốc cố định trong modifier `@`, nếu có.
- `Δ`: offset dương; nếu không có offset thì `Δ = 0`.

Mốc kết thúc cửa sổ chọn dữ liệu thường được hiểu là:

~~~text
Không có @:    data_time = T - Δ
Có @ A:        data_time = A - Δ
~~~

Nếu `Δ` âm, phép trừ số âm làm dữ liệu được đọc ở **mốc muộn hơn**.

Với range selector `[W]`, dữ liệu được lấy trong một khoảng độ dài `W` **kết thúc tại data_time**. Với instant selector, Prometheus tìm mẫu gần nhất trước/ở `data_time` theo lookback/staleness.

### 6.3. Ví dụ với `start()` và offset

~~~promql
rate(http_requests_total[5m] @ start() offset 1d)
~~~

Trong một range query bắt đầu lúc 09:00 hôm nay, mọi bước sẽ đọc **cửa sổ 5 phút kết thúc lúc 09:00 hôm qua**. Kết quả là một baseline **cố định**, không phải đường lưu lượng biến thiên từ 09:00 hôm qua đến 10:00 hôm qua.

So với:

~~~promql
rate(http_requests_total[5m] offset 1d)
~~~

Biểu thức thứ hai chọn cửa sổ 5 phút **tương ứng với từng bước của biểu đồ ngày hôm qua**, phù hợp để so sánh profile traffic theo giờ.

## 7. So sánh hiện tại với hôm qua và tuần trước

### 7.1. So sánh tốc độ request ở cùng mốc giờ

Giả sử metric counter `http_requests_total` có nhãn `service`. Truy vấn hiện tại:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Truy vấn khung giờ tương ứng **24 giờ trước**:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m] offset 1d)
)
~~~

Cả hai kết quả vẫn được hiển thị trên **trục thời gian của thời điểm đánh giá hiện tại** nếu bạn chạy dưới dạng range query. Về ngữ nghĩa, đường có `offset 1d` cho biết giá trị lịch sử bị dịch **điểm vẽ**, không sửa timestamp các sample gốc trong TSDB.

### 7.2. Chênh lệch tuyệt đối

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
-
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m] offset 1d)
)
~~~

Ví dụ tại 10:00:

~~~text
checkout: hiện tại 120 request/s
checkout: hôm qua 100 request/s
=> chênh lệch = +20 request/s
~~~

Nếu kết quả âm, traffic hiện tại thấp hơn cùng mốc hôm qua.

**Yêu cầu ghép nhãn:** hai vế của phép trừ là các instant vectors. PromQL ghép theo bộ nhãn tương ứng; sử dụng cùng `sum by (service)` giúp các kết quả có khóa `service` đồng nhất. Nếu nhãn `service` đổi tên hoặc hoàn toàn biến mất trong quá khứ, chuỗi sẽ không khớp và kết quả có thể rỗng.

### 7.3. Phần trăm thay đổi so với baseline

~~~promql
100 *
(
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m])
  )
  -
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m] offset 1d)
  )
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m] offset 1d)
  ),
  1e-9
)
~~~

Công thức này tính phần trăm tăng/giảm so với baseline lịch sử. `clamp_min(..., 1e-9)` tránh chia cho 0, nhưng **không làm phần trăm trở nên có nghĩa nếu traffic lịch sử gần bằng 0**.

Trong dashboard production, nên thêm **điều kiện baseline đủ lớn** hoặc hiển thị “không đủ dữ liệu để so sánh” khi baseline bằng 0/không có dữ liệu. Chẳng hạn chỉ lấy các service có baseline lớn hơn 5 request/s:

~~~promql
(
  (
    sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
    -
    sum by (service) (rate(http_requests_total{job="checkout"}[5m] offset 1d))
  )
  /
  sum by (service) (rate(http_requests_total{job="checkout"}[5m] offset 1d))
)
and on(service)
(
  sum by (service) (
    rate(http_requests_total{job="checkout"}[5m] offset 1d)
  ) > 5
)
~~~

Kết quả dạng tỷ lệ thay đổi (ví dụ `0.2` là +20%), không nhân 100 trong công thức thứ hai. Phép `and` dùng sự **hiện diện** của các series phía phải đã lọc theo `> 5`; nó không diễn giải một sample bằng 0 như false.

### 7.4. So sánh cùng giờ một tuần trước

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[10m])
)
-
sum by (service) (
  rate(http_requests_total{job="checkout"}[10m] offset 1w)
)
~~~

So với hôm qua, `offset 1w` thường phù hợp với dịch vụ có chu kỳ traffic theo **thứ trong tuần**. Tuy nhiên cần lưu ý:

- `1w` là đúng **7 × 24 giờ**, không phải thuật toán “cùng ngày cùng giờ theo múi giờ địa phương”.
- Các ngày nghỉ, chiến dịch marketing, sự cố mạng hoặc đổi lịch mùa có thể làm baseline lịch sử không đại diện.
- Một số múi giờ có **daylight saving time (DST)**, vì vậy “cùng giờ địa phương” có thể lệch khi dùng khoảng cố định 24 giờ/7 ngày.
- Khi ứng dụng được triển khai lần đầu cách đây ba ngày, `offset 1w` không có dữ liệu để so sánh.

## 8. Ví dụ thực tế: latency p95 và error rate

### 8.1. So sánh p95 qua classic histogram

Giả sử ứng dụng Java Spring Boot xuất **classic histogram** `http_server_requests_seconds_bucket` với nhãn `service` và `le`.

p95 hiện tại theo service:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

p95 ở cùng mốc một giờ trước:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m] offset 1h)
  )
)
~~~

Chênh lệch p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
-
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m] offset 1h)
  )
)
~~~

Đơn vị kết quả là **giây**, không phải phần trăm. Hai vế phải có cùng nhãn `service` sau `histogram_quantile()` để ghép đúng.

**Lưu ý:** khác biệt giữa hai p95 là khác biệt giữa **hai phân vị**, không phải phần trăm request bị chậm thêm. Không lấy trung bình các p95 của từng Pod để suy ra p95 toàn service; tổng hợp bucket theo `service,le` trước rồi mới tính phân vị.

Nếu đang dùng **native histograms**, cách tổng hợp và tên metric có thể khác; cần xác minh kiểu mẫu/phiên bản Prometheus chứ không mặc định truy vấn classic histogram ở trên áp dụng cho mọi dự án.

### 8.2. So sánh tỷ lệ lỗi HTTP

Tỷ lệ 5xx hiện tại:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Tỷ lệ 5xx ở cùng mốc hôm qua:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m] offset 1d)
)
/
sum by (service) (
  rate(http_requests_total[5m] offset 1d)
)
~~~

Hai công thức cần chú ý trường hợp **không có series 5xx** ở một bên. Trong PromQL, không có series sau `sum by (service)` **không tự đồng nghĩa 0 lỗi**; nếu cần hiển thị tỷ lệ lỗi bằng 0 khi dịch vụ có traffic nhưng chưa có series 5xx, phải xây fallback đúng theo tập nhãn của mẫu số.

Một cách kết hợp khi metric chỉ có một service hoặc bạn đã thống nhất schema nhãn có thể là:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on(service)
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
~~~

Vế `0 * tổng traffic` tạo 0 **cho các service có dữ liệu tổng**, và `or on(service)` chỉ bổ sung 0 khi chưa có series 5xx matching. Nó **không thể** tạo series cho một service hoàn toàn thiếu telemetry; hãy giám sát thiếu dữ liệu riêng.

Khi so sánh tỷ lệ lỗi hiện tại với lịch sử, hãy bảo đảm **cả hai phía** có chính sách xử lý no-errors/no-data phù hợp rồi mới tính hiệu số.

## 9. Giới hạn của dữ liệu lịch sử: lookback delta, staleness và retention

### 9.1. Offset không cứu được dữ liệu đã bị xóa

Ví dụ bạn truy vấn:

~~~promql
up{job="checkout"} offset 60d
~~~

Nếu Prometheus chỉ giữ dữ liệu 15 ngày, yêu cầu đọc cách đây 60 ngày thông thường **không có sample**. Tương tự, `@` không thể truy cập mốc nằm ngoài thời gian giữ dữ liệu trừ khi bạn đang truy vấn một backend có retention phù hợp.

Nếu Grafana dùng datasource khác (Prometheus Server cục bộ, Thanos/Mimir/Cortex/VictoriaMetrics...), phạm vi dữ liệu lịch sử và một số hành vi triển khai có thể khác. Hãy xác định **backend thực sự thực thi PromQL** và dữ liệu còn lưu.

### 9.2. Instant vector selector dùng lookback delta

Ví dụ:

~~~promql
temperature_celsius{job="sensor"} @ 1704067200
~~~

Instant selector không quét toàn bộ lịch sử để tìm “lần cuối có dữ liệu cho tới mốc này” dù lần đó cách nhiều giờ. Nó cần một mẫu gần mốc trong lookback delta (thường 5 phút) và chưa bị stale.

Ngược lại:

~~~promql
max_over_time(temperature_celsius{job="sensor"}[1h] @ 1704067200)
~~~

đọc dữ liệu trong **cửa sổ một giờ kết thúc tại mốc 1704067200**, có thể tìm thấy một mẫu cũ hơn 5 phút nếu mẫu đó nằm trong cửa sổ và thỏa điều kiện. Hai biểu thức phục vụ mục đích khác nhau:

- Instant selector: trạng thái “gần đúng thời điểm đó” theo lookback.
- Range function: tổng hợp từ toàn bộ cửa sổ lịch sử được chỉ định.

### 9.3. Staleness không có nghĩa bằng 0

Khi một target ngừng scrape và mất khỏi danh sách target, Prometheus có cơ chế đánh dấu **stale** nhằm chấm dứt việc dùng sample cũ như dữ liệu hiện hành. Kết quả của instant selector có thể biến mất sau sự kiện staleness.

Vì vậy:

~~~promql
up{job="checkout"} offset 1h
~~~

có thể:

- Trả giá trị 1 nếu ở mốc cách đây một giờ target đang scrape thành công.
- Trả giá trị 0 nếu target đã được biết nhưng scrape lỗi tại mốc đó.
- Trả kết quả rỗng nếu target vắng mặt/stale hoặc không có mẫu trong lookback.

Khi so sánh quá khứ–hiện tại, ba tình huống này **không thể gộp** thành 0/1 một cách đơn giản.

### 9.4. `@` giữ mốc đọc nhưng không buộc các series phải tồn tại

Ở mốc rất cũ, một series có thể có nhãn khác, tên metric khác hoặc chưa từng xuất hiện. Ví dụ:

~~~text
Tuần trước: http_requests_total{service="checkout",instance="pod-old"}
Hiện tại:    http_requests_total{service="checkout",instance="pod-new"}
~~~

Trừ trực tiếp từng instance:

~~~promql
rate(http_requests_total[5m])
-
rate(http_requests_total[5m] offset 1w)
~~~

thường không khớp `instance` nếu Pod đã đổi tên. Khi mục đích là so sánh **dịch vụ**, cần tổng hợp qua các nhãn động:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
-
sum by (service) (rate(http_requests_total[5m] offset 1w))
~~~

Điều này giúp so sánh theo service nhưng không giải quyết việc **bản thân tên service cũng thay đổi**, hoặc series có metric name khác giữa hai phiên bản instrumentation. Cần chuẩn hóa schema nhãn, recording rules hoặc xây chiến lược migration có kiểm chứng.

## 10. Phân biệt `offset`, `@`, `time()` và `timestamp()`

Bốn công cụ này liên quan thời gian nhưng phục vụ mục đích khác nhau.

| Công cụ | Mục đích | Ví dụ |
| --- | --- | --- |
| `offset 1h` | Dịch mốc đọc dữ liệu của selector về một giờ | `up offset 1h` |
| `@ 1704067200` | Neo selector tại một Unix timestamp | `up @ 1704067200` |
| `time()` | Trả thời điểm **đánh giá** biểu thức, tính bằng Unix seconds | `time() - process_start_time_seconds` |
| `timestamp(v)` | Trả timestamp của mẫu float tương ứng trong instant vector `v` | `timestamp(up)` |

### 10.1. `time()` không tự dịch theo `offset`

Giả sử đang đánh giá truy vấn tại 10:00:

~~~promql
time() - timestamp(up{job="checkout"} offset 1h)
~~~

Ý nghĩa:

- `time()` vẫn đại diện **10:00**.
- `timestamp(up offset 1h)` là timestamp thật của mẫu `up` được chọn **gần 09:00**.
- Hiệu số có thể xấp xỉ **3.600 giây**, cộng thêm khoảng chênh giữa 09:00 và lần scrape được chọn.

Không nên kết luận `time()` cũng được chuyển về 09:00. Các modifier `offset`/`@` gắn vào **selector/subquery**, không tự đổi thời điểm đánh giá của mọi hàm trong biểu thức.

### 10.2. Khi nào dùng `timestamp()` để chẩn đoán?

Ví dụ:

~~~promql
timestamp(up{job="checkout"} @ 1704067200)
~~~

Kết quả thể hiện timestamp thực của mẫu được chọn, có thể **nhỏ hơn** 1704067200 vì scrape không diễn ra đúng giây neo.

Cách này hữu ích để giải thích vì sao cùng một selector ở mốc cố định lại lấy giá trị từ lần scrape trước. Với một số kiểu mẫu/phép xử lý, kết quả còn phụ thuộc cách hàm xử lý float hoặc histogram; ưu tiên kiểm tra giá trị/loại mẫu đầu vào.

### 10.3. Không dùng `timestamp(metric)` thay cho thời gian nghiệp vụ

Với Pushgateway, một batch job có thể push kết quả lúc 02:00 rồi gateway phục vụ cùng giá trị tới 10:00. Khi Prometheus scrape lúc 10:00, `timestamp(metric)` thường liên quan **mẫu scrape lúc 10:00**, không phải thời gian batch hoàn thành.

Thời gian nghiệp vụ nên được xuất dưới dạng gauge như `batch_last_run_timestamp_seconds` hoặc dùng metric chuyên dụng `push_time_seconds` của Pushgateway. Đó là **giá trị chứa Unix time**, không phải timestamp kỹ thuật của sample.

## 11. Chú ý khi dùng `@` và `offset` trong recording/alerting rules

### 11.1. Cảnh báo khi traffic giảm mạnh so với tuần trước

Giả sử `http_requests_total` có nhãn `service`. Bạn muốn báo khi lưu lượng hiện tại giảm quá 50% so với cùng mốc một tuần trước, **chỉ khi baseline trên 5 request/s**.

~~~yaml
groups:
  - name: checkout-traffic-history
    interval: 1m
    rules:
      - alert: CheckoutTrafficDropVsLastWeek
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{job="checkout"}[5m])
            )
            <
            0.5 * sum by (service) (
              rate(http_requests_total{job="checkout"}[5m] offset 1w)
            )
          )
          and on(service)
          (
            sum by (service) (
              rate(http_requests_total{job="checkout"}[5m] offset 1w)
            ) > 5
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Lưu lượng {{ $labels.service }} giảm so với tuần trước"
          description: "Traffic hiện tại < 50% baseline một tuần trước trong tối thiểu 10 phút."
~~~

**Giải thích:**

- Cả hai vế so sánh đều tạo instant vectors theo `service`.
- Vế phải dùng `offset 1w` để lấy baseline cùng giờ tuần trước.
- `and on(service)` chỉ giữ kết quả khi baseline **thực sự vượt 5 request/s**.
- Cách viết `<` **không có `bool`** là đúng cho alerting vì nó lọc những series không vi phạm ngưỡng.
- `for: 10m` yêu cầu biểu thức còn thỏa điều kiện liên tục trong khoảng đã định, chứ không thay đổi khoảng đọc `[5m]`.

**Giới hạn:** nếu toàn bộ metrics của service hiện tại biến mất, biểu thức phía trái có thể rỗng và không cảnh báo. Cần cảnh báo độc lập cho `up==0`, mất targets/telemetry hoặc thiếu traffic với logic phù hợp. Một sự cố xảy ra cùng ngày lễ khác kỳ có thể cần baseline linh hoạt hơn.

### 11.2. Vì sao không nên neo một timestamp cũ trong rule dài hạn?

Ví dụ:

~~~promql
rate(http_requests_total[5m] @ 1704067200)
~~~

Nếu đặt trong một recording rule chạy mỗi phút, selector luôn đọc **cùng dữ liệu ở mốc 2024-01-01**. Kết quả có thể được ghi mới ở mỗi lần rule đánh giá nhưng giá trị **không tiến cùng thời gian thực**. Nó không phải baseline “một ngày trước lúc này”; đây là baseline **cố định vĩnh viễn**.

Trong các rules cần so sánh di động, ưu tiên `offset 1d` hoặc `offset 1w` và xác nhận retention đủ dài. Dùng `@` timestamp cố định trong phân tích hồi cứu, nghiên cứu một sự kiện hoặc khi thực sự muốn baseline cố định và hiểu tác động.

### 11.3. Rủi ro từ trễ dữ liệu, scrape và tải truy vấn

Khi so sánh theo offset, bạn đọc **ít nhất hai khoảng dữ liệu** và thường phải chạy nhiều phép tổng hợp. Nếu query thực hiện trên nhiều series cardinality cao, độ trễ và lượng dữ liệu quét có thể tăng.

- Dùng recording rules cho các phép tính rate/tổng hợp phức tạp lặp lại nếu cần, nhưng hiểu rằng recording rule sinh series mới, không xóa series gốc.
- Không bỏ qua nhãn `job`, `service` hoặc phân vùng cluster khi điều đó khiến query vô tình quét tất cả workload.
- Xem lại scrape interval, step của Grafana và cửa sổ rate; cửa sổ quá nhỏ so với scrape interval sẽ thiếu mẫu.
- Với remote storage, xác minh backend hỗ trợ lịch sử/retention tại cả hai cửa sổ.
- Dùng `query_range` với bước hợp lý; không giảm step xuống mức rất nhỏ khi chỉ cần báo cáo 24 giờ.

## 12. Cách thử trên Prometheus API và Grafana

### 12.1. Dùng cùng một biểu thức tại hai evaluation times

Trước khi dùng `offset`, bạn có thể dùng API instant query với tham số `time`:

~~~bash
# Mốc truy vấn cố định ở 2024-01-01 00:00:00 UTC.
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1704067200'
~~~

Đây là cách thay **evaluation time của toàn truy vấn**. So sánh với truy vấn `up{job="checkout"} @ 1704067200` chạy vào thời điểm hiện tại: ở trường hợp thứ hai chỉ selector có `@` được neo, còn những thành phần khác có thể vẫn dùng thời điểm hiện hành.

API ví dụ giả định Prometheus có quyền truy cập ở loopback và dữ liệu còn giữ tại mốc được yêu cầu.

### 12.2. Chạy các câu lệnh kiểm chứng

Trong Prometheus UI ở chế độ Table, so sánh:

~~~promql
# Dữ liệu tại thời điểm đánh giá.
up{job="checkout"}

# Dữ liệu ở thời điểm cách đây 1 giờ.
up{job="checkout"} offset 1h

# Dữ liệu tại một Unix timestamp tuyệt đối.
up{job="checkout"} @ 1704067200

# Timestamp thật của mẫu được chọn tại mốc tuyệt đối.
timestamp(up{job="checkout"} @ 1704067200)

# Tốc độ 5 phút hiện tại.
rate(http_requests_total{job="checkout"}[5m])

# Tốc độ 5 phút kết thúc một giờ trước.
rate(http_requests_total{job="checkout"}[5m] offset 1h)
~~~

Các ví dụ trên **không bảo đảm có dữ liệu** với mọi hệ thống. Nếu môi trường của bạn chưa chạy năm 2024, truy vấn `@ 1704067200` có thể rỗng. Khi thử thật, dùng timestamp thuộc khoảng dữ liệu còn giữ và có samples tương ứng.

### 12.3. Trực quan hóa trong Grafana

Một panel có thể vẽ hai đường:

~~~promql
# Query A: traffic hiện tại theo thời gian.
sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
~~~

~~~promql
# Query B: traffic ở các mốc tương ứng cách 24 giờ.
sum by (service) (rate(http_requests_total{job="checkout"}[5m] offset 1d))
~~~

Gắn legend như `current - {{service}}` và `previous day - {{service}}` để tránh nhầm hai đường. Query B được vẽ trên **trục thời gian hiện tại** theo evaluation steps của panel nhưng lấy mẫu từ hôm trước; nên ghi rõ đây là **lịch sử được dịch trục để so sánh**.

Grafana cũng có các chức năng panel/time shift riêng. Cần phân biệt **time shift của datasource/panel** với modifier `offset` trong PromQL: hai kỹ thuật có thể cùng làm lùi dữ liệu, nếu áp dụng đồng thời dễ vô tình dịch hai lần. Khi kiểm tra, xem **truy vấn thực tế gửi tới backend** và time range tương ứng.

### 12.4. Kịch bản thử nghiệm có kiểm soát

Một quy trình nhỏ:

1. Chọn một metric counter được scrape đều và có ít nhất một tuần lịch sử nếu muốn thử `offset 1w`.
2. Đánh giá biểu thức không modifier trong một khoảng 1 giờ.
3. Thêm `offset 1h` rồi quan sát đường dữ liệu biến thiên theo cùng step.
4. Thêm `@ start()` thay cho offset và quan sát giá trị baseline được cố định trên mọi điểm.
5. Thử `@ end()`; xác nhận tất cả điểm lấy cùng cửa sổ dữ liệu cuối kỳ.
6. So sánh `rate(...[5m])` và `rate(...[5m] offset 1h)`; kiểm tra các nhãn dùng để match.
7. Xem biểu thức ở chế độ Table khi không có dữ liệu; phân biệt rỗng với giá trị 0.
8. Kiểm tra tải và latency query trước khi đưa vào panel có tần suất refresh cao.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Truy vấn `offset 1w` không có dữ liệu | Retention ngắn hơn một tuần, series mới tạo hoặc nhãn cũ khác | Kiểm tra retention, mốc hoạt động của metric và schema labels |
| Cả biểu đồ `@ end()` là một đường ngang | Selector bị neo cố định ở cuối range query | Dùng `offset` nếu muốn profile lịch sử thay đổi theo từng step |
| `@ start()` luôn trả cùng một giá trị trên các điểm | Cố định dữ liệu về đầu khoảng | Đây là ngữ nghĩa dự kiến; đổi sang selector không `@` để vẽ trend |
| Dùng `@` với số 13 chữ số và kết quả rỗng | Dùng epoch milliseconds thay vì seconds | Chia timestamp ms cho 1000 |
| `rate(metric[5m]) offset 1d` lỗi parse | Đặt offset sau lời gọi hàm | Viết `rate(metric[5m] offset 1d)` |
| Chênh lệch hiện tại–hôm qua rỗng | Nhãn hiện tại và lịch sử không match | Tổng hợp về khóa ổn định như `service` và kiểm tra mỗi vế riêng |
| Dữ liệu trông như hiện tại dù có offset | Đọc legend/time axis, so sánh ở mốc có thay đổi rõ hoặc nhầm với time shift panel | Xem query gửi thực tế, timestamp và khoảng chọn dữ liệu |
| `up offset 1h` trả 1 dù target hiện đang down | Lịch sử một giờ trước target còn khỏe | So sánh với `up` hiện tại; offset không biểu diễn health hiện hành |
| Query `@ A` chọn mẫu trước A vài giây | Instant selector dùng mẫu gần nhất trong lookback | Kiểm tra `timestamp(metric @ A)` |
| Biểu thức trả No data thay vì 0 | Series absent/stale, không match hoặc thiếu sample trong cửa sổ | Xem Targets, TSDB và từng nhánh query; dùng `absent()` khi cần |
| Cảnh báo traffic drop không firing khi service mất toàn bộ telemetry | Không có vector hiện tại để so sánh với lịch sử | Thiết kế alert mất targets/telemetry riêng |
| Baseline quá nhỏ khiến % thay đổi rất lớn | Chia cho số gần 0 | Thêm điều kiện lượng traffic tối thiểu |
| So sánh tuần trước lệch “giờ địa phương” | Offset là duration cố định, không hiểu lịch/DST | Xác định múi giờ quy chiếu và xử lý tại tầng phân tích phù hợp |
| P95 hiện tại và cũ không cùng nhãn | Thay đổi nhãn service hoặc cách tổng hợp bucket | Chuẩn hóa nhãn, dùng `sum by(service,le)` nhất quán |
| Query rất chậm sau khi thêm offset | Phải đọc nhiều khoảng dữ liệu, nhãn URI/user_id cardinality lớn | Giảm cardinality nguồn, lọc nhãn, dùng recording rule hợp lý |
| `time()` không đổi sau thêm `offset` trên selector | `time()` dùng evaluation time, không chịu offset đó | Dùng `timestamp(selector)` để xem sample time được chọn |

Một cách chẩn đoán có hiệu quả là chạy **từng vế** của biểu thức so sánh trước, kiểm tra các labels, giá trị và timestamp thực, rồi mới ghép hai vế với `-`, `/` hoặc toán tử so sánh.

## 14. Bài tập tự kiểm tra có đáp án

### Bài 1 — Dịch mốc đọc dữ liệu

Giả sử truy vấn đánh giá tại 14:00 và biểu thức:

~~~promql
rate(api_requests_total[10m] offset 2h)
~~~

Hỏi cửa sổ dữ liệu nào được đọc?

**Đáp án:** cửa sổ 10 phút kết thúc khoảng **12:00**, tức xấp xỉ **11:50–12:00** cùng ngày.

### Bài 2 — Hiểu `@`

Cho biểu thức:

~~~promql
up{job="checkout"} @ 1704067200
~~~

Hỏi timestamp 1704067200 là mốc nào và liệu sample bắt buộc có đúng timestamp đó không?

**Đáp án:** 2024-01-01 00:00:00 UTC. Không, instant selector có thể lấy sample gần nhất **trước hoặc tại** mốc đó trong lookback nếu chưa stale.

### Bài 3 — Kết hợp modifiers

Hai biểu thức có cùng ý nghĩa không?

~~~promql
http_requests_total @ 1704067200 offset 1h
http_requests_total offset 1h @ 1704067200
~~~

**Đáp án:** Có, cả hai đọc mốc 1704067200 − 3600 = **1704063600**, tức 2023-12-31 23:00:00 UTC. Thứ tự modifier không làm đổi mốc này.

### Bài 4 — `start()` và `end()`

Range query chạy từ 09:00 đến 10:00. Biểu thức:

~~~promql
rate(http_requests_total[5m] @ start())
~~~

có lấy cửa sổ khác nhau tại 09:05 và 09:55 không?

**Đáp án:** Không. Hai bước đều lấy cửa sổ 5 phút kết thúc tại **09:00**, bởi `start()` cố định theo đầu range query.

### Bài 5 — So sánh hiện tại–quá khứ

Viết biểu thức tính chênh lệch request rate theo `service` so với một ngày trước.

**Đáp án:**

~~~promql
sum by (service) (rate(http_requests_total[5m]))
-
sum by (service) (rate(http_requests_total[5m] offset 1d))
~~~

Hai vế phải có dữ liệu và cùng nhãn `service` tại thời điểm so sánh.

### Bài 6 — Dữ liệu thiếu và nhãn không khớp

Giả sử tuần trước series có `instance="pod-abc"`, còn hôm nay có `instance="pod-xyz"`. Vì sao trừ `rate(metric[5m]) - rate(metric[5m] offset 1w)` có thể rỗng?

**Đáp án:** Đây là phép toán giữa hai instant vectors; PromQL match theo label sets. Hai giá trị `instance` khác nhau không khớp. Nếu mục tiêu so sánh toàn dịch vụ, dùng `sum by(service)` ở hai vế và xác nhận tên `service` ổn định.

### Bài 7 — Offset âm có giúp dự báo không?

Truy vấn instant ở “now”:

~~~promql
up offset -10m
~~~

có dự báo trạng thái của target trong 10 phút tới không?

**Đáp án:** Không. Nó chỉ yêu cầu dữ liệu của **mốc tương lai so với evaluation time**. Nếu dữ liệu chưa tồn tại, kết quả thường rỗng. Offset âm hữu ích khi đang đánh giá một thời điểm lịch sử và muốn đọc dữ liệu **muộn hơn thời điểm đó**.

### Bài 8 — Sửa alert sai

Một kỹ sư dùng:

~~~promql
sum by(service)(rate(http_requests_total[5m] offset 1w)) > 100
~~~

để báo “traffic hiện tại vượt 100 request/s”. Sai ở đâu?

**Đáp án:** Biểu thức đang kiểm tra **traffic một tuần trước**, không phải traffic hiện tại. Bỏ `offset 1w` nếu mục tiêu là giám sát mức hiện tại; giữ offset như vế baseline khi thiết kế alert so sánh.

### Bài 9 — Phân biệt time() với mẫu cũ

Giả sử bạn đánh giá lúc 10:00, `metric offset 1h` chọn sample lúc 08:59:50. Biểu thức:

~~~promql
time() - timestamp(metric offset 1h)
~~~

trả về khoảng bao nhiêu giây?

**Đáp án:** Khoảng **3.610 giây**, không phải 10 giây, bởi `time()` là 10:00 còn timestamp của sample là 08:59:50.

## 15. Checklist trước khi dùng trong production

- [ ] Biết rõ truy vấn đang đánh giá ở instant time hay một dải query_range.
- [ ] Biết `offset` dịch mốc đọc tương đối với từng evaluation step.
- [ ] Biết `@` neo mốc đọc tuyệt đối hoặc tại `start()`/`end()`.
- [ ] Dùng epoch **giây**, không nhầm với milliseconds.
- [ ] Đặt modifier trực tiếp sau selector/range selector/subquery hợp lệ.
- [ ] Khi kết hợp `@` và `offset`, xác định rõ mốc cuối là A − Δ.
- [ ] Hiểu `@ start()` và `@ end()` làm baseline cố định trên range query.
- [ ] Không nhầm time axis của dashboard với timestamp của sample nguồn.
- [ ] Giữ nguyên ngữ nghĩa `rate()` cho counter; không trừ snapshot counter bừa bãi.
- [ ] Tổng hợp cùng nhãn ổn định khi so sánh hiện tại và lịch sử, tránh Pod ID động.
- [ ] Xác minh dữ liệu lịch sử còn trong retention của backend.
- [ ] Kiểm tra lookback, staleness và dữ liệu thiếu; không coi No data là 0.
- [ ] Không chia cho baseline gần 0 khi tính phần trăm thay đổi mà chưa có guard.
- [ ] Không dùng timestamp cố định trong alert/recording rule di động nếu không chủ ý.
- [ ] Có alert độc lập cho scrape failure, mất target hoặc thiếu telemetry.
- [ ] Khi dùng Grafana time shift, tránh vô tình kết hợp thêm offset và dịch hai lần.
- [ ] Xem xét ảnh hưởng đến tải query, TSDB, remote storage và cardinality.
- [ ] Đối chiếu kết quả trong Table, biểu đồ và API trước khi triển khai cảnh báo.

**Điểm cốt lõi:** `offset` dịch **mốc đọc dữ liệu tương đối** với từng thời điểm đánh giá; `@` cố định **mốc đọc dữ liệu tại thời điểm tuyệt đối** hoặc ở biên của một range query. Cả hai không sửa dữ liệu gốc trong TSDB và không tự tạo mẫu khi dữ liệu thiếu. Muốn so sánh hiện tại với lịch sử đáng tin cậy, bạn phải đồng thời chọn cửa sổ phù hợp, duy trì nhãn ổn định, kiểm tra retention/staleness và hiểu cách Prometheus ghép vectors trước khi viết alert hay dashboard.

## Tài liệu tham khảo

- [Prometheus — PromQL basics: offset, @, instant/range vectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL operators và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL functions: rate, timestamp, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — HTTP API: query và query_range](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/)
