# Phân biệt vector rỗng, giá trị không và kết quả NaN

## 1. Tại sao ba kết quả trông giống nhau nhưng có ý nghĩa hoàn toàn khác?

Một dashboard Grafana hiển thị **No data** ở panel tỷ lệ lỗi HTTP. Người vận hành kết luận rằng “không có lỗi nên bằng 0”. Một người khác thấy ô giá trị hiện `NaN` và cho rằng Prometheus đã ngừng scrape. Cả hai kết luận đều có thể sai.

Trong PromQL, phải phân biệt:

1. **Vector rỗng:** tại thời điểm truy vấn, không có phần tử time series nào thỏa biểu thức, ví dụ `{}` trong ý nghĩa *tập kết quả rỗng*; không nên nhầm với nhãn rỗng `{}` của một phần tử có giá trị.
2. **Giá trị không (`0`):** có một phần tử time series, có bộ labels và timestamp, và **giá trị sample thực sự bằng 0**.
3. **`NaN` (Not a Number):** có một kết quả kiểu số thực đặc biệt không biểu diễn được thành giá trị hữu hạn, thường do phép toán không xác định, dữ liệu đầu vào `NaN` hoặc một hàm có trường hợp đặc biệt.

Sự khác biệt quyết định cách đọc `up`, Counter/Gauge, HTTP error rate, latency histogram, biểu đồ Grafana và **recording/alerting rules**. Nó cũng ảnh hưởng cách thiết kế metrics, xử lý discovery/relabeling, TSDB và tìm nguyên nhân mất dữ liệu.

Bài thuộc chương **PromQL cơ bản** của module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ scrape, discovery, relabeling và thiết kế nhãn đến PromQL, TSDB, Grafana, rules và xử lý hiệu năng/cardinality. Mục tiêu của bài là hiểu **sự hiện diện của một phần tử** và **giá trị số của phần tử ấy** là hai câu hỏi khác nhau.

Sau khi học, bạn có thể:

- Đọc kết quả instant vector/range query và phân biệt empty, `0`, `NaN`, `+Inf`.
- Phân tích nguyên nhân `No data` từ source metrics, scrape, staleness, labels hoặc vector matching.
- Phát hiện zero hợp lệ từ Gauge hoặc `rate()` mà không ngụy tạo series khi thiếu dữ liệu.
- Dùng `absent()`, `absent_over_time()`, `present_over_time()`, `count_over_time()` và `bool` đúng mục đích.
- Viết query, recording/alerting rules tránh che khuất mất giám sát hoặc báo động giả.
- Kiểm chứng bằng Prometheus UI và HTTP API mà không cần sinh dữ liệu production.

## 2. Đầu tiên: hiểu hình dạng của một instant vector

PromQL có kiểu `scalar`, `string`, `instant vector` và `range vector`. Trong bài này, các ví dụ chủ yếu là **instant vector chứa float samples**. Mỗi phần tử của instant vector có **bộ labels** và **giá trị sample** tại thời điểm đánh giá.

Giả sử có hai targets:

~~~text
up{job="api",instance="api-a:8000"} 1
up{job="api",instance="api-b:8000"} 0
~~~

Đây là một instant vector gồm hai phần tử. `1` và `0` là **giá trị**, không phải nhãn; `job` và `instance` là nhãn phân biệt hai series.

### 2.1. Bảng so sánh cốt lõi

| Trạng thái | Hình dung kết quả instant query | Có phần tử không? | Có giá trị số không? | Ý nghĩa vận hành |
| --- | --- | --- | --- | --- |
| **Vector rỗng** | Không có dòng nào trong bảng kết quả | **Không** | Không có sample để đọc | Chưa có series, bị lọc, stale, không match hoặc không đủ mẫu |
| **Sample bằng 0** | `metric{job="api"} 0` | **Có** | Có, bằng `0` | Phép đo/biểu thức có kết quả 0 tại thời điểm này |
| **Sample `NaN`** | `metric{job="api"} NaN` | **Có** | Có giá trị float đặc biệt `NaN` | Tính toán không xác định hoặc nguồn đã cung cấp NaN |
| **Sample `+Inf`** | `metric{job="api"} +Inf` | **Có** | Có giá trị vô cực dương | Có thể do chia số dương cho 0 |

**Lưu ý về ký hiệu:** `{}` đôi khi là **bộ labels rỗng** của một phần tử, ví dụ kết quả `vector(0)` có labels `{}` và sample `0`. Đó **không phải vector rỗng**. Vector rỗng nghĩa là **không có phần tử nào**; trong HTTP API, instant query sẽ có `result: []`.

### 2.2. Ví dụ có thể chạy ngay trong Prometheus

~~~promql
# Có đúng một phần tử không nhãn, giá trị bằng 0.
vector(0)

# Có đúng một phần tử không nhãn, giá trị bằng 1.
vector(1)

# Có một phần tử có giá trị NaN do 0 chia 0.
vector(0 / 0)

# Có một phần tử có giá trị +Inf.
vector(1 / 0)

# Thường rỗng nếu không có job này trong cấu hình.
up{job="job-khong-duoc-cau-hinh"}
~~~

Trong ví dụ cuối, tên job chỉ là nhãn mẫu để thử một selector không có series; khi có target nào đó thực sự dùng tên ấy thì kết quả không còn rỗng. Với hai biểu thức chia số, PromQL áp dụng ngữ nghĩa số thực IEEE 754: `0 / 0 = NaN` và `1 / 0 = +Inf`; không tự gán kết quả bằng 0.

## 3. Vector rỗng là “không có phần tử”, không phải “một phần tử bằng 0”

Một instant-vector selector có thể không trả phần tử nào vì nhiều lý do:

- Tên metric không tồn tại hoặc chưa được instrument.
- Bộ nhãn lọc không khớp, chẳng hạn `job` hoặc `environment` sai.
- Target chưa được cấu hình/discovery, hoặc bị target relabeling `drop`.
- Target đã biến mất, series bị đánh dấu stale hoặc sample cuối nằm ngoài lookback.
- Metric chỉ được tạo sau một sự kiện chưa xảy ra, ví dụ Counter 5xx chưa khởi tạo nhãn `status="500"`.
- Kết quả của một phép so sánh dạng filter bị loại hết các phần tử.
- Hai vector trong phép toán số học không có bộ labels khớp nhau.
- Hàm như `rate()` không có đủ samples phù hợp trong range.

