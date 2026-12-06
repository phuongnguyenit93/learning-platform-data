# and, or và unless trong phép toán tập hợp

## Mục tiêu bài học

Bài thuộc chương **Ghép vector** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Khi vận hành Prometheus, chúng ta thường phải trả lời những câu hỏi về **sự hiện diện của time series**, chẳng hạn: “những instance nào vừa có HTTP metrics vừa được Prometheus discovery?”, “những target nào có một trong hai metric?”, hoặc “những target nào đang được scrape nhưng chưa phát một metric bắt buộc?”.

Để làm việc đó, PromQL có ba toán tử **logic/tập hợp giữa hai instant vectors**:

- **`and`**: phép giao — giữ những phần tử bên trái có phần tử khớp bên phải.
- **`or`**: phép hợp — lấy tất cả phần tử bên trái, bổ sung phần tử bên phải chưa có phần tử khớp bên trái.
- **`unless`**: hiệu tập hợp — giữ những phần tử bên trái **không có** phần tử khớp bên phải.

Điểm then chốt: các toán tử này kiểm tra **sự tồn tại và bộ nhãn dùng để matching**, không xem sample value là đúng/sai theo nghĩa Boolean. Sample có value `0` vẫn là một phần tử đang hiện diện. Kết quả giữ **giá trị và nhãn của phần tử được chọn**, không biến thành 1/0 như phép logic Boolean thông thường.

Sau bài học, bạn có thể:

1. Giải thích điều kiện kiểu dữ liệu: `and`, `or`, `unless` chỉ được áp dụng giữa **hai instant vectors**, không dùng trực tiếp với scalar/range vector.
2. Dự đoán output của ba phép trên một bảng dữ liệu giả định, bao gồm **nhãn**, **giá trị sample**, metric name, trường hợp hai vế trùng và không trùng.
3. Sử dụng `on(...)` và `ignoring(...)` để chọn **khóa matching**, không nhầm chúng với toán tử aggregation `by`/`without`.
4. Hiểu vì sao set operators cho phép **many-to-many matching** mà không cần `group_left`/`group_right`.
5. Phân biệt “không có series”, “có series giá trị 0”, “target `up=0`”, “metric bị stale” và “source không được discovery”.
6. Viết các truy vấn thực tế cho exporter, service discovery, Kubernetes, Spring Boot, Grafana, recording/alerting rules, đặc biệt khi cần lọc hoặc bổ sung các series.
7. Dùng bài thực hành tự chứa dựa trên `vector()` và `label_replace()` để kiểm chứng ngữ nghĩa mà không cần dựng một ứng dụng riêng.
8. Phân tích nhãn cardinality, rủi ro fallback zero và những biểu thức có thể đánh lừa vận hành.

## 1. Trước hết: đây là toán tử tập hợp, không phải AND/OR Boolean trên số

Trong một instant query, selector:

```promql
up{job="checkout"}
```

có thể trả một **instant vector** với nhiều time series, mỗi series mang một sample tại thời điểm đánh giá:

```text
up{job="checkout",instance="checkout-a:8081"} 1
up{job="checkout",instance="checkout-b:8081"} 0
up{job="checkout",instance="checkout-c:8081"} 1
```

Trong đây, **cả ba series đều tồn tại** dù một series có value `0`. Value 0 của `up` nói rằng lần scrape của target đó không thành công; nó không làm phần tử bị xóa khỏi tập.

Các toán tử set xử lý **hai tập phần tử**:

```mermaid
flowchart LR
    L["Vector trái<br/>các bộ nhãn + sample"] --> M{"Matching nhãn<br/>default / on / ignoring"}
    R["Vector phải<br/>các bộ nhãn + sample"] --> M
    M --> A["and: phần tử trái<br/>có match"]
    M --> O["or: tất cả trái<br/>+ phải chưa match"]
    M --> U["unless: phần tử trái<br/>không có match"]
```

Chúng không:

- Cộng, trừ, nhân hoặc chia sample values.
- Tự lọc series vì value bằng 0, `NaN` hoặc âm.
- Kiểm tra cùng metric type rồi mới quyết định ghép (không dùng giá trị để matching).
- Tự bổ sung những time series chưa từng tồn tại.
- Tạo nhóm 1/0 theo `job` như aggregation `group`.

Nếu cần kiểm tra **giá trị** trước khi dùng set operator, hãy tạo một instant vector đã lọc, ví dụ `up == 1`. So sánh `== 1` là một bước riêng, không phải ý nghĩa tự thân của `and`.

### 1.1. Kiểu đầu vào và đầu ra

Theo Prometheus, toán tử logic/tập hợp yêu cầu:

```text
instant-vector  and     instant-vector
instant-vector  or      instant-vector
instant-vector  unless  instant-vector
```

Ví dụ hợp lệ:

```promql
up{job="checkout"} and up{job="checkout",env="prod"}
```

Ví dụ **không hợp lệ về kiểu**:

```promql
up and 1
up or vector(0)[5m]
up unless rate(http_requests_total[5m])[1m]
```

`up and 1` không hợp lệ vì vế phải là scalar. `vector(0)[5m]` không phải range selector hợp lệ trên một biểu thức tùy ý; và dù tạo range vector bằng subquery đúng cú pháp thì set operator vẫn **không** nhận range vector. Ví dụ thứ ba còn đặt range selector trực tiếp sau một hàm instant vector mà không phải subquery đúng cú pháp. Để luyện tập, chỉ dùng **hai instant vectors**.

```promql
up and vector(1)
```

là hợp lệ **về kiểu**, vì `vector(1)` trả instant vector một phần tử với bộ nhãn rỗng, nhưng matching mặc định có thể khiến output rỗng vì các series `up` mang nhãn `job`, `instance`. Hợp lệ cú pháp không đồng nghĩa các series sẽ match.

### 1.2. Instant vector không phải range vector

`up[5m]` trả nhiều samples lịch sử cho mỗi series. Set operators không xử lý trực tiếp toàn bộ lịch sử đó. Có thể tạo instant vector từ range function:

```promql
count_over_time(up[5m]) and on(job,instance) up
```

Ở đây `count_over_time(...)` trả một instant vector các **số mẫu trong 5 phút**. Phép `and` xét việc có phần tử `up` khớp nhãn, không so sánh số mẫu với value `up`. Muốn kiểm tra `count_over_time(...) > 0`, đó là bước filter riêng.

## 2. Dữ liệu nền để so sánh ba phép toán

Xét hai instant vectors ở **cùng một thời điểm đánh giá**. Chúng đến từ hai metric names khác nhau và có nhãn không giống nhau.

**Vế trái L — số HTTP requests tích lũy:**

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
http_requests_total{job="api",instance="api-b",env="prod",method="GET"} 0
http_requests_total{job="api",instance="api-c",env="prod",method="POST"} 50
```

**Vế phải R — trạng thái scrape của API targets:**

```text
up{job="api",instance="api-a",env="prod"} 1
up{job="api",instance="api-b",env="prod"} 0
up{job="api",instance="api-d",env="prod"} 1
```

Bảng quy chiếu:

| Khóa `job,instance` | Có trong L? | Giá trị L | Có trong R? | Giá trị R |
| --- | --- | ---: | --- | ---: |
| api, api-a | Có | 100 | Có | 1 |
| api, api-b | Có | 0 | Có | 0 |
| api, api-c | Có | 50 | Không | — |
| api, api-d | Không | — | Có | 1 |

L có nhãn `method`, còn R không có. Vì vậy, để matching theo danh tính target, chúng ta sẽ dùng:

```promql
... and on(job, instance) ...
... or on(job, instance) ...
... unless on(job, instance) ...
```

`on(job,instance)` chỉ định **hai nhãn tham gia xác định một match**. Nó không phải phép đổi tên, không xóa mọi nhãn khác khỏi dữ liệu output của set operators.

### 2.1. Vì sao không chỉ viết `L and R`?

Matching mặc định đòi khớp bộ nhãn theo quy tắc vector matching của PromQL. Ở ví dụ, các phần tử L có thêm nhãn `method` mà R không có, do đó **không match** khi không thu hẹp nhãn.

Phải chọn đúng “khóa join”: `job,instance` là khóa hợp lý nếu một instance của job xác định duy nhất target. Với hệ thống nhiều cluster, một `instance` như `10.1.2.3:8080` có thể lặp lại giữa clusters; khi đó có thể cần `cluster,namespace,job,instance`.

### 2.2. Đọc output của set operators

Trừ các trường hợp đặc thù do matching và loại phần tử, set operators **sao chép sample của phía được chọn**, bao gồm cả metric name và bộ nhãn ban đầu:

- `and`: lấy **sample của L**, không lấy value của R.
- `unless`: lấy **sample của L**, không làm value mới.
- `or`: lấy toàn bộ samples của L trước; chỉ lấy sample của R khi **không có match ở L**.

Không lấy trung bình 100 và 1 để được 50,5; không nhân 100×1; không biến `http_requests_total` của api-b (value 0) thành “không tồn tại”.

## 3. `and`: giao hai tập series theo nhãn

Cú pháp cơ bản:

```promql
<left-instant-vector> and <right-instant-vector>
```

Với ví dụ ở trên:

```promql
http_requests_total{job="api"}
and on(job,instance)
up{job="api"}
```

Kết quả khái niệm:

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
http_requests_total{job="api",instance="api-b",env="prod",method="GET"} 0
```

Tại sao?

1. api-a ở L có match api-a ở R → giữ sample của L với value **100**.
2. api-b ở L có match api-b ở R dù R là `up=0` → giữ sample L với value **0**.
3. api-c ở L không có match → loại sample api-c.
4. api-d chỉ có ở R → `and` không tạo một output từ R.

