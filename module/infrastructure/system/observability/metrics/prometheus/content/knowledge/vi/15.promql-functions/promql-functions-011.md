# Kiểm tra kiểu đầu vào, kết quả và cảnh báo khi trộn mẫu số với histogram

## 1. Tại sao PromQL đúng cú pháp vẫn có thể trả dữ liệu sai hoặc không đầy đủ?

Một đội vận hành cập nhật instrumentation từ các số đo kiểu float sang **native histogram** để theo dõi HTTP latency. Sau thay đổi, một truy vấn `rate(...)` vốn có dữ liệu bỗng mất một vài series, còn `sum(...)` không trả đủ các service. Câu lệnh vẫn được Prometheus chấp nhận; đôi khi HTTP API còn trả `status="success"`. Thế nhưng phần dữ liệu bị bỏ đi kèm **warnings** mà dashboard không hiển thị nổi bật.

Đây là lý do cần phân biệt hai tầng kiểm tra:

1. **Kiểu biểu thức PromQL:** một hàm nhận `instant vector` hay `range vector`, trả `scalar` hay `instant vector`? Sai ở tầng này thường là **lỗi kiểu đầu vào lúc phân tích truy vấn**.
2. **Kiểu mẫu dữ liệu bên trong vector:** một phần tử có **float sample** hay **native histogram sample**? Một phép toán có thể hợp lệ về kiểu biểu thức nhưng không hỗ trợ kiểu mẫu cụ thể, khiến phần tử **bị loại khỏi kết quả**, đôi khi kèm **info/warn annotation**.

Tiêu đề bài dùng cụm “mẫu số”. Ở đây cần tách hai cách hiểu dễ lẫn: **mẫu giá trị số (float sample)** khi đặt cạnh native histogram sample, và **mẫu số của một phép chia** khi tính trung bình hoặc tỷ lệ. Cả hai đều quan trọng, nhưng là hai vấn đề **khác nhau**. Không được giải quyết việc trộn float/histogram chỉ bằng cách thay đổi mẫu số của một tỷ lệ.

Bài thuộc chương **Hàm PromQL** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Kiến thức áp dụng từ scrape/discovery/relabeling, thiết kế metric và nhãn, đến truy vấn TSDB, recording/alerting rules, Grafana và điều tra cardinality/hiệu năng.

Sau bài, người học có thể:

- Đọc chữ ký đầu vào/đầu ra của các hàm PromQL thường dùng.
- Phân biệt kiểu `instant vector`/`range vector` với float/native-histogram samples.
- Hiểu vì sao `rate()` trên một range trộn float và histogram có thể **bỏ series kèm warning**.
- Biết những hàm _over_time, aggregation và binary operations nào xử lý/loại các loại mẫu khác nhau.
- Tính rate, average và quantile từ classic histogram hoặc native histogram đúng công thức.
- Phát hiện mẫu số bằng 0, mẫu số không có series và trường hợp histogram không phải số thực để chia trực tiếp.
- Kiểm tra `warnings`/`infos` trong HTTP API, không chỉ xem đường biểu đồ.
- Viết recording/alerting rules an toàn khi thay đổi phiên bản instrumentation.

## 2. Kiểu dữ liệu của biểu thức khác kiểu sample được lưu

PromQL có các kiểu giá trị biểu thức chính:

| Kiểu biểu thức | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `scalar` | `5`, `0.95` | Một giá trị số tại thời điểm đánh giá |
| `string` | Một chuỗi literal | Loại biểu thức ít dùng trực tiếp trong metric functions |
| `instant vector` | `up`, `rate(http_requests_total[5m])` | Tập các phần tử time series tại một thời điểm đánh giá |
| `range vector` | `http_requests_total[5m]` | Tập các chuỗi samples trong cửa sổ thời gian |

**Native histogram không thay thế instant/range vector thành một loại biểu thức thứ năm.** Một instant vector có thể chứa các phần tử với **float sample** hoặc **histogram sample**. Một range vector của một series cũng có thể chứa những samples khác kiểu qua thời gian, chẳng hạn khi chuyển định dạng instrumentation.

### 2.1. Mô hình dữ liệu cần nhớ

~~~mermaid
flowchart TD
    EX["PromQL expression"] --> ET{"Expression type"}
    ET --> SC["scalar: số"]
    ET --> IV["instant vector"]
    ET --> RV["range vector"]
    IV --> FS["Float sample"]
    IV --> HS["Native histogram sample"]
    RV --> FR["Một chuỗi float samples"]
    RV --> HR["Một chuỗi native histogram samples"]
    RV --> MX["Một chuỗi có cả float + histogram"]
    MX --> W["Một số hàm bỏ series và phát warning"]
~~~

Khi xem Prometheus API:

- Kết quả instant vector gồm phần tử **float** thường có trường `value`.
- Phần tử **native histogram** có biểu diễn histogram tương ứng trong JSON API (ví dụ trường `histogram` ở định dạng hỗ trợ native histograms).
- Range query có nhiều samples; API có thể phân biệt các samples float và histogram, phụ thuộc loại kết quả và phiên bản.
- `warnings` hoặc `infos` ở cấp response có thể giải thích vì sao một số phần tử bị bỏ qua.

Một phần tử bị loại khi hàm không hỗ trợ **không đồng nghĩa nguồn metric bằng 0**. Dữ liệu có thể vẫn có trong TSDB nhưng không phù hợp với phép tính đang yêu cầu.

### 2.2. Cùng là vector nhưng sample có thể khác kiểu

Giả sử tại một thời điểm:

~~~text
app_temperature_celsius{instance="app-a"} 28.5
http_request_duration_seconds{instance="app-b"} <native histogram sample>
~~~

Về kiểu biểu thức, cả hai selector đều là **instant vector**. Nhưng không phải phép toán áp dụng cho một float cũng áp dụng y hệt cho histogram. Một histogram chứa thông tin **count, sum và phân bố buckets**, không chỉ một số duy nhất.

**Không nên xem biểu diễn `<native histogram sample>` ở trên là cú pháp exposition thực tế**; đó chỉ là chú thích ngữ nghĩa. Native histograms có định dạng lưu và giao tiếp riêng, không phải một float được đóng gói vào nhãn `le`.

## 3. Kiểm tra chữ ký hàm trước khi kiểm tra dữ liệu

### 3.1. Hàm nào nhận range vector?

~~~promql
# Hợp lệ: rate nhận range vector.
rate(http_requests_total[5m])

# Hợp lệ: max_over_time nhận range vector.
max_over_time(queue_depth[10m])

# Không hợp lệ: rate không nhận instant vector trực tiếp.
rate(http_requests_total)

# Không hợp lệ: max_over_time không nhận instant vector trực tiếp.
max_over_time(queue_depth)
~~~

Hai biểu thức ở dưới **bị lỗi kiểu** vì thiếu range selector; đây không phải trường hợp thiếu samples hoặc warning do trộn histogram.

### 3.2. Hàm nào nhận instant vector?

~~~promql
# Hợp lệ: sum aggregation nhận instant vector.
sum by (service) (up)

# Hợp lệ: histogram_quantile nhận instant vector chứa
# classic _bucket series hoặc native histogram samples.
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Không hợp lệ: sum không trực tiếp nhận range vector.
sum(up[5m])

# Không hợp lệ: histogram_quantile không nhận range vector.
histogram_quantile(0.95, http_request_duration_seconds_bucket[5m])
~~~

Nếu muốn tổng hợp các samples trong một khoảng trước, dùng hàm range phù hợp rồi mới tổng hợp instant vector:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Nếu muốn “trung bình của kết quả một biểu thức theo thời gian”, cần **subquery**:

~~~promql
avg_over_time(
  (
    sum by (service) (
      rate(http_requests_total[5m])
    )
  )[1h:1m]
)
~~~

