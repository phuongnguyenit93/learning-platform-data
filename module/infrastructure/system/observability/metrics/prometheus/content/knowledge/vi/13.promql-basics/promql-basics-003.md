# Chọn metric theo tên và lọc chuỗi theo nhãn

Prometheus lưu dữ liệu dưới dạng **time series (chuỗi thời gian)**. Trước khi tính tỷ lệ lỗi, độ trễ, mức sử dụng tài nguyên hay tạo dashboard Grafana, người vận hành cần biết cách **chọn đúng tên metric và đúng những series có bộ nhãn mong muốn**. Đây là kỹ năng nền tảng của PromQL (Prometheus Query Language).

Bài thuộc chương **PromQL cơ bản**, module **OBSERVABILITY_METRICS_PROMETHEUS**. Cách chọn metric liên hệ trực tiếp tới mô hình scrape và discovery/relabeling, thiết kế nhãn, recording/alerting rules, dữ liệu trong TSDB và hiệu năng truy vấn. Một câu PromQL sai bộ lọc có thể hiển thị lẫn staging với production, gộp nhiều instance không chủ đích hoặc trả kết quả rỗng ngay cả khi scrape đang thành công.

Sau bài học, bạn có thể:

1. Viết **instant-vector selector** theo tên metric hoặc nhãn.
2. Phân biệt chính xác bốn toán tử lọc nhãn **=**, **!=**, **=~** và **!~**.
3. Hiểu điều kiện nhiều nhãn là **AND**, regex khớp toàn giá trị, cách lọc nhãn vắng/rỗng và quy tắc selector không được khớp toàn chuỗi rỗng.
4. Chọn theo nhãn đặc biệt **__name__**, dùng selector với khoảng thời gian và biết vì sao “không có series” khác với “giá trị bằng 0”.
5. Kiểm chứng bộ lọc qua giao diện Prometheus, API và quy trình chẩn đoán khi query không đúng kỳ vọng.

## 1. Từ metric name và labels đến một time series

Một series có danh tính gồm **tên metric + toàn bộ tập cặp nhãn (label name/value)**. Ví dụ:

~~~text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  environment="production",
  method="GET",
  route="/cart",
  code="200"
} 120
~~~

- **http_requests_total:** tên metric, ở đây là Counter đếm số HTTP requests.
- **job="checkout":** job thu thập metric; thường được cấu hình bởi Prometheus.
- **instance="checkout-1:8080":** danh tính target scrape.
- **environment="production":** môi trường vận hành.
- **method**, **route**, **code:** các chiều phân loại request.
- **120:** giá trị sample minh họa tại một thời điểm.

Thay **method** từ GET sang POST, đổi **instance** hoặc bất kỳ nhãn nào sẽ tạo **series khác**. Ngược lại, series cũ có thể nhận nhiều sample qua những lần scrape nhưng vẫn giữ cùng danh tính.

~~~mermaid
flowchart LR
  Metric["Tên metric: http_requests_total"] --> ID["Danh tính time series"]
  Labels["Bộ nhãn: job, instance, route, code..."] --> ID
  ID --> Samples["Nhiều samples tại t1, t2, t3..."]
  Selector["PromQL selector"] -->|"Chọn danh tính khớp"| ID
~~~

**PromQL selector không tạo metrics mới trên exporter**. Nó chọn từ dữ liệu mà Prometheus nhìn thấy ở nơi được truy vấn. Nếu nhãn đã bị loại qua **metric_relabel_configs**, target bị loại bởi **relabel_configs** hoặc dữ liệu chưa từng ingest, bộ lọc không thể lấy lại thông tin đó.

### 1.1. Bộ dữ liệu mô phỏng dùng xuyên suốt bài

Giả sử tại một thời điểm đánh giá, TSDB có **chín series** mang tên **http_requests_total**. Để ngắn gọn, mọi dòng đều có tên metric này; các giá trị dưới đây là mẫu giả định nhằm luyện cách lọc.

| ID | job | instance | environment | method | route | code | Giá trị |
|---|---|---|---|---|---|---|---:|
| **A** | checkout | checkout-1:8080 | production | GET | /cart | 200 | 120 |
| **B** | checkout | checkout-1:8080 | production | GET | /cart | 500 | 3 |
| **C** | checkout | checkout-1:8080 | production | POST | /orders/{id} | 201 | 70 |
| **D** | checkout | checkout-2:8080 | production | GET | /cart | 200 | 98 |
| **E** | checkout | checkout-2:8080 | production | POST | /orders/{id} | 500 | 2 |
| **F** | checkout | checkout-staging-1:8080 | staging | GET | /cart | 200 | 8 |
| **G** | payments | payments-1:8080 | production | POST | /pay | 200 | 400 |
| **H** | payments | payments-1:8080 | staging | POST | /pay | 503 | 6 |
| **I** | checkout | checkout-2:8080 | production | GET | /health | *(không có nhãn code)* | 15 |

**Các số và nhãn chỉ phục vụ bài tập.** Việc series I không có **code** giúp minh họa hành vi lọc nhãn thiếu; không mặc nhiên cho rằng đây là instrumentation nên dùng trong production. Trong cùng hệ thống có thể còn metric **up**, **process_resident_memory_bytes**, histogram và recording rules, nhưng không nằm trong bảng chín series trên.

### 1.2. Selector trả kết quả loại gì?

Câu PromQL:

~~~promql
http_requests_total
~~~

là **instant-vector selector** (bộ chọn vector tức thời). Tại một thời điểm đánh giá, nó trả tối đa một sample đại diện cho mỗi series phù hợp và còn hợp lệ theo cơ chế chọn mẫu của Prometheus. Trong bộ dữ liệu mô phỏng, nó trả cả **A–I**.

Kết quả là một **vector nhiều series**, không phải một số tổng. Viết:

~~~promql
http_requests_total{job="checkout"}
~~~

vẫn trả nhiều series nhưng loại G và H, còn **A, B, C, D, E, F, I**. Muốn cộng hay tính tốc độ Counter phải dùng biểu thức/hàm thích hợp ở các bài PromQL tiếp theo.

## 2. Chọn metric theo tên

### 2.1. Cú pháp ngắn nhất: chỉ tên metric

~~~promql
up
~~~

~~~promql
http_requests_total
~~~

~~~promql
process_resident_memory_bytes
~~~

Mỗi câu chọn những series có **đúng tên metric** đó tại nơi truy vấn. Tên metric phân biệt chữ hoa/chữ thường: **http_requests_total** không đồng nghĩa **HTTP_Requests_Total**.

Trong ứng dụng Prometheus, có thể tìm metric qua trình khám phá hoặc autocomplete, nhưng đừng đoán rằng mọi ứng dụng đều xuất **http_requests_total**. Thư viện, exporter và chuẩn instrumentation có thể dùng tên khác. Hãy xác nhận tên bằng endpoint **/metrics**, công cụ khám phá metrics hoặc API của dữ liệu thực.