**Không được suy luận nguyên nhân chỉ từ kết quả rỗng.** Việc một series vắng mặt có thể là hành vi bình thường của instrumentation, hoặc dấu hiệu pipeline giám sát đã hỏng.

### 3.1. Query rỗng ở tầng selector

~~~promql
http_requests_total{job="api",environment="staging"}
~~~

Nếu kết quả không có phần tử, trước tiên thử:

~~~promql
http_requests_total

http_requests_total{job="api"}

up{job="api"}
~~~

Nếu raw metric có dữ liệu nhưng lọc theo `environment` rỗng, hãy xem nhãn target từ `static_configs`, service discovery hoặc `relabel_configs`. Nếu `up` cũng rỗng, có thể job/target chưa tồn tại hoặc bị relabeling loại bỏ. Nếu `up = 1` nhưng raw metric thiếu, cần kiểm tra `/metrics`, tên metric, thời điểm tạo label và `metric_relabel_configs`.

### 3.2. Tổng hợp trên tập rỗng

~~~promql
sum(http_requests_total{job="job-khong-duoc-cau-hinh"})

count(http_requests_total{job="job-khong-duoc-cau-hinh"})
~~~

Trong instant query thông thường, **`sum()` và `count()` trên input vector rỗng cũng trả vector rỗng**, chứ không tự tạo một phần tử có giá trị `0`. Điều này khác với trực giác từ phép SUM trong một số môi trường xử lý dữ liệu khác.

Ngược lại:

~~~promql
count(vector(0))

sum(vector(0))
~~~

`count(vector(0))` trả `1` vì có **một** phần tử dù giá trị của nó bằng 0. `sum(vector(0))` trả `0` vì phần tử đó có giá trị 0.

### 3.3. Vector matching có thể làm mất kết quả

Giả sử:

~~~text
requests{service="checkout",status="200"} 100
requests{service="checkout",status="500"}   5
~~~

Phép chia sau có thể cho vector rỗng:

~~~promql
requests{status="500"} / requests{status="200"}
~~~

Lý do: binary arithmetic giữa instant vectors chỉ tính trên những cặp **có nhãn khớp theo quy tắc vector matching**. Hai series trên có `status` khác nhau, nên không có cặp match, dù cả tử và mẫu đều có phần tử.

Muốn tính tỷ lệ theo service, phải bỏ chiều `status` bằng tổng hợp tương thích:

~~~promql
sum by (service) (requests{status="500"})
/
sum by (service) (requests{status="200"})
~~~

Biểu thức trên chỉ minh họa matching; **tỷ lệ lỗi đúng** thường chia lỗi cho **tổng requests**, không chỉ cho requests 200. Ngoài ra, với Counter, nên dùng `rate()`/`increase()` trước khi `sum()`. Điểm cần nhớ: **không match → không có phần tử**, chứ không phải `NaN` do chia số.

## 4. Giá trị 0 là một phép đo hợp lệ

Nếu exporter công bố:

~~~text
queue_messages_ready{queue="payments"} 0
hikaricp_connections_pending{pool="checkout"} 0
up{job="api",instance="api-a:8000"} 0
~~~

thì cả ba đều là **series hiện diện và có sample bằng 0**. Nhưng ý nghĩa nghiệp vụ rất khác:

| Metric | Giá trị `0` nghĩa là |
| --- | --- |
| `queue_messages_ready` | Tại thời điểm đo không có message ready trong queue ấy |
| `hikaricp_connections_pending` | Không có thread đang chờ mượn DB connection ở thời điểm đo |
| `up` | **Lần scrape thất bại**, không phải trạng thái “khỏe” |
| `rate(http_requests_total[5m])` | Tốc độ tăng Counter được ước lượng bằng 0/s trong cửa sổ |
| `increase(errors_total[5m])` | Không ghi nhận mức tăng của Counter lỗi trong cửa sổ, khi có đủ samples và series tồn tại |

**Số 0 không tự đồng nghĩa với thành công.** Phải đọc theo ngữ nghĩa metric. Một `up=0` là dấu hiệu lỗi scrape; một queue depth bằng 0 có thể là trạng thái tốt hoặc dấu hiệu không có producer.

### 4.1. Counter và thời gian không có sự kiện

Giả sử Counter tồn tại và được scrape đều:

~~~text
12:00:00 requests_total=100
12:00:15 requests_total=100
12:00:30 requests_total=100
12:00:45 requests_total=100
~~~

Khi cửa sổ có đủ samples, `rate(requests_total[1m])` có thể là `0` vì Counter không tăng. **Nếu series hoàn toàn chưa được tạo** vì nhãn chỉ khởi tạo khi request đầu tiên xảy ra, `rate(...)` sẽ rỗng, không phải 0.

Do đó, với nhãn có tập giá trị **hữu hạn và được biết trước**, ứng dụng có thể pre-initialize một số Counter label combinations bằng giá trị 0 để thể hiện rõ trạng thái “chưa có sự kiện”. Nhưng không nên tạo tất cả tổ hợp khổng lồ hoặc nhãn động theo user/request chỉ để tránh No data: nó làm tăng cardinality và có thể lộ thông tin.

### 4.2. Gauge lấy mẫu thưa có thể che đỉnh

Một queue có thể tăng lên 100 rồi giảm về 0 **giữa hai lần scrape**. Nếu cả hai lần scrape đều thấy 0, Prometheus trả 0 dù queue từng có đỉnh. Đây là **giới hạn sampling**, không phải vector rỗng hoặc NaN.

Khi cần quan sát sự kiện ngắn, cân nhắc thêm Counter số sự kiện, Histogram về độ trễ hoặc trace/log có quyền truy cập phù hợp. Chỉ giảm `scrape_interval` khi đã đánh giá chi phí thu thập, TSDB và exporter.

## 5. NaN không phải 0 và cũng không phải “không có dữ liệu”

`NaN` là một **giá trị số thực đặc biệt**, thường xuất hiện khi phép toán không có kết quả số xác định. Các trường hợp tiêu biểu:

- Tử số và mẫu số đều là 0: `0 / 0`.
- Một phép biến đổi toán học không có kết quả số thực hợp lệ.
- Một số hàm có quy tắc trả NaN với đầu vào không hợp lệ/không đủ điều kiện.
- Exporter/instrumentation tự công bố giá trị NaN thay vì một sample bình thường.
- Hàm `scalar()` nhận vector không có đúng một phần tử float.

~~~promql
vector(0 / 0)

vector(1 / 0)

scalar(up{job="job-khong-duoc-cau-hinh"})
~~~