Subquery `[1h:1m]` khiến biểu thức bên trong được đánh giá mỗi phút trong một giờ, tạo range vector đầu vào cho `avg_over_time()`. Không thay cú pháp này bằng `sum(up[1h])`.

### 3.3. Bảng chữ ký hàm để đối chiếu nhanh

| Hàm/phép toán | Đầu vào PromQL | Kết quả PromQL | Ý nghĩa chính |
| --- | --- | --- | --- |
| `rate(v[W])` | Range vector | Instant vector | Tốc độ/giây của Counter, hỗ trợ histogram phù hợp |
| `increase(v[W])` | Range vector | Instant vector | Mức tăng ước lượng trong cửa sổ |
| `irate(v[W])` | Range vector | Instant vector | Tốc độ từ hai samples cuối |
| `delta(v[W])` | Range vector | Instant vector | Chênh lệch cho Gauge |
| `avg_over_time(v[W])` | Range vector | Instant vector | Trung bình các samples theo cửa sổ |
| `sum_over_time(v[W])` | Range vector | Instant vector | Tổng các samples trong cửa sổ |
| `count_over_time(v[W])` | Range vector | Instant vector | Số samples, không phải tổng giá trị |
| `histogram_avg(v)` | Instant vector | Instant vector với float samples | Trung bình quan sát từ native histogram |
| `histogram_count(v)` | Instant vector | Instant vector với float samples | Số quan sát của native histogram |
| `histogram_sum(v)` | Instant vector | Instant vector với float samples | Tổng giá trị quan sát của native histogram |
| `histogram_quantile(q, v)` | Scalar `q` + instant vector | Instant vector với float samples | Ước lượng quantile từ classic/native histograms |
| `sum by (...) (v)` | Instant vector | Instant vector | Tổng cùng nhóm labels; cần tương thích kiểu sample |
| `absent(v)` | Instant vector | Instant vector | Phát hiện không có phần tử |
| `vector(s)` | Scalar | Instant vector | Tạo một sample float không nhãn |
| `scalar(v)` | Instant vector | Scalar | Ép về số nếu có đúng một float sample thích hợp |

**Cần phân biệt chữ ký PromQL với hỗ trợ từng sample type.** Ví dụ `avg_over_time(v[5m])` đúng kiểu range vector, nhưng nếu range của một series chứa cả float và histogram, hàm có thể bỏ series ấy kèm **warn-level annotation**.

### 3.4. Ba kiểu kết quả “không có số” khác nhau

| Hiện tượng | Đặc điểm | Cách kiểm tra |
| --- | --- | --- |
| **Query type error** | API thường trả lỗi, không có vector hợp lệ | Đọc `errorType`/`error`; kiểm tra chữ ký hàm |
| **Empty vector** | Query hợp lệ, `result=[]` | Xem raw series, labels, range window, warnings |
| **Sample có NaN** | Có phần tử nhưng giá trị float `NaN` | Kiểm tra phép chia 0/0, quantile thiếu quan sát, hàm chuyển kiểu |

Không coi “không có result” là 0, cũng không coi mọi result rỗng là do Prometheus không scrape được.

## 4. Classic histogram và native histogram là hai kiểu lưu khác nhau

### 4.1. Classic histogram: mỗi bucket là một float Counter series

Một classic histogram latency có exposition tương tự:

~~~text
# HELP http_request_duration_seconds Duration of HTTP requests.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 30
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 90
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 100
http_request_duration_seconds_sum{service="checkout"} 21.5
http_request_duration_seconds_count{service="checkout"} 100
~~~

Trong Prometheus TSDB, những series `_bucket`, `_sum`, `_count` thường được xử lý như **float samples**. `le` là label chỉ upper bound của bucket; bucket counts của classic histogram có tính **cộng dồn**.

Các truy vấn:

~~~promql
# Request observations/giây theo service.
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

# Trung bình latency (giây/request).
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

# P95 từ classic buckets. Phải giữ le khi cộng bucket rates.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Không tính p95 từ `_sum / _count`**: đó là trung bình, không phải phân vị. Cũng không bỏ `le` trước khi gọi `histogram_quantile()` trên classic buckets.

### 4.2. Native histogram: một sample lưu phân bố

Native histogram có thể được lưu/đọc dưới **cùng một tên metric gốc**, ví dụ `http_request_duration_seconds`, mà mỗi sample chứa count/sum và phân bố buckets bên trong. Nó không bắt buộc phải được hiển thị thành nhiều float series có nhãn `le`.

~~~text
Tên series: http_request_duration_seconds{service="checkout",instance="api-01"}
Kiểu sample: native histogram
Thành phần: count, sum, bucket distribution, schema/flavor và thông tin liên quan
~~~

Kết quả của:

~~~promql
rate(http_request_duration_seconds[5m])
~~~

có thể vẫn là **instant vector chứa histogram samples**, biểu diễn tốc độ count/sum/buckets theo giây, chứ **không phải một số requests/giây float**.

**Counter histogram và gauge histogram:** Native histogram có thể biểu diễn phép đo tích lũy (counter histogram) hoặc phân bố trạng thái hiện tại (gauge histogram). Với counter histogram, dùng `rate()` hoặc `increase()` để tính tốc độ/mức tăng; với gauge histogram, dùng `delta()` khi muốn lấy chênh lệch giữa các samples phù hợp. Dùng hàm sai ngữ nghĩa có thể dẫn tới chú giải cảnh báo. Kiểm tra flavor của metric, không chỉ kiểm tra nó có buckets.

Nếu muốn lấy số quan sát/giây từ histogram:

~~~promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
~~~

Nếu muốn tổng thời gian/giây:

~~~promql
histogram_sum(
  rate(http_request_duration_seconds[5m])
)
~~~

Nếu muốn latency trung bình:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

Nếu muốn p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

**Không thêm `by (le)` cho native histogram aggregation** nếu metric chỉ chứa native histogram samples: bucket layout nằm trong sample histogram, không nằm ở label `le`.

### 4.3. Bảng chuyển đổi truy vấn classic → native

| Mục tiêu | Classic histogram float series | Native histogram samples |
| --- | --- | --- |
| Tổng quan sát/s | `sum by(service)(rate(metric_count[5m]))` | `histogram_count(sum by(service)(rate(metric[5m])))` |
| Tổng giá trị/s | `sum by(service)(rate(metric_sum[5m]))` | `histogram_sum(sum by(service)(rate(metric[5m])))` |
| Trung bình | `sum(rate(metric_sum[5m])) / sum(rate(metric_count[5m]))` | `histogram_avg(sum(rate(metric[5m])))` |
| P95 | `histogram_quantile(0.95,sum by(le,service)(rate(metric_bucket[5m])))` | `histogram_quantile(0.95,sum by(service)(rate(metric[5m])))` |
| Kiểu output của `rate()` | Float trên từng `_bucket/_sum/_count` | Histogram khi input toàn native histogram cùng series |

Trong bảng, `metric` đại diện cho tên metric gốc. Không sao chép nguyên chữ `metric` vào môi trường thật; dùng tên xuất hiện trong `/metrics` hoặc API và chú ý loại histogram đã bật ở ứng dụng.

### 4.4. Hai hình thức có thể cùng tồn tại

Một ứng dụng hoặc một đợt chuyển đổi có thể xuất **classic buckets và native histogram đồng thời**, tùy client/registry và cấu hình scrape. Điều này không có nghĩa mọi series chứa mixed float/histogram. Thường classic `_bucket`, `_sum`, `_count` là các series riêng, còn native histogram nằm ở metric gốc.