**`and` kiểm tra sự hiện diện, không kiểm tra “sức khỏe”.** Vì vậy, biểu thức trên chỉ hỏi “các HTTP metrics nào có một `up` series tương ứng?”, không hỏi target UP hay DOWN.

### 3.1. Lọc theo cả sự hiện diện lẫn giá trị

Nếu muốn chỉ giữ HTTP metric series của những target scrape **thành công**:

```promql
http_requests_total{job="api"}
and on(job,instance)
(up{job="api"} == 1)
```

So sánh `up == 1` **không có `bool`** là một bộ lọc. Với dataset, R sau filter còn api-a và api-d. Giao với L chỉ còn api-a:

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
```

Nếu muốn các HTTP metrics của target scrape **lỗi**, dùng:

```promql
http_requests_total{job="api"}
and on(job,instance)
(up{job="api"} == 0)
```

Lúc này chỉ còn api-b. Trong thực tế, một target đang DOWN có thể không còn metric HTTP hiện hành khi stale, nên ví dụ này là phép toán trên snapshot minh họa; không bảo đảm mọi target DOWN sẽ còn metrics ứng dụng để lọc.

### 3.2. Đảo hai vế `and` không giữ cùng kết quả

```promql
up{job="api"} and on(job,instance) http_requests_total{job="api"}
```

trả các **`up` series** của api-a và api-b với values lần lượt **1** và **0**, thay vì các `http_requests_total` series với values 100 và 0.

Tập khóa match có thể giống nhau, nhưng **metric name, labels không thuộc khóa và sample values đều lấy từ L**. Vì vậy, xét **toàn bộ output**, `and` không thể được xem như phép giao Boolean giao hoán trên các số.

### 3.3. Ứng dụng lọc nhiều chiều

Nếu L có nhiều HTTP series cho cùng target (nhãn `route`, `status`, `method` khác nhau), và R chỉ có một `up` per target:

```promql
rate(http_requests_total{job="api"}[5m])
and on(job,instance)
(up{job="api"} == 1)
```

Mọi HTTP rate series thuộc một target UP được giữ, không phải chỉ một series cho mỗi target. **Set matching cho phép nhiều phần tử L có cùng khóa `job,instance`**, không cần `group_left`.

Biểu thức này chỉ lọc những series mà `rate` đã có thể tạo; nó không đưa trở lại data thiếu hoặc sửa lỗi scrape. Mục tiêu như “tốc độ requests khi target đang UP” cần cân nhắc rằng một target vừa DOWN có thể vẫn có samples lịch sử đủ cho `rate`, và việc lọc theo trạng thái scrape hiện tại có thể làm mất dữ liệu hữu ích cho điều tra.

## 4. `or`: hợp hai tập, ưu tiên phần tử bên trái khi match

Cú pháp:

```promql
<left-instant-vector> or <right-instant-vector>
```

Với dữ liệu ở phần 2:

```promql
http_requests_total{job="api"}
or on(job,instance)
up{job="api"}
```

Kết quả khái niệm:

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
http_requests_total{job="api",instance="api-b",env="prod",method="GET"} 0
http_requests_total{job="api",instance="api-c",env="prod",method="POST"} 50
up{job="api",instance="api-d",env="prod"} 1
```

`or` đưa vào **tất cả phần tử L**, và chỉ thêm phần tử R **chưa có bất kỳ match nào ở L**. Với api-a/api-b, vì L đã có match nên **giá trị 1/0 từ `up` ở R không được lấy**.

### 4.1. `or` không cộng hai vector

Một hiểu lầm phổ biến: nếu L có value 100 và R có value 1 cùng khóa, output là 101. **Sai.**

- `L + on(...) R`: là phép **số học** vector–vector, tính sample values khi match; có các quy tắc many-to-one khác.
- `L or on(...) R`: là **phép hợp**, ưu tiên sample L nếu có match, không cộng value.

Nếu muốn tính toán giá trị trên cùng hai tập labels, dùng toán tử số học phù hợp và kiểm tra khả năng match một-một hoặc many-to-one. Không dùng `or` như hàm “gộp cộng”.

### 4.2. Đảo hai vế làm thay đổi nguồn được ưu tiên

```promql
up{job="api"}
or on(job,instance)
http_requests_total{job="api"}
```

Kết quả giữ **mọi `up` series** của api-a, api-b và api-d, rồi thêm `http_requests_total` của api-c. Cùng khóa api-a/api-b bây giờ **giữ sample của `up`**, vì nó nằm ở vế trái.

Đây là lý do `or` **không giao hoán về giá trị/nhãn output** dù ý tưởng tập hợp “lấy các khóa có ở một trong hai phía” có thể trùng nhau.

### 4.3. `or` thường được dùng để tạo fallback theo tập khóa

Ví dụ hai metric đại diện cho cùng đại lượng nhưng tồn tại khác nhau qua giai đoạn migration:

```promql
new_http_requests_per_second
or on(cluster,namespace,job,instance,route)
old_http_requests_per_second
```

Nếu các labels và **đơn vị** thực sự tương thích, biểu thức lấy series mới ở nơi có, và dùng series cũ ở nơi chưa có series mới theo khóa matching. Đây là **fallback theo sự hiện diện**, không phải fallback khi value mới bằng 0.

**Rủi ro:** Nếu metric mới có giá trị 0 hợp lệ, `or` vẫn giữ 0 mới và **không** lấy giá trị cũ. Điều đó đúng theo semantics. Nếu metric mới bị lỗi instrumentation nhưng vẫn phát series 0, `or` không thể tự phát hiện lỗi nghiệp vụ.

### 4.4. `or` không bảo đảm chỉ một series output cho mỗi khóa `on`

Giả sử R có nhiều series với cùng `instance` nhưng khác `route`, còn L không có series nào cho instance ấy. Các series R **có các bộ nhãn đầy đủ khác nhau** đều có thể được thêm vào output.

`or on(instance)` chỉ quyết định **R có match với một phần tử L hay không**; nó không thực hiện aggregation kiểu `sum by(instance)` và cũng không tự loại bớt các series khác route ở R khi không có match L.

## 5. `unless`: giữ phần tử trái không có match ở phải

Cú pháp:

```promql
<left-instant-vector> unless <right-instant-vector>
```

Với dữ liệu chung:

```promql
http_requests_total{job="api"}
unless on(job,instance)
up{job="api"}
```

Output khái niệm:

```text
http_requests_total{job="api",instance="api-c",env="prod",method="POST"} 50
```

Giải thích:

- api-a và api-b xuất hiện cả hai vế theo khóa → bỏ khỏi L.
- api-c chỉ có ở L → giữ nguyên sample của L.
- api-d chỉ có ở R → không xuất hiện, vì `unless` chỉ lấy từ L.

**Điều cần nhớ:** `unless` là **loại theo sự hiện diện của RHS**, không phải “trừ giá trị RHS khỏi giá trị L”.

### 5.1. `unless` không tương đương `!=`

```promql
http_requests_total != up
```

là phép **so sánh giá trị** giữa hai vectors (và cần matching đúng). Nó không giống:

```promql
http_requests_total unless up
```

vốn không so sánh values, chỉ kiểm tra có match. Với api-a, 100 khác 1 nên phép `!=` có thể giữ sample, còn `unless` loại api-a vì có phần tử RHS khớp.

### 5.2. Dùng `unless` để phát hiện metric bắt buộc bị thiếu

Giả sử job `checkout` có các target `up`, nhưng mọi instance cũng phải công bố metric `jvm_memory_used_bytes`:

```promql
up{job="checkout"}
unless on(job,instance)
jvm_memory_used_bytes{job="checkout",area="heap"}
```

Biểu thức trả các `up` series của target **không có** bất kỳ `jvm_memory_used_bytes` heap series phù hợp tại thời điểm query. Nó không cho biết nguyên nhân (thiếu instrumentation, metric chưa từng tạo, scrape lỗi, relabeling hay label mismatch).

Với alert yêu cầu chỉ xem những target đã scrape thành công:

```promql
(up{job="checkout"} == 1)
unless on(job,instance)
jvm_memory_used_bytes{job="checkout",area="heap"}
```

Cách này tránh kết luận một target đang DOWN “thiếu JVM metric” chỉ vì scrape thất bại. Tuy vậy, vẫn nên có alert riêng cho `up==0`.

### 5.3. Đảo vế `unless` là bài toán khác

```promql
up{job="checkout"}
unless on(job,instance)
jvm_memory_used_bytes{job="checkout"}
```

hỏi “target được Prometheus biết nhưng không có JVM memory metric?”.

```promql
jvm_memory_used_bytes{job="checkout"}
unless on(job,instance)
up{job="checkout"}
```

hỏi “JVM metric còn hiện hành nhưng không có `up` target cùng khóa?”. Trong nhiều setup các metric scrape thường có `up`, nhưng mismatch nhãn, recording rules, federation hoặc dữ liệu lịch sử có thể tạo tình huống khác.

**`unless` không giao hoán.** Đảo vế đảo luôn ý nghĩa của tập cần giữ.

## 6. Bảng so sánh nhanh trên cùng dữ liệu

Dùng L = `http_requests_total` của api-a, api-b, api-c; R = `up` của api-a, api-b, api-d. Cả ba phép đều dùng `on(job,instance)`.

| Biểu thức | Các khóa xuất hiện trong output | Nguồn giá trị/nhãn |
| --- | --- | --- |
| `L and on(job,instance) R` | a, b | L cho a và b |
| `L or on(job,instance) R` | a, b, c, d | L cho a/b/c; R cho d |
| `L unless on(job,instance) R` | c | L cho c |
| `R and on(job,instance) L` | a, b | R cho a và b |
| `R or on(job,instance) L` | a, b, c, d | R cho a/b/d; L cho c |
| `R unless on(job,instance) L` | d | R cho d |

