# Kiểu scalar, string, instant vector và range vector

## 1. Vì sao cần hiểu kiểu dữ liệu trước khi viết PromQL?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus scrape metrics từ ứng dụng, exporter và hệ điều hành, lưu chuỗi thời gian vào TSDB rồi cho phép truy vấn bằng **PromQL (Prometheus Query Language)**. Dù mục tiêu là xem request/giây trên Grafana, tạo recording rule cho p95 latency hay cảnh báo host hết RAM, bước đầu tiên luôn là xác định **mỗi biểu thức PromQL trả về kiểu dữ liệu nào**.

PromQL phân biệt **bốn kiểu kết quả của biểu thức**:

| Kiểu | Nội dung | Ví dụ | Thường dùng để |
| --- | --- | --- | --- |
| **Scalar** | Một giá trị số thực (floating-point), không có labels | `5`, `1 / 2`, `time()` | Hằng số, ngưỡng, phép tính số và đối số hàm |
| **String** | Một chuỗi ký tự | `"error"`, `"api.*"` | Đối số dạng text trong một số hàm; ít dùng như kết quả độc lập |
| **Instant vector** | Tập các series; mỗi series có **một sample được chọn tại thời điểm đánh giá** | `up{job="api"}` | Giá trị hiện thời, aggregation, phép toán nhãn, kết quả `rate()` |
| **Range vector** | Tập các series; mỗi series mang **nhiều sample trong cửa sổ thời gian** | `http_requests_total[5m]` | Đầu vào cho `rate()`, `increase()`, `avg_over_time()`, `changes()` |

**Đừng nhầm bốn kiểu biểu thức PromQL với bốn loại metric khi instrumentation** là Counter, Gauge, Histogram và Summary. Ví dụ một **Counter** có thể được chọn thành instant vector qua `http_requests_total` hoặc thành range vector qua `http_requests_total[5m]`. **`rate()` nhận range vector và trả instant vector**, không trả Counter và cũng không trả scalar chỉ vì tính được một con số.

Ngoài ra, các samples trong vector có thể là **float samples** hoặc **native histogram samples**. Đây là phân loại **kiểu sample bên trong vector**, không phải kiểu thứ năm của biểu thức. Classic histogram thường được biểu diễn bởi các series float có hậu tố `_bucket`, `_sum` và `_count`.

### Mục tiêu sau bài học

Người học có thể đọc một biểu thức bất kỳ, chỉ ra kiểu của từng phần, chọn hàm phù hợp, giải thích sự khác nhau giữa kết quả bảng/biểu đồ, xử lý series không tồn tại, và tránh lỗi kết hợp instant vector với range vector hoặc nhầm số đơn với vector một phần tử.

## 2. Hình dung từ dữ liệu TSDB tới kiểu dữ liệu truy vấn

Giả sử Prometheus scrape hai replica API mỗi 30 giây. Với `http_requests_total`, TSDB chứa những samples minh họa:

| Thời điểm | `instance="api-1"` | `instance="api-2"` |
| --- | ---: | ---: |
| 10:00:00 | 100 | 200 |
| 10:00:30 | 106 | 212 |
| 10:01:00 | 114 | 226 |
| 10:01:30 | 125 | 239 |
| 10:02:00 | 137 | 253 |

Đây là hai **series** vì cùng tên metric nhưng khác nhãn `instance`. Cùng một dữ liệu, tại thời điểm đánh giá `10:02:00`:

- `http_requests_total` → **instant vector** chứa giá trị mới nhất tương ứng hai instance: `137` và `253`.
- `http_requests_total[2m]` → **range vector** chứa dãy samples trong **cửa sổ hai phút**, không chỉ giá trị cuối.
- `sum(http_requests_total)` → **instant vector một phần tử** mang số `390` (137 + 253), với labels nhóm đã được loại bỏ theo cách tổng hợp.
- `2` → **scalar** có giá trị `2`, hoàn toàn không chứa tên metric hay nhãn.
- `"api-1"` → **string literal** có nội dung `api-1`.

```mermaid
flowchart TD
    T["TSDB: các series và samples theo thời gian"] --> I["Selector tại một thời điểm<br/>http_requests_total"]
    T --> R["Selector có cửa sổ<br/>http_requests_total[2m]"]
    I --> V["Instant vector<br/>1 sample mỗi series"]
    R --> RV["Range vector<br/>nhiều samples mỗi series"]
    RV --> F["rate / increase / avg_over_time"]
    F --> V
    V --> A["sum by / arithmetic / comparison"]
    A --> OUT["Instant vector kết quả"]
    S["Scalar: 2"] --> A
    ST["String: &quot;api.*&quot;"] --> L["Tham số hàm cần string"]
    V --> L
```

Lưu ý bảng số trên là **giả định giảng dạy**; không phải snapshot từ Prometheus đang chạy. Cách chọn samples ở ranh giới cửa sổ và xử lý mẫu stale được giải thích ở phần sau.

## 3. Scalar: một giá trị số, không mang labels

**Scalar** là giá trị dấu phẩy động, có thể là số nguyên, số thực, kết quả phép toán, hoặc giá trị đặc biệt như `NaN` và `+Inf` trong các tình huống tính toán phù hợp.

```promql
5
0.5
10 / 4
2 * (3 + 4)
time()
pi()
```

Giải thích:

- `5` là scalar, không phải series tên `5`.
- `10 / 4` là scalar `2.5`.
- `time()` trả **thời điểm đánh giá biểu thức**, tính theo Unix timestamp **giây**; trong query lịch sử nó **không nhất thiết là giờ hiện tại của máy tính**.
- `pi()` trả hằng số toán học π.