**Mixed samples trong một range** nghĩa là **cùng một time series** tại những thời điểm khác nhau đã có cả float và histogram samples. **Mixed sample types trong một aggregation** có thể xuất hiện khi các **series khác nhau** của cùng nhóm aggregation mang float/histogram tại cùng thời điểm. Đây là hai cơ chế riêng và có cảnh báo khác nhau.

## 5. Điều gì xảy ra khi trộn float và native histogram trong một range?

### 5.1. Trường hợp thường gặp khi rollout

Giả sử cùng một series:

~~~text
metric name: request_duration_seconds
labels: {job="api",instance="api-01"}

12:00:00   float sample
12:00:15   float sample
12:00:30   native histogram sample
12:00:45   native histogram sample
~~~

Tại thời điểm `12:00:45`, range `[1m]` có thể chứa cả float lẫn histogram. Query:

~~~promql
rate(request_duration_seconds{instance="api-01"}[1m])
~~~

vẫn là cú pháp hợp lệ: `rate()` nhận range vector. Nhưng **không thể coi một float ở đầu range là histogram count/sum/buckets để tính tiếp**. Theo ngữ nghĩa của các hàm Counter hỗ trợ native histograms, `rate()` khi gặp cả float và histogram samples trong **cùng range element** sẽ **bỏ phần tử này khỏi kết quả**, kèm **warn-level annotation**.

Kết quả có thể là:

~~~text
HTTP API status: success
PromQL result: vector rỗng đối với instance api-01
Warnings: thông báo phần tử bị bỏ vì trộn float và histogram samples
~~~

Không được tự suy ra `rate=0` hoặc target `up=0`. Raw metrics vẫn có thể được scrape thành công; lỗi nằm ở **khả năng sử dụng đồng thời những kiểu sample khác nhau trong một hàm**.

### 5.2. Vì sao lỗi có thể tự biến mất sau một thời gian?

Nếu sau rollout exporter chỉ gửi native histogram samples, thì sau khi những float samples cũ **ra khỏi cửa sổ `[W]`**, range không còn mixed và `rate()` lại có thể trả histogram sample hợp lệ.

Ví dụ scrape 15 giây, query `rate(...[5m])`: khoảng thời gian warning có thể kéo dài trong phạm vi những lần đánh giá có cửa sổ chứa **cả** hai loại samples, không phải nhất thiết đúng 5 phút vì còn khoảng trống, staleness, timestamps và biên cửa sổ. **Không dùng việc warning tự hết làm bằng chứng rollout an toàn**; vẫn cần kiểm tra query downstream, recording rules và giai đoạn chuyển tiếp.

### 5.3. Hàm nào có hành vi tương tự?

| Hàm trên range vector | Khi một series có cả float + native histogram trong range | Lưu ý |
| --- | --- | --- |
| `rate()` | **Bỏ series**, warn-level annotation | Counter rate, kết quả native histogram nếu range histogram-only |
| `increase()` | **Bỏ series**, warn-level annotation | Counter increase, tránh diễn giải thiếu series là 0 |
| `delta()` | **Bỏ series**, warn-level annotation | Dùng cho Gauge, cũng cần các samples tương thích |
| `avg_over_time()` | **Bỏ series**, warn-level annotation | Trung bình không thể gộp trực tiếp float và histogram |
| `sum_over_time()` | **Bỏ series**, warn-level annotation | Tổng không thể gộp trực tiếp hai kiểu samples |
| `min_over_time()` / `max_over_time()` | Chỉ xét **float samples**, bỏ qua histogram samples; có thể có info annotation | Không phù hợp để lấy đỉnh bucket distribution |
| `quantile_over_time()` | Chỉ xét float samples, bỏ qua histogram samples; có thể có info annotation | Không phải cách tính quantile từ native hist |
| `count_over_time()` | Đếm **cả hai kiểu** sample | Số samples, không phải số quan sát trong histogram |
| `present_over_time()` | Xác định có bất kỳ sample nào trong range | Không kết luận sample là float hay histogram |
| `last_over_time()` | Lấy sample gần nhất trong range | Kiểu sample kết quả tùy sample cuối |

**Không đưa mọi hàm vào cùng một quy tắc.** Ví dụ `irate()` chỉ dựa vào **hai samples cuối** trong range: trường hợp hai samples cuối khác kiểu cũng có thể bị loại kèm warning, nhưng các samples cũ hơn trong cửa sổ không có cùng vai trò như `rate()`.

### 5.4. Chẩn đoán bằng query từng lớp

Giả sử query cuối cùng mất một instance:

~~~promql
sum by (service) (
  rate(request_duration_seconds[5m])
)
~~~

Hãy lần lượt kiểm tra:

~~~promql
# Có được quản lý và scrape thành công không?
up{job="api"}

# Raw selector: có dữ liệu ở thời điểm hiện tại?
request_duration_seconds{job="api"}

# Tốc độ từng instance, chưa aggregate.
rate(request_duration_seconds{job="api"}[5m])

# Đếm tổng số samples trong range (float và histogram).
count_over_time(request_duration_seconds{job="api"}[5m])

# Sau đó mới aggregate.
sum by (service) (rate(request_duration_seconds{job="api"}[5m]))
~~~

Nếu `count_over_time()` có dữ liệu nhưng `rate()` mất instance, cần kiểm tra **warnings trong API**, mẫu kiểu histogram/float và khả năng reset/đổi layout, thay vì tự gán một giá trị 0.

## 6. Aggregation: cùng nhóm nhưng khác loại mẫu

### 6.1. sum và avg yêu cầu kết hợp mẫu tương thích

Giả sử một biểu thức instant vector chứa:

~~~text
series A: {service="checkout",instance="a"} float 12.0
series B: {service="checkout",instance="b"} native histogram
~~~

Khi gọi:

~~~promql
sum by (service) (
  some_metric{service="checkout"}
)
~~~

hai series cùng nhóm `service="checkout"` nhưng **khác loại sample**. Prometheus không thể cộng một scalar float với một phân bố histogram theo nghĩa `sum` của nhóm. Kết quả nhóm mixed này có thể **bị bỏ khỏi output** và được ghi nhận bằng **warn-level annotation**.

Tương tự với `avg by(service)(...)`: trung bình giữa một số đơn và một histogram không được định nghĩa như trung bình của hai floats.

### 6.2. Điều gì xảy ra với các nhóm không bị mixed?

Nếu:

~~~text
service="checkout": một float + một histogram → nhóm không hợp lệ
service="inventory": hai float             → nhóm hợp lệ
service="billing":  hai native histograms  → nhóm hợp lệ khi schemas tương thích
~~~

thì query có thể **chỉ bỏ nhóm checkout**, còn inventory và billing vẫn trả kết quả. Đây là trường hợp nguy hiểm: dashboard tổng nhìn có vẻ đầy đủ, nhưng **một số service biến mất** khỏi aggregation.

Với native histograms cùng nhóm, phép cộng/trung bình cũng đòi hỏi **bucket layouts có thể tương thích/convert**; một số layout không tương thích có thể khiến nhóm bị bỏ và phát warning. Không mặc định mọi native histograms từ những SDK/phiên bản khác nhau đều cộng được một cách không điều kiện.

### 6.3. Hàm aggregation khác nhau xử lý histogram ra sao?

| Aggregation/operator | Float + histogram cùng nhóm | Cách đọc |
| --- | --- | --- |
| `sum` | Nhóm mixed không hợp lệ, warn-level annotation | Chỉ cộng cùng kiểu phù hợp |
| `avg` | Nhóm mixed không hợp lệ, warn-level annotation | Trung bình không phải ép histogram thành float |
| `min` / `max` | Bỏ qua histogram samples, info-level annotation trong trường hợp phù hợp | Chỉ so sánh float |
| `topk` / `bottomk` | Chọn dựa trên float; bỏ histogram samples | Không xếp hạng histogram trực tiếp |
| `count` | Đếm phần tử float và histogram | Không quan tâm giá trị |
| `group` | Một sample có giá trị 1 theo nhóm có phần tử | Kiểm tra hiện diện |