Các chữ `a`, `b`, `c`, `d` viết tắt cho `api-a`, `api-b`, `api-c`, `api-d` trong ví dụ. Số phần tử output cụ thể có thể **nhiều hơn số khóa** nếu một phía có nhiều series khác nhãn nhưng cùng khóa matching.

### 6.1. Một sơ đồ luồng cho ba phép

```mermaid
flowchart TD
    L["L: a, b, c"] --> M["Khóa match: job,instance"]
    R["R: a, b, d"] --> M
    M --> A["AND → a, b<br/>lấy mẫu từ L"]
    M --> O["OR → a, b, c từ L<br/>+ d từ R"]
    M --> U["UNLESS → c<br/>lấy mẫu từ L"]
```

### 6.2. Giá trị zero không quyết định giao/hợp/hiệu

Ở dataset, api-b có `L=0` và `R=0`. Dù là 0:

- `and` **giữ** api-b vì RHS có series.
- `or` **giữ** api-b từ L (0), không ưu tiên R.
- `unless` **loại** api-b vì RHS có series.

Đây là chỗ dễ gây lỗi khi lọc trạng thái `up` hoặc dùng metric thông tin `*_info=1`.

## 7. Chọn khóa matching với `on(...)` và `ignoring(...)`

Hai set operators không thể kết hợp chính xác nếu khóa matching được chọn sai. Theo tài liệu Prometheus:

- `on(label1, label2, ...)`: chỉ dùng **những nhãn được liệt kê** để so khớp.
- `ignoring(label1, label2, ...)`: loại **những nhãn được liệt kê** khỏi việc so khớp, tiếp tục so các nhãn khác.

Ví dụ:

```promql
http_requests_total
and on(job,instance)
up
```

chỉ dùng `job` và `instance` làm khóa, bỏ qua `route`, `status`, `method`, `env`... trong **bước matching**. Các nhãn ấy vẫn có thể nằm trong **output** vì phần tử được chọn giữ nguyên bộ nhãn nguồn.

### 7.1. `on` không tương đương `by`

```promql
http_requests_total and on(job,instance) up
```

giữ **từng sample bên trái** có match, không gom thành một hàng trên mỗi `(job,instance)`.

Ngược lại:

```promql
sum by (job,instance) (rate(http_requests_total[5m]))
```

là phép tổng hợp, **gộp** nhiều series khác route/status vào một sample theo mỗi khóa có dữ liệu. `on` chỉ là lựa chọn nhãn **để kiểm tra match giữa hai vectors**, không phải gom nhóm.

Ví dụ có ba HTTP series (hai route, hai status) của `api-a`:

```text
http_requests_total{job="api",instance="api-a",route="/pay",status="200"} 150
http_requests_total{job="api",instance="api-a",route="/pay",status="500"} 7
http_requests_total{job="api",instance="api-a",route="/cart",status="200"} 93
```

Vế phải có:

```text
up{job="api",instance="api-a"} 1
```

Câu:

```promql
http_requests_total and on(job,instance) up
```

giữ **cả ba HTTP series**, với các values **150, 7, 93**. Không tự cộng thành 250, không tự chọn một route.

### 7.2. `ignoring` loại một số nhãn khỏi khóa

Với hai series chỉ khác nhãn `method`:

```text
http_requests_total{job="api",instance="a",method="GET"} 40
up{job="api",instance="a"} 1
```

nếu các nhãn khác phù hợp, có thể dùng:

```promql
http_requests_total ignoring(method) and up
```

để không yêu cầu `method` có ở RHS. Cú pháp thường được viết với modifier sau operator:

```promql
http_requests_total and ignoring(method) up
```

**Dùng dòng thứ hai.** Modifier `ignoring(method)` phải đặt **sau toán tử `and`**, không nằm giữa biểu thức trái và toán tử như dòng đầu.

Nhược điểm của `ignoring`: nếu vế trái/vế phải về sau có thêm các nhãn khác như `cluster`, `region`, `kubernetes_namespace` mà hai phía không đồng nhất, matching có thể lại thất bại. `on(job,instance)` thường dễ dự đoán hơn khi bạn đã định danh rõ target.

### 7.3. Khóa quá hẹp tạo kết quả sai nhưng vẫn hợp cú pháp

Câu:

```promql
http_requests_total
and on(job)
up
```

chỉ cần **một** `up` series của `job="api"` tồn tại thì **mọi HTTP series cùng job ấy** đều có match, kể cả từ instance down hoặc instance đã bị xóa khỏi discovery nhưng còn có metric tạm thời hiện hành.

Muốn tìm target có cùng danh tính, dùng:

```promql
http_requests_total
and on(cluster,namespace,job,instance)
up
```

nếu **cả hai vế thực sự có** các nhãn `cluster`, `namespace`, `job`, `instance`. Không sao chép bốn nhãn này vào mọi environment nếu thiếu nhãn hoặc giá trị khác nhau; hãy kiểm tra dữ liệu thật.

### 7.4. `on()` với danh sách rỗng rất mạnh — và dễ nguy hiểm

```promql
A and on() B
```

được hiểu là matching trên **không nhãn nào**. Nếu B có ít nhất một phần tử, mọi phần tử A có khóa rỗng giống B và **được giữ**. Nếu B rỗng, A không có match và output rỗng.

Tương tự:

```promql
A unless on() B
```

sẽ loại **toàn bộ A** khi B có ít nhất một sample, bất kể job/instance/cluster. Đây là cách thể hiện một **điều kiện hiện diện toàn cục**, không phải bộ lọc per-instance.

Chỉ dùng `on()` khi ý định thật sự là kiểm tra có/không có **bất kỳ phần tử nào** của RHS trên toàn tập. Trong hệ giám sát multi-tenant/multi-cluster, dùng nhầm `on()` có thể loại dữ liệu của tất cả services.

### 7.5. Nhãn vắng mặt và nhãn có giá trị rỗng

Trong quá trình matching, nhãn không có hoặc có giá trị rỗng có thể dẫn tới các trường hợp khó đọc. Chẳng hạn một vế không có `namespace`, vế kia có `namespace=""`, hoặc input có nhãn nguồn `service` ở bên metric nhưng `up` chưa được relabel đúng.

Đừng cố “sửa bằng `on(instance)`” quá sớm. Trước tiên kiểm tra:

```promql
count by (job,instance,namespace,service) (up)
count by (job,instance,namespace,service) (http_requests_total)
```

và xem raw series labels qua Prometheus UI/API. Nếu một nhãn chỉ tồn tại ở một bên, hãy chuẩn hóa discovery/recording rule phù hợp rồi chọn khóa matching chính xác.

## 8. Many-to-many matching: khác phép toán số học

Một lợi thế quan trọng của **set operators**: chúng **có thể so khớp nhiều phần tử ở cả hai vế theo cùng khóa matching**. Bạn không cần `group_left` hay `group_right` để xử lý một bên có nhiều series.

### 8.1. Ví dụ nhiều–nhiều theo service

L có nhiều HTTP metric series:

```text
http_requests_total{service="checkout",route="/pay",status="200"} 100
http_requests_total{service="checkout",route="/pay",status="500"} 5
http_requests_total{service="checkout",route="/cart",status="200"} 80
```

R có nhiều signals sức khỏe:

```text
health_check{service="checkout",check="db"} 1
health_check{service="checkout",check="queue"} 0
```

Query:

```promql
http_requests_total
and on(service)
health_check
```

giữ **cả ba HTTP series**, vì có ít nhất một RHS series cùng `service="checkout"`. Không nhân thành sáu phần tử, không yêu cầu RHS unique và **không kết luận service khỏe**: cả sample `health_check=0` vẫn là một phần tử tồn tại.

Nếu mục tiêu là chỉ giữ những series thuộc service có **ít nhất một check pass**:

```promql
http_requests_total
and on(service)
(health_check == 1)
```

Nếu mục tiêu là chỉ giữ service khi **tất cả checks đều pass**, cần aggregation/so sánh đúng:

```promql
http_requests_total
and on(service)
(
  min by (service) (health_check) == 1
)
```

Biểu thức sau giả định `health_check` chỉ có mẫu 0/1, danh sách checks mong đợi đầy đủ và samples mới. Nó **không** phát hiện một check **đáng lẽ có** nhưng chưa từng được instrument. Để đảm bảo inventory checks, cần nguồn danh sách kiểm tra kỳ vọng.

### 8.2. Tại sao không dùng `group_left`?

`group_left` và `group_right` cho phép **many-to-one/one-to-many matching của toán tử số học, so sánh và lượng giác**, để quyết định giá trị phép tính và labels output.

Set operators `and`, `or`, `unless` không cho phép nhóm modifier này. Chúng đã hoạt động theo **matching nhiều–nhiều dựa trên sự hiện diện**, vì không cần tính toán từng cặp sample values.

**Sai cú pháp/không được hỗ trợ:**

```promql
http_requests_total
and on(service) group_left
health_check
```

**Đúng:**

```promql
http_requests_total
and on(service)
health_check
```

Nếu cần lấy nhãn `team` từ `service_info` rồi gắn vào HTTP rates, đó là phép **vector matching phục vụ enrichment**, không phải phép giao tập hợp đơn thuần. Khi đó phải thiết kế arithmetic/join với `group_left(team)` và đảm bảo vế thông tin có một series mỗi khóa; một bài riêng sẽ giải thích sâu hơn.

### 8.3. `or` với RHS nhiều phần tử chưa match

Với `or on(service)`, nếu L **không có bất kỳ series nào** của service `inventory`, còn R có ba series `inventory` khác label `check`, **cả ba RHS series** có thể xuất hiện ở output. `or` không gộp chúng thành một hàng `service="inventory"`.

Để tạo một hàng đại diện cho mỗi service, hãy **tổng hợp trước hoặc sau** bằng `group by(service)(...)` hay `count by(service)(...)` tùy câu hỏi. Khi tạo recording rule hoặc chart, chú ý việc gộp này làm mất nhãn phân biệt target.