Khi viết biểu thức:

```promql
100 * (1 - 0.25)
```

tất cả toán hạng và kết quả đều là scalar.

### Chuyển scalar thành một vector

`vector(s)` nhận scalar và tạo **instant vector một phần tử không có labels**:

```promql
vector(0)
vector(42)
vector(time())
```

Ví dụ `vector(0)` trả một phần tử dạng khái niệm `{} => 0`. Nó **không tự sinh một series cho mỗi `job`, `instance` hay `route`** trong TSDB. Kỹ thuật `or vector(0)` chỉ bổ sung một phần tử không nhãn nếu vế trước không có kết quả khớp; dùng vô điều kiện có thể che giấu lỗi scrape hoặc mất instrumentation.

### Chuyển instant vector thành scalar

`scalar(v)` trích giá trị **float** của instant vector nếu vector đó có **đúng một phần tử float**:

```promql
scalar(vector(42))                  # => scalar 42
scalar(sum(up{job="api"}))          # => scalar nếu sum cho đúng 1 phần tử float
```

Nếu đầu vào không có **đúng một phần tử float**, `scalar()` trả `NaN`. Ví dụ `scalar(up{job="api"})` không thích hợp khi job có nhiều target. Histogram samples không được xem như float để chuyển bằng hàm này.

**Quan trọng:** ngay cả khi `sum(up{job="api"})` cho ra một con số, **kiểu vẫn là instant vector**, không tự động trở thành scalar. `scalar(...)` mới là phép chuyển rõ ràng.

## 4. String: chuỗi ký tự dùng trong cú pháp và tham số hàm

PromQL có kiểu **string**. Tuy nhiên theo tài liệu Prometheus hiện hành, **string như kết quả độc lập hầu như không được dùng**; string có vai trò thiết thực nhất ở các đối số hàm thao tác nhãn hoặc chuỗi.

```promql
"production"
'GET'
"api-[0-9]+"
```

Đây là các **string literals**. PromQL có thể dùng dấu nháy kép, nháy đơn và cú pháp raw string bằng backtick. Với chuỗi dùng trong regex, chú ý quy tắc escaping của PromQL và RE2.

### Ví dụ string được sử dụng thật trong hàm

`label_replace()` nhận một instant vector và bốn tham số string:

```promql
label_replace(
  up{job="api"},
  "short_instance",
  "$1",
  "instance",
  "([^:]+):.*"
)
```

Nếu `instance="api-1:9090"`, hàm có thể tạo nhãn `short_instance="api-1"` cho series đó. Các tham số `"short_instance"`, `"$1"`, `"instance"` và regex là **string**, trong khi `up{job="api"}` là **instant vector**. Kết quả của `label_replace()` vẫn là **instant vector**, không phải string.

**Không nhầm:** `job="api"` trong selector là điều kiện khớp nhãn; giá trị `"api"` là text, nhưng **toàn bộ biểu thức selector** `up{job="api"}` trả **instant vector**. Tương tự, `"status"` trong hàm thao tác nhãn là string argument chứ không phải metric dạng text.

### Không thể dùng string thay cho một series số

Các biểu thức sau không diễn tả phép tính hợp lệ theo kiểu của PromQL:

```text
"5" + 2             # string không phải scalar số
rate("requests")     # rate không nhận tên metric dạng string
sum("up")            # sum không nhận string
```

Muốn tính số request, dùng metric selector như `http_requests_total`; muốn dùng số 5, dùng literal `5`, không dùng string `"5"`.

## 5. Instant vector: một sample cho mỗi time series ở mỗi thời điểm đánh giá

Một **instant vector selector** chọn tập series theo tên metric và bộ nhãn, sau đó lấy một sample phù hợp với **thời điểm đánh giá** cho mỗi series.

```promql
up
up{job="api"}
http_requests_total{job="api",method="GET"}
node_memory_MemAvailable_bytes{job="node"}
{__name__=~"http_.*",job="api"}
```

Ý nghĩa:

- `up` lấy tất cả series có tên metric `up` hiện được chọn.
- `up{job="api"}` chỉ chọn target thuộc job `api`.
- Selector nhiều nhãn tạo phép giao giữa các điều kiện.
- Matcher `=~` là regex RE2; có `!=` và `!~` cho điều kiện phủ định. Regex label matchers được **neo trên toàn bộ giá trị**.
- Có thể dùng selector chỉ với nhãn như `{job="api"}`, miễn là biểu thức không vi phạm quy tắc matcher rỗng của PromQL.

### Hình dạng dữ liệu instant vector

```text
up{job="api",instance="api-1:9090"} => 1
up{job="api",instance="api-2:9090"} => 0
up{job="api",instance="api-3:9090"} => 1
```

Đây là một **vector ba phần tử**, không phải danh sách ba timestamps của cùng một series. Nó biểu diễn ba **danh tính series** tại cùng thời điểm đánh giá.

Không có yêu cầu rằng instant vector phải có nhiều phần tử: nó có thể chứa **0, 1 hoặc nhiều series**. Một instant vector rỗng **không bằng scalar 0**.

### Lookback: thời điểm đánh giá không nhất thiết đúng timestamp sample

Giả sử query đánh giá lúc `10:02:05` nhưng lần scrape gần nhất ở `10:02:00`. Instant selector có thể lấy sample `10:02:00` nếu còn trong **lookback window** và chưa bị đánh dấu stale.

Với cấu hình Prometheus thông dụng, lookback mặc định khoảng **5 phút**, nhưng nó có thể được thay đổi. Vì vậy:

- Instant query không bắt buộc có sample đúng mili-giây của thời điểm query.
- Giá trị được chọn có thể là sample mới nhất **trước hoặc tại thời điểm đánh giá**.
- Series có thể không xuất hiện khi sample cuối quá cũ hoặc stale.
- `up=0` nói lần scrape target **đang được theo dõi** thất bại; việc selector rỗng là trạng thái khác.

**Ví dụ:** khi target bị xóa khỏi service discovery, `up{instance="api-2:9090"}` có thể không còn phần tử. Không suy từ vector rỗng rằng `up=0` hay request/giây đang bằng 0.

## 6. Range vector: nhiều samples trên mỗi series trong một khoảng

Thêm bộ chọn thời gian `[5m]` vào một vector selector để lấy các samples trong cửa sổ:

```promql
http_requests_total{job="api"}[5m]
node_cpu_seconds_total{job="node",mode="idle"}[10m]
process_resident_memory_bytes[1h]
```

`5m` là khoảng **năm phút** tính ngược từ thời điểm đánh giá. Dạng selector `metric[5m]` là **range vector**, không phải “metric lấy trung bình 5 phút”.

### Range vector chứa dữ liệu ra sao?

Với bộ dữ liệu ví dụ từ mục 2, ở thời điểm đánh giá `10:02:00`, biểu thức `http_requests_total[2m]` chọn các mẫu trong khoảng **`(10:00:00, 10:02:00]`**: đầu trái *không bao gồm*, đầu phải *bao gồm*.

```text
http_requests_total{instance="api-1"}:
  10:00:30 -> 106
  10:01:00 -> 114
  10:01:30 -> 125
  10:02:00 -> 137

http_requests_total{instance="api-2"}:
  10:00:30 -> 212
  10:01:00 -> 226
  10:01:30 -> 239
  10:02:00 -> 253
```

Tổng cộng là **hai phần tử vector**, mỗi phần tử chứa **bốn samples**. Không phải tám phần tử instant vector. Khi cần tính tốc độ trên mỗi series hoặc tính trung bình trong khoảng, các hàm range-vector sẽ xử lý dãy samples đó.

### Cửa sổ không quyết định số mẫu tuyệt đối

Một cửa sổ 5 phút **không luôn có chính xác 20 samples** dù `scrape_interval` là 15 giây. Số mẫu thực phụ thuộc thời điểm bắt đầu/kết thúc, lần scrape bị lỡ, đổi lịch, staleness và retention. `rate()` của Counter thông thường cần **ít nhất hai samples hợp lệ** trong cửa sổ để ước lượng tốc độ.

### Range selector có thể đi sau biểu thức nào?

`[5m]` dạng **range selector** trực tiếp gắn với **vector selector**, ví dụ:

```promql
http_requests_total{job="api"}[5m]
```

Không gắn trực tiếp nó vào kết quả một phép tính tùy ý:

```text
(sum by (job) (http_requests_total))[5m]  # không phải range selector hợp lệ
```

Nếu cần đánh giá một **instant-vector expression nhiều lần theo thời gian** rồi tạo range vector, dùng **subquery**, được giới thiệu tiếp theo.

## 7. Subquery: tạo range vector từ nhiều lần đánh giá instant vector

Subquery có cú pháp khái quát:

```text
<instant-vector-expression>[<range>:<resolution>]
```

Ví dụ:

```promql
# Tính rate theo từng thời điểm cách nhau 1 phút
# trong 30 phút, rồi lấy giá trị lớn nhất cho từng series.
max_over_time(
  rate(http_requests_total{job="api"}[5m])[30m:1m]
)
```

Phân tích từ trong ra ngoài:

1. `http_requests_total{job="api"}[5m]` là **range vector** chứa Counter samples.
2. `rate(...)` tại mỗi thời điểm là **instant vector** tốc độ theo giây.
3. `rate(...)[30m:1m]` là **subquery**, tạo **range vector** của các tốc độ được đánh giá từng bước 1 phút trong 30 phút.
4. `max_over_time(...)` trả **instant vector** với tốc độ lớn nhất ở mỗi series.

Subquery có ích nhưng có thể **tốn CPU/đọc nhiều samples**. Không mặc định sử dụng subquery khi một `rate(...[5m])` đơn giản đã đủ.

### Khi nào dùng `[5m:]`?

Resolution trong subquery có thể bỏ trống, ví dụ `(some_instant_expr)[5m:]`; khi đó Prometheus dùng resolution mặc định theo cấu hình **evaluation interval**. Để hiểu và kiểm soát số bước trong bài học, nên viết rõ `[30m:1m]`.

## 8. Các hàm nhận range vector và trả instant vector

Đây là một trong những mối quan hệ kiểu quan trọng nhất trong PromQL.

| Hàm | Kiểu đầu vào chính | Kiểu đầu ra | Dùng với |
| --- | --- | --- | --- |
| `rate(v)` | Range vector | Instant vector | Counter; tốc độ/giây, xử lý reset |
| `increase(v)` | Range vector | Instant vector | Counter; mức tăng ước tính trong cửa sổ |
| `irate(v)` | Range vector | Instant vector | Counter; tốc độ dựa trên hai mẫu cuối, dễ dao động |
| `delta(v)` | Range vector | Instant vector | Gauge; độ thay đổi giữa đầu/cuối có ngoại suy |
| `avg_over_time(v)` | Range vector | Instant vector | Giá trị trung bình theo samples trong cửa sổ |
| `max_over_time(v)` | Range vector | Instant vector | Giá trị lớn nhất trong cửa sổ, chủ yếu float |
| `min_over_time(v)` | Range vector | Instant vector | Giá trị nhỏ nhất trong cửa sổ, chủ yếu float |
| `count_over_time(v)` | Range vector | Instant vector | Số samples hiện diện cho mỗi series |
| `last_over_time(v)` | Range vector | Instant vector | Sample gần nhất trong khoảng |
| `changes(v)` | Range vector | Instant vector | Số lần giá trị thay đổi |
| `absent_over_time(v)` | Range vector | Instant vector | Phát hiện selector hoàn toàn không có sample trong cửa sổ |