**Không nhầm `count(metric)` với `histogram_count(metric)`**:

- `count(metric)` đếm số **series/instant-vector elements** trong nhóm.
- `histogram_count(metric)` lấy **số quan sát nằm trong mỗi native histogram sample** (thường là con số khác xa số series).
- `count_over_time(metric[5m])` đếm số **samples theo thời gian** của mỗi series, không phải histogram observations.

Ví dụ nếu một histogram sample biểu diễn **30.000 requests**, thì `histogram_count(...)` có thể trả 30.000; `count(...)` trên một series histogram có thể chỉ trả **1**.

### 6.4. Tránh gộp nhiều tên metric vào cùng một sum

Ví dụ nguy hiểm:

~~~promql
# Không nên trộn metric classic _count và native histogram metric gốc.
sum by (service) (
  {__name__=~"http_request_duration_seconds|http_request_duration_seconds_count"}
)
~~~

Nếu một phần input là native histogram, phần còn lại là float, việc bỏ nhãn `__name__` khi `sum by(service)` có thể đưa hai kiểu vào cùng nhóm và gây warning. Ngay cả khi tất cả là float, tổng giá trị của các metrics có **đơn vị/ý nghĩa khác nhau** vẫn có thể vô nghĩa.

Hãy **đổi về đại lượng float cùng đơn vị trước khi tổng hợp**:

~~~promql
# Số quan sát/giây từ native histogram.
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
~~~

Hoặc dùng classic `_count` với một query **riêng** trong giai đoạn di trú. Không cộng bừa classic count và native histogram count nếu cùng requests đã được instrument bằng cả hai; có thể **đếm hai lần**.

## 7. Phép toán nhị phân: numeric float không tự kết hợp với histogram

### 7.1. Phép cộng/trừ giữa hai native histograms

Một phép cộng hai histogram samples có thể hợp lệ khi hai histograms tương thích:

~~~promql
histogram_metric_a + histogram_metric_b
~~~

Nó cộng các count, sum và bucket populations phù hợp. Phép trừ cũng có ngữ nghĩa histogram tương ứng, nhưng không nên tự hiểu mọi kết quả là một **counter histogram** còn đơn điệu: trừ histogram có thể tạo dạng gauge histogram. Đây là thao tác chuyên biệt, không phải cách thông thường để tính latency trung bình.

### 7.2. Float và histogram trong arithmetic

PromQL hỗ trợ **một số** phép toán giữa histogram và số float. Ví dụ:

~~~promql
# Histogram / scalar: chia count, sum, bucket populations cho 2.
histogram_metric / 2

# Histogram * scalar: scale các thành phần theo 2.
histogram_metric * 2
~~~

Kết quả có thể **vẫn là histogram**, không tự trở thành float. Những phép toán không được định nghĩa giữa các sample types (như cộng float sample với histogram sample) khiến phần tử/cặp không hợp lệ bị loại, thường kèm **info-level annotation**.

Các phép toán histogram phụ thuộc **thứ tự toán hạng**. Ví dụ `histogram / scalar` có thể hợp lệ, nhưng `scalar / histogram` không phải phép chia số học thông thường có nghĩa với phân bố. Cần đối chiếu bảng operators theo phiên bản Prometheus khi dùng arithmetic nâng cao.

### 7.3. Lọc bằng so sánh

Với float samples:

~~~promql
up{job="api"} == 0
~~~

lọc targets có giá trị 0. Nhưng với histogram samples, không thể áp mọi phép so sánh `<`, `>` như thể histogram là một số latency đơn.

Thay vì:

~~~promql
# Không nên xem histogram sample trực tiếp là latency scalar.
http_request_duration_seconds > 0.5
~~~

hãy chuyển histogram thành float có nghĩa:

~~~promql
# Ví dụ: p95 latency > 0.5 giây khi input là native histogram.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
) > 0.5
~~~

**Một điều kiện so sánh trên native histogram trực tiếp có thể bỏ phần tử**, không phải trả “false” hay 0 như bạn kỳ vọng.

### 7.4. Set operators không phải phép tính số học

~~~promql
metric_a or metric_b

metric_a and metric_b

metric_a unless metric_b
~~~

Các toán tử tập hợp `or`, `and`, `unless` xét **sự có mặt/ghép nhãn của phần tử**, không bắt buộc phải tính toán trực tiếp count/sum của histogram. Chúng có thể dùng với instant vectors chứa float hoặc histogram samples.

Tuy nhiên, `or vector(0)` trên một tập native histograms có thể tạo thêm **một float sample không nhãn**. Nếu kết quả sau đó được `sum()` cùng nhóm hoặc ép arithmetic không phù hợp, warning/loại phần tử có thể xảy ra. **Không dùng fallback 0 tùy tiện để vá histogram bị thiếu.**

## 8. Các hàm histogram: đầu vào và đầu ra cụ thể

### 8.1. histogram_count, histogram_sum, histogram_avg

Các hàm này đọc **native histogram samples** và tạo float samples:

~~~promql
# Requests/giây được thể hiện trong histogram rate.
histogram_count(
  rate(http_request_duration_seconds[5m])
)

# Tổng độ dài request (seconds)/giây.
histogram_sum(
  rate(http_request_duration_seconds[5m])
)

# Trung bình latency (seconds/request).
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

Về mặt toán học, khi count khác 0:

\[
\operatorname{histogram\_avg}(h)
\approx
\frac{\operatorname{histogram\_sum}(h)}
     {\operatorname{histogram\_count}(h)}
\]

Nhưng dùng `histogram_avg(h)` giúp biểu đạt đúng ý định. Nếu input là **float sample**, các hàm histogram chuyên biệt thường **bỏ qua phần tử float** thay vì coi nó là một histogram chứa đúng một quan sát. Đây không phải bằng chứng series nguồn không tồn tại.

### 8.2. histogram_quantile với classic và native

Classic:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Native:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Cả hai biểu thức cho **float samples thể hiện ước lượng p95 latency**, nhưng **kiểu dữ liệu đầu vào của `histogram_quantile()` khác nhau bên trong instant vector**:

- Classic là một nhóm nhiều float `_bucket` với nhãn `le`.
- Native là một histogram sample chứa phân bố.

Với classic histogram, cần bucket `+Inf` và đủ cấu trúc buckets để ước lượng; một số dữ liệu bucket không đơn điệu có thể được hàm điều chỉnh và kèm thông tin chú giải. Với native histogram, layout/resolution và sự tương thích khi cộng nhóm ảnh hưởng đến kết quả.

Khi **không có quan sát** trong các buckets đủ điều kiện, `histogram_quantile` có thể trả `NaN`; khi input rỗng có thể trả **vector rỗng**. Cả hai khác sample bằng 0.

### 8.3. histogram_fraction và bucket semantics

Một cách trả lời “bao nhiêu phần trăm requests mất dưới 0.3 giây” với native histogram là dùng hàm phù hợp:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Hàm này ước lượng **tỷ phần quan sát trong đoạn [0, 0.3]** theo bố cục native histogram, trả float trong tình huống hợp lệ. Giá trị là **ước lượng**, phụ thuộc độ phân giải buckets. Nếu dùng classic histogram, thường lấy bucket cumulative có ngưỡng phù hợp rồi chia cho `+Inf` count; không xem hai dạng buckets giống nhau hoàn toàn.

Không áp histogram_fraction vào một Counter float thông thường rồi diễn giải kết quả rỗng là 0% request đạt ngưỡng.

### 8.4. Không phải mọi hàm có tên “histogram” đều trả histogram

