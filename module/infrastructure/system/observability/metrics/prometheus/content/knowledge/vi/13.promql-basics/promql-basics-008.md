# So sánh để lọc chuỗi và so sánh với từ khóa bool

## 1. Mục tiêu và bối cảnh

PromQL cho phép so sánh các giá trị mẫu của metrics, chẳng hạn kiểm tra một target đang hỏng, CPU sử dụng vượt ngưỡng hoặc tỷ lệ lỗi HTTP lớn hơn SLO. Tuy nhiên, so sánh trong PromQL có hai cách trả kết quả **khác nhau về bản chất**:

- **So sánh thông thường:** dùng điều kiện để **lọc các chuỗi**; chuỗi không thỏa điều kiện **biến mất khỏi kết quả**, còn chuỗi thỏa điều kiện giữ **giá trị mẫu gốc**.
- **So sánh có từ khóa `bool`:** biến kết quả so sánh của các mẫu hợp lệ thành **1 (đúng)** hoặc **0 (sai)**, thay vì lọc bỏ các mẫu sai. Nhưng nó **không tạo ra chuỗi còn thiếu**.

Phân biệt hai cách là điều thiết yếu khi viết dashboard Grafana, recording rules và **alerting rules**. Một biểu thức như `up == bool 0` trông có vẻ kiểm tra máy hỏng, nhưng nếu đưa thẳng vào quy tắc cảnh báo, nó có thể tạo cảnh báo **ngay cả khi `up=1`**, vì kết quả bằng 0 vẫn là một sample có mặt.

Bài thuộc chương **PromQL cơ bản** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Đây là kỹ năng nền tảng trong lộ trình vận hành Prometheus: chuỗi thời gian, scrape, service discovery/relabeling, thiết kế nhãn, truy vấn PromQL, recording/alerting rules, lưu trữ TSDB, tích hợp Grafana và tối ưu hiệu năng/cardinality.

### Sau bài học, bạn sẽ làm được gì?

1. Nhận diện các toán tử so sánh `==`, `!=`, `>`, `<`, `>=`, `<=`.
2. Dự đoán **sample nào còn lại** khi so sánh không có `bool`.
3. Dự đoán **giá trị 0/1** khi so sánh có `bool` và hiểu ý nghĩa của sample bị thiếu.
4. Phân biệt so sánh với scalar, giữa hai instant vectors và so sánh giữa hai scalars.
5. Hiểu cách matching nhãn bằng `on(...)` và `ignoring(...)` khi so sánh hai vectors.
6. Viết truy vấn đếm target lỗi, kiểm tra SLO và tạo cảnh báo không bị kích hoạt sai.
7. Giải thích khác biệt giữa `bool`, toán tử tập hợp `and/or/unless` và label matchers `=~`/`!~`.

## 2. Một bộ dữ liệu mẫu dùng xuyên suốt bài

Giả sử Prometheus đã scrape ba instance của dịch vụ `checkout`. Tại thời điểm đánh giá truy vấn, ta có:

~~~text
up{job="checkout",instance="checkout-a:9090"} 1
up{job="checkout",instance="checkout-b:9090"} 0
up{job="checkout",instance="checkout-c:9090"} 1
~~~

Ý nghĩa của metric `up`:

- Giá trị **1**: lần scrape gần nhất của target thành công.
- Giá trị **0**: target vẫn được Prometheus biết đến nhưng lần scrape gần nhất thất bại.
- **Không có series `up`**: target có thể chưa được discover, đã bị lọc khỏi danh sách target, selector truy vấn không khớp hoặc dữ liệu đã hết hiệu lực. Tình huống này **khác** `up=0`.

Bảng nhìn nhanh:

| Instance | Giá trị `up` | Trạng thái scrape |
| --- | ---: | --- |
| `checkout-a:9090` | 1 | Thành công |
| `checkout-b:9090` | 0 | Thất bại |
| `checkout-c:9090` | 1 | Thành công |

Bộ dữ liệu này sẽ giúp ta tách bạch hai điều: **điều kiện so sánh đúng hay sai** và **mẫu có còn xuất hiện trong kết quả hay không**.

## 3. Toán tử so sánh trong PromQL

Các toán tử so sánh cho float samples:

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `==` | Bằng | `up == 0` |
| `!=` | Khác | `up != 0` |
| `>` | Lớn hơn | `process_resident_memory_bytes > 1e9` |
| `<` | Nhỏ hơn | `node_filesystem_avail_bytes < 1e10` |
| `>=` | Lớn hơn hoặc bằng | `api_inflight_requests >= 100` |
| `<=` | Nhỏ hơn hoặc bằng | `queue_depth <= 5` |

Đừng nhầm:

- `job="checkout"` **bên trong selector** là **label matcher** để lấy các series có nhãn `job` bằng chuỗi `checkout`.
- `up == 0` **bên ngoài selector** là phép so sánh **giá trị mẫu**.
- `uri=~"/orders/.*"` và `status!~"2.."` là các **toán tử khớp nhãn theo regex**, không phải phép so sánh số học giá trị series.

Ví dụ truy vấn:

~~~promql
up{job="checkout"} == 0
~~~

Đọc từ trái sang phải: lấy các series `up` có nhãn `job="checkout"`, sau đó **lọc giữ những series** có giá trị bằng 0.