Ở biểu thức thứ ba, `scalar()` trả `NaN` nếu input instant vector **không có đúng một phần tử float**. Điều này có nghĩa một vector rỗng khi **ép thành scalar** có thể biến thành giá trị `NaN`. Nếu input có hai targets thì `scalar(up{job="api"})` cũng trả NaN, dù cả hai series đang hiện diện.

**Đừng lấy NaN của `scalar()` làm bằng chứng database hay target đã chết.** Trước tiên kiểm tra số phần tử của vector đầu vào và lý do bạn cần chuyển kiểu.

### 5.1. Chia cho 0 khác chia cho vector vắng mặt

| Tử số | Mẫu số | Kết quả toán học PromQL trên hai phần tử có nhãn match |
| ---: | ---: | --- |
| 0 | 10 | `0` |
| 5 | 10 | `0.5` |
| 5 | 0 | `+Inf` |
| -5 | 0 | `-Inf` |
| 0 | 0 | `NaN` |
| Có phần tử | **Không có phần tử match ở mẫu** | **Không có phần tử ở kết quả**, không phải `NaN` |
| **Không có phần tử ở tử** | Có phần tử | **Không có phần tử ở kết quả** |

Ví dụ trực tiếp:

~~~promql
vector(0) / vector(0)

vector(5) / vector(0)

vector(0) / vector(10)
~~~

Hai bên `vector(...)` đều có một phần tử với bộ labels rỗng, vì thế khớp nhau. Kết quả lần lượt là `NaN`, `+Inf` và `0`. Khi thay một bên bằng **vector thực sự rỗng**, phép toán vector-vector không có cặp nào để tính, nên kết quả cũng rỗng.

### 5.2. NaN khi tính percentile từ histogram

Classic histogram dùng các series `_bucket{le="..."}`, `_sum` và `_count`. Truy vấn p95 thường là:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Các trường hợp:

- **Không có bucket series phù hợp:** truy vấn có thể rỗng.
- **Có bucket series nhưng không có quan sát trong các bucket tại thời điểm tính:** `histogram_quantile()` có thể trả `NaN`.
- **Không đủ buckets hoặc classic histogram thiếu bucket `+Inf`:** hàm có thể trả `NaN` cho nhóm không hợp lệ.
- **Bucket counts hợp lệ và có quan sát:** hàm trả ước lượng quantile; không phải phép đo chính xác từng request.

Do đó, `NaN` ở panel p95 không nhất thiết nghĩa là exporter DOWN. Cần kiểm tra **raw bucket metrics**, số mẫu, labels `le`, `rate()` và lưu lượng request. Không nên tự thay NaN bằng 0 giây: 0 giây có ý nghĩa là *độ trễ bằng 0*, trong khi NaN thường nghĩa là *không có quantile hợp lệ để báo cáo*.

### 5.3. NaN sinh từ nguồn và staleness marker là hai chuyện khác

Prometheus dùng một **giá trị stale NaN đặc biệt** ở tầng lưu trữ nội bộ để đánh dấu series không còn hợp lệ; nó được xử lý như chỉ dẫn staleness và **không trả trực tiếp như một sample NaN bình thường qua PromQL**.

Một NaN có thể **xuất hiện trong kết quả PromQL** nếu phép tính tạo ra NaN hoặc ứng dụng đã xuất NaN; điều đó **khác** với việc Prometheus đánh dấu một series stale. Không được giải thích mọi `NaN` nhìn thấy trong Grafana như “target vừa mất”.

## 6. Staleness, lookback và vì sao series biến mất

Prometheus đánh giá instant vector tại một thời điểm cụ thể, nhưng samples thường được scrape ở các thời điểm khác nhau. Để chọn một giá trị, engine thường dùng sample gần nhất nằm trong **khoảng lookback** (mặc định khoảng 5 phút trong cấu hình thông dụng), miễn là không bị staleness marker ngăn cản.

~~~mermaid
flowchart TD
    Q["Instant query tại thời điểm T"] --> S{"Có series phù hợp selector?"}
    S -->|Không| E["Vector rỗng"]
    S -->|Có| L{"Có sample hợp lệ trong lookback và không stale?"}
    L -->|Không| E
    L -->|Có| V["Trả phần tử với giá trị sample"]
    V --> Z{"Giá trị là gì?"}
    Z -->|"0"| ZERO["Zero hợp lệ"]
    Z -->|"NaN"| NAN["NaN bình thường của phép đo/toán học"]
    Z -->|"Số khác"| NUM["Giá trị khác"]
~~~

Nếu target bị xóa khỏi service discovery hoặc một series ngừng được exporter công bố, Prometheus sẽ dùng cơ chế staleness; sau thời điểm stale, **instant query không trả phần tử ấy nữa**. Điều này **không giống** việc tiếp tục giữ sample cũ với value 0.

### 6.1. Target scrape thất bại so với target biến mất

Giả sử job `api` có hai targets:

~~~text
T0: up{instance="api-a:8000"}=1, up{instance="api-b:8000"}=1
T1: api-b scrape thất bại → up{instance="api-b:8000"}=0
T2: api-b bị loại khỏi discovery/config, sau khi staleness có hiệu lực
    → up{instance="api-b:8000"} không còn xuất hiện ở instant query
~~~

**`up=0`** nói “Prometheus còn quản lý target và lần scrape gần nhất thất bại”. **Không có `up`** có thể nói “target không được quản lý/không có series gần đây”. Đây là khác biệt quan trọng cho alerting: `up == 0` không tự phát hiện target đã **biến mất hoàn toàn**.

### 6.2. Query lịch sử vẫn có thể thấy sample cũ

Instant query tại thời điểm hiện tại có thể không trả series stale, nhưng truy vấn với `offset` hoặc chọn khoảng thời gian cũ có thể thấy dữ liệu trong thời hạn retention:

~~~promql
# Giá trị khoảng 10 phút trước, nếu thời điểm ấy có sample.
up{job="api"} offset 10m

# Trong 10 phút gần đây từng có bao nhiêu samples?
count_over_time(up{job="api"}[10m])
~~~

`count_over_time` tính số samples có trong cửa sổ cho từng series. Nếu hiện tại không có sample nhưng cửa sổ vẫn chứa dữ liệu cũ, hàm có thể vẫn trả số lượng dương. Vì vậy **range query và instant query trả lời hai câu hỏi thời gian khác nhau**.

### 6.3. Stale không đồng nghĩa xóa TSDB