## 9. Thứ tự ưu tiên: `and` và `unless` trước `or`

PromQL có quy tắc ưu tiên toán tử. Với ba toán tử trong bài:

1. `and` và `unless` có **cùng mức ưu tiên**.
2. `or` có **mức ưu tiên thấp hơn**.
3. Những toán tử số học/so sánh thường được đánh giá **trước** `and`/`unless`/`or`.
4. Các toán tử cùng mức (ngoại trừ những ngoại lệ của ngôn ngữ như `^`) kết hợp **từ trái sang phải**.

Ví dụ:

```promql
A or B and C
```

được hiểu như:

```promql
A or (B and C)
```

không phải `(A or B) and C`.

Một biểu thức khác:

```promql
A unless B or C
```

được hiểu như:

```promql
(A unless B) or C
```

nên C vẫn có thể thêm sample trở lại output, kể cả khi bạn tưởng C cũng nằm trong tập cần loại.

Khi mục tiêu là “giữ A nhưng loại **cả B lẫn C**”, phải viết:

```promql
A unless (B or C)
```

Tương tự:

```promql
A and B unless C
```

được đánh giá từ trái sang phải thành:

```promql
(A and B) unless C
```

**Trong tài liệu thực hành, nên dùng ngoặc rõ ràng** ở các biểu thức phức hợp, đặc biệt khi kết hợp set operators với so sánh và aggregation.

### 9.1. Trộn bộ lọc so sánh với set operator

```promql
http_requests_total
and on(job,instance)
up == 1
```

Theo ưu tiên, điều kiện `up == 1` được tính trước `and`. Dù vậy, viết:

```promql
http_requests_total
and on(job,instance)
(up == 1)
```

dễ đọc hơn cho nhóm vận hành, đồng thời phân biệt rõ filter trên RHS.

Với:

```promql
up{job="checkout"} == 0
or
absent(up{job="checkout"})
```

vế trái trả các target down còn hiện diện; vế phải trả tín hiệu khi mất toàn bộ job. Lưu ý **hai nhánh có bộ nhãn và ý nghĩa khác nhau**. Nếu đưa trực tiếp vào alert, cần xem labels output và routing trước khi coi đây là một alert rule thống nhất.

### 9.2. Một bảng quy tắc đơn giản

| Ý định | Biểu thức |
| --- | --- |
| Giữ A nếu B có | `A and B` |
| Giữ A nếu B không có | `A unless B` |
| Giữ A, thêm B nếu thiếu | `A or B` |
| Giữ A chỉ khi B và C đều có | `(A and B) and C` |
| Giữ A không có trong B lẫn C | `A unless (B or C)` |
| Lấy A cộng B, sau đó loại C | `(A or B) unless C` |
| Giữ A nếu B có, hoặc thêm C | `(A and B) or C` |

Các ví dụ ngắn giả định matching mặc định phù hợp. Trong hệ thống thực, hãy chọn `on(...)`/`ignoring(...)` cho **từng toán tử**, vì khóa của phép `A and B` có thể khác khóa của phép với C.

## 10. Zero, `bool`, staleness và các giá trị đặc biệt

### 10.1. “Có series value 0” khác “không có series”

Nếu:

```text
up{job="api",instance="a"} 0
```

thì:

```promql
up{job="api"} and on(job,instance) up{job="api"}
```

vẫn trả sample 0, bởi cả hai phía đều có element cùng khóa. Không có phép “0 AND 0 = 0” theo Boolean được thực hiện: kết quả chỉ tình cờ mang 0 vì **sample vế trái là 0**.

Tương tự:

```promql
up{job="api"} unless on(job,instance) up{job="api"}
```

trả rỗng vì tất cả element L có match ở R, **không** trả sample value 0.

### 10.2. Bẫy so sánh `bool`

So sánh thường:

```promql
up{job="api"} == 1
```

**lọc bỏ** các sample up=0; phần tử còn lại giữ sample value gốc (1).

So sánh `bool`:

```promql
up{job="api"} == bool 1
```

giữ cả phần tử target UP (value 1) lẫn target DOWN (value 0). Vì vậy:

```promql
http_requests_total
and on(job,instance)
(up == bool 1)
```

có thể giữ HTTP series của **cả UP lẫn DOWN** nếu chúng vẫn có `up` series. `and` nhìn sự hiện diện của RHS, không nhìn RHS value=1.

**Đúng nếu muốn lọc target UP:**

```promql
http_requests_total
and on(job,instance)
(up == 1)
```

### 10.3. `NaN` hoặc `Inf` vẫn là một sample

Nếu instant vector có float sample `NaN` hoặc `+Inf`, set operators vẫn quyết định theo **bộ nhãn/sự hiện diện**; không tự loại phần tử vì giá trị không hữu hạn.

Muốn kiểm tra chất lượng số liệu, cần một bước lọc/validation thích hợp theo kiểu sample và mục tiêu, không dùng `and`/`unless` như bộ lọc chất lượng giá trị. Trường hợp native histogram cũng tương tự: set operators không thực hiện phép cộng/so sánh buckets.

### 10.4. Staleness và lookback làm thay đổi sự hiện diện

Một metric không còn được exporter xuất ra, hoặc target bị gỡ khỏi discovery, có thể trở thành **stale**. Sau thời điểm đó, instant query có thể không còn thấy series tương ứng, dù các samples lịch sử vẫn nằm trong TSDB trong thời gian retention.

Do đó:

```promql
up{job="checkout"}
unless on(job,instance)
jvm_memory_used_bytes{job="checkout"}
```

có thể bắt đầu xuất một target khi JVM memory metric biến mất khỏi instant vector. Điều đó **không khẳng định JVM không có memory**, mà chỉ nói Prometheus **không thấy matching series ở thời điểm đánh giá**.

Trong một range query của Grafana, mỗi step đánh giá sự hiện diện riêng. Một sample có thể có match ở step này nhưng không có ở step sau; vì vậy bảng/graf có thể xuất hiện/biến mất chứ không nhất thiết chuyển liên tục sang value 0.

### 10.5. Không đồng nhất “Không có RHS” với tình trạng healthy

`unless` chỉ hỏi “không có sample RHS nào khớp khóa”. RHS vắng mặt có nhiều nguyên nhân:

- Target chưa từng được service discovery tìm thấy.
- Một metric chưa được instrument vì ứng dụng chưa nhận request.
- Collector bị tắt, exporter down hoặc trả lỗi.
- Input selector bị sai label name hoặc namespace.
- Recording rule chưa được đánh giá, sai group interval hoặc bị lỗi.
- Data stale, trễ scrape hoặc nằm ngoài lookback.
- RBAC/network policy ngăn Prometheus scrape một nguồn.

Vì vậy, alert dùng `unless` nên có **điều kiện target tồn tại/UP** và khung thời gian chờ thích hợp để giảm nhiễu khi mới triển khai.

## 11. Phân biệt set operators với số học, so sánh và aggregation

| Mục tiêu | Công cụ phù hợp | Ví dụ |
| --- | --- | --- |
| Chỉ giữ L khi khóa có ở R | `and` | `L and on(instance) R` |
| Lấy L, thêm R khi thiếu khóa ở L | `or` | `L or on(instance) R` |
| Giữ L khi khóa không có ở R | `unless` | `L unless on(instance) R` |
| Cộng hai giá trị cùng khóa | `+` (arithmetic) | `L + on(instance) R` |
| Chỉ giữ series có giá trị > ngưỡng | So sánh | `L > 10` |
| Tạo 1 cho mỗi nhóm hiện diện | Aggregation `group` | `group by(job)(L)` |
| Đếm số series mỗi nhóm | Aggregation `count` | `count by(job)(L)` |
| Tính requests/giây | `rate` rồi `sum` | `sum by(job)(rate(counter[5m]))` |
| Ghép nhãn metadata vào series | Arithmetic join và `group_left` tùy trường hợp | `rate(metric[5m]) * on(instance) group_left(team) info` |

### 11.1. Kết quả output: tên metric có được giữ không?

Khác với các phép số học nhị phân thường loại `__name__`, các set operators giữ **series được chọn**:

- `and` và `unless`: giữ metric name, labels và sample value của **L**.
- `or`: giữ các samples từ **L**, bổ sung các samples của **R** chưa có match; vì vậy output có thể chứa **nhiều metric names khác nhau**.

Trong một số query, cùng một metric name có thể bị bỏ do một **biểu thức phụ** đã tính toán trước khi tới set operator. Ví dụ:

```promql
rate(http_requests_total[5m])
or on(job,instance)
up
```

`rate(...)` trả instant vector và thường giữ tên metric nguồn theo hàm; nhưng nếu vế trái là `sum by(job,instance)(rate(...))`, aggregation đã bỏ tên metric. Khi dùng `or`, set operator giữ **những nhãn/giá trị hiện tại của vế trái**, chứ không khôi phục tên metric gốc trước aggregation.

Đối với recording rule, đặt một tên `record` rõ ràng khi cần chuỗi kết quả có ý nghĩa và đơn vị nhất quán. **Không ghi trực tiếp một union gồm hai metric khác đơn vị** vào recording rule dùng cho SLO.

### 11.2. Các output sample values không nói điều kiện đã match

Ví dụ:

```text
L: requests_total{instance="a"} 100
R: up{instance="a"} 0
```

`L and on(instance) R` trả 100, không trả 0 hay 1. Đọc `100` là số request tích lũy của L, không phải kết quả Boolean “true”. Nếu cần biết nhóm nào có match mà không cần giá trị nguồn, có thể dùng `group by(instance)(L and on(instance) R)` (với matching phù hợp) để tạo value 1 cho mỗi nhóm hiện diện.

### 11.3. Phép hợp có thể trộn đơn vị