| Hàm | Đầu vào trong vector | Output sample | Sai lầm thường gặp |
| --- | --- | --- | --- |
| `rate(native_hist[5m])` | Range histogram samples | Histogram sample | Xem output như một request-rate float |
| `histogram_count(rate(...))` | Instant histogram | Float | Nhầm count observations với count series |
| `histogram_sum(rate(...))` | Instant histogram | Float | Nhầm tổng độ dài với trung bình |
| `histogram_avg(rate(...))` | Instant histogram | Float | Nhầm giá trị với quantile p95 |
| `histogram_quantile(0.95, ...)` | Classic bucket floats hoặc native histogram | Float | Bỏ `le` với classic hoặc thêm `le` với native |
| `histogram_fraction(a,b,...)` | Histogram phù hợp | Float | Xem tỷ phần ước lượng là giá trị chính xác của mỗi request |

## 9. “Mẫu số” trong phép chia: phép chia bằng 0, dữ liệu mất và lỗi nhãn

### 9.1. Tính trung bình với float numerator/denominator hợp lệ

Với classic histogram:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Với native histogram, cách tương đương:

~~~promql
histogram_sum(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
/
histogram_count(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Ở đây **cả tử số và mẫu số cuối cùng đều là float samples** (số độ dài/giây và số quan sát/giây). Phép chia ra seconds/request, **không tạo histogram mới**.

### 9.2. Ba trạng thái không được nhập làm một

| Tử số float | Mẫu số float | Kết quả khi labels match | Cách đọc |
| ---: | ---: | --- | --- |
| 5 | 10 | `0.5` | Có tỷ lệ hữu hạn |
| 0 | 10 | `0` | Kết quả thật bằng 0 |
| 0 | 0 | `NaN` | 0/0 không xác định |
| 5 | 0 | `+Inf` | Chia số dương cho 0 |
| Có sample | Không có sample cùng labels | **Vector rỗng** | Không có cặp phép chia để tính |
| Histogram sample | Float sample | Phép toán phụ thuộc hỗ trợ histogram/chiều toán hạng | Không mặc định coi histogram là số |

Đừng viết:

~~~promql
# Chia histogram sample trực tiếp cho một float
# không đồng nghĩa với request average.
rate(http_request_duration_seconds[5m])
/
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

Phép chia như trên nếu hợp lệ với histogram ở bên trái sẽ tạo **histogram được scale**, không phải một float “thời gian trung bình”. Muốn số trung bình phải dùng `histogram_avg` hoặc `histogram_sum / histogram_count`.

### 9.3. Sửa lỗi denominator missing theo đúng nguyên nhân

Nếu biểu thức chia hai vectors trả rỗng:

1. Kiểm tra từng vế có series nào không.
2. Xem `job`, `instance`, `service`, `le`, `route`, `status` có làm vector matching thất bại không.
3. Kiểm tra numerator/denominator là float hay histogram samples.
4. Nếu denominator **bằng 0**, tỷ lệ có thể không có ý nghĩa; báo “insufficient traffic” thay vì tự gán 0%.
5. Nếu denominator **không có dữ liệu**, kiểm tra scrape, instrumentation, recording rules và warning/infos.

Ví dụ error rate là phép chia của **các float Counter rates**:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Khi không có series 5xx, tử số có thể rỗng; khi tổng requests rate bằng 0, 0/0 cho NaN. Dùng baseline có điều kiện và ngưỡng traffic một cách rõ ràng, nhưng **đừng làm mất chỉ báo scrape failure**. Những vấn đề này là phép chia của float samples, không phải cảnh báo trộn histogram.

### 9.4. clamp_min không chữa được sai sample type

~~~promql
clamp_min(http_requests_total, 1)
~~~

`clamp_min` hoạt động trên float samples; histogram samples bị bỏ qua theo ngữ nghĩa của hàm. **Không dùng `clamp_min(native_histogram, 1)` để “biến histogram thành float”**. Trước hết phải chọn đại lượng cần trích như `histogram_count` hay `histogram_sum`, rồi mới cân nhắc kiểm soát mẫu số.

Ngay cả với float denominator, `clamp_min(..., 1e-9)` chỉ tránh chia cho đúng 0; nó **không tự chứng minh kết quả ratio có nghĩa nghiệp vụ** khi không có quan sát.

## 10. Cảnh báo thông tin và cảnh báo nghiêm trọng nằm ở đâu?

### 10.1. HTTP API có thể trả warnings và infos cùng status success

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "Thông báo minh họa: một phần tử bị bỏ do sample types không phù hợp"
  ]
}
~~~

**Thông báo trên là ví dụ mô tả**, không phải nội dung lỗi nguyên văn do bất kỳ bản Prometheus cụ thể nào phát ra. Khi truy vấn thật, hãy giữ nguyên thông báo server cung cấp để xác định vấn đề. Một số phiên bản có thêm trường `infos` cho các thông tin mức thấp hơn. Cả hai là **annotations cho kết quả evaluation**, không phải labels của một time series.

Vì vậy:

- `status="success"` nghĩa là request/query hoàn tất về mặt API, **không đảm bảo đủ mọi series dự kiến**.
- `data.result=[]` có thể là không match, không có samples, hoặc các phần tử bị bỏ vì vấn đề kiểu dữ liệu.
- `warnings`/`infos` cung cấp thông tin chẩn đoán bổ sung; client có thể hiển thị chúng không nổi bật hoặc không hiển thị đầy đủ.
- Không dựa chỉ vào Grafana legend để kết luận dữ liệu nguồn không có.

### 10.2. Gọi API để xem chú giải

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(http_request_duration_seconds[5m])'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds[5m]))'
~~~

Trong môi trường có `jq`:

~~~bash
curl --silent --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(http_request_duration_seconds[5m])' \
  | jq '{status, warnings, infos, data}'
~~~

Không phải truy vấn nào cũng trả các trường `warnings`/`infos`. Nếu không có vấn đề, chúng có thể **vắng mặt**. Một số warnings chỉ phát sinh khi một chuỗi thực sự chứa mixed sample types hoặc khi một nhóm aggregation có inputs không tương thích; bạn không thể tạo warning kiểu này bằng cách chỉ viết một selector rỗng.

### 10.3. Phân biệt các mức sự cố

| Trường hợp | Thường thấy ở API | Hành động |
| --- | --- | --- |
| Sai chữ ký hàm, cú pháp sai | `status: error` và `errorType`/`error` | Sửa PromQL |
| Không có target/metric/nhãn phù hợp | `status: success`, vector rỗng | Kiểm tra source, labels, lookback |
| Input range có float + hist | Success nhưng có phần tử mất và warn annotation | Kiểm tra chuyển đổi kiểu samples, query range |
| Aggregation trộn float + hist | Success nhưng một số groups bị bỏ và warn annotation | Tách/chuẩn hóa loại sample trước aggregate |
| Hàm chỉ xử lý float gặp histogram | Có thể bỏ histogram và info annotation | Chọn hàm histogram tương ứng |
| Một số bucket layouts native không tương thích | Có thể loại nhóm/hàm và phát chú giải | Kiểm tra schema, instrumentation và tương thích |
| Ratio float `0/0` | Sample `NaN` | Kiểm tra lưu lượng, mẫu số và ý nghĩa hiển thị |
| Biểu đồ thiếu series nhưng API có dữ liệu | Grafana filters/transforms/step | Kiểm tra Query Inspector và raw API |

**Không cố gắng gán lại warning trong API thành một giá trị metric 0.** Warning nói về mức độ đầy đủ/tính hợp lệ của phép đánh giá, không phải một phép đo nghiệp vụ.

## 11. Migration: từ classic sang native histogram không làm dashboard đứt gãy