Các samples cũ có thể còn trong TSDB/WAL/blocks cho đến khi retention xử lý. Staleness ảnh hưởng **kết quả chọn mẫu hiện tại**, không xóa lịch sử. Grafana có thể vẽ một khoảng trống sau khi series mất, nhưng việc hiển thị còn phụ thuộc loại panel, query range, step và tùy chọn nối các điểm dữ liệu.

## 7. Phép so sánh: filter, bool và bẫy alerting nghiêm trọng

PromQL không dùng phép so sánh như một hàm trả true/false theo nghĩa thông thường cho mọi phần tử. Với instant vector, mặc định phép so sánh là **filter**.

Giả sử:

~~~text
up{job="api",instance="api-a:8000"} 1
up{job="api",instance="api-b:8000"} 0
~~~

### 7.1. Không có bool: chọn phần tử thỏa điều kiện

~~~promql
up{job="api"} == 0
~~~

Kết quả chỉ chứa target `api-b` với **giá trị 0**:

~~~text
up{job="api",instance="api-b:8000"} 0
~~~

Mặc dù giá trị sample là 0, **phần tử vẫn hiện diện**. Với alerting rule, phần tử này đủ để tạo alert instance (rồi tuân theo thời gian `for`). Số 0 ở đây là giá trị gốc của `up`, **không có nghĩa biểu thức alert là false**.

### 7.2. Có bool: biến kết quả so sánh của phần tử có mặt thành 0/1

~~~promql
up{job="api"} == bool 0
~~~

Kết quả:

~~~text
{job="api",instance="api-a:8000"} 0
{job="api",instance="api-b:8000"} 1
~~~

`bool` trả 0 cho điều kiện không đúng, 1 cho điều kiện đúng, **đối với phần tử input hiện hữu**. Nếu một target không có series `up`, `bool` **không tạo ra phần tử 0 hay 1** cho nó.

**Bẫy quan trọng:** không viết alert trực tiếp như sau nếu ý định chỉ cảnh báo khi target DOWN:

~~~yaml
# KHÔNG NÊN cho alert này:
expr: up{job="api"} == bool 0
~~~

Vì alerting rule dựa trên **sự hiện diện của các phần tử vector**, nó có thể tạo alert ngay cả cho target `up=1` (vì phép `bool` vẫn trả một phần tử có giá trị 0). Cấu hình đúng để lọc targets DOWN:

~~~yaml
expr: up{job="api"} == 0
~~~

Nếu muốn thống kê **số targets bị lỗi** trên dashboard, `bool` lại hữu ích:

~~~promql
sum by (job) (up{job="api"} == bool 0)
~~~

Nhưng khi job **không có target nào**, aggregation vẫn có thể rỗng thay vì trả 0. Luôn phân biệt “không có targets” với “có targets nhưng 0 failures”.

## 8. Phát hiện không có dữ liệu bằng absent và absent_over_time

### 8.1. Hàm absent()

~~~promql
absent(up{job="job-khong-duoc-cau-hinh"})
~~~

`absent(v instant-vector)` hoạt động như sau:

- Nếu `v` **không có phần tử**, nó trả **một phần tử có giá trị 1**.
- Nếu `v` **có ít nhất một phần tử**, kể cả giá trị 0 hoặc NaN, nó trả **vector rỗng**.

Nói cách khác, `absent()` hỏi **“có phần tử không?”**, không hỏi **“giá trị có bằng 0 không?”**.

~~~promql
absent(vector(0))          # Rỗng: vector(0) có một phần tử.
absent(vector(0 / 0))      # Rỗng: NaN vẫn là một phần tử.
absent(up{job="api"})      # Có phần tử 1 nếu không có series up cho job api.
~~~

Khi selector đầu vào chứa nhãn với phép so sánh bằng như `job="api"`, `absent()` có thể suy ra nhãn đó cho phần tử kết quả. Với input phức tạp đã được aggregate, không nên giả định tất cả labels nguồn được giữ lại.

### 8.2. Hàm absent_over_time()

~~~promql
absent_over_time(up{job="api"}[10m])
~~~

Hàm này hỏi: **“Có bất kỳ sample nào trong cửa sổ 10 phút cho selector đó không?”**

- Nếu có ít nhất một series với samples trong khoảng, kết quả rỗng.
- Nếu **không có sample nào** trong khoảng, trả một phần tử có giá trị 1.

Nó phù hợp để phát hiện **mất dữ liệu kéo dài**, nhưng không thay thế một cấu hình expected targets. Nếu job có 10 instances mà còn 1 instance được scrape, `absent_over_time(up{job="api"}[10m])` vẫn rỗng. Cần so sánh số targets hiện có với số lượng dự kiến, hoặc sử dụng inventory/discovery độc lập khi giám sát tính đầy đủ của replicas.

### 8.3. present_over_time và count_over_time

~~~promql
# Một phần tử với giá trị 1 cho mỗi series có sample trong cửa sổ.
present_over_time(up{job="api"}[5m])

# Đếm số sample của mỗi series trong 5 phút.
count_over_time(up{job="api"}[5m])
~~~

`present_over_time()` không nói giá trị sample có bằng 1 hay 0; nó chỉ xác nhận sample có tồn tại trong khoảng. `count_over_time()` giúp đánh giá mức độ đầy đủ của dữ liệu theo thời gian, ví dụ scraper chu kỳ 15 giây mà trong 5 phút gần đây có rất ít samples.

Đếm samples không trực tiếp phân biệt **scrape thành công** với **scrape lỗi**, vì series `up` vẫn có thể ghi giá trị 0 khi scrape thất bại. Muốn đo tỷ lệ thành công khi series hiện diện:

~~~promql
avg_over_time(up{job="api"}[5m])
~~~

Biểu thức trên cho tỷ lệ trung bình của các samples `up` 0/1 đã có trong cửa sổ. Nếu tất cả samples đều vắng mặt, kết quả cũng vắng mặt; không tự xem đó là 0% thành công.

## 9. Bù 0 có điều kiện: khi nào dùng or vector(0)?

Một nhu cầu phổ biến là: panel “số lỗi HTTP” nên hiển thị **0** nếu không có request lỗi. Tuy nhiên, cách thay dữ liệu thiếu thành 0 có thể **che giấu mất giám sát**.

### 9.1. Vì sao `or vector(0)` có thể gây hiểu nhầm?

~~~promql
http_errors_total{job="api"} or vector(0)
~~~

