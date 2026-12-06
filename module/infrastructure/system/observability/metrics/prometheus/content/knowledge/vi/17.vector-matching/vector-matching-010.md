# Đọc phép ghép theo từng bước và phân biệt với phép nối bảng SQL

## 1. Mục tiêu: đọc một biểu thức PromQL như phép toán trên hai tập chuỗi thời gian

Trong SQL, ta quen viết `JOIN` để ghép các hàng của hai bảng theo khóa như `service_id`. Trong PromQL, ta cũng có hai tập dữ liệu và có thể ghép theo nhãn, nhưng **vector matching không phải SQL JOIN**:

- Mỗi phía là một **instant vector**: tập các mẫu hiện diện tại một thời điểm đánh giá, mỗi time series tối đa một mẫu.
- Prometheus **tìm các mẫu có bộ nhãn khớp**, thực hiện phép toán số học/so sánh hoặc phép tập hợp và tạo vector kết quả.
- Với phép toán số học và so sánh thông thường, **mẫu không tìm thấy đối tác bị bỏ khỏi kết quả**. PromQL không tự sinh hàng `NULL` như SQL outer join.
- Khi một phía có nhiều series cùng khóa và phía kia có một series, phải khai báo rõ `group_left` hoặc `group_right` nếu dùng phép toán số học/so sánh.
- Việc ghép là trên **mẫu dữ liệu tại evaluation time**, không truy vấn bảng giao dịch có khóa ngoại, không tự tìm row phù hợp ở thời điểm khác và không tự thực hiện Cartesian product.

Bài học thuộc chương **Ghép vector** trong module `OBSERVABILITY_METRICS_PROMETHEUS`, phục vụ lộ trình vận hành Prometheus từ scrape, discovery và relabeling đến PromQL, thiết kế nhãn, recording/alerting rules, TSDB, Grafana và tối ưu hiệu năng/cardinality.

Sau bài này, bạn có thể:

1. Diễn giải từng bước một phép toán vector-vector.
2. Xác định khóa matching mặc định và khi dùng `on(...)`, `ignoring(...)`.
3. Nhận diện và xử lý ghép một-một, nhiều-một, một-nhiều.
4. Biết khi nào `group_left(label...)` và `group_right(label...)` có thể mang thêm nhãn.
5. Phân biệt phép toán giá trị `+ - * / > ==` với các toán tử tập hợp `and`, `or`, `unless`.
6. Tránh lầm tưởng `bool` đồng nghĩa điều kiện SQL WHERE.
7. Sử dụng metric inventory/info để làm giàu nhãn hoặc phát hiện target thiếu.
8. Debug `No data`, `many-to-many matching not allowed` và kết quả bị nhân sai nhãn.
9. Viết truy vấn PromQL đúng ngữ nghĩa khi so sánh các metric theo job/instance/route.

## 2. Tư duy bằng hình: vector matching hoạt động ở một mốc đánh giá

Giả sử hai metric đã được tổng hợp thành **float samples**:

~~~text
requests_per_second{job="checkout",instance="a"} 100
requests_per_second{job="checkout",instance="b"} 40
requests_per_second{job="checkout",instance="c"} 50

errors_per_second{job="checkout",instance="a"} 4
errors_per_second{job="checkout",instance="b"} 2
~~~

Các metric trên là **metric giả định** để học phép ghép; hệ thống thực tế thường tạo chúng bằng `rate()` trên HTTP request counters rồi `sum by(...)`.

Muốn tính **tỷ lệ lỗi** mỗi instance, ta viết:

~~~promql
errors_per_second / requests_per_second
~~~

Kết quả kỳ vọng:

~~~text
{job="checkout",instance="a"} 0.04
{job="checkout",instance="b"} 0.05
~~~

Instance c chỉ có requests, không có errors; ở phép chia vector-vector mặc định, **không có một cặp matched cho c**, nên c **không xuất hiện**, chứ không tự được tính tỷ lệ lỗi 0.

~~~mermaid
flowchart LR
    subgraph L["LHS: errors_per_second"]
      A1["a: 4"]
      B1["b: 2"]
    end
    subgraph R["RHS: requests_per_second"]
      A2["a: 100"]
      B2["b: 40"]
      C2["c: 50"]
    end
    A1 -->|"match a"| A2
    B1 -->|"match b"| B2
    C2 -.->|"không có LHS"| X["Không sinh sample"]
    A2 --> O1["4/100 = 0.04"]
    B2 --> O2["2/40 = 0.05"]
~~~

**Điểm khác SQL:** nếu dùng SQL LEFT JOIN với bảng requests ở bên trái, bạn có thể giữ c với các cột lỗi là `NULL`. Trong phép chia vector-vector PromQL mặc định, mẫu không khớp bị bỏ. Một vài phiên bản PromQL mới có **fill modifiers ở trạng thái thử nghiệm**, nhưng đó là tính năng riêng có điều kiện bật và không biến PromQL thành SQL.

## 3. Quy trình đọc một biểu thức ghép vector theo bảy bước

Với bất kỳ biểu thức như:

~~~promql
A / on(job, instance) group_left B
~~~

đừng chỉ đọc nó là “A chia B theo job và instance”. Hãy đi theo thứ tự:

1. **Xác định kiểu mỗi vế:** scalar, instant vector hay range vector? `rate(counter[5m])` trả instant vector, còn `counter[5m]` là range vector và không thể trực tiếp dùng làm toán hạng số học vector-vector.
2. **Liệt kê các series hiện diện tại evaluation time:** đọc nhãn và giá trị mẫu của A, B; có thể thiếu mẫu vì stale, lookback, scrape lỗi hoặc chưa từng sinh metric.
3. **Chọn khóa matching:** mặc định dùng bộ nhãn của các series, trừ tên metric; `on(...)` chỉ xét nhãn liệt kê; `ignoring(...)` bỏ những nhãn liệt kê.
4. **Kiểm tra số mẫu trên từng khóa:** một-một, nhiều-một, một-nhiều hay nhiều-nhiều? Nếu nhiều-một/một-nhiều, một phép toán số học/so sánh phải có group modifier tương ứng.
5. **Tìm cặp mẫu:** mẫu không có counterpart bị loại với semantics mặc định. Mẫu không có cặp không tự được điền 0.
6. **Thực hiện phép toán trên giá trị:** chia, nhân, trừ hoặc so sánh; với `bool` thì so sánh đã match tạo 0/1. Kiểm tra cả quy tắc loại sample khi kiểu histogram không hợp lệ.
7. **Xác định nhãn kết quả:** grouping key và group modifier quyết định nhãn nào còn; với phép toán số học có vector, tên metric bị loại. Kiểm tra bằng Prometheus Table thay vì suy từ SQL SELECT.