Trong PromQL, so sánh thường áp dụng trên **instant vector** (tập các mẫu tại một thời điểm) hoặc scalar. Nếu cần dùng dữ liệu trong khoảng thời gian, phải biến **range vector** thành instant vector bằng hàm phù hợp, ví dụ `rate()`, `max_over_time()`, `min_over_time()`:

~~~promql
# Hợp lệ: so sánh kết quả instant vector.
rate(http_requests_total{job="checkout"}[5m]) > 10

# Hợp lệ: có ít nhất một mẫu up=0 trong cửa sổ 5 phút.
min_over_time(up{job="checkout"}[5m]) == 0
~~~

Không viết `up[5m] == 0` rồi mong PromQL tự so sánh từng sample trong range vector; toán tử so sánh không trực tiếp xử lý range vector theo cách đó.

## 4. So sánh thông thường: lọc bỏ những chuỗi không thỏa điều kiện

### 4.1. `up == 0`

Với dữ liệu ở mục 2:

~~~promql
up{job="checkout"} == 0
~~~

Kết quả:

~~~text
up{job="checkout",instance="checkout-b:9090"} 0
~~~

Chỉ **instance b** còn lại vì giá trị của nó bằng 0. Hai instance có `up=1` **không xuất hiện trong kết quả**.

Điểm dễ nhầm: chuỗi thỏa điều kiện **không bị thay giá trị thành 1**. Giá trị được giữ vẫn là **0** — vì `up` vốn bằng 0.

### 4.2. `up == 1` và `up != 0`

~~~promql
up{job="checkout"} == 1
~~~

Kết quả:

~~~text
up{job="checkout",instance="checkout-a:9090"} 1
up{job="checkout",instance="checkout-c:9090"} 1
~~~

Tương tự, với dữ liệu chỉ có 0 và 1:

~~~promql
up{job="checkout"} != 0
~~~

cũng trả về hai instance a, c. Nhưng hai biểu thức không phải lúc nào cũng tương đương với **mọi loại metric**: nếu metric có giá trị 2, biểu thức `metric != 0` giữ 2, còn `metric == 1` loại bỏ 2.

### 4.3. So sánh gauge với ngưỡng

Giả sử có gauge:

~~~text
queue_depth{service="checkout",instance="a"} 12
queue_depth{service="checkout",instance="b"} 87
queue_depth{service="checkout",instance="c"} 30
~~~

Chạy:

~~~promql
queue_depth{service="checkout"} > 50
~~~

Kết quả:

~~~text
queue_depth{service="checkout",instance="b"} 87
~~~

**Không phải** `... 1` hay `... 50`. So sánh thông thường **lọc**, nhưng giữ giá trị gốc của mẫu vượt ngưỡng.

Điều này hữu ích khi bạn muốn:

- Biết **instance nào** vượt ngưỡng.
- Hiển thị **mức độ vượt ngưỡng thực tế** thay vì chỉ biểu diễn đúng/sai.
- Dùng chính biểu thức làm điều kiện alert và giữ giá trị gốc để ghi trong annotation của cảnh báo.

## 5. So sánh có `bool`: giữ kết quả 0/1 thay vì lọc

Thêm từ khóa `bool` **ngay sau toán tử so sánh**:

~~~promql
up{job="checkout"} == bool 0
~~~

Kết quả với cùng bộ dữ liệu:

~~~text
{job="checkout",instance="checkout-a:9090"} 0
{job="checkout",instance="checkout-b:9090"} 1
{job="checkout",instance="checkout-c:9090"} 0
~~~

Đây là **instant vector** gồm ba samples; giá trị 1 ở b nghĩa là điều kiện “`up bằng 0`” đúng; giá trị 0 ở a và c nghĩa là điều kiện sai.

**Lưu ý về tên metric:** phép so sánh có `bool` bỏ **metric name** khỏi các series kết quả (vì kết quả giờ là cờ đúng/sai, không còn đơn thuần là giá trị `up`). Các nhãn thông thường như `job` và `instance` vẫn được giữ theo quy tắc vector matching.

### 5.1. So sánh trực tiếp hai biểu thức

| Instance | Input `up` | `up == 0` (lọc) | `up == bool 0` (đúng/sai) |
| --- | ---: | ---: | ---: |
| checkout-a | 1 | Không có sample | 0 |
| checkout-b | 0 | 0 | 1 |
| checkout-c | 1 | Không có sample | 0 |

Vì `bool` thay **giá trị đầu ra** thành 0/1, không có nghĩa **mọi lỗi đều trở thành 0**. Với điều kiện `up == bool 0`, **1 nghĩa là target lỗi**, còn 0 nghĩa là target scrape thành công.

Nếu muốn cờ “scrape thành công”, đảo điều kiện:

~~~promql
up{job="checkout"} == bool 1
~~~

Kết quả lần lượt a=1, b=0, c=1.

### 5.2. Cú pháp đúng và sai

~~~promql
# Đúng:
up == bool 0
queue_depth > bool 50
rate(http_requests_total[5m]) >= bool 100

# Sai về cú pháp:
# up bool == 0
# bool (up == 0)
~~~

`bool` là **modifier của phép so sánh**, không phải hàm PromQL hay kiểu dữ liệu boolean độc lập. PromQL vẫn trả về một hoặc nhiều **giá trị số** 0/1.

### 5.3. `bool` không sinh dữ liệu cho series bị thiếu

Giả sử sau khi service discovery thay đổi, instance b không còn trong tập target. Dữ liệu ở thời điểm mới chỉ có:

~~~text
up{job="checkout",instance="checkout-a:9090"} 1
up{job="checkout",instance="checkout-c:9090"} 1
~~~

Truy vấn:

~~~promql
up{job="checkout"} == bool 0
~~~

Kết quả:

~~~text
{job="checkout",instance="checkout-a:9090"} 0
{job="checkout",instance="checkout-c:9090"} 0
~~~

**Không có hàng dành cho instance b**; Prometheus không thể tự suy ra rằng b cần phải tồn tại nếu selector không có dữ liệu. Đây là lý do cần phân biệt các trạng thái:

- Có sample bằng 0.
- Có sample bằng 1.
- Không có sample nào.

Khi cần phát hiện một job hoặc metric bị mất hoàn toàn, dùng `absent()` hoặc cách giám sát target dự kiến riêng.

## 6. Khi nào dùng lọc, khi nào dùng `bool`?

| Mục tiêu | Biểu thức nên cân nhắc | Vì sao |
| --- | --- | --- |
| Tìm target scrape lỗi | `up{job="checkout"} == 0` | Chỉ giữ target lỗi |
| Alert khi scrape thất bại | `up{job="checkout"} == 0` | Chuỗi khỏe mạnh bị loại |
| Hiển thị trạng thái lỗi 0/1 cho mọi target có mặt | `up{job="checkout"} == bool 0` | 1 = lỗi, 0 = không lỗi |
| Đếm số target scrape lỗi | `sum(up{job="checkout"} == bool 0)` | Cộng cờ 0/1 |
| Đếm số target lỗi theo job | `sum by (job) (up == bool 0)` | Nhóm theo job |
| Hiển thị những queue đang quá tải | `queue_depth > 50` | Giữ giá trị queue thực |
| Đếm số queue quá tải | `count(queue_depth > 50)` | Đếm các mẫu được giữ lại |
| Ghi một cờ vi phạm ngưỡng cho dashboard | `queue_depth > bool 50` | 1 khi vượt ngưỡng |
| Phát hiện job không còn bất cứ target nào | `absent(up{job="checkout"})` | Phát hiện thiếu dữ liệu, không phải giá trị 0 |
| Tính request rate | `rate(http_requests_total[5m])` | Không cần biến counter thành bool |

**Lưu ý:** `count(queue_depth > 50)` trả về số sample thỏa điều kiện; trong khi `sum(queue_depth > 50)` cộng **độ sâu queue gốc** của các mẫu thỏa điều kiện, **không phải số queue vượt ngưỡng**.

## 7. Đếm số target lỗi: `count` và `sum` dễ bị nhầm

Đây là ứng dụng điển hình của khác biệt giữa lọc và `bool`.

### 7.1. Đếm trực tiếp các samples đã lọc

~~~promql
count(up{job="checkout"} == 0)
~~~

Với dữ liệu mẫu, kết quả là `1` vì chỉ instance b có `up=0`.

Ưu điểm: diễn đạt trực tiếp “đếm targets lỗi”.

Điểm cần chú ý: nếu không có target nào lỗi, biểu thức lọc `up == 0` không còn series nào; một phép aggregation trên tập rỗng có thể không trả sample thay vì trả rõ ràng số 0. Khi đưa vào dashboard hoặc alert, cần quyết định cách hiển thị trạng thái “không có dữ liệu”.

### 7.2. Cộng các cờ boolean

~~~promql
sum(up{job="checkout"} == bool 0)
~~~

Ba sample sau so sánh là 0, 1, 0; tổng bằng **1**. Khi toàn bộ target đều khỏe và vẫn có dữ liệu, tổng sẽ bằng **0**.

Đây là cách hữu ích khi cần bảng “số target scrape lỗi theo job”:

~~~promql
sum by (job) (
  up == bool 0
)
~~~

Ví dụ `job="checkout"` có 1 target lỗi, `job="payment"` có 0, nếu hai job đều có target hiện hữu. **Một job không có bất kỳ target nào** sẽ không tự xuất hiện với giá trị 0.

### 7.3. Hai cách dùng `count` tạo kết quả khác nhau

~~~promql
# Đếm số target lỗi: chỉ các samples lỗi còn tồn tại.
count(up{job="checkout"} == 0)

# Đếm toàn bộ target hiện hữu, kể cả khỏe và lỗi.
count(up{job="checkout"} == bool 0)
~~~

Với a=1, b=0, c=1:

- Biểu thức thứ nhất trả **1**.
- Biểu thức thứ hai trả **3**, vì `bool` vẫn giữ cả samples có giá trị 0.

**Quy tắc ghi nhớ:** `count()` đếm **số sample đang hiện diện**, không xét sample có giá trị bằng 0 hay 1. `sum()` mới cộng **giá trị** cờ 0/1.

### 7.4. Tình huống không có target nào

Nếu toàn bộ các series `up{job="checkout"}` biến mất, thì:

~~~promql
sum(up{job="checkout"} == bool 0)
~~~

cũng không có sample để cộng. Nó **không tự trả 0** cho job checkout.

Trong tình huống cần giá trị số mặc định cho một biểu thức tổng hợp không mang nhãn, có thể chủ động dùng:

~~~promql
sum(up{job="checkout"} == bool 0) or vector(0)
~~~

Nhưng `or vector(0)` chỉ làm một **fallback số học**; nó **không chứng minh target khỏe mạnh** và cũng không tự phục hồi nhãn `job` nếu thiếu hoàn toàn. Đừng sử dụng fallback này làm căn cứ rằng một job không có target vẫn an toàn.

