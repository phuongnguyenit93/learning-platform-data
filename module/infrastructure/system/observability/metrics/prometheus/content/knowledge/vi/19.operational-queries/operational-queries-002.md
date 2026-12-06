# Tính tỷ lệ lỗi có xử lý dịch vụ không có lưu lượng

## Mục tiêu bài học

**Tỷ lệ lỗi** là một trong những truy vấn vận hành quan trọng nhất trên Prometheus: trong tổng số request xử lý, bao nhiêu phần bị lỗi? Một công thức tưởng chừng đơn giản như `rate(errors_total[5m]) / rate(requests_total[5m])` có thể trả kết quả sai, `NaN` hoặc **không có series nào** nếu dịch vụ không có request, chưa từng phát sinh lỗi, mất metrics hoặc hai vế không khớp nhãn.

Bài thuộc chương **Truy vấn vận hành** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`. Nó nối ngữ nghĩa counter, scrape, labels, truy vấn PromQL, recording/alerting rules và Grafana với quyết định **khi nào hiển thị 0%, khi nào hiển thị “không có lưu lượng” và khi nào phải cảnh báo mất dữ liệu**.

Sau bài học, bạn có thể:

1. Định nghĩa tỷ lệ lỗi bằng **cùng tập request** ở tử số và mẫu số.
2. Tính đúng counter rate/increase trước khi tổng hợp nhiều instance.
3. Phân biệt rõ **0 lỗi**, **0 request** và **telemetry vắng mặt**.
4. Dùng `or on(job)` với `0 * mẫu_số` để lấp tử số chưa được instrument, **không tự tạo dữ liệu cho job biến mất**.
5. Dùng điều kiện lưu lượng tối thiểu để tránh báo động từ một vài request đơn lẻ.
6. Tránh `NaN`, `+Inf` và lỗi vector matching; hiểu hạn chế của `clamp_min` và `or vector(0)`.
7. Thiết kế dashboard, recording rules và alerts để phân biệt lỗi thực với thiếu telemetry.
8. Kiểm tra tính đúng bằng bảng tính tay, các subexpression, PromQL và bài tập.

**Nguyên tắc xuyên suốt:** “Không có lỗi được quan sát” **không đồng nghĩa** “dịch vụ đang phục vụ request với tỷ lệ lỗi bằng 0%”. Mỗi phép chia phải có **mẫu số có dữ liệu và có ý nghĩa**.

## 1. Định nghĩa tỷ lệ lỗi và hợp đồng metric

Giả sử ứng dụng instrument một counter:

~~~text
# HELP http_requests_total Total completed HTTP requests.
# TYPE http_requests_total counter
http_requests_total{job="checkout-api",instance="a:8080",code="200"} 125000
http_requests_total{job="checkout-api",instance="a:8080",code="500"} 420
http_requests_total{job="checkout-api",instance="b:8080",code="200"} 110000
http_requests_total{job="checkout-api",instance="b:8080",code="503"} 180
~~~

Các số trên là **giá trị counter tích lũy** tại một lần scrape, **không phải** số request trong 5 phút. Tên metric và nhãn `code` trong bài là hợp đồng ví dụ; nhiều ứng dụng dùng `status`, `status_code`, `route` hoặc tên metric khác. Khi áp dụng, cần đối chiếu tên/nhãn trong hệ thống thật.

Với một cửa sổ có tổng số request \(N\) và số request được xem là lỗi \(E\), tỷ lệ lỗi:

\[
\mathrm{error\ ratio}=\frac{E}{N},\qquad N>0,\quad 0\leq E\leq N.
\]

- Giá trị **0.02** nghĩa là 2% request trong cùng cửa sổ là lỗi.
- Giá trị **0** có nghĩa hệ thống có request được đo nhưng không có lỗi được đo theo định nghĩa, **nếu telemetry đáng tin**.
- Khi **N = 0**, tỷ lệ lỗi **không được định nghĩa** về mặt phép chia, dù số lỗi cũng bằng 0.
- Khi **không đo được N**, chưa thể suy ra N=0; đây là **thiếu dữ liệu**, không phải một số 0 hợp lệ.

### 1.1. Xác định chính xác điều gì là “lỗi”

Trong ví dụ HTTP có nhãn `code`:

~~~promql
http_requests_total{code=~"5.."}
~~~

chọn HTTP **5xx**. Đây là định nghĩa lỗi **server-side HTTP** thường dùng cho availability, nhưng **không phải định nghĩa SLO phổ quát**:

- Có trường hợp HTTP 4xx là lỗi của người dùng, không nên tính là lỗi hệ thống.
- Có trường hợp ứng dụng trả HTTP 200 nhưng nghiệp vụ thất bại; cần metric business errors hoặc phân loại khác.
- Một request timeout ở phía client có thể không tạo được counter response trên server; cần nguồn số liệu ở ingress/proxy hoặc probe.
- Nếu API trả cả success và error qua nhiều route, cần quyết định endpoint nào nằm trong phạm vi SLI.
- Nên xác định rõ retry, cancellation, gRPC status, 429, 499, circuit breaker và partial failure thuộc mẫu số/tử số nào.

**Tử số phải là tập con của mẫu số.** Không chia số lỗi ở ingress với số request ở một service downstream mà không chứng minh phạm vi và cách đếm nhất quán.

### 1.2. Sử dụng counter và rate/increase

Một phương pháp phổ biến để tính tỷ lệ lỗi ở mốc T trong 5 phút:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Ở đây:

1. `[5m]` lấy các sample trong khoảng 5 phút trước mốc đánh giá.
2. `rate()` tính tốc độ tăng trung bình **request/giây** của từng counter, xử lý reset.
3. `sum by(job)` cộng các instance/status về cùng một job, bỏ nhãn `instance`/`code`.
4. `/` chia hai **instant vectors** có cùng nhãn `job`, nên kết quả là một tỷ lệ không đơn vị, thông thường từ 0 đến 1.

Có thể dùng `increase(...[5m])` để ước lượng số request tăng trong khoảng đó; nếu cả hai phía dùng cùng range và cùng kiểu dữ liệu counter, chia các tổng `increase()` cũng thường cho tỷ lệ tương ứng. Với operational dashboards chạy liên tục, `rate()` và recording rules thường thuận tiện vì đơn vị request/giây.

**Không** áp dụng `rate()` sau khi đã cộng counter của nhiều replica bằng subquery: reset một replica có thể bị che bởi replica khác. Đúng là **rate từng counter trước, sum sau**.

## 2. Ba tình huống nhìn giống nhau nhưng phải xử lý khác

### 2.1. Bảng quyết định

Giả sử chúng ta đã tính **tốc độ tổng request** `T` và **tốc độ request lỗi** `E`, theo từng nhãn `job`.

| Tình huống | `T` | `E` | Tỷ lệ nên hiểu | Ý nghĩa vận hành |
|---|---:|---:|---|---|
| Có lưu lượng và có lỗi | 100 req/s | 5 req/s | **5%** | Phân tích mức lỗi |
| Có lưu lượng, error counter tồn tại nhưng không tăng | 100 req/s | 0 req/s | **0%** | Có bằng chứng không phát sinh lỗi theo metric |
| Có lưu lượng, **series lỗi chưa được tạo** | 100 req/s | *Absent* | Có thể quy về **0%** nếu metric contract cam kết đầy đủ | Cần fallback có điều kiện |
| Dịch vụ thật sự **không có request** | 0 req/s | 0 hoặc absent | **Không xác định** | Hiển thị “Idle/No traffic” thay vì mặc định 0% |
| Dịch vụ mất toàn bộ metrics | *Absent* | *Absent* | **Không có dữ liệu** | Điều tra scrape, discovery, instrumentation |
| Có số lỗi dương nhưng tổng request bằng 0 | 0 req/s | >0 req/s | **Không hợp lệ** | Sai phạm vi, nhãn, trễ dữ liệu hoặc metric contract |
| Có lưu lượng rất thấp | 0.003 req/s | 0.003 req/s | Có thể 100% trên ít request | Không nên page chỉ dựa trên tỷ lệ |

Trong PromQL, “không có phần tử vector” (*absent*) khác với “có phần tử giá trị 0”. Sự khác biệt này quyết định behavior của phép chia.

### 2.2. Vì sao 0/0 không phải 0?

PromQL áp dụng số học float theo IEEE 754:

~~~text
0 / 0   => NaN
5 / 0   => +Inf
0 / 5   => 0
~~~

Với ví dụ:

~~~promql
(
  sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
)
/
(
  sum by (job) (rate(http_requests_total[5m]))
)
~~~

nếu cả hai phía thực sự có sample giá trị 0 với cùng `job`, phép chia tạo **NaN**, không phải 0. Nếu tử số absent còn mẫu số có giá trị 0, phép chia không có cặp match và có thể trả **vector rỗng**.

Không nên dựa vào cách Grafana hiển thị NaN hoặc null để tự động suy ra dịch vụ hoạt động tốt.

### 2.3. Khi không có lỗi, series 5xx có thể vắng mặt

Nhiều thư viện instrumentation **khởi tạo một counter có label set chỉ khi nhãn đó được quan sát lần đầu**. Nếu service chưa từng có HTTP 500/503 kể từ khi start:

~~~promql
rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
~~~

có thể trả **vector rỗng**, ngay cả khi:

~~~promql
sum by (job) (rate(http_requests_total{job="checkout-api"}[5m]))
~~~

trả 100 req/s.

Phép chia hai vector chỉ ghép **các phần tử hiện có**; thiếu tử số sẽ dẫn tới job **không hiện trong kết quả**. Đây là lý do cần baseline bằng 0 **dựa trên mẫu số đã quan sát được**, thay vì `or vector(0)` một cách mù quáng.

### 2.4. Counter không thay đổi vẫn có thể trả rate 0

Nếu counter `http_requests_total{code="500"}` **đã tồn tại**, có nhiều sample trong cửa sổ nhưng không tăng, `rate(...[5m])` có thể trả **0**. Tử số khi đó không absent, phép chia với mẫu số dương trực tiếp cho 0%.

Ngược lại, nếu series chưa được tạo, bị bỏ do metric relabeling, chỉ có một sample, hay đã stale, `rate()` có thể không có output. **Không phải mọi absent đều có nghĩa “không có lỗi”.** Phải biết metric contract và tình trạng thu thập.

## 3. Các kiểu dữ liệu và thứ tự đánh giá

~~~mermaid
flowchart BT
    A["Counter http_requests_total<br/>theo job, instance, code"] --> B["rate(...[5m]) từng series"]
    B --> C["sum by(job) toàn bộ"]
    B --> D["sum by(job) chỉ 5xx"]
    C --> F["Tạo baseline 0 * total theo job"]
    D --> G["errors OR on(job) baseline"]
    F --> G
    G --> H["Chia cho total khi total > 0"]
    C --> H
    H --> I["Tỷ lệ lỗi theo job"]
    C --> J["Kiểm tra no-traffic và sample presence"]
    J --> K["Dashboard/alert trạng thái riêng"]
~~~

Mỗi nhánh từ counter sang `rate()`, `sum by(job)` và phép chia đều tạo **instant vector** tại mốc T. Vì vậy, trong query có thể dùng vector matching `on(job)` hoặc matching mặc định sau khi hai phía đã `sum by(job)`.

Không coi `sum by(job)(...)` là scalar chỉ vì chỉ có một job; nó vẫn là instant vector, và bộ nhãn quyết định phép chia hoặc `or` có giữ được phần tử hay không.

## 4. Fallback tử số an toàn: dùng 0 * mẫu số và or on(job)

### 4.1. Ý tưởng: chỉ tạo 0 cho job có bằng chứng về request metric

Gọi:

~~~text
E = sum by(job)(rate(http_requests_total{code=~"5.."}[5m]))
T = sum by(job)(rate(http_requests_total[5m]))
~~~

`E` và `T` chỉ là **ký hiệu giải thích**, không phải biến cục bộ có thể viết trực tiếp trong PromQL thông thường.

Muốn tạo một **tử số mặc định bằng 0** cho mỗi `job` mà `T` có phần tử:

~~~promql
0 * sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Nếu `T` hiện diện với `{job="checkout-api"} 100`, output là `{job="checkout-api"} 0`. Nếu `T` absent vì toàn bộ metrics mất, phép nhân trên cũng **không tạo series mới**. Như vậy, số 0 được neo vào **job có dữ liệu từ counter tổng**, không tạo một số 0 trôi nổi không nhãn.

Dùng toán tử **set union**:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
  )
)
or on (job)
(
  0 * sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
~~~

Với `or on(job)`:

1. Job có tử số `E`: **giữ giá trị `E`**, dù E=0 hay E>0.
2. Job chưa có tử số nhưng có `T`: lấy **giá trị 0** từ vế fallback.
3. Job không có `T` cũng không có `E`: không tạo phần tử nào.

### 4.2. Vì sao dùng on(job)?

Hai nhánh đã `sum by(job)`, nên output có nhãn `job`. `or on(job)` nói rõ “mỗi job là một đối tượng cần bổ sung giá trị 0 khi thiếu tử số”.

Nếu đang tổng hợp theo `service,cluster`, phải giữ **cùng các nhãn đó** ở hai phía và match bằng:

~~~promql
or on (service, cluster)
~~~

Đừng sử dụng `on()` không có nhãn một cách tùy tiện: nó làm mọi phần tử có khóa match rỗng, gây các trường hợp nhiều job được coi là cùng đối tượng; cũng đừng bỏ mất nhãn `cluster` trên một nhánh rồi ghép với nhiều cluster ở nhánh còn lại.

### 4.3. Truy vấn hoàn chỉnh khi tổng request > 0

~~~promql
(
  (
    sum by (job) (
      rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
    )
    or on (job)
    (
      0 * sum by (job) (
        rate(http_requests_total{job="checkout-api"}[5m])
      )
    )
  )
  /
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
and on (job)
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  ) > 0
)
~~~

**Kết quả của biểu thức này:**

- Có request, có lỗi: trả tỷ lệ lỗi.
- Có request, tử số chưa xuất hiện: trả **0** nếu metric contract cho phép xem absence này là 0 lỗi.
- Có counter tổng nhưng không tăng: **không trả một tỷ lệ** vì bộ lọc `T > 0` loại job.
- Không có counter tổng: **không tạo 0**; output vắng mặt, cần cảnh báo thiếu metrics.
- Lỗi instrumentation/khác phạm vi: công thức không tự sửa được; có thể trả số vô lý nếu E>T.

Bộ lọc `and on(job) (T>0)` hoạt động theo **sự hiện diện** của những phần tử vượt điều kiện ở vế phải. Nó giữ giá trị tỷ lệ của vế trái cho job có lưu lượng dương; không nhân thêm 1 hay tạo bool.

Đây là công thức dùng được về mặt ngữ nghĩa cho dashboard khi bạn muốn **chỉ hiển thị error ratio ở những job thực sự có request trong cửa sổ**. Dù vậy, việc lặp lại `rate` nhiều lần có thể tốn tài nguyên: trong production nên cân nhắc recording rules hoặc chia công thức thành các biểu thức trung gian dùng lại.

### 4.4. Bảng tính tay của phép fallback

Giả sử tại T có:

| Job | `E` trước fallback | `T` | `0*T` | `E or on(job) 0*T` | Sau chia và lọc `T>0` |
|---|---:|---:|---:|---:|---|
| checkout-api | 3 | 100 | 0 | 3 | **3%** |
| billing-api | *Absent* | 50 | 0 | 0 | **0%** |
| batch-api | 0 | 20 | 0 | 0 | **0%** |
| quiet-api | 0 | 0 | 0 | 0 | *Không có tỷ lệ* |
| new-api | *Absent* | 0 | 0 | 0 | *Không có tỷ lệ* |
| lost-api | *Absent* | *Absent* | *Absent* | *Absent* | *No data* |

Bảng là các vector trung gian **giả định**, không hàm ý `sum by(job)(...)` tự tạo được tất cả nhãn job khi các series nguồn chưa từng tồn tại.

**Quan trọng:** Trường hợp `billing-api` chỉ được gán 0% có điều kiện là **tổng request đáng tin và mọi lỗi thuộc các mã đã được instrument**. Nếu lỗi xảy ra nhưng emitter không ghi counter 5xx, đây là lỗi hệ thống đo và fallback sẽ che mất lỗi đó.

## 5. Vì sao các “mẹo chống chia 0” thường sai?

### 5.1. or vector(0) không tự hoạt động theo từng job

Biểu thức dễ gặp:

~~~promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
or vector(0)
~~~

`vector(0)` tạo một instant vector **một phần tử không có nhãn**, không tạo một phần tử 0 cho **mỗi job**. Nếu vế trái đang có `job="checkout-api"`, phép `or` mặc định xem phần tử không nhãn là một series khác; kết quả có thể có **thêm một series vô danh**.

Một cách khác:

~~~promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
or on (job) vector(0)
~~~

cũng không bổ sung zero cho **từng job** bị thiếu. `vector(0)` không có nhãn `job` để lấy tên job, nên không thể biến nó thành bộ nhãn `{job="billing-api"}`.

Hãy tạo baseline `0*T` từ **tập job có counter tổng**, không từ một scalar/vector 0 toàn cục.

### 5.2. clamp_min không phải detector no traffic

Ví dụ:

~~~promql
E / clamp_min(T, 1)
~~~

`clamp_min(v, 1)` (với các float samples) thay mọi giá trị nhỏ hơn 1 bằng 1. Nhưng T đang tính bằng **request/giây**, nên ngưỡng 1 ở đây có nghĩa *1 request/giây*, không phải “một request”. Với dịch vụ 0.2 req/s và 0.02 lỗi/s, tỷ lệ đúng là **10%**, nhưng công thức trên cho **2%**: nó làm lệch giá trị trên cả các dịch vụ **có lưu lượng thấp nhưng hợp lệ**.

Giả sử mẫu số thực sự 0, việc thay 0 bằng 1 sẽ tạo số 0% nếu tử số 0; đó là **quy ước hiển thị do người viết tự chọn**, không phải tỷ lệ lỗi được đo. Nếu mẫu số absent, `clamp_min` cũng **không tự tạo series mới**.

Không dùng một `epsilon` rất nhỏ để gọi mọi số chia là “đã xử lý đúng”. Một epsilon tùy ý có thể thay đổi tỷ lệ, đặc biệt khi rate thấp hoặc khi mẫu số bị lỗi.

### 5.3. bool không tự sinh phần tử thiếu

~~~promql
T > bool 0
~~~

Với `T` là nhánh tổng đã tính, `> bool 0` trả 1 cho job có lưu lượng dương và 0 cho job có phần tử lưu lượng bằng 0. **Nó không sinh phần tử cho job absent**.

Nếu dùng kết quả 0/1 từ `bool` trực tiếp làm **alert rule**, có thể tạo alert ngay cả với value 0 vì Prometheus alerting sử dụng **sự hiện diện của phần tử vector**, không phải chỉ value khác 0. Trong alert, thường dùng bộ lọc `T > 0` và `and`/`unless` theo ý nghĩa.

### 5.4. Cẩn trọng với thêm 1 vào mẫu số

~~~promql
E / (T + 1)
~~~

Công thức này **không phải error ratio**. Nó trộn một hằng số có đơn vị không rõ vào tốc độ req/s, làm giảm tỷ lệ của mọi job, đặc biệt với lưu lượng nhỏ. Dù số học tránh được chia 0, metric không còn đúng định nghĩa.

Nếu muốn thống kê Bayesian/smoothing, hãy ghi rõ công thức, đơn vị và mục đích, dùng **số lượng request quan sát trong cửa sổ** và mô hình thống kê thích hợp; không gắn nhãn một tỷ lệ đã làm mượt là SLI gốc.

## 6. Phân biệt tỷ lệ lỗi và trạng thái lưu lượng trên dashboard

Một dashboard đáng tin nên có **ít nhất hai tín hiệu song hành**:

1. **Error ratio khi mẫu số > 0.**
2. **Lưu lượng và mức đầy đủ telemetry**, để biết vì sao tỷ lệ rỗng.

Truy vấn lưu lượng theo job:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Truy vấn chọn job **có counter tổng nhưng không tăng**:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
) == 0
~~~

Kết quả của `==0` là một instant vector chứa các job có **giá trị 0**, không gồm job absent. Khi không thấy job trong cả truy vấn lưu lượng, hãy điều tra scrape/presence thay vì coi là “idle”.

Truy vấn kiểm tra metric request có sample trong 10 phút:

~~~promql
present_over_time(http_requests_total{job="checkout-api"}[10m])
~~~

`present_over_time` trả 1 cho **từng series hiện diện** trong cửa sổ, bất kể counter có tăng hay không. Nó không có phần tử cho series hoàn toàn vắng mặt. Muốn kiểm tra **toàn bộ job** không có request metric trong 10 phút:

~~~promql
absent_over_time(http_requests_total{job="checkout-api"}[10m])
~~~

Đây là **absence của metric**, không phải bằng chứng rằng dịch vụ không có request. Nếu exporter tắt hoặc bị loại khỏi discovery, cũng có thể xảy ra.

Kiểm tra đường scrape:

~~~promql
up{job="checkout-api"}
~~~

- `up=1`: Prometheus scrape thành công, **không đảm bảo** metric `http_requests_total` còn có mặt hoặc instrumentation đúng.
- `up=0`: scrape thất bại của target đã được biết đến.
- Không có `up`: target biến khỏi discovery, selector sai hoặc series stale; không suy ra “up=0”.

Đưa các tín hiệu trên cạnh panel error ratio để biểu diễn đủ các trạng thái **Active / Idle / Missing telemetry**.

## 7. Nếu yêu cầu dashboard hiển thị 0% cho dịch vụ idle

Có hệ thống muốn panel tỷ lệ lỗi luôn vẽ đường 0% khi dịch vụ đang **idle nhưng metric tổng vẫn được quan sát**. Đây là **quy ước hiển thị**, không phải giá trị toán học của 0/0. Quy ước này có thể chấp nhận được trong một dashboard nếu panel khác hiển thị rõ **No traffic** và còn hệ thống cảnh báo thiếu telemetry riêng.

Để tránh lặp công thức quá dài, giả sử đã có hai recording metrics:

~~~text
job:http_requests:rate5m{job="checkout-api"} 0
job:http_errors:rate5m{job="checkout-api"} 0
~~~

Tức `job:http_requests:rate5m` là tốc độ toàn bộ request theo job và `job:http_errors:rate5m` là tốc độ 5xx theo job. Cách tạo hai recording rules này nằm ở phần sau.

### 7.1. Chỉ trả tỷ lệ khi dịch vụ có lưu lượng

~~~promql
(
  (
    (
      job:http_errors:rate5m
      or on (job)
      (0 * job:http_requests:rate5m)
    )
    /
    job:http_requests:rate5m
  )
)
and on (job)
(job:http_requests:rate5m > 0)
~~~

Một job có total_rate = 0 hoặc absent không có tỷ lệ lỗi đầu ra. Đây là phiên bản **bảo toàn ngữ nghĩa toán học**, phù hợp mặc định cho SLI.

### 7.2. Trả 0 cho idle có đo được, nhưng không trả 0 cho mất telemetry

Nếu mục tiêu **chỉ để vẽ biểu đồ 0%** khi counter tổng tồn tại và không tăng:

~~~promql
(
  (
    (
      job:http_errors:rate5m
      or on (job)
      (0 * job:http_requests:rate5m)
    )
    /
    job:http_requests:rate5m
  )
  and on (job)
  (job:http_requests:rate5m > 0)
)
or on (job)
(
  0 * (job:http_requests:rate5m == 0)
)
~~~

Đọc từng lớp:

1. Khi total_rate > 0, vế trái cho error ratio, có fallback tử số.
2. Khi total_rate = 0, phép `== 0` chọn phần tử zero thật; `0 *` tạo zero **với nhãn job của counter tổng**, vế `or on(job)` đưa nó vào dashboard.
3. Khi total_rate **absent**, cả hai vế đều absent, nên query không tạo job giả.
4. Nếu numerator có lỗi dương trong khi total_rate=0 do metrics không nhất quán, vế idle vẫn có thể vẽ 0; vì thế cần truy vấn **data-quality anomaly** riêng, không coi công thức trên là bằng chứng dữ liệu đúng.

Quy ước biểu đồ này cần được ghi chú: **“0% trong trạng thái idle là giá trị hiển thị, không phải phép chia được đo.”** Dùng panel lưu lượng cạnh nó và không dùng giá trị 0% này làm căn cứ duy nhất để khẳng định SLO khỏe.

### 7.3. Ba trạng thái nên truyền cho người vận hành

| Trạng thái dashboard | Điều kiện có thể kiểm tra | Hiển thị phù hợp |
|---|---|---|
| **Active** | Counter tổng có dữ liệu và rate > 0 | Error ratio cùng request/s |
| **Idle** | Counter tổng có dữ liệu và rate = 0 | Nhãn “No traffic”; tùy chọn biểu đồ tỷ lệ 0 theo quy ước |
| **Missing telemetry** | Counter tổng absent hoặc `up` không có/đang lỗi | “No data” hoặc cảnh báo; **không** tự fill 0 |

Một dịch vụ không có traffic **có thể hoàn toàn bình thường** (batch endpoint ngoài giờ, hệ thống dự phòng). Ngược lại, nếu dịch vụ expected 100 req/s mà đột ngột xuống 0, đó có thể là outage/routing failure. Vì vậy trạng thái Idle cần được đánh giá so với **kỳ vọng lưu lượng**, chứ không chỉ error ratio.

## 8. Lưu lượng nhỏ: tỷ lệ cao chưa chắc là sự cố diện rộng

Khi cửa sổ có ít request, tỷ lệ lỗi biến động mạnh.

| Request trong cửa sổ | Lỗi | Error ratio | Ý nghĩa thực tế |
|---:|---:|---:|---|
| 1 | 1 | 100% | Một request lỗi; chưa đủ mẫu để kết luận trạng thái toàn service |
| 2 | 1 | 50% | Một lỗi trên hai request |
| 20 | 1 | 5% | Phụ thuộc tác động user và SLO |
| 500 | 5 | 1% | Tỷ lệ ít dao động hơn so với vài request |
| 10.000 | 100 | 1% | Có quy mô mẫu lớn hơn, cần xem SLO/impact |
| 0 | 0 | *Không xác định* | Không nên gọi là 0% lỗi toán học |

### 8.1. Ngưỡng lưu lượng tối thiểu

Đối với alert tỷ lệ lỗi của một API thông thường, có thể yêu cầu **ít nhất 100 request trong 10 phút** trước khi dùng tỷ lệ làm tín hiệu page. Đây chỉ là **ngưỡng minh họa**, không có một con số đúng cho mọi dịch vụ.

Cách đếm số request tăng trong 10 phút:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api"}[10m])
)
~~~

Với counter, `increase()` xử lý reset và ngoại suy ở biên cửa sổ, có thể trả số thập phân dù số event thực là số nguyên. Dùng nó như **ước lượng** lưu lượng trong cửa sổ, không phải số transaction chính xác tuyệt đối từ hệ thống kế toán.

Bộ lọc lưu lượng:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api"}[10m])
) >= 100
~~~

Không dùng `count_over_time(http_requests_total[10m]) >= 100` để đặt ngưỡng **100 request**: `count_over_time` đếm **số lần scrape sample**, không phải số request.

### 8.2. Tỷ lệ lỗi với cửa sổ và ngưỡng đếm đồng nhất

~~~promql
(
  (
    (
      sum by (job) (
        rate(http_requests_total{job="checkout-api",code=~"5.."}[10m])
      )
      or on (job)
      (
        0 * sum by (job) (
          rate(http_requests_total{job="checkout-api"}[10m])
        )
      )
    )
    /
    sum by (job) (
      rate(http_requests_total{job="checkout-api"}[10m])
    )
  ) > 0.05
)
and on (job)
(
  sum by (job) (
    increase(http_requests_total{job="checkout-api"}[10m])
  ) >= 100
)
~~~

Query này **chọn những job có tỷ lệ 5xx trên 5% và ít nhất khoảng 100 request trong 10 phút**. Nếu không có đủ traffic, phần tử bị lọc; alert có thể không firing dù một người dùng bị ảnh hưởng. Việc suppress alert cần phù hợp mức độ quan trọng của API: một payment API rất ít request nhưng mỗi request đều quan trọng có thể cần alert theo **số lỗi tuyệt đối**, business failure, blackbox probe hoặc nhu cầu thủ công.

### 8.3. Đừng trộn tỷ lệ job và mức lưu lượng instance

Nếu tỷ lệ tính theo `job` nhưng điều kiện lưu lượng lại `increase(...[10m]) >= 100` theo từng `instance` mà không aggregate/match nhãn, phép `and` có thể không khớp. Cần tổng hợp cả hai về **cùng tập nhãn**:

~~~promql
sum by (job) (increase(http_requests_total[10m]))
~~~

Nếu cần theo `job,route`, tất cả tử, mẫu và điều kiện volume phải giữ `job,route` để không đánh tráo đối tượng.

### 8.4. Tỷ lệ của tổng khác trung bình tỷ lệ từng replica

Giả sử:

| Replica | Request | Lỗi | Tỷ lệ riêng |
|---|---:|---:|---:|
| a | 1 | 1 | 100% |
| b | 999 | 9 | ~0,90% |

Tỷ lệ toàn service đúng theo số request:

\[
\frac{1+9}{1+999}=\frac{10}{1000}=1\%.
\]

Nhưng trung bình hai tỷ lệ từng instance:

\[
\frac{100\%+0.9009\%}{2}\approx50.45\%
\]

là **sai** cho toàn service, vì hai replica có khối lượng request chênh nhau rất lớn. Hãy cộng error count/rate, cộng request count/rate rồi **chia hai tổng**, thay vì `avg by(job)(errors_per_instance / total_per_instance)`.

### 8.5. Có thể bổ sung điều kiện số lỗi tuyệt đối

Với API quan trọng nhưng có lưu lượng thấp, một rule riêng:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api",code=~"5.."}[10m])
) >= 5
~~~

giúp phát hiện một **số lượng lỗi đáng kể** mà không phụ thuộc tỷ lệ. Ngưỡng “5 lỗi” chỉ là ví dụ, vẫn có thể không phù hợp với transaction cực kỳ quan trọng. Các alerts theo **tác động người dùng, SLO và ngân sách lỗi** mới là tiêu chí quyết định.

## 9. Thiết kế hệ thống cảnh báo theo nhiều tầng

Một truy vấn error ratio tốt không thể tự phát hiện mọi dạng outage. Khi request không tới service, ứng dụng có thể có **0 request và 0 error**, trong khi người dùng đang gặp lỗi ở tầng ingress, DNS, network hoặc load balancer.

Nên phân biệt:

1. **Lỗi request đã được quan sát:** 5xx / tổng request, khi có lưu lượng.
2. **Lỗi scrape/thu thập:** `up==0`, missing metrics, missing target inventory.
3. **Không có request bất thường:** lưu lượng thấp hơn kỳ vọng ở thời gian đáng lẽ hoạt động.
4. **Độ sẵn sàng nhìn từ bên ngoài:** `probe_success` của Blackbox Exporter, tỷ lệ 5xx ở ingress hoặc SLI phía client.
5. **Lỗi nghiệp vụ** có thể bị che bởi HTTP 200: cần metrics success/failure theo domain.

Việc thiết kế alerts theo những tầng này phù hợp với mục tiêu quan sát **triệu chứng người dùng thực sự trải nghiệm**, thay vì chỉ alert trên trạng thái nội bộ mà không có tác động người dùng.

### 9.1. Alert lỗi scrape và telemetry vắng mặt

Target vẫn được discovery nhưng scrape lỗi:

~~~promql
up{job="checkout-api"} == 0
~~~

Toàn bộ job không còn **request counter** trong 10 phút:

~~~promql
absent_over_time(http_requests_total{job="checkout-api"}[10m])
~~~

Cả job mất target hoàn toàn:

~~~promql
absent(up{job="checkout-api"})
~~~

Cần lưu ý `absent(up{job="checkout-api"})` chỉ phát hiện **không có bất kỳ phần tử** nào khớp job. Nếu một trong ba replica biến mất nhưng hai replica còn lại có `up`, truy vấn không phát hiện được replica cụ thể. Muốn kiểm tra fleet phải có **expected target count/inventory** từ nguồn độc lập.

### 9.2. Alert “không có lưu lượng” chỉ khi có traffic kỳ vọng

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
) == 0
~~~

Query trên chỉ có nghĩa counter tổng được quan sát nhưng không tăng trong cửa sổ; **không nhất thiết là lỗi**. Chỉ nên biến thành alert nghiêm trọng khi có ngữ cảnh, chẳng hạn một service luôn nhận request trong giờ làm việc, một batch phải nhận job mỗi 10 phút, hoặc một probe bên ngoài cũng thất bại.

Nếu có metric inventory **do bạn định nghĩa và duy trì**:

~~~text
service_traffic_expected{job="checkout-api"} 1
~~~

thì có thể ghép điều kiện với nguồn mong đợi:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  ) == 0
)
and on (job)
(
  service_traffic_expected{job="checkout-api"} == 1
)
~~~

`service_traffic_expected` chỉ là **metric ví dụ phải có từ hệ thống vận hành thực**; Prometheus không tự sinh metric này. Nó khác với việc suy expected traffic từ chính counter đang bị mất dữ liệu.

### 9.3. Khi nào tỷ lệ lỗi bằng 0 vẫn không phải “khỏe”?

- Ứng dụng đã dừng nhận traffic do ingress routing sai.
- Chỉ một replica không có request, còn replica khác bình thường.
- Metrics 5xx bị relabeling loại bỏ nhưng counter tổng vẫn có.
- User timeout ở client không được ghi vào server response counter.
- Một batch queue không có job mới dù theo lịch đáng lẽ phải có.
- SLO phụ thuộc dữ liệu ngoài nhưng exporter/controller bị cache stale.

Vì vậy **0% chỉ là tỷ lệ trong những request đã được metric ghi lại**, không phải tuyên bố toàn dịch vụ luôn sẵn sàng.

## 10. Recording rules để tách tử số, mẫu số và tỷ lệ

Các biểu thức ở phần 4 và 8 lặp lại `rate(http_requests_total[...])` nhiều lần. Trong một Prometheus production, có thể tính trước các đại lượng cốt lõi bằng recording rules, rồi xây dashboard và alerts từ những chuỗi đã chuẩn hóa.

### 10.1. Ví dụ bộ recording rules

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{job="checkout-api"}[5m]
            )
          )

      - record: job:http_errors:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[5m]
            )
          )

      - record: job:http_errors:ratio5m
        expr: |
          (
            (
              job:http_errors:rate5m
              or on (job)
              (0 * job:http_requests:rate5m)
            )
            /
            job:http_requests:rate5m
          )
          and on (job)
          (job:http_requests:rate5m > 0)
~~~

Kết quả:

- `job:http_requests:rate5m`: toàn bộ request/giây theo job; có thể **bằng 0** hoặc **absent**.
- `job:http_errors:rate5m`: HTTP 5xx/giây theo job; có thể **absent** khi không có error series.
- `job:http_errors:ratio5m`: tỷ lệ lỗi cho job **có total_rate dương**, dùng fallback 0 cho tử số absent nhưng không phát sinh kết quả ở job zero-traffic.

Các tên có dấu hai chấm là **recording metric do bạn tự đặt**, không phải những metric Prometheus tự tạo. Quy ước `level:metric:operations` trong ví dụ giúp phân biệt metrics gốc với series đã tổng hợp.

Recording rules được đánh giá theo **chu kỳ group**; kết quả ghi vào TSDB có timestamp theo vòng rule. Khi dùng query_range/Grafana, cần nhớ đây là những giá trị **đã tính trước**, không giống query trực tiếp raw counters tại mọi mốc T của đồ thị.

### 10.2. Truy vấn panel sau khi có recording rules

Error ratio:

~~~promql
job:http_errors:ratio5m{job="checkout-api"}
~~~

Lưu lượng (req/s):

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

Tốc độ lỗi 5xx, có thể absent khi không có series:

~~~promql
job:http_errors:rate5m{job="checkout-api"}
~~~

Có counter tổng nhưng 0 req/s:

~~~promql
job:http_requests:rate5m{job="checkout-api"} == 0
~~~

Không có sample của **recorded request rate** trong 10 phút:

~~~promql
absent_over_time(job:http_requests:rate5m{job="checkout-api"}[10m])
~~~

Query cuối phát hiện absence của **recording metric**; nguyên nhân có thể là nguồn mất, rule evaluation lỗi, nhóm rules bị tắt hoặc rule name/labels đổi. Không mặc định chỉ do ứng dụng không có lưu lượng.

### 10.3. Không nhân đôi các recording rules khi có nhiều job

Ví dụ ở đây có matcher `job="checkout-api"` để phù hợp một bài thực hành. Với nhiều API có cùng hợp đồng instrumentation, có thể dùng phạm vi selector rộng hơn, nhưng phải kiểm soát:

- Nhiều metrics khác nhau nhưng trùng `job`/`instance`.
- Cùng series bị scrape qua hai nguồn federation/remote-write.
- Nhãn `cluster` hoặc `tenant` bị loại mất khi `sum by(job)` làm gộp nhầm các môi trường.
- Status label không đồng nhất, ví dụ một service dùng `code="500"` còn service khác dùng `status="500"`.
- Sự thay đổi `route`/`method` có thể khiến một alert toàn job che lỗi trên endpoint ít traffic nhưng có tác động lớn.

Nếu truy vấn trải nhiều cluster, nên giữ `cluster,job` trên cả numerator và denominator:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
~~~

Rồi dùng `or on(cluster,job) (0 * total_rate)` với cùng nhãn. Đây là mẫu giản lược chưa có fallback, dùng để minh họa **tập nhãn grouping phải giống nhau**.

## 11. Mẫu alerting rules có bảo vệ low traffic và missing data

### 11.1. Alert tỷ lệ lỗi >5% kèm lưu lượng tối thiểu

Giả sử đã nạp recording rules ở phần 10, và muốn đánh giá trong môi trường có traffic đều:

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (job:http_errors:ratio5m{job="checkout-api"} > 0.05)
          and on (job)
          (
            sum by (job) (
              increase(
                http_requests_total{job="checkout-api"}[10m]
              )
            ) >= 100
          )
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi 5xx của {{ $labels.job }} vượt 5%"
          description: "Kiểm tra error ratio, request volume, ingest và upstream."

      - alert: CheckoutManyErrors
        expr: |
          sum by (job) (
            increase(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[10m]
            )
          ) >= 5
        for: 1m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "{{ $labels.job }} có ít nhất khoảng 5 lỗi 5xx trong 10 phút"

      - alert: CheckoutScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape lỗi tại {{ $labels.instance }}"

      - alert: CheckoutRequestMetricsAbsent
        expr: absent_over_time(http_requests_total{job="checkout-api"}[10m])
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Không có sample http_requests_total của toàn job checkout-api"
~~~

**Các ngưỡng chỉ mang tính ví dụ.** Tỷ lệ 5%, tối thiểu 100 request, 5 lỗi/10 phút và `for` phải được xác định theo mục tiêu SLO, tính chất traffic, chi phí cảnh báo sai và ảnh hưởng thực của lỗi.

Lưu ý về logic alert:

- `> 0.05` **lọc** những job vượt ngưỡng, không chuyển những job khỏe thành phần tử 0.
- `and on(job)` giữ job có **đủ request** theo điều kiện count 10 phút.
- `for: 5m` yêu cầu điều kiện tiếp tục hiện diện đủ lâu qua các vòng rule evaluation, **không** làm cửa sổ tính rate trở thành 10 phút.
- `CheckoutManyErrors` bắt lượng lỗi tuyệt đối, nhưng khi error series chưa tồn tại nó không báo sự kiện nào; điều này đúng cho số lỗi nếu instrumentation đầy đủ.
- `CheckoutScrapeFailed` phản ánh thất bại ở **lớp scrape**, không chứng minh ứng dụng báo lỗi 5xx.
- `CheckoutRequestMetricsAbsent` chỉ bắt absence **của cả job** trong 10 phút, không bắt từng replica mất metric khi replica khác còn.

Không thể dùng một alert ratio duy nhất để vừa bắt 5xx, vừa bắt mất telemetry, vừa bắt service không có lưu lượng.

### 11.2. Dịch vụ không có lưu lượng nhưng vẫn cần đạt SLO

Nếu traffic thực sự không đến, có thể không có **bất kỳ request nào** để tạo 5xx; tỷ lệ lỗi không thể tự phát hiện mất khả năng truy cập.

Đối với service cần phục vụ liên tục, cân nhắc thêm **Blackbox Exporter** hoặc metric ingress/client:

~~~promql
probe_success{job="checkout-blackbox"} == 0
~~~

`probe_success=0` cho biết probe tới endpoint đích thất bại theo module probe đang dùng. Khác với `up=0` của job Blackbox, vốn phản ánh Prometheus **không lấy được kết quả probe** từ exporter. Khi route/ingress chặn mọi request của người dùng, external probe hoặc gateway SLI có thể phát hiện trước metric application request counter.

### 11.3. Ngưỡng min count có thể bỏ qua lỗi nghiêm trọng hiếm gặp

Một số nghiệp vụ (thanh toán, đăng nhập đặc biệt, lệnh điều khiển an toàn) có lưu lượng rất thấp nhưng **một lỗi đã là nghiêm trọng**. Khi đó:

- Alert trên **business failure event** hoặc số lỗi tuyệt đối phù hợp.
- Theo dõi **deadline/success of last scheduled transaction**.
- Dùng synthetic check với quyền truy cập và độ an toàn phù hợp.
- Không chỉ tăng ngưỡng traffic để hết noise; nó có thể làm mất cảnh báo.
- Lưu error ratio trên dashboard như **một tỷ lệ quan sát**, không dùng nó làm quyết định cuối.

## 12. Chất lượng telemetry: điều kiện để zero fallback hợp lệ

Zero fallback chỉ đúng nếu counter tổng và cách đánh dấu lỗi phản ánh cùng một tập request. Những tình huống sau có thể làm nó che mất sự cố.

### 12.1. Nhãn error không tồn tại hoặc đổi tên

Ví dụ service chuyển từ `code="500"` sang `status_code="500"` nhưng query vẫn lọc `code=~"5.."`. Tử số sẽ **absent**, fallback tạo 0 trong khi mẫu số vẫn tăng. Dashboard hiển thị 0% **sai**.

Biện pháp:

- Dùng kiểm thử instrumentation trong CI để xác nhận metric names và labels.
- Kiểm tra raw series của các phiên bản đang rollout.
- Đặt metric contract cho `code`/`status` và diễn giải ngữ nghĩa.
- Khi thay exporter/SDK, chạy query song song và xác minh trước khi bỏ cú pháp cũ.

### 12.2. Một số status bị loại bởi metric_relabel_configs

Nếu Prometheus drop các series `code="500"` trong `metric_relabel_configs` hoặc pipeline upstream, `http_requests_total` có thể vẫn tồn tại với các mã 2xx, 4xx. Khi đó **mẫu số cũng đã bị giảm**, còn tử số mất; bộ số liệu không còn phản ánh tất cả requests.

Đừng dùng fallback để sửa dữ liệu bị bỏ trước ingest. Phải đảm bảo tầng scrape/relabeling giữ những metrics cần thiết cho cả tử lẫn mẫu.

### 12.3. Một instance thiếu metrics

Giả sử hai instance a, b cùng `job="checkout-api"`. Instance a xuất đầy đủ counter HTTP; instance b chỉ xuất process metrics hoặc ngừng xuất request counter. `sum by(job)` từ a vẫn có số và khiến dashboard job trông hợp lệ, nhưng số lượng request thực của b đã biến khỏi mẫu số.

Cần kiểm tra **expected instances** và **per-instance metric presence**. Ví dụ:

~~~promql
up{job="checkout-api"} == 1
~~~

và:

~~~promql
up{job="checkout-api"}
unless on (job, instance)
count by (job, instance) (
  http_requests_total{job="checkout-api"}
)
~~~

Biểu thức thứ hai trả các target được biết qua `up` nhưng không có sample instant của request counter với cùng `job,instance`. Nó không phân biệt replica không có request nhưng counter chưa được khởi tạo với instrumentation bị lỗi; giải pháp bền vững là **khởi tạo zero counter cho các nhóm nhãn có số lượng hữu hạn ngay lúc startup**, nếu client library cho phép và metric contract cần điều đó.

### 12.4. Tổng request có trùng lát cắt

Ví dụ:

~~~text
http_requests_total{code="200"} 100
http_requests_total{code="500"} 5
http_requests_total{code="total"} 105
~~~

Nếu `code="total"` là số tổng đã bao gồm 200 và 500, query `sum(http_requests_total)` sẽ đếm **210**, khiến error ratio 5/210 bị thấp hơn thực tế 5/105.

Không dùng cùng metric/label dimension để vừa biểu diễn các lát cắt không chồng lấp **và** thêm một lát cắt `total` trùng phạm vi. Nếu nhà sản xuất metrics không thể sửa, phải filter tránh tổng lặp và ghi rõ metric contract.

### 12.5. Counter reset, scrape thưa và cửa sổ quá ngắn

`rate(counter[5m])` cần đủ các sample của từng series để ước lượng tốc độ. Nếu scrape mỗi 1 phút nhưng target vừa mới start hoặc nhiều scrape bị mất, một series có thể chỉ có một sample trong cửa sổ rồi `rate()` **không có kết quả**.

Công cụ kiểm tra:

~~~promql
count_over_time(http_requests_total{job="checkout-api"}[5m])
~~~

Đây là số sample **mỗi series**, không phải số request. Nếu nhiều series có ít hơn hai sample, kéo dài range tương ứng với traffic/SLO hoặc sửa nguyên nhân scrape mất.

Không tính `rate()` của một raw counter đã `sum()` qua nhiều replica; reset riêng từng replica có thể bị che và tạo tỷ lệ lỗi sai.

## 13. Thực hành debug một tỷ lệ lỗi trả NaN hoặc rỗng

Giả sử panel Grafana cho `checkout-api` không hiện tỷ lệ lỗi. Đừng lập tức thêm `or vector(0)`. Hãy lần theo từng biểu thức con tại **cùng một thời điểm T**.

### 13.1. Bước A — Xác nhận Prometheus đang scrape các targets

~~~promql
up{job="checkout-api"}
~~~

- Nếu có phần tử `up=0`: kiểm tra target error, timeout, TLS, payload và metric limits.
- Nếu không có bất kỳ phần tử `up` nào: kiểm tra service discovery, target relabeling, Prometheus server và thời điểm query.
- Nếu `up=1`: chỉ kết luận **scrape thành công**, chưa kết luận application counter có đúng hoặc đủ.

### 13.2. Bước B — Xem raw counter và nhãn code

~~~promql
http_requests_total{job="checkout-api"}
~~~

Kiểm tra:

- Có những nhãn nào: `code`, `status`, `status_code`, `route`, `instance`?
- Có series 5xx khi có sự kiện lỗi thật không?
- Có series `code="total"` trùng với lát cắt status không?
- Có nhiều cluster/tenant cùng nhãn `job` bị gộp không?
- Counter tăng đơn điệu trừ khi reset, hay một exporter đã xuất gauge dưới tên `_total`?

Để xem các mã status đã quan sát được trong tốc độ:

~~~promql
sum by (job, code) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Nếu output chỉ có `code="200"` và `"404"`, không nên vội kết luận “không có 5xx”; xem hợp đồng instrumentation, route trả lỗi, gateway và thống kê lỗi độc lập.

### 13.3. Bước C — Kiểm tra độ đầy đủ sample trước khi tính rate

~~~promql
count_over_time(http_requests_total{job="checkout-api"}[5m])
~~~

`count_over_time` đếm **sample mỗi series trong cửa sổ**, không đếm HTTP request. `rate()` thường cần ít nhất hai sample trong range. Một series mới sinh sau request đầu tiên có thể chưa đủ điểm; một job scrape mỗi phút với range `[1m]` cũng dễ thiếu điểm sau quy tắc biên cửa sổ của Prometheus 3.x.

Để kiểm tra counter reset:

~~~promql
resets(http_requests_total{job="checkout-api"}[30m])
~~~

Đừng xử lý reset bằng cách dùng raw `sum(http_requests_total)` rồi lấy `rate()` trên tổng.

### 13.4. Bước D — Xem tử số và mẫu số cùng nhãn

Tử số:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
~~~

Mẫu số:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Ghi ra bảng:

| `job` | Error rate | Total rate | Có match `job`? |
|---|---:|---:|---|
| checkout-api | *Absent* | 20 | Chưa; cần xem fallback |
| checkout-api | 0 | 20 | Có; ratio=0 |
| checkout-api | 1 | 0 | Có, nhưng dữ liệu không nhất quán |
| checkout-api | 0 | 0 | Có, nhưng ratio không xác định |
| checkout-api | *Absent* | *Absent* | Không có dữ liệu để chia |

Nếu cả hai vế có series nhưng khác bộ nhãn do một vế giữ `instance`/`code`, phép chia vector có thể rỗng vì không match. Dùng cùng `sum by(job)` hoặc `sum by(cluster,job)`, không thêm `group_left` bừa bãi.

### 13.5. Bước E — Kiểm tra baseline và kết quả trước bộ lọc

Baseline:

~~~promql
0 * sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Tử số sau fallback:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
or on (job)
(
  0 * sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
~~~

Nếu baseline có phần tử nhưng numerator không có, xét xem absence có hợp lệ theo metric contract. Nếu baseline cũng rỗng, không thể dùng nó để “cứu” tỷ lệ: cần sửa vấn đề tổng request mất hoặc thiếu sample.

### 13.6. Bước F — Tìm mẫu số 0 và tỷ lệ vô lý

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
) == 0
~~~

Đây là trường hợp có **sample của total rate nhưng total không tăng**.

Để kiểm tra tính nhất quán \(E\le T\) sau fallback:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
  )
  or on (job)
  (
    0 * sum by (job) (
      rate(http_requests_total{job="checkout-api"}[5m])
    )
  )
)
>
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Query trên chọn job có error_rate > total_rate tại T. Nó có thể chỉ ra lỗi phạm vi/counter hoặc hiện tượng ngoại suy/reset và label mismatch; cần điều tra chứ không âm thầm `clamp_max(ratio, 1)` để che bất thường.

### 13.7. Bước G — Tái hiện kết quả tại mốc T qua HTTP API

Ví dụ Prometheus có endpoint local `127.0.0.1:9090`:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total{job="checkout-api"}[5m]))' \
  --data-urlencode 'time=2026-12-06T02:00:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

Khoảng thời gian ở đây minh họa. Muốn so numerator và denominator, dùng **cùng T** ở tham số `time`; nếu mở hai Grafana panels vài phút lệch nhau, giá trị khác nhau có thể do cửa sổ trượt chứ không phải do lỗi logic.

Trong JSON response kiểm tra `data.result` (nhãn và values), `warnings`/`infos` nếu có. Một query API trả `status=success` nhưng `result=[]` **không có nghĩa error ratio bằng 0**.

## 14. Các biến thể theo chiều phân tích và loại metric

### 14.1. Tỷ lệ lỗi theo route

Nếu mỗi request có nhãn `route` đã chuẩn hóa (ví dụ `/orders/{id}` thay vì ID thật), cần giữ `job,route`:

~~~promql
(
  (
    sum by (job, route) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    or on (job, route)
    (
      0 * sum by (job, route) (
        rate(http_requests_total[5m])
      )
    )
  )
  /
  sum by (job, route) (
    rate(http_requests_total[5m])
  )
)
and on (job, route)
(
  sum by (job, route) (
    rate(http_requests_total[5m])
  ) > 0
)
~~~

Nhóm `route` cho phép phát hiện một endpoint hỏng dù tổng job có traffic lớn và tỷ lệ lỗi toàn service nhỏ. Nhưng nhãn route **không được chứa path có user ID hoặc order ID**; phải dùng tên route pattern đã giới hạn cardinality.

### 14.2. Tỷ lệ lỗi theo cluster hoặc tenant

Nếu hệ thống nhiều cluster, đừng group chỉ theo `job` khi hai nơi có cùng tên job:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{code=~"5.."}[5m])
)
~~~

và

~~~promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
~~~

Sau đó fallback với `or on(cluster,job) (0 * total_rate)`, chia và lọc lưu lượng theo **cùng bộ nhãn**. Nếu `cluster` chỉ xuất hiện trên một trong hai nguồn, phải chuẩn hóa nhãn hoặc enrich qua info metric **trước khi gộp theo cluster**, tránh ghép nhầm giữa các hệ thống.

### 14.3. Metric errors_total và requests_total riêng

Một số ứng dụng xuất:

~~~text
app_request_errors_total{job="checkout-api"} 100
app_requests_total{job="checkout-api"} 10000
~~~

Vẫn có thể tính tỷ lệ từ hai counters riêng nếu:

- Errors là **tập con** của requests.
- Hai metrics có cùng định nghĩa về request, xử lý retries và cửa sổ.
- Cả hai có labels khớp ở mức aggregation.
- Không có request bị bỏ khỏi một bên do sampling hoặc collector failures.
- Dữ liệu lỗi absent chỉ được xem là 0 theo **hợp đồng khởi tạo và thu thập** đã xác minh.

Công thức tương tự:

~~~promql
(
  sum by (job) (rate(app_request_errors_total[5m]))
  or on (job)
  (
    0 * sum by (job) (rate(app_requests_total[5m]))
  )
)
/
sum by (job) (rate(app_requests_total[5m]))
~~~

Đây là **khung tử/mẫu**, vẫn cần lọc `total_rate > 0` nếu muốn tỷ lệ chỉ có khi đang có request.

### 14.4. Counter dạng classic histogram count

Nếu latency instrument bằng **classic histogram** có nhãn `code` và mỗi HTTP request đóng góp đúng một observation, series `http_request_duration_seconds_count` là counter của số quan sát. Có thể tính error ratio từ `_count`:

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_count{code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Cần áp dụng cùng fallback và điều kiện total > 0. Chỉ dùng nếu **tất cả request trong phạm vi SLI đều được observe**; histogram chỉ đo một subset các request sẽ khiến tỷ lệ sai.

Với **native histogram**, counter count nằm trong sample histogram. Có thể dùng `histogram_count(rate(http_request_duration_seconds[5m]))` để lấy số observations/giây trước khi tổng hợp/chia, nếu label `code` phân chia các histogram và kiểu sample được backend hỗ trợ.

### 14.5. Không dùng metric trung bình hoặc summary quantile làm mẫu số

Một metric `request_latency_seconds` dạng gauge hoặc p95 của summary không phải request count. Không chia `errors_total` cho `request_latency_seconds_sum`, trừ khi metric contract có định nghĩa hoàn toàn khác và phép chia được chứng minh đúng đơn vị.

Luôn kiểm tra **đơn vị của tử và mẫu**. Đối với error ratio, cả hai phía phải có cùng đơn vị **request/s** hoặc **request tăng trong cùng cửa sổ**, nên kết quả mới không có đơn vị.

## 15. Kiểm thử bằng dữ liệu giả định trước khi triển khai

Một công thức có thể “đúng trên dashboard lúc có traffic” nhưng sai khi không có 5xx series, khi counter mới khởi tạo, khi có reset hoặc khi một job mất hẳn. Cần kiểm thử **từng trạng thái đầu vào**.

### 15.1. Bảng các ca kiểm thử bắt buộc

| ID | Data trong cửa sổ | Kết quả của ratio có lọc total > 0 | Ý nghĩa |
|---|---|---|---|
| T1 | Total=200 req, errors=10 | **5%** | Tỷ lệ thông thường |
| T2 | Total=200 req, errors series có mặt nhưng không tăng | **0%** | Không có lỗi được đo |
| T3 | Total=200 req, error series chưa có | **0% có điều kiện** | Fallback dựa trên total; cần metric contract |
| T4 | Total counter có mặt và không tăng; errors=0 | **Absent** | Không có lưu lượng, tỷ lệ không xác định |
| T5 | Total counter có mặt và không tăng; errors absent | **Absent** | Không có lưu lượng, tỷ lệ không xác định |
| T6 | Total counter absent; errors absent | **Absent** | Thiếu telemetry, không tự tạo 0% |
| T7 | Total có mặt nhưng chỉ một sample trong range | **Absent** | Chưa đủ điểm để `rate()` tính |
| T8 | Total=100, errors=120 | **>100% / bất thường** | Sai phạm vi, reset, metrics trùng hoặc dữ liệu lệch |
| T9 | Total=2, errors=1 | **50%**, nhưng low-traffic alert có thể được suppress | Phân biệt tỷ lệ và độ tin cậy |
| T10 | Hai replica có count/traffic rất khác nhau | **Tổng lỗi / tổng request** | Không trung bình tỷ lệ hai replica |
| T11 | Một replica bị xóa khỏi discovery | Có thể còn tỷ lệ của replica khác | Cần alert inventory; ratio không đủ |
| T12 | Nhãn `code` đổi thành `status_code` | Tử số absent và có thể fallback về 0 sai | Test contract/instrumentation |
| T13 | Counter reset ở một replica | `rate` riêng từng series xử lý reset | Không sum raw trước khi rate |
| T14 | Endpoint 5xx nhưng app counter không đo lỗi tại ingress | Tỷ lệ app có thể 0% | Cần external SLI/probe |

Một kết quả **Absent** ở trường hợp T4/T5/T6/T7 giống nhau về hình thức nhưng **nguyên nhân khác nhau**. Dashboard/alerts cần ngữ cảnh khác để phân biệt.

### 15.2. Unit test với promtool: numerator chưa có series

Prometheus hỗ trợ unit-test PromQL và rules bằng `promtool test rules`. Ví dụ file kiểm thử **chỉ minh họa** dưới đây tạo một counter 200 tăng đều, nhưng **không có series HTTP 5xx**. Error ratio kỳ vọng **0** ở T=10 phút vì total rate dương.

~~~yaml
# Ví dụ nội dung error-ratio.test.yml
rule_files: []
evaluation_interval: 1m

tests:
  - name: total-positive-error-series-absent
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout-api",instance="a:8080",code="200"}'
        values: '100+10x10'

    promql_expr_test:
      - expr: |
          (
            (
              sum by (job) (
                rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
              )
              or on (job)
              (
                0 * sum by (job) (
                  rate(http_requests_total{job="checkout-api"}[5m])
                )
              )
            )
            /
            sum by (job) (
              rate(http_requests_total{job="checkout-api"}[5m])
            )
          )
          and on (job)
          (
            sum by (job) (
              rate(http_requests_total{job="checkout-api"}[5m])
            ) > 0
          )
        eval_time: 10m
        exp_samples:
          - labels: '{job="checkout-api"}'
            value: 0
~~~

Ở đây `100+10x10` có nghĩa sample bắt đầu ở 100, sau đó tăng 10 cho mỗi mốc phút trong 10 bước tiếp theo; mô hình có đủ sample để tính `rate()`. Vì không có 5xx, vế numerator absent; baseline `0 * total_rate` tạo zero có nhãn `job`, phép chia với total_rate dương trả 0.

Lệnh chạy kiểm thử trong **môi trường lab khi được phép**:

~~~bash
promtool test rules error-ratio.test.yml
~~~

Đây là **mẫu test được cung cấp để người học thực hành**, không khẳng định đã chạy trong repo hoặc trên máy đang làm việc. `promtool` cần cùng phiên bản phù hợp với Prometheus mục tiêu. Nếu test file thực tế có `rule_files` thì đường dẫn cần trỏ tới các rules đã tạo.

### 15.3. Kiểm thử idle và no-data

Hai kịch bản bổ sung nên có trong suite:

**Idle có counter tổng:** Dùng input series với nhiều sample cùng giá trị, ví dụ `100x10` ở nhãn `code="200"`. Ở T=10m, `rate(total[5m])=0`. Query ratio có lọc `total > 0` phải trả **vector rỗng**. Nếu dùng công thức hiển thị idle bằng 0 ở phần 7, nó có thể trả 0 nhưng phải được gắn nhãn “Idle”.

**Không có telemetry:** Không cung cấp bất kỳ `http_requests_total` series nào. Cả numerator, denominator và baseline đều absent. Query ratio **không** được trả `{job="checkout-api"} 0`. Một alert `absent_over_time(http_requests_total{job="checkout-api"}[10m])` có thể phát hiện khi đủ thời gian vắng mặt.

Nếu không tách test T4 và T6, một query “lấp No data bằng zero” rất dễ được chấp nhận nhầm.

### 15.4. Kiểm thử counter reset và nhiều instance

Tạo hai input series cùng `job`, khác `instance`. Cho một counter tăng đều, counter còn lại tăng rồi reset về 0. Kỳ vọng tính `rate()` trên từng instance **trước** `sum by(job)`; kết quả không nên có spike giả do cộng raw counters trước khi phát hiện reset.

Với low traffic, tạo 1 error trên 2 request và 10 errors trên 1000 request; bảo đảm biểu thức cho **50%** và **1%** tương ứng, còn alert có ngưỡng min count có thể lọc trường hợp quá ít mẫu.

### 15.5. Kiểm thử metric contract khi nâng SDK hoặc đổi nhãn

Khi rollout instrumentation mới:

1. Chạy query raw để xem status label `code` còn tồn tại không.
2. Phát một request test thành công và một request lỗi trong môi trường staging.
3. Xem cả error counter và total counter tăng đúng 1 request (hoặc theo phạm vi thực).
4. Kiểm tra errors không được đếm hai lần trong các nhãn `status=total` hoặc `result`.
5. Đối chiếu request count ở proxy/ingress với ứng dụng và nguồn log/traces được phép.
6. Thử trường hợp server chưa từng nhận request để biết metric đã được **khởi tạo zero** hay chưa.
7. Chỉ sau đó mới tin rằng **absence của tử số** đủ điều kiện quy về 0 lỗi.

## 16. Dashboard Grafana: hiển thị rõ tỷ lệ, lưu lượng và chất lượng dữ liệu

Một bố cục dashboard đơn giản:

| Panel | PromQL | Ý nghĩa |
|---|---|---|
| Error ratio (chỉ khi active) | `job:http_errors:ratio5m` | Tỷ lệ lỗi, đơn vị Percent (0–1) |
| Total traffic | `job:http_requests:rate5m` | Request/giây |
| Error traffic | `job:http_errors:rate5m` | HTTP 5xx/giây; có thể absent |
| Idle jobs | `job:http_requests:rate5m == 0` | Counter có mặt nhưng không tăng |
| Scrape health | `up{job="checkout-api"}` | 0/1 theo target |
| Thiếu metric tổng | `absent_over_time(http_requests_total{job="checkout-api"}[10m])` | Cả job không có sample trong cửa sổ |
| Low traffic volume | `sum by(job)(increase(http_requests_total{job="checkout-api"}[10m]))` | Số request ước lượng trong 10 phút |
| Per-status traffic | `sum by(job,code)(rate(http_requests_total{job="checkout-api"}[5m]))` | Xác minh numerator/denominator |
| Data-quality anomaly | `sum by(job)(rate(http_requests_total{code=~"5.."}[5m])) > sum by(job)(rate(http_requests_total[5m]))` | Lỗi lớn hơn tổng; cần điều tra |

### 16.1. Chọn đúng đơn vị và giá trị null

Nếu expression trả `0.05`, Grafana nên đặt đơn vị **Percent (0–1)** để hiển thị 5%; nếu đã nhân 100 ở query thì chọn đơn vị phần trăm tương ứng hoặc sử dụng cấu hình khác không nhân thêm lần nữa.

Không tự cấu hình “null as zero” trên mọi panel:

- Với **ratio no-traffic**: có thể quyết định hiển thị 0 theo công thức riêng, nhưng phải ghi rõ quy ước.
- Với **missing telemetry**: null/no-data nên được giữ hoặc biểu diễn bằng trạng thái cảnh báo, **không phủ zero**.
- Với `NaN`/`+Inf`: cần kiểm tra mẫu số, tỷ lệ và labels thay vì chỉ làm đẹp dashboard.

### 16.2. Chú ý step và cửa sổ rate

Grafana gọi Prometheus ở nhiều mốc `T` theo query_range. Nếu scrape mỗi 30 giây mà `rate(...[1m])` chỉ có ít sample sau các scrape lỗi, biểu đồ có thể trống từng đoạn. `[5m]` hoặc `[10m]` thường mượt hơn nhưng làm tăng độ trễ phát hiện lỗi ngắn.

Bên cạnh alert, hãy hiển thị `count_over_time(http_requests_total[5m])` và `up` khi điều tra khoảng trống. Không nhầm số điểm được Grafana vẽ với số lần Prometheus scrape.

### 16.3. Tỷ lệ trên toàn service không thay cho phân tích từng endpoint

Một API route quan trọng có thể lỗi 100% nhưng chỉ nhận 1% traffic; tỷ lệ trên toàn job vẫn có thể dưới 1%. Nếu SLO có phân khúc route, operation hoặc caller class, hãy xây thêm panels **theo nhóm nhãn ổn định** và giữ cùng group labels ở tử/mẫu.

Tránh dùng path chứa ID hoặc email làm nhãn để cứu độ chi tiết, bởi chi phí cardinality có thể khiến hệ thống quan sát không bền vững.

## 17. Bảng xử lý sự cố nhanh

| Triệu chứng | Nguyên nhân phổ biến | Kiểm tra và hướng xử lý |
|---|---|---|
| Dashboard tỷ lệ lỗi rỗng dù có request | Error series chưa xuất hiện, phép chia không có cặp match | Xem numerator và denominator riêng; fallback `or on(job)(0*total)` khi contract cho phép |
| Tỷ lệ lỗi là `NaN` | Tử và mẫu đều có phần tử bằng 0 | Lọc `total_rate > 0`, phân biệt trạng thái Idle |
| Tỷ lệ lỗi là `+Inf` | Mẫu số bằng 0 nhưng tử số dương | Kiểm tra nhãn, phạm vi, counter reset, dữ liệu không nhất quán |
| Vừa deploy xong, error ratio no-data | Counter mới có 0 hoặc 1 sample trong range | Xem `count_over_time`; chờ đủ quan sát hoặc chọn range hợp lý |
| `or vector(0)` tạo một series vô danh | `vector(0)` không mang nhãn `job` | Tạo baseline từ `0 * total_rate` cùng group labels |
| `clamp_min(total,1)` làm tỷ lệ quá thấp | Gắn ngưỡng 1 req/s vào mẫu số | Không dùng để thay ratio; lọc total > 0 và áp volume threshold riêng |
| Số lỗi bằng 0 sau rollout SDK dù logs có 5xx | Status label/metric name đổi, relabeling drop lỗi | So metric contract, raw code labels, pipeline và ingress |
| Job mất hoàn toàn nhưng ratio vẫn vẽ 0% | Panel fill null → 0 hoặc zero vector toàn cục | Giữ no-data, thêm absence alert và expected targets |
| Service có 0 request và 0 lỗi | Dịch vụ idle thật hoặc request không đến được | Tách Idle khỏi Missing; kiểm tra expected traffic và external probe |
| Một route lỗi 100% nhưng job ratio thấp | Tổng job che route ít traffic | Tính `sum by(job,route)` cho cả tử/mẫu, thêm SLO theo route |
| Tỷ lệ >100% | Counter/labels không nhất quán, cùng request đếm khác nhau | Kiểm tra subset assumption, reset, duplicate, nhãn status=total |
| Hai replicas có tỷ lệ 100% và 1%; job ratio gần 50% | Lấy `avg` hai tỷ lệ thay vì tỷ lệ tổng | Cộng errors trước, cộng requests trước, rồi chia |
| Alert chớp tắt khi traffic thấp | Tỷ lệ nhạy với vài request | Dùng `for`, min count, alert số lỗi tuyệt đối phù hợp |
| Dịch vụ mất một replica mà tỷ lệ vẫn bình thường | Replica còn lại tạo data đủ cho ratio | Cảnh báo expected instances/target inventory riêng |
| `absent_over_time(metric[10m])` không phát hiện 1 replica mất | Hàm chỉ xem toàn bộ selector còn sample nào không | Dùng inventory hoặc selector chính xác từng target |
| Scrape `up=1` nhưng không có request metric | Exporter vẫn trả HTTP thành công; metric không được tạo/đã bị lọc | Kiểm tra raw metric, initialization, collector và relabeling |
| Sai tỷ lệ khi query qua nhiều cluster | `sum by(job)` gộp trùng tên job cross-cluster | Giữ nhãn `cluster,job` ở cả hai phía |
| Error ratio thấp bất thường do mẫu số “double count” | Một series `status=total` cùng metric với các status khác | Bỏ tổng trùng khỏi mẫu số và sửa instrumentation |
| Recording-rule ratio khác truy vấn thô | Chu kỳ evaluation, cửa sổ hoặc label sets khác | So cùng timestamp, step và rule group behavior |
| Dữ liệu sau fill luôn báo 0 ngay cả khi backend chết | Query dùng `or vector(0)`/dashboard null-to-zero quá rộng | Sử dụng fallback chỉ trên denominator hiện diện và alert telemetry |
| `count_over_time` được dùng làm request count | Nhầm số sample với số HTTP events | Dùng `increase`/`rate` của counter |
| Alert dùng `> bool 0.05` phát cả các job khỏe | Alert dựa trên phần tử hiện diện, bool trả 0 cũng có phần tử | Dùng filter `> 0.05` thay vì bool cho expr cuối |

## 18. Bài tập thực hành có đáp án

### Bài A — Tính tỷ lệ cơ bản

Trong cửa sổ 5 phút, tổng cộng 2.000 request, 30 request 5xx. Tỷ lệ lỗi?

**Đáp án:** \(30/2000=0.015=1.5\%\). Dùng `sum(rate(errors[5m])) / sum(rate(total[5m]))` hoặc tổng `increase` tương thích.

### Bài B — Tử số absent, mẫu số có lưu lượng

`T={job="checkout-api"} 10` req/s, `E` absent. Dùng `E or on(job) (0*T)` rồi chia T cho kết quả gì?

**Đáp án:** Tạo tử số `{job="checkout-api"} 0` và tỷ lệ **0%**, nếu metric contract chứng minh absent 5xx nghĩa là chưa có lỗi, không phải bị drop metric. Nếu không có guarantee đó, phải kiểm tra instrumentation.

### Bài C — Không có request nhưng counter còn tồn tại

`T=0` req/s, `E=0` req/s. Phép chia thông thường cho gì?

**Đáp án:** `0/0 = NaN`. Với công thức ratio có bộ lọc `T>0`, output **không có tỷ lệ** cho job này. Dashboard có thể hiển thị trạng thái **Idle**.

### Bài D — Toàn bộ metric mất

`T` absent, `E` absent. `0*T` có sinh ra phần tử 0 không?

**Đáp án:** Không. Phép nhân với vector rỗng vẫn là vector rỗng. Fallback **không che absence** của counter tổng; phải giám sát scrape/telemetry riêng.

### Bài E — Vì sao or vector(0) không tạo zero cho mọi job?

Có hai job a và b. Tử số chỉ có a, mẫu số có cả a và b. Query `E or vector(0)` có làm xuất hiện `{job="b"} 0` không?

**Đáp án:** Không. `vector(0)` không có nhãn job, nên không biết phải tạo job b. Cần `E or on(job) (0*T)` với tập nhãn job đến từ T.

### Bài F — clamp_min làm lệch tỷ lệ

`T=0.2` req/s, `E=0.02` req/s. So `E/T` với `E/clamp_min(T,1)`.

**Đáp án:** Ratio đúng là **10%**; clamp_min cho **2%**. Ngưỡng 1 là 1 req/s, không phải một request trong cửa sổ. Không dùng clamp_min tùy tiện để chữa chia 0.

### Bài G — Tổng nhiều replica

Replica a có 1 lỗi/1 request; replica b có 9 lỗi/999 request. Tỷ lệ toàn job?

**Đáp án:** \((1+9)/(1+999)=1\%\). Không lấy trung bình hai tỷ lệ từng instance (~50,45%).

### Bài H — Lưu lượng thấp và điều kiện alert

Cửa sổ 10 phút có 1 request và 1 lỗi. Tỷ lệ lỗi >5% nhưng rule còn yêu cầu ≥100 request trong 10 phút. Alert ratio có được chọn không?

**Đáp án:** Không, vì điều kiện volume không đạt. Nhưng một request lỗi có thể rất quan trọng tùy nghiệp vụ; cần alert số lỗi/transaction/probe riêng nếu cần.

### Bài I — Status label đổi

SDK mới dùng `status_code="500"` thay vì `code="500"`. Mẫu số vẫn có data, tử số lọc `code=~"5.."` absent. Điều gì xảy ra nếu có fallback?

**Đáp án:** Dashboard có thể báo **0% sai**. Cần kiểm tra metric contract và sửa selector, không tin rằng fallback tự phân biệt được thiếu lỗi với instrumentation hỏng.

### Bài J — Rate trước hay sum trước?

Hai counter có một replica reset. Truy vấn nào nên dùng?

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

hay tổng counter trước rồi `rate()` trên subquery tổng?

**Đáp án:** **Rate từng series trước, sau đó sum**; nếu sum raw counter trước, reset một replica có thể bị che.

### Bài K — 0% nhưng dịch vụ không phục vụ request

Một service có `job:http_requests:rate5m = 0` vì không nhận request trong 5 phút; tỉ lệ dashboard dùng quy ước idle-zero cũng hiển thị 0%. Đây có phải bằng chứng service đạt SLO không?

**Đáp án:** Không. Chỉ biết không có request được đo; cần xem expected traffic, external probe/gateway SLI, metrics presence và đường scrape. Không có traffic có thể là bình thường hoặc outage.

### Bài L — Cửa sổ rate quá ngắn

Scrape mỗi 60 giây, query `rate(http_requests_total[1m])` tại những mốc đúng phút trong Prometheus 3.x. Vì sao có thể trống?

**Đáp án:** Range `(T−1m,T]` có thể chứa chỉ một sample vì mẫu ở đúng biên trái bị loại; `rate()` cần ít nhất hai sample. Dùng cửa sổ dài hơn và giám sát missed scrapes.

### Bài M — So sánh lỗi theo route

Route A có 0 lỗi/900 request, route B có 50 lỗi/100 request. Tỷ lệ toàn service và tỷ lệ route B?

**Đáp án:** Toàn service là \(50/1000=5\%\); route B là \(50/100=50\%\). Một alert chỉ theo job có thể che route B. Dùng cùng nhãn `job,route` ở cả tử/mẫu.

### Bài N — Dashboard: Idle và Missing

Một trường hợp có `http_requests_total` với nhiều sample không tăng; trường hợp khác không có `http_requests_total` trong 10 phút, còn `up=1`. Cách phân biệt?

**Đáp án:** Trường hợp đầu là **counter hiện diện nhưng không tăng** (idle được quan sát); trường hợp hai là **metric request vắng mặt dù scrape thành công** — có thể do metric chưa khởi tạo hoặc instrumentation/relabeling. Không tự gộp cả hai vào zero error ratio.

## 19. Checklist production cho tỷ lệ lỗi có xử lý zero traffic

- [ ] Đã xác định rõ error SLI: 5xx, gRPC, business failure, timeout hay lỗi nhìn từ gateway/client.
- [ ] Tử số là **tập con** của cùng tập request trong mẫu số.
- [ ] Metric là counter và `rate()/increase()` được áp dụng trước `sum()` theo từng series.
- [ ] Tử số/mẫu số dùng **cùng cửa sổ**, cùng source/scope và cùng grouping labels.
- [ ] Nhãn `code`/`status`/`status_code` là đúng contract của SDK hiện tại.
- [ ] Không có nhãn `total` trùng với các lát cắt status khiến mẫu số bị đếm đôi.
- [ ] Có xác minh trạng thái **E=0**, **E absent**, **T=0** và **T absent** độc lập.
- [ ] Fallback `or on(keys) (0 * total_rate)` chỉ được dùng khi total counter đáng tin.
- [ ] Không dùng `or vector(0)` như giải pháp tổng quát để “lấp” mọi job thiếu dữ liệu.
- [ ] Không dùng `clamp_min(total, 1)` hoặc `T+1` mà vẫn gọi kết quả là ratio gốc.
- [ ] Khi total_rate = 0, dashboard hiển thị rõ **No traffic/Idle**, không coi 0/0 là 0% toán học.
- [ ] Nếu chọn hiển thị 0% cho idle, đã ghi chú đó là **quy ước UI**, không dùng nó làm bằng chứng service khỏe.
- [ ] Trường hợp total absent được hiển thị **No data**, có alert telemetry riêng.
- [ ] Đã có `up==0` và kiểm tra missing targets/expected instances nếu cần.
- [ ] Có guard lưu lượng tối thiểu hoặc alert số lỗi tuyệt đối tùy quy mô và mức quan trọng nghiệp vụ.
- [ ] Không trung bình tỷ lệ từng replica để suy ra tỷ lệ toàn service; phải chia **tổng lỗi / tổng request**.
- [ ] Với route/cluster, đã giữ các nhãn grouping chung ở cả tử, mẫu và phép `or on(...)`.
- [ ] Metric error không bị drop sau relabeling hoặc ngừng xuất sau SDK upgrade.
- [ ] Có kiểm tra counter reset, sample count, scrape interval, staleness và độ dài range.
- [ ] Có thể phát hiện tình trạng lỗi nhưng app request counter không tăng bằng ingress/probe hoặc business metrics.
- [ ] Alert expression dùng bộ lọc thay vì bool result trực tiếp.
- [ ] Recording rules dùng đúng evaluation interval và tên/nhãn; có kiểm thử sau deployment.
- [ ] Đã thử các ca **no errors, idle, no data, traffic thấp, missing labels và counter reset**.
- [ ] Grafana units được đặt rõ (tỷ lệ 0–1 hay phần trăm 0–100), không tự fill null thành zero.

**Điểm cần nhớ:** Tỷ lệ lỗi là **tử số/số request đã quan sát** khi mẫu số dương. Với error series chưa có, có thể tạo baseline **0 từ chính mẫu số đã quan sát** bằng `or on(job) (0 * total_rate)`; nhưng **không được** đánh tráo **dịch vụ idle** với **dịch vụ mất metrics**. Bài toán vận hành đầy đủ luôn kết hợp **error ratio + request volume + scrape/telemetry health + expected traffic hoặc external SLI**.

## Tài liệu tham khảo

1. [Prometheus — Querying operators: vector matching, or, and, bool và arithmetic](https://prometheus.io/docs/prometheus/latest/querying/operators/)
2. [Prometheus — Query functions: rate, increase, clamp_min, absent, absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
3. [Prometheus — Querying basics: metric selectors, time ranges và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
4. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/)
5. [Prometheus — Alerting practices: triệu chứng và error rates](https://prometheus.io/docs/practices/alerting/)
6. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Unit testing rules with promtool](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
9. [Prometheus — HTTP API: query, query_range và response format](https://prometheus.io/docs/prometheus/latest/querying/api/)
10. [Prometheus — Promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Jobs and instances: up và scrape health](https://prometheus.io/docs/concepts/jobs_instances/)
12. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
13. [Prometheus — Blackbox Exporter](https://github.com/prometheus/blackbox_exporter)