`or` là phép **hợp tập instant vectors theo nhãn**, không phải toán tử “nếu rỗng thì lấy giá trị bên phải” theo nghĩa đơn giản cho mọi bộ labels. `vector(0)` có **bộ labels rỗng**; các series bên trái thường có `job`/`instance`. Vì không trùng bộ labels, kết quả có thể chứa **cả các series gốc lẫn một phần tử 0 không nhãn**.

Hệ quả: Grafana có thể vẽ thêm một đường 0 “vô danh” hoặc tổng hợp sai khi bạn tưởng đã điền zero cho từng service. Không nên dùng `or vector(0)` làm “phép vá tổng quát” cho mọi query có nhãn.

### 9.2. Trường hợp có thể dùng cho một giá trị tổng hợp toàn cục

~~~promql
sum(rate(http_errors_total{job="api"}[5m]))
or vector(0)
~~~

Với query tạo tối đa **một phần tử không nhãn** ở vế trái, biểu thức có thể cung cấp giá trị 0 khi input không có series. Nhưng **ý nghĩa phải được xác nhận**: “không có counter lỗi vì chưa từng xảy ra lỗi” khác với “mọi exporter bị mất”.

Nên ghép panel này với `up` hoặc một điều kiện health/presence độc lập. Nếu không có monitoring, việc hiển thị 0 lỗi có thể là **sai sự thật vận hành**.

### 9.3. Điền zero theo nhãn bằng một baseline đã biết

Giả sử muốn tốc độ request theo job và một job đang được Prometheus quản lý. Khi app chưa công bố Counter cho một số trạng thái, dùng một baseline từ `up`:

~~~promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
or on (job)
(
  0 * sum by (job) (up{job="api"})
)
~~~

Ý nghĩa:

- Vế trái có dữ liệu thì giữ kết quả traffic thật.
- Khi không có Counter phù hợp nhưng **vẫn có series `up` cho job**, vế phải tạo `0` mang nhãn `job`.
- Nếu **cả job biến mất khỏi discovery**, vế phải cũng rỗng; không bịa ra một job mới.

**Cảnh báo:** vế phải vẫn tạo số 0 ngay cả khi `up=0` (target đang được quản lý nhưng scrape lỗi). Nó là baseline **sự tồn tại target**, không phải bằng chứng hệ thống khỏe. Dashboard phải có panel `up` riêng, và alerting rule không nên đánh đồng “không có Counter vì scrape lỗi” với “có 0 request”.

### 9.4. Khi nào tuyệt đối không nên thay bằng zero?

- Latency p95 trả `NaN` vì chưa có request; thay bằng 0 giây sẽ báo sai “độ trễ cực tốt”.
- `up` vắng mặt vì target bị xóa khỏi service discovery; điền 0 có thể làm mất thông tin về inventory.
- Mẫu số của error ratio vắng mặt do thiếu traffic metrics; 0% lỗi có thể chỉ là không có dữ liệu.
- Đã mất kết nối database/exporter, nhưng dashboard ghi 0 lỗi SQL, 0 CPU hoặc 0 queue depth.

Chỉ dùng fallback 0 khi **ngữ nghĩa phép đo và điều kiện dữ liệu nguồn bảo đảm** rằng “không có series” tương đương “không có sự kiện”, và đã có kênh kiểm tra presence độc lập.

## 10. Phép chia tỷ lệ lỗi: bốn tình huống cần tách riêng

Giả sử:

~~~promql
# RPS lỗi 5xx.
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)

# RPS tổng.
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Các trường hợp:

| RPS lỗi | RPS tổng | Kết quả nếu chia trực tiếp | Diễn giải |
| --- | --- | --- | --- |
| 5 | 100 | `0.05` | 5% request lỗi |
| 0 | 100 | `0` | Có measurements, không có lỗi trong cửa sổ |
| Không có series 5xx | 100 | **Vector rỗng** cho service đó | Counter 5xx chưa có; có thể cần bù 0 dựa trên total hiện diện |
| 0 | 0 | `NaN` | Không có mẫu số dương; tỷ lệ phần trăm lỗi không xác định |
| 5 | 0 | `+Inf` | Dữ liệu không nhất quán hoặc bị chia cho 0; cần điều tra |
| 5 | Mẫu số không có series | **Vector rỗng** | Thiếu input; không tự suy ra ratio |

### 10.1. Một truy vấn tỷ lệ với fallback có kiểm soát

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_requests_total[5m])
    )
  )
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total[5m])
  ),
  1e-9
)
~~~

Vế `or` chỉ bù `0` cho tử số khi **đã có series RPS tổng theo service**. `clamp_min` tránh chia cho đúng số 0 trong những trường hợp input hiện diện. Tuy vậy:

- **Nếu RPS tổng = 0**, biểu thức có thể cho `0`, nhưng đó là quy ước kỹ thuật để hiển thị, **không phải một tỷ lệ lỗi thống kê có ý nghĩa khi không có requests**.
- **Nếu RPS tổng không tồn tại**, mẫu số vẫn vắng và kết quả vẫn rỗng.
- Trong production, nên thêm **ngưỡng traffic tối thiểu** cho alerts hoặc hiển thị trạng thái “không đủ lưu lượng” riêng.

Ví dụ điều kiện alert lỗi cao và đủ traffic:

~~~promql
(
  (
    sum by (service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total[5m])
    )
  ) > 0.05
)
and on (service)
(
  sum by (service) (rate(http_requests_total[5m])) > 1
)
~~~

Trong một số hệ thống, lỗi 5xx chưa từng xuất hiện nên tử số thiếu; biểu thức trên không tạo alert (thường là hợp lý nếu không có lỗi), **nhưng phải duy trì alert kiểm tra `up` và mất metrics riêng**. Khi tính toán, hãy dùng bộ labels đã chuẩn hóa như `service` thay vì labels động có cardinality cao.

## 11. Ảnh hưởng đến recording và alerting rules

### 11.1. Alert theo sự hiện diện khác alert theo giá trị

~~~yaml
groups:
  - name: api-observability
    rules:
      - alert: ApiTargetScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.instance }} không scrape được"

      - alert: ApiJobMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không có series up nào cho job api"

      - alert: ApiMetricsAbsentForTenMinutes
        expr: absent_over_time(http_requests_total{job="api"}[10m])
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không còn request counter của job api trong 10 phút"
~~~

Ba alerts này kiểm tra ba điều khác nhau:

- Target **được quản lý** nhưng scrape thất bại.
- Không có **bất kỳ** series `up` của job (cần bảo đảm job được kỳ vọng tồn tại).
- Không có **sample nào của một metric cụ thể** trong 10 phút (có thể là instrumentation thay đổi hoặc mất dữ liệu).