Để cảnh báo mất cả job:

~~~promql
absent(up{job="checkout"})
~~~

Hoặc nếu biết chính xác số target kỳ vọng là 3, có thể kiểm tra lượng target thực tế **kể cả khi tập rỗng**:

~~~promql
(count(up{job="checkout"}) or vector(0)) < 3
~~~

Công thức này cần cập nhật theo quy mô/replicas kỳ vọng và có thể cần nhãn tĩnh trong alert rule để xác định tên job. Khi làm hệ thống HA/động, nên đối chiếu số replica mong đợi từ orchestrator hoặc dữ liệu quản lý thay vì cố định một số cho mọi trường hợp.

## 8. So sánh giữa vector và scalar

Trong các ví dụ trước, `up{job="checkout"}` là **instant vector**, còn `0`, `1` và `50` là **scalars**.

~~~promql
queue_depth > 50
~~~

Prometheus đánh giá từng sample của vector `queue_depth` với scalar 50. Không có bước **matching nhãn** giữa vector và scalar vì scalar không có nhãn.

### 8.1. Scalar ở bên trái hay bên phải?

Cả hai dạng đều hợp lệ:

~~~promql
queue_depth > 50
50 < queue_depth
~~~

Ở đây cùng có ý nghĩa “queue_depth lớn hơn 50”, và khi lọc thành công, mẫu còn lại giữ giá trị gốc của vector `queue_depth`. Không phải trả về scalar 50.

Nhưng **thứ tự toán hạng quan trọng đối với dấu so sánh**:

~~~promql
50 > queue_depth
~~~

đọc là “50 lớn hơn độ sâu queue”, tương đương `queue_depth < 50`; nó không giống `queue_depth > 50`.

Với `bool`:

~~~promql
queue_depth > bool 50
50 < bool queue_depth
~~~

mỗi mẫu hợp lệ của vector cho ra 1 nếu điều kiện đúng, 0 nếu sai; metric name bị loại.

### 8.2. So sánh scalar với scalar

So sánh **hai scalars** đòi hỏi từ khóa `bool`:

~~~promql
1 < bool 2
5 == bool 5
9 > bool 10
~~~

Lần lượt trả về **scalar** 1, 1, 0. Không có label set nào vì hai phía đều là scalar.

Không viết `1 < 2` và kỳ vọng một vector được lọc: khi không có vector để lọc, dạng so sánh scalar-scalar không dùng `bool` là không hợp lệ trong PromQL.

## 9. So sánh giữa hai instant vectors

PromQL cũng hỗ trợ so sánh hai tập time series, ví dụ muốn biết mỗi instance đang dùng số worker lớn hơn quota của nó hay không.

Giả sử có dữ liệu:

~~~text
api_inflight_requests{job="checkout",instance="a"} 38
api_inflight_requests{job="checkout",instance="b"} 10
api_inflight_requests{job="checkout",instance="c"} 65

api_inflight_limit{job="checkout",instance="a"} 30
api_inflight_limit{job="checkout",instance="b"} 30
api_inflight_limit{job="checkout",instance="c"} 60
~~~

Truy vấn:

~~~promql
api_inflight_requests > api_inflight_limit
~~~

Với các nhãn giống nhau (ngoại trừ tên metric), Prometheus ghép các sample tương ứng:

| Instance | Inflight | Limit | Kết quả lọc `inflight > limit` |
| --- | ---: | ---: | --- |
| a | 38 | 30 | Giữ sample phía trái, giá trị 38 |
| b | 10 | 30 | Loại sample |
| c | 65 | 60 | Giữ sample phía trái, giá trị 65 |

Điểm cốt lõi: phép so sánh thông thường **giữ giá trị của sample phía trái** khi cặp ghép thỏa điều kiện, chứ không trả giá trị limit hay hiệu số 8/5.

Thêm `bool`:

~~~promql
api_inflight_requests > bool api_inflight_limit
~~~

Kết quả là các cờ a=1, b=0, c=1, với nhãn phù hợp từ các cặp ghép. Metric name của kết quả bị loại.

### 9.1. Matching nhãn mặc định

Đối với **vector-vector**, PromQL phải quyết định sample ở phía trái nào khớp sample ở phía phải nào. Quy tắc thông thường là ghép dựa vào tập nhãn **trừ tên metric**.

Một nhãn chênh lệch có thể làm hai series **không khớp**:

~~~text
api_inflight_requests{job="checkout",instance="a",zone="vn"} 38
api_inflight_limit{job="checkout",instance="a"} 30
~~~

Nếu dùng phép so sánh mặc định, hai tập nhãn khác nhau vì `zone`. Kết quả có thể rỗng mặc dù hai sample đều tồn tại.

**Có `bool` cũng không cứu được cặp không match:** PromQL không tạo 0 cho cặp sample không được ghép. Các mẫu không có cặp tương ứng vẫn bị loại khỏi kết quả.

### 9.2. `on(...)` và `ignoring(...)`

Nếu ý nghĩa là ghép theo `job` và `instance`, chỉ định rõ:

~~~promql
api_inflight_requests
  > on(job, instance)
api_inflight_limit
~~~

Phiên bản trả 0/1:

~~~promql
api_inflight_requests
  > bool on(job, instance)
api_inflight_limit
~~~

`on(job,instance)` yêu cầu so khớp **chỉ các nhãn được liệt kê**. Các nhãn khác như `zone` sẽ không được dùng làm khóa ghép.