Một số hàm trên có khác biệt khi gặp **native histogram samples**: không phải tất cả đều xử lý histogram giống float. Cần đọc cảnh báo/annotations của PromQL và tài liệu hàm theo phiên bản đang chạy.

### Counter: request/giây

```promql
rate(http_requests_total{job="api"}[5m])
```

`http_requests_total[5m]` là range vector. `rate(...)` là **instant vector** gồm một giá trị tốc độ theo giây cho **mỗi series**. Không phải một scalar toàn bộ dịch vụ.

### Gauge: RAM hiện tại so với RAM trung bình

```promql
# Instant vector: RAM tại thời điểm đánh giá
process_resident_memory_bytes{job="api"}

# Range vector: các mẫu RAM trong 30 phút
process_resident_memory_bytes{job="api"}[30m]

# Instant vector: trung bình các mẫu RAM trong 30 phút
avg_over_time(process_resident_memory_bytes{job="api"}[30m])
```

Không dùng `rate(process_resident_memory_bytes[5m])` rồi gọi kết quả đó là lượng RAM đang sử dụng: đây là Gauge, và `rate()` dành cho Counter. Nếu muốn xu hướng thay đổi của Gauge, cân nhắc `delta()` hoặc `deriv()` theo ngữ nghĩa đại lượng.

## 9. Aggregation: `sum`, `avg`, `count` nhận instant vector

Aggregation operators như `sum`, `avg`, `min`, `max`, `count`, `topk` làm việc trên tập phần tử của **instant vector** ở cùng thời điểm, theo các nhãn nhóm.

```promql
# Một phần tử cho mỗi target nếu selector có dữ liệu
up{job="api"}

# Tổng số target đang UP; kết quả vẫn là instant vector
sum(up{job="api"})

# Tổng số target có metric up tại thời điểm query
count(up{job="api"})

# Tổng request/giây theo job, xử lý reset từng Counter trước
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Phân biệt hai chiều aggregation:

- `sum by (job) (...)` **giữ nhãn `job`**, gộp những chiều còn lại.
- `sum without (instance) (...)` **loại nhãn `instance` khỏi nhóm**, thường giữ các nhãn khác.

Ví dụ:

```promql
sum by (job, method) (
  rate(http_requests_total[5m])
)
```

Trả về **instant vector** có một phần tử cho mỗi bộ nhãn `(job,method)` xuất hiện trong dữ liệu nguồn, không phải một bảng tất cả tổ hợp có thể có.

### Vì sao `sum(metric[5m])` sai kiểu?

```text
sum(http_requests_total[5m])       # SAI: sum aggregation cần instant vector
sum(rate(http_requests_total[5m])) # ĐÚNG: rate trả instant vector
```

Nếu muốn **tổng samples trong thời gian** theo từng series, có hàm `sum_over_time(...)` nhận range vector, nhưng với **Counter** phép cộng thô giá trị tích lũy thường **không đại diện cho số request trong khoảng**. Muốn mức tăng Counter, dùng `increase()`; muốn request/giây, dùng `rate()`.

## 10. Toán tử số và phép so sánh không biến mọi vector thành scalar

### Vector nhân scalar

```promql
# Đổi bytes thành MiB theo từng instance
process_resident_memory_bytes{job="api"} / 1024 / 1024

# Đổi Counter rate sang requests/phút theo từng series
60 * rate(http_requests_total{job="api"}[5m])
```

Trong mỗi trường hợp, một vế là scalar, vế còn lại là instant vector, **kết quả vẫn là instant vector** và thông thường giữ các labels tương ứng cho phép toán số học đó.

### Vector so sánh với scalar

```promql
up{job="api"} == 0
```

Không có `bool`, so sánh dạng này **lọc** instant vector: trả các series đang có `up` bằng 0, giữ giá trị mẫu của chúng. Nó không tạo các phần tử cho target đã bị loại khỏi discovery.

```promql
up{job="api"} == bool 0
```

Với `bool`, mỗi phần tử **đã có mặt** được biến thành 1 nếu điều kiện đúng hoặc 0 nếu sai (theo nhãn đầu ra). Đây vẫn là **instant vector**, không trở thành scalar. `bool` không tạo ra target/series còn thiếu.

### Phép toán giữa hai instant vectors

```promql
# Tỉ lệ RAM available theo từng instance (giả định nhãn hai metric tương hợp)
node_memory_MemAvailable_bytes{job="node"}
/
node_memory_MemTotal_bytes{job="node"}
```

PromQL cần **vector matching** để ghép phần tử tương ứng theo bộ nhãn. Hai metric có số series bằng nhau nhưng nhãn không khớp vẫn có thể cho vector rỗng. Có thể dùng `on(instance)` hoặc `ignoring(...)` khi đã hiểu khóa ghép, nhưng phải kiểm soát tính duy nhất: ghép nhiều-một hoặc nhiều-nhiều ngoài quy tắc được phép có thể gây lỗi.

### Vector rỗng không phải số 0

```promql
up{job="job-khong-ton-tai"}
```

Selector có thể trả **instant vector rỗng**. Không kết luận “job có 0 target UP” mà bỏ qua sự kiện **job không được khám phá**. Khi viết cảnh báo availability, cần kết hợp kiểm tra `up == 0` với **số target kỳ vọng** hoặc `absent(...)`, tùy hợp đồng vận hành.

## 11. Kiểu vector khác với loại sample: classic và native histogram

Trong các bản Prometheus hỗ trợ native histogram, một phần tử instant vector có thể chứa:

- **Float sample**: một số thực, ví dụ `up=1` hoặc giá trị một Counter.
- **Native histogram sample**: cấu trúc gồm count, sum, các bucket và metadata liên quan.

Tương tự, range vector có thể chứa các samples float, histogram hoặc đôi khi **hỗn hợp** trong phạm vi dữ liệu đang query. Do đó không thể nói “instant vector chỉ chứa float” hoặc “histogram là kiểu biểu thức thứ năm”.

### Classic histogram: từng bucket là series float

```promql
# Range vector của các Counter bucket
http_request_duration_seconds_bucket{job="api"}[5m]