```promql
process_resident_memory_bytes or up
```

có thể trả đồng thời bytes và trạng thái 0/1 ở các series không match. Kết quả hợp lệ về mặt ngôn ngữ nhưng **không hợp lý** nếu đặt trên một trục Grafana “MiB”, cũng không thể gọi là một metric thống nhất.

Chỉ dùng `or` làm fallback khi hai vế mô tả **cùng đại lượng, cùng đơn vị, cùng ngữ nghĩa** hoặc khi bạn chủ đích muốn một bảng inventory chứa nhiều loại series và có thể nhận diện nguồn từng sample.

## 12. Kịch bản vận hành: lọc targets, kiểm tra discovery và metrics bắt buộc

### 12.1. Lọc thông tin chỉ ở các target đang UP

Giả sử Prometheus scrape Node Exporter ở nhiều máy, mỗi target mang nhãn `job`, `instance` và `cluster`.

Muốn giữ các series filesystem của những target có `up=1`:

```promql
node_filesystem_avail_bytes{job="node-exporter"}
and on(cluster,job,instance)
(up{job="node-exporter"} == 1)
```

Mỗi filesystem có nhãn `device`/`mountpoint`/`fstype`; `up` chỉ có một series per target. `on(cluster,job,instance)` cho phép tất cả filesystem series của target có UP được giữ.

**Ý nghĩa giới hạn:** Khi target bị DOWN, truy vấn không còn hiển thị filesystem metric có thể vẫn có trong lịch sử. Đây là một bộ lọc theo trạng thái **scrape hiện tại**, không phải metric chứng minh filesystem an toàn. Dashboard điều tra sự cố đôi khi cần **giữ lại dữ liệu lịch sử**, nên không nhất thiết dùng bộ lọc `and` cho mọi panel.

### 12.2. Tìm Pod có trong Kubernetes inventory nhưng không có scrape target

Nếu đã có **kube-state-metrics** và metric `kube_pod_labels` được cấu hình để cung cấp `label_app`, có thể chọn Pods checkout:

```promql
kube_pod_labels{
  namespace="payments",
  label_app="checkout"
}
unless on(namespace,pod)
up{job="spring-checkout",namespace="payments"}
```

Biểu thức giữ các **Pod info series bên trái** không có `up` target nào cùng `namespace,pod`. Đây là một phép so sánh inventory với discovery:

- LHS đại diện cho các Pods được kube-state-metrics nhìn thấy.
- RHS đại diện cho các targets được Prometheus scrape và đã được gắn nhãn `namespace`/`pod`.
- `unless` trả Pods LHS không có target matching.

**Các giả định bắt buộc:**

1. kube-state-metrics được cài và scrape thành công; `kube_pod_labels` thực sự có label `label_app` theo allowlist cấu hình.
2. Prometheus Operator/Kubernetes SD đã gắn nhãn `pod` và `namespace` vào `up` của Spring Boot targets.
3. Phạm vi inventory bao gồm Pods *đáng lẽ được scrape*. Nếu một Pod chưa ready, đang terminating hoặc không có cổng metrics theo thiết kế, nó có thể xuất hiện ở LHS nhưng hợp lệ khi không có RHS.
4. Có thể cần lọc thêm phase/readiness/owner để tránh false positives; tên labels thật phụ thuộc bản cài.

Không kết luận lỗi Prometheus chỉ vì query trả output. Đây là **danh sách đối tượng cần đối chiếu** với ServiceMonitor/PodMonitor, EndpointSlices, RBAC và lifecycle Kubernetes.

### 12.3. Chỉ điều tra metric thiếu trên target đang scrape thành công

Một service Java/Spring Boot thường có metric `jvm_memory_used_bytes` khi Actuator/Micrometer được cấu hình đúng.

Truy vấn:

```promql
(up{job="spring-checkout"} == 1)
unless on(job,instance)
jvm_memory_used_bytes{job="spring-checkout",area="heap"}
```

Ý nghĩa: những target đang được Prometheus scrape thành công **nhưng không có series heap memory phù hợp**.

Nguyên nhân có thể là:

- Thiếu registry/binder hoặc metric chưa được xuất.
- Đường scrape đang trỏ nhầm exporter/process.
- `metric_relabel_configs` vô tình drop metric JVM.
- Nhãn `area`, `job` hoặc `instance` khác kỳ vọng.
- Bản ứng dụng hoặc Micrometer đổi tên metric.
- JVM memory series tạm thời không có trong instant query.

Nếu mục đích là kiểm tra **mọi target**, không nên chỉ dùng `up==1`: nó chủ ý loại targets DOWN. Hãy giám sát riêng `up == 0`.

### 12.4. Phát hiện metric cũ vẫn còn trên target đã không được discovery

Giả sử trong quá trình đổi job, một recording rule hoặc remote-read source có metric traffic của target, nhưng job scraper chính không còn nhận target đó:

```promql
legacy_service_requests_total
unless on(cluster,instance)
up{job="legacy-service"}
```

Một series output có thể cho biết metric traffic tồn tại trong dữ liệu query nhưng không có `up` cùng khóa. Nó có thể là hậu quả của labels khác nhau, rule đánh giá từ nguồn khác, hoặc dữ liệu lịch sử vẫn hiện hành — không phải bằng chứng duy nhất exporter bị “mồ côi”.

**Đừng tự lấy `unless` làm phương pháp khám phá mọi series trong TSDB**; nó chỉ xét các instant vector elements xuất hiện ở thời điểm query.

### 12.5. Đọc `up=0` và absence khác nhau

| Tình huống | `up` | Truy vấn mẫu hữu ích |
| --- | --- | --- |
| Target còn active, scrape thành công | Có sample 1 | `up == 1` |
| Target còn active, scrape lỗi | Có sample 0 | `up == 0` |
| Target bị gỡ khỏi discovery | Có thể không còn instant sample | Inventory `unless on(...) up` hoặc `absent(up{...})` |
| Source metric thiếu nhưng target UP | `up=1`, metric khác rỗng | `(up==1) unless on(...) source_metric` |
| Metric vẫn còn nhưng target DOWN | Có thể metric còn trong cửa sổ lịch sử; instant metric có thể stale | Kiểm tra `up`, `timestamp` và range data |

Một target mất khỏi discovery **không nhất thiết tạo `up=0`**, nên alert `up == 0` đơn lẻ có thể bỏ sót. Tuy nhiên, một phép `unless` cũng **không biết số target bắt buộc** nếu không có một LHS inventory/metric đại diện đầy đủ.

## 13. `or` để fallback: làm đúng khi dữ liệu thiếu và không giả tạo giá trị

`or` thường được dùng để bổ sung một series từ RHS khi LHS vắng mặt. Đây là một kỹ thuật hữu ích nhưng rất dễ che giấu “No data”.

### 13.1. Khi một metric đổi tên qua quá trình migration

Một ứng dụng đổi tên Counter từ `old_checkout_requests_total` sang `checkout_requests_total`. Trong quá trình triển khai, một số instances chỉ xuất tên cũ, số còn lại xuất tên mới.

Một query minh họa:

```promql
rate(checkout_requests_total{service="checkout"}[5m])
or on(cluster,namespace,instance,route,status)
rate(old_checkout_requests_total{service="checkout"}[5m])
```

Nếu **cả hai metric có cùng ngữ nghĩa và đơn vị**, nó ưu tiên tốc độ mới ở nơi có series khớp và bổ sung tốc độ cũ ở nơi thiếu.

**Cần kiểm chứng:** Các nhãn `cluster`, `namespace`, `instance`, `route`, `status` phải có cùng ý nghĩa ở hai phía; có môi trường dùng `code` thay vì `status`, hoặc không có `route`. `on(...)` không tự chuyển tên label. Nếu khóa quá hẹp, có thể làm mất nhiều routes; nếu quá rộng, fallback không khớp và tạo các series chồng chéo.

**Quan trọng:** `rate` của Counter cần đủ samples, nên trong giai đoạn startup một metric mới có thể tạm chưa có tốc độ. Fallback về metric cũ khi còn được xuất có thể hữu ích, nhưng cũng có thể giữ số liệu cũ sai nếu hai hệ thống đo những sự kiện khác nhau. Cần có kế hoạch bỏ fallback sau migration.

### 13.2. `metric or vector(0)` có thể tạo một series lạ

Giả sử:

```text
metric{instance="a"} 5
```

Truy vấn:

```promql
metric or vector(0)
```

lấy cả `{instance="a"} 5` lẫn `{} 0` vì `vector(0)` không mang nhãn `instance` nên **không match** với series L trong phép set matching mặc định.

Đây không phải thao tác “nếu metric có thì dùng metric, nếu không có thì trả 0” **theo từng instance**. Nó còn có thể làm Grafana xuất hiện một đường series vô danh.

Nếu L đã được tổng hợp thành một phần tử **không có nhãn**:

```promql
sum(rate(http_requests_total[5m])) or vector(0)
```

thì fallback có thể hoạt động như dự kiến ở mức **toàn cục**, vì hai phía đều có khóa nhãn rỗng khi L có một phần tử. Nhưng phải phân biệt “không có request” với “đang mất metrics”.

### 13.3. `or on() vector(0)` chỉ fallback toàn bộ vector

Ví dụ:

```promql
metric or on() vector(0)
```

Vì `on()` chọn khóa matching rỗng:

- Nếu `metric` có **ít nhất một phần tử**, RHS có match và không được thêm; giữ nguyên toàn bộ L.
- Nếu `metric` **hoàn toàn rỗng**, output lấy `vector(0)` với nhãn rỗng.

Điều này hữu ích khi muốn một giá trị fallback toàn cục. Nó **không** tạo zero cho từng `instance`/`service` chưa có trong L nhưng có trong inventory.

Không dùng nó để tuyên bố mỗi instance đã thực sự đo được zero.