**Cẩn trọng:** nếu target count giảm từ 5 xuống 4, `absent(up{job="api"})` không firing vì job vẫn có 4 series. Để phát hiện thiếu replica, cần baseline expected replicas, inventory hoặc hệ thống discovery độc lập. Nếu toàn bộ Prometheus dừng, nó không thể tự đánh giá những rule này; cần external monitoring/HA.

### 11.2. Không viết alert bằng bool trực tiếp

~~~yaml
# SAI về ý nghĩa alert: vẫn trả phần tử 0 cho target khỏe.
expr: up{job="api"} == bool 0

# ĐÚNG: chỉ trả những phần tử thực sự DOWN.
expr: up{job="api"} == 0
~~~

Một biểu thức PromQL trả phần tử có **giá trị 0 hoặc NaN** vẫn có thể là một alert vector không rỗng. Alerting engine dựa trên **sự tồn tại các phần tử**, không diễn giải giá trị 0 là boolean false trong mọi trường hợp.

### 11.3. Recording rule không nên che việc thiếu dữ liệu

~~~yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Nếu input không có series, rule trên không tự tạo một series số 0. Đây có thể là hành vi **đúng**, vì nó giữ được sự khác biệt giữa “không có dữ liệu” và “không có request”.

Nếu dùng fallback 0 để phục vụ một yêu cầu hiển thị cụ thể, hãy lưu nó trong recording rule **có tên và mô tả ngữ nghĩa rõ**; tách riêng chỉ báo “sample present” hoặc “scrape healthy” để tránh che lỗi ingestion.

## 12. Grafana và HTTP API: phân biệt dữ liệu với cách hiển thị

### 12.1. Prometheus API trả gì?

Prometheus HTTP API `/api/v1/query` thường trả JSON. Ví dụ một instant vector rỗng:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
~~~

HTTP request **thành công** nhưng không có phần tử kết quả. Không được hiểu `status="success"` của API là một metric có giá trị 0.

Một instant vector có phần tử bằng 0:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1700000000, "0"]
      }
    ]
  }
}
~~~

Với `NaN`, API có thể chứa:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1700000000, "NaN"]
      }
    ]
  }
}
~~~

Ở đây `value[0]` là timestamp Unix seconds và `value[1]` là chuỗi thể hiện giá trị float; các timestamps là **ví dụ minh họa**. Trong JSON của Prometheus, các giá trị đặc biệt như `"NaN"`, `"+Inf"` không nhất thiết là JSON numeric literals.

### 12.2. Grafana No data, null và zero không đồng nghĩa

Trong Grafana:

- **No data** thường nghĩa là query không cung cấp series/points phù hợp với time range và các bước xử lý.
- **Gap/null** có thể xuất hiện khi một series mất mẫu ở một phần khoảng thời gian.
- **Zero line** nghĩa là panel đã có điểm giá trị 0 hoặc đã được transform/fill thành 0.
- **NaN** có thể bị panel thể hiện khác nhau theo visualization và các transforms; không được kết luận chỉ qua màu sắc/legend.

Tùy chọn **Connect null values**, **No value**, transformations hoặc expressions của Grafana có thể thay đổi **cách nhìn dữ liệu**, nhưng không nhất thiết thay đổi samples gốc trong Prometheus TSDB. Chụp dashboard đã được điền 0 không chứng minh không có gaps trong raw source.

**Quy trình đúng:** chạy expression gốc trong Prometheus Table (instant), kiểm tra time range trong Graph/query_range, xem API result và labels, rồi mới quyết định điều chỉnh visualization.

### 12.3. Nhầm lẫn time range và step

Range query giống nhiều lần đánh giá instant query ở các thời điểm cách nhau bởi `step`. Do đó cùng một biểu thức có thể trả phần tử lúc 12:00, vắng lúc 12:05 và lại có lúc 12:10. Cần phân biệt:

- **Scrape interval:** khoảng giữa các lần Prometheus thu thập.
- **Evaluation timestamp:** thời điểm PromQL lấy giá trị.
- **Range selector `[5m]`:** khoảng dữ liệu quá khứ được hàm như `rate()` dùng.
- **Graph step / panel resolution:** mật độ các lần đánh giá trên đồ thị.
- **Lookback:** khoảng chọn sample gần nhất cho instant selector, chịu staleness.

Một panel không có đường khi chọn thời gian quá ngắn hoặc thiếu ít nhất hai samples cho `rate()` không chứng minh raw Counter có giá trị bằng 0.

## 13. Lab thực hành không cần tạo metric mới

Lab có thể chạy trên bất kỳ Prometheus sẵn hoạt động. Nếu chưa có môi trường, dùng Prometheus đã cài trong chương Cài đặt với job self-scrape. Không cần đọc/ghi file module ngoài Markdown/YAML được giao.

### 13.1. Bộ truy vấn A: phân biệt ngay bằng vector()

Nhập từng dòng vào Prometheus UI:

~~~promql
# A1: Một phần tử bằng 0.
vector(0)

# A2: Một phần tử bằng NaN.
vector(0 / 0)

# A3: Một phần tử bằng +Inf.
vector(1 / 0)

# A4: Vector rỗng do selector không match.
up{job="job-khong-duoc-cau-hinh"}
~~~

Ghi lại: **số dòng kết quả**, labels và value. Nếu job mô phỏng vô tình tồn tại, hãy chọn một selector khác chắc chắn không match trong môi trường lab.

### 13.2. Bộ truy vấn B: absent và bool

~~~promql
# B1: Có một phần tử không nhãn với giá trị 0.
vector(0)

# B2: Không vắng mặt vì vector(0) vẫn có phần tử.
absent(vector(0))

# B3: absent cũng xem NaN là một phần tử hiện diện.
absent(vector(0 / 0))

# B4: Không có job, absent trả một phần tử giá trị 1.
absent(up{job="job-khong-duoc-cau-hinh"})

# B5: bool false vẫn tạo một phần tử giá trị 0.
vector(1) == bool 0

# B6: Filter false tạo vector rỗng.
vector(1) == 0
~~~

So sánh B5 và B6: cùng biểu thức “1 có bằng 0 không?”, nhưng **`bool` tạo phần tử có value 0**, trong khi filter bình thường **loại bỏ phần tử**. Đây là cơ chế dẫn đến lỗi alert nếu dùng `== bool` trực tiếp.