### 2.2. Cú pháp thêm danh sách điều kiện nhãn

Cấu trúc tổng quát:

~~~promql
metric_name{label_name="label_value",another_label="value"}
~~~

Ví dụ:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production",method="POST"}
~~~

Các bộ lọc trong dấu ngoặc nhọn **{ ... }** được gọi là **label matchers**. Giữa chúng dùng dấu phẩy. Các điều kiện trong cùng selector phải **đồng thời đúng** để series được chọn.

Đối chiếu với bảng:

| Selector | Series được chọn | Số series |
|---|---|---:|
| **http_requests_total** | A, B, C, D, E, F, G, H, I | 9 |
| **http_requests_total{job="checkout"}** | A, B, C, D, E, F, I | 7 |
| **http_requests_total{job="checkout",environment="production"}** | A, B, C, D, E, I | 6 |
| **http_requests_total{job="checkout",environment="production",method="POST"}** | C, E | 2 |
| **http_requests_total{route="/pay"}** | G, H | 2 |
| **http_requests_total{code="500"}** | B, E | 2 |

**Quan trọng:** số series được chọn không phải tổng giá trị Counter. Ví dụ hai series B và E có giá trị lần lượt 3 và 2; selector không cộng chúng thành 5.

### 2.3. job, instance và nhãn ứng dụng

Trong mô hình scrape Prometheus phổ biến:

- **job** được gán theo scrape job hoặc được thay đổi có chủ đích ở target relabeling.
- **instance** thường nhận địa chỉ target scrape cuối cùng nếu chưa được gán tường minh.
- **environment**, **team**, **service**, **route**, **method** có thể đến từ target labels, service discovery, exporter hoặc instrumentation.
- Với **Blackbox Exporter**, nhãn **instance** thường được relabel thành địa chỉ thực sự được probe, không nhất thiết là địa chỉ exporter.

Không nên giả định hai nguồn dữ liệu dùng cùng ngữ nghĩa nhãn chỉ vì cùng tên **instance**. Trước khi viết query dùng trong Grafana/alerts, cần kiểm tra labels thực có tại datasource.

### 2.4. Chọn tất cả series của một metric không đồng nghĩa tìm mọi metric

~~~promql
http_requests_total
~~~

chỉ chọn metric name **http_requests_total**, không lấy **http_request_duration_seconds**, **up** hay **http_requests_created**. Nếu muốn chọn nhiều tên metric, phải dùng selector trên **__name__** hoặc kết hợp nhiều biểu thức; xem mục 6.

## 3. Bốn toán tử lọc nhãn

PromQL hỗ trợ bốn toán tử so khớp label values:

| Toán tử | Nghĩa | Ví dụ | Kết quả trực giác |
|---|---|---|---|
| **=** | Giá trị nhãn **bằng chính xác** chuỗi | **code="500"** | Chỉ code 500 |
| **!=** | Giá trị nhãn **không bằng** chuỗi | **method!="GET"** | POST và mọi giá trị khác GET; chú ý nhãn thiếu |
| **=~** | Giá trị nhãn **khớp biểu thức chính quy RE2** | **code=~"5.."** | Ba ký tự bắt đầu bằng 5 |
| **!~** | Giá trị nhãn **không khớp biểu thức RE2** | **code!~"5.."** | Không thuộc mẫu 5xx; chú ý nhãn thiếu |

### 3.1. Dùng = để chọn chính xác

~~~promql
http_requests_total{environment="production"}
~~~

Chọn **A–E, G, I** trong ví dụ (7 series); loại **F** và **H** thuộc staging.

~~~promql
http_requests_total{job="checkout",method="GET",route="/cart"}
~~~

Chọn **A, B, D, F**: query có thêm điều kiện route, method, job nhưng **chưa lọc environment** nên vẫn chứa staging.

Để tránh đưa dữ liệu staging vào một dashboard production, nên viết:

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  method="GET",
  route="/cart"
}
~~~

Kết quả chỉ còn **A, B, D**. Những chỗ có phân tách nhiều dòng ở đây vẫn là một biểu thức PromQL hợp lệ trong editor hỗ trợ khoảng trắng và xuống dòng.

### 3.2. Dùng != để loại giá trị cụ thể

~~~promql
http_requests_total{job="checkout",method!="GET"}
~~~

Trong dữ liệu mô phỏng, các series **C, E** có POST nên được chọn. Nếu tồn tại series **không có nhãn method**, nó cũng có thể được chọn vì giá trị nhãn vắng được xử lý tương đương chuỗi rỗng trong các phép so khớp liên quan.

Một ví dụ dễ nhầm hơn:

~~~promql
http_requests_total{code!="200"}
~~~

Kết quả là **B, C, E, H, I**, gồm cả **I không có nhãn code**. Đây không hẳn là tập “tất cả request có HTTP code khác 200”: nếu bạn yêu cầu **code phải tồn tại**, cần thêm matcher loại bỏ giá trị rỗng, ví dụ:

~~~promql
http_requests_total{code!="200",code!=""}
~~~

Trong bảng giả định, chỉ còn **B, C, E, H**. Phép ghép này dùng **hai điều kiện cho cùng một nhãn**, hoàn toàn hợp lệ vì cả hai phải đúng.

### 3.3. Dùng =~ để chọn nhiều giá trị theo regex

~~~promql
http_requests_total{environment=~"production|staging"}
~~~

Chọn những series có environment **đúng** một trong hai giá trị. Trong bảng minh họa, cả A–I đều có một trong hai môi trường nên đều được chọn.

~~~promql
http_requests_total{code=~"5.."}
~~~

Chọn **B, E, H** vì code là 500 hoặc 503. Dấu **.** trong regex khớp một ký tự, không chỉ riêng chữ số. Nếu muốn chỉ nhận ba chữ số trong khoảng 500–599, có thể dùng:

~~~promql
http_requests_total{code=~"5[0-9][0-9]"}
~~~

Điều này sẽ không chọn **I**, vì nhãn code không tồn tại và biểu thức regex trên không khớp chuỗi rỗng.

### 3.4. Dùng !~ để loại mẫu regex

~~~promql
http_requests_total{code!~"5.."}
~~~

Chọn các series **không có code 5xx theo mẫu**: **A, C, D, F, G, I** trong bảng giả định. **I** được chọn vì code thiếu, và chuỗi rỗng **không khớp** regex **5..**.

Nếu cần chỉ chọn series có code thật:

~~~promql
http_requests_total{code!~"5..",code!=""}
~~~

Lúc này kết quả còn **A, C, D, F, G**, không còn I.

### 3.5. Các bộ lọc cùng selector là AND, không phải OR

~~~promql
http_requests_total{job="checkout",environment="production",method="GET"}
~~~

nghĩa là **job phải là checkout VÀ environment phải là production VÀ method phải là GET**. Kết quả **A, B, D, I**.

Muốn chọn **GET hoặc POST** bằng một matcher, dùng regex:

~~~promql
http_requests_total{job="checkout",method=~"GET|POST"}
~~~