### 11.1. Bước 1 — Kiểm kê nguồn dữ liệu

Ghi lại những thông tin sau cho từng service:

- Phiên bản client/registry xuất metrics, exporter/remote-write backend.
- Tên metric classic `_bucket`, `_sum`, `_count` và tên native histogram tương ứng.
- Scrape `job`, target labels `service`, `instance`, `environment`, `route`.
- Query Grafana/recording/alerting rules đang dùng classic buckets hay native histograms.
- Những đường xử lý downstream có hỗ trợ native histogram hay chỉ float.

Đừng giả định chỉ nâng phiên bản Prometheus là đủ để mọi SDK, exporter, remote storage và dashboard có thể dùng native histogram theo cùng cách.

### 11.2. Bước 2 — Viết hai biểu thức rõ ràng và kiểm thử song song

Classic p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Native p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Chạy song song để kiểm tra:

1. Có cùng nhóm `service`/`instance` và retention/time range mong đợi không?
2. Hai loại histogram có cùng quần thể requests và đơn vị giây không?
3. Bucket boundaries/layout làm sai số quantile khác nhau không?
4. Có warning khi aggregate nhiều exporters cùng nhóm không?
5. Trong khoảng rollout, có time series chuyển từ float sang histogram ngay trên **cùng tên/bộ labels** không?

**Không kỳ vọng hai p95 phải bằng nhau đến từng chữ số**, vì classic histogram và native histogram có độ phân giải buckets khác nhau, và quantile là ước lượng.

### 11.3. Bước 3 — Giới hạn trộn sai

- Nếu cần giữ classic trong giai đoạn chuyển tiếp, duy trì query cổ điển cho phần classic.
- Với native histogram, query theo đúng tên metric và dùng `histogram_count/sum/avg/quantile`.
- Nếu metric chuyển sample type ngay trong cùng series, biết rằng một số range functions có thể **bỏ series trong cửa sổ giao thời**; chọn thời gian cutover và cảnh báo monitoring phù hợp.
- Không “hàn” dữ liệu float và histogram bằng `or vector(0)` hoặc `sum` không kiểm soát.
- Khi query mất service, kiểm tra warning API rồi mới thay labels hoặc thay range.

### 11.4. Bước 4 — Kiểm tra alerting và recording

Một rule alert p95:

~~~yaml
groups:
  - name: http-latency
    rules:
      - alert: CheckoutHighP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by (service) (
              rate(http_request_duration_seconds{service="checkout"}[5m])
            )
          ) > 0.5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "P95 latency của {{ $labels.service }} trên 0.5 giây"
~~~

Đây là **ví dụ chỉ áp dụng cho native histogram metric**; nếu nguồn còn classic, phải dùng truy vấn bucket tương ứng.

**Quan trọng:** khi query trả vector rỗng do một group bị bỏ vì mixed samples, điều kiện `> 0.5` **không có phần tử để tạo alert**. Không nên kết luận service khỏe chỉ vì alert high latency không firing. Thêm kiểm tra **sự hiện diện của series cần thiết**, trạng thái scrape và quan sát warnings trong quy trình deploy/migration.

### 11.5. Recording rule chuẩn hóa ra float

Một recording rule có thể cung cấp request rate kiểu float cho dashboards:

~~~yaml
groups:
  - name: http-native-hist
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            histogram_count(
              rate(http_request_duration_seconds[5m])
            )
          )
~~~

Kết quả của `histogram_count` là float. Điều đó giúp downstream panels không cần xử lý histogram trực tiếp, nhưng **không sửa lỗi nguồn mixed range**; nếu `rate()` đã bỏ một series, rule sẽ thiếu contribution đó.

Đặt tên recording metric theo unit/cadence và xác nhận không ghi đè một recording rule khác dùng classic count tạo ra dữ liệu trùng.

## 12. Lab: kiểm tra chữ ký hàm, output và histogram

Lab chạy trên một Prometheus đang hoạt động. Các truy vấn trong bước 1–3 có thể chạy **không cần native histogram exporter**. Bước 4–6 yêu cầu một metric native histogram thật; nếu môi trường lab chỉ có classic histograms, làm phần classic và ghi rõ giới hạn, **không giả vờ đã kiểm tra native histogram**.

### 12.1. Bước 1 — Kiểu của biểu thức

Chạy từng dòng riêng trong Prometheus UI:

~~~promql
# Instant vector: một phần tử float bằng 1.
vector(1)

# Scalar: một giá trị float duy nhất.
1 + 2

# Range vector (chỉ có sample nếu metric tồn tại).
up[5m]

# Instant vector kết quả từ range function.
count_over_time(up[5m])
~~~

Ghi lại result type và sample type. `up[5m]` được PromQL nhận như range vector, còn `count_over_time` trả instant vector chứa **float sample count** cho mỗi series có dữ liệu.

### 12.2. Bước 2 — Cố ý đưa sai kiểu đầu vào

~~~promql
# CÓ CHỦ ĐÍCH SAI: rate cần range vector.
rate(vector(1))

# CÓ CHỦ ĐÍCH SAI: sum không nhận range vector.
sum(up[5m])
~~~

Ghi lại error. Hai lỗi này khác với “hàm chạy được nhưng bỏ phần tử” do trộn float/native histogram. Trong production, không gửi truy vấn lỗi liên tục qua dashboard làm tăng lỗi logging và chi phí query.

### 12.3. Bước 3 — Nhìn float sample và NaN

~~~promql
# Có phần tử và giá trị bằng 0.
vector(0)

# Có phần tử và giá trị NaN.
vector(0 / 0)

# Vector rỗng nếu không có job này.
up{job="khong-ton-tai-trong-lab"}

# Counter scrape monitoring hiện có.
up
~~~

Ghi rõ **vector rỗng khác sample 0 hoặc NaN**. API có thể trả `status=success` với cả ba loại tình huống. Nếu tên job ví dụ thật sự tồn tại, chọn một tên khác chắc chắn không khớp lab.

### 12.4. Bước 4 — Kiểm tra histogram type thật

Nếu hệ thống có native histogram:

~~~promql
# Thay my_request_duration_seconds bằng tên native histogram có thật.
my_request_duration_seconds

# Native histogram rate; output có thể vẫn là histogram.
rate(my_request_duration_seconds[5m])

# Đếm quan sát/giây → float.
histogram_count(rate(my_request_duration_seconds[5m]))

# Tổng giá trị/giây → float.
histogram_sum(rate(my_request_duration_seconds[5m]))

# Latency trung bình → float.
histogram_avg(rate(my_request_duration_seconds[5m]))
~~~

Các kết quả chỉ xuất hiện nếu metric tồn tại, có loại sample phù hợp và đủ samples trong cửa sổ. Kiểm tra raw result/API để phân biệt phần tử native histogram và float. **Không xem vector rỗng từ `histogram_avg` là “trung bình bằng 0”** nếu source thực chất là float metric.

Nếu chỉ có classic histogram, thử:

~~~promql
rate(http_request_duration_seconds_bucket[5m])

histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Phần classic chỉ chạy khi có tên metric/labels tương ứng. Không tự đổi raw `_bucket` sang native bằng cách sửa query.

### 12.5. Bước 5 — Thử warning mixing ở môi trường thử nghiệm

Khi đã có ít nhất một native histogram sample mang nhãn:

~~~promql
# CÓ CHỦ ĐÍCH để quan sát nhóm aggregation trộn loại mẫu.
# rate(native_histogram[5m]) cho histogram samples;
# vector(1) cho một float sample không nhãn.
sum(
  rate(my_request_duration_seconds[5m]) or vector(1)
)
~~~

