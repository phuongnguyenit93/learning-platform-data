# Cấu trúc biểu thức PromQL và cách đánh giá từng biểu thức con

## Mục tiêu bài học

PromQL (Prometheus Query Language) là ngôn ngữ truy vấn chuỗi thời gian của Prometheus. Một biểu thức có thể bắt đầu từ tên metric, lọc theo nhãn, chọn một cửa sổ thời gian, chuyển counter thành tốc độ, nhóm các series, rồi so sánh kết quả với ngưỡng. Để đọc đúng một biểu thức dài, cần hiểu **kiểu kết quả và cách đánh giá của từng biểu thức con**.

Ví dụ:

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

Biểu thức trên trông như phép chia hai tổng, nhưng kết quả cuối cùng phụ thuộc vào hàng loạt bước: selector có khớp metric thật không; cửa sổ `[5m]` có đủ sample không; `rate()` có tính đúng counter reset không; `sum by (job)` giữ nhãn nào; và hai vector của phép chia có match nhau không.

Bài học thuộc chương **PromQL cơ bản** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`. Nội dung liên hệ với scrape, nhãn, recording/alerting rules, TSDB và Grafana, nhưng trọng tâm là **cách tư duy và kiểm tra từng phần của biểu thức PromQL**.

Sau bài học, bạn có thể:

1. Nhận diện bốn kiểu dữ liệu PromQL: scalar, instant vector, range vector và string.
2. Phân tích một biểu thức thành selector, hàm, toán tử, phép tổng hợp và modifier.
3. Dự đoán kết quả trung gian theo **thời điểm đánh giá T** và tập nhãn.
4. Giải thích sự khác nhau giữa instant query, range query và range vector bên trong PromQL.
5. Hiểu khi nào phép toán giữa vector không trả kết quả vì không match nhãn, hoặc vì kiểu sample không được hỗ trợ.
6. Lần theo từng nhánh biểu thức để phát hiện lỗi query rỗng, chia cho 0, counter reset, thiếu series và cardinality.

## 1. Mô hình tư duy: PromQL là cây biểu thức có kiểu

PromQL là một ngôn ngữ biểu thức. Một truy vấn có thể được hiểu như **cây cú pháp**: các nút lá chọn dữ liệu hoặc cung cấp hằng số; các nút phía trên nhận kết quả từ nút con rồi tạo ra kết quả mới.

Ví dụ:

~~~promql
sum by (job) (rate(http_requests_total{job="api"}[5m])) > 10
~~~

Có thể hình dung bằng sơ đồ:

~~~mermaid
flowchart BT
    A["http_requests_total{job='api'}"] --> B["[5m]: range vector"]
    B --> C["rate(...): instant vector"]
    C --> D["sum by(job): instant vector"]
    E["10: scalar"] --> F["> 10: lọc instant vector"]
    D --> F
~~~

Diễn giải từng bước:

1. **Selector** tìm các series `http_requests_total` có `job="api"`.
2. **Range selector** `[5m]` lấy các sample trong khoảng 5 phút trước thời điểm đánh giá.
3. **`rate()`** biến mỗi dãy counter trong 5 phút thành một giá trị tốc độ theo giây, trả instant vector.
4. **`sum by (job)`** gộp các instance/status vào một phần tử cho mỗi `job`.
5. **`> 10`** mặc định **lọc** phần tử có giá trị không vượt 10; không chuyển thành 0/1 trừ khi dùng `bool`.

Thực thi thực tế của Prometheus có thể tối ưu, đánh giá theo khối và sử dụng storage engine; sơ đồ trên là **mô hình lý giải theo ngữ nghĩa**, không khẳng định engine luôn thực thi từng node một theo thứ tự vật lý như một vòng lặp đơn giản.

### 1.1. Mỗi nút có hai câu hỏi phải trả lời

Với mọi biểu thức con, hãy hỏi:

- **Kiểu kết quả là gì?** Scalar, instant vector, range vector hay string?
- **Nhãn và giá trị đã thay đổi thế nào?** Bao nhiêu series còn lại, giá trị có đổi đơn vị, bộ nhãn nào được giữ hoặc bị bỏ?

Đây là hai câu hỏi quan trọng hơn việc học thuộc riêng lẻ cú pháp từng hàm.

## 2. Bốn kiểu dữ liệu trong PromQL

| Kiểu | Khái niệm | Ví dụ biểu thức | Dùng cho |
|---|---|---|---|
| **Scalar** | Một số thực dấu phẩy động | `5`, `0.95`, `time()` | Hằng số, ngưỡng, tham số hàm |
| **Instant vector** | Một tập series; mỗi series đóng góp một sample tại thời điểm đánh giá về mặt ngữ nghĩa | `up`, `rate(http_requests_total[5m])` | Lọc, so sánh, tổng hợp và đồ thị |
| **Range vector** | Một tập series, mỗi series có một dãy sample trong cửa sổ thời gian | `http_requests_total[5m]` | Đầu vào cho `rate()`, `increase()`, `avg_over_time()`... |
| **String** | Giá trị chuỗi | `"payment-api"` | Kiểu trong ngôn ngữ; hầu như không dùng làm kết quả truy vấn thông thường |

PromQL hiện đại có thể chứa **float samples** và **native histogram samples** trong vector. Kiểu **instant vector** không đồng nghĩa mọi phần tử đều là số float; một instant vector native histogram có sample cấu trúc. Các hàm/toán tử có thể chỉ hỗ trợ một số kiểu sample và bỏ qua/loại phần tử không phù hợp với warning/info annotation.

### 2.1. Scalar khác instant vector một phần tử

~~~promql
5
~~~

Đây là **scalar**. Còn:

~~~promql
vector(5)
~~~

Là **instant vector có một phần tử** mang giá trị 5 và không có nhãn.

Sự khác biệt quan trọng vì nhiều toán tử/hàm chấp nhận instant vector chứ không chấp nhận scalar, hoặc ngược lại. Ví dụ:

~~~promql
up > 0
~~~

So sánh instant vector `up` với scalar `0`, kết quả là instant vector đã lọc.

~~~promql
5 > bool 3
~~~

Đây là phép so sánh scalar với scalar có `bool`, trả giá trị scalar `1`. Với **so sánh hai scalar**, PromQL yêu cầu dùng `bool`.

~~~promql
scalar(vector(5))
~~~

Trả scalar `5` vì vector đầu vào có đúng một phần tử float. Nhưng `scalar(up)` thường trả NaN khi `up` có nhiều target, bởi `scalar()` yêu cầu một phần tử thích hợp duy nhất.

### 2.2. Instant vector là tập có nhãn, không phải một số

Ví dụ tại thời điểm T:

~~~text
up{job="api",instance="a:9090"} 1
up{job="api",instance="b:9090"} 0
up{job="database",instance="db:9187"} 1
~~~

Query:

~~~promql
up{job="api"}
~~~

Trả **hai phần tử**, mỗi phần tử có bộ nhãn và giá trị riêng.

Query:

~~~promql
sum by (job) (up{job="api"})
~~~

Trả **một phần tử** mang nhãn `job="api"` và giá trị `1 + 0 = 1`. Đây vẫn là **instant vector**, không tự biến thành scalar vì chỉ còn một phần tử.

### 2.3. Range vector là tập các cửa sổ dữ liệu

Giả sử:

~~~text
http_requests_total{instance="a"}:
T-4m = 100
T-3m = 130
T-2m = 160
T-1m = 190
T    = 220
~~~

Selector:

~~~promql
http_requests_total[5m]
~~~

Tại T, trả **range vector** chứa nhiều sample của từng series trong cửa sổ. Hàm:

~~~promql
rate(http_requests_total[5m])
~~~

Nhận range vector và trả **instant vector** với tốc độ tăng trung bình mỗi giây cho từng series. Trong dữ liệu lý tưởng như ví dụ, tốc độ xấp xỉ `0.5 request/s`, nhưng tính toán Prometheus còn xét việc ngoại suy tới biên cửa sổ và counter reset.

**Chú ý:** `http_requests_total[5m]` là range selector vì nối trực tiếp với metric selector. Nó khác `(sum by (job) (up))[5m:]` là một **subquery**, sẽ học ở phần sau.

## 3. Cấu trúc một selector

### 3.1. Metric name và các label matchers

~~~promql
http_requests_total{job="payment-api",method="POST",code=~"5.."}
~~~

Bốn toán tử lọc nhãn:

| Cú pháp | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Giá trị nhãn bằng chuỗi | `job="payment-api"` |
| `!=` | Giá trị nhãn khác chuỗi | `environment!="dev"` |
| `=~` | Khớp regex RE2 | `code=~"5.."` |
| `!~` | Không khớp regex RE2 | `method!~"GET|HEAD"` |

Nhiều matcher trong cùng bộ `{...}` kết hợp theo logic **AND**. Regex label matching được neo toàn chuỗi theo mặc định. Do đó `code=~"5.."` có thể khớp các mã ba ký tự như `500`, `502`; không phải lệnh tìm chuỗi con tùy ý.

Lưu ý: một matcher có thể khớp **giá trị nhãn rỗng**, kể cả series không có nhãn ấy. Ví dụ `job!="payment-api"` có thể nhận những series không mang `job`, tùy các điều kiện còn lại. Cần dùng selector chính xác khi xây dashboard hoặc alert nhạy cảm.

### 3.2. Chọn metric bằng __name__

Tên metric được Prometheus xử lý như một nhãn đặc biệt `__name__`. Hai biểu thức có ý nghĩa tương đương về metric name trong nhiều trường hợp:

~~~promql
http_requests_total{job="payment-api"}
~~~

~~~promql
{__name__="http_requests_total",job="payment-api"}
~~~

Có thể dùng regex trên `__name__`:

~~~promql
{__name__=~"http_requests_.*",job="payment-api"}
~~~

Nhưng selector regex rộng có thể mở ra hàng nghìn series; nên thu hẹp phạm vi hoặc dùng tên metric cụ thể khi có thể.

PromQL không chấp nhận một vector selector **chỉ chứa matcher có thể khớp chuỗi rỗng** mà không có yếu tố ràng buộc khác. Ví dụ `{job=~".*"}` không phải selector có ý nghĩa hợp lệ để chọn mọi series; cần ít nhất một matcher không khớp giá trị rỗng (hoặc metric name xác định).

### 3.3. Đường đi từ selector đến dữ liệu

~~~mermaid
flowchart LR
    S["Selector metric + labels"] --> IDX["TSDB index: tìm series khớp"]
    IDX --> T["Chọn sample cho thời điểm T hoặc cửa sổ"]
    T --> R["Instant vector / range vector"]
    R --> F["Functions, aggregation, operators"]
~~~

Một selector không trực tiếp “cộng tất cả giá trị” hoặc “lấy lịch sử 5 phút” nếu không có phần cú pháp tương ứng. Sự có mặt của tên metric chỉ tạo điều kiện **tìm các series**, còn `[5m]` và toán tử/hàm quyết định cách xử lý dữ liệu.

## 4. Thời điểm đánh giá T: nền tảng của mọi biểu thức con

### 4.1. Instant query

Với API:

~~~text
GET /api/v1/query?query=up&time=...
~~~

Prometheus đánh giá biểu thức tại **một thời điểm T**. Nếu không cung cấp `time`, server dùng thời điểm mặc định khi nhận query (có thể xem như “bây giờ”).

Ở thời điểm T, một **instant vector selector** thường chọn sample mới nhất hợp lệ **không nằm sau T**, trong khoảng **lookback delta**. Lookback mặc định của Prometheus là **5 phút**, nhưng có thể cấu hình khác. Điều này giải thích vì sao query tại T không nhất thiết chọn một sample thực sự được thu đúng T.

Ví dụ scrape ở 12:00:00, 12:00:15, 12:00:30; query tại 12:00:37 thường nhận sample 12:00:30 nếu series còn hợp lệ và nằm trong lookback. **Giá trị được trả không phải phép nội suy giữa hai sample** theo mặc định.

### 4.2. Range query là nhiều lần instant query

API:

~~~text
GET /api/v1/query_range?query=up&start=...&end=...&step=...
~~~

Đánh giá **cùng một biểu thức** tại nhiều thời điểm T₀, T₁, T₂... cách nhau `step`. Ví dụ:

~~~text
start = 12:00
end   = 12:05
step  = 1m

T₀=12:00, T₁=12:01, T₂=12:02, T₃=12:03, T₄=12:04, T₅=12:05
~~~

Mỗi bước có lựa chọn sample, cửa sổ `[5m]` và phép tính riêng. Dữ liệu **được lấy gần T của từng bước**, không phải Prometheus tự tính một con số tại thời điểm query rồi dán lặp lên tất cả điểm trên đồ thị.

Một điểm rất dễ nhầm:

- **Range vector trong PromQL** là kiểu dữ liệu nội bộ do selector `metric[5m]` hoặc subquery tạo ra.
- **Range query của HTTP API/Grafana** là cách đánh giá một biểu thức tại **nhiều timestamp**, thường trả dữ liệu dạng **matrix** trong response API.
- Một range query **không** có nghĩa root expression phải là range vector. Trên thực tế, root của query_range cần là **scalar hoặc instant vector**; muốn vẽ `rate(metric[5m])`, phần `[5m]` chỉ là input của `rate()` ở mỗi điểm.

### 4.3. Lookback và staleness

Giả sử target đã từng xuất `queue_depth{queue="payments"}=5` rồi bị xóa khỏi discovery hoặc metric không còn được xuất. Khi Prometheus đánh dấu series **stale**, instant query sau thời điểm stale **không** nhận lại giá trị cuối như một sample mới.

Bảng phân biệt:

| Trạng thái | Kết quả có thể thấy | Ý nghĩa |
|---|---|---|
| Sample bằng `0` | Có phần tử, value bằng 0 | Có dữ liệu đo và giá trị bằng 0 |
| Không có sample phù hợp | Vector không có phần tử | Missing hoặc selector không khớp |
| Stale marker | Series bị loại khỏi instant query sau mốc stale | Series đã biến mất theo cách Prometheus theo dõi |
| Sample `NaN` | Có sample nhưng giá trị không xác định | Không đồng nghĩa missing/stale |
| `up=0` | Series scrape health có giá trị 0 | Scrape target đã phát hiện nhưng thất bại |

Với exporter tự đặt timestamp, quy tắc staleness có ngoại lệ và tùy cấu hình `track_timestamps_staleness`. Không coi khoảng lookback 5 phút là lời hứa “giữ mãi giá trị cuối” bất kể tình huống.

### 4.4. Range selector chọn khoảng thời gian, không phải số sample cố định

~~~promql
http_requests_total[5m]
~~~

Chọn sample trong khoảng **(T−5m, T]**. Nếu scrape mỗi 15 giây và đều đặn, có thể có khoảng 20 sample trong 5 phút; nhưng missing scrapes, timestamps, staleness, downsampling hoặc thay đổi scrape interval có thể khiến số lượng thực khác dự kiến.

Số sample trong cửa sổ:

~~~promql
count_over_time(up{job="payment-api"}[5m])
~~~

Đây là **số mẫu của series trong cửa sổ**, không phải số HTTP request. Cùng `[5m]` với các series khác nhau có thể chứa số điểm khác nhau.

## 5. Từ phép chọn đến hàm: kiểu vào và kiểu ra

Trong PromQL, hàm có hợp đồng về **kiểu tham số** và **kiểu kết quả**. Hãy đọc nó như pipeline.

| Biểu thức con | Kiểu vào | Kiểu ra | Diễn giải |
|---|---|---|---|
| `up{job="api"}` | Selector tại T | Instant vector | Một trạng thái scrape/target |
| `up{job="api"}[5m]` | Series trong cửa sổ | Range vector | Dãy trạng thái scrape/target |
| `avg_over_time(up[5m])` | Range vector | Instant vector | Tỷ lệ các scrape thành công đã quan sát |
| `http_requests_total[5m]` | Series trong cửa sổ | Range vector | Dãy counter |
| `rate(http_requests_total[5m])` | Range vector | Instant vector | Tốc độ counter/giây |
| `sum by(job)(rate(...))` | Instant vector | Instant vector | Gộp theo job |
| `histogram_count(rate(native_histogram[5m]))` | Instant vector histogram | Instant vector float | Tốc độ số quan sát/giây |
| `time()` | Không có input series | Scalar | Unix time của mốc đánh giá T |
| `vector(time())` | Scalar | Instant vector | Một sample có giá trị T |

### 5.1. Hàm rate phải nhận range vector của counter

~~~promql
rate(http_requests_total{job="api"}[5m])
~~~

Đường đi:

~~~text
selector metric → range vector 5m → rate() → instant vector có đơn vị request/s
~~~

Hàm `rate()` xử lý counter reset và có thể ngoại suy theo biên cửa sổ. Vì thế không thể luôn lấy đúng “(giá trị cuối − giá trị đầu)/300” khi scrape không khớp biên hoặc counter bị reset.

Không dùng `rate()` với gauge như `node_memory_MemAvailable_bytes` chỉ vì muốn có “trung bình memory”. Với gauge, ví dụ:

~~~promql
avg_over_time(node_memory_MemAvailable_bytes[5m])
~~~

Là trung bình giá trị các sample được thu trong 5 phút. Đơn vị đầu ra vẫn là **bytes**, không phải bytes/s.

### 5.2. Hàm/histogram phải tương thích kiểu sample

Native histogram có thể được lưu như một sample có cấu trúc; classic histogram lại được xuất thành các series float `_bucket`, `_sum`, `_count`.

Ví dụ với **native histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Với **classic histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Ở classic histogram, cần giữ `le` trong bước tổng hợp bucket. Ở native histogram, bucket nằm trong sample cấu trúc nên không cần nhóm theo `le`. Một số operator/hàm chỉ hỗ trợ float samples; khi gặp histogram samples có thể bỏ qua phần tử hoặc trả cảnh báo/chú giải. Đọc query warnings khi dữ liệu mới bị bỏ sau migration.

## 6. Toán tử và thứ tự ưu tiên: dấu ngoặc quyết định kết quả

Một biểu thức PromQL gồm toán tử số học, so sánh và tập hợp. Không có dấu ngoặc, PromQL dùng **thứ tự ưu tiên** của toán tử.

| Độ ưu tiên (cao → thấp) | Toán tử | Chức năng |
|---|---|---|
| 1 | `^` | Lũy thừa |
| 2 | `*`, `/`, `%`, `atan2` | Nhân, chia, chia lấy dư, lượng giác |
| 3 | `+`, `-` | Cộng, trừ |
| 4 | `==`, `!=`, `<`, `<=`, `>`, `>=` | So sánh |
| 5 | `and`, `unless` | Giao và hiệu tập |
| 6 | `or` | Hợp tập |

Các toán tử cùng độ ưu tiên thường kết hợp **từ trái sang phải**, ngoại trừ `^` là **kết hợp từ phải sang trái**:

~~~promql
2 + 3 * 4
# 14, vì phép nhân thực hiện trước phép cộng.
~~~

~~~promql
(2 + 3) * 4
# 20.
~~~

~~~promql
2 ^ 3 ^ 2
# 512, vì tương đương 2 ^ (3 ^ 2).
~~~

Trong truy vấn production, dùng **ngoặc** cho các khối khác nhau (numerator, denominator, điều kiện traffic, mask điều kiện) ngay cả khi bạn biết thứ tự ưu tiên. Ngoặc giúp người review không phải đoán ranh giới biểu thức con.

### 6.1. Phép số học vector với scalar

Với:

~~~text
cpu_usage_ratio{instance="a"} 0.65
cpu_usage_ratio{instance="b"} 0.80
~~~

Query:

~~~promql
cpu_usage_ratio * 100
~~~

Trả instant vector có giá trị 65 và 80, vẫn theo từng series; đơn vị lúc này là **phần trăm** nếu metric đầu vào là tỷ lệ 0–1. Prometheus không tự cập nhật HELP/unit metadata trong dashboard chỉ vì bạn nhân 100; người viết panel phải đặt đơn vị phù hợp.

### 6.2. So sánh mặc định là filter, không phải phép tạo số Boolean

~~~promql
up{job="api"} == 1
~~~

Mặc định, chỉ giữ những series `up` có giá trị 1. Các target `up=0` **biến khỏi kết quả**, không được hiển thị với 0 như một số liệu.

~~~promql
up{job="api"} == bool 1
~~~

Với `bool`, những series `up` có sample hợp lệ được trả về với **giá trị 1 nếu điều kiện đúng và 0 nếu sai**. Không có series `up` thì không có phần tử kết quả tương ứng; `bool` không tự sinh phần tử cho target đã biến khỏi discovery.

Vì vậy, rule alert:

~~~promql
up{job="api"} == 0
~~~

Là hợp lý để chọn các target scrape lỗi. Nhưng dùng trực tiếp:

~~~promql
up{job="api"} == bool 0
~~~

làm biểu thức alert sẽ giữ cả những target bình thường với giá trị 0, và Alertmanager vẫn có thể coi đó là alert instance **vì phần tử tồn tại trong vector**, không phải vì value khác 0. Muốn dùng `bool` làm điều kiện, phải lọc kết quả tiếp.

### 6.3. Toán tử tập hợp dựa vào sự hiện diện của phần tử

Ba toán tử:

- `and`: giữ phần tử từ vector bên trái nếu tìm thấy phần tử bên phải **match nhãn**.
- `or`: giữ các phần tử bên trái và thêm những phần tử bên phải không có cặp match.
- `unless`: giữ phần tử bên trái **không** tìm được cặp match bên phải.

Ví dụ chỉ giữ tỷ lệ lỗi của những job có lưu lượng lớn:

~~~promql
(
  sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (job) (rate(http_requests_total[5m]))
)
and on (job)
(
  sum by (job) (rate(http_requests_total[5m])) > 10
)
~~~

Ở vế phải, `> 10` là filter; vế `and` giữ tỷ lệ lỗi của job có phần tử match. **Giá trị của vế trái được giữ nguyên**, không nhân với một Boolean.

Tránh hiểu `and` như toán tử logic scalar truyền thống. PromQL `and/or/unless` vận hành trên **tập phần tử vector theo nhãn**, không đơn thuần trên mọi giá trị số khác 0.

## 7. Vector matching: tại sao một phép chia hợp lệ có thể trả rỗng?

Phép toán giữa **hai instant vectors** đòi hỏi một quy tắc **ghép phần tử theo tập nhãn**. Mặc định, Prometheus tìm cặp có các nhãn/giá trị tương ứng trùng nhau theo quy tắc matching. Nếu không ghép được phần tử ở vế phải, phần tử ở vế trái thường không còn trong kết quả của phép toán số học/so sánh.

### 7.1. Ví dụ: một vector có thêm nhãn code

Giả sử hai biểu thức con trả kết quả:

~~~text
# Vế A: tốc độ HTTP 5xx theo method và code.
{method="GET",code="500"} 2
{method="POST",code="503"} 1

# Vế B: tốc độ toàn bộ request theo method.
{method="GET"} 100
{method="POST"} 50
~~~

Nếu viết:

~~~promql
A / B
~~~

theo nghĩa thay A/B bằng những biểu thức thật, các phần tử không match khi vế trái có nhãn `code` mà vế phải không có. Kết quả có thể là **vector rỗng**, không phải PromQL tự hiểu “join theo method”.

Giải pháp một-một nếu mỗi `method` chỉ có tối đa một phần tử vế A là:

~~~promql
A / ignoring(code) B
~~~

Khi đó vế A với `method="GET"` ghép vế B GET, và tương tự với POST. Lưu ý `A` và `B` ở đây là **tên gọi kết quả trung gian để giải thích**, không phải tên biến PromQL có thể sử dụng trực tiếp trong query.

### 7.2. on và ignoring

Hai modifier phổ biến:

| Modifier | Ý nghĩa | Khi dùng |
|---|---|---|
| `on(job, instance)` | Chỉ xét các nhãn được liệt kê khi match | Hai vector có nhiều nhãn khác nhau nhưng cùng định danh target |
| `ignoring(code)` | Bỏ qua nhãn `code` khi match | Một phía có thêm nhãn mã lỗi |
| Không có modifier | Ghép theo tập nhãn mặc định | Hai vector đã có cùng bộ nhãn sau aggregation |

Ví dụ thực tế:

~~~promql
http_requests_total{code="500"}
/
ignoring(code)
http_requests_total{code="200"}
~~~

Không phải công thức tỷ lệ lỗi đúng: dù ghép được, đây là phép chia hai **counter tích lũy** cho hai status, không phải rate của error/all traffic. Hãy tính `rate()` và tổng hợp theo đúng ngữ nghĩa trước.

### 7.3. Cardinality trong vector matching

Một-một mặc định yêu cầu cặp match duy nhất cho các toán tử số học/so sánh. Khi nhiều series ở một phía tương ứng một series phía còn lại, PromQL có các modifier `group_left` và `group_right`.

Ví dụ hai biểu thức con:

~~~text
# Vế trái: lỗi theo service + code
{service="checkout",code="500"} 5
{service="checkout",code="503"} 2

# Vế phải: tổng request theo service
{service="checkout"} 100
~~~

Nếu muốn chia mỗi mã lỗi cho tổng theo service:

~~~promql
A / on(service) group_left B
~~~

`group_left` cho phép **nhiều phần tử vế trái** ghép với **một phần tử vế phải** theo `service`. Kết quả tương ứng 5% cho 500 và 2% cho 503. Ở đây vẫn dùng A/B như **biến khái niệm**, không phải cú pháp tên biến trong PromQL.

Một query chạy được, nếu metric `http_requests_total` có nhãn `service` và `code`:

~~~promql
sum by (service, code) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
on (service) group_left
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Cần nhớ:

- `group_left`: vế trái có nhiều series hơn cho cùng khóa matching.
- `group_right`: vế phải có nhiều series hơn.
- `group_left(label_from_one_side)` có thể mang thêm nhãn từ phía **một** sang kết quả; phải tránh collision.
- Match nhiều-nhiều không hợp lệ đối với các phép toán cần cặp kết quả duy nhất; operator có thể báo lỗi many-to-many matching.
- Toán tử tập `and/or/unless` có cơ chế matching theo tập và **không** dùng group modifiers.

**Ưu tiên đơn giản hóa:** nhiều truy vấn không cần `group_left` nếu bạn có thể **aggregate hai phía đến cùng bộ nhãn** trước khi chia. Học cách xác định labels của biểu thức con sẽ giúp tránh rất nhiều lỗi matching.

### 7.4. Không match khác chia cho 0

Hai hiện tượng có bề ngoài giống nhau trên dashboard nhưng nguyên nhân khác:

| Hiện tượng | Điều gì xảy ra? | Cách kiểm tra |
|---|---|---|
| Hai vector không match nhãn | Không tạo phần tử kết quả cho cặp không có match | Chạy từng vế độc lập, so label sets |
| Mẫu số là `0` nhưng có phần tử match | Phép chia float tuân IEEE 754; `0/0` cho NaN, số dương/0 có thể cho `+Inf` | Xem mẫu số, kiểm tra `>0` |
| Mẫu số không có series | Thường không có phần tử kết quả | Dùng `absent()` và kiểm tra selector/discovery |
| Một phía bị filter | Phần tử đã bị bỏ trước khi đến phép chia | Tạm bỏ phép so sánh/filter để xem vector gốc |

## 8. Aggregation: biến nhiều series thành ít series

PromQL hỗ trợ các phép tổng hợp như `sum`, `avg`, `min`, `max`, `count`, `topk` và nhiều hàm khác. Tập nhãn của output phụ thuộc `by` hoặc `without`.

Ví dụ input:

~~~text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
up{job="db",instance="c"} 1
~~~

| Biểu thức | Kết quả và kiểu |
|---|---|
| `sum(up)` | Instant vector **một phần tử không có nhãn**, value 2 |
| `sum by(job)(up)` | Instant vector: `{job="api"}=1` và `{job="db"}=1` |
| `count by(job)(up)` | Instant vector: `{job="api"}=2` và `{job="db"}=1` |
| `avg by(job)(up)` | Instant vector: `{job="api"}=0.5`, `{job="db"}=1` |
| `sum without(instance)(up)` | Với input minh họa, cho các nhóm theo `job` như sum by(job) |

`sum by(job)` chỉ giữ nhãn `job` trong kết quả (khi phù hợp). `sum without(instance)` giữ **mọi nhãn khác ngoài instance**, nên không luôn tương đương `sum by(job)` nếu input còn thêm các nhãn như `cluster` hoặc `environment`.

### 8.1. rate trước, sum sau

Đối với counter:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

Là cách chuẩn: `rate()` tính riêng từng series, có thể phát hiện counter reset trước khi gộp.

**Không nên** tổng hợp counter tích lũy rồi mới tính rate như cách thay thế tự động:

~~~promql
# Không phải thiết kế tương đương an toàn.
rate(
  (sum by (job) (http_requests_total))[5m:1m]
)
~~~

Biểu thức thứ hai dùng subquery để tạo dãy tổng counter theo job rồi tính `rate()`. Nếu một instance reset trong khi instance khác vẫn tăng, tổng sau aggregation có thể che reset hoặc tạo biến động giả. Ngoài ra, subquery có chi phí thực thi riêng. Với counter, **rate trước khi aggregation** là nguyên tắc vận hành quan trọng.

### 8.2. count là số series, không phải tổng số sự kiện

~~~promql
count(http_requests_total{job="api"})
~~~

Trả số **phần tử instant vector** khớp selector, không phải số request.

~~~promql
sum(increase(http_requests_total{job="api"}[5m]))
~~~

Ước lượng số request tăng trong 5 phút, sau khi xử lý reset từng counter, nếu metric contract thực sự đếm request.

Đây là hai đại lượng hoàn toàn khác nhau. Nhầm `count(metric)` với `sum(metric)` hoặc `increase(metric[...])` có thể dẫn đến số liệu kinh doanh sai.

## 9. Đi từ dưới lên: phân tích đầy đủ một biểu thức tỷ lệ lỗi

Đây là ví dụ tổng hợp của bài. Giả sử metric contract định nghĩa:

- `http_requests_total` là **counter** tăng mỗi khi xử lý một HTTP request.
- Nhãn `job` là nhóm ứng dụng cần tổng hợp.
- Nhãn `instance` phân biệt replica.
- Nhãn `code` là mã HTTP dạng chuỗi ba ký tự.
- Các series tồn tại và có đủ sample trong 5 phút.

Cần tính **tỷ lệ HTTP 5xx trong 5 phút** theo job, dùng làm input cho dashboard/alert.

### 9.1. Biểu thức mục tiêu

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

### 9.2. Cây biểu thức

~~~mermaid
flowchart BT
    A["http_requests_total có code=~'5..'"] --> B["[5m]"]
    B --> C["rate(...) của lỗi"]
    C --> D["sum by(job): numerator"]
    E["http_requests_total của payment-api"] --> F["[5m]"]
    F --> G["rate(...) của tất cả request"]
    G --> H["sum by(job): denominator"]
    D --> I["/ : ghép vector và chia"]
    H --> I
    I --> J["Tỷ lệ lỗi: instant vector"]
~~~

### 9.3. Dữ liệu trung gian giả định

Giả sử tại T, biểu thức `rate(http_requests_total[5m])` đã trả bốn series sau. Đây là **số liệu trung gian minh họa** để học cách kết hợp; không phải kết quả thực đo từ endpoint:

| `job` | `instance` | `code` | Tốc độ request, lần/giây |
|---|---|---|---:|
| payment-api | a | 200 | 1.0 |
| payment-api | a | 500 | 0.1 |
| payment-api | b | 200 | 0.6 |
| payment-api | b | 503 | 0.1 |

**Bước 1 — Chọn lỗi:** Selector `code=~"5.."` chỉ giữ hai series lỗi 500 và 503. Sau `rate()`, giá trị lần lượt là `0.1` và `0.1`.

**Bước 2 — Tổng lỗi theo job:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
~~~

Kết quả:

~~~text
{job="payment-api"} 0.2
~~~

Kiểu: **instant vector**. Đơn vị: **request lỗi/giây**. Hai nhãn `instance` và `code` bị bỏ sau aggregation.

**Bước 3 — Tổng mọi request theo job:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

Kết quả:

~~~text
{job="payment-api"} 1.8
~~~

Kiểu: **instant vector**. Đơn vị: **request/giây**. Con số 1.8 là tổng 1.0 + 0.1 + 0.6 + 0.1.

**Bước 4 — Chia hai vector:** Cả hai có cùng bộ nhãn `{job="payment-api"}`, nên mặc định ghép được với nhau:

\[
\mathrm{error\_ratio}=\frac{0.2}{1.8}\approx0.1111=11.11\%.
\]

Output là **instant vector** có một phần tử, không phải scalar:

~~~text
{job="payment-api"} 0.111111...
~~~

**Bước 5 — Áp điều kiện cảnh báo:** Nếu muốn phát hiện tỷ lệ lỗi >5%:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
  )
  /
  sum by (job) (
    rate(http_requests_total{job="payment-api"}[5m])
  )
) > 0.05
~~~

Vì 11,11% >5%, phần tử được **giữ lại với giá trị tỷ lệ gốc** ≈0.1111. Nếu điều kiện không thỏa, vector kết quả không có phần tử cho job đó.

### 9.4. Đọc đơn vị sau mỗi bước

| Biểu thức con | Đơn vị | Kiểu |
|---|---|---|
| `http_requests_total` | Request tích lũy | Instant vector |
| `http_requests_total[5m]` | Dãy giá trị counter | Range vector |
| `rate(http_requests_total[5m])` | Request/giây | Instant vector |
| `sum by(job)(rate(...))` | Request/giây theo job | Instant vector |
| `error_rate / total_rate` | Tỷ lệ không đơn vị, 0–1 trong dữ liệu hợp lệ | Instant vector |
| `ratio * 100` | Phần trăm | Instant vector |
| `ratio > 0.05` | Lọc các job vượt 5% | Instant vector |

Hãy ghi **đơn vị** khi review một truy vấn. Một phép chia giữa dữ liệu tích lũy không tương đương phép chia giữa tốc độ trong cửa sổ; nhiều lỗi biểu đồ bắt đầu từ bước quên xác định đơn vị.

### 9.5. Thêm điều kiện đủ lưu lượng

Nếu service gần như không có request, `rate()` có thể rất nhỏ, hoặc tử/mẫu số cùng 0. Khi mẫu số =0, tỷ lệ có thể tạo NaN nếu cả hai có phần tử giá trị 0. Giải pháp là **chỉ hiển thị hoặc cảnh báo khi có đủ lưu lượng**.

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
  )
  /
  sum by (job) (
    rate(http_requests_total{job="payment-api"}[5m])
  )
)
and on (job)
(
  sum by (job) (
    rate(http_requests_total{job="payment-api"}[5m])
  ) > 0.5
)
~~~

Tư duy theo biểu thức con:

1. Vế trái tính tỷ lệ theo job.
2. Vế phải chọn những job có lưu lượng **hơn 0,5 request/giây**.
3. `and on(job)` giữ tỷ lệ của những job match; không nhân/chuyển đổi giá trị tỷ lệ.
4. Nếu không có đủ lưu lượng, output không có phần tử thay vì giả định tỷ lệ lỗi =0.

Ngưỡng 0,5 req/s chỉ là **ví dụ**. Trong production, nên chọn theo lưu lượng và độ tin cậy thống kê của SLO. Cũng có thể yêu cầu số request tối thiểu trong 10 phút bằng `increase()` nếu phù hợp ngữ nghĩa.

### 9.6. Khi numerator không có series nhưng denominator có

Giả sử instrumentation **chỉ tạo counter `code="500"` sau lỗi đầu tiên**. Nếu service chưa từng gặp lỗi và chưa xuất series lỗi, selector `{code=~"5.."}` có thể trả **vector rỗng**. Khi đó:

- Vế numerator không có phần tử.
- Vế denominator vẫn có phần tử.
- Phép chia hai vector có thể không trả phần tử cho job dù logic nghiệp vụ muốn xem tỷ lệ lỗi 0%.

Không nên giải quyết bằng cách “thêm `or vector(0)`” mù quáng, vì phần tử không nhãn do `vector(0)` tạo ra có thể không ghép như mong muốn với `{job="payment-api"}` và có nguy cơ che scrape failure.

Giải pháp bền vững là **instrument các chiều cần thiết ngay từ đầu**, hoặc xây fallback có kiểm tra sự hiện diện/lưu lượng phù hợp với bộ nhãn. Ví dụ khi muốn coi **không có lỗi** là 0 nhưng vẫn yêu cầu tổng request có mặt:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
  )
  or on (job)
  (
    0 * sum by (job) (
      rate(http_requests_total{job="payment-api"}[5m])
    )
  )
)
/
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

Vế `0 * total_rate` tạo **phần tử 0 với nhãn job** khi tổng rate có series. `or on(job)` chỉ lấy số 0 bổ sung nếu vế lỗi không có phần tử tương ứng. Nếu **cả tổng request cũng absent**, fallback không tự sinh giá trị, giúp phân biệt no data.

**Giới hạn:** Query vẫn có thể tạo NaN khi `total_rate=0`. Nên thêm điều kiện mẫu số >0 hoặc lưu lượng tối thiểu như phần trước. Không coi fallback này là giải pháp SLO toàn diện nếu sample bị thiếu vì scrape hoặc relabeling lỗi.

## 10. Offset, @ và subquery: thay đổi thời gian ở một nhánh

### 10.1. offset: dịch một selector về quá khứ

~~~promql
rate(http_requests_total{job="payment-api"}[5m] offset 1w)
~~~

Ở mỗi thời điểm đánh giá T, range selector lấy cửa sổ 5 phút **tại thời điểm T−1 tuần**. Đây là cách so sánh tốc độ hiện tại với cùng kỳ tuần trước.

So sánh:

~~~promql
sum by (job) (rate(http_requests_total{job="payment-api"}[5m]))
-
sum by (job) (rate(http_requests_total{job="payment-api"}[5m] offset 1w))
~~~

Mỗi vế là **instant vector** tại mốc T của query, nhưng nhánh thứ hai đọc dữ liệu **dịch lùi 1 tuần**.

`offset` phải được đặt **ngay sau selector** (hoặc range selector), không được tùy tiện gắn sau `sum(...)`:

~~~promql
# Đúng:
sum(http_requests_total{job="payment-api"} offset 5m)

# Sai cú pháp:
sum(http_requests_total{job="payment-api"}) offset 5m
~~~

### 10.2. @: chọn mốc thời gian cố định

~~~promql
http_requests_total{job="payment-api"} @ 1609746000
~~~

`@ 1609746000` chỉ định thời điểm bằng Unix timestamp. Với range selector:

~~~promql
rate(http_requests_total{job="payment-api"}[5m] @ 1609746000)
~~~

Phần selector được đánh giá ở mốc cố định thay vì T thay đổi theo query. `@` và `offset` có thể kết hợp; offset được tính so với mốc của `@`. Cách này hữu ích khi muốn một nhánh dùng **mốc tham chiếu** trong query, nhưng cần đọc kỹ khi vẽ range query vì nhánh cố định có thể sinh cùng giá trị tham chiếu ở nhiều bước.

### 10.3. Subquery: biến một instant-vector expression thành range vector

Thông thường, dấu `[5m]` gắn với selector. Muốn chạy **một biểu thức instant vector đã tính toán** ở nhiều thời điểm bên trong chính PromQL, dùng **subquery**:

~~~promql
(
  sum by (job) (
    rate(http_requests_total[5m])
  )
)[1h:1m]
~~~

Cú pháp khái quát:

~~~text
<instant-vector-expression>[<range>:<resolution>]
~~~

Biểu thức con `sum by(job)(rate(...))` bình thường trả **instant vector**. Modifier `[1h:1m]` yêu cầu đánh giá biểu thức ấy ở nhiều mốc cách nhau 1 phút trong 1 giờ, cho ra **range vector** chứa các giá trị đã tính.

Sau đó có thể lấy giá trị lớn nhất trong giờ:

~~~promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total[5m])
    )
  )[1h:1m]
)
~~~

Tư duy từng lớp:

1. `http_requests_total[5m]` → range vector 5 phút tại **mỗi mốc con**.
2. `rate(...)` → instant vector rate tại mỗi mốc con.
3. `sum by(job)(...)` → instant vector rate theo job tại mỗi mốc con.
4. `[1h:1m]` → range vector tập hợp kết quả của 60 phút ở độ phân giải 1 phút.
5. `max_over_time(...)` → instant vector biểu diễn rate cao nhất đã quan sát trên các mốc con của 1 giờ.

Nếu không ghi `:resolution`, Prometheus sử dụng **global evaluation interval** cho subquery theo tài liệu. Chọn resolution quá nhỏ có thể tăng số lần đánh giá và tải TSDB/CPU.

### 10.4. Subquery khác query_range của Grafana

| Khái niệm | Ý nghĩa | Kết quả trong PromQL |
|---|---|---|
| `metric[5m]` | Range selector trên một metric | Range vector |
| `(sum(rate(...)))[1h:1m]` | Subquery đánh giá biểu thức con nhiều lần | Range vector |
| HTTP `/api/v1/query_range` | Đánh giá **root expression** ở nhiều thời điểm | Một chuỗi kết quả instant-vector/scalar qua API, không đổi root thành range vector |
| Grafana step/Min interval | Điều khiển các điểm đánh giá đồ thị/API, phụ thuộc panel và cấu hình | Không phải là `[5m]` của `rate()` |

Một biểu thức có thể chứa **range selector bên trong subquery** và còn được thực thi trong một **range query bên ngoài**. Điều đó không mâu thuẫn: mỗi lớp có vai trò thời gian riêng. Nhưng chi phí có thể tăng nhanh khi lồng nhiều lớp.

## 11. Thực hành kiểm tra từng biểu thức con trong Prometheus

Một câu truy vấn dài không nên được debug như một khối duy nhất. Hãy chạy lần lượt **những biểu thức nhỏ nhất có ý nghĩa**, đọc type/labels/value, rồi nối lại.

### 11.1. Quy trình sáu bước

Với biểu thức tỷ lệ lỗi 5xx ở phần 9:

**Bước A — Kiểm tra dữ liệu nguồn tồn tại:**

~~~promql
http_requests_total{job="payment-api"}
~~~

Xem metric name, nhãn `job`, `instance`, `code`, số series và trạng thái scrape. Nếu không có series, kiểm tra `up`, relabeling, tên metric và discovery trước khi sửa công thức.

**Bước B — Kiểm tra range vector có đủ mẫu:**

~~~promql
count_over_time(
  http_requests_total{job="payment-api"}[5m]
)
~~~

Đây là **số sample theo từng series** trong 5 phút. `rate()` cần đủ điểm để ước lượng tốc độ; một series chỉ có một sample có thể không sinh rate.

**Bước C — Kiểm tra rate của từng series:**

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
~~~

Xem có giá trị âm bất thường, series mất, reset hoặc nhãn sai không. `rate()` chỉ nên dùng với counter (bao gồm counter histogram thích hợp).

**Bước D — Kiểm tra numerator và denominator riêng:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
~~~

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

Ghi hai kết quả dưới dạng bảng **label set → value**. Nếu numerator rỗng, xác minh có series lỗi hay chưa. Nếu denominator rỗng, không được tự kết luận service không có traffic.

**Bước E — Kiểm tra phép chia và matching:** So sánh nhãn output hai vế. Cả hai đã `sum by(job)` thì có thể ghép theo `job` nếu cùng job. Nếu một vế còn `instance`, cần thiết kế lại aggregation hoặc matching có chủ đích.

**Bước F — Áp điều kiện lọc/alert:** Sau khi tỷ lệ hợp lý, mới thêm `>0.05`, `and on(job)` và ngưỡng lưu lượng. Kiểm tra thêm no-data, 0/0 và trường hợp counter reset.

### 11.2. Thử qua HTTP API

Ví dụ query instant từ máy có thể truy cập Prometheus ở `127.0.0.1:9090`:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=up{job="payment-api"}' \
  http://127.0.0.1:9090/api/v1/query
~~~

Ví dụ query range:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T02:30:00Z' \
  --data-urlencode 'step=60s' \
  http://127.0.0.1:9090/api/v1/query_range
~~~

Đây là lệnh minh họa **truy vấn**, không khẳng định máy local thực sự có Prometheus hoặc dữ liệu tại thời điểm ấy. Thay URL và khoảng thời gian cho phù hợp.

Trong JSON response, xem:

- `status`: query thành công hay thất bại ở mức API.
- `data.resultType`: `vector`, `matrix`, `scalar` hoặc `string` theo hình thức response.
- `data.result`: label sets, timestamps và values.
- `warnings`/`infos` nếu có: gợi ý kết quả bị bỏ/biến đổi do kiểu sample hoặc hành vi khác.

**Dễ nhầm:** `data.resultType="matrix"` của query_range là hình thức **kết quả API của nhiều thời điểm**, không phải tuyên bố biểu thức PromQL root là **range vector**.

### 11.3. Prometheus expression browser và Grafana

- Chạy từng subexpression trong **Table** của Prometheus expression browser để nhìn label/value hiện tại.
- Dùng **Graph** sau khi đã thu hẹp số series; truy vấn quá rộng có thể nặng và làm nhiễu kết quả.
- Trong Grafana Explore, kiểm tra data source, time range, step, biến dashboard và query inspector.
- Nếu biểu thức chạy được trong Prometheus nhưng panel trống, xem cách panel xử lý null/NaN/Inf và các filter/transformations.
- Đừng thay no-data bằng 0 để che mất một nhánh query bị absent.

## 12. Những lỗi thường gặp khi đánh giá biểu thức con

| Triệu chứng | Lỗi hoặc ngộ nhận | Cách kiểm tra/sửa |
|---|---|---|
| `rate(metric)` báo lỗi kiểu | `rate()` cần range vector | Dùng `rate(metric[5m])` với counter |
| `sum(metric[5m])` báo lỗi kiểu | `sum` tổng hợp instant vector, không nhận trực tiếp range vector | Dùng `sum(rate(metric[5m]))` hoặc hàm `*_over_time` phù hợp |
| Một biểu thức con có dữ liệu, nhưng phép chia trả rỗng | Hai vector không match nhãn hoặc bị filter | Chạy từng vế, so label sets; aggregate hoặc dùng `on/ignoring` |
| `up > 0` không hiển thị target DOWN | So sánh mặc định lọc phần tử không thỏa | Dùng `up` để xem cả hai trạng thái, hoặc `up > bool 0` để có 0/1 |
| Query alert dùng `bool` làm alert cho cả target khỏe | Alert dựa trên **sự có mặt của phần tử**, không phải value khác 0 | Dùng filter `up==0` hoặc lọc kết quả bool tiếp |
| Tỷ lệ lỗi có NaN | Có phép chia `0/0` | Chỉ tính khi mẫu số dương; không tự thay bằng 0 |
| Tỷ lệ lỗi bị absent | Numerator không có series hoặc denominator mất | Kiểm tra metric contract, presence và fallback có điều kiện |
| Số request bằng số series | Dùng `count(metric)` thay vì `increase()` | Xác định lại đại lượng, đơn vị và cửa sổ |
| `rate()` cho kết quả quá cao khi một instance restart | Gộp raw counter trước khi tính rate hoặc metric identity đổi | `rate()` trên từng series trước, sau đó `sum()` |
| Đồ thị có khoảng trống trong khi target trước đó UP | Series stale, lookback, time range, query lọc | Kiểm tra `up`, `absent`, timestamps, target discovery |
| Range query hiển thị khác instant query | Khác thời điểm đánh giá, step hoặc khoảng thời gian | Chạy instant query tại đúng T của điểm trên graph |
| Subquery rất chậm | Resolution nhỏ, range lớn, nhiều series, lồng hàm nặng | Thu hẹp selector/range, tăng resolution hợp lý, cân nhắc recording rules |
| `histogram_quantile` trả NaN hoặc mất series | Histogram không có quan sát, sai bucket/`le` hoặc không tương thích sample type | Kiểm tra `_bucket` hoặc native histogram count, warnings và kiểu sample |
| Kết quả so sánh không giống “True/False” | `>` là vector filter | Dùng `bool` khi cần 0/1, nhưng giữ logic alert dựa trên presence |
| `absent(metric)` trả rỗng | Vẫn có ít nhất một series khớp | Chọn selector chính xác hoặc dùng kiểm tra inventory/expected targets |

### 12.1. No data, zero và NaN không thay thế nhau

Giả sử `queue_depth{queue="payment"}` biến khỏi TSDB:

~~~promql
queue_depth{queue="payment"} == 0
~~~

Không báo queue bằng 0 vì **không có phần tử để so sánh**.

~~~promql
absent(queue_depth{queue="payment"})
~~~

Có thể trả một phần tử giá trị 1 khi không có series nào khớp. Đây là **kiểm tra sự tồn tại**, không phải giá trị queue thực tế.

Một giá trị sample `NaN`, nếu được ingest hoặc tạo bởi biểu thức, vẫn khác với series absent. Còn stale marker là dấu nội bộ biểu thị series không còn hiện diện, không được hiểu là sample NaN thông thường để làm phép tính.

### 12.2. Một phút thiếu dữ liệu khác với một phút có giá trị 0

Khi query_range đánh giá từng T, có thể có một mốc không tìm được sample trong lookback; mốc đó không được tự tạo thành sample 0. Đây là lý do dashboard “fill missing with zero” phải được dùng có chủ đích theo ngữ nghĩa nghiệp vụ.

Ví dụ với traffic:

- **Thực sự 0 request trong cửa sổ:** counter vẫn được xuất với giá trị không đổi và `rate()` có thể là 0.
- **Counter chưa được tạo:** selector có thể absent, `rate()` không có phần tử.
- **Scrape lỗi:** dữ liệu có thể thưa hoặc stale, ảnh hưởng đến cửa sổ rate.
- **Không còn target:** không còn series, không phải request rate = 0.

Các trường hợp này cần cảnh báo/diễn giải khác nhau.

## 13. Hiệu năng: mỗi biểu thức con đều có chi phí

PromQL không chỉ trả lời “đúng không”, mà còn tiêu tốn CPU, RAM và IO của TSDB. Độ phức tạp thường phụ thuộc vào:

- **Số series đầu vào** khớp selector.
- **Số sample trong range vector** và độ dài cửa sổ.
- **Số thời điểm đánh giá** của HTTP query_range.
- **Số lần đánh giá lồng nhau** trong subqueries.
- **Các phép grouping và vector matching** tạo nhiều tổ hợp.
- Kiểu sample: histogram có thể cần xử lý bucket và hòa giải bucket layouts.
- Retention, remote read/backend và mức đồng thời của truy vấn.

Ước lượng đơn giản về số lần đánh giá của một query_range:

\[
N_{\mathrm{steps}}\approx
\left\lfloor\frac{\mathrm{end}-\mathrm{start}}{\mathrm{step}}\right\rfloor+1.
\]

Ví dụ truy vấn 24 giờ với `step=15s` có khoảng **5.761 lần đánh giá**. Nếu mỗi điểm quét nhiều series trong `[5m]`, chi phí không nhỏ. Thêm một subquery `[1h:15s]` khiến nhiều phép tính con được thực hiện cho từng mốc đánh giá bên ngoài.

### 13.1. Chiến lược tối ưu cơ bản

1. **Thu hẹp selector bằng nhãn ổn định:** `{job="payment-api",environment="prod"}` thay vì scan mọi job khi không cần.
2. **Chọn cửa sổ phù hợp:** `[5m]`/`[10m]` cần đủ sample và phù hợp độ trễ phát hiện; quá ngắn dễ thiếu dữ liệu, quá dài có thể làm mượt mất sự cố.
3. **Aggregate đúng sớm:** sau khi tính rate riêng từng counter, gộp bằng `sum by(...)` để giảm phần tử trước các phép matching/hàm đắt.
4. **Tránh nhiều-nhiều và joins không cần thiết:** chuẩn hóa nhãn, dùng đúng `by/on/ignoring`.
5. **Không yêu cầu độ phân giải quá cao trong query_range:** step cần phù hợp cửa sổ nhìn và độ phân giải màn hình.
6. **Dùng recording rules cho phép tính lặp thường xuyên:** nếu nhiều dashboard/alert tính lại cùng một aggregation nặng.
7. **Quan sát warnings và query duration:** có thể là dấu hiệu sample type không phù hợp hoặc quá tải.

### 13.2. Recording rule là cách đặt tên cho một biểu thức con hữu ích

PromQL không có biến cục bộ như `let numerator = ...` trong cú pháp thông thường, nhưng có thể dùng **recording rule** để materialize kết quả một biểu thức được dùng lại:

~~~yaml
groups:
  - name: payment-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

Khi rules đã nạp và có dữ liệu, dashboard có thể query:

~~~promql
job:http_errors:rate5m
/
job:http_requests:rate5m
~~~

Cần kiểm tra trường hợp không có series lỗi và mẫu số bằng 0 như truy vấn gốc. Recording rule giảm số lần tính phức tạp tại thời điểm query nhưng **tạo thêm series trong TSDB** và có chu kỳ đánh giá riêng; không dùng nó để che lỗi ngữ nghĩa.

## 14. Bài tập tự kiểm tra có hướng giải

### Bài A — Xác định kiểu

Hãy xác định kiểu output của các biểu thức:

~~~promql
42
vector(42)
up{job="api"}
up{job="api"}[5m]
avg_over_time(up{job="api"}[5m])
sum by (job) (rate(http_requests_total[5m]))
~~~

**Đáp án:** Lần lượt là scalar; instant vector; instant vector; range vector; instant vector; instant vector.

### Bài B — Tính aggregation

Cho:

~~~text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
up{job="db",instance="c"} 1
~~~

Tính:

~~~promql
sum by (job) (up)
~~~

**Đáp án:** `{job="api"} 1` và `{job="db"} 1`. `sum` không giữ nhãn `instance` vì đã chọn `by(job)`.

### Bài C — Thứ tự ưu tiên

So sánh hai biểu thức:

~~~promql
2 + 3 * 4
(2 + 3) * 4
~~~

**Đáp án:** 14 và 20. Phép nhân có độ ưu tiên cao hơn phép cộng.

### Bài D — Vì sao phép chia trả rỗng?

Vế trái có nhãn `{job="api",instance="a",code="500"}`; vế phải có nhãn `{job="api",instance="a"}`. Khi chia hai vector mà không có modifier, điều gì có thể xảy ra?

**Đáp án:** Không match do khác tập nhãn, phần tử bị loại. Có thể tổng hợp hai vế về cùng bộ nhãn hoặc dùng `ignoring(code)` khi cardinality phía trái cho phép. Không thêm `group_left` nếu chưa xác định rõ nhiều-một và tính duy nhất.

### Bài E — Sự khác nhau giữa range query và range vector

Chạy HTTP `query_range` với query:

~~~promql
rate(http_requests_total[5m])
~~~

Hỏi kiểu của `http_requests_total[5m]` là gì, kiểu output `rate(...)` là gì, và vì sao API trả nhiều điểm?

**Đáp án:** Range vector; instant vector; API chạy biểu thức tại nhiều thời điểm cách nhau `step` và trả chuỗi kết quả theo các mốc. API matrix không đồng nghĩa root là range vector.

### Bài F — Counter reset

Hai instance của một service có counter tăng nhưng một instance restart giữa 5 phút. Nên viết:

~~~promql
sum by (service) (rate(requests_total[5m]))
~~~

hay tính `rate()` sau khi đã tổng hợp counters?

**Đáp án:** **`rate()` trước, `sum()` sau** để phát hiện reset theo từng series. Gộp raw counter trước có thể che reset.

### Bài G — Numerator vắng mặt

Trong 5 phút không có HTTP 5xx và exporter không tạo series `code=5xx` cho đến khi xuất hiện lỗi đầu tiên. Vì sao `error_rate / total_rate` có thể không trả dữ liệu dù tổng request dương?

**Đáp án:** Numerator absent nên phép chia vector không có cặp match. Có thể instrument zero series từ nguồn hoặc dùng fallback dựa trên label set của total_rate cùng điều kiện mẫu số dương. Không thay toàn bộ missing data bằng 0 mù quáng.

### Bài H — Đọc subquery

~~~promql
max_over_time(
  (
    sum by (job) (rate(http_requests_total[5m]))
  )[1h:1m]
)
~~~

**Đáp án:** Ở mỗi mốc 1 phút bên trong 1 giờ, tính rate 5 phút cho từng counter, gộp theo job, sau đó lấy giá trị lớn nhất của các rate đã tính trong giờ. Root trả instant vector.

## 15. Checklist đánh giá một truy vấn PromQL

- [ ] Xác định rõ câu hỏi vận hành và **đơn vị output** (request/s, byte, giây, tỷ lệ hay số series).
- [ ] Biết metric là counter, gauge, classic histogram hay native histogram.
- [ ] Selector khớp metric/labels thực; không mặc định label chưa xuất thì có giá trị 0.
- [ ] Biết thời điểm đánh giá T, lookback, range window và `step` của API/Grafana.
- [ ] Kiểm tra type **mọi biểu thức con** trước khi ghép hàm/toán tử.
- [ ] Dùng `rate()/increase()` với counter, không với gauge nếu không có lý do chuyên biệt.
- [ ] Áp dụng `rate()` **trước** `sum()` để xử lý reset của từng counter.
- [ ] Hai vector của phép toán có nhãn match; `on/ignoring/group_left/right` được dùng có chủ đích.
- [ ] Biết so sánh `>` mặc định **lọc** series; `bool` trả 0/1 cho phần tử đã hiện diện.
- [ ] Có xử lý mẫu số bằng 0 và numerator/denominator absent, không che mất sự cố scrape.
- [ ] Phân biệt range selector, subquery và HTTP query_range.
- [ ] Kiểm tra `offset`/`@` áp dụng đúng vào selector/thời điểm muốn so sánh.
- [ ] Nếu gặp NaN, +Inf, -Inf hoặc histogram warning, đã điều tra phép tính và kiểu sample.
- [ ] Thử các biểu thức con trên **Table** trước khi vẽ graph; đọc API warnings/infos khi có.
- [ ] Query phục vụ alert có điều kiện lưu lượng/presence phù hợp và được thử với dữ liệu thiếu.
- [ ] Query rộng/nhiều bước/subqueries đã được đánh giá chi phí TSDB; cân nhắc recording rules.

**Điểm cần nhớ:** Để hiểu một biểu thức PromQL dài, hãy xem nó như **cây các phép biến đổi có kiểu**, đánh giá **từng nhánh ở mốc T**, ghi lại **kiểu → tập nhãn → giá trị → đơn vị** sau mỗi bước. Cách làm này giúp phân biệt lỗi syntax, type, vector matching, dữ liệu absent, staleness, counter reset và sai ngữ nghĩa trước khi kết quả được đưa vào Grafana hoặc alerting rules.

## Tài liệu tham khảo

1. [Prometheus — Querying basics: expression types, selectors, offset, @, subqueries, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
2. [Prometheus — Querying operators: arithmetic, comparison, vector matching và precedence](https://prometheus.io/docs/prometheus/latest/querying/operators/)
3. [Prometheus — Query functions: rate, increase, over_time, histogram và time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
4. [Prometheus — HTTP API: instant query, range query và response types](https://prometheus.io/docs/prometheus/latest/querying/api/)
5. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
6. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
8. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