Nếu một bước không có dữ liệu/không match, bước sau không thể “tự sửa” bằng cách đổi tên biểu thức.

## 4. Ghép một-một: trường hợp đơn giản nhất

### 4.1. Ghép nhãn mặc định

Hai metric:

~~~text
errors_per_second{job="checkout",instance="a"} 4
errors_per_second{job="checkout",instance="b"} 2

requests_per_second{job="checkout",instance="a"} 100
requests_per_second{job="checkout",instance="b"} 40
~~~

Truy vấn:

~~~promql
errors_per_second / requests_per_second
~~~

Ở trạng thái mặc định, Prometheus tìm các cặp có **tập nhãn và giá trị nhãn khớp nhau**, không tính tên metric `__name__` như khóa ghép thông thường.

| Khóa nhãn | Giá trị bên trái | Giá trị bên phải | Kết quả |
| --- | ---: | ---: | ---: |
| `job=checkout,instance=a` | 4 | 100 | 0,04 |
| `job=checkout,instance=b` | 2 | 40 | 0,05 |

Mọi khóa có đúng một mẫu bên trái và đúng một mẫu bên phải là **one-to-one**.

### 4.2. Một nhãn phụ có thể làm mất cặp

Giờ phía lỗi có thêm nhãn `code`:

~~~text
errors_per_second{job="checkout",instance="a",code="500"} 4
requests_per_second{job="checkout",instance="a"} 100
~~~

Truy vấn mặc định:

~~~promql
errors_per_second / requests_per_second
~~~

**Không ghép được** cặp này vì LHS có nhãn `code="500"` còn RHS không có. Kết quả có thể là vector rỗng dù cả hai metric đều hiện diện. Đây là một lỗi thường gặp khi đọc kết quả `No data` như “tỷ lệ lỗi bằng 0”.

Nếu bạn biết mọi nhãn cần ghép là `job` và `instance`, sửa thành:

~~~promql
errors_per_second
/
on(job, instance)
requests_per_second
~~~

Với mỗi khóa chỉ một series mỗi phía, biểu thức ghép được và trả **0,04**.

Một cách khác:

~~~promql
errors_per_second
/
ignoring(code)
requests_per_second
~~~

Câu này bỏ nhãn `code` khi xác định cặp. Tuy nhiên nếu các series còn khác nhau ở `namespace`, `pod` hoặc `region`, chúng vẫn có thể không match. Đây là điểm khác biệt giữa `on` và `ignoring`.

### 4.3. `on(...)` và `ignoring(...)`

| Modifier | Quy tắc matching | Ví dụ |
| --- | --- | --- |
| Không modifier | So toàn bộ nhãn (trừ metric name) | `A / B` |
| `on(job,instance)` | Chỉ so `job` và `instance` | `A / on(job,instance) B` |
| `ignoring(code)` | So mọi nhãn còn lại sau khi bỏ `code` | `A / ignoring(code) B` |
| `on(service,cluster)` | Chỉ so `service,cluster` | Dùng khi đã aggregate về mỗi service/cluster |
| `ignoring(instance,pod)` | Bỏ `instance,pod` khỏi khóa | Nguy hiểm nếu phía còn nhiều series trùng khóa |

**Dùng `on` khi xác định rõ khóa nghiệp vụ**, dùng `ignoring` khi chỉ có vài nhãn dư cần bỏ. Không dùng `on(instance)` nếu tên instance có thể xuất hiện ở nhiều cluster/job; một khóa thiếu `cluster` hoặc `namespace` có thể gây ghép sai hoặc lỗi trùng khóa.

## 5. Không chỉ khớp nhãn: cardinality của khóa ghép mới là quyết định

Giả sử bạn có tỷ lệ lỗi theo HTTP status code:

~~~text
http_errors_by_code_per_second{job="checkout",instance="a",code="500"} 4
http_errors_by_code_per_second{job="checkout",instance="a",code="503"} 1
http_errors_by_code_per_second{job="checkout",instance="b",code="500"} 2
~~~

Phía tổng requests:

~~~text
http_requests_per_second{job="checkout",instance="a"} 100
http_requests_per_second{job="checkout",instance="b"} 40
~~~

Nếu thử:

~~~promql
http_errors_by_code_per_second
/
on(job,instance)
http_requests_per_second
~~~

thì với khóa `job=checkout,instance=a` có **hai series** phía trái nhưng chỉ một phía phải. Đây là quan hệ **many-to-one**. Với phép chia số học, PromQL không tự nhân bản mẫu RHS như SQL JOIN. Nó đòi hỏi bạn khai báo quan hệ qua `group_left`.

### 5.1. Ghép nhiều-một với `group_left`

~~~promql
http_errors_by_code_per_second
/
on(job,instance) group_left
http_requests_per_second
~~~

Đọc từng bước:

1. LHS có 3 mẫu: a/500=4, a/503=1, b/500=2.
2. RHS có 2 mẫu: a=100, b=40.
3. Khóa matching là `job,instance`.
4. LHS có nhiều mẫu cho khóa a; RHS có một mẫu trên mỗi khóa.
5. `group_left` tuyên bố **phía trái là phía nhiều**.
6. Tính mỗi cặp: 4/100=0,04; 1/100=0,01; 2/40=0,05.
7. Kết quả giữ phân biệt `code` từ phía nhiều để các series không bị trùng.

Kết quả minh họa:

~~~text
{job="checkout",instance="a",code="500"} 0.04
{job="checkout",instance="a",code="503"} 0.01
{job="checkout",instance="b",code="500"} 0.05
~~~

Đây là **tỷ lệ lỗi theo từng status code trong tổng request của instance**, không phải tỷ lệ lỗi gộp của tất cả instance.

### 5.2. Tại sao không thể thay thế bằng `ignoring(code)`?

Nếu dùng:

~~~promql
http_errors_by_code_per_second
/
ignoring(code)
http_requests_per_second
~~~