### 13.4. Fallback theo service cần một tập service làm cơ sở

Giả sử muốn vẽ **requests/s theo service** và chỉ hiển thị zero cho service có ít nhất một scrape target UP nhưng chưa có HTTP Counter rate:

```promql
sum by (service) (
  rate(checkout_http_requests_total[5m])
)
or on(service)
(
  0 * (
    sum by (service) (up{job="checkout"} ) > 0
  )
)
```

Giải thích:

1. LHS tính requests/s theo `service`.
2. RHS từ `up` của các target, nhóm theo `service`, chỉ giữ nhóm **có ít nhất một target UP** bằng so sánh `>0` không có `bool`.
3. Nhân 0 tạo **một sample zero** cho mỗi service trong RHS.
4. `or on(service)` chỉ thêm zero cho những service **không có series tốc độ** ở LHS.

Đây là một mẫu có điều kiện, không phải công thức bắt buộc. Nó chỉ hợp lý nếu **metric request rate vắng mặt trong khi target UP có ý nghĩa “chưa có sự kiện”** theo thiết kế instrumentation. Nếu metric vắng mặt do bug/meter filter/drop labels, fallback sẽ che lỗi. Nên giám sát riêng metric presence.

Ngoài ra, nếu LHS không có nhãn `service` nhưng RHS có, công thức không thể tự sửa việc thiếu nhãn. Cần chuẩn hóa target labels.

### 13.5. Zero thực khác absence

- LHS có sample `0` → `or` **giữ zero từ L** nếu match. Nó không thay zero bằng RHS.
- LHS không có sample → RHS có thể bổ sung nếu không bị matched bởi phần tử L khác theo khóa đã chọn.
- LHS có `NaN` hoặc `Inf` → vẫn là phần tử hiện diện; `or` không tự thay nó.
- LHS có native histogram sample → vẫn có phần tử; RHS không tự được chọn theo “sample type tốt hơn”.

Tránh dùng `or` như công cụ sửa chất lượng dữ liệu. Nếu cần xử lý giá trị `NaN` hoặc invalid histogram, phải thiết kế kiểm tra riêng và quan sát warnings.

## 14. Alerts và recording rules: bảo toàn ý nghĩa từng nhánh

### 14.1. Cảnh báo exporter DOWN và metric bắt buộc thiếu là hai trường hợp

Cảnh báo scrape failure:

```yaml
groups:
  - name: checkout-observability
    interval: 30s
    rules:
      - alert: CheckoutExporterScrapeFailed
        expr: up{job="spring-checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Scrape thất bại: {{ $labels.instance }}"

      - alert: CheckoutJvmMetricsMissing
        expr: |
          (up{job="spring-checkout"} == 1)
          unless on(job,instance)
          jvm_memory_used_bytes{job="spring-checkout",area="heap"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Đang scrape được {{ $labels.instance }} nhưng thiếu JVM heap metrics"
```

- Rule thứ nhất chỉ xét các targets **đã có `up`** và scrape fail.
- Rule thứ hai kiểm tra một metric kỳ vọng, nhưng chỉ khi target UP; cần điều chỉnh theo phiên bản Boot/Micrometer và khả năng phát metric.
- Không rule nào tự phát hiện một target **đã biến mất hoàn toàn khỏi service discovery** nếu không có nguồn inventory khác.

Một alert thứ ba cho job bắt buộc phải có ít nhất một target:

```yaml
- alert: CheckoutTargetsAbsent
  expr: absent(up{job="spring-checkout"})
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Không còn target spring-checkout trong Prometheus"
```

Đây là **fragment một alert** để thêm vào `rules:` trong group phù hợp, không phải toàn bộ file YAML độc lập. `absent` chỉ phát hiện mất **tất cả** targets của selector; không phát hiện thiếu một trong N replicas.

### 14.2. Khi nào kết hợp điều kiện bằng `and`?

Muốn chỉ alert khi process có lỗi nghiệp vụ tăng nhanh **và** source health vẫn tốt:

```promql
(
  rate(checkout_business_errors_total{job="checkout"}[5m]) > 1
)
and on(job,instance)
(up{job="checkout"} == 1)
```

Ý nghĩa: giữ các **error-rate series của vế trái** vượt 1 lỗi/giây, nếu có `up=1` cùng target. Điều kiện error-rate đã lọc trước, nên `and` có thể sử dụng nó như set L.

Nếu một instance có nhiều nhãn như `error_type`, `route`, nhiều phần tử lỗi có thể cùng match một `up`. Không cần `group_left`. Nếu điều kiện nghiệp vụ yêu cầu **tổng lỗi toàn service**, hãy aggregate `sum by(service)(rate(...))` trước và match với health condition được tổng hợp cùng khóa service.

### 14.3. Cảnh báo `unless` cần thời gian chờ hợp lý

Trong giai đoạn rollout, một target có thể bắt đầu `up=1` trước khi xuất một metric chỉ được tạo khi sự kiện đầu tiên xảy ra. Một alert `unless` tức thời có thể gây false positives.

Khi định nghĩa metrics bắt buộc:
- Nên dùng metrics **luôn được phát** (ví dụ thông tin process/Actuator) thay vì Counter chỉ sinh sau request đầu tiên, nếu có thể.
- Cân nhắc `for` đủ dài để cho exporter/framework khởi tạo.
- Phân tách “target không scrape được” và “metric bắt buộc không có”.
- Đối chiếu inventory/labels khi target bị gỡ khỏi discovery.

### 14.4. Recording rule kết hợp phép hợp cần đơn vị rõ

Một migration có thể có rule:

```yaml
groups:
  - name: checkout-migration
    interval: 30s
    rules:
      - record: checkout:requests_per_second:rate5m
        expr: |
          sum by (cluster,service) (
            rate(checkout_requests_total[5m])
            or on(cluster,service,instance,route,status)
            rate(old_checkout_requests_total[5m])
          )
```

Đây là **mẫu minh họa**, chỉ đúng khi hai Counter đo cùng loại sự kiện, nhãn và đơn vị tương thích, và `sum` không đếm trùng do matching quá hẹp/rộng. Trong quá trình dual-publish metrics, cần kiểm chứng bằng các queries per-instance để chắc rằng union chỉ ưu tiên một nguồn cho mỗi logical series.

Các recording rules ghi time series mới vào TSDB: tránh dùng `or` trộn hai loại metric không liên quan, vì sau khi ghi với một tên mới sẽ khó biết source thật của một sample nếu không có nhãn phân biệt.

### 14.5. Trình bày trên Grafana

Phép `and`, `or` hoặc `unless` được đánh giá lại tại **mỗi evaluation step** của một range query. Khi series trở nên stale hoặc một điều kiện so sánh đổi trạng thái, phần tử có thể xuất hiện rồi biến mất theo thời gian.

Điều đó có thể hiện ra dưới dạng **đứt đoạn**, không nhất thiết là đường thẳng về zero. Không tự dùng panel transformation lấp 0 khi một target bị xóa hoặc không có metric: người xem cần biết “không có dữ liệu” khác “đã đo được 0”.

Nếu dùng `or` để migration, đặt tên và legend rõ ràng. Cẩn trọng vì output có thể giữ metric names/labels của hai nguồn khác nhau, gây nhầm khi panel tự động dùng `__name__` làm legend.

## 15. Native histogram và float: set operators không so sánh giá trị

Prometheus hỗ trợ **float samples** và **native histogram samples** trong instant vector. Set operators `and`, `or`, `unless` làm việc trên **sự hiện diện và nhãn matching**, nên hỗ trợ cả hai sample types theo cùng nguyên tắc.

Ví dụ khái niệm:

```text
L:
http_request_duration_seconds{job="api",instance="a"} native_histogram(...)
http_request_duration_seconds{job="api",instance="b"} native_histogram(...)

R:
up{job="api",instance="a"} 0
up{job="api",instance="c"} 1
```

Truy vấn:

```promql
http_request_duration_seconds
and on(job,instance)
up
```

trả **histogram của instance a**, dù value của `up=0`. Kết quả không bị giảm xuống float, không lấy `histogram_count`, không kiểm tra histogram bucket schema với RHS; đây chỉ là **lọc series L có match**.

```promql
http_request_duration_seconds
unless on(job,instance)
up
```

trả histogram của instance b vì không có RHS matching.

```promql
http_request_duration_seconds
or on(job,instance)
up
```

giữ hai histograms L, sau đó thêm `up` float sample của instance c. **Output có thể trộn histogram và float samples.** Điều này hợp lệ với set operators nhưng không hợp lý để dùng trực tiếp như một series đo cùng đơn vị.

### 15.1. Không tính số quan sát bằng `and`

`histogram_count(rate(http_request_duration_seconds[5m]))` là cách trích số quan sát/s từ native histogram counter phù hợp. `and` không thay thế hàm này.

Nếu mục đích là tìm histogram của target đang UP:

```promql
rate(http_request_duration_seconds[5m])
and on(job,instance)
(up == 1)
```

đó chỉ là **lọc histogram rate samples** khi có target UP, không phải phép tính quantile. Cần dùng `histogram_quantile` hoặc các hàm histogram tương ứng để trả lời câu hỏi về độ trễ.

### 15.2. Classic histogram là nhiều float series

Classic histogram cung cấp các float series `*_bucket{le="..."}`, `*_sum`, `*_count`. Nếu dùng:

```promql
rate(http_request_duration_seconds_bucket[5m])
and on(job,instance)
(up == 1)
```

mọi bucket series `le` của những targets UP được giữ. Nhãn `le` không mất do `on(job,instance)` — nó chỉ bị bỏ qua **trong matching**, không bị xóa khỏi kết quả.

Đây là ví dụ khác cho thấy `on` **không phải aggregation** và set operators không tự gộp histograms.