Dùng dấu phẩy giữa **method="GET",method="POST"** sẽ yêu cầu nhãn method **vừa bằng GET vừa bằng POST**, tức không có kết quả; đó không phải phép OR.

Nếu dùng regex trong selector, cần biết biểu thức được **neo khớp toàn bộ giá trị**; xem mục 4.

## 4. Regex RE2, khớp toàn chuỗi và cách tránh bộ lọc sai

Các toán tử **=~** và **!~** sử dụng cú pháp biểu thức chính quy **RE2**. Điểm đặc biệt của label matcher PromQL là **regex được neo vào cả đầu và cuối của giá trị**, tương đương yêu cầu giá trị nhãn khớp **toàn bộ** biểu thức.

### 4.1. Regex "prod" không tự khớp "production"

~~~promql
http_requests_total{environment=~"prod"}
~~~

Trong bộ dữ liệu ví dụ, truy vấn trên **trả rỗng** vì nhãn thực là **production**, không phải prod.

Muốn khớp production:

~~~promql
http_requests_total{environment=~"production"}
~~~

Muốn khớp mọi giá trị có chứa chuỗi **prod** ở bất kỳ vị trí nào:

~~~promql
http_requests_total{environment=~".*prod.*"}
~~~

Trong production, nên ưu tiên **so khớp chính xác** bằng **=** khi biết giá trị; regex không làm câu truy vấn tốt hơn nếu chỉ chọn một giá trị cố định.

### 4.2. Một vài mẫu regex thường dùng

| Regex | Khớp những giá trị nào? | Ví dụ PromQL |
|---|---|---|
| **checkout-1:8080** | Chính xác checkout-1:8080 | **instance=~"checkout-1:8080"** |
| **checkout-[12]:8080** | checkout-1:8080 hoặc checkout-2:8080 | **instance=~"checkout-[12]:8080"** |
| **checkout-.*:8080** | Các giá trị checkout-...:8080 | **instance=~"checkout-.*:8080"** |
| **GET|POST** | GET hoặc POST | **method=~"GET|POST"** |
| **5[0-9][0-9]** | Chuỗi ba chữ số bắt đầu bằng 5 | **code=~"5[0-9][0-9]"** |
| `/orders/.*` | Chuỗi có tiền tố `/orders/` | `route=~"/orders/.*"` |
| **.+** | Ít nhất một ký tự | **team=~".+"** |
| `.*` | Kể cả chuỗi rỗng | `team=~".*"` |

Với các mẫu regex có ký tự đặc biệt như `.*`, nên đối chiếu chính xác với chuỗi ví dụ trong cột PromQL; không tự chèn thêm khoảng trắng vào giá trị cần khớp.

Ví dụ kiểm tra hai production instances của checkout:

~~~promql
http_requests_total{
  job="checkout",
  instance=~"checkout-[12]:8080"
}
~~~

Kết quả **A, B, C, D, E, I**. Nó không chọn checkout-staging-1, cũng không chọn payments-1.

### 4.3. Không lấy dấu * như ký tự đại diện shell

Sai lầm thường thấy:

~~~promql
http_requests_total{instance=~"checkout-*"}
~~~

Trong regex, dấu **\*** lặp lại **token đứng trước nó**; ở ví dụ này nó không có nghĩa “bất cứ chuỗi nào sau checkout-”. Dùng:

~~~promql
http_requests_total{instance=~"checkout-.*"}
~~~

Nếu muốn kết thúc đúng port 8080:

~~~promql
http_requests_total{instance=~"checkout-.*:8080"}
~~~

Có thể dùng nhóm, lựa chọn, phạm vi ký tự và các toán tử regex RE2 thông thường; **RE2 không hỗ trợ lookbehind và một số tính năng regex nâng cao của PCRE**. Nếu nhận lỗi parse hoặc regex không hợp lệ, đừng cố suy luận từ kết quả rỗng: kiểm tra thông báo lỗi của Prometheus.

### 4.4. Chuỗi giá trị phân biệt chữ hoa, chữ thường

~~~promql
http_requests_total{method="GET"}
~~~

khác:

~~~promql
http_requests_total{method="get"}
~~~

Giá trị nhãn không tự chuyển lowercase/uppercase. Tốt nhất chuẩn hóa enum **method**, **environment**, **code_class** ở instrumentation hoặc discovery. Với regex, có thể dùng cú pháp regex RE2 thích hợp nếu bắt buộc xử lý trường hợp khác hoa/thường, nhưng không nên coi đây là cách chữa dữ liệu nhãn thiếu chuẩn.

### 4.5. Regex rộng có thể tốn tài nguyên truy vấn

~~~promql
{__name__=~".+"}
~~~

là selector hợp lệ về mặt cú pháp, nhưng có thể chọn rất nhiều time series của toàn TSDB. Trên Prometheus lớn, query này tiêu tốn CPU/RAM, có thể vượt giới hạn query hoặc timeout; nó cũng không giúp người mới hiểu dữ liệu nào thực sự cần.

Thực hành tốt:

- **Xác định metric name cụ thể** trước: **http_requests_total**.
- **Giới hạn job/service/environment** trước khi mở rộng regex.
- Dùng **regex có mục tiêu** cho một số route/instance hoặc nhóm status.
- Không dùng **user_id**, **session_id**, raw URL hay bất kỳ label không giới hạn để xây dựng dashboard theo từng request.
- Kiểm tra lượng series dự kiến qua số nhãn, scrape targets và cardinality TSDB trước khi tạo rule truy vấn chạy lặp lại.

## 5. Nhãn thiếu, giá trị rỗng và điều kiện matcher hợp lệ

Đây là một trong những phần dễ gây lỗi nhất của PromQL.

### 5.1. Label thiếu có thể khớp điều kiện kiểm tra chuỗi rỗng

Giả sử series I không có nhãn **code**, trong khi A có **code="200"**.

~~~promql
http_requests_total{code=""}
~~~

Trên dữ liệu mô phỏng, truy vấn chọn **I**: một matcher khớp chuỗi rỗng cũng chọn các series **không có label đó**. Về mặt thực tế, Prometheus xử lý nhãn không tồn tại và nhãn có giá trị rỗng tương đương cho mục đích so khớp ở đây; không nên dựa vào selector để phân biệt hai trường hợp đó.

~~~promql
http_requests_total{code=~".*"}
~~~

Regex `.*` khớp chuỗi rỗng và mọi chuỗi khác, vì vậy chọn cả **A–I** nếu mọi series vẫn hiện diện ở thời điểm query.

~~~promql
http_requests_total{code=~".+"}
~~~

Regex **.+** yêu cầu ít nhất một ký tự, nên chọn **A–H** và **loại I**.

### 5.2. Negative matchers cũng có thể chọn series thiếu nhãn

Lấy:

~~~promql
http_requests_total{code!="200"}
~~~

Series I được chọn vì nhãn thiếu có thể khớp điều kiện “khác 200”. Điều tương tự với:

~~~promql
http_requests_total{code!~"5[0-9][0-9]"}
~~~

Series I không khớp 5xx nên được chọn. Muốn đảm bảo code **phải có giá trị không rỗng**:

~~~promql
http_requests_total{code!="",code!~"5[0-9][0-9]"}
~~~

Lúc này kết quả từ bảng là **A, C, D, F, G**. Dùng nhiều matchers cho cùng một label là hợp lệ, miễn các điều kiện được diễn giải theo **AND**.

### 5.3. Selector không có tên metric phải giới hạn được dữ liệu

PromQL yêu cầu một instant-vector selector **hoặc có tên metric**, **hoặc có ít nhất một label matcher không khớp chuỗi rỗng**. Vì vậy:

~~~promql
{job=~".*"}
~~~

là **không hợp lệ**: matcher này có thể khớp chuỗi rỗng và selector không có tên metric.

Trong khi:

~~~promql
{job=~".+"}
~~~

là hợp lệ vì **.+** không khớp chuỗi rỗng.

Và:

~~~promql
{job=~".*",method="GET"}
~~~

cũng hợp lệ: dù bộ lọc job khớp rỗng, **method="GET"** không khớp rỗng.

Nếu đã nêu metric name thì:

~~~promql
http_requests_total{job=~".*"}
~~~

hợp lệ về mặt cú pháp. Nó có thể chọn cả series **không có nhãn job**, điều mà người viết query đôi khi không dự tính. Có tên metric giúp thỏa điều kiện cú pháp; **không tự làm bộ lọc trở nên đủ chặt**.

### 5.4. Một bảng ghi nhớ về nhãn thiếu

Giả sử một series **không có label zone**, và so sánh với các biểu thức sau:

| Matcher | Series thiếu zone có được chọn? | Vì sao |
|---|---|---|
| **zone=""** | Có | Giá trị vắng tương đương rỗng khi khớp |
| **zone="vn"** | Không | Rỗng không bằng vn |
| **zone!=""** | Không | Rỗng không khác rỗng |
| **zone!="vn"** | Có | Rỗng khác vn |
| **zone=~".*"** | Có | Regex khớp rỗng |
| **zone=~".+"** | Không | Regex không khớp rỗng |
| **zone!~"prod.*"** | Có | Rỗng không khớp prod.* |
| **zone!~".*"** | Không | Regex .* cũng khớp rỗng |

Đây là quy tắc **so khớp**, không đồng nghĩa các nhãn rỗng đang được lưu tách biệt với nhãn thiếu trong TSDB. Khi thiết kế metrics, có thể sử dụng enum **unknown**, **other** hoặc **unset** nếu muốn người vận hành phân biệt một trạng thái đặc biệt, miễn schema được thống nhất và giá trị có cardinality hữu hạn.

### 5.5. Khi nào query rỗng là kết quả bình thường?

~~~promql
http_requests_total{code="404",environment="production"}
~~~

Với dữ liệu ví dụ không có series nào mang code 404 nên query trả vector rỗng. Điều đó **không khẳng định** trong toàn bộ lịch sử ứng dụng chưa từng có HTTP 404. Có thể tại thời điểm đánh giá không có series 404 hiện diện, hoặc tên label/value khác, scrape lỗi, hoặc dữ liệu cũ đã vượt lookback/staleness.

Cũng không tự động diễn giải vector rỗng là **0**. “Không quan sát được” và “đang quan sát được giá trị bằng 0” có ý nghĩa vận hành khác nhau. Đối với alerting, nên thiết kế cả tín hiệu **up** và các trường hợp **absent** khi cần.

## 6. Chọn nhiều metric bằng nhãn đặc biệt __name__

Bên trong Prometheus, tên metric có thể được lọc qua nhãn đặc biệt **__name__**. Hai biểu thức sau tương đương về lựa chọn tên metric:

~~~promql
http_requests_total
~~~

~~~promql
{__name__="http_requests_total"}
~~~

Một lợi ích của cách thứ hai là dùng regex để chọn **nhiều tên metric**:

~~~promql
{__name__=~"http_requests_.*"}
~~~

Nếu TSDB có các metric **http_requests_total**, **http_requests_created** và **http_requests_failed_total**, selector có thể chọn tất cả tên khớp tiền tố đó. **Không coi chúng là cùng một đơn vị đo**: có thể có Counter, Gauge hoặc semantics khác nhau. Đây chủ yếu là cách **khám phá/kiểm kê**, không phải cơ sở hợp lệ để cộng bừa các giá trị.

### 6.1. Chọn nhiều tên metric có chủ đích

~~~promql
{__name__=~"up|http_requests_total"}
~~~

Có thể trả series của cả hai metric **up** và **http_requests_total** tại thời điểm query. Tuy nhiên **up=1** là trạng thái scrape, còn **http_requests_total=120** là bộ đếm HTTP, không thể tổng hợp trực tiếp như một đại lượng cùng nghĩa.

Muốn giới hạn job đồng thời:

~~~promql
{__name__=~"up|http_requests_total",job="checkout"}
~~~

Các điều kiện trong selector vẫn kết hợp bằng **AND**.

### 6.2. Metric name chứa ký tự đặc biệt

Metric name thông thường nên dùng chữ cái, số, dấu gạch dưới và các quy tắc tương thích Prometheus. Dữ liệu theo một số chuẩn hiện đại có thể có metric name chứa dấu chấm, chẳng hạn **http.server.request.duration**, hoặc label name **service.name**. Với phiên bản/cú pháp phù hợp, có thể dùng **quoted selectors**:

~~~promql
{"http.server.request.duration","service.name"="checkout"}
~~~

Cú pháp tên UTF-8 không trích dẫn có thể phụ thuộc phiên bản hoặc feature flag; để tương thích, người mới nên làm quen với các tên metric truyền thống như **http_requests_total**, và tra tài liệu phiên bản nếu nhận dữ liệu OpenTelemetry có tên khác quy tắc cũ.

### 6.3. Không dùng __name__ như một nhãn service thông thường

**__name__** là nhãn nội bộ biểu diễn tên metric. Nó khác **job**, **service**, **instance**, **team** và không phải nơi lưu thông tin tùy ý của ứng dụng.

Đối với một metric cụ thể và nhãn môi trường, câu sau rõ nghĩa hơn:

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

so với một regex quá rộng ở **__name__** rồi cố đoán các series thuộc cùng loại. Nếu thay đổi tên metric hoặc schema label trong instrumentation, cần cập nhật selectors, dashboards, recording/alerting rules một cách có kiểm soát.

## 7. Instant selector, range selector và thời điểm đánh giá

Một selector **không có dấu [ ]** chọn mẫu gần thời điểm đánh giá:

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

Kết quả là **instant vector**. Prometheus chọn sample phù hợp theo cơ chế lookback/staleness; nó không tự cộng mọi sample trong 5 phút, cũng không mặc định lấy toàn bộ lịch sử retention.

### 7.1. Range selector thêm khoảng thời gian