Prometheus vẫn nhìn thấy **hai series phía trái cho một khóa**. `ignoring` chỉ sửa **khóa ghép**, không tự cho phép many-to-one.

Cần thêm `group_left`:

~~~promql
http_errors_by_code_per_second
/
ignoring(code) group_left
http_requests_per_second
~~~

Đây là hai mối quan hệ độc lập:

- `on/ignoring`: **theo nhãn nào** mà hai mẫu được coi là phù hợp?
- `group_left/group_right`: **phía nào được phép có nhiều mẫu** trên cùng một khóa?

### 5.3. Khi không cần `group_left`

Nếu mục tiêu là **tỷ lệ lỗi tổng của mỗi instance**, có thể giảm phía lỗi về một mẫu/instance trước:

~~~promql
sum by (job, instance) (
  http_errors_by_code_per_second
)
/
on(job, instance)
http_requests_per_second
~~~

Lúc này cả hai phía **mỗi khóa một sample**, nên quan hệ trở về one-to-one. Đây thường là cách đơn giản và an toàn hơn khi không cần giữ `code` trong kết quả.

**Nguyên tắc:** tổng hợp theo mức ý nghĩa mong muốn **trước khi matching** có thể tránh nhiều câu lệnh `group_left` phức tạp và giảm số series đầu ra.

## 6. `group_right`: một-một bên trái, nhiều bên phải

`group_right` là trường hợp đối xứng với `group_left`: **phía phải** có nhiều series cho cùng khóa, phía trái chỉ có một.

Giả sử giá dùng tài nguyên CPU tính theo mỗi core-hour cho một instance:

~~~text
cpu_core_cost_per_hour{job="compute",instance="node-a"} 0.20
~~~

Và tốc độ sử dụng CPU, mỗi Pod một series:

~~~text
pod_cpu_usage_cores{job="compute",instance="node-a",pod="api"} 2
pod_cpu_usage_cores{job="compute",instance="node-a",pod="worker"} 3
~~~

Câu hỏi: chi phí CPU ước tính mỗi giờ của từng Pod là bao nhiêu?

~~~promql
cpu_core_cost_per_hour
*
on(job,instance) group_right
pod_cpu_usage_cores
~~~

Kết quả:

~~~text
{job="compute",instance="node-a",pod="api"} 0.40
{job="compute",instance="node-a",pod="worker"} 0.60
~~~

Đơn vị ví dụ: tiền/giờ, nếu giá CPU đã cho bằng tiền/(core·giờ) và metric usage đo core trung bình ở mốc đánh giá. Đây chỉ là ví dụ phép ghép, chưa tính chính sách billing thực tế.

**Đọc cú pháp:** `group_right` không có nghĩa “RIGHT JOIN để giữ cả row chưa match”. Nó có nghĩa **cho phép phía phải có nhiều series trên cùng khóa matching**. Những sample RHS không có giá RHS? Không: ở đây RHS là phía Pod, và nếu Pod không tìm được mẫu giá tương ứng, kết quả của phép nhân mặc định vẫn **không có sample cho Pod đó**.

### 6.1. Đảo hai vế cũng đổi phép toán khi không giao hoán

Với phép nhân, có thể đổi thứ tự hai vế và chuyển `group_right` sang `group_left` mà không đổi giá trị số:

~~~promql
pod_cpu_usage_cores
*
on(job,instance) group_left
cpu_core_cost_per_hour
~~~

Nhưng với phép chia hoặc trừ, `A/B` **không** bằng `B/A` và `A-B` không bằng `B-A`. Không được đổi vị trí chỉ để làm query hết lỗi mà quên sửa công thức nghiệp vụ.

## 7. Mang nhãn từ phía “one” qua `group_left(label...)`

Một use case rất phổ biến là **làm giàu dữ liệu bằng metadata**, ví dụ lấy nhãn `team` và `region` từ info metric.

Giả sử CPU usage per instance:

~~~text
process_cpu_seconds_per_second{job="checkout",instance="a"} 0.65
process_cpu_seconds_per_second{job="checkout",instance="b"} 0.40
~~~

Metadata metric (giả định, giá trị gauge **luôn bằng 1**):

~~~text
target_info{job="checkout",instance="a",team="payments",region="vn"} 1
target_info{job="checkout",instance="b",team="payments",region="sg"} 1
~~~

Muốn lấy metadata của RHS và giữ giá trị CPU usage:

~~~promql
process_cpu_seconds_per_second
*
on(job, instance) group_left(team, region)
target_info
~~~

Mỗi sample CPU nhân với 1, giá trị không đổi. Nhãn `team` và `region` từ **phía one** (RHS) được thêm vào kết quả:

~~~text
{job="checkout",instance="a",team="payments",region="vn"} 0.65
{job="checkout",instance="b",team="payments",region="sg"} 0.40
~~~

**Lưu ý:** đây là ví dụ metric `target_info` được thiết kế có duy nhất một series cho mỗi cặp `job,instance`, với `team/region` là metadata. Nó không phải bảng SQL riêng; vẫn là **metric có giá trị số** để phép nhân thực hiện được.

### 7.1. Khi nào điều này thất bại?

Nếu cùng `job=checkout,instance=a` có **hai** series `target_info`, ví dụ metadata từ hai nguồn hoặc thay đổi nhãn team khiến hai series cùng hiện diện trong lookback:

~~~text
target_info{job="checkout",instance="a",team="payments",region="vn"} 1
target_info{job="checkout",instance="a",team="legacy",region="vn"} 1
~~~

RHS không còn duy nhất cho khóa `job,instance`. Query có thể báo lỗi **multiple matches for labels** hoặc **many-to-many matching not allowed** thay vì tự chọn một nhãn team.

Để sửa:

1. Xác định nguồn nào chịu trách nhiệm phát `target_info`.
2. Kiểm tra sự thay đổi metadata, rollout và bộ nhãn.
3. Lọc hoặc tổng hợp về **một series đúng nghĩa** trên mỗi khóa matching; không dùng `max` ngẫu nhiên để che dữ liệu mâu thuẫn.
4. Nếu không cần metadata, bỏ phép ghép và truy vấn trực tiếp CPU usage.

### 7.2. Không đem nhãn động vào dữ liệu vô hạn

Nhãn `team`, `region` thường có tập giá trị hữu hạn; còn `user_id`, `order_id`, `request_id` có thể tăng theo từng sự kiện. Thêm metadata có cardinality cao bằng `group_left(...)` làm số tập nhãn và chi phí recording/remote write tăng.