## 16. Lab tự chứa: kiểm chứng tập hợp bằng `vector()` và `label_replace()`

Lab này chỉ yêu cầu một Prometheus có thể chạy instant query; **không cần viết exporter, build ứng dụng hay có metric dữ liệu riêng**. Chúng ta dùng `vector(n)` để tạo một instant vector một phần tử, sau đó `label_replace()` gắn nhãn `instance`.

**Lưu ý về kỹ thuật:** Trong các biểu thức bên dưới, `vector(n)` có tập nhãn rỗng; `label_replace(..., "instance", "api-a", "__name__", ".*")` lấy chuỗi nguồn của nhãn `__name__` đang vắng mặt (chuỗi rỗng), khớp regex `.*` và gắn label `instance="api-a"`. Đây là dữ liệu **tạo trong lúc query**, không được ghi vào TSDB. Nếu dùng công cụ ngoài, cần chạy **từng biểu thức nguyên vẹn**, không coi `L` và `R` là biến PromQL có sẵn.

### 16.1. Tạo vector L gồm a, b, c

Chạy:

```promql
label_replace(vector(100), "instance", "api-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "api-b", "__name__", ".*")
or
label_replace(vector(50), "instance", "api-c", "__name__", ".*")
```

Kết quả dự kiến:

```text
{instance="api-a"} 100
{instance="api-b"} 0
{instance="api-c"} 50
```

Lưu ý value 0 của api-b **vẫn có mặt** trong output. `or` nối các phần tử khác nhãn, không lọc value 0.

### 16.2. Tạo vector R gồm a, b, d

Chạy:

```promql
label_replace(vector(1), "instance", "api-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "api-b", "__name__", ".*")
or
label_replace(vector(1), "instance", "api-d", "__name__", ".*")
```

Kết quả dự kiến:

```text
{instance="api-a"} 1
{instance="api-b"} 0
{instance="api-d"} 1
```

Hai vectors L/R của lab không có metric name, `job` hay `env`. Ta dùng `on(instance)` làm khóa, tương đương vai trò `on(job,instance)` của ví dụ production ở đầu bài.

### 16.3. Thực hành `and`: giao L với R

Chạy **toàn bộ một biểu thức**:

```promql
(
  label_replace(vector(100), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(50), "instance", "api-c", "__name__", ".*")
)
and on(instance)
(
  label_replace(vector(1), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "api-d", "__name__", ".*")
)
```

Kỳ vọng:

```text
{instance="api-a"} 100
{instance="api-b"} 0
```

**Tự kiểm tra:** api-b không bị loại dù L/R đều có value 0; api-c bị loại vì thiếu RHS; api-d không được thêm vì `and` giữ mẫu L.

### 16.4. Thực hành `or`: hợp hai vectors

```promql
(
  label_replace(vector(100), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(50), "instance", "api-c", "__name__", ".*")
)
or on(instance)
(
  label_replace(vector(1), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "api-d", "__name__", ".*")
)
```

Kỳ vọng:

```text
{instance="api-a"} 100
{instance="api-b"} 0
{instance="api-c"} 50
{instance="api-d"} 1
```

**Quan sát:** RHS api-a có value 1 nhưng bị bỏ vì LHS đã có api-a=100. RHS api-b=0 cũng bị bỏ vì LHS đã có api-b=0. RHS api-d được bổ sung.

Thử **đảo hai ngoặc trái/phải** và dự đoán trước output: api-a lúc này sẽ có sample 1 và api-b vẫn 0 từ R; api-c được thêm từ L.

### 16.5. Thực hành `unless`: L trừ R

```promql
(
  label_replace(vector(100), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(50), "instance", "api-c", "__name__", ".*")
)
unless on(instance)
(
  label_replace(vector(1), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "api-d", "__name__", ".*")
)
```

Kỳ vọng:

```text
{instance="api-c"} 50
```

Lệnh này cho thấy `unless` loại các series L theo **sự hiện diện** của RHS, không theo hiệu số sample values.

### 16.6. Kiểm tra tác động của giá trị 0 và fallback

Thử:

```promql
label_replace(vector(5), "instance", "api-a", "__name__", ".*")
or vector(0)
```

Vì phần tử bên trái có `instance="api-a"`, còn `vector(0)` không có nhãn, chúng không match mặc định. Kết quả **hai phần tử**:

```text
{instance="api-a"} 5
{} 0
```

Tiếp theo:

```promql
label_replace(vector(5), "instance", "api-a", "__name__", ".*")
or on() vector(0)
```

Với `on()` khớp theo khóa rỗng, RHS bị bỏ khi L còn phần tử; kết quả chỉ còn `{instance="api-a"} 5`. Hãy tự giải thích vì sao cách thứ hai **không giúp điền zero riêng cho api-b** vốn không xuất hiện ở L.

### 16.7. API kiểm tra kết quả và số phần tử

Nếu Prometheus đang chạy tại `http://127.0.0.1:9090`:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=label_replace(vector(5), "instance", "api-a", "__name__", ".*") or vector(0)'
```

Trong JSON response, xem `status`, `data.resultType`, `data.result[].metric` và `data.result[].value`. Kỳ vọng `resultType="vector"` và hai result entries, một với `instance="api-a"` và một với metric labels rỗng.

Muốn kiểm tra các biểu thức dài, sử dụng Prometheus expression browser hoặc Grafana Explore. Lab không yêu cầu chạy script tự động và không làm thay đổi trạng thái file YAML của bài học.

### 16.8. Áp dụng trên targets thật khi có

Nếu Prometheus đã scrape các targets:

```promql
up

up == 1

up == 0

up and on(job,instance) (up == 1)