# Instant vector của tốc độ bucket
rate(http_request_duration_seconds_bucket{job="api"}[5m])

# Instant vector kết quả p95 (ước lượng từ bucket)
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Với **classic histogram**, phải giữ nhãn `le` trong aggregation để `histogram_quantile()` hiểu ranh giới các bucket. Tham số `0.95` là **scalar**, đối số thứ hai là **instant vector** từ `rate()` và `sum()`. Kết quả `histogram_quantile()` là instant vector chứa các giá trị p95 ước tính.

### Native histogram: một series có sample histogram

```promql
# Chỉ áp dụng khi metric cơ sở thật sự chứa native histogram samples
rate(http_request_duration_seconds{job="api"}[5m])

# p95 từ histogram đã được tổng hợp theo job
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)

# Trung bình thời lượng, trả về float instant vector
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Ở đây `rate(...)` trên native histogram trả về **instant vector có histogram samples**; `histogram_avg(...)` chuyển chúng thành các giá trị trung bình float, vẫn trong instant vector. Với native histogram, **không có nhãn `le` riêng cho từng bucket như classic**.

**Thận trọng:** không phải mọi toán tử/hàm hỗ trợ native histogram như nhau. Khi range chứa samples float và histogram lẫn nhau hoặc histogram có bucket layout không tương thích, Prometheus có thể bỏ phần tử và trả warning/info annotation. Luôn đọc các chú thích của API/Prometheus UI khi query không như kỳ vọng, nhất là sau migration classic → native.

## 12. Instant query và range query của HTTP API không phải bốn kiểu PromQL

Một nhầm lẫn rất phổ biến là “gọi `/api/v1/query_range` thì PromQL sẽ nhận range vector”. **Không đúng.**

**Instant query** và **range query** là **chế độ đánh giá một biểu thức**, khác với bốn **kiểu giá trị của biểu thức**:

| Khía cạnh | Instant query | Range query |
| --- | --- | --- |
| API | `/api/v1/query` | `/api/v1/query_range` |
| Thời điểm đánh giá | Một timestamp, thường là hiện tại | Các timestamp cách nhau theo `step` trong `[start,end]` |
| Kiểu biểu thức ở gốc | Có thể là scalar, string, instant vector hoặc range vector | Thường phải là scalar hoặc instant vector; **không dùng range vector/string làm kết quả gốc** |
| Kết quả của biểu thức instant-vector | Một tập samples tại một thời điểm | Chuỗi kết quả của **nhiều lần** đánh giá cùng biểu thức |
| Ứng dụng | Table, query nhanh, rule evaluation | Graph, dashboard theo thời gian |

Range query hoạt động gần như chạy **nhiều instant queries** tại các thời điểm khác nhau, rồi ghép lại thành dữ liệu hiển thị theo thời gian. Vì thế, khi dùng biểu thức `rate(http_requests_total[5m])` qua `query_range`, bên trong **mỗi lần đánh giá**:

```text
http_requests_total[5m] -> range vector
rate(...)               -> instant vector
```

nhưng HTTP API có thể trả nhiều cặp timestamp/value cho cùng series để vẽ biểu đồ. Định dạng JSON `resultType: "matrix"` trong API là **cách trình bày nhiều kết quả theo các bước thời gian**, không có nghĩa kết quả **PromQL root expression** đã biến thành range vector.

### Ví dụ API

```bash
# Một thời điểm: câu hỏi "bây giờ up là bao nhiêu?"
curl -G -s \
  --data-urlencode 'query=up{job="api"}' \
  http://127.0.0.1:9090/api/v1/query

# Nhiều thời điểm: cùng câu hỏi trong một giờ, mỗi phút một điểm.
curl -G -s \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  http://127.0.0.1:9090/api/v1/query_range
```

Thời gian chỉ mang tính minh họa; với một Prometheus không có dữ liệu trong khung giờ đó, kết quả có thể rỗng. Nếu truy vấn `http_requests_total[5m]` làm biểu thức gốc, dùng **instant query** để xem matrix/range samples; khi muốn vẽ biểu đồ mức tăng/tốc độ, dùng `rate(http_requests_total[5m])` trên range query.

## 13. Timestamp, lookback, `offset` và `@` ảnh hưởng kiểu dữ liệu không?

Những cơ chế này **thay đổi cách chọn samples theo thời gian**, nhưng không biến instant selector thành range vector, trừ khi dùng range selector hoặc subquery.

### `offset`: lùi thời điểm truy vấn dữ liệu

```promql
# Instant vector của dữ liệu trước thời điểm đánh giá 1 giờ
up{job="api"} offset 1h