Hãy đánh giá mục đích dashboard/alert trước khi giữ thêm nhãn; metadata dùng để diễn giải chi phí nên ổn định và có owner rõ.

## 8. Vì sao many-to-many bị từ chối cho phép toán số học/so sánh?

Giả sử lỗi theo `code`:

~~~text
errors{job="checkout",instance="a",code="500"} 4
errors{job="checkout",instance="a",code="503"} 1
~~~

và requests theo `method`:

~~~text
requests{job="checkout",instance="a",method="GET"} 100
requests{job="checkout",instance="a",method="POST"} 50
~~~

Bạn viết:

~~~promql
errors / on(job,instance) group_left requests
~~~

Cả LHS lẫn RHS đều có **hai mẫu cho cùng khóa** `job=checkout,instance=a`. PromQL không thể biết:

- 4 lỗi 500 thuộc bao nhiêu GET, bao nhiêu POST?
- 1 lỗi 503 thuộc bao nhiêu GET, bao nhiêu POST?
- Có nên ghép mỗi code với từng method thành bốn phép chia?

SQL có thể tạo **4 hàng kết quả** khi JOIN bằng khóa `job,instance` và để bạn tự giải thích. PromQL **không tự tạo Cartesian product** cho arithmetic/comparison. Nó báo lỗi matching vì kết quả không thể xác định duy nhất bằng bộ nhãn/semantics đã khai báo.

### 8.1. Sửa bằng cách chọn câu hỏi nghiệp vụ

Nếu cần **tỷ lệ lỗi tổng trên instance**, gộp cả hai vế về cùng khóa:

~~~promql
sum by (job,instance) (errors)
/
on(job,instance)
sum by (job,instance) (requests)
~~~

Nếu cần **tỷ lệ lỗi theo method**, metric lỗi cũng phải có nhãn `method` đáng tin cậy, rồi aggregate theo `job,instance,method` ở cả hai phía.

Không được suy đoán `code=500` phân bổ như thế nào giữa GET/POST nếu dữ liệu gốc không có nhãn method. Đây là **thiếu thông tin đo lường**, không phải vấn đề cú pháp cần khắc phục bằng thêm `group_left`.

### 8.2. Dấu hiệu lỗi quan trọng

| Lỗi/triệu chứng | Cách hiểu |
| --- | --- |
| `many-to-many matching not allowed: matching labels must be unique on one side` | Khóa ghép không duy nhất ở phía cần là “one” hoặc ở cả hai phía |
| `multiple matches for labels: grouping labels must ensure unique matches` | Kết quả có khả năng tạo các series không phân biệt được nhãn |
| Query trả vector rỗng | Có thể không có cặp khớp, chứ không phải tự động giá trị 0 |
| Query chạy nhưng trả rất ít series | Nhiều mẫu không khớp do nhãn khác nhau hoặc thiếu telemetry |
| Nhân/chia sai tỷ lệ sau đổi nhãn | Ghép sai khóa hoặc trùng số series đầu vào |

Không thêm group modifier theo cách “thử cho đến khi chạy được”. Xác định đúng **khóa và mức độ tổng hợp** mới là bước sửa có ý nghĩa.

## 9. Khác biệt giữa phép toán số học/so sánh và toán tử tập hợp

PromQL có ba toán tử tập hợp (*logical/set*) trên instant vectors:

- `and`: giao theo sự **hiện diện**.
- `or`: hợp, ưu tiên mẫu LHS khi hai phía matching.
- `unless`: giữ các mẫu LHS **không tìm thấy** RHS phù hợp.

Khác biệt với arithmetic:

1. Chúng **không thực hiện phép tính trên giá trị sample**.
2. Chúng có semantics **matching nhiều-nhiều** theo nhãn để kiểm tra sự hiện diện.
3. Chúng **không dùng `group_left`/`group_right`**.
4. Chúng có thể dùng `on(...)` hoặc `ignoring(...)` để quyết định có matching về nhãn hay không.

### 9.1. `and`: giữ sample LHS nếu có RHS phù hợp

Giả sử:

~~~text
queue_depth{job="checkout",instance="a"} 87
queue_depth{job="checkout",instance="b"} 20

up{job="checkout",instance="a"} 0
up{job="checkout",instance="b"} 1
~~~

Muốn lấy queue cao **trên target đang scrape lỗi**:

~~~promql
(queue_depth > 50)
and on(job,instance)
(up == 0)
~~~

LHS chỉ còn a=87; RHS chỉ còn a=0; kết quả **giữ queue_depth của a với giá trị 87**. Đây là phép giao theo **sự hiện diện mẫu**, không nhân chia 87 và 0.

### 9.2. Cẩn thận `bool` trong `and`

Sai logic nếu muốn lọc chỉ target lỗi:

~~~promql
(queue_depth > 50)
and on(job,instance)
(up == bool 0)
~~~

`up == bool 0` trả **sample giá trị 0 cho target khỏe và 1 cho target lỗi**. Toán tử `and` **không đọc giá trị 0 là false**; nó chỉ thấy một sample **có mặt**, nên có thể giữ cả queue cao của target khỏe.

Cách đúng là dùng `up == 0` (lọc), hoặc tiếp tục lọc cờ bằng `(up == bool 0) == 1`.

### 9.3. `or`: bổ sung series khi LHS thiếu

Giả sử cần một giá trị tổng traffic cho panel không nhãn:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m]))
or vector(0)
~~~

Nếu biểu thức tổng không có sample, `vector(0)` có thể tạo fallback 0. Nhưng đó là **chính sách hiển thị**, không chứng minh dịch vụ khỏe.

Ở bài toán nhiều service, `vector(0)` **không có nhãn service**, nên không thể tạo một hàng 0 cho mỗi service chưa có dữ liệu. Muốn điền zero có nhãn đúng, cần nguồn danh tính kỳ vọng hoặc tập series làm mốc.

### 9.4. `unless`: phát hiện đối tượng chưa được quan sát

Giả sử có metric inventory do hệ thống quản lý phát:

~~~text
expected_target{job="checkout",instance="a"} 1
expected_target{job="checkout",instance="b"} 1
expected_target{job="checkout",instance="c"} 1

up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
~~~

Truy vấn:

~~~promql
expected_target
unless on(job,instance)
up
~~~