Trên các series native histogram có nhãn `job/instance/...`, `or` với một float sample không nhãn có thể giữ **cả hai kiểu samples** trong tập đầu vào, rồi `sum()` không thể gộp cùng nhóm không nhãn và sẽ báo **warn-level annotation** kèm bỏ group. Nếu kết quả khác, kiểm tra có thật sự có native histogram sample ở vế trái, nhãn của mỗi phần tử và việc `or` có giữ cả hai hay không.

Đây là **truy vấn chẩn đoán có chủ ý để học**, không dùng trong recording/alerting rules production. Nó không thay đổi dữ liệu trong TSDB. Không nên áp dụng cho hàng triệu series hoặc môi trường hạn chế tài nguyên.

Để quan sát **mixed samples theo thời gian trên cùng một series**, cần một environment kiểm thử nơi một exporter thực sự đổi kiểu sample và giữ nguyên tên/bộ labels, rồi truy vấn `rate(...[W])` trong cửa sổ giao thời. Bài này **không khuyến khích cố tình thay đổi loại sample ở hệ thống production** chỉ để tạo warning.

### 12.6. Bước 6 — Quan sát API annotations

~~~bash
curl --silent --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(my_request_duration_seconds[5m]) or vector(1))'
~~~

Với `jq`:

~~~bash
curl --silent --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(my_request_duration_seconds[5m]) or vector(1))' \
  | jq '{status, result: .data.result, warnings, infos}'
~~~

Ghi lại `status`, số result elements và `warnings`. Nếu warnings không có, **không tự nhận bài kiểm chứng mixing PASS**; xác minh sample type, labels và điều kiện đầu vào của truy vấn. Các client khác nhau có thể trình bày warnings theo cách khác nhau.

### 12.7. Bước 7 — So sánh ba kiểu count

~~~promql
# Số time series/instant vector elements được chọn.
count(my_request_duration_seconds)

# Số samples trong cửa sổ 5 phút của mỗi series.
count_over_time(my_request_duration_seconds[5m])

# Số quan sát tích lũy nằm trong native histogram sample.
histogram_count(my_request_duration_seconds)
~~~

Không được kết luận `count(metric)=100` là “100 requests”, hay `count_over_time(metric[5m])=20` là “20 observations trong histogram”. Ba câu trả lời thuộc ba tầng **series, scrape samples, histogram observations** khác nhau.

## 13. Runbook khi series biến mất sau khi sửa hàm PromQL

| Dấu hiệu | Câu hỏi quan trọng | Hướng xử lý |
| --- | --- | --- |
| Query báo lỗi type | Hàm yêu cầu range hay instant vector? | Kiểm tra chữ ký, thêm/bỏ range selector đúng mức |
| Query success nhưng vector rỗng | Source có data không; có warnings không? | Query raw metric, `up`, labels, API annotations |
| `rate(native_hist[5m])` mất instance sau rollout | Cùng series có trộn float và histogram trong range không? | So sánh thời điểm chuyển format, warnings, raw samples |
| `sum by(service)` mất riêng một service | Nhóm đó có float và hist hoặc layout không tương thích không? | Inspect từng series trước aggregate, chuẩn hóa metric types |
| `histogram_avg(float_metric)` rỗng | Input có phải native histogram không? | Dùng công thức/metric phù hợp cho float |
| `histogram_quantile` rỗng/NaN | Không có buckets, 0 observations, thiếu `+Inf` hoặc regex labels sai? | Kiểm tra classic `le`, native sample, count và window |
| P95 classic sai khác p95 native | Bucket layout/resolution, coverage và labels có khác không? | So sánh inputs, đơn vị, requests population |
| Sum nhóm xuất hiện nhưng giá trị thấp bất thường | Một số instances đã bị bỏ khỏi aggregator? | Kiểm tra warnings và `count`/`up` so với inventory |
| `count(metric)` khác histogram_count | Đang đếm series hay requests? | Chọn đúng hàm theo đại lượng cần đo |
| Query có NaN | Có `0/0`, denominator rỗng hay không? | Tách tử/mẫu, kiểm tra traffic và sample types |
| Grafana không có đường nhưng API success | Warnings/infos, time range, step, transforms | Mở Prometheus Table và raw API, rồi Query Inspector |
| Recording alert không firing sau migration | Query mất phần tử do mixed types hoặc thiếu đủ samples? | Kiểm tra rule evaluation, data presence, API warnings |
| Một số series tăng cardinality mạnh | Vừa thêm labels/dual classic-native histograms? | Kiểm tra histogram bucket count, churn và retention |
| Có metric sau scrape nhưng không có ở remote store | Backend có hỗ trợ native histogram và encoding hiện dùng? | Kiểm tra compatibility/remote-write path và error logs |

### 13.1. Quy trình 8 bước theo pipeline

1. **Nguồn:** ứng dụng thực sự xuất classic, native hay cả hai? Có đổi loại sample giữa các lần deploy?
2. **Scrape/discovery:** target `up`, scrape URL, labels, dropped metrics và timestamp có đúng?
3. **Raw selector:** có series và sample ở thời điểm query hay trong cửa sổ tương ứng?
4. **Chữ ký PromQL:** hàm cần instant vector hay range vector; query có type error không?
5. **Sample type:** input là float hay native histogram; có trộn trong cùng range không?
6. **Aggregation:** nhóm `by(...)` có bị gộp float/hist hoặc bucket layout không tương thích không?
7. **Chú giải query:** đọc `warnings`/`infos` qua HTTP API, không chỉ đọc `status`.
8. **Downstream:** kiểm tra recording/alerting, Grafana, remote write, retention, labels và expected targets.

Điều tra **chặng đầu tiên khác kỳ vọng**, thay vì thêm `or vector(0)` để che mất series.

## 14. Cardinality, chi phí tính toán và an toàn thông tin

### 14.1. Classic buckets và native histogram có chi phí khác nhau

Một classic histogram có 10 bucket upper bounds, gồm bucket `+Inf`, thường tạo ít nhất **10 `_bucket` series + `_sum` + `_count`** cho một tổ hợp labels, tức khoảng **12 float series** nếu tất cả được xuất.

Giả sử 20 instances × 30 route templates × 4 status classes = **2.400 tổ hợp**. Với 12 series mỗi tổ hợp:

\[
2.400 \times 12 = 28.800\ \text{float series}
\]

Scrape mỗi 15 giây tương đương khoảng:

\[
28.800 \times 4 = 115.200\ \text{samples/phút}
\]

Đây là **ví dụ lý thuyết**, không tính thêm metrics khác, missing combinations, metadata, transaction sizes hoặc special buckets. Native histograms có thể giảm số time series do phân bố nằm trong một histogram sample, nhưng **mỗi sample native có payload phức tạp hơn float**, và lưu trữ/query cost phụ thuộc buckets, sparsity, encoding và backend. Không khẳng định 1 native histogram luôn nhẹ hơn 12 float samples trong mọi workload.

### 14.2. Dùng histogram đúng nhu cầu

- Chọn các dimensions có tập giá trị hữu hạn như `service`, `route` template, `method` và `status_class`.
- Không thêm `user_id`, email, request ID, session ID, raw URI hoặc token vào histogram labels.
- Đánh giá bucket boundaries/resolution theo SLO; không bật cấu hình quá chi tiết cho mọi endpoint.
- Kiểm tra khả năng native histogram của SDK/exporter, Prometheus, remote write, Grafana và recording rules trước rollout.
- Khi cần trung bình hoặc count từ native histograms, tính qua `histogram_avg/count/sum` thay vì chuyển về float bằng cách làm sai toán tử.
- Đo `prometheus_tsdb_head_series`, scrape sample counts, TSDB pressure, query latency và alert cardinality thực tế.

### 14.3. Warning trong query không phải “chỉ có tính thẩm mỹ”

Nếu một số service bị bỏ khỏi `sum by(service)` mà dashboard vẫn hiển thị các service còn lại, người vận hành có thể:

- Đánh giá sai tổng lưu lượng hoặc tỷ lệ lỗi.
- Bỏ sót độ trễ p95 của nhóm đang gặp sự cố.
- Tạo recording series thiếu một phần contributors mà không phát hiện.
- Dựa trên dữ liệu không đầy đủ để ra quyết định capacity.

Vì vậy, trong quy trình kiểm thử migration, cần **so sánh số targets/series dự kiến, đọc annotations API, xem raw samples và xác minh mỗi label group quan trọng hiện diện**. Không chỉ đánh giá một panel “có vẽ được hay không”.

## 15. Bài tập tự kiểm tra

1. Phân biệt **kiểu biểu thức** `instant vector`/`range vector` với **kiểu float/native histogram sample**.
2. Vì sao `rate(metric)` báo type error nhưng `rate(metric[5m])` có thể chạy dù output rỗng?
3. Một series có float tại `12:00:00` và native histogram tại `12:00:15`, `12:00:30`. Điều gì có thể xảy ra khi chạy `rate(series[1m])` tại `12:00:30`?
4. Vì sao `count_over_time(series[5m])` có thể vẫn trả số samples khi `rate(series[5m])` bỏ series?
5. Với `avg_over_time` và `sum_over_time`, chuyện gì xảy ra khi một range chứa cả float và histogram?
6. Vì sao `min_over_time`/`max_over_time` không thể dùng để tính “bucket max” trực tiếp của native histogram?
7. Trong một `sum by(service)`, nhóm checkout có một float sample và một histogram sample, nhóm billing có hai float samples. Nhóm nào có thể bị bỏ kèm warning?
8. Phân biệt `count(metric)`, `count_over_time(metric[5m])` và `histogram_count(metric)`.
9. Vì sao `histogram_avg(rate(native_hist[5m]))` cho float latency mean, còn `rate(native_hist[5m])` vẫn có thể là histogram?
10. Với classic histogram, tại sao `histogram_quantile` cần các `_bucket` và label `le`?
11. Với native histogram, tại sao không cần `le` khi `sum by(service)(rate(native_hist[5m]))`?
12. Một phần tử có histogram sample bị so sánh trực tiếp với `> 0.5`. Vì sao không thể hiểu nó là phép so sánh latency p95?
13. Vì sao `histogram_metric / 2` không có nghĩa là “latency trung bình mỗi request”?
14. Phân biệt mẫu số **bằng 0** và mẫu số **không có series match** trong một phép chia vector-vector.
15. Vì sao `histogram_count(float_metric)` có thể trả vector rỗng mà không có lỗi cú pháp?
16. Một HTTP API trả `status=success`, `data.result=[]` và có `warnings`. Điều đó nói gì?
17. Khi classic và native cùng xuất trong giai đoạn chuyển đổi, vì sao không nên cộng `_count` với `histogram_count(native)` một cách mù quáng?
18. Làm thế nào để quan sát warning khi trộn float và native histogram trong một aggregation ở môi trường test?
19. Nếu một recording rule `rate(native_hist[5m])` mất series ở thời gian rollout, alert `p95 > 0.5` có tự động firing không? Vì sao?
20. Dùng những chỉ báo nào để phân biệt thiếu dữ liệu do scrape với thiếu series do **sample type mismatch**?

**Đáp án định hướng:**

- (1) Kiểu AST/giá trị PromQL khác loại sample của từng phần tử. (2) Thiếu range là lỗi chữ ký; range hợp lệ chưa bảo đảm đủ samples hoặc kiểu tương thích.
- (3) Mixed float/histogram trong range làm `rate` bỏ phần tử, có warn annotation. (4) `count_over_time` đếm cả hai loại samples. (5) Range mixed bị bỏ kèm warn.
- (6) Hàm float-only thường bỏ histogram; histogram không phải số float đơn. (7) Checkout; billing vẫn có kết quả nếu inputs hợp lệ. (8) Đếm series / samples theo thời gian / số quan sát histogram.
- (9) `histogram_avg` chuyển phân bố thành số trung bình. (10) Classic buckets là float series phân biệt bằng `le`. (11) Native mang buckets trong sample.
- (12) Histogram không phải p95 float. (13) Scale phân bố khác phép lấy mean. (14) Zero denominator gây NaN/Inf; thiếu vector match gây kết quả rỗng.
- (15) Hàm nhận instant vector đúng chữ ký nhưng bỏ float samples. (16) Query hoàn tất nhưng một số phần tử có thể bị loại. (17) Có thể đếm hai lần cùng request population.
- (18) Chạy trên native histogram thực một query hợp nhóm float/hist có chủ đích, kiểm tra API `warnings`. (19) Không; empty vector có thể khiến alert không có phần tử. (20) Dùng `up`, raw metrics, `count_over_time`, loại sample và API annotations.

## 16. Checklist vận hành và tài liệu tham khảo

Trước khi đưa một PromQL function hoặc histogram migration vào production:

- [ ] Xác định chữ ký hàm: đầu vào scalar, instant vector hay range vector.
- [ ] Kiểm tra **sample type** thực tế: float, classic `_bucket` float hay native histogram.
- [ ] Biết kết quả hàm là float, histogram, NaN hay vector rỗng trong từng trường hợp.
- [ ] Với Counter range, chọn cửa sổ đủ samples và phát hiện reset/cadence scrape.
- [ ] Không trộn float/histogram trong cùng `rate/increase/delta` range nếu chưa đánh giá warnings.
- [ ] Không `sum/avg` nhóm có sample types không tương thích; kiểm tra từng service khi nhóm biến mất.
- [ ] Với classic histogram p95, giữ `le`; với native histogram, dùng samples native đúng tên metric.
- [ ] Dùng `histogram_count/sum/avg` khi muốn một đại lượng float từ native histogram.
- [ ] Phân biệt ratio `0/0`, missing denominator và loại sample không hợp lệ.
- [ ] Ghi nhận `warnings`/`infos` của API, không chỉ nhìn `status=success`.
- [ ] Recording/alerting rules kiểm tra data presence và không coi “vector rỗng” là khỏe.
- [ ] So sánh số targets/series/groups trước và sau rollout, giới hạn labels và cardinality.
- [ ] Kiểm tra tương thích client, exporter, Prometheus, Grafana và remote write/backend.
- [ ] Không log secrets/PII qua raw labels, HTTP API hoặc alert annotations.

Tài liệu chính thức để đối chiếu hành vi theo **phiên bản Prometheus đang chạy**:

- [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — expression types, float/histogram samples, instant/range vectors.
- [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `avg_over_time`, `histogram_count/sum/avg/quantile` và sample mixing.
- [Prometheus operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregation, binary operators, mixed float/histogram behavior và annotations.
- [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `warnings`, `infos`, result types và native histogram serialization.
- [Prometheus histograms and summaries](https://prometheus.io/docs/practices/histograms/) — classic histograms, bucket layout và quantile estimation.
- [Prometheus native histograms specification](https://prometheus.io/docs/specs/native_histograms/) — native histogram data model, schemas và tính tương thích.
- [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — xây series kết quả và đánh giá rules.

**Kết luận học tập:** Khi truy vấn PromQL, luôn kiểm tra **(1) chữ ký kiểu biểu thức, (2) loại sample float/native histogram, (3) kiểu kết quả và (4) warnings/infos**. Hàm có thể chạy thành công nhưng loại bỏ một số series; histogram không thể tùy tiện được coi là một float hoặc một mẫu số trong phép chia. Biết đúng điểm trộn sẽ giúp bảo toàn dữ liệu quan sát, tránh alert âm thầm mất tín hiệu và giảm rủi ro khi chuyển instrumentation sang native histograms.