Thêm **[5m]** trực tiếp sau selector:

~~~promql
http_requests_total{job="checkout",environment="production"}[5m]
~~~

làm biểu thức trở thành **range vector** chứa các samples trong khoảng 5 phút kết thúc tại thời điểm đánh giá cho mỗi series được chọn. Đây vẫn là bước **lọc series theo tên và labels**, nhưng dữ liệu trả là nhiều sample theo thời gian cho mỗi series.

Dùng với Counter:

~~~promql
rate(
  http_requests_total{job="checkout",environment="production"}[5m]
)
~~~

**rate** biến Counter trong cửa sổ thành tốc độ trung bình ước tính trên giây, có xử lý reset Counter theo ngữ nghĩa PromQL. Điều này khác việc lấy giá trị Counter mới nhất. Bài hiện tại tập trung **chọn series**; các phép cộng, tỷ lệ, vector matching và histogram sẽ được học sâu ở những phần tiếp theo.

### 7.2. Không nhầm query_range API với range vector

Có hai khái niệm:

- **Range vector selector:** cú pháp PromQL **metric{...}[5m]**, trả một khoảng samples cho từng series tại một lần đánh giá.
- **Range query qua API/UI Graph:** đánh giá **một biểu thức** lặp lại ở nhiều thời điểm giữa **start** và **end**, với **step** xác định.

Vì vậy biểu thức:

~~~promql
up{job="checkout"}
~~~

có thể được vẽ thành đồ thị theo thời gian nhờ **range query**, dù bản thân biểu thức **up{...}** là instant-vector selector.

### 7.3. Lookback, staleness và dữ liệu không hiện diện

Trong cấu hình thường gặp, Prometheus chọn sample gần nhất **nằm trong lookback window** trước thời điểm đánh giá; mặc định thường là **5 phút**, trừ khi được cấu hình khác. Series được đánh dấu stale cũng có thể biến mất khỏi kết quả instant query mà không cần chờ đủ 5 phút.

Ví dụ:

~~~text
12:00:00  scrape thành công: up{instance="checkout-1:8080"} = 1
12:00:15  scrape thất bại:   up{instance="checkout-1:8080"} = 0
12:00:30  target bị loại khỏi discovery
12:00:45  query instant up{instance="checkout-1:8080"}
~~~

Ở 12:00:45, series có thể đã vắng vì thay đổi discovery/staleness, thay vì đang có **up=0**. Không dùng một instant selector đơn lẻ để chứng minh target vẫn còn hoặc đã từng tồn tại trong quá khứ.

Trên Grafana, nếu một đường biến mất, kiểm tra **time range, step, query evaluation time, label filters, target discovery và staleness**, không chỉ sửa regex.

### 7.4. Cùng selector, hai kiểu output

~~~promql
http_requests_total{job="checkout",method="GET"}
~~~

là bộ chọn **instant vector**, nhiều nhất một sample cho mỗi series phù hợp tại thời điểm đánh giá.

~~~promql
http_requests_total{job="checkout",method="GET"}[10m]
~~~

là bộ chọn **range vector**, nhiều samples theo thời gian cho mỗi series phù hợp trong 10 phút.

Khi viết alert kiểu **rate(...[5m])**, nhãn được chọn ở phần **http_requests_total{...}** trước; sau đó hàm mới xử lý samples theo cửa sổ. Một nhãn sai ở selector sẽ làm mất series đầu vào dù công thức tốc độ phía ngoài hoàn toàn đúng.

## 8. Chạy selector trên Prometheus UI và HTTP API

Viết đúng cú pháp chỉ là bước đầu. Khi sử dụng trong vận hành, cần xác minh câu PromQL chạy trên **đúng Prometheus/datasource**, ở **đúng thời điểm** và thực sự chọn các bộ nhãn mong muốn.

### 8.1. Kiểm tra trên giao diện Prometheus

1. Mở giao diện truy vấn của Prometheus.
2. Chạy **up** và quan sát những nhãn **job** và **instance** có mặt.
3. Chạy tên metric cần nghiên cứu, ví dụ **http_requests_total**, chưa kèm filters.
4. Thêm **job**, **environment**, **method** theo từng bước.
5. Thử regex **method=~"GET|POST"** và kiểm tra danh sách series thực sự còn lại.
6. Chuyển sang chế độ bảng tức thời để xem labelset và giá trị; xem chế độ biểu đồ để đối chiếu dữ liệu thay đổi theo thời gian.
7. Nếu không có kết quả, kiểm tra thời điểm query, lookback và trạng thái target, không kết luận ngay metric chưa tồn tại.

Tên tab và bố cục có thể thay đổi theo bản Prometheus, nhưng nguyên tắc **chọn tên metric trước, lọc dần bằng nhãn** vẫn đúng.

### 8.2. API instant query

Prometheus có endpoint **/api/v1/query**:

~~~bash
curl -G \
  --data-urlencode 'query=http_requests_total{job="checkout",environment="production"}' \
  http://localhost:9090/api/v1/query
~~~

Cú pháp shell trên minh họa Bash; trên PowerShell cần điều chỉnh quoting cho phù hợp. **--data-urlencode** giúp giữ đúng dấu ngoặc nhọn, dấu phẩy, nháy kép và dấu bằng.

Một response instant vector float có thể trông như:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "http_requests_total",
          "job": "checkout",
          "instance": "checkout-1:8080",
          "environment": "production",
          "method": "GET",
          "route": "/cart",
          "code": "200"
        },
        "value": [1700000000, "120"]
      }
    ]
  }
}
~~~

Đây là **JSON minh họa chỉ một phần kết quả** để giải thích cấu trúc; timestamp/giá trị không lấy từ môi trường thực. Nếu selector khớp nhiều series, **result** có nhiều phần tử. Nếu selector hợp lệ nhưng không khớp, **result** là mảng rỗng; nếu query sai cú pháp, API trả lỗi tương ứng. Với native histograms, phần tử kết quả có thể chứa dữ liệu histogram thay vì một giá trị float.

### 8.3. API range query

**/api/v1/query_range** nhận biểu thức, start, end và step:

~~~bash
curl -G \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m' \
  http://localhost:9090/api/v1/query_range
~~~

Khoảng thời gian chỉ là ví dụ, phải thay bằng khoảng thực sự có dữ liệu. API đánh giá **up{...}** lặp lại theo từng bước và trả một chuỗi các mẫu; bản thân **up{...}** vẫn là instant-vector selector, không đồng nghĩa với **up{...}[5m]**.

### 8.4. Xem các tên nhãn và bộ nhãn hiện có

Để khám phá dữ liệu:

~~~bash
# Giá trị nhãn job được API cung cấp:
curl -s http://localhost:9090/api/v1/label/job/values

# Series phù hợp matcher, có thể đặt thêm khoảng start/end:
curl -G \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  http://localhost:9090/api/v1/series
~~~