Kết quả:

~~~text
expected_target{job="checkout",instance="c"} 1
~~~

C biến mất khỏi metrics, còn b vẫn có `up=0` nên **không** bị `unless` coi là thiếu target. Cần alert `up==0` riêng nếu muốn phát hiện scrape failure.

`expected_target` là **metric minh họa được xây từ inventory**, không phải metric mặc định của Prometheus. Nếu inventory tự mất, truy vấn này cũng không thể sinh mẫu cho một danh tính mà nó không biết.

## 10. So sánh PromQL matching với SQL JOIN bằng cùng một dữ liệu

### 10.1. Hình dung hai bảng SQL

Giả sử có bảng:

**errors_by_code**

| job | instance | code | value |
| --- | --- | --- | ---: |
| checkout | a | 500 | 4 |
| checkout | a | 503 | 1 |
| checkout | b | 500 | 2 |

**requests_total**

| job | instance | value |
| --- | --- | ---: |
| checkout | a | 100 |
| checkout | b | 40 |
| checkout | c | 50 |

SQL có thể viết:

~~~sql
SELECT
    e.job, e.instance, e.code,
    e.value / NULLIF(r.value, 0) AS error_ratio
FROM errors_by_code AS e
INNER JOIN requests_total AS r
  ON e.job = r.job
 AND e.instance = r.instance;
~~~

Một SQL INNER JOIN như trên tạo ba hàng từ ba lỗi, vì SQL cho phép **một hàng requests ghép với nhiều hàng errors** mà không yêu cầu cú pháp group modifier.

Câu PromQL có cùng **mục đích tính toán số học**:

~~~promql
http_errors_by_code_per_second
/
on(job,instance) group_left
http_requests_per_second
~~~

Nhưng chúng không phải các ngôn ngữ tương đương, vì **bảng SQL là tập hàng** còn PromQL xử lý **mẫu time series** với matching cardinality rõ ràng.

### 10.2. Bảng so sánh semantics

| Khía cạnh | SQL JOIN | PromQL vector matching |
| --- | --- | --- |
| Đơn vị dữ liệu | Hàng trong các bảng | Sample tại một evaluation time trong instant vector |
| Khóa | Cột trong điều kiện `ON` | Nhãn theo mặc định hoặc `on/ignoring` |
| Thao tác sau ghép | `SELECT` biểu thức/các cột | Toán tử số học, so sánh, trigonometric hoặc set |
| Ghép một-nhiều | SQL JOIN hỗ trợ thông thường | Arithmetic/comparison cần `group_left/right` |
| Ghép nhiều-nhiều | Có thể sinh Cartesian product | Arithmetic/comparison từ chối nếu không unique |
| Hàng không match | Tùy INNER/LEFT/RIGHT/FULL JOIN, có thể chứa `NULL` | Arithmetic/comparison thường loại unmatched |
| Giá trị rỗng | Có SQL `NULL` | No sample là vắng series, **không phải 0 hoặc NULL** |
| Kết quả phép so sánh | Có thể dùng trong `WHERE` hoặc trả boolean | Mặc định lọc; `bool` trả sample 0/1 **chỉ cho mẫu đã match** |
| Bổ sung metadata | JOIN bảng phụ | Arithmetic với info metric và `group_left(label)` |
| Thời gian | Có thể dùng cột timestamp và điều kiện bất kỳ | Matching ở các vector cùng evaluation time, mỗi selector có thể đọc cửa sổ khác nhau |
| Kết quả nhận diện | Hàng có thể trùng cột | Các series kết quả phải phân biệt được tập nhãn |

### 10.3. PromQL không có cột tùy ý như SQL

Một metric `target_info{job,instance,team,region} 1` không phải bảng có các cột kiểu tùy ý. Nhãn là **chuỗi định danh series**, giá trị sample vẫn là số/histogram. Việc “mang nhãn team” qua `group_left(team)` không tương đương việc SELECT bất kỳ cột string từ nhiều bảng SQL.

Tương tự, PromQL không cung cấp phép “join bất kỳ đối tượng” nếu hai phía thiếu khóa phù hợp hoặc bạn muốn ghép theo điều kiện bất đẳng thức phức tạp như `A.time BETWEEN B.start AND B.end`. Muốn xử lý sự kiện/phân tích giao dịch, logs, traces hoặc SQL/database thường phù hợp hơn.

### 10.4. Ngoại lệ cần biết: fill modifiers là tính năng thử nghiệm

Tài liệu Prometheus hiện đại mô tả các modifier `fill(value)`, `fill_left(value)` và `fill_right(value)` có thể đặt giá trị thay thế cho **một phía không có cặp match** trong một số phép toán. Chúng chỉ dùng được **khi bật feature flag** `--enable-feature=promql-binop-fill-modifiers` ở phiên bản hỗ trợ, không phải semantics mặc định trên mọi Prometheus.

Ngay cả khi được bật:

- Chúng chỉ điền vào trường hợp **một phía có mẫu, phía còn lại thiếu mẫu**, không thể tự tạo đối tượng thiếu cả hai phía.
- Với `group_left/right` và nhãn mang từ phía không có sample, nhãn đó không thể tự đoán được.
- Không áp dụng cho các toán tử tập hợp `and/or/unless`.
- Bổ sung 0 vào mẫu số của phép chia có thể tạo `+Inf`; điền 0 **không đồng nghĩa dữ liệu thiếu thật sự bằng 0**.

Vì vậy trong bài học cơ bản và production không bật thử nghiệm, hãy mặc định **unmatched bị loại** với arithmetic/comparison, rồi thiết kế tín hiệu no-data riêng khi cần.

## 11. Ví dụ production: tỷ lệ lỗi 5xx theo service

HTTP server counter thường có nhãn `service`, `instance`, `status`, `method`. Muốn lấy **tỷ lệ request 5xx** theo từng service:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Ở đây:

1. `rate(...)` chuyển counter thành request/s trên từng series.
2. LHS `sum by(service)` gộp các nhãn `status,method,instance` của riêng request 5xx.
3. RHS `sum by(service)` gộp tổng mọi request.
4. Khóa ghép có một series per service ở mỗi phía.
5. Phép chia là **one-to-one**; không cần `group_left`.
6. Kết quả là tỷ lệ trong đoạn 0–1 nếu metric và selector đúng.