Thay vào đó, nếu chỉ muốn bỏ qua `zone`:

~~~promql
api_inflight_requests
  > ignoring(zone)
api_inflight_limit
~~~

`ignoring(zone)` ghép theo tất cả các nhãn còn lại, trừ `zone` và tên metric. Nếu một phía còn nhãn khác như `route` thì vẫn có thể không khớp.

**Quy tắc chọn:** dùng `on(...)` khi biết chính xác khóa quan hệ; dùng `ignoring(...)` khi chỉ cần bỏ một số nhãn khác biệt đã xác định.

### 9.3. Không phải mọi quan hệ đều một-một

Giả sử phía trái chứa nhiều series theo `route` cho cùng một `instance`, trong khi phía phải chỉ có một ngưỡng cho instance đó:

~~~text
api_inflight_requests{job="checkout",instance="a",route="/pay"} 38
api_inflight_requests{job="checkout",instance="a",route="/orders"} 10

api_inflight_limit{job="checkout",instance="a"} 30
~~~

Để so sánh **mỗi route với cùng một giới hạn của instance**, cần mô tả quan hệ **nhiều-một**:

~~~promql
api_inflight_requests
  > on(job, instance) group_left
api_inflight_limit
~~~

Với mẫu trên chỉ route `/pay` được giữ. Phiên bản 0/1:

~~~promql
api_inflight_requests
  > bool on(job, instance) group_left
api_inflight_limit
~~~

trả về 1 cho `/pay` và 0 cho `/orders` trong những cặp hợp lệ. `group_left` cho phép nhiều series phía trái dùng cùng một series ngưỡng ở phía phải; vẫn phải bảo đảm phía một có khóa ghép duy nhất.

Nếu ghép mơ hồ **nhiều-nhiều**, PromQL báo lỗi thay vì tự đoán cặp nào phù hợp. Khi gặp lỗi matching, cần kiểm tra nhãn và cardinality hai phía; không thêm `group_left`/`group_right` mù quáng để “cho truy vấn chạy được”.

### 9.4. Lưu ý về tên metric sau vector matching

Với so sánh **không có `bool`**, tên metric từ phía trái thường được giữ, nhưng có một số quy tắc tên riêng khi dùng modifier như `on(...)` hoặc `group_right`. Với so sánh **có `bool`**, tên metric bị loại.

Vì vậy **không viết logic nghiệp vụ dựa vào việc tên metric gốc luôn còn nguyên** sau một phép so sánh/vector matching phức tạp. Khi cần kết quả lưu trữ ổn định, dùng recording rule đặt **tên metric mới** có ngữ nghĩa rõ.

## 10. Cực kỳ quan trọng: `bool` trong alerting rules

Một quy tắc cảnh báo Prometheus coi **mỗi phần tử vector được trả về** là một instance cảnh báo có khả năng kích hoạt. Nó **không tự đọc giá trị số 0 thành “false”** trong kết quả expression.

Vì vậy, ví dụ này **sai về logic** nếu mục tiêu chỉ cảnh báo target hỏng:

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutTargetDownWrong
        expr: up{job="checkout"} == bool 0
        for: 3m
~~~

Với cả các target khỏe `up=1`, biểu thức trên trả về các sample **bằng 0 nhưng vẫn hiện diện**. Prometheus có thể đưa chúng vào trạng thái pending/firing sau `for` giống các sample giá trị 1.

**Cách đúng:** dùng phép so sánh lọc:

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Không scrape được {{ $labels.instance }}"
          description: "Target {{ $labels.instance }} của job {{ $labels.job }} đã có up=0 trong 3 phút."
~~~

Với biểu thức đúng, chỉ target có `up=0` mới có sample trong kết quả; target khỏe không sinh alert instance.

**Nếu bạn cần dùng cờ 0/1 trong một biểu thức cảnh báo**, hãy biến cờ thành điều kiện lọc cuối cùng:

~~~promql
(up{job="checkout"} == bool 0) == 1
~~~

Điều này lọc lại các sample có cờ bằng 1, nhưng dài và kém trực tiếp hơn `up == 0`. Thông thường không cần `bool` cho cảnh báo điều kiện đơn giản.

### 10.1. Cảnh báo lỗi HTTP cũng nên dùng lọc

Một truy vấn tỷ lệ lỗi 5xx:

~~~promql
sum(rate(http_requests_total{
  job="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  job="checkout"
}[5m]))
> 0.05
~~~

Biểu thức trả kết quả **chỉ khi** tỷ lệ lỗi vượt 5% trong điều kiện có dữ liệu hợp lệ. Muốn tránh tỷ lệ không ổn định khi traffic quá thấp, có thể thêm điều kiện lưu lượng bằng toán tử tập hợp:

~~~promql
(
  sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="checkout"}[5m]))
  > 0.05
)
and
(
  sum(rate(http_requests_total{job="checkout"}[5m])) > 1
)
~~~

Ví dụ yêu cầu lưu lượng trung bình lớn hơn 1 request/s. Ngưỡng 5% và 1 request/s là minh họa, phải hiệu chỉnh theo SLI/SLO và độ tin cậy thống kê. Cả hai vế là instant vectors không mang nhãn vì đã tổng hợp qua toàn bộ job.

**Không thay điều kiện cuối thành `> bool 0.05` khi dùng trực tiếp làm alert**, vì nó giữ cả những series dưới ngưỡng dưới dạng giá trị 0.