### 13.3. Bộ truy vấn C: phân biệt divide-by-zero và no matching

~~~promql
# C1: Có hai phần tử không nhãn, chia 0/0 ra NaN.
vector(0) / vector(0)

# C2: Chia số dương cho 0 ra +Inf.
vector(5) / vector(0)

# C3: Một bên không có phần tử, kết quả rỗng.
vector(5) / up{job="job-khong-duoc-cau-hinh"}

# C4: scalar() của vector rỗng trả NaN.
scalar(up{job="job-khong-duoc-cau-hinh"})
~~~

Kết quả C3 rỗng **không phải** vì mẫu số bằng 0; không có **cặp phần tử match** để thực hiện phép chia. C4 lại là NaN vì `scalar()` có quy tắc riêng khi số phần tử input không đúng 1.

### 13.4. Bộ truy vấn D: kiểm tra self-scrape

Nếu có job `prometheus`:

~~~promql
up{job="prometheus"}

up{job="prometheus"} == 0

up{job="prometheus"} == bool 0

count(up{job="prometheus"})

sum(up{job="prometheus"})

timestamp(up{job="prometheus"})

count_over_time(up{job="prometheus"}[5m])

absent_over_time(up{job="prometheus"}[10m])
~~~

Quan sát:

1. Nếu self-scrape thành công, `up=1`.
2. `up == 0` rỗng, còn `up == bool 0` có thể trả phần tử 0.
3. `count(up)` là **số series được chọn**, không phải số targets UP.
4. `sum(up)` cộng các giá trị 0/1 của các targets hiện có.
5. `absent_over_time` rỗng khi có samples trong 10 phút, **kể cả samples `up=0`**.

### 13.5. Dùng HTTP API

Từ máy truy cập được Prometheus lab qua cổng 9090:

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(0)'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(0 / 0)'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="job-khong-duoc-cau-hinh"}'
~~~

So sánh `data.result`: một phần tử giá trị `"0"`; một phần tử giá trị `"NaN"`; và mảng `[]`. Không gửi API credentials hoặc raw payload chứa labels nhạy cảm vào chat/log công khai.

## 14. Cách xử lý sự cố theo ba trạng thái

| Dấu hiệu | Nên kiểm tra trước | Cách diễn giải đúng |
| --- | --- | --- |
| `up{job="api"}` rỗng | `/targets`, job name, service discovery, relabeling, config reload | Chưa có series up, không tự coi là 0 |
| `up{job="api"} = 0` | `/targets`, `lastError`, DNS, TLS/auth, timeout, endpoint | Target đang được quản lý nhưng scrape thất bại |
| `up{job="api"} = 1` nhưng app metric rỗng | Exposition `/metrics`, metric naming, metric relabel, labels | Scrape thành công không đảm bảo mọi metric tồn tại |
| `rate(counter[5m])` rỗng | Có ≥2 samples trong khoảng không; counter có tồn tại không | Thiếu dữ liệu cho tính tốc độ, không mặc định 0/s |
| `rate(counter[5m]) = 0` | Counter có samples đủ và không tăng? | Tốc độ được ước lượng bằng 0 |
| `histogram_quantile` NaN | Buckets có đủ/đúng `+Inf`, count observations có dương không | Không có quantile hợp lệ tại thời điểm đó |
| Tỷ lệ lỗi trả `NaN` | Tử/mẫu có cùng bằng 0 không | 0/0 là chưa xác định, không phải 0% |
| Tỷ lệ lỗi trả `+Inf` | Mẫu số có bằng 0 không, labels/units có đúng không | Không phải lỗi Prometheus API; là phép chia vô cực |
| Biểu thức chia hai vectors rỗng | Labels có match không, input có phần tử không | Không có cặp để tính, không phải chia cho 0 |
| `sum(metric)` rỗng | Input có series không | `sum` không tự tạo zero từ tập rỗng |
| `up == bool 0` vẫn hiện targets UP | Hiểu cơ chế bool so sánh | Target UP có phần tử output 0; không dùng trực tiếp làm alert |
| Grafana No data nhưng Prometheus Table có series | Time range, step, query data source, transform, labels | Lỗi hiển thị/query range có thể khác với nguồn |
| Dữ liệu biến mất sau rollout | Đổi labels, series stale, retention | Series mới có identity khác, lịch sử không tự gộp |
| Sau fallback panel luôn 0 | Query `or vector(0)`, baseline/health và source data | Có thể đang che sự cố mất giám sát |

### 14.1. Runbook chẩn đoán 8 bước

1. **Xác định kiểu kết quả:** instant vector rỗng, có sample `0`, `NaN` hay `Inf`?
2. **Thử raw selector:** metric có thật không, labels `job`/`instance`/`service` có khớp không?
3. **Kiểm tra target:** `/targets`, `up`, `lastError` và discovery/relabeling.
4. **Kiểm tra thời gian:** timestamp, lookback, range selector, số samples và staleness.
5. **Kiểm tra phép toán:** mẫu số bằng 0 hay không có vector match; aggregator có input không?
6. **Kiểm tra kiểu metric:** Counter đã có đủ mẫu cho `rate()` chưa; histogram có buckets hợp lệ không?
7. **Kiểm tra fallback:** `or`, `bool`, `clamp_min` có che trạng thái thiếu dữ liệu hay không?
8. **Sau cùng kiểm tra Grafana/rules:** data source, time range, step, transforms, alerting semantics.

**Nguyên tắc:** không chèn giá trị 0 để “làm sạch dashboard” trước khi biết vì sao dữ liệu mất. Một con số 0 giả có thể nguy hiểm hơn một panel No data rõ ràng.

## 15. Hiệu năng, cardinality và bảo mật khi xử lý missing data

Một câu truy vấn quét hàng triệu series rồi mới `sum()` có thể gây tải Prometheus, dù output chỉ một phần tử. Khi debug vector rỗng, đừng bỏ toàn bộ label matchers và chạy query trên mọi jobs/instances mà không giới hạn.

Tránh các kỹ thuật “chữa thiếu dữ liệu” gây hại:

- Tạo một Counter series cho **mỗi request ID, session, email hoặc user** chỉ để tránh kết quả rỗng. Những nhãn này tăng cardinality mạnh và có thể lộ thông tin.
- Mở `/metrics` và Prometheus API công khai rồi xuất mọi labels để debug. Cần giới hạn truy cập, redaction và TLS/auth tương ứng.
- Bật cực nhiều histogram buckets và thời gian scrape quá ngắn cho mọi service để lấp khoảng trống. Cần đo chi phí TSDB, query và network.
- Dùng recording rule `or vector(0)` cho mọi service mà không có baseline và kiểm tra tình trạng exporter.
- Giảm `query.lookback-delta` hoặc tăng quá mức chỉ để khiến biểu đồ “đầy”; hành vi freshness/staleness thay đổi và có thể che vấn đề scrape thực.