**/api/v1/series** có thể liệt kê các series từng có dữ liệu trong khoảng API xem xét; nó không đồng nhất với một instant query hiện tại. Series có thể đã stale hoặc bị loại khỏi target discovery nhưng vẫn xuất hiện trong phạm vi lịch sử được API trả.

Đối với TSDB lớn, tránh gọi API liệt kê quá rộng. Dùng matcher chính xác và khoảng thời gian cần thiết; API labels/series có thể tốn CPU/RAM.

### 8.5. Đếm series được selector chọn

~~~promql
count(
  http_requests_total{job="checkout",environment="production"}
)
~~~

Trong bảng ví dụ của bài này, giá trị kết quả là **6** vì các series A, B, C, D, E và I được chọn. **count()** đếm số phần tử instant vector, không cộng giá trị Counter trong từng series.

## 9. Chẩn đoán query trả rỗng hoặc nhiều hơn dự kiến

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra |
|---|---|---|
| **http_requests_total** rỗng | Metric name khác hoặc không có sample gần thời điểm query | Endpoint /metrics, autocomplete, thời gian query |
| **up{job="checkout"}** rỗng | Không có job checkout đang được scrape tại nơi query | Status → Targets, discovered labels |
| Chỉ thêm **environment="production"** là rỗng | Environment thiếu hoặc giá trị khác | Thử selector không có environment, đọc labels |
| **method="get"** rỗng, **method="GET"** có dữ liệu | Giá trị phân biệt hoa/thường | Chuẩn hóa hoặc sửa điều kiện |
| Regex `checkout-*` trả ngoài mong đợi | Nhầm cú pháp regex với glob | Dùng `checkout-.*` |
| **code=~"5.."** rỗng mặc dù có HTTP 500 | Exporter dùng **status**, **status_code** hay **status_class** | Xem tên label thực tế |
| Query local thiếu nhãn cluster | **external_labels** chỉ gắn trên đường gửi ngoài | Kiểm tra datasource và cấu hình labels |
| Metric mất sau deploy config | **metric_relabel_configs** đã loại trước TSDB | So exporter /metrics với local query |
| Query cùng selector cho kết quả khác theo thời điểm | Lookback, staleness, dữ liệu cũ, target đổi | Xem range và trạng thái scrape |
| API trả lỗi thay vì kết quả rỗng | Sai cú pháp, regex hoặc quoting URL | Đọc thông báo error |

Cách điều tra tốt là bắt đầu bằng:

~~~promql
http_requests_total
~~~

Sau đó thu hẹp từng bước:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

~~~promql
http_requests_total{job="checkout",environment="production",method="GET"}
~~~

Bước đầu tiên làm kết quả đổi bất thường chính là nơi cần xem lại **label name và label values**, thay vì viết regex quá rộng để “cứu” query.

### 9.1. Một bộ lọc quá rộng có thể trộn staging và production

~~~promql
http_requests_total{method="GET"}
~~~

Trong bảng mô phỏng trả **A, B, D, F, I**. Có cả staging **F**.

Nếu dashboard chỉ phục vụ checkout production:

~~~promql
http_requests_total{job="checkout",environment="production",method="GET"}
~~~

sẽ còn **A, B, D, I**. Muốn yêu cầu series có mã HTTP, thêm **code!=""** để loại I. Selector chỉ làm đúng những điều kiện đã khai báo; việc trộn staging không phải lỗi của query engine.

### 9.2. Nhãn bị mất có thể là lỗi ở pipeline trước đó

Nguồn gốc của label:

- Ứng dụng/exporter chưa phát label.
- **relabel_configs** của scrape chưa chuyển nhãn discovery **__meta_*** thành nhãn thường.
- **metric_relabel_configs** đã bỏ hoặc sửa nhãn trước khi ghi TSDB.
- Một recording rule tổng hợp chỉ giữ những nhãn nằm trong **by(...)**.
- **global.external_labels** được thêm khi giao tiếp ngoài, không tự xuất hiện trên mọi local series.
- Datasource Grafana trỏ một hệ thống khác (Prometheus local, federation, remote backend) với labels/retention không giống nhau.

Ví dụ:

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
~~~

Không bảo đảm câu sau có kết quả trên Prometheus cục bộ:

~~~promql
up{monitoring_cluster="production-vn"}
~~~

Nếu các local series không có nhãn **monitoring_cluster**, selector rỗng là kết quả đúng. Không sửa nhãn bằng cách sao chép toàn bộ metadata thiếu chọn lọc nếu điều đó tạo cardinality không cần thiết.

## 10. Chọn đúng series theo câu hỏi vận hành

Một selector tốt phải đi từ **câu hỏi quan sát** tới đúng tên metric và tập labels. Cùng một cú pháp có thể áp dụng lên Counter, Gauge, Histogram hoặc metrics của exporter, nhưng **ngữ nghĩa giá trị** sẽ khác nhau.

### 10.1. Kiểm tra target có scrape lỗi

~~~promql
up{job="checkout"} == 0
~~~

Tách thành hai phần:

- **up{job="checkout"}** chọn các series trạng thái scrape của job checkout.
- **== 0** lọc những series có *giá trị sample* bằng 0.

Đừng nhầm **{...}** chọn theo *label value* với **== 0** chọn theo *sample value*. Ví dụ:

~~~promql
up{status="0"}
~~~

không đồng nghĩa với **up == 0**, vì metric **up** không mặc định có nhãn **status** biểu diễn 0/1.

### 10.2. Chọn request Counter theo một route

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  route="/cart"
}
~~~

Selector lấy từng Counter series phù hợp, có thể gồm nhiều **instance**, **method** và **code**. Nếu muốn tính tổng request rate theo route:

~~~promql
sum by (route) (
  rate(
    http_requests_total{
      job="checkout",
      environment="production",
      route="/cart"
    }[5m]
  )
)
~~~

Đây là ba bước tách biệt: **chọn series → tính rate trên Counter → aggregation**. Không nhầm giá trị Counter tích lũy với requests/giây.

### 10.3. Chọn riêng lỗi 5xx

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  code=~"5[0-9][0-9]"
}
~~~

Trong bảng mô phỏng chọn **B, E**. Nó không chọn code 201 hay series I không có code.

~~~promql
http_requests_total{code!="200"}
~~~

không phải cách xác định toàn bộ “lỗi HTTP”: nó có thể chứa code 201, 3xx, 4xx, 5xx và cả series **thiếu code**. Dùng nhãn status/status_class theo schema thật, hoặc regex nhóm 5xx có chủ đích.

### 10.4. Chọn series histogram đúng mục đích

Classic histogram có các series kiểu:

~~~text
http_request_duration_seconds_bucket{route="/cart",le="0.1"} ...
http_request_duration_seconds_bucket{route="/cart",le="0.3"} ...
http_request_duration_seconds_bucket{route="/cart",le="+Inf"} ...
http_request_duration_seconds_sum{route="/cart"} ...
http_request_duration_seconds_count{route="/cart"} ...
~~~

Một selector:

~~~promql
http_request_duration_seconds_bucket{route="/cart",le="0.3"}
~~~

chỉ chọn **một ranh giới bucket**, không tự tính p95. Với classic histogram, muốn tính quantile qua nhiều instances cần dùng các buckets và biểu thức rate/aggregation thích hợp. **Đừng bỏ mọi bucket le khác** khi mục tiêu là tính quantile toàn dịch vụ.

### 10.5. Chọn metrics từ Blackbox Exporter

~~~promql
probe_success{job="blackbox-http",probe_location="vn"}
~~~

chọn kết quả probe từ vị trí vn nếu label đó thực sự tồn tại. **probe_success=0** báo kết quả probe không đạt tiêu chí; **up=0** báo lần scrape tới exporter/probe endpoint bị lỗi. Khi lọc theo **instance**, lưu ý multi-target exporter thường đặt instance thành **URL thật được probe** qua relabeling.

### 10.6. Lọc metrics của Kubernetes/container

~~~promql
container_cpu_usage_seconds_total{
  namespace="payments",
  container!="",
  pod=~"checkout-.*"
}
~~~

Ví dụ minh họa một môi trường có cAdvisor/kubelet metrics và nhãn **namespace**, **pod**, **container** như trên. Tên metric/labels có thể khác giữa các hệ thống; không suy luận mọi Kubernetes cluster đều xuất cùng schema. Nhãn pod còn có thể thay khi rollout, làm số series tăng/churn.

### 10.7. Giảm chi phí query bằng cách thu hẹp selector

**Quá rộng khi chỉ cần checkout:**

~~~promql
{__name__=~".+"}
~~~

**Cụ thể và dễ vận hành hơn:**

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

Nếu metrics có rất nhiều labels và hàng triệu series, các regex rộng có thể làm tăng chi phí CPU/RAM/query latency. Nên xác định tên metric, job/environment/service trước, sau đó mới sử dụng regex ở dimension thật sự cần lựa chọn nhiều giá trị.

Không thêm nhãn **request_id**, **session_id**, **user_id** hoặc raw URL để thuận tiện truy vấn một giao dịch cụ thể: nhãn không giới hạn sẽ gây cardinality cao. Dùng logs/traces cho các dữ liệu mức request. Selector regex không tự giảm số series đã ingest.

## 11. Case study: dự đoán các series được chọn

Tiếp tục dùng bảng A–I ở mục 1.1. Tất cả câu hỏi trong bảng dưới là instant-vector selectors tại thời điểm giả định cả chín series đang hiện diện.

| # | Selector | Kết quả | Lý do |
|---|---|---|---|
| 1 | **http_requests_total{job="checkout"}** | A, B, C, D, E, F, I | Có cả staging |
| 2 | **http_requests_total{job="checkout",environment="production"}** | A, B, C, D, E, I | Loại staging F |
| 3 | **http_requests_total{job="checkout",method="POST"}** | C, E | Hai series POST |
| 4 | **http_requests_total{code=~"5[0-9][0-9]"}** | B, E, H | Mọi job có code 5xx |
| 5 | **http_requests_total{environment="production",code=~"5.."}** | B, E | Production và 5xx |
| 6 | **http_requests_total{route="/cart",method="GET"}** | A, B, D, F | Bao gồm staging F |
| 7 | **http_requests_total{job="payments"}** | G, H | Hai series payments |
| 8 | **http_requests_total{job="payments",environment="production"}** | G | Payments production |
| 9 | **http_requests_total{code!="200"}** | B, C, E, H, I | I không có nhãn code |
| 10 | **http_requests_total{code!="200",code!=""}** | B, C, E, H | Loại I vì code rỗng/vắng |
| 11 | **http_requests_total{code=""}** | I | Matcher rỗng chọn nhãn thiếu |
| 12 | **http_requests_total{instance=~"checkout-[12]:8080",code=~"5.."}** | B, E | Chỉ hai instance và code 500 |
| 13 | **http_requests_total{job="checkout",route=~"/orders/.*"}** | C, E | Route template của order |
| 14 | **http_requests_total{method="GET",code!="200"}** | B, I | GET khác 200, gồm code thiếu |

### 11.1. Ba mẫu sai điển hình

**Sai: dùng dấu phẩy như OR.**

~~~promql
http_requests_total{method="GET",method="POST"}
~~~

Không có series nào vừa có method GET vừa POST. Muốn một trong hai:

~~~promql
http_requests_total{method=~"GET|POST"}
~~~

**Sai: nghĩ regex luôn tìm chuỗi con.**

~~~promql
http_requests_total{environment=~"prod"}
~~~

Không khớp **production**. Dùng **environment="production"** hoặc regex đầy đủ có chủ đích.

**Sai: selector không có tên metric với matcher khớp rỗng.**

~~~promql
{job=~".*"}
~~~

Không hợp lệ; dùng metric name hoặc matcher không khớp rỗng như **{job=~".+"}**. Dù hợp lệ, selector không có metric name có thể rất rộng và tốn tài nguyên.

### 11.2. Không có series khác với sample bằng 0

~~~promql
http_requests_total{code="404"}
~~~

Trong bảng mô phỏng trả **empty vector**, không phải một Counter có giá trị 0. Một alert có thể cần kiểm tra **absent()** hoặc tình trạng scrape riêng, nhưng phải xác định việc không xuất series 404 là chuyện bình thường hay sự cố. Đừng mặc định chuyển mọi “không có dữ liệu” thành giá trị 0 và cho rằng hệ thống khỏe.

## 12. Bài thực hành: viết selector và giải thích kết quả

### 12.1. Chuẩn bị

Trong một Prometheus lab hoặc môi trường được cấp quyền, tìm một metric có nhiều series và các labels hữu hạn. Nếu không có metric HTTP, có thể thực hành trước với **up** hoặc metric có sẵn. Với các bài tập tư duy dưới đây, chỉ cần bảng chín series A–I của mục 1.1; **không cần ghi hay thay đổi dữ liệu production**.

Thử tuần tự trên giao diện expression/query:

1. Chạy tên metric chưa có bộ lọc để đọc các labels đang có.
2. Thêm matcher **=** cho **job**.
3. Thêm matcher **=** cho **environment** và kiểm tra số series giảm.
4. Đổi sang **!=** và quan sát tình huống nhãn thiếu.
5. Thử regex **=~** với **GET|POST** và với code **5[0-9][0-9]**.
6. Thử regex phủ định **!~** và ghép với matcher **code!=""**.
7. Dùng **__name__** chọn đúng metric hoặc một nhóm metric có tên rõ ràng.
8. Chạy một selector hợp lệ nhưng khớp rỗng để phân biệt **result=[]** với lỗi cú pháp.
9. Thêm **[5m]** vào selector để hiểu range vector; dùng **rate(...[5m])** chỉ khi metric là Counter.
10. Kiểm tra **up**, time range và các nhãn target để phân biệt dữ liệu rỗng với lỗi thu thập.

### 12.2. Bài tập