## 11. Phân biệt so sánh với toán tử tập hợp `and`, `or`, `unless`

Đối với instant vectors, PromQL có các toán tử tập hợp:

| Toán tử | Ý nghĩa theo sự hiện diện của các series | Thường dùng |
| --- | --- | --- |
| `and` | Giữ mẫu bên trái nếu có mẫu bên phải **matching** | Giao hai điều kiện |
| `or` | Lấy các sample bên trái và bổ sung sample bên phải chưa có cặp khớp | Hợp dữ liệu hoặc fallback |
| `unless` | Giữ mẫu bên trái khi **không** có mẫu bên phải matching | Loại các đối tượng trong danh sách khác |

Khác biệt cực kỳ quan trọng: **`and` xét sự hiện diện của sample phía phải, không xét giá trị của sample là 0 hay 1**.

Ví dụ:

~~~promql
# Đúng nếu muốn giữ queue lớn tại instance đang scrape lỗi:
(queue_depth > 50) and on(instance) (up == 0)
~~~

Ở bên phải, `up == 0` **đã lọc bỏ** những target khỏe.

Nếu thay bằng:

~~~promql
# Dễ sai:
(queue_depth > 50) and on(instance) (up == bool 0)
~~~

vế phải vẫn có mẫu cho cả target khỏe, chỉ là giá trị 0. Toán tử `and` coi chúng là **có mặt** và có thể giữ những queue vượt ngưỡng dù target không lỗi.

Nếu cần tổ hợp cờ 0/1 theo **giá trị**, có thể dùng các phép tính số học hoặc so sánh thêm lần nữa; nhưng chỉ dùng khi đã biết rõ matching nhãn và ý nghĩa của sample bị thiếu.

### 11.1. `or vector(0)` có giới hạn

~~~promql
sum(up{job="checkout"} == bool 0) or vector(0)
~~~

Biểu thức hữu ích để hiển thị 0 khi tổng hợp toàn cục rỗng, nhưng không thể tự tạo dòng cho **từng instance kỳ vọng**. Đây không phải cơ chế thay thế service discovery hoặc hệ thống quản lý inventory.

Trong những bài toán giám sát nhiều job, tốt hơn nên có metric về **số target mong đợi** hoặc kiểm tra sự thiếu hụt trên từng job/cluster bằng cách kết hợp thông tin từ orchestrator.

## 12. So sánh với native histogram và kiểu mẫu không phải float

Các ví dụ của bài chủ yếu dùng **float samples** như `up`, `queue_depth` hoặc kết quả `rate()` trả float. Trong Prometheus hiện đại, một instant vector cũng có thể chứa **native histogram samples**.

Không phải toán tử so sánh nào cũng có nghĩa với histogram:

- Giữa **hai histogram samples**, chỉ `==` và `!=` là phép so sánh histogram-histogram được hỗ trợ; các phép so sánh thứ tự như `>`, `<`, `>=`, `<=` không hợp lệ.
- Giữa **float và histogram**, các phép so sánh không hợp lệ. Cặp sample đó bị loại khỏi kết quả và Prometheus có thể kèm annotation thông tin.
- Giữa **histogram sample và scalar**, không thể mặc định xử lý histogram như một float đơn nhất bằng `> 5` hay `== 0`.

Khi cần so sánh các đại lượng đo được từ histogram, hãy trích xuất số liệu có nghĩa trước:

~~~promql
# Số quan sát/giây từ native histogram counter.
histogram_count(rate(http_request_duration_seconds[5m])) > 100

# Thời gian trung bình từ native histogram, đơn vị giây.
histogram_avg(rate(http_request_duration_seconds[5m])) > 0.2

# P95 từ native histogram sau khi tổng hợp.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
) > 0.5
~~~

Các ví dụ trên giả định metric thực sự chứa **native histogram samples** và hệ thống chạy phiên bản Prometheus hỗ trợ các hàm liên quan. Với **classic histogram**, cần dùng bộ series `_bucket`, `_sum`, `_count` và cấu trúc PromQL khác.

**Bài học rút ra:** nếu biểu thức so sánh có vẻ làm biến mất một số chuỗi, không nên luôn kết luận điều kiện sai. Cũng có thể chúng không có sample phù hợp, không match nhãn hoặc sử dụng **kiểu mẫu không được toán tử hỗ trợ**.

## 13. Kiểm tra kết quả bằng Prometheus UI và Grafana

### 13.1. Thực hành trong Prometheus Expression Browser

Mở giao diện truy vấn trên Prometheus có metrics scrape. Chạy lần lượt:

~~~promql
up{job="checkout"}
~~~

~~~promql
up{job="checkout"} == 0
~~~

~~~promql
up{job="checkout"} == bool 0
~~~

Quan sát ở chế độ **Table**:

1. Có bao nhiêu sample đầu vào?
2. Khi không có `bool`, sample nào bị lọc?
3. Khi có `bool`, mẫu nào còn và giá trị đổi thành bao nhiêu?
4. Nếu một target biến mất, nó có tự hiện với giá trị 0 không?
5. Tên metric và nhãn của output có thay đổi không?

Ở chế độ **Graph**, mỗi lần đánh giá range query theo bước thời gian sẽ có thể có cờ 0/1 của các target đang hiện diện tại thời điểm đó. Một khoảng **không có sample** có thể xuất hiện như khoảng trống hoặc ngắt đường, không tương đương 0.

