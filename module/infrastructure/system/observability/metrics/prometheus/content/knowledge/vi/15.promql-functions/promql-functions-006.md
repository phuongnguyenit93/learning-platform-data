# Các hàm over_time để tổng hợp từng chuỗi theo thời gian

## Mục tiêu bài học

PromQL cung cấp nhóm hàm có hậu tố `_over_time` để tóm tắt **các sample trong một khoảng thời gian của từng chuỗi**. Nhờ đó, ta có thể trả lời: CPU của một máy trung bình bao nhiêu trong 30 phút; giá trị cao nhất của queue trong 1 giờ là gì; một target có trả dữ liệu trong 10 phút không; có bao nhiêu lần quan sát được; hoặc p95 của các giá trị gauge từng ghi nhận là bao nhiêu.

Trong mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, dữ liệu đến từ scrape, discovery và relabeling rồi lưu vào TSDB; PromQL, recording/alerting rules và Grafana đọc dữ liệu ấy. Bài thuộc chương **Hàm PromQL**, tập trung vào cách dùng nhóm `_over_time` đúng kiểu dữ liệu và đúng ngữ nghĩa, thay vì chỉ ghi nhớ tên hàm.

Sau bài, bạn có thể:

1. Phân biệt **tổng hợp theo thời gian trong một series** với tổng hợp **giữa nhiều series** bằng `sum by`, `avg by`.
2. Chọn đúng `avg_over_time`, `min_over_time`, `max_over_time`, `sum_over_time`, `count_over_time`, `quantile_over_time`, `stddev_over_time` và `stdvar_over_time`.
3. Hiểu `first_over_time`, `last_over_time`, `present_over_time` và `absent_over_time` khi có hoặc không có dữ liệu.
4. Tính tay kết quả theo một bảng mẫu, gồm p95, variance và standard deviation.
5. Nhận ra sai sót khi dùng `sum_over_time` cho counter, nhầm percentile mẫu gauge với histogram quantile, hoặc dùng cửa sổ có quá ít điểm.
6. Hiểu tác động của timestamp, staleness, khoảng cách scrape không đều và **native histogram samples**.
7. Viết PromQL để tạo dashboard, recording/alerting rules và xác minh dữ liệu bằng HTTP API.

**Nguyên tắc cốt lõi:** Các hàm `_over_time` xử lý **những sample thực sự nằm trong cửa sổ của từng series**. Chúng không tự khôi phục các điểm bị mất, không tự thay absent bằng 0, không tự hiểu dữ liệu là counter hay gauge và không tự tổng hợp những series của các replica khác nhau.

## 1. Mô hình dữ liệu: range vector → instant vector

Một metric có nhiều series vì nhãn khác nhau:

~~~text
queue_depth{job="worker",instance="a",queue="payment"}
queue_depth{job="worker",instance="b",queue="payment"}
queue_depth{job="worker",instance="a",queue="refund"}
~~~

Tại mốc đánh giá `T`, biểu thức:

~~~promql
queue_depth{job="worker"}[15m]
~~~

chọn một **range vector**: mỗi series có một dãy sample trong 15 phút. Hàm:

~~~promql
avg_over_time(queue_depth{job="worker"}[15m])
~~~

trả **instant vector**, thông thường có một kết quả cho **mỗi series đầu vào có sample phù hợp**. Nó **chưa** lấy trung bình các instance với nhau.

~~~mermaid
flowchart LR
    S["TSDB: series A, B, C"] --> R["metric[15m]"]
    R --> A["A: các sample trong cửa sổ"]
    R --> B["B: các sample trong cửa sổ"]
    R --> C["C: các sample trong cửa sổ"]
    A --> OA["avg_over_time(A): một giá trị"]
    B --> OB["avg_over_time(B): một giá trị"]
    C --> OC["avg_over_time(C): một giá trị"]
    OA --> V["Instant vector theo từng series"]
    OB --> V
    OC --> V
    V --> AG["avg by (job, queue): tùy chọn gộp instance"]
~~~

### 1.1. Mẫu cú pháp

~~~promql
avg_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

Đọc từ trong ra ngoài:

1. `node_memory_MemAvailable_bytes{job="node"}` chọn các series gauge có nhãn job tương ứng.
2. `[30m]` lấy sample của từng series trong cửa sổ 30 phút so với mốc đánh giá.
3. `avg_over_time(...)` tính trung bình các **sample trong mỗi series**.
4. Kết quả là instant vector có đơn vị **bytes**, không phải byte/s.

Đừng nhầm hai biểu thức:

~~~promql
# Trung bình theo thời gian của từng series, sau đó gộp giữa các instance.
avg by (job) (
  avg_over_time(node_memory_MemAvailable_bytes[30m])
)
~~~

~~~promql
# Trước hết lấy trung bình giữa các instance tại từng mốc subquery,
# rồi lấy trung bình theo thời gian của kết quả đã gộp.
avg_over_time(
  (
    avg by (job) (node_memory_MemAvailable_bytes)
  )[30m:1m]
)
~~~

Hai truy vấn **không nhất thiết tương đương** khi số sample hoặc số instance đang hiện diện khác nhau theo thời gian. Truy vấn đầu cho mỗi series trọng số bằng nhau sau khi đã tính trung bình riêng; truy vấn sau lấy trung bình từng snapshot của tập instance rồi tổng hợp qua các snapshot.

### 1.2. Tổng hợp theo thời gian khác tổng hợp giữa các series

| Mục tiêu | PromQL điển hình | Hướng tổng hợp |
|---|---|---|
| Memory trung bình 30 phút của **mỗi node** | `avg_over_time(node_memory_MemAvailable_bytes[30m])` | Dọc trục thời gian, riêng từng series |
| Tổng memory available của các node tại T | `sum(node_memory_MemAvailable_bytes)` | Ngang các series tại một T |
| Queue depth lớn nhất 1 giờ của từng queue | `max_over_time(queue_depth[1h])` | Dọc trục thời gian |
| Tổng queue depth qua các replica tại T | `sum by(queue)(queue_depth)` | Ngang các series theo `queue` |
| Giá trị lớn nhất của tổng queue qua 1 giờ | `max_over_time((sum by(queue)(queue_depth))[1h:1m])` | Gộp theo replica tại từng bước, sau đó theo thời gian |

Hàm `sum_over_time` **không** thay thế `sum by(...)`. Trước khi dùng, phải xác định mình muốn tổng hợp **các điểm qua thời gian** hay **các đối tượng tại một thời điểm**.

## 2. Cửa sổ, timestamp và sample có thực

Với Prometheus 3.x, range selector `metric[5m]` tại mốc `T` lấy những sample có timestamp trong:

\[
(T-5\text{ phút},\ T]
\]

Tức **mở ở biên trái, đóng ở biên phải**. Một sample nằm đúng `T−5m` bị loại; sample tại đúng `T` được chọn. Số sample phụ thuộc vào scrape interval và các scrape thực sự xảy ra, không chỉ chiều dài cửa sổ.

Ví dụ tại `T=12:05:00 UTC`, một gauge có các mẫu:

| Timestamp UTC | `queue_depth{queue="payment"}` |
|---|---:|
| 12:00:00 | 1 |
| 12:01:00 | 2 |
| 12:02:00 | 4 |
| 12:03:00 | 8 |
| 12:04:00 | 10 |
| 12:05:00 | 16 |

Với `queue_depth[5m]`:

- Biên trái là 12:00:00, **sample 1 tại 12:00 bị loại**.
- Các giá trị trong cửa sổ là **2, 4, 8, 10, 16**.
- Số mẫu bằng **5**, không phải 6.