# Range vector 5 phút tại khoảng lùi 1 giờ
http_requests_total{job="api"}[5m] offset 1h
```

`offset` có thể dùng cho so sánh hiện tại và trước đó, nhưng cần kiểm tra series còn tồn tại, nhãn có đổi do rollout và retention có chứa đủ samples không.

### `@`: cố định thời điểm lựa chọn

```promql
# Instant vector tại thời điểm Unix đã cho (giây).
up{job="api"} @ 1765000000

# Range vector kết thúc ở thời điểm đó
http_requests_total{job="api"}[5m] @ 1765000000
```

Ví dụ `@` cố định timestamp để tái lập kết quả trong quá khứ. `time()` trả **timestamp đánh giá toàn biểu thức**, không phải bắt buộc bằng timestamp mà một selector có `@` đang sử dụng.

### Lookback và staleness

Một instant vector selector lấy sample gần nhất trong lookback (nếu phù hợp). Một range vector selector đọc các samples hiện diện **trong cửa sổ**. Khi source ngừng xuất hoặc target bị xóa, marker stale và lookback có thể khiến instant query không còn trả series dù TSDB vẫn lưu samples cũ cho truy vấn lịch sử.

**Không dùng kết quả rỗng của instant selector để suy rằng mẫu cũ đã bị xóa khỏi TSDB**, cũng không dùng mẫu cũ trong range vector để chứng minh target vẫn hoạt động bây giờ.

## 14. Các hàm `absent` cho thấy sự khác biệt giữa hai loại vector

`absent()` và `absent_over_time()` cùng phát hiện **thiếu dữ liệu**, nhưng yêu cầu kiểu đầu vào khác nhau:

```promql
# absent nhận instant vector
absent(up{job="critical-api"})

# absent_over_time nhận range vector
absent_over_time(up{job="critical-api"}[10m])
```

`absent(...)` trả một phần tử có giá trị `1` nếu đầu vào **không có phần tử nào ở thời điểm đánh giá**. `absent_over_time(...)` trả một phần tử `1` nếu không có sample nào trong cả cửa sổ. Nếu dữ liệu tồn tại, kết quả của hàm tương ứng là vector rỗng.

**Chú ý:** đây là kiểm tra cho toàn bộ selector, không tự đảm bảo mỗi replica đều hiện diện. Ví dụ nếu job có ba target, hai target biến mất nhưng một còn lại trả `up`, `absent(up{job="critical-api"})` sẽ không phát hiện hai target đã mất. Muốn kiểm tra replica kỳ vọng, so sánh `count(up{job="..."})` với inventory/orchestrator hoặc dùng các phép matching có khóa đúng.

```promql
# Target còn trong discovery nhưng scrape thất bại
up{job="critical-api"} == 0