Với chín series A–I, viết một PromQL selector cho mỗi yêu cầu:

1. Tất cả series của **http_requests_total** từ checkout.
2. Chỉ những series checkout thuộc **production**.
3. Chỉ series POST trên route **/orders/{id}** của checkout production.
4. Chỉ những series có code **5xx** thuộc production, bất kể job.
5. Những series có code **khác 200 và không rỗng**.
6. Những series **thiếu nhãn code** hoặc code rỗng.
7. Những series ở **checkout-1:8080 hoặc checkout-2:8080** bằng một regex.
8. Những series checkout dùng **GET hoặc POST**.
9. Chọn đúng tên metric bằng nhãn đặc biệt **__name__**.
10. Viết một selector không hợp lệ vì matcher khớp rỗng và không nêu tên metric; sửa cho hợp lệ.

### 12.3. Đáp án và giải thích

**Bài 1**

~~~promql
http_requests_total{job="checkout"}
~~~

Chọn **A, B, C, D, E, F, I**.

**Bài 2**

~~~promql
http_requests_total{job="checkout",environment="production"}
~~~

Chọn **A, B, C, D, E, I**.

**Bài 3**

~~~promql
http_requests_total{
  job="checkout",
  environment="production",
  method="POST",
  route="/orders/{id}"
}
~~~

Chọn **C, E**.

**Bài 4**

~~~promql
http_requests_total{environment="production",code=~"5[0-9][0-9]"}
~~~

Chọn **B, E**. Series H thuộc staging nên bị loại.

**Bài 5**

~~~promql
http_requests_total{code!="200",code!=""}
~~~

Chọn **B, C, E, H**. Series I không có nhãn code nên bị loại.

**Bài 6**

~~~promql
http_requests_total{code=""}
~~~

Chọn **I**, vì matcher rỗng có thể chọn series không có label code.

**Bài 7**

~~~promql
http_requests_total{instance=~"checkout-[12]:8080"}
~~~

Chọn **A, B, C, D, E, I**; không chọn staging vì instance checkout-staging-1 không khớp.

**Bài 8**

~~~promql
http_requests_total{job="checkout",method=~"GET|POST"}
~~~

Chọn **A, B, C, D, E, F, I**; toàn bộ checkout series trong bảng có hai method này.

**Bài 9**

~~~promql
{__name__="http_requests_total"}
~~~

Chọn **A–I** vì tất cả chín series mô phỏng có đúng tên metric.

**Bài 10**

Selector sai:

~~~promql
{environment=~".*"}
~~~

Một cách sửa để hợp lệ:

~~~promql
{environment=~".+"}
~~~

Hoặc chọn tên metric cụ thể:

~~~promql
http_requests_total{environment=~".*"}
~~~

Cách thứ hai trong ví dụ dưới cùng hợp lệ về cú pháp nhưng có thể chọn cả series không có environment, vì `.*` khớp chuỗi rỗng. Chỉ dùng bộ lọc rộng khi thực sự cần. Nếu biết chắc muốn production, ưu tiên **environment="production"**.

### 12.4. Bài tập nâng cao: phân biệt logic labels với phép tính

Giả sử người dùng yêu cầu “tổng tốc độ HTTP 5xx trên checkout production”. Hãy xác định đâu là selector, đâu là phép tính:

~~~promql
sum(
  rate(
    http_requests_total{
      job="checkout",
      environment="production",
      code=~"5[0-9][0-9]"
    }[5m]
  )
)
~~~

- **Selector** lọc chính xác Counter series cần đo.
- **[5m]** cung cấp cửa sổ samples cho hàm **rate**.
- **rate** tính tốc độ tăng/giây theo mỗi series.
- **sum** cộng các tốc độ trên những series được chọn.

Nếu chỉ chạy selector mà bỏ rate/sum, kết quả không phải một số request lỗi/giây. Nếu quên **environment="production"**, có thể trộn staging vào kết quả. Nếu dùng **code!="200"**, có thể cộng cả mã 201 và những series thiếu code, làm sai định nghĩa lỗi.

## 13. Checklist khi viết PromQL selector

Trước khi sử dụng trong một dashboard hoặc alert production:

- [ ] Tên metric có đúng và đang tồn tại ở datasource này?
- [ ] Các nhãn **job**, **instance**, **service**, **environment** được hiểu theo nguồn scrape thực?
- [ ] Đã xem danh sách label names và label values thay vì đoán?
- [ ] Dùng **=** khi chỉ cần một giá trị chính xác?
- [ ] Với **!=** và **!~**, đã xem xét trường hợp nhãn bị thiếu?
- [ ] Với **=~**, đã nhớ regex khớp toàn bộ giá trị?
- [ ] Các điều kiện trong cùng **{...}** được hiểu là **AND**, không phải OR?
- [ ] Selector không có metric name có ít nhất một matcher không khớp rỗng?
- [ ] Nếu dùng **__name__**, đã tránh chọn nhiều metric khác ngữ nghĩa?
- [ ] Đã phân biệt kết quả **empty vector** với sample value bằng 0?
- [ ] Biết kết quả đang là **instant vector** hay **range vector**?
- [ ] Đã xem trạng thái **up**, discovery, relabeling và lookback nếu query rỗng?
- [ ] Đã giới hạn scope để không quét số lượng series quá lớn?
- [ ] Nếu cần tỷ lệ request, đã dùng Counter **rate/increase** phù hợp thay vì lấy giá trị tức thời?

**Ghi nhớ cuối bài:**

- **Tên metric + bộ labels** xác định time series; selector chọn các series phù hợp.
- **=**, **!=** so sánh label values chính xác; **=~**, **!~** dùng regex RE2.
- Regex matcher PromQL được **neo khớp toàn bộ label value**.
- Nhiều matchers trong cùng ngoặc nhọn kết hợp theo **AND**.
- Nhãn thiếu có thể khớp các điều kiện **rỗng hoặc phủ định**; **code!="200"** không nhất thiết nghĩa là HTTP lỗi.
- Selector không nêu metric name phải có ít nhất một điều kiện **không khớp chuỗi rỗng**.
- **__name__** là nhãn đặc biệt cho tên metric, không thay thế nhãn ứng dụng.
- **[5m]** biến selector thành range vector; API range query lại là cơ chế đánh giá biểu thức lặp nhiều thời điểm.
- **Không có kết quả khác số 0**, và một selector không tự tính tổng hay tốc độ.

## Tài liệu tham khảo

1. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector selectors, label matchers, regex, __name__, quy tắc nhãn rỗng và lookback.
2. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): /api/v1/query, /api/v1/query_range, /api/v1/series, /api/v1/labels và label values.
3. [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): định danh chuỗi thời gian, metric names và labels.
4. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): tên metrics/labels và kiểm soát cardinality.
5. [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): so sánh sample values, aggregation, vector matching.
6. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, absent và các hàm xử lý series.
7. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): vai trò của job, instance và metric up.
8. [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape, relabeling và global.external_labels.