~~~text
12:00     12:01     12:02     12:03     12:04     12:05
  1         2         4         8        10        16
  x---------|---------|---------|---------|---------|
  không     \_________________ 5m _________________/
  chọn           các sample được chọn
~~~

Nếu muốn tái hiện kết quả, phải dùng **cùng mốc T**, không lấy query “now” ở những giây khác nhau. Trong Prometheus 2.x, quy tắc biên trái ở một số trường hợp từng khác; khi nâng cấp lên 3.x, hãy kiểm tra lại các biểu thức có range vừa khít với scrape interval.

### 2.1. Instant query và query_range

- **Instant query:** chạy `avg_over_time(queue_depth[5m])` tại **một mốc T**, cho một giá trị trên mỗi series.
- **HTTP query_range/Grafana:** đánh giá **cùng biểu thức** tại nhiều mốc `T0, T1, ...` cách nhau `step`, tạo chuỗi các giá trị trung bình trượt.

Ví dụ range query có `step=1m` không có nghĩa mỗi biểu thức `[5m]` chỉ được chạy một lần trên toàn phạm vi Grafana. Mỗi điểm biểu đồ có cửa sổ 5 phút riêng.

### 2.2. Không có sample không phải giá trị 0

Nếu selector không tìm thấy sample trong cửa sổ, các hàm thông thường không tự tạo phần tử 0 cho series đó. Điều này quan trọng:

- `avg_over_time(metric[5m])` absent khác với trung bình bằng 0.
- `count_over_time(metric[5m])` absent **không** tự tạo một series với số đếm 0.
- `present_over_time(metric[5m])` có thể trả 1 cho series có dữ liệu, nhưng **không trả 0** cho series đã biến mất.

Khi cần cảnh báo dữ liệu vắng mặt, dùng `absent_over_time()` hoặc so sánh với inventory các target kỳ vọng, tùy phạm vi.

## 3. Danh mục các hàm over_time quan trọng

Các hàm sau nhận **range vector**, tính độc lập cho từng series và trả **instant vector**:

| Hàm | Đáp án nó trả lời | Dùng với loại dữ liệu |
|---|---|---|
| `avg_over_time(v[5m])` | Trung bình các giá trị đã quan sát | Gauge float; cũng hỗ trợ native histogram thuần nhất |
| `min_over_time(v[5m])` | Giá trị nhỏ nhất đã quan sát | Float samples |
| `max_over_time(v[5m])` | Giá trị lớn nhất đã quan sát | Float samples |
| `sum_over_time(v[5m])` | Tổng số học các sample trong cửa sổ | Float samples; native histogram thuần nhất |
| `count_over_time(v[5m])` | Số sample có mặt trong cửa sổ | Float và histogram |
| `quantile_over_time(0.95, v[5m])` | Phân vị 95% của các giá trị sample | Float samples |
| `stddev_over_time(v[5m])` | Độ lệch chuẩn quần thể của các sample | Float samples |
| `stdvar_over_time(v[5m])` | Phương sai quần thể của các sample | Float samples |
| `first_over_time(v[5m])` | Giá trị sample **đầu tiên** trong cửa sổ | Float và histogram |
| `last_over_time(v[5m])` | Giá trị sample **cuối cùng** trong cửa sổ | Float và histogram |
| `present_over_time(v[5m])` | 1 nếu series có ít nhất một sample trong cửa sổ | Float và histogram |

Ngoài ra có `absent_over_time(v range-vector)` để kiểm tra **không có series nào trong phạm vi khớp**. Nó không thuộc họ tên hậu tố `_over_time` dưới dạng phép tổng hợp một giá trị cho từng series còn hiện diện, nhưng luôn cần học cùng với `present_over_time` để xử lý missing data.

### 3.1. Dạng và kiểu kết quả

~~~promql
quantile_over_time(0.95, node_load1{job="node"}[1h])
~~~

Đây là biểu thức hợp lệ: số `0.95` là **scalar φ** (mức phân vị), selector `[1h]` là range vector, hàm trả instant vector theo các series input.

Không viết:

~~~promql
# Sai kiểu: avg_over_time yêu cầu range vector.
avg_over_time(node_load1)
~~~

Hoặc:

~~~promql
# Sai kiểu: sum by (...) không nhận trực tiếp range vector.
sum by (job) (node_load1[1h])
~~~

Cách kết hợp đúng:

~~~promql
sum by (job) (
  avg_over_time(node_load1[1h])
)
~~~

Tuy nhiên, kết quả cuối cùng là **tổng các mức trung bình của từng series**, không phải mặc nhiên mức load trung bình của tất cả host.

## 4. Bảng tính tay để hiểu mọi hàm

Dùng bộ giá trị `2, 4, 8, 10, 16` của `queue_depth{queue="payment"}` trong `(12:00, 12:05]`:

| Hàm tại T=12:05 | Kết quả | Cách tính |
|---|---:|---|
| `avg_over_time(queue_depth[5m])` | **8** | (2+4+8+10+16)/5 |
| `min_over_time(queue_depth[5m])` | **2** | Nhỏ nhất trong 5 điểm |
| `max_over_time(queue_depth[5m])` | **16** | Lớn nhất trong 5 điểm |
| `sum_over_time(queue_depth[5m])` | **40** | 2+4+8+10+16 |
| `count_over_time(queue_depth[5m])` | **5** | Có 5 sample |
| `quantile_over_time(0.5, queue_depth[5m])` | **8** | Median |
| `quantile_over_time(0.95, queue_depth[5m])` | **14,8** | Nội suy giữa 10 và 16 |
| `stdvar_over_time(queue_depth[5m])` | **24** | Tổng bình phương sai lệch / 5 |
| `stddev_over_time(queue_depth[5m])` | **≈4,899** | Căn bậc hai của 24 |
| `first_over_time(queue_depth[5m])` | **2** | Giá trị tại 12:01 |
| `last_over_time(queue_depth[5m])` | **16** | Giá trị tại 12:05 |
| `present_over_time(queue_depth[5m])` | **1** | Có ít nhất một sample |

Với phương sai, trung bình là 8; bình phương sai lệch:

\[
(2-8)^2 + (4-8)^2 + (8-8)^2 + (10-8)^2 + (16-8)^2
= 36+16+0+4+64=120
\]

\[
\operatorname{stdvar}=120/5=24,\qquad
\operatorname{stddev}=\sqrt{24}\approx4.899
\]

Hàm PromQL ở đây dùng **phương sai quần thể** (chia cho `N`), không phải phương sai mẫu thống kê chia cho `N−1`.

### 4.1. Vì sao p95 bằng 14,8?

Sắp các giá trị tăng dần: `2, 4, 8, 10, 16`. Với nội suy tuyến tính của phân vị cho năm điểm, vị trí tương ứng φ=0,95 nằm 80% đoạn giữa giá trị thứ tư (10) và thứ năm (16):

\[
10+0.8(16-10)=14.8
\]

Đây là **p95 của năm giá trị gauge được lấy mẫu**. Nó **không** phải p95 của các request nếu `queue_depth` chỉ là queue gauge. Dù sample đầu và cuối chênh nhau rõ ràng, `quantile_over_time` vẫn xem **mỗi điểm quan sát có trọng số bằng nhau**, chứ không tính phân vị theo khoảng thời gian tồn tại của giá trị.

### 4.2. Tổng của gauge không phải tổng lượng công việc

`sum_over_time(queue_depth[5m])=40` là tổng số học năm giá trị đo. Không có cơ sở để gọi 40 là **40 công việc đã xử lý**, cũng không phải trung bình queue (là 8), hay “queue-time” tích phân theo giây. Nếu cần số job hoàn thành, nên instrument một **counter** như `jobs_processed_total` rồi dùng `increase()`.