**Cạm bẫy:** nếu một service không có series `status=5xx` trong cửa sổ nhưng có total request, LHS có thể rỗng; kết quả chia sẽ rỗng cho service đó, không tự bằng 0.

### 11.1. Xử lý thiếu series 5xx có chủ đích

Với giả thiết tổng request/giây có dữ liệu cho những service cần hiển thị, có thể bổ sung mẫu số về dạng 0 làm mốc:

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
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Điểm quan trọng: `0 * total` mang **cùng nhãn service** để có thể tạo sample 0 cho service có total nhưng chưa có series 5xx. Không thể hiện service mà bản thân total cũng không có dữ liệu. Mẫu số bằng 0 vẫn cần xử lý theo semantics SLO/traffic.

### 11.2. Khi cần tỷ lệ 5xx theo route

Nếu muốn giữ nhãn `uri`:

~~~promql
sum by (service, uri) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on(service, uri)
sum by (service, uri) (
  rate(http_requests_total[5m])
)
~~~

Hai vế cùng tổng hợp về khóa `service,uri`, nên vẫn ghép one-to-one. Tuy nhiên `uri` phải là **route template ổn định**, không phải URL chứa ID của từng request; nếu không sẽ tạo nhiều series có cardinality cao và gây khó tính SLO.

## 12. Debug vector matching bằng kiểm tra từng vế

Khi truy vấn trả No data hoặc lỗi many-to-many, hãy điều tra theo **thứ tự**, không sửa ngẫu nhiên.

### 12.1. Bước A: kiểm tra LHS và RHS độc lập

Ví dụ query:

~~~promql
http_errors_by_code_per_second
/
on(job,instance) group_left
http_requests_per_second
~~~

Chạy riêng:

~~~promql
http_errors_by_code_per_second
~~~

~~~promql
http_requests_per_second
~~~

Trong Prometheus Expression Browser ở dạng **Table**, ghi lại:

- Nhãn thực sự có mặt ở từng series.
- Có `job`/`instance`/`cluster` như kỳ vọng không?
- Có series bị thiếu, đang stale hoặc chưa được exporter sinh ra không?
- Mẫu có giá trị 0, `NaN` hay là native histogram sample không?

### 12.2. Bước B: đếm số series trên khóa matching

~~~promql
count by (job, instance) (
  http_errors_by_code_per_second
)
~~~

~~~promql
count by (job, instance) (
  http_requests_per_second
)
~~~

Với ví dụ:

~~~text
LHS checkout/a: 2, checkout/b: 1
RHS checkout/a: 1, checkout/b: 1
~~~

Vậy **LHS là phía nhiều, RHS là phía một**. Có thể dùng `group_left`.

Để phát hiện khóa bị trùng ở phía lẽ ra duy nhất:

~~~promql
count by (job, instance) (
  http_requests_per_second
) > 1
~~~

Nếu biểu thức trả sample, phải kiểm tra vì RHS không còn là “one” như dự kiến. Đếm theo **đúng khóa mà query dùng**; nếu query thật dùng `on(cluster,namespace,job,instance)`, phải đưa đầy đủ các nhãn đó vào `count by(...)`.

### 12.3. Bước C: so sánh các nhãn khác nhau

Nếu LHS có `pod`, RHS chỉ có `instance`, matching mặc định thất bại. Không nên lập tức dùng `ignoring(pod)` nếu `instance` không unique. Hãy hỏi:

1. Chúng có thực sự biểu diễn cùng một instance không?
2. Một `instance` có thể thuộc hai cluster không?
3. Có metadata như `region`/`environment` cũng cần nằm trong khóa không?
4. Cần tính theo Pod hay tổng hợp theo service?
5. Khi thay đổi Pod, có giữ danh tính ổn định của service không?

Nếu mục tiêu là **toàn service**, thường nên tổng hợp:

~~~promql
sum by (cluster, service) (metric_a)
/
on(cluster, service)
sum by (cluster, service) (metric_b)
~~~

thay vì cố ghép mọi series theo IP/Pod.

### 12.4. Bước D: kiểm tra cặp không match, không mặc định bằng zero

Nếu target c chỉ có `requests_per_second` nhưng không có `errors_per_second`, hãy xác định:

- Exporter chỉ tạo metric lỗi sau lần lỗi đầu tiên?
- Metric lỗi bị `metric_relabel_configs` drop?
- Một status code không xuất hiện nhưng cần coi là 0?
- Cả target có `up=0` hoặc biến mất khỏi discovery?
- Query đọc ở thời điểm không có sample hay đang bị lệch `offset`?

Khi không thể phân biệt “0 lỗi” với “mất telemetry”, hãy báo rõ giới hạn trong dashboard và có alert scrape/no-data riêng.

### 12.5. Bước E: xem loại sample và annotations

Trong PromQL hiện đại, vector có thể chứa **float samples** hoặc **native histogram samples**. Những phép toán số học không hỗ trợ mọi kết hợp loại mẫu:

- Float/float hỗ trợ các toán số học thông thường.
- Histogram/float có quy tắc hạn chế (nhân; chia với histogram ở bên trái).
- Float/histogram hoặc histogram/histogram có các phép không hợp lệ; Prometheus có thể loại sample và kèm info/warn annotations.
- So sánh histogram-histogram hỗ trợ `==`/`!=` nhưng không hỗ trợ so sánh thứ tự; float/histogram không phải phép so sánh hợp lệ.

Do đó **kết quả bị thiếu không chỉ do matching labels**. Cần kiểm tra kiểu mẫu và thông báo của Prometheus nếu đang làm việc với native histograms.

## 13. Thời gian đánh giá và matching: không phải temporal SQL join

Giả sử bạn muốn so sánh traffic hiện tại với tuần trước:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
-
on(service)
sum by (service) (
  rate(http_requests_total[5m] offset 1w)
)
~~~

Tại mỗi evaluation time T:

- Vế trái lấy tốc độ request trong khoảng gần **T**.
- Vế phải lấy tốc độ request trong khoảng gần **T − 1 tuần**.
- Sau khi mỗi vế trở thành instant vector, Prometheus ghép **theo nhãn service**, không cần timestamp hai phía bằng nhau tại nguồn.

Nếu tuần trước service có nhãn `service="billing-old"` nhưng hôm nay dùng `service="billing"`, hai mẫu không tự match. Cần một thiết kế giữ schema nhãn ổn định hoặc recording rule chuyển tiếp phù hợp, không dùng `on()` để giả vờ rằng hai tên khác nhau bằng nhau.