### 13.2. Grafana: bảng target lỗi và trạng thái 0/1

- **Bảng lỗi hiện tại:** dùng `up{job="checkout"} == 0` để chỉ liệt kê các target có lỗi scrape.
- **Bảng trạng thái của mọi target hiện diện:** dùng `up{job="checkout"} == bool 0` để tạo cờ lỗi 0/1; đặt legend theo nhãn `instance`.
- **Số target lỗi:** dùng `sum(up{job="checkout"} == bool 0)`; xem riêng trạng thái thiếu dữ liệu nếu không còn target.
- **Số target đang được giám sát:** dùng `count(up{job="checkout"})`; không đồng nhất với số replica bắt buộc theo deployment.

Nếu dashboard biến **No data** thành số 0 bằng tùy chọn hiển thị, ghi chú rõ đó là **chính sách giao diện**, không phải Prometheus đã thu được sample có giá trị 0. Trong monitoring quan trọng, mất telemetry cần được hiển thị hoặc cảnh báo riêng.

### 13.3. Phân biệt ba trục quan sát

Sự cố có thể nằm ở:

1. **Dữ liệu nguồn:** target/metrics đã biến mất vì service discovery, relabeling hoặc scrape.
2. **Ngữ nghĩa phép so sánh:** truy vấn lọc bỏ series hay trả cờ 0/1.
3. **Cách biểu diễn:** Grafana hiển thị số 0, chuỗi rỗng, đường đứt hoặc “No data”.

Chẩn đoán nên bắt đầu từ dữ liệu nguồn và kết quả PromQL ở dạng Table trước khi thay đổi cấu hình panel.

## 14. Các sai lầm phổ biến và cách sửa

| Tình huống | Vì sao dễ sai? | Cách xử lý |
| --- | --- | --- |
| Dùng `up == bool 0` trực tiếp làm alert | Sample `0` của target khỏe vẫn tồn tại | Dùng `up == 0` hoặc lọc `(up == bool 0) == 1` |
| Dùng `count(up == bool 0)` để đếm lỗi | `count()` đếm cả mẫu 0 và 1 | Dùng `sum(up == bool 0)` hoặc `count(up == 0)` |
| Dùng `sum(up == 0)` để đếm lỗi | Các mẫu `up=0` được giữ với giá trị 0 | Dùng `count(up == 0)` hoặc `sum(up == bool 0)` |
| Cho rằng `bool` tạo 0 cho target vắng mặt | Không có sample để so sánh | Kiểm tra `absent()` hoặc số target mong đợi |
| Cho rằng `queue_depth > 50` trả 1 | So sánh thông thường giữ **giá trị gốc** | Dùng `queue_depth > bool 50` nếu cần cờ |
| Dùng `and` với vế phải `> bool 0` | `and` chỉ cần RHS có sample, không quan tâm giá trị 0 | Dùng RHS lọc như `> 0` |
| So sánh hai vectors nhưng kết quả rỗng | Nhãn khác nhau hoặc không match | Kiểm tra label sets, dùng `on()`/`ignoring()` có chủ đích |
| Thêm `group_left` vô tội vạ | Nhiều-nhiều hoặc nhãn thiếu unique có thể gây lỗi/misleading | Xác định cardinality ghép trước; chỉ dùng khi có quan hệ một-nhiều |
| So sánh trực tiếp `up[5m] > 0` | Range vector không được so sánh trực tiếp như instant vector | Dùng `min_over_time`, `max_over_time`, `rate`... |
| So sánh native histogram với scalar | Histogram không là float đơn nhất | Tính `histogram_count`/`histogram_avg`/`histogram_quantile` trước |
| Coi No data giống 0 | Sample có thể đã biến mất | Kiểm tra scrape, service discovery và thời gian dữ liệu |
| Dùng `1 < 2` không có `bool` | So sánh scalar-scalar cần `bool` | Viết `1 < bool 2` |
| Đọc `==` như label matcher trong selector | `=` và `=~` dùng cho nhãn; `==` so sánh giá trị | Phân biệt vị trí trong và ngoài `{...}` |
| Bật `bool` để “giảm cardinality” | Bool đổi giá trị kết quả, không sửa nhãn input/TSDB | Giảm nhãn động tại nguồn hoặc tại ingest nếu phù hợp |

## 15. Bài tập áp dụng có đáp án

### Bài 1 — Dự đoán giá trị sau phép lọc

Cho:

~~~text
queue_depth{instance="a"} 5
queue_depth{instance="b"} 80
queue_depth{instance="c"} 51
~~~

Biểu thức:

~~~promql
queue_depth > 50
~~~

**Đáp án:** chỉ còn instance b giá trị **80** và c giá trị **51**. Không có sample nào bằng 1 vì đây là phép so sánh lọc, không dùng `bool`.

### Bài 2 — Dự đoán giá trị 0/1

Với cùng dữ liệu:

~~~promql
queue_depth > bool 50
~~~

**Đáp án:** a=0, b=1, c=1. Metric name bị loại khỏi kết quả. Các nhãn thông thường như `instance` vẫn hiện diện.

### Bài 3 — Đếm hàng đợi quá tải

Viết hai cách đếm số queue có depth trên 50.

**Đáp án:**

~~~promql
count(queue_depth > 50)
~~~

~~~promql
sum(queue_depth > bool 50)
~~~