## 5. avg_over_time, min_over_time và max_over_time

### 5.1. avg_over_time: trung bình các sample, không tự cân theo thời gian

~~~promql
avg_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

Mỗi series `node_memory_MemAvailable_bytes` trả một giá trị trung bình của **những sample trong 30 phút**. Đơn vị vẫn là byte. Với memory, average giúp giảm ảnh hưởng của biến động ngắn hạn; với queue depth, nó cho biết mức queue trung bình **theo các lần quan sát**.

**Bẫy về khoảng cách giữa các sample:** Dãy đo `0` tại 10:00, `100` tại 10:09 và `100` tại 10:10 có `avg_over_time≈66,67` nếu cả ba sample được chọn. Hàm không tự gán trọng số chín phút cho sample đầu và một phút cho sample cuối. Nếu scraper bị mất nhiều lần, “trung bình sample” có thể không đại diện chính xác cho **trung bình liên tục theo thời gian**.

Khi cần giá trị thời điểm hiện tại:

~~~promql
node_memory_MemAvailable_bytes{job="node"}
~~~

Khi cần đỉnh trong cửa sổ:

~~~promql
max_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

Khi cần đáy:

~~~promql
min_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

### 5.2. min/max là cực trị đã quan sát, không bảo đảm cực trị thật giữa hai scrape

~~~promql
max_over_time(queue_depth{job="worker"}[1h])
~~~

Lấy **queue depth lớn nhất trong các sample thuộc cửa sổ**, không phải cực đại toán học của queue liên tục. Nếu queue tăng lên 5.000 trong 2 giây giữa hai lần scrape 30 giây rồi giảm, Prometheus có thể **không có sample** ở mốc đỉnh và không thể phát hiện nó bằng `max_over_time`.

Điều này cũng đúng với:

~~~promql
min_over_time(node_filesystem_avail_bytes[15m])
~~~

Nó phản ánh dung lượng trống nhỏ nhất **đã quan sát**, không chứng minh filesystem chưa từng chạm 0 trong khoảng giữa các mẫu.

### 5.3. min/max rồi tổng hợp khác tổng rồi min/max

Giả sử mỗi thời điểm hai queue A, B có độ sâu:

| Mốc | Queue A | Queue B | Tổng A+B |
|---|---:|---:|---:|
| 10:01 | 10 | 0 | 10 |
| 10:02 | 0 | 10 | 10 |

Nếu tính:

~~~promql
sum(
  max_over_time(queue_depth[2m])
)
~~~

Tại mốc T với cả hai mẫu trong cửa sổ, kết quả là `max(A)=10 + max(B)=10 = 20`.

Nhưng “giá trị lớn nhất của **tổng** queue ở từng thời điểm” là 10, tính bằng subquery:

~~~promql
max_over_time(
  (sum(queue_depth))[2m:1m]
)
~~~

Hai truy vấn trả lời **hai câu hỏi khác nhau**. Query đầu cộng các đỉnh có thể xảy ra vào **những thời điểm khác nhau**; query sau tìm đỉnh của tổng tại mốc subquery. Đối với capacity dùng chung, thường cần giá trị tải **đồng thời**, không phải tổng đỉnh của từng nguồn.

## 6. sum_over_time và count_over_time: đếm gì, cộng gì?

### 6.1. sum_over_time: tổng các giá trị sample

~~~promql
sum_over_time(node_network_receive_bytes_total[1h])
~~~

Cú pháp có thể hợp lệ cho float samples, nhưng ngữ nghĩa thường **không hữu ích**: `node_network_receive_bytes_total` là counter tích lũy; cộng các tổng tích lũy nhiều lần không cho số byte nhận trong giờ.

Muốn số **bytes tăng trong một giờ**:

~~~promql
increase(node_network_receive_bytes_total[1h])
~~~

Muốn **bytes/giây**:

~~~promql
rate(node_network_receive_bytes_total[5m])
~~~

Với gauge, `sum_over_time(queue_depth[5m])` là phép cộng số học các quan sát, nhưng không tự thành tổng số công việc, tổng thời lượng hay “queue-time” tích phân theo giây. Nếu muốn tổng tải trên **nhiều queue tại cùng mốc**, dùng `sum by(...)` thay thế.

### 6.2. count_over_time: số sample đã ghi trong cửa sổ

~~~promql
count_over_time(up{job="payment-api"}[10m])
~~~

Với target scrape **mỗi 30 giây**, trong 10 phút thường kỳ vọng khoảng **20 sample** khi dữ liệu đầy đủ và mốc đồng bộ. Giá trị thực có thể khác do lịch scrape, target mới, stale markers hoặc scrape failures. `count_over_time` đếm cả sample `up=0` nếu Prometheus đã ghi nó; đây là kiểm tra **sự có mặt của telemetry**, không phải số scrape thành công.

Muốn tỷ lệ các **lần scrape có `up=1`**:

~~~promql
avg_over_time(up{job="payment-api"}[10m])
~~~

Với `up` chỉ nhận 0/1, kết quả là tỷ lệ các **sample `up` được quan sát** có giá trị 1. Nó không đếm những khoảng **Prometheus ngừng chạy hoặc target biến hẳn khỏi discovery** như thất bại; cần thêm kiểm tra absence hoặc giám sát ngoài.

### 6.3. count_over_time không phải số sự kiện

~~~promql
count_over_time(http_requests_total[5m])
~~~

Đây chỉ là **số điểm đo counter** trong cửa sổ, không phải số request. Số request tăng phải lấy từ `increase(http_requests_total[5m])` hoặc tốc độ từ `rate(...)`.

Nếu job scrape mỗi 15 giây mà chỉ có 12 sample trong 5 phút thay vì khoảng 20, hãy kiểm tra `up`, target history, sample timestamps và cấu hình scrape. Không tự thay những điểm thiếu bằng 0 vì sẽ làm sai các hàm average/quantile.

## 7. quantile_over_time: phân vị của các sample trong một series

Cú pháp:

~~~promql
quantile_over_time(0.95, node_load1{job="node"}[1h])
~~~

Hàm trả phân vị 95% của **những sample node_load1 quan sát trong 1 giờ** ở mỗi node. Nó không gộp giữa các node, không xử lý histogram bucket theo cách của `histogram_quantile` và không tự tính “p95 latency của tất cả request”.

### 7.1. Tham số φ

- `quantile_over_time(0, m[1h])` tương ứng giá trị nhỏ nhất trong các mẫu hữu hạn thông thường.
- `quantile_over_time(0.5, m[1h])` tương ứng median.
- `quantile_over_time(0.95, m[1h])` tương ứng phân vị 95%.
- `quantile_over_time(1, m[1h])` tương ứng giá trị lớn nhất trong các mẫu hữu hạn thông thường.

Tham số φ là **scalar từ 0 đến 1**. Không viết `quantile_over_time(95, m[1h])` để biểu thị p95.

### 7.2. Phân vị gauge qua thời gian khác phân vị giữa các request

Giả sử ứng dụng chỉ xuất:

~~~text
request_duration_last_seconds{instance="a"} 0.1
request_duration_last_seconds{instance="a"} 0.8
request_duration_last_seconds{instance="a"} 0.2
~~~

Dùng `quantile_over_time(0.95, request_duration_last_seconds[5m])` tính phân vị của **ba giá trị “last request duration” được scrape**. Nếu có 10.000 request giữa hai lần scrape, ba sample ấy **không đại diện toàn bộ 10.000 quan sát** và không nên gọi đó là p95 latency.

Muốn p95 của phân phối độ trễ request, instrument **histogram**:

~~~promql
# Classic histogram: giữ nhãn le khi gộp các bucket.
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
# Native histogram: sample histogram có cấu trúc.
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Đây là truy vấn phân phối quan sát, không thay bằng `quantile_over_time(0.95, http_request_duration_seconds_bucket[5m])`. Câu sau lấy phân vị theo thời gian của **giá trị counter bucket**, không phải p95 latency.

### 7.3. Phân vị nhiều node và kích thước mẫu

~~~promql
topk(5, quantile_over_time(0.95, node_load1[1h]))
~~~

Xếp hạng năm node có phân vị load cao. Trung bình p95 của các node hoặc lấy max p95 của node **không tự bằng** p95 của toàn bộ quan sát gộp. Khi cần phân vị tổng thể, phải biết metric đo gì và cách gộp các quan sát.

## 8. stddev_over_time và stdvar_over_time: mức biến động

Hai series có cùng trung bình 5 nhưng một series luôn ở 5, còn một series luân phiên 0/10; độ lệch chuẩn của chúng khác nhau.

~~~promql
stddev_over_time(queue_depth{job="worker"}[1h])
~~~

Trả **độ lệch chuẩn quần thể** theo từng series, đơn vị **giống gauge đầu vào**. Còn:

~~~promql
stdvar_over_time(queue_depth{job="worker"}[1h])
~~~

trả **phương sai quần thể**, có đơn vị **bình phương** của đơn vị gauge. Nếu đầu vào là byte, stddev là byte còn stdvar là byte².

### 8.1. Ví dụ định lượng

Bộ giá trị `2,4,8,10,16` có:

- Trung bình = 8
- Phương sai quần thể = 24
- Độ lệch chuẩn ≈4,899

Bộ `8,8,8,8,8` cũng có trung bình 8 nhưng phương sai và độ lệch chuẩn bằng 0. Thông tin này giúp phân biệt **mức trung bình** và **mức biến động** của queue, memory hoặc một gauge khác.

### 8.2. Không coi độ lệch chuẩn là thước đo chất lượng duy nhất

- Outlier có thể làm stddev tăng mạnh.
- Sample thưa hoặc mất scrape có thể khiến thống kê không đại diện.
- Độ lệch chuẩn không tự cho biết giá trị có vượt SLO.
- Với counter, stddev của **giá trị tích lũy** chủ yếu phản ánh xu hướng tăng, không phải biến động của tốc độ.

Khi cần độ biến động **rate của counter** qua một giờ:

~~~promql
stddev_over_time(
  (
    rate(http_requests_total{job="payment-api"}[5m])
  )[1h:1m]
)
~~~

Subquery đánh giá `rate()` theo mốc một phút rồi `stddev_over_time` tổng hợp các **giá trị tốc độ**. Đơn vị là request/giây, không phải số request tích lũy.


## 9. first_over_time và last_over_time: đầu và cuối cửa sổ

~~~promql
first_over_time(queue_depth{job="worker"}[10m])
last_over_time(queue_depth{job="worker"}[10m])
~~~

`first_over_time` lấy sample cũ nhất nằm **trong cửa sổ**; `last_over_time` lấy sample mới nhất trong cửa sổ, riêng theo từng series. Prometheus 3.x chọn `(T−10m,T]`, loại sample đúng biên trái.

~~~text
T = 12:10:00, range (12:00,12:10]
12:00 queue_depth=100  # ngoài range
12:01 queue_depth=90   # first
12:08 queue_depth=40
12:10 queue_depth=10   # last
~~~

Hai hàm lần lượt cho **90** và **10**. `last_over_time` không bảo đảm dữ liệu còn **mới**: sau khi một series bị đánh dấu stale, instant selector có thể rỗng, nhưng range selector vẫn đọc được sample thật trước marker nếu nó còn trong cửa sổ. Do đó một giá trị `last_over_time` **không chứng minh nguồn đang đo tại T**.

### 9.1. first_over_time khác offset

~~~promql
first_over_time(node_load1[1h])
node_load1 offset 1h
~~~

Biểu thức đầu chọn sample đầu tiên **bên trong** `(T−1h,T]`. Biểu thức thứ hai dịch instant selector về `T−1h` rồi có thể tìm sample ở **hoặc trước mốc đó** nhờ lookback delta. Chúng không tương đương.

### 9.2. Chênh lệch đầu-cuối khác delta/deriv

~~~promql
last_over_time(temperature_celsius[1h])
-
first_over_time(temperature_celsius[1h])
~~~

Là chênh lệch giữa **hai giá trị gauge được quan sát**, có thể không cách đủ một giờ. `delta(temperature_celsius[1h])` còn có bước ngoại suy ra biên; `deriv(temperature_celsius[1h])` dùng hồi quy tuyến tính để tính xu hướng gauge/giây. Chọn theo ý nghĩa đo lường, không thay thế tùy tiện.

## 10. present_over_time và absent_over_time: kiểm tra dữ liệu có hiện diện

### 10.1. present_over_time

~~~promql
present_over_time(up{job="payment-api"}[10m])
~~~

Trả **1 cho từng series có ít nhất một sample** trong range, bất kể sample `up` bằng 0 hay 1. Với `up=[1,0,0]`, nó vẫn trả 1 vì **có dữ liệu**, không có nghĩa scrape luôn thành công. Series không có sample trong range **không tự sinh phần tử 0**.

### 10.2. absent_over_time

~~~promql
absent_over_time(up{job="payment-api"}[10m])
~~~

Trả **một phần tử giá trị 1** khi toàn bộ range vector đầu vào **không có sample**. Nếu còn một instance bất kỳ có sample, output là vector rỗng.

| Tình huống | `present_over_time(up{job="api"}[10m])` | `absent_over_time(up{job="api"}[10m])` |
|---|---|---|
| Hai target có `up=1` | Hai phần tử bằng 1 | Rỗng |
| Hai target có `up=0` | Hai phần tử bằng 1 | Rỗng |
| Target A có sample, B mất | Một phần tử cho A | Rỗng |
| Cả job không có sample | Rỗng | Một phần tử bằng 1 |

`absent_over_time` có thể suy ra nhãn `job` từ selector, nhưng **không sinh alert riêng cho một instance bị mất** nếu job còn instance khác. Cần inventory/selector cụ thể để kiểm tra target kỳ vọng.

### 10.3. Alert phát hiện mất toàn bộ telemetry

~~~yaml
groups:
  - name: telemetry-presence
    interval: 30s
    rules:
      - alert: PaymentMetricsAbsent
        expr: absent_over_time(up{job="payment-api"}[10m])
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Không có sample up của payment-api trong 10 phút"
~~~

Rule không phát hiện chỉ một target biến mất trong job còn những target khác. Nếu chính Prometheus down, nó cũng không thể tự đánh giá rules; cần giám sát ngoài hoặc HA. Kiểm tra `up{job="payment-api"} == 0` riêng để bắt các lần scrape thất bại của target vẫn đang được khám phá.

### 10.4. Tỷ lệ thành công khác độ đầy đủ

~~~promql
avg_over_time(up{job="payment-api"}[10m])
count_over_time(up{job="payment-api"}[10m])
~~~

Biểu thức đầu là tỷ lệ **các sample up đã quan sát** bằng 1; biểu thức sau là số sample thực sự có. Nếu số sample thưa mà các mẫu còn lại thành công, tỷ lệ 100% không chứng minh đường telemetry có đầy đủ dữ liệu.


## 11. Native histogram: không phải mọi over_time đều xử lý như float

Prometheus 3.x có **float samples** (giá trị số) và **native histogram samples** (count, sum và buckets trong một cấu trúc). Classic histogram `_bucket`, `_sum` và `_count` là các series **float**, không phải một native histogram sample.