Đối với metrics có cardinality hữu hạn như `http_requests_total{status_class="5xx"}`, việc pre-initialize các nhãn hợp lệ có thể hữu ích. Với những tổ hợp vô hạn, đừng pre-initialize để đổi lấy hiển thị zero.

## 16. Câu hỏi tự kiểm tra

1. `vector(0)` là vector rỗng hay vector có một phần tử? `count(vector(0))` trả bao nhiêu?
2. Vì sao `sum(http_requests_total{job="khong-co"})` không tự trả 0?
3. Phân biệt ba tình huống: `up=0`, `up` không có series, và `up=1`.
4. Vì sao `up == 0` có thể trả một phần tử giá trị 0, nhưng vẫn kích hoạt alerting rule?
5. Điều gì xảy ra nếu dùng `up == bool 0` trực tiếp làm alert? Vì sao đây là lỗi nghiêm trọng?
6. Khi hai vector cùng có dữ liệu nhưng labels không match trong phép chia, kết quả là rỗng, NaN hay +Inf?
7. Nêu khác biệt giữa `0 / 0`, `5 / 0` và phép chia có mẫu số không có phần tử.
8. Hàm `scalar()` trả gì khi input vector có 0 hoặc 2 phần tử? Kết quả này chứng minh điều gì và **không** chứng minh điều gì?
9. Một Counter có samples tăng đều rồi đứng yên; `rate()` có thể bằng 0 khi nào? Khi nào `rate()` lại rỗng?
10. Vì sao Histogram p95 có thể NaN trong khi target `up=1`?
11. `absent(vector(0))` trả gì? `absent(vector(0/0))` trả gì? Giải thích.
12. `absent_over_time(up{job="api"}[10m])` không firing dù một trong năm replicas biến mất. Vì sao?
13. `present_over_time(up[5m])` và `avg_over_time(up[5m])` trả lời hai câu hỏi khác nhau thế nào?
14. Vì sao `sum(rate(errors_total[5m])) or vector(0)` đôi khi chấp nhận được ở panel tổng toàn cục, nhưng `errors_total or vector(0)` nguy hiểm ở nhiều series có nhãn?
15. Một Grafana panel có đường 0 nhưng raw Prometheus metric rỗng. Nêu các nguyên nhân ở query/fallback/transform.
16. Vì sao label `request_id` không phải giải pháp tốt để “đảm bảo luôn có dữ liệu”?
17. Dựa vào những dấu hiệu nào để phân biệt NaN do phép toán với series stale?
18. Thiết kế ba alerts: target DOWN, job hoàn toàn biến mất và một metric không có sample trong 10 phút. Nêu giới hạn của từng alert.

**Gợi ý đáp án:**

- (1) Có một phần tử, `count=1`. (2) Aggregation trên vector rỗng vẫn rỗng. (3) Scrape thất bại / chưa có series / scrape thành công. (4) Filter giữ phần tử có value gốc 0; alert xét sự hiện diện. (5) Bool tạo cả phần tử 0 cho target UP, có nguy cơ alert sai.
- (6) Rỗng vì không match. (7) NaN / +Inf / rỗng. (8) NaN khi không có đúng một float; không chứng minh health của target. (9) Có ít nhất hai mẫu và không tăng; nếu thiếu mẫu thì rỗng.
- (10) Không đủ quan sát/buckets hợp lệ. (11) Cả hai rỗng vì vector đầu vào vẫn có phần tử. (12) `absent_over_time` theo job kiểm tra **tất cả** samples trong range, không đếm replicas.
- (13) `present` kiểm tra có sample; `avg` đo trung bình các giá trị 0/1 đã có. (14) Vế phải không nhãn chỉ phù hợp với tổng hợp không nhãn; queries nhiều series có nhãn có thể tạo thêm zero line.
- (15) `or` baseline, transform fill/null, query range khác, labels/selector sai. (16) Cardinality và PII cao. (17) Tìm sample NaN/thao tác số hoặc kết quả rỗng do stale, kiểm tra target/timestamps. (18) `up == 0`, `absent(up{job="..."})`, `absent_over_time(metric{job="..."}[10m])`, phối hợp expected targets/external monitoring.

## 17. Tổng kết và tài liệu chính thức

Trong PromQL, hãy ghi nhớ ba câu hỏi độc lập:

1. **Có phần tử time series để tính không?** Nếu không, kết quả là **vector rỗng**, không tự bằng 0.
2. **Nếu có phần tử, sample có giá trị gì?** Giá trị có thể bằng **0**, một số hữu hạn khác, hoặc **NaN/Inf**.
3. **Biểu thức đã làm thay đổi tập phần tử như thế nào?** Selector, filter, `bool`, vector matching, `sum`, `absent`, `or` và thời gian/staleness đều có thể thay đổi kết quả.

Sự phân biệt này giúp tránh dashboard “0 lỗi” khi metrics đã mất, alert sai do `== bool 0`, tỷ lệ NaN khi không có traffic và hiểu nhầm NaN như một staleness marker. Hãy kiểm tra theo luồng **source instrumentation → scrape/discovery/relabeling → TSDB → raw PromQL → functions/operators → Grafana/rules** trước khi đặt fallback.

Đối chiếu hành vi và cú pháp theo phiên bản Prometheus đang triển khai:

- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, lookback và staleness.
- [Prometheus: Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — vector matching, so sánh `bool`, `or` và toán tử số học.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `absent`, `absent_over_time`, `scalar`, `present_over_time` và `histogram_quantile`.
- [Prometheus: Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — ngữ nghĩa alert expression và thời gian `for`.
- [Prometheus: Native histograms](https://prometheus.io/docs/specs/native_histograms/) — staleness markers và các giá trị NaN đặc biệt ở tầng dữ liệu.

**Kết luận học tập:** **“Không có series” khác “có series bằng 0”, và cả hai khác “có series NaN”.** Khi quyết định xử lý thiếu dữ liệu, hãy ưu tiên bảo toàn ý nghĩa vận hành và phát hiện mất giám sát, thay vì ép mọi biểu đồ thành một đường số 0 dễ nhìn nhưng thiếu tin cậy.