Hai cách cho kết quả 2 khi dữ liệu mẫu có đủ ba queues. Nếu không có sample nào, cần xử lý khác biệt giữa kết quả rỗng và zero tùy mục tiêu dashboard/alert.

### Bài 4 — Cảnh báo đúng, không alert nhầm target khỏe

Đội vận hành viết:

~~~yaml
- alert: ScrapeFailed
  expr: up{job="checkout"} == bool 0
  for: 5m
~~~

Tại sao sai? Hãy sửa.

**Đáp án:** phép so sánh `bool` trả sample giá trị 0 **cho cả target khỏe**, nhưng alerting rule kích hoạt theo sự **hiện diện** của phần tử kết quả. Sửa thành:

~~~yaml
- alert: ScrapeFailed
  expr: up{job="checkout"} == 0
  for: 5m
~~~

### Bài 5 — Tìm target bị thiếu hoàn toàn

Bạn kỳ vọng 3 target `checkout`, nhưng kết quả `up{job="checkout"} == bool 0` chỉ có 2 dòng và đều bằng 0. Có thể nói cả ba target khỏe không?

**Đáp án:** Không. Hai target đang hiện diện và scrape thành công; target thứ ba **không xuất hiện** trong selector. Kiểm tra Targets/Service Discovery, nhãn, quy tắc relabeling và dữ liệu số replica kỳ vọng.

### Bài 6 — Lỗi matching nhãn

Cho:

~~~text
api_inflight_requests{job="checkout",instance="a",zone="vn"} 38
api_inflight_limit{job="checkout",instance="a"} 30
~~~

Vì sao biểu thức `api_inflight_requests > api_inflight_limit` có thể rỗng? Viết lại biểu thức để khớp theo `job` và `instance`.

**Đáp án:** các nhãn khác nhau vì phía trái có `zone`. Sửa:

~~~promql
api_inflight_requests > on(job, instance) api_inflight_limit
~~~

Với ví dụ có đúng một sample mỗi phía cho khóa `job,instance`, kết quả giữ sample phía trái với giá trị 38.

### Bài 7 — Giới hạn `and`

Cho hai vector đã khớp nhãn:

~~~text
queue_depth{instance="a"} 80
up{instance="a"} 1
~~~

Biểu thức nào chỉ giữ queue khi scrape thất bại?

A. `(queue_depth > 50) and on(instance) (up == bool 0)`

B. `(queue_depth > 50) and on(instance) (up == 0)`

**Đáp án:** B. Vế phải A vẫn có sample `up == bool 0` giá trị 0; toán tử `and` không xem 0 là false. Vế phải B rỗng khi `up=1` nên queue không được giữ.

### Bài 8 — So sánh hai scalars

Viết biểu thức xác định 2 có lớn hơn 3 không và trả 0 hoặc 1.

**Đáp án:**

~~~promql
2 > bool 3
~~~

Kết quả là **scalar 0**.

## 16. Checklist thực hành

- [ ] Phân biệt so sánh thông thường **lọc series** và so sánh `bool` **trả 0/1**.
- [ ] Nhớ rằng sample qua so sánh lọc giữ **giá trị gốc**, không tự thành 1.
- [ ] Biết `bool` không tạo series từ dữ liệu vắng mặt, đồng thời thường loại metric name.
- [ ] Dùng `sum(up == bool 0)` hoặc `count(up == 0)` để đếm target lỗi.
- [ ] Không dùng `count(up == bool 0)` để đếm lỗi.
- [ ] Không dùng `up == bool 0` trực tiếp làm alerting expression.
- [ ] Phân biệt `up=0` với không có `up`; dùng `absent()`/kiểm tra số target kỳ vọng khi cần.
- [ ] Biết `and`, `or` và `unless` xét sự hiện diện của series, không đọc số 0 như false.
- [ ] Khi so sánh vector-vector, xác định khóa ghép và dùng `on()`/`ignoring()` nếu cần.
- [ ] Chỉ dùng `group_left`/`group_right` khi hiểu quan hệ nhiều-một/một-nhiều.
- [ ] Biết scalar-scalar comparisons cần từ khóa `bool`.
- [ ] Không so sánh trực tiếp range vector; dùng hàm cửa sổ trả instant vector trước.
- [ ] Kiểm tra kiểu sample khi làm việc với native histograms.
- [ ] Xem truy vấn trong chế độ Table để phân biệt giá trị 0 và series bị loại.
- [ ] Khi tạo dashboard Grafana, xác định cách hiển thị No data riêng với 0.
- [ ] Kiểm tra alert/recording rules sau khi thay so sánh thường thành `bool` hoặc ngược lại.

**Điểm cần nhớ:** Trong PromQL, phép so sánh **không có `bool`** là phép **lọc các chuỗi**, nên mẫu không thỏa điều kiện biến mất, còn mẫu thỏa giữ giá trị gốc. Với `bool`, Prometheus trả cờ số **1/0 cho các mẫu có thể so sánh**, nhưng vẫn **không tạo dữ liệu bị thiếu**. Vì alerting rules dựa vào sự hiện diện của mẫu, hãy dùng phép lọc cho điều kiện báo động và dùng `bool` khi thật sự cần giá trị nhị phân để tổng hợp hoặc hiển thị.

## Tài liệu tham khảo

- [Prometheus — PromQL operators: comparison, bool và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL basics: instant vector, range vector và scalar](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: absent, rate, histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Data model và nhãn time series](https://prometheus.io/docs/concepts/data_model/)