Khi một metric chuyển đổi từ float sang native histogram, các hàm `_over_time` có thể cho kết quả khác nhau ngay cả khi vẫn có sample trong TSDB.

### 11.1. Ma trận hành vi trong Prometheus 3.16

| Hàm | Native histogram samples | Khi range trộn float/histogram |
|---|---|---|
| `count_over_time` | Mỗi histogram là **một sample** được đếm | Đếm số sample thuộc hai loại |
| `first_over_time`, `last_over_time` | Lấy sample đầu/cuối, giữ kiểu của sample | Lấy sample theo vị trí thời gian |
| `present_over_time` | Histogram vẫn tính là có dữ liệu | Trả 1 khi có sample |
| `avg_over_time`, `sum_over_time` | Tổng hợp những histogram samples theo phép tương ứng | **Loại toàn bộ series output**; warn-level annotation |
| `min_over_time`, `max_over_time` | Không tính giá trị histogram như float | Chỉ xử lý float samples, thông báo info-level nếu trộn |
| `quantile_over_time` | Không lấy histogram làm các số float đầu vào | Chỉ dùng float, info-level nếu trộn |
| `stddev_over_time`, `stdvar_over_time` | Không tính histogram như số float | Chỉ dùng float, info-level nếu trộn |

Nếu một range chỉ chứa histogram samples thì các hàm thuộc nhóm **float-only** không trả phần tử cho series đó. Nếu trộn float/histogram, các hàm float-only dùng float samples còn lại và có thể sinh **info annotation**, trong khi `avg_over_time`/`sum_over_time` loại toàn bộ phần tử hỗn hợp với **warn annotation**.

### 11.2. count_over_time không phải số request trong histogram

~~~promql
count_over_time(http_request_duration_seconds[5m])
~~~

Nếu target scrape một native histogram mỗi 30 giây, kết quả khoảng 10 sample/5 phút, dù mỗi histogram có thể chứa hàng nghìn request. `count_over_time` đếm **lần có sample**, không đếm observations.

Với counter histogram, tốc độ số observations:

~~~promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
~~~

Đơn vị là **observations/giây**. Muốn ước lượng số request tăng trong 5 phút, dùng histogram count của `increase()` trên counter histogram phù hợp, biết rằng ngoại suy có thể cho số không nguyên.

### 11.3. Trung bình histogram samples khác trung bình các quan sát

~~~promql
avg_over_time(http_request_duration_seconds[5m])
~~~

Nếu metric là native histogram, hàm trên có thể trả **histogram trung bình theo các lần scrape**, nhưng không tự trở thành **average request duration trong 5 phút**. Các snapshot counter histogram không nên được lấy trung bình để tạo đại lượng latency mới.

Đối với **counter histogram** đo request duration, dùng:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

Hoặc tách count và sum:

~~~promql
histogram_sum(rate(http_request_duration_seconds[5m]))
/
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

Cần phân biệt hàm `histogram_avg` và `avg_over_time`: một bên tính mean của **observations trong histogram đã xử lý rate**, một bên tổng hợp **các histogram samples qua các timestamp**.

### 11.4. Classic histogram dùng histogram_quantile, không dùng quantile_over_time trên bucket

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Trong classic histogram, giữ nhãn `le` để biết biên bucket. Với native histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

`quantile_over_time(0.95, http_request_duration_seconds_bucket[5m])` chỉ lấy phân vị theo thời gian của **giá trị counter bucket lũy tích**, không phải p95 latency. Đây là lỗi ngữ nghĩa rất phổ biến khi người mới học thấy cả hai tên hàm đều có “quantile”.

## 12. Các hàm over_time thử nghiệm và timestamp của cực trị

Theo tài liệu Prometheus 3.16, một số hàm cần bật:

~~~text
--enable-feature=promql-experimental-functions
~~~

Không mặc định môi trường Prometheus nào cũng có chúng. Kiểm tra phiên bản và feature flags của backend query trước khi đưa vào dashboard/alert.

### 12.1. mad_over_time

~~~promql
mad_over_time(queue_depth[30m])
~~~

`mad_over_time` tính **Median Absolute Deviation (MAD)**:

\[
\operatorname{MAD}(x)=
\operatorname{median}(|x_i-\operatorname{median}(x)|)
\]

Với dãy `2,4,8,10,16`, median là 8, sai lệch tuyệt đối là `6,4,0,2,8`; sắp xếp thành `0,2,4,6,8` nên **MAD=4**. MAD thường ít nhạy với outlier cực đoan hơn độ lệch chuẩn, nhưng cũng chịu ảnh hưởng của số sample và cách thu thập.

### 12.2. ts_of_* trả thời điểm, không trả giá trị

Khi feature flag được bật:

~~~promql
ts_of_min_over_time(queue_depth[1h])
ts_of_max_over_time(queue_depth[1h])
ts_of_first_over_time(queue_depth[1h])
ts_of_last_over_time(queue_depth[1h])
~~~

- `ts_of_min_over_time` trả **timestamp Unix seconds của sample float cuối cùng** đạt giá trị nhỏ nhất trong range.
- `ts_of_max_over_time` trả timestamp của **sample float cuối cùng** đạt giá trị lớn nhất.
- `ts_of_first_over_time` trả timestamp sample đầu tiên.
- `ts_of_last_over_time` trả timestamp sample cuối cùng.

Nếu cùng một giá trị cực trị lặp ở nhiều timestamp, `ts_of_min/max` chọn **lần cuối có giá trị đó**. Đơn vị output là **giây từ Unix epoch**, không phải đơn vị của metric.

Nếu muốn **giá trị**, dùng `min_over_time`, `max_over_time`, `first_over_time` hoặc `last_over_time`. Nếu muốn timestamp của sample được **instant selector** chọn tại T, có thể dùng hàm thường `timestamp(metric)`; nó không đồng nghĩa timestamp của cực trị trong cả range.

### 12.3. Khi nào không nên bật hàm thử nghiệm?

- Backend query chưa hỗ trợ hoặc có nhiều Prometheus version không đồng nhất.
- Alert quan trọng yêu cầu khả năng rollback dễ và behavior ổn định.
- Chưa kiểm tra tác động của thiếu sample, tie của cực trị hoặc histogram samples.
- Có cách thực hiện bằng hàm phổ thông đáp ứng đủ yêu cầu.

Hãy coi experimental functions là công cụ bổ sung có kiểm soát, không phải điều kiện bắt buộc để làm tốt bài học về `_over_time`.


## 13. Công thức PromQL vận hành: chọn hàm theo câu hỏi

Đừng bắt đầu từ tên hàm. Hãy bắt đầu từ **đại lượng muốn đo**, kiểu metric và cửa sổ đánh giá.

### 13.1. CPU, memory, filesystem và queue

| Câu hỏi | Truy vấn mẫu | Diễn giải |
|---|---|---|
| Memory available trung bình của từng node trong 30 phút | `avg_over_time(node_memory_MemAvailable_bytes[30m])` | Bytes trung bình của các sample |
| Memory available thấp nhất trong một giờ | `min_over_time(node_memory_MemAvailable_bytes[1h])` | Bytes thấp nhất đã quan sát |
| Queue depth cao nhất 10 phút | `max_over_time(queue_depth{job="worker"}[10m])` | Đỉnh đã quan sát theo series |
| Queue depth gần đây nhất trong 15 phút | `last_over_time(queue_depth{job="worker"}[15m])` | Có thể là dữ liệu đã cũ |
| Độ biến động queue trong một giờ | `stddev_over_time(queue_depth{job="worker"}[1h])` | Mức dao động của các sample gauge |
| p95 của các lần đo node load trong một giờ | `quantile_over_time(0.95, node_load1[1h])` | Không phải p95 latency của request |
| Số sample có mặt của target trong 10 phút | `count_over_time(up{job="node"}[10m])` | Độ đầy đủ của sample scrape |
| Có sample đo CPU trong 10 phút không? | `present_over_time(node_cpu_seconds_total[10m])` | Presence, không phải mức CPU usage |