# Không có bất kỳ series up nào cho job
absent(up{job="critical-api"})
```

Đây là hai tín hiệu khác nhau, cần cả hai trong thiết kế cảnh báo có tính tin cậy.

## 15. Type mismatch: lỗi thường gặp khi học PromQL

| Biểu thức | Vấn đề | Sửa đúng theo mục tiêu |
| --- | --- | --- |
| `rate(http_requests_total)` | `rate` cần range vector, nhận instant vector | `rate(http_requests_total[5m])` |
| `sum(http_requests_total[5m])` | Aggregation `sum` cần instant vector | `sum(rate(http_requests_total[5m]))` cho request/s |
| `avg_over_time(node_load1)` | `avg_over_time` cần range vector | `avg_over_time(node_load1[30m])` |
| `delta(up)` | `delta` cần range vector, và `up` không phải Gauge xu hướng có ý nghĩa kiểu này | `changes(up[30m])` nếu muốn đếm lần đổi trạng thái |
| `"up"` | String literal, không phải metric selector | `up` |
| `scalar(up{job="api"})` khi có 3 target | `scalar()` không thể trích nhiều giá trị thành một số | `scalar(sum(up{job="api"}))` nếu cần tổng scalar |
| `vector(up{job="api"})` | `vector()` yêu cầu scalar, không nhận instant vector | Dùng `up{job="api"}` trực tiếp |
| `sum("requests")` | `sum` không nhận string | `sum(rate(http_requests_total[5m]))` |
| `http_requests_total[5m] + 2` | Range vector không là toán hạng hợp lệ cho số học thông thường | `rate(http_requests_total[5m]) + 2` nếu thực sự hợp ngữ nghĩa |
| `up == bool 0` để phát hiện target không tồn tại | `bool` chỉ đổi kết quả so sánh trên **series đang có** | Kết hợp `absent` hoặc giám sát số target |
| `sum(rate(counter[5m]))` được hiểu là scalar | Aggregation trả instant vector dù có một phần tử | `scalar(sum(rate(counter[5m])))` khi thật sự cần scalar |
| `histogram_quantile(0.95, metric[5m])` | Hàm muốn instant vector các bucket/histograms, không nhận range vector trực tiếp | `histogram_quantile(0.95, sum by (le)(rate(metric_bucket[5m])))` cho classic |

**Đừng đánh đồng lỗi kiểu với “No data”:** sai kiểu thường bị parser/type checker từ chối với lỗi truy vấn. Còn biểu thức **đúng kiểu** nhưng không có samples, matcher không khớp hoặc cửa sổ quá ngắn có thể cho kết quả **rỗng** hoặc `NaN`.

## 16. Hiệu năng truy vấn: kiểu dữ liệu quyết định lượng mẫu được đọc

Hiểu kiểu còn giúp dự đoán tải Prometheus:

- Instant selector thường chọn **một sample/series** tại mỗi thời điểm đánh giá (có xét lookback), nhưng vẫn phải tìm các series khớp nhãn.
- Range selector có thể quét **nhiều samples/series**, chi phí tăng theo số series, độ dài cửa sổ và độ dày samples.
- Subquery đánh giá một biểu thức lặp lại nhiều lần, có thể làm tăng đáng kể công việc so với một phép `rate()`.
- Range query của Grafana lặp biểu thức tại nhiều bước `step`; cửa sổ `[5m]` có thể được đọc/xử lý lặp qua nhiều thời điểm trên biểu đồ.

Ước tính thô: 1.000 series có sample 15 giây/lần trong 1 giờ có khoảng:

```text
1.000 × (3.600 / 15) ≈ 240.000 samples
```

Con số chỉ minh họa lượng dữ liệu, không phải số mẫu Prometheus bắt buộc quét trong mọi truy vấn. Bộ nhớ, index, cache, chunk compression, khả năng xử lý vector và giới hạn truy vấn đều tác động chi phí thực tế.

### Gợi ý vận hành

1. Lọc đúng `job`, `instance`, `route` hoặc nhãn hợp lý thay vì query toàn bộ fleet không cần thiết.
2. Tránh label cardinality cao như `user_id`, `request_id`, URL chứa ID động.
3. Chọn cửa sổ đủ samples cho `rate()` nhưng không kéo dài vô hạn định.
4. Dùng recording rules cho phép tính lặp lại trong nhiều Grafana panels/alerting rules; cân nhắc cardinality của recording rule.
5. Nếu cần quan sát cùng biểu thức qua thời gian, dùng `query_range` với `step` phù hợp; không dùng subquery chỉ để vẽ biểu đồ khi root expression đã là instant vector.
6. Với native histogram, kiểm tra các phép aggregation có tương thích với histogram samples và đọc warning/info annotations.

## 17. Thực hành theo từng bước với Prometheus UI

Giả định Prometheus đã scrape một ứng dụng `api` có Counter `http_requests_total` và Node Exporter có một số gauge `node_*`. Nếu môi trường thực sử dụng tên metric khác, thay tương ứng; không tự tạo Counter giả chỉ để chạy query.

### Bước 1 — Quan sát scalar

Trong Prometheus UI, chạy:

```promql
10 / 4
```

**Câu hỏi:** Kết quả có label `job` hay `instance` không? **Đáp án:** không; đây là scalar 2.5.

### Bước 2 — Quan sát instant vector

```promql
up
```

**Câu hỏi:** Mỗi dòng trong kết quả Table tương ứng điều gì? **Đáp án:** một series `up` được phân biệt theo bộ nhãn, ví dụ `job/instance`, với một sample được chọn tại thời điểm query. Nếu chỉ thấy một dòng, kiểu vẫn là instant vector.

### Bước 3 — Quan sát range vector

```promql
up{job="api"}[5m]
```

**Câu hỏi:** Có bao nhiêu samples trên mỗi series? **Đáp án:** tùy lịch scrape và các mẫu thực tế nằm trong cửa sổ; không cố định. Đây là range vector.

### Bước 4 — Chuyển range vector thành instant vector

```promql
count_over_time(up{job="api"}[5m])
```

**Câu hỏi:** Hàm có đếm số target không? **Đáp án:** không. Nó trả số **samples trong 5 phút của mỗi series**, nên kết quả vẫn mang nhãn series tương ứng. Để đếm số target đang hiện diện, dùng `count(up{job="api"})`.

### Bước 5 — Chọn đúng hàm cho Counter

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Đáp án:** `http_requests_total[5m]` là range vector; `rate` trả instant vector tốc độ/giây từng series; `sum by(job)` trả instant vector tổng tốc độ theo job.

### Bước 6 — Xem sự khác nhau giữa filter và bool

```promql
up{job="api"} == 0

up{job="api"} == bool 0
```

**Câu hỏi:** Vì sao kết quả khác nhau? **Đáp án:** biểu thức đầu lọc chỉ target hiện đang có `up=0`; biểu thức sau trả `1` cho điều kiện đúng và `0` cho điều kiện sai trên các target còn hiện diện. Không biểu thức nào tự phát hiện một target hoàn toàn không còn nằm trong discovery.

### Bước 7 — Thử subquery

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[30m:1m]
)
```

**Đáp án:** subquery tạo một dãy giá trị tốc độ theo các mốc 1 phút trong 30 phút, và `max_over_time` lấy giá trị lớn nhất theo từng series. Quan sát thời gian chạy khi số series tăng.

### Bước 8 — API instant và range

Với cùng biểu thức `sum(rate(http_requests_total[5m]))`, chạy nó một lần trong Table, sau đó trong Graph hoặc qua `query_range`. **Đáp án:** kiểu **root PromQL** vẫn là instant vector; đồ thị theo thời gian được tạo bằng việc đánh giá nó tại nhiều bước.

## 18. Bài tập tổng hợp và đáp án

### Bài A — Xác định kiểu từng biểu thức

| Biểu thức | Đáp án |
| --- | --- |
| `42` | Scalar |
| `"orders"` | String |
| `up{job="orders"}` | Instant vector |
| `up{job="orders"}[10m]` | Range vector |
| `rate(requests_total[5m])` | Instant vector |
| `sum(rate(requests_total[5m]))` | Instant vector, có thể chỉ một phần tử |
| `scalar(vector(42))` | Scalar |
| `vector(42)` | Instant vector một phần tử không nhãn |
| `avg_over_time(node_load1[1h])` | Instant vector |
| `rate(requests_total[5m])[1h:5m]` | Range vector do subquery |