Khi chạy range query, phép ghép được đánh giá **lặp lại ở từng bước**. Không có phép JOIN giữa mọi sample trong hai range vectors; muốn so sánh phân phối/cửa sổ cần hàm `rate`, `increase`, `avg_over_time` hoặc subquery trước.

## 14. Kết hợp labels và cảnh báo: tránh sai semantics

### 14.1. Một alert tỷ lệ lỗi theo service

~~~yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{job="checkout",status=~"5.."}[5m])
            )
            /
            on(service)
            sum by (service) (
              rate(http_requests_total{job="checkout"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ 5xx của {{ $labels.service }} vượt 5%"
          description: "Lỗi 5xx chiếm trên 5% traffic trong 10 phút."
~~~

Phép so sánh cuối **không dùng `bool`**, vì Prometheus alerting coi **sự hiện diện của sample** là điều kiện kích hoạt. Nếu `> bool 0.05`, các series khỏe còn có sample giá trị 0 và có thể bị alert.

### 14.2. Đừng làm mất cluster khi ghép

Trong môi trường nhiều cluster, nếu `service="checkout"` xuất hiện ở cả `prod-a` và `prod-b`, gộp theo service **không phân biệt cluster**:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

Nó có thể chủ đích tạo SLI toàn cầu, nhưng nếu alert cần **phân biệt sự cố theo cluster**, phải giữ khóa:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on(cluster, service)
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
~~~

**Thiết kế matching key trước khi viết alert** giúp cảnh báo không gộp nhầm hai hệ thống có trạng thái khác nhau.

### 14.3. Có matched sample không đồng nghĩa đúng ngữ nghĩa

Nếu một bên có tổng traffic và bên kia là một gauge đo số kết nối, PromQL vẫn có thể cho phép:

~~~promql
http_requests_per_second / on(job,instance) active_connections
~~~

Nhưng kết quả là request/s trên một kết nối, **không phải tỷ lệ lỗi**. Nhãn match đúng chỉ là điều kiện kỹ thuật; công thức nghiệp vụ còn phải đúng **đại lượng, đơn vị và khoảng thời gian**.

## 15. So sánh các lỗi phổ biến

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Hai metric riêng có dữ liệu, phép chia rỗng | Nhãn khác nhau, không có matching pair | So sánh nhãn ở Table, dùng `on/ignoring` có chủ đích |
| Dùng `ignoring(status)` nhưng vẫn lỗi many-to-one | Phía LHS có nhiều status cho một khóa | Thêm `group_left` nếu cần per-status hoặc tổng hợp trước |
| Dùng `group_left` nhưng bị duplicate RHS | Một khóa RHS có hai series | Sửa dữ liệu/selector RHS để duy nhất trên khóa |
| Lỗi many-to-many | Cả hai phía chứa nhiều series trên cùng khóa | Tổng hợp lại theo mức ý nghĩa; không ép Cartesian product |
| Tỷ lệ lỗi trống ở service chưa có 5xx | Counter 5xx chưa tạo series | Xử lý fallback theo total một cách có chủ đích |
| `and` vẫn giữ target khỏe | RHS dùng `up == bool 0` vẫn có sample 0 | Dùng `up == 0` để lọc RHS |
| Dùng `or vector(0)` nhưng thiếu nhãn service | Fallback `vector(0)` không có nhãn | Dùng anchor có nhãn/inventory hoặc xử lý No data |
| Phép chia bị `+Inf` | Mẫu số bằng 0 hoặc điền 0 khi thiếu | Kiểm tra dữ liệu, traffic guard và division semantics |
| Ghép nhầm cluster | Khóa `on(instance)` hoặc `on(service)` quá hẹp | Giữ `cluster,namespace,job` khi cần |
| Nhãn team nhảy liên tục | Hai series `target_info` cùng khóa do rollout | Giữ một series metadata hợp lệ, xem staleness/lookback |
| Kết quả có ít series hơn dự tính | No match, comparison filter, sample type không hợp lệ | Xem từng vế, matching keys và annotations |
| Group modifier bị lỗi khi dùng với `and` | `group_left/right` không hỗ trợ set operators | Chỉ dùng `on/ignoring` với `and/or/unless` |
| Thay `A/B` bằng `B/A` để hết lỗi | Thứ tự toán hạng đổi ý nghĩa phép chia | Chọn đúng numerator/denominator |
| Coi `No data` là 0 | Sample bị thiếu khác với giá trị 0 | Kiểm tra `up`, `absent()` và dữ liệu kỳ vọng |
| Dùng group_left để gắn user ID | Nhãn từ metadata có cardinality cao | Giữ nhãn ổn định, tránh dữ liệu theo request |
| Metric name bất ngờ biến mất | Arithmetic vector-vector bỏ tên metric | Đặt tên recording rule rõ nghĩa; xem Table |
| So sánh `bool` vẫn không có mẫu cho target mất | `bool` chỉ trả 0/1 cho cặp đã match | Dùng inventory/absent cho thiếu dữ liệu |

## 16. Bài tập thực hành từng bước

### Bài 1 — Khóa mặc định

Cho:

~~~text
A{job="api",instance="a",region="vn"} 20
B{job="api",instance="a"} 5
~~~

Truy vấn:

~~~promql
A / B
~~~

có ghép được không?

**Đáp án:** Không, bộ nhãn khác nhau vì `region`. Nếu thực sự cần ghép theo `job,instance` và mỗi khóa unique, dùng `A / on(job,instance) B`. Khi đó giá trị là **4**.

### Bài 2 — Quan hệ nhiều-một

Cho:

~~~text
errors{job="api",instance="a",code="500"} 5
errors{job="api",instance="a",code="503"} 2

requests{job="api",instance="a"} 100
~~~

Viết tỷ lệ lỗi theo code.

**Đáp án:**

~~~promql
errors / on(job,instance) group_left requests
~~~

Kết quả code 500 = 0,05; code 503 = 0,02.

### Bài 3 — Phân biệt `on` và `group_left`

Tại sao:

~~~promql
errors / on(job,instance) requests
~~~

có thể lỗi dù key đã đúng?

**Đáp án:** `on(...)` chỉ sửa khóa matching; nếu `errors` có nhiều code trên cùng khóa và `requests` một mẫu, vẫn là quan hệ many-to-one cần `group_left` hoặc tổng hợp errors trước.

### Bài 4 — Metadata join

CPU gauge mỗi instance, metadata `target_info` giá trị 1 và có nhãn `team`. Viết query thêm team mà không đổi giá trị.

**Đáp án:**

~~~promql
process_cpu_usage
*
on(job,instance) group_left(team)
target_info
~~~

Điều kiện: `target_info` chỉ có **một series per job,instance**, và các nhãn/giá trị số có ý nghĩa như giả định.

### Bài 5 — Đếm duplicate keys

Metric `target_info` phải unique theo `job,instance`. Viết biểu thức chỉ tìm những khóa có nhiều series.

**Đáp án:**

~~~promql
count by (job,instance) (target_info) > 1
~~~

Kết quả có sample ở những khóa không còn duy nhất.

### Bài 6 — Many-to-many không thể tự ghép

Phía lỗi có nhiều `code`, phía tổng request có nhiều `method` trên cùng `job,instance`. Làm thế nào để có tỷ lệ lỗi tổng?

**Đáp án:** tổng hợp hai phía về một sample per khóa trước:

~~~promql
sum by (job,instance) (errors)
/
on(job,instance)
sum by (job,instance) (requests)
~~~

Không tạo ra phân phối lỗi theo method nếu dữ liệu nguồn không chứa nhãn method ở metrics lỗi.

### Bài 7 — SQL LEFT JOIN khác `group_left` thế nào?

Một Pod `c` có traffic nhưng không có metric lỗi. Khi dùng phép chia errors/requests với `group_left`, kết quả có tự tạo c=0 không?

**Đáp án:** Không. `group_left` chỉ cho phép **nhiều series phía trái ghép một series phía phải**; unmatched vẫn bị loại theo semantics mặc định. Muốn bù 0 phải xác định rõ ý nghĩa nghiệp vụ, có series làm anchor và không đánh đồng missing telemetry với 0 lỗi.

### Bài 8 — `unless` phát hiện mất target

Inventory kỳ vọng ba target a, b, c; `up` có a=1, b=0. Query nào trả c?

**Đáp án:**

~~~promql
expected_target unless on(job,instance) up
~~~

C là target không có sample `up` tương ứng. B vẫn có `up=0` nên không bị đánh dấu missing.

### Bài 9 — Cạm bẫy `bool`

Tại sao query này không chỉ giữ queue của target down?

~~~promql
(queue_depth > 50)
and on(job,instance)
(up == bool 0)
~~~

**Đáp án:** RHS có sample cho cả target `up=1`, chỉ là giá trị cờ 0. `and` xét **sự hiện diện**, không coi 0 là false. Dùng `up == 0`.

### Bài 10 — So sánh theo cluster

Cùng `service="checkout"` tồn tại ở hai cluster. Để tính tỷ lệ lỗi riêng theo cluster, cần giữ nhãn nào ở hai phía?

**Đáp án:** tổng hợp theo `by(cluster,service)`, dùng `on(cluster,service)` cho phép chia. Không chỉ dùng `on(service)` nếu mục tiêu là SLI từng cluster.

## 17. Checklist trước khi triển khai truy vấn ghép vector

- [ ] Xác định LHS/RHS là instant vectors và giá trị mỗi sample có cùng ý nghĩa thời gian.
- [ ] Chạy riêng hai vế để xem nhãn, giá trị và sample types.
- [ ] Chọn khóa matching đủ phân biệt `cluster,namespace,job,instance` hoặc `service`.
- [ ] Biết `on(...)` **chỉ xét** nhãn liệt kê; `ignoring(...)` **bỏ qua** nhãn liệt kê.
- [ ] Đếm số series trên mỗi khóa ở LHS/RHS trước khi chọn group modifier.
- [ ] Không dùng `group_left/right` nếu có thể tổng hợp về one-to-one theo câu hỏi nghiệp vụ.
- [ ] `group_left` chỉ dùng khi **LHS nhiều**, `group_right` khi **RHS nhiều**.
- [ ] Nhãn trong `group_left(label...)`/`group_right(label...)` được lấy từ phía one; phải kiểm chứng uniqueness.
- [ ] Không nhầm `group_left` với SQL LEFT JOIN giữ unmatched rows.
- [ ] Arithmetic/comparison mặc định loại unmatched; No data không tự bằng 0.
- [ ] Không ép ghép many-to-many bằng cách bỏ nhãn quan trọng.
- [ ] Dùng `and/or/unless` khi mục tiêu là quan hệ **hiện diện**, không tính toán giá trị.
- [ ] Không dùng `bool` RHS của `and` như mệnh đề WHERE boolean.
- [ ] Khi điền zero, có nguồn nhãn anchor đáng tin cậy và xử lý chia 0/no-data.
- [ ] Giữ `rate()` trước tổng hợp counters và ghép cùng cửa sổ phù hợp.
- [ ] Đọc kết quả ở dạng Table, kiểm tra nhãn output và tên recording rules.
- [ ] Với native histogram, kiểm tra loại sample và annotations nếu output bị loại.
- [ ] Tránh thêm metadata có cardinality cao vào series/recording rules.
- [ ] Cảnh báo scrape failure, missing targets/metrics riêng với tỷ lệ lỗi.
- [ ] Không dùng feature thử nghiệm như `fill` nếu chưa có yêu cầu/version/flag rõ ràng.
- [ ] Chạy `promtool check rules` và thử query trên dữ liệu thật trước khi dùng alert production.

**Điểm cần nhớ:** Đọc vector matching PromQL theo trình tự **hai tập sample → khóa nhãn → số mẫu mỗi khóa → modifier cardinality → tìm cặp → phép toán giá trị → bộ nhãn kết quả**. `on/ignoring` trả lời “khớp theo nhãn nào”, `group_left/right` trả lời “phía nào có nhiều series”, còn `and/or/unless` chỉ kiểm tra sự hiện diện. Không có cặp matching **không đồng nghĩa sample bằng 0**, và `group_left` **không phải** SQL LEFT JOIN.

## Tài liệu tham khảo

- [Prometheus — Operators: vector matching, group modifiers, set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Querying basics: instant/range vectors và sample types](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Functions: rate, absent và các phép xử lý sample](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Data model và nhãn chuỗi thời gian](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Vector matching examples](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching)