**Lưu ý:** `node_cpu_seconds_total` là counter. Dùng `present_over_time` để kiểm tra có dữ liệu là hợp lý, nhưng không dùng `avg_over_time(node_cpu_seconds_total[10m])` như CPU usage. Để tính mức sử dụng CPU, phải chuyển counter `mode="idle"` thành rate hoặc dùng công thức thích hợp.

Ví dụ ước lượng **CPU busy** từ counter idle ở Linux:

~~~promql
100 *
(
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Công thức này mô tả **tỷ lệ không idle** theo những CPU được chọn và giả định tập CPU/nhãn phù hợp, không dùng `_over_time` trực tiếp trên counter. Nếu muốn xem giá trị CPU busy **lớn nhất trong một giờ**:

~~~promql
max_over_time(
  (
    100 *
    (
      1 - avg by (instance) (
        rate(node_cpu_seconds_total{mode="idle"}[5m])
      )
    )
  )[1h:1m]
)
~~~

Nó tính mức CPU busy từng phút (bên trong dùng rate 5 phút), rồi chọn **đỉnh theo những mốc subquery**; không phải CPU busy đỉnh tức thời chưa từng được scrape.

### 13.2. Nhiều instance: lấy trung bình theo thời gian trước hay sau?

Giả sử hai replica phục vụ một queue chung. Nếu cần **đỉnh queue của từng replica rồi chọn replica cao nhất**:

~~~promql
max by (job) (
  max_over_time(queue_depth{job="worker"}[1h])
)
~~~

Nếu cần **đỉnh tổng queue trên các replica tại cùng thời điểm**:

~~~promql
max_over_time(
  (
    sum by (job) (queue_depth{job="worker"})
  )[1h:1m]
)
~~~

Hai truy vấn không tương đương. Query đầu tìm đỉnh **một replica**, query sau tìm đỉnh **tổng tại từng mốc subquery**. Biểu thức thứ hai còn phụ thuộc resolution 1 phút, nên những đỉnh biến động rất nhanh có thể không được lấy mẫu.

### 13.3. Chọn loại truy vấn cho sự kiện hiếm

Giả sử độ sâu queue thường bằng 0 nhưng đôi lúc tăng lên 500:

- `avg_over_time(queue_depth[1h])` có thể gần 0 do nhiều sample bình thường, che đỉnh.
- `max_over_time(queue_depth[1h])` ghi nhận đỉnh 500 **nếu đã được scrape**.
- `quantile_over_time(0.95, queue_depth[1h])` phản ánh phân vị của những **lần quan sát**, không đảm bảo thấy mọi spike ngắn.
- `present_over_time(queue_depth[1h])` chỉ trả 1 nếu có sample, không phát hiện spike.
- `count_over_time(queue_depth[1h])` giúp đánh giá có đủ mẫu để diễn giải các thống kê trên.

Khi alert về **đỉnh thoáng qua**, chọn cửa sổ và scrape interval đủ nhạy; đừng dùng trung bình dài để khẳng định chưa từng có overload.

## 14. Recording rules và alerting rules với over_time

### 14.1. Tạo recording rules cho truy vấn dùng lặp lại

~~~yaml
groups:
  - name: worker-queue-summaries
    interval: 30s
    rules:
      - record: instance:queue_depth:avg30m
        expr: avg_over_time(queue_depth{job="worker"}[30m])

      - record: instance:queue_depth:max1h
        expr: max_over_time(queue_depth{job="worker"}[1h])

      - record: job:queue_depth_sum:max1h
        expr: |
          max_over_time(
            (
              sum by (job) (queue_depth{job="worker"})
            )[1h:1m]
          )
~~~

Các recording rules được đánh giá theo **chu kỳ rule group**, tạo series mới trong TSDB. Nhờ vậy, nhiều Grafana panels có thể dùng lại kết quả thay vì chạy subquery nặng mỗi lần xem. Đổi lại, recording rules bổ sung chi phí lưu trữ và có lịch đánh giá riêng. Tên `instance:...` và `job:...` là quy ước minh họa, không phải tên metric built-in.

### 14.2. Alert queue tăng cao: hiểu ý nghĩa của rolling max

~~~yaml
groups:
  - name: worker-alerts
    interval: 30s
    rules:
      - alert: WorkerQueuePeakHigh
        expr: max_over_time(queue_depth{job="worker"}[5m]) > 500
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Queue {{ $labels.queue }} trên {{ $labels.instance }} từng vượt 500 trong 5 phút"
~~~

Điều kiện alert là **“có ít nhất một sample lớn hơn 500 trong 5 phút qua”**, không phải queue **hiện tại** đang trên 500. Vì cửa sổ trượt, một spike có thể làm expression tiếp tục đúng cho đến khi sample spike rời cửa sổ, ngay cả khi queue đã trở về bình thường.

`for: 2m` thêm yêu cầu điều kiện tiếp tục xuất hiện qua các vòng rule evaluation trong hai phút. Nó **không** có nghĩa queue phải nằm trên 500 liên tục 2 phút; muốn đo một đợt vượt ngưỡng kéo dài cần thiết kế biểu thức khác và xác minh trên dữ liệu thật.

### 14.3. Alert tỷ lệ scrape thành công thấp nhưng vẫn có đủ mẫu

~~~yaml
groups:
  - name: scrape-quality
    interval: 30s
    rules:
      - alert: PaymentScrapeSuccessRateLow
        expr: |
          (avg_over_time(up{job="payment-api"}[10m]) < 0.95)
          and on (job, instance)
          (count_over_time(up{job="payment-api"}[10m]) >= 10)
        for: 3m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Tỷ lệ scrape thành công của {{ $labels.instance }} thấp"

      - alert: PaymentJobNoScrapeSamples
        expr: absent_over_time(up{job="payment-api"}[10m])
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Không có sample up của toàn bộ job payment-api trong 10 phút"
~~~

Biểu thức dùng `and on(job, instance)` để giữ các series có đủ mẫu trước khi diễn giải tỷ lệ. Các ngưỡng 95%, 10 sample và `for` chỉ là ví dụ: phải điều chỉnh theo scrape interval, độ ổn định target và mục tiêu vận hành.

**Cảnh báo giới hạn:** Nếu một instance biến mất hoàn toàn, có thể không còn series để kích hoạt điều kiện `avg_over_time < 0.95`. `absent_over_time(up{job="payment-api"}[10m])` chỉ bắt **toàn bộ job mất sample**, không bắt từng instance đã biến mất khi các replica khác còn. Cần inventory kỳ vọng hoặc giám sát ngoài để xử lý trường hợp đó.

### 14.4. Kiểm tra và nạp rules

~~~bash
promtool check config prometheus.yml
promtool check rules queue-alerts.rules.yml
~~~

Hai lệnh trên là ví dụ khi bạn tạo file lab tương ứng. Chúng kiểm tra cú pháp/kiểu rule theo phiên bản `promtool` đang chạy, không chứng minh alert phát đúng trên dữ liệu thật.

Sau khi reload cấu hình Prometheus thành công, xem `/api/v1/rules`, `/api/v1/alerts` hoặc trang **Rules/Alerts**; đối chiếu query tại cùng thời điểm evaluation, kiểm tra liệu target có dữ liệu hay sample count đã giảm.


## 15. Debug các biểu thức over_time và kiểm tra dữ liệu bằng API

### 15.1. Lần theo từng bước, không debug cả query cùng lúc

Giả sử dashboard hiển thị rỗng với:

~~~promql
max_over_time(queue_depth{job="worker",queue="payment"}[10m])
~~~

Hãy kiểm tra theo trình tự:

1. **Metric có tồn tại?** Chạy `queue_depth{job="worker",queue="payment"}` ở thời điểm hiện tại.
2. **Khoảng thời gian có sample?** Chạy `count_over_time(queue_depth{job="worker",queue="payment"}[10m])`.
3. **Có bao nhiêu target?** So sánh nhãn `instance`, `pod`, `queue`, trạng thái discovery và `up`.
4. **Sample có NaN, +Inf hay -Inf?** Xem raw values, đặc biệt nếu exporter hoặc biểu thức tạo giá trị đặc biệt.
5. **Đúng kiểu sample?** Nếu metric đổi sang native histogram, một số over_time functions có thể bỏ phần tử và ghi warning/info.
6. **Thời điểm đánh giá T có đúng?** Kiểm tra Grafana time range, step, UTC và mốc scrape.
7. **Kết quả trước và sau aggregation?** Chạy `max_over_time(...)` theo từng series rồi mới thêm `max by(job)` hoặc `sum by(...)`.

Cần phân biệt **vector rỗng vì không có sample** và **giá trị 0 được đo hợp lệ**. Chỉ từ một panel “No data” không thể kết luận queue bằng 0.

### 15.2. HTTP API instant query

Từ máy có thể truy cập Prometheus ở localhost:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=avg_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

Thời điểm nêu trên chỉ là ví dụ, không bảo đảm server đang có dữ liệu lịch sử tương ứng. Khi kiểm tra hai truy vấn, dùng **cùng giá trị time** để loại trừ khác biệt do cửa sổ trượt.

Kiểm tra số sample ở mốc T đó:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

Kiểm tra độ tuổi sample của instant selector:

~~~promql
time() - timestamp(up{job="prometheus"})
~~~

Đây là tuổi **sample trong TSDB**, không nhất thiết phản ánh nguồn dữ liệu bên ngoài còn mới khi exporter có cache.

### 15.3. Query range của API khác range vector của hàm

~~~bash
curl -G -fsS \
  --data-urlencode 'query=avg_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:30:00Z' \
  --data-urlencode 'step=1m' \
  http://127.0.0.1:9090/api/v1/query_range
~~~

API đánh giá **root expression tại nhiều T**, mỗi lần tính trung bình trên cửa sổ 5 phút riêng. Nó trả dữ liệu dạng `matrix` vì có nhiều mốc thời gian. Tuy nhiên, `avg_over_time(...)` **vẫn trả instant vector tại mỗi T**, không phải range vector root.

Cần xem các trường `warnings`/`infos` nếu có, đặc biệt khi query native histogram hỗn hợp hoặc có vấn đề tương thích kiểu.

### 15.4. So sánh trước/sau khi thay scrape interval

Khi một job đổi từ 15 giây sang 60 giây:

- Số sample trong `[5m]` thông thường giảm từ khoảng 20 xuống khoảng 5.
- `avg_over_time` vẫn là trung bình **các sample có mặt**, không được tự chuyển sang trung bình weighted theo thời gian.
- `min_over_time`/`max_over_time` có thể bỏ sót các đỉnh ngắn hơn.
- `quantile_over_time` dựa trên ít mẫu hơn, nên percentile có độ biến động khác.
- `count_over_time` là tín hiệu quan trọng để nhận biết thay đổi số sample.

Muốn so dashboard trước/sau, ghi rõ cửa sổ, sample count, ngưỡng và độ phân giải. Không chỉ kết luận từ việc biểu đồ nhìn mượt hơn.

## 16. Lỗi thường gặp và cách sửa

| Lỗi/triệu chứng | Nguyên nhân hoặc hiểu lầm | Cách sửa |
|---|---|---|
| `avg_over_time(metric)` báo lỗi | Hàm cần **range vector** | Dùng `avg_over_time(metric[5m])` |
| `sum by(job)(metric[5m])` báo lỗi kiểu | Aggregator giữa series cần instant vector | Dùng `sum by(job)(avg_over_time(metric[5m]))` nếu đúng câu hỏi |
| `count_over_time(requests_total[5m])` được gọi là số request | Đếm sample counter, không đếm sự kiện | Dùng `increase(requests_total[5m])` |
| `sum_over_time(counter[5m])` cho số quá lớn | Cộng giá trị counter tích lũy | Dùng `increase` hoặc `rate` |
| p95 latency được tính bằng `quantile_over_time(bucket[5m])` | Bucket là counter của classic histogram | Dùng `histogram_quantile` trên rate bucket, giữ `le` |
| `present_over_time(metric[5m]) == 0` không phát hiện mất dữ liệu | Series absent không tạo phần tử 0 | Dùng `absent_over_time` hoặc expected inventory |
| `last_over_time` còn dữ liệu dù target đã stale | Range vẫn chứa sample lịch sử | Kiểm tra freshness và target health |
| `max_over_time` vẫn cao khi queue đã giảm | Cửa sổ còn sample spike | Rút ngắn cửa sổ hoặc dùng giá trị hiện tại theo mục tiêu |
| `avg_over_time` đổi nhiều khi scrape bị mất | Mỗi sample có trọng số bằng nhau; không tự cân thời gian | Đánh giá sample count, scrape health và sai lệch quan sát |
| `stdvar` nhỏ/lớn khó hiểu | Nhầm variance với stddev hoặc đơn vị bình phương | Kiểm tra đơn vị và dùng `stddev` khi cần cùng đơn vị input |
| `quantile_over_time(95,...)` sai | φ cần nằm trong [0,1] | Dùng 0.95 |
| Native histogram biến khỏi `avg_over_time` | Range trộn float và histogram | Xem warnings/infos, migration metric type |
| Lấy `max_over_time(sum(...)[1h])` sai cú pháp | Range selector thông thường không gắn trực tiếp vào aggregator | Dùng subquery `(sum(...))[1h:1m]` |
| Biểu đồ mượt quá mức | Cửa sổ quá dài hoặc resolution lớn | Chọn theo SLO, xem dữ liệu gốc và cost |
| Alert không kích hoạt khi series mất | So sánh trên vector rỗng không sinh alert | Thiết kế alert absence độc lập |
| Aggregation time/cross-series không tương đương | Thứ tự phép tính hoặc sample presence khác nhau | Viết rõ câu hỏi và chạy từng nhánh |

## 17. Bài tập thực hành có đáp án

### Bài A — Tính tay thống kê

Ở T=12:05, có sample `queue_depth` tại 12:00=1, 12:01=2, 12:02=4, 12:03=8, 12:04=10, 12:05=16. Tính các hàm `avg`, `sum`, `min`, `max`, `count`, `first`, `last` trên `[5m]`.

**Đáp án:** Sample 12:00 bị loại do biên trái mở. Giá trị trong range là `2,4,8,10,16`. Kết quả `avg=8`, `sum=40`, `min=2`, `max=16`, `count=5`, `first=2`, `last=16`.

### Bài B — Một lần scrape bị mất

Cũng ở T=12:05, sample 12:03=8 bị mất. Cửa sổ `[5m]` còn `2,4,10,16`. `count_over_time`, `avg_over_time`, `max_over_time` trả gì?

**Đáp án:** `count=4`, `avg=(2+4+10+16)/4=8`, `max=16`. Trung bình tình cờ không đổi, nhưng **độ đầy đủ dữ liệu đã giảm**. Đó là lý do nên xem count cùng các thống kê khác.

### Bài C — Dữ liệu up bằng 0 có được tính là present?

Một target có `up=0` trong cả 10 phút. `present_over_time(up[10m])` và `absent_over_time(up{job="api"}[10m])` trả gì nếu đây là target duy nhất?

**Đáp án:** `present_over_time` trả **1** cho series đã có sample; `absent_over_time` trả vector rỗng. `up=0` là dữ liệu báo scrape thất bại, không phải không có dữ liệu.

### Bài D — Counter và số sự kiện

Một counter được scrape ba lần với các giá trị 100, 120, 160. `sum_over_time(counter[5m])` có ý nghĩa “380 sự kiện mới trong 5 phút” không?

**Đáp án:** Không. 380 là tổng các giá trị counter tích lũy, bị đếm lặp theo mỗi lần scrape. Muốn lượng sự kiện tăng trong 5 phút, dùng `increase(counter[5m])` (có ngoại suy và xử lý reset); không tự khẳng định chính xác 60 nếu chưa biết timestamp và các mẫu có nằm đủ cửa sổ hay không.

### Bài E — p95 nào là p95 request?

Cần p95 latency thực của tất cả HTTP requests trong 5 phút. Nên dùng `quantile_over_time(0.95, last_request_duration_seconds[5m])` hay `histogram_quantile(0.95, sum by(job,le)(rate(http_request_duration_seconds_bucket[5m])))`?

**Đáp án:** Nếu đã instrument **classic histogram** phù hợp, dùng biểu thức `histogram_quantile`. Hàm `quantile_over_time` trên gauge “last request duration” chỉ lấy phân vị của những lần sample gauge được scrape, không phải của tất cả request.

### Bài F — Chọn phép tính trước/sau khi tổng hợp

Hai queue A và B có giá trị tại hai mốc là (10,0) và (0,10). Cần đỉnh của **tổng hai queue tại cùng một thời điểm**. Có thể dùng `sum(max_over_time(queue_depth[2m]))` không?

**Đáp án:** Không: query ấy là `10+10=20`, cộng hai đỉnh xuất hiện ở hai thời điểm khác nhau. Dùng `max_over_time((sum(queue_depth))[2m:1m])` để lấy đỉnh của **tổng tại các mốc subquery**, bằng 10 trong ví dụ nếu những mốc đó được đánh giá và có dữ liệu.

### Bài G — Phương sai và độ lệch chuẩn

Với các mẫu `2,4`, phương sai quần thể và độ lệch chuẩn bằng bao nhiêu?

**Đáp án:** Trung bình 3; phương sai `((2−3)²+(4−3)²)/2=1`, độ lệch chuẩn `sqrt(1)=1`. Với dữ liệu đơn vị bytes, variance có đơn vị bytes², stddev bytes.

### Bài H — Alert dựa trên rolling max

Một queue vượt 500 ở đúng một sample rồi giảm về 0. Rule `max_over_time(queue_depth[5m]) > 500` và `for: 2m` có thể firing không?

**Đáp án:** Có thể, vì sample vượt 500 vẫn nằm trong rolling window gần 5 phút, khiến điều kiện tiếp tục đúng qua các lần rule evaluation. Điều này **không chứng minh queue đã vượt 500 liên tục 2 phút**.

### Bài I — Hàm nào trả timestamp cực trị?

Cần biết thời điểm **lần cuối đạt giá trị lớn nhất** của một gauge trong 1 giờ, không phải bản thân giá trị lớn nhất. Hàm nào dùng?

**Đáp án:** `ts_of_max_over_time(gauge[1h])` nếu đã bật feature flag `promql-experimental-functions` trên bản hỗ trợ. `max_over_time` trả giá trị; `timestamp(gauge)` trả timestamp của sample instant selector đã chọn, không phải lúc đạt cực trị trong một giờ.

### Bài J — Đọc lỗi native histogram

Sau khi một metric chuyển từ float sang native histogram, `avg_over_time(metric[1h])` trống ở những cửa sổ có hai kiểu sample. `count_over_time(metric[1h])` vẫn có kết quả. Vì sao?

**Đáp án:** `avg_over_time` loại series output khi range **trộn float và histogram samples**, kèm warn annotation; `count_over_time` vẫn có thể đếm cả hai loại sample. Kiểm tra warnings/infos và thời điểm chuyển đổi, không kết luận TSDB không lưu dữ liệu.

## 18. Checklist trước khi đưa _over_time vào production

- [ ] Biết metric là **gauge, counter, classic histogram hay native histogram**.
- [ ] Biết hàm nhận **range vector** và trả **instant vector theo từng series**.
- [ ] Phân biệt tổng hợp **qua thời gian** với tổng hợp **giữa các series**.
- [ ] Chọn range `[5m]`, `[1h]`... theo mục tiêu quan sát; hiểu biên `(T−d,T]` của Prometheus 3.x.
- [ ] Đã xem `count_over_time` để hiểu số sample thực có, nhất là khi scrape không đều.
- [ ] Không hiểu `avg_over_time` là trung bình có trọng số theo thời gian.
- [ ] Không gọi `min/max_over_time` là cực trị chắc chắn đã xảy ra giữa các scrape.
- [ ] Không dùng `sum_over_time` cho counter tích lũy để đếm sự kiện; dùng `rate`/`increase` phù hợp.
- [ ] Không gọi `quantile_over_time` trên gauge/bucket là p95 của toàn bộ request.
- [ ] Biết `stddev` và `stdvar` khác đơn vị; phương sai là population variance.
- [ ] `last_over_time` không được dùng thay chỉ báo **freshness**.
- [ ] Hiểu `present_over_time` chỉ trả 1 khi có sample, không tạo 0 cho missing.
- [ ] `absent_over_time` kiểm tra toàn bộ selector, không tự tạo cảnh báo cho từng replica vắng mặt.
- [ ] Nếu kết quả biến mất khi đổi native histogram, đã xem warnings/infos và kiểu sample.
- [ ] Hàm experimental đã xác minh version, flags và khả năng rollback.
- [ ] Query dùng subquery đã chọn range/resolution đủ dữ liệu và chấp nhận chi phí.
- [ ] Alert dùng rolling max/min/average đã được test với spike, no-data và stale markers.
- [ ] Recording rules được kiểm tra ở đúng T và tần suất đánh giá; không che lấp mục tiêu đo.

**Điểm cần nhớ:** `_over_time` trả lời câu hỏi “những sample của **từng chuỗi** trong một cửa sổ nói gì?”. Để dùng đúng, phải xác định **kiểu metric → sample timestamps → cửa sổ → hàm thống kê → tập nhãn output → đơn vị và mục đích vận hành**. Sau đó mới quyết định có cần tổng hợp thêm qua các instance, tính rate của counter, hay phát hiện thiếu dữ liệu.

## Tài liệu tham khảo

1. [Prometheus 3.16 — Query functions: nhóm _over_time, absent_over_time và các hàm thử nghiệm](https://prometheus.io/docs/prometheus/3.16/querying/functions/)
2. [Prometheus 3.16 — Querying basics: range vectors, thời gian và staleness](https://prometheus.io/docs/prometheus/3.16/querying/basics/)
3. [Prometheus — Querying operators: aggregation và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
4. [Prometheus — HTTP API: instant query, query_range, warnings và infos](https://prometheus.io/docs/prometheus/latest/querying/api/)
5. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
6. [Prometheus — Histograms and summaries: phân vị từ observations](https://prometheus.io/docs/practices/histograms/)
7. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
8. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
9. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)