up unless on(job,instance) (up == 1)
```

Ở ví dụ này:

- `up and on(job,instance) (up == 1)` giữ những target UP, với value 1 từ L.
- `up unless on(job,instance) (up == 1)` giữ những target **không UP** trong số targets có `up`, thường chính là target DOWN có value 0.
- Hai biểu thức ấy không tự phát hiện targets **đã biến mất khỏi discovery**, vì các targets đó không có trong L.

Thử thay `(up == 1)` bằng `(up == bool 1)` và giải thích vì sao kết quả thay đổi: RHS lúc này vẫn có các series DOWN mang value 0, nên `unless` có thể loại cả target DOWN.

## 17. Bài tập tình huống và đáp án

### Bài 1 — Phép giao giữ giá trị của vế nào?

Giả sử:

```text
A: {instance="a"} 100, {instance="b"} 0, {instance="c"} 12
B: {instance="a"} 0,   {instance="b"} 1, {instance="d"} 1
```

**Hỏi:** `A and on(instance) B` trả gì?

**Đáp án:** `a=100`, `b=0`, lấy values từ **A**, vì a/b có match. c bị loại, d không được thêm.

### Bài 2 — Đảo vế của `or`

Với cùng A/B, `B or on(instance) A` khác `A or on(instance) B` ở đâu?

**Đáp án:** Cả hai đều có các khóa a,b,c,d, nhưng `A or B` ưu tiên samples A cho a/b; `B or A` ưu tiên samples B cho a/b. Nhãn output của những phần tử trùng khóa cũng đến từ bên được ưu tiên.

### Bài 3 — Phép hiệu không phải phép trừ

**Hỏi:** `A unless on(instance) B` có tính `100-0` cho a và `0-1` cho b không?

**Đáp án:** Không. Nó chỉ trả **c=12** vì c không có match trong B. Những samples a/b bị loại hoàn toàn.

### Bài 4 — Lọc target UP bằng `bool`

Hai targets có `up{instance="a"}=1` và `up{instance="b"}=0`. So sánh:

```promql
http_requests_total and on(instance) (up == 1)
http_requests_total and on(instance) (up == bool 1)
```

**Đáp án:** Dòng đầu chỉ giữ HTTP series của a nếu chúng có mặt. Dòng hai có thể giữ HTTP series của **cả a và b**, vì `bool` tạo phần tử RHS b mang value 0 mà `and` vẫn coi là có match.

### Bài 5 — `on(job)` quá rộng

Hai instances a/b cùng job api. `up` của a=1 và b=0. Nếu dùng:

```promql
http_requests_total and on(job) (up == 1)
```

liệu HTTP series của b có thể được giữ không?

**Đáp án:** Có. RHS có một sample của a mang `job="api"`; mọi HTTP series cùng job có match theo khóa `job`, dù instance khác. Dùng `on(job,instance)` để lọc per-target, hoặc bổ sung `cluster`/`namespace` nếu cần.

### Bài 6 — `group_left` có nên đi cùng set operator?

```promql
http_requests_total and on(service) group_left health_check
```

**Đáp án:** Không hợp lệ. Set operators tự hỗ trợ many-to-many về sự hiện diện, không dùng `group_left`/`group_right`. Bỏ group modifier nếu mục đích là lọc theo có/không có matching series.

### Bài 7 — Thứ tự ưu tiên

```promql
A or B unless C
```

được parse thế nào?

**Đáp án:** `A or (B unless C)` vì `unless` có mức ưu tiên cao hơn `or`. Nếu muốn lấy hợp A/B rồi loại C, phải viết `(A or B) unless C`.

### Bài 8 — Cảnh báo metric bắt buộc bị thiếu

Bạn muốn phát hiện instance checkout **được scrape thành công** nhưng không có JVM heap memory metric. Viết PromQL.

**Đáp án tham khảo:**

```promql
(up{job="spring-checkout"} == 1)
unless on(job,instance)
jvm_memory_used_bytes{job="spring-checkout",area="heap"}
```

Cần xác nhận nhãn và metric có thật trong dữ liệu, và có alert `up==0` riêng. Không dùng `up unless jvm_metric` với khóa sai rồi mặc định mọi missing đều là lỗi instrumentation.

### Bài 9 — Fallback zero không xuất theo từng instance

```promql
metric{service="api"} or vector(0)
```

**Hỏi:** Vì sao Grafana có thể thấy một series `{} 0` dù metric ở L có data?

**Đáp án:** L có nhãn, `vector(0)` không có nhãn nên không match mặc định. `or` thêm RHS. Dùng `or on() vector(0)` nếu chủ đích chỉ fallback **toàn vector** khi L trống; muốn fallback per-service phải có RHS inventory per-service phù hợp.

### Bài 10 — Phân biệt nhân bản và union

Dữ liệu L có ba routes của service checkout và RHS có hai `health_check` khác `check` nhưng cùng service. `L and on(service) R` trả mấy phần tử?

**Đáp án:** Giữ **ba** phần tử L nếu R có ít nhất một sample cho checkout, không phải 3×2=6. `and` là lọc theo có match, không tạo sản phẩm Cartesian.

### Bài 11 — Native histogram và một sample `up=0`

LHS có native histogram cho instance a; RHS có `up{instance="a"}=0`. `L and on(instance) R` xử lý ra sao?

**Đáp án:** Giữ **native histogram của L** nếu labels match, dù RHS value 0; không chuyển thành float hay tính bucket khác. `unless` sẽ loại histogram ấy vì match tồn tại.

### Bài 12 — Thiếu target khác target DOWN

Một service có ba replicas kỳ vọng nhưng Prometheus chỉ còn hai `up` series, cả hai bằng 1. Có thể dùng `up==0` hoặc `count(up)==2` để chắc chắn phát hiện replica thứ ba bị xóa không?

**Đáp án:** `up==0` không phát hiện vì hai targets đều UP, replica thứ ba không có series. `count(up)==2` chỉ có giá trị cảnh báo khi biết **expected replicas = 3** và selector chính xác; cần đối chiếu deployment/inventory, tránh false positives khi scale down hợp lệ.

## 18. Chẩn đoán và checklist vận hành

### 18.1. Bảng lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `A and B` trả rỗng dù hai vế có data | Nhãn không match; một phía có `route`/`status`/`method` khác | Kiểm tra raw labelsets; dùng `on` hoặc `ignoring` đúng khóa |
| `A and on(job) B` giữ quá nhiều | Khóa quá rộng, match mọi instance cùng job | Dùng `on(job,instance)` hoặc thêm `cluster,namespace` |
| `A unless B` loại hết dù B có value 0 | Set operator kiểm tra hiện diện, không kiểm tra value | Lọc B trước khi dùng `unless`, ví dụ `B == 1` nếu hợp lý |
| `A and (up == bool 1)` vẫn giữ DOWN | `bool` giữ sample value 0 trên RHS | Bỏ `bool` khi muốn lọc những target UP |
| `A or B` “không thay value 0 bằng B” | LHS có sample 0 nên đã match | Đây là semantics đúng của `or`; xử lý nguồn nếu zero sai |
| `A or vector(0)` thêm đường vô danh | RHS không có nhãn, LHS có | Dùng `or on() vector(0)` cho fallback toàn cục; không xem đó là fallback per-target |
| `A or on(service) B` có nhiều rows service mới | RHS có nhiều series cùng service và không có match LHS | Tổng hợp RHS theo khóa phù hợp nếu cần một row/service |
| `A unless B or C` vẫn có C | `unless` ưu tiên trước `or` | Dùng `A unless (B or C)` khi muốn loại cả B lẫn C |
| `A and ... group_left B` báo lỗi parser | Group modifier không áp dụng cho set operators | Xóa group modifier; hoặc đổi bài toán thành arithmetic join |
| Hai vế cùng có metric nhưng không match | Nhãn namespace/cluster/instance sai hoặc thiếu | Xem labelsets, target relabeling, giữ identity nhất quán |
| `unless` phát hiện thiếu nhiều metric khi rollout | Metric tạo chậm, scrape mới UP, hoặc target đổi nhãn | Dùng `for`, kiểm tra exporter và metric presence |
| Set expression mất series sau scale down | Target stale/không còn trong discovery | So sánh target API, Kubernetes inventory và timestamps |
| `or` sau migration cộng traffic gấp đôi | Hai tập metric không khớp khóa/label và đều vào union | Kiểm tra identity per series, so sánh metric names/labels và sums |
| Union trộn bytes với `up` | Hai vế khác ngữ nghĩa, đơn vị | Không dùng chung như một metric thống nhất |
| Native histogram vẫn xuất hiện khi RHS value 0 | Set operator không quan tâm sample values | Nếu cần lọc health, dùng `up == 1` không có `bool` |
| Alert không thấy một Pod bị xóa | Không có inventory vế trái, chỉ kiểm tra `up==0` | Dùng source inventory và `unless on(namespace,pod) up` phù hợp |
| Query dùng range vector bị type error | Set operator nhận instant vector hai phía | Dùng `rate`/`last_over_time` hoặc range function phù hợp |
| Output của `and` có nhiều routes cùng instance | Set operator không aggregation | Thêm `sum by(...)`/`group by(...)` nếu cần sau khi lọc |

### 18.2. Runbook điều tra theo thứ tự

1. **Đọc hai đầu vào riêng:** chạy LHS, RHS như hai instant queries cùng evaluation timestamp, xem số series, names, labels và sample values.
2. **Chọn khóa:** viết rõ vì sao cần `job,instance` hay `cluster,namespace,pod`; tránh `on(job)` nếu cần per-instance.
3. **Kiểm tra sample hiện diện:** value `0` vẫn là một phần tử; `NaN`/histogram cũng không tự bị loại.
4. **Đọc modifier `bool`:** nếu RHS được tạo bởi so sánh `bool`, có thể còn mọi phần tử và làm `and`/`unless` có kết quả ngoài mong đợi.
5. **Kiểm tra đầu ra:** `and/unless` giữ sample L, `or` lấy tất cả L và chỉ thêm RHS chưa match. Đừng kỳ vọng giá trị 0/1 đại diện kết quả Boolean.
6. **Phân biệt thiếu metric với thiếu target:** xem `up`, `/api/v1/targets?state=any`, Service Discovery, target relabeling, exporter logs và namespace labels.
7. **Kiểm tra ưu tiên:** đặt ngoặc tường minh khi có `and`, `unless` và `or` trong cùng query; nhớ `and/unless` ưu tiên cao hơn `or`.
8. **Xem label cardinality:** matching quá rộng có thể giữ nhiều series; union trên các metric khác nhãn có thể tạo thêm series nhiều hơn dự kiến.
9. **Kiểm tra staleness/query step:** mỗi step là một phép set mới; series có thể biến mất khi stale mà không về 0.
10. **Xác nhận ngữ nghĩa nghiệp vụ:** fallback zero, metric bắt buộc, expected target count và giai đoạn rollout phải được định nghĩa bằng chính sách, không suy từ sự hiện diện đơn thuần.

### 18.3. Checklist trước khi đưa vào recording/alerting rules

- [ ] Cả hai vế của `and`/`or`/`unless` đều là **instant vectors**.
- [ ] Đã xác nhận ý nghĩa: giao, hợp có ưu tiên vế trái, hoặc hiệu giữ vế trái không match.
- [ ] Không nhầm sample value 0 với việc thiếu series.
- [ ] Với `and` và `unless`, biết output giữ giá trị và nhãn của LHS.
- [ ] Với `or`, hiểu sample RHS chỉ được thêm khi chưa có match ở LHS.
- [ ] Đã thử đảo vế để thấy ý nghĩa và source value thay đổi.
- [ ] Khóa matching `on(...)` hoặc `ignoring(...)` đầy đủ, không match nhầm giữa jobs/cluster/namespaces.
- [ ] Không dùng `group_left`/`group_right` với set operators.
- [ ] Đã kiểm tra trường hợp many-to-many và số series output.
- [ ] Đặt ngoặc khi trộn `and`/`unless` với `or`, không dựa vào suy đoán thứ tự.
- [ ] Nếu RHS là điều kiện `up==1`, không dùng `bool` khi muốn lọc phần tử down.
- [ ] Không dùng `unless` thay `!=` hoặc coi nó là phép trừ số học.
- [ ] Không dùng `or` để trộn những metric khác đơn vị/ngữ nghĩa nếu kết quả sẽ được hiểu như một metric thống nhất.
- [ ] Với fallback zero, đã xác định trường hợp missing có thể diễn giải là zero hay phải là unknown.
- [ ] Với alerts “metric bắt buộc thiếu”, đã giám sát target down riêng và chọn `for` hợp lý.
- [ ] Với alerts thiếu target, có inventory kỳ vọng; không chỉ dùng `up==0`.
- [ ] Với Kubernetes, đã kiểm tra `namespace`/`pod` labels và nguồn kube-state-metrics trước khi chạy `unless` so inventory.
- [ ] Với native histograms, hiểu set operators giữ nguyên sample type của phía được chọn.
- [ ] Đã kiểm tra kết quả trên cùng timestamp và quan sát raw query qua HTTP API khi cần.
- [ ] Đã kiểm tra recording rule không làm phát sinh series churn/cardinality ngoài dự kiến.
- [ ] Grafana không chuyển “No data” thành zero một cách che giấu sự cố scrape.

## Tài liệu tham khảo

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `and`, `or`, `unless`, vector matching, `on`/`ignoring`, many-to-many và thứ tự ưu tiên.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types, staleness và evaluation timestamps.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `vector()`, `label_replace()`, `rate()`, `absent()` và `timestamp()`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/targets` và cấu trúc result.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): ghi các series kết quả và tên metric mới.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): sử dụng biểu thức có điều kiện và `for`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): target labels, service discovery và relabeling.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế labels ổn định, chống cardinality.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): selectors/metadata của ServiceMonitor và PodMonitor.
- [Kubernetes — Service networking](https://kubernetes.io/docs/concepts/services-networking/service/): Services, EndpointSlices và target discovery.