### Bài B — Vì sao `rate` không nhận Counter instant selector?

**Đề:** Một học viên viết `rate(http_requests_total)` và nhận lỗi type mismatch.

**Đáp án:** `rate()` phải đọc **nhiều samples trong một khoảng** để ước lượng tốc độ tăng và xử lý reset. Sửa thành `rate(http_requests_total[5m])`.

### Bài C — Một con số có phải scalar?

**Đề:** `sum(up{job="orders"})` trả giá trị 3. Đây có phải scalar?

**Đáp án:** Không. Aggregation trả một **instant vector** với giá trị tổng. Nếu cần scalar, dùng `scalar(sum(up{job="orders"}))` và lưu ý có thể trả `NaN` khi đầu vào không có đúng một float element.

### Bài D — Có dữ liệu cũ nhưng query hiện tại rỗng

**Đề:** Trong 2 giờ qua, `http_requests_total` có samples, nhưng `http_requests_total{instance="old-pod"}` tại hiện tại không trả kết quả.

**Đáp án:** Series có thể đã stale, thay nhãn hoặc nằm ngoài lookback. Range query lịch sử vẫn có thể đọc samples cũ. Không xem vector rỗng bằng 0 request; kiểm tra `up`, discovery, thời điểm deploy và dữ liệu trong các cửa sổ phù hợp.

### Bài E — Vì sao `count_over_time(up[1h])` không đếm số pod?

**Đáp án:** Hàm tính **số samples của mỗi series** trong khoảng 1 giờ. Muốn đếm số targets có series `up` hiện tại, dùng `count(up{job="..."})`; muốn số targets UP dùng `sum(up{job="..."})` hoặc `count(up{job="..."} == 1)`, với điều kiện mẫu và label phù hợp.

### Bài F — Range query và range vector

**Đề:** Grafana vẽ `rate(requests_total[5m])` trong 24 giờ bằng `query_range`. Kiểu root expression là gì?

**Đáp án:** **Instant vector**. `query_range` đánh giá biểu thức tại nhiều timestamps và trả dữ liệu để vẽ nhiều điểm. Range vector chỉ là đầu vào của `rate()` trong **mỗi** lần đánh giá.

### Bài G — Native histogram thay đổi kiểu biểu thức ra sao?

**Đáp án:** Không thêm một kiểu biểu thức mới. `metric_native[5m]` vẫn là **range vector**, nhưng có thể chứa **histogram samples**. `rate(metric_native[5m])` vẫn trả **instant vector**, có thể mang histogram samples. `histogram_avg(...)` trên các histogram hợp lệ trả instant vector với giá trị float.

### Bài H — Dùng string trong biểu thức nào?

**Đề:** Chọn giữa `sum("http_requests_total")` và `label_replace(up, "service", "api", "job", ".*")`.

**Đáp án:** Biểu thức đầu sai kiểu vì `sum` cần instant vector. Biểu thức sau sử dụng các **string arguments** hợp lệ và trả về một **instant vector** đã được xử lý nhãn. Việc nó thay nhãn có thể ảnh hưởng cách nhóm series, nên không dùng tùy tiện để làm sai danh tính nguồn.

## 19. Checklist ghi nhớ trước khi viết PromQL

1. Biểu thức đang trả **scalar, string, instant vector hay range vector**?
2. Có phân biệt **kiểu biểu thức** với **loại metric Counter/Gauge/Histogram/Summary** chưa?
3. Với một selector, đây là **một sample/series** hay **nhiều samples/series trong cửa sổ**?
4. Hàm đang dùng yêu cầu kiểu gì? `rate`/`avg_over_time` cần range vector, `sum` cần instant vector.
5. Một kết quả có một giá trị có phải **instant vector một phần tử** chứ không phải scalar không?
6. Đã đọc ý nghĩa cửa sổ `[5m]` và đủ samples cho `rate()` chưa?
7. Có dùng `rate` đúng cho Counter và `avg_over_time`/`delta` đúng ngữ nghĩa Gauge không?
8. Có nhầm `query_range` của HTTP API với một **range vector của PromQL** không?
9. Khi dùng `offset`/`@`, đã xác định timestamp nào đang được đánh giá và chọn samples chưa?
10. Vector rỗng là **no data**, không mặc định bằng 0; đã kiểm tra scrape/discovery/staleness chưa?
11. Khi kết hợp hai instant vectors, các nhãn để **vector matching** có tương thích không?
12. Nếu dùng histogram, đã phân biệt float bucket series của classic với native histogram samples?
13. Nếu query chậm, đã ước lượng số series, độ dài range, số bước query và chi phí subquery?
14. Với recording/alerting rules và Grafana, đã kiểm tra kiểu root expression phù hợp và diễn giải giá trị đúng chưa?

**Tổng kết:** PromQL là ngôn ngữ làm việc với dữ liệu có kiểu rõ ràng. **Scalar** là một số, **string** là chuỗi, **instant vector** là tập giá trị của các series tại một thời điểm, còn **range vector** là tập dãy samples trong cửa sổ thời gian. Nắm vững những chuyển đổi phổ biến **range selector → `rate()` → instant vector → `sum()`** sẽ giúp viết đúng hầu hết truy vấn throughput, error rate và nhiều recording/alerting rules; đồng thời giảm sai sót khi xử lý staleness, histogram, cardinality và dữ liệu hiển thị trên Grafana.

### Tài liệu chính thức tham khảo

- [Prometheus – Querying basics: expression types và selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Query functions: rate, scalar, vector, over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Operators và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – HTTP API: instant query và range query](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – Data model và labels](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
